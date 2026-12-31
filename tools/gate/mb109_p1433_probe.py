# -*- coding: utf-8 -*-
"""MB109′ 探针：竖屏像素适配（P1433）· Playwright Chromium 模拟视口（DPR2 / is_mobile / has_touch）。

六档：竖屏 360×740 / 390×844 / 412×915；横屏 844×390 / 667×375 / 740×360。
本探针**修正 MB107′ 的口径**：`#game canvas` 的 sx/sy（rect/attr）只是盒子口径，
竖屏 mobile.css 给了 `object-fit: cover`，内容实际按「等比放大 + 左右裁切」渲染；
这里同时记录盒子 sx/sy 与**内容有效缩放**（cover=max(sx,sy)、contain=min(sx,sy)、fill=不保真）。

默认模式判据（每档）：
  1. doc_no_h_overflow           documentElement 无横向溢出（scrollWidth − innerWidth ≤ 1）
  2. stage_in_viewport           #stage 屏幕盒在视口内（四边容差 1.5px）
  3. stage_logical_width         竖屏 --stage-w=576px / 横屏 1024px（本轮不改逻辑宽）
  4. game_canvas_present_4x3     #game canvas 位图属性 512×384（4:3）
  5. game_canvas_content_uniform 画布内容等比：cover/contain/scale-down 由 object-fit 保证；
                                 fill 时要求 |boxSx−boxSy|≤0.02（即没有非等比拉伸）
  6. backdrop_pixelated          背景 image-rendering 含 pixelated / crisp-edges
  7. backdrop_scale_honest       竖屏为 contain 且有效倍数=min(sx,sy)：360 恰 0.5× 半倍；
                                 390/412 为非整数（不写假整数）；横屏为 cover 且= max(sx,sy)
  8. no_pageerror                无 pageerror
  9. console_nonapi_error_0      无非 /laoyou-api/ 的 console error

开关验证（仅竖屏三档；`--no-switches` 可跳过；默认关闭，URL `?pixelFit=contain|half|integer` 触发）：
  · contain：属性已写、#game canvas object-fit=contain 且内容倍数=min(盒/位图)（整幅 4:3）、
             backdrop 不变；#stage/#game/#topbar/#cook/#right/#tray/#bottombar 盒子与默认一致（容差 0.05px）
  · half   ：属性已写、背景有效倍数 = 0.500（半倍）、屏幕宽 ≈360px、pixelated、盒子不变；
             390/412 相比默认确实缩小（右侧留 30/52px），360 与默认一致
  · integer：属性已写、背景与画布均与默认一致且系数 < 1（证明没有 ≥1× 档时不伪造 1×）
  · 所有开关档：doc 无横向溢出、页面 box 布局与默认一致

注意：preview 是旧构建时新 CSS/TS 不在包内，开关会 FAIL（data-pixel-fit 未写入、CSS 不生效），
这是预期；默认六档的测量可直接作为基线。加 `--inject-css` 可在旧构建上**只读模拟**开关：
由本探针注入 classic-v5.css 里的开关规则并手动写 html[data-pixel-fit]（不改仓库/构建），
用于预先验证 CSS 在真实布局里的几何效果；W0 重建后请不带 --inject-css 复跑。

用法：
    python -X utf8 tools/gate/mb109_p1433_probe.py --url http://localhost:4277/ --out runs/W0-mb109/p1433-before.json
    python -X utf8 tools/gate/mb109_p1433_probe.py --url http://localhost:4277/ --out runs/W0-mb109/p1433-after.json --require-switches --shots runs/W0-mb109/shots
    python -X utf8 tools/gate/mb109_p1433_probe.py --only portrait-390x844 --no-switches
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
    probe_watchdog.arm("mb109_p1433", 540)

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_URL = "http://localhost:4277/"
DEFAULT_OUT = ROOT / "runs" / "W0-mb109" / "p1433-probe.json"
CLASSIC_CSS = ROOT / "game" / "src" / "ui" / "classic-v5.css"

UA_ANDROID = (
    "Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36"
)

TIERS = [
    {"id": "portrait-360x740", "w": 360, "h": 740, "orientation": "portrait"},
    {"id": "portrait-390x844", "w": 390, "h": 844, "orientation": "portrait"},
    {"id": "portrait-412x915", "w": 412, "h": 915, "orientation": "portrait"},
    {"id": "landscape-844x390", "w": 844, "h": 390, "orientation": "landscape"},
    {"id": "landscape-667x375", "w": 667, "h": 375, "orientation": "landscape"},
    {"id": "landscape-740x360", "w": 740, "h": 360, "orientation": "landscape"},
]
SWITCH_MODES = ["contain", "half", "integer"]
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
    // fill 只有在 sx≈sy（盒子本来就和位图同比例）时才算等比；此时有效倍数取两者均值便于分类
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
  return {
    innerW: window.innerWidth, innerH: window.innerHeight, dpr: window.devicePixelRatio,
    docScrollW: de.scrollWidth, docScrollH: de.scrollHeight, docClientW: de.clientWidth,
    docOverflowX: Math.max(0, de.scrollWidth - window.innerWidth),
    bodyScrollW: document.body ? document.body.scrollWidth : null,
    stageKind: de.dataset.stage || null, viewportMode: de.dataset.viewport || null,
    pixelFit: de.dataset.pixelFit || null, classicSkin: de.dataset.classicSkin || null,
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
    backdrop: measure(bg, ".classic-v5-bg"),
    allCanvases: Array.from(document.querySelectorAll("canvas")).map(
      (e) => measure(e, (e.id || String(e.className || "canvas")))),
  };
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


def switch_css_from_source() -> str:
    """从 classic-v5.css 取本批追加的开关规则（与仓库源文件一字不差）。"""
    text = CLASSIC_CSS.read_text(encoding="utf-8")
    marker = 'html[data-classic-skin="v5"][data-stage="portrait"][data-pixel-fit="contain"]'
    at = text.find(marker)
    return "" if at < 0 else text[at:]


def run_once(browser, tier, base, seed, pixel_fit="", inject_css=False, shot_path=None):
    w, h = tier["w"], tier["h"]
    rec = {
        "tier": tier["id"], "viewport": {"w": w, "h": h}, "pixelFitParam": pixel_fit or None,
        "injected": False, "ok": False, "error": None,
        "pageErrors": [], "consoleErrors": [], "apiConsoleErrors": [], "measure": None,
    }
    ctx = None
    try:
        ctx = browser.new_context(
            viewport={"width": w, "height": h}, device_scale_factor=2,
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

        if pixel_fit and inject_css:
            css = switch_css_from_source()
            if css:
                pg.add_style_tag(content=css)
            pg.evaluate(
                "(m)=>{document.documentElement.dataset.pixelFit=m;}", pixel_fit)
            rec["injected"] = True
            pg.wait_for_timeout(350)
        elif inject_css:
            css = switch_css_from_source()
            if css:
                pg.add_style_tag(content=css)
                rec["injected"] = True
                pg.wait_for_timeout(250)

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


def check_default(tier, rec):
    checks = []

    def add(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})
        print(("  PASS " if ok else "  FAIL ") + cid + " · " +
              json.dumps(detail, ensure_ascii=False), flush=True)

    m = rec.get("measure")
    if not rec.get("ok") or not m:
        add("loaded", False, {"error": rec.get("error")})
        return checks
    portrait = tier["orientation"] == "portrait"
    vw, vh = m["innerW"], m["innerH"]

    add("doc_no_h_overflow", m["docOverflowX"] <= 1,
        {"docOverflowX": m["docOverflowX"], "docScrollW": m["docScrollW"], "innerW": vw})

    st = m["boxes"].get("#stage")
    in_view = bool(st) and st["x"] >= -1.5 and st["y"] >= -1.5 and st["r"] <= vw + 1.5 and st["b"] <= vh + 1.5
    add("stage_in_viewport", in_view, st)

    want_w = "576px" if portrait else "1024px"
    add("stage_logical_width", m.get("stageWVar") == want_w,
        {"stageWVar": m.get("stageWVar"), "want": want_w, "stageKind": m.get("stageKind")})

    gc = m.get("gameCanvas")
    add("game_canvas_present_4x3",
        bool(gc) and gc["attrW"] == 512 and gc["attrH"] == 384,
        {"attrW": gc and gc["attrW"], "attrH": gc and gc["attrH"], "attrRatio": gc and gc["attrRatio"]})
    if gc:
        uniform = gc["contentUniform"] and (gc["objectFit"] in ("cover", "contain", "scale-down")
                                            or abs(gc["boxDelta"]) <= 0.02)
        add("game_canvas_content_uniform", uniform and (gc["contentScale"] or 0) > 0,
            {"objectFit": gc["objectFit"], "objectPosition": gc["objectPosition"],
             "boxSx": gc["boxSx"], "boxSy": gc["boxSy"], "boxDelta": gc["boxDelta"],
             "rect": gc["rect"], "contentScale": gc["contentScale"],
             "contentScaleKind": gc["contentScaleKind"], "fullFrameVisible": gc["fullFrameVisible"],
             "note": "cover=位图等比放大后左右裁切，不是拉伸" if gc["objectFit"] == "cover"
                     else ("contain=整幅可见" if gc["objectFit"] == "contain" else "fill 需 sx≈sy")})
    else:
        add("game_canvas_content_uniform", False, {"error": "#game canvas 不存在"})

    bd = m.get("backdrop")
    if bd:
        ir = bd["imageRendering"] or ""
        add("backdrop_pixelated", ("pixelated" in ir or "crisp-edges" in ir),
            {"imageRendering": ir, "objectFit": bd["objectFit"], "objectPosition": bd["objectPosition"]})
        eff = bd["contentScale"] or 0
        kind = bd["contentScaleKind"]
        if portrait:
            fit = min(bd["boxSx"], bd["boxSy"])
            want_kind = "half" if tier["id"] == "portrait-360x740" else "fractional"
            ok = abs(eff - fit) <= 0.003 and kind == want_kind and bd["objectFit"] == "contain"
            add("backdrop_scale_honest", ok,
                {"effectiveScale": eff, "fitContain": round(fit, 4), "kind": kind, "wantKind": want_kind,
                 "objectFit": bd["objectFit"], "rectW": bd["rect"]["w"], "rectH": bd["rect"]["h"],
                 "label": "0.5× 精确半倍" if kind == "half" else
                          ("contain 非整数（没写假整数倍）" if kind == "fractional" else kind)})
        else:
            fit = max(bd["boxSx"], bd["boxSy"]) if bd["objectFit"] == "cover" else min(bd["boxSx"], bd["boxSy"])
            ok = abs(eff - fit) <= 0.003 and bd["contentUniform"]
            add("backdrop_scale_honest", ok,
                {"effectiveScale": eff, "fit": round(fit, 4), "kind": kind,
                 "objectFit": bd["objectFit"], "boxSx": bd["boxSx"], "boxSy": bd["boxSy"],
                 "rectW": bd["rect"]["w"], "rectH": bd["rect"]["h"]})
    else:
        add("backdrop_pixelated", False, {"error": "缺少 .classic-v5-bg"})
        add("backdrop_scale_honest", False, {"error": "缺少 .classic-v5-bg"})

    add("no_pageerror", len(rec["pageErrors"]) == 0, rec["pageErrors"])
    add("console_nonapi_error_0", len(rec["consoleErrors"]) == 0,
        {"consoleErrors": rec["consoleErrors"], "apiConsoleErrors": rec["apiConsoleErrors"]})
    return checks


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


def check_switch(tier, mode, base_rec, var_rec):
    checks = []

    def add(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})
        print(("    PASS " if ok else "    FAIL ") + f"{mode}." + cid + " · " +
              json.dumps(detail, ensure_ascii=False), flush=True)

    dm = base_rec.get("measure")
    m = var_rec.get("measure")
    if not var_rec.get("ok") or not m or not dm:
        add("loaded", False, {"error": var_rec.get("error")})
        return checks

    add("attr_set", m.get("pixelFit") == mode,
        {"data-pixel-fit": m.get("pixelFit"), "want": mode, "injected": var_rec.get("injected")})

    diffs = box_diffs(dm, m)
    add("stage_hud_boxes_unchanged", len(diffs) == 0,
        {"compared": BOX_SELECTORS, "tolerancePx": 0.05, "diffs": diffs[:8]})
    add("doc_no_h_overflow", m["docOverflowX"] <= 1,
        {"docOverflowX": m["docOverflowX"], "innerW": m["innerW"]})
    add("stage_logical_width_unchanged", m.get("stageWVar") == dm.get("stageWVar"),
        {"default": dm.get("stageWVar"), "variant": m.get("stageWVar")})

    gc, dgc = m.get("gameCanvas"), dm.get("gameCanvas")
    bd, dbd = m.get("backdrop"), dm.get("backdrop")

    if mode == "contain":
        if gc and dgc:
            exp = min(gc["rect"]["w"] / gc["attrW"], gc["rect"]["h"] / gc["attrH"])
            ok = (gc["objectFit"] == "contain" and gc["fullFrameVisible"] is True
                  and abs((gc["contentScale"] or 0) - exp) <= 0.003
                  and (gc["contentScale"] or 0) < (dgc["contentScale"] or 0) - 0.05)
            add("canvas_contain_full_frame_4x3", ok,
                {"objectFit": gc["objectFit"], "objectPosition": gc["objectPosition"],
                 "contentScale": gc["contentScale"], "expectedContain": round(exp, 4),
                 "defaultContentScale": dgc["contentScale"], "fullFrameVisible": gc["fullFrameVisible"],
                 "rect": gc["rect"], "boxSx": gc["boxSx"], "boxSy": gc["boxSy"],
                 "note": "整幅 512×384 可见；底部留白在 #game 盒内，#stage/HUD 不动"})
        else:
            add("canvas_contain_full_frame_4x3", False, {"error": "画布缺失"})
        add("backdrop_unchanged", bool(bd and dbd) and
            abs((bd["contentScale"] or 0) - (dbd["contentScale"] or 0)) <= 0.002,
            {"default": dbd and dbd["contentScale"], "variant": bd and bd["contentScale"]})
    elif mode == "half":
        if bd and dbd:
            ok = (abs((bd["contentScale"] or 0) - 0.5) <= 0.002 and bd["contentScaleKind"] == "half"
                  and abs(bd["rect"]["w"] - 360.0) <= 0.75)
            add("backdrop_half_exact_0_5x", ok,
                {"contentScale": bd["contentScale"], "kind": bd["contentScaleKind"],
                 "widthScreen": bd["rect"]["w"], "wantWidthScreen": 360.0,
                 "defaultScale": dbd["contentScale"], "objectFit": bd["objectFit"],
                 "imageRendering": bd["imageRendering"],
                 "gapRightScreen": round(tier["w"] - (bd["rect"]["x"] + bd["rect"]["w"]), 2)})
            add("backdrop_pixelated",
                any(k in (bd["imageRendering"] or "") for k in ("pixelated", "crisp-edges")),
                {"imageRendering": bd["imageRendering"]})
            if tier["id"] == "portrait-360x740":
                add("backdrop_matches_default_on_360",
                    abs((bd["contentScale"] or 0) - (dbd["contentScale"] or 0)) <= 0.002,
                    {"default": dbd["contentScale"], "variant": bd["contentScale"],
                     "note": "360 宽默认已是 0.5× 精确半倍"})
            else:
                add("backdrop_shrinks_vs_default",
                    (bd["contentScale"] or 0) < (dbd["contentScale"] or 0) - 0.02,
                    {"default": dbd["contentScale"], "variant": bd["contentScale"]})
        else:
            add("backdrop_half_exact_0_5x", False, {"error": "背景缺失"})
        add("canvas_unchanged", bool(gc and dgc) and gc["objectFit"] == dgc["objectFit"] and
            abs((gc["contentScale"] or 0) - (dgc["contentScale"] or 0)) <= 0.003,
            {"default": dgc and dgc["objectFit"], "variant": gc and gc["objectFit"],
             "defaultScale": dgc and dgc["contentScale"], "variantScale": gc and gc["contentScale"]})
    elif mode == "integer":
        if bd and dbd:
            # MB110′ P1433：integer 从「无整数档 → 原样回退」升级为「设备物理像素整数档」：
            # CSS 倍数 × DPR = 每个源像素占的物理像素数（≥1 的整数），竖屏整幅可见。
            # 旧契约（scale 与默认一致且 <1）仍然合法（横屏/无整数档时原样回退）；
            # 新契约只接受物理像素属实为整数、CSS 倍数不放大、contain 整幅可见的档，绝不接受 CSS 1× 假整数。
            dpr = m.get("dpr") or 1
            dev_scale = (bd["contentScale"] or 0) * dpr
            dev_round = round(dev_scale)
            device_integer = abs(dev_scale - dev_round) <= 0.002 and dev_round >= 1
            unchanged_fallback = abs((bd["contentScale"] or 0) - (dbd["contentScale"] or 0)) <= 0.002 and (bd["contentScale"] or 0) < 1 - 0.001
            device_tier = (device_integer and bd.get("objectFit") == "contain"
                           and (bd["contentScale"] or 0) <= (dbd["contentScale"] or 0) + 0.002
                           and (bd["contentScale"] or 0) < 1 - 0.001
                           and bd.get("contentUniform") is True)
            add("integer_not_faked",
                unchanged_fallback or device_tier,
                {"defaultScale": dbd["contentScale"], "variantScale": bd["contentScale"],
                 "variantKind": bd["contentScaleKind"],
                 "dpr": dpr, "deviceScale": round(dev_scale, 4),
                 "deviceInteger": device_integer, "objectFit": bd.get("objectFit"),
                 "rule": "MB110：竖屏可设设备物理像素整数档（CSS×DPR=整数≥1、contain 整幅、不放大）；无整数档或横屏则原样回退；绝不设 CSS 1× 假整数"})
        else:
            add("integer_not_faked", False, {"error": "背景缺失"})
        add("canvas_unchanged", bool(gc and dgc) and gc["objectFit"] == dgc["objectFit"] and
            abs((gc["contentScale"] or 0) - (dgc["contentScale"] or 0)) <= 0.003,
            {"default": dgc and dgc["objectFit"], "variant": gc and gc["objectFit"],
             "defaultScale": dgc and dgc["contentScale"], "variantScale": gc and gc["contentScale"],
             "note": "integer 只登记属性；画布不含整数档，保持默认 cover"})
    return checks


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--shots", default="", help="可选：截图目录（默认不截）")
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--only", default="", help="只跑名称含该子串的档，排障用")
    ap.add_argument("--no-switches", action="store_true", help="跳过开关验证（只测默认六档）")
    ap.add_argument("--require-switches", action="store_true",
                    help="要求开关也全部通过（W0 重建后复跑用；旧构建基线不加）")
    ap.add_argument("--inject-css", action="store_true",
                    help="仅旧构建预演：探针只读注入 classic-v5.css 的开关规则并手写 data-pixel-fit（不改仓库）")
    args = ap.parse_args()

    tiers = [t for t in TIERS if not args.only or args.only in t["id"]]
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    shots_dir = Path(args.shots) if args.shots else None
    if shots_dir:
        shots_dir.mkdir(parents=True, exist_ok=True)

    started = time.time()
    tiers_out = []
    switches_out = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            for tier in tiers:
                print(f"[MB109] default · {tier['id']}", flush=True)
                shot = str(shots_dir / f"{tier['id']}_default.png") if shots_dir else None
                rec = run_once(browser, tier, args.url, args.seed, pixel_fit="",
                               inject_css=args.inject_css, shot_path=shot)
                checks = check_default(tier, rec)
                tiers_out.append({"id": tier["id"], "w": tier["w"], "h": tier["h"],
                                  "orientation": tier["orientation"], "checks": checks,
                                  "ok": all(c["ok"] for c in checks),
                                  "pageErrors": rec["pageErrors"],
                                  "consoleErrors": rec["consoleErrors"],
                                  "apiConsoleErrors": rec["apiConsoleErrors"],
                                  "error": rec["error"], "measure": rec["measure"]})
                if not args.no_switches and tier["orientation"] == "portrait":
                    for mode in SWITCH_MODES:
                        print(f"[MB109] switch {mode} · {tier['id']}", flush=True)
                        sshot = str(shots_dir / f"{tier['id']}_{mode}.png") if shots_dir else None
                        vrec = run_once(browser, tier, args.url, args.seed, pixel_fit=mode,
                                        inject_css=args.inject_css, shot_path=sshot)
                        schecks = check_switch(tier, mode, rec, vrec)
                        switches_out.append({
                            "tier": tier["id"], "mode": mode, "checks": schecks,
                            "ok": all(c["ok"] for c in schecks),
                            "injected": vrec["injected"],
                            "nativeAttr": bool(vrec.get("measure") and
                                               vrec["measure"].get("pixelFit") == mode and
                                               not vrec["injected"]),
                            "error": vrec["error"], "measure": vrec["measure"]})
        finally:
            browser.close()

    default_ok = all(t["ok"] for t in tiers_out)
    switch_ok = (all(s["ok"] for s in switches_out) if switches_out else None)
    native_attr = (bool(switches_out) and all(s["nativeAttr"] for s in switches_out))
    failures = []
    for t in tiers_out:
        for c in t["checks"]:
            if not c["ok"]:
                failures.append(f"default/{t['id']}/{c['id']}")
    for s in switches_out:
        for c in s["checks"]:
            if not c["ok"]:
                failures.append(f"{s['mode']}/{s['tier']}/{c['id']}")

    payload = {
        "probe": "mb109-p1433",
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "url": args.url,
        "seed": args.seed,
        "elapsedSec": round(time.time() - started, 1),
        "disclaimer": "Playwright Chromium 模拟视口（is_mobile+has_touch, DPR2），非真机；"
                      "preview 是只读构建，新 CSS/TS 需 W0 重建后生效",
        "injectCss": bool(args.inject_css),
        "tiers": tiers_out,
        "switches": switches_out,
        "summary": {
            "defaultOk": default_ok,
            "switchOk": switch_ok,
            "switchNativeAttr": native_attr,
            "switchInjected": bool(args.inject_css and switches_out),
            "failures": failures,
            "tierCount": len(tiers_out),
            "switchCount": len(switches_out),
        },
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[MB109] summary " + json.dumps(payload["summary"], ensure_ascii=False), flush=True)
    print(f"[MB109] wrote {out_path}", flush=True)

    if not default_ok:
        return 1
    if args.require_switches and not switch_ok:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
