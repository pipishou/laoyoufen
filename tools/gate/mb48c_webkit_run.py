# -*- coding: utf-8 -*-
"""MB48c′ · WebKit（iPhone 内核）走满一个月（批 MB48′ 上线试玩就绪 · 缺口 G1 的引擎层）。

为什么要有这支：`iphone_flow_probe.py` 只量了布局/按钮/交叠（5 档 30 项），
**没在 WebKit 引擎里真跑过一天**；真机一局目前只有老板能点。这支补「引擎差异」：
在 Playwright WebKit + iPhone 393×844 档里，用游戏自己的 `__gameState()` / `__autoplay(state)`
契约（同 `tools/gate/autoplay_probe.py` 的 INIT、`playthrough_gate.py:618-645` 的循环）
真走到第 30 天 / 月结。

判据（7 项）：
  a_reached_day30     走到第 30 天（或月结后进 2 月）
  b_month_settled     月结落账（state.months.length >= 1 且月报/结算可读）
  c_no_pageerror      pageerror 白名单外 0（/laoyou-api/ 4xx 记噪声单列）
  d_canvas_alive      画布在、非 0 尺寸
  e_hud_sane          现金/日期可读，无 NaN
  f_shot              三张截图落盘（开店 / 中段 / 末态）
  g_discriminative    --mutate 把 __autoplay 换成空转 ⇒ a_reached_day30 必红

用法：
  python -X utf8 tools/gate/mb48c_webkit_run.py --url http://localhost:4246/
  python -X utf8 tools/gate/mb48c_webkit_run.py --url http://localhost:4246/ --mutate
证据落 game/data/evidence/mb48c-2026-12-15/。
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
EVID = GAME / "data" / "evidence" / "mb48c-2026-12-15"
EVID.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(HERE))

from playwright.sync_api import sync_playwright  # noqa: E402
import probe_watchdog  # noqa: E402
from autoplay_probe import INIT  # noqa: E402

URL = os.environ.get("PW_URL", "http://localhost:4246/")
UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 "
      "(KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1")
ROWS = []
STATE = {"days": [], "errors": [], "noise": [], "actions": {}}


def ok(name, cond, detail=""):
    good = bool(cond)
    ROWS.append({"name": name, "ok": good, "detail": detail})
    print(("PASS " if good else "FAIL ") + name + (("  · " + detail) if detail else ""), flush=True)
    return good


ENTER = """() => {
  const g0 = document.querySelector('[data-guide-skip]'); if (g0) g0.click();
  const open = document.querySelector('[data-open]');
  if (open && !open.disabled) { open.click(); return 'open-shop'; }
  const pill = document.querySelector('[data-openpill]');
  if (pill && !pill.disabled) { pill.click(); return 'open-pill'; }
  const c = document.querySelector('.sitecard[data-site="alley"]'); if (c) c.click();
  const chip = document.querySelector('[data-chips] .chip'); if (chip) chip.click();
  const g = document.querySelector('[data-guide-skip]'); if (g) g.click();
  return 'setup';
}"""

READ = """() => {
  const s = (window.__laoyou && window.__laoyou.state) || null;
  const cv = document.querySelector('#game canvas');
  const cash = (document.querySelector('[data-cash]') || {}).textContent || '';
  const date = (document.querySelector('.date') || {}).textContent || '';
  const report = document.querySelector('.modal.dayreport');
  return {
    month: s ? s.month : null, day: s ? s.day : null,
    months: s ? (s.months ? s.months.length : 0) : 0,
    phase: s ? s.phase : null,
    cashText: cash.trim(), dateText: date.trim(),
    canvas: cv ? [cv.width, cv.height] : null,
    reportVisible: !!(report && !report.hasAttribute('hidden')),
  };
}"""


def run(args):
    probe_watchdog.arm("mb48c", seconds=600)  # 30 天实测约 290 s（dpr=1），留一倍余量
    t0 = time.time()
    with sync_playwright() as p:
        br = p.webkit.launch(headless=True)
        # dpr=1：WebKit 无头是软件渲染，dpr=3 会把 512×384 的画布放大成 1536×1152 像素，
        # rAF 掉到 ~17fps，×16 倍速下只有 4.6 游戏分/秒（26 s/天，30 天要 13 分钟）。
        # 档位仍判 393×844 的布局（CSS 视口不变），只是像素密度 1；实测 12.4 分/秒（9.7 s/天）。
        ctx = br.new_context(viewport={"width": 393, "height": 844}, device_scale_factor=1,
                             is_mobile=True, has_touch=True, user_agent=UA)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: STATE["errors"].append(str(e)))
        pg.add_init_script(INIT)
        if args.mutate:
            pg.add_init_script("window.__mb48cMutate = true;")
        pg.goto(args.url, wait_until="load")
        pg.wait_for_timeout(1200)
        # 等开张：反复尝试「选铺 → 开张 → 开门」
        for _ in range(60):
            pg.wait_for_timeout(250)
            pg.evaluate(ENTER)
            st = pg.evaluate(READ)
            if st["phase"] == "open":
                break
        print("[mb48c] 入场后 phase=%s 月%s 日%s" % (st["phase"], st["month"], st["day"]), flush=True)
        pg.evaluate("() => { const g = document.querySelector('[data-guide-skip]'); if (g) g.click(); }")
        # 倍速拉到最大：不点的话时钟停在 ×1（1 游戏分/秒 ⇒ 120 s/天，30 天要 1 小时）
        pg.evaluate("() => { const b = [...document.querySelectorAll('[data-speed]')].pop(); "
                    "if (b && !b.disabled) b.click(); }")
        if args.mutate:
            pg.evaluate("() => { window.__autoplay = () => 'mutate-wait'; }")
        pg.wait_for_timeout(400)
        pg.screenshot(path=str(EVID / ("mutate-start.png" if args.mutate else "01-start.png")))
        st = pg.evaluate(READ)
        STATE["start"] = st

        budget = args.minutes * 60
        last_log = 0.0
        mid_done = False
        reached_day30 = False
        while time.time() - t0 < budget:
            act = pg.evaluate("() => window.__autoplay(window.__gameState())")
            STATE["actions"][str(act)] = STATE["actions"].get(str(act), 0) + 1
            st = pg.evaluate(READ)
            STATE["days"].append({"t": round(time.time() - t0, 1), "m": st["month"], "d": st["day"]})
            if st["month"] == 0 and st["day"] and st["day"] >= 30:
                reached_day30 = True
            # 走完整月：月结会把 month 推到 1（0 基）；到 1 月 30 日只是「站到第 30 天门口」
            if st["month"] is not None and st["month"] >= 1:
                break
            if (not mid_done) and st["month"] == 0 and st["day"] and st["day"] >= 15:
                pg.screenshot(path=str(EVID / ("mutate-mid.png" if args.mutate else "02-mid.png")))
                mid_done = True
            if time.time() - last_log > 10:
                last_log = time.time()
                print("[mb48c] t=%.0fs 月%s 日%s 动作=%s" % (time.time() - t0, st["month"], st["day"],
                                                         STATE["actions"]), flush=True)
            pg.wait_for_timeout(100)

        st = pg.evaluate(READ)
        STATE["end"] = st
        pg.screenshot(path=str(EVID / ("mutate-end.png" if args.mutate else "03-end.png")))
        STATE["elapsed"] = round(time.time() - t0, 1)
        br.close()

    st = STATE["end"]
    reached = bool(reached_day30 or (st["month"] is not None and st["month"] >= 1))
    settled = bool(st["months"] and st["months"] >= 1)
    noise = [e for e in STATE["errors"] if "laoyou-api" in e or "Resource" in e]
    errs = [e for e in STATE["errors"] if e not in noise]
    ok("a_reached_day30", reached, "月 %s 日 %s（用时 %.0fs · 动作 %s）" % (st["month"], st["day"],
                                                                    STATE["elapsed"], STATE["actions"]))
    ok("b_month_settled", settled, "months=%s · 月报可见=%s" % (st["months"], st["reportVisible"]))
    ok("c_no_pageerror", len(errs) == 0, "真红 %d 条 · 噪声 %d 条" % (len(errs), len(noise)))
    ok("d_canvas_alive", bool(st["canvas"] and st["canvas"][0] > 0 and st["canvas"][1] > 0),
       "canvas=%s" % (st["canvas"],))
    ok("e_hud_sane", ("NaN" not in st["cashText"] and st["cashText"] != "" and st["dateText"] != ""),
       "cash=%r date=%r" % (st["cashText"], st["dateText"]))
    if not args.mutate:
        shots = [EVID / "01-start.png", EVID / "02-mid.png", EVID / "03-end.png"]
        ok("f_shot", all(s.exists() and s.stat().st_size > 2000 for s in shots),
           ", ".join("%s %dB" % (s.name, s.stat().st_size if s.exists() else 0) for s in shots))
    if args.mutate:
        ok("g_discriminative", not reached, "消融：__autoplay 空转 ⇒ 走到 月%s 日%s（未到 30 天）· a 判红" % (
            st["month"], st["day"]))
    else:
        # 不加 --mutate 时不判 g（消融另跑一次）
        print("（g_discriminative 由 --mutate 单独自证）", flush=True)

    out = {"url": args.url, "mutate": args.mutate, "elapsed": STATE["elapsed"], "actions": STATE["actions"],
           "start": STATE.get("start"), "end": st, "errors": STATE["errors"][:20],
           "rows": ROWS, "trace_tail": STATE["days"][-5:]}
    (EVID / ("mb48c-mutate.json" if args.mutate else "mb48c-probe.json")).write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    bad = [r for r in ROWS if not r["ok"]]
    print("== %d 项 %d 过 %d 红 ==" % (len(ROWS), len(ROWS) - len(bad), len(bad)), flush=True)
    return 0 if not bad else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--minutes", type=float, default=8.0)
    ap.add_argument("--mutate", action="store_true")
    sys.exit(run(ap.parse_args()))
