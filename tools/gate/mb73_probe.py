# -*- coding: utf-8 -*-
"""
批 MB73′ 探针：视口与监听卫生（P1295 / P1296 / P1297 / P1258 / P1259 / P1267 / P1268）

跑法（dev 服务器必须起在 4253，vite --strictPort）：
  python -X utf8 tools/gate/mb73_probe.py --url http://localhost:4253/
消融红样（每次只动一处，跑完自动还原）：
  python -X utf8 tools/gate/mb73_probe.py --url http://localhost:4253/ --mutate vv
  python -X utf8 tools/gate/mb73_probe.py --url http://localhost:4253/ --mutate fallback
  python -X utf8 tools/gate/mb73_probe.py --url http://localhost:4253/ --mutate aria
证据目录：game/data/evidence/mb73-2026-12-18/
"""
import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
EVID = GAME / "data" / "evidence" / "mb73-2026-12-18"
EVID.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(HERE))

import dev_guard  # noqa: E402
import probe_watchdog  # noqa: E402
import probe_tree  # noqa: E402

URL = os.environ.get("PW_URL", "http://localhost:4253/")
PANELS_TS = GAME / "src" / "ui" / "panels.ts"
HUD_TS = GAME / "src" / "ui" / "hud.ts"
GUIDE_CSS = GAME / "src" / "ui" / "guide.css"

ROWS = []
PAGE_ERRORS = []
RUNTIME = {}

INIT_JS = r"""
(() => {
  const origAdd = window.addEventListener.bind(window);
  const origRemove = window.removeEventListener.bind(window);
  window.__kbCap = { live: 0, added: 0, removed: 0 };
  window.addEventListener = function (type, fn, opts) {
    if (type === "keydown" && (opts === true || (opts && opts.capture))) {
      window.__kbCap.live += 1;
      window.__kbCap.added += 1;
    }
    return origAdd(type, fn, opts);
  };
  window.removeEventListener = function (type, fn, opts) {
    if (type === "keydown" && (opts === true || (opts && opts.capture))) {
      window.__kbCap.live -= 1;
      window.__kbCap.removed += 1;
    }
    return origRemove(type, fn, opts);
  };
  const NativeMO = window.MutationObserver;
  window.__moCap = { created: 0, disconnected: 0 };
  if (NativeMO) {
    window.MutationObserver = class extends NativeMO {
      constructor(cb) { super(cb); window.__moCap.created += 1; }
      disconnect() { window.__moCap.disconnected += 1; return super.disconnect(); }
    };
  }
})();
"""


def check(name, cond, detail=""):
    ok = bool(cond)
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + (("  · " + detail) if detail else ""), flush=True)
    return ok


def new_page(b, w=1440, h=900, mobile=False):
    kw = dict(viewport={"width": w, "height": h}, accept_downloads=True, service_workers="block")
    if mobile:
        kw.update(is_mobile=True, has_touch=True, device_scale_factor=3)
    ctx = b.new_context(**kw)
    ctx.add_init_script(INIT_JS)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: PAGE_ERRORS.append("%dx%d %s" % (w, h, e)))
    return ctx, pg


def boot(pg):
    pg.goto(URL, wait_until="load")
    deadline = time.time() + 25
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
    pg.wait_for_timeout(700)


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
    pg.wait_for_timeout(400)
    pg.evaluate("() => document.querySelector('[data-guide-skip]')?.click()")
    pg.wait_for_timeout(250)


def open_tab(pg, tab):
    pg.evaluate(
        """(tab) => { const b = document.querySelector('[data-tab="' + tab + '"]'); if (b) b.click(); }""",
        tab,
    )
    pg.wait_for_function(
        """(tab) => { const p = document.querySelector('.pane[data-pane="' + tab + '"]'); const w = p && p.closest('.modal'); return !!p && !p.hidden && !!w && !w.hidden; }""",
        arg=tab, timeout=15000,
    )
    pg.wait_for_timeout(350)


