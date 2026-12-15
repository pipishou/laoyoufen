# -*- coding: utf-8 -*-
"""批 MB45′ 探针：账外清单单一真源（P1130）+ 取整口径 A 案（P1129）。

用法：
    npx vite --port 4247 --strictPort                                  # 另开终端
    python -X utf8 tools/gate/mb45_probe.py --url http://localhost:4247/
    python -X utf8 tools/gate/mb45_probe.py --url http://localhost:4247/ --mutate table
    python -X utf8 tools/gate/mb45_probe.py --url http://localhost:4247/ --mutate round

判据（全 true 才算过）：
  a_single_source             清单真源只在 `game/src/sim/offbook.ts`；`ui/panels/ledger.ts` 里没有 `OFF_BOOK_KEYS = [`
  b_rows_match_keys           DOM 的 `[data-off]` 序列 === sim 清单（**判在 Vite dev 现编译的模块上**）
  c_round_note_absent         整数月报：屏上**没有** `[data-month-round]`，且合计行仍是「账外五笔」
  d_round_note_present        `.5` 月报：屏上有 `[data-month-round]`，差值是真算的 ¥2
  e_total_text_intact         整数局面合计行文本形状与上一批逐字一致（不因本批多加空格/标点）
  f_sim_untouched             `sim/ledger.ts` / `sim/state.ts` / `sim/save.ts` 对批起点 diff = 0 行
  g_no_pageerror              控制台 0 条 pageerror
  z_tree_assert               建树断言（env > cwd git > SKIP，不写死分支名）
  h_discriminative            改坏一处 ⇒ 对应判据必须红；还原 ⇒ 绿（`--mutate table|round`）

三条本批当场写下的防假绿：
  ① **判在 dev 现编译的模块上**，不是 `dist/`（dist 是上一批的包，改源码它不会变）；
  ② 塞完月报必须 `reopen_ledger()`（先切 shop 再切 ledger）——`window.__laoyou.refresh()`
     只重画 HUD，**不重画面板正文**（批 MB40′ 踩过）；
  ③ 月度两句的差值要**自己算**再比，别把期望写成常量之后再从屏上反推。
"""
import argparse
import io
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
EVID = os.path.join(GAME, "data", "evidence", "mb45-2026-12-14")

sys.path.insert(0, HERE)
import probe_watchdog  # noqa: E402
import probe_tree as _T  # noqa: E402

BASE_COMMIT = "30a89520"          # 本批分支点（任务书写的起点）
SIM_OFFBOOK = os.path.join(GAME, "src", "sim", "offbook.ts")
UI_LEDGER = os.path.join(GAME, "src", "ui", "panels", "ledger.ts")

# 探针自己塞进存档的两条月报：整数 / 带半元（P1129 的两侧）
INT_MONTH = {"month": 0, "revenue": 20_000, "customers": 900, "lost": 120, "avgSat": 71,
             "wages": 3_000, "rent": 1_500, "branchCost": 3_000, "rivalGift": 97, "upkeep": 180,
             "profit": 20_000 - 3_000 - 1_500 - 3_000 - 180 + 97, "target": 18_000, "grade": "B",
             "branchRevenue": 3_000, "packRevenue": 812, "retailRevenue": 431,
             "contestPrize": 1_200, "eventCash": 350, "giftReceived": 97}
HALF_MONTH = {"month": 0, "revenue": 20_000, "customers": 900, "lost": 120, "avgSat": 71,
              "wages": 3_000, "rent": 1_500, "branchCost": 3_000, "rivalGift": 97, "upkeep": 180,
              "profit": 20_000 - 3_000 - 1_500 - 3_000 - 180 + 97, "target": 18_000, "grade": "B",
              "branchRevenue": 3_000, "packRevenue": 813.5, "retailRevenue": 431.5,
              "contestPrize": 1_200.5, "eventCash": 350.5, "giftReceived": 97.5}

