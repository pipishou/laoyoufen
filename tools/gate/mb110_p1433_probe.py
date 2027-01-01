# -*- coding: utf-8 -*-
"""MB110′ 探针：P1433「integer 模式的设备物理像素整数档」· Playwright Chromium 模拟视口。

背景（MB109′ 实测）：720×450 的 classic 背景在 360/390/412 宽竖屏（576 逻辑宽）下
contain fit 只有 0.5 / 0.5417 / 0.5722，CSS ≥1× 整数档放不下，旧 integer 模式如实回退。
本批改为「设备物理像素整数档」口径：CSS 倍数 × devicePixelRatio = 每个源像素占的物理像素数，
取不超过 fit 的最大正整数档 k（CSS 倍数 = k/dpr）：
  · DPR2：0.5× CSS = 360 CSS px = 720 物理px → 1 物理px/源px（360/390/412 都放得下；
          390/412 右侧留 30/52 CSS px 深色底）
  · DPR3：1/3× CSS = 240 CSS px = 720 物理px → 1 物理px/源px；2/3× 需 1440 物理px 放不下
  · DPR2.625（安卓常见）：1/2.625× CSS ≈ 0.3810× = 274.2857 CSS px = 720 物理px → 1 物理px/源px
  · DPR1 / DPR1.5（360 宽 = 360/540 物理px < 720）：没有任何整数档 → 如实回退 contain，
    不写 tier / --pixel-fit-css-w，写 data-pixel-fit-fallback="1"，标签说明原因
  · 横屏 + integer：规则不生效，如实回退（标签写「非竖屏」）

每档跑两次：默认（不带 ?pixelFit）与 `?pixelFit=integer`，并对比：
  - 默认：data-pixel-fit / tier / fallback 都不存在、--pixel-fit-css-w 为空；背景与画布规则不变
  - device 档：tier=device、fallback 不存在、--pixel-fit-css-w=720×scale、标签含
    「设备像素整数档 1×」「1 物理像素/源像素」「DPR N」且**不含**「（整数倍）」或「保持默认铺满」；
    背景 contentScale×dpr = 1（整数物理像素），屏幕宽 = 720×scale，左对齐、整幅可见、pixelated；
    #stage/#game/#topbar/#cook/#right/#tray/#bottombar 七盒与默认一致（0.05px）；
    画布 object-fit 与有效倍数与默认一致（integer 只动背景，不动画布）
  - fallback 档：tier 不存在、fallback=1、--pixel-fit-css-w 为空、标签含「保持默认铺满」
    「无 ≥1× 整数档」，背景/画布/七盒与默认一致（证明没有伪造 1×）
  - 另加一档 390 DPR2 `?pixelFit=half` 护栏：新规则不泄漏到 half（tier 不存在、背景仍 0.5×/360px）

旧构建预演（`--inject`）：preview 是旧 dist 时新 TS/CSS 不在包内；探针只读注入源 CSS 并在页面里
按 viewport.ts 的同一公式写 tier / --pixel-fit-css-w / fallback / label，**不改仓库、不写 dist**。
注入档的 summary.injectedOk=true 只证明 CSS+公式在真实布局里的几何效果；**nativeOk=false 表示
旧 dist 尚未验证原生实现**，W0 重建后必须不带 --inject 复跑并加 --require-native。

用法：
    python -X utf8 tools/gate/mb110_p1433_probe.py --url http://localhost:4278/ --out runs/W0-mb110/p1433-native-olddist.json
    python -X utf8 tools/gate/mb110_p1433_probe.py --url http://localhost:4278/ --inject --out runs/W0-mb110/p1433-inject.json --shots runs/W0-mb110/shots-inject
    # W0 重建 dist 后（权威）：
    python -X utf8 tools/gate/mb110_p1433_probe.py --url http://localhost:4278/ --require-native --out runs/W0-mb110/p1433-native.json --shots runs/W0-mb110/shots
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

import probe_watchdog

if __name__ == "__main__":
    probe_watchdog.arm("mb110_p1433", 600)

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_URL = "http://localhost:4278/"
DEFAULT_OUT = ROOT / "runs" / "W0-mb110" / "p1433-probe.json"
PIXELFIT_CSS = ROOT / "game" / "src" / "ui" / "classic-v5-pixelfit.css"

UA_ANDROID = (
    "Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36"
)

TIERS = [
    # DPR2：0.5× CSS = 1 物理px/源px，屏幕宽 360 CSS px
    {"id": "portrait-360x740-dpr2", "w": 360, "h": 740, "dpr": 2, "orientation": "portrait",
     "expect": "device", "deviceScale": 1, "cssScale": 0.5, "cssWidth": 360.0},
    {"id": "portrait-390x844-dpr2", "w": 390, "h": 844, "dpr": 2, "orientation": "portrait",
     "expect": "device", "deviceScale": 1, "cssScale": 0.5, "cssWidth": 360.0},
    {"id": "portrait-412x915-dpr2", "w": 412, "h": 915, "dpr": 2, "orientation": "portrait",
     "expect": "device", "deviceScale": 1, "cssScale": 0.5, "cssWidth": 360.0},
    # DPR3：1/3× CSS = 1 物理px/源px，屏幕宽 240 CSS px（2/3× 需 1440 物理px，放不下）
    {"id": "portrait-360x740-dpr3", "w": 360, "h": 740, "dpr": 3, "orientation": "portrait",
     "expect": "device", "deviceScale": 1, "cssScale": 1 / 3, "cssWidth": 240.0},
    {"id": "portrait-390x844-dpr3", "w": 390, "h": 844, "dpr": 3, "orientation": "portrait",
     "expect": "device", "deviceScale": 1, "cssScale": 1 / 3, "cssWidth": 240.0},
    {"id": "portrait-412x915-dpr3", "w": 412, "h": 915, "dpr": 3, "orientation": "portrait",
     "expect": "device", "deviceScale": 1, "cssScale": 1 / 3, "cssWidth": 240.0},
    # 安卓常见非整数 DPR：1/2.625× CSS = 1 物理px/源px，屏幕宽 274.2857 CSS px
    {"id": "portrait-412x915-dpr2.625", "w": 412, "h": 915, "dpr": 2.625, "orientation": "portrait",
     "expect": "device", "deviceScale": 1, "cssScale": 1 / 2.625, "cssWidth": 720 / 2.625},
    # DPR 不足：无整数档 → 如实回退 contain
    {"id": "portrait-360x740-dpr1", "w": 360, "h": 740, "dpr": 1, "orientation": "portrait",
     "expect": "fallback"},
    {"id": "landscape-844x390-dpr2", "w": 844, "h": 390, "dpr": 2, "orientation": "landscape",
     "expect": "fallback"},
]
BOX_SELECTORS = ["#stage", "#game", "#topbar", "#cook", "#right", "#tray", "#bottombar"]

MEASURE_JS = r"""
() => {
  const r4 = (r) => ({x:+r.x.toFixed(3), y:+r.y.toFixed(3), w:+r.width.toFixed(3), h:+r.height.toFixed(3),
                      r:+r.right.toFixed(3), b:+r.bottom.toFixed(3)});
  const kindOf = (s) => {
    if (!(s > 0)) return "invalid";
    if (Math.abs(s - Math.round(s)) <= 0.002) return "integer";
    if (Math.abs(s * 2 - Math.round(s * 2)) <= 0.004) return "half";
    return "fractional";
  };
  const measure = (el, label) => {
    if (!el) return null;
    const r = el.getBoundingClientRect(), c = getComputedStyle(el);
    const aw = el.width || 0, ah = el.height || 0;
    const sx = aw ? r.width / aw : 0, sy = ah ? r.height / ah : 0;
    const fit = c.objectFit || "fill";
    const uniform = fit === "fill" ? Math.abs(sx - sy) <= 0.02 : true;
    let eff = null, fullFrame = null;
    if (fit === "cover") { eff = Math.max(sx, sy); fullFrame = false; }
    else if (fit === "contain") { eff = Math.min(sx, sy); fullFrame = true; }
    else if (fit === "none") { eff = 1; fullFrame = sx >= 1 && sy >= 1; }
    else if (fit === "scale-down") { eff = Math.min(1, Math.min(sx, sy)); fullFrame = true; }
    else if (fit === "fill") { eff = uniform ? (sx + sy) / 2 : null; fullFrame = uniform; }
    else { eff = Math.min(sx, sy); fullFrame = true; }
    return {
      label, tag: el.tagName, id: el.id || null, cls: String(el.className || ""),
      attrW: aw, attrH: ah, attrRatio: ah ? +(aw / ah).toFixed(4) : null,
      rect: r4(r), cssW: c.width, cssH: c.height,
      objectFit: fit, objectPosition: c.objectPosition, imageRendering: c.imageRendering,
      boxSx: +sx.toFixed(4), boxSy: +sy.toFixed(4), boxDelta: +(sx - sy).toFixed(4),
      contentScale: eff === null ? null : +eff.toFixed(4),
      contentScaleKind: eff === null ? "fill" : kindOf(eff),
      contentUniform: uniform,
      fullFrameVisible: fullFrame,
      floorHalf: eff === null ? null : +(Math.floor(eff * 2 + 1e-6) / 2).toFixed(3),
    };
  };
  const boxes = {};
  for (const sel of ["#stage", "#game", "#topbar", "#cook", "#right", "#tray", "#bottombar",
                     "#hud > .classic-v5-bg"]) {
    const e = document.querySelector(sel);
    boxes[sel] = e ? r4(e.getBoundingClientRect()) : null;
  }
  const de = document.documentElement;
  const cs = getComputedStyle(de);
  const gc = document.querySelector("#game canvas");
  const bg = document.querySelector("#hud > .classic-v5-bg") || document.querySelector(".classic-v5-bg");
  const disp = (sel) => {
    const e = document.querySelector(sel);
    if (!e) return null;
    const c = getComputedStyle(e);
    return c.display + "/" + c.visibility;
  };
  const dpr = window.devicePixelRatio;
  const bd = measure(bg, ".classic-v5-bg");
  if (bd) {
    bd.deviceScale = bd.contentScale === null ? null : +(bd.contentScale * dpr).toFixed(4);
    bd.deviceScaleKind = bd.contentScale === null ? "fill" : kindOf(bd.contentScale * dpr);
  }
  return {
    innerW: window.innerWidth, innerH: window.innerHeight, dpr: dpr,
    docScrollW: de.scrollWidth, docScrollH: de.scrollHeight, docClientW: de.clientWidth,
    docOverflowX: Math.max(0, de.scrollWidth - window.innerWidth),
    bodyScrollW: document.body ? document.body.scrollWidth : null,
    stageKind: de.dataset.stage || null, viewportMode: de.dataset.viewport || null,
    pixelFit: de.dataset.pixelFit || null, classicSkin: de.dataset.classicSkin || null,
    pixelFitTier: de.dataset.pixelFitTier || null,
    pixelFitFallback: de.dataset.pixelFitFallback || null,
    pixelFitLabel: de.dataset.pixelFitLabel || null,
    pixelFitCssWVar: cs.getPropertyValue("--pixel-fit-css-w").trim(),
    hudOpen: de.dataset.hudOpen || null,
    stageScaleVar: cs.getPropertyValue("--stage-scale").trim(),
    stageInvVar: cs.getPropertyValue("--stage-inv").trim(),
    stageWVar: cs.getPropertyValue("--stage-w").trim(),
    stageHVar: cs.getPropertyValue("--stage-h").trim(),
    bodyClass: String(document.body.className || ""),
    display: { left: disp("#left"), right: disp("#right"), tray: disp("#tray"),
               bottom: disp("#bottombar"), dock: disp("#phone-dock") },
    boxes,
    gameCanvas: measure(gc, "#game canvas"),
    backdrop: bd,
    allCanvases: Array.from(document.querySelectorAll("canvas")).map(
      (e) => measure(e, (e.id || String(e.className || "canvas")))),
  };
}
"""

# 旧 dist 预演：按 viewport.ts 的同一公式写属性/变量/标签（只改当前页面 DOM，不改仓库）
EMULATE_JS = r"""
() => {
  const de = document.documentElement;
  const cs = getComputedStyle(de);
  if (de.dataset.pixelFit !== "integer") return;
  if (de.dataset.stage !== "portrait") {
    delete de.dataset.pixelFitTier;
    de.dataset.pixelFitFallback = "1";
    de.dataset.pixelFitLabel = "非竖屏：整数档不生效，保持默认";
    de.style.removeProperty("--pixel-fit-css-w");
    return;
  }
  const dpr = window.devicePixelRatio > 0 ? window.devicePixelRatio : 1;
  const stageW = parseFloat(cs.getPropertyValue("--stage-w"));
  const scale = parseFloat(cs.getPropertyValue("--stage-scale"));
  const boxW = stageW * scale;
  const fit = boxW / 720;
  const k = Math.floor(fit * dpr + 1e-6);
  const fmt = (n) => String(Number(n.toFixed(4)));
  if (k >= 1) {
    const sc = k / dpr;
    const ds = sc * dpr;
    const isCssInt = Math.abs(sc - Math.round(sc)) <= 0.002;
    const snapped = sc < fit - 1e-6;
    de.dataset.pixelFitTier = isCssInt ? "css" : "device";
    delete de.dataset.pixelFitFallback;
    de.style.setProperty("--pixel-fit-css-w", (720 * sc).toFixed(4) + "px");
    if (isCssInt) {
      de.dataset.pixelFitLabel = `${fmt(sc)}×（整数倍）` +
        (dpr !== 1 ? `；设备像素 ${fmt(ds)}×（${fmt(ds)} 物理像素/源像素，DPR ${fmt(dpr)}）` : "");
    } else {
      de.dataset.pixelFitLabel = `${fmt(sc)}× CSS（设备像素整数档 ${fmt(ds)}×：` +
        `${fmt(ds)} 物理像素/源像素，DPR ${fmt(dpr)}）` + (snapped ? `；自 ${fmt(fit)}× 向下吸附` : "");
    }
  } else {
    delete de.dataset.pixelFitTier;
    de.dataset.pixelFitFallback = "1";
    de.style.removeProperty("--pixel-fit-css-w");
    let label = `${fmt(fit)}×（contain）；无 ≥1× 整数档，保持默认铺满`;
    if (dpr !== 1) {
      label += `（DPR ${fmt(dpr)}：contain 每源像素 ${fmt(fit * dpr)} 物理像素，无设备像素整数档）`;
    }
    de.dataset.pixelFitLabel = label;
  }
}
"""


def url_for(base: str, seed: int, pixel_fit: str = "") -> str:
    q = f"mode=classic&seed={seed}"
    if pixel_fit:
        q += f"&pixelFit={pixel_fit}"
    return f"{base.rstrip('/')}/?{q}"


def enter_classic(pg, base: str, seed: int = 11, pixel_fit: str = "") -> None:
    """?mode=classic&seed=11[&pixelFit=…] → alley → chips first → open → classic 页面。"""
    pg.goto(url_for(base, seed, pixel_fit), wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function(
        "()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}",
        timeout=15000,
    )
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(650)


def fmt_dpr(dpr: float) -> str:
    return f"{float(dpr):.4f}".rstrip("0").rstrip(".") or "0"


def run_once(browser, tier, base, seed, pixel_fit="", inject=False, shot_path=None):
    w, h = tier["w"], tier["h"]
    rec = {
        "tier": tier["id"], "viewport": {"w": w, "h": h}, "dpr": tier["dpr"],
        "pixelFitParam": pixel_fit or None,
        "injected": False, "ok": False, "error": None,
        "pageErrors": [], "consoleErrors": [], "apiConsoleErrors": [], "measure": None,
    }
    ctx = None
    try:
        ctx = browser.new_context(
            viewport={"width": w, "height": h}, device_scale_factor=tier["dpr"],
            is_mobile=True, has_touch=True, user_agent=UA_ANDROID,
        )
        pg = ctx.new_page()
        pg.set_default_timeout(15000)

        def on_pageerror(e):
            rec["pageErrors"].append(str(e)[:400])

        def on_console(msg):
            try:
                if msg.type != "error":
                    return
                txt = msg.text[:300]
                loc = ""
                try:
                    loc = (msg.location or {}).get("url") or ""
                except Exception:
                    loc = ""
                combined = txt + " " + loc
                entry = {"text": txt, "url": loc[:300]}
                if "/laoyou-api/" in combined or "laoyou-api" in combined:
                    rec["apiConsoleErrors"].append(entry)
                else:
                    rec["consoleErrors"].append(entry)
            except Exception:
                pass

        pg.on("pageerror", on_pageerror)
        pg.on("console", on_console)
        enter_classic(pg, base, seed, pixel_fit)

        if pixel_fit and inject:
            pg.add_style_tag(content=PIXELFIT_CSS.read_text(encoding="utf-8"))
            if pixel_fit == "integer":
                pg.evaluate(EMULATE_JS)
            rec["injected"] = True
            pg.wait_for_timeout(350)

        pg.wait_for_timeout(350)
        rec["measure"] = pg.evaluate(MEASURE_JS)
        rec["ok"] = True
        if shot_path:
            Path(shot_path).parent.mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=str(shot_path), full_page=False)
    except Exception as e:  # noqa: BLE001 - 探针要把失败落盘而不是中断整批
        rec["error"] = f"{type(e).__name__}: {e}"[:600]
    finally:
        if ctx is not None:
            try:
                ctx.close()
            except Exception:
                pass
    return rec


def box_diffs(base_m, var_m, tol=0.05):
    diffs = []
    for sel in BOX_SELECTORS:
        ra = (base_m.get("boxes") or {}).get(sel)
        rb = (var_m.get("boxes") or {}).get(sel)
        if (ra is None) != (rb is None):
            diffs.append({"sel": sel, "default": ra, "variant": rb})
            continue
        if ra is None:
            continue
        for k in ("x", "y", "w", "h"):
            if abs(ra[k] - rb[k]) > tol:
                diffs.append({"sel": sel, "field": k, "default": ra[k], "variant": rb[k]})
    return diffs


def check_common(tier, rec, checks):
    def add(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})
        print(("  PASS " if ok else "  FAIL ") + f"{tier['id']}.{cid} · " +
              json.dumps(detail, ensure_ascii=False), flush=True)

    m = rec.get("measure")
    if not rec.get("ok") or not m:
        add("loaded", False, {"error": rec.get("error")})
        return False
    add("loaded", True, {"injected": rec.get("injected")})
    add("doc_no_h_overflow", m["docOverflowX"] <= 1,
        {"docOverflowX": m["docOverflowX"], "innerW": m["innerW"]})
    portrait = tier["orientation"] == "portrait"
    want_w = "576px" if portrait else "1024px"
    add("stage_logical_width", m.get("stageWVar") == want_w,
        {"stageWVar": m.get("stageWVar"), "want": want_w, "stageKind": m.get("stageKind")})
    add("no_pageerror", len(rec["pageErrors"]) == 0, rec["pageErrors"])
    add("console_nonapi_error_0", len(rec["consoleErrors"]) == 0,
        {"consoleErrors": rec["consoleErrors"], "apiConsoleErrors": rec["apiConsoleErrors"]})
    return True


def check_default(tier, rec):
    checks = []
    ok = check_common(tier, rec, checks)

    def add(cid, ok_, detail):
        checks.append({"id": cid, "ok": bool(ok_), "detail": detail})
        print(("  PASS " if ok_ else "  FAIL ") + f"default.{tier['id']}.{cid} · " +
              json.dumps(detail, ensure_ascii=False), flush=True)

    if not ok:
        return checks
    m = rec["measure"]
    portrait = tier["orientation"] == "portrait"

    add("default_attrs_absent",
        m.get("pixelFit") is None and m.get("pixelFitTier") is None
        and m.get("pixelFitFallback") is None and m.get("pixelFitLabel") is None
        and m.get("pixelFitCssWVar") == "",
        {"pixelFit": m.get("pixelFit"), "tier": m.get("pixelFitTier"),
         "fallback": m.get("pixelFitFallback"), "label": m.get("pixelFitLabel"),
         "cssWVar": m.get("pixelFitCssWVar")})

    gc = m.get("gameCanvas")
    add("canvas_present_4x3_and_uniform",
        bool(gc) and gc["attrW"] == 512 and gc["attrH"] == 384
        and gc["contentUniform"] and (gc["contentScale"] or 0) > 0,
        {"attrW": gc and gc["attrW"], "attrH": gc and gc["attrH"],
         "objectFit": gc and gc["objectFit"], "contentScale": gc and gc["contentScale"]})

    bd = m.get("backdrop")
    if bd:
        ir = bd["imageRendering"] or ""
        add("backdrop_pixelated", ("pixelated" in ir or "crisp-edges" in ir),
            {"imageRendering": ir})
        eff = bd["contentScale"] or 0
        if portrait:
            # MB112′（P1451）：竖屏默认改为 cover 铺满店景（不再只露顶部一条）。
            fit = max(bd["boxSx"], bd["boxSy"])
            add("backdrop_cover_honest",
                abs(eff - fit) <= 0.003 and bd["objectFit"] == "cover" and bd["contentUniform"] is True,
                {"contentScale": eff, "fit": round(fit, 4), "kind": bd["contentScaleKind"],
                 "deviceScale": bd.get("deviceScale"), "objectFit": bd["objectFit"],
                 "rectW": bd["rect"]["w"], "rectH": bd["rect"]["h"]})
        else:
            fit = max(bd["boxSx"], bd["boxSy"]) if bd["objectFit"] == "cover" else min(bd["boxSx"], bd["boxSy"])
            add("backdrop_landscape_unchanged",
                abs(eff - fit) <= 0.003 and bd["contentUniform"],
                {"contentScale": eff, "fit": round(fit, 4), "objectFit": bd["objectFit"],
                 "boxSx": bd["boxSx"], "boxSy": bd["boxSy"]})
    else:
        add("backdrop_present", False, {"error": "缺少 .classic-v5-bg"})
    return checks


def check_integer(tier, base_rec, var_rec):
    checks = []
    ok = check_common(tier, var_rec, checks)

    def add(cid, ok_, detail):
        checks.append({"id": cid, "ok": bool(ok_), "detail": detail})
        print(("  PASS " if ok_ else "  FAIL ") + f"integer.{tier['id']}.{cid} · " +
              json.dumps(detail, ensure_ascii=False), flush=True)

    dm = base_rec.get("measure")
    m = var_rec.get("measure")
    if not ok or not dm:
        return checks
    dpr = tier["dpr"]
    dpr_s = fmt_dpr(dpr)
    expect = tier["expect"]

    add("attr_set", m.get("pixelFit") == "integer",
        {"data-pixel-fit": m.get("pixelFit"), "injected": var_rec.get("injected")})

    diffs = box_diffs(dm, m)
    add("stage_hud_boxes_unchanged", len(diffs) == 0,
        {"compared": BOX_SELECTORS, "tolerancePx": 0.05, "diffs": diffs[:8]})

    gc, dgc = m.get("gameCanvas"), dm.get("gameCanvas")
    add("canvas_unchanged", bool(gc and dgc) and gc["objectFit"] == dgc["objectFit"]
        and abs((gc["contentScale"] or 0) - (dgc["contentScale"] or 0)) <= 0.003,
        {"default": dgc and dgc["objectFit"], "variant": gc and gc["objectFit"],
         "defaultScale": dgc and dgc["contentScale"], "variantScale": gc and gc["contentScale"]})

    bd, dbd = m.get("backdrop"), dm.get("backdrop")
    if not bd or not dbd:
        add("backdrop_present", False, {"error": "背景缺失"})
        return checks
    label = m.get("pixelFitLabel") or ""
    ir = bd["imageRendering"] or ""
    add("backdrop_pixelated", ("pixelated" in ir or "crisp-edges" in ir),
        {"imageRendering": ir})

    if expect == "device":
        want_css = tier["cssWidth"]
        want_dev = tier["deviceScale"]
        want_scale = tier["cssScale"]
        add("tier_is_device", m.get("pixelFitTier") == "device" and m.get("pixelFitFallback") is None,
            {"tier": m.get("pixelFitTier"), "fallback": m.get("pixelFitFallback")})
        add("css_var_is_tier_width", m.get("pixelFitCssWVar") == f"{want_css:.4f}px",
            {"cssWVar": m.get("pixelFitCssWVar"), "want": f"{want_css:.4f}px"})
        add("label_honest_device_integer",
            ("设备像素整数档 " + f"{want_dev:g}" + "×") in label
            and (f"{want_dev:g} 物理像素/源像素") in label
            and ("DPR " + dpr_s) in label
            and "（整数倍）" not in label
            and "保持默认铺满" not in label,
            {"label": label, "dpr": dpr})

        eff = bd["contentScale"] or 0
        dev_scale = bd.get("deviceScale") or 0
        add("bg_device_integer",
            abs(eff - want_scale) <= 0.003 and abs(dev_scale - want_dev) <= 0.003
            and bd.get("deviceScaleKind") == "integer"
            and bd["objectFit"] == "contain" and bd["fullFrameVisible"] is True,
            {"contentScale": eff, "wantCssScale": round(want_scale, 4),
             "deviceScale": dev_scale, "wantDeviceScale": want_dev,
             "deviceKind": bd.get("deviceScaleKind"), "cssKind": bd["contentScaleKind"],
             "objectFit": bd["objectFit"], "fullFrameVisible": bd["fullFrameVisible"],
             "rule": f"k=floor(fit×{dpr_s})={round(want_dev)}；CSS 倍数=k/dpr；每个源像素 {round(want_dev)} 个物理像素"})

        add("bg_width_css", abs(bd["rect"]["w"] - want_css) <= 0.75,
            {"rectW": bd["rect"]["w"], "wantCssWidth": round(want_css, 4),
             "rectH": bd["rect"]["h"], "wantRectH": round(want_css * 450 / 720, 4)})
        add("bg_ratio_16_10", abs(bd["rect"]["h"] - bd["rect"]["w"] * 450 / 720) <= 0.75,
            {"rectW": bd["rect"]["w"], "rectH": bd["rect"]["h"]})
        st = m["boxes"].get("#stage") or {}
        add("bg_left_top_aligned",
            abs(bd["rect"]["x"] - st.get("x", -999)) <= 1.5
            and abs(bd["rect"]["y"] - st.get("y", -999)) <= 1.5,
            {"bg": {"x": bd["rect"]["x"], "y": bd["rect"]["y"]},
             "stage": {"x": st.get("x"), "y": st.get("y")},
             "objectPosition": bd["objectPosition"]})
        gap = tier["w"] - (bd["rect"]["x"] + bd["rect"]["w"])
        want_gap = tier["w"] - want_css
        add("bg_right_gap", abs(gap - want_gap) <= 1.0,
            {"gapRightCss": round(gap, 2), "wantGapCss": round(want_gap, 2),
             "note": "右侧留 #stage 深色底；不是拉伸、不是裁切"})
        add("default_not_tier",
            dm.get("pixelFitTier") is None and dm.get("pixelFitFallback") is None
            and dm.get("pixelFitCssWVar") == "",
            {"defaultTier": dm.get("pixelFitTier"), "defaultCssWVar": dm.get("pixelFitCssWVar")})
        if dpr == 3:
            add("two_thirds_not_used",
                abs(eff - 1 / 3) <= 0.003 and eff < 2 / 3 - 0.01,
                {"contentScale": eff, "twoThirdsCssScale": round(2 / 3, 4),
                 "why": "2/3 CSS × 720 = 480 CSS px = 1440 物理px > 1080/1170/1236 物理px，放不下"})
    else:
        # fallback：DPR 不足 或 横屏
        portrait = tier["orientation"] == "portrait"
        add("tier_absent_and_fallback_set",
            m.get("pixelFitTier") is None and m.get("pixelFitFallback") == "1",
            {"tier": m.get("pixelFitTier"), "fallback": m.get("pixelFitFallback")})
        add("css_var_absent", m.get("pixelFitCssWVar") == "",
            {"cssWVar": m.get("pixelFitCssWVar")})
        if portrait:
            base_ok = ("保持默认铺满" in label and "无 ≥1× 整数档" in label
                       and "（整数倍）" not in label)
            # DPR1 时标签与 MB109′ 旧文本逐字一致（不追加 DPR 说明）；DPR>1 才追加设备像素口径
            extra_ok = True if dpr == 1 else (
                ("DPR " + dpr_s) in label and "无设备像素整数档" in label)
            add("label_honest_fallback", base_ok and extra_ok,
                {"label": label, "dpr": dpr, "dpr1KeepsOldLabel": dpr == 1})
        else:
            add("label_honest_landscape_fallback", "非竖屏" in label,
                {"label": label})
        add("bg_unchanged_vs_default",
            abs((bd["contentScale"] or 0) - (dbd["contentScale"] or 0)) <= 0.002
            and bd["objectFit"] == dbd["objectFit"],
            {"defaultScale": dbd["contentScale"], "variantScale": bd["contentScale"],
             "defaultFit": dbd["objectFit"], "variantFit": bd["objectFit"],
             "defaultWidth": dbd["rect"]["w"], "variantWidth": bd["rect"]["w"]})
        # MB112′（P1451）：竖屏默认背景是 cover 铺满，内容倍数可能 >1；回退的诚实判据是
        # 「背景与默认完全相同、tier/变量均未设」，而不是旧的「倍数必须 <1」。
        fallback_unchanged = (
            abs((bd["contentScale"] or 0) - (dbd["contentScale"] or 0)) <= 0.002
            and bd["objectFit"] == dbd["objectFit"]
        )
        add("bg_not_faked_integer", fallback_unchanged,
            {"variantScale": bd["contentScale"], "defaultScale": dbd["contentScale"],
             "variantFit": bd["objectFit"], "defaultFit": dbd["objectFit"],
             "deviceScale": bd.get("deviceScale"),
             "rule": "没有可用整数档就不动背景（维持默认 cover 铺满）；不设 tier、不伪造整数倍"})
    return checks


def check_half_guard(tier, base_rec, var_rec):
    checks = []
    ok = check_common(tier, var_rec, checks)

    def add(cid, ok_, detail):
        checks.append({"id": cid, "ok": bool(ok_), "detail": detail})
        print(("  PASS " if ok_ else "  FAIL ") + f"half.{tier['id']}.{cid} · " +
              json.dumps(detail, ensure_ascii=False), flush=True)

    dm = base_rec.get("measure")
    m = var_rec.get("measure")
    if not ok or not dm:
        return checks
    bd, dbd = m.get("backdrop"), dm.get("backdrop")
    add("attr_half_no_tier",
        m.get("pixelFit") == "half" and m.get("pixelFitTier") is None
        and m.get("pixelFitFallback") is None and m.get("pixelFitCssWVar") == ""
        and m.get("pixelFitLabel") is None,
        {"pixelFit": m.get("pixelFit"), "tier": m.get("pixelFitTier"),
         "fallback": m.get("pixelFitFallback"), "cssWVar": m.get("pixelFitCssWVar"),
         "label": m.get("pixelFitLabel")})
    add("half_rule_unchanged",
        bool(bd and dbd) and abs((bd["contentScale"] or 0) - 0.5) <= 0.002
        and abs(bd["rect"]["w"] - 360.0) <= 0.75
        and abs((bd["contentScale"] or 0) - (dbd["contentScale"] or 0)) > 0.02,
        {"variantScale": bd and bd["contentScale"], "defaultScale": dbd and dbd["contentScale"],
         "variantWidth": bd and bd["rect"]["w"]})
    add("boxes_unchanged", len(box_diffs(dm, m)) == 0, {"diffs": box_diffs(dm, m)[:8]})
    gc, dgc = m.get("gameCanvas"), dm.get("gameCanvas")
    add("canvas_unchanged", bool(gc and dgc) and gc["objectFit"] == dgc["objectFit"]
        and abs((gc["contentScale"] or 0) - (dgc["contentScale"] or 0)) <= 0.003,
        {"defaultScale": dgc and dgc["contentScale"], "variantScale": gc and gc["contentScale"]})
    return checks


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--shots", default="", help="可选：截图目录（默认不截）")
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--only", default="", help="只跑名称含该子串的档，排障用")
    ap.add_argument("--inject", action="store_true",
                    help="旧 dist 预演：只读注入源 CSS + 按同一公式写属性/变量/标签（不改仓库/构建）")
    ap.add_argument("--require-native", action="store_true",
                    help="要求所有档都是原生通过（W0 重建 dist 后复跑用；旧 dist 不加）")
    args = ap.parse_args()

    tiers = [t for t in TIERS if not args.only or args.only in t["id"]]
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    shots_dir = Path(args.shots) if args.shots else None
    if shots_dir:
        shots_dir.mkdir(parents=True, exist_ok=True)

    started = time.time()
    tiers_out = []
    variants_out = []
    half_guard = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            for tier in tiers:
                print(f"[MB110] default · {tier['id']} (dpr={tier['dpr']})", flush=True)
                shot = str(shots_dir / f"{tier['id']}_default.png") if shots_dir else None
                rec = run_once(browser, tier, args.url, args.seed, pixel_fit="",
                               inject=False, shot_path=shot)
                checks = check_default(tier, rec)
                tiers_out.append({"id": tier["id"], "w": tier["w"], "h": tier["h"],
                                  "dpr": tier["dpr"], "orientation": tier["orientation"],
                                  "expect": tier["expect"],
                                  "checks": checks, "ok": all(c["ok"] for c in checks),
                                  "pageErrors": rec["pageErrors"],
                                  "consoleErrors": rec["consoleErrors"],
                                  "apiConsoleErrors": rec["apiConsoleErrors"],
                                  "error": rec["error"], "measure": rec["measure"]})

                print(f"[MB110] integer · {tier['id']} (dpr={tier['dpr']}, expect={tier['expect']})", flush=True)
                ishot = str(shots_dir / f"{tier['id']}_integer.png") if shots_dir else None
                vrec = run_once(browser, tier, args.url, args.seed, pixel_fit="integer",
                                inject=args.inject, shot_path=ishot)
                schecks = check_integer(tier, rec, vrec)
                variants_out.append({
                    "tier": tier["id"], "w": tier["w"], "h": tier["h"], "dpr": tier["dpr"],
                    "orientation": tier["orientation"], "expect": tier["expect"],
                    "checks": schecks, "ok": all(c["ok"] for c in schecks),
                    "injected": vrec["injected"],
                    "native": (not vrec["injected"]) and bool(vrec.get("measure"))
                              and vrec["measure"].get("pixelFit") == "integer",
                    "error": vrec["error"], "measure": vrec["measure"],
                })

                if tier["id"] == "portrait-390x844-dpr2":
                    print(f"[MB110] half guard · {tier['id']}", flush=True)
                    hshot = str(shots_dir / f"{tier['id']}_half.png") if shots_dir else None
                    hrec = run_once(browser, tier, args.url, args.seed, pixel_fit="half",
                                    inject=args.inject, shot_path=hshot)
                    hchecks = check_half_guard(tier, rec, hrec)
                    half_guard.append({
                        "tier": tier["id"], "mode": "half", "checks": hchecks,
                        "ok": all(c["ok"] for c in hchecks), "injected": hrec["injected"],
                        "error": hrec["error"], "measure": hrec["measure"],
                    })
        finally:
            browser.close()

    default_ok = all(t["ok"] for t in tiers_out)
    variants_ok = all(v["ok"] for v in variants_out) and all(h["ok"] for h in half_guard)
    native_ok = (not args.inject) and bool(variants_out) and all(
        v["ok"] and v["native"] for v in variants_out) and all(
        h["ok"] and not h["injected"] for h in half_guard)
    injected_ok = bool(args.inject) and variants_ok and all(v["injected"] for v in variants_out)

    failures = []
    for t in tiers_out:
        for c in t["checks"]:
            if not c["ok"]:
                failures.append(f"default/{t['id']}/{c['id']}")
    for v in variants_out:
        for c in v["checks"]:
            if not c["ok"]:
                failures.append(f"integer/{v['tier']}/{c['id']}")
    for h in half_guard:
        for c in h["checks"]:
            if not c["ok"]:
                failures.append(f"half/{h['tier']}/{c['id']}")

    stale_hint = ""
    if args.inject:
        stale_hint = "旧 dist 预演：injectedOk 只证明 CSS+公式的几何效果；W0 重建后必须不带 --inject --require-native 复跑"
    elif not native_ok:
        stale_hint = ("原生未通过：若 preview 是旧构建，measure.pixelFitTier/label 为空是预期；"
                      "W0 重建 dist 后复跑 --require-native")

    payload = {
        "probe": "mb110-p1433",
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "url": args.url,
        "seed": args.seed,
        "elapsedSec": round(time.time() - started, 1),
        "disclaimer": "Playwright Chromium 模拟视口（is_mobile+has_touch，逐档 device_scale_factor），非真机；"
                      "inject=true 为旧构建只读预演，native=false 表示尚未验证原生实现",
        "inject": bool(args.inject),
        "tiers": tiers_out,
        "integerVariants": variants_out,
        "halfGuard": half_guard,
        "summary": {
            "defaultOk": default_ok,
            "variantsOk": variants_ok,
            "nativeOk": native_ok,
            "injectedOk": injected_ok,
            "staleBuildHint": stale_hint,
            "failures": failures,
            "tierCount": len(tiers_out),
            "integerVariantCount": len(variants_out),
            "halfGuardCount": len(half_guard),
            "deviceTiers": [v["tier"] for v in variants_out if v["expect"] == "device"],
            "fallbackTiers": [v["tier"] for v in variants_out if v["expect"] == "fallback"],
        },
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[MB110] summary " + json.dumps(payload["summary"], ensure_ascii=False), flush=True)
    print(f"[MB110] wrote {out_path}", flush=True)

    if not default_ok or not variants_ok:
        return 1
    if args.require_native and not native_ok:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