def click_panel_tab(pg, tab):
    pg.evaluate(
        """(t) => { const b = document.querySelector('.modal:not([hidden]) .modalhd [data-tab2="' + t + '"]'); if (b) b.click(); }""",
        tab,
    )
    pg.wait_for_timeout(350)


GEOM = r"""
() => {
  const de = document.documentElement;
  const s = document.querySelector('#stage');
  const b = s && s.getBoundingClientRect();
  return {
    vw: innerWidth, vh: innerHeight, overflowX: de.scrollWidth - innerWidth,
    stage: b ? { x: +b.left.toFixed(1), y: +b.top.toFixed(1), r: +b.right.toFixed(1), b: +b.bottom.toFixed(1), w: +b.width.toFixed(1), h: +b.height.toFixed(1) } : null,
    padTop: getComputedStyle(document.body).paddingTop, padLeft: getComputedStyle(document.body).paddingLeft,
    panelOpen: !!document.querySelector('.modal:not([hidden]) .modalbody'),
    dayReportVisible: !!document.querySelector('.modal.dayreport:not([hidden])'),
  };
}
"""


def snap(pg):
    return pg.evaluate(GEOM)


def stage_fits(g):
    s = g.get("stage")
    return bool(s) and s["x"] >= -1 and s["y"] >= -1 and s["r"] <= g["vw"] + 1 and s["b"] <= g["vh"] + 1


# ---------------------------------------------------------------- P1258
def eval_1258(b):
    ctx = b.new_context()
    pg = ctx.new_page()
    try:
        pg.set_content("<!doctype html><html><head></head><body><div class='guide'>引导</div><div class='guiderestore'>恢复</div></body></html>")
        pg.add_style_tag(path=str(GUIDE_CSS))
        pg.wait_for_timeout(120)
        z = pg.evaluate(
            """() => ({ g: getComputedStyle(document.querySelector('.guide')).zIndex,
                        r: getComputedStyle(document.querySelector('.guiderestore')).zIndex })"""
        )
    finally:
        ctx.close()
    ok = z.get("g") == "72" and z.get("r") == "41"
    return ok, "单独加载 guide.css（未加载 hud.css :root 令牌）时 z-index: guide=%r restore=%r（期望 72/41）" % (z.get("g"), z.get("r"))


# ---------------------------------------------------------------- P1295
VV_HALF_JS = r"""
() => {
  const vv = window.visualViewport;
  if (!vv) return { ok: false, why: 'no visualViewport' };
  try {
    Object.defineProperty(vv, 'height', { configurable: true, get: () => 422 });
    Object.defineProperty(vv, 'width', { configurable: true, get: () => 390 });
    vv.dispatchEvent(new Event('resize'));
    return { ok: true, vh: vv.height, innerH: innerHeight };
  } catch (e) { return { ok: false, why: String(e) }; }
}
"""

STRIP_JS = r"""
() => {
  const s = document.querySelector('.modal:not([hidden]) .modalhd .mtabs');
  if (!s) return null;
  const a = s.querySelector('[data-tab2].on');
  const sb = s.getBoundingClientRect();
  const ab = a ? a.getBoundingClientRect() : null;
  return {
    left: +s.scrollLeft.toFixed(1), sw: s.scrollWidth, cw: s.clientWidth,
    active: a ? a.getAttribute('data-tab2') : null,
    inside: !!(ab && ab.left >= sb.left - 1 && ab.right <= sb.right + 1),
    activeRect: ab ? { x: +ab.left.toFixed(1), r: +ab.right.toFixed(1) } : null,
    stripRect: { x: +sb.left.toFixed(1), r: +sb.right.toFixed(1) },
  };
}
"""


