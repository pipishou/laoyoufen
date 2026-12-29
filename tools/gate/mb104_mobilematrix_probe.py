# -*- coding: utf-8 -*-
"""MB104′ 探针：手机 6 档矩阵（P1433 本机固化）· Playwright **Chromium 模拟视口**。

  竖屏 360×740 / 390×844 / 412×915
  横屏 844×390 / 667×375 / 740×360

**这不是真机**：Chromium headless 的 `is_mobile=True + has_touch=True` 只是把
`(pointer: coarse)` / `(hover: none)` 媒体查询和视口尺寸模拟出来。真机、云真机、
微信内置浏览器、输入法顶起、锁屏/后台挂起 **仍然 not_run**（P1436）。

每档检查（判据来自 W0-mb103/gap-map.md P1433 验收判据 1 与 MB104 任务书）：
  1. `stage_fills_viewport`：`#stage` 实际盒铺满视口（x/y≈0，w/h≈vw/vh，容差 1.5px）
  2. `coarse_touch_media`：`(pointer: coarse)` 与 `(hover: none)` 真的命中（否则白测）
  3. `no_doc_h_overflow`：`documentElement.scrollWidth - innerWidth ≤ 1`
  4. `seven_tabs_visible_44`：七页签全在视口内且每个 ≥ 44×44 屏幕像素（容差 0.5 → 43.5，
     与 `tap_floor.TOUCH_FLOOR` 的高地板 43.5 同口径；宽按任务书 44 判）
  5. `recipe_first_open_no_overflow`：配方「首开」模态内容无横向溢出（scrollWidth-clientWidth ≤ 1）
  6. `collection_no_h_overflow`：图鉴页签无横向溢出（modalbody / pane 都 ≤ 1）
  7. `collection_legend_not_clipped`：图鉴四维图例（.trow2）不越出弹窗、说明文字不裁切
     （每条 .twhat 的 scrollWidth ≤ clientWidth+1）；换行方式（竖屏 normal/visible，横屏
     nowrap/ellipsis）作为 `legend_style` 观察项记录，不混进「裁切」判据
  8. `manual_summary_44`：图鉴「店里的手册」summary 最小高 ≥ 43.5（目标 44）
  9. `all_tabs_no_modal_overflow`：七个页签逐个点开，`.modalbody` 与可见 `.pane` 均无横向溢出
  10. `pageerror_0`：本档 pageerror 0 条

**如实记录**：横屏三档里，整弹窗被 `--stage-scale` 缩放（约 0.44×），手册 summary 的
屏幕高只有 ~21px、图例是 nowrap/ellipsis——本探针不替产品放水，按同一判据量出来是什么就写什么。

用法：
    python -X utf8 tools/gate/mb104_mobilematrix_probe.py --url http://localhost:4268/
    python -X utf8 tools/gate/mb104_mobilematrix_probe.py --out runs/W0-mb104/probe-matrix.json
    python -X utf8 tools/gate/mb104_mobilematrix_probe.py --only landscape-667x375
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

import probe_watchdog
from tap_floor import TOUCH_FLOOR  # 口径只认 tap_floor.py（高 43.5 屏幕像素）

if __name__ == "__main__":
    probe_watchdog.arm("mb104_matrix")

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_URL = "http://localhost:4268/"
DEFAULT_OUT = ROOT / "runs" / "W0-mb104" / "probe-matrix.json"
DEFAULT_SHOTS = ROOT / "runs" / "W0-mb104" / "probe-shots"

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
# 44 屏幕像素的触控地板，允许 0.5 取整误差（tap_floor.TOUCH_FLOOR 的高地板就是 43.5）
TAB_MIN = 43.5
TOUCH_MIN_H = TOUCH_FLOOR[0]

DISCLAIMER = (
    "本机 Chromium 模拟视口（is_mobile + has_touch → pointer:coarse），不是真机 / 真实 Safari；"
    "真机、云真机、微信内置浏览器、输入法、锁屏仍 not_run"
)

GEOM_JS = r"""
() => {
  const de = document.documentElement;
  const st = document.querySelector('#stage');
  const sr = st ? st.getBoundingClientRect() : null;
  const dock = document.querySelector('#phone-dock');
  const left = document.querySelector('#left');
  const bb = document.querySelector('#bottombar');
  const r2 = (r) => r ? {x:+r.x.toFixed(2), y:+r.y.toFixed(2), w:+r.width.toFixed(2), h:+r.height.toFixed(2),
                         r:+r.right.toFixed(2), b:+r.bottom.toFixed(2)} : null;
  return {
    vw: innerWidth, vh: innerHeight,
    docSW: de.scrollWidth, docCW: de.clientWidth,
    bodySW: document.body.scrollWidth,
    stage: r2(sr),
    coarse: matchMedia('(pointer: coarse)').matches,
    hoverNone: matchMedia('(hover: none)').matches,
    portraitMQ: matchMedia('(orientation: portrait)').matches,
    skin: de.getAttribute('data-classic-skin'),
    stageKind: de.getAttribute('data-stage'),
    scale: getComputedStyle(de).getPropertyValue('--stage-scale').trim(),
    dockMode: dock ? dock.getAttribute('data-mode') : null,
    dockCollapsed: document.body.classList.contains('dock-collapsed'),
    dockH: dock ? +(dock.getBoundingClientRect().height).toFixed(1) : 0,
    leftDisplay: left ? getComputedStyle(left).display : null,
    bottombarH: bb ? +(bb.getBoundingClientRect().height).toFixed(1) : 0,
  };
}
"""

MODAL_JS = r"""
() => {
  const vis = (e) => { const r=e.getBoundingClientRect(), c=getComputedStyle(e);
    return r.width>0 && r.height>0 && c.display!=='none' && c.visibility!=='hidden'; };
  const m = Array.from(document.querySelectorAll('#hud .modal')).find(e => !e.hidden && e.querySelector('.modalbox'));
  if (!m) return {modal:false};
  const mbr = (e) => { const r=e.getBoundingClientRect();
    return {x:+r.x.toFixed(2), y:+r.y.toFixed(2), w:+r.width.toFixed(2), h:+r.height.toFixed(2),
            r:+r.right.toFixed(2), b:+r.bottom.toFixed(2)}; };
  const mb = m.querySelector('.modalbody');
  const pane = Array.from(m.querySelectorAll('.pane[data-pane]')).find(vis);
  const box = m.querySelector('.modalbox');
  const tabs = Array.from(m.querySelectorAll('.modalhd [data-tab2]')).map(b => {
    const r = mbr(b);
    return {tab: b.getAttribute('data-tab2'), text: (b.innerText||'').trim().slice(0,8),
            x:r.x, y:r.y, w:r.w, h:r.h, r:r.r, b:r.b};
  });
  const mtabs = m.querySelector('.mtabs');
  return {
    modal: true, title: (m.querySelector('.mtitle')?.innerText||'').trim(),
    tabs, tabSW: mtabs ? mtabs.scrollWidth : null, tabCW: mtabs ? mtabs.clientWidth : null,
    box: mbr(box),
    mb: mb ? {sw: mb.scrollWidth, cw: mb.clientWidth, ox: mb.scrollWidth > mb.clientWidth + 1, ...mbr(mb)}
           : {sw:0, cw:0, ox:false},
    pane: pane ? {pane: pane.getAttribute('data-pane'), sw: pane.scrollWidth, cw: pane.clientWidth,
                  ox: pane.scrollWidth > pane.clientWidth + 1, ...mbr(pane)} : null,
  };
}
"""

COLL_JS = r"""
() => {
  const vis = (e) => { const r=e.getBoundingClientRect(), c=getComputedStyle(e);
    return r.width>0 && r.height>0 && c.display!=='none' && c.visibility!=='hidden'; };
  const pane = Array.from(document.querySelectorAll('#hud .modal .pane')).find(vis);
  const mb = pane ? pane.closest('.modalbody') : null;
  const mbr = mb ? mb.getBoundingClientRect() : null;
  const rows = pane ? Array.from(pane.querySelectorAll('.trow2')).filter(vis) : [];
  const sums = pane ? Array.from(pane.querySelectorAll('details.mpage > summary')).filter(vis) : [];
  const twhats = rows.map(r => {
    const t = r.querySelector('.twhat');
    const c = t ? getComputedStyle(t) : null;
    return {text: t ? (t.textContent||'').trim().slice(0, 18) : null,
            ws: c ? c.whiteSpace : null, of: c ? c.overflow : null, to: c ? c.textOverflow : null,
            sw: t ? t.scrollWidth : null, cw: t ? t.clientWidth : null,
            clipped: !!(t && t.scrollWidth > t.clientWidth + 1)};
  });
  const rowOut = rows.filter(r => { const x = r.getBoundingClientRect();
    return mbr && (x.right > mbr.right + 1 || x.left < mbr.left - 1); }).length;
  return {
    pane: pane ? pane.getAttribute('data-pane') : null,
    mbSW: mb ? mb.scrollWidth : null, mbCW: mb ? mb.clientWidth : null,
    mbOx: mb ? mb.scrollWidth > mb.clientWidth + 1 : null,
    paneSW: pane ? pane.scrollWidth : null, paneCW: pane ? pane.clientWidth : null,
    paneOx: pane ? pane.scrollWidth > pane.clientWidth + 1 : null,
    rows: rows.length, rowOut,
    twhats,
    clippedCount: twhats.filter(t => t.clipped).length,
    sumCount: sums.length,
    sumMinH: sums.length ? +Math.min(...sums.map(e => e.getBoundingClientRect().height)).toFixed(2) : 0,
  };
}
"""


def enter_classic(pg, base, seed=11, open_shop=True):
    pg.goto(f"{base.rstrip('/')}/?mode=classic&seed={seed}", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(650)
    if open_shop:
        b = pg.locator("[data-openpill]")
        if b.count() and not b.is_disabled():
            b.click()
            pg.wait_for_timeout(850)
        s = pg.locator("[data-guide-skip]")
        if s.count():
            s.first.click()
            pg.wait_for_timeout(250)


def open_modal_recipe(pg):
    """按指针类型选入口：竖屏 #bottombar（高 56），横屏 #phone-dock 先展开再点。"""
    if pg.locator("#phone-dock").count():
        if pg.evaluate("() => document.body.classList.contains('dock-collapsed')"):
            pg.locator("#phone-dock [data-dock-toggle]").click()
            pg.wait_for_timeout(250)
        pg.locator('#phone-dock [data-tab="recipe"]').click()
    else:
        pg.locator('#bottombar [data-tab="recipe"]').click()
    pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=10000)
    pg.wait_for_timeout(400)


