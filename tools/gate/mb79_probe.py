# -*- coding: utf-8 -*-
"""批 MB79′ · 配方四子页（调味 / 火候 / 粉型 / 售价 · 一题一页）探针（真界面，dev 4253）。

判据对应任务书 §2 a–k：
  手机 360×800（主）+ 375×667 + 390×844；桌面 1440×900。
  每档：tabs4 / default_height / default_sliders / taste_summary / rest_fold /
        heat_three / flour_list / price_drag / switch_keeps / hooks / mclose /
        no_overflow / pageerrors
  桌面：desktop_same（与 main 常量 ±2px）+ desktop_no_subs
  源码：source_checks（四子页签 / hidden 三页 / 3+5 滑杆分法 / 火候 beatfold 默认展开 / 桌面模板逐字未动）

跑法：
  python -X utf8 tools/gate/mb79_probe.py --url http://localhost:4253/
  python -X utf8 tools/gate/mb79_probe.py --url http://localhost:4253/ --mutate one
  python -X utf8 tools/gate/mb79_probe.py --url http://localhost:4253/ --mutate sliders

mutate 红了是预期：红样写 EVID/mutate-red-<name>.txt（UTF-8），exit 1。
"""
import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
EVID = GAME / "data" / "evidence" / "mb79-2026-12-20"
EVID.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(HERE))

from playwright.sync_api import sync_playwright  # noqa: E402
import probe_watchdog  # noqa: E402
import dev_guard  # noqa: E402
import mobile_probe as M  # noqa: E402

URL = os.environ.get("PW_URL", "http://localhost:4253/")
needs_dev_server = True
probe_watchdog.arm("mb79")

