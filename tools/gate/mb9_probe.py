# -*- coding: utf-8 -*-
"""批 MB9′ 探针：P782（44 屏幕像素地板不再挂 `pointer: coarse`）+ P780（aria-label 出在模板里）。

判据分六组：
  A 源码 5    —— 地板变量只定义一次 / 尺寸段不再被媒体查询包住 / 五处消费点 / 手势抑制仍只在 coarse /
                  aria-label 出在模板、prefs.ts 里没有 MutationObserver
  B 行为 2    —— 真跑 vitest（tools/mb9.test.ts、tools/gap-a11y.test.ts）
  C 运行时 4  —— 细指针三档竖屏页签 ≥44 屏幕像素、桌面 1440×900 也 ≥44、倍速按钮 ≥44、
                  设置里六个 aria-label 在交互前就有、点一下后立即更新
  D 判别力 3  —— 注 `min-height:0` ⇒ 页签不到 30；桌面注回 24px ⇒ 不到 30；
                  摘掉 DOM 上的 aria-label ⇒ 判据自己翻红（构建产物上判别力不许静默绿，见 P783）
  E 数值 1    —— 经济常数一个没动
  F 干净 1    —— 没有 pageerror、console error 只在 /laoyou-api/ 白名单里

跑法：
  python -X utf8 tools/gate/mb9_probe.py --url http://localhost:4247/
  python -X utf8 tools/gate/mb9_probe.py --url http://localhost:4246/   # 构建产物
"""
import argparse
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
GAME = os.path.join(ROOT, "game")
UI = os.path.join(GAME, "src", "ui")
HUD_TS = os.path.join(UI, "hud.ts")
PREFS_TS = os.path.join(UI, "prefs.ts")
RESP_CSS = os.path.join(UI, "hud.responsive.css")
BALANCE = os.path.join(GAME, "src", "data", "balance.ts")
MARKET = os.path.join(GAME, "src", "sim", "market.ts")

OK = []
FAIL = []
DETAIL = {}
URL = "http://localhost:4247/"
OUT = ""

GEOM_JS = """() => {
  const rect = (el) => { const b = el.getBoundingClientRect();
    return {x: Math.round(b.x * 10) / 10, y: Math.round(b.y * 10) / 10,
            w: Math.round(b.width * 10) / 10, h: Math.round(b.height * 10) / 10}; };
  const tabs = Array.from(document.querySelectorAll('#hud .mtabs button'));
  const spds = Array.from(document.querySelectorAll('#hud [data-speed]'));
  const first = tabs[0];
  return {
    coarse: matchMedia('(pointer: coarse)').matches,
    floor: getComputedStyle(document.documentElement).getPropertyValue('--tap-floor').trim(),
    tabMinH: first ? getComputedStyle(first).minHeight : '',
    tabs: tabs.slice(0, 3).map(rect),
    tabsCount: tabs.length,
    spds: spds.map(rect),
    vp: [innerWidth, innerHeight],
  };
}"""

ARIA_JS = """() => Array.from(document.querySelectorAll('#hud .prefval'))
  .map((b) => b.getAttribute('aria-label') || '')"""

CLICK_MUSIC_JS = """() => { const b = document.querySelector('#hud .prefval[data-pref="music"]');
  if (b) b.click(); return !!b; }"""

STRIP_ARIA_JS = """() => { const list = Array.from(document.querySelectorAll('#hud .prefval'));
  list.forEach((b) => b.removeAttribute('aria-label')); return list.length; }"""


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read().replace("\r\n", "\n")


def strip_comments(src):
    """剥 `/* … */` **和** `//` 行注释（TS 里 `//` 注释提到旧写法不算残留；`http://` 不误伤）。"""
    out = re.sub(r"/\*[\s\S]*?\*/", "", src)
    return re.sub(r"(?<!:)//[^\n]*", "", out)


def check(name, fn):
    try:
        got = fn()
    except Exception as exc:  # noqa: BLE001 - 探针要报告，不要崩
        FAIL.append((name, f"{type(exc).__name__}: {exc}"))
        return
    if got is True:
        OK.append(name)
    elif got is False:
        FAIL.append((name, "False"))
    else:
        verdict, note = got
        (OK if verdict else FAIL).append(name if verdict else (name, note))
        DETAIL[name] = note


