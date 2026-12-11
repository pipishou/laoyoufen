#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""批 MB25' 探针（fork55 · P973 / P972 / P974）：日历反算 + 账本「街上听来的」历史。

跑法（本窗 dev 端口 4251；本窗禁 build，所以用 dev 而不是 preview）：
    cd game && npx vite --port 4251 --strictPort
    python -X utf8 tools/gate/mb25d_probe.py --url http://localhost:4251/

判据：
  A 源码 5 条 —— dayParts / CalendarDay 导出、dayIndex 一个字节没动、账本行标题走 dayParts、
                streetLogSec 里没有第二套日历、ledger.test.ts 的 5 行断言已放宽；
  B 真跑测试 1 条 —— calendar.test.ts + ledger.test.ts + tools/mb25d.test.ts 全绿；
  C 运行时 4 条 —— 两条让位（今天 + 3 天前）都在、日期与 python 独立复算一致、今天那条标「今天」；
                收起态 5 条 + 提示行带 data-act="ledgermore"；跨年（绝对日 360）读成「1 月 1 日」；
                375x667 与 320x640 两档不横向溢出；
  D 判别力 3 条 —— 把 dayParts 的 +1 改坏 ⇒ calendar.test.ts 必红，还原后字节一致且复绿；
                把「今天」挪到另一天（state.day 换）⇒ 标记跟着走；删掉今天那条 ⇒ 整段不再出现「今天」；
  E 边界 1 条 —— 改动路径全部落在归属表内（tools/gate/OWNERS.md）。
      批 MB27′（P995）起按「窗位↔文件」表过滤：单写口与表外路径算越界；
      命中 [gate-probes] / [shared] 与本窗（W3）写入面不算；别的窗的写入面算越界。

