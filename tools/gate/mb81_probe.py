# -*- coding: utf-8 -*-
"""批 MB81′ · 日循环壳探针（方案 A 批 1/5）。

实开浏览器走 `?mode=daily&daily=box`（MB86′ 后钉住旧手作盒，不随默认 live 改线）：
晨报 -> 选牌 -> 自动开档 -> 晚报 -> 次日；
四幕逐档量文案、命中、44px 地板、字号 ≥12、文字不裁、无横溢；另验
classic 双入口、立即刷新离线续跑到晚报、旧 sim 零改动与改动白名单。
默认取 preview 4250；`--mutate auto|skipfire` 临时改 shell.ts，红成立 exit 1，
红样写 `game/data/evidence/mb81-2026-12-21/mutate-red-*.txt`，finally 还原字节。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import traceback
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
EVID = GAME / "data" / "evidence" / "mb81-2026-12-21"
SHELL_TS = GAME / "src" / "flow" / "shell.ts"
sys.path.insert(0, str(HERE))
import probe_watchdog  # noqa: E402

DEFAULT_URL = "http://localhost:4250/"
RUN_MS = 9000
SPEED = 900
MOBILE = [(360, 800), (375, 667), (390, 844)]
DESKTOP = [(1440, 900)]
ROWS: list[dict] = []
CHECKS: dict[str, list[tuple[str, bool]]] = {}
METRICS: dict[str, dict] = {}
PAGE_ERRORS: list[str] = []
CONSOLE_ERRORS: list[str] = []
CONSOLE_ALLOWED: list[str] = []
EMOJI_RE = re.compile("[\U0001f000-\U0001faff]")
ORDER = [
    "a_entry_daily", "b_legacy_classic", "c_morning", "d_cards", "e_pick_runs",
    "f_auto_evening", "g_evening_copy", "h_next_day", "i_offline_resume",
    "j_tap_font_overflow", "k_desktop", "l_console", "m_tree",
]


def add(name: str, ok: bool, detail: str) -> None:
    CHECKS.setdefault(name, []).append((detail, bool(ok)))


def flush_checks() -> bool:
    all_ok = True
    for name in ORDER:
        if name in ("l_console", "m_tree"):
            continue
        items = CHECKS.get(name, [])
        bad = [d for d, ok in items if not ok]
        ok = bool(items) and not bad
        detail = f"{len(items)}/{len(items)} ok" if ok else f"red {len(bad)}/{len(items)}: " + " | ".join(bad)[:900]
        ROWS.append({"name": name, "ok": ok, "detail": detail})
        print(("PASS " if ok else "FAIL ") + name + " · " + detail, flush=True)
        all_ok = all_ok and ok
    return all_ok


def url_with(base: str, **updates: str) -> str:
    u = urlsplit(base if base.endswith("/") else base + "/")
    q = dict(parse_qsl(u.query, keep_blank_values=True))
    for k, v in updates.items():
        if v == "":
            q.pop(k, None)
        else:
            q[k] = v
    return urlunsplit((u.scheme, u.netloc, u.path, urlencode(q), u.fragment))


def track(pg) -> None:
    def on_err(err) -> None:
        PAGE_ERRORS.append(str(err))
    def on_console(msg) -> None:
        if msg.type != "error":
            return
        loc = ""
        try:
            loc = str(msg.location.get("url") or "")
        except Exception:
            pass
        text = msg.text
        if "/laoyou-api/" in loc or "/laoyou-api/" in text:
            CONSOLE_ALLOWED.append((loc + " " + text)[:300])
        else:
            CONSOLE_ERRORS.append((loc + " " + text)[:500])
    pg.on("pageerror", on_err)
    pg.on("console", on_console)


def new_page(browser, w: int, h: int, mobile: bool):
    ctx = browser.new_context(
        viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile, device_scale_factor=1,
        locale="zh-CN",
    )
    pg = ctx.new_page()
    track(pg)
    return ctx, pg


def js_click(pg, sel: str) -> bool:
    return bool(pg.evaluate("(s)=>{const e=document.querySelector(s); if(!e)return false; e.click(); return true;}", sel))


def tap_sel(pg, sel: str, mobile: bool) -> tuple[float, float]:
    el = pg.locator(sel).first
    el.wait_for(state="visible", timeout=8000)
    box = el.bounding_box(timeout=5000)
    if not box:
        raise RuntimeError("no box " + sel)
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    if mobile:
        pg.touchscreen.tap(x, y)
    else:
        pg.mouse.click(x, y)
    return x, y


def wait_act(pg, act: str, timeout: int = 8000) -> None:
    pg.wait_for_function(
        "(a)=>{const r=document.querySelector('[data-flow=\"daily\"]');return !!r&&r.dataset.act===a&&!!document.querySelector('[data-flow-act=\"'+a+'\"]')}",
        arg=act, timeout=timeout,
    )


def enter_daily(pg, url: str, mobile: bool) -> None:
    pg.goto(url, wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    js_click(pg, '[data-site="alley"]')
    pg.wait_for_timeout(220)
    js_click(pg, "[data-chips] .chip")
    pg.wait_for_timeout(220)
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=10000)
    tap_sel(pg, "[data-open]", mobile)
    pg.wait_for_selector('[data-flow="daily"]', timeout=15000)
    wait_act(pg, "morning")
    pg.wait_for_timeout(250)


SNAP_JS = r"""
() => {
  const root = document.querySelector('[data-flow="daily"]');
  const vis = (e) => {
    if (!e) return false;
    const c = getComputedStyle(e), r = e.getBoundingClientRect();
    return c.display !== 'none' && c.visibility !== 'hidden' && +c.opacity > 0.05 && r.width > 0 && r.height > 0;
  };
  const R = (e) => { const r = e.getBoundingClientRect(); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),top:+r.top.toFixed(1),bottom:+r.bottom.toFixed(1),right:+r.right.toFixed(1)}; };
  const T = (e, s) => { const x = e && e.querySelector(s); return x ? (x.innerText || x.textContent || '').trim() : ''; };
  if (!root) return {missing:true};
  const act = root.dataset.act || '';
  const ctrls = Array.from(root.querySelectorAll('button,a[href],[role="button"],input,select,textarea')).filter(vis).map((e) => {
    const r = R(e), cx = r.x + r.w / 2, cy = r.y + r.h / 2;
    const hit = document.elementFromPoint(cx, cy);
    return {text:(e.innerText || e.value || '').trim().replace(/\s+/g,' ').slice(0,42), act:e.dataset.act || null, w:+r.w.toFixed(1), h:+r.h.toFixed(1), x:r.x, y:r.y, disabled:!!e.disabled, hit:!!hit && (hit === e || e.contains(hit)), font:parseFloat(getComputedStyle(e).fontSize), primary:e.classList.contains('daily-primary')};
  });
  let minFont = 999;
  for (const e of Array.from(root.querySelectorAll('*')).filter(vis)) {
    if (Array.from(e.childNodes).some((n) => n.nodeType === 3 && (n.textContent || '').trim())) {
      minFont = Math.min(minFont, parseFloat(getComputedStyle(e).fontSize));
    }
  }
  const slotSel = '[data-flow-greet],[data-flow-brief],[data-card-name],[data-card-do],[data-card-stake],[data-card-why],[data-flow-headline],[data-flow-body],[data-flow-best],[data-flow-hook],.daily-stats span,.daily-stat b,.daily-run-note';
  const clipped = [];
  for (const e of Array.from(root.querySelectorAll(slotSel)).filter(vis)) {
    if (e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1) clipped.push((e.innerText || '').trim().slice(0,20));
    const r = e.getBoundingClientRect();
    if (r.top < -1 || r.left < -1 || r.right > innerWidth + 1 || r.bottom > innerHeight + 1) clipped.push('outside:' + (e.innerText || '').trim().slice(0,16));
  }
  const cards = Array.from(root.querySelectorAll('button[data-card-id]')).filter(vis).map((b) => ({
    id:b.dataset.cardId, name:(b.querySelector('[data-card-name]')?.innerText || '').trim(), do:(b.querySelector('[data-card-do]')?.innerText || '').trim(), stake:(b.querySelector('[data-card-stake]')?.innerText || '').trim(), why:(b.querySelector('[data-card-why]')?.innerText || '').trim(), selOk:[...b.querySelectorAll('[data-card-name],[data-card-do],[data-card-stake],[data-card-why]')].every(vis), rect:R(b)
  }));
  const stats = {};
  for (const e of Array.from(root.querySelectorAll('[data-flow-stat]')).filter(vis)) stats[e.dataset.flowStat] = (e.innerText || '').trim();
  let saved = null;
  try { saved = JSON.parse(localStorage.getItem('laoyou.daily.v1') || 'null'); } catch (_) {}
  let state = null;
  try { const s = window.__laoyou && window.__laoyou.state; if (s) state = {day:s.day, phase:s.phase, cash:+s.cash.toFixed(2), finished:s.finished, months:s.months?.length ?? null}; } catch (_) {}
  const allSel = (s) => Array.from(document.querySelectorAll(s));
  return {
    root:{act,day:root.dataset.day || '', rect:R(root), sw:root.scrollWidth, cw:root.clientWidth, sh:root.scrollHeight, ch:root.clientHeight},
    viewport:{w:innerWidth,h:innerHeight,docSW:document.documentElement.scrollWidth,bodySW:document.body.scrollWidth,kids:Array.from(document.body.children).filter(vis).map((e)=>({tag:e.tagName,id:e.id,cls:e.className,left:Math.round(e.getBoundingClientRect().left),right:Math.round(e.getBoundingClientRect().right),w:Math.round(e.getBoundingClientRect().width),sw:e.scrollWidth,cw:e.clientWidth,display:getComputedStyle(e).display,position:getComputedStyle(e).position})).filter((o)=>o.right>innerWidth+1||o.left<-1||o.sw>o.cw+1)},
    active:!!document.querySelector('[data-flow-act="' + act + '"]') && vis(document.querySelector('[data-flow-act="' + act + '"]')),
    controls:ctrls, minFont, clipped, cards, stats,
    greet:T(root,'[data-ai-voice="morning-greet"] [data-flow-greet]'),
    greetWho:T(root,'.daily-morning .daily-who'), brief:Array.from(root.querySelectorAll('.daily-morning [data-flow-brief]')).filter(vis).map((e)=>(e.innerText||'').trim()),
    briefVoice:(()=>{const e=root.querySelector('[data-ai-voice="morning-brief"]');return !!e&&vis(e)&&e.getAttribute('data-ai-local')==='1'})(),
    greetVoice:(()=>{const e=root.querySelector('[data-ai-voice="morning-greet"]');return !!e&&vis(e)&&e.getAttribute('data-ai-local')==='1'})(),
    served:T(root,'[data-flow-served]'), hint:(root.innerText||'').includes('不用点也会开完'), fire:(()=>{const e=root.querySelector('[data-flow-fire]');return e?{text:(e.innerText||'').trim(),disabled:!!e.disabled,vis:vis(e)}:null})(),
    progress:root.querySelector('[data-flow-progress]')?.getAttribute('aria-valuenow') || null,
    headline:T(root,'[data-ai-voice="evening-headline"] [data-flow-headline]'), body:T(root,'[data-flow-body]'), best:T(root,'[data-flow-best]'), hook:T(root,'[data-flow-hook]'),
    aiName:(root.innerText||'').includes('阿莫'),
    old:{openpill:allSel('[data-openpill]').length, topbar:allSel('#topbar').length, cook:allSel('#cook').length, right:allSel('#right').length, tray:allSel('#tray').length, bottombar:allSel('#bottombar').length, guide:allSel('.guide').length, guiderestore:allSel('.guiderestore').length},
    flowCount:allSel('[data-flow]').length, saved, state
  };
}
"""


def snap(pg) -> dict:
    return pg.evaluate(SNAP_JS)


def png(pg, name: str) -> None:
    pg.screenshot(path=str(EVID / f"{name}.png"), full_page=False)


def controls_ok(d: dict, need_all: bool = True) -> tuple[bool, list[str]]:
    bad: list[str] = []
    cs = d.get("controls", [])
    if not cs:
        bad.append("no-controls")
    for c in cs:
        if c["w"] < 43.95 or c["h"] < 43.95:
            bad.append(f"small {c['text'][:14]} {c['w']}x{c['h']}")
        if c["font"] < 11.95:
            bad.append(f"font {c['font']} {c['text'][:12]}")
        if not c["hit"]:
            bad.append("miss " + c["text"][:16])
        if c.get("x", 0) < -0.5 or c.get("y", 0) < -0.5 or c.get("x", 0) + c["w"] > d["viewport"]["w"] + 0.5 or c.get("y", 0) + c["h"] > d["viewport"]["h"] + 0.5:
            bad.append("offscreen " + c["text"][:16])
    if d.get("minFont", 0) < 11.95:
        bad.append(f"minFont {d.get('minFont')}")
    if d.get("clipped"):
        bad.append("clipped " + ",".join(d["clipped"][:4]))
    if d["viewport"]["docSW"] > d["viewport"]["w"] + 1:
        bad.append(f"doc overflow docSW={d['viewport']['docSW']} w={d['viewport']['w']}")
    if d["root"]["sw"] > d["root"]["cw"] + 1:
        bad.append(f"root overflow {d['root']['sw']}/{d['root']['cw']}")
    return not bad, bad


def flow_one(browser, base: str, w: int, h: int, mobile: bool) -> tuple[dict, dict]:
    label = f"{w}x{h}"
    daily = url_with(base, mode="daily", runspeed=str(SPEED), daily="box")
    ctx, pg = new_page(browser, w, h, mobile)
    try:
        enter_daily(pg, daily, mobile)
        sm = snap(pg)
        png(pg, f"{label}-morning")
        a_ok = (not sm.get("missing") and sm["root"]["act"] == "morning" and sm["active"] and
                all(sm["old"].get(k, 0) == 0 for k in ("openpill", "topbar", "cook", "right", "tray", "bottombar", "guide", "guiderestore")) and sm["flowCount"] == 1)
        add("a_entry_daily", a_ok, label + " " + json.dumps({"old": sm.get("old"), "flow": sm.get("flowCount")}, ensure_ascii=False))
        c_bad = []
        if not sm.get("greet") or "阿莫" not in sm.get("greetWho", ""): c_bad.append("greet")
        if len(sm.get("brief", [])) != 3 or any(not x for x in sm.get("brief", [])): c_bad.append("brief")
        if not sm.get("greetVoice") or not sm.get("briefVoice"): c_bad.append("local flag")
        cf_ok, cf_bad = controls_ok(sm)
        # MB82′ 起晨报页多一个「店长：阿莫 ✎」改名入口（[data-flow-rename]，无 data-act）；只放行它，其它多出来的控件仍算红
        ctas = [c for c in sm["controls"] if c.get("act") == "flow-to-cards"]
        others = [c for c in sm["controls"] if c.get("act") != "flow-to-cards"]
        stray = [c for c in others if not (c.get("act") is None
                 and (c.get("text") or "").startswith("店长：") and (c.get("text") or "").endswith("✎"))]
        if len(ctas) != 1 or len(ctas) + len(others) != len(sm["controls"]) or stray:
            cf_bad.append("cta")
        if cf_bad: c_bad.extend(cf_bad)
        add("c_morning", not c_bad, label + " " + ",".join(c_bad))
        state0 = sm.get("state") or {}
        day0 = sm["root"]["day"]

        tap_sel(pg, '[data-act="flow-to-cards"]', mobile)
        wait_act(pg, "cards")
        sc = snap(pg)
        png(pg, f"{label}-cards")
        d_bad = []
        cards = sc.get("cards", [])
        if len(cards) != 3: d_bad.append(f"cards={len(cards)}")
        for card in cards:
            for k in ("name", "do", "stake", "why"):
                if not card.get(k): d_bad.append(f"{card.get('id')}:{k}")
            if not card.get("selOk"): d_bad.append(f"{card.get('id')}:slot not vis")
        if sum(1 for x in cards if x["id"] == "open_regular") != 1: d_bad.append("stable card")
        dc_ok, dc_bad = controls_ok(sc)
        if dc_bad: d_bad.extend(dc_bad)
        if len(sc["controls"]) != 4: d_bad.append(f"ctrls={len(sc['controls'])}")
        add("d_cards", not d_bad, label + " " + ",".join(d_bad[:8]))

        pick_id = cards[0]["id"] if cards else "open_regular"
        tap_sel(pg, f'button[data-card-id="{pick_id}"]', mobile)
        wait_act(pg, "running")
        sr = snap(pg)
        png(pg, f"{label}-running")
        e_ok = (sr["active"] and sr["root"]["day"] == day0 and "不用点也会开完" in (sr.get("hint") and "不用点也会开完" or "") and
                (sr.get("fire") or {}).get("vis") is True and "添一把火" in (sr.get("fire") or {}).get("text", "") and
                (sr.get("saved") or {}).get("act") == "running" and (sr.get("saved") or {}).get("planId") == pick_id)
        add("e_pick_runs", e_ok, label + f" act={sr['root']['act']} day={sr['root']['day']} fire={sr.get('fire')}")
        t0 = time.time()
        try:
            wait_act(pg, "evening", timeout=RUN_MS + 4000)
            auto_ok = True
        except Exception:
            auto_ok = False
        elapsed = time.time() - t0
        se = snap(pg)
        png(pg, f"{label}-evening")
        stats = se.get("stats", {})
        nums_ok = set(stats) == {"revenue", "served", "cash", "score"} and all(re.fullmatch(r"-?\d+", v or "") for v in stats.values())
        add("f_auto_evening", auto_ok and se["active"] and elapsed <= (RUN_MS + 4000) / 1000 and nums_ok,
            label + f" elapsed={elapsed:.2f}s act={se['root']['act']} stats={stats}")
        texts = [se.get("headline", ""), se.get("best", ""), se.get("hook", "")]
        # 晚报里店长名也在 .daily-who；这里只验三句非空、无 emoji，名另从整幕文字验
        g_ok = all(texts) and not any(EMOJI_RE.search(x) for x in texts) and bool(se.get("aiName"))
        add("g_evening_copy", g_ok, label + f" headline_len={len(se.get('headline',''))} best_len={len(se.get('best',''))} hook_len={len(se.get('hook',''))} name={se.get('aiName')}")

        day_evening = se["root"]["day"]
        tap_sel(pg, '[data-act="flow-next-day"]', mobile)
        wait_act(pg, "morning")
        sn = snap(pg)
        saved_day = (sn.get("saved") or {}).get("day")
        h_ok = (sn["active"] and int(sn["root"]["day"] or 0) == int(day_evening or 0) + 1 and saved_day == int(sn["root"]["day"]) and
                (sn.get("saved") or {}).get("act") == "morning" and (sn.get("saved") or {}).get("fireUsed") == 0)
        add("h_next_day", h_ok, label + f" {day_evening}->{sn['root']['day']} saved={saved_day}")
        ctrl_ok, bad = controls_ok(sr)
        add("j_tap_font_overflow" if mobile else "k_desktop", ctrl_ok and sr["active"], label + " running " + ",".join(bad))
        cok2, bad2 = controls_ok(sc)
        add("j_tap_font_overflow" if mobile else "k_desktop", cok2 and sc["active"], label + " cards " + ",".join(bad2))
        cok3, bad3 = controls_ok(se)
        add("j_tap_font_overflow" if mobile else "k_desktop", cok3 and se["active"], label + " evening " + ",".join(bad3))
        cok4, bad4 = controls_ok(sn)
        add("j_tap_font_overflow" if mobile else "k_desktop", cok4 and sn["active"], label + " morning2 " + ",".join(bad4))
        metrics = {"morning": sm, "cards": sc, "running": sr, "evening": se, "next": sn}
        return metrics, {"state0": state0, "day0": day0, "pick": pick_id, "stats": stats}
    finally:
        ctx.close()


def legacy_checks(browser, base: str) -> None:
    # MB85' 起无参默认翻到 daily 新壳：classic 查询串仍须回旧 HUD；无参须落新壳（P1392 口径）
    for label, u, want in (("no-param", url_with(base, mode="", runspeed="", daily="box"), "daily"), ("classic", url_with(base, mode="classic", runspeed=""), "classic")):
        ctx, pg = new_page(browser, 360, 800, True)
        try:
            pg.goto(u, wait_until="load", timeout=30000)
            if want == "classic":
                pg.wait_for_selector("#hud [data-openpill]", timeout=25000)
            else:
                enter_daily(pg, u, True)
            info = pg.evaluate("()=>({pill:document.querySelectorAll('#hud [data-openpill]').length, flow:document.querySelectorAll('[data-flow]').length, hud:!!document.querySelector('#topbar')})")
            ok = (info["pill"] >= 1 and info["flow"] == 0 and info["hud"]) if want == "classic" else (info["flow"] >= 1 and info["pill"] == 0 and not info["hud"])
            add("b_legacy_classic", ok, label + " " + json.dumps(info))
        except Exception as exc:
            add("b_legacy_classic", False, label + " " + repr(exc))
        finally:
            ctx.close()


def offline_one(browser, base: str) -> None:
    daily = url_with(base, mode="daily", runspeed=str(SPEED), daily="box")
    ctx, pg = new_page(browser, 360, 800, True)
    peer_ctx = None
    try:
        enter_daily(pg, daily, True)
        tap_sel(pg, '[data-act="flow-to-cards"]', True)
        wait_act(pg, "cards")
        day0 = pg.locator('[data-flow="daily"]').get_attribute("data-day")
        tap_sel(pg, "button[data-card-id]", True)
        wait_act(pg, "running")
        pg.wait_for_timeout(120)
        snapshot = pg.evaluate("()=>{const o={}; for(let i=0;i<localStorage.length;i++){const k=localStorage.key(i); if(k)o[k]=localStorage.getItem(k);} return o;}")
        # 同一种子重开一页作未刷新对照：先存下跑动中的全部 localStorage，再在原页真刷新。
        origin = daily.split("/", 3)[0] + "//" + daily.split("/", 3)[2]
        seeded = "(()=>{if(location.origin===%s){const seed=%s;for(const k of Object.keys(seed))localStorage.setItem(k,seed[k]);}})()" % (json.dumps(origin), json.dumps(snapshot))
        peer_ctx = browser.new_context(viewport={"width": 360, "height": 800}, is_mobile=True, has_touch=True, device_scale_factor=1, locale="zh-CN")
        peer_ctx.add_init_script(script=seeded)
        peer = peer_ctx.new_page()
        track(peer)
        peer.goto(url_with(base, mode="daily", runspeed=str(SPEED), daily="box"), wait_until="load", timeout=30000)
        wait_act(peer, "evening", timeout=RUN_MS + 5000)
        expected = snap(peer)
        expected_stats = expected.get("stats") or {}
        expected_day = expected["root"]["day"]
        METRICS["offline_unrefreshed"] = {"evening": expected}
        pg.reload(wait_until="load", timeout=30000)
        wait_act(pg, "evening", timeout=RUN_MS + 5000)
        se = snap(pg)
        png(pg, "360x800-evening-reload")
        same = bool(expected_stats) and se.get("stats") == expected_stats and expected_day == day0 and se["root"]["day"] == expected_day and (se.get("saved") or {}).get("act") == "evening" and (se.get("saved") or {}).get("fireUsed") == 0
        add("i_offline_resume", same, f"before={expected_stats} after={se.get('stats')} before_day={day0} day={se['root']['day']} saved={((se.get('saved') or {}).get('act'))}")
        METRICS["offline_reload"] = {"evening": se}
    except Exception as exc:
        add("i_offline_resume", False, repr(exc))
    finally:
        ctx.close()
        if peer_ctx is not None:
            peer_ctx.close()


def tree_checks() -> None:
    def git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace")
    sim = git("diff", "main", "--name-only", "--", "game/src/sim").stdout.strip()
    tracked = git("diff", "--name-only", "main").stdout.splitlines()
    untracked = git("ls-files", "--others", "--exclude-standard").stdout.splitlines()
    paths = sorted(set(tracked + untracked))
    prefixes = ("game/src/flow/", "game/data/evidence/mb81-2026-12-21/", "game/tools/mb81.test.ts", "tools/gate/mb81_probe.py", "tools/gate/ops_probe.py", "game/src/main.ts", "game/index.html", "game/src/ui/fonts/fusion-pixel-12px-proportional-sc.woff2", "docs/批MB81-日循环壳-2026-12-21.md", "runs/facility-20261224/")
    bad = [p for p in paths if not any(p == x or p.startswith(x) for x in prefixes)]
    add("m_tree", sim == "" and not bad, f"sim_changed={sim or '[]'} bad_paths={bad} changed={len(paths)}")
    # 不把本临时工具状态当作本轮探针失败，仅记读数
    print("INFO m_tree sim_changed=" + (sim or "[]") + " bad=" + repr(bad), flush=True)


def finalize(all_ui_ok: bool, desc: str = "normal") -> int:
    ok = flush_checks() and all_ui_ok
    add("l_console", not PAGE_ERRORS and not CONSOLE_ERRORS, f"pageerrors={len(PAGE_ERRORS)} console_errors={len(CONSOLE_ERRORS)} allowed_api404={len(CONSOLE_ALLOWED)}")
    console_items = CHECKS["l_console"]
    cb = [d for d, o in console_items if not o]
    ROWS.append({"name": "l_console", "ok": not cb, "detail": console_items[0][0] if not cb else " | ".join(cb)[:900]})
    print(("PASS " if not cb else "FAIL ") + "l_console · " + ROWS[-1]["detail"], flush=True)
    ok = ok and not cb
    if "m_tree" in CHECKS:
        mi = CHECKS["m_tree"]
        mb = [d for d, o in mi if not o]
        ROWS.append({"name": "m_tree", "ok": not mb, "detail": mi[0][0] if not mb else " | ".join(mb)[:900]})
        print(("PASS " if not mb else "FAIL ") + "m_tree · " + ROWS[-1]["detail"], flush=True)
        ok = ok and not mb
    elif desc == "normal":
        tree_checks()
        mi = CHECKS["m_tree"]
        mb = [d for d, o in mi if not o]
        ROWS.append({"name": "m_tree", "ok": not mb, "detail": mi[0][0] if not mb else " | ".join(mb)[:900]})
        print(("PASS " if not mb else "FAIL ") + "m_tree · " + ROWS[-1]["detail"], flush=True)
        ok = ok and not mb
    EVID.mkdir(parents=True, exist_ok=True)
    out = {"desc": desc, "ok": bool(ok), "rows": ROWS, "pageerrors": PAGE_ERRORS, "console_errors": CONSOLE_ERRORS, "console_allowed_count": len(CONSOLE_ALLOWED)}
    (EVID / ("mb81-probe.json" if desc == "normal" else f"mb81-{desc}.json")).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    (EVID / ("mb81-measure.json" if desc == "normal" else f"mb81-{desc}-measure.json")).write_text(json.dumps(METRICS, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"SUMMARY {sum(1 for r in ROWS if r['ok'])}/{len(ROWS)} ok={ok}", flush=True)
    return 0 if ok else 1


def normal(browser, base: str) -> int:
    legacy_checks(browser, base)
    baseline = None
    first_day = ""
    for w, h in MOBILE + DESKTOP:
        mobile = (w, h) in MOBILE
        label = f"{w}x{h}"
        try:
            met, info = flow_one(browser, base, w, h, mobile)
            METRICS[label] = {k: {
                "act": v.get("root", {}).get("act"), "day": v.get("root", {}).get("day"), "rect": v.get("root", {}).get("rect"),
                "controls": v.get("controls"), "minFont": v.get("minFont"), "clipped": v.get("clipped"), "stats": v.get("stats"),
                "greet": v.get("greet"), "brief": v.get("brief"), "headline": v.get("headline"), "best": v.get("best"), "hook": v.get("hook"),
                "fire": v.get("fire"), "saved_act": (v.get("saved") or {}).get("act")
            } for k, v in met.items()}
            if label == "360x800":
                baseline = info
            print("DEVICE " + label + " done", flush=True)
        except Exception as exc:
            print("DEVICE " + label + " ERROR " + repr(exc), flush=True)
            traceback.print_exc()
            for nm in ("a_entry_daily", "c_morning", "d_cards", "e_pick_runs", "f_auto_evening", "g_evening_copy", "h_next_day", "j_tap_font_overflow", "k_desktop"):
                if nm == ("k_desktop" if not mobile else "j_tap_font_overflow") or nm in ("a_entry_daily", "c_morning", "d_cards", "e_pick_runs", "f_auto_evening", "g_evening_copy", "h_next_day"):
                    if nm in ("a_entry_daily", "c_morning", "d_cards", "e_pick_runs", "f_auto_evening", "g_evening_copy", "h_next_day") or nm == ("k_desktop" if not mobile else "j_tap_font_overflow"):
                        add(nm, False, label + " flow exception " + repr(exc))
    offline_one(browser, base)
    # all UI criteria must exist and be all green
    all_ui_ok = all(CHECKS.get(n) and all(o for _, o in CHECKS[n]) for n in ORDER if n not in ("l_console", "m_tree"))
    # ensure each device criterion had at least one sample (j four acts gives per action rows)
    return finalize(all_ui_ok, "normal")


def mutate_auto(browser, base: str) -> int:
    orig = SHELL_TS.read_bytes()
    text = orig.decode("utf-8")
    old = "if (p >= 1) {"
    src = text if not text.endswith("\n") else text[:-1]
    # shell file originally ends newline; replace exact token without touching line endings
    if text.count(old) != 1:
        print("ERROR mutate auto token count", text.count(old)); return 2
    patched = text.replace(old, "if (p >= 10) {")
    lines: list[str] = []
    red = False
    try:
        SHELL_TS.write_bytes(patched.encode("utf-8"))
        time.sleep(1.2)
        daily = url_with(base, mode="daily", runspeed=str(SPEED), daily="box")
        ctx, pg = new_page(browser, 360, 800, True)
        try:
            enter_daily(pg, daily, True)
            tap_sel(pg, '[data-act="flow-to-cards"]', True)
            wait_act(pg, "cards")
            tap_sel(pg, "button[data-card-id]", True)
            wait_act(pg, "running")
            t0 = time.time()
            try:
                wait_act(pg, "evening", timeout=RUN_MS + 4000)
                arrived = True
            except Exception:
                arrived = False
            elapsed = time.time() - t0
            red = not arrived
            still = pg.evaluate("document.querySelector('[data-flow=daily]')?.dataset.act")
            lines.append(f"{'RED-OK' if red else 'NOT-RED'} f_auto_evening · 临时把 shell.ts 自动收口阈值 1→10；{elapsed:.2f}s 内仍 act={still}，expected evening 未到 → 红成立")
        finally:
            ctx.close()
    finally:
        SHELL_TS.write_bytes(orig)
        time.sleep(0.6)
    restored = SHELL_TS.read_bytes() == orig
    lines.append(f"RESTORED {restored} bytes={len(orig)}")
    EVID.mkdir(parents=True, exist_ok=True)
    (EVID / "mutate-red-auto.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines), flush=True)
    return 1 if (red and restored) else 0


def mutate_skipfire(browser, base: str) -> int:
    orig = SHELL_TS.read_bytes()
    text = orig.decode("utf-8")
    old = 'else if (act === "flow-next-day" && save.act === "evening") {'
    if text.count(old) != 1:
        print("ERROR mutate skipfire token count", text.count(old)); return 2
    patched = text.replace(old, 'else if (act === "flow-next-day" && save.act === "evening" && save.fireUsed >= 1) {')
    proc = None
    try:
        SHELL_TS.write_bytes(patched.encode("utf-8"))
        time.sleep(1.2)
        proc = subprocess.run([
            sys.executable, "-X", "utf8", str(HERE / "ops_probe.py"), "--url", base, "--strategy", "skip",
            "--out", str(EVID / "mutate-ops-skip-red.json"), "--runspeed", str(SPEED)
        ], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
    finally:
        SHELL_TS.write_bytes(orig)
        time.sleep(0.6)
    restored = SHELL_TS.read_bytes() == orig
    red = proc is not None and proc.returncode == 1
    out = (proc.stdout if proc else "") + ("\nSTDERR:\n" + proc.stderr if proc and proc.stderr else "")
    head = f"{'RED-OK' if red else 'NOT-RED'} ops skip · 临时让 flow-next-day 需要 fireUsed>=1（强迫添火）→ ops_probe --strategy skip rc={proc.returncode if proc else None}\nRESTORED {restored} bytes={len(orig)}\n"
    EVID.mkdir(parents=True, exist_ok=True)
    (EVID / "mutate-red-skipfire.txt").write_text(head + out, encoding="utf-8")
    print(head + "\n".join(out.splitlines()[-20:]), flush=True)
    return 1 if (red and restored) else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--mutate", choices=["auto", "skipfire"])
    args = ap.parse_args()
    probe_watchdog.arm("mb81")
    base = args.url.rstrip("/") + "/"
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            if args.mutate == "auto":
                return mutate_auto(browser, base)
            if args.mutate == "skipfire":
                return mutate_skipfire(browser, base)
            return normal(browser, base)
        finally:
            browser.close()


if __name__ == "__main__":
    raise SystemExit(main())
