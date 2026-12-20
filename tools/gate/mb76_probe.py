# -*- coding: utf-8 -*-
"""批 MB76′（P1299 / P1300 / P1301 / P1311）首局引导 2 探针。

跑法（dev 4253）：
  python -X utf8 tools/gate/mb76_probe.py --url http://localhost:4253/
  python -X utf8 tools/gate/mb76_probe.py --url http://localhost:4253/ --mutate goal
  python -X utf8 tools/gate/mb76_probe.py --url http://localhost:4253/ --mutate coach
--mutate: goal | coach（只在 dev 上跑；红样写 evidence/mutate-red-*.txt）

检查：a_goal_visible / b_goal_clear / c_goal_cta / d_coach / e_drag_to_70 / f_back_to_hud /
      g_topping_tap / h_open_tap / i_hide_restore / j_reload_persist / k_no_overflow /
      l_desktop / size_375x667 / size_390x844 / size_430x932 / z_tree_assert / s_sim_untouched
"""
import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
EVID = GAME / "data" / "evidence" / "mb76-2026-12-19"
EVID.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(HERE))

from playwright.sync_api import sync_playwright  # noqa: E402

import dev_guard  # noqa: E402
import probe_watchdog  # noqa: E402
import probe_tree  # noqa: E402

URL = os.environ.get("PW_URL", "http://localhost:4253/")
ROWS = []
PAGE_ERRORS = []
TREE = [None]

SNAP = r"""() => {
  const V = (e) => {
    if (!e) return null;
    const r = e.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) return null;
    const cs = getComputedStyle(e);
    if (cs.visibility === 'hidden' || cs.display === 'none') return null;
    return {x: r.x, y: r.y, w: r.width, h: r.height, l: r.left, t: r.top, r: r.right, b: r.bottom};
  };
  const q = (s) => document.querySelector(s);
  const goal = q('.guide-goal'), coach = q('.guide-coach');
  const panel = q('.modal:not([hidden]) .pane[data-pane="recipe"]');
  const gText = goal && goal.querySelector('[data-guide-goal]');
  const gCta = goal && goal.querySelector('[data-guide-goal-cta]');
  const gHide = goal && goal.querySelector('[data-guide-hide]');
  const targets = [...document.querySelectorAll('.guide-target')].map(e => ({
    sel: e.getAttribute('data-param') || e.getAttribute('data-top') || e.getAttribute('data-tab') || e.id || e.tagName,
    inPane: !!panel && panel.contains(e),
    rect: V(e),
  }));
  const obstacles = [];
  ['[data-openpill]', '[data-tab]', '[data-top]', '#cook', '#float', '#right', '#tray', '#bottombar', '#topbar button', '.guide'].forEach(s => {
    document.querySelectorAll(s).forEach(e => { const r = V(e); if (r) obstacles.push({s: s, rect: r}); });
  });
  const tgt = q('.modal:not([hidden]) .pane[data-pane="recipe"] .guide-target');
  let slider = null;
  if (tgt) {
    const r = tgt.getBoundingClientRect();
    const sc = tgt.closest('.modalbody');
    let sr = null;
    if (sc) { const b = sc.getBoundingClientRect(); sr = {top: b.top, bottom: b.bottom, scrollTop: sc.scrollTop}; }
    slider = {param: tgt.getAttribute('data-param'), value: Number(tgt.value), min: Number(tgt.min), max: Number(tgt.max),
              rect: {x: r.x, y: r.y, w: r.width, h: r.height, l: r.left, t: r.top, r: r.right, b: r.bottom}, scroller: sr};
  }
  return {
    phase: window.__laoyou && window.__laoyou.state ? window.__laoyou.state.phase : null,
    vw: innerWidth, vh: innerHeight, sw: document.documentElement.scrollWidth,
    goal: goal ? {
      on: !goal.hidden, rect: V(goal), text: gText ? gText.innerText : '',
      state: goal.dataset.guideState || '', gap: goal.dataset.guideGap || '',
      scrollOk: gText ? (gText.scrollWidth <= gText.clientWidth + 1) : false,
      cta: gCta ? {on: !gCta.hidden, rect: V(gCta), text: gCta.innerText} : null,
      hide: gHide ? {rect: V(gHide)} : null,
    } : null,
    coach: coach ? {
      on: !coach.hidden, rect: V(coach), text: coach.innerText, mode: coach.dataset.guideMode || '',
      inPane: !!panel && panel.contains(coach),
      next: (() => { const n = coach.querySelector('[data-guide-next]'); return n ? {on: !n.hidden, rect: V(n), text: n.innerText} : null; })(),
      skip: (() => { const n = coach.querySelector('[data-guide-skip]'); return n ? {rect: V(n)} : null; })(),
    } : null,
    pane: panel ? V(panel) : null,
    targets: targets,
    obstacles: obstacles,
    restore: V(q('.guiderestore')),
    guideSave: (() => { try { return localStorage.getItem('laoyou.guide.v2'); } catch (e) { return null; } })(),
    slider: slider,
  };
}"""


