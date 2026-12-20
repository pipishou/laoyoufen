# -*- coding: utf-8 -*-
"""批 MB75′ · 配方面板手机版重做探针（真界面，dev 4251）。

判据对应任务书 §三：
  手机 360×800 / 375×667 / 390×844 / 430×932 + 桌面 1440×900（+ 768×1024 可选）
  每档：single_col / pane_height / summary_on_first_screen / controls_on_first_screen /
        no_clip / drag_soup / drag_price / expand_works / tap_floor / overlap / pageerror
  桌面：desktop_same（与改前常量比 ±2px）
  源码：source_checks（link 一行、@media 520 块、钩子、折叠默认关闭）

跑法：
  python -X utf8 tools/gate/mb75_probe.py --url http://localhost:4251/
  python -X utf8 tools/gate/mb75_probe.py --url http://localhost:4251/ --mutate strip
  python -X utf8 tools/gate/mb75_probe.py --url http://localhost:4251/ --mutate tall

mutate 红了是预期：红样写 EVID/mutate-red-<name>.txt（UTF-8），exit 1。
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
EVID = GAME / "data" / "evidence" / "mb75-2026-12-19"
EVID.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(HERE))

from playwright.sync_api import sync_playwright  # noqa: E402
import probe_watchdog  # noqa: E402
import dev_guard  # noqa: E402
import mobile_probe as M  # noqa: E402

URL = os.environ.get("PW_URL", "http://localhost:4251/")
needs_dev_server = True
probe_watchdog.arm("mb75")

IPHONE = dict(device_scale_factor=2, is_mobile=True, has_touch=True,
              user_agent=("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                          "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"))

MOBILES = [(360, 800), (375, 667), (390, 844), (430, 932)]
DESKTOP = (1440, 900)

# 改前常量（main@c5dbb10f，2026-12-19 实测于 1440×900）
DESKTOP_BASE = {
    "rcol": {"x": 196.2, "y": 220.3, "w": 719.5, "h": 3791.1},
    "narrow": {"x": 929.8, "y": 220.3, "w": 314.1, "h": 1229.4},
    "pane": {"x": 196.2, "y": 91.4, "w": 1047.7, "h": 3920.0},
}

# 消融：强行恢复旧的两列窄侧栏（任务书 §三 --mutate strip）
MUTATE_STRIP_CSS = (
    ".pane[data-pane='recipe'] .rgrid{display:flex !important;flex-direction:row !important;align-items:flex-start !important}"
    ".pane[data-pane='recipe'] .rcol{flex:0 0 46% !important;width:46% !important}"
    ".pane[data-pane='recipe'] .rcol.narrow{position:sticky !important;top:0 !important;align-self:flex-start !important;"
    "flex:0 0 46% !important;width:46% !important;max-height:46vh !important;overflow:auto !important}"
)

ROWS = []


def check(name, cond, detail=""):
    ok = bool(cond)
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + (("  · " + detail) if detail else ""), flush=True)
    return ok


MEASURE_JS = r"""() => {
  const R = (el) => { if (!el) return null; const r = el.getBoundingClientRect();
    return {x:+r.left.toFixed(1), y:+r.top.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1),
            r:+r.right.toFixed(1), b:+r.bottom.toFixed(1)}; };
  const vis = (el) => {
    if (!el) return false;
    for (let n = el; n && n !== document.documentElement; n = n.parentElement) {
      if (n.hidden) return false;
      if (n.tagName === 'DETAILS' && !n.open) {
        const sum = n.querySelector(':scope > summary');
        if (!sum || !(sum === el || sum.contains(el))) return false;
      }
      const cs = getComputedStyle(n);
      if (cs.display === 'none' || cs.visibility === 'hidden') return false;
    }
    return true;
  };
  const hitSelf = (el) => {
    const r = el.getBoundingClientRect();
    const h = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    return !!h && (h === el || el.contains(h));
  };
  const pane = document.querySelector('.pane[data-pane="recipe"]');
  const modal = document.querySelector('.modal:not([hidden])') || document.querySelector('.modal');
  const body = modal ? modal.querySelector('.modalbody') : document.querySelector('.modalbody');
  const box = modal ? modal.querySelector('.modalbox') : null;
  const hd = modal ? modal.querySelector('.modalhd') : null;
  if (!pane || !body) return {error: 'no pane/body'};
  const pr = pane.getBoundingClientRect(), br = body.getBoundingClientRect();
  const RR = (el) => { const b = el.getBoundingClientRect(); return {x:b.left, y:b.top, r:b.right, b:b.bottom}; };
  const inBand = (r, m) => m ? (r.y >= br.top - 0.5 && r.b <= br.bottom + 0.5 && r.x >= br.left - 0.5 && r.r <= br.right + 0.5) : false;
  const rg = pane.querySelector('.rgrid');
  const rgcs = rg ? getComputedStyle(rg) : null;
  const cols = [...pane.querySelectorAll('.rgrid > .rcol')].map(c => {
    const cs = getComputedStyle(c);
    return {cls: c.className, r: R(c), pos: cs.position, ov: cs.overflow, ovx: cs.overflowX, mh: cs.maxHeight,
            sh: c.scrollHeight, ch: c.clientHeight, sw: c.scrollWidth, cw: c.clientWidth};
  });
  const elInfo = (sel) => {
    const el = pane.querySelector(sel);
    if (!el) return null;
    return {r: R(el), vis: vis(el), text: (el.textContent || '').trim().slice(0, 80)};
  };
  const summarize = (sel) => {
    const el = pane.querySelector(sel);
    if (!el) return null;
    return {r: R(el), vis: vis(el), inBand: vis(el) && inBand(RR(el), true), hit: vis(el) ? hitSelf(el) : false,
            text: (el.textContent || '').trim().slice(0, 80)};
  };
  const ranges = [...pane.querySelectorAll('input[type="range"]')].map(el => {
    const on = vis(el); const r = el.getBoundingClientRect();
    const k = el.getAttribute('data-param') || (el.hasAttribute('data-price') ? 'price' :
              (el.getAttribute('data-beat-input') ? 'beat:' + el.getAttribute('data-beat-input') : '?'));
    return {k, vis: on, r: R(el), w: +r.width.toFixed(1), h: +r.height.toFixed(1), val: Number(el.value),
            inBand: on && inBand(RR(el), true), hit: on ? hitSelf(el) : false};
  });
  const ctlSel = 'button, summary, input, select, .sl, .sechd, .scorebig, .rdims, .rline, .dishname, .dcard, .pbtn, .ncard, .qbox, .flavorbox, .pairbox, .econ2, .subrow';
  const ctls = [...pane.querySelectorAll(ctlSel)].filter(vis);
  const cmap = new Map(ctls.map((el, i) => [el, i]));
  const cboxes = ctls.map((el, i) => ({i, tag: el.tagName.toLowerCase(), cls: (el.className || '').toString().slice(0, 30),
    txt: (el.textContent || '').trim().slice(0, 18), r: R(el), h: +el.getBoundingClientRect().height.toFixed(1),
    w: +el.getBoundingClientRect().width.toFixed(1)}));
  const overlaps = [];
  for (let i = 0; i < ctls.length; i++) {
    for (let j = i + 1; j < ctls.length; j++) {
      const a = ctls[i], b = ctls[j];
      if (a.contains(b) || b.contains(a)) continue;
      if (a.labels && [...a.labels].includes(b)) continue;
      if (b.labels && [...b.labels].includes(a)) continue;
      const ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect();
      const ox = Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left);
      const oy = Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top);
      if (ox > 2 && oy > 2) {
        overlaps.push({a: cboxes[i], b: cboxes[j], ox: +ox.toFixed(1), oy: +oy.toFixed(1)});
      }
    }
  }
  const taps = [...pane.querySelectorAll('button, summary, input[type="range"]')].filter(vis)
    .map(el => { const r = el.getBoundingClientRect();
      return {tag: el.tagName.toLowerCase(), cls: (el.className || '').toString().slice(0, 24),
              txt: (el.textContent || '').trim().slice(0, 14) || el.getAttribute('data-param') || el.getAttribute('data-price') || '',
              w: +r.width.toFixed(1), h: +r.height.toFixed(1),
              isRange: el.matches('input[type="range"]')}; });
  // no_clip：pane / body 横向滚动；可见文本块、控件本身 scrollWidth；被 overflow 祖先裁切
  const leaf = [...pane.querySelectorAll('*')].filter(el => {
    if (!vis(el)) return false;
    const cs = getComputedStyle(el);
    if (cs.display === 'inline' || cs.display === 'none') return false;
    const own = [...el.childNodes].some(n => n.nodeType === 3 && (n.textContent || '').trim().length > 0);
    return own;
  });
  const clipped = [];
  const swBad = [];
  for (const el of leaf) {
    if (el.scrollWidth > el.clientWidth + 1 && el.clientWidth > 0) swBad.push({cls: (el.className || '').toString().slice(0, 24), txt: (el.textContent || '').trim().slice(0, 16), sw: el.scrollWidth, cw: el.clientWidth});
    const re = el.getBoundingClientRect();
    if (re.right > pr.right + 1 || re.left < pr.left - 1) clipped.push({why: 'pane', cls: (el.className || '').toString().slice(0, 24), txt: (el.textContent || '').trim().slice(0, 16)});
    for (let n = el.parentElement; n && n !== pane; n = n.parentElement) {
      const cs = getComputedStyle(n);
      if (cs.overflowX !== 'visible') {
        const rn = n.getBoundingClientRect();
        if (re.left < rn.left - 1 || re.right > rn.right + 1) { clipped.push({why: 'ov:' + (n.className || n.tagName), cls: (el.className || '').toString().slice(0, 24), txt: (el.textContent || '').trim().slice(0, 16)}); break; }
      }
    }
  }
  const details = [...pane.querySelectorAll('details')].map(d => ({cls: d.className, open: d.open}));
  return {
    vw: innerWidth, vh: innerHeight,
    stageScale: getComputedStyle(document.documentElement).getPropertyValue('--stage-scale').trim(),
    box: R(box), hd: R(hd), body: R(body), bodyCH: body.clientHeight, bodySH: body.scrollHeight,
    bodyCW: body.clientWidth, bodySW: body.scrollWidth,
    pane: R(pane), paneCH: pane.clientHeight, paneSH: pane.scrollHeight, paneCW: pane.clientWidth, paneSW: pane.scrollWidth,
    rgrid: rg ? {dir: rgcs.flexDirection, disp: rgcs.display, gap: rgcs.gap} : null,
    cols, details,
    scorebig: summarize('[data-scorebig]'), grade: summarize('[data-grade]'),
    rdims: summarize('[data-rdims]'), rline: summarize('[data-rline]'),
    rneed: summarize('[data-rneed]'),
    subTabs: [...pane.querySelectorAll('[data-recipe-sub]')].map(b => {
      const r = b.getBoundingClientRect();
      return {sub: b.dataset.recipeSub, on: b.classList.contains('on'), aria: b.getAttribute('aria-selected'),
              w: +r.width.toFixed(1), h: +r.height.toFixed(1), hit: hitSelf(b)};
    }),
    dishnameEl: summarize('[data-dishname]'),
    ranges, firstScreenRanges: ranges.filter(x => x.vis && x.inBand && x.hit && x.h >= 43.5 && x.w >= 44).map(x => x.k),
    taps, overlaps, leafSW: swBad, clipped,
    ctlCount: ctls.length,
    beatOpen: elInfo('[data-beat-open]'), beatfold: elInfo('[data-beatfold]'),
    menuBox: elInfo('[data-menu]'), rfoldMenuOpen: (() => { const d = pane.querySelector('details[data-rfold="menu"]'); return d ? d.open : null; })(),
  };
}"""

TAP_FLOOR_JS = r"""() => {
  const pane = document.querySelector('.pane[data-pane="recipe"]');
  if (!pane) return [];
  const vis = (el) => {
    for (let n = el; n && n !== document.documentElement; n = n.parentElement) {
      if (n.hidden) return false;
      if (n.tagName === 'DETAILS' && !n.open) {
        const sum = n.querySelector(':scope > summary');
        if (!sum || !(sum === el || sum.contains(el))) return false;
      }
      const cs = getComputedStyle(n);
      if (cs.display === 'none' || cs.visibility === 'hidden') return false;
    }
    return true;
  };
  return [...pane.querySelectorAll('button, summary, input[type="range"]')].filter(vis).map(el => {
    const r = el.getBoundingClientRect();
    return {cls: (el.className || '').toString().slice(0, 24), tag: el.tagName.toLowerCase(),
            w: +r.width.toFixed(1), h: +r.height.toFixed(1), isRange: el.matches('input[type="range"]'),
            txt: (el.textContent || '').trim().slice(0, 14)};
  });
}"""


def touch_drag(pg, ctx, sel, target_frac, steps=10):
    """CDP 真触摸拖滑杆（同 mb66_probe 的口径）。"""
    found = pg.evaluate(
        "(s) => { const el = document.querySelector(s); if (!el) return false;"
        " const box = el.closest('.modalbody') || el.closest('.modalbox');"
        " if (box) { const br = box.getBoundingClientRect(), er = el.getBoundingClientRect();"
        "   const sc = (br.height / (box.clientHeight || br.height)) || 1;"
        "   box.scrollTop += ((er.top + er.height / 2) - (br.top + br.height / 2)) / sc; }"
        " window.scrollTo(0, 0); document.documentElement.scrollTop = 0; document.body.scrollTop = 0;"
        " return true; }", sel)
    if not found:
        return {"ok": False, "why": "找不到元素 " + sel, "sel": sel, "before": None, "after": None}
    pg.wait_for_timeout(300)
    info = pg.evaluate(
        "(s) => { const el = document.querySelector(s); if (!el) return null;"
        " const r = el.getBoundingClientRect();"
        " return {x: r.left, y: r.top, w: r.width, h: r.height, vw: innerWidth, vh: innerHeight,"
        " min: Number(el.min), max: Number(el.max), step: Number(el.step), val: Number(el.value)}; }", sel)
    if not info or info["w"] < 8 or info["h"] < 4:
        return {"ok": False, "why": "range 盒太小/不可见: %s" % (info,), "sel": sel, "before": None, "after": None}
    cy = max(4.0, min(info["vh"] - 4.0, info["y"] + info["h"] / 2))
    span = (info["max"] - info["min"]) or 1.0
    cur = (info["val"] - info["min"]) / span
    x0, w = info["x"], info["w"]
    if w < 40:
        return {"ok": False, "why": "range 可见宽 %s < 40" % round(w, 1), "sel": sel, "before": info["val"], "after": None}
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
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "why": "CDP 拖失败: %s" % e, "sel": sel, "before": before, "after": None}
    finally:
        try:
            cdp.detach()
        except Exception:  # noqa: BLE001
            pass
    pg.wait_for_timeout(220)
    after = pg.evaluate("(s) => { const el = document.querySelector(s); return el ? Number(el.value) : null; }", sel)
    ok = after is not None and abs(after - before) >= 0.5
    return {"ok": bool(ok), "sel": sel, "before": before, "after": after, "from": round(sx, 1), "to": round(tx, 1),
            "y": round(cy, 1), "why": "" if ok else "值未变"}


def prep(pg):
    M.boot(pg)
    M.enter_game(pg)
    pg.evaluate("() => { const s = window.__laoyou.state; s.phase = 'prep'; window.__laoyou.refresh(); }")
    pg.wait_for_timeout(200)
    M.js_click(pg, '[data-tab="shop"]')
    pg.wait_for_timeout(400)
    pg.evaluate("() => { const b = document.querySelector('.modal:not([hidden]) [data-tab2=\"recipe\"]'); if (b) b.click(); }")
    pg.wait_for_timeout(500)


def apply_mutate(pg, mutate):
    if mutate == "strip":
        pg.add_style_tag(content=MUTATE_STRIP_CSS)
        pg.wait_for_timeout(150)
    elif mutate == "tall":
        pg.evaluate("() => { document.querySelectorAll('.pane[data-pane=\"recipe\"] details').forEach(d => { d.open = true; }); }")
        pg.wait_for_timeout(200)


def judge_mobile(key, m, allow):
    """手机档判据：single_col / pane_height / summary / controls / no_clip / tap_floor / overlap。"""
    out = {}
    paneW = m["pane"]["w"]
    pr = m["pane"]
    narrow = next((c for c in m["cols"] if "narrow" in c["cls"]), None)
    col = next((c for c in m["cols"] if "narrow" not in c["cls"]), None)
    # single_col
    reasons = []
    if not m.get("rgrid") or m["rgrid"]["dir"] != "column":
        reasons.append("rgrid dir=%s" % (m.get("rgrid") or {}).get("dir"))
    if col and col["r"]["w"] < paneW * 0.8:
        reasons.append("rcol w=%.1f < %.1f" % (col["r"]["w"], paneW * 0.8))
    if narrow:
        if narrow["r"]["w"] < paneW * 0.8:
            reasons.append("narrow w=%.1f < %.1f" % (narrow["r"]["w"], paneW * 0.8))
        if narrow["pos"] in ("sticky", "fixed", "absolute"):
            reasons.append("narrow position=%s" % narrow["pos"])
        if narrow["ovx"] in ("auto", "scroll") or narrow["ov"] in ("auto", "scroll"):
            reasons.append("narrow overflow=%s" % narrow["ov"])
        if narrow["sh"] > narrow["ch"] + 2:
            reasons.append("narrow 内滚 sh=%d ch=%d" % (narrow["sh"], narrow["ch"]))
        if col and narrow["r"]["b"] > col["r"]["y"] + 2:
            reasons.append("两列仍并排 narrow.b=%.1f col.y=%.1f" % (narrow["r"]["b"], col["r"]["y"]))
    single = not reasons
    out["single_col"] = {"ok": single, "why": "; ".join(reasons), "col": col and col["r"], "narrow": narrow and narrow["r"]}
    check(f"single_col:{key}", single,
          "rcol 宽 %s / narrow 宽 %s%s" % (col and col["r"]["w"], narrow and narrow["r"]["w"],
                                           (" · " + "; ".join(reasons)) if reasons else ""))

    # pane_height
    ph_ok = pr["h"] <= 3 * m["vh"]
    out["pane_height"] = {"ok": ph_ok, "h": pr["h"], "limit": 3 * m["vh"]}
    check(f"pane_height:{key}", ph_ok, "pane %.1f ≤ %d（3×%d）" % (pr["h"], 3 * m["vh"], m["vh"]))

    # summary_on_first_screen
    sb, gr, rd, rl = m.get("scorebig"), m.get("grade"), m.get("rdims"), m.get("rneed")
    s_ok = bool(sb and sb["vis"] and sb["inBand"] and sb["hit"] and sb["text"] and
                gr and gr["vis"] and gr["inBand"] and gr["hit"] and
                rd and rd["vis"] and rd["inBand"] and
                ("汤" in (rd["text"] or "")) and ("粉" in (rd["text"] or "")) and
                rl and rl["vis"] and rl["inBand"] and (("分到 70" in (rl["text"] or "")) or ("已达标" in (rl["text"] or ""))))
    out["summary_on_first_screen"] = {"ok": s_ok, "scorebig": sb, "grade": gr, "rdims": rd, "rline": rl}
    check(f"summary_on_first_screen:{key}", s_ok,
          "scorebig=%s grade=%s rdims=%r rneed=%r" % ((sb or {}).get("r"), (gr or {}).get("r"),
                                                      (rd or {}).get("text"), (rl or {}).get("text")))

    # controls_on_first_screen
    fr = m.get("firstScreenRanges") or []
    # MB79′：默认「调味」页首屏可见可拖滑杆 ≤3 且恰好 3 条（酸笋发酵 soup:0 / 豆豉量 soup:1 / 猪骨浓度 soup:2）
    c_ok = len(fr) == 3 and "soup:0" in fr
    out["controls_on_first_screen"] = {"ok": c_ok, "firstScreenRanges": fr}
    check(f"controls_on_first_screen:{key}", c_ok, "首屏可拖滑杆 %d 根：%s" % (len(fr), fr))

    # no_clip
    nc_reasons = []
    if m["bodySW"] > m["bodyCW"] + 1:
        nc_reasons.append("modalbody sw=%d>cw=%d" % (m["bodySW"], m["bodyCW"]))
    if m["paneSW"] > m["paneCW"] + 1:
        nc_reasons.append("pane sw=%d>cw=%d" % (m["paneSW"], m["paneCW"]))
    if m.get("leafSW"):
        nc_reasons.append("文本 self-scrollOverflow %d 例（例 %s）" % (len(m["leafSW"]), m["leafSW"][0]))
    if m.get("clipped"):
        nc_reasons.append("clipped %d 例（例 %s）" % (len(m["clipped"]), m["clipped"][0]))
    nc_ok = not nc_reasons
    out["no_clip"] = {"ok": nc_ok, "why": "; ".join(nc_reasons)}
    check(f"no_clip:{key}", nc_ok, "; ".join(nc_reasons) or "body/pane 无横向溢出、无裁切")

    # tap_floor
    bad_taps = []
    for t in m["taps"]:
        if t["h"] < 43.5 or (t["w"] < 43.5 if not t["isRange"] else t["w"] < 44):
            bad_taps.append(t)
    t_ok = not bad_taps
    out["tap_floor"] = {"ok": t_ok, "count": len(m["taps"]), "bad": bad_taps[:6]}
    check(f"tap_floor:{key}", t_ok, "可见 %d 枚；不达标 %d%s" % (len(m["taps"]), len(bad_taps),
                                                             (" 例 %s" % bad_taps[0]) if bad_taps else ""))

    # overlap（白名单 EVID/overlap-allow.json：{"allow":[{"a":"","b":"","why":""}]}）
    allow_pairs = {(x.get("a"), x.get("b")) for x in allow}
    real_ov = [o for o in m["overlaps"] if not any((o["a"]["cls"] == a or o["a"]["txt"] == a) and
                                                   (o["b"]["cls"] == b or o["b"]["txt"] == b) for a, b in allow_pairs)]
    o_ok = not real_ov
    out["overlap"] = {"ok": o_ok, "overlaps": real_ov[:6], "count": len(real_ov)}
    check(f"overlap:{key}", o_ok, "两两零重叠（%d 控件）" % m["ctlCount"] if o_ok else
          "重叠 %d 对：%s" % (len(real_ov), [(o["a"]["cls"] or o["a"]["tag"], o["b"]["cls"] or o["b"]["tag"], o["ox"], o["oy"]) for o in real_ov[:4]]))
    return out


def viewport_run(browser, w, h, mobile, mutate, allow):
    kw = dict(IPHONE) if mobile else {}
    kw["viewport"] = {"width": w, "height": h}
    kw["screen"] = {"width": w, "height": h}
    ctx = browser.new_context(**kw)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    key = f"{w}x{h}"
    out = {"viewport": [w, h], "mobile": mobile}
    try:
        prep(pg)
        apply_mutate(pg, mutate)
        m = pg.evaluate(MEASURE_JS)
        if m.get("error"):
            check(f"measure:{key}", False, m["error"])
            out["error"] = m["error"]
            ctx.close()
            return out
        out["m"] = m
        pg.screenshot(path=str(EVID / f"{key}-recipe{'-mutate-' + mutate if mutate else ''}.png"))
        if mobile:
            out["judge"] = judge_mobile(key, m, allow)
        else:
            # 桌面：desktop_same
            col = next((c for c in m["cols"] if "narrow" not in c["cls"]), None)
            nar = next((c for c in m["cols"] if "narrow" in c["cls"]), None)
            diffs = []
            for nm, got, want in [("rcol", col and col["r"], DESKTOP_BASE["rcol"]),
                                  ("narrow", nar and nar["r"], DESKTOP_BASE["narrow"]),
                                  ("pane", m["pane"], DESKTOP_BASE["pane"])]:
                if not got:
                    diffs.append(f"{nm}:missing")
                    continue
                for a in ("x", "y", "w", "h"):
                    if abs(got[a] - want[a]) > 2:
                        diffs.append(f"{nm}.{a} {got[a]}≠{want[a]}")
            side = bool(col and nar and nar["r"]["x"] >= col["r"]["r"] - 2 and abs(nar["r"]["y"] - col["r"]["y"]) <= 2)
            ds_ok = not diffs and side and m["bodySW"] <= m["bodyCW"] + 1
            out["desktop_same"] = {"ok": ds_ok, "diffs": diffs, "sideBySide": side,
                                   "rcol": col and col["r"], "narrow": nar and nar["r"], "pane": m["pane"]}
            check("desktop_same", ds_ok, ("并排✓ " if side else "并排✗ ") + ("; ".join(diffs) or "rcol/narrow/pane rect ±2px 一致"))

        # ── drag_soup / drag_price（手机档 + 桌面也拍一次，判据只在手机档断言） ──
        if mobile:
            before_sb = pg.evaluate("() => (document.querySelector('[data-scorebig]') || {}).textContent || ''")
            before_val = pg.evaluate("() => { const el = document.querySelector('[data-param=\"soup:0\"]'); return el ? Number(el.value) : null; }")
            ds = touch_drag(pg, ctx, '[data-param="soup:0"]', 0.90)
            after_sb = pg.evaluate("() => (document.querySelector('[data-scorebig]') || {}).textContent || ''")
            ds_ok = bool(ds.get("ok")) and after_sb != before_sb and after_sb.strip() not in ("", "--")
            out["drag_soup"] = {"ok": ds_ok, "drag": ds, "scoreBefore": before_sb, "scoreAfter": after_sb, "valBefore": before_val}
            check(f"drag_soup:{key}", ds_ok, "值 %s→%s · 分数 %s→%s" % (ds.get("before"), ds.get("after"), before_sb, after_sb))

            before_pv = pg.evaluate("() => (document.querySelector('[data-pricev]') || {}).textContent || ''")
            before_rl = pg.evaluate("() => (document.querySelector('[data-rline]') || {}).textContent || ''")
            # MB79′：售价滑杆搬到「售价」子页签（一题一页）—— 先切页再拖
            pg.evaluate("() => { const b = document.querySelector('[data-recipe-sub=\"price\"]'); if (b) b.click(); }")
            pg.wait_for_timeout(300)
            dp = touch_drag(pg, ctx, "[data-price]", 0.60)
            after_pv = pg.evaluate("() => (document.querySelector('[data-pricev]') || {}).textContent || ''")
            after_rl = pg.evaluate("() => (document.querySelector('[data-rline]') || {}).textContent || ''")
            dp_ok = bool(dp.get("ok")) and after_pv != before_pv and ("成本" in after_rl) and ("参考价" in after_rl)
            out["drag_price"] = {"ok": dp_ok, "drag": dp, "pricevBefore": before_pv, "pricevAfter": after_pv,
                                 "rlineBefore": before_rl, "rlineAfter": after_rl}
            check(f"drag_price:{key}", dp_ok, "值 %s→%s · pricev %s→%s" % (dp.get("before"), dp.get("after"), before_pv, after_pv))
            # 切回「调味」子页，后面的折叠/三拍都在默认子页或火候子页里
            pg.evaluate("() => { const b = document.querySelector('[data-recipe-sub=\"taste\"]'); if (b) b.click(); }")
            pg.wait_for_timeout(250)

        # ── expand_works（点开折叠 → 内容可见/可操作；手机档判据） ──
        if mobile:
            exp = {}
            # 1) 评分细目折叠
            pg.evaluate("() => { const s = document.querySelector('.pane[data-pane=\"recipe\"] details[data-scoremore] > summary'); if (s) s.click(); }")
            pg.wait_for_timeout(250)
            e1 = pg.evaluate("""() => {
              const d = document.querySelector('.pane[data-pane="recipe"] details[data-scoremore]');
              const subs = document.querySelector('[data-sub-list]');
              const r = subs ? subs.getBoundingClientRect() : null;
              const h = subs ? document.elementFromPoint(r.left + r.width / 2, Math.min(innerHeight - 4, Math.max(4, r.top + Math.min(r.height / 2, 20)))) : null;
              return {open: d ? d.open : null, subsRect: r ? {w: +r.width.toFixed(1), h: +r.height.toFixed(1)} : null,
                      subsVisible: !!(subs && r && r.height > 10), subsText: subs ? subs.textContent.trim().slice(0, 30) : ''};
            }""")
            exp["scoremore"] = e1
            # 2) 菜单折叠
            pg.evaluate("() => { const s = document.querySelector('.pane[data-pane=\"recipe\"] details[data-rfold=\"menu\"] > summary'); if (s) s.click(); }")
            pg.wait_for_timeout(250)
            e2 = pg.evaluate("""() => {
              const d = document.querySelector('.pane[data-pane="recipe"] details[data-rfold="menu"]');
              const menu = document.querySelector('[data-menu]');
              const r = menu ? menu.getBoundingClientRect() : null;
              return {open: d ? d.open : null, menuRect: r ? {w: +r.width.toFixed(1), h: +r.height.toFixed(1)} : null,
                      cards: menu ? menu.querySelectorAll('.dcard').length : 0};
            }""")
            exp["menu"] = e2
            # 3) 三拍：先切「火候」子页（MB79′ 一题一页）→ beatfold 默认展开 → 拖 blanch 改值
            pg.evaluate("() => { const b = document.querySelector('[data-recipe-sub=\"heat\"]'); if (b) b.click(); }")
            pg.wait_for_timeout(450)
            e3 = pg.evaluate("""() => {
              const f = document.querySelector('.pane[data-pane="recipe"] [data-beatfold]');
              const knob = document.querySelector('[data-beat-input="blanch"]');
              return {open: f ? f.open : null, knob: !!knob};
            }""")
            db = touch_drag(pg, ctx, '[data-beat-input="blanch"]', 0.86)
            exp["beat"] = {"open": e3["open"], "knob": e3["knob"], "drag": db}
            pg.evaluate("() => { const b = document.querySelector('[data-recipe-sub=\"taste\"]'); if (b) b.click(); }")
            pg.wait_for_timeout(250)
            exp_ok = (bool(e1["open"]) and bool(e1["subsVisible"]) and bool(e2["open"]) and e2["cards"] >= 1 and
                      bool(e3["open"]) and bool(e3["knob"]) and bool(db.get("ok")))
            out["expand_works"] = {"ok": exp_ok, **exp}
            check(f"expand_works:{key}", exp_ok,
                  "细目 open=%s subs=%s · 菜单 open=%s cards=%s · 三拍 open=%s blanch %s→%s" % (
                      e1["open"], e1["subsVisible"], e2["open"], e2["cards"], e3["open"], db.get("before"), db.get("after")))

        # pageerror
        out["pageerrors"] = errs
        if mobile:
            check(f"pageerror:{key}", not errs, "0" if not errs else str(errs[:2]))
    except Exception as e:  # noqa: BLE001
        out["error"] = f"{type(e).__name__}: {e}"
        check(f"run:{key}", False, out["error"])
    ctx.close()
    return out


def source_checks():
    css = (GAME / "src" / "ui" / "panels-mobile.css").read_text(encoding="utf-8") if (GAME / "src" / "ui" / "panels-mobile.css").exists() else ""
    html = (GAME / "index.html").read_text(encoding="utf-8")
    recipe = (GAME / "src" / "ui" / "panels" / "recipe.ts").read_text(encoding="utf-8")
    i_mob = html.find("./src/ui/mobile.css")
    i_pan = html.find("./src/ui/panels-mobile.css")
    ok_link = i_pan > i_mob >= 0
    ok_media = ("@media (max-width: 520px)" in css) and (".rcol.narrow" in css) and ("position: static" in css) and \
               ("overflow: visible" in css) and ("flex-direction: column" in css)
    hooks = all(k in recipe for k in ['data-pane="recipe"', "data-beat-open", "data-beatfold", 'data-body="beat"',
                                      'data-param="${group}:${i}"', "data-price", "data-pricev", "data-scorebig",
                                      "data-grade", "data-noodles", "data-noodlesum", 'class="rgrid"', 'class="rcol narrow"',
                                      "data-rdims", "data-rline"])
    ok_fold = recipe.count("<details class=\"rfold\"") == 7 and "<details class=\"beatfold\"" in recipe
    check("source_checks", ok_link and ok_media and hooks and ok_fold,
          f"link 在 mobile.css 之后:{ok_link} · @media520 块:{ok_media} · 钩子齐:{hooks} · 7 个折叠 + beatfold:{ok_fold}")


def main():
    global URL
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--mutate", default="", choices=["", "strip", "tall"])
    ap.add_argument("--only", default="")
    args = ap.parse_args()
    URL = args.url
    M.URL = URL

    if not (dev_guard.serves_source(URL, "panels-mobile.css", "/index.html", 30000) and
            dev_guard.serves_source(URL, "recipeMobileHtml", "/src/ui/panels/recipe.ts", 400000)):
        print("FAIL needs_dev_server · 该探针只认 dev（Vite 现编译源码）；preview 上 SKIP 不算通过", flush=True)
        return 2

    allow_path = EVID / "overlap-allow.json"
    if not allow_path.exists():
        allow_path.write_text(json.dumps({"allow": []}, ensure_ascii=False, indent=1), encoding="utf-8")
    allow = json.loads(allow_path.read_text(encoding="utf-8")).get("allow", [])

    RESULT = {"url": URL, "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
              "needs_dev_server": True, "mutate": args.mutate or None, "viewports": {}, "checks": []}
    t0 = time.time()
    only = {int(x) for x in args.only.split(",") if x.strip()}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for (w, h) in MOBILES + [DESKTOP]:
            if only and w not in only:
                continue
            RESULT["viewports"][f"{w}x{h}"] = viewport_run(browser, w, h, w < 768, args.mutate, allow)
        browser.close()
    if not only:
        source_checks()
    RESULT["checks"] = ROWS
    RESULT["elapsed_s"] = round(time.time() - t0, 1)
    RESULT["summary"] = {"total": len(ROWS), "pass": sum(1 for r in ROWS if r["ok"]),
                         "fail": [r["name"] for r in ROWS if not r["ok"]]}
    name = "mb75-probe" + (f"_mutate-{args.mutate}" if args.mutate else "") + ".json"
    out = EVID / name
    out.write_text(json.dumps(RESULT, ensure_ascii=False, indent=1), encoding="utf-8")
    if args.mutate:
        red = [f"FAIL {r['name']}  · {r['detail']}" for r in ROWS if not r["ok"]]
        (EVID / f"mutate-red-{args.mutate}.txt").write_text(
            "\n".join([f"mutate={args.mutate}", f"SUM {RESULT['summary']['pass']}/{RESULT['summary']['total']} pass",
                       f"failed={len(red)}", ""] + red) + "\n", encoding="utf-8")
        if not red:
            # mutate 没红 = 探针没判别力，写一行绿照样要报
            (EVID / f"mutate-red-{args.mutate}.txt").write_text(
                f"mutate={args.mutate}\nNO RED: 消融后仍然全绿（判别力不足）\n", encoding="utf-8")
    print(f"\nSUM {RESULT['summary']['pass']}/{RESULT['summary']['total']} pass · mutate={args.mutate or '-'} · "
          f"{RESULT['elapsed_s']}s → {out}")
    return 0 if not RESULT["summary"]["fail"] else 1


if __name__ == "__main__":
    sys.exit(main())