def eval_1295(b, shot=False):
    ctx, pg = new_page(b, 390, 844, True)
    try:
        boot(pg)
        enter_game(pg)
        open_tab(pg, "shop")
        click_panel_tab(pg, "ledger")
        pg.wait_for_timeout(250)
        before = pg.evaluate(STRIP_JS)
        pg.evaluate("() => { const s = document.querySelector('.modal:not([hidden]) .modalhd .mtabs'); if (s) s.scrollLeft = 0; }")
        pg.wait_for_timeout(80)
        misaligned = pg.evaluate(STRIP_JS)
        vv = pg.evaluate(VV_HALF_JS)
        pg.wait_for_timeout(600)
        after = pg.evaluate(STRIP_JS)
        if shot:
            pg.screenshot(path=str(EVID / "p1295-vv-halved-390x844.png"))
        ok = bool(
            vv.get("ok") and vv.get("vh") == 422
            and before and before["left"] > 0 and before["inside"]
            and misaligned and misaligned["left"] == 0 and not misaligned["inside"]
            and after and after["left"] > 0 and after["inside"]
        )
        detail = "before=%s | 置0=%s | vv=%s | after=%s" % (
            json.dumps(before, ensure_ascii=False), json.dumps(misaligned, ensure_ascii=False),
            json.dumps(vv, ensure_ascii=False), json.dumps(after, ensure_ascii=False))
        return ok, detail
    finally:
        ctx.close()


# ---------------------------------------------------------------- P1296
def eval_1296(b, shot=False):
    ctx, pg = new_page(b, 390, 844, True)
    try:
        boot(pg)
        enter_game(pg)
        open_tab(pg, "shop")
        click_panel_tab(pg, "recipe")
        pg.wait_for_timeout(200)
        read = r"""() => { const t = document.querySelector('.modal:not([hidden]) [data-mtitle]');
          return { text: (t.textContent || '').trim(), title: t.getAttribute('title'), aria: t.getAttribute('aria-label') }; }"""
        base = pg.evaluate(read)
        desc = "专属页签说明：配方研发"
        pg.evaluate("(d) => document.querySelector('.modal:not([hidden]) [data-mtitle]').setAttribute('data-aria-label', d)", desc)
        click_panel_tab(pg, "staff")
        pg.wait_for_timeout(200)
        with_desc = pg.evaluate(read)
        if shot:
            pg.screenshot(path=str(EVID / "p1296-aria-desc-390x844.png"))
        pg.evaluate("() => document.querySelector('.modal:not([hidden]) [data-mtitle]').removeAttribute('data-aria-label')")
        click_panel_tab(pg, "recipe")
        pg.wait_for_timeout(200)
        no_desc = pg.evaluate(read)
        ok = bool(
            base["aria"] == base["text"]
            and with_desc["text"] and with_desc["aria"] == desc
            and with_desc["title"] == with_desc["text"]
            and no_desc["aria"] == no_desc["text"]
        )
        detail = "base=%s | 带data-aria-label=%s | 去掉后=%s" % (
            json.dumps(base, ensure_ascii=False), json.dumps(with_desc, ensure_ascii=False),
            json.dumps(no_desc, ensure_ascii=False))
        return ok, detail
    finally:
        ctx.close()


# ---------------------------------------------------------------- P1297
def eval_1297(b, shot=False):
    ctx, pg = new_page(b, 1440, 900, False)
    try:
        boot(pg)
        enter_game(pg)
        open_tab(pg, "shop")
        c0 = pg.evaluate("() => window.__moCap.created")
        for _ in range(50):
            pg.evaluate("() => { const m = document.querySelector('.modal:not([hidden])'); const b = m && m.querySelector('[data-mclose]'); if (b) b.click(); }")
            pg.wait_for_timeout(18)
            pg.evaluate("() => { const b = document.querySelector('[data-tab=\"shop\"]'); if (b) b.click(); }")
            pg.wait_for_timeout(22)
        pg.wait_for_timeout(250)
        c1 = pg.evaluate("() => window.__moCap.created")
        panel_open = pg.evaluate("() => !!document.querySelector('.modal:not([hidden]) .modalbody')")
        if shot:
            pg.screenshot(path=str(EVID / "p1297-observer-50toggles.png"))
        ok = panel_open and c0 >= 1 and c1 == c0
        detail = "新建 observer 数 开关前=%s 开关 50 次后=%s（须相等）；面板重开=%s" % (c0, c1, panel_open)
        return ok, detail
    finally:
        ctx.close()