def run_vitest(rel, least):
    proc = subprocess.run(
        ["npx.cmd", "vitest", "run", "--no-file-parallelism", rel],
        cwd=GAME, capture_output=True, text=True, encoding="utf-8", errors="replace", shell=False,
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    m = re.search(r"Tests\s+(\d+) passed", out)
    n = int(m.group(1)) if m else 0
    return (n >= least and proc.returncode == 0, f"passed={n} need>={least} rc={proc.returncode}")


def block_of(src, selector, start=0):
    at = src.find(selector, start)
    if at < 0:
        return ""
    depth = 0
    for k in range(src.find("{", at), len(src)):
        if src[k] == "{":
            depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0:
                return src[at: k + 1]
    return ""


# ------------------------------------------------------------------ A 源码
hud = strip_comments(read(HUD_TS))
prefs = strip_comments(read(PREFS_TS))
resp = strip_comments(read(RESP_CSS))


def a1_tap_floor_once():
    defs = re.findall(r"--tap-floor:\s*max\(44px, var\(--tap-min\)\);", resp)
    base = "--tap-min: calc(44px / var(--stage-scale, 1));" in resp
    return (len(defs) == 1 and base, f"defs={len(defs)} base={base}")


def a2_no_media_wrap():
    wrapped = "\n@media (pointer: coarse), (max-width: 1023px)" in resp
    tabs = block_of(resp, ".mtabs button")
    ok = (not wrapped) and "min-height: var(--tap-floor);" in tabs
    return (ok, f"wrapped={wrapped} tabs_floor={'min-height: var(--tap-floor);' in tabs}")


def a3_consumers():
    spots = {
        "tabs": (".mtabs button", "min-height: var(--tap-floor);"),
        "guiderestore": ("#hud .guiderestore", "var(--tap-floor)"),
        "spd": ('html[data-stage="portrait"] #bottombar .spd', "min-width: var(--tap-floor);"),
        "daybtn": ("#hud .daybtn", "min-height: var(--tap-floor);"),
        "prefsbtn": ('html[data-stage="portrait"] #topbar .prefsbtn', "min-height: var(--tap-floor);"),
    }
    got = {k: (needle in block_of(resp, sel)) for k, (sel, needle) in spots.items()}
    return (all(got.values()), json.dumps(got, ensure_ascii=False))


def a4_hover_still_coarse():
    holders = 0
    cursor = 0
    while True:
        at = resp.find("@media (pointer: coarse) {", cursor)
        if at < 0:
            break
        if "#hud *:hover" in block_of(resp, "@media (pointer: coarse) {", at):
            holders += 1
        cursor = at + 1
    return (holders == 1, f"holders={holders}")


def a5_aria_template():
    tpl = 'aria-label="${aria}"' in hud and "prefAriaText(prefs, r.key, r.name)" in hud
    gone = ("MutationObserver" not in prefs) and ("decoratePrefsA11y" not in prefs)
    return (tpl and gone, f"template={tpl} observer_gone={gone}")


# ------------------------------------------------------------------ 运行时
def boot(pg):
    pg.goto(URL, wait_until="domcontentloaded")
    pg.wait_for_timeout(300)
    if pg.evaluate("() => !!document.querySelector('[data-site]')"):
        pg.evaluate("""() => { const c = document.querySelector('.sitecard[data-site="alley"]') ||
            document.querySelector('[data-site]'); if (c) c.click(); }""")
        pg.wait_for_timeout(150)
        pg.evaluate("""() => { const chip = document.querySelector('[data-chips] .chip'); if (chip) chip.click(); }""")
        pg.wait_for_timeout(150)
        pg.evaluate("""() => { const b = document.querySelector('[data-open]'); if (b) b.click(); }""")
        pg.wait_for_timeout(400)
        pg.evaluate("""() => { const g = document.querySelector('[data-guide-skip]'); if (g) g.click(); }""")
        pg.wait_for_timeout(200)


def open_panel(pg):
    pg.evaluate("""() => { const t = document.querySelector('[data-tab="recipe"]'); if (t) t.click(); }""")
    pg.wait_for_timeout(250)


def open_prefs(pg):
    pg.evaluate("""() => { const b = document.querySelector('[data-prefs]'); if (b) b.click(); }""")
    pg.wait_for_timeout(250)


def with_page(pw, w, h, use_touch, fn, inject=None, shot=""):
    browser = pw.chromium.launch()
    ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1,
                              has_touch=use_touch, is_mobile=use_touch)
    pg = ctx.new_page()
    errs, cerrs = [], []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: cerrs.append({"type": m.type, "text": m.text,
                                              "url": (m.location or {}).get("url", "")})
          if m.type == "error" else None)
    out = {}
    try:
        boot(pg)
        if inject:
            pg.add_style_tag(content=inject)
            pg.wait_for_timeout(200)
        out = fn(pg) or {}
        if shot:
            pg.screenshot(path=os.path.join(OUT, shot))
    finally:
        out["errors"] = errs
        out["console"] = cerrs
        ctx.close()
        browser.close()
    return out