INT_OFF_SUM = 431 + 812 + 1_200 + 350 + 97                  # 2 890
HALF_OFF_SUM = 431.5 + 813.5 + 1_200.5 + 350.5 + 97.5        # 2 893.5
HALF_ROW_ROUNDED = 432 + 814 + 1_201 + 351 + 98             # 2 896
HALF_DIFF = HALF_ROW_ROUNDED - round(HALF_OFF_SUM)           # 2

checks = {}
detail = {}


def ok(name, cond, note=""):
    checks[name] = bool(cond)
    detail[name] = note
    print("%s %-28s · %s" % ("PASS" if cond else "FAIL", name, note), flush=True)


def code_only(src):
    out = []
    for line in src.splitlines():
        s = line.strip()
        if s.startswith("*") or s.startswith("/*") or s.startswith("//"):
            continue
        out.append(line)
    return "\n".join(out)


def sim_keys():
    body = code_only(io.open(SIM_OFFBOOK, encoding="utf-8").read())
    m = re.search(r"export const OFF_BOOK_KEYS[^=]*=\s*\[(.*?)\]", body, re.S)
    return re.findall(r'"([A-Za-z][A-Za-z0-9_]*)"', m.group(1)) if m else []


def git_diff_lines(paths):
    r = subprocess.run(["git", "diff", "--numstat", BASE_COMMIT, "--"] + paths,
                       cwd=ROOT, capture_output=True, text=True)
    return [ln for ln in (r.stdout or "").splitlines() if ln.strip()]


def boot(pg, url):
    pg.goto(url, wait_until="load")
    # 批 MB50' 起：新档首屏要等玩家第一次点按才拉 Phaser（canvas 随之出现）；探针模拟这次交互信号。
    pg.evaluate("window.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))")
    pg.wait_for_selector("#game canvas", timeout=25000)
    pg.wait_for_timeout(1200)


def open_shop(pg):
    if pg.locator("button[data-open]").count():
        stalls = pg.locator("[data-site]")
        if stalls.count():
            stalls.first.click()
            pg.wait_for_timeout(200)
        btn = pg.locator("button[data-open]")
        if btn.count() and btn.first.is_enabled():
            btn.first.click()
        pg.wait_for_timeout(800)


def open_tab(pg, name):
    for sel in ('[data-tab2="%s"]' % name, '[data-tab="%s"]' % name):
        if pg.locator(sel).count():
            pg.evaluate("(s) => { const el = document.querySelector(s); if (el) el.click(); }", sel)
            pg.wait_for_timeout(700)
            return True
    return False


def reopen_ledger(pg):
    open_tab(pg, "shop")
    pg.wait_for_timeout(250)
    return open_tab(pg, "ledger")


def seed_month(pg, month):
    return pg.evaluate(
        """(m) => {
             const s = window.__laoyou && window.__laoyou.state;
             if (!s) return { err: '没有 window.__laoyou.state' };
             if (s.months.length === 0) s.months.push(m);          // 只放一条，别叠加
             if (window.__laoyou.refresh) window.__laoyou.refresh();
             return { n: s.months.length };
           }""", month)


def read_total(pg):
    """读第一条月报的「账外五笔」与合计行（含取整提示）。"""
    return pg.evaluate(
        """() => {
             const num = (t) => { const m = /¥\\s*(-?[\\d,]+(?:\\.\\d+)?)/.exec(t || '');
                                  return m ? Number(m[1].replace(/,/g, '')) : null; };
             const split = document.querySelector('[data-month-split]');
             const total = document.querySelector('[data-month-total]');
             const cells = split ? [...split.querySelectorAll('[data-off]')] : [];
             const note = document.querySelector('[data-month-round]');
             return {
               keys: cells.map((c) => c.getAttribute('data-off')),
               labels: cells.map((c) => (c.textContent || '').replace(/¥\\s*-?[\\d,]+(?:\\.\\d+)?/, '').trim()),
               values: cells.map((c) => num(c.textContent)),
               totalText: total ? String(total.textContent).trim() : '',
               hasNote: !!note,
               noteText: note ? String(note.textContent).trim() : '',
               totalNums: total ? [...String(total.textContent).matchAll(/¥\\s*(-?[\\d,]+(?:\\.\\d+)?)/g)]
                                    .map((m) => Number(m[1].replace(/,/g, ''))) : [],
             };
           }""")