# ---------------------------------------------------------------- P1259
def eval_1259(b, shot=False):
    ctx, pg = new_page(b, 1440, 900, False)
    try:
        boot(pg)
        enter_game(pg)
        open_tab(pg, "shop")
        pg.wait_for_timeout(200)
        base = pg.evaluate("() => window.__kbCap.live")
        for _ in range(3):
            pg.evaluate("() => document.querySelector('[data-act=\"mealdeal\"]')?.click()")
            pg.wait_for_timeout(160)
        pg.wait_for_timeout(250)
        pg.evaluate("() => document.querySelector('[data-toast-unread]')?.click()")
        pg.wait_for_timeout(300)
        opened = pg.evaluate("""() => ({
          live: window.__kbCap.live,
          view: !!document.querySelector('[data-toast-unread-view]') && !document.querySelector('[data-toast-unread-view]').hidden,
          items: document.querySelectorAll('[data-toast-unread-item]').length })""")
        removed_dom = pg.evaluate("() => { const v = document.querySelector('[data-toast-unread-view]'); if (!v) return false; v.remove(); return true; }")
        pg.wait_for_timeout(100)
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(300)
        after_esc = pg.evaluate("() => ({ live: window.__kbCap.live, removed: window.__kbCap.removed })")
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(200)
        again = pg.evaluate("() => ({ live: window.__kbCap.live, removed: window.__kbCap.removed })")
        if shot:
            pg.screenshot(path=str(EVID / "p1259-esc-removed-view.png"))
        ok = bool(
            opened["view"] and opened["items"] >= 1
            and opened["live"] == base + 1
            and removed_dom
            and after_esc["live"] == base and after_esc["removed"] > (opened["live"] - base)
            and again["live"] == base
        )
        detail = "base=%s open=%s removedDom=%s 旧实例离场后 Esc=%s 再 Esc=%s" % (
            base, json.dumps(opened, ensure_ascii=False), removed_dom,
            json.dumps(after_esc, ensure_ascii=False), json.dumps(again, ensure_ascii=False))
        return ok, detail
    finally:
        ctx.close()


# ---------------------------------------------------------------- P1267
KB_JS = r"""
() => {
  const r = (el) => { if (!el) return null; const b = el.getBoundingClientRect();
    return { x: +b.left.toFixed(1), y: +b.top.toFixed(1), r: +b.right.toFixed(1), b: +b.bottom.toFixed(1),
             w: +b.width.toFixed(1), h: +b.height.toFixed(1), vis: !!(el.checkVisibility ? el.checkVisibility() : el.getClientRects().length) }; };
  const q = (s) => document.querySelector(s);
  const de = document.documentElement;
  const modal = q('.modal:not([hidden])');
  const price = q('[data-price]');
  const vv = window.visualViewport;
  return {
    vw: innerWidth, vh: innerHeight, vvH: vv ? vv.height : null, overflowX: de.scrollWidth - innerWidth,
    stage: r(q('#stage')), modal: r(modal), hd: modal && r(modal.querySelector('.modalhd')),
    close: modal && r(modal.querySelector('[data-mclose]')), tabOn: modal && r(modal.querySelector('.modalhd [data-tab2].on')),
    price: r(price), activeIsPrice: document.activeElement === price,
  };
}
"""


