# -*- coding: utf-8 -*-
"""MB107′ 探针：手机 6 档矩阵固化与实测（P1433）· Playwright **Chromium 模拟视口**。

竖屏 360×740 / 390×844 / 412×915；横屏 844×390 / 667×375 / 740×360。
**这不是真机**：`is_mobile=True + has_touch=True` 只模拟 `(pointer: coarse)` / `(hover: none)`
与视口尺寸；真机 / 云真机 / 微信内置浏览器仍归 P1436。

每档判据（任务书 P1433）：
  1. `doc_no_h_overflow`：documentElement 无横向溢出（scrollWidth - innerWidth ≤ 1）
  2. `stage_in_viewport`：#stage 的屏幕盒在视口内（四边容差 1.5px，同时记录是否铺满）
  3. `recipe_modal_no_h_overflow`：配方弹窗 `.modalbody` 与可见 `.pane` 的
     scrollWidth - clientWidth ≤ 1
  4. `seven_tabs_open_own_pane`：七个页签用 Playwright 逐个真点，每次只出现一个
     可见 pane 且 data-pane 与所点页签一致、页签自身为选中态
  5. `seven_tabs_44_screen`：七个页签的真实屏幕盒（getBoundingClientRect）≥ 44×44，
     且在视口内；横屏同样按实际屏幕盒量（不折算 stage 内部坐标）
  6. `collection_modal_no_h_overflow`：图鉴弹窗 `.modalbody` 与可见 `.pane` 无横向溢出
  7. `collection_summary_44`：图鉴手册 `details.mpage > summary` 最小屏幕高 ≥ 43.5px
     （tap_floor 触控高地板），且至少有 1 条
  8. `pageerror_0`：无 pageerror
  9. `console_nonapi_error_0`：无 console error（`/laoyou-api/` 的预览替身 404 不计入产品错，
     单独记入 `api_console_errors` 供核对）

额外记录（只记录，不判过/不过）：
  - 每档 `#game canvas` 与文档内全部 canvas 的属性尺寸 / CSS 尺寸 / 渲染盒 / 缩放倍数（整数与否）
  - `pixelV5` 背景 `720×450` 的渲染盒、`object-fit`、有效缩放倍数（整数/非整数）
  - 竖屏是否真重排的判定信息：`data-stage`、竖屏媒体查询、`#left/#right/#cook/#tray/
    #bottombar/#phone-dock` 的显隐与相对位置、canvas 是否等比拉伸
  - 弹窗盒、页签尺寸原始值、collection summary 逐条高度

用法：
    python -X utf8 tools/gate/mb107_mobilematrix_probe.py
    python -X utf8 tools/gate/mb107_mobilematrix_probe.py --url http://localhost:4275/
    python -X utf8 tools/gate/mb107_mobilematrix_probe.py --out <json> --shots <dir>
    python -X utf8 tools/gate/mb107_mobilematrix_probe.py --only landscape-667x375
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

import probe_watchdog
from tap_floor import TOUCH_FLOOR

if __name__ == "__main__":
    probe_watchdog.arm("mb107_matrix")

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_URL = "http://localhost:4275/"
EVIDENCE_DIR = ROOT / "game" / "data" / "evidence" / "mb107-mobilematrix-2026-12-30"
DEFAULT_OUT = EVIDENCE_DIR / "mb107-mobilematrix.json"
DEFAULT_SHOTS = EVIDENCE_DIR / "shots"

TABS = ["recipe", "staff", "shop", "perk", "contest", "collection", "ledger"]
TIERS = [
    {"id": "portrait-360x740", "w": 360, "h": 740, "orientation": "portrait"},
    {"id": "portrait-390x844", "w": 390, "h": 844, "orientation": "portrait"},
    {"id": "portrait-412x915", "w": 412, "h": 915, "orientation": "portrait"},
    {"id": "landscape-844x390", "w": 844, "h": 390, "orientation": "landscape"},
    {"id": "landscape-667x375", "w": 667, "h": 375, "orientation": "landscape"},
    {"id": "landscape-740x360", "w": 740, "h": 360, "orientation": "landscape"},
]

UA_ANDROID = (
    "Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36"
)

# 页签触控地板：44×44 屏幕像素；浮点/取整容差 0.05（不改变 44 的门槛）
TAB_MIN = 44.0
TAB_EPS = 0.05
# 图鉴手册 summary 高度地板（与 tap_floor.TOUCH_FLOOR[0] 同口径）
SUMMARY_MIN = 43.5

DISCLAIMER = (
    "Chromium 模拟视口，非真机；真机/云真机仍归 P1436（is_mobile + has_touch 仅模拟 pointer:coarse 与视口）"
)

BASE_JS = r"""
() => {
  const r4 = (r) => ({x:+r.x.toFixed(3), y:+r.y.toFixed(3), w:+r.width.toFixed(3), h:+r.height.toFixed(3),
                      r:+r.right.toFixed(3), b:+r.bottom.toFixed(3)});
  const de = document.documentElement;
  const dom = (sel) => {
    const e = document.querySelector(sel);
    if (!e) return null;
    const b = e.getBoundingClientRect(), c = getComputedStyle(e);
    return {sel, rect:r4(b), display:c.display, position:c.position, transform:c.transform, zoom:c.zoom,
            overflow:c.overflow, w:c.width, h:c.height};
  };
  const canvases = Array.from(document.querySelectorAll('canvas')).map(e => {
    const r = e.getBoundingClientRect(), c = getComputedStyle(e);
    const aw = e.width || 0, ah = e.height || 0;
    const sx = aw ? r.width / aw : 0, sy = ah ? r.height / ah : 0;
    return {id:e.id || null, cls:String(e.className || ''), parentId:e.parentElement ? e.parentElement.id : null,
            parentCls:e.parentElement ? String(e.parentElement.className || '') : null,
            attrW:aw, attrH:ah, rect:r4(r), cssW:c.width, cssH:c.height, cssAspect:c.aspectRatio,
            sx:+sx.toFixed(4), sy:+sy.toFixed(4), delta:+(sx - sy).toFixed(4),
            uniform:Math.abs(sx - sy) <= 0.02,
            integerX:Math.abs(sx - Math.round(sx)) <= 0.01,
            integerY:Math.abs(sy - Math.round(sy)) <= 0.01,
            uniformInteger:(Math.abs(sx - sy) <= 0.02) && (Math.abs(sx - Math.round(sx)) <= 0.01)};
  });
  const gameCanvas = (() => {
    const e = document.querySelector('#game canvas');
    if (!e) return null;
    const r = e.getBoundingClientRect(), c = getComputedStyle(e);
    const aw = e.width || 0, ah = e.height || 0;
    const sx = aw ? r.width / aw : 0, sy = ah ? r.height / ah : 0;
    return {selector:'#game canvas', tag:e.tagName, id:e.id || null, cls:String(e.className || ''),
            attrW:aw, attrH:ah, rect:r4(r), cssW:c.width, cssH:c.height, cssAspect:c.aspectRatio,
            sx:+sx.toFixed(4), sy:+sy.toFixed(4), delta:+(sx - sy).toFixed(4),
            uniform:Math.abs(sx - sy) <= 0.02,
            integerX:Math.abs(sx - Math.round(sx)) <= 0.01,
            integerY:Math.abs(sy - Math.round(sy)) <= 0.01,
            uniformInteger:(Math.abs(sx - sy) <= 0.02) && (Math.abs(sx - Math.round(sx)) <= 0.01),
            cssSize:c.width + ' x ' + c.height};
  })();
  const pv = document.querySelector('.classic-v5-bg');
  let pv5 = null;
  if (pv) {
    const r = pv.getBoundingClientRect(), c = getComputedStyle(pv);
    const iw = pv.width || 720, ih = pv.height || 450;
    const sx = r.width / iw, sy = r.height / ih;
    const fit = c.objectFit || 'fill';
    let eff = null, effMode = fit;
    if (fit === 'cover') { eff = Math.max(sx, sy); effMode = 'max(cover)'; }
    else if (fit === 'contain') { eff = Math.min(sx, sy); effMode = 'min(contain)'; }
    else if (fit === 'fill') { eff = null; effMode = 'fill(non-uniform)'; }
    else if (fit === 'none') { eff = 1; effMode = 'none(1)'; }
    else if (fit === 'scale-down') { eff = Math.min(1, Math.min(sx, sy)); effMode = 'min(scale-down,1)'; }
    else { eff = Math.min(sx, sy); effMode = 'min(' + fit + ')'; }
    pv5 = {tag:pv.tagName, id:pv.id || null, cls:String(pv.className || ''),
           parentId:pv.parentElement ? pv.parentElement.id : null,
           attrW:iw, attrH:ih, rect:r4(r), cssW:c.width, cssH:c.height, objectFit:fit,
           objectPosition:c.objectPosition, sx:+sx.toFixed(4), sy:+sy.toFixed(4),
           boxDelta:+(sx - sy).toFixed(4), boxUniform:Math.abs(sx - sy) <= 0.02,
           effectiveMode:effMode, effectiveScale:(eff === null ? null : +eff.toFixed(4)),
           integer:(eff === null ? false : Math.abs(eff - Math.round(eff)) <= 0.01),
           nearestInt:(eff === null ? null : Math.round(eff)),
           deviationFromInt:(eff === null ? null : +Math.abs(eff - Math.round(eff)).toFixed(4))};
  }
  const ids = ['#hud', '#game', '#left', '#right', '#cook', '#tray', '#bottombar', '#phone-dock', '#topbar', '#datahud'];
  const layout = {};
  ids.forEach(s => { layout[s] = dom(s); });
  const vis = (x) => !!(x && x.display !== 'none' && x.rect.w > 0 && x.rect.h > 0);
  const g = layout['#game'], L = layout['#left'], R = layout['#right'], T = layout['#tray'],
        BB = layout['#bottombar'], D = layout['#phone-dock'];
  const rightBelowGame = (g && R && vis(R)) ? (R.rect.y >= g.rect.b - 2) : null;
  const rightBesideGame = (g && R && vis(R)) ? (R.rect.x >= g.rect.r - 2) : null;
  const reflow = {
    dataStage: de.getAttribute('data-stage'),
    dataClassicSkin: de.getAttribute('data-classic-skin'),
    mqPortrait: matchMedia('(orientation: portrait)').matches,
    mqCoarse: matchMedia('(pointer: coarse)').matches,
    mqHoverNone: matchMedia('(hover: none)').matches,
    bodyClass: String(document.body.className || ''),
    leftShown: vis(L), rightShown: vis(R), trayShown: vis(T), bottombarShown: vis(BB), phoneDockShown: vis(D),
    gameRect: g ? g.rect : null,
    rightRect: R ? R.rect : null, cookRect: layout['#cook'] ? layout['#cook'].rect : null,
    trayRect: T ? T.rect : null, bottombarRect: BB ? BB.rect : null,
    phoneDockRect: D ? D.rect : null,
    rightBelowGame: rightBelowGame, rightBesideGame: rightBesideGame,
    portraitLayoutSignal: (vis(R) && rightBelowGame === true && vis(BB) && !vis(L) && !vis(D)),
    landscapeLayoutSignal: (vis(L) && rightBesideGame === true && !vis(BB) && vis(D)),
    gameCanvasUniform: gameCanvas ? gameCanvas.uniform : null,
    gameCanvasSx: gameCanvas ? gameCanvas.sx : null,
    gameCanvasSy: gameCanvas ? gameCanvas.sy : null,
    pv5BoxUniform: pv5 ? pv5.boxUniform : null,
    pv5Fit: pv5 ? pv5.objectFit : null
  };
  return {
    vw: innerWidth, vh: innerHeight, dpr: devicePixelRatio,
    docSW: de.scrollWidth, docCW: de.clientWidth, docSH: de.scrollHeight,
    bodySW: document.body.scrollWidth,
    htmlOverflowX: getComputedStyle(de).overflowX, htmlOverflowY: getComputedStyle(de).overflowY,
    skin: de.getAttribute('data-classic-skin'), stageKind: de.getAttribute('data-stage'),
    stageScaleVar: getComputedStyle(de).getPropertyValue('--stage-scale').trim(),
    stageInvVar: getComputedStyle(de).getPropertyValue('--stage-inv').trim(),
    stage: dom('#stage'),
    canvases, gameCanvas, pv5, layout, reflow
  };
}
"""

MODAL_JS = r"""
() => {
  const vis = (e) => {
    if (!e) return false;
    const r = e.getBoundingClientRect(), c = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && c.display !== 'none' && c.visibility !== 'hidden';
  };
  const r4 = (r) => ({x:+r.x.toFixed(3), y:+r.y.toFixed(3), w:+r.width.toFixed(3), h:+r.height.toFixed(3),
                      r:+r.right.toFixed(3), b:+r.bottom.toFixed(3)});
  const modals = Array.from(document.querySelectorAll('#hud .modal'));
  const m = modals.find(e => !e.hidden && vis(e) && e.querySelector('.modalbox'));
  if (!m) return {modal:false, modalCount:modals.length, visibleModalCount:modals.filter(vis).length};
  const box = m.querySelector('.modalbox');
  const mb = m.querySelector('.modalbody');
  const panes = Array.from(m.querySelectorAll('.pane[data-pane]')).map(p => ({
    pane: p.getAttribute('data-pane'), visible: vis(p), rect: r4(p.getBoundingClientRect()),
    sw: p.scrollWidth, cw: p.clientWidth, delta: p.scrollWidth - p.clientWidth
  }));
  const visPanes = panes.filter(p => p.visible);
  const pane = visPanes.length ? visPanes[0] : null;
  const tabs = Array.from(m.querySelectorAll('.modalhd [data-tab2]')).map(b => {
    const r = b.getBoundingClientRect();
    return {tab: b.getAttribute('data-tab2'), text: (b.innerText || '').trim().slice(0, 10),
            cls: String(b.className || ''),
            on: b.classList.contains('on') || b.getAttribute('aria-selected') === 'true',
            rect: r4(r), sw: b.scrollWidth, cw: b.clientWidth};
  });
  const mtabs = m.querySelector('.mtabs');
  const br = r4(box.getBoundingClientRect());
  const mbInfo = mb ? {sw: mb.scrollWidth, cw: mb.clientWidth, delta: mb.scrollWidth - mb.clientWidth,
                        rect: r4(mb.getBoundingClientRect())} : null;
  return {
    modal: true, title: (m.querySelector('.mtitle') ? m.querySelector('.mtitle').innerText : '').trim(),
    box: br, boxInViewportX: br.x >= -1 && br.r <= innerWidth + 1,
    boxInViewportY: br.y >= -1 && br.b <= innerHeight + 1,
    mb: mbInfo, panes, visPaneCount: visPanes.length, pane, tabs,
    activeTabs: tabs.filter(t => t.on).map(t => t.tab),
    tabSW: mtabs ? mtabs.scrollWidth : null, tabCW: mtabs ? mtabs.clientWidth : null,
    docSW: document.documentElement.scrollWidth, vw: innerWidth, vh: innerHeight
  };
}
"""

COLL_JS = r"""
() => {
  const vis = (e) => {
    if (!e) return false;
    const r = e.getBoundingClientRect(), c = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && c.display !== 'none' && c.visibility !== 'hidden';
  };
  const vmod = Array.from(document.querySelectorAll('#hud .modal')).find(e => !e.hidden && vis(e));
  if (!vmod) return {pane: null, error: 'no visible modal'};
  const pane = Array.from(vmod.querySelectorAll('.pane[data-pane]')).find(vis);
  if (!pane) return {pane: null, error: 'no visible pane'};
  const sums = Array.from(pane.querySelectorAll('details.mpage > summary')).filter(vis);
  const heights = sums.map(s => s.getBoundingClientRect().height);
  const mb = pane.closest('.modalbody');
  return {
    pane: pane.getAttribute('data-pane'),
    sumCount: sums.length, allSummaryCount: pane.querySelectorAll('summary').length,
    heights: heights.map(h => +h.toFixed(3)),
    minH: heights.length ? +Math.min.apply(null, heights).toFixed(3) : 0,
    maxH: heights.length ? +Math.max.apply(null, heights).toFixed(3) : 0,
    mbSW: mb ? mb.scrollWidth : null, mbCW: mb ? mb.clientWidth : null,
    mbDelta: mb ? mb.scrollWidth - mb.clientWidth : null,
    paneSW: pane.scrollWidth, paneCW: pane.clientWidth, paneDelta: pane.scrollWidth - pane.clientWidth
  };
}
"""


def enter_classic(pg, base, seed=11):
    """?mode=classic&seed=11 → alley → chips first → open → classic 页面。"""
    pg.goto(f"{base.rstrip('/')}/?mode=classic&seed={seed}", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}",
                         timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(650)


def open_modal_recipe(pg):
    """按指针类型选入口：竖屏 #bottombar，横屏 #phone-dock 先展开再点。"""
    if pg.locator("#phone-dock").count():
        if pg.evaluate("() => document.body.classList.contains('dock-collapsed')"):
            pg.locator("#phone-dock [data-dock-toggle]").click()
            pg.wait_for_timeout(250)
        pg.locator('#phone-dock [data-tab="recipe"]').click()
    else:
        pg.locator('#bottombar [data-tab="recipe"]').click()
    pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=10000)
    pg.wait_for_timeout(400)