def runtime(p, url):
    """`p` 是外面已经进好的 playwright 句柄（**别在这里再 `sync_playwright()`**：
    Sync API 套在 asyncio 循环里会直接抛 "using Playwright Sync API inside the asyncio loop"）。"""
    br = p.chromium.launch()
    pg = br.new_page(viewport={"width": 1440, "height": 900})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    try:
        boot(pg, url)
        open_shop(pg)

        v, why = _T.check_tree(pg)
        ok("z_tree_assert", v, why)

        keys = sim_keys()

        # ── 整数局面（P1129 的「不许响」那一侧） ──
        seed_month(pg, INT_MONTH)
        reopen_ledger(pg)
        intd = read_total(pg)
        ok("b_rows_match_keys",
           [str(k) for k in intd["keys"]] == keys and len(keys) == 5,
           "sim 清单 %s · DOM %s · 文案 %s" % (keys, intd["keys"], intd["labels"]))
        ok("c_round_note_absent",
           intd["hasNote"] is False and ("账外五笔" in intd["totalText"]),
           "有提示=%s · 合计行「%s」" % (intd["hasNote"], intd["totalText"]))
        raw = intd["totalNums"]
        ok("e_total_text_intact",
           len(raw) >= 4 and raw[0] == 20_000 + INT_OFF_SUM
           and raw[1] == 20_000 and raw[2] == INT_OFF_SUM
           and "（营收" in intd["totalText"] and "+ 账外五笔 " in intd["totalText"]
           and "· 其中分店" in intd["totalText"],
           "数字 %s（应 [%d, 20000, %d, …]）" % (raw, 20_000 + INT_OFF_SUM, INT_OFF_SUM))
        pg.screenshot(path=os.path.join(EVID, "w1-ledger-int.png"), full_page=False)

        # ── 带半元局面（P1129 的「必须响」那一侧） ──
        pg.evaluate("""(m) => {
             const s = window.__laoyou.state;
             s.months = [m];
             if (window.__laoyou.refresh) window.__laoyou.refresh();
           }""", HALF_MONTH)
        reopen_ledger(pg)
        half = read_total(pg)
        rounded_total = round(20_000 + HALF_OFF_SUM)
        ok("d_round_note_present",
           half["hasNote"] is True
           and ("差 ¥%d" % HALF_DIFF) in half["noteText"]
           and half["totalNums"] and half["totalNums"][0] == rounded_total,
           "提示「%s」· 合计 %s（应 ¥%d）· 逐行取整和 %d"
           % (half["noteText"], half["totalNums"][:1], rounded_total, HALF_ROW_ROUNDED))
        pg.screenshot(path=os.path.join(EVID, "w1-ledger-half.png"), full_page=False)

        ok("g_no_pageerror", not errs, "pageerror %d 条 %s" % (len(errs), errs[:2]))
    finally:
        br.close()