def eval_1267(b, shot=False):
    ctx, pg = new_page(b, 390, 844, True)
    try:
        boot(pg)
        enter_game(pg)
        open_tab(pg, "shop")
        click_panel_tab(pg, "recipe")
        pg.wait_for_timeout(250)
        # 批 MB79′：手机版配方拆成 4 子页签，「售价」滑杆只在 [data-recipe-sub="price"] 子页里
        if pg.locator('[data-recipe-sub="price"]').count():
            pg.locator('[data-recipe-sub="price"]').click()
            pg.wait_for_timeout(200)
        pg.locator("[data-price]").focus()
        pg.wait_for_timeout(300)
        before = pg.evaluate(KB_JS)
        # 模拟软键盘：visualViewport 高度 844 → 422（Android/Chromium 模型：布局视口随之缩到 422）
        pg.set_viewport_size({"width": 390, "height": 422})
        pg.wait_for_timeout(350)
        # 真实键盘：弹出瞬间浏览器把聚焦元素滚入可视视口。set_viewport_size 是合成 resize，
        # 浏览器不会自发滚动 → 这里 blur 再 focus，模拟「用户点已可见的输入框」时浏览器滚入。
        pg.evaluate("() => { if (document.activeElement && document.activeElement.blur) document.activeElement.blur(); }")
        pg.wait_for_timeout(100)
        pg.locator("[data-price]").focus()
        pg.wait_for_timeout(350)
        after = pg.evaluate(KB_JS)
        if shot:
            pg.screenshot(path=str(EVID / "p1267-keyboard-390x422.png"))

        def inside(r):
            return bool(r) and r["vis"] and r["x"] >= -1 and r["y"] >= -1 and r["r"] <= after["vw"] + 1 and r["b"] <= after["vh"] + 1

        ok = bool(
            before["vvH"] == 844 and after["vvH"] == 422
            and after["vw"] == 390 and after["vh"] == 422
            and after["overflowX"] <= 1
            and inside(after["stage"])
            and inside(after["price"]) and after["activeIsPrice"]
            and inside(after["close"]) and inside(after["tabOn"])
        )
        detail = "键盘前 vvH=%s vh=%s price=%s | 键盘后 vvH=%s vh=%s 溢出=%s stage=%s price=%s close=%s tabOn=%s" % (
            before["vvH"], before["vh"], json.dumps(before["price"]), after["vvH"], after["vh"], after["overflowX"],
            json.dumps(after["stage"]), json.dumps(after["price"]), json.dumps(after["close"]), json.dumps(after["tabOn"]))
        return ok, detail
    finally:
        ctx.close()


# ---------------------------------------------------------------- P1268
def eval_1268(b, shot=False):
    ctx, pg = new_page(b, 390, 844, True)
    try:
        boot(pg)
        pg.add_style_tag(content=":root{--safe-top:40px;--safe-right:40px;--safe-bottom:40px;--safe-left:40px}")
        pg.evaluate("window.dispatchEvent(new Event('resize'))")
        pg.wait_for_timeout(450)
        screens = {}
        g = snap(pg)
        screens["setup"] = g
        pg.screenshot(path=str(EVID / "p1268-safe40-setup.png"))
        enter_game(pg)
        pg.evaluate("() => document.querySelector('[data-openpill]')?.click()")
        pg.wait_for_timeout(700)
        screens["hud"] = snap(pg)
        pg.screenshot(path=str(EVID / "p1268-safe40-hud.png"))
        pg.evaluate("() => document.querySelector('[data-tab=\"shop\"]')?.click()")
        pg.wait_for_timeout(700)
        screens["shop"] = snap(pg)
        pg.screenshot(path=str(EVID / "p1268-safe40-shop.png"))
        pg.evaluate("() => document.querySelector('.modal:not([hidden]) [data-mclose]')?.click()")
        pg.wait_for_timeout(300)
        pg.evaluate(
            """() => { const s = window.__laoyou.state;
              s.dayReport = Object.assign({}, s.dayReport || {}, {
                day: s.day, revenue: 30432, bowls: 120, lost: 18, cash: 30551,
                items: [], notes: [], extras: [], hookLine: '', mainSlot: '',
                why: [], money: { change: 120 }, hint: '现金变化含熟客回礼与事件，不总等于营业额减料钱' });
              window.__laoyou.refresh(); }"""
        )
        pg.wait_for_timeout(650)
        screens["dayreport"] = snap(pg)
        pg.screenshot(path=str(EVID / "p1268-safe40-dayreport.png"))
        pg.evaluate("() => { const s = window.__laoyou.state; s.dayReport = null; window.__laoyou.refresh(); }")
        pg.wait_for_timeout(200)
        bad = {}
        for k, g in screens.items():
            why = []
            if g["overflowX"] > 1:
                why.append("overflowX=%s" % g["overflowX"])
            if not stage_fits(g):
                why.append("stage=%s" % g["stage"])
            if why:
                bad[k] = "; ".join(why)
        padded = screens["setup"]["padTop"] == "40px" and screens["setup"]["padLeft"] == "40px"
        day_ok = screens["dayreport"].get("dayReportVisible") and screens["shop"].get("panelOpen")
        ok = padded and day_ok and not bad
        detail = "注入 40px 安全区后 body padding=(%s,%s) · 四屏=%s · 出界/溢出屏=%s" % (
            screens["setup"]["padTop"], screens["setup"]["padLeft"],
            {k: {"overflowX": v["overflowX"], "stage_b": (v["stage"] or {}).get("b"), "vh": v["vh"]} for k, v in screens.items()},
            bad or "无")
        return ok, detail
    finally:
        ctx.close()


