# -*- coding: utf-8 -*-
"""批 MB66′（副窗2 · fork52）· 手机探针三把尺：可见重叠 / 命中不被遮 / 触摸拖动。

背景（老板 12-18 真机反馈「面板挤成一团、点不动、拖不动」）：
  main 390 宽下 `.modalhd` 的 `.mtitle` 被压成 15px 宽竖排、压住「店铺」页签；
  页签条把前两枚（含活动页签「配方」）顶出屏外。旧 mobile_probe.py 47/47 全绿，
  因为它没开过配方/员工页签、没有重叠/命中判据、也没做触摸拖动。

本文件是三把尺的唯一实现处（被 tools/gate/mobile_probe.py 每档设备调用，也可独立 CLI）：
  1. 重叠检测   RULERS_JS 的 overlaps：可见元素盒两两求交（祖先/后代不算），
                交叠 > OVERLAP_MIN_PX × OVERLAP_MIN_PX 屏 px 才报；
                可见性过滤：display / visibility / opacity、[hidden] 祖先、closed <details>、
                getClientRects().length、overflow 裁剪（完全被裁掉/屏外即不可见）。
                白名单 OVERLAP_ALLOW 默认空表，每条 {"a","b","why"} 理由必填。
  2. 命中检测   hit：每个可见可点控件「可见区域中心」的 elementFromPoint 必须是自身或子节点
                （或同一 <label> 包装体内的控件）；disabled / 屏外 / 被裁剪的跳过并计数。
  3. 触摸拖动   touch_drag：CDP Input.dispatchTouchEvent touchStart → touchMove → touchEnd
                拖真滑杆：soup:0（40→~90）；beat 先点 [data-beat-open] 展开，再拖
                [data-beat-input="blanch"]（75→~87）。

消融红样（运行时注入，不改源码文件；--mutate overlap|hide）：
  overlap  给 .mtitle 注入窄竖排压页签 CSS        ⇒ m66_overlap 必红
  hide     往页签条上盖一层 div#mb66-mut-hide      ⇒ m66_hit / m66_tab 必红
  红样写 game/data/evidence/mb66-2026-12-18/mutate-red-overlap.txt / mutate-red-hide.txt
  （含红行 + 移除注入后复跑绿行）。--mutate font 仍由 mobile_probe.py 自己管，语义不变。
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
EVID = GAME / "data" / "evidence" / "mb66-2026-12-18"

# ── 尺子 1：重叠检测 ─────────────────────────────────────────────────
OVERLAP_MIN_PX = 2.0
# 允许的重叠对（默认空表）：每条 {"a": 选择器/类名子串, "b": ..., "why": "理由"}；理由为空即忽略
OVERLAP_ALLOW = []
OVERLAP_SEL = (
    "button, input:not([type=hidden]), select, textarea, [data-act], [data-tab2], [data-tab], "
    "[data-mtitle], .mtitle, .pane h1, .pane h2, .pane h3, .pane h4, .pane .sechd, .pane .rcol, .pane .sl"
)
# ── 尺子 2：命中检测 ─────────────────────────────────────────────────
HIT_SEL = (
    "button, input:not([type=hidden]), select, textarea, a[href], [data-act], [data-tab2], [data-tab], "
    "[data-regs-jump], [data-openpill]"
)

RULERS_JS = r"""
(opts) => {
  const V = (n) => Math.round(n * 10) / 10;
  const vw = innerWidth, vh = innerHeight;
  const R = (el) => { const b = el.getBoundingClientRect(); return {x: V(b.left), y: V(b.top), w: V(b.width), h: V(b.height), r: V(b.right), b: V(b.bottom)}; };
  const keyOf = (el) => {
    const cls = (el.className || '').toString().trim().split(/\s+/).filter(Boolean).slice(0, 2).join('.');
    const txt = (el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 12);
    return el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (cls ? '.' + cls : '') + (txt ? '\u00ab' + txt + '\u00bb' : '');
  };
  // 可见性过滤：display/visibility/opacity · [hidden] 祖先 · closed <details> · getClientRects
  const visible = (el) => {
    if (!el || !el.isConnected) return false;
    if (typeof el.getClientRects !== 'function' || el.getClientRects().length === 0) return false;
    for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
      if (n.hasAttribute && n.hasAttribute('hidden')) return false;
      const cs = getComputedStyle(n);
      if (cs.display === 'none' || cs.visibility === 'hidden' || cs.visibility === 'collapse') return false;
      if (parseFloat(cs.opacity) === 0) return false;
    }
    const d = el.closest('details:not([open])');
    if (d) { const s = el.closest('summary'); return !!s && s.parentElement === d; }
    return true;
  };
  // overflow 裁剪：元素「看得见的区域」= 自身 rect ∩ 视口 ∩ 各 overflow 祖先 rect
  const clipRect = (el) => {
    const r = el.getBoundingClientRect();
    let L = Math.max(r.left, 0), T = Math.max(r.top, 0), Rt = Math.min(r.right, vw), B = Math.min(r.bottom, vh);
    for (let n = el.parentElement; n && n !== document.documentElement; n = n.parentElement) {
      const cs = getComputedStyle(n);
      const ox = cs.overflowX, oy = cs.overflowY;
      if (ox !== 'visible' || oy !== 'visible') {
        const nr = n.getBoundingClientRect();
        if (ox !== 'visible') { L = Math.max(L, nr.left); Rt = Math.min(Rt, nr.right); }
        if (oy !== 'visible') { T = Math.max(T, nr.top); B = Math.min(B, nr.bottom); }
      }
    }
    const w = Math.max(0, Rt - L), h = Math.max(0, B - T);
    return {x: V(L), y: V(T), w: V(w), h: V(h), cx: V(L + w / 2), cy: V(T + h / 2)};
  };
  // 有打开的弹窗就只看最上层那张（底下的 HUD 被盖着，不算「可见可点」）
  const overlays = [...document.querySelectorAll('.modal:not([hidden])')];
  const overlay = overlays.length ? overlays[overlays.length - 1] : null;
  const root = overlay || document;
  const scope = overlay ? 'modal' : 'hud';

  // ── 1) 重叠：原始 rect（不用裁剪后）求交，这样才抓得到「mtitle 压页签」──
  const boxes = [];
  for (const el of root.querySelectorAll(opts.overlapSel)) {
    if (!visible(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 0.5 || r.height < 0.5) continue;
    const c = clipRect(el);
    if (c.w < 0.5 || c.h < 0.5) continue;
    boxes.push({el, k: keyOf(el), l: r.left, t: r.top, rt: r.right, bt: r.bottom});
  }
  const overlaps = [];
  for (let i = 0; i < boxes.length; i++) {
    for (let j = i + 1; j < boxes.length; j++) {
      const A = boxes[i], B = boxes[j];
      if (A.el.contains(B.el) || B.el.contains(A.el)) continue;   // 祖先/后代是包含不是重叠
      const ix = Math.min(A.rt, B.rt) - Math.max(A.l, B.l);
      const iy = Math.min(A.bt, B.bt) - Math.max(A.t, B.t);
      if (ix > opts.minPx && iy > opts.minPx) overlaps.push({a: A.k, b: B.k, w: V(ix), h: V(iy)});
    }
  }

  // ── 2) 命中：中心 + 四角 elementFromPoint 必须是自身/子节点/同一 label ──
  // P1279：命中检测 = 中心 + 四角（内缩 15%）都点到自身/子节点/同一 label
  const hit = {checked: 0, bad: [], skipped: 0, clipped: 0, disabled: 0};
  const hitPts = [[0.5, 0.5, 'center'], [0.15, 0.15, 'tl'], [0.85, 0.15, 'tr'], [0.15, 0.85, 'bl'], [0.85, 0.85, 'br']];
  for (const el of root.querySelectorAll(opts.hitSel)) {
    if (!visible(el)) continue;
    const c = clipRect(el);
    if (c.w < 2 || c.h < 2) { hit.skipped++; hit.clipped++; continue; }
    if (el.disabled || el.getAttribute('aria-disabled') === 'true') { hit.skipped++; hit.disabled++; continue; }
    hit.checked++;
    const lab = el.closest('label');
    for (const [fx, fy, pname] of hitPts) {
      const px = c.x + c.w * fx, py = c.y + c.h * fy;
      const e = pname === 'center' ? document.elementFromPoint(c.cx, c.cy) : document.elementFromPoint(px, py);
      const ok = !!e && (e === el || el.contains(e) || (!!lab && e.closest('label') === lab));
      if (!ok) hit.bad.push({k: keyOf(el), at: [V(px), V(py)], got: e ? keyOf(e) : 'null', pt: pname});
    }
  }

  let head = null;
  if (overlay) {
    const box = overlay.querySelector('.modalbox') || overlay;
    const mt = box.querySelector('[data-mtitle], .mtitle');
    const strip = box.querySelector('.mtabs');
    const tabs = [...box.querySelectorAll('.mtabs button')].map((b) => {
      const r = R(b), c = clipRect(b);
      return {k: keyOf(b), on: b.classList.contains('on'), r, w: c.w, h: c.h};
    });
    const actEl = box.querySelector('.mtabs button.on');
    let active = null;
    if (actEl) {
      const r = R(actEl), c = clipRect(actEl);
      const e = (c.w > 0 && c.h > 0) ? document.elementFromPoint(c.cx, c.cy) : null;
      active = {k: keyOf(actEl), r, vis: {x: c.x, y: c.y, w: c.w, h: c.h},
        inView: r.x >= -0.5 && r.y >= -0.5 && r.r <= vw + 0.5 && r.b <= vh + 0.5,
        full: c.w >= r.w - 1 && c.h >= r.h - 1,
        hitSelf: !!e && (e === actEl || actEl.contains(e)),
        got: e ? keyOf(e) : 'null'};
    }
    head = {mtitle: mt ? Object.assign(R(mt), {fs: getComputedStyle(mt).fontSize}) : null,
            strip: strip ? Object.assign(R(strip), {sw: strip.scrollWidth, cw: strip.clientWidth, sl: strip.scrollLeft}) : null,
            active, tabs};
  }
  return {scope, vw, vh, boxes: boxes.length, overlaps, hit, head};
}
"""


def overlap_allowed(a, b, allow=None):
    """白名单匹配：默认 OVERLAP_ALLOW（空表）；每条理由 why 必填，空理由忽略。"""
    allow = OVERLAP_ALLOW if allow is None else allow
    for it in allow or []:
        ka, kb = str(it.get("a", "")), str(it.get("b", ""))
        if not ka or not kb or not str(it.get("why", "")).strip():
            continue
        if (ka in a and kb in b) or (ka in b and kb in a):
            return True
    return False


def _fmt_overlap(o):
    return "%s \u00d7 %s %.1f\u00d7%.1f" % (o["a"], o["b"], o["w"], o["h"])


def _fmt_bad(b):
    pt = ("[%s]" % b["pt"]) if b.get("pt") else ""
    return "%s@(%s,%s)%s\u2192%s" % (b["k"], b["at"][0], b["at"][1], pt, b["got"])


def run_rulers(pg, ctx, key, pane, check, allow=None, tag="m66"):
    """在已打开的面板上跑尺子 1 与尺子 2 + 活动页签可见检查；每项一条 check（m66_ 前缀）。"""
    data = pg.evaluate(RULERS_JS, {"overlapSel": OVERLAP_SEL, "hitSel": HIT_SEL, "minPx": OVERLAP_MIN_PX})
    ov_raw = data["overlaps"]
    ov = [o for o in ov_raw if not overlap_allowed(o["a"], o["b"], allow)]
    n_allowed = len(ov_raw) - len(ov)
    ov_detail = "\u53ef\u89c1\u76d2 %d \u679a \u00b7 \u91cd\u53e0 %d \u6761%s%s" % (
        data["boxes"], len(ov), ("\uff08\u767d\u540d\u5355\u653e\u884c %d\uff09" % n_allowed) if n_allowed else "",
        ("\uff1a" + " \u00b7 ".join(_fmt_overlap(o) for o in ov[:6]) + (" \u2026" if len(ov) > 6 else "")) if ov else "")
    check("%s_overlap:%s:%s" % (tag, key, pane), not ov and data["boxes"] > 0, ov_detail)

    hit = data["hit"]
    h_detail = "\u63a7\u4ef6 %d \u679a \u00b7 \u4e0d\u8fbe\u6807 %d \u00b7 \u8df3\u8fc7 %d\uff08\u5c4f\u5916/\u88c1\u526a %d \u00b7 \u7981\u7528 %d\uff09%s" % (
        hit["checked"], len(hit["bad"]), hit["skipped"], hit["clipped"], hit["disabled"],
        ("\uff1a" + " \u00b7 ".join(_fmt_bad(b) for b in hit["bad"][:6]) + (" \u2026" if len(hit["bad"]) > 6 else "")) if hit["bad"] else "")
    check("%s_hit:%s:%s" % (tag, key, pane), hit["checked"] > 0 and not hit["bad"], h_detail)

    head = data.get("head") or {}
    act = head.get("active")
    strip = head.get("strip")
    if act and strip:
        tab_ok = act["inView"] and act["full"] and act["hitSelf"]
        mt = head.get("mtitle")
        t_detail = ("\u6d3b\u52a8\u9875\u7b7e %s rect \u00d7%s\u00d7%s @(%s,%s) \u00b7 \u89c6\u53e3\u5185=%s \u00b7 \u88c1\u526a\u540e %s\u00d7%s \u00b7 \u547d\u4e2d=%s%s \u00b7 \u6807\u9898 %s\u00d7%s fs %s \u00b7 \u6761 sl=%s sw=%s cw=%s" % (
            act["k"], act["r"]["w"], act["r"]["h"], act["r"]["x"], act["r"]["y"], act["inView"],
            act["vis"]["w"], act["vis"]["h"], act["got"] if not act["hitSelf"] else "self",
            "" if act["hitSelf"] else " (\u672a\u547d\u4e2d\u81ea\u8eab)",
            mt["w"] if mt else "?", mt["h"] if mt else "?", mt["fs"] if mt else "?",
            strip["sl"], strip["sw"], strip["cw"]))
    else:
        tab_ok = False
        t_detail = "\u65e0\u6d3b\u52a8\u9875\u7b7e\u6216\u65e0 .mtabs\uff08scope=%s\uff09" % data.get("scope")
    check("%s_tab:%s:%s" % (tag, key, pane), tab_ok, t_detail)
    return {"overlaps": ov, "overlaps_raw": ov_raw, "hit": hit, "head": head, "boxes": data["boxes"]}


def touch_drag(pg, ctx, sel, target_frac, steps=10):
    """CDP 真触摸拖滑杆（touchStart→touchMove×N→touchEnd）；返回 {ok,before,after,...}。"""
    found = pg.evaluate(
        "(s) => { const el = document.querySelector(s); if (!el) return false;"
        " const box = el.closest('.modalbody') || el.closest('.modalbox');"
        " if (box) { const br = box.getBoundingClientRect(), er = el.getBoundingClientRect();"
        "   const sc = (br.height / (box.clientHeight || br.height)) || 1;"
        "   box.scrollTop += ((er.top + er.height / 2) - (br.top + br.height / 2)) / sc; }"
        " window.scrollTo(0, 0); document.documentElement.scrollTop = 0; document.body.scrollTop = 0;"
        " return true; }", sel)
    if not found:
        return {"ok": False, "why": "\u627e\u4e0d\u5230\u5143\u7d20 " + sel, "sel": sel,
                "before": None, "after": None}
    pg.wait_for_timeout(350)
    info = pg.evaluate(
        "(s) => { const el = document.querySelector(s); if (!el) return null;"
        " const r = el.getBoundingClientRect();"
        " return {x: r.left, y: r.top, w: r.width, h: r.height, vw: innerWidth, vh: innerHeight,"
        " min: Number(el.min), max: Number(el.max), step: Number(el.step), val: Number(el.value)}; }", sel)
    if not info or info["w"] < 8 or info["h"] < 4:
        return {"ok": False, "why": "range \u76d2\u592a\u5c0f/\u4e0d\u53ef\u89c1: %s" % (info,), "sel": sel,
                "before": None, "after": None}
    cy = info["y"] + info["h"] / 2
    cy = max(4.0, min(info["vh"] - 4.0, cy))
    span = (info["max"] - info["min"]) or 1.0
    cur = (info["val"] - info["min"]) / span
    x0, w = info["x"], info["w"]
    if w < 40:
        return {"ok": False, "why": "range \u53ef\u89c1\u5bbd %s < 40\uff0c\u62d6\u4e0d\u52a8" % round(w, 1),
                "sel": sel, "before": info["val"], "after": None}
    sx = x0 + 6 + (w - 12) * max(0.0, min(1.0, cur))
    tx = x0 + 6 + (w - 12) * max(0.0, min(1.0, target_frac))
    before = info["val"]
    cdp = ctx.new_cdp_session(pg)
    try:
        cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": sx, "y": cy, "id": 1}]})
        for i in range(1, steps + 1):
            pg.wait_for_timeout(20)
            cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
                {"x": sx + (tx - sx) * i / steps, "y": cy, "id": 1}]})
        pg.wait_for_timeout(30)
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    except Exception as e:  # pragma: no cover - 环境问题要能看到原因
        return {"ok": False, "why": "CDP \u62d6\u62d6\u5931\u8d25: %s" % e, "sel": sel,
                "before": before, "after": None}
    finally:
        try:
            cdp.detach()
        except Exception:
            pass
    pg.wait_for_timeout(200)
    after = pg.evaluate("(s) => { const el = document.querySelector(s); return el ? Number(el.value) : null; }", sel)
    ok = after is not None and abs(after - before) >= 0.5
    return {"ok": bool(ok), "sel": sel, "before": before, "after": after, "from": round(sx, 1), "to": round(tx, 1),
            "y": round(cy, 1), "why": "" if ok else "\u503c\u672a\u53d8"}


def run_panel_checks(pg, ctx, key, check):
    """配方面板（三把尺）+ beat 展开拖 + 员工页签（三把尺）；调用方负责此前已打开面板。"""
    EVID.mkdir(parents=True, exist_ok=True)
    out = {}
    js_click = lambda sel: pg.evaluate(
        "(s) => { const el = document.querySelector(s); if (!el) return false; el.click(); return true; }", sel)
    js_click('[data-tab="recipe"]')
    pg.wait_for_timeout(700)
    pg.screenshot(path=str(EVID / ("recipe-%s.png" % key)))
    out["recipe"] = run_rulers(pg, ctx, key, "recipe", check)

    drag = touch_drag(pg, ctx, '[data-param="soup:0"]', 0.90)
    check("m66_drag_soup:%s" % key, bool(drag.get("ok")),
          "soup:0 %s \u2192 %s\uff08\u987b\u53d8\uff09 %s" % (drag.get("before"), drag.get("after"), drag.get("why", "")))
    out["drag_soup"] = drag

    # 批 MB79′：手机版配方改成四子页签后，三拍在「火候」子页里且默认展开（手机切页后不需要再点 [data-beat-open]；
    # 桌面版没有 [data-recipe-sub]，切页 no-op → 才走原来「点 [data-beat-open] 展开」那一步）
    heat = js_click('[data-recipe-sub="heat"]')
    pg.wait_for_timeout(300)
    if not heat:
        js_click("[data-beat-open]")
    pg.wait_for_timeout(500)
    drag_b = touch_drag(pg, ctx, '[data-beat-input="blanch"]', 0.86)
    check("m66_drag_beat:%s" % key, bool(drag_b.get("ok")),
          "beat blanch %s \u2192 %s\uff08\u987b\u53d8\uff09 %s" % (drag_b.get("before"), drag_b.get("after"), drag_b.get("why", "")))
    out["drag_beat"] = drag_b

    js_click('[data-tab2="staff"]')
    pg.wait_for_timeout(600)
    pg.screenshot(path=str(EVID / ("staff-%s.png" % key)))
    out["staff"] = run_rulers(pg, ctx, key, "staff", check)
    pg.evaluate("() => { const b = document.querySelector('.modal:not([hidden]) [data-mclose]'); if (b) b.click(); }")
    pg.wait_for_timeout(250)
    return out


# ── 消融注入（运行时，不改源码文件）────────────────────────────────
MUTATE_OVERLAP_CSS = (
    ".modalhd{position:relative !important}"
    ".modal:not([hidden]) .mtitle{position:absolute !important;left:8px !important;top:6px !important;"
    "width:15px !important;min-width:15px !important;max-width:15px !important;height:180px !important;"
    "overflow:hidden !important;z-index:9 !important;background:#333 !important;}"
)


def _inj_overlap(pg):
    pg.evaluate(
        "(css) => { let s = document.getElementById('mb66-mut-overlap'); if (!s) { s = document.createElement('style');"
        " s.id = 'mb66-mut-overlap'; document.head.appendChild(s); } s.textContent = css; }", MUTATE_OVERLAP_CSS)


def _clear_overlap(pg):
    pg.evaluate("() => { const s = document.getElementById('mb66-mut-overlap'); if (s) s.remove(); }")


def _inj_hide(pg):
    return pg.evaluate(
        "() => { const m = document.querySelector('.modal:not([hidden])'); if (!m) return null;"
        " const strip = m.querySelector('.mtabs'); if (!strip) return null;"
        " const mr = m.getBoundingClientRect(), r = strip.getBoundingClientRect();"
        " const sc = (mr.width / (m.offsetWidth || mr.width)) || 1;"
        " const x = (r.left - mr.left) / sc, y = (r.top - mr.top) / sc, w = r.width / sc, h = r.height / sc;"
        " let d = document.getElementById('mb66-mut-hide'); if (!d) { d = document.createElement('div');"
        " d.id = 'mb66-mut-hide'; m.appendChild(d); }"
        " d.style.cssText = 'position:absolute;left:' + x + 'px;top:' + y + 'px;"
        "width:' + w + 'px;height:' + h + 'px;background:rgba(255,0,0,.35);z-index:9999;pointer-events:auto;';"
        " d.textContent = ''; return {x: x, y: y, w: w, h: h, sc: sc}; }")


def _clear_hide(pg):
    pg.evaluate("() => { const d = document.getElementById('mb66-mut-hide'); if (d) d.remove(); }")


def _inj_hit(pg):
    """P1279 消融：盖住活动页签的左上 25%，中心仍能命中。"""
    return pg.evaluate(
        "() => {"
        " const m = document.querySelector('.modal:not([hidden])'); if (!m) return null;"
        " const tabs = [...m.querySelectorAll('.mtabs button')];"
        " const el = tabs.find((b) => b.classList.contains('on')) || tabs.find((b) => {"
        " const r = b.getBoundingClientRect(); return r.width > 20 && r.height > 12; });"
        " if (!el) return null;"
        " const mr = m.getBoundingClientRect(), r = el.getBoundingClientRect();"
        " const sc = (mr.width / (m.offsetWidth || mr.width)) || 1;"
        " const x = (r.left - mr.left) / sc, y = (r.top - mr.top) / sc, w = r.width / sc, h = r.height / sc;"
        " let d = document.getElementById('mb66-mut-hit');"
        " if (!d) { d = document.createElement('div'); d.id = 'mb66-mut-hit'; m.appendChild(d); }"
        " d.style.cssText = 'position:absolute;left:' + x + 'px;top:' + y + 'px;width:' + (w * 0.25) + 'px;height:' + (h * 0.25) + 'px;background:rgba(255,0,0,.35);z-index:9999;pointer-events:auto;';"
        " d.textContent = '';"
        " return {x:x, y:y, w:w, h:h, sc:sc, tab: (el.textContent || '').trim()};"
        "}")


def _clear_hit(pg):
    pg.evaluate("() => { const d = document.getElementById('mb66-mut-hit'); if (d) d.remove(); }")


def run_mutate(b, devices, dev_name, w, h, which, key="iphone-13-mut", url=None):
    """消融：注入 → 跑尺子（必红）→ 移除 → 复跑（必绿）→ 落红样文本。返回 (rows, red_ok)。"""
    out_rows = []

    def rec(name, ok, detail=""):
        out_rows.append({"name": name, "ok": bool(ok), "detail": detail})
        return bool(ok)

    ctx = _ctx_for(b, devices, dev_name, w, h)
    try:
        import mobile_probe as M
        pg = ctx.new_page()
        M.boot(pg)
        M.enter_game(pg)
        M.js_click(pg, '[data-tab="recipe"]')
        pg.wait_for_timeout(700)
        lines = []
        what = {
            "overlap": MUTATE_OVERLAP_CSS,
            "hide": "div#mb66-mut-hide 盖住 .mtabs",
            "hit": "div#mb66-mut-hit 盖住活动页签左上角（中心不动）",
        }.get(which, which)
        title = ("MB66\u2032 \u6d88\u878d\u7ea2\u6837 \u00b7 %s\uff08dev \u6ce8\u5165\uff1a%s\uff09\n"
                 "\u8bbe\u5907 %s %s\u00d7%s \u00b7 PW_URL=%s\n") % (which, what, dev_name, w, h, url or M.URL)
        lines.append(title)
        if which == "overlap":
            data_on = pg.evaluate(RULERS_JS, {"overlapSel": OVERLAP_SEL, "hitSel": HIT_SEL, "minPx": OVERLAP_MIN_PX})
            _inj_overlap(pg)
            pg.wait_for_timeout(200)
            pg.screenshot(path=str(EVID / "mutate-overlap-on.png"))
            data_red = pg.evaluate(RULERS_JS, {"overlapSel": OVERLAP_SEL, "hitSel": HIT_SEL, "minPx": OVERLAP_MIN_PX})
            ov_red = [o for o in data_red["overlaps"] if not overlap_allowed(o["a"], o["b"])]
            lines.append("[注入前] m66_overlap:%s:recipe boxes=%d overlaps=%d\n" % (key, data_on["boxes"], len(data_on["overlaps"])))
            lines.append("[%s] m66_overlap:%s:recipe boxes=%d overlaps=%d：%s\n" % (
                "FAIL" if ov_red else "PASS", key, data_red["boxes"], len(ov_red),
                " · ".join(_fmt_overlap(o) for o in ov_red[:8])))
            out_rows.append({"name": "mutate_overlap_red:%s" % key, "ok": len(ov_red) > 0,
                             "detail": "注入后重叠 %d 条：%s" % (len(ov_red), " · ".join(_fmt_overlap(o) for o in ov_red[:4]))})
            _clear_overlap(pg)
            pg.wait_for_timeout(200)
            data_ok = pg.evaluate(RULERS_JS, {"overlapSel": OVERLAP_SEL, "hitSel": HIT_SEL, "minPx": OVERLAP_MIN_PX})
            ov_ok = [o for o in data_ok["overlaps"] if not overlap_allowed(o["a"], o["b"])]
            lines.append("[移除后] %s m66_overlap:%s:recipe boxes=%d overlaps=%d\n" % (
                "PASS" if not ov_ok else "FAIL", key, data_ok["boxes"], len(ov_ok)))
            out_rows.append({"name": "mutate_overlap_restored:%s" % key, "ok": not ov_ok,
                             "detail": "移除后重叠 %d 条" % len(ov_ok)})
            red_ok = len(ov_red) > 0 and not ov_ok
            fname = "mutate-red-overlap.txt"
        elif which == "hide":
            data_on = pg.evaluate(RULERS_JS, {"overlapSel": OVERLAP_SEL, "hitSel": HIT_SEL, "minPx": OVERLAP_MIN_PX})
            info = _inj_hide(pg)
            pg.wait_for_timeout(200)
            pg.screenshot(path=str(EVID / "mutate-hide-on.png"))
            data_red = pg.evaluate(RULERS_JS, {"overlapSel": OVERLAP_SEL, "hitSel": HIT_SEL, "minPx": OVERLAP_MIN_PX})
            act = (data_red.get("head") or {}).get("active") or {}
            bad_red = data_red["hit"]["bad"]
            lines.append("[注入前] m66_hit:%s:recipe bad=%d · tab hitSelf=%s\n" % (
                key, len(data_on["hit"]["bad"]), ((data_on.get("head") or {}).get("active") or {}).get("hitSelf")))
            lines.append("[注入后 %s] m66_hit:%s:recipe checked=%d bad=%d：%s\n" % (
                info, key, data_red["hit"]["checked"], len(bad_red),
                " · ".join(_fmt_bad(b) for b in bad_red[:8])))
            lines.append("[注入后] m66_tab:%s:recipe active=%s hitSelf=%s got=%s\n" % (
                key, act.get("k"), act.get("hitSelf"), act.get("got")))
            red_ok_hit = len(bad_red) > 0
            red_ok_tab = act.get("hitSelf") is False
            out_rows.append({"name": "mutate_hide_red:%s" % key, "ok": red_ok_hit,
                             "detail": "盖住后命中不达标 %d 枚：%s" % (len(bad_red), " · ".join(_fmt_bad(b) for b in bad_red[:4]))})
            out_rows.append({"name": "mutate_hide_tab_red:%s" % key, "ok": red_ok_tab,
                             "detail": "盖住后活动页签 hitSelf=%s got=%s" % (act.get("hitSelf"), act.get("got"))})
            _clear_hide(pg)
            pg.wait_for_timeout(200)
            data_ok = pg.evaluate(RULERS_JS, {"overlapSel": OVERLAP_SEL, "hitSel": HIT_SEL, "minPx": OVERLAP_MIN_PX})
            act_ok = (data_ok.get("head") or {}).get("active") or {}
            lines.append("[移除后] %s m66_hit:%s:recipe bad=%d · tab hitSelf=%s\n" % (
                "PASS" if not data_ok["hit"]["bad"] else "FAIL", key, len(data_ok["hit"]["bad"]), act_ok.get("hitSelf")))
            out_rows.append({"name": "mutate_hide_restored:%s" % key, "ok": not data_ok["hit"]["bad"] and bool(act_ok.get("hitSelf")),
                             "detail": "移除后 bad=%d · tab hitSelf=%s" % (len(data_ok["hit"]["bad"]), act_ok.get("hitSelf"))})
            red_ok = red_ok_hit and red_ok_tab and not data_ok["hit"]["bad"]
            fname = "mutate-red-hide.txt"
        else:
            # P1279：只盖住活动页签的一个角 → 角点命中必红，中心仍应命中
            data_on = pg.evaluate(RULERS_JS, {"overlapSel": OVERLAP_SEL, "hitSel": HIT_SEL, "minPx": OVERLAP_MIN_PX})
            info = _inj_hit(pg)
            pg.wait_for_timeout(200)
            pg.screenshot(path=str(EVID / "mutate-hit-on.png"))
            data_red = pg.evaluate(RULERS_JS, {"overlapSel": OVERLAP_SEL, "hitSel": HIT_SEL, "minPx": OVERLAP_MIN_PX})
            act = (data_red.get("head") or {}).get("active") or {}
            bad_red = data_red["hit"]["bad"]
            lines.append("[注入前] m66_hit:%s:recipe bad=%d · tab hitSelf=%s\n" % (
                key, len(data_on["hit"]["bad"]), ((data_on.get("head") or {}).get("active") or {}).get("hitSelf")))
            lines.append("[注入后 %s] m66_hit:%s:recipe checked=%d bad=%d：%s\n" % (
                info, key, data_red["hit"]["checked"], len(bad_red),
                " · ".join(_fmt_bad(b) for b in bad_red[:8])))
            lines.append("[注入后] m66_tab:%s:recipe active=%s hitSelf=%s got=%s（只盖非中心角）\n" % (
                key, act.get("k"), act.get("hitSelf"), act.get("got")))
            red_ok_hit = len(bad_red) > 0
            red_ok_center = act.get("hitSelf") is True
            out_rows.append({"name": "mutate_hit_red:%s" % key, "ok": red_ok_hit,
                             "detail": "只盖一角后命中不达标 %d 枚：%s" % (len(bad_red), " · ".join(_fmt_bad(b) for b in bad_red[:5]))})
            out_rows.append({"name": "mutate_hit_center_stays:%s" % key, "ok": red_ok_center,
                             "detail": "只盖一角后活动页签中心仍 hitSelf=%s got=%s" % (act.get("hitSelf"), act.get("got"))})
            _clear_hit(pg)
            pg.wait_for_timeout(200)
            data_ok = pg.evaluate(RULERS_JS, {"overlapSel": OVERLAP_SEL, "hitSel": HIT_SEL, "minPx": OVERLAP_MIN_PX})
            act_ok = (data_ok.get("head") or {}).get("active") or {}
            lines.append("[移除后] %s m66_hit:%s:recipe bad=%d · tab hitSelf=%s\n" % (
                "PASS" if not data_ok["hit"]["bad"] else "FAIL", key, len(data_ok["hit"]["bad"]), act_ok.get("hitSelf")))
            out_rows.append({"name": "mutate_hit_restored:%s" % key, "ok": not data_ok["hit"]["bad"] and bool(act_ok.get("hitSelf")),
                             "detail": "移除后 bad=%d · tab hitSelf=%s" % (len(data_ok["hit"]["bad"]), act_ok.get("hitSelf"))})
            red_ok = red_ok_hit and red_ok_center and not data_ok["hit"]["bad"]
            fname = "mutate-red-hit.txt"
        EVID.mkdir(parents=True, exist_ok=True)
        (EVID / fname).write_text("".join(lines), encoding="utf-8")
        red_ok = rec("mutate_%s_has_red_row" % which, red_ok,
                     "\u7ea2\u6837\u6587\u4ef6 %s \u5df2\u5199" % fname)
        pg.close()
        return out_rows, red_ok
    finally:
        try:
            ctx.close()
        except Exception:
            pass


def _ctx_for(b, devices, dev_name, w, h):
    import mobile_probe as M
    return M.ctx_for(b, devices, dev_name, w, h)


# ── 独立 CLI ─────────────────────────────────────────────────────────
def main(argv=None):
    ap = argparse.ArgumentParser(description="MB66\u2032 \u624b\u673a\u63a2\u9488\u4e09\u628a\u5c3a")
    ap.add_argument("--url", default=None)
    ap.add_argument("--only", default="")
    ap.add_argument("--mutate", choices=["overlap", "hide", "hit"], default=None)
    ap.add_argument("--device", default="iphone-13-safari")
    args = ap.parse_args(argv)
    import mobile_probe as M
    import probe_watchdog
    probe_watchdog.arm("mb66")
    if args.url:
        M.URL = args.url
    devices = {}
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        print("mb66_probe requires playwright: %s" % e)
        return 2
    rows = []

    def check(name, cond, detail=""):
        ok = bool(cond)
        rows.append({"name": name, "ok": ok, "detail": detail})
        print(("PASS " if ok else "FAIL ") + name + (("  · " + detail) if detail else ""), flush=True)
        return ok

    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        devices = p.devices
        if args.mutate:
            mrows, red_ok = run_mutate(b, devices, args.device, 390, 844, args.mutate)
            rows.extend(mrows)
            print("\u7ea2\u6837\u6210\u7acb" if red_ok else "\u7ea2\u6837\u4e0d\u6210\u7acb")
        else:
            ctx = M.ctx_for(b, devices, args.device, 390, 844)
            pg = ctx.new_page()
            M.boot(pg)
            M.enter_game(pg)
            M.js_click(pg, '[data-tab="recipe"]')
            pg.wait_for_timeout(700)
            run_panel_checks(pg, ctx, args.device, check)
            pg.close()
            ctx.close()
        b.close()
    EVID.mkdir(parents=True, exist_ok=True)
    (EVID / "mb66-standalone.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    fails = [r for r in rows if not r["ok"]]
    print("\n=== MB66 %d/%d passed ===" % (len(rows) - len(fails), len(rows)))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