def check(name, cond, detail=""):
    ok = bool(cond)
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + (("  -  " + detail) if detail else ""), flush=True)
    return ok


def ov(a, b, pad=0.5):
    if not a or not b:
        return False
    return (min(a["r"], b["r"]) - max(a["l"], b["l"]) > pad) and (min(a["b"], b["b"]) - max(a["t"], b["t"]) > pad)


def in_view(rect, vw, vh):
    if not rect:
        return False
    return rect["l"] >= -1 and rect["t"] >= -1 and rect["r"] <= vw + 1 and rect["b"] <= vh + 1


def new_page(b, w, h, mobile=True):
    kw = dict(viewport={"width": w, "height": h}, accept_downloads=True, service_workers="block")
    if mobile:
        kw.update(is_mobile=True, has_touch=True, device_scale_factor=3)
    ctx = b.new_context(**kw)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: PAGE_ERRORS.append("%dx%d %s" % (w, h, str(e)[:200])))
    return ctx, pg


def boot(pg):
    pg.goto(URL, wait_until="load")
    deadline = time.time() + 40
    while time.time() < deadline:
        try:
            pg.evaluate("window.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))")
            c = pg.locator("#game canvas")
            if c.count() and c.first.is_visible():
                break
        except Exception:
            pass
        pg.wait_for_timeout(300)
    pg.wait_for_selector("#game canvas", timeout=8000)
    pg.wait_for_timeout(800)


def enter_game(pg):
    pg.wait_for_selector(".sitecard", timeout=30000)
    pg.evaluate("() => document.querySelector('.sitecard[data-site=\"alley\"]')?.click()")
    pg.wait_for_timeout(200)
    pg.evaluate("() => document.querySelector('[data-chips] .chip')?.click()")
    pg.wait_for_timeout(200)
    pg.wait_for_function(
        "() => { const b = document.querySelector('[data-open]'); return !!b && !b.disabled; }",
        timeout=10000,
    )
    pg.evaluate("() => document.querySelector('[data-open]')?.click()")
    pg.wait_for_function("() => !document.querySelector('.setup')", timeout=15000)
    pg.wait_for_timeout(500)


def snap(pg):
    return pg.evaluate(SNAP)


def tap(pg, rect, mobile=True):
    cx = rect["x"] + rect["w"] / 2.0
    cy = rect["y"] + rect["h"] / 2.0
    if mobile:
        pg.touchscreen.tap(cx, cy)
    else:
        pg.mouse.click(cx, cy)
    return cx, cy


def hit_test(pg, rect, sel):
    cx = rect["x"] + rect["w"] / 2.0
    cy = rect["y"] + rect["h"] / 2.0
    return pg.evaluate(
        """([x, y, sel]) => { const e = document.elementFromPoint(x, y); const t = sel ? document.querySelector(sel) : null;
        return !!e && (!!t && (e === t || t.contains(e))) ; }""",
        [cx, cy, sel],
    )


