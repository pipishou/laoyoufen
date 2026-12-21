# -*- coding: utf-8 -*-
"""MB84′ 探针：真实行情 · 方言 · 三分钟轴爽点（默认 9s 三天 + 30s 慢放）。

正常验收（最终 production preview）:
  python -X utf8 tools/gate/mb84_probe.py --url http://localhost:4250/

消融（dev 4249 热更，跑完还原源字节）:
  python -X utf8 tools/gate/mb84_probe.py --url http://localhost:4249/ --mutate pops
  python -X utf8 tools/gate/mb84_probe.py --url http://localhost:4249/ --mutate market
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError, sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
EVID = GAME / "data" / "evidence" / "mb84-2026-12-21"
SHELL_TS = GAME / "src" / "flow" / "shell.ts"
MARKET_TS = GAME / "src" / "flow" / "market.ts"
sys.path.insert(0, str(HERE))
import probe_watchdog  # noqa: E402

DEFAULT_URL = "http://localhost:4250/"
RUN_MS = 9000
SPEED_FAST = 900
MOBILE = [(360, 800), (375, 667), (390, 844)]
DESKTOP = (1440, 900)
ORDER = [
    "a_market", "b_dialect", "c_beats", "d_evening", "e_fire", "f_slow",
    "g_mobile", "h_desktop", "i_console", "j_tree",
]

CHECKS: dict[str, list[tuple[str, bool]]] = {}
ROWS: list[dict] = []
PAGE_ERRORS: list[str] = []
CONSOLE_ERRORS: list[str] = []
CONSOLE_ALLOWED: list[str] = []

TRACKER_JS = r"""
(() => {
  if (window.__mb84Pops) return;
  const T = {seq: 0, live: {}, day: null, runSeenAt: null, raf: 0};
  window.__mb84Pops = T;
  const visible = (e) => {
    const c = getComputedStyle(e), r = e.getBoundingClientRect();
    return c.display !== 'none' && c.visibility !== 'hidden' && +c.opacity > 0.05 && r.width > 1 && r.height > 1;
  };
  const scan = (now) => {
    const root = document.querySelector('[data-flow="daily"]');
    if (root && root.dataset.act === 'running') {
      const day = String(root.dataset.day);
      if (T.day !== day) { T.day = day; T.runSeenAt = now; }
      const present = new Set();
      for (const e of Array.from(document.querySelectorAll('[data-flow-pops] .pop-text'))) {
        let id = e.dataset.probeId;
        if (!id) {
          id = String(++T.seq); e.dataset.probeId = id;
          T.live[id] = {id, day, kind: e.dataset.beatKind || '', legacyKind: e.dataset.popKind || '',
            cls: String(e.className || ''), text: e.textContent || '', praise: e.hasAttribute('data-beat-praise'),
            pointer: getComputedStyle(e).pointerEvents, first: null, last: null, visibleSamples: 0, goneAt: null};
        }
        present.add(id);
        const rec = T.live[id];
        if (visible(e)) {
          if (rec.first == null) rec.first = now;
          rec.last = now; rec.visibleSamples += 1;
        }
      }
      for (const rec of Object.values(T.live)) {
        if (rec.day === day && rec.goneAt == null && rec.first != null && !present.has(rec.id)) rec.goneAt = now;
      }
    }
    T.raf = requestAnimationFrame(scan);
  };
  T.reset = () => { T.live = {}; T.day = null; T.runSeenAt = null; };
  T.snapshot = (day) => Object.values(T.live).filter((r) => r.day === String(day)).map((r) => ({
    ...r, firstAfter: r.first != null && T.runSeenAt != null ? Math.max(0, r.first - T.runSeenAt) : null,
  }));
  T.raf = requestAnimationFrame(scan);
})();
"""

SNAP_JS = r"""
() => {
  const root = document.querySelector('[data-flow="daily"]');
  if (!root) return {missing: true};
  const R = (e) => { const r = e.getBoundingClientRect(); return {x:+r.x.toFixed(1), y:+r.y.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1), right:+r.right.toFixed(1), bottom:+r.bottom.toFixed(1)}; };
  const vis = (e) => { const c = getComputedStyle(e), r = e.getBoundingClientRect(); return c.display !== 'none' && c.visibility !== 'hidden' && +c.opacity > 0.05 && r.width > 0 && r.height > 0; };
  const controls = Array.from(root.querySelectorAll('button, [role="button"], [role="link"], [role="switch"], a[href], input:not([type="hidden"])')).filter(vis).map((e) => {
    const r = R(e); const cx = r.x + r.w / 2, cy = r.y + r.h / 2; const hit = document.elementFromPoint(cx, cy);
    return {tag:e.tagName, text:(e.innerText || e.getAttribute('aria-label') || '').trim().slice(0, 36), rect:r,
      disabled: !!e.disabled || e.getAttribute('aria-disabled') === 'true', hit: !!hit && (hit === e || e.contains(hit))};
  });
  const texts = []; const clipped = []; let minFont = 999;
  for (const e of Array.from(root.querySelectorAll('*')).filter(vis)) {
    if (e.closest('.pop-text')) continue;
    const hasText = Array.from(e.childNodes).some((n) => n.nodeType === 3 && (n.textContent || '').trim());
    if (!hasText) continue;
    const c = getComputedStyle(e), r = R(e), fs = parseFloat(c.fontSize);
    minFont = Math.min(minFont, fs);
    const label = (e.tagName.toLowerCase()) + '.' + Array.from(e.classList).slice(0, 3).join('.') + ':' + (e.textContent || '').trim().slice(0, 18);
    if (e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1) clipped.push('cut:' + label);
    if (r.x < -1 || r.right > innerWidth + 1) clipped.push('bounds:' + label);
    texts.push({label, rect:r, font:fs});
  }
  return {act:root.dataset.act, day:root.dataset.day, viewport:[innerWidth, innerHeight],
    docSW:document.documentElement.scrollWidth, rootSW:root.scrollWidth, rootCW:root.clientWidth,
    controls, clipped, minFont:+minFont.toFixed(2), texts, primaries:root.querySelectorAll('.daily-primary').length};
}
"""

MORNING_JS = r"""
() => {
  const root = document.querySelector('[data-flow="daily"]'), node = root && root.querySelector('[data-local-market]');
  const greet = root && root.querySelector('[data-flow-greet]'), btn = root && root.querySelector('[data-flow-dialect]');
  return {act:root && root.dataset.act, day:root && root.dataset.day, market:node && node.innerText.trim(), marketVisible:!!node && getComputedStyle(node).display !== 'none',
    greet:greet && greet.innerText.trim(), brief:root ? Array.from(root.querySelectorAll('[data-flow-brief]')).map((e) => e.innerText.trim()) : [],
    aria:btn && (btn.getAttribute('aria-checked') ?? btn.getAttribute('aria-pressed')), role:btn && btn.getAttribute('role'), dialectText:btn && btn.innerText.trim(), stored:localStorage.getItem('laoyou.ai.dialect'),
    saved:JSON.parse(localStorage.getItem('laoyou.daily.v1') || '{}')};
}
"""

EVENING_JS = r"""
() => {
  const root = document.querySelector('[data-flow="daily"]');
  const pick = (s) => root && root.querySelector(s);
  const txt = (s) => { const e = pick(s); return e ? e.innerText.trim() : ''; };
  const label = (s) => { const e = pick(s); return e && e.previousElementSibling ? e.previousElementSibling.innerText.trim() : ''; };
  return {act:root && root.dataset.act, day:root && root.dataset.day,
    best:txt('[data-flow-best]'), hook:txt('[data-flow-hook]'), headline:txt('[data-flow-headline]'),
    bestVoice:pick('[data-flow-best]') && pick('[data-flow-best]').dataset.aiVoice,
    hookVoice:pick('[data-flow-hook]') && pick('[data-flow-hook]').dataset.aiVoice,
    bestLabel:label('[data-flow-best]'), hookLabel:label('[data-flow-hook]'),
    stats:['revenue','served','cash','score'].map((k) => ({k, text:txt('[data-flow-stat="' + k + '"]')})),
    popsLeft:Array.from(document.querySelectorAll('.pop-text')).filter((e) => +getComputedStyle(e).opacity > 0.05).length,
    stored:JSON.parse(localStorage.getItem('laoyou.daily.v1') || '{}')};
}
"""

FIRE_JS = r"""
() => {
  const b = document.querySelector('[data-flow-fire]'); if (!b) return {missing:true};
  const r = b.getBoundingClientRect(), hit = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
  const layer = document.querySelector('[data-flow-pops]');
  return {hit:!!hit && (hit === b || b.contains(hit)), hitTag:hit ? hit.tagName + '.' + hit.className : '', disabled:!!b.disabled, arm:b.dataset.arm || '',
    rect:{x:+r.x.toFixed(1), y:+r.y.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1)},
    buttonPointer:getComputedStyle(b).pointerEvents, layerPointer:layer ? getComputedStyle(layer).pointerEvents : ''};
}
"""


def add(group: str, ok: bool, detail: str) -> None:
    CHECKS.setdefault(group, []).append((detail, bool(ok)))


def url_with(base: str, **updates: str) -> str:
    u = urlsplit(base if base.endswith("/") else base + "/")
    q = dict(parse_qsl(u.query, keep_blank_values=True))
    for k, v in updates.items():
        if v == "":
            q.pop(k, None)
        else:
            q[k] = v
    return urlunsplit((u.scheme, u.netloc, u.path, urlencode(q), u.fragment))


def new_page(browser, w: int, h: int, mobile: bool):
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile,
                              device_scale_factor=1, locale="zh-CN")
    ctx.add_init_script(TRACKER_JS)
    pg = ctx.new_page()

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
        # 离线验收没有 AI 后端：旧的 /laoyou-api/* 与 narrative 默认同源 /daily 的 404
        # 都是资源请求噪声，只计数放行；页面 JS 异常另走 PAGE_ERRORS，绝不放行。
        if "/laoyou-api/" in loc or "/laoyou-api/" in text or urlsplit(loc).path == "/daily":
            CONSOLE_ALLOWED.append((loc + " " + text)[:240])
        else:
            CONSOLE_ERRORS.append((loc + " " + text)[:500])

    pg.on("pageerror", on_err)
    pg.on("console", on_console)
    return ctx, pg


def js_click(pg, sel: str) -> bool:
    return bool(pg.evaluate("(s)=>{const e=document.querySelector(s); if(!e)return false; e.click(); return true;}", sel))


def tap_sel(pg, sel: str, mobile: bool, timeout: int = 8000) -> None:
    el = pg.locator(sel).first
    el.wait_for(state="visible", timeout=timeout)
    el.scroll_into_view_if_needed(timeout=4000)
    box = el.bounding_box(timeout=5000)
    if not box:
        raise RuntimeError("no box " + sel)
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    if mobile:
        pg.touchscreen.tap(x, y)
    else:
        pg.mouse.click(x, y)


def wait_act(pg, act: str, timeout: int = 8000) -> None:
    pg.wait_for_function(
        "(a)=>{const r=document.querySelector('[data-flow=\"daily\"]');return !!r&&r.dataset.act===a&&!!document.querySelector('[data-flow-act=\"'+a+'\"]')}",
        arg=act, timeout=timeout,
    )


def enter_daily(pg, url: str, mobile: bool) -> None:
    # dev 热变更时 Vite 可能正在整页重载；全新 setup 重来一次，绝不在半途重复点同一个按钮。
    for attempt in range(2):
        try:
            pg.goto(url, wait_until="load", timeout=30000)
            pg.wait_for_selector(".sitecard", timeout=25000)
            js_click(pg, '[data-site="alley"]')
            pg.wait_for_selector("[data-chips] .chip", timeout=8000)
            pg.wait_for_timeout(350)
            js_click(pg, "[data-chips] .chip")
            pg.wait_for_timeout(350)
            pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
            tap_sel(pg, "[data-open]", mobile)
            pg.wait_for_selector('[data-flow="daily"]', timeout=15000)
            wait_act(pg, "morning")
            pg.wait_for_timeout(250)
            return
        except PlaywrightTimeoutError:
            if attempt == 1:
                raise
            pg.wait_for_timeout(1200)


def snap(pg) -> dict:
    return pg.evaluate(SNAP_JS)


def check_layout(group: str, label: str, d: dict, mobile: bool = True) -> None:
    if d.get("missing"):
        add(group, False, label + " daily shell missing")
        return
    add(group, d["docSW"] <= d["viewport"][0] + 1 and d["rootSW"] <= d["rootCW"] + 1,
        f"{label} overflow doc={d['docSW']}/{d['viewport'][0]} root={d['rootSW']}/{d['rootCW']}")
    add(group, not d["clipped"], f"{label} clipped={d['clipped']}")
    tiny = [c for c in d["controls"] if not c["disabled"] and (c["rect"]["w"] < 43.5 or c["rect"]["h"] < 43.5)]
    add(group, not tiny, f"{label} touch<44 {[(c['text'], round(c['rect']['w'],1), round(c['rect']['h'],1)) for c in tiny]}")
    miss = [c["text"] for c in d["controls"] if not c["disabled"] and not c["hit"]]
    add(group, not miss, f"{label} controls not hit={miss}")
    if mobile:
        add(group, d["minFont"] >= 12, f"{label} minFont={d['minFont']}")
    if d["act"] in ("morning", "evening"):
        add(group, d["primaries"] == 1, f"{label} primary={d['primaries']} controls={len(d['controls'])}")


def pop_metrics(records: list[dict]) -> dict:
    visible = sorted([r for r in records if r.get("first") is not None], key=lambda r: r["first"])
    times = [r.get("firstAfter") for r in visible]
    gaps = [times[i] - times[i - 1] for i in range(1, len(times))]
    durations = [(r["last"] - r["first"]) for r in visible]
    return {"count": len(visible), "firstMs": round(times[0], 1) if times else None,
            "maxGapMs": round(max(gaps), 1) if gaps else 0, "durationsMs": [round(x, 1) for x in durations],
            "allKinds": all(bool(r.get("kind")) for r in records),
            "kinds": sorted(set(r.get("kind", "") for r in records)), "combos": sum("combo" in r.get("cls", "").split() for r in records),
            "praises": sum(bool(r.get("praise")) for r in records),
            "allPointerNone": all(r.get("pointer") == "none" for r in records),
            "texts": [r.get("text", "")[:80] for r in visible],
            "records": visible}


def check_pops(group: str, label: str, m: dict, combo: bool = True) -> None:
    add(group, m["count"] >= 3, f"{label} visible={m['count']} (>=3)")
    add(group, m["firstMs"] is not None and m["firstMs"] <= 6000, f"{label} first={m['firstMs']}ms (<=6000)")
    add(group, m["count"] >= 2 and m["maxGapMs"] <= 20000, f"{label} maxGap={m['maxGapMs']}ms (<=20000) spans={m['durationsMs']}")
    add(group, m["count"] >= 3 and all(x >= 1200 for x in m["durationsMs"]), f"{label} each visible>=1200ms {m['durationsMs']}")
    add(group, m["allKinds"] and m["allPointerNone"], f"{label} data-beat-kind every={m['allKinds']} pointer none={m['allPointerNone']} kinds={m['kinds']}")
    if combo:
        add(group, m["combos"] >= 1 and m["praises"] >= 1, f"{label} combo={m['combos']} praise={m['praises']}")


def run_layout_case(browser, url: str, w: int, h: int, mobile: bool, group: str) -> None:
    ctx, pg = new_page(browser, w, h, mobile)
    label = f"{w}x{h}"
    try:
        enter_daily(pg, url_with(url, mode="daily", runspeed=str(SPEED_FAST)), mobile)
        check_layout(group, label + " morning", snap(pg), mobile)
        tap_sel(pg, '[data-flow-cta="to-cards"]', mobile)
        wait_act(pg, "cards")
        pg.wait_for_timeout(120)
        check_layout(group, label + " cards", snap(pg), mobile)
        tap_sel(pg, "button[data-card-id]", mobile)
        wait_act(pg, "running")
        pg.wait_for_timeout(140)
        check_layout(group, label + " running", snap(pg), mobile)
        wait_act(pg, "evening", timeout=SPEED_FAST + 4000)
        pg.wait_for_timeout(120)
        check_layout(group, label + " evening", snap(pg), mobile)
    finally:
        ctx.close()


def run_primary(browser, url: str, days: int, full: bool) -> dict:
    ctx, pg = new_page(browser, 360, 800, True)
    data: dict = {"days": [], "screenshots": []}
    try:
        enter_daily(pg, url_with(url, mode="daily"), True)
        m0 = pg.evaluate(MORNING_JS)
        data["initialMarket"] = m0.get("market")
        check_layout("g_mobile", "360x800 morning", snap(pg), True)
        if full:
            pg.screenshot(path=str(EVID / "360x800-morning.png"))
            data["screenshots"].append("360x800-morning.png")

        # 方言：默认普通话 → 点成南宁话 → 刷新保持 → 切回普通话继续跑三天。
        original = m0
        add("b_dialect", original.get("act") == "morning" and bool(original.get("greet")) and original.get("aria") == "false",
            f"default greet={original.get('greet')!r} aria={original.get('aria')} stored={original.get('stored')!r}")
        tap_sel(pg, "[data-flow-dialect]", True)
        pg.wait_for_function("(old)=>document.querySelector('[data-flow-greet]').innerText.trim()!==old", arg=original.get("greet"), timeout=6000)
        pg.wait_for_timeout(120)
        changed = pg.evaluate(MORNING_JS)
        add("b_dialect", bool(changed.get("greet")) and changed.get("greet") != original.get("greet") and changed.get("stored") == "dialect" and changed.get("aria") == "true",
            f"after tap greet={changed.get('greet')!r} aria={changed.get('aria')} stored={changed.get('stored')!r}")
        if full:
            pg.screenshot(path=str(EVID / "360x800-dialect.png"))
            data["screenshots"].append("360x800-dialect.png")
        pg.reload(wait_until="load")
        wait_act(pg, "morning")
        pg.wait_for_timeout(250)
        reloaded = pg.evaluate(MORNING_JS)
        add("b_dialect", reloaded.get("greet") == changed.get("greet") and reloaded.get("stored") == "dialect" and reloaded.get("aria") == "true",
            f"after reload greet={reloaded.get('greet')!r} stored={reloaded.get('stored')!r}")
        tap_sel(pg, "[data-flow-dialect]", True)
        pg.wait_for_function("(want)=>document.querySelector('[data-flow-greet]').innerText.trim()===want", arg=original.get("greet"), timeout=6000)
        pg.wait_for_timeout(100)
        back = pg.evaluate(MORNING_JS)
        add("b_dialect", back.get("greet") == original.get("greet") and back.get("stored") == "mandarin", f"back to mandarin stored={back.get('stored')!r}")

        start = pg.evaluate(MORNING_JS)
        start_day = int((start.get("saved") or {}).get("day", 0))
        for offset in range(days):
            day = start_day + offset
            wait_act(pg, "morning")
            add("c_beats", int((pg.evaluate(MORNING_JS)).get("day", -1)) == day, f"day{day} morning data-day")
            pg.evaluate("()=>window.__mb84Pops.reset()")
            tap_sel(pg, '[data-flow-cta="to-cards"]', True)
            wait_act(pg, "cards")
            pg.wait_for_timeout(120)
            if offset == 0:
                check_layout("g_mobile", "360x800 cards", snap(pg), True)
                if full:
                    pg.screenshot(path=str(EVID / "360x800-cards.png"))
                    data["screenshots"].append("360x800-cards.png")
            tap_sel(pg, "button[data-card-id]", True)
            wait_act(pg, "running")
            pg.wait_for_timeout(180)
            fire = pg.evaluate(FIRE_JS)
            # MB85′ 默认臂 A 的可选添火按钮按实验设计禁用；命中层测试仍有效：浮字不得盖住按钮。
            fire_hittable = bool(fire.get("hit")) and fire.get("buttonPointer") == "auto" and fire.get("layerPointer") == "none"
            arm_ok = fire.get("arm") == "A" or not fire.get("disabled")
            add("e_fire", (not fire.get("missing")) and fire_hittable and arm_ok,
                f"day{day} fire hit={fire.get('hit')} at={fire.get('hitTag')} ptr={fire.get('buttonPointer')} layer={fire.get('layerPointer')} arm={fire.get('arm')} disabled={fire.get('disabled')} rect={fire.get('rect')}")
            if offset == 0:
                check_layout("g_mobile", "360x800 running", snap(pg), True)
                if full:
                    pg.screenshot(path=str(EVID / "360x800-running.png"))
                    data["screenshots"].append("360x800-running.png")
            wait_act(pg, "evening", timeout=RUN_MS + 5000)
            pg.wait_for_timeout(60)
            recs = pg.evaluate("(d)=>window.__mb84Pops.snapshot(d)", day)
            pm = pop_metrics(recs)
            check_pops("c_beats", f"day{day}", pm, combo=False)
            ev = pg.evaluate(EVENING_JS)
            ev_check = {}
            for field in ("best", "hook", "headline"):
                value = (ev.get(field) or "").strip()
                ev_check[field] = value
                add("d_evening", bool(value), f"day{day} {field} nonempty ({len(value)}字)")
            add("d_evening", ev.get("bestVoice") == "evening-best" and ev.get("hookVoice") == "evening-hook",
                f"day{day} voice attrs best={ev.get('bestVoice')} hook={ev.get('hookVoice')}")
            add("d_evening", ev.get("bestLabel") == "今日之最" and ev.get("hookLabel") == "明日预告",
                f"day{day} labels best={ev.get('bestLabel')!r} hook={ev.get('hookLabel')!r}")
            add("d_evening", ev.get("popsLeft") == 0 and ev.get("stats") and all(s["text"] for s in ev["stats"]), f"day{day} stats={ev.get('stats')} leftover pops={ev.get('popsLeft')}")
            if offset == 0:
                check_layout("g_mobile", "360x800 evening", snap(pg), True)
                if full:
                    pg.screenshot(path=str(EVID / "360x800-evening.png"))
                    data["screenshots"].append("360x800-evening.png")
            data["days"].append({"day": day, "pops": {k: v for k, v in pm.items() if k != "records"}, "fire": fire,
                                 "evening": {k: ev.get(k) for k in ("best", "hook", "headline", "bestVoice", "hookVoice", "bestLabel", "hookLabel", "stats")}})
            if offset == days - 1 and not full:
                break
            tap_sel(pg, '[data-flow-cta="next-day"]', True)
            wait_act(pg, "morning")
            pg.wait_for_timeout(180)
            saved_now = pg.evaluate(MORNING_JS)
            add("c_beats", int(saved_now.get("day", -1)) == day + 1 and int((saved_now.get("saved") or {}).get("day", -1)) == day + 1,
                f"after day{day} next morning data-day={saved_now.get('day')} saved.day={(saved_now.get('saved') or {}).get('day')}")

        total = sum(d["pops"]["count"] for d in data["days"])
        combos = sum(d["pops"]["combos"] for d in data["days"])
        praises = sum(d["pops"]["praises"] for d in data["days"])
        add("c_beats", total >= 3 * days and combos >= 1 and praises >= 1,
            f"{days}天合计 visible={total} combo={combos} praise={praises} perDay={[d['pops']['count'] for d in data['days']]}")

        if full:
            # 晨报 DOM 真行情：同一个 daily 壳，只变确定性 state（playerId+month+day），不调 AI 判行情。
            cases = [
                ("回南天", {"playerId": "mb84-probe-1", "month": 1, "day": 7}),
                ("台风外围", {"playerId": "mb84-probe-1", "month": 7, "day": 12}),
            ]
            seen = []
            for name, fields in cases:
                changed_state = pg.evaluate("(f)=>{const s=window.__laoyou.state; Object.assign(s,f); window.__laoyou.refresh(); return {pid:s.playerId,month:s.month,day:s.day};}", fields)
                pg.wait_for_timeout(140)
                mm = pg.evaluate(MORNING_JS)
                text = mm.get("market") or ""
                seen.append(text)
                add("a_market", mm.get("act") == "morning" and mm.get("marketVisible") and "南宁" in text and name in text,
                    f"{name} DOM={text!r} state={changed_state}")
                if name == "回南天":
                    pg.screenshot(path=str(EVID / "360x800-market.png"))
                    data["screenshots"].append("360x800-market.png")
            add("a_market", len(set(seen)) == 2 and "平常天" not in "".join(seen), f"两日文案不同 {seen}")
            data["markets"] = seen
        return data
    finally:
        ctx.close()


def run_slow(browser, url: str) -> dict:
    ctx, pg = new_page(browser, 360, 800, True)
    try:
        enter_daily(pg, url_with(url, mode="daily", runspeed="30000"), True)
        day = int(pg.evaluate(MORNING_JS).get("day", 1))
        pg.evaluate("()=>window.__mb84Pops.reset()")
        tap_sel(pg, '[data-flow-cta="to-cards"]', True)
        wait_act(pg, "cards")
        tap_sel(pg, "button[data-card-id]", True)
        wait_act(pg, "running")
        pg.wait_for_selector(".pop-text", state="visible", timeout=6000)
        pg.wait_for_timeout(180)
        pg.screenshot(path=str(EVID / "360x800-running-slow.png"))
        wait_act(pg, "evening", timeout=30000 + 8000)
        pg.wait_for_timeout(60)
        pm = pop_metrics(pg.evaluate("(d)=>window.__mb84Pops.snapshot(d)", day))
        check_pops("f_slow", "30s慢放", pm, combo=False)
        return {"speedMs": 30000, "day": day, "pops": {k: v for k, v in pm.items() if k != "records"}}
    finally:
        ctx.close()


def git(args: list[str]) -> str:
    p = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.stdout.strip()


def tree_check() -> None:
    sim_diff = [x for x in git(["diff", "--name-only", "main", "--", "game/src/sim", "server/app.py"]).splitlines() if x.strip()]
    add("j_tree", not sim_diff, f"forbidden sim/server diff={sim_diff}")
    changed = [x.replace("\\", "/") for x in (git(["diff", "--name-only", "main"]) + "\n" + git(["ls-files", "--others", "--exclude-standard"])).splitlines() if x.strip()]
    allowed_exact = {
        "game/src/flow/beats.ts", "game/src/flow/runDay.ts", "game/src/flow/shell.ts", "game/src/flow/shell.css",
        "game/src/flow/template.ts", "game/src/flow/narrative.ts", "game/src/flow/market.ts", "game/src/flow/types.ts",
        "game/tools/mb84.test.ts", "tools/gate/mb84_probe.py",
        "game/src/ui/fonts/fusion-pixel-12px-proportional-sc.woff2",
        "docs/批MB84-爽点节拍与本土化-2026-12-21.md",
        "runs/mb84/01-计划.md",
    }
    allowed_prefix = ("game/data/evidence/mb84-2026-12-21/",)
    bad = [x for x in changed if x not in allowed_exact and not x.startswith(allowed_prefix)]
    add("j_tree", not bad, f"tracked+untracked changes={len(changed)} bad_paths={bad}")
    add("j_tree", not [x for x in changed if ".tmp_" in x], "no temp files tracked/untracked")


def run_probe(url: str, full: bool = True, quick_mutation: str = "") -> tuple[bool, dict]:
    global CHECKS, ROWS, PAGE_ERRORS, CONSOLE_ERRORS, CONSOLE_ALLOWED
    CHECKS = {}; ROWS = []; PAGE_ERRORS = []; CONSOLE_ERRORS = []; CONSOLE_ALLOWED = []
    data: dict = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            if quick_mutation == "market":
                # 只需晨报两日对照：走 primary 的方言/无行情就会被 market 消融打红。
                data["primary"] = run_primary(browser, url, days=1, full=True)
            else:
                days = 3 if full else 1
                data["primary"] = run_primary(browser, url, days=days, full=full)
                if full:
                    data["slow"] = run_slow(browser, url)
                    for w, h in MOBILE[1:]:
                        run_layout_case(browser, url, w, h, True, "g_mobile")
                    run_layout_case(browser, url, DESKTOP[0], DESKTOP[1], False, "h_desktop")
                    tree_check()
        except Exception as exc:
            traceback.print_exc()
            add("i_console", False, "probe exception: " + repr(exc))
        finally:
            browser.close()
    add("i_console", not PAGE_ERRORS, f"pageerrors={len(PAGE_ERRORS)} {PAGE_ERRORS[:3]}")
    add("i_console", not CONSOLE_ERRORS, f"console_errors={len(CONSOLE_ERRORS)} allowed_api404={len(CONSOLE_ALLOWED)} {CONSOLE_ERRORS[:3]}")
    all_ok = True
    for name in ORDER:
        items = CHECKS.get(name, [])
        if not items:
            continue  # 消融只跑受影响的分组，未执行不等同于失败
        bad = [d for d, ok in items if not ok]
        ok = not bad
        detail = f"{len(items)}/{len(items)} ok" if ok else f"red {len(bad)}/{len(items)}: " + " | ".join(bad)[:1300]
        ROWS.append({"name": name, "ok": ok, "detail": detail})
        print(("PASS " if ok else "FAIL ") + name + " · " + detail, flush=True)
        all_ok = all_ok and ok
    data["rows"] = ROWS
    data["ok"] = all_ok
    return all_ok, data


def mutate_main(args) -> int:
    mode = args.mutate
    if mode == "pops":
        path, old, new, target = SHELL_TS, "host.appendChild(span);", "/* mb84 mutation: pops off */ void span;", "mutate-red-pops.txt"
    elif mode == "market":
        path, old, new, target = MARKET_TS, "const m = simTodayMarket(state);", "const m = simTodayMarket(state); if (m) return { ...ORDINARY_MARKET };", "mutate-red-market.txt"
    else:
        raise SystemExit("unknown mutate: " + mode)
    original = path.read_bytes()
    text = original.decode("utf-8")
    if text.count(old) != 1:
        raise SystemExit(f"mutation anchor count={text.count(old)} in {path}")
    print(f"MUTATE {mode}: {path.name} anchor once; running against dev hot reload", flush=True)
    try:
        path.write_bytes(text.replace(old, new).encode("utf-8"))
        time.sleep(5)
        ok, data = run_probe(args.url, full=False, quick_mutation=mode)
        (EVID / (target.replace(".txt", ".json"))).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        expected = "c_beats" if mode == "pops" else "a_market"
        rows = [r for r in data["rows"] if r["name"] not in ("i_console",)]
        failed = [r["name"] for r in rows if not r["ok"]]
        main_rows = [r for r in rows if "ok" in r["detail"] and not r["detail"].startswith("red 0/0")]
        expected_red = any(r["name"] == expected and not r["ok"] and r["detail"].startswith("red") for r in rows)
        no_exception = not any("probe exception" in r["detail"] for r in data["rows"])
        red = (not ok) and expected_red and no_exception and all(r["ok"] for r in main_rows if r["name"] != expected)
        lines = [f"MB84 mutation {mode}", f"expected RED got {'RED' if red else 'INVALID'}", f"expected_group={expected} failed={failed}", f"url={args.url}"] + [f"{r['name']} {r['ok']} {r['detail']}" for r in data["rows"]]
        (EVID / target).write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(("RED-OK mutate " if red else "MUTATION-NOT-RED ") + mode, flush=True)
        return 1 if red else 2
    finally:
        path.write_bytes(original)
        time.sleep(0.8)
        restored = path.read_bytes() == original
        print(f"RESTORED {restored} bytes={len(original)}", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--mutate", choices=["pops", "market"], default="")
    args = ap.parse_args()
    probe_watchdog.arm("mb84")
    EVID.mkdir(parents=True, exist_ok=True)
    if args.mutate:
        return mutate_main(args)
    ok, data = run_probe(args.url, full=True)
    data["url"] = args.url
    data["generatedAt"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    (EVID / "mb84-probe.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"MB84 probe {'ALL PASS' if ok else 'FAILED'} rows={sum(1 for r in ROWS if r['ok'])}/{len(ROWS)} evidence={EVID}", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