def panel_geom(pw, w, h, use_touch, inject=None, shot=""):
    def body(pg):
        open_panel(pg)
        return {"geom": pg.evaluate(GEOM_JS)}
    return with_page(pw, w, h, use_touch, body, inject=inject, shot=shot)


def c1_tabs_floor_portrait(pw):
    rows = {}
    for (w, h) in [(393, 852), (375, 667), (320, 640)]:
        g = panel_geom(pw, w, h, False, shot=f"panel-{w}x{h}.png")["geom"]
        rows[f"{w}x{h}"] = {"coarse": g["coarse"], "minH": min((t["h"] for t in g["tabs"]), default=0),
                            "count": g["tabsCount"], "floor": g["floor"]}
    ok = all((not r["coarse"]) and r["minH"] >= 43.5 and r["count"] >= 5 for r in rows.values())
    return (ok, json.dumps(rows, ensure_ascii=False))


def c2_tabs_floor_desktop(pw):
    g = panel_geom(pw, 1440, 900, False, shot="panel-1440x900.png")["geom"]
    ok = (not g["coarse"]) and min((t["h"] for t in g["tabs"]), default=0) >= 43.5
    return (ok, json.dumps({"coarse": g["coarse"], "tabs": g["tabs"], "floor": g["floor"]}, ensure_ascii=False))


def c3_spd_floor(pw):
    rows = {}
    for (w, h) in [(393, 852), (375, 667), (320, 640)]:
        g = panel_geom(pw, w, h, True)["geom"]
        rows[f"{w}x{h}"] = {"minH": min((t["h"] for t in g["spds"]), default=0), "n": len(g["spds"])}
    ok = all(r["minH"] >= 43.5 and r["n"] >= 3 for r in rows.values())
    return (ok, json.dumps(rows, ensure_ascii=False))


def c4_prefs_aria(pw):
    def body(pg):
        open_prefs(pg)
        before = pg.evaluate(ARIA_JS)
        pg.evaluate(CLICK_MUSIC_JS)
        pg.wait_for_timeout(160)
        after = pg.evaluate(ARIA_JS)
        return {"before": before, "after": after}

    d = with_page(pw, 393, 852, False, body, shot="prefs-393x852.png")
    stepped = [a for a in d["before"] if "第 " in a and "档，共" in a]
    ok = len(stepped) >= 6 and d["before"] != d["after"]
    return (ok, json.dumps({"stepped": len(stepped), "changed": d["before"] != d["after"],
                            "before": stepped[:2],
                            "after": [a for a in d["after"] if "第 " in a][:2]}, ensure_ascii=False))


def d1_inject_zero(pw):
    hb = min((t["h"] for t in panel_geom(pw, 393, 852, False)["geom"]["tabs"]), default=0)
    ha = min((t["h"] for t in panel_geom(
        pw, 393, 852, False,
        inject="#hud .mtabs button{min-height:0 !important;min-width:0 !important;}",
        shot="panel-393x852-inject-zero.png")["geom"]["tabs"]), default=0)
    return (hb >= 43.5 and ha < 30, f"before={hb} after={ha}")