def drag_slider(pg, ctx, slider, target=None):
    """CDP 触摸拖：从拇指位置拖到 target（默认 = 滑杆最右端最大值）。

    批 MB79′ 适配：引导落点从「韧性 noodle:3（拉到 100 = 最大值）」变成默认「调味」页的
    「酸笋发酵 soup:0（拉到 60）」—— 拖到最右端 100 分数反而掉到 63。改成「按教练说的数拖」：
    从 coach 文案里读 (拉到|拨到|调到) N，换算成滑杆比例（等价于玩家照着教练的话拖到那一格）。
    """
    r = slider["rect"]
    v = slider["value"]
    lo, hi = slider["min"], slider["max"]
    frac = 0.0 if hi == lo else (v - lo) / (hi - lo)
    pad = 10.0
    x0 = r["l"] + pad + (r["w"] - 2 * pad) * frac
    y0 = r["t"] + r["h"] / 2.0
    if target is None:
        x1 = r["r"] - pad
    else:
        t = max(lo, min(hi, target))
        tfrac = 0.0 if hi == lo else (t - lo) / (hi - lo)
        x1 = r["l"] + pad + (r["w"] - 2 * pad) * tfrac
    cdp = ctx.new_cdp_session(pg)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x0, "y": y0, "id": 1}]})
    steps = 8
    for i in range(1, steps + 1):
        x = x0 + (x1 - x0) * i / steps
        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x, "y": y0, "id": 1}]})
        pg.wait_for_timeout(40)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    cdp.detach()
    pg.wait_for_timeout(700)


def page_overflow(pg):
    return pg.evaluate("() => document.documentElement.scrollWidth <= innerWidth + 1")


def taste_checks(tag, s):
    """MB80′ 首屏三条（a/b/c 的前半段）：数字差距 / 目标条不压控件 / CTA 够大且命中。

    原 2.0 钉的是「68 / 70」旧写法；3.0 改为两行短句「把味道从 68 调到 70+ · 还差 2 分」，
    并带 data-guide-state=need / data-guide-gap=2。判别力不变：初始 68 分场景必须可见可读、不压。
    """
    gt = (s.get("goal") or {}).get("text", "")
    g = s.get("goal") or {}
    ok_a = bool(g.get("on")) and ("70" in gt) and ("68" in gt) and ("还差 2" in gt) and g.get("state") == "need" and g.get("gap") == "2" and in_view(g.get("rect"), s["vw"], s["vh"]) and bool(g.get("scrollOk"))
    bad = [o["s"] for o in s.get("obstacles", []) if ov(g.get("rect"), o["rect"])]
    ok_b = bool(g.get("on")) and not bad
    cta = (g.get("cta") or {})
    ok_c = bool(cta.get("on")) and cta.get("rect") is not None and cta["rect"]["w"] >= 43.5 and cta["rect"]["h"] >= 43.5
    return ok_a, ok_b, ok_c, bad, gt


