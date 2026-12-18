# -*- coding: utf-8 -*-
"""批 MB64′（副窗3）· 手机浏览器适配的设备矩阵门（Playwright 真设备描述符 + 真视口）。

判据（每档设备 × 屏都跑一遍）：
  overflow        documentElement.scrollWidth - innerWidth <= 1（建店卡/经营主屏/店铺面板/打烊单/旋转/地址栏）
  stage_fits      #stage 的实际占位盒在视口内（允许 1px 取整余量）
  tap_floor       屏上可见可点元素 ≥ 44×28 屏幕 px（口径只认 tools/gate/tap_floor.py）
  input_font      屏上可见文本输入框（input 非 range/checkbox/radio/file + select + textarea）
                  的 computed font-size ≥ 16（iOS Safari 聚焦时 <16 会放大整页）
  rotate          iPhone 13 390×844 ↔ 844×390：data-stage 对（portrait/landscape）、无溢出、装得下
  addressbar      390×844 → 390×764（高度 −80 模拟地址栏占位）：仍无溢出、装得下、仍是 portrait
  playable        该档位内能开张（phase=open）并打开店铺面板（.modal:not([hidden]) .modalbody）
  pageerror       pageerror 0 条
  g_source        源码契约：arena.css 100vh 之后有 100dvh 兜底；mobile.css 有 text-size-adjust:100%
                  与输入框 16px 规则；index.html 在 stylesheet 之前 preload 字体并引用 mobile.css
  --mutate font   消融自证（只在 dev 跑）：把 mobile.css 的输入框字号改成 10px ⇒ input_font 必红
  z_tree_assert   建树断言（probe_tree）

默认设备（Playwright 描述符 + 真实屏幕视口）：
  iPhone SE (3rd gen) 375×667 · iPhone 13 390×844 · Pixel 7 412×915 · Galaxy S8 360×740 · iPad Mini 768×1024
  横屏两档：iPhone 13 844×390 · Galaxy S8 740×360

跑法：
  python -X utf8 tools/gate/mobile_probe.py --url http://localhost:4250/        # preview（默认）
  python -X utf8 tools/gate/mobile_probe.py --url http://localhost:4249/ --mutate font   # dev 消融
  python -X utf8 tools/gate/mobile_probe.py --slug mb71-mobile-2026-12-18      # 证据目录换新批
证据默认落 game/data/evidence/mobile-2026-12-18/（--slug / MOBILE_SLUG 可改；不覆盖旧批 2026-12-17）。
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
DEFAULT_SLUG = "mobile-2026-12-18"
EVID = GAME / "data" / "evidence" / DEFAULT_SLUG
sys.path.insert(0, str(HERE))

from playwright.sync_api import sync_playwright  # noqa: E402
import probe_watchdog  # noqa: E402
import probe_tree  # noqa: E402
import dev_guard  # noqa: E402
import tap_floor  # noqa: E402

URL = os.environ.get("PW_URL", "http://localhost:4250/")
MOBILE_CSS = GAME / "src" / "ui" / "mobile.css"
ARENA_CSS = GAME / "src" / "ui" / "arena.css"
INDEX_HTML = GAME / "index.html"

# (key, Playwright 描述符名, 视口宽, 视口高)
DEVICES = [
    ("iphone-se3", "iPhone SE (3rd gen)", 375, 667),
    ("iphone-13", "iPhone 13", 390, 844),
    ("iphone-13-safari", "iPhone 13", 390, 664),   # MB66′：真机 Safari 地址栏占位后的可视高度
    ("pixel-7", "Pixel 7", 412, 915),
    ("galaxy-s8", "Galaxy S8", 360, 740),
    ("ipad-mini", "iPad Mini", 768, 1024),
]
LANDSCAPES = [
    ("iphone-13-land", "iPhone 13", 844, 390),
    ("galaxy-s8-land", "Galaxy S8", 740, 360),
]

ROWS = []
DETAIL = {}
RUNTIME = {}
PAGE_ERRORS = []


def check(name, cond, detail=""):
    ok = bool(cond)
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + (("  · " + detail) if detail else ""), flush=True)
    return ok


def ctx_for(b, devices, dev_name, w, h, init_js=None):
    desc = dict(devices.get(dev_name, {}))
    desc.pop("default_browser_type", None)
    desc["viewport"] = {"width": w, "height": h}
    ctx = b.new_context(**desc)
    if init_js:
        ctx.add_init_script(init_js)
    return ctx


GEOM = r"""
() => {
  const de = document.documentElement;
  const stage = document.querySelector('#stage');
  const r = stage ? stage.getBoundingClientRect() : null;
  const vw = innerWidth, vh = innerHeight;
  const inputs = [];
  const sel = 'input:not([type="range"]):not([type="checkbox"]):not([type="radio"]):not([type="file"]):not([type="hidden"]):not([type="button"]):not([type="submit"]), select, textarea';
  for (const el of document.querySelectorAll(sel)) {
    const b = el.getBoundingClientRect();
    if (b.width < 1 || b.height < 1) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none') continue;
    if (el.closest('[hidden]')) continue;
    if (!(b.bottom > 0 && b.top < vh && b.right > 0 && b.left < vw)) continue;
    inputs.push({ id: el.id || '', cls: (el.className || '').toString().slice(0, 24),
                  fs: Math.round(parseFloat(cs.fontSize) * 100) / 100,
                  w: Math.round(b.width * 10) / 10, h: Math.round(b.height * 10) / 10 });
  }
  const st = window.__laoyou && window.__laoyou.state;
  return {
    vw, vh, sw: de.scrollWidth, cw: de.clientWidth, bodySW: document.body.scrollWidth,
    stageKind: de.dataset.stage || '', overflowX: de.scrollWidth - vw,
    stage: r ? { x: Math.round(r.left * 10) / 10, y: Math.round(r.top * 10) / 10,
                 right: Math.round(r.right * 10) / 10, bottom: Math.round(r.bottom * 10) / 10,
                 w: Math.round(r.width * 10) / 10, h: Math.round(r.height * 10) / 10 } : null,
    stageVisible: !!stage && r.width > 0 && r.height > 0,
    inputs, phase: st ? st.phase : null,
    dayReportVisible: !!document.querySelector('.modal.dayreport:not([hidden])'),
    panelOpen: !!document.querySelector('.modal:not([hidden]) .modalbody'),
  };
}
"""


def snap(pg):
    g = pg.evaluate(GEOM)
    g["taps"] = pg.evaluate(tap_floor.COLLECT)
    return g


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
        pg.wait_for_timeout(250)
    pg.wait_for_timeout(500)
    pg.wait_for_selector(".sitecard", timeout=25000)


def js_click(pg, sel):
    return pg.evaluate("(s) => { const el = document.querySelector(s); if (!el) return false; el.click(); return true; }", sel)


def enter_game(pg):
    js_click(pg, '[data-site="alley"]')
    pg.wait_for_timeout(250)
    js_click(pg, "[data-chips] .chip")
    pg.wait_for_timeout(250)
    pg.wait_for_function(
        "() => { const b = document.querySelector('[data-open]'); return !!b && !b.disabled; }", timeout=10000)
    js_click(pg, "[data-open]")
    pg.wait_for_function("() => !document.querySelector('.setup')", timeout=15000)
    pg.wait_for_timeout(500)
    js_click(pg, "[data-guide-skip]")
    pg.wait_for_timeout(300)


def stage_ok(g):
    s = g.get("stage")
    if not s or not g.get("stageVisible"):
        return False, "缺 #stage 或 0 尺寸"
    inside = (s["x"] >= -1 and s["y"] >= -1 and s["right"] <= g["vw"] + 1 and s["bottom"] <= g["vh"] + 1)
    return inside, "stage %sx%s @(%s,%s) 视口 %sx%s" % (s["w"], s["h"], s["x"], s["y"], g["vw"], g["vh"])


def judge_screens(key, screens):
    """把一套屏的 snap 汇总成 overflow / stage_fits / tap_floor / input_font 四条。"""
    ov = {k: g["overflowX"] for k, g in screens.items()}
    bad_ov = {k: v for k, v in ov.items() if v > 1}
    check("overflow:%s" % key, not bad_ov,
          "各屏 scrollWidth-innerWidth=%s（须 ≤1）" % ov)
    st_bad = {}
    for k, g in screens.items():
        ok, why = stage_ok(g)
        if not ok:
            st_bad[k] = why
    check("stage_fits:%s" % key, not st_bad,
          "各屏 #stage 占位在视口内" if not st_bad else "出界: %s" % st_bad)
    all_taps = []
    for g in screens.values():
        all_taps += g["taps"]
    bad_taps = tap_floor.violations(all_taps, touch=True)
    check("tap_floor:%s" % key, not bad_taps,
          "可见可点 %d 枚 · 不达标 %d%s" % (
              len(all_taps), len(bad_taps),
              (" · 例 %s" % (bad_taps[0],)) if bad_taps else ""))
    all_inputs = []
    for k, g in screens.items():
        for it in g["inputs"]:
            all_inputs.append(dict(it, screen=k))
    min_fs = min([it["fs"] for it in all_inputs]) if all_inputs else None
    bad_in = [it for it in all_inputs if it["fs"] < 16 - 0.01]
    check("input_font:%s" % key, min_fs is not None and not bad_in,
          "文本输入框 %d 个 · 最小字号 %s · 不达标 %d%s" % (
              len(all_inputs), min_fs, len(bad_in),
              (" · 例 %s" % (bad_in[0],)) if bad_in else ""))
    return {"overflow": ov, "stageBad": st_bad, "tapBad": bad_taps[:3], "inputs": all_inputs}


def run_device(b, devices, key, dev_name, w, h, do_rotate=False, do_addressbar=False):
    ctx = ctx_for(b, devices, dev_name, w, h)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: PAGE_ERRORS.append("%s %s" % (key, e)))
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    out = {"viewport": [w, h]}
    boot(pg)
    screens = {}
    # 1) 建店卡
    g = snap(pg)
    screens["setup"] = g
    pg.screenshot(path=str(EVID / ("setup-%s.png" % key)))

    # 2) 进店 → 经营主屏
    enter_game(pg)
    js_click(pg, "[data-openpill]")
    pg.wait_for_timeout(700)
    g = snap(pg)
    screens["hud"] = g
    pg.screenshot(path=str(EVID / ("hud-%s.png" % key)))

    # 3) 店铺面板
    js_click(pg, '[data-tab="shop"]')
    pg.wait_for_timeout(700)
    g = snap(pg)
    screens["shop"] = g
    panel_open = bool(g.get("panelOpen"))
    pg.screenshot(path=str(EVID / ("shop-%s.png" % key)))
    js_click(pg, ".modal:not([hidden]) [data-mclose]")
    pg.wait_for_timeout(300)

    # 4) 打烊单（合成状态，与 ios_probe 同一手法；只量版面）
    pg.evaluate(
        """() => { const s = window.__laoyou.state;
          s.dayReport = Object.assign({}, s.dayReport || {}, {
            day: s.day, revenue: 30432, bowls: 120, lost: 18, cash: 30551,
            items: [], notes: [], extras: [], hookLine: '', mainSlot: '',
            why: [], money: { change: 120 }, hint: '现金变化含熟客回礼与事件，不总等于营业额减料钱' });
          window.__laoyou.refresh(); }""")
    pg.wait_for_timeout(600)
    g = snap(pg)
    screens["dayreport"] = g
    day_ok = bool(g.get("dayReportVisible"))
    pg.screenshot(path=str(EVID / ("dayreport-%s.png" % key)))
    pg.evaluate("() => { const s = window.__laoyou.state; s.dayReport = null; window.__laoyou.refresh(); }")
    pg.wait_for_timeout(300)

    # 4b) MB66′ 三把尺：配方页 + 员工页签（可见重叠 · 命中不被遮 · 活动页签 · 触摸拖动）
    import mb66_probe as M66
    out["mb66"] = M66.run_panel_checks(pg, ctx, key, check)

    agg = judge_screens(key, screens)
    phase_open = screens["hud"].get("phase") == "open"
    check("playable:%s" % key, phase_open and panel_open and day_ok,
          "phase=%s · 店铺面板开=%s · 打烊单可见=%s" % (screens["hud"].get("phase"), panel_open, day_ok))
    check("pageerror:%s" % key, not errs, "pageerror %d 条 %s" % (len(errs), errs[:2]))
    out.update(agg)
    out["screens"] = {k: {"overflowX": v["overflowX"], "stageKind": v["stageKind"],
                          "stage": v["stage"], "inputs": v["inputs"]}
                      for k, v in screens.items()}
    RUNTIME[key] = out

    # 5) 旋转（同一设备：390×844 ↔ 844×390）
    if do_rotate:
        pg.set_viewport_size({"width": h, "height": w})
        pg.wait_for_timeout(800)
        g_land = snap(pg)
        ok_fit, why = stage_ok(g_land)
        check("rotate:%s" % key,
              g_land["stageKind"] == "landscape" and g_land["overflowX"] <= 1 and ok_fit,
              "→%dx%d stage=%s 溢出=%s %s" % (h, w, g_land["stageKind"], g_land["overflowX"], why))
        pg.screenshot(path=str(EVID / ("rotate-land-%s.png" % key)))
        pg.set_viewport_size({"width": w, "height": h})
        pg.wait_for_timeout(800)
        g_back = snap(pg)
        ok_fit2, why2 = stage_ok(g_back)
        check("rotate_back:%s" % key,
              g_back["stageKind"] == "portrait" and g_back["overflowX"] <= 1 and ok_fit2,
              "→%dx%d stage=%s 溢出=%s %s" % (w, h, g_back["stageKind"], g_back["overflowX"], why2))
        RUNTIME[key]["rotate"] = {"land": {"kind": g_land["stageKind"], "overflowX": g_land["overflowX"]},
                                  "back": {"kind": g_back["stageKind"], "overflowX": g_back["overflowX"]}}

    # 6) 地址栏收缩：高度 −80
    if do_addressbar:
        pg.set_viewport_size({"width": w, "height": h - 80})
        pg.wait_for_timeout(700)
        g = snap(pg)
        ok_fit, why = stage_ok(g)
        check("addressbar:%s" % key,
              g["stageKind"] == "portrait" and g["overflowX"] <= 1 and ok_fit,
              "高 %d→%d · stage=%s 溢出=%s %s" % (h, h - 80, g["stageKind"], g["overflowX"], why))
        pg.screenshot(path=str(EVID / ("addressbar-%s.png" % key)))
        RUNTIME[key]["addressbar"] = {"vh": g["vh"], "stageKind": g["stageKind"],
                                      "overflowX": g["overflowX"], "stage": g["stage"]}
        pg.set_viewport_size({"width": w, "height": h})
        pg.wait_for_timeout(300)

    ctx.close()
    return out


def source_checks():
    arena = ARENA_CSS.read_text(encoding="utf-8")
    mobile = MOBILE_CSS.read_text(encoding="utf-8") if MOBILE_CSS.exists() else ""
    html = INDEX_HTML.read_text(encoding="utf-8")
    a_vh = "max-height: calc(100vh - 32px);" in arena
    a_dvh = "max-height: calc(100dvh - 32px);" in arena and arena.find("max-height: calc(100dvh - 32px);") > arena.find("max-height: calc(100vh - 32px);")
    m_tsa = "-webkit-text-size-adjust: 100%" in mobile and "text-size-adjust: 100%" in mobile
    m_in = "font-size: max(16px," in mobile
    h_pre = html.find('rel="preload"') >= 0 and html.find('rel="preload"') < html.find('rel="stylesheet"')
    h_link = "mobile.css" in html
    check("g_source",
          a_vh and a_dvh and m_tsa and m_in and h_pre and h_link,
          "arena 100vh:%s 100dvh兜底:%s · mobile.css text-size-adjust:%s 输入框16:%s · preload 先于样式:%s 引用 mobile.css:%s"
          % (a_vh, a_dvh, m_tsa, m_in, h_pre, h_link))


def run_mutate_font(b, devices):
    plan = None
    if MOBILE_CSS.exists():
        text = MOBILE_CSS.read_text(encoding="utf-8")
        needle = "font-size: max(16px, var(--t-1, 16px));"
        if needle in text:
            plan = (text, text.replace(needle, "font-size: 10px; /* MB64 mutate */", 1))
    if plan is None:
        print("SKIP：mobile.css 里找不到要消融的输入框字号行", flush=True)
        return 0
    orig, mut = plan
    try:
        MOBILE_CSS.write_text(mut, encoding="utf-8")
        time.sleep(0.8)
        ctx = ctx_for(b, devices, "iPhone 13", 390, 844)
        pg = ctx.new_page()
        boot(pg)
        g = snap(pg)
        bad = [it for it in g["inputs"] if it["fs"] < 16 - 0.01]
        fs = [it["fs"] for it in g["inputs"]]
        ok_red = bool(bad)
        line = ("%s input_font:iphone-13 · 消融后（输入框字号 10px）建店屏输入框字号 %s → 不达标 %d 枚（<16 红，符合预期）"
                % ("FAIL" if ok_red else "PASS", fs, len(bad)))
        (EVID / "mutate-red-font.txt").write_text(line + "\n", encoding="utf-8")
        print(line, flush=True)
        print(("消融自证：font 红样成立" if ok_red else "消融自证：font 没红！"), flush=True)
        ctx.close()
        return 0 if ok_red else 1
    finally:
        MOBILE_CSS.write_text(orig, encoding="utf-8")


def main():
    global URL, EVID
    probe_watchdog.arm("mobile")
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--mutate", choices=["font", "overlap", "hide"], default=None)
    ap.add_argument("--only", default="", help="只跑某几档（逗号分隔 key）")
    ap.add_argument("--slug", default=os.environ.get("MOBILE_SLUG", DEFAULT_SLUG),
                    help="证据目录名（默认 MOBILE_SLUG 或 %s）" % DEFAULT_SLUG)
    args = ap.parse_args()
    URL = args.url
    slug = (args.slug or DEFAULT_SLUG).strip()
    if not slug or "/" in slug or "\\" in slug or ".." in slug:
        print("bad --slug: %r" % slug, flush=True)
        return 2
    EVID = GAME / "data" / "evidence" / slug
    EVID.mkdir(parents=True, exist_ok=True)
    only = [x.strip() for x in args.only.split(",") if x.strip()]
    print("URL", URL, "mutate=%s" % args.mutate, "evid=%s" % EVID.name, flush=True)

    with sync_playwright() as p:
        devices = p.devices
        b = p.chromium.launch()
        if args.mutate:
            if args.mutate in ("overlap", "hide"):
                import mb66_probe as M66
                mrows, red_ok = M66.run_mutate(b, devices, "iPhone 13", 390, 844, args.mutate, url=URL)
                ROWS.extend(mrows)
                print(("消融自证：%s 红样成立" if red_ok else "消融自证：%s 没红！") % args.mutate, flush=True)
                b.close()
                return 0 if red_ok else 1
            if not dev_guard.serves_source(URL, "text-size-adjust", "/src/ui/mobile.css", 30000):
                print("SKIP：服务的是构建产物（preview），消融要在 dev 上跑", flush=True)
                b.close()
                return 0
            rc = run_mutate_font(b, devices)
            b.close()
            return rc

        ctx = ctx_for(b, devices, "iPhone 13", 390, 844)
        pg = ctx.new_page()
        boot(pg)
        tree_ok, tree_why = probe_tree.check_tree(pg)
        check("z_tree_assert", tree_ok, tree_why)
        ctx.close()

        for key, dev, w, h in DEVICES:
            if only and key not in only:
                continue
            run_device(b, devices, key, dev, w, h,
                       do_rotate=(key == "iphone-13"),
                       do_addressbar=(key == "iphone-13"))
        for key, dev, w, h in LANDSCAPES:
            if only and key not in only:
                continue
            run_device(b, devices, key, dev, w, h)
        b.close()

    source_checks()
    ok_all = all(r["ok"] for r in ROWS)
    payload = {"url": URL, "ok": ok_all, "rows": ROWS, "runtime": RUNTIME, "pageErrors": PAGE_ERRORS}
    (EVID / "mobile-probe.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n%d/%d PASS  %s" % (sum(1 for r in ROWS if r["ok"]), len(ROWS), "" if ok_all else "—— 有红"), flush=True)
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
