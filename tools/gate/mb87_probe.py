#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MB87′ 给手·三枚气泡 —— 真浏览器探针（Playwright · 默认打 dev 4253 读源码）。

默认：python -X utf8 tools/gate/mb87_probe.py --url http://localhost:4253/
--mutate all-ok|no-arm：临时改写 game/src/flow/hand.ts（try/finally 还原），红样落 evidence。

读数来源：真 Chromium 的 DOM + window.__laoyou.state + localStorage，不拿源码常量冒充实测。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
sys.path.insert(0, str(HERE))
import probe_watchdog  # noqa: E402

DEFAULT_URL = "http://localhost:4253/"
START = "da398ae8"
SLUG = "mb87-2026-12-23"
EVID = GAME / "data" / "evidence" / SLUG
HAND_TS = GAME / "src" / "flow" / "hand.ts"
SEED = "164"
PAGE_ERRORS: list[str] = []
CONSOLE_ERRORS: list[str] = []
CONSOLE_EXPECTED: list[str] = []
MUTATE = ""

# 并行窗口只写文档/计划/运行记录（照 tools/gate/mb86_probe.py 同一口径）。
# 产品代码（game/src/** 等）不在此列，仍只认本批 allowed 白名单。
SHARED_DOC_PREFIXES = (
    r"^\.junshi/handoff/",
    r"^runs/",
)
CLOSURE_FILES = (
    r"^\.junshi/ledger\.md$",
    r"^docs/ACCEPTANCE\.md$",
    # 并行窗口 MB86′ 的收口文档与设施文件（探针 + 只读基线 json），非产品席位。
    r"^docs/批MB86[^/]*\.md$",
    r"^tools/gate/mb86",
)


def allowed_tree_change(path: str, batch_patterns: tuple[str, ...]) -> bool:
    """允许本批白名单、并行窗口只写记录，以及主窗的合入收口件。"""
    return any(re.search(p, path) for p in (*batch_patterns, *SHARED_DOC_PREFIXES, *CLOSURE_FILES))


MUT_ALL_OK = (
    '    frenzy: frenzyManualCheck(state).ok,\n    serve: shiftCheck(state, "serve").ok,\n    pull: shiftCheck(state, "pull").ok,',
    "    frenzy: true,\n    serve: true,\n    pull: true,",
)
MUT_NO_ARM = (
    "  if (next.fireUsed >= fireMax) {\n    next.bubble = null;",
    "  if (false && next.fireUsed >= fireMax) {\n    next.bubble = null;",
)

# 批 MB87′：零点击档用 seed 164（带新手默认价 10 / 豆豉 / 酸笋；scan 实测 D1 有 frenzy、D2 pending=regular_gift）。
# 事件纸条两档踩点：seed 164 第 2 天 pending=regular_gift；seed 2 第 2 天 pending=wedding_order
DAY2 = {"164": "regular_gift", "6": "tourist_ask", "2": "wedding_order"}


def qurl(base: str, **updates: str) -> str:
    u = urlsplit(base)
    q = dict(parse_qsl(u.query))
    for k, v in updates.items():
        if v is None:
            q.pop(k, None)
        else:
            q[k] = v
    return urlunsplit((u.scheme, u.netloc, u.path, urlencode(q), ""))


def new_page(browser, w: int, h: int, mobile: bool):
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile,
                              device_scale_factor=1, locale="zh-CN")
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
        if ("/laoyou-api/" in loc or "/laoyou-api/" in text or "/api/" in loc and "404" in text):
            return
        # MB87′：dev 没配 VITE_API_BASE 时 narrative.ts:431 默认同源 /daily（AI 文案降级线），
        # 本地 vite 必 404；它是预期降级噪声，单独计数进 k_console 的 expected_ 字段，不算错误。
        if loc.rstrip("/").endswith("/daily") or ("/daily" in text and "404" in text):
            CONSOLE_EXPECTED.append((loc + " " + text)[:200])
            return
        CONSOLE_ERRORS.append((loc + " " + text)[:400])

    pg.on("console", console)
    return ctx, pg


def js_click(pg, sel: str) -> bool:
    return bool(pg.evaluate("(s)=>{const e=document.querySelector(s);if(!e)return false;e.click();return true}", sel))


def tap_sel(pg, sel: str, mobile: bool, timeout: int = 9000) -> None:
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


def is_act(pg, act: str) -> bool:
    return bool(pg.evaluate("(a)=>{const r=document.querySelector('[data-flow=\"daily\"]');return !!r&&r.dataset.act===a}", act))


def wait_act(pg, act: str, timeout: int = 8000) -> None:
    pg.wait_for_function("(a)=>{const r=document.querySelector('[data-flow=\"daily\"]');return !!r&&r.dataset.act===a}", arg=act, timeout=timeout)