def run_flow(b, w=360, h=800):
    ctx, pg = new_page(b, w, h, True)
    try:
        boot(pg)
        enter_game(pg)
        pg.wait_for_timeout(700)
        s = snap(pg)
        if TREE[0] is None:
            TREE[0] = probe_tree.check_tree(pg)

        # a / b
        ok_a, ok_b, ok_c, bad, gt = taste_checks("", s)
        check("a_goal_visible", ok_a, "goal=%s" % gt[:70])
        check("b_goal_clear", ok_b, "blocked_by=%s" % (bad[:4] or "none"))

        # c 点 CTA 中心（先用 elementFromPoint 命中；点后配方面板打开）
        cta = s["goal"]["cta"]["rect"]
        hit = hit_test(pg, cta, ".guide-goal [data-guide-goal-cta]")
        tap(pg, cta, True)
        try:
            pg.wait_for_selector('.modal:not([hidden]) .pane[data-pane="recipe"]', timeout=6000)
            opened = True
        except Exception:
            opened = False
        s = snap(pg)
        check("c_goal_cta", ok_c and hit and opened, "cta=%.0fx%.0f hit=%s opened=%s" % (cta["w"], cta["h"], hit, opened))

        # d coach 在 pane 内、含 70 与 还差 2、不压目标滑杆、滑杆带 .guide-target 且在 pane 可见区
        pg.wait_for_timeout(300)
        s = snap(pg)
        c = s.get("coach") or {}
        sl = s.get("slider")
        pane = s.get("pane")
        txt = c.get("text", "")
        in_pane_box = bool(c.get("on")) and c.get("inPane") and c.get("rect") and pane and (
            c["rect"]["l"] >= pane["l"] - 1 and c["rect"]["r"] <= pane["r"] + 1 and c["rect"]["t"] >= pane["t"] - 1 and c["rect"]["b"] <= pane["b"] + 1
        )
        slider_ok = False
        if sl:
            sr = sl.get("scroller") or {}
            slider_ok = (sl["rect"]["t"] >= sr.get("top", 0) - 1 and sl["rect"]["b"] <= sr.get("bottom", 0) + 1
                         and sl["rect"]["t"] >= 0 and sl["rect"]["b"] <= s["vh"] + 1)
        no_ov = bool(c.get("on")) and sl is not None and not ov(c.get("rect"), sl.get("rect"))
        check("d_coach", in_pane_box and ("70" in txt) and ("还差 2" in txt) and slider_ok and no_ov,
              "inpane=%s text=%s slider_in_view=%s overlap=%s" % (in_pane_box, txt[:60], slider_ok, not no_ov))
        D_COACH_OK = in_pane_box and ("70" in txt) and ("还差 2" in txt) and slider_ok and no_ov

        # e CDP 触摸拖滑杆 → 达标
        if sl:
            mt = re.search(r"(?:拉到|拨到|调到)\s*(\d+)", txt)
            drag_slider(pg, ctx, sl, int(mt.group(1)) if mt else None)
        s2 = snap(pg)
        c2 = s2.get("coach") or {}
        t2 = c2.get("text", "")
        m = re.search(r"达标\s*(\d+)\s*分", t2)
        ok_e = bool(c2.get("on")) and "达标" in t2 and bool(m) and int(m.group(1)) >= 70 and bool((c2.get("next") or {}).get("on"))
        check("e_drag_to_70", ok_e, "text=%s" % t2[:60])

        # f 点 coach「回主界面」→ 面板关、回 HUD 达标绿态；3.0 只亮 [data-openpill] 一个，且不压它。
        #    旧 2.0 钉「两枚 chip 都高亮 + 回 HUD 后仍要求先点浇头」；MB80′ 改为达标后直接指开门，
        #    两枚浇头保留成可选进度，不再阻断。这里迁移为「唯一高亮=开门营业、教练指明开门、不越步」。
        nxt = (c2.get("next") or {}).get("rect")
        if nxt:
            tap(pg, nxt, True)
        pg.wait_for_timeout(800)
        s3 = snap(pg)
        c3 = s3.get("coach") or {}
        g3 = s3.get("goal") or {}
        active_targets = [t for t in s3.get("targets", []) if t.get("rect")]
        pill = next((o["rect"] for o in s3.get("obstacles", []) if o["s"] == "[data-openpill]"), None)
        pill_hl = pg.evaluate("() => !!document.querySelector('[data-openpill].guide-target')")
        focus_n = pg.evaluate("() => [...document.querySelectorAll('[data-guide-focus]')].filter(e => e.getBoundingClientRect().width > 0).length")
        no_ov3 = bool(c3.get("rect")) and pill is not None and not ov(c3.get("rect"), pill)
        ok_f = (s3.get("pane") is None) and g3.get("state") == "ok" and ("达标" in g3.get("text", "")) and ("开门" in g3.get("text", "")) \
            and bool(c3.get("on")) and ("达标" in c3.get("text", "")) and ("开门" in c3.get("text", "")) \
            and len(active_targets) == 1 and pill_hl and focus_n == 1 and no_ov3
        check("f_back_to_hud", ok_f, "goal=%s targets=%s coach=%s focus=%s" % (g3.get("text", "")[:30], [t["sel"] for t in active_targets], c3.get("text", "")[:30], focus_n))

        # g「下一步」只关面板/指路，不把 open / first20 提前记成 passed；目标达标绿，开门营业是唯一高亮。
        #    旧 g 是「真点两枚浇头→2/2」；MB80′ 把两枚浇头降为可选小步，这里迁移为「回 HUD 后仍停在开门前，不越步」。
        try:
            safe = json.loads(s3.get("guideSave") or "{}")
        except Exception:
            safe = {}
        passed_now = safe.get("passed") or []
        ok_g = pill_hl and ("open" not in passed_now) and ("first20" not in passed_now) and g3.get("state") == "ok" and ("开门" in g3.get("text", ""))
        check("g_topping_tap", ok_g, "goal=%s hl=%s passed=%s" % (g3.get("text", "")[:30], pill_hl, passed_now))

        # h 点 [data-openpill] → 营业；目标条含 20 与 0 / 20；无 CTA 覆盖；不遮 [data-tab]/#tray
        if pill:
            tap(pg, pill, True)
        pg.wait_for_timeout(900)
        s5 = snap(pg)
        g5 = s5.get("goal") or {}
        bad5 = [o["s"] for o in s5.get("obstacles", []) if o["s"] in ("[data-tab]", "#tray", "[data-openpill]") and ov(g5.get("rect"), o["rect"])]
        ok_h = s5.get("phase") == "open" and ("20" in g5.get("text", "")) and ("0 / 20" in g5.get("text", "")) \
            and not (g5.get("cta") or {}).get("on") and not bad5
        check("h_open_tap", ok_h, "phase=%s goal=%s bad=%s" % (s5.get("phase"), g5.get("text", "")[:40], bad5[:3]))

        # i 先关掉 → 全隐 + restore 可见；点 restore → 目标条回来且仍是原步
        gh = ((s5.get("goal") or {}).get("hide") or {}).get("rect")
        if gh:
            tap(pg, gh, True)
        pg.wait_for_timeout(500)
        s6 = snap(pg)
        g6 = s6.get("goal") or {}
        c6 = s6.get("coach") or {}
        hid = (not g6.get("on")) and (not c6.get("on")) and len(s6.get("targets", [])) == 0 and s6.get("restore") is not None
        rest_ok = False
        if s6.get("restore"):
            tap(pg, s6["restore"], True)
            pg.wait_for_timeout(600)
            s7 = snap(pg)
            g7 = s7.get("goal") or {}
            rest_ok = bool(g7.get("on")) and ("20" in g7.get("text", ""))
        check("i_hide_restore", hid and rest_ok, "hid=%s restore_back=%s" % (hid, rest_ok))

        # j 刷新后仍在当前步（passed 含 taste）；fresh context 点 不用教了 → reload 后全无
        pg.reload(wait_until="load")
        pg.wait_for_timeout(600)
        pg.wait_for_function("() => !!window.__laoyou", timeout=30000)
        pg.wait_for_timeout(900)
        if pg.query_selector(".setup"):
            enter_game(pg)
        pg.wait_for_timeout(700)
        s8 = snap(pg)
        saved = s8.get("guideSave") or ""
        passed_ok = ("taste" in saved) and ("topping" in saved)
        goal_back = bool((s8.get("goal") or {}).get("on"))
        # fresh context: skip
        ctx2, pg2 = new_page(b, w, h, True)
        try:
            boot(pg2)
            enter_game(pg2)
            pg2.wait_for_timeout(600)
            sk = pg2.evaluate("() => { const s = document.querySelector('.guide-coach [data-guide-skip]'); if (!s) return null; const r = s.getBoundingClientRect(); return {x:r.x,y:r.y,w:r.width,h:r.height,l:r.left,t:r.top,r:r.right,b:r.bottom}; }")
            if sk:
                tap(pg2, sk, True)
            pg2.wait_for_timeout(500)
            skip_now = pg2.evaluate("() => { const g = document.querySelector('.guide-goal'); const c = document.querySelector('.guide-coach'); return {goal: !!g && !g.hidden, coach: !!c && !c.hidden, save: localStorage.getItem('laoyou.guide.v2')}; }")
            pg2.reload(wait_until="load")
            pg2.wait_for_timeout(600)
            pg2.wait_for_function("() => !!window.__laoyou", timeout=30000)
            pg2.wait_for_timeout(800)
            s9 = snap(pg2)
            nothing = not ((s9.get("goal") or {}).get("on")) and not ((s9.get("coach") or {}).get("on"))
            ok_j = passed_ok and goal_back and in_view(None, 1, 1) is False and (sk is not None) and (not skip_now["goal"]) and (not skip_now["coach"]) and ("done" in (skip_now.get("save") or "")) and nothing
            check("j_reload_persist", ok_j, "passed=%s reload_goal=%s skip_visible=%s after_skip_goal=%s after_skip_reload_none=%s"
                  % (passed_ok, goal_back, sk is not None, skip_now["goal"], nothing))
        finally:
            ctx2.close()

        # k 无横向溢出 + 无 pageerror
        ovf = page_overflow(pg)
        check("k_no_overflow", ovf and len(PAGE_ERRORS) == 0, "overflow_ok=%s pageerrors=%d %s" % (ovf, len(PAGE_ERRORS), PAGE_ERRORS[:2]))
        pg.screenshot(path=str(EVID / "probe-360x800-open.png"))
        return D_COACH_OK
    finally:
        ctx.close()


