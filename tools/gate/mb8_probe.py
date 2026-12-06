# -*- coding: utf-8 -*-
"""批 MB8′ 探针：M07（点倍速不该点不到/点错）+ P770（九位数现金仍不截营业胶囊）+ P771（紧档摘项要有说法）。

判据分六组：
  A 源码 5    —— 底栏纵向空隙 / touch-action / 短屏份额合计 / 胶囊溢出参与判据 / 摘项说法
  B 行为 2    —— 真跑 vitest（tools/mb8.test.ts、src/ui/hud.test.ts）
  C 运行时 5  —— 三档竖屏底栏不溢出、速度行完整在栏内与视口内、与页签零重叠、
                 144 次点倍速零次开面板、1024×500 上九位数现金胶囊仍完整、紧档有 toast 与 title
  D 判别力 3  —— 注回旧内边距/旧份额必红；摘掉 data-tight 胶囊立刻被截（证明机制必要）
  E 数值 1    —— 经济常数一个没动
  F 干净 1    —— 没有 pageerror

跑法：
  python -X utf8 tools/gate/mb8_probe.py --url http://localhost:4248/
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
HUD_TS = os.path.join(GAME, "src", "ui", "hud.ts")
RESP_CSS = os.path.join(GAME, "src", "ui", "hud.responsive.css")
BALANCE = os.path.join(GAME, "src", "data", "balance.ts")
MARKET = os.path.join(GAME, "src", "sim", "market.ts")

OK = []
FAIL = []
DETAIL = {}


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def strip_comments(src):
    return re.sub(r"/\*[\s\S]*?\*/", "", src)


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


def run_vitest(rel):
    proc = subprocess.run(
        ["npx.cmd", "vitest", "run", "--no-file-parallelism", rel],
        cwd=GAME, capture_output=True, text=True, encoding="utf-8", errors="replace", shell=False,
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    m = re.search(r"Tests\s+(\d+) passed", out)
    return (int(m.group(1)) if m else 0), out.strip().splitlines()[-3:]


def block_of(src, selector):
    i = src.find(selector)
    if i < 0:
        return ""
    depth = 0
    for k in range(src.find("{", i), len(src)):
        if src[k] == "{":
            depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0:
                return src[i: k + 1]
    return ""


# ------------------------------------------------------------------ 源码判据
hud = read(HUD_TS)
resp = strip_comments(read(RESP_CSS))


def a1_bar_gap():
    bar = block_of(resp, 'html[data-stage="portrait"] #bottombar')
    ok = ("padding: 2px var(--pd-pad);" in bar and "row-gap: 2px;" in bar
          and "padding: 6px var(--pd-pad);" not in bar and "row-gap: var(--pd-gap);" not in bar)
    return (ok, "padding2=%s gap2=%s" % ("padding: 2px var(--pd-pad);" in bar, "row-gap: 2px;" in bar))


def a2_touch_action():
    bar = block_of(resp, 'html[data-stage="portrait"] #bottombar')
    return ("touch-action: manipulation;" in bar, "found=%s" % ("touch-action: manipulation;" in bar))


def a3_share_sum():
    short = block_of(resp, "@media (max-height: 720px)")
    nums = [float(x) for x in re.findall(r"var\(--pd-hud-h\) \* (0\.\d+)\)", short)]
    total = sum(nums) + 0.152  # 短屏块里没重写的 --pd-cook
    ok = (abs(total - 1.0) < 0.002 and 0.244 in nums and 0.122 in nums)
    return (ok, f"nums={nums} total={total:.4f}")


def a4_pill_overflow():
    line = "const pillOver = el.openpill ? el.openpill.scrollWidth - el.openpill.clientWidth : 0;"
    call = "topbarNeedsTight(el.topbar.scrollWidth, el.topbar.clientWidth, pillOver)"
    sig = re.search(r"pillOverflow = 0", hud) is not None
    ok = all([line in hud, call in hud, sig])
    return (ok, f"line={line in hud} call={call in hud} param={sig}")


def a5_tight_note():
    bits = ["const TIGHT_NOTE =", "年份、常客与喜好先收起", "if (el.date) el.date.title = TIGHT_NOTE;",
            "if (!had && want) announceTight();", "let tightTold = false;"]
    missing = [b for b in bits if b not in hud]
    return (not missing, f"missing={missing}")


def b1_mb8_tests():
    passed, tail = run_vitest("tools/mb8.test.ts")
    return (passed >= 6, f"passed={passed} tail={tail}")


def b2_hud_tests():
    passed, tail = run_vitest("src/ui/hud.test.ts")
    return (passed >= 3, f"passed={passed} tail={tail}")


def e_econ():
    b = read(BALANCE)
    m = read(MARKET)
    got = {}
    for key in ("queueMax", "patienceScale"):
        hit = re.search(r"%s:\s*([0-9.]+)" % key, b)
        got[key] = hit.group(1) if hit else None
    for key in ("MARKET_CHANCE", "MARKET_CAP"):
        hit = re.search(r"%s\s*=\s*([0-9.]+)" % key, m)
        got[key] = hit.group(1) if hit else None
    want = {"queueMax": "12", "patienceScale": "1.5", "MARKET_CHANCE": "0.34", "MARKET_CAP": "0.35"}
    ok = all(got[k] == want[k] for k in want)
    return (ok, json.dumps(got, ensure_ascii=False))


# ------------------------------------------------------------------ 运行时
OPEN_JS = """() => {
  const L = window.__laoyou, s = L.state;
  s.phase = 'open'; s.clock = 508; L.refresh();
}"""
NINE_JS = """() => {
  const L = window.__laoyou, s = L.state;
  s.cash = 99999999;
  if (s.rep) s.rep.score = 5;
  L.refresh();
}"""

BAR_GEOM = """() => {
  const bar = document.querySelector('#bottombar');
  const cs = getComputedStyle(bar);
  const items = [];
  const push = (el, kind) => { const b = el.getBoundingClientRect();
    items.push({kind, x:+b.x.toFixed(1), y:+b.y.toFixed(1), r:+b.right.toFixed(1),
                b:+b.bottom.toFixed(1), h:+b.height.toFixed(1)}); };
  bar.querySelectorAll('[data-tab]').forEach(el => push(el, 'tab:' + el.dataset.tab));
  bar.querySelectorAll('[data-speed]').forEach(el => push(el, 'spd:' + el.dataset.speed));
  const r = bar.getBoundingClientRect();
  return {bar: {y:+r.y.toFixed(1), b:+r.bottom.toFixed(1)}, vp:[innerWidth, innerHeight],
          scroll: [bar.scrollWidth, bar.clientWidth, bar.scrollHeight, bar.clientHeight],
          css: {rowGap: cs.rowGap, pad: cs.paddingTop + '/' + cs.paddingBottom,
                touch: cs.touchAction, overflow: cs.overflow},
          items};
}"""

TAP_STATE = """() => {
  const modal = [...document.querySelectorAll('.modal')].filter(m => !m.hidden)
      .map(m => (m.dataset.tab || m.className || '').toString().slice(0, 20));
  return modal;
}"""

TOP_GEOM = """() => {
  const bar = document.querySelector('#topbar');
  const pill = bar.querySelector('.pill');
  const date = bar.querySelector('.date');
  const regs = bar.querySelector('[data-regs-stat]');
  return {
    tight: bar.hasAttribute('data-tight'),
    bar: [bar.scrollWidth, bar.clientWidth],
    pill: pill ? {sw: pill.scrollWidth, cw: pill.clientWidth,
                  text: pill.textContent.replace(/\\s+/g, ' ').trim()} : None,
    dateTitle: date ? (date.title || '') : '',
    regs: regs ? regs.getBoundingClientRect().width > 0.5 : None,
    toasts: [...document.querySelectorAll('#toasts .toast')].map(t => t.textContent.trim()),
  };
}""".replace(": None", ": null")


def open_app(pg):
    pg.goto(URL, wait_until="load")
    pg.wait_for_timeout(650)
    pg.evaluate("""() => { const g = document.querySelector('[data-guide-skip]'); if (g) g.click(); }""")
    pg.wait_for_timeout(150)
    if pg.evaluate("() => !!document.querySelector('[data-site]')"):
        pg.evaluate("""() => {
          const card = document.querySelector('.sitecard[data-site="alley"]') ||
                       document.querySelector('[data-site]');
          if (card) card.click();
        }""")
        pg.wait_for_timeout(150)
        pg.evaluate("""() => { const chip = document.querySelector('[data-chips] .chip'); if (chip) chip.click(); }""")
        pg.wait_for_timeout(150)
        pg.evaluate("""() => { const b = document.querySelector('[data-open]'); if (b) b.click(); }""")
        pg.wait_for_timeout(400)
        pg.evaluate("""() => { const g = document.querySelector('[data-guide-skip]'); if (g) g.click(); }""")
        pg.wait_for_timeout(200)


def portrait_at(pw, w, h, inject=None, tap=False):
    browser = pw.chromium.launch()
    ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1,
                              has_touch=True, is_mobile=True)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    open_app(pg)
    if inject:
        pg.add_style_tag(content=inject)
        pg.wait_for_timeout(200)
    d = pg.evaluate(BAR_GEOM)
    d["errors"] = errs
    opened = []
    taps = 0
    misses = 0
    if tap:
        spds = [it for it in d["items"] if it["kind"].startswith("spd:")]
        for it in spds:
            cx = (it["x"] + it["r"]) / 2
            for k in range(12):
                ty = it["b"] - 1 if k % 3 == 0 else (it["y"] + it["b"]) / 2
                hit = pg.evaluate("""([x,y]) => { const e = document.elementFromPoint(x,y);
                    return e ? (e.dataset.speed ? 'spd' : (e.dataset.tab || (e.closest('[data-tab]') && e.closest('[data-tab]').dataset.tab) || 'x')) : null; }""",
                                  [cx, ty])
                if hit is None:
                    misses += 1
                pg.touchscreen.tap(cx, ty)
                taps += 1
                pg.wait_for_timeout(25)
                modal = pg.evaluate(TAP_STATE)
                if modal:
                    opened.append({"kind": it["kind"], "hit": hit, "modal": modal})
                    pg.keyboard.press("Escape")
                    pg.wait_for_timeout(50)
    d["taps"] = taps
    d["misses"] = misses
    d["opened"] = opened
    pg.screenshot(path=os.path.join(OUT, f"bar-{w}x{h}" + ("-inject" if inject else "") + ".png"))
    ctx.close()
    browser.close()
    return d


def portrait_summary(d):
    spds = [it for it in d["items"] if it["kind"].startswith("spd:")]
    tabs = [it for it in d["items"] if it["kind"].startswith("tab:")]
    over = d["scroll"][2] - d["scroll"][3]
    inside = all(it["b"] <= d["bar"]["b"] + 0.5 and it["y"] >= d["bar"]["y"] - 0.5 for it in spds)
    invp = all(it["b"] <= d["vp"][1] + 0.5 for it in spds)
    overlap = 0
    for a in spds:
        for b in tabs:
            if a["x"] < b["r"] and b["x"] < a["r"] and a["y"] < b["b"] and b["y"] < a["b"]:
                overlap += 1
    minh = min((it["h"] for it in spds), default=0)
    return {"over": over, "inside": inside, "invp": invp, "overlap": overlap,
            "minh": minh, "spd": len(spds), "css": d["css"]}


def c1_bar_no_overflow(pw):
    rows = {}
    for (w, h) in [(393, 852), (375, 667), (320, 640)]:
        s = portrait_summary(portrait_at(pw, w, h))
        rows[f"{w}x{h}"] = s["over"]
    ok = all(v == 0 for v in rows.values())
    return (ok, json.dumps(rows, ensure_ascii=False))


def c2_speed_row_full(pw):
    rows = {}
    for (w, h) in [(393, 852), (375, 667), (320, 640)]:
        s = portrait_summary(portrait_at(pw, w, h))
        rows[f"{w}x{h}"] = {"inside": s["inside"], "invp": s["invp"], "minh": s["minh"]}
    ok = all(r["inside"] and r["invp"] and r["minh"] >= 43.5 for r in rows.values())
    return (ok, json.dumps(rows, ensure_ascii=False))


def c3_no_overlap(pw):
    rows = {}
    for (w, h) in [(393, 852), (375, 667), (320, 640)]:
        s = portrait_summary(portrait_at(pw, w, h))
        rows[f"{w}x{h}"] = {"overlap": s["overlap"], "rowGap": s["css"]["rowGap"]}
    ok = all(r["overlap"] == 0 and float(r["rowGap"].replace("px", "")) > 0 for r in rows.values())
    return (ok, json.dumps(rows, ensure_ascii=False))


def c4_tap_no_panel(pw):
    rows = {}
    total_taps = 0
    good = True
    for (w, h) in [(393, 852), (375, 667), (320, 640)]:
        d = portrait_at(pw, w, h, tap=True)
        rows[f"{w}x{h}"] = {"taps": d["taps"], "opened": len(d["opened"]), "misses": d["misses"]}
        total_taps += d["taps"]
        good = good and d["taps"] >= 40 and not d["opened"] and d["misses"] == 0
    return (good, json.dumps(rows, ensure_ascii=False) + f" total={total_taps}")


def c5_pill_full_1024(pw):
    browser = pw.chromium.launch()
    ctx = browser.new_context(viewport={"width": 1024, "height": 500}, device_scale_factor=1)
    pg = ctx.new_page()
    open_app(pg)
    pg.evaluate(OPEN_JS)
    pg.wait_for_timeout(350)
    base = pg.evaluate(TOP_GEOM)
    pg.evaluate(NINE_JS)
    pg.wait_for_timeout(400)
    nine = pg.evaluate(TOP_GEOM)
    pg.screenshot(path=os.path.join(OUT, "pill-1024x500-nine.png"))
    ctx.close()
    browser.close()

    def full(d):
        return d["tight"] and d["pill"]["sw"] <= d["pill"]["cw"] + 1 and "还剩" in d["pill"]["text"]

    ok = full(base) and full(nine) and (not nine["regs"])
    return (ok, json.dumps({"open": [base["tight"], base["pill"]["sw"], base["pill"]["cw"]],
                            "nine": [nine["tight"], nine["pill"]["sw"], nine["pill"]["cw"]],
                            "regsHidden": not nine["regs"]}, ensure_ascii=False))


def c6_tight_note(pw):
    browser = pw.chromium.launch()
    ctx = browser.new_context(viewport={"width": 1024, "height": 500}, device_scale_factor=1)
    pg = ctx.new_page()
    open_app(pg)
    pg.evaluate(OPEN_JS)
    pg.wait_for_timeout(400)
    d = pg.evaluate(TOP_GEOM)
    ctx.close()
    browser.close()
    note = "年份、常客与喜好先收起"
    ok = d["tight"] and note in d["dateTitle"] and any(note in t for t in d["toasts"])
    return (ok, f"tight={d['tight']} title={d['dateTitle'][:24]} toasts={d['toasts'][:2]}")


def d1_old_padding(pw):
    inj = "#bottombar{padding:6px var(--pd-pad)!important;row-gap:6px!important;}"
    s = portrait_summary(portrait_at(pw, 375, 667, inject=inj))
    return (s["over"] > 0, f"overflowY={s['over']} css={s['css']}")


def d2_old_share(pw):
    inj = 'html[data-stage="portrait"]{--pd-bottom:calc(var(--pd-hud-h) * 0.236)!important}'
    s = portrait_summary(portrait_at(pw, 375, 667, inject=inj))
    return (s["over"] > 0, f"overflowY={s['over']} spdInside={s['inside']} invp={s['invp']}")


def d3_pill_needs_tight(pw):
    browser = pw.chromium.launch()
    ctx = browser.new_context(viewport={"width": 1024, "height": 500}, device_scale_factor=1)
    pg = ctx.new_page()
    open_app(pg)
    pg.evaluate(OPEN_JS)
    pg.wait_for_timeout(350)
    got = pg.evaluate("""() => {
      const bar = document.querySelector('#topbar'), pill = bar.querySelector('.pill');
      const had = bar.hasAttribute('data-tight');
      bar.removeAttribute('data-tight');
      const clipped = pill.scrollWidth > pill.clientWidth + 2;
      const sw = pill.scrollWidth, cw = pill.clientWidth;
      bar.setAttribute('data-tight', '');
      return {had, clipped, sw, cw};
    }""")
    ctx.close()
    browser.close()
    return (got["had"] and got["clipped"], json.dumps(got, ensure_ascii=False))


def f_no_pageerror(pw):
    d = portrait_at(pw, 375, 667)
    errs = [e for e in d["errors"] if "net::" not in e and "404" not in e]
    return (len(errs) == 0, f"pageerror={errs[:2]}")


parser = argparse.ArgumentParser()
parser.add_argument("--url", default="http://localhost:4248/")
parser.add_argument("--out-dir", default=os.path.join(GAME, "data", "evidence", "mb8-2026-12-06", "mb8_probe"))
args = parser.parse_args()
URL = args.url
OUT = args.out_dir
os.makedirs(OUT, exist_ok=True)

from playwright.sync_api import sync_playwright  # noqa: E402

check("source_bar_gap", a1_bar_gap)
check("source_touch_action", a2_touch_action)
check("source_share_sum", a3_share_sum)
check("source_pill_overflow", a4_pill_overflow)
check("source_tight_note", a5_tight_note)
check("mb8_tests_green", b1_mb8_tests)
check("hud_tests_green", b2_hud_tests)
check("econ_untouched", e_econ)

with sync_playwright() as pw:
    check("m07_bar_no_overflow", lambda: c1_bar_no_overflow(pw))
    check("m07_speed_row_inside", lambda: c2_speed_row_full(pw))
    check("m07_no_tab_overlap", lambda: c3_no_overlap(pw))
    check("m07_tap_speed_opens_nothing", lambda: c4_tap_no_panel(pw))
    check("p770_pill_full_1024x500", lambda: c5_pill_full_1024(pw))
    check("p771_tight_note_shown", lambda: c6_tight_note(pw))
    check("discriminative_old_padding", lambda: d1_old_padding(pw))
    check("discriminative_old_share", lambda: d2_old_share(pw))
    check("discriminative_pill_needs_tight", lambda: d3_pill_needs_tight(pw))
    check("no_pageerror", lambda: f_no_pageerror(pw))

total = len(OK) + len(FAIL)
print(f"\n=== mb8_probe {len(OK)} / {total} passed ===")
for name in OK:
    print(f"  ✔ {name}")
for name, why in FAIL:
    print(f"  ✘ {name}  —  {why}")

with open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as f:
    json.dump({"ok": OK, "fail": [{"name": n, "why": w} for n, w in FAIL], "detail": DETAIL,
               "url": URL}, f, ensure_ascii=False, indent=1)
print("json:", os.path.join(OUT, "probe.json"))
sys.exit(0 if not FAIL else 1)