def mutate(p, url, tag):
    """判别力自证：改坏一处 → 对应判据必须红；还原 → 绿。"""
    if tag == "table":
        path, pat, rep = UI_LEDGER, "MONTH_OFF_BOOK_ROWS", "MONTH_OFF_BOOK_ROWS"
        src = io.open(path, encoding="utf-8").read()
        # 注意：声明跨行且类型里带 `;`（`{ key: OffBookKey; label: string }[]`），
        # 所以不能用 `[^;]*?` —— 会用"声明没找到"把判别力检查悄悄跳过（本批踩过一次）。
        bad = re.sub(
            r"export const MONTH_OFF_BOOK_ROWS[\s\S]*?=\s*OFF_BOOK_KEYS\.map\([\s\S]*?\n\);",
            'export const MONTH_OFF_BOOK_ROWS: { key: OffBookKey; label: string }[] = [\n'
            '  { key: "retailRevenue", label: OFF_BOOK_LABELS.retailRevenue },\n'
            '  { key: "packRevenue", label: OFF_BOOK_LABELS.packRevenue },\n'
            '  { key: "eventCash", label: OFF_BOOK_LABELS.eventCash },\n'
            '  { key: "giftReceived", label: OFF_BOOK_LABELS.giftReceived },\n'
            '];', src, flags=re.S)
        if bad == src:
            ok("h_discriminative", False, "没找到 MONTH_OFF_BOOK_ROWS 的派生写法，改不动（判据本身要修）")
            return
        io.open(path, "w", encoding="utf-8", newline="").write(bad)
    else:
        path = UI_LEDGER
        src = io.open(path, encoding="utf-8").read()
        bad = src.replace("  if (diff === 0) return null;",
                          '  if (diff === 0) return "合计按未取整累加，与逐行相加差 ¥1";')
        if bad == src:
            ok("h_discriminative", False, "没找到 `if (diff === 0) return null;`，改不动（判据本身要修）")
            return
        io.open(path, "w", encoding="utf-8", newline="").write(bad)

    # 复算：把这一轮界的红项单收一份，别污染正式 checks。
    # ⚠️ 不能靠「新出现的 key」判定（键名不变，只是值变了 —— 本批踩过一次，红样被判成空）。
    saved = dict(checks)
    red = {}
    try:
        runtime(p, url)
        red = {k: v for k, v in checks.items() if not v}
    finally:
        io.open(path, "w", encoding="utf-8", newline="").write(src)
        checks.clear()
        checks.update(saved)
    want = "b_rows_match_keys" if tag == "table" else "c_round_note_absent"
    red_line = [k for k, v in red.items() if not v]
    ok("h_discriminative", want in red_line,
       "改坏「%s」后红的项 %s（应含 %s）" % (tag, red_line, want))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4247/")
    ap.add_argument("--mutate", choices=["table", "round"], default=None)
    args = ap.parse_args()
    os.makedirs(EVID, exist_ok=True)
    probe_watchdog.arm("mb45")

    # ── 源码面（跑浏览器前先看一眼） ──
    ui = code_only(io.open(UI_LEDGER, encoding="utf-8").read())
    sim = code_only(io.open(SIM_OFFBOOK, encoding="utf-8").read())
    ok("a_single_source",
       ("export const OFF_BOOK_KEYS" in sim)
       and ("OFF_BOOK_KEYS = [" not in ui)
       and ('from "../../sim/offbook"' in ui),
       "sim 有真源=%s · ui 无字面量=%s · ui 是 re-export=%s"
       % ("export const OFF_BOOK_KEYS" in sim, "OFF_BOOK_KEYS = [" not in ui,
          'from "../../sim/offbook"' in ui))
    diffs = git_diff_lines(["game/src/sim/ledger.ts", "game/src/sim/state.ts", "game/src/sim/save.ts"])
    ok("f_sim_untouched", diffs == [], "对 %s diff：%d 行 %s" % (BASE_COMMIT, len(diffs), diffs[:3]))

    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        runtime(p, args.url)
        if args.mutate:
            mutate(p, args.url, args.mutate)

    io.open(os.path.join(EVID, "mb45-probe.json"), "w", encoding="utf-8").write(
        json.dumps({"checks": checks, "detail": detail}, ensure_ascii=False, indent=1))
    bad = [k for k, v in checks.items() if not v]
    print("\n%d 项 %d 过 %d 红" % (len(checks), len(checks) - len(bad), len(bad)), flush=True)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