def run_size(b, w, h):
    ctx, pg = new_page(b, w, h, True)
    try:
        boot(pg)
        enter_game(pg)
        pg.wait_for_timeout(700)
        s = snap(pg)
        ok_a, ok_b, ok_c, bad, gt = taste_checks("", s)
        cta = (s.get("goal") or {}).get("cta") or {}
        opened = False
        if cta.get("on") and cta.get("rect"):
            tap(pg, cta["rect"], True)
            pg.wait_for_timeout(800)
            opened = pg.evaluate("() => { const p = document.querySelector('.modal:not([hidden]) .pane[data-pane=\"recipe\"]'); return !!p && p.getBoundingClientRect().width > 0; }")
        s2 = snap(pg)
        c2 = s2.get("coach") or {}
        sl = s2.get("slider")
        coach_ok = bool(c2.get("on")) and bool(c2.get("inPane")) and ("70" in c2.get("text", "")) and sl is not None and not ov(c2.get("rect"), sl["rect"]) \
            and sl["rect"]["t"] >= (sl.get("scroller") or {}).get("top", 0) - 1 and sl["rect"]["b"] <= (sl.get("scroller") or {}).get("bottom", 0) + 1
        ovf = page_overflow(pg)
        check("size_%dx%d" % (w, h), ok_a and ok_b and ok_c and opened and coach_ok and ovf,
              "a=%s b=%s cta=%s open=%s coach=%s ovf=%s %s" % (ok_a, ok_b, ok_c, opened, coach_ok, ovf, bad[:2]))
    finally:
        ctx.close()


