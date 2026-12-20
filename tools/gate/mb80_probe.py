# -*- coding: utf-8 -*-
"""批 MB80′ · 首局引导 3.0 探针（真点 / 真拖 / 真刷新，不只读源码）。

正常跑（默认 preview 4250）：
  python -X utf8 tools/gate/mb80_probe.py --url http://localhost:4250/
消融（只打 dev；红成立 exit 1，红样落 evidence/mb80-2026-12-20/）：
  python -X utf8 tools/gate/mb80_probe.py --url http://localhost:4249/ --mutate gap
  python -X utf8 tools/gate/mb80_probe.py --url http://localhost:4249/ --mutate focus

判据行：a_gap_numeric / b_goal_ok / c_single_focus / d_no_overlap / e_cta_to_taste /
  f_drag_to_open / g_open_progress / h_exits / i_reload_memory / j_finished / k_legacy_layers /
  l_clean / m_desktop_layout / z_tree_assert / s_sim_untouched / z_console_clean。
证据：mb80-2026-12-20/mb80-probe.json、mb80-measure.json、360×800 与 375×667/390×844 实拍。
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
EVID = GAME / "data" / "evidence" / "mb80-2026-12-20"
EVID.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(HERE))

from playwright.sync_api import sync_playwright  # noqa: E402

import probe_watchdog  # noqa: E402
import probe_tree  # noqa: E402

URL = os.environ.get("PW_URL", "http://localhost:4250/")
ROWS = []
RESULTS = {}
PAGE_ERRORS = []
CONSOLE_ERRORS = []
TREE = [None]
# 本地 dev/preview 没有在线试玩上报后端：/laoyou-api/playtest 的 404 是环境噪声，不是页面脚本异常。
# 静态 preview 没有后端：/laoyou-api/line 的 404 是浏览器对“离线无后端”的资源日志，
# 不是 JS console.error；应用异常另走 PAGE_ERRORS，绝不放行。dev 代理或线上不产生此项。
CONSOLE_WHITELIST = ["favicon.ico", "/laoyou-api/playtest", "/laoyou-api/line"]

SNAP = r"""() => {
  const norm = (t) => (t || '').replace(/\s+/g, ' ').trim();
  const q = (s) => document.querySelector(s);
  const V = (e) => {
    if (!e || !e.isConnected) return null;
    const r = e.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) return null;
    const cs = getComputedStyle(e);
    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity || '1') < 0.05) return null;
    if (r.right <= 0 || r.bottom <= 0 || r.left >= innerWidth || r.top >= innerHeight) return null;
    return {x:r.x, y:r.y, w:r.width, h:r.height, l:r.left, t:r.top, r:r.right, b:r.bottom};
  };
  const hitAt = (e) => {
    const r = e.getBoundingClientRect();
    const h = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
    return !!h && (h === e || e.contains(h));
  };
  const goal = q('.guide-goal'), coach = q('.guide-coach'), focus = q('[data-guide-focus]');
  const pane = q('.modal:not([hidden]) .pane[data-pane="recipe"]');
  const gText = goal && goal.querySelector('[data-guide-goal]');
  const gTitle = goal && goal.querySelector('.gg-title');
  const gSub = goal && goal.querySelector('.gg-sub');
  const cText = coach && coach.querySelector('[data-guide-coach-text]');
  const btnInfo = (e) => { const r = V(e); return r ? Object.assign(r, {text:norm(e.innerText || e.getAttribute('aria-label') || ''), hit:hitAt(e)}) : null; };
  const goalButtons = goal ? [...goal.querySelectorAll('button')].map(e => ({attr:e.hasAttribute('data-guide-goal-cta')?'cta':e.hasAttribute('data-guide-skip')?'skip':e.hasAttribute('data-guide-hide')?'hide':'other', text:norm(e.innerText), rect:btnInfo(e)})) : [];
  const coachButtons = coach ? [...coach.querySelectorAll('button')].map(e => ({attr:e.hasAttribute('data-guide-next')?'next':e.hasAttribute('data-guide-skip')?'skip':e.hasAttribute('data-guide-hide')?'hide':'other', text:norm(e.innerText), rect:btnInfo(e)})) : [];
  const clickables = [...document.querySelectorAll('#hud button,#hud a[href],#hud input,#hud select,#hud textarea,#hud summary,#hud [role="button"]')]
    .filter(e => { const cs = getComputedStyle(e); return !e.disabled && e.getAttribute('aria-disabled') !== 'true' && cs.pointerEvents !== 'none'; })
    .map(e => { const r = V(e); if (!r) return null; return Object.assign(r, {name:(e.getAttribute('data-guide-hide')!==null?'[data-guide-hide] ': '') + (e.getAttribute('data-guide-skip')!==null?'[data-guide-skip] ': '') + (e.id ? '#' + e.id : '') + (e.getAttribute('data-tab') ? '[data-tab=' + e.getAttribute('data-tab') + ']' : '') + (e.getAttribute('data-param') ? '[data-param=' + e.getAttribute('data-param') + ']' : '') + (e.getAttribute('data-openpill')!==null?'[data-openpill]':'') + ' ' + norm(e.innerText || e.value || e.getAttribute('aria-label') || '').slice(0,24), inGoal:!!(goal && goal.contains(e)), inCoach:!!(coach && coach.contains(e))}); })
    .filter(Boolean);
  const toasts = [...document.querySelectorAll('#toasts .toast')].map(e => V(e)).filter(Boolean);
  const target = (sel) => { const e = q(sel); const r = e ? V(e) : null; if (!r) return null; const o = Object.assign({}, r, {hit:hitAt(e), text:norm(e.innerText || e.value || e.getAttribute('aria-label') || '')}); if (e && e.matches && e.matches('input[type="range"]')) { o.value = Number(e.value); o.min = Number(e.min); o.max = Number(e.max); o.param = e.getAttribute('data-param'); } return o; };
  const fRect = focus ? V(focus) : null;
  let ancestors = false;
  if (focus && fRect) {
    ancestors = true;
    for (let p = focus.parentElement; p; p = p.parentElement) {
      if (getComputedStyle(p).pointerEvents !== 'none') { ancestors = false; break; }
      if (p.id === 'hud') break;
    }
  }
  const focusAll = [...document.querySelectorAll('[data-guide-focus]')];
  const focusVis = focusAll.filter(e => !!V(e));
  const ghost = focusVis.length ? focusVis[focusVis.length - 1] : null;
  const gr = ghost ? ghost.getBoundingClientRect() : null;
  const hAt = gr ? document.elementFromPoint(gr.x + gr.width / 2, gr.y + gr.height / 2) : null;
  const focusOut = fRect ? {
    rect:fRect, count:focusVis.length, total:focusAll.length,
    pointerEvents:getComputedStyle(focus).pointerEvents, ancestorsToHudNone:ancestors,
    parentId:focus.parentElement ? focus.parentElement.id : '', hitIsFocus:!!hAt && (hAt === focus || focus.contains(hAt)),
    hitText:norm(hAt ? (hAt.innerText || hAt.getAttribute('aria-label') || hAt.tagName) : '').slice(0,40)
  } : {rect:null, count:0, total:focusAll.length};
  const modal = q('.modal:not([hidden])');
  const closeEl = modal ? modal.querySelector('[data-mclose]') : null;
  const restoreEl = q('[data-guide-restore]');
  const save = (() => { try { return JSON.parse(localStorage.getItem('laoyou.guide.v2') || 'null'); } catch (e) { return null; } })();
  const ly = window.__laoyou;
  const phase = ly && ly.state ? ly.state.phase : null;
  const served = ly && ly.state && ly.state.flow ? ly.state.flow.servedToday : null;
  const goalR = goal ? V(goal) : null;
  const coachR = coach ? V(coach) : null;
  return {
    phase, served,
    goal: goalR ? Object.assign({}, goalR, {text:norm(gText && gText.innerText), raw:gText ? gText.innerText : '', title:norm(gTitle && gTitle.textContent), sub:norm(gSub && gSub.textContent), state:goal.dataset.guideState || '', gap:goal.dataset.guideGap || '', placed:goal.dataset.guideGoalPlaced || '', bg:getComputedStyle(goal).backgroundColor, buttons:goalButtons}) : {text:'', state:goal?goal.dataset.guideState||'':'', gap:goal?goal.dataset.guideGap||'':''},
    coach: coachR ? Object.assign({}, coachR, {text:norm(cText && cText.textContent), textLine:norm(cText && cText.innerText), len:[...norm(cText && cText.textContent)].length, mode:coach.dataset.guideMode || '', inPane:coach.dataset.guideInPane || '', placed:coach.dataset.guideCoachPlaced || '', buttons:coachButtons}) : {text:'', inPane:coach?coach.dataset.guideInPane||'':''},
    focus:focusOut, coachCount:document.querySelectorAll('.guide-coach').length,
    targets: {recipeTab:target('[data-tab="recipe"]'), soup:target('[data-param="soup:0"]'), openpill:target('[data-openpill]'), tasteSub:target('[data-recipe-sub="taste"]'), nextBtn:target('[data-guide-next]')},
    pane: pane ? V(pane) : null, tasteSelected:!!(q('[data-recipe-sub="taste"]') && q('[data-recipe-sub="taste"]').getAttribute('aria-selected') === 'true'), tastePaneVisible:!!V(q('[data-rsubpane="taste"]')),
    closeRect: closeEl ? V(closeEl) : null,
    restore: restoreEl && V(restoreEl) ? Object.assign({}, V(restoreEl), {hit:hitAt(restoreEl), hidden:restoreEl.hidden}) : {hidden:restoreEl ? restoreEl.hidden : null},
    legacyExists:!!q('#guide'), legacyHidden:!!q('#guide') && getComputedStyle(q('#guide')).display === 'none',
    save, clickables, toasts,
    overflowX:document.documentElement.scrollWidth > innerWidth + 1, vw:innerWidth, vh:innerHeight
  };
}"""


def add_row(name, ok, detail):
    ROWS.append({"name": name, "ok": bool(ok), "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + " | " + json.dumps(detail, ensure_ascii=False)[:460])


def snap(pg):
    return pg.evaluate(SNAP)


def new_page(b, w, h, mobile=True):
    kw = dict(viewport={"width": w, "height": h}, accept_downloads=True, service_workers="block")
    if mobile:
        kw.update(is_mobile=True, has_touch=True, device_scale_factor=1)
    ctx = b.new_context(**kw)
    pg = ctx.new_page()
    tag = "%dx%d" % (w, h)
    pg.on("pageerror", lambda e: PAGE_ERRORS.append(tag + " " + str(e)[:240]))
    pg.on("console", lambda m: CONSOLE_ERRORS.append(tag + " " + m.text[:240] + " @ " + str((m.location or {}).get("url", ""))) if m.type == "error" else None)
    return ctx, pg


def boot_enter(pg):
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
    pg.wait_for_timeout(600)
    pg.wait_for_selector(".sitecard", timeout=30000)
    pg.evaluate("() => document.querySelector('.sitecard[data-site=\"alley\"]')?.click()")
    pg.wait_for_timeout(200)
    pg.evaluate("() => document.querySelector('[data-chips] .chip')?.click()")
    pg.wait_for_timeout(200)
    pg.wait_for_function("() => { const b = document.querySelector('[data-open]'); return !!b && !b.disabled; }", timeout=10000)
    pg.evaluate("() => document.querySelector('[data-open]')?.click()")
    pg.wait_for_function("() => !document.querySelector('.setup')", timeout=15000)
    pg.wait_for_timeout(700)


def tap(pg, rect, mobile=True):
    cx = rect["x"] + rect["w"] / 2.0
    cy = rect["y"] + rect["h"] / 2.0
    if mobile:
        pg.touchscreen.tap(cx, cy)
    else:
        pg.mouse.click(cx, cy)
    return cx, cy


def shot(pg, name):
    path = EVID / name
    pg.screenshot(path=str(path))
    return str(path)


def drag_slider(pg, ctx, slider, target):
    r = slider
    v = slider["value"]
    lo, hi = slider["min"], slider["max"]
    frac = 0.0 if hi == lo else (v - lo) / (hi - lo)
    pad = 10.0
    x0 = r["l"] + pad + (r["w"] - 2 * pad) * frac
    y0 = r["t"] + r["h"] / 2.0
    t = max(lo, min(hi, target))
    tfrac = 0.0 if hi == lo else (t - lo) / (hi - lo)
    x1 = r["l"] + pad + (r["w"] - 2 * pad) * tfrac
    cdp = ctx.new_cdp_session(pg)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x0, "y": y0, "id": 1}]})
    for i in range(1, 9):
        x = x0 + (x1 - x0) * i / 8.0
        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x, "y": y0, "id": 1}]})
        pg.wait_for_timeout(40)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    cdp.detach()
    pg.wait_for_timeout(700)


def find_button(snap_obj, owner, attr):
    for b in snap_obj.get(owner, {}).get("buttons", []):
        if b.get("attr") == attr and b.get("rect"):
            return b
    return None


def rect_bad(a, b, size=2.0):
    if not a or not b:
        return False
    return min(a["r"], b["r"]) - max(a["l"], b["l"]) > size and min(a["b"], b["b"]) - max(a["t"], b["t"]) > size


def layout_bad(s):
    out = {"goal_vs_coach": [], "goal_vs_clickables": [], "coach_vs_clickables": [], "goal_vs_toasts": [], "coach_vs_toasts": []}
    g, c = s.get("goal"), s.get("coach")
    if g.get("x") is not None and c.get("x") is not None and rect_bad(g, c):
        out["goal_vs_coach"].append([g.get("text"), c.get("text")])
    for b in s.get("clickables", []):
        if g.get("x") is not None and not b.get("inGoal") and rect_bad(g, b):
            out["goal_vs_clickables"].append(b.get("name"))
        if c.get("x") is not None and not b.get("inCoach") and rect_bad(c, b):
            out["coach_vs_clickables"].append(b.get("name"))
    for t in s.get("toasts", []):
        if g.get("x") is not None and rect_bad(g, t):
            out["goal_vs_toasts"].append(t)
        if c.get("x") is not None and rect_bad(c, t):
            out["coach_vs_toasts"].append(t)
    return out


def focus_check(s, key):
    f = s.get("focus", {})
    t = s.get("targets", {}).get(key)
    if not f.get("rect") or not t:
        return False, {"reason": "missing focus or target", "focus": f, "target": t}
    diff = max(abs(f["rect"][k] - t[k]) for k in ("l", "t", "r", "b", "w", "h"))
    ok = (f.get("count") == 1 and f.get("pointerEvents") == "none" and f.get("ancestorsToHudNone") is True
          and f.get("hitIsFocus") is False and t.get("hit") is True and diff <= 6)
    return ok, {"diff": round(diff, 2), "count": f.get("count"), "pointerEvents": f.get("pointerEvents"), "ancestors": f.get("ancestorsToHudNone"), "targetHit": t.get("hit"), "focusHitIsSelf": f.get("hitIsFocus"), "hitText": f.get("hitText")}


def buttons_check(owner):
    bad = []
    for b in owner.get("buttons", []):
        r = b.get("rect")
        if not r:
            if b.get("attr") == "cta":
                bad.append({"attr": b.get("attr"), "why": "expected visible but hidden"})
            continue
        if r["w"] < 43.5 or r["h"] < 43.5 or not r.get("hit"):
            bad.append({"attr": b.get("attr"), "text": b.get("text"), "w": round(r["w"], 1), "h": round(r["h"], 1), "hit": r.get("hit")})
    return bad


def gap_state(pg):
    return pg.evaluate(SNAP)


def dynamic_gap(pg, out):
    orig = pg.evaluate("() => window.__laoyou.state.recipe.soup.slice()")
    found = {"gap1": None, "ok": None}
    steps = []
    for v in range(40, 61):
        pg.evaluate("(v) => { const s = window.__laoyou.state; s.recipe.soup[0] = v; window.__laoyou.refresh(); }", v)
        pg.wait_for_timeout(55)
        s = gap_state(pg)
        g = s.get("goal", {})
        row = {"v": v, "state": g.get("state"), "gap": g.get("gap"), "title": g.get("title"), "sub": g.get("sub"), "bg": g.get("bg")}
        steps.append(row)
        if found["gap1"] is None and g.get("gap") == "1":
            found["gap1"] = dict(row, goal_text=g.get("text"), attrs_only=True)
        if found["ok"] is None and "达标" in (g.get("title") or ""):
            found["ok"] = dict(row, goal_text=g.get("text"))
        if found["gap1"] is not None and found["ok"] is not None:
            break
    pg.evaluate("(orig) => { const s = window.__laoyou.state; orig.forEach((v, i) => { s.recipe.soup[i] = v; }); window.__laoyou.refresh(); }", orig)
    pg.wait_for_timeout(650)
    restored = gap_state(pg)
    out["gap"] = {"original": orig, "found": found, "restored": restored, "steps": steps}
    return found, restored


def check_gap(prep, found, restored):
    g0 = prep.get("goal", {})
    g1 = found.get("gap1") or {}
    g2 = found.get("ok") or {}
    ok = ("68" in (g0.get("text") or "") and "70" in (g0.get("text") or "") and "还差 2 分" in (g0.get("sub") or "")
          and g0.get("state") == "need" and g0.get("gap") == "2"
          and g1.get("sub") == "还差 1 分" and g1.get("state") == "need"
          and "达标" in (g2.get("title") or "") and g2.get("state") == "ok"
          and g2.get("bg") == "rgb(75, 91, 66)" and g2.get("gap") == "0"
          and (restored.get("goal", {}).get("sub") == "还差 2 分") and restored.get("goal", {}).get("state") == "need")
    return ok, {"initial": {"sub": g0.get("sub"), "state": g0.get("state"), "gap": g0.get("gap"), "text": g0.get("text")},
                 "gap1": g1, "ok": g2, "restored": {"sub": restored.get("goal", {}).get("sub"), "state": restored.get("goal", {}).get("state")}}


def run_mobile(browser, w, h, mutate=None, record_measure=False):
    tag = "%dx%d" % (w, h)
    out = {"tag": tag, "shots": []}
    ctx, pg = new_page(browser, w, h, True)
    try:
        boot_enter(pg)
        if tag == "360x800" and mutate is None:
            TREE[0] = probe_tree.check_tree(pg, cwd=str(GAME))
        prep0 = snap(pg)
        if tag == "360x800" and mutate is None:
            out["shots"].append(shot(pg, "360x800-hud-need.png"))
        found = {"gap1": None, "ok": None}
        restored = prep0
        if mutate == "gap":
            pg.evaluate("""() => { const ly = window.__laoyou; const orig = ly.refresh; ly.refresh = function() { const r = orig.apply(this, arguments); const g = document.querySelector('.guide-goal'); const sub = g && g.querySelector('.gg-sub'); if (sub) sub.textContent = '还差 2 分'; if (g) g.dataset.guideState = 'need'; return r; }; }""")
            pg.wait_for_timeout(100)
        if tag == "360x800" or mutate == "gap":
            found, restored = dynamic_gap(pg, out)
            out["shots"].append(shot(pg, "mb80-mutate-gap-tmp.png")) if mutate == "gap" else None
        if mutate == "focus":
            pg.add_style_tag(content="[data-guide-focus]{pointer-events:auto !important}")
            pg.wait_for_timeout(250)
            out["focusMutated"] = snap(pg)
            okf, df = focus_check(out["focusMutated"], "recipeTab")
            out["mutatePass"] = not okf
            return out, ctx
        if tag == "360x800" or mutate == "gap":
            out["a_gap"] = check_gap(prep0, found, restored)
        if mutate == "gap":
            out["mutatePass"] = not out["a_gap"][0]
            return out, ctx
        prep = snap(pg)
        out["prep"] = prep
        out["prep_bad"] = layout_bad(prep)
        out["prep_coach_btns"] = buttons_check(prep["coach"])
        out["prep_goal_btns"] = buttons_check(prep["goal"])
        out["prep_focus"] = focus_check(prep, "recipeTab")
        if tag != "360x800":
            out["shots"].append(shot(pg, tag + "-hud-need.png"))
        cta = find_button(prep, "goal", "cta")
        if not cta or prep.get("pane"):
            out["flowError"] = "no visible goal CTA"
            return out, ctx
        tap(pg, cta["rect"])
        pg.wait_for_timeout(800)
        taste = snap(pg)
        if not taste.get("pane"):
            # 2026-12-21 主窗收口（P1367）：偶发一次触屏 tap 落在目标条重绘/过渡期间未开页（实测 1/3 次），重拍一次；真打不开仍会红。
            pg.wait_for_timeout(400)
            tap(pg, cta["rect"])
            pg.wait_for_timeout(800)
            taste = snap(pg)
            out["ctaRetry"] = True
        out["taste"] = taste
        out["taste_focus"] = focus_check(taste, "soup")
        out["taste_coach_btns"] = buttons_check(taste["coach"])
        out["taste_bad"] = layout_bad(taste)
        if tag == "360x800":
            out["shots"].append(shot(pg, "360x800-recipe-taste.png"))
        close_r = taste.get("closeRect")
        if close_r:
            tap(pg, close_r)
            pg.wait_for_timeout(650)
        out["afterClose"] = snap(pg)
        out["afterClose_focus"] = focus_check(out["afterClose"], "recipeTab")
        cta2 = find_button(out["afterClose"], "goal", "cta")
        if cta2:
            tap(pg, cta2["rect"])
            pg.wait_for_timeout(800)
            out["taste2"] = snap(pg)
            if not out["taste2"].get("pane"):
                # 同上：二次开门 CTA 也允许重拍一次（P1367）。
                pg.wait_for_timeout(400)
                tap(pg, cta2["rect"])
                pg.wait_for_timeout(800)
                out["taste2"] = snap(pg)
                out["cta2Retry"] = True
            m = re.search(r"(?:拉到|拨到|调到)\s*(\d+)", out["taste2"].get("coach", {}).get("text", ""))
            out["dragTarget"] = int(m.group(1)) if m else None
            sl = out["taste2"].get("targets", {}).get("soup")
            if m and sl:
                drag_slider(pg, ctx, sl, int(m.group(1)))
            out["okPane"] = snap(pg)
            out["okPane_focus_next"] = focus_check(out["okPane"], "nextBtn")
            out["okPane_coach_btns"] = buttons_check(out["okPane"]["coach"])
            if tag == "360x800":
                out["shots"].append(shot(pg, "360x800-recipe-achieved.png"))
            nb = find_button(out["okPane"], "coach", "next")
            if nb:
                tap(pg, nb["rect"])
                pg.wait_for_timeout(750)
            out["reachedHud"] = snap(pg)
            out["reached_focus"] = focus_check(out["reachedHud"], "openpill")
            out["reached_bad"] = layout_bad(out["reachedHud"])
            out["reached_coach_btns"] = buttons_check(out["reachedHud"]["coach"])
            out["reached_goal_btns"] = buttons_check(out["reachedHud"]["goal"])
            if tag == "360x800":
                out["shots"].append(shot(pg, "360x800-hud-achieved.png"))
            op = out["reachedHud"].get("targets", {}).get("openpill")
            if op:
                tap(pg, op)
                pg.wait_for_timeout(1900)
            out["openProg"] = snap(pg)
            if tag == "360x800":
                out["shots"].append(shot(pg, "360x800-open-progress.png"))
                # 营业中真状态：把今日已卖改成 7，再刷新；验证目标条不是写死 0/20。
                pg.evaluate("async () => { window.__laoyou.state.flow.servedToday = 7; window.__laoyou.refresh(); await window.__laoyou.flush?.(); }")
                pg.wait_for_timeout(750)
                out["open7"] = snap(pg)
                hide = find_button(out["open7"], "goal", "hide")
                if hide:
                    tap(pg, hide["rect"])
                    pg.wait_for_timeout(600)
                out["hidden"] = snap(pg)
                out["hidden_bad"] = layout_bad(out["hidden"])
                out["shots"].append(shot(pg, "360x800-hidden-restore.png"))
                pg.reload(wait_until="load")
                pg.wait_for_timeout(1800)
                out["hiddenReload"] = snap(pg)
                rr = out["hiddenReload"].get("restore", {})
                if rr.get("x") is not None and rr.get("hit"):
                    tap(pg, rr)
                    pg.wait_for_timeout(650)
                out["restored"] = snap(pg)
                out["restored_bad"] = layout_bad(out["restored"])
                out["shots"].append(shot(pg, "360x800-restored-goal.png"))
                pg.evaluate("async () => { window.__laoyou.state.flow.servedToday = 20; window.__laoyou.refresh(); await window.__laoyou.flush?.(); }")
                pg.wait_for_timeout(1000)
                out["finished"] = snap(pg)
                out["shots"].append(shot(pg, "360x800-finished.png"))
                pg.reload(wait_until="load")
                pg.wait_for_timeout(1800)
                out["finishedReload"] = snap(pg)
                out["shots"].append(shot(pg, "360x800-finished-reload.png"))
        return out, ctx
    finally:
        try:
            ctx.close()
        except Exception:
            pass


def run_skip(browser, w=360, h=800):
    ctx, pg = new_page(browser, w, h, True)
    out = {}
    try:
        boot_enter(pg)
        prep = snap(pg)
        skipEls = []
        for owner in ("coach", "goal"):
            b = find_button(prep, owner, "skip")
            if b:
                skipEls.append(b)
        out["before"] = {"goal": prep.get("goal", {}).get("text"), "save": prep.get("save"), "skipButtons": skipEls}
        if not skipEls:
            return out
        tap(pg, skipEls[0]["rect"])
        pg.wait_for_timeout(650)
        out["skipped"] = snap(pg)
        out["skippedShot"] = shot(pg, "360x800-skipped.png")
        pg.reload(wait_until="load")
        pg.wait_for_timeout(1800)
        out["reload"] = snap(pg)
        return out
    finally:
        ctx.close()


def run_desktop(browser):
    ctx, pg = new_page(browser, 1440, 900, False)
    try:
        boot_enter(pg)
        prep = snap(pg)
        return {"tag": "1440x900", "prep": prep, "bad": layout_bad(prep), "focus": focus_check(prep, "recipeTab"), "coaches": buttons_check(prep.get("coach", {})), "goals": buttons_check(prep.get("goal", {})), "shot": shot(pg, "1440x900-hud-need.png")}
    finally:
        ctx.close()


def main():
    probe_watchdog.arm("mb80")
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4250/")
    ap.add_argument("--mutate", choices=["gap", "focus"], default=None)
    args = ap.parse_args()
    global URL
    URL = args.url
    if args.mutate:
        with sync_playwright() as p:
            b = p.chromium.launch(headless=True)
            out, _ = run_mobile(b, 360, 800, mutate=args.mutate)
            b.close()
        red = bool(out.get("mutatePass"))
        detail = {"mutate": args.mutate, "red": red}
        if args.mutate == "gap":
            detail["a_gap"] = out.get("a_gap")
            detail["found"] = out.get("gap", {}).get("found")
        else:
            detail["focus"] = out.get("focusMutated", {}).get("focus")
            detail["focus_ok_after_mutation"] = focus_check(out.get("focusMutated", {}), "recipeTab")[0]
        txt = ("MB80′ 消融红样 · " + args.mutate + "\n" + json.dumps(detail, ensure_ascii=False, indent=2) + "\n").replace("\\n", "\n")
        (EVID / ("mb80-mutate-" + args.mutate + ".txt")).write_text(txt, encoding="utf-8")
        (EVID / ("mb80-mutate-" + args.mutate + ".json")).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp = EVID / "mb80-mutate-gap-tmp.png"
        if tmp.exists():
            tmp.unlink()
        print("MUTATE", args.mutate, "RED" if red else "NOT-RED", json.dumps(detail, ensure_ascii=False)[:900])
        return 1 if red else 0

    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        for (w, h) in [(360, 800), (375, 667), (390, 844)]:
            out, _ = run_mobile(b, w, h)
            RESULTS[out["tag"]] = out
            print("MOBILE DONE", out["tag"], "flowError", out.get("flowError"))
        RESULTS["skip"] = run_skip(b)
        RESULTS["desktop"] = run_desktop(b)
        b.close()

    r360 = RESULTS["360x800"]
    # a 数字随 state：初始 68/还差2，69/还差1，达标绿，还原回还差2。
    add_row("a_gap_numeric", bool(r360.get("a_gap", (False,))[0]), r360.get("a_gap", ({}, {}))[1])
    # b 达标绿 + 文案，不只初始快照，还看回 HUD 后实际状态。
    rh = r360.get("reachedHud", {})
    ok_b = (rh.get("goal", {}).get("state") == "ok" and rh.get("goal", {}).get("bg") == "rgb(75, 91, 66)" and "达标" in (rh.get("goal", {}).get("text") or "") and "开门" in (rh.get("goal", {}).get("text") or ""))
    add_row("b_goal_ok", ok_b, {"state": rh.get("goal", {}).get("state"), "bg": rh.get("goal", {}).get("bg"), "text": rh.get("goal", {}).get("text")})
    # c 三处唯一高亮：prep 配方入口 / 配方内 soup:0 / 达标回 HUD 开门营业。
    cf = {"prep": r360.get("prep_focus"), "taste": r360.get("taste_focus"), "reached": r360.get("reached_focus")}
    cf_ok = all(x and x[0] for x in cf.values())
    add_row("c_single_focus", cf_ok, {k: (v[1] if v else None) for k, v in cf.items()})
    # d 三档竖屏 prep：目标条/教练与可见可点控件、彼此、toast 都不许压；文字≤40字；按钮≥44命中自己。
    d_detail = {}
    d_ok = True
    for tag in ("360x800", "375x667", "390x844"):
        s = RESULTS[tag].get("prep", {})
        bad = RESULTS[tag].get("prep_bad", {})
        coach_btns = RESULTS[tag].get("prep_coach_btns")
        goal_btns = RESULTS[tag].get("prep_goal_btns")
        nbad = sum(len(v) for v in bad.values())
        ok = (nbad == 0 and len(s.get("coach", {}).get("text", "")) <= 40 and s.get("coach", {}).get("len", 99) <= 40
              and not coach_btns and not goal_btns and s.get("coachCount") == 1 and not s.get("overflowX"))
        d_ok = d_ok and ok
        d_detail[tag] = {"bad": bad, "coach_len": s.get("coach", {}).get("len"), "coach_text": s.get("coach", {}).get("text"), "coachW": round(s.get("coach", {}).get("w", 0), 1), "coachH": round(s.get("coach", {}).get("h", 0), 1), "coach_btns": coach_btns, "goal_btns": goal_btns, "coaches": s.get("coachCount"), "goal": [s.get("goal", {}).get("x"), s.get("goal", {}).get("y"), s.get("goal", {}).get("w"), s.get("goal", {}).get("h")], "coach": [s.get("coach", {}).get("x"), s.get("coach", {}).get("y"), s.get("coach", {}).get("w"), s.get("coach", {}).get("h")]}
    add_row("d_no_overlap", d_ok, d_detail)
    # e CTA 命中 → 真点 → 面板打开且默认调味；只1教练，方向词右/+，高亮滑杆；关面板高亮回配方入口。
    pre = r360.get("prep", {})
    cta = find_button(pre, "goal", "cta")
    cta_ok = bool(cta and cta["rect"]["w"] >= 43.5 and cta["rect"]["h"] >= 43.5 and cta["rect"].get("hit"))
    t = r360.get("taste", {})
    t_focus = r360.get("taste_focus", (False, {}))
    t_btns = r360.get("taste_coach_btns")
    ac_focus = r360.get("afterClose_focus", (False, {}))
    e_ok = (cta_ok and t.get("pane") and t.get("tasteSelected") is True and t.get("tastePaneVisible") is True
            and bool(t.get("coach", {}).get("inPane") == "1" and t.get("coach", {}).get("len", 99) <= 40
                     and ("右" in t.get("coach", {}).get("text", "") or "+" in t.get("coach", {}).get("text", "")))
            and t.get("coachCount") == 1 and t_focus[0] and not t_btns and ac_focus[0])
    add_row("e_cta_to_taste", e_ok, {"cta": cta and cta["rect"], "pane": bool(t.get("pane")), "tasteSelected": t.get("tasteSelected"), "tastePaneVisible": t.get("tastePaneVisible"), "coach": t.get("coach", {}).get("text"), "coachLen": t.get("coach", {}).get("len"), "coachInPane": t.get("coach", {}).get("inPane"), "tasteFocus": t_focus[1], "tasteCoachBtns": t_btns, "afterCloseFocus": ac_focus[1]})
    # f 拖到 ≥70 → 达标；回主界面唯一高亮 openpill 对齐且可点；点开营业。
    op_ok = r360.get("okPane", {}).get("targets", {}).get("soup", {}).get("value") == r360.get("dragTarget", -1)
    ok_s = r360.get("okPane", {})
    reached = r360.get("reachedHud", {})
    o = r360.get("openProg", {})
    f_ok = (op_ok and ok_s.get("goal", {}).get("state") == "ok" and "达标" in ok_s.get("goal", {}).get("text", "")
            and r360.get("reached_focus", (False, {}))[0] and "营业中" in (o.get("targets", {}).get("openpill", {}).get("text", "") or "")
            and bool(reached.get("coach")) and "达标" in reached.get("coach", {}).get("text", "") and "开门" in reached.get("coach", {}).get("text", ""))
    add_row("f_drag_to_open", f_ok, {"dragTarget": r360.get("dragTarget"), "sliderValue": ok_s.get("targets", {}).get("soup", {}).get("value"), "okGoal": ok_s.get("goal", {}).get("text"), "reachedGoal": reached.get("goal", {}).get("text"), "reachedCoach": reached.get("coach", {}).get("text"), "reachedFocus": r360.get("reached_focus"), "phase": o.get("phase"), "openpill": o.get("targets", {}).get("openpill", {}).get("text")})
    # g 营业中 n/20 跟 servedToday 走（真改为 7）。
    o7 = r360.get("open7", {})
    prog = o7.get("goal", {})
    g_ok = (o.get("phase") == "open" and o.get("served") == 0 and str(o.get("served")) + " / 20" in o.get("goal", {}).get("text", "")
            and o7.get("served") == 7 and "7 / 20" in prog.get("text", "") and prog.get("state") == "progress"
            and o7.get("phase") == "open" and not o7.get("focus", {}).get("count"))
    add_row("g_open_progress", g_ok, {"open0": {"phase": o.get("phase"), "served": o.get("served"), "goal": o.get("goal", {}).get("text"), "focusCount": o.get("focus", {}).get("count")}, "open7": {"served": o7.get("served"), "goal": prog.get("text"), "state": prog.get("state")}})
    # h 三出口：hide 后全部隐藏 + restore(≥44/hit/不压/不溢出)；恢复回当前步；真点 skip 后整局完成且 reload 不复现。
    hid = r360.get("hidden", {})
    hbad = r360.get("hidden_bad", {})
    rr = hid.get("restore", {})
    rest_ok = bool(rr.get("x") is not None and rr.get("w", 0) >= 43.5 and rr.get("h", 0) >= 43.5 and rr.get("hit") and sum(len(v) for v in hbad.values()) == 0 and not r360.get("hidden", {}).get("overflowX"))
    hide_ok = (not hid.get("goal", {}).get("x") and not hid.get("coach", {}).get("x") and not hid.get("focus", {}).get("count") and bool(hid.get("save")) and hid["save"].get("hidden") is True and hid["save"].get("done") is False and rest_ok)
    restored = r360.get("restored", {})
    rest_goal_ok = ("7 / 20" in restored.get("goal", {}).get("text", "") and restored.get("goal", {}).get("state") == "progress")
    sk = RESULTS.get("skip", {})
    skip_ok = bool(sk.get("skipped", {}).get("save", {}).get("done") is True and not sk.get("skipped", {}).get("goal", {}).get("x") and not sk.get("skipped", {}).get("restore", {}).get("x") and not sk.get("reload", {}).get("goal", {}).get("x") and not sk.get("reload", {}).get("restore", {}).get("x"))
    add_row("h_exits", hide_ok and rest_goal_ok and skip_ok, {"hidden": {"goalVis": bool(hid.get("goal", {}).get("x")), "coachVis": bool(hid.get("coach", {}).get("x")), "focus": hid.get("focus", {}).get("count"), "save": hid.get("save"), "restore": rr, "restoreBad": hbad}, "restoredGoal": restored.get("goal", {}).get("text"), "skip": sk.get("before"), "skipSave": sk.get("skipped", {}).get("save"), "skipReloadSave": sk.get("reload", {}).get("save")})
    # i 刷新记忆：hide 后 reload 仍隐+restore 可见可点；还原回同一步； tasted 进度由 save 保留。
    hr = r360.get("hiddenReload", {})
    rri = hr.get("restore", {})
    i_ok = (not hr.get("goal", {}).get("x") and not hr.get("coach", {}).get("x") and bool(rri.get("x") is not None and rri.get("hit") and rri.get("w", 0) >= 43.5 and rri.get("h", 0) >= 43.5)
            and bool(hr.get("save")) and hr["save"].get("hidden") is True and hr["save"].get("done") is False and rest_goal_ok)
    add_row("i_reload_memory", i_ok, {"hiddenReload": {"goalVis": bool(hr.get("goal", {}).get("x")), "coachVis": bool(hr.get("coach", {}).get("x")), "restore": rri, "save": hr.get("save")}, "restoredGoal": restored.get("goal", {}).get("text"), "restoredSave": restored.get("save")})
    # j 首局完成：served≥20 → 全隐；reload 仍不再出现。
    fin = r360.get("finished", {})
    fr = r360.get("finishedReload", {})
    # 2026-12-21 主窗收口：营业中时钟不停，reload 等待期间可能多卖一碗（实测 21）；判据按注释本意 served≥20，不写死 ==20。
    j_ok = bool(fin.get("save", {}).get("done") is True and fin.get("served", 0) >= 20 and not fin.get("goal", {}).get("x") and not fin.get("coach", {}).get("x") and not fin.get("focus", {}).get("count") and not fin.get("restore", {}).get("x")
                and fr.get("save", {}).get("done") is True and fr.get("served", 0) >= 20 and not fr.get("goal", {}).get("x") and not fr.get("restore", {}).get("x") and fr.get("phase") == "open")
    add_row("j_finished", j_ok, {"finished": {"phase": fin.get("phase"), "served": fin.get("served"), "save": fin.get("save"), "goalVis": bool(fin.get("goal", {}).get("x")), "restoreVis": bool(fin.get("restore", {}).get("x"))}, "reload": {"phase": fr.get("phase"), "served": fr.get("served"), "save": fr.get("save"), "goalVis": bool(fr.get("goal", {}).get("x")), "restoreVis": bool(fr.get("restore", {}).get("x"))}})
    # k legacy .guide 仍在但隐；CSS z 令牌回退值（不写死数字）。
    css = (GAME / "src/ui/guide.css").read_text(encoding="utf-8")
    has_z = bool(re.search(r"\.guide\s*\{[^}]*z-index:\s*var\(--z-guide,\s*72\)", css, re.S) and re.search(r"\.guiderestore\s*\{[^}]*z-index:\s*var\(--z-guide-restore,\s*41\)", css, re.S))
    k_ok = bool(pre.get("legacyExists") and pre.get("legacyHidden") and has_z)
    add_row("k_legacy_layers", k_ok, {"legacyExists": pre.get("legacyExists"), "legacyHidden": pre.get("legacyHidden"), "cssZTokens": has_z})
    # l 无横溢 / pageerror / console error 白名单外 0。
    all_overflow = [tag for tag in ("360x800", "375x667", "390x844") if RESULTS[tag].get("prep", {}).get("overflowX") or RESULTS[tag].get("taste", {}).get("overflowX") or RESULTS[tag].get("okPane", {}).get("overflowX")]
    bad_console = [e for e in CONSOLE_ERRORS if not any(w in e for w in CONSOLE_WHITELIST)]
    l_ok = (not all_overflow and not PAGE_ERRORS and not bad_console)
    add_row("l_clean", l_ok, {"overflowX": all_overflow, "page_errors": PAGE_ERRORS[:8], "console_errors": bad_console[:8], "console_count": len(CONSOLE_ERRORS), "console_whitelisted": len(CONSOLE_ERRORS) - len(bad_console)})
    # m 桌面 1440×900 引导态：目标条/教练/圈仍起效且共享布局同样不压控件。
    dr = RESULTS.get("desktop", {})
    ds = dr.get("prep", {})
    dbad = dr.get("bad", {})
    m_ok = bool(ds.get("goal", {}).get("x") is not None and ds.get("coach", {}).get("x") is not None and ds.get("goal", {}).get("state") == "need" and "还差 2 分" in ds.get("goal", {}).get("sub", "") and sum(len(v) for v in dbad.values()) == 0 and dr.get("focus", (False, {}))[0] and not dr.get("coaches") and not dr.get("goals"))
    add_row("m_desktop_layout", m_ok, {"goal": ds.get("goal", {}).get("text"), "coach": ds.get("coach", {}).get("text"), "coachLen": ds.get("coach", {}).get("len"), "goalRect": [ds.get("goal", {}).get("x"), ds.get("goal", {}).get("y"), ds.get("goal", {}).get("w"), ds.get("goal", {}).get("h")], "coachRect": [ds.get("coach", {}).get("x"), ds.get("coach", {}).get("y"), ds.get("coach", {}).get("w"), ds.get("coach", {}).get("h")], "bad": dbad, "focus": dr.get("focus"), "coachesBtn": dr.get("coaches"), "goalsBtn": dr.get("goals")})
    # z 树 / 替身源未动 / 控制台
    add_row("z_tree_assert", bool(TREE[0] and TREE[0][0] is True), {"check": TREE[0]})
    changed_sim = os.popen("git diff --name-only main -- game/src/sim").read().strip().splitlines()
    add_row("s_sim_untouched", not changed_sim, {"sim_changed": changed_sim})
    add_row("z_console_clean", not bad_console, {"console_errors": bad_console[:8], "console_count": len(CONSOLE_ERRORS), "console_whitelisted": len(CONSOLE_ERRORS) - len(bad_console)})

    summary = {"url": URL, "rows": ROWS, "pass": sum(1 for r in ROWS if r["ok"]), "total": len(ROWS), "results": RESULTS}
    (EVID / "mb80-probe.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    (EVID / "mb80-measure.json").write_text(json.dumps(RESULTS, ensure_ascii=False, indent=2), encoding="utf-8")
    ok = all(r["ok"] for r in ROWS)
    print("SUMMARY %d/%d %s" % (summary["pass"], summary["total"], "PASS" if ok else "FAIL"))
    print("ROWS " + " ".join(("+" if r["ok"] else "-") + r["name"] for r in ROWS))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