def tab_boxes_ok(tabs, vw, vh):
    problems = []
    found = [t.get("tab") for t in tabs]
    if sorted(found) != sorted(TABS):
        problems.append("tabs=%s" % found)
    for t in tabs:
        r = t["rect"]
        if r["x"] < -0.5 or r["r"] > vw + 0.5 or r["y"] < -0.5 or r["b"] > vh + 0.5:
            problems.append("%s 出视口 x=%.2f r=%.2f y=%.2f b=%.2f" % (t["tab"], r["x"], r["r"], r["y"], r["b"]))
        if r["w"] < TAB_MIN - TAB_EPS or r["h"] < TAB_MIN - TAB_EPS:
            problems.append("%s 尺寸 %.3f×%.3f < 44×44" % (t["tab"], r["w"], r["h"]))
    return (len(tabs) == 7 and not problems), {
        "count": len(tabs), "problems": problems,
        "minW": min([t["rect"]["w"] for t in tabs], default=0),
        "minH": min([t["rect"]["h"] for t in tabs], default=0),
        "boxes": [{"tab": t["tab"], "w": t["rect"]["w"], "h": t["rect"]["h"],
                   "x": t["rect"]["x"], "y": t["rect"]["y"], "r": t["rect"]["r"], "b": t["rect"]["b"]} for t in tabs],
    }