def run_desktop(b, w=1440, h=900):
    ctx, pg = new_page(b, w, h, False)
    try:
        boot(pg)
        enter_game(pg)
        pg.wait_for_timeout(700)
        s = snap(pg)
        ok_a, ok_b, ok_c, bad, gt = taste_checks("", s)
        cta = (s.get("goal") or {}).get("cta") or {}
        opened = False
        if cta.get("on") and cta.get("rect"):
            tap(pg, cta["rect"], False)
            pg.wait_for_timeout(800)
            opened = pg.evaluate("() => { const p = document.querySelector('.modal:not([hidden]) .pane[data-pane=\"recipe\"]'); return !!p && p.getBoundingClientRect().width > 0; }")
        s2 = snap(pg)
        c2 = s2.get("coach") or {}
        coach_ok = bool(c2.get("on")) and bool(c2.get("inPane")) and ("70" in c2.get("text", ""))
        ovf = page_overflow(pg)
        check("l_desktop", ok_a and ok_b and ok_c and opened and coach_ok and ovf,
              "a=%s b=%s cta=%s open=%s coach=%s %s" % (ok_a, ok_b, ok_c, opened, coach_ok, bad[:2]))
    finally:
        ctx.close()


def _changed(paths):
    import subprocess
    out = []
    try:
        r = subprocess.run(["git", "diff", "--name-only", "main", "--"] + paths, cwd=str(ROOT), capture_output=True, text=True, timeout=60)
        out = [x for x in r.stdout.splitlines() if x.strip()]
    except Exception:
        pass
    return out