说明：展开态（toggleLedgerMore）由主窗接线（P975），本探针只钉提示行上的
data-act="ledgermore" 已经印好，不假装点击能展开。
"""
import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import sys

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import probe_owner_check as _OWN  # 批 MB27′ · P995：越界判据按 tools/gate/OWNERS.md 过滤
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
EVID = os.path.join(GAME, "data", "evidence", "mb25d-2026-12-11")
os.makedirs(EVID, exist_ok=True)
BASE = "047420f"

checks = {}
detail = {}


def ok(name, cond, note=""):
    checks[name] = bool(cond)
    detail[name] = note
    print(("PASS " if cond else "FAIL ") + name + (("  · " + note) if note else ""))


def read(rel):
    with io.open(os.path.join(GAME, rel), encoding="utf-8") as f:
        return f.read()


def git(*args):
    p = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "").strip(), (p.stderr or "").strip()


# ───────────────────────── python 独立复算（不 import TS） ─────────────────────────
DAYS_PER_MONTH = 30
MONTHS_PER_YEAR = 12


def day_index(month, day):
    return month * DAYS_PER_MONTH + (day - 1)


def day_parts(abs_day):
    month0 = abs_day // DAYS_PER_MONTH
    return {
        "index": abs_day,
        "year": month0 // MONTHS_PER_YEAR + 1,
        "month": month0 % MONTHS_PER_YEAR + 1,
        "day": abs_day % DAYS_PER_MONTH + 1,
    }


def when_text(abs_day, today):
    p = day_parts(abs_day)
    return "%d 月 %d 日%s" % (p["month"], p["day"], " · 今天" if abs_day == today else "")


def expect_title(abs_day, today, title):
    return "第 %d 天 · %s · %s" % (abs_day + 1, when_text(abs_day, today), title)


# ───────────────────────── A. 源码 ─────────────────────────
def source_checks():
    cal = read(os.path.join("src", "sim", "calendar.ts"))
    led = read(os.path.join("src", "ui", "panels", "ledger.ts"))
    tst = read(os.path.join("src", "ui", "panels", "ledger.test.ts"))

    ok("a_dayparts_exported",
       ("export interface CalendarDay" in cal) and ("export function dayParts(absDay: number): CalendarDay" in cal),
       "calendar.ts 导出 CalendarDay + dayParts(absDay): CalendarDay")

    rc, base_cal, _ = git("show", BASE + ":game/src/sim/calendar.ts")
    base_line = next((ln.strip() for ln in base_cal.splitlines() if "return month * DAYS_PER_MONTH" in ln), "")
    now_line = next((ln.strip() for ln in cal.splitlines() if "return month * DAYS_PER_MONTH" in ln), "")
    ok("a_dayindex_untouched",
       rc == 0 and base_line != "" and base_line == now_line
       and "export function dayIndex(month: number, day: number): number {" in cal,
       "dayIndex 与 %s 逐字相同：%s" % (BASE, now_line))

    ok("a_ledger_uses_dayparts",
       ("dayParts" in led) and ("evlogWhen(row.day, today)" in led)
       and ('data-act="ledgermore"' in led) and ("dayIndex(s.month, s.day)" in led),
       "账本行标题走 evlogWhen → dayParts；提示行印了 data-act=\"ledgermore\"")

    seg = led
    if "function streetLogSec" in led and "function investLedgerSec" in led:
        seg = led.split("function streetLogSec", 1)[1].split("function investLedgerSec", 1)[0]
    banned = [t for t in ("DAYS_PER_MONTH", "MONTHS_PER_YEAR", "/ 30", "% 12", "Math.floor(row.day")
              if t in seg]
    ok("a_no_second_calendar", not banned,
       "streetLogSec 片段里没有第二套日历（命中：%s）" % (", ".join(banned) or "无"))

    ok("a_ledger_test_relaxed",
       ("toBeLessThanOrEqual(COLLAPSED)" in tst) and ("data-evlog-more" in tst)
       and ("收起（只留最近 5 条）" in tst),
       "ledger.test.ts：≤ 收起上限 + 提示行 + 展开态用例都在")


# ───────────────────────── B. 真跑测试 ─────────────────────────
def run_vitest(files):
    p = subprocess.run(["npx.cmd", "vitest", "run", "--no-file-parallelism", *files],
                       cwd=GAME, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    out = (p.stdout or "") + (p.stderr or "")
    tail = [ln.strip() for ln in out.splitlines() if ln.strip().startswith("Tests")]
    return p.returncode, (tail[-1] if tail else "rc=%d" % p.returncode), out


def test_checks():
    rc, tail, _ = run_vitest(["src/sim/calendar.test.ts", "src/ui/panels/ledger.test.ts",
                              "tools/mb25d.test.ts"])
    ok("b_tests_pass", rc == 0 and tail.startswith("Tests"), tail)


# ───────────────────────── E. 边界 ─────────────────────────
ALLOWED = [
    "game/src/sim/calendar.ts",
    "game/src/sim/calendar.test.ts",
    "game/src/ui/panels/ledger.ts",
    "game/src/ui/panels/ledger.test.ts",
    "game/tools/mb25d.test.ts",
    "tools/gate/mb25d_probe.py",
    "docs/日历反算与账本历史MB25′-2026-12-11.md",
    "game/data/evidence/mb25d-2026-12-11/",
]


# 噪声：证据图、临时脚本、账本/文档、别的窗的探针，都不是「越界」
NOISE = ("game/data/evidence/", ".tmp_", ".junshi/", "docs/", "tools/gate/")
# 主窗的接线面：账本提示行点下去要有人接（P975），这块归主窗
WIRING = ("game/src/main.ts", "game/src/ui/panels.ts",
          "game/src/ui/panels/dispatch.ts", "game/src/ui/panels/types.ts")


def _paths_from_worktree():
    paths = []
    for args in (("diff", "--name-only"), ("diff", "--name-only", "--cached"),
                 ("ls-files", "--others", "--exclude-standard")):
        _rc, out, _err = git(*args)
        for ln in out.splitlines():
            if ln.strip():
                paths.append(ln.strip().replace(os.sep, "/"))
    return paths


def _paths_from_commit(sha):
    rc, out, _err = git("show", "--name-only", "--format=", sha)
    if rc != 0:
        return None
    return [ln.strip().replace(os.sep, "/") for ln in out.splitlines() if ln.strip()]


def boundary_checks():
    """--commit：只数那一次提交；默认：工作树。

    越界口径（批 MB27′ · P995）：按 tools/gate/OWNERS.md 归属表过滤 ——
    单写口（账本 / ACCEPTANCE / deploy）与表外路径算越界（先于噪声判）；
    命中 [gate-probes] / [shared] 与本窗（W3）写入面不算越界；别的窗的写入面算越界。判据强度不降：
    复验样本 --commit b58c3b0（改了 game/src/sim/customer.ts）必红、
    --commit ecf8c84（动了单写口）必红、--commit bfedd13（全在共享与本窗面内）必绿。
    """
    if COMMIT:
        paths = _paths_from_commit(COMMIT)
        if paths is None:
            ok("e_boundary_respected", False, "取不到提交 %s 的文件清单" % COMMIT)
            return
        mode = "commit %s" % COMMIT[:7]
    else:
        paths = _paths_from_worktree()
        mode = "worktree（只判产品代码）"
    scoped = [p for p in paths if not p.startswith(NOISE)]
    if not COMMIT:
        scoped = [p for p in scoped if p.startswith("game/src/")]
        # 主窗接线面（P975）：不是副窗3 的活，任务书里明写不许碰，合并后放过
        scoped = [p for p in scoped if p not in WIRING]
    # 批 MB27′ · P995：按归属表判越界（单写口先于噪声判），不再只认本窗那一次提交
    bad, notes, kinds = _OWN.judge(paths, own=ALLOWED, drop=NOISE, window="W3")
    extra = notes or bad
    scoped = paths
    ok("e_boundary_respected", not extra,
       "%s 判 %d 个路径（原 %d），越界：%s"
       % (mode, len(scoped), len(paths), ", ".join(extra) or "无"))


# ───────────────────────── 真界面 ─────────────────────────
SET = """
(cfg) => {
  const L = window.__laoyou;
  if (!L) return 'no-hook';
  if (typeof cfg.month === 'number') L.state.month = cfg.month;
  if (typeof cfg.day === 'number') L.state.day = cfg.day;
  L.state.events.log = cfg.rows;
  L.refresh();
  return 'set:' + cfg.rows.length;
}
"""

READ = """
() => {
  const L = window.__laoyou;
  const st = L ? L.state : null;
  const today = st ? (st.month * 30 + (st.day - 1)) : -1;
  const box = (el) => el ? { sw: el.scrollWidth, cw: el.clientWidth } : null;
  const sec = document.querySelector('[data-evlog]');
  const pane = box(document.querySelector('[data-pane="ledger"]'));
  if (!sec) return { present: false, today: today, rows: [], hint: '', hintAct: '', head: '', sec: null, pane: pane };
  const rows = [...sec.querySelectorAll('[data-evlog-row]')].map((r) => {
    const name = r.querySelector('.lname');
    const body = r.querySelector('.lmeta');
    return {
      title: name ? (name.textContent || '') : '',
      body: body ? (body.textContent || '') : '',
      row: box(r), nameBox: box(name), bodyBox: box(body),
    };
  });
  const hintEl = sec.querySelector('[data-evlog-more]');
  const head = sec.querySelector('.sechd');
  return {
    present: true, today: today, rows: rows,
    hint: hintEl ? (hintEl.textContent || '') : '',
    hintAct: hintEl ? (hintEl.getAttribute('data-act') || '') : '',
    head: head ? (head.textContent || '') : '',
    sec: box(sec), pane: pane,
  };
}
"""

LONG = "今天剧本幕《雨天》让位给后续《台风过境》，" * 4


def boot(pg):
    pg.wait_for_timeout(900)
    pg.click('.sitecard[data-site="alley"]')
    pg.wait_for_timeout(220)
    pg.click("[data-chips] .chip")
    pg.wait_for_timeout(160)
    pg.click("[data-open]")
    pg.wait_for_timeout(700)
    if pg.query_selector(".gbtn.ghost"):
        pg.click(".gbtn.ghost")
        pg.wait_for_timeout(700)


def open_ledger(pg):
    pg.click('[data-tab="ledger"]')
    pg.wait_for_timeout(350)


def set_and_read(pg, cfg, tries=3):
    """塞状态 + 读回；时钟可能在走，不一致就重来（最多 tries 次）。"""
    rd = None
    for _ in range(tries):
        pg.evaluate(SET, cfg)
        pg.wait_for_timeout(320)
        rd = pg.evaluate(READ)
        if rd.get("present") and rd.get("today") == day_index(cfg["month"], cfg["day"]):
            return rd
    return rd


def no_overflow(rd):
    if not rd.get("present"):
        return False
    parts = [rd.get("sec"), rd.get("pane")] + [r.get(k) for r in rd["rows"] for k in ("row", "nameBox", "bodyBox")]
    for b in parts:
        if b and b.get("sw", 0) > b.get("cw", 0) + 1:
            return False
    return True


def runtime_checks(pg):
    open_ledger(pg)

    # ── C1：今天 + 3 天前两条让位都在，日期与 python 复算一致，今天那条标「今天」 ──
    two = [
        {"day": 9, "title": "让位", "result": "今天剧本幕《雨天》让位给后续《台风过境》"},
        {"day": 6, "title": "让位", "result": "三天前《晴天》让位给后续《台风过境》"},
    ]
    rd = set_and_read(pg, {"month": 0, "day": 10, "rows": two})
    today = rd.get("today", -1)
    titles = [r.get("title", "") for r in (rd.get("rows") or [])]
    want = [expect_title(9, today, "让位"), expect_title(6, today, "让位")]
    ok("c_two_yield_rows_with_dates",
       rd.get("present") and len(titles) == 2 and titles == want,
       "读到：%s（今天 = 绝对日 %d）" % (" | ".join(titles), today))
    ok("c_today_marked",
       len(titles) == 2 and ("今天" in titles[0]) and ("今天" not in titles[1]),
       "今天那条带「今天」，3 天前那条不带")
    pg.screenshot(path=os.path.join(EVID, "01-ledger-two-yield-rows.png"))

    # ── C2：收起态 5 条 + 提示行写清还剩几条 + data-act="ledgermore" ──
    twelve = [{"day": i, "title": "事%d" % i, "result": "结果%d" % i} for i in range(12)]
    rd = set_and_read(pg, {"month": 0, "day": 10, "rows": twelve})
    rows = rd.get("rows") or []
    ok("c_collapsed_cap_and_hint",
       len(rows) == 5 and ("卷宗里还有 7 条" in rd.get("hint", ""))
       and rd.get("hintAct") == "ledgermore" and ("最近 5 条" in rd.get("head", "")),
       "5 行；提示「%s」；data-act=%s；段头「%s」" % (rd.get("hint", ""), rd.get("hintAct", ""), rd.get("head", "")))
    pg.screenshot(path=os.path.join(EVID, "04-ledger-collapsed-hint.png"))

    # ── C3：跨年（绝对日 360 = 第 2 年 1 月 1 日） ──
    cross = [
        {"day": 360, "title": "让位", "result": "跨年那天《雨天》让位给后续《台风过境》"},
        {"day": 359, "title": "让位", "result": "去年最后一天《晴天》让位给后续《台风过境》"},
    ]
    rd = set_and_read(pg, {"month": 12, "day": 1, "rows": cross})
    today = rd.get("today", -1)
    titles = [r.get("title", "") for r in (rd.get("rows") or [])]
    want = [expect_title(360, today, "让位"), expect_title(359, today, "让位")]
    ok("c_cross_year_date",
       len(titles) == 2 and titles == want,
       "读到：%s" % (" | ".join(titles)))
    pg.screenshot(path=os.path.join(EVID, "03-ledger-cross-year.png"))

    # ── C4：两档窄屏不横向溢出 ──
    pg.evaluate(SET, {"month": 0, "day": 10,
                      "rows": [{"day": 30, "title": "让位", "result": LONG},
                               {"day": 29, "title": "一场暴雨", "result": LONG}]})
    pg.wait_for_timeout(320)
    sizes = []
    bad = []
    for w, h in ((375, 667), (320, 640)):
        pg.set_viewport_size({"width": w, "height": h})
        pg.wait_for_timeout(350)
        rd = pg.evaluate(READ)
        sizes.append("%dx%d:%s" % (w, h, "ok" if no_overflow(rd) else "OVERFLOW"))
        if not no_overflow(rd):
            bad.append((w, h))
    ok("c_no_overflow_narrow", not bad, "；".join(sizes))
    pg.set_viewport_size({"width": 375, "height": 667})
    pg.wait_for_timeout(300)

    # ── D2：「今天」跟着 state.day 走（不是写死在第一条） ──
    three = [
        {"day": 9, "title": "让位", "result": "《雨天》让位给后续《台风过境》"},
        {"day": 8, "title": "台风过境", "result": "风把招牌吹歪了"},
        {"day": 6, "title": "让位", "result": "《晴天》让位给后续《台风过境》"},
    ]
    rd = set_and_read(pg, {"month": 0, "day": 7, "rows": three})
    today = rd.get("today", -1)
    titles = [r.get("title", "") for r in (rd.get("rows") or [])]
    want = [expect_title(9, today, "让位"), expect_title(8, today, "台风过境"), expect_title(6, today, "让位")]
    ok("d_today_follows_state",
       titles == want and ("今天" in titles[2]) and ("今天" not in titles[0]) and ("今天" not in titles[1]),
       "今天挪到绝对日 %d 后：%s" % (today, " | ".join(titles)))

    # ── D3：删掉今天那条，整段不再出现「今天」 ──
    rd = set_and_read(pg, {"month": 0, "day": 10, "rows": [two[1]]})
    titles = [r.get("title", "") for r in (rd.get("rows") or [])]
    ok("d_no_today_when_absent",
       len(titles) == 1 and titles[0] == expect_title(6, rd.get("today", -1), "让位"),
       "只剩 3 天前那条：%s" % (" | ".join(titles)))
    pg.screenshot(path=os.path.join(EVID, "02-ledger-yield-3days-ago.png"))

    with io.open(os.path.join(EVID, "dom.txt"), "w", encoding="utf-8") as f:
        f.write(json.dumps({"two_yield": titles, "today": rd.get("today")},
                           ensure_ascii=False, indent=2))


# ───────────────────────── D1. 判别力：把反算改坏 ⇒ 测试必红，还原后字节一致 ─────────────────────────
def mutation_checks():
    path = os.path.join(GAME, "src", "sim", "calendar.ts")
    with io.open(path, "rb") as f:
        original = f.read()
    sha_before = hashlib.sha256(original).hexdigest()
    needle = b"(index % DAYS_PER_MONTH) + 1"
    mutated = original.replace(needle, b"(index % DAYS_PER_MONTH) + 2")
    ok("d_mutation_applied", mutated != original, "把 dayParts 的 +1 改成 +2")
    if mutated == original:
        return
    try:
        with io.open(path, "wb") as f:
            f.write(mutated)
        rc, tail, out = run_vitest(["src/sim/calendar.test.ts", "tools/mb25d.test.ts"])
        ok("d_broken_calendar_goes_red", rc != 0, "改坏后：rc=%d · %s" % (rc, tail))
    finally:
        with io.open(path, "wb") as f:
            f.write(original)
    with io.open(path, "rb") as f:
        now = f.read()
    ok("d_restored_bytes", hashlib.sha256(now).hexdigest() == sha_before,
       "还原后 sha256 与改前一致：%s" % sha_before[:16])
    rc, tail, _ = run_vitest(["src/sim/calendar.test.ts", "src/ui/panels/ledger.test.ts",
                              "tools/mb25d.test.ts"])
    ok("d_green_after_restore", rc == 0, "还原后复跑：%s" % tail)


COMMIT = os.environ.get("MB25D_COMMIT", "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4251/")
    ap.add_argument("--commit", default="",
                    help="只判这一次提交改了哪些路径（合并进 main 之后用）")
    args = ap.parse_args()
    global COMMIT
    if args.commit:
        COMMIT = args.commit

    source_checks()
    test_checks()
    boundary_checks()
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 375, "height": 667})
        pg.goto(args.url, wait_until="load")
        boot(pg)
        runtime_checks(pg)
        b.close()
    mutation_checks()

    bad = [k for k, v in checks.items() if not v]
    print("\n%d 项 · %d 过 · %d 红" % (len(checks), len(checks) - len(bad), len(bad)))
    if bad:
        print("红：" + ", ".join(bad))
    with io.open(os.path.join(EVID, "probe.json"), "w", encoding="utf-8") as f:
        json.dump({"checks": checks, "detail": detail}, f, ensure_ascii=False, indent=2)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