def tabs_in_view_44(modal, vw, vh):
    tabs = modal.get("tabs") or []
    found = [t["tab"] for t in tabs]
    problems = []
    if sorted(found) != sorted(TABS):
        problems.append("tabs=%s" % found)
    for t in tabs:
        if t["x"] < -0.5 or t["r"] > vw + 0.5 or t["y"] < -0.5 or t["b"] > vh + 0.5:
            problems.append("%s 出视口 x=%.1f r=%.1f y=%.1f b=%.1f" % (t["tab"], t["x"], t["r"], t["y"], t["b"]))
        if t["w"] < TAB_MIN - 0.01 or t["h"] < TOUCH_MIN_H - 0.01:
            problems.append("%s 尺寸 %.1f×%.1f < 44×44" % (t["tab"], t["w"], t["h"]))
    return (len(tabs) == 7 and not problems), {"count": len(tabs), "problems": problems,
                                               "minW": min([t["w"] for t in tabs], default=0),
                                               "minH": min([t["h"] for t in tabs], default=0)}


def run_tier(browser, tier, args, shots_dir):
    w, h = tier["w"], tier["h"]
    checks = []

    def add(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})
        print(("  PASS " if ok else "  FAIL ") + cid + " · " + json.dumps(detail, ensure_ascii=False),
              flush=True)

    result = {"id": tier["id"], "w": w, "h": h, "orientation": tier["orientation"],
              "checks": checks, "ok": False}
    errors = []
    ctx = None
    try:
        ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=2,
                                  is_mobile=True, has_touch=True, user_agent=UA_ANDROID)
        pg = ctx.new_page()
        pg.set_default_timeout(15000)
        pg.on("pageerror", lambda e: errors.append(str(e)))
        enter_classic(pg, args.url, open_shop=True)
        geom = pg.evaluate(GEOM_JS)
        result["geom"] = geom
        if shots_dir:
            pg.screenshot(path=str(shots_dir / f"{tier['id']}-main.png"))

        stage = geom.get("stage") or {}
        near = lambda a, b: abs((a or 0) - b) <= 1.5
        stage_ok = (geom.get("skin") == "v5" and bool(stage) and near(stage.get("x"), 0) and near(stage.get("y"), 0)
                    and near(stage.get("w"), w) and near(stage.get("h"), h))
        add("stage_fills_viewport", stage_ok,
            {"stage": stage, "vw": w, "vh": h, "skin": geom.get("skin"),
             "stageKind": geom.get("stageKind"), "scale": geom.get("scale")})
        add("coarse_touch_media", bool(geom.get("coarse")) and bool(geom.get("hoverNone")),
            {"pointerCoarse": geom.get("coarse"), "hoverNone": geom.get("hoverNone"),
             "portraitMQ": geom.get("portraitMQ"), "dockMode": geom.get("dockMode"),
             "leftDisplay": geom.get("leftDisplay"), "bottombarH": geom.get("bottombarH")})
        add("no_doc_h_overflow", (geom.get("docSW") or 0) - (geom.get("vw") or 0) <= 1,
            {"docSW": geom.get("docSW"), "innerWidth": geom.get("vw"), "bodySW": geom.get("bodySW")})

        open_modal_recipe(pg)
        first = pg.evaluate(MODAL_JS)
        result["modal_first"] = first
        if shots_dir:
            pg.screenshot(path=str(shots_dir / f"{tier['id']}-recipe.png"))

        ok_tabs, tab_info = tabs_in_view_44(first, w, h)
        add("seven_tabs_visible_44", ok_tabs, tab_info)

        fpane = first.get("pane") or {}
        fmb = first.get("mb") or {}
        r_ok = (bool(first.get("modal")) and fpane.get("pane") == "recipe"
                and (fmb.get("sw", 0) - fmb.get("cw", 0)) <= 1 and (fpane.get("sw", 0) - fpane.get("cw", 0)) <= 1)
        add("recipe_first_open_no_overflow", r_ok,
            {"pane": fpane.get("pane"), "mbSW": fmb.get("sw"), "mbCW": fmb.get("cw"),
             "mbOX": fmb.get("ox"), "paneSW": fpane.get("sw"), "paneCW": fpane.get("cw"),
             "paneOX": fpane.get("ox")})

        sweep = {}
        coll = None
        for tab in TABS:
            pg.locator(f'.modalhd [data-tab2="{tab}"]').click()
            pg.wait_for_timeout(350)
            snap = pg.evaluate(MODAL_JS)
            p = snap.get("pane") or {}
            sweep[tab] = {"mb": snap.get("mb"), "pane": {k: p.get(k) for k in ("pane", "sw", "cw", "ox")}}
            if tab == "collection":
                coll = pg.evaluate(COLL_JS)
                if shots_dir:
                    pg.screenshot(path=str(shots_dir / f"{tier['id']}-collection.png"))
        result["tab_sweep"] = sweep
        result["collection"] = coll or {}

        # 每个页签的 .modalbody 都不许横向溢出（图鉴/配方/其它都算）
        bad_tabs = [t for t, s in sweep.items()
                    if (s["mb"]["sw"] - s["mb"]["cw"]) > 1 or s["pane"].get("ox")]
        add("all_tabs_no_modal_overflow", not bad_tabs,
            {"badTabs": {t: sweep[t] for t in bad_tabs},
             "maxDelta": max([(s["mb"]["sw"] - s["mb"]["cw"]) for s in sweep.values()], default=0)})

        coll = coll or {}
        coll_ok = (coll.get("pane") == "collection" and coll.get("mbOx") is False
                   and coll.get("paneOx") is False)
        add("collection_no_h_overflow", coll_ok,
            {"pane": coll.get("pane"), "mbSW": coll.get("mbSW"), "mbCW": coll.get("mbCW"),
             "mbOx": coll.get("mbOx"), "paneSW": coll.get("paneSW"), "paneCW": coll.get("paneCW"),
             "paneOx": coll.get("paneOx")})
        tw = coll.get("twhats") or []
        # 「不裁切」= 图例行不越出 modalbody，且每条说明文字实际没被截断（scrollWidth ≤ clientWidth+1）。
        # 横屏的 .twhat 是 nowrap/ellipsis（classic-v5 竖屏专用 CSS 不生效）：当前宽度下 sw==cw 没截到字，
        # 所以算过；换行方式作为观察项记下来，不冒充「裁切」。
        legend_ok = (coll.get("rows", 0) >= 1 and coll.get("rowOut") == 0 and len(tw) == coll.get("rows", 0)
                     and coll.get("clippedCount") == 0)
        result["legend_style"] = {
            "whiteSpace": sorted({t.get("ws") for t in tw}),
            "overflow": sorted({t.get("of") for t in tw}),
            "textOverflow": sorted({t.get("to") for t in tw}),
            "wraps": all(t.get("ws") == "normal" and t.get("of") == "visible" for t in tw),
        }
        add("collection_legend_not_clipped", legend_ok,
            {"rows": coll.get("rows"), "rowOut": coll.get("rowOut"), "clippedCount": coll.get("clippedCount"),
             "whatWhiteSpace": sorted({t.get("ws") for t in tw}), "whatOverflow": sorted({t.get("of") for t in tw}),
             "textOverflow": sorted({t.get("to") for t in tw}), "sample": tw[:2]})
        add("manual_summary_44", coll.get("sumCount", 0) >= 1 and coll.get("sumMinH", 0) >= TOUCH_MIN_H,
            {"sumCount": coll.get("sumCount"), "sumMinH": coll.get("sumMinH"), "floor": TOUCH_MIN_H})
        add("pageerror_0", not errors, {"errors": errors[:3], "count": len(errors)})
        result["ok"] = all(c["ok"] for c in checks) and not errors
    except Exception as exc:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        result["error"] = "%s: %s" % (type(exc).__name__, str(exc)[:200])
        add("tier_error", False, {"error": result["error"], "errors": errors[:3]})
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
    ap.add_argument("--shots", default="", help="截图目录（默认 <out 同目录>/probe-shots）")
    ap.add_argument("--only", default="", help="只跑某一档（如 landscape-667x375），排障用")
    args = ap.parse_args()

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    shots_dir = Path(args.shots) if args.shots else (out.parent / "probe-shots")
    shots_dir.mkdir(parents=True, exist_ok=True)

    todo = [t for t in TIERS if not args.only or t["id"] == args.only]
    if not todo:
        print("没有匹配 --only=%s 的档位" % args.only)
        return 2

    tiers = []
    print("MB104 手机 6 档矩阵 · Chromium 模拟视口（不是真机）· URL %s" % args.url, flush=True)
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
    payload = {
        "probe": "mb104_mobilematrix_probe.py",
        "ok": ok,
        "url": args.url,
        "at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "engine": "playwright chromium headless（is_mobile + has_touch，UA Android 14 Pixel 7）",
        "disclaimer": DISCLAIMER,
        "not_run": ["真机 iOS/Android", "云真机", "微信内置浏览器", "输入法顶起", "锁屏/切后台"],
        "tiers_all": [t["id"] for t in TIERS],
        "tiers_done": [t["id"] for t in tiers],
        "tiers_passed": sum(1 for t in tiers if t["ok"]),
        "checks_total": len(checks),
        "checks_passed": len(checks) - len(bad),
        "checks_failed": len(bad),
        "tiers": tiers,
    }
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n合计：档位 %d/%d 过 · 检查 %d/%d 过 · %s" % (
        payload["tiers_passed"], len(tiers), payload["checks_passed"], len(checks),
        "PASS" if ok else "FAIL"), flush=True)
    print("声明：%s" % DISCLAIMER, flush=True)
    print("JSON：%s" % out, flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