# ── 消融（红样）：注入临时改动再还原 ───────────────────────────────────────────
GOAL_TS = GAME / "src" / "ui" / "guide.ts"
GOAL_CSS = GAME / "src" / "ui" / "guide.css"


def mutate(which, b):
    """两档红样：
    goal  —— 把目标条钉成 position:fixed 压在 [data-openpill] 上（b_goal_clear 必红）
    coach —— 让 coach 不挂进 pane（inPane/in_pane_box 必红 → d_coach 红）
    """
    ctx, pg = new_page(b, 360, 800, True)
    try:
        boot(pg)
        enter_game(pg)
        pg.wait_for_timeout(700)
        if which == "goal":
            pg.evaluate("""() => {
              const p = document.querySelector('[data-openpill]');
              const g = document.querySelector('.guide-goal');
              if (!p || !g) return;
              const r = p.getBoundingClientRect();
              g.style.setProperty('position', 'fixed', 'important');
              g.style.setProperty('left', (r.x - 4) + 'px', 'important');
              g.style.setProperty('top', (r.y - 4) + 'px', 'important');
              g.style.setProperty('width', (r.width + 8) + 'px', 'important');
              g.style.setProperty('z-index', '9999', 'important');
            }""")
            pg.wait_for_timeout(300)
            s = snap(pg)
            ok_a, ok_b, ok_c, bad, gt = taste_checks("", s)
            red = (not ok_b)
            detail = "b_goal_clear=%s blocked_by=%s" % (ok_b, bad[:4])
        elif which == "coach":
            # 把 coach 藏掉（等价于「coach 没挂进来」）→ d_coach 必红
            pg.add_style_tag(content=".guide-coach{display:none !important;}")
            pg.wait_for_timeout(200)
            cta = (snap(pg).get("goal") or {}).get("cta") or {}
            if cta.get("rect"):
                tap(pg, cta["rect"], True)
            pg.wait_for_timeout(800)
            s = snap(pg)
            c = s.get("coach") or {}
            d_ok = bool(c.get("on")) and bool(c.get("inPane")) and c.get("rect") is not None and ("70" in c.get("text", ""))
            red = not d_ok
            detail = "coach_on=%s inPane=%s visible=%s text=%s" % (c.get("on"), c.get("inPane"), c.get("rect") is not None, (c.get("text") or "")[:40])
        else:
            raise ValueError(which)
        line = ("FAIL mutate_%s - 消融红样成立（红，符合预期） - %s" % (which, detail)) if red else (
            "PASS mutate_%s - 消融后仍然绿（红样没红！） - %s" % (which, detail))
        print(line, flush=True)
        (EVID / ("mutate-red-%s.txt" % which)).write_text(line + "\n", encoding="utf-8")
        return 1 if red else 0
    finally:
        ctx.close()


def main():
    global URL
    probe_watchdog.arm("mb76")
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--mutate", choices=["goal", "coach"], default=None)
    args = ap.parse_args()
    URL = args.url
    print("URL", URL, "mutate=%s" % args.mutate, flush=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        if args.mutate:
            if not dev_guard.serves_source(URL, "guide-goal", "/src/ui/guide.css", 200000):
                print("SKIP：服务的是构建产物（preview），消融要在 dev 上跑", flush=True)
                b.close()
                return 0
            rc = mutate(args.mutate, b)
            b.close()
            return rc
        run_flow(b, 360, 800)
        for (w, h) in [(375, 667), (390, 844), (430, 932)]:
            run_size(b, w, h)
        run_desktop(b)
        b.close()
    if TREE[0] is not None:
        check("z_tree_assert", TREE[0][0], TREE[0][1])
    sim_changed = _changed(["game/src/sim"])
    check("s_sim_untouched", len(sim_changed) == 0, "sim 改动 %d 个 %s" % (len(sim_changed), sim_changed[:3]))
    ok_all = all(r["ok"] for r in ROWS)
    payload = {"url": URL, "ok": ok_all, "rows": ROWS, "pageErrors": PAGE_ERRORS}
    (EVID / "mb76-probe.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print("\n%d/%d PASS  %s" % (sum(1 for r in ROWS if r["ok"]), len(ROWS), "" if ok_all else "——有红"), flush=True)
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