# ---------------------------------------------------------------- source checks
def run_source_checks():
    panels = PANELS_TS.read_text(encoding="utf-8")
    hud = HUD_TS.read_text(encoding="utf-8")
    guide = GUIDE_CSS.read_text(encoding="utf-8")

    vv_ok = (
        'window.addEventListener("resize", schedule)' in panels
        and 'window.visualViewport?.addEventListener("resize", schedule)' in panels
        and panels.count("bindCenterOnResize()") >= 2
    )
    check("s_vv_resize_wiring", vv_ok, "window.resize 与 visualViewport.resize 共用 schedule")

    aria_ok = (
        'const desc = title.getAttribute("data-aria-label");' in panels
        and 'if (desc) title.setAttribute("aria-label", desc);' in panels
        and 'title.setAttribute("aria-label", text);' in panels
    )
    check("s_aria_respect_source", aria_ok, "data-aria-label 优先、否则全文")

    obs_ok = (
        "let titleObserver: MutationObserver | null = null;" in panels
        and panels.count("titleObserver?.disconnect()") >= 2
        and "if (!title.isConnected)" in panels
        and "new MutationObserver(syncTitleLabel).observe(title, { childList: true, characterData: true, subtree: true });" in panels
    )
    check("s_observer_cleanup_source", obs_ok, "重挂前 disconnect + 离场 isConnected 自清 + 保留旧接线字面")

    g_ok = (
        re.search(r"z-index:\s*var\(--z-guide,\s*72\)", guide) is not None
        and re.search(r"z-index:\s*var\(--z-guide-restore,\s*41\)", guide) is not None
        and re.search(r"z-index:\s*-?\d+", guide) is None
    )
    check("s_guide_fallback_source", g_ok, "guide.css 两处 var 带回退值，无硬编码数字 z-index")

    esc_ok = (
        "if (!unreadView.isConnected) {" in hud
        and "unbindUnreadEsc();" in hud
        and 'window.removeEventListener("keydown", onUnreadEsc, true);' in hud
    )
    check("s_esc_selfclean_source", esc_ok, "onUnreadEsc 旧实例离场自清 + 解绑成对")


# ---------------------------------------------------------------- mutations
MUTATIONS = {
    "vv": {
        "path": PANELS_TS,
        "find": 'window.visualViewport?.addEventListener("resize", schedule);',
        "replace": "/* MB73 mutate: visualViewport listener removed */",
    },
    "fallback": {
        "path": GUIDE_CSS,
        "find": "z-index:var(--z-guide, 72);",
        "replace": "/* MB73 mutate: fallback removed */",
    },
    "aria": {
        "path": PANELS_TS,
        "find": 'const desc = title.getAttribute("data-aria-label");',
        "replace": "const desc = null; /* MB73 mutate: 不读 data-aria-label */",
    },
}