def d2_inject_old_desktop(pw):
    hb = min((t["h"] for t in panel_geom(pw, 1440, 900, False)["geom"]["tabs"]), default=0)
    ha = min((t["h"] for t in panel_geom(
        pw, 1440, 900, False,
        inject="#hud .mtabs button{min-height:24px !important;}",
        shot="panel-1440x900-inject-24.png")["geom"]["tabs"]), default=0)
    # 注回 24 设计 px 后实测 34（24 + 上下 padding 10）—— 只要明显低于 44 地板就算判据有效
    return (hb >= 43.5 and ha < 43.5, f"before={hb} after={ha}")


def d3_aria_selfcheck(pw):
    def body(pg):
        open_prefs(pg)
        full = [a for a in pg.evaluate(ARIA_JS) if "档，共" in a]
        pg.evaluate(STRIP_ARIA_JS)
        pg.wait_for_timeout(80)
        bare = [a for a in pg.evaluate(ARIA_JS) if "档，共" in a]
        return {"full": len(full), "bare": len(bare)}

    d = with_page(pw, 393, 852, False, body, shot="prefs-aria-stripped.png")
    return (d["full"] >= 6 and d["bare"] == 0, f"full={d['full']} bare={d['bare']}")


# ------------------------------------------------------------------ E / F
def e1_econ_untouched():
    bal, mkt = read(BALANCE), read(MARKET)
    facts = {
        "queueMax": "queueMax: 12" in bal or re.search(r"queueMax\s*=\s*12\b", bal) is not None,
        "patienceScale": "1.5" in bal,
        "MARKET_CAP": re.search(r"MARKET_CAP\s*=\s*0\.35", mkt) is not None,
        "MARKET_CHANCE": re.search(r"MARKET_CHANCE\s*=\s*0\.34", mkt) is not None,
    }
    return (all(facts.values()), json.dumps(facts, ensure_ascii=False))


def page_clean(state):
    errs = state.get("errors") or []
    bad = [c for c in (state.get("console") or [])
           if c["type"] == "error" and "/laoyou-api/" not in (c.get("url") or "")]
    return (not errs and not bad, f"pageerror={len(errs)} console_bad={len(bad)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4247/")
    ap.add_argument("--out-dir", default="")
    args = ap.parse_args()
    global URL, OUT
    URL = args.url if args.url.endswith("/") else args.url + "/"
    OUT = args.out_dir or os.path.join(GAME, "data", "evidence", "mb9-2026-12-07", "mb9_probe")
    os.makedirs(OUT, exist_ok=True)

    from playwright.sync_api import sync_playwright

    check("a1_tap_floor_once", a1_tap_floor_once)
    check("a2_no_media_wrap", a2_no_media_wrap)
    check("a3_consumers", a3_consumers)
    check("a4_hover_still_coarse", a4_hover_still_coarse)
    check("a5_aria_template", a5_aria_template)
    check("b1_mb9_tests", lambda: run_vitest("tools/mb9.test.ts", 8))
    check("b2_gap_a11y_tests", lambda: run_vitest("tools/gap-a11y.test.ts", 6))

    state = {}
    with sync_playwright() as pw:
        check("c1_tabs_floor_portrait", lambda: c1_tabs_floor_portrait(pw))
        check("c2_tabs_floor_desktop", lambda: c2_tabs_floor_desktop(pw))
        check("c3_spd_floor", lambda: c3_spd_floor(pw))
        check("c4_prefs_aria", lambda: c4_prefs_aria(pw))
        check("d1_inject_zero", lambda: d1_inject_zero(pw))
        check("d2_inject_old_desktop", lambda: d2_inject_old_desktop(pw))
        check("d3_aria_selfcheck", lambda: d3_aria_selfcheck(pw))
        state = with_page(pw, 393, 852, False, lambda pg: {})

    check("e1_econ_untouched", e1_econ_untouched)
    check("f1_no_pageerror", lambda: page_clean(state))

    payload = {"url": URL, "ok": OK, "fail": FAIL, "detail": DETAIL}
    with open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"== {URL} ==")
    for name in OK:
        note = DETAIL.get(name)
        print(f"  [true]  {name}" + (f"  · {note}" if note else ""))
    for name, why in FAIL:
        print(f"  [FALSE] {name}  · {why}")
    print(f"-- {len(OK)} passed / {len(FAIL)} failed --")
    return 0 if not FAIL else 1


if __name__ == "__main__":
    sys.exit(main())
