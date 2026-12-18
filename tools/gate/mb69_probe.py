# -*- coding: utf-8 -*-
"""批 MB69′（P1273–P1277）· 面板头五条尾巴探针。

用法：
  python -X utf8 tools/gate/mb69_probe.py --url http://localhost:4257/
  python -X utf8 tools/gate/mb69_probe.py --url http://localhost:4256/ --mutate resize
  --mutate: resize | snap | title | hint | body
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
EVID = GAME / "data" / "evidence" / "mb69-2026-12-18"
EVID.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(HERE))

from playwright.sync_api import sync_playwright  # noqa: E402

import dev_guard  # noqa: E402
import probe_watchdog  # noqa: E402
import probe_tree  # noqa: E402

URL = os.environ.get("PW_URL", "http://localhost:4257/")
PANELS_TS = GAME / "src" / "ui" / "panels.ts"
HUD_CSS = GAME / "src" / "ui" / "hud.css"
HUD_RESP = GAME / "src" / "ui" / "hud.responsive.css"
TABS = ["recipe", "staff", "shop", "perk", "contest", "collection", "ledger"]
LONG_TITLE = "老友粉店面板标题很长很长用来测试窄屏截断也能读到全文并且不会压住下面的页签和关闭按钮"
BASELINE_BODY = {
    ("320x568", "ledger"): (376.1, 15),
    ("320x568", "collection"): (454.8, 17),
    ("667x375", "ledger"): (213.3, 9),
    ("667x375", "collection"): (213.3, 9),
}

ROWS = []
PAGE_ERRORS = []
RUNTIME = {}
TREE = [None]


def check(name, cond, detail=""):
    ok = bool(cond)
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + (("  · " + detail) if detail else ""), flush=True)
    return ok


def new_page(b, w=390, h=664, mobile=False):
    kw = dict(viewport={"width": w, "height": h}, accept_downloads=True, service_workers="block")
    if mobile:
        kw.update(is_mobile=True, has_touch=True, device_scale_factor=3)
    ctx = b.new_context(**kw)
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
    pg.wait_for_selector("#game canvas", timeout=5000)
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
    pg.wait_for_timeout(400)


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


def click_panel_tab(pg, tab, wait=450):
    pg.evaluate(
        """(tab) => { const b = document.querySelector('.modal:not([hidden]) .modalhd [data-tab2="' + tab + '"]'); if (b) b.click(); }""",
        tab,
    )
    pg.wait_for_timeout(wait)


def open_panel_recipe(pg):
    open_tab(pg, "shop")
    click_panel_tab(pg, "recipe")


STATE_JS = r"""
() => {
  const q = (s) => document.querySelector(s);
  const cv = (el) => el ? (el.checkVisibility ? !!el.checkVisibility() : el.getClientRects().length > 0) : false;
  const rect = (el) => {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return {x: r.left, y: r.top, w: r.width, h: r.height, r: r.right, b: r.bottom};
  };
  const inside = (a, b) => !!a && !!b && a.x >= b.x - 0.5 && a.r <= b.r + 0.5 && a.y >= b.y - 0.5 && a.b <= b.b + 0.5;
  const modal = q('.modal:not([hidden])');
  const hd = modal && modal.querySelector('.modalhd');
  const body = modal && modal.querySelector('.modalbody');
  const pane = modal && modal.querySelector('.pane:not([hidden])');
  const title = hd && hd.querySelector('[data-mtitle]');
  const strip = hd && hd.querySelector('.mtabs');
  const close = hd && hd.querySelector('.mclose');
  const titleR = rect(title), stripR = rect(strip), hdR = rect(hd), bodyR = rect(body), paneR = rect(pane);
  const titleStyle = title ? getComputedStyle(title) : null;
  const stripStyle = strip ? getComputedStyle(strip) : null;
  const tabs = strip ? [...strip.querySelectorAll('[data-tab2]')] : [];
  const infos = tabs.map((el) => {
    const rr = rect(el);
    const hit = rr ? document.elementFromPoint(rr.x + rr.w / 2, rr.y + rr.h / 2) : null;
    return {
      id: el.dataset.tab2 || '', visible: cv(el), rect: rr,
      inside: inside(rr, stripR), hit: !!hit && (hit === el || el.contains(hit)),
    };
  });
  const activeEl = strip ? strip.querySelector('[data-tab2].on') : null;
  const activeR = rect(activeEl);
  const activeHit = activeR ? document.elementFromPoint(activeR.x + activeR.w / 2, activeR.y + activeR.h / 2) : null;
  const overlaps = [];
  if (titleR && cv(title) && stripR) {
    for (const t of infos) {
      if (!t.visible || !t.rect) continue;
      const clip = {
        x: Math.max(t.rect.x, stripR.x), r: Math.min(t.rect.r, stripR.r),
        y: Math.max(t.rect.y, stripR.y), b: Math.min(t.rect.b, stripR.b),
      };
      const ix = Math.min(titleR.r, clip.r) - Math.max(titleR.x, clip.x);
      const iy = Math.min(titleR.b, clip.b) - Math.max(titleR.y, clip.y);
      if (ix > 2 && iy > 2) overlaps.push(t.id);
    }
  }
  const lineYs = new Set();
  if (pane && bodyR) {
    const range = document.createRange();
    const tw = document.createTreeWalker(pane, NodeFilter.SHOW_TEXT);
    let tn;
    while ((tn = tw.nextNode())) {
      if (!tn.textContent || !tn.textContent.trim()) continue;
      range.selectNodeContents(tn);
      for (const cr of range.getClientRects()) {
        if (cr.width < 0.5 || cr.height < 0.5) continue;
        if (cr.bottom <= bodyR.y + 0.5 || cr.top >= bodyR.b - 0.5) continue;
        lineYs.add(Math.round(cr.top * 2) / 2);
      }
    }
  }
  const closeR = rect(close);
  return {
    vw: innerWidth, vh: innerHeight, modalOpen: !!modal,
    pane: pane ? pane.dataset.pane : null,
    hd: hdR, body: bodyR, bodyClientH: body ? body.clientHeight : 0, bodyScrollH: body ? body.scrollHeight : 0,
    textLines: lineYs.size,
    title: title ? {
      text: title.textContent || '', attr: title.getAttribute('title') || '', aria: title.getAttribute('aria-label') || '',
      rect: titleR, visible: cv(title), inside: inside(titleR, hdR), overlaps,
      sw: title.scrollWidth, cw: title.clientWidth, overflowing: title.scrollWidth > title.clientWidth + 1,
      style: titleStyle ? {whiteSpace: titleStyle.whiteSpace, textOverflow: titleStyle.textOverflow, overflow: titleStyle.overflow} : null,
    } : null,
    strip: strip ? {
      rect: stripR, left: strip.scrollLeft, sw: strip.scrollWidth, cw: strip.clientWidth,
      overflow: strip.scrollWidth > strip.clientWidth + 1,
      attrOverflow: strip.hasAttribute('data-overflow'), moreRight: strip.hasAttribute('data-more-right'),
      snap: stripStyle.scrollSnapType, mask: stripStyle.maskImage || stripStyle.webkitMaskImage || 'none',
      childCount: strip.children.length, buttonCount: strip.querySelectorAll('button').length,
      visible: cv(strip), insideHd: inside(stripR, hdR),
    } : null,
    active: activeEl ? {
      id: activeEl.dataset.tab2 || '', rect: activeR, visible: cv(activeEl), inside: inside(activeR, stripR),
      hit: !!activeHit && (activeHit === activeEl || activeEl.contains(activeHit)),
    } : null,
    tabs: infos, tabCount: tabs.length,
    titleTabOverlaps: overlaps,
    closeRect: closeR, closeVisible: cv(close), closeHit: !!(closeR && document.elementFromPoint(closeR.x + closeR.w / 2, closeR.y + closeR.h / 2) === close),
  };
}
"""


def state(pg):
    return pg.evaluate(STATE_JS)


def title_ok(s):
    t = s.get("title") or {}
    return bool(
        t.get("visible") and t.get("inside") and t.get("text") and t.get("attr") == t.get("text")
        and t.get("aria") == t.get("text") and not t.get("overlaps")
    )


def floor_ok(s):
    tabs = s.get("tabs") or []
    return bool(
        s.get("tabCount") == 7 and len(tabs) == 7
        and all(t.get("visible") and t.get("rect") and t["rect"]["w"] >= 43.5 and t["rect"]["h"] >= 43.5 for t in tabs)
    )


def brief(s):
    t = s.get("title") or {}
    st = s.get("strip") or {}
    ac = s.get("active") or {}
    return "title=%s(%s) strip=%s/%s sl=%s snap=%s mask=%s active=%s inside=%s pane=%s" % (
        (t.get("text") or "")[:16], (t.get("rect") or {}).get("w", 0), st.get("sw"), st.get("cw"),
        st.get("left"), st.get("snap"), (st.get("mask") or "none")[:18], ac.get("id"), ac.get("inside"), s.get("pane"),
    )


def run_edge(b, w, h):
    ctx, pg = new_page(b, w, h, False)
    try:
        boot(pg)
        if TREE[0] is None:
            TREE[0] = probe_tree.check_tree(pg)
        enter_game(pg)
        open_panel_recipe(pg)
        s = state(pg)
        tag = "%dx%d" % (w, h)
        RUNTIME["edge_" + tag + "_recipe"] = s
        check("a_%s_title_readable" % tag, title_ok(s), brief(s))
        check("b_%s_recipe_visible" % tag,
              s.get("active", {}).get("id") == "recipe" and s["active"]["inside"] and s["pane"] == "recipe",
              brief(s))
        check("e_%s_tab_floor" % tag, floor_ok(s), "tabs=%s" % [(t["id"], round(t["rect"]["w"], 1), round(t["rect"]["h"], 1)) for t in s["tabs"]])
        click_panel_tab(pg, "ledger")
        sl = state(pg)
        RUNTIME["edge_" + tag + "_ledger"] = sl
        ac = sl.get("active") or {}
        check("c_%s_last_tab_clickable" % tag,
              ac.get("id") == "ledger" and ac.get("inside") and ac.get("hit") and sl.get("pane") == "ledger",
              brief(sl))
        pg.screenshot(path=str(EVID / ("edge-%s-ledger.png" % tag)))
    finally:
        ctx.close()


def run_resize(b):
    ctx, pg = new_page(b, 390, 664, True)
    try:
        boot(pg)
        enter_game(pg)
        open_panel_recipe(pg)
        s0 = state(pg)
        check("p1273_recipe_initial_inside", s0["active"]["id"] == "recipe" and s0["active"]["inside"], brief(s0))
        click_panel_tab(pg, "ledger")
        a0 = state(pg)
        pg.set_viewport_size({"width": 430, "height": 932})
        pg.wait_for_timeout(650)
        a1 = state(pg)
        pg.set_viewport_size({"width": 390, "height": 664})
        pg.wait_for_timeout(650)
        a2 = state(pg)
        RUNTIME["resize_390_430_390"] = {"start": a0, "wide": a1, "back": a2}
        check("p1273_resize_back_inside",
              all(x.get("active") and x["active"].get("id") == "ledger" and x["active"].get("inside")
                  and x.get("pane") == "ledger" for x in (a0, a1, a2)),
              "start=%s wide=%s back=%s" % (brief(a0), brief(a1), brief(a2)))
        pg.set_viewport_size({"width": 664, "height": 390})
        pg.wait_for_timeout(650)
        r1 = state(pg)
        pg.set_viewport_size({"width": 390, "height": 664})
        pg.wait_for_timeout(650)
        r2 = state(pg)
        RUNTIME["resize_rotate"] = {"landscape": r1, "back": r2}
        check("p1273_rotate_back_inside",
              all(x.get("active") and x["active"].get("id") == "ledger" and x["active"].get("inside")
                  and x.get("pane") == "ledger" for x in (r1, r2)),
              "landscape=%s back=%s" % (brief(r1), brief(r2)))
    finally:
        ctx.close()


def run_hint(b):
    ctx, pg = new_page(b, 390, 664, True)
    try:
        boot(pg)
        enter_game(pg)
        open_panel_recipe(pg)
        s = state(pg)
        RUNTIME["hint_390"] = s
        st = s.get("strip") or {}
        visible_inside = [t for t in s.get("tabs", []) if t.get("visible") and t.get("inside")]
        check("p1276_overflow_hint_visible",
              bool(st.get("overflow") and st.get("attrOverflow") and st.get("moreRight")
                   and "linear-gradient" in (st.get("mask") or "")
                   and st.get("childCount") == 7 and st.get("buttonCount") == 7 and floor_ok(s)
                   and all(t.get("hit") for t in visible_inside)),
              "strip=%s/%s left=%s attr=%s/%s mask=%s children=%s/%s visible_inside=%d" % (
                  st.get("sw"), st.get("cw"), st.get("left"), st.get("attrOverflow"), st.get("moreRight"),
                  (st.get("mask") or "none")[:24], st.get("childCount"), st.get("buttonCount"), len(visible_inside)))
        pg.screenshot(path=str(EVID / "mb69-390-hint.png"))
        click_panel_tab(pg, "ledger")
        e = state(pg)
        RUNTIME["hint_390_end"] = e
        est = e.get("strip") or {}
        check("p1276_hint_clears_at_right_end",
              est.get("overflow") and not est.get("moreRight") and e.get("active", {}).get("inside"),
              "strip=%s/%s left=%s moreRight=%s mask=%s" % (
                  est.get("sw"), est.get("cw"), est.get("left"), est.get("moreRight"), (est.get("mask") or "none")[:24]))
    finally:
        ctx.close()


def run_title(b):
    ctx, pg = new_page(b, 390, 664, True)
    try:
        boot(pg)
        enter_game(pg)
        open_panel_recipe(pg)
        t0 = state(pg)
        check("p1275_normal_title_attr", title_ok(t0), "title=%r attr=%r aria=%r" % (
            (t0.get("title") or {}).get("text"), (t0.get("title") or {}).get("attr"), (t0.get("title") or {}).get("aria")))
        pg.evaluate("(t) => { const e = document.querySelector('.modal:not([hidden]) [data-mtitle]'); if (e) e.textContent = t; }", LONG_TITLE)
        pg.wait_for_timeout(300)
        t1 = state(pg)
        RUNTIME["title_long"] = t1
        tt = t1.get("title") or {}
        check("p1275_long_title_attr_full",
              tt.get("text") == LONG_TITLE and tt.get("attr") == LONG_TITLE and tt.get("aria") == LONG_TITLE
              and tt.get("overflowing") and tt.get("visible") and not tt.get("overlaps"),
              "textLen=%d attrLen=%d ariaLen=%d overflow=%s sw/cw=%s/%s" % (
                  len(tt.get("text") or ""), len(tt.get("attr") or ""), len(tt.get("aria") or ""),
                  tt.get("overflowing"), tt.get("sw"), tt.get("cw")))
        pg.screenshot(path=str(EVID / "mb69-390-title-long.png"))
        click_panel_tab(pg, "staff")
        t2 = state(pg)
        check("p1275_show_updates_title", title_ok(t2) and (t2.get("title") or {}).get("attr") != LONG_TITLE,
              "title=%r attr=%r" % ((t2.get("title") or {}).get("text"), (t2.get("title") or {}).get("attr")))
    finally:
        ctx.close()


def run_snap(b):
    ctx, pg = new_page(b, 768, 1024, False)
    try:
        boot(pg)
        enter_game(pg)
        open_panel_recipe(pg)
        pg.evaluate("() => { document.documentElement.style.fontSize = '150%'; }")
        pg.wait_for_timeout(300)
        base = state(pg)
        RUNTIME["snap_768_root150"] = base
        # 768 的 --t-tab 是舞台 px，根字号 150% 下仍 17.33px，条子不溢出；
        # 为了真正走到「溢出+点最后一枚」的旧 bug 路径，再只放大页签字号。
        pg.evaluate("() => { document.documentElement.style.setProperty('--t-tab','80px'); }")
        pg.wait_for_timeout(300)
        before = state(pg)
        click_panel_tab(pg, "ledger", wait=650)
        s = state(pg)
        RUNTIME["snap_768_forced"] = s
        st = s.get("strip") or {}
        ac = s.get("active") or {}
        check("p1274_snap_off_768",
              bool(st.get("overflow") and st.get("snap") == "none" and st.get("left", 0) > 1
                   and ac.get("id") == "ledger" and ac.get("inside") and ac.get("hit")),
              "root150=%s/%s overflow=%s; forced: sl=%s sw/cw=%s/%s snap=%s active=%s inside=%s hit=%s" % (
                  (base.get("strip") or {}).get("sw"), (base.get("strip") or {}).get("cw"),
                  (base.get("strip") or {}).get("overflow"), st.get("left"), st.get("sw"), st.get("cw"),
                  st.get("snap"), ac.get("id"), ac.get("inside"), ac.get("hit")))
    finally:
        ctx.close()


def run_desktop(b):
    ctx, pg = new_page(b, 1440, 900, False)
    try:
        boot(pg)
        enter_game(pg)
        open_panel_recipe(pg)
        s = state(pg)
        RUNTIME["desktop_1440"] = s
        st = s.get("strip") or {}
        check("p1276_no_hint_when_no_overflow",
              bool(not st.get("overflow") and not st.get("attrOverflow") and not st.get("moreRight")
                   and "linear-gradient" not in (st.get("mask") or "") and title_ok(s) and floor_ok(s)),
              "strip=%s/%s attr=%s/%s mask=%s %s" % (
                  st.get("sw"), st.get("cw"), st.get("attrOverflow"), st.get("moreRight"),
                  (st.get("mask") or "none")[:20], brief(s)))
    finally:
        ctx.close()


def run_bodies(b):
    for w, h, mobile in [(320, 568, True), (667, 375, True)]:
        ctx, pg = new_page(b, w, h, mobile)
        try:
            boot(pg)
            enter_game(pg)
            open_panel_recipe(pg)
            tag = "%dx%d" % (w, h)
            for tab in ["ledger", "collection"]:
                click_panel_tab(pg, tab)
                s = state(pg)
                RUNTIME["body_%s_%s" % (tag, tab)] = s
                base_h, base_lines = BASELINE_BODY[(tag, tab)]
                body_h = (s.get("body") or {}).get("h", 0)
                lines = s.get("textLines", 0)
                check("p1277_%s_%s_body_not_worse" % (tag, tab),
                      bool(body_h >= base_h - 0.6 and lines >= base_lines and s.get("pane") == tab),
                      "bodyH=%.1f (base %.1f) lines=%s (base %s) pane=%s" % (body_h, base_h, lines, base_lines, s.get("pane")))
                if (tag, tab) in [("320x568", "ledger"), ("667x375", "collection")]:
                    pg.screenshot(path=str(EVID / ("mb69-body-%s-%s.png" % (tag, tab))))
        finally:
            ctx.close()


def block_of(src, needle):
    at = src.find(needle)
    if at < 0:
        return ""
    depth = 0
    for k in range(src.find("{", at), len(src)):
        if src[k] == "{":
            depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0:
                return src[at:k + 1]
    return ""


def strip_comments(src):
    src = re.sub(r"/\*[\s\S]*?\*/", "", src).replace("\r\n", "\n")
    return re.sub(r"(^|[^:])//[^\n]*", r"\1", src)


def run_source_checks():
    panels = strip_comments(PANELS_TS.read_text(encoding="utf-8"))
    css = strip_comments(HUD_CSS.read_text(encoding="utf-8"))
    resp = strip_comments(HUD_RESP.read_text(encoding="utf-8"))
    ct = block_of(panels, "function centerTab(")
    show = block_of(panels, "const show = (tab: PanelTab")
    bind = block_of(panels, "function bindCenterOnResize")
    check("s_p1273_resize_wiring",
          bool('window.addEventListener("resize"' in panels and "centerResizeBound" in panels
               and "bindCenterOnResize();" in panels and "function bindCenterOnResize" in panels
               and "window.setTimeout(run, 100)" in bind and "centerTab(active.parentElement, active)" in bind
               and "scrollIntoView" not in ct and "scrollIntoView" not in show and "strip.scrollLeft +=" in ct),
          "centerTab=%d bind=%d show=%d" % (len(ct), len(bind), len(show)))
    tab_blocks = []
    pos = 0
    while True:
        i = resp.find(".mtabs {", pos)
        if i < 0:
            break
        tab_blocks.append(block_of(resp[i:], ".mtabs {"))
        pos = i + 7
    check("s_p1274_snap_none_global",
          bool(tab_blocks and all("scroll-snap-type: none;" in b and "x proximity" not in b for b in tab_blocks)),
          "mtabs blocks=%d; %s" % (len(tab_blocks), [("none" if "scroll-snap-type: none;" in b else "other") for b in tab_blocks]))
    check("s_p1275_title_sync",
          bool('title.setAttribute("title", text);' in panels and 'title.setAttribute("aria-label", text);' in panels
               and "MutationObserver" in panels and "syncTitleLabel();" in show),
          "titleAttr=%s aria=%s observer=%s showSync=%s" % (
              'title.setAttribute("title", text);' in panels,
              'title.setAttribute("aria-label", text);' in panels,
              "MutationObserver" in panels, "syncTitleLabel();" in show))
    mask = block_of(css, ".mtabs[data-more-right]")
    sync = block_of(panels, "function syncTabOverflow")
    check("s_p1276_mask_and_signal",
          bool(mask and "mask-image: linear-gradient" in mask and "calc(100% - 22px)" in mask
               and "strip.scrollWidth > strip.clientWidth + 1" in sync
               and 'strip.setAttribute("data-more-right", "")' in sync
               and 'strip.removeAttribute("data-more-right")' in sync),
          "mask=%d sync=%d" % (len(mask), len(sync)))


def _changed(paths):
    try:
        d = subprocess.run(
            ["git", "diff", "--name-only", "main", "--"] + paths, cwd=str(ROOT),
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        return [x for x in (d.stdout or "").splitlines() if x.strip()]
    except Exception as exc:  # noqa: BLE001
        return ["git 失败：%s" % exc]


MUTATIONS = {
    "resize": {
        "file": PANELS_TS,
        "find": "bindCenterOnResize();",
        "replace": "/* MB69 mutate: no resize bind */",
    },
    "snap": {
        "file": HUD_RESP,
        "find": "    scroll-snap-type: none;\n    -webkit-overflow-scrolling: touch;",
        "replace": "    scroll-snap-type: x proximity; /* MB69 mutate */\n    -webkit-overflow-scrolling: touch;",
    },
    "title": {
        "file": PANELS_TS,
        "find": 'title.setAttribute("title", text);',
        "replace": "/* MB69 mutate: no title attr */",
    },
    "hint": {
        "file": HUD_CSS,
        "find": ".mtabs[data-more-right] {",
        "replace": ".mtabs[data-more-right-disabled] { /* MB69 mutate */",
    },
    "body": {
        "file": HUD_CSS,
        "find": ".modalbody {\n  padding: 8px 10px 12px;\n  overflow: auto;\n}",
        "replace": ".modalbody {\n  padding: 8px 10px 12px;\n  overflow: auto;\n  max-height: 300px; /* MB69 mutate */\n}",
    },
}


def mutate(b, which):
    spec = MUTATIONS[which]
    path = spec["file"]
    orig = path.read_bytes()
    raw = orig.decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    find = spec["find"].replace("\n", nl)
    replace = spec["replace"].replace("\n", nl)
    if find not in raw:
        print("SKIP：%s 找不到消融锚点：%r" % (which, spec["find"]), flush=True)
        return 0
    mut = raw.replace(find, replace, 1)
    try:
        path.write_bytes(mut.encode("utf-8"))
        time.sleep(1.0)
        if which == "resize":
            ctx, pg = new_page(b, 390, 664, True)
            try:
                boot(pg); enter_game(pg); open_panel_recipe(pg); click_panel_tab(pg, "ledger")
                pg.set_viewport_size({"width": 430, "height": 932}); pg.wait_for_timeout(650)
                pg.set_viewport_size({"width": 390, "height": 664}); pg.wait_for_timeout(650)
                s = state(pg)
                red = not (s.get("active") and s["active"].get("id") == "ledger" and s["active"].get("inside"))
                detail = brief(s)
            finally:
                ctx.close()
        elif which == "snap":
            ctx, pg = new_page(b, 768, 1024, False)
            try:
                boot(pg); enter_game(pg); open_panel_recipe(pg)
                pg.evaluate("() => { document.documentElement.style.setProperty('--t-tab','80px'); }")
                pg.wait_for_timeout(300); click_panel_tab(pg, "ledger", wait=650)
                s = state(pg); st = s.get("strip") or {}; ac = s.get("active") or {}
                red = not (st.get("snap") == "none" and st.get("left", 0) > 1 and ac.get("inside") and ac.get("hit"))
                detail = "sl=%s snap=%s inside=%s hit=%s sw/cw=%s/%s" % (
                    st.get("left"), st.get("snap"), ac.get("inside"), ac.get("hit"), st.get("sw"), st.get("cw"))
            finally:
                ctx.close()
        elif which == "title":
            ctx, pg = new_page(b, 390, 664, True)
            try:
                boot(pg); enter_game(pg); open_panel_recipe(pg)
                pg.evaluate("(t) => { const e = document.querySelector('.modal:not([hidden]) [data-mtitle]'); if (e) e.textContent = t; }", LONG_TITLE)
                pg.wait_for_timeout(300); s = state(pg); tt = s.get("title") or {}
                red = not (tt.get("attr") == LONG_TITLE and tt.get("aria") == LONG_TITLE)
                detail = "attrLen=%s ariaLen=%s" % (len(tt.get("attr") or ""), len(tt.get("aria") or ""))
            finally:
                ctx.close()
        elif which == "hint":
            ctx, pg = new_page(b, 390, 664, True)
            try:
                boot(pg); enter_game(pg); open_panel_recipe(pg)
                s = state(pg); st = s.get("strip") or {}
                red = "linear-gradient" not in (st.get("mask") or "")
                detail = "mask=%s moreRight=%s" % ((st.get("mask") or "none")[:24], st.get("moreRight"))
            finally:
                ctx.close()
        elif which == "body":
            ctx, pg = new_page(b, 320, 568, True)
            try:
                boot(pg); enter_game(pg); open_panel_recipe(pg); click_panel_tab(pg, "ledger")
                s = state(pg); bh = (s.get("body") or {}).get("h", 0); lines = s.get("textLines", 0)
                base_h, base_lines = BASELINE_BODY[("320x568", "ledger")]
                red = bh < base_h - 0.6 or lines < base_lines
                detail = "bodyH=%.1f (base %.1f) lines=%s (base %s)" % (bh, base_h, lines, base_lines)
            finally:
                ctx.close()
        else:
            raise ValueError(which)
        line = ("FAIL mutate_%s · 消融红样成立（红，符合预期） · %s" % (which, detail)) if red else (
            "PASS mutate_%s · 消融后仍然绿（红样没红！） · %s" % (which, detail))
        print(line, flush=True)
        (EVID / ("mutate-red-%s.txt" % which)).write_text(line + "\n", encoding="utf-8")
        return 0 if red else 1
    finally:
        path.write_bytes(orig)
        time.sleep(0.6)


def main():
    global URL
    probe_watchdog.arm("mb69")
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--mutate", choices=list(MUTATIONS.keys()), default=None)
    args = ap.parse_args()
    URL = args.url
    print("URL", URL, "mutate=%s" % args.mutate, flush=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        if args.mutate:
            if not dev_guard.serves_source(URL, "syncTabOverflow", "/src/ui/panels.ts", 200000):
                print("SKIP：服务的是构建产物（preview），消融要在 dev 上跑", flush=True)
                b.close()
                return 0
            rc = mutate(b, args.mutate)
            b.close()
            return rc
        run_edge(b, 767, 800)
        run_edge(b, 768, 800)
        run_resize(b)
        run_hint(b)
        run_title(b)
        run_snap(b)
        run_desktop(b)
        run_bodies(b)
        run_source_checks()
        b.close()
    if TREE[0] is not None:
        check("z_tree_assert", TREE[0][0], TREE[0][1])
    sim_changed = _changed(["game/src/sim"])
    check("s_sim_untouched", len(sim_changed) == 0, "sim 改动 %d 个 %s" % (len(sim_changed), sim_changed[:3]))
    check("h_no_pageerror", len(PAGE_ERRORS) == 0, "pageerror %d 条 %s" % (len(PAGE_ERRORS), PAGE_ERRORS[:3]))
    ok_all = all(r["ok"] for r in ROWS)
    payload = {"url": URL, "ok": ok_all, "rows": ROWS, "runtime": RUNTIME, "pageErrors": PAGE_ERRORS}
    (EVID / "mb69-probe.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print("\n%d/%d PASS  %s" % (sum(1 for r in ROWS if r["ok"]), len(ROWS), "" if ok_all else "—— 有红"), flush=True)
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
