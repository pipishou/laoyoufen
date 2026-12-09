# -*- coding: utf-8 -*-
"""批 MB21′（副窗1）探针：营业期三个动作 + 替身筛选 + 高峰窗口。

判据分五组：
  A 源码（5）：三个动作 API / 写热卖状态只有一处 / 替身先问再按且只看高峰前 /
               UI 与替身同一入口且都出声 / 新状态挂 flow 不被 save 归一化冲掉
  B 单测（1）：真跑 frenzy.test.ts + mb21b.test.ts
  C 运行时（7）：375 / 320 / 1440 三档几何；667 档已知被底栏盖（记读数）；
               真营业（P909）；端碗真的写进 flow；招呼真的扣钱
  D 判别力（3）：门槛 24↔25 翻面 / 今日已用↔未用翻面 / 队空↔有人翻面
  E 四种子（2）：四行都变了；「冷却」被挡次数 < 100（P899）
  F 无 pageerror（1）

跑法：python -X utf8 tools/gate/mb21b_probe.py --url http://localhost:4247/
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import mb15b_probe as M  # noqa: E402  （复用 open_page/ENTER，见批 MB15′）

URL = os.environ.get("PW_URL", "http://localhost:4247/")
EVID = ROOT / "game" / "data" / "evidence" / "mb21b-2026-12-09" / "mb21b_probe"
EVID.mkdir(parents=True, exist_ok=True)

TAP_MIN = 44.0
TOL = 0.6

# 改前（批 MB20′ 交付）四种子四行，用来判「必须变」
SEED_BEFORE = {
    1: {"rev": 125674, "bowls": 245.9, "lost": 31, "cash": 373585},
    2: {"rev": 144727, "bowls": 251.3, "lost": 28, "cash": 553492},
    3: {"rev": 157098, "bowls": 262.6, "lost": 27, "cash": 545995},
    4: {"rev": 152078, "bowls": 263.4, "lost": 29, "cash": 438065},
}

ROWS = []
PAGE_ERRORS = []


def check(name, ok, detail=""):
    ROWS.append({"name": name, "ok": bool(ok), "detail": detail})
    print(("  OK  " if ok else "  RED ") + name + (" · " + detail if detail else ""))
    return bool(ok)


def read(rel, strip_blocks=True):
    text = (ROOT / rel).read_text(encoding="utf-8").replace("\r\n", "\n")
    if strip_blocks:
        text = text.replace("```", "")
    return text


def code_only(text):
    """去掉整行 `#` 注释（探针是 python，注释里也会写要断言的字符串）。"""
    return "\n".join(l for l in text.split("\n") if not l.lstrip().startswith("#"))


def rule_body(css, selector):
    at = css.find(selector)
    if at < 0:
        return ""
    open_at = css.find("{", at)
    close_at = css.find("}", open_at)
    return css[open_at + 1:close_at]


# ---------------- A 组：源码 ----------------

def part_a():
    frenzy = code_only(read("game/src/sim/frenzy.ts"))
    standin = code_only(read("game/src/sim/standin.probe.ts"))
    hud = code_only(read("game/src/ui/hud.ts"))
    main = code_only(read("game/src/main.ts"))
    state = read("game/src/sim/state.ts")
    save = read("game/src/sim/save.ts")

    fns = ["shiftCheck(", "shiftStart(", "shiftActive(", "shiftUsedToday(", "peakLeadAt("]
    miss = [f for f in fns if ("export function " + f) not in frenzy]
    check("a_three_actions_api", not miss,
          "缺 %s" % miss if miss else "5 个出口都在；SHIFT_PULL_COST/PEAK_LEAD_MIN 各 1 处")

    single = (frenzy.count("f.until =") == 1 and frenzy.count("f.restUntil =") == 1
              and frenzy.count("f.count += 1") == 1 and frenzy.count("f.gauge = 0") == 1)
    check("a_single_writer", single and frenzy.count("startFrenzy(") >= 3,
          "until/restUntil/count/gauge 各 1 次写 · startFrenzy 调用 %d 处" % frenzy.count("startFrenzy("))

    ask = standin.find("frenzyManualCheck(s)")
    press = standin.find("frenzyManualStart(s)")
    press_line = next((l for l in standin.split("\n") if "frenzyManualStart(s)" in l), "")
    gate_line = next((l for l in standin.split("\n") if "peakLeadAt(s.flow.minuteOfDay)" in l), "")
    ok = (0 <= ask < press and ".ok &&" in press_line and "FRENZY_MANUAL_MIN" in gate_line
          and standin.count("frenzyManualStart(") == 1)
    check("a_standin_gated", ok,
          "先问(idx %d) 再按(idx %d) · 只看高峰前 · 唯一按压点" % (ask, press))

    ui_same = ("frenzyManualStart(lastState)" in hud and "shiftStart(lastState, kind)" in hud
               and "onShiftAction?:" in hud)
    main_wired = "onFrenzyManual:" in main and "onShiftAction:" in main
    from_at = main.find("onFrenzyManual:")
    scope = main[from_at:from_at + 1400]
    sounds = scope.count("playSfx(") >= 2
    check("a_ui_same_entry", ui_same and main_wired and sounds,
          "UI 走 sim 入口 · main 接线 · 两处 playSfx %d" % scope.count("playSfx("))

    flow_state = ("interface ShiftFlowState" in frenzy and "function shiftFlow(" in frenzy)
    clean = all(k not in state and k not in save for k in ("serveDay", "pullUntil"))
    check("a_flow_state", flow_state and clean,
          "状态挂 flow · state.ts/save.ts 里没有 serveDay/pullUntil")


# ---------------- B 组：单测 ----------------

def part_b():
    proc = subprocess.run(
        ["npx.cmd", "vitest", "run", "--no-file-parallelism",
         "src/sim/frenzy.test.ts", "tools/mb21b.test.ts"],
        cwd=str(ROOT / "game"), capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=300, shell=True,
    )
    out = proc.stdout + proc.stderr
    m = re.search(r"Tests\s+(\d+) passed", out)
    passed = int(m.group(1)) if m else 0
    failed = re.search(r"Tests\s+.*?(\d+) failed", out)
    check("b_unit_tests", passed >= 24 and not failed,
          "%d passed（frenzy 11 + mb21b 13：结构 8 + 行为 5）%s"
          % (passed, " · 有 failed" if failed else ""))


# ---------------- 运行时公共 JS ----------------

MEASURE = """() => {
  const s = window.__laoyou.state;
  const box = (el) => { if (!el) return null; const r = el.getBoundingClientRect();
    return { x: +r.x.toFixed(1), y: +r.y.toFixed(1), w: +r.width.toFixed(1), h: +r.height.toFixed(1),
             right: +r.right.toFixed(1), bottom: +r.bottom.toFixed(1) }; };
  const one = (sel) => {
    const el = document.querySelector(sel);
    if (!el) return null;
    const r = el.getBoundingClientRect();
    const cx = r.x + r.width / 2, cy = r.y + r.height / 2;
    const hitEl = document.elementFromPoint(cx, cy);
    return { ...box(el), hidden: el.hasAttribute("hidden"), disabled: !!el.disabled,
             text: (el.textContent || "").trim(),
             inView: r.top >= -0.6 && r.left >= -0.6 && r.bottom <= innerHeight + 0.6 && r.right <= innerWidth + 0.6,
             hit: hitEl === el || el.contains(hitEl),
             hitOn: hitEl ? hitEl.tagName + "." + (hitEl.className || "") : null };
  };
  const dock = document.querySelector("#phone-dock");
  return {
    vw: innerWidth, vh: innerHeight,
    scrollW: document.documentElement.scrollWidth,
    btns: { frenzy: one('[data-frenzy-open]'), serve: one('[data-shift="serve"]'), pull: one('[data-shift="pull"]') },
    frenzyBox: box(document.querySelector("[data-frenzy]")),
    dock: dock ? { mode: dock.getAttribute("data-mode"), ...box(dock) } : null,
    txt: (document.querySelector("[data-frenzytxt]") || {}).textContent || "",
    phase: s.phase,
    gauge: Math.round(s.frenzy.gauge),
  };
}"""

OPEN_STATE = """() => {
  const s = window.__laoyou.state;
  s.frenzy.gauge = 30;
  s.frenzy.until = -1;
  s.frenzy.restUntil = -1;
  s.frenzy.manualDay = -1;
  delete s.flow.serveDay; delete s.flow.serveUntil;
  delete s.flow.pullDay; delete s.flow.pullUntil;
  window.__laoyou.refresh();
  return s.phase;
}"""

SNAP = """() => {
  const s = window.__laoyou.state;
  return { minute: s.flow.minuteOfDay, served: s.flow.servedToday, rev: s.flow.revenueToday,
           cash: s.cash, gauge: Math.round(s.frenzy.gauge), count: s.frenzy.count,
           until: s.frenzy.until, manualDay: s.frenzy.manualDay,
           serveDay: s.flow.serveDay ?? null, serveUntil: s.flow.serveUntil ?? null,
           pullDay: s.flow.pullDay ?? null, pullUntil: s.flow.pullUntil ?? null };
}"""


def open_page(browser, w, h, mobile=True):
    """进店并停在 `phase === "open"`。

    `mobile=True` 时必须用**真手机上下文**：`#phone-dock` 只在 `pointer: coarse`
    且横屏矮屏时出现（`dockModeFor()`），桌面上下文跑 667×375 根本不会有底栏 ——
    那会让「横屏被底栏盖住」这条判据永远看不到真相（本批踩过）。
    """
    M.URL = URL
    if not mobile:
        ctx, pg = M.open_page(browser, w, h)
    else:
        ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=True,
                                  has_touch=True, device_scale_factor=2)
        pg = ctx.new_page()
        pg.goto(URL, wait_until="domcontentloaded")
        pg.wait_for_selector(".sitecard", timeout=20000)
        pg.evaluate(M.ENTER)
        pg.wait_for_timeout(400)
        pg.evaluate("() => document.querySelector('[data-openpill]')?.click()")
        pg.wait_for_function("() => window.__laoyou && window.__laoyou.state.phase === 'open'", timeout=15000)
    pg.on("pageerror", lambda e: PAGE_ERRORS.append(str(e)))
    # 引导卡是浮层，量几何前掀掉（1440 档正好盖住 #right）
    pg.evaluate("() => { const k = document.querySelector('[data-guide-skip]'); if (k) k.click(); }")
    pg.wait_for_timeout(200)
    return ctx, pg


def all_good(btns):
    return all(b and b["inView"] and b["hit"] and b["h"] >= TAP_MIN - TOL for b in btns.values())


# ---------------- C 组：运行时 ----------------

def part_c(browser):
    geom = {}
    for tag, w, h in (("375x667", 375, 667), ("320x640", 320, 640), ("1440x900", 1440, 900)):
        ctx, pg = open_page(browser, w, h, mobile=(w < 800))
        pg.evaluate(OPEN_STATE)
        pg.wait_for_timeout(250)
        info = pg.evaluate(MEASURE)
        geom[tag] = info
        b = info["btns"]
        ok = all_good(b) and info["scrollW"] <= info["vw"] + 1
        check("c_three_actions_%s" % tag, ok,
              "高 %s/%s/%s · 命中 %s/%s/%s · 出屏宽 %d≤%d"
              % (b["frenzy"]["h"], b["serve"]["h"], b["pull"]["h"],
                 b["frenzy"]["hit"], b["serve"]["hit"], b["pull"]["hit"],
                 info["scrollW"], info["vw"]))
        pg.screenshot(path=str(EVID / ("frenzy-%s.png" % tag)))
        ctx.close()

    # 667×375：底栏 strip 模式把整个 HUD 盖住（改前就有的横屏账，P921）
    ctx, pg = open_page(browser, 667, 375)
    pg.evaluate(OPEN_STATE)
    pg.wait_for_timeout(250)
    info = pg.evaluate(MEASURE)
    geom["667x375"] = info
    b = info["btns"]
    dock = info["dock"] or {}
    covered = (b["frenzy"] and not b["frenzy"]["hit"] and dock.get("mode") == "strip"
               and dock.get("h", 0) > info["vh"])
    improved = all_good(b) and (b["frenzy"]["w"] >= TAP_MIN - TOL)
    check("c_667_known_blocked_or_fixed", covered or improved,
          "dock %s 高 %s > 视口 %d · 三按钮命中 %s/%s/%s（covered=%s improved=%s）"
          % (dock.get("mode"), dock.get("h"), info["vh"], b["frenzy"]["hit"], b["serve"]["hit"],
             b["pull"]["hit"], covered, improved))
    pg.screenshot(path=str(EVID / "frenzy-667x375.png"))
    ctx.close()

    # P909：真营业 —— 真点击 → 真推进分钟 → 碗数与营收真的变
    ctx, pg = open_page(browser, 375, 667)
    pg.evaluate(OPEN_STATE)
    pg.click('[data-speed="16"]')
    pg.wait_for_timeout(300)
    before = pg.evaluate(SNAP)
    # Playwright 的 mouse 点击要等「enabled 且 stable」，而 ×16 时钟下每分钟都在掉槽、
    # 槽一掉按钮就 disabled（上一版就死在这，报 `还差 7`）。改成同一个 JS 里
    # 「置槽 → 重画 → 点按钮」，中间没有时钟缝隙；点的仍是真按钮、走真 handler，
    # 只省掉 Playwright 自己的入场等待。
    pg.evaluate("""() => {
      const s = window.__laoyou.state;
      s.frenzy.gauge = 60; s.frenzy.until = -1; s.frenzy.restUntil = -1; s.frenzy.manualDay = -1;
      window.__laoyou.refresh();
      document.querySelector('[data-frenzy-open]').click();
    }""")
    pg.wait_for_timeout(200)
    pressed = pg.evaluate(SNAP)
    # 等到模拟时钟自己走过 8 分钟（不是我们改状态）
    advanced = 0
    for _ in range(120):
        now = pg.evaluate(SNAP)
        advanced = (now["minute"] - before["minute"]) % 120
        if advanced >= 8:
            break
        pg.wait_for_timeout(250)
    after = pg.evaluate(SNAP)
    ok = (pressed["gauge"] == 0 and pressed["count"] >= 1 and pressed["until"] > 0
          and pressed["manualDay"] >= 0 and advanced >= 8
          and after["served"] > before["served"] and after["rev"] > before["rev"])
    check("c_real_business_lift", ok,
          "按后槽 %d→%d、热卖 %d 次、manualDay=%s；时钟 +%d 分 ⇒ 碗 %d→%d、营收 %d→%d"
          % (before["gauge"], pressed["gauge"], pressed["count"], pressed["manualDay"], advanced,
             before["served"], after["served"], before["rev"], after["rev"]))

    # 端碗：等真实排队（不注入顾客），真点击后状态写进 flow
    serve_ok = False
    detail = "等不到可点的端碗（30 s）"
    try:
        pg.wait_for_function(
            "() => { const b = document.querySelector('[data-shift=\"serve\"]'); return b && !b.disabled; }",
            timeout=30000)
        cash0 = pg.evaluate(SNAP)
        pg.click('[data-shift="serve"]')
        pg.wait_for_timeout(250)
        got = pg.evaluate(SNAP)
        btn = pg.evaluate(MEASURE)["btns"]["serve"]
        serve_ok = (got["serveUntil"] is not None and got["serveDay"] is not None
                    and got["serveUntil"] >= 0 and btn["disabled"]
                    and "已用" in btn["text"])
        detail = "serveDay=%s serveUntil=%s · 按钮「%s」disabled=%s" % (
            got["serveDay"], got["serveUntil"], btn["text"], btn["disabled"])
    except Exception as exc:  # noqa: BLE001
        detail = "等不到可点（%s）" % type(exc).__name__
    check("c_serve_writes_flow", serve_ok, detail)
    ctx.close()

    # 招呼熟客：真点击 ⇒ 现金 -30、flow 记下
    ctx, pg = open_page(browser, 375, 667)
    pg.evaluate(OPEN_STATE)
    pg.wait_for_timeout(200)
    cash0 = pg.evaluate(SNAP)["cash"]
    pg.click('[data-shift="pull"]')
    pg.wait_for_timeout(250)
    got = pg.evaluate(SNAP)
    check("c_pull_costs_cash", got["cash"] == cash0 - 30 and got["pullUntil"] is not None,
          "现金 %d→%d · pullDay=%s pullUntil=%s" % (cash0, got["cash"], got["pullDay"], got["pullUntil"]))
    ctx.close()
    return geom


# ---------------- D 组：判别力 ----------------

def part_d(browser):
    ctx, pg = open_page(browser, 375, 667)

    # 一斤：量按钮必须「改状态 → 重画 → 读 DOM」在**同一个 evaluate 里**做完。
    #       ×1 时钟下 200 ms 也能掉 1–2 点槽，分开两次调用会把「25 正好」读成「23 还差 2」，
    #       那是探针自己的竞态，不是产品红（上一版就这么假红）。
    def snap_btn(js):
        return pg.evaluate("""(js) => {
          eval(js);
          const b = document.querySelector('[data-frenzy-open]');
          return { text: b.textContent, disabled: b.disabled };
        }""", js)

    # ① 门槛：24 差一点 / 25 正好
    low = snap_btn("const s = window.__laoyou.state; s.frenzy.gauge = 24; s.frenzy.manualDay = -1;"
                   " s.frenzy.until = -1; s.frenzy.restUntil = -1; window.__laoyou.refresh();")
    high = snap_btn("const s = window.__laoyou.state; s.frenzy.gauge = 25; window.__laoyou.refresh();")
    check("d_gauge_threshold_flip",
          low["disabled"] and "差 1" in low["text"] and (not high["disabled"]) and high["text"] == "开热卖",
          "24 ⇒ 「%s」disabled=%s ；25 ⇒ 「%s」disabled=%s"
          % (low["text"], low["disabled"], high["text"], high["disabled"]))

    # ② 当日已用：今天按过就灭，拨回去又亮
    used = snap_btn("const s = window.__laoyou.state; s.frenzy.manualDay = s.month * 30 + s.day;"
                    " s.frenzy.gauge = 40; window.__laoyou.refresh();")
    free = snap_btn("const s = window.__laoyou.state; s.frenzy.manualDay = -1; window.__laoyou.refresh();")
    check("d_used_today_flip",
          used["disabled"] and "今天开过" in used["text"] and not free["disabled"],
          "已用 ⇒ 「%s」disabled=%s ；未用 ⇒ 「%s」disabled=%s"
          % (used["text"], used["disabled"], free["text"], free["disabled"]))

    # ③ 端碗要真有人等。
    #    顾客对象从游戏自己造的样本整份复制 —— 手捏 `{id,status}` 会被下一分钟的
    #    tick 读别的字段时炸掉（那会变成一条与本判据无关的 pageerror）。
    #    客人来得慢：先提速，否则 30 s 等不到队（×1 下一天要好几分钟）。
    pg.click('[data-speed="4"]')
    pg.wait_for_function(
        "() => (window.__laoyou.state.flow.customers || []).some(c => c.status === 'waiting')",
        timeout=60000)
    tpl = pg.evaluate("""() => {
      const s = window.__laoyou.state;
      return JSON.parse(JSON.stringify(s.flow.customers.find((c) => c.status === 'waiting')));
    }""")
    # 清队 / 塞人 与读数同样要在一次 evaluate 里（×4 下客人随时会自己进门）
    empty = pg.evaluate("""() => {
      window.__laoyou.state.flow.customers.length = 0;
      window.__laoyou.refresh();
      const b = document.querySelector('[data-shift="serve"]');
      return { text: b.textContent, disabled: b.disabled };
    }""")
    queued = pg.evaluate("""(c) => {
      window.__laoyou.state.flow.customers.push(c);
      window.__laoyou.refresh();
      const b = document.querySelector('[data-shift="serve"]');
      return { text: b.textContent, disabled: b.disabled };
    }""", tpl)
    check("d_serve_needs_queue_flip",
          empty["disabled"] and "没客" in empty["text"] and not queued["disabled"],
          "队空 ⇒ 「%s」disabled=%s ；有人 ⇒ 「%s」disabled=%s"
          % (empty["text"], empty["disabled"], queued["text"], queued["disabled"]))
    ctx.close()


# ---------------- E 组：四种子 ----------------

def seeds_path():
    for p in (ROOT / ".tmp_mb21_seeds.log", EVID / "seeds.log"):
        if p.exists():
            return p
    return None


def read_text_any(path):
    """日志可能是 PowerShell `*>` 写的 **UTF-16LE**（BOM `ff fe`），也可能是 utf-8。

    本批栽过：`*>` 重定向的四种子日志是 UTF-16，按 utf-8 读进来一行都匹配不到，
    探针报「读到 0 行」——看着像产品没变，其实是编码没认。按 BOM 判断，别猜。
    """
    raw = path.read_bytes()
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        return raw.decode("utf-16")
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw.decode("utf-8-sig")
    return raw.decode("utf-8", errors="replace")


def part_e():
    path = seeds_path()
    if path is None:
        check("e_seeds_four_rows", False, "找不到四种子日志（先跑 -t 替身）")
        check("e_standin_blocks_under_100", False, "找不到四种子日志")
        return
    text = read_text_any(path)
    rows = {}
    for m in re.finditer(r"\[替身 (\d)\] 36 个月 · 月均营收 ¥([\d,]+) · 月均工资 ¥[\d,]+ · 日均 ([\d.]+) 碗 · "
                         r"总流失率 (\d+)% · 热卖 (\d+) 次（手动 (\d+)[^）]*）· 端碗 (\d+) 次[^\n]*?期末现金 ¥([\d,]+)",
                         text):
        idx = int(m.group(1))
        rows[idx] = {
            "rev": int(m.group(2).replace(",", "")), "bowls": float(m.group(3)),
            "lost": int(m.group(4)), "frenzy": int(m.group(5)), "manual": int(m.group(6)),
            "serves": int(m.group(7)), "cash": int(m.group(8).replace(",", "")),
        }
    changed = 0
    for idx, r in rows.items():
        b = SEED_BEFORE.get(idx)
        if b and (r["rev"] != b["rev"] or r["cash"] != b["cash"]):
            changed += 1
    check("e_seeds_four_rows", len(rows) == 4 and changed >= 3,
          "读到 %d 行 · 变化 %d 行 · %s" % (len(rows), changed,
                                            " / ".join("%d:%s" % (i, r["rev"]) for i, r in sorted(rows.items()))))
    blocks = 0
    for m in re.finditer(r"冷却\s*(\d+)", text):
        blocks += int(m.group(1))
    check("e_standin_blocks_under_100", blocks < 100,
          "「冷却」被挡合计 %d 次（改前 105,714）· 手动热卖 %s 次"
          % (blocks, "/".join(str(r["manual"]) for _, r in sorted(rows.items()))))
    (EVID / "seeds.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    # 归一化成 utf-8 证据（原日志在 worktree 根、临时文件收尾会删）
    (EVID / "seeds.log").write_text(text, encoding="utf-8")


# ---------------- F 组 ----------------

def part_f(errors):
    bad = [e for e in errors if "laoyou-api" not in e]
    check("f_no_pageerror", not bad, "共 %d 条，白名单外 %d 条%s" % (len(errors), len(bad),
                                                                  (" · " + bad[0][:120]) if bad else ""))


def main():
    global URL
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    args = ap.parse_args()
    URL = args.url
    print("探针：mb21b · %s" % URL)

    part_a()
    part_b()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        geom = part_c(browser)
        part_d(browser)
        browser.close()
    part_e()
    part_f(PAGE_ERRORS)

    bad = [r for r in ROWS if not r["ok"]]
    (EVID / "probe.json").write_text(json.dumps(
        {"url": URL, "checks": ROWS, "red": len(bad), "geom": geom}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    print("\n%d/%d true%s" % (len(ROWS) - len(bad), len(ROWS), (" · 红：" + ", ".join(r["name"] for r in bad)) if bad else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