IPHONE = dict(device_scale_factor=2, is_mobile=True, has_touch=True,
              user_agent=("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                          "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"))

MOBILES = [(360, 800), (375, 667), (390, 844)]
DESKTOP = (1440, 900)

# 桌面版常量（main@6488e0da 实测于 1440×900；桌面模板本批不动）
DESKTOP_BASE = {
    "rcol": {"x": 196.2, "y": 220.3, "w": 719.5, "h": 3791.1},
    "narrow": {"x": 929.8, "y": 220.3, "w": 314.1, "h": 1229.4},
    "pane": {"x": 196.2, "y": 91.4, "w": 1047.7, "h": 3920.0},
}

HOOKS = [
    "data-dishname", "data-scorebig", "data-grade", "data-rdims", "data-rline",
    "data-scoremore", "data-dishnote", "data-sub-list", "data-econ2", "data-quality",
    "data-flavors", "data-pairs", 'data-sliders="soup"', 'data-sliders="noodle"',
    "data-price", "data-pricev", "data-rfold", "data-broth", "data-bases", "data-mains",
    "data-portions", "data-noodles", "data-grades", "data-signature", "data-sigscope",
    "data-beat-open", "data-beatfold", 'data-body="beat"',
]

ROWS = []


def check(name, cond, detail=""):
    ok = bool(cond)
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + (("  · " + detail) if detail else ""), flush=True)
    return ok


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8").replace("\r\n", "\n")


MEASURE_JS = r"""() => {
  const R = (el) => { if (!el) return null; const r = el.getBoundingClientRect();
    return {x:+r.left.toFixed(1), y:+r.top.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1),
            r:+r.right.toFixed(1), b:+r.bottom.toFixed(1)}; };
  const vis = (el) => {
    if (!el) return false;
    for (let n = el; n && n !== document.documentElement; n = n.parentElement) {
      if (n.tagName === 'DETAILS' && !n.open) {
        const sum = n.querySelector(':scope > summary');
        if (!sum || !(sum === el || sum.contains(el))) return false;
      }
      const cs = getComputedStyle(n);
      // 以「实际渲染」为准：hidden 属性只是 UA 的 display:none，若被 CSS 覆盖成可见就算可见（消融注入也能量到）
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
  if (!pane || !body) return {error: 'no pane/body'};
  const bg = body.getBoundingClientRect();
  const inBand = (el) => {
    if (!vis(el)) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && r.bottom > bg.top + 1 && r.top < bg.bottom - 1 &&
           r.right > bg.left + 1 && r.left < bg.right - 1;
  };
  const txt = (sel) => { const el = pane.querySelector(sel); return el ? (el.textContent || '').trim() : null; };
  const info = (sel) => { const el = pane.querySelector(sel); if (!el) return null;
    return {r: R(el), vis: vis(el), inBand: inBand(el), hit: hitSelf(el), text: (el.textContent || '').trim().slice(0, 90)}; };
  const subs = [...pane.querySelectorAll('[data-recipe-sub]')].map(b => ({
    sub: b.dataset.recipeSub, r: R(b), vis: vis(b), hit: hitSelf(b),
    on: b.classList.contains('on'), aria: b.getAttribute('aria-selected'), role: b.getAttribute('role'),
    text: (b.textContent || '').trim()
  }));
  const panes = [...pane.querySelectorAll('[data-rsubpane]')].map(p => ({
    sub: p.dataset.rsubpane, hidden: p.hidden, vis: vis(p), h: +p.getBoundingClientRect().height.toFixed(1)
  }));
  const rangesAll = [...pane.querySelectorAll('input[type=range]')];
  const rangeInfo = (el) => ({id: el.dataset.param || (el.hasAttribute('data-price') ? 'price' : (el.dataset.beatInput || '?')),
    vis: vis(el), inBand: inBand(el), r: R(el), val: Number(el.value)});
  const firstScreen = rangesAll.filter(el => inBand(el)).map(rangeInfo);
  const visibleRanges = rangesAll.filter(el => vis(el)).map(rangeInfo);
  const taps = [...pane.querySelectorAll('button, summary')].filter(vis).map(el => {
    const r = R(el); return {tag: el.tagName.toLowerCase(), cls: (el.className || '').toString().slice(0, 30), h: r.h, w: r.w,
      text: (el.textContent || '').trim().slice(0, 14)}; }).filter(t => t.h < 43.5 || t.w < 43.5);
  const hooks = {};
  for (const h of HOOKLIST) hooks[h] = !!pane.querySelector('[' + h + ']');
  const mc = document.querySelector('.modal:not([hidden]) [data-mclose]') || document.querySelector('.modal:not([hidden]) [data-close]');
  const nood = [...pane.querySelectorAll('[data-noodles] .ncard')].map(b => ({
    id: b.dataset.id, on: b.classList.contains('on'), locked: b.classList.contains('locked'), r: R(b),
    vis: vis(b), hit: hitSelf(b), text: (b.textContent || '').trim().slice(0, 40)
  }));
  const beats = ['blanch', 'stir', 'boil'].map(k => {
    const el = pane.querySelector('[data-beat-input="' + k + '"]');
    return el ? {k, vis: vis(el), r: R(el), val: Number(el.value)} : {k, missing: true};
  });
  const beatBody = pane.querySelector('[data-body="beat"]');
  const beatHint = pane.querySelector('.beatopenhint');
  const cols = [...pane.querySelectorAll('.rgrid > .rcol')].map(c => ({cls: (c.className || '').toString(), r: R(c), pos: getComputedStyle(c).position}));
  const br = body.getBoundingClientRect();
  return {
    pane: R(pane), body: {w: +br.width.toFixed(1), h: +br.height.toFixed(1)},
    cols,
    bodySH: body.scrollHeight, bodyCH: body.clientHeight,
    docSW: document.documentElement.scrollWidth, innerW: innerWidth,
    subs, panes, firstScreen, visibleRanges, taps, hooks,
    scorebig: info('[data-scorebig]'), grade: info('[data-grade]'), rneed: info('[data-rneed]'),
    rdims: info('[data-rdims]'), rhead: txt('.rhead'), rheadscore: txt('[data-rheadscore]'),
    rheadgrade: txt('[data-rheadgrade]'), rline: info('[data-rline]'), pricev: txt('[data-pricev]'),
    noodlesum: txt('[data-noodlesum]'), nood, beats,
    beatBodyLen: beatBody ? (beatBody.textContent || '').trim().length : -1,
    beatHint: beatHint ? (beatHint.textContent || '').trim() : null,
    beatOpen: (() => { const f = pane.querySelector('[data-beatfold]'); return f ? f.open : null; })(),
    beatOpenVis: (() => { const b = pane.querySelector('.beatopen'); return b ? vis(b) : null; })(),
    mclose: mc ? {r: R(mc), hit: hitSelf(mc), vis: vis(mc)} : null
  };
}"""

# MEASURE_JS 里 HOOKLIST 由调用方注入
MEASURE_JS = MEASURE_JS.replace("HOOKLIST", json.dumps(HOOKS, ensure_ascii=False))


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


def sub_click(pg, sub, wait=350):
    return pg.evaluate(
        "(s) => { const b = document.querySelector('[data-recipe-sub=\"' + s + '\"]'); if (!b) return false; b.click(); return true; }", sub) \
        and (pg.wait_for_timeout(wait) or True)


def measure(pg):
    return pg.evaluate(MEASURE_JS)


def record_shot(pg, key, name):
    pg.screenshot(path=str(EVID / ("%s-%s.png" % (key, name))))


# ── 消融注入（运行时，不改源码文件）────────────────────────────────
MUTATE_ONE_CSS = (
    ".pane[data-pane='recipe'] .rsubp{display:block !important;}"
    ".pane[data-pane='recipe'] .rsubp[hidden]{display:block !important;}"
)
MUTATE_SLIDERS_CSS = (
    ".pane[data-pane='recipe'] details.rmore2 > .sliders{display:block !important;}"
    ".pane[data-pane='recipe'] details.rmore2{display:block !important;}"
)


def apply_mutate(pg, mutate):
    if mutate == "one":
        pg.add_style_tag(content=MUTATE_ONE_CSS)
        pg.wait_for_timeout(150)
    elif mutate == "sliders":
        pg.evaluate("() => { const d = document.querySelector('.pane[data-pane=\"recipe\"] details.rmore2'); if (d) d.open = true; }")
        pg.add_style_tag(content=MUTATE_SLIDERS_CSS)
        pg.wait_for_timeout(200)


def judge_mobile(key, m, d):
    """d: 本次 viewport 的读数袋子（drag 等）。"""
    out = {}
    # a. 四子页签
    subs = m.get("subs") or []
    labels = [s["text"] for s in subs]
    a_ok = (len(subs) == 4 and labels == ["调味", "火候", "粉型", "售价"] and
            all(s["vis"] and s["hit"] and s["r"]["h"] >= 43.5 and s["r"]["w"] >= 43.5 for s in subs) and
            all(s["r"]["x"] >= -1 and s["r"]["r"] <= m["innerW"] + 1 for s in subs) and
            len({round(s["r"]["y"]) for s in subs}) == 1 and
            subs[0]["on"] and subs[0]["aria"] == "true" and
            all((not s["on"]) and s["aria"] == "false" for s in subs[1:]) and
            all(s["role"] == "tab" for s in subs))
    out["tabs4"] = {"ok": a_ok, "labels": labels, "subs": subs}
    check(f"tabs4:{key}", a_ok, "4 枚一排 %s · 高 %s · 命中 %s" % (
        labels, [s["r"]["h"] for s in subs], [s["hit"] for s in subs]))

    # b. 默认页高度 ≤1.5 屏 + 首屏滑杆 ≤3
    ratio = (m["bodySH"] / m["bodyCH"]) if m.get("bodyCH") else 99
    b_ok = ratio <= 1.5
    out["default_height"] = {"ok": b_ok, "sh": m.get("bodySH"), "ch": m.get("bodyCH"), "ratio": round(ratio, 3)}
    check(f"default_height:{key}", b_ok, "modalbody sh/ch = %s/%s = %.2f（≤1.5）" % (m.get("bodySH"), m.get("bodyCH"), ratio))

    fs = [r["id"] for r in (m.get("firstScreen") or [])]
    c1_ok = len(fs) <= 3 and len(fs) >= 1 and ("soup:0" in fs)
    out["default_sliders"] = {"ok": c1_ok, "firstScreen": fs}
    check(f"default_sliders:{key}", c1_ok, "首屏可见可拖滑杆 %d 条：%s" % (len(fs), fs))

    # c. 调味摘要
    sb, gr, rn, rd = m.get("scorebig") or {}, m.get("grade") or {}, m.get("rneed") or {}, m.get("rdims") or {}
    rd_text = rd.get("text") or ""
    c_ok = (bool(sb.get("text")) and sb.get("text") != "--" and sb.get("inBand") and sb.get("hit") and
            gr.get("text") == "B" and gr.get("inBand") and rn.get("inBand") and
            ("分到 70" in (rn.get("text") or "") or "已达标" in (rn.get("text") or "")) and
            rd.get("inBand") and rd_text.count("·") == 3 and all(k in rd_text for k in ("汤", "粉", "魅", "门店")))
    out["taste_summary"] = {"ok": c_ok, "scorebig": sb.get("text"), "grade": gr.get("text"),
                            "rneed": rn.get("text"), "rdims": rd_text}
    check(f"taste_summary:{key}", c_ok, "大分数 %s · 等级 %s · %s · %s" % (sb.get("text"), gr.get("text"), rn.get("text"), rd_text))

    # i. 顶部摘要 + 关闭按钮 + 黄底大块不在默认页
    rh = m.get("rhead") or ""
    mc = m.get("mclose") or {}
    i_ok = (("老友粉" in rh) and str(sb.get("text") or "") in rh and "B" in rh and
            bool(mc.get("vis")) and mc.get("hit") and (mc.get("r") or {}).get("w", 0) >= 43.5 and (mc.get("r") or {}).get("h", 0) >= 43.5 and
            m.get("beatOpenVis") is False)
    out["head_close"] = {"ok": i_ok, "rhead": rh, "mclose": mc, "beatOpenVisOnTaste": m.get("beatOpenVis")}
    check(f"head_close:{key}", i_ok, "rhead=%r · mclose=%s · 默认页黄底大块可见=%s" % (rh, mc.get("r"), m.get("beatOpenVis")))

    # g. 渲染钩子齐全
    hk = m.get("hooks") or {}
    missing = [h for h in HOOKS if not hk.get(h)]
    out["hooks"] = {"ok": not missing, "missing": missing}
    check(f"hooks:{key}", not missing, "钩子 %d/%d 在 DOM%s" % (len(HOOKS) - len(missing), len(HOOKS), (" · 缺 " + str(missing)) if missing else ""))

    # k. 无横向溢出 + 无 pageerror
    ov_ok = m["docSW"] <= m["innerW"] + 1
    pe = d.get("pageerrors", [])
    k_ok = ov_ok and not pe
    out["no_overflow"] = {"ok": k_ok, "docSW": m["docSW"], "innerW": m["innerW"], "pageerrors": pe}
    check(f"no_overflow:{key}", k_ok, "docSW %s ≤ innerW %s · pageerror %d%s" % (
        m["docSW"], m["innerW"], len(pe), (" 例 " + pe[0]) if pe else ""))
    return out


def viewport_run(browser, w, h, mobile, mutate, do_shots=True):
    kw = dict(IPHONE) if mobile else {}
    kw["viewport"] = {"width": w, "height": h}
    kw["screen"] = {"width": w, "height": h}
    ctx = browser.new_context(**kw)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    key = f"{w}x{h}"
    out = {"viewport": [w, h], "mobile": mobile}
    d = {}
    try:
        prep(pg)
        apply_mutate(pg, mutate)
        m = measure(pg)
        if m.get("error"):
            check(f"measure:{key}", False, m["error"])
            out["error"] = m["error"]
            ctx.close()
            return out
        out["m"] = m
        if do_shots and not mutate:
            record_shot(pg, key, "taste")
        if mobile:
            out["judge"] = judge_mobile(key, m, d)

            # e2. 「其余 N 参」折叠：点开 → 其余 5 条 soup 滑杆可见
            if not mutate:
                pg.evaluate("() => { const s = document.querySelector('.pane[data-pane=\"recipe\"] details[data-rfold=\"rest\"] > summary'); if (s) s.click(); }")
                pg.wait_for_timeout(250)
                rest = pg.evaluate("""() => {
                  const d = document.querySelector('.pane[data-pane="recipe"] details[data-rfold="rest"]');
                  const ids = ['soup:3','soup:4','soup:5','soup:6','soup:7'];
                  const vis = ids.map(i => { const el = document.querySelector('[data-param="' + i + '"]');
                    if (!el) return false; const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; });
                  return {open: d ? d.open : null, vis};
                }""")
                rf_ok = bool(rest["open"]) and all(rest["vis"])
                out["rest_fold"] = {"ok": rf_ok, **rest}
                check(f"rest_fold:{key}", rf_ok, "其余 5 参折叠 open=%s 可见=%s" % (rest["open"], rest["vis"]))
                pg.evaluate("() => { const d = document.querySelector('.pane[data-pane=\"recipe\"] details[data-rfold=\"rest\"]'); if (d) d.open = false; }")
                pg.wait_for_timeout(150)
            else:
                rf_ok = False

            # 改一条 soup:0（后面验证切页保留）
            soup_before = pg.evaluate("() => { const el = document.querySelector('[data-param=\"soup:0\"]'); return el ? Number(el.value) : null; }")
            if mutate == "sliders":
                # 消融：rest 折叠被打开 → 首屏/高度判据应变红（这里再量一次更新 b 读数）
                m2 = measure(pg)
                out["m_mut"] = m2
                ratio2 = (m2["bodySH"] / m2["bodyCH"]) if m2.get("bodyCH") else 99
                fs2 = [r["id"] for r in (m2.get("firstScreen") or [])]
                b2 = ratio2 <= 1.5 and len(fs2) <= 3
                check(f"default_height_mut:{key}", b2, "sliders 消融后 sh/ch=%s/%s=%.2f 首屏=%s" % (
                    m2.get("bodySH"), m2.get("bodyCH"), ratio2, fs2))
            ds = touch_drag(pg, ctx, '[data-param="soup:0"]', 0.90) if not mutate else {"ok": False}
            out["drag_soup"] = ds
            if not mutate:
                check(f"drag_soup:{key}", bool(ds.get("ok")), "soup:0 %s → %s" % (ds.get("before"), ds.get("after")))

            # d. 火候
            sub_click(pg, "heat")
            mh = measure(pg)
            out["m_heat"] = {k: mh.get(k) for k in ("panes", "beats", "beatBodyLen", "beatHint", "beatOpen", "beatOpenVis", "firstScreen")}
            pn = {p["sub"]: p for p in (mh.get("panes") or [])}
            beats = mh.get("beats") or []
            beats_ok = (len(beats) == 3 and all((not b.get("missing")) and b.get("vis") and b.get("r", {}).get("h", 0) >= 43.5 for b in beats))
            hint_ok = bool(mh.get("beatHint")) and ("爆炒" in (mh.get("beatHint") or ""))
            body_ok = (mh.get("beatBodyLen") or 0) > 20
            pane_ok = bool(pn.get("heat", {}).get("vis")) and not pn.get("taste", {}).get("vis")
            db = touch_drag(pg, ctx, '[data-beat-input="blanch"]', 0.86) if not mutate else {"ok": False}
            d_ok = beats_ok and hint_ok and body_ok and pane_ok and (bool(db.get("ok")) if not mutate else True) and (mh.get("beatOpen") is True)
            out["heat"] = {"ok": d_ok, "beats": beats, "hint": mh.get("beatHint"), "bodyLen": mh.get("beatBodyLen"),
                           "open": mh.get("beatOpen"), "pane": pn, "drag": db}
            check(f"heat_three:{key}", d_ok, "三拍 heights=%s · hint=%r · bodyLen=%s · beatfold open=%s · blanch %s→%s · heat可见=%s taste可见=%s" % (
                [b.get("r", {}).get("h") for b in beats], mh.get("beatHint"), mh.get("beatBodyLen"), mh.get("beatOpen"),
                db.get("before"), db.get("after"), pn.get("heat", {}).get("vis"), pn.get("taste", {}).get("vis")))
            if mutate == "one":
                # 消融：四页并显 → 默认高度 & 首屏滑杆计数判据变红（复用 judge 的 b 读数）
                pass
            if do_shots and not mutate:
                record_shot(pg, key, "heat")

            # e. 粉型
            sub_click(pg, "flour")
            # 新局只有「切粉」解锁 → 把累计客人数拉到解锁线（同一局的正常进度），否则「≥2 个选项可点」无从验证
            pg.evaluate("() => { const s = window.__laoyou.state; if (s) { s.totalCustomers = Math.max(Number(s.totalCustomers) || 0, 9999); window.__laoyou.refresh(); } }")
            pg.wait_for_timeout(350)
            mf = measure(pg)
            pn = {p["sub"]: p for p in (mf.get("panes") or [])}
            vis_ranges = [r for r in (mf.get("visibleRanges") or []) if r["vis"]]
            nood = [n for n in (mf.get("nood") or []) if n["vis"]]
            unlocked = [n for n in nood if not n["locked"]]
            e_ok = (len(vis_ranges) == 0 and len(nood) >= 2 and len(unlocked) >= 2 and
                    all(n["r"]["h"] >= 43.5 and n["hit"] for n in nood) and
                    sum(1 for n in nood if n["on"]) == 1 and bool(mf.get("noodlesum")) and
                    bool(pn.get("flour", {}).get("vis")) and not pn.get("taste", {}).get("vis"))
            # 点一个未选中的可点粉型 → 选中高亮跟着走
            tgt = next((n for n in unlocked if not n["on"]), None)
            tea = None
            if tgt:
                pg.evaluate("(id) => { const b = document.querySelector('[data-noodles] .ncard[data-id=\"' + id + '\"]'); if (b) b.click(); }", tgt["id"])
                pg.wait_for_timeout(350)
                tea = pg.evaluate("""() => { const on = [...document.querySelectorAll('[data-noodles] .ncard.on')].map(b => b.dataset.id);
                  const sum = (document.querySelector('[data-noodlesum]') || {}).textContent || '';
                  return {on, sum: sum.trim()}; }""")
            e2_ok = e_ok and (tea is not None and tea["on"] == [tgt["id"]] and bool(tea["sum"]))
            out["flour"] = {"ok": e2_ok, "visRanges": vis_ranges, "nood": nood, "sum": mf.get("noodlesum"),
                            "clicked": tgt and tgt["id"], "after": tea, "pane": pn}
            check(f"flour_list:{key}", e2_ok, "可见 range %d（应 0）· 粉卡 %d 张（高 ≥44 命中）· 选中后 %s · 一句说明=%r" % (
                len(vis_ranges), len(nood), tea and tea["on"], mf.get("noodlesum")))
            if do_shots and not mutate:
                record_shot(pg, key, "flour")

            # f. 售价
            sub_click(pg, "price")
            mp = measure(pg)
            pn = {p["sub"]: p for p in (mp.get("panes") or [])}
            price_vis = [r for r in (mp.get("visibleRanges") or []) if r["id"] == "price"]
            pv_before = mp.get("pricev")
            rl = mp.get("rline") or {}
            dp = touch_drag(pg, ctx, "[data-price]", 0.475) if not mutate else {"ok": False}
            pv_after = pg.evaluate("() => (document.querySelector('[data-pricev]') || {}).textContent || ''")
            price_val = pg.evaluate("() => { const el = document.querySelector('[data-price]'); return el ? Number(el.value) : null; }")
            rl_txt = (rl.get("text") or "")
            f_ok = (bool(price_vis) and (bool(dp.get("ok")) if not mutate else True) and pv_after != pv_before and
                    pv_after == ("¥%s" % price_val) and
                    all(k in rl_txt for k in ("成本 ¥", "毛利 ¥", "参考价 ¥")) and rl.get("vis") and
                    bool(pn.get("price", {}).get("vis")) and not pn.get("taste", {}).get("vis"))
            out["price"] = {"ok": f_ok, "priceVis": price_vis, "pvBefore": pv_before, "pvAfter": pv_after,
                            "val": price_val, "rline": rl_txt, "drag": dp, "pane": pn}
            check(f"price_drag:{key}", f_ok, "售价 %s→%s（val=%s）· %s · 可拖 %s" % (pv_before, pv_after, price_val, rl_txt, dp.get("ok")))
            if do_shots and not mutate:
                record_shot(pg, key, "price")

            # h. 切回调味：滑杆值保留 + 子页签选中态跟着走
            sub_click(pg, "taste")
            mt = measure(pg)
            pn = {p["sub"]: p for p in (mt.get("panes") or [])}
            soup_after = pg.evaluate("() => { const el = document.querySelector('[data-param=\"soup:0\"]'); return el ? Number(el.value) : null; }")
            price_after = pg.evaluate("() => { const el = document.querySelector('[data-price]'); return el ? Number(el.value) : null; }")
            on = [s["sub"] for s in (mt.get("subs") or []) if s["on"]]
            h_ok = (on == ["taste"] and pn.get("taste", {}).get("vis") and not pn.get("heat", {}).get("vis") and
                    not pn.get("price", {}).get("vis") and
                    (mutate or (soup_after == ds.get("after") and price_after == price_val)))
            out["switch_keeps"] = {"ok": h_ok, "on": on, "soupBefore": soup_before, "soupAfter": soup_after,
                                   "soupDragAfter": ds.get("after"), "priceAfter": price_after, "priceDragged": price_val,
                                   "pane": pn}
            check(f"switch_keeps:{key}", h_ok, "选中 %s · soup:0=%s（拖后 %s）· price=%s（拖后 %s）· taste可见=%s" % (
                on, soup_after, ds.get("after"), price_after, price_val, pn.get("taste", {}).get("vis")))

        else:
            pn = m.get("panes") or []
            out["desktop"] = {"subs": m.get("subs"), "panes": pn, "pane": m.get("pane")}
            ds_ok = (len(m.get("subs") or []) == 0 and len(pn) == 0)
            out["desktop_no_subs"] = {"ok": ds_ok}
            check("desktop_no_subs", ds_ok, "桌面版无 4 子页签（subs=%d · panes=%d）" % (len(m.get("subs") or []), len(pn)))
            cols = m.get("cols") or []
            col = next((c for c in cols if "narrow" not in c["cls"]), None)
            nar = next((c for c in cols if "narrow" in c["cls"]), None)
            diffs = []
            for nm, got, want in [("rcol", col and col["r"], DESKTOP_BASE["rcol"]),
                                  ("narrow", nar and nar["r"], DESKTOP_BASE["narrow"]),
                                  ("pane", m.get("pane"), DESKTOP_BASE["pane"])]:
                if not got:
                    diffs.append("%s:missing" % nm)
                    continue
                for a in ("x", "y", "w", "h"):
                    if abs(got[a] - want[a]) > 2:
                        diffs.append("%s.%s %.1f≠%.1f" % (nm, a, got[a], want[a]))
            side = bool(col and nar and nar["r"]["x"] >= col["r"]["r"] - 2 and abs(nar["r"]["y"] - col["r"]["y"]) <= 2)
            dsm_ok = not diffs and side
            out["desktop_same"] = {"ok": dsm_ok, "diffs": diffs, "sideBySide": side,
                                   "rcol": col and col["r"], "narrow": nar and nar["r"], "pane": m.get("pane")}
            check("desktop_same", dsm_ok, ("并排✓ " if side else "并排✗ ") + ("; ".join(diffs) or "rcol/narrow/pane rect ±2px 一致（DESKTOP_BASE）"))
            if do_shots and not mutate:
                record_shot(pg, key, "desktop")

    finally:
        d["pageerrors"] = errs
        if mobile and "judge" in out:
            # pageerror 已在 judge 内读过 errs? 用最终 errs 重判 no_overflow 里的 pageerrors
            j = out["judge"].get("no_overflow")
            if j is not None and errs and j.get("ok"):
                j["ok"] = False
                j["pageerrors"] = errs
                ROWS.append({"name": f"pageerrors:{key}", "ok": False, "detail": "; ".join(errs)[:200]})
        ctx.close()
    return out


def source_checks():
    rec = read("game/src/ui/panels/recipe.ts")
    css = read("game/src/ui/panels-mobile.css")
    pnl = read("game/src/ui/panels.ts")
    sh = read("game/src/ui/panels/shared.ts")

    a = all(('data-recipe-sub="%s"' % s) in rec for s in ("taste", "heat", "flour", "price"))
    check("src_tabs4", a, "四子页签钩子 taste/heat/flour/price")

    b = rec.count("data-rsubpane=") == 4 and rec.count('role="tabpanel" hidden') == 3
    check("src_panes_hidden", b, "4 个 [data-rsubpane]，后 3 个 hidden")

    c = ('sliderRows("soup", SOUP_DEFS.slice(0, 3))' in rec and
         'sliderRows("soup", SOUP_DEFS.slice(3), 3)' in rec and "start = 0" in sh)
    check("src_sliders_3_plus_5", c, "调味页 3 条 + 其余 5 条折叠（start=3 偏移）")

    d = ('data-beatfold open' in rec and 'data-body="beat"' in rec and
         "data-sliders=\"soup\"" in rec and "data-sliders=\"noodle\"" in rec)
    check("src_beatfold_open_heat", d, "火候页 beatfold 默认展开 · beat/soup/noodle 钩子都在")

    e = ("showRecipeSub" in pnl and "data-recipe-sub" in pnl and "data-rsubpane" in pnl and
         "aria-selected" in pnl)
    check("src_sub_switch", e, "panels.ts 子页签切换（.on / aria-selected / hidden / 回顶）")

    # 桌面模板逐字未动：比 main 的 recipeDesktopHtml 函数体
    old = subprocess.run(["git", "show", "main:game/src/ui/panels/recipe.ts"], cwd=str(ROOT),
                         capture_output=True, text=True, encoding="utf-8").stdout

    def dsh(src):
        i = src.find("export function recipeDesktopHtml")
        if i < 0:
            i = src.find("function recipeDesktopHtml")
        if i < 0:
            return ""
        j = src.find("function ", i + 20)
        return src[i:j]

    same = bool(dsh(old)) and dsh(old) == dsh(rec)
    check("src_desktop_untouched", same, "recipeDesktopHtml 与 main 逐字一致=%s" % same)

    g = (".rsub" in css and "var(--tap-floor" in css and "rmore2" in css and
         ".rhead" in css and ".rneed" in css)
    check("src_css", g, "panels-mobile.css 有 .rsub/.rhead/.rneed/rmore2 折叠与 tap-floor")


def main():
    global URL
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--mutate", default="", choices=["", "one", "sliders"])
    ap.add_argument("--only", default="")
    args = ap.parse_args()
    URL = args.url
    M.URL = URL

    if not (dev_guard.serves_source(URL, "panels-mobile.css", "/index.html", 30000) and
            dev_guard.serves_source(URL, "recipeMobileHtml", "/src/ui/panels/recipe.ts", 400000)):
        print("FAIL needs_dev_server · 该探针只认 dev（Vite 现编译源码）；preview 上 SKIP 不算通过", flush=True)
        return 2

    RESULT = {"url": URL, "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
              "needs_dev_server": True, "mutate": args.mutate or None, "viewports": {}, "checks": []}
    t0 = time.time()
    only = {int(x) for x in args.only.split(",") if x.strip()}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for (w, h) in MOBILES + [DESKTOP]:
            if only and w not in only:
                continue
            RESULT["viewports"][f"{w}x{h}"] = viewport_run(browser, w, h, w < 768, args.mutate)
        browser.close()
    if not only:
        source_checks()
    RESULT["checks"] = ROWS
    total = len(ROWS)
    passed = sum(1 for r in ROWS if r["ok"])
    fails = [r["name"] for r in ROWS if not r["ok"]]
    RESULT["summary"] = {"total": total, "pass": passed, "fail": fails}
    RESULT["elapsed"] = round(time.time() - t0, 1)

    suffix = ("_mutate-" + args.mutate) if args.mutate else ""
    out_path = EVID / ("mb79-probe%s.json" % suffix)
    out_path.write_text(json.dumps(RESULT, ensure_ascii=False, indent=1), encoding="utf-8")

    print("\nSUM %d/%d pass · mutate=%s · %.1fs → %s" % (passed, total, args.mutate or "-", time.time() - t0, out_path), flush=True)
    if args.mutate:
        red = "\n".join("FAIL %s  · %s" % (r["name"], r["detail"]) for r in ROWS if not r["ok"]) + \
              "\nSUM %d/%d pass\n" % (passed, total)
        (EVID / ("mutate-red-%s.txt" % args.mutate)).write_text(red, encoding="utf-8")
        return 1 if fails else 0
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
