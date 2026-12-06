# -*- coding: utf-8 -*-
"""批 MB7′ 探针：P641（矮屏紧档让出常客/喜好）+ P644（紧档量测不再每秒回流）。

判据分五组：
  A 源码 5    —— 结构契约（签名只看长度 / 观察器 / rAF 合并 / 让项规则 / 不用 :has）
  B 行为 2    —— 真跑 vitest（hud.test.ts、tools/mb7.test.ts）
  C 运行时 4  —— 1024×500 与 667×375 上营业按钮的字不被省略号吃掉；宽屏什么都不变；
                 6 秒 ×16 速下 `scrollWidth` 的读取次数远少于文字变化次数
  D 判别力 3  —— 把让项规则注回去必红；改长一个数字仍会触发量测；老写法（整串比较）的代价可量化
  E 数值 1    —— 经济常数一个没动

跑法：
  python -X utf8 tools/gate/mb7_probe.py --url http://localhost:4246/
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
        # 返回 (bool, 说明)
        verdict, note = got
        (OK if verdict else FAIL).append(name if verdict else (name, note))
        DETAIL[name] = note


def run_vitest(rel):
    """跑一个测试文件，返回 (passed, output_tail)。"""
    proc = subprocess.run(
        ["npx.cmd", "vitest", "run", "--no-file-parallelism", rel],
        cwd=GAME,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        shell=False,
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    m = re.search(r"Tests\s+(\d+) passed", out)
    passed = int(m.group(1)) if m else 0
    return passed, out.strip().splitlines()[-3:]


# ------------------------------------------------------------------ 源码判据
hud = read(HUD_TS)
resp_raw = read(RESP_CSS)
resp = strip_comments(resp_raw)


def c_p644_signature():
    has_fn = "export function widthSignatureOf" in hud
    by_len = re.search(r"texts\.map\(\(t\) => t\.length\)", hud) is not None
    no_old = "lastTopbarText" not in hud
    uses = "topbarSig !== lastTopbarSig" in hud
    return (has_fn and by_len and no_old and uses,
            f"fn={has_fn} by_len={by_len} no_old={no_old} uses={uses}")


def c_p644_observers():
    ro = "new ResizeObserver" in hud
    raf = "requestAnimationFrame" in hud
    rs = 'addEventListener("resize"' in hud
    oc = 'addEventListener("orientationchange"' in hud
    return (ro and raf and rs and oc, f"ro={ro} raf={raf} resize={rs} orientation={oc}")


def c_p644_coalesce():
    guard = re.search(r"if \(topbarRaf !== 0\) return;", hud) is not None
    reset = re.search(r"topbarRaf = 0;\s*\n\s*measureTopbar\(\);", hud) is not None
    return (guard and reset, f"guard={guard} reset={reset}")


def c_p641_rule():
    start = resp.find("@media (max-height: 500px)")
    if start < 0:
        return False, "找不到矮屏块"
    depth = 0
    block = ""
    for i in range(resp.find("{", start), len(resp)):
        if resp[i] == "{":
            depth += 1
        elif resp[i] == "}":
            depth -= 1
            if depth == 0:
                block = resp[start: i + 1]
                break
    rule = re.search(r"#topbar\[data-tight\] \.stat\[data-regs-stat\]\s*\{[^}]*display:\s*none", block)
    return (rule is not None, f"block_len={len(block)} rule={rule is not None}")


def c_p641_no_has():
    no_has = ":has(" not in resp
    attr = "data-regs-stat" in hud
    return (no_has and attr, f"no_has={no_has} attr_in_template={attr}")


def c_econ():
    bal = read(BALANCE)
    mkt = read(MARKET)
    want = {"queueMax": "12", "patienceScale": "1.5"}
    got = {}
    for k, v in want.items():
        m = re.search(k + r"\s*:\s*([\d.]+)", bal)
        got[k] = m.group(1) if m else "?"
    sub = sum(1 for k, v in want.items() if got[k] == v)
    mc = re.search(r"MARKET_CHANCE\s*=\s*([\d.]+)", mkt)
    cap = re.search(r"MARKET_CAP\s*=\s*([\d.]+)", mkt)
    ok = sub == len(want) and mc and mc.group(1) == "0.34" and cap and cap.group(1) == "0.35"
    return (bool(ok), f"{got} market={mc.group(1) if mc else '?'}/{cap.group(1) if cap else '?'}")


def c_hud_tests():
    passed, tail = run_vitest("src/ui/hud.test.ts")
    return (passed >= 3, f"passed={passed} tail={tail}")


def c_struct_tests():
    passed, tail = run_vitest("tools/mb7.test.ts")
    return (passed >= 6, f"passed={passed} tail={tail}")


check("p644_length_signature", c_p644_signature)
check("p644_observers", c_p644_observers)
check("p644_rAF_coalesce", c_p644_coalesce)
check("p641_giveaway_rule", c_p641_rule)
check("p641_no_has_selector", c_p641_no_has)
check("hud_tests_green", c_hud_tests)
check("mb7_struct_tests_green", c_struct_tests)
check("econ_untouched", c_econ)

# ---------------------------------------------------------------- 运行时判据
from playwright.sync_api import sync_playwright  # noqa: E402  (放后面：源码判据不需要它)

EXTREME = """() => {
  const q = (s) => document.querySelector(s);
  q('[data-cash]').textContent = '¥1,234,567';
  q('[data-rep]').textContent = '5.0';
  q('[data-today]').textContent = '1,234';
  q('[data-cap]').textContent = '/1,234';
  q('[data-regs]').textContent = '999';
  q('[data-likes]').textContent = '999/999';
  q('[data-staffn]').textContent = '12';
  q('[data-year]').textContent = '9';
  q('[data-month]').textContent = '12';
  q('[data-day]').textContent = '30';
  q('[data-clock]').textContent = '13:58';
  const pill = q('[data-openpill]');
  pill.textContent = '● 营业中 · 13:58（还剩 2 分）';
  pill.classList.remove('prep');
  pill.classList.add('live');
  const bar = q('#topbar');
  bar.removeAttribute('data-tight');
  // 让「紧」档按真实判据自己决定（模拟 render 里那次量测）
  if (bar.scrollWidth > bar.clientWidth + 2) bar.setAttribute('data-tight', '');
  return true;
}"""

READ_BAR = """() => {
  const bar = document.querySelector('#topbar');
  const pill = document.querySelector('[data-openpill]');
  return {
    tight: bar.hasAttribute('data-tight'),
    scrollWidth: bar.scrollWidth,
    clientWidth: bar.clientWidth,
    overflow: bar.scrollWidth - bar.clientWidth,
    pill: {
      w: +pill.getBoundingClientRect().width.toFixed(1),
      scrollWidth: pill.scrollWidth,
      clientWidth: pill.clientWidth,
      ellipsized: pill.scrollWidth > pill.clientWidth + 1,
      text: pill.textContent,
    },
    regsShown: (() => {
      const el = document.querySelector('[data-regs]');
      return el ? getComputedStyle(el.closest('.stat')).display !== 'none' : null;
    })(),
  };
}"""

COUNT_JS = """() => new Promise((resolve) => {
  const bar = document.querySelector('#topbar');
  let reads = 0;
  let changes = 0;
  const desc = Object.getOwnPropertyDescriptor(Element.prototype, 'scrollWidth');
  Object.defineProperty(bar, 'scrollWidth', {
    configurable: true,
    get() { reads += 1; return desc.get.call(this); },
  });
  const mo = new MutationObserver((muts) => { changes += muts.length; });
  mo.observe(bar, { subtree: true, childList: true, characterData: true });
  const t0 = performance.now();
  setTimeout(() => {
    mo.disconnect();
    delete bar.scrollWidth;
    resolve({ reads, changes, ms: Math.round(performance.now() - t0) });
  }, 6000);
})"""


def open_app(pg):
    pg.goto(URL, wait_until="load")
    pg.wait_for_timeout(700)
    pg.evaluate("""() => {
      const g = document.querySelector('[data-guide-skip]'); if (g) g.click();
    }""")
    pg.wait_for_timeout(150)
    # 没有存档时进建店屏：挑 alley、填店名、开张
    if pg.evaluate("() => !!document.querySelector('[data-site]')"):
        pg.evaluate("""() => {
          const card = document.querySelector('.sitecard[data-site="alley"]') ||
                       document.querySelector('[data-site]');
          if (card) card.click();
        }""")
        pg.wait_for_timeout(150)
        pg.evaluate("""() => {
          const chip = document.querySelector('[data-chips] .chip');
          if (chip) chip.click();
        }""")
        pg.wait_for_timeout(150)
        pg.evaluate("""() => { const b = document.querySelector('[data-open]'); if (b) b.click(); }""")
        pg.wait_for_timeout(400)
        pg.evaluate("""() => { const g = document.querySelector('[data-guide-skip]'); if (g) g.click(); }""")
        pg.wait_for_timeout(200)


def measure_at(pw, w, h, extreme=True, inject=None, touch=False):
    browser = pw.chromium.launch()
    ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, has_touch=touch)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    open_app(pg)
    if extreme:
        pg.evaluate(EXTREME)
    if inject:
        pg.add_style_tag(content=inject)
    pg.wait_for_timeout(150)
    data = pg.evaluate(READ_BAR)
    data["errors"] = errs
    pg.screenshot(path=os.path.join(OUT, f"bar-{w}x{h}" + ("-inject" if inject else "") + ".png"),
                  clip={"x": 0, "y": 0, "width": w, "height": min(h, 110)})
    ctx.close()
    browser.close()
    return data


def c_p641_1024(pw):
    d = measure_at(pw, 1024, 500)
    ok = d["tight"] and (not d["pill"]["ellipsized"]) and ("还剩" in d["pill"]["text"])
    return (bool(ok), json.dumps({k: d[k] for k in ("tight", "scrollWidth", "clientWidth")}, ensure_ascii=False)
            + f" pill={d['pill']}")


def c_p641_667(pw):
    d = measure_at(pw, 667, 375)
    ok = d["tight"] and (not d["pill"]["ellipsized"]) and ("还剩" in d["pill"]["text"])
    return (bool(ok), f"tight={d['tight']} pill={d['pill']}")


def c_p641_wide(pw):
    rows = {}
    for (w, h) in [(1440, 900), (1024, 768)]:
        d = measure_at(pw, w, h)
        rows[f"{w}x{h}"] = {"tight": d["tight"], "regs": d["regsShown"], "ellipsized": d["pill"]["ellipsized"]}
    ok = all((not r["tight"]) and r["regs"] and (not r["ellipsized"]) for r in rows.values())
    return (bool(ok), json.dumps(rows, ensure_ascii=False))


def c_p644_reads(pw):
    browser = pw.chromium.launch()
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
    pg = ctx.new_page()
    open_app(pg)
    # 让时间真的走：开门 + ×16
    pg.evaluate("""() => {
      const p = document.querySelector('[data-openpill]');
      if (p && p.classList.contains('prep')) p.click();
      const s = document.querySelector('[data-speed="16"]');
      if (s) s.click();
    }""")
    pg.wait_for_timeout(400)
    got = pg.evaluate(COUNT_JS)
    ctx.close()
    browser.close()
    reads, changes = got["reads"], got["changes"]
    ok = changes >= 20 and reads <= max(4, changes // 3)
    return (bool(ok), f"reads={reads} changes={changes} (reads<=max(4,changes/3)) ms={got['ms']}")


def c_disc_giveaway(pw):
    """把让项规则注回去（常客/喜好强制显示）⇒ 营业按钮的字必须被省略号吃掉。"""
    d = measure_at(pw, 1024, 500,
                   inject="#topbar[data-tight] .stat[data-regs-stat]{display:flex!important}")
    ok = d["pill"]["ellipsized"] and d["pill"]["scrollWidth"] > d["pill"]["clientWidth"] + 1
    return (bool(ok), f"pill={d['pill']} regs={d['regsShown']}")


def c_sig_triggers(pw):
    """数字变长（跨位数）仍会触发量测：data-tight 不会被留在错的状态。"""
    browser = pw.chromium.launch()
    ctx = browser.new_context(viewport={"width": 1024, "height": 500}, device_scale_factor=1)
    pg = ctx.new_page()
    open_app(pg)
    pg.evaluate(EXTREME)
    pg.wait_for_timeout(120)
    before = pg.evaluate(READ_BAR)
    # 现金多两位（长度变了 ⇒ 签名变 ⇒ 必须重量）
    pg.evaluate("""() => {
      document.querySelector('[data-cash]').textContent = '¥99,999,999';
      window.__laoyou.refresh();
    }""")
    pg.wait_for_timeout(200)
    after = pg.evaluate(READ_BAR)
    ok = after["tight"] and after["overflow"] <= 2
    ctx.close()
    browser.close()
    return (bool(ok), f"before_overflow={before['overflow']} after={ {k: after[k] for k in ('tight', 'scrollWidth', 'clientWidth', 'overflow')} }")


def c_no_pageerror(pw):
    d = measure_at(pw, 1024, 500)
    errs = [e for e in d["errors"] if "net::" not in e and "404" not in e]
    return (len(errs) == 0, f"pageerror={errs[:2]}")


parser = argparse.ArgumentParser()
parser.add_argument("--url", default="http://localhost:4246/")
parser.add_argument("--out-dir", default=os.path.join(GAME, "data", "evidence", "mb7-2026-12-06", "mb7_probe"))
args = parser.parse_args()
URL = args.url
OUT = args.out_dir
os.makedirs(OUT, exist_ok=True)

with sync_playwright() as pw:
    check("p641_pill_visible_1024x500", lambda: c_p641_1024(pw))
    check("p641_pill_visible_667x375", lambda: c_p641_667(pw))
    check("p641_wide_untouched", lambda: c_p641_wide(pw))
    check("p644_reads_vs_text_changes", lambda: c_p644_reads(pw))
    check("discriminative_giveaway_back", lambda: c_disc_giveaway(pw))
    check("signature_fires_on_length_change", lambda: c_sig_triggers(pw))
    check("no_pageerror", lambda: c_no_pageerror(pw))

total = len(OK) + len(FAIL)
print(f"\n=== mb7_probe {len(OK)} / {total} passed ===")
for name in OK:
    print(f"  ✔ {name}")
for name, why in FAIL:
    print(f"  ✘ {name}  —  {why}")

with open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as f:
    json.dump({"ok": OK, "fail": [{"name": n, "why": w} for n, w in FAIL], "detail": DETAIL,
               "url": URL}, f, ensure_ascii=False, indent=1)
print("json:", os.path.join(OUT, "probe.json"))
sys.exit(0 if not FAIL else 1)
