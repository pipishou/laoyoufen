#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MB86' 开灯·同一家店 —— 真浏览器探针。

默认打 production preview 4250。读数是证据，不拿源码里的常量冒充实测。
--mutate cover / instant 只在浏览器运行期消融，不落改产品源码。
"""
from __future__ import annotations
import argparse
import io
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from PIL import Image
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
sys.path.insert(0, str(HERE))
import probe_watchdog  # noqa: E402

DEFAULT_URL = "http://localhost:4250/"
START = "17399daa"
SLUG = "mb86-2026-12-23"
EVID = GAME / "data" / "evidence" / SLUG
BUNDLE_BASELINE = HERE / "mb86_bundle_baseline.json"
# 主包只量压缩后大小；基线独立钉盘，避免依赖某次 build 留在 dist 的文件名。
BUNDLE_BASELINE_FLOOR = -1024
BUNDLE_BASELINE_CEILING = 15360
# 只豁免不参与运行的并行窗口文档/计划/运行记录；主窗合并后的收口件才是例外。
# 产品代码、测试、样式、素材仍必须逐项匹配本批白名单。
SHARED_DOC_PREFIXES = (
    r"^\.junshi/handoff/",
    r"^runs/",
)
CLOSURE_FILES = (
    r"^\.junshi/ledger\.md$",
    r"^docs/ACCEPTANCE\.md$",
)
# P1411：z 的 diff 从 MB86′ 起点 17399daa 起算，所以后续已合批次的合法产物也会出现在 changed。
# 以下只登记后续批次自己的产品/测试面；不放开 game/src/** 或整个 flow/，新实现模块仍须逐项审。
LATER_BATCH_PRODUCT_SURFACES = (
    # MB87′ 新增的给手实现；后续新增的 talk/amo 等实现文件不在本豁免内（见 P1412）。
    r"^game/src/flow/hand\.ts$",
    # 后续各批新增的单元测试只位于 game/tools/mbNN.test.ts；不放行产品源码或任意 game/tools 文件。
    r"^game/tools/mb\d+\.test\.ts$",
)
# 只豁免后续批次自己的探针、落盘证据与批次文档；不能借此改服务器、旧 UI 或别的非批次源码。
LATER_BATCH_TOOL_ARTIFACTS = (
    # 后续批次新增的 tools/gate 探针（含 MB87′）；只匹配目录根部 mbNN_probe.py，不放行其它工具。
    r"^tools/gate/mb\d+_probe\.py$",
    # P1410 接管的 MB81′ 盒模式探针与旧 ops 探针；它们不是新实现，只作回归守卫。
    r"^tools/gate/mb81_probe\.py$",
    r"^tools/gate/ops_probe\.py$",
    # 后续各批只在自己的日期证据目录落截图/JSON；不覆盖 MB86′ 以外的源码或任意 game/data。
    r"^game/data/evidence/mb\d+-[\d-]+/",
    # 后续批次的中文批次文档只在 docs 根目录，排除路径分隔符，不放行其它文档或代码。
    r"^docs/批MB\d+[^/]*\.md$",
)
PAGE_ERRORS = []
CONSOLE_ERRORS = []
CONSOLE_ALLOWED = []
MUTATE = ""


def allowed_tree_change(path: str, batch_patterns: tuple[str, ...]) -> bool:
    """允许本批白名单、并行窗口只写记录，以及主窗的合入收口件。"""
    return any(re.search(p, path) for p in (*batch_patterns, *SHARED_DOC_PREFIXES, *CLOSURE_FILES))


def bundle_delta_ok(bundle: dict) -> bool:
    delta = bundle.get("delta")
    return isinstance(delta, int) and not isinstance(delta, bool) and BUNDLE_BASELINE_FLOOR <= delta <= BUNDLE_BASELINE_CEILING


def load_bundle_baseline(path: Path = BUNDLE_BASELINE) -> dict:
    raw = json.loads(path.read_text(encoding="utf-8"))
    before = raw.get("beforeGzip")
    if not isinstance(before, int) or isinstance(before, bool) or before <= 0:
        raise ValueError("beforeGzip must be a positive integer")
    return raw


def qurl(base: str, **updates: str) -> str:
    u = urlsplit(base)
    q = dict(parse_qsl(u.query))
    for k, v in updates.items():
        if v is None:
            q.pop(k, None)
        else:
            q[k] = v
    return urlunsplit((u.scheme, u.netloc, u.path, urlencode(q), ""))


def new_page(browser, w: int, h: int, mobile: bool, seed: dict | None = None):
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile,
                              device_scale_factor=1, locale="zh-CN")
    if seed is not None:
        src = "(()=>{try{if(location.protocol.startsWith('http')){const d=" + json.dumps(seed, ensure_ascii=False) + ";for(const k in d)localStorage.setItem(k,d[k]);}}catch(e){}})()"
        ctx.add_init_script(src)
    pg = ctx.new_page()
    pg.on("pageerror", lambda err: PAGE_ERRORS.append(str(err)))
    def console(msg):
        if msg.type != "error":
            return
        try:
            loc = str(msg.location.get("url") or "")
        except Exception:
            loc = ""
        text = msg.text
        if ("/laoyou-api/" in loc or "/laoyou-api/" in text or urlsplit(loc).path == "/daily"
                or "/api/" in loc and "404" in text):
            CONSOLE_ALLOWED.append((loc + " " + text)[:220])
        else:
            CONSOLE_ERRORS.append((loc + " " + text)[:400])
    pg.on("console", console)
    return ctx, pg


def js_click(pg, sel: str) -> bool:
    return bool(pg.evaluate("(s)=>{const e=document.querySelector(s);if(!e)return false;e.click();return true}", sel))


def tap_sel(pg, sel: str, mobile: bool, timeout: int = 8000) -> None:
    el = pg.locator(sel).first
    el.wait_for(state="visible", timeout=timeout)
    el.scroll_into_view_if_needed(timeout=3000)
    box = el.bounding_box(timeout=4000)
    if not box:
        raise RuntimeError("no box " + sel)
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    if mobile:
        pg.touchscreen.tap(x, y)
    else:
        pg.mouse.click(x, y)


def wait_act(pg, act: str, timeout: int = 8000) -> None:
    pg.wait_for_function("(a)=>{const r=document.querySelector('[data-flow=\"daily\"]');return !!r&&r.dataset.act===a&&!!document.querySelector('[data-flow-act=\"'+a+'\"]')}", arg=act, timeout=timeout)


def enter_daily(pg, url: str, mobile: bool) -> None:
    for attempt in range(2):
        try:
            pg.goto(url, wait_until="load", timeout=30000)
            pg.wait_for_selector(".sitecard", timeout=25000)
            js_click(pg, '[data-site="alley"]')
            pg.wait_for_selector("[data-chips] .chip", timeout=8000)
            pg.wait_for_timeout(300)
            js_click(pg, "[data-chips] .chip")
            pg.wait_for_timeout(300)
            pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
            tap_sel(pg, "[data-open]", mobile)
            pg.wait_for_selector('[data-flow="daily"]', timeout=15000)
            wait_act(pg, "morning")
            pg.wait_for_timeout(250)
            return
        except PlaywrightTimeoutError:
            if attempt:
                raise
            pg.wait_for_timeout(1000)


def seeded_goto(pg, url: str) -> None:
    pg.goto(url, wait_until="load", timeout=30000)
    pg.wait_for_selector('[data-flow="daily"]', timeout=15000)
    wait_act(pg, "morning")
    pg.wait_for_timeout(220)


SNAP_JS = r"""
() => {
  const root=document.querySelector('[data-flow="daily"]');
  if(!root) return {missing:true};
  const vis=e=>{const s=getComputedStyle(e);const r=e.getBoundingClientRect();return s.display!=='none'&&s.visibility!=='hidden'&&+s.opacity>0&&r.width>0&&r.height>0};
  const rr=r=>({x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),right:+r.right.toFixed(1),bottom:+r.bottom.toFixed(1)});
  const txt=(s,at=root)=>at.querySelector(s)?.textContent?.trim()||'';
  const controls=[];
  for(const e of root.querySelectorAll('button,a[href],input,select,textarea,[role="button"],[role="link"],[role="switch"],[tabindex="0"]')){
    if(!vis(e))continue;
    const r=e.getBoundingClientRect();const top=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);
    controls.push({tag:e.tagName,text:(e.innerText||e.getAttribute('aria-label')||'').trim().slice(0,42),rect:rr(r),
      inside:r.left>=-1&&r.top>=-1&&r.right<=innerWidth+1&&r.bottom<=innerHeight+1,
      hit:!!top&&(top===e||e.contains(top)),touch:r.width>=43.5&&r.height>=43.5,
      selfClip:e.scrollWidth>e.clientWidth+1||e.scrollHeight>e.clientHeight+1,
      disabled:!!e.disabled||e.getAttribute('aria-disabled')==='true',cls:(e.className||'').toString().slice(0,80)});
  }
  const texts=[];
  for(const e of root.querySelectorAll('*')){
    if(!vis(e))continue;
    if([...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim())){
      const r=e.getBoundingClientRect();const s=getComputedStyle(e);
      texts.push({tag:e.tagName,text:e.textContent.trim().slice(0,36),rect:rr(r),font:parseFloat(s.fontSize),
        clipped:r.left<-1||r.right>innerWidth+1||r.top<-1||r.bottom>innerHeight+1||e.scrollWidth>e.clientWidth+1||e.scrollHeight>e.clientHeight+1});
    }
  }
  const saved=JSON.parse(localStorage.getItem('laoyou.daily.v1')||'null');
  const stats={};for(const k of ['revenue','served','cash','score'])stats[k]=txt('[data-flow-stat="'+k+'"]');
  const cards=[...root.querySelectorAll('button[data-card-id]')].filter(vis).map(e=>({id:e.dataset.cardId,
    name:e.querySelector('[data-card-name]')?.textContent.trim()||'',do:e.querySelector('[data-card-do]')?.textContent.trim()||'',
    stake:e.querySelector('[data-card-stake]')?.textContent.trim()||'',why:e.querySelector('[data-card-why]')?.textContent.trim()||'',rect:rr(e.getBoundingClientRect())}));
  const live={
    day:txt('[data-live-day]'),clock:txt('[data-live-clock]'),served:txt('[data-live-served]'),revenue:txt('[data-live-revenue]'),
    close:!!document.querySelector('[data-live-close]'),pace:document.querySelector('[data-live-pace]')?.dataset.pace||'',
    paper:document.querySelectorAll('.daily-running').length,fire:document.querySelectorAll('[data-flow-fire]').length,
    stage:document.querySelector('[data-live-stage]')?rr(document.querySelector('[data-live-stage]').getBoundingClientRect()):null,
    top:document.querySelector('[data-live-top]')?rr(document.querySelector('[data-live-top]').getBoundingClientRect()):null,
    bottom:document.querySelector('[data-live-bottom]')?rr(document.querySelector('[data-live-bottom]').getBoundingClientRect()):null
  };
  return {act:root.dataset.act||'',view:root.dataset.view||'',flowLive:root.dataset.flowLive||'',day:root.dataset.day||'',
    docSW:document.documentElement.scrollWidth,vw:innerWidth,rootSW:root.scrollWidth,rootCW:root.clientWidth,
    controls,texts,stats,cards,saved,live,market:txt('[data-local-market]'),greet:txt('[data-flow-greet]'),
    brief:[...root.querySelectorAll('[data-flow-brief]')].map(e=>e.textContent.trim()),
    hooks:{toCards:!!root.querySelector('[data-flow-cta="to-cards"]'),nextDay:!!root.querySelector('[data-flow-cta="next-day"]'),
      backMorning:!!root.querySelector('[data-flow-cta="back-morning"]'),rename:!!root.querySelector('[data-flow-rename]'),
      dialect:!!root.querySelector('[data-flow-dialect]'),effort:!!root.querySelector('[data-flow-effort="classic"]'),
      best:!!root.querySelector('[data-flow-best][data-ai-voice="evening-best"]'),hook:!!root.querySelector('[data-flow-hook][data-ai-voice="evening-hook"]')},
    best:txt('[data-flow-best]'),hook:txt('[data-flow-hook]')};
}
"""

CANVAS_JS = r"""
() => {
 const cv=document.querySelector('#game canvas');if(!cv)return {missing:true};
 const r=cv.getBoundingClientRect(),s=getComputedStyle(cv);const hits=[];
 const x0=Math.max(0,Math.ceil(r.left/8)*8),x1=Math.min(innerWidth,r.right),y0=Math.max(0,Math.ceil(r.top/8)*8),y1=Math.min(innerHeight,r.bottom);
 for(let y=y0;y<y1;y+=8)for(let x=x0;x<x1;x+=8){const e=document.elementFromPoint(x,y);if(e===cv||(e&&e.parentElement===cv))hits.push([x,y]);}
 return {missing:false,rect:{x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1)},hits,
   display:s.display,visibility:s.visibility,opacity:+s.opacity};
}
"""


def canvas_metrics(pg, png: bytes) -> dict:
    c = pg.evaluate(CANVAS_JS)
    if c.get("missing"):
        return {"missing": True, "visibleHeight": 0, "colors": 0, "hits": 0}
    im = Image.open(io.BytesIO(png)).convert("RGB")
    pts = c.pop("hits")
    rows = set()
    colors = set()
    for x, y in pts:
        if 0 <= x < im.width and 0 <= y < im.height:
            rows.add(y // 8)
            colors.add(im.getpixel((x, y)))
    c.update(hits=len(pts), visibleHeight=len(rows) * 8, colors=len(colors), samples=sorted(colors)[:8])
    return c


def snap(pg, shot: Path | None = None) -> tuple[dict, bytes | None]:
    if shot is not None:
        shot.parent.mkdir(parents=True, exist_ok=True)
        png = pg.screenshot(path=str(shot), full_page=False)
    else:
        png = pg.screenshot(full_page=False)
    d = pg.evaluate(SNAP_JS)
    d["canvas"] = canvas_metrics(pg, png)
    return d, png


def add(results: list, group: str, ok: bool, detail: str) -> None:
    results.append({"name": group, "ok": bool(ok), "msg": str(detail)})
    print(("PASS " if ok else "RED  ") + group + " | " + str(detail), flush=True)


def layout(results: list, group: str, label: str, d: dict, mobile: bool) -> None:
    ctl = [c for c in d["controls"] if not c["disabled"]]
    clipped = [(c["text"], c["rect"]) for c in ctl if not c["inside"]]
    tiny = [(c["text"], c["rect"]["w"], c["rect"]["h"]) for c in ctl if not c["touch"]]
    miss = [c["text"] for c in ctl if not c["hit"] or c["selfClip"]]
    overflow = d["docSW"] > d["vw"] + 1 or d["rootSW"] > d["rootCW"] + 1
    texts_clip = [t["text"] for t in d["texts"] if t["clipped"]]
    minfont = min([t["font"] for t in d["texts"]] or [0])
    add(results, group, not overflow and not clipped and not tiny and not miss,
        f"{label} overflow={overflow} clipped={clipped} tiny={tiny} hit/selfClip={miss} rootSW={d['rootSW']}/{d['rootCW']} docSW={d['docSW']}/{d['vw']}")
    add(results, group, not texts_clip and minfont >= 12, f"{label} textClipped={texts_clip[:6]} minFont={round(minfont,2)} texts={len(d['texts'])} controls={len(ctl)}")


LIVE_JS = """()=>{const r=document.querySelector('[data-flow="daily"]');if(!r)return null;
return {act:r.dataset.act||'',live:r.dataset.flowLive||'',served:document.querySelector('[data-live-served]')?.textContent?.trim()||'',
clock:document.querySelector('[data-live-clock]')?.textContent?.trim()||'',revenue:document.querySelector('[data-live-revenue]')?.textContent?.trim()||'',
paper:document.querySelectorAll('.daily-running').length,fire:document.querySelectorAll('[data-flow-fire]').length};}"""


def set_cover(pg) -> None:
    if MUTATE == "cover":
        pg.evaluate("""()=>{if(document.getElementById('mb86-ablation-cover'))return;const s=document.createElement('style');s.id='mb86-ablation-cover';s.textContent='.daily-shell[data-view="live"]{background:var(--paper,#fdf6e3)!important}.daily-live-stage{visibility:hidden!important}';document.head.appendChild(s);window.__mb86CoverMutation=1;}""")


def live_flow(browser, base: str, card_id: str | None = None, *, pace: str | None = None,
              early: bool = False, shots: Path | None = None, label: str = "360x800") -> dict:
    w, h = (360, 800) if label == "360x800" else tuple(int(x) for x in label.split("x"))
    mobile = w < 768
    seed = live_flow.seed
    ctx, pg = new_page(browser, w, h, mobile, seed)
    out = {"label": label, "stages": {}, "samples": [], "shots": [], "errors": []}
    try:
        seeded_goto(pg, qurl(base, mode="daily", daily=None, livepace=pace or ("fast" if label != "360x800" else "std")))
        if MUTATE == "cover":
            set_cover(pg)
        for act in ("morning", "cards", "running", "evening"):
            pass
        d, _ = snap(pg, shots / f"{label}-morning.png" if shots else None)
        out["stages"]["morning"] = d
        out["card_id_for_run"] = card_id
        tap_sel(pg, '[data-flow-cta="to-cards"]', mobile)
        wait_act(pg, "cards")
        pg.wait_for_timeout(180)
        if MUTATE == "cover":
            set_cover(pg)
        d, _ = snap(pg, shots / f"{label}-cards.png" if shots else None)
        out["stages"]["cards"] = d
        cards = [c["id"] for c in d["cards"] if c["id"]]
        cid = card_id if card_id in cards else cards[0]
        out["card_id"] = cid
        if shots:
            out["shots"] += [f"{label}-morning.png", f"{label}-cards.png"]
        t0 = time.monotonic()
        tap_sel(pg, f'button[data-card-id="{cid}"]', mobile)
        if MUTATE == "instant":
            # 消融：拍牌即落晚报（公开的收市按钮，0 秒完成）——只用于红样。
            pg.wait_for_function("()=>{const b=document.querySelector('[data-live-close]');if(b){b.click();return true}return !!document.querySelector('[data-flow-stat=\"revenue\"]')}", timeout=5000)
        pg.wait_for_selector('[data-flow-live="1"]', timeout=6000)
        if MUTATE == "cover":
            set_cover(pg)
        pg.wait_for_timeout(100)
        early_d, _ = snap(pg, None)
        out["running_early"] = early_d
        out["stages"]["running"] = early_d
        saw_pos = False
        shot_mid = False
        while True:
            st = pg.evaluate(LIVE_JS)
            dt = time.monotonic() - t0
            out["samples"].append({"t": round(dt, 3), **(st or {})})
            if st and st["act"] == "evening":
                out["elapsed"] = dt
                break
            if dt > 58:
                raise TimeoutError("live run >58s " + label)
            if st and st["served"].isdigit() and int(st["served"]) > 0:
                saw_pos = True
                if not shot_mid:
                    if MUTATE == "cover":
                        set_cover(pg)
                    # 瓶前一瞬的营业中段：截图和读数都取这一刻。
                    d, _ = snap(pg, shots / f"{label}-running.png" if shots else None)
                    out["stages"]["running"] = d
                    shot_mid = True
                    if shots:
                        out["shots"].append(f"{label}-running.png")
                        if early:
                            # stage snapshot is complete; close immediately below after the screenshot.
                            pass
                    if early and MUTATE != "instant":
                        tclose = time.monotonic()
                        tap_sel(pg, "[data-live-close]", mobile)
                        pg.wait_for_function("()=>document.querySelector('[data-flow=\"daily\"]')?.dataset.act==='evening'", timeout=3000)
                        out["earlyElapsed"] = time.monotonic() - tclose
                        out["closedAt"] = dt
                        pg.wait_for_timeout(180)
                        break
            pg.wait_for_timeout(75)
        if MUTATE == "cover":
            set_cover(pg)
        pg.wait_for_timeout(180)
        d, _ = snap(pg, shots / f"{label}-evening.png" if shots else None)
        out["stages"]["evening"] = d
        if shots:
            out["shots"].append(f"{label}-evening.png")
        out["saw_zero"] = any(s.get("served") == "0" for s in out["samples"])
        out["saw_positive"] = saw_pos or any(s.get("served", "").isdigit() and int(s.get("served")) > 0 for s in out["samples"])
        out["clocks"] = sorted(set(s.get("clock", "") for s in out["samples"] if s.get("clock")))
        return out
    except Exception as e:
        out["error"] = type(e).__name__ + ": " + str(e)
        out["page_errors_snapshot"] = list(PAGE_ERRORS)
        return out
    finally:
        ctx.close()


def box_flow(browser, base: str, seed: dict, cid: str) -> dict:
    ctx, pg = new_page(browser, 360, 800, True, seed)
    out = {"label": "box"}
    try:
        seeded_goto(pg, qurl(base, mode="daily", daily="box", runspeed=None, livepace=None))
        tap_sel(pg, '[data-flow-cta="to-cards"]', True)
        wait_act(pg, "cards")
        t0 = time.monotonic()
        tap_sel(pg, f'button[data-card-id="{cid}"]', True)
        wait_act(pg, "running")
        out["running"] = pg.evaluate("()=>({paper:document.querySelectorAll('.daily-running').length,fire:!!document.querySelector('[data-flow-fire]'),flowLive:document.querySelector('[data-flow=\"daily\"]')?.dataset.flowLive||'',running:document.querySelector('.daily-running')?.innerText.slice(0,180)||''})")
        pg.wait_for_function("()=>document.querySelector('[data-flow=\"daily\"]')?.dataset.act==='evening'", timeout=18000)
        out["elapsed"] = time.monotonic() - t0
        out["stats"] = pg.evaluate("()=>Object.fromEntries(['revenue','served','cash','score'].map(k=>[k,document.querySelector('[data-flow-stat=\"'+k+'\"]')?.textContent.trim()||'']))")
        return out
    except Exception as e:
        out["error"] = type(e).__name__ + ": " + str(e)
        return out
    finally:
        ctx.close()


def first_paint(browser, url: str) -> dict:
    ctx, pg = new_page(browser, 360, 800, True, live_flow.seed)
    out = {"label": "first_paint"}
    deferred = []
    cdp = ctx.new_cdp_session(pg)
    def paused(ev):
        rid = ev["requestId"]
        u = ev["request"]["url"]
        if re.search(r"/assets/(world|phaser)-[^/]+\.js", u):
            deferred.append((rid, u))
        else:
            try:
                cdp.send("Fetch.continueRequest", {"requestId": rid})
            except Exception:
                pass
    cdp.on("Fetch.requestPaused", paused)
    cdp.send("Fetch.enable", {"patterns": [{"urlPattern": "*", "requestStage": "Request"}]})
    t0 = time.monotonic()
    try:
        pg.goto(qurl(url, mode="daily", livepace="fast"), wait_until="commit", timeout=15000)
        pg.wait_for_selector('[data-flow-cta="to-cards"]', state="visible", timeout=7000)
        out["morningMs"] = round((time.monotonic() - t0) * 1000, 1)
        out["morningText"] = pg.locator("[data-flow-greet]").inner_text(timeout=2000)
        # 在店景脚本仍被扣押时，晨报主 CTA 已能响应真实触摸。
        tap_sel(pg, '[data-flow-cta="to-cards"]', True)
        wait_act(pg, "cards", timeout=3000)
        out["cardsWhileBlocked"] = True
        out["blocked"] = [u.rsplit("/", 1)[-1] for _, u in deferred]
        wait_ms = 1550 - (time.monotonic() - t0) * 1000
        if wait_ms > 0:
            pg.wait_for_timeout(wait_ms)
        out["heldMs"] = round((time.monotonic() - t0) * 1000, 1)
    finally:
        for rid, _ in deferred:
            try:
                cdp.send("Fetch.continueRequest", {"requestId": rid})
            except Exception:
                pass
        try:
            cdp.send("Fetch.disable")
        except Exception:
            pass
    try:
        pg.wait_for_selector("#game canvas", timeout=20000)
        pg.wait_for_timeout(700)
        out["deferredCount"] = len(deferred)
        tap_sel(pg, "button[data-card-id]", True)
        pg.wait_for_selector('[data-flow-live="1"]', timeout=8000)
        pg.wait_for_timeout(1800)
        d, png = snap(pg, None)
        out["liveCanvas"] = d["canvas"]
        if MUTATE != "instant":
            tap_sel(pg, "[data-live-close]", True)
            pg.wait_for_function("()=>document.querySelector('[data-flow=\"daily\"]')?.dataset.act==='evening'", timeout=4000)
        out["releasedOk"] = True
    except Exception as e:
        out["releasedError"] = type(e).__name__ + ": " + str(e)
    finally:
        ctx.close()
    return out


def classic_check(browser, base: str, seed: dict) -> dict:
    ctx, pg = new_page(browser, 1440, 900, False, seed)
    out = {}
    try:
        pg.goto(qurl(base, mode="classic", daily=None, livepace=None), wait_until="load", timeout=30000)
        pg.wait_for_selector("[data-openpill]", timeout=18000)
        pg.wait_for_timeout(500)
        out = pg.evaluate("()=>({openpill:!!document.querySelector('[data-openpill]'),cook:!!document.querySelector('#cook'),flows:document.querySelectorAll('[data-flow]').length,hud:!!document.querySelector('#hud'),canvas:!!document.querySelector('#game canvas')})")
        return out
    except Exception as e:
        out["error"] = type(e).__name__ + ": " + str(e)
        return out
    finally:
        ctx.close()


def git(*args: str) -> str:
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.stdout.strip()


def main() -> int:
    global MUTATE
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--mutate", choices=["cover", "instant"], default="")
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    MUTATE = args.mutate
    probe_watchdog.arm("mb86")
    EVID.mkdir(parents=True, exist_ok=True)
    results = []
    data = {"url": args.url, "mutate": MUTATE, "runs": {}, "mutations": {}}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        # 全新存档起一局标准速度，保留晨报时的 localStorage 供同牌同日对账。
        ctx, pg = new_page(browser, 360, 800, True)
        enter_daily(pg, qurl(args.url, mode="daily", daily=None, livepace=None), True)
        pg.wait_for_selector("#game canvas", timeout=15000)
        pg.wait_for_timeout(550)
        live_flow.seed = pg.evaluate("()=>Object.fromEntries(Object.keys(localStorage).map(k=>[k,localStorage.getItem(k)]))")
        # 标准臂直接续用已过完 setup 的这一页，时间是真实拍牌到晚报。
        # 先把晨报读一遍，再复用 live_flow 的种子路径会丢失已有页面；因此关掉并用完整 seed 重入。
        ctx.close()
        std = live_flow(browser, args.url, None, pace="std", early=False, shots=EVID, label="360x800")
        data["runs"]["std"] = std
        add(results, "a_world_visible", not std.get("error"), f"std timing/error={std.get('error','none')} elapsed={round(std.get('elapsed',-1),2)}s")
        for act in ("morning", "cards", "running", "evening"):
            d = std.get("stages", {}).get(act, {})
            c = d.get("canvas", {})
            minvis = 420 if act == "running" else 240  # 营业 420px；其余三幕 ≥屏高 30%=240px
            add(results, "a_world_visible", not c.get("missing") and c.get("visibleHeight", 0) >= minvis and c.get("colors", 0) >= 4,
                f"std/{act} canvasVisibleHeight={c.get('visibleHeight')}px need>={minvis} nonSolidColors={c.get('colors')} rect={c.get('rect')} hits={c.get('hits')}")
        add(results, "a_world_visible", std.get("saved", {}).get("act") == "evening" or std.get("stages", {}).get("evening", {}).get("saved", {}).get("act") == "evening",
            f"std evening saved.act={std.get('stages',{}).get('evening',{}).get('saved',{}).get('act')}")
        # 标准 / 快速正常到晚报；用同一 seed 同一张牌。
        cid = std.get("card_id", "")
        fast = live_flow(browser, args.url, cid, pace="fast", early=False, shots=None, label="360x800")
        data["runs"]["fast"] = fast
        et, ef = std.get("elapsed", 0), fast.get("elapsed", 0)
        add(results, "b_shop_seconds", not std.get("error") and 35 <= et <= 52,
            f"std elapsed={et:.2f}s expected35..52 (snapshot samples={len(std.get('samples',[]))})")
        add(results, "b_shop_seconds", not fast.get("error") and 21 <= ef <= 32,
            f"fast elapsed={ef:.2f}s expected≈25 within21..32")
        # 收市：营业中真点按钮，<=2秒落晚报，same seed/card stats equal。
        early = live_flow(browser, args.url, cid, pace="fast", early=True, shots=None, label="360x800")
        data["runs"]["early"] = early
        add(results, "e_close_early", not early.get("error") and early.get("earlyElapsed", 99) <= 2 and early.get("closedAt", 99) < 15,
            f"close→late报={early.get('earlyElapsed')}s closedAt={early.get('closedAt')}s error={early.get('error','none')}")
        sfast = fast.get("stages", {}).get("evening", {}).get("stats", {})
        searly = early.get("stages", {}).get("evening", {}).get("stats", {})
        add(results, "e_close_early", sfast == searly and all(searly.values()), f"fast stats={sfast} early stats={searly}")
        # 旧纸盒同 seed 同牌对账，约9s。
        box = box_flow(browser, args.url, live_flow.seed, cid)
        data["runs"]["box"] = box
        sstd = std.get("stages", {}).get("evening", {}).get("stats", {})
        sbox = box.get("stats", {})
        add(results, "d_zero_intervention", sstd == sfast == sbox and all(sstd.values()),
            f"std={sstd} fast={sfast} box={sbox} sameCard={cid} boxElapsed={box.get('elapsed')}")
        add(results, "i_classic_untouched", not box.get("error") and 7.5 <= box.get("elapsed", 0) <= 12.5 and box.get("running", {}).get("paper", 0) == 1 and box.get("running", {}).get("fire") and box.get("running", {}).get("flowLive") == "",
            f"box elapsed={box.get('elapsed')} running={box.get('running')} error={box.get('error','none')}")
        # live 真在跑：不复用纸盒、顶条先0后>0、时钟前进。
        for tag, rr in (("std", std), ("fast", fast), ("early", early)):
            early_rec = rr.get("running_early", {})
            add(results, "c_live_running", early_rec.get("flowLive") == "1" and early_rec.get("live", {}).get("paper") == 0 and early_rec.get("live", {}).get("fire") == 0,
                f"{tag} early root.flowLive={early_rec.get('flowLive')} paper={early_rec.get('live',{}).get('paper')} fire={early_rec.get('live',{}).get('fire')} served={early_rec.get('live',{}).get('served')}")
        add(results, "c_live_running", std.get("saw_zero") and std.get("saw_positive") and len(std.get("clocks", [])) >= 3,
            f"std topbar served0={std.get('saw_zero')} thenPositive={std.get('saw_positive')} clocks={std.get('clocks')} samples={len(std.get('samples',[]))}")
        rd = std.get("stages", {}).get("running", {})
        lv = rd.get("live", {})
        add(results, "c_live_running", all([lv.get("day", "").startswith("第"), lv.get("clock"), lv.get("served", "").isdigit(), "今日营收" in lv.get("revenue", ""), lv.get("close"), bool(lv.get("pace"))]),
            f"top={lv}")
        # f 营业克制。
        ctl = [c for c in rd.get("controls", []) if not c.get("disabled")]
        add(results, "f_controls", 2 <= len(ctl) <= 3 and all(c["touch"] and c["hit"] and c["inside"] and not c["selfClip"] for c in ctl),
            "running controls=" + str([(c["text"], c["rect"]["w"], c["rect"]["h"], c["hit"]) for c in ctl]))
        add(results, "f_controls", len(rd.get("texts", [])) <= 45 and len(ctl) <= 10,
            f"running visibleTextNodes={len(rd.get('texts',[]))}<=45 clickable={len(ctl)}<=10")
        # g/h 五视口四幕。360×800 用标准实跑；其余快速到营业中段后提前收市。
        views = {"360x800": std}
        for label in ("375x667", "390x844", "430x932", "1440x900"):
            views[label] = live_flow(browser, args.url, cid, pace="fast", early=True, shots=EVID, label=label)
        data["runs"]["views"] = {k: {kk: vv for kk, vv in v.items() if kk in ("label","elapsed","earlyElapsed","error","saw_zero","saw_positive","shots")} for k, v in views.items()}
        for label, r in views.items():
            if r.get("error"):
                add(results, "g_viewports", False, f"{label} {r['error']} shots={r.get('shots',[])}")
                continue
            for act in ("morning", "cards", "running", "evening"):
                d = r.get("stages", {}).get(act)
                if not d:
                    add(results, "g_viewports", False, f"{label}/{act} missing snapshot")
                    continue
                layout(results, "g_viewports", f"{label}/{act}", d, label != "1440x900")
            c = r.get("stages", {}).get("running", {}).get("canvas", {})
            need = 630 if label == "1440x900" else 420
            add(results, "g_viewports", c.get("visibleHeight", 0) >= need and c.get("colors", 0) >= 4,
                f"{label}/running worldVisibleHeight={c.get('visibleHeight')}px need>={need} colors={c.get('colors')} stage={r.get('stages',{}).get('running',{}).get('live',{}).get('stage')}")
        # h 旧钩子四幕；375×667 长晨报按钮全部在视口内。
        for label, r in views.items():
            m = r.get("stages", {}).get("morning", {})
            c = r.get("stages", {}).get("cards", {})
            e = r.get("stages", {}).get("evening", {})
            hk = m.get("hooks", {})
            carbs = c.get("cards", [])
            okm = bool(m.get("greet")) and len(m.get("brief", [])) == 3 and all(m.get(k, "") for k in ("greet", "market")) and all(hk.get(k) for k in ("toCards", "rename", "dialect", "effort"))
            okc = len(carbs) == 3 and all(all(x.get(k) for k in ("name", "do", "stake", "why")) for x in carbs) and hk.get("backMorning") is not None
            c_hk = c.get("hooks", {})
            eh = e.get("hooks", {})
            oke = bool(e.get("best")) and bool(e.get("hook")) and all(eh.get(k) for k in ("nextDay", "best", "hook"))
            add(results, "h_acts_hooks", okm and okc and oke and bool(c_hk.get("backMorning")),
                f"{label} morning={okm} cards3x4={okc} backMorning={c_hk.get('backMorning')} evening={oke} market={m.get('market','')[:28]!r} best={e.get('best','')[:24]!r} hook={e.get('hook','')[:24]!r}")
        yr = views.get("375x667", {})
        ym = yr.get("stages", {}).get("morning", {})
        yct = [c for c in ym.get("controls", []) if not c.get("disabled") and (c["text"] in ("看今天的牌",) or "老手艺" in c["text"] or "自己看店" in c["text"])]
        add(results, "h_acts_hooks", not yr.get("error") and len(yct) >= 2 and all(c["inside"] and c["hit"] and c["touch"] for c in yct),
            "375x667 long morning CTA/link bounds=" + str([(c["text"], c["inside"], c["hit"], c["rect"]) for c in yct]))

        # i classic：同一个 prep 存档，旧 HUD 与 #cook 仍在，绝不挂日循环壳。
        classic = classic_check(browser, args.url, live_flow.seed)
        data["runs"]["classic"] = classic
        add(results, "i_classic_untouched", classic.get("openpill") and classic.get("cook") and classic.get("flows") == 0 and classic.get("canvas") and not classic.get("error"),
            f"classic query={classic}")
        # j 首屏：扣押真实 world/phaser chunk，晨报先出且能点；放行后 live 仍显示真店景。
        fp = first_paint(browser, args.url)
        data["runs"]["first_paint"] = fp
        add(results, "j_first_paint", not fp.get("error") and bool(fp.get("morningText")) and fp.get("cardsWhileBlocked") and fp.get("deferredCount", 0) >= 1 and fp.get("heldMs", 0) >= 1450,
            f"first text={fp.get('morningMs')}ms held={fp.get('heldMs')}ms blocked={fp.get('blocked')} morning={fp.get('morningText','')[:24]!r} cardsWhileBlocked={fp.get('cardsWhileBlocked')} err={fp.get('error','none')}/{fp.get('releasedError','')}")
        add(results, "j_first_paint", fp.get("releasedOk") and fp.get("liveCanvas", {}).get("visibleHeight", 0) >= 420 and fp.get("liveCanvas", {}).get("colors", 0) >= 4,
            f"after release canvas={fp.get('liveCanvas')} releasedOk={fp.get('releasedOk')} err={fp.get('releasedError','none')}")
        # 改包增量：本批 dist vs 钉盘的合并前主线口径（gzip level9 同口径）。
        bundle = {}
        try:
            candidates = list((GAME / "dist" / "assets").glob("index-*.js"))
            if len(candidates) != 1:
                raise ValueError(f"expected one main index-*.js, got {[p.name for p in candidates]}")
            nowjs = candidates[0]
            baseline = load_bundle_baseline()
            import gzip
            bundle = {
                "beforeGzip": baseline["beforeGzip"],
                "afterGzip": len(gzip.compress(nowjs.read_bytes(), compresslevel=9, mtime=0)),
                "file": nowjs.name,
                "baselineFile": baseline.get("measureFile", ""),
                "baselineCommit": baseline.get("tree", ""),
                "baselineSource": baseline.get("source", ""),
            }
            bundle["delta"] = bundle["afterGzip"] - bundle["beforeGzip"]
        except Exception as ex:
            bundle["error"] = str(ex)
        data["bundle"] = bundle
        add(results, "j_first_paint", bundle_delta_ok(bundle),
            f"initial main JS gzip pinned baseline→after={bundle.get('beforeGzip')}→{bundle.get('afterGzip')} delta={bundle.get('delta')}B (limits {BUNDLE_BASELINE_FLOOR}..{BUNDLE_BASELINE_CEILING}B) file={bundle.get('file')} baselineFile={bundle.get('baselineFile','')} baselineCommit={bundle.get('baselineCommit','')} err={bundle.get('error','')}")
        # k 页面真异常/真 console.error。
        add(results, "k_console", not PAGE_ERRORS and not CONSOLE_ERRORS, f"page_errors={PAGE_ERRORS} console_errors={CONSOLE_ERRORS} allowed_local_api_noise={len(CONSOLE_ALLOWED)}")
        browser.close()
    # z 范围/路径与 sim 零 diff。
    changed = [x for x in git("diff", "--name-only", START, "--").splitlines() if x]
    changed += [x for x in git("ls-files", "--others", "--exclude-standard").splitlines() if x]
    allowed = [
        r"^game/src/flow/(runDay|shell)\.(ts|css)$", r"^game/src/flow/liveDay\.ts$",
        r"^game/src/main\.ts$", r"^game/src/render/world\.ts$", r"^game/index\.html$",
        r"^game/tools/mb86\.test\.ts$", r"^tools/gate/mb86_probe\.py$",
        r"^tools/gate/mb86_bundle_baseline\.json$",
        r"^game/data/evidence/mb86-2026-12-23/", r"^docs/批MB86-开灯-2026-12-23\.md$",
        r"^game/src/ui/fonts/fusion-pixel-12px-proportional-sc\.",
        *LATER_BATCH_PRODUCT_SURFACES, *LATER_BATCH_TOOL_ARTIFACTS,
    ]
    bad = [x for x in changed if not allowed_tree_change(x, tuple(allowed))]
    simdiff = git("diff", START, "--", "game/src/sim")
    data.update({"changed": changed, "bad_paths": bad, "sim_diff_empty": simdiff == "", "results": results})
    add(results, "z_tree_assert", not bad and simdiff == "", f"start={START} changed={len(changed)} bad={bad} simDiffEmpty={simdiff == ''}")
    total = len(results)
    passed = sum(1 for r in results if r["ok"])
    data.update({"passed": passed, "total": total})
    red = [r for r in results if not r["ok"]]
    if MUTATE:
        (EVID / f"mb86-mutate-{MUTATE}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        lines = [f"ABLATION {MUTATE} RED-EXPECTED controls in browser runtime only; product source untouched",
                 f"PASS {passed}/{total}; red={len(red)}"] + [f"RED {r['name']} | {r['msg']}" for r in red]
        (EVID / f"mb86-mutate-{MUTATE}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    else:
        outp = Path(args.out) if args.out else EVID / "mb86-probe.json"
        outp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"ALL PASS {passed}/{total}" if not red else f"FAILED {len(red)}/{total}", flush=True)
    print(f"RESULT passed={passed} total={total} mutate={MUTATE or 'none'}", flush=True)
    if MUTATE:
        okreq = (MUTATE == "cover" and any(r["name"] == "a_world_visible" and not r["ok"] for r in red)) or (MUTATE == "instant" and any(r["name"] in ("b_shop_seconds", "c_live_running") and not r["ok"] for r in red))
        return 1 if okreq else 2
    return 0 if not red else 1


if __name__ == "__main__":
    raise SystemExit(main())
