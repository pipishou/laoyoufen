# -*- coding: utf-8 -*-
"""批 MB72′ · 宽屏档位量全七条探针（P1288/P1289/P1290/P1291/P1293/P1294/P1299）。

真界面（Chromium，dev 4251）；每项都落 PASS/FAIL 并写 JSON 到
game/data/evidence/mb72-2026-12-18/mb72_probe[_mutate-<name>].json。

跑法：
  python -X utf8 tools/gate/mb72_probe.py --url http://localhost:4251/
  python -X utf8 tools/gate/mb72_probe.py --url http://localhost:4251/ --mutate dayfoot
  python -X utf8 tools/gate/mb72_probe.py --url http://localhost:4251/ --mutate ttab
  python -X utf8 tools/gate/mb72_probe.py --url http://localhost:4251/ --mutate hint
  python -X utf8 tools/gate/mb72_probe.py --url http://localhost:4251/ --only 430,768

七条覆盖：
  A P1288 901–1023 宽（960×800 / 912×1368 / 1000×700）打烊单脚 + 面板头 .mtitle 一行 + 页签可点
  B P1289 大额现金 1 234 567 / 超长门路文案 在 430–900（+375/390/960/912/1000）不溢出、不压字
  C P1291 430–900 下 .dcashlab「现金」标签可见（≤420 仍视觉隐藏）、门路首列不挤坏按钮
  D P1293 768×1024 根字号 150% 驱动 --t-tab（真实按钮字号 17.33→26）；250% 真溢出并可横滑到末页签；
           `--t-tab:80px` 强证仍生效（mb69 依赖）
  E P1294 data-more-right 有可读提示（::after content「»」+ 读屏替代文本「右边还有页签：往右滑看全」，
           pointer-events:none，不压页签中心，不破 44 地板；1440 不溢出时无提示）
  F P1299 横屏两行头下 844×390 / 740×360 的 .modalbody 可视行数 ≥ 3（读数均 >10 行）
  G P1290 framediff 只覆盖 375/768/1440 三视口、不含 430–820 —— 写在文档、不越白名单改 framediff_probe.py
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
EVID = GAME / "data" / "evidence" / "mb72-2026-12-18"
EVID.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(HERE))

from playwright.sync_api import sync_playwright  # noqa: E402
import probe_watchdog  # noqa: E402
import dev_guard  # noqa: E402
import mobile_probe as M  # noqa: E402

URL = os.environ.get("PW_URL", "http://localhost:4251/")
needs_dev_server = True
probe_watchdog.arm("mb72")

IPHONE = dict(device_scale_factor=3, is_mobile=True, has_touch=True,
              user_agent=("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                          "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"))

# mb68 原 13 档 + P1288 新 3 档（901–1023 宽）
WIDTHS_NORMAL = [
    (320, 640), (375, 667), (390, 844), (393, 852), (430, 932), (480, 800),
    (540, 800), (600, 800), (667, 375), (768, 1024), (820, 1180), (900, 900), (960, 800),
    (912, 1368), (1000, 700), (1024, 768), (1440, 900),
]
GRID_TIER = [430, 480, 540, 600, 768, 820, 900]
WIDE_TIER = [(960, 800), (912, 1368), (1000, 700)]
LONG = "门路 3/3 · 中山路夜市酸笋老铺·阿强记批发 / 人民公园后门水产档口 / 水街黄阿婆米酒坊"
BIG = 1234567

MUTATE_CSS = {
    # 回退 P1289/P1291 的覆盖：首列回到 max-content 1fr auto auto、dslots 回到 nowrap
    "dayfoot": (
        ".dayfoot{grid-template-columns:max-content 1fr auto auto !important;}"
        ".dayfoot .dcash{white-space:nowrap !important;}"
        ".dayfoot .dslots{white-space:nowrap !important;overflow-wrap:normal !important;flex:0 0 auto !important;}"
    ),
    # 回退 P1293：--t-tab 回到舞台像素（根字号不驱动）
    "ttab": "html{--t-tab: calc(13px / var(--stage-scale, 1)) !important;}",
    # 回退 P1294：把可读提示拿掉
    "hint": ".modalhd:has(.mtabs[data-more-right])::after{content:none !important;}",
}

ROWS = []


def check(name, cond, detail=""):
    ok = bool(cond)
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + (("  · " + detail) if detail else ""), flush=True)
    return ok


SYNTH = """(cash) => {
  const s = window.__laoyou.state;
  s.dayReport = Object.assign({}, s.dayReport || {}, {
    day: s.day, revenue: 30432, bowls: 120, lost: 18, cash: cash,
    items: [], notes: [], extras: [], hookLine: '', mainSlot: '',
    why: [], money: { change: 120 }, hint: '现金变化含熟客回礼与事件，不总等于营业额减料钱',
  });
  window.__laoyou.refresh();
}"""

MEASURE = r"""() => {
  const foot = document.querySelector('.dayfoot');
  if (!foot) return {error: 'no .dayfoot'};
  const R = (el) => { if (!el) return null; const r = el.getBoundingClientRect();
    return {x:+r.left.toFixed(1), y:+r.top.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1),
            r:+r.right.toFixed(1), b:+r.bottom.toFixed(1), sw: el.scrollWidth, cw: el.clientWidth}; };
  const cash = foot.querySelector('.dcash'), slots = foot.querySelector('.dslots'),
        lab = foot.querySelector('.dcashlab'), next = foot.querySelector('[data-day-next]'),
        quiet = foot.querySelector('.daybtn.quiet');
  const lcs = lab ? getComputedStyle(lab) : null;
  const lr = lab ? lab.getBoundingClientRect() : null;
  return {
    vw: innerWidth, vh: innerHeight, disp: getComputedStyle(foot).display,
    gtc: getComputedStyle(foot).gridTemplateColumns,
    foot: R(foot), cash: R(cash), slots: R(slots), quiet: R(quiet), next: R(next),
    lab: lab ? {x:+lr.left.toFixed(1), y:+lr.top.toFixed(1), w:+lr.width.toFixed(1), h:+lr.height.toFixed(1),
                pos: lcs.position, clip: lcs.clip, text: lab.textContent.trim()} : null,
    slotsWS: slots ? getComputedStyle(slots).whiteSpace : null,
    texts: { cash: cash ? cash.textContent.trim() : null, slots: slots ? slots.textContent.trim() : null },
  };
}"""


def ox(a, b):
    return min(a["r"], b["r"]) - max(a["x"], b["x"])


def oy(a, b):
    return min(a["b"], b["b"]) - max(a["y"], b["y"])


def judge(d):
    """单宽几何判据：四件都在脚框内、无内部溢出、两两不重叠（2D 交叠 ≤2px）。"""
    if not d or d.get("error"):
        return {"ok": False, "error": (d or {}).get("error", "no data")}
    f, c, s, q, n = d["foot"], d["cash"], d["slots"], d["quiet"], d["next"]
    if not (c and s and q and n):
        return {"ok": False, "error": "四件没找齐"}
    if f["w"] < 10 or f["h"] < 10 or min(c["w"], s["w"], q["w"], n["w"]) < 4:
        return {"ok": False, "error": f"取景为 0（dayreport 还没画）：foot={f['w']}x{f['h']}"}
    eps = 0.5
    inside = {k: (v["x"] >= f["x"] - eps and v["r"] <= f["r"] + eps and
                  v["y"] >= f["y"] - eps and v["b"] <= f["b"] + eps)
              for k, v in dict(cash=c, slots=s, quiet=q, next=n).items()}
    inner_ok = {k: v["sw"] <= v["cw"] + 1 for k, v in dict(cash=c, slots=s, quiet=q, next=n).items()}
    foot_ok = f["sw"] <= f["cw"] + 1
    pairs = [("cash", c, "slots", s), ("slots", s, "quiet", q), ("slots", s, "next", n),
             ("cash", c, "quiet", q), ("cash", c, "next", n), ("quiet", q, "next", n)]
    overlaps = []
    for na, a, nb, b in pairs:
        if ox(a, b) > 2 and oy(a, b) > 2:
            overlaps.append(f"{na}×{nb} {ox(a, b):.1f}×{oy(a, b):.1f}")
    ok = all(inside.values()) and all(inner_ok.values()) and foot_ok and not overlaps
    return {"ok": ok, "inside": inside, "inner_ok": inner_ok, "foot_ok": foot_ok,
            "overlaps": overlaps, "foot_h": f["h"], "gtc": d.get("gtc")}


PANEL_JS = r"""() => {
  const hd = document.querySelector('.modal:not([hidden]) .modalhd') || document.querySelector('.modalhd');
  const strip = hd ? hd.querySelector('.mtabs') : null;
  const title = hd ? hd.querySelector('.mtitle') : null;
  const body = document.querySelector('.modal:not([hidden]) .modalbody') || document.querySelector('.modalbody');
  const V = (n) => Math.round(n * 10) / 10;
  const R = (el) => { if (!el) return null; const r = el.getBoundingClientRect(); return {x: V(r.left), y: V(r.top), w: V(r.width), h: V(r.height), r: V(r.right), b: V(r.bottom)}; };
  const af = hd ? getComputedStyle(hd, '::after') : null;
  const btns = strip ? Array.from(strip.querySelectorAll('button')) : [];
  const hit = (el) => { const r = el.getBoundingClientRect(); const e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !!e && (e === el || el.contains(e)); };
  const lines = (el) => {
    if (!el) return 0;
    const seen = new Set();
    const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let n;
    while ((n = w.nextNode())) {
      if (!n.textContent.trim()) continue;
      const rg = document.createRange(); rg.selectNodeContents(n);
      for (const rc of rg.getClientRects()) if (rc.width > 1 && rc.height > 1) seen.add(Math.round(rc.top * 2));
    }
    return seen.size;
  };
  const br = body ? body.getBoundingClientRect() : null;
  let visLines = 0;
  if (body && br) {
    const seen = new Set();
    const w = document.createTreeWalker(body, NodeFilter.SHOW_TEXT);
    let n;
    while ((n = w.nextNode())) {
      if (!n.textContent.trim()) continue;
      const rg = document.createRange(); rg.selectNodeContents(n);
      for (const rc of rg.getClientRects()) {
        if (rc.width > 1 && rc.height > 1 && rc.top >= br.top - 1 && rc.bottom <= br.bottom + 1) seen.add(Math.round(rc.top));
      }
    }
    visLines = seen.size;
  }
  const hdR = hd ? hd.getBoundingClientRect() : null;
  let hintBox = null;
  if (hd && af && af.content && af.content !== 'none') {
    const w = parseFloat(af.width) || 0, h = parseFloat(af.height) || 0;
    const right = parseFloat(af.right) || 0, bottom = parseFloat(af.bottom) || 0;
    hintBox = {x: V(hdR.right - right - w), y: V(hdR.bottom - bottom - h), w: V(w), h: V(h), r: V(hdR.right - right), b: V(hdR.bottom - bottom)};
  }
  return {
    vw: innerWidth, vh: innerHeight,
    rootFont: parseFloat(getComputedStyle(document.documentElement).fontSize),
    tTabRaw: getComputedStyle(document.documentElement).getPropertyValue('--t-tab').trim(),
    btnFont: btns[0] ? parseFloat(getComputedStyle(btns[0]).fontSize) : null,
    hd: R(hd), title: title ? Object.assign(R(title), {lines: lines(title), fs: parseFloat(getComputedStyle(title).fontSize)}) : null,
    strip: strip ? Object.assign(R(strip), {sw: strip.scrollWidth, cw: strip.clientWidth, sl: V(strip.scrollLeft), moreRight: strip.hasAttribute('data-more-right')}) : null,
    hdPos: hd ? getComputedStyle(hd).position : null,
    af: af ? {content: af.content, pe: af.pointerEvents, display: af.display, right: af.right, bottom: af.bottom, fontSize: af.fontSize} : null,
    hintBox,
    tabs: btns.map(b => ({t: b.textContent.trim(), r: R(b), hit: hit(b)})),
    btns44: btns.length > 0 && btns.every(b => { const r = b.getBoundingClientRect(); return r.width >= 43.5 && r.height >= 43.5; }),
    body: body ? Object.assign(R(body), {ch: body.clientHeight, sh: body.scrollHeight}) : null,
    visLines,
  };
}"""

RESULT = {"url": URL, "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "needs_dev_server": True}


def prep(pg, mutate):
    M.boot(pg)
    M.enter_game(pg)
    if mutate in MUTATE_CSS:
        pg.add_style_tag(content=MUTATE_CSS[mutate])
        pg.wait_for_timeout(150)


def open_panel(pg):
    pg.evaluate("() => { const s = window.__laoyou.state; s.phase = 'prep'; window.__laoyou.refresh(); }")
    pg.wait_for_timeout(200)
    M.js_click(pg, '[data-tab="shop"]')
    pg.wait_for_timeout(400)
    pg.evaluate("() => { const b = document.querySelector('.modal:not([hidden]) [data-tab2=\"recipe\"]'); if (b) b.click(); }")
    pg.wait_for_timeout(500)


def ctx_for(browser, w, h, mobile=True):
    kw = dict(IPHONE) if mobile else {}
    kw["viewport"] = {"width": w, "height": h}
    kw["screen"] = {"width": w, "height": h}
    return browser.new_context(**kw)


def dayfoot_one(browser, w, h, mobile, mutate, want_cases=True):
    ctx = ctx_for(browser, w, h, mobile)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    out = {"viewport": [w, h], "cases": {}}
    try:
        prep(pg, mutate)
        pg.evaluate(SYNTH, 30551)
        pg.wait_for_timeout(250)
        p = pg.evaluate(MEASURE)
        out["cases"]["default"] = {"m": p, "j": judge(p)}
        if want_cases:
            for name, cash, longslot in [("big", BIG, False), ("long", 30551, True), ("biglong", BIG, True)]:
                pg.evaluate(SYNTH, cash)
                pg.wait_for_timeout(150)
                if longslot:
                    pg.evaluate("(t) => { document.querySelector('.dayfoot .dslots').textContent = t; }", LONG)
                    pg.wait_for_timeout(120)
                d = pg.evaluate(MEASURE)
                out["cases"][name] = {"m": d, "j": judge(d)}
    except Exception as e:  # noqa: BLE001
        out["error"] = f"{type(e).__name__}: {e}"
    out["pageerrors"] = errs
    ctx.close()
    return out


def panel_run(browser, w, h, mobile, mutate):
    ctx = ctx_for(browser, w, h, mobile)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    out = {}
    try:
        prep(pg, mutate)
        open_panel(pg)
        out["base"] = pg.evaluate(PANEL_JS)
        if w == 768 and h == 1024 and not mobile:
            pg.evaluate("() => { document.documentElement.style.fontSize='150%'; }")
            pg.wait_for_timeout(200)
            out["root150"] = pg.evaluate(PANEL_JS)
            pg.evaluate("() => { document.documentElement.style.fontSize='250%'; }")
            pg.wait_for_timeout(200)
            out["root250"] = pg.evaluate(PANEL_JS)
            pg.evaluate("() => { const st=document.querySelector('.mtabs'); if (st) st.scrollLeft = st.scrollWidth; }")
            pg.wait_for_timeout(200)
            out["root250_end"] = pg.evaluate(PANEL_JS)
            pg.evaluate("() => { document.documentElement.style.fontSize=''; }")
            pg.wait_for_timeout(200)
            pg.evaluate("() => { document.documentElement.style.setProperty('--t-tab','80px'); }")
            pg.wait_for_timeout(200)
            out["tTab80"] = pg.evaluate(PANEL_JS)
            pg.evaluate("() => { document.documentElement.style.removeProperty('--t-tab'); }")
            pg.wait_for_timeout(150)
        if w in (960, 912) and not mobile:
            # 面板头一行 + 页签可点（P1288）
            pg.evaluate("() => { const st=document.querySelector('.mtabs'); if (st) st.scrollLeft = st.scrollWidth; }")
            pg.wait_for_timeout(200)
            out["end"] = pg.evaluate(PANEL_JS)
    except Exception as e:  # noqa: BLE001
        out["error"] = f"{type(e).__name__}: {e}"
    out["pageerrors"] = errs
    ctx.close()
    return out


def main():
    global URL
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--mutate", default=None, choices=sorted(MUTATE_CSS))
    ap.add_argument("--only", default="", help="只跑某几个宽度（如 430,768,960）")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    URL = args.url
    M.URL = URL

    # dev 守卫（needs_dev_server）
    if needs_dev_server:
        if not dev_guard.serves_source(URL, "minmax(0, 1fr)", "/src/ui/hud.css", 400000):
            print("SKIP/FAIL dev guard: /src/ui/hud.css 不是源码（preview 构建产物）→ 本探针只在 dev 上有意义")
            return 3
        if not dev_guard.serves_source(URL, "--t-tab: min(2.5rem", "/src/ui/hud.responsive.css", 400000):
            print("SKIP/FAIL dev guard: /src/ui/hud.responsive.css 缺 --t-tab rem token")
            return 3

    only = {int(x) for x in args.only.split(",") if x.strip()}
    t0 = time.time()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()

        # ── A/B 打烊单脚：16 档 normal + 大额/长门路 ──
        foot = {}
        for (w, h) in WIDTHS_NORMAL:
            if only and w not in only:
                continue
            mobile = w <= 901
            foot[f"{w}x{h}"] = dayfoot_one(browser, w, h, mobile, args.mutate, want_cases=(w <= 901 or w in (960, 912, 1000)))
        RESULT["dayfoot"] = foot
        normal_bad = [k for k, v in foot.items() if not v["cases"]["default"]["j"].get("ok")]
        check("a_normal_16宽不溢出不压字", not normal_bad,
              f"{len(foot) - len(normal_bad)}/{len(foot)} ok; 红: {normal_bad}")
        wide_bad = []
        for (w, h) in WIDE_TIER:
            k = f"{w}x{h}"
            if k in foot:
                for c in ("default", "big", "long", "biglong"):
                    if not foot[k]["cases"][c]["j"].get("ok"):
                        wide_bad.append(f"{k}/{c}")
        check("a_p1288_901_1023宽三档打烊单脚全ok", not wide_bad, f"红: {wide_bad}")
        # 面板头一行 + 页签可点（960/912）
        head_ok = []
        for (w, h) in [(960, 800), (912, 1368)]:
            if only and w not in only:
                continue
            p = panel_run(browser, w, h, False, args.mutate)
            RESULT.setdefault("wide_panel", {})[f"{w}x{h}"] = p
            e = p.get("end") or p.get("base") or {}
            t = e.get("title") or {}
            st = e.get("strip") or {}
            tabs = e.get("tabs") or []
            head_ok.append(bool(t) and t.get("lines", 9) == 1 and st.get("w", 0) > 0 and
                           all(x["hit"] for x in tabs) and tabs and tabs[-1]["t"] == "账本")
        if head_ok:
            check("a_p1288_960_912面板头一行且末页签可点", all(head_ok), f"960/912: {head_ok}")

        # ── B P1289 大额现金 1234567 + 超长门路 430–900 网格档 ──
        def tier_ok(widths, case_names):
            bad = []
            for w in widths:
                k = next((kk for kk in foot if kk.startswith(f"{w}x")), None)
                if not k:
                    continue
                for c in case_names:
                    j = foot[k]["cases"].get(c, {}).get("j", {})
                    if not j.get("ok"):
                        bad.append(f"{k}/{c}: {j.get('error') or j.get('overlaps') or j.get('inside')}")
            return bad
        bad_big = tier_ok(GRID_TIER, ["big", "biglong"])
        check("b_p1289_430_900大额现金1234567不溢出", not bad_big, f"红: {bad_big}")
        bad_long = tier_ok(GRID_TIER, ["long", "biglong"])
        check("b_p1289_430_900超长门路不溢出", not bad_long, f"红: {bad_long}")
        bad_wide = [f"{w}x{h}/{c}" for (w, h) in WIDE_TIER for c in ("big", "long", "biglong")
                    if f"{w}x{h}" in foot and not foot[f"{w}x{h}"]["cases"][c]["j"].get("ok")]
        check("b_p1289_901_1023大额与长门路不溢出", not bad_wide, f"红: {bad_wide}")
        # 375/390 也要 no overflow（网格窄档）
        bad_narrow = tier_ok([375, 390], ["big", "long", "biglong"])
        check("b_p1289_375_390大额与长门路不溢出", not bad_narrow, f"红: {bad_narrow}")
        # 小字不被压（门路块不与按钮 2D 重叠 —— 已包含在 judge，另记读数）
        RESULT["long_slots"] = LONG

        # ── C P1291 标签可见性 430–900 vs ≤420 隐藏 ──
        lab_vis = {}
        for w in GRID_TIER + [375, 390]:
            k = next((kk for kk in foot if kk.startswith(f"{w}x")), None)
            if not k:
                continue
            lab = (foot[k]["cases"]["default"]["m"].get("lab") or {})
            lab_vis[w] = lab
        vis_bad = [w for w in GRID_TIER if w in lab_vis and not (
            lab_vis[w].get("pos") == "static" and lab_vis[w].get("w", 0) >= 10 and lab_vis[w].get("h", 0) >= 5 and
            "现金" in (lab_vis[w].get("text") or ""))]
        check("c_p1291_430_900现金标签可见", not vis_bad, f"红: {vis_bad}; 读数: { {w: (lab_vis[w].get('pos'), lab_vis[w].get('w')) for w in GRID_TIER if w in lab_vis} }")
        hid_bad = [w for w in (375, 390) if w in lab_vis and not (lab_vis[w].get("pos") == "absolute" and lab_vis[w].get("w", 99) <= 2)]
        check("c_p1291_375_390现金标签仍视觉隐藏", not hid_bad, f"红: {hid_bad}")
        RESULT["lab_vis"] = lab_vis
        # 首列不把按钮挤坏：430–900 大额+长门路时 quiet/next 宽 >= 44 且 inside（judge 的 inside 已覆盖）
        btn_ok = True
        btn_detail = []
        for w in GRID_TIER:
            k = next((kk for kk in foot if kk.startswith(f"{w}x")), None)
            if not k:
                continue
            m = foot[k]["cases"]["biglong"]["m"]
            q, n = m.get("quiet"), m.get("next")
            if not (q and n and q["w"] >= 44 and n["w"] >= 44 and q["h"] >= 43.5 and n["h"] >= 43.5):
                btn_ok = False
                btn_detail.append(f"{k}: quiet={q and (q['w'], q['h'])} next={n and (n['w'], n['h'])}")
        check("c_p1291_430_900按钮不被首列挤坏", btn_ok, "; ".join(btn_detail) or "quiet/next 均 ≥44×44 且 inside")

        # ── D/E/F 面板：根字号、提示、横屏行数 ──
        if not only or 768 in only:
            p768 = panel_run(browser, 768, 1024, False, args.mutate)
            RESULT["panel_768"] = p768
            b = p768.get("base", {})
            r15 = p768.get("root150", {})
            r25 = p768.get("root250", {})
            end = p768.get("root250_end", {})
            t80 = p768.get("tTab80", {})
            bf0, bf15 = b.get("btnFont") or 0, r15.get("btnFont") or 0
            check("d_p1293_768根字号150%驱动页签字号", bf0 > 0 and abs(bf15 / bf0 - 1.5) <= 0.06,
                  f"btnFont {bf0:.2f} → {bf15:.2f}（×{bf15 / bf0:.2f}）")
            st25 = r25.get("strip") or {}
            check("d_p1293_768根字号250%真溢出且data-more-right", bool(r25.get("strip", {}).get("moreRight")) and st25.get("sw", 0) > st25.get("cw", 0),
                  f"sw {st25.get('sw')} / cw {st25.get('cw')} moreRight={r25.get('strip', {}).get('moreRight')}")
            tabs_end = end.get("tabs") or []
            check("d_p1293_768根字号250%横滑可点末页签", bool(tabs_end) and tabs_end[-1].get("hit") is True,
                  f"末页签 {tabs_end[-1].get('t') if tabs_end else None} hit={tabs_end[-1].get('hit') if tabs_end else None} sl={(end.get('strip') or {}).get('sl')}")
            st80 = t80.get("strip") or {}
            check("d_p1293_--t-tab80px强证仍生效", bool(st80.get("moreRight")),
                  f"moreRight={st80.get('moreRight')} sw={st80.get('sw')} cw={st80.get('cw')}")
            RESULT["ttab_note"] = {"btnFont": bf0, "btnFont150": bf15, "btnFont250": r25.get("btnFont"), "tTabRaw": b.get("tTabRaw")}

        # E P1294 hint @ 375/390/430（手机）+ 1440 无溢出无提示
        hint_ctxs = [(375, 667, True), (390, 844, True), (430, 932, True), (1440, 900, False)]
        hint_res = {}
        for (w, h, mob) in hint_ctxs:
            if only and w not in only:
                continue
            pr = panel_run(browser, w, h, mob, args.mutate)
            hint_res[f"{w}x{h}"] = pr
            base = pr.get("base", {})
            af = base.get("af") or {}
            content = af.get("content") or ""
            strip = base.get("strip") or {}
            if w == 1440:
                check("e_p1294_1440无溢出无提示", strip.get("moreRight") is False and content == "none",
                      f"moreRight={strip.get('moreRight')} content={content}")
                continue
            hb = base.get("hintBox") or {}
            tabs = base.get("tabs") or []
            centers_in = [x["t"] for x in tabs if x.get("r") and hb and
                          (x["r"]["x"] + x["r"]["w"] / 2) >= hb["x"] and (x["r"]["x"] + x["r"]["w"] / 2) <= hb["r"] and
                          (x["r"]["y"] + x["r"]["h"] / 2) >= hb["y"] and (x["r"]["y"] + x["r"]["h"] / 2) <= hb["b"]]
            fade_zone = (strip.get("r", 0) - 22, strip.get("r", 0))
            ok = (('»' in content or '\\u00bb' in content) and '右边还有页签' in content and af.get("pe") == "none"
                  and base.get("hdPos") == "relative" and strip.get("moreRight") is True
                  and base.get("btns44") is True and hb.get("w", 99) <= 22
                  and hb.get("r", 0) <= strip.get("r", 0) + 4 and hb.get("x", 0) >= fade_zone[0] - 6
                  and not centers_in)
            check(f"e_p1294_{w}_{h}可读提示在右端淡出区不压字", ok,
                  f"content={content[:40]!r} pe={af.get('pe')} hintBox={hb} centroids_in={centers_in}")
        RESULT["hint"] = hint_res

        # F P1299 横屏正文可视行数
        for (w, h) in [(844, 390), (740, 360)]:
            if only and w not in only:
                continue
            pr = panel_run(browser, w, h, True, args.mutate)
            RESULT.setdefault("landscape", {})[f"{w}x{h}"] = pr
            base = pr.get("base", {})
            body = base.get("body") or {}
            check(f"f_p1299_{w}_{h}横屏正文可视行数>=3", (base.get("visLines") or 0) >= 3,
                  f"visLines={base.get('visLines')} body_h={body.get('h')} ch={body.get('ch')} sh={body.get('sh')}")

        browser.close()

    rv = RESULT.setdefault("checks", [])
    rv.extend(ROWS)
    RESULT["elapsed_s"] = round(time.time() - t0, 1)
    RESULT["summary"] = {"total": len(ROWS), "pass": sum(1 for r in ROWS if r["ok"]),
                         "fail": [r["name"] for r in ROWS if not r["ok"]]}
    out = args.out or str(EVID / ("mb72_probe" + (f"_mutate-{args.mutate}" if args.mutate else "") + ".json"))
    Path(out).write_text(json.dumps(RESULT, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nSUM {RESULT['summary']['pass']}/{RESULT['summary']['total']} pass · mutate={args.mutate} · "
          f"{RESULT['elapsed_s']}s → {out}")
    return 0 if not RESULT["summary"]["fail"] else 1


if __name__ == "__main__":
    sys.exit(main())