def mutate(b, which):
    spec = MUTATIONS[which]
    path = spec["path"]
    orig = path.read_bytes()
    text = orig.decode("utf-8")
    if spec["find"] not in text:
        print("SKIP：%s 找不到消融锚点：%s" % (which, spec["find"]), flush=True)
        return 0
    mut = text.replace(spec["find"], spec["replace"], 1)
    try:
        path.write_bytes(mut.encode("utf-8"))
        time.sleep(1.2)
        if which == "vv":
            ok, detail = eval_1295(b)
            label = "p1295_vv_resize_recalc"
        elif which == "fallback":
            ok, detail = eval_1258(b)
            label = "p1258_standalone_fallback"
        else:
            ok, detail = eval_1296(b)
            label = "p1296_aria_respect"
        red = not ok
        line = ("FAIL %s  · 消融后没能通过（红，符合预期） · %s" % (label, detail)) if red else (
            "PASS %s  · 消融后仍然通过（红样没红！） · %s" % (label, detail))
        print(line, flush=True)
        (EVID / ("mutate-red-%s.txt" % which)).write_text(line + "\n", encoding="utf-8")
        return 0 if red else 1
    finally:
        path.write_bytes(orig)
        time.sleep(0.8)


def main():
    global URL
    probe_watchdog.arm("mb73")
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--mutate", choices=list(MUTATIONS.keys()), default=None)
    args = ap.parse_args()
    URL = args.url
    print("URL", URL, "mutate=%s" % args.mutate, flush=True)

    with sync_playwright() as p:
        b = p.chromium.launch()
        if args.mutate:
            needle, path = {
                "vv": ("visualViewport", "/src/ui/panels.ts"),
                "fallback": ("z-index:var(--z-guide, 72)", "/src/ui/guide.css"),
                "aria": ("data-aria-label", "/src/ui/panels.ts"),
            }[args.mutate]
            if not dev_guard.serves_source(URL, needle, path, 220000):
                print("SKIP：服务的是构建产物（preview），消融要在 dev 上跑", flush=True)
                b.close()
                return 0
            rc = mutate(b, args.mutate)
            b.close()
            return rc

        tree_ok, tree_why = None, ""
        ctx, pg = new_page(b, 390, 844, True)
        try:
            boot(pg)
            tree_ok, tree_why = probe_tree.check_tree(pg)
        finally:
            ctx.close()
        check("z_tree_assert", bool(tree_ok), tree_why)

        ok, detail = eval_1258(b)
        check("p1258_standalone_fallback", ok, detail)

        ok, detail = eval_1295(b, shot=True)
        check("p1295_vv_resize_recalc", ok, detail)

        ok, detail = eval_1296(b, shot=True)
        check("p1296_aria_respect", ok, detail)

        ok, detail = eval_1297(b, shot=True)
        check("p1297_observer_50toggles", ok, detail)

        ok, detail = eval_1259(b, shot=True)
        check("p1259_esc_selfclean_removed", ok, detail)

        ok, detail = eval_1267(b, shot=True)
        check("p1267_keyboard_half_vv", ok, detail)

        ok, detail = eval_1268(b, shot=True)
        check("p1268_safe40_four_screens", ok, detail)

        run_source_checks()
        b.close()

    check("h_no_pageerror", len(PAGE_ERRORS) == 0, "pageerror %d 条 %s" % (len(PAGE_ERRORS), PAGE_ERRORS[:3]))

    ok_all = all(r["ok"] for r in ROWS)
    payload = {"url": URL, "ok": ok_all, "rows": ROWS, "runtime": RUNTIME, "pageErrors": PAGE_ERRORS}
    (EVID / "mb73-probe.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print("\n%d/%d PASS  %s" % (sum(1 for r in ROWS if r["ok"]), len(ROWS), "" if ok_all else "—— 有红"), flush=True)
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