def enter_daily(pg, url: str, mobile: bool) -> None:
    pg.goto(url, wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    js_click(pg, '[data-site="alley"]')
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.wait_for_timeout(280)
    js_click(pg, "[data-chips] .chip")
    pg.wait_for_timeout(280)
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    tap_sel(pg, "[data-open]", mobile)
    pg.wait_for_selector('[data-flow="daily"]', timeout=15000)
    wait_act(pg, "morning")
    pg.wait_for_timeout(200)


def clock_secs(clock: str) -> int:
    m = re.match(r"^(\d{2}):(\d{2})$", (clock or "").strip())
    if not m:
        return -1
    return (int(m.group(1)) - 6) * 60 + int(m.group(2))


SAMPLE_JS = r"""
() => {
  const root=document.querySelector('[data-flow="daily"]');
  if(!root) return null;
  const q=s=>root.querySelector(s);
  const vis=e=>{if(!e)return false;const cs=getComputedStyle(e);const r=e.getBoundingClientRect();return cs.display!=='none'&&cs.visibility!=='hidden'&&r.width>0&&r.height>0};
  const rr=r=>({x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1)});
  const info=e=>{const r=e.getBoundingClientRect();const t=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);return {kind:e.dataset.handKind||'',text:(e.innerText||'').trim().slice(0,40),rect:rr(r),hit:!!t&&(t===e||e.contains(t)),touch:r.width>=43.5&&r.height>=43.5}};
  const bottom=q('[data-live-bottom]');
  const bubble=q('[data-live-bubble]'), slot=q('[data-live-hand]'), paper=q('[data-live-event]');
  const st=window.__laoyou&&window.__laoyou.state?window.__laoyou.state:null;
  const pend=st&&st.events?st.events.pending:null;
  let audio=null;
  return {
    act: root.dataset.act||'', view: root.dataset.view||'', flowLive: root.dataset.flowLive||'',
    clock: ((q('[data-live-clock]')||{}).textContent||'').trim(),
    served: ((q('[data-live-served]')||{}).textContent||'').trim(),
    revenue: ((q('[data-live-revenue]')||{}).textContent||'').trim(),
    day: ((q('[data-live-day]')||{}).textContent||'').trim(),
    used: bottom?+(bottom.dataset.handUsed||0):-1, max: bottom?+(bottom.dataset.handMax||0):-1, arm: bottom?(bottom.dataset.handArm||''):'',
    bubble: vis(bubble)?info(bubble):null, slot: vis(slot)?info(slot):null,
    paper: vis(paper)?{
      title: ((paper.querySelector('[data-live-event-title]')||{}).textContent||'').trim(),
      count: ((paper.querySelector('[data-live-event-count]')||{}).textContent||'').trim(),
      choices: [...paper.querySelectorAll('[data-live-event-choice]')].map(b=>({idx:b.dataset.liveEventChoice||'',text:(b.innerText||'').trim(),vis:vis(b),rect:rr(b.getBoundingClientRect())}))
    }:null,
    pendingState: pend?pend.id:null, minuteState: st&&st.flow?st.flow.minuteOfDay:null, cash: st?st.cash:null,
    liveKey: !!localStorage.getItem('laoyou.daily.live.v1'),
    err: window.__mb87_probe_err||null
  };
}
"""


def sample(pg) -> dict:
    return pg.evaluate(SAMPLE_JS) or {}


def live_snapshot(pg) -> dict | None:
    raw = pg.evaluate("()=>localStorage.getItem('laoyou.daily.live.v1')")
    if not raw:
        return None
    try:
        return json.loads(raw)
    except Exception:
        return {"bad": raw[:80]}


def evening_stats(pg) -> dict:
    return pg.evaluate(r"""()=>{const o={};document.querySelectorAll('[data-flow-stat]').forEach(e=>{o[e.dataset.flowStat]=(e.textContent||'').trim()});return o}""")


def enter_live_ctx(browser, base: str, w: int, h: int, mobile: bool, arm: str, pace: str = "fast", seed: str = SEED):
    ctx, pg = new_page(browser, w, h, mobile)
    url = qurl(base, mode="daily", daily="live", arm=arm, seed=seed, livepace=pace)
    enter_daily(pg, url, mobile)
    tap_sel(pg, '[data-flow-cta="to-cards"]', mobile)
    wait_act(pg, "cards")
    pg.wait_for_selector("button.daily-card[data-card-id]", timeout=9000)
    cid = pg.evaluate("()=>document.querySelector('button.daily-card[data-card-id]').dataset.cardId")
    t0 = time.monotonic()
    tap_sel(pg, f'button.daily-card[data-card-id="{cid}"]', mobile)
    pg.wait_for_function("()=>{const r=document.querySelector('[data-flow=\"daily\"]');return !!r&&r.dataset.flowLive==='1'}", timeout=9000)
    return ctx, pg, cid, t0


def box_run(browser, base: str):
    ctx, pg = new_page(browser, 360, 800, True)
    out = {"cid": None, "stats": {}, "view": "", "bubbles": 0, "hands": 0, "error": None}
    try:
        enter_daily(pg, qurl(base, mode="daily", daily="box", seed=SEED), True)
        tap_sel(pg, '[data-flow-cta="to-cards"]', True)
        wait_act(pg, "cards")
        pg.wait_for_selector("button.daily-card[data-card-id]", timeout=9000)
        out["cid"] = pg.evaluate("()=>document.querySelector('button.daily-card[data-card-id]').dataset.cardId")
        tap_sel(pg, f'button.daily-card[data-card-id="{out["cid"]}"]', True)
        wait_act(pg, "evening", timeout=12000)
        pg.wait_for_timeout(150)
        out["view"] = sample(pg).get("view", "")
        out["bubbles"] = pg.evaluate("()=>document.querySelectorAll('[data-live-bubble]').length")
        out["hands"] = pg.evaluate("()=>document.querySelectorAll('[data-live-hand]').length")
        out["stats"] = evening_stats(pg)
        out["flowLive"] = sample(pg).get("flowLive", "")
    except Exception as ex:  # noqa: BLE001
        out["error"] = f"{type(ex).__name__}: {ex}"
    finally:
        ctx.close()
    return out


def classic_run(browser, base: str):
    ctx, pg = new_page(browser, 360, 800, True)
    out = {"flows": 0, "hud": False, "cook": False, "error": None}
    try:
        pg.goto(qurl(base, mode="classic"), wait_until="load", timeout=30000)
        pg.wait_for_timeout(1500)
        out["flows"] = pg.evaluate("()=>document.querySelectorAll('[data-flow]').length")
        out["hud"] = pg.evaluate("()=>!!document.querySelector('[data-openpill]')")
        out["cook"] = pg.evaluate("()=>!!document.querySelector('#cook')")
    except Exception as ex:  # noqa: BLE001
        out["error"] = f"{type(ex).__name__}: {ex}"
    finally:
        ctx.close()
    return out


def run_a_slow(browser, base: str, results: list, data: dict):
    """arm=C slow：零点击跑满一天，量三枚气泡各自首次出现的时间、手边收回、四数字。"""
    info = {"error": None}
    ctx, pg, cid, t0 = enter_live_ctx(browser, base, 360, 800, True, arm="C", pace="slow")
    try:
        first_bubble: dict[str, float] = {}
        first_slot = None
        clock_at_first: dict[str, str] = {}
        kinds_seq = []
        pace_switched = False
        shots = {"bubble": False, "slot": False, "frenzy": False}
        tiny = []
        while True:
            dt = time.monotonic() - t0
            st = sample(pg)
            b = st.get("bubble")
            s = st.get("slot")
            if b:
                k = b.get("kind") or ""
                if k not in first_bubble:
                    first_bubble[k] = round(dt, 2)
                    clock_at_first[k] = st.get("clock", "")
                if not shots.get(k):
                    shots[k] = True
                    pg.screenshot(path=str(EVID / f"a-bubble-{k}.png"))
            if s and (s.get("kind") or "") not in [x[0] for x in tiny]:
                tiny.append((s.get("kind"), s.get("text")))
            if s and first_slot is None:
                first_slot = {"t": round(dt, 2), "kind": s.get("kind"), "text": s.get("text"), "touch": s.get("touch"), "rect": s.get("rect")}
                pg.screenshot(path=str(EVID / "d-hand-slot-pull.png"))
            kinds_seq.append((b.get("kind") if b else "", s.get("kind") if s else ""))
            if st.get("act") == "evening":
                break
            if dt > 80:
                raise TimeoutError("slow live run >80s")
            if (not pace_switched) and dt >= 32.5 and st.get("act") == "running":
                js_click(pg, "[data-live-pace]")
                pg.wait_for_timeout(80)
                js_click(pg, "[data-live-pace]")
                pace_switched = True
            pg.wait_for_timeout(60)
        pg.wait_for_timeout(160)
        stats = evening_stats(pg)
        st_end = sample(pg)
        info.update({"cid": cid, "first_bubble": first_bubble, "clock_at_first": clock_at_first, "first_slot": first_slot,
                     "stats": stats, "arm_attr": "C", "max_attr": 3, "end_used": st_end.get("used"), "liveKey_after": st_end.get("liveKey"),
                     "pace_switched": pace_switched, "seen_bubble_kinds": list(first_bubble.keys())})
        pg.screenshot(path=str(EVID / "a-evening.png"))
    except Exception as ex:  # noqa: BLE001
        info["error"] = f"{type(ex).__name__}: {ex}"
    finally:
        ctx.close()
    data["a_slow"] = info
    # a_three_bubbles
    fb = info.get("first_bubble") or {}
    ok = (not info.get("error") and all(k in fb for k in ("pull", "serve", "frenzy"))
          and fb.get("pull", 99) <= 1.4 and 16.0 <= fb.get("serve", -1) <= 20.5 and 29.0 <= fb.get("frenzy", -1) <= 36.0)
    results.append({"name": "a_three_bubbles", "ok": ok,
                    "msg": f"first_bubble(s)={fb} clocks={info.get('clock_at_first')} seen={info.get('seen_bubble_kinds')} err={info.get('error')}"})
    # b_frenzy_at_gauge
    fz = fb.get("frenzy")
    ok = (not info.get("error") and fz is not None and fz >= 29.0 and (info.get("clock_at_first") or {}).get("frenzy", "") >= "07:00"
          and "frenzy" not in [k for k, v in fb.items() if k != "frenzy" and v < 29.0])
    results.append({"name": "b_frenzy_at_gauge", "ok": ok,
                    "msg": f"frenzy_first={fz}s clock={info.get('clock_at_first', {}).get('frenzy', '')} (gauge>=25 at m60; no frenzy before 29s) err={info.get('error')}"})
    # d_hand_slot（不动它，只量它：8s 收回底栏一枚）
    fs = info.get("first_slot") or {}
    ok = (not info.get("error") and fs.get("kind") == "pull" and fs.get("text") == "手边：招呼一声"
          and 7.0 <= fs.get("t", -1) <= 10.5 and bool(fs.get("touch")))
    results.append({"name": "d_hand_slot", "ok": ok,
                    "msg": f"slot_first={fs} (8s 后收回，底栏一枚，>=44px 且命中自身)"})


def run_box_checks(browser, base: str, results: list, data: dict, a_info: dict):
    box = box_run(browser, base)
    data["box"] = box
    a_stats = a_info.get("stats") or {}
    same = (not box.get("error") and bool(box.get("stats")) and box.get("stats") == a_stats and box.get("cid") == a_info.get("cid"))
    results.append({"name": "j_zero_intervention", "ok": same,
                    "msg": f"live_slow_zeroclick={a_stats} box={box.get('stats')} cid live={a_info.get('cid')} box={box.get('cid')} err={box.get('error')}"})
    data["_same_card"] = box.get("cid")
    ok = (not box.get("error") and box.get("view") == "box" and box.get("bubbles") == 0 and box.get("hands") == 0 and box.get("flowLive") == "")
    results.append({"name": "k_box_classic", "ok": ok,
                    "msg": f"box view={box.get('view')} bubbles={box.get('bubbles')} hands={box.get('hands')} flowLive={box.get('flowLive')!r} err={box.get('error')}"})
    cl = classic_run(browser, base)
    data["classic"] = cl
    ok = (not cl.get("error") and cl.get("flows") == 0 and cl.get("hud") and cl.get("cook"))
    results.append({"name": "k_box_classic", "ok": ok, "msg": f"classic={cl}"})


def run_g_arm_a(browser, base: str, results: list, data: dict, box_stats: dict):
    """arm=A：0 上限 —— 气泡绝不冒；早收市 ≤2s 到晚报，四数字与零干预/纸盒逐字相同。"""
    out = {"error": None}
    ctx, pg, cid, t0 = enter_live_ctx(browser, base, 360, 800, True, arm="A", pace="fast")
    try:
        kinds = []
        max_attr = None
        while time.monotonic() - t0 < 1.5:
            st = sample(pg)
            max_attr = st.get("max")
            if st.get("bubble"):
                kinds.append(st["bubble"].get("kind"))
            pg.wait_for_timeout(55)
        pg.screenshot(path=str(EVID / "e-armA-no-bubble.png"))
        tclose = time.monotonic()
        tap_sel(pg, "[data-live-close]", True)
        wait_act(pg, "evening", timeout=3000)
        close_ms = round((time.monotonic() - tclose) * 1000)
        pg.wait_for_timeout(120)
        st_end = sample(pg)
        out.update({"cid": cid, "bubbles_during_1_5s": kinds, "max_attr": max_attr, "close_ms": close_ms,
                    "stats": evening_stats(pg), "liveKey_after": st_end.get("liveKey"), "daily_act": st_end.get("act")})
        pg.screenshot(path=str(EVID / "g-close-early-evening.png"))
    except Exception as ex:  # noqa: BLE001
        out["error"] = f"{type(ex).__name__}: {ex}"
    finally:
        ctx.close()
    data["g_armA"] = out
    ok = (not out.get("error") and out.get("max_attr") == 0 and out.get("bubbles_during_1_5s") == [] and out.get("liveKey_after") is False)
    results.append({"name": "e_cap_arms", "ok": ok,
                    "msg": f"arm=A max={out.get('max_attr')} bubbles_in_1.5s={out.get('bubbles_during_1_5s')} liveKeyAfter={out.get('liveKey_after')} err={out.get('error')}"})
    ok = (not out.get("error") and 0 <= out.get("close_ms", 99999) <= 2000 and out.get("stats") == box_stats and bool(box_stats)
          and out.get("daily_act") == "evening")
    results.append({"name": "g_close_early", "ok": ok,
                    "msg": f"close_ms={out.get('close_ms')}<=2000 early_report={out.get('stats')} box={box_stats} same={out.get('stats') == box_stats} err={out.get('error')}"})


def run_e_arm_b(browser, base: str, results: list, data: dict, shots: bool = True):
    """arm=B fast：点 pull(−30, used1) → 等 serve 气泡出现点它(used2=max) → 此后到晚报不再冒、热卖 m60 也不冒。"""
    out = {"error": None}
    ctx, pg, cid, t0 = enter_live_ctx(browser, base, 360, 800, True, arm="B", pace="fast")
    try:
        kinds_seen = []
        clicks = {}
        snap_mid = None
        last_bubble_after_cap = None
        first_cash = None
        clock_frenzy_time = None
        while True:
            dt = time.monotonic() - t0
            st = sample(pg)
            if st.get("act") == "evening":
                break
            if first_cash is None:
                first_cash = st.get("cash")
            b = st.get("bubble")
            if b:
                k = b.get("kind")
                if k not in kinds_seen:
                    kinds_seen.append(k)
                if "cap_t" in clicks and dt > clicks["cap_t"] + 0.25:
                    last_bubble_after_cap = (round(dt, 2), k)
                if k == "pull" and "pull" not in clicks:
                    cash_b = st.get("cash")
                    tap_sel(pg, "[data-live-bubble]", True)
                    pg.wait_for_timeout(160)
                    st2 = sample(pg)
                    clicks["pull"] = {"t": round(dt, 2), "used": st2.get("used"), "cash_before": cash_b, "cash_after": st2.get("cash"),
                                      "bubble_gone": st2.get("bubble") is None}
                elif k == "serve" and "serve" not in clicks:
                    cash_b = st.get("cash")
                    tap_sel(pg, "[data-live-bubble]", True)
                    pg.wait_for_timeout(180)
                    st2 = sample(pg)
                    clicks["serve"] = {"t": round(dt, 2), "used": st2.get("used"), "cash_before": cash_b, "cash_after": st2.get("cash"),
                                       "bubble_gone": st2.get("bubble") is None}
                    clicks["cap_t"] = round(time.monotonic() - t0, 2)
                    snap = live_snapshot(pg) or {}
                    snap_mid = {"fireUsed": snap.get("fireUsed"), "spent": snap.get("spent"), "slot": snap.get("slot"), "minute": snap.get("minute")}
                    pg.screenshot(path=str(EVID / "e-armB-after-serve.png"))
                elif k == "frenzy" and "frenzy_seen_t" not in clicks:
                    clicks["frenzy_seen_t"] = round(dt, 2)
            if dt > 34:
                raise TimeoutError("arm B fast >34s")
            pg.wait_for_timeout(45)
        pg.wait_for_timeout(120)
        stats = evening_stats(pg)
        out.update({"cid": cid, "kinds_seen": kinds_seen, "clicks": clicks, "snapshot_after_cap": snap_mid,
                    "bubble_after_cap": last_bubble_after_cap, "stats": stats, "first_cash": first_cash})
    except Exception as ex:  # noqa: BLE001
        out["error"] = f"{type(ex).__name__}: {ex}"
    finally:
        ctx.close()
    data["e_armB"] = out
    c = out.get("clicks") or {}
    p = c.get("pull") or {}
    s = c.get("serve") or {}
    ok = (not out.get("error") and p.get("used") == 1 and isinstance(p.get("cash_before"), (int, float)) and p.get("cash_after") == p.get("cash_before", 0) - 30
          and p.get("bubble_gone") and s.get("used") == 2 and isinstance(s.get("cash_before"), (int, float))
          and isinstance(s.get("cash_after"), (int, float)) and s.get("cash_after") >= s.get("cash_before"))
    results.append({"name": "c_click_applies", "ok": ok,
                    "msg": f"pull={p} serve={s} (pull 现金恰 −30、used 1；serve used 2、不扣钱；点完气泡消失)"})
    ok = (not out.get("error") and out.get("kinds_seen") == ["pull", "serve"] and "serve" in c and out.get("bubble_after_cap") is None
          and (out.get("snapshot_after_cap") or {}).get("fireUsed") == 2 and (out.get("snapshot_after_cap") or {}).get("spent") == ["pull", "serve"])
    results.append({"name": "e_cap_arms", "ok": ok,
                    "msg": f"arm=B kinds_seen={out.get('kinds_seen')} after_cap_bubble={out.get('bubble_after_cap')} snap={out.get('snapshot_after_cap')} (m60 热卖 ok 但上限 2 已满 → 不冒)"})


def run_d_slot_click(browser, base: str, results: list, data: dict):
    """arm=C fast：气泡 8s 不点 → 收回底栏 [data-live-hand]；点它 pull 生效，再收市 ≤2s 到晚报。"""
    out = {"error": None}
    ctx, pg, cid, t0 = enter_live_ctx(browser, base, 360, 800, True, arm="C", pace="fast")
    try:
        slot = None
        while time.monotonic() - t0 < 11.5:
            st = sample(pg)
            if st.get("slot"):
                slot = {"t": round(time.monotonic() - t0, 2), "kind": st["slot"].get("kind"), "text": st["slot"].get("text"),
                        "rect": st["slot"].get("rect"), "touch": st["slot"].get("touch"), "hit": st["slot"].get("hit")}
                break
            if st.get("act") == "evening":
                break
            pg.wait_for_timeout(45)
        if slot:
            st_b = sample(pg)
            pg.screenshot(path=str(EVID / "d-slot-before-click.png"))
            tap_sel(pg, "[data-live-hand]", True)
            pg.wait_for_timeout(180)
            st_a = sample(pg)
            snap = live_snapshot(pg) or {}
            slot.update({"used_before": st_b.get("used"), "used_after": st_a.get("used"), "cash_before": st_b.get("cash"), "cash_after": st_a.get("cash"),
                         "slot_gone": st_a.get("slot") is None, "spent": snap.get("spent"), "fireUsed_snap": snap.get("fireUsed")})
            pg.screenshot(path=str(EVID / "d-slot-after-click.png"))
            tclose = time.monotonic()
            tap_sel(pg, "[data-live-close]", True)
            wait_act(pg, "evening", timeout=3000)
            close_ms = round((time.monotonic() - tclose) * 1000)
            pg.wait_for_timeout(120)
            out.update({"cid": cid, "slot": slot, "close_ms": close_ms, "stats": evening_stats(pg), "liveKey_after": sample(pg).get("liveKey")})
    except Exception as ex:  # noqa: BLE001
        out["error"] = f"{type(ex).__name__}: {ex}"
    finally:
        ctx.close()
    data["d_slot_click"] = out
    sl = out.get("slot") or {}
    ok = (not out.get("error") and sl.get("kind") == "pull" and sl.get("text") == "手边：招呼一声" and sl.get("touch") and sl.get("hit")
          and 7.0 <= sl.get("t", -1) <= 11.0 and sl.get("used_after") == 1 and isinstance(sl.get("cash_before"), (int, float))
          and isinstance(sl.get("cash_after"), (int, float)) and sl.get("cash_after") >= sl.get("cash_before") - 30
          and sl.get("slot_gone") and sl.get("spent") == ["pull"] and sl.get("fireUsed_snap") == 1)
    results.append({"name": "d_hand_slot", "ok": ok,
                    "msg": f"slot={sl} (气泡 8s 后进手边，点手边：used 0→1、现金 −30、手边撤)"})
    ok = (not out.get("error") and sl and 0 <= out.get("close_ms", 99999) <= 2000 and bool(out.get("stats")) and out.get("liveKey_after") is False)
    results.append({"name": "g_close_early", "ok": ok, "msg": f"close_after_slot_click={out.get('close_ms')}ms stats={out.get('stats')} liveKeyAfter={out.get('liveKey_after')} err={out.get('error')}"})


def run_h_reload(browser, base: str, results: list, data: dict):
    """刷新续走：营业中点 pull → 刷新仍 running、分钟不回退、used 保留；坏快照 → 不白屏、落晚报、删键。"""
    out = {"error": None}
    err_before = len(PAGE_ERRORS)
    ctx, pg, cid, t0 = enter_live_ctx(browser, base, 360, 800, True, arm="B", pace="fast")
    try:
        pg.wait_for_timeout(260)
        tap_sel(pg, "[data-live-bubble]", True)
        pg.wait_for_timeout(1700)
        st_pre = sample(pg)
        snap_pre = live_snapshot(pg) or {}
        out["pre"] = {"act": st_pre.get("act"), "flowLive": st_pre.get("flowLive"), "clock": st_pre.get("clock"), "used": st_pre.get("used"),
                      "cash": st_pre.get("cash"), "served": st_pre.get("served"), "snapshot_keys": sorted(snap_pre.keys()),
                      "snap_minute": snap_pre.get("minute"), "snap_fireUsed": snap_pre.get("fireUsed"), "snap_spent": snap_pre.get("spent")}
        clock_pre = clock_secs(st_pre.get("clock", ""))
        pg.screenshot(path=str(EVID / "h-before-reload.png"))
        trel = time.monotonic()
        pg.reload(wait_until="load", timeout=30000)
        pg.wait_for_function("()=>{const r=document.querySelector('[data-flow=\"daily\"]');return !!r&&r.dataset.flowLive==='1'}", timeout=12000)
        pg.wait_for_timeout(120)
        st_r1 = sample(pg)
        resume_ms = round((time.monotonic() - trel) * 1000)
        # 续走 0.6s 内不应再冒 pull（spent 保留）
        bubbles_after = []
        t_wait = time.monotonic()
        while time.monotonic() - t_wait < 0.7:
            b = (sample(pg) or {}).get("bubble")
            if b and b.get("kind") not in bubbles_after:
                bubbles_after.append(b.get("kind"))
            pg.wait_for_timeout(45)
        st_r2 = sample(pg)
        out["resume"] = {"resume_ms": resume_ms, "act": st_r1.get("act"), "flowLive": st_r1.get("flowLive"), "clock": st_r1.get("clock"),
                         "used": st_r1.get("used"), "cash": st_r1.get("cash"), "clock2": st_r2.get("clock"), "bubbles_after_refresh": bubbles_after,
                         "snapshot_keys": sorted((live_snapshot(pg) or {}).keys())}
        # 坏快照：屏蔽 beforeunload 期间对 live 键的写入，并把快照改成坏 JSON，再刷新
        pg.evaluate("""()=>{
          const orig=Storage.prototype.setItem;
          localStorage.setItem('laoyou.daily.live.v1','{bad json');
          Storage.prototype.setItem=function(k,v){ if(k==='laoyou.daily.live.v1') return; return orig.call(this,k,v); };
        }""")
        tbad = time.monotonic()
        pg.reload(wait_until="load", timeout=30000)
        wait_act(pg, "evening", timeout=9000)
        bad_ms = round((time.monotonic() - tbad) * 1000)
        pg.wait_for_timeout(150)
        st_bad = sample(pg)
        out["bad"] = {"to_evening_ms": bad_ms, "act": st_bad.get("act"), "flowLive": st_bad.get("flowLive"), "liveKey_after": st_bad.get("liveKey"),
                      "stats": evening_stats(pg), "pageerrors_added": PAGE_ERRORS[err_before:]}
        pg.screenshot(path=str(EVID / "h-bad-snapshot-fallback-evening.png"))
    except Exception as ex:  # noqa: BLE001
        out["error"] = f"{type(ex).__name__}: {ex}"
    finally:
        ctx.close()
    data["h_reload"] = out
    pre = out.get("pre") or {}
    re_ = out.get("resume") or {}
    bad = out.get("bad") or {}
    need_keys = {"v", "day", "month", "planId", "fireUsed", "pace", "startedAt", "minute", "served", "pendingSince", "state"}
    ok = (not out.get("error") and need_keys.issubset(set(pre.get("snapshot_keys", []))) and pre.get("snap_fireUsed") == 1 and pre.get("snap_spent") == ["pull"]
          and re_.get("act") == "running" and re_.get("flowLive") == "1" and re_.get("used") == 1
          and clock_secs(re_.get("clock", "")) >= max(0, clock_secs(pre.get("clock", "")) - 0)
          and clock_secs(re_.get("clock2", "")) > clock_secs(re_.get("clock", ""))
          and "pull" not in (re_.get("bubbles_after_refresh") or []))
    results.append({"name": "h_reload_resume", "ok": ok,
                    "msg": f"pre clock={pre.get('clock')} used={pre.get('used')} snap.fireUsed={pre.get('snap_fireUsed')} snap.spent={pre.get('snap_spent')} keys_ok={need_keys.issubset(set(pre.get('snapshot_keys', [])))} → after reload resume_ms={re_.get('resume_ms')} clock={re_.get('clock')}→{re_.get('clock2')} used={re_.get('used')} bubbles_after={re_.get('bubbles_after_refresh')}"})
    ok = (not out.get("error") and not bad.get("pageerrors_added") and bad.get("act") == "evening" and bad.get("liveKey_after") is False
          and bool(bad.get("stats")) and str(bad.get("stats", {}).get("cash", "")) != "")
    results.append({"name": "h_reload_resume", "ok": ok, "msg": f"bad_snapshot → {bad} (不白屏、runDay 回落晚报、live 键已删；p0={bad.get('pageerrors_added')})"})


def go_next_day_and_pick(pg, mobile=True):
    """晚报 → 下一天晨报 → 选牌 → 点第一张牌 → live running。"""
    tap_sel(pg, '[data-flow-cta="next-day"]', mobile)
    wait_act(pg, "morning")
    pg.wait_for_timeout(120)
    tap_sel(pg, '[data-flow-cta="to-cards"]', mobile)
    wait_act(pg, "cards")
    pg.wait_for_selector("button.daily-card[data-card-id]", timeout=9000)
    cid = pg.evaluate("()=>document.querySelector('button.daily-card[data-card-id]').dataset.cardId")
    t2 = time.monotonic()
    tap_sel(pg, f'button.daily-card[data-card-id="{cid}"]', mobile)
    pg.wait_for_function("()=>{const r=document.querySelector('[data-flow=\"daily\"]');return !!r&&r.dataset.flowLive==='1'}", timeout=9000)
    return cid, t2


def run_f_paper(browser, base: str, results: list, data: dict):
    """第 2 天 minute 1 的 pending 事件 → 纸条 6 秒：seed164 静置自动选 0；seed2 手动点选项 1。"""
    out = {"auto": {"error": None}, "manual": {"error": None}}
    # ---------- auto: seed 164 ----------
    ctx, pg, cid, t0 = enter_live_ctx(browser, base, 360, 800, True, arm="B", pace="fast", seed=SEED)
    try:
        pg.wait_for_timeout(420)
        tap_sel(pg, "[data-live-close]", True)
        wait_act(pg, "evening", timeout=3000)
        pg.wait_for_timeout(150)
        cid2, t2 = go_next_day_and_pick(pg, True)
        seen = None
        counts = []
        frozen = []
        while time.monotonic() - t2 < 6.0:
            st = sample(pg)
            if st.get("paper"):
                if seen is None:
                    seen = time.monotonic()
                    out["auto"]["paper_start"] = {"title": st["paper"]["title"], "count": st["paper"]["count"], "choices": st["paper"]["choices"],
                                                  "bubble_during_paper": st.get("bubble") is not None, "slot_during_paper": st.get("slot") is not None,
                                                  "clock": st.get("clock"), "served": st.get("served"), "cash": st.get("cash")}
                    pg.screenshot(path=str(EVID / "f-event-paper-auto.png"))
                if not counts or counts[-1][1] != st["paper"]["count"]:
                    counts.append((round(time.monotonic() - seen, 2), st["paper"]["count"]))
                frozen.append((round(time.monotonic() - seen, 2), st.get("clock"), st.get("served"), st.get("cash")))
                break_flag = False
            else:
                if seen is not None:
                    break
            pg.wait_for_timeout(55)
        if seen is None:
            raise TimeoutError("no event paper within 6s of day2 live start")
        # 等它消失
        gone = None
        while time.monotonic() - seen < 9.0:
            st = sample(pg)
            if st.get("paper"):
                if not counts or counts[-1][1] != st["paper"]["count"]:
                    counts.append((round(time.monotonic() - seen, 2), st["paper"]["count"]))
            else:
                gone = time.monotonic() - seen
                break
            pg.wait_for_timeout(50)
        st_after = sample(pg)
        # 纸条后时钟恢复
        clock_a = st_after.get("clock")
        pg.wait_for_timeout(700)
        st_after2 = sample(pg)
        out["auto"].update({"cid2": cid2, "counts": counts, "gone_s": round(gone, 2) if gone is not None else None,
                            "clock_after": clock_a, "clock_after2": st_after2.get("clock"), "bubble_after": (st_after2.get("bubble") or {}).get("kind"),
                            "pending_state_after": st_after2.get("pendingState"), "frozen_samples": frozen[:3],
                            "title_expected": DAY2["164"]})
        pg.screenshot(path=str(EVID / "f-event-paper-auto-gone.png"))
    except Exception as ex:  # noqa: BLE001
        out["auto"]["error"] = f"{type(ex).__name__}: {ex}"
    finally:
        ctx.close()

    # ---------- manual: seed 2 ----------
    ctx, pg, cid, t0 = enter_live_ctx(browser, base, 360, 800, True, arm="B", pace="fast", seed="2")
    try:
        pg.wait_for_timeout(420)
        tap_sel(pg, "[data-live-close]", True)
        wait_act(pg, "evening", timeout=3000)
        pg.wait_for_timeout(150)
        cid2, t2 = go_next_day_and_pick(pg, True)
        seen = None
        start = None
        while time.monotonic() - t2 < 6.0:
            st = sample(pg)
            if st.get("paper"):
                seen = time.monotonic()
                start = {"title": st["paper"]["title"], "count": st["paper"]["count"], "choices": st["paper"]["choices"],
                         "bubble_during_paper": st.get("bubble") is not None, "clock": st.get("clock"), "served": st.get("served")}
                pg.screenshot(path=str(EVID / "f-event-paper-manual.png"))
                break
            pg.wait_for_timeout(50)
        if seen is None:
            raise TimeoutError("no event paper (seed 2) within 6s")
        tap_sel(pg, '[data-live-event-choice="1"]', True)
        tclick = time.monotonic()
        pg.wait_for_timeout(120)
        st_clicked = sample(pg)
        gone_ms = round((time.monotonic() - tclick) * 1000)
        pg.wait_for_timeout(600)
        st_after = sample(pg)
        out["manual"].update({"cid2": cid2, "start": start, "title_expected": DAY2["2"], "gone_ms_after_click": gone_ms,
                              "paper_after_click": bool(st_clicked.get("paper")), "pending_state_after": st_after.get("pendingState"),
                              "clock_after": st_after.get("clock")})
    except Exception as ex:  # noqa: BLE001
        out["manual"]["error"] = f"{type(ex).__name__}: {ex}"
    finally:
        ctx.close()
    data["f_paper"] = out

    au = out["auto"]
    start = au.get("paper_start") or {}
    ch = start.get("choices") or []
    counts = au.get("counts") or []
    clock_vals = {c[1] for c in (au.get("frozen_samples") or [])}
    ok = bool(not au.get("error") and start and start.get("title") and len([c for c in ch if c.get("vis")]) == 2
              and not start.get("bubble_during_paper") and not start.get("slot_during_paper")
              and au.get("gone_s") is not None and 5.7 <= au["gone_s"] <= 7.2
              and len(counts) >= 3 and len(clock_vals) == 1
              and clock_secs(au.get("clock_after2", "")) > clock_secs(au.get("clock_after", ""))
              and au.get("pending_state_after") is None)
    results.append({"name": "f_event_paper", "ok": ok,
                    "msg": f"AUTO seed{SEED} title={start.get('title')!r}(expect {au.get('title_expected')}) choices={[(c.get('text'), c.get('vis')) for c in ch]} bubble_during={start.get('bubble_during_paper')} counts={counts} gone_after={au.get('gone_s')}s clock_frozen={sorted(clock_vals)} clock_after={au.get('clock_after')}→{au.get('clock_after2')} pending_after={au.get('pending_state_after')} bubble_after={au.get('bubble_after')} err={au.get('error')}"})
    ma = out["manual"]
    mstart = ma.get("start") or {}
    ok = bool(not ma.get("error") and mstart.get("title") and len([c for c in (mstart.get("choices") or []) if c.get("vis")]) == 2
              and ma.get("paper_after_click") is False and ma.get("gone_ms_after_click", 9999) <= 600
              and ma.get("pending_state_after") is None)
    results.append({"name": "f_event_paper", "ok": ok,
                    "msg": f"MANUAL seed2 title={mstart.get('title')!r}(expect {ma.get('title_expected')}) choices={[(c.get('text'), c.get('vis')) for c in (mstart.get('choices') or [])]} bubble_during={mstart.get('bubble_during_paper')} gone_after_click_ms={ma.get('gone_ms_after_click')} pending_after={ma.get('pending_state_after')} err={ma.get('error')}"})


LAYOUT_JS = r"""
() => {
  const root=document.querySelector('[data-flow="daily"]');
  const vis=e=>{if(!e)return false;const cs=getComputedStyle(e);const r=e.getBoundingClientRect();return cs.display!=='none'&&cs.visibility!=='hidden'&&r.width>0&&r.height>0};
  const rr=r=>({x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),right:+r.right.toFixed(1),bottom:+r.bottom.toFixed(1)});
  const overlap=(a,b)=>!(a.right<=b.left+0.5||a.left>=b.right-0.5||a.bottom<=b.top+0.5||a.top>=b.bottom-0.5);
  const top=root.querySelector('[data-live-top]'), bottom=root.querySelector('[data-live-bottom]'), stage=root.querySelector('[data-live-stage]');
  const bubble=root.querySelector('[data-live-bubble]'), slot=root.querySelector('[data-live-hand]');
  const buttons=[...root.querySelectorAll('button')].filter(b=>vis(b)).map(b=>{const r=b.getBoundingClientRect();const t=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);return {kind:b.dataset.handKind||'',live:('liveBubble' in b.dataset)?'bubble':('liveHand' in b.dataset)?'slot':('liveClose' in b.dataset)?'close':('livePace' in b.dataset)?'pace':'other',text:(b.innerText||'').trim().slice(0,16),w:+r.width.toFixed(1),h:+r.height.toFixed(1),hit:!!t&&(t===b||b.contains(t)),disabled:!!b.disabled}});
  const texts=[...root.querySelectorAll('*')].filter(e=>vis(e)&&e.children.length===0&&(e.textContent||'').trim()).length;
  const tr=top.getBoundingClientRect(), br=bottom.getBoundingClientRect(), sr=stage.getBoundingClientRect();
  const bb=bubble&&vis(bubble)?bubble.getBoundingClientRect():null;
  const canvas=document.querySelector('#game canvas');
  const cr=root.getBoundingClientRect();
  let bubbleInfo=null;
  if(bb){ bubbleInfo={...rr(bb), inStage:bb.top>=sr.top-0.5&&bb.bottom<=sr.bottom+0.5&&bb.left>=sr.left-0.5&&bb.right<=sr.right+0.5,
      overlapTop:overlap(bb,tr), overlapBottom:overlap(bb,br), overViewport: bb.right>innerWidth+0.5||bb.bottom>innerHeight+0.5||bb.left<-0.5||bb.top<-0.5}; }
  return {inner:{w:innerWidth,h:innerHeight}, overflowX: document.documentElement.scrollWidth>innerWidth+1 || root.scrollWidth>root.clientWidth+1,
    root: rr(cr), stage:rr(sr), top:rr(tr), bottom:rr(br), bubble:bubbleInfo, buttons, texts,
    slotText: slot&&vis(slot)?(slot.innerText||'').trim():null,
    canvas: canvas?{w:+canvas.getBoundingClientRect().width.toFixed(1), h:+canvas.getBoundingClientRect().height.toFixed(1)}:null,
    canvasVisible: (()=>{ if(!canvas)return false; const r=canvas.getBoundingClientRect(); return r.width>0&&r.height>0&&getComputedStyle(canvas).visibility==='visible'; })()
  };
}
"""


def run_layouts(browser, base: str, results: list, data: dict):
    out = {}
    views = [(360, 800, True), (375, 667, True), (390, 844, True), (430, 932, True), (1440, 900, False)]
    for (w, h, mob) in views:
        label = f"{w}x{h}"
        rec = {"error": None}
        try:
            ctx, pg, cid, t0 = enter_live_ctx(browser, base, w, h, mob, arm="B", pace="fast")
            try:
                pg.wait_for_timeout(140)
                m = pg.evaluate(LAYOUT_JS)
                rec.update(m)
                pg.screenshot(path=str(EVID / f"i-layout-{label}.png"))
            finally:
                ctx.close()
        except Exception as ex:  # noqa: BLE001
            rec["error"] = f"{type(ex).__name__}: {ex}"
        out[label] = rec
        if rec.get("error"):
            results.append({"name": "i_layout", "ok": False, "msg": f"{label} error={rec['error']}"})
            continue
        btns = rec.get("buttons") or []
        bad_touch = [b for b in btns if b.get("live") in ("bubble", "slot", "close", "pace") and (b["w"] < 43.5 or b["h"] < 43.5 or not b.get("hit"))]
        kinds = [b.get("live") for b in btns]
        resident = [b for b in btns if b.get("live") in ("slot", "close", "pace")]
        bub = rec.get("bubble")
        ok = (not rec.get("overflowX") and bool(bub) and not bub.get("overlapTop") and not bub.get("overlapBottom") and bub.get("inStage")
              and not bub.get("overViewport") and not bad_touch and len(resident) <= 3 and len(btns) <= 10 and rec.get("texts", 999) <= 45
              and (w != 1440 or rec.get("canvas", {}).get("h", 0) >= 630))
        results.append({"name": "i_layout", "ok": ok,
                        "msg": f"{label} overflowX={rec.get('overflowX')} bubble={bub} buttons={[(b.get('live'), b.get('kind'), b['w'], b['h'], b.get('hit')) for b in btns]} resident={len(resident)}<=3 texts={rec.get('texts')}<=45 canvas={rec.get('canvas')} err={rec.get('error')}"})
    data["layouts"] = out


def quick_early(browser, base: str, arm: str, secs: float = 1.3):
    ctx, pg, cid, t0 = enter_live_ctx(browser, base, 360, 800, True, arm=arm, pace="fast")
    kinds: list[str] = []
    first_t = None
    try:
        while time.monotonic() - t0 < secs:
            st = sample(pg)
            b = st.get("bubble")
            if b:
                k = b.get("kind") or ""
                if k not in kinds:
                    kinds.append(k)
                if first_t is None:
                    first_t = round(time.monotonic() - t0, 2)
            pg.wait_for_timeout(45)
    finally:
        ctx.close()
    return {"arm": arm, "kinds_first_1_3s": kinds, "first_bubble_t": first_t}


def run_mutate(browser, base: str) -> int:
    orig = HAND_TS.read_text(encoding="utf-8")
    old, new = MUT_ALL_OK if MUTATE == "all-ok" else MUT_NO_ARM
    if old not in orig:
        print("mutation anchor not found in hand.ts:", MUTATE, flush=True)
        return 3
    mut = orig.replace(old, new, 1)
    EVID.mkdir(parents=True, exist_ok=True)
    try:
        HAND_TS.write_text(mut, encoding="utf-8")
        time.sleep(0.9)  # 等 vite dev 重编译
        arm = "C" if MUTATE == "all-ok" else "A"
        rec = quick_early(browser, base, arm=arm, secs=1.4)
    finally:
        HAND_TS.write_text(orig, encoding="utf-8")
    restored = HAND_TS.read_text(encoding="utf-8") == orig
    if MUTATE == "all-ok":
        red = "frenzy" in rec["kinds_first_1_3s"] or "serve" in rec["kinds_first_1_3s"]
        name = "a_three_bubbles"
        why = f"mutant all-ok: arm=C fast m0.. first 1.4s bubbles={rec['kinds_first_1_3s']} first_t={rec['first_bubble_t']}s —— check 恒真时 m0 就冒热卖/端碗（正样应只有 pull，29s 后才 frenzy）"
    else:
        red = len(rec["kinds_first_1_3s"]) > 0
        name = "e_cap_arms"
        why = f"mutant no-arm: arm=A (fireMax=0) fast first 1.4s bubbles={rec['kinds_first_1_3s']} first_t={rec['first_bubble_t']}s —— 忽略上限时 A 臂仍冒气泡（正样 1.4s 内应为空）"
    out = {"mutate": MUTATE, "node": rec, "red": red, "restored": restored, "check": name, "why": why}
    (EVID / f"mb87-mutate-{MUTATE}.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [f"ABLATION {MUTATE} RED-EXPECTED (hand.ts 临时改写，跑完已还原={restored})",
             f"FAILED 1/1; red={1 if red else 0}",
             f"RED {name} | {why}"]
    (EVID / f"mb87-mutate-{MUTATE}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines), flush=True)
    print(f"RESULT passed={0 if red else 1} total=1 mutate={MUTATE}", flush=True)
    return 1 if red else 2


def git(*args: str) -> str:
    import subprocess
    p = subprocess.run(["git", "-c", "safe.directory=*", *args], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.stdout.strip()


def main() -> int:
    global MUTATE
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--mutate", default="", choices=["", "all-ok", "no-arm"])
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    MUTATE = args.mutate
    EVID.mkdir(parents=True, exist_ok=True)
    probe_watchdog.arm("mb87")
    results: list[dict] = []
    data: dict = {"url": args.url, "start": START, "seed": SEED}

    def add(name, ok, msg):
        results.append({"name": name, "ok": bool(ok), "msg": msg})

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            if MUTATE:
                return run_mutate(browser, args.url)
            run_a_slow(browser, args.url, results, data)
            run_box_checks(browser, args.url, results, data, data.get("a_slow", {}))
            box_stats = (data.get("box") or {}).get("stats") or {}
            run_g_arm_a(browser, args.url, results, data, box_stats)
            run_e_arm_b(browser, args.url, results, data)
            run_d_slot_click(browser, args.url, results, data)
            run_h_reload(browser, args.url, results, data)
            run_f_paper(browser, args.url, results, data)
            run_layouts(browser, args.url, results, data)
            # k_console
            add("k_console", not PAGE_ERRORS and not CONSOLE_ERRORS,
                f"page_errors={PAGE_ERRORS[:4]} console_errors={CONSOLE_ERRORS[:4]} expected_daily_404={len(CONSOLE_EXPECTED)}")
        finally:
            browser.close()

    # z_tree_assert
    changed = [x for x in git("diff", "--name-only", START, "--").splitlines() if x]
    changed += [x for x in git("ls-files", "--others", "--exclude-standard").splitlines() if x]
    allowed = [
        r"^game/src/flow/(hand|shell|liveDay)\.ts$", r"^game/src/flow/shell\.css$",
        r"^game/src/main\.ts$", r"^game/src/render/world\.ts$",
        r"^game/tools/mb87\.test\.ts$", r"^tools/gate/mb87_probe\.py$",
        r"^game/data/evidence/mb87-2026-12-23/", r"^docs/批MB87[^/]*\.md$", r"^runs/mb87/",
    ]
    bad = [x for x in changed if not allowed_tree_change(x, tuple(allowed))]
    simdiff = git("diff", START, "--", "game/src/sim")
    add("z_tree_assert", not bad and simdiff == "", f"start={START} changed={len(changed)} bad={bad} simDiffEmpty={simdiff == ''} files={changed}")
    data.update({"changed": changed, "bad_paths": bad, "sim_diff_empty": simdiff == "", "results": results})
    total = len(results)
    passed = sum(1 for r in results if r["ok"])
    red = [r for r in results if not r["ok"]]
    data.update({"passed": passed, "total": total, "red": len(red)})
    outp = Path(args.out) if args.out else EVID / "mb87-probe.json"
    outp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"ALL PASS {passed}/{total}" if not red else f"FAILED {len(red)}/{total}", flush=True)
    for r in results:
        print(("PASS " if r["ok"] else "FAIL ") + r["name"] + " | " + r["msg"], flush=True)
    print(f"RESULT passed={passed} total={total} mutate={MUTATE or 'none'} start={START}", flush=True)
    return 0 if not red else 1


if __name__ == "__main__":
    raise SystemExit(main())