def run_tier(browser, tier, args, shots_dir):
    w, h = tier["w"], tier["h"]
    checks = []

    def add(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})
        print(("  PASS " if ok else "  FAIL ") + cid + " · " + json.dumps(detail, ensure_ascii=False), flush=True)

    result = {"id": tier["id"], "w": w, "h": h, "orientation": tier["orientation"],
              "checks": checks, "ok": False}
    page_errors = []
    console_errors = []
    api_console_errors = []
    ctx = None
    try:
        ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=2,
                                  is_mobile=True, has_touch=True, user_agent=UA_ANDROID)
        pg = ctx.new_page()
        pg.set_default_timeout(15000)

        def on_pageerror(e):
            page_errors.append(str(e)[:400])

        def on_console(msg):
            try:
                if msg.type != "error":
                    return
                loc = msg.location or {}
                loc_url = loc.get("url") or ""
                text = msg.text or ""
                item = {"url": loc_url, "text": text[:300]}
                if "/laoyou-api/" in loc_url or "/laoyou-api/" in text:
                    api_console_errors.append(item)
                else:
                    console_errors.append(item)
            except Exception as exc:  # noqa: BLE001
                console_errors.append({"url": "", "text": "listener error: %r" % (exc,)})

        pg.on("pageerror", on_pageerror)
        pg.on("console", on_console)

        enter_classic(pg, args.url)
        pg.wait_for_timeout(300)

        base = pg.evaluate(BASE_JS)
        result["base"] = base
        if shots_dir:
            pg.screenshot(path=str(shots_dir / f"{tier['id']}-main.png"))

        stage = base.get("stage") or {}
        sr = stage.get("rect") or {}
        inside = bool(sr) and sr["x"] >= -1.5 and sr["y"] >= -1.5 and sr["r"] <= w + 1.5 and sr["b"] <= h + 1.5
        fills = bool(sr) and abs(sr["x"]) <= 1.5 and abs(sr["y"]) <= 1.5 and abs(sr["w"] - w) <= 1.5 and abs(sr["h"] - h) <= 1.5
        add("doc_no_h_overflow", (base["docSW"] - base["vw"]) <= 1,
            {"docSW": base["docSW"], "innerWidth": base["vw"], "bodySW": base["bodySW"],
             "docCW": base["docCW"], "overflowX": base.get("htmlOverflowX")})
        add("stage_in_viewport", inside,
            {"stage": sr, "vw": w, "vh": h, "fillsViewport": fills,
             "transform": stage.get("transform"), "position": stage.get("position"),
             "stageKind": base.get("stageKind"), "stageScaleVar": base.get("stageScaleVar")})

        open_modal_recipe(pg)
        first = pg.evaluate(MODAL_JS)
        result["modal_first"] = first
        if shots_dir:
            pg.screenshot(path=str(shots_dir / f"{tier['id']}-recipe.png"))

        fpane = first.get("pane") or {}
        fmb = first.get("mb") or {}
        r_ok = (bool(first.get("modal")) and fpane.get("pane") == "recipe"
                and fmb.get("delta", 99) <= 1 and fpane.get("delta", 99) <= 1
                and first.get("visPaneCount") == 1 and first.get("boxInViewportX") is True)
        add("recipe_modal_no_h_overflow", r_ok,
            {"pane": fpane.get("pane"), "mbSW": fmb.get("sw"), "mbCW": fmb.get("cw"), "mbDelta": fmb.get("delta"),
             "paneSW": fpane.get("sw"), "paneCW": fpane.get("cw"), "paneDelta": fpane.get("delta"),
             "box": first.get("box"), "boxInViewportX": first.get("boxInViewportX"),
             "boxInViewportY": first.get("boxInViewportY"), "visPaneCount": first.get("visPaneCount")})

        # 七个页签逐个真点开各自 pane
        sweep = {}
        coll = None
        open_problems = []
        last_tabs = []
        for tab in TABS:
            entry = {"clicked": False, "paneOk": False, "active": False, "openedOk": False}
            try:
                pg.locator(f'.modalhd [data-tab2="{tab}"]').click(timeout=5000)
                entry["clicked"] = True
                pg.wait_for_timeout(350)
                snap = pg.evaluate(MODAL_JS)
                p = snap.get("pane") or {}
                entry["pane"] = p.get("pane")
                entry["visPaneCount"] = snap.get("visPaneCount")
                entry["activeTabs"] = snap.get("activeTabs")
                entry["title"] = snap.get("title")
                entry["mbDelta"] = (snap.get("mb") or {}).get("delta")
                entry["paneDelta"] = p.get("delta")
                entry["paneOk"] = bool(snap.get("modal")) and snap.get("visPaneCount") == 1 and p.get("pane") == tab
                entry["active"] = (tab in (snap.get("activeTabs") or []))
                entry["openedOk"] = entry["paneOk"] and entry["active"]
                sweep[tab] = {"pane": p.get("pane"), "visPaneCount": snap.get("visPaneCount"),
                              "activeTabs": snap.get("activeTabs"), "mbDelta": entry["mbDelta"],
                              "paneDelta": entry["paneDelta"], "paneSw": p.get("sw"), "paneCw": p.get("cw"),
                              "title": snap.get("title"), "box": snap.get("box")}
                if snap.get("tabs"):
                    last_tabs = snap.get("tabs")
                if tab == "collection":
                    coll = pg.evaluate(COLL_JS)
                    if shots_dir:
                        pg.screenshot(path=str(shots_dir / f"{tier['id']}-collection.png"))
                else:
                    if shots_dir:
                        pg.screenshot(path=str(shots_dir / f"{tier['id']}-tab-{tab}.png"))
            except Exception as exc:  # noqa: BLE001
                entry["error"] = "%s: %s" % (type(exc).__name__, str(exc)[:200])
            if not entry["openedOk"]:
                open_problems.append({"tab": tab, "entry": entry})
            sweep.setdefault(tab, {}).update({"click": entry})

        result["tab_sweep"] = sweep
        result["collection"] = coll or {}
        add("seven_tabs_open_own_pane", len(open_problems) == 0 and len(sweep) == 7,
            {"problems": open_problems, "clicked": [t for t in TABS if sweep.get(t, {}).get("click", {}).get("clicked")],
             "openedOk": [t for t in TABS if sweep.get(t, {}).get("click", {}).get("openedOk")],
             "panes": {t: sweep.get(t, {}).get("pane") for t in TABS}})

        ok_boxes, box_info = tab_boxes_ok(last_tabs, w, h)
        add("seven_tabs_44_screen", ok_boxes, dict(box_info, minFloor=TAB_MIN, eps=TAB_EPS))

        coll = coll or {}
        coll_ok = (coll.get("pane") == "collection" and coll.get("mbDelta") is not None
                   and coll.get("mbDelta") <= 1 and coll.get("paneDelta") is not None
                   and coll.get("paneDelta") <= 1)
        add("collection_modal_no_h_overflow", coll_ok,
            {"pane": coll.get("pane"), "mbSW": coll.get("mbSW"), "mbCW": coll.get("mbCW"), "mbDelta": coll.get("mbDelta"),
             "paneSW": coll.get("paneSW"), "paneCW": coll.get("paneCW"), "paneDelta": coll.get("paneDelta"),
             "collectionBox": (sweep.get("collection") or {}).get("box")})

        add("collection_summary_44", (coll.get("sumCount", 0) >= 1) and (coll.get("minH", 0) >= SUMMARY_MIN),
            {"sumCount": coll.get("sumCount"), "allSummaryCount": coll.get("allSummaryCount"),
             "minH": coll.get("minH"), "maxH": coll.get("maxH"), "floor": SUMMARY_MIN,
             "heights": coll.get("heights")})

        add("pageerror_0", not page_errors, {"count": len(page_errors), "errors": page_errors[:5]})
        add("console_nonapi_error_0", not console_errors,
            {"count": len(console_errors), "errors": console_errors[:5],
             "apiErrorCount": len(api_console_errors), "apiErrors": api_console_errors[:5]})
        result["api_console_errors"] = api_console_errors
        result["ok"] = all(c["ok"] for c in checks) and not page_errors
    except Exception as exc:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        result["error"] = "%s: %s" % (type(exc).__name__, str(exc)[:300])
        add("tier_error", False, {"error": result["error"], "pageErrors": page_errors[:3]})
        result["ok"] = False
    finally:
        if ctx is not None:
            try:
                ctx.close()
            except Exception as exc:  # noqa: BLE001
                print("ctx.close 报错（忽略）：%r" % (exc,), flush=True)
    result["checks_total"] = len(checks)
    result["checks_passed"] = sum(1 for c in checks if c["ok"])
    print("档位 %s：%s（%d/%d）" % (tier["id"], "PASS" if result["ok"] else "FAIL",
                                   result["checks_passed"], result["checks_total"]), flush=True)
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--shots", default=str(DEFAULT_SHOTS))
    ap.add_argument("--only", default="", help="只跑某一档（如 landscape-667x375），排障用")
    args = ap.parse_args()

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    shots_dir = Path(args.shots)
    shots_dir.mkdir(parents=True, exist_ok=True)
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

    todo = [t for t in TIERS if not args.only or t["id"] == args.only]
    if not todo:
        print("没有匹配 --only=%s 的档位" % args.only)
        return 2

    tiers = []
    print("MB107 手机 6 档矩阵 · Chromium 模拟视口（不是真机）· URL %s" % args.url, flush=True)
    print("声明：%s" % DISCLAIMER, flush=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            for tier in todo:
                print("\n==== %s（%d×%d，%s）====" % (tier["id"], tier["w"], tier["h"], tier["orientation"]),
                      flush=True)
                tiers.append(run_tier(browser, tier, args, shots_dir))
        finally:
            try:
                browser.close()
            except Exception as exc:  # noqa: BLE001
                print("browser.close 报错（忽略）：%r" % (exc,), flush=True)

    checks = [c for t in tiers for c in t["checks"]]
    bad = [c for c in checks if not c["ok"]]
    ok = bool(tiers) and all(t["ok"] for t in tiers)

    scaling = []
    for t in tiers:
        b = t.get("base") or {}
        gc = b.get("gameCanvas") or {}
        pv5 = b.get("pv5") or {}
        scaling.append({
            "tier": t["id"],
            "gameCanvas": {"attr": "%sx%s" % (gc.get("attrW"), gc.get("attrH")),
                           "css": gc.get("cssSize"), "rect": gc.get("rect"),
                           "sx": gc.get("sx"), "sy": gc.get("sy"), "uniform": gc.get("uniform"),
                           "uniformInteger": gc.get("uniformInteger")},
            "pixelV5": {"attr": "%sx%s" % (pv5.get("attrW"), pv5.get("attrH")),
                        "rect": pv5.get("rect"), "css": "%s x %s" % (pv5.get("cssW"), pv5.get("cssH")),
                        "objectFit": pv5.get("objectFit"), "sx": pv5.get("sx"), "sy": pv5.get("sy"),
                        "effectiveMode": pv5.get("effectiveMode"),
                        "effectiveScale": pv5.get("effectiveScale"),
                        "integer": pv5.get("integer"), "nearestInt": pv5.get("nearestInt")},
            "reflow": b.get("reflow"),
        })

    payload = {
        "probe": "mb107_mobilematrix_probe.py",
        "ok": ok,
        "url": args.url,
        "at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "engine": "playwright chromium headless（is_mobile=True + has_touch=True，UA Android 14 Pixel 7，DPR2）",
        "disclaimer": DISCLAIMER,
        "not_run": ["真机 iOS/Android", "云真机", "微信内置浏览器", "输入法顶起", "锁屏/切后台"],
        "tabs": TABS,
        "thresholds": {"tabMinW_H": TAB_MIN, "tabEps": TAB_EPS, "summaryMinH": SUMMARY_MIN,
                       "tapFloor": list(TOUCH_FLOOR), "overflowMaxDelta": 1},
        "tiers_all": [t["id"] for t in TIERS],
        "tiers_done": [t["id"] for t in tiers],
        "tiers_passed": sum(1 for t in tiers if t["ok"]),
        "checks_total": len(checks),
        "checks_passed": len(checks) - len(bad),
        "checks_failed": len(bad),
        "failed": [{"tier": t["id"], "check": c["id"], "detail": c["detail"]}
                   for t in tiers for c in t["checks"] if not c["ok"]],
        "scaling": scaling,
        "tiers": tiers,
    }
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n合计：档位 %d/%d 过 · 检查 %d/%d 过 · %s" % (
        payload["tiers_passed"], len(tiers), payload["checks_passed"], len(checks),
        "PASS" if ok else "FAIL"), flush=True)
    print("声明：%s" % DISCLAIMER, flush=True)
    print("JSON：%s" % out, flush=True)
    print("截图：%s" % shots_dir, flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
