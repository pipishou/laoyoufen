# -*- coding: utf-8 -*-
"""批 MB23′ 探针（P933）：「约好的账」上打烊单。

缺口原文：后续事件只在到期那天的弹窗里露一次脸，弹窗一关就看不到「我约了谁、哪天来」。
本批只加显示（dayNote.ts 的第 5 个 hint），不改队列语义、不加存档字段、不动经济。

判据（对应任务书第 3 节）：
  A 源码：hint 从 state.events.queue 来；dayNoteOf 接上它；hud 的调用点没被改（本批禁区）。
  B 真跑：src/ui/dayNote.test.ts + tools/mb23c.test.ts 全过（≥43 条）。
  C 运行时：真页面上塞两条 → 行出现、日期与标题对；塞五条 → 只列 3 条 + 「还有 N 条」；
           塞一条过期的 → 不列。
  D 判别力：队列清空 → 同一张打烊单上那行消失（其余日注还在）。
  E 经济未动：同一次同步块里现金/声望前后不变；git 改动只落在本批允许的文件里。

用法：
    python -X utf8 tools/gate/mb23c_probe.py --url http://localhost:4249/
    python -X utf8 tools/gate/mb23c_probe.py --skip-runs   # 只跑源码/测试判据
"""
import argparse
import io
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
GAME = os.path.join(ROOT, "game")
DAYNOTE_TS = os.path.join(GAME, "src", "ui", "dayNote.ts")
HUD_TS = os.path.join(GAME, "src", "ui", "hud.ts")
EVIDENCE = os.path.join(GAME, "data", "evidence", "mb23c-2026-12-10")
OUT = os.path.join(EVIDENCE, "probe")
SHOT = os.path.join(EVIDENCE, "mb23c-daybook.png")
URL = "http://localhost:4249/"
HUD_CALL = "dayNoteOf(rep, score.margin, undefined, expandHintOf(s), waitHintOf(s));"

# 本批允许出现的改动（任务书 §4）；sim/** 只要动一个字节就会在这里红
ALLOWED_FILES = {
    "game/src/ui/dayNote.ts",
    "game/src/ui/dayNote.test.ts",
    "game/tools/mb23c.test.ts",
    "tools/gate/mb23c_probe.py",
    "docs/约好的账上打烊单P933-2026-12-10.md",
    ".junshi/handoff/fork49-DELIVER.md",
}
ALLOWED_PREFIX = ("game/data/evidence/mb23c-2026-12-10/",)

CHECKS = []


def check(name, ok, detail=""):
    CHECKS.append({"name": name, "ok": bool(ok), "detail": detail})
    return bool(ok)


def read(path):
    with io.open(path, encoding="utf-8") as f:
        return f.read().replace("\r\n", "\n")


# ---------------- A 组：源码契约 ----------------

def part_source():
    src = read(DAYNOTE_TS)
    check(
        "a_book_hint",
        "export function bookHintOf(state: GameState): DayBookEntry[]" in src
        and "state.events.queue.map" in src
        and "EVENTS_BY_ID.get(q.id)?.title" in src,
        "bookHintOf 只读 state.events.queue，id 翻成人话标题",
    )
    check(
        "a_wiring",
        "book: bookHintOf(state)," in src
        and "bookClause(rep, wait?.book)" in src
        and HUD_CALL in read(HUD_TS),
        "queue 搭 waitHintOf 进 dayNoteOf；hud.ts 调用点一字未改（本批禁区）",
    )


# ---------------- B 组：真跑单测 ----------------

def part_tests():
    proc = subprocess.run(
        ["npx", "vitest", "run", "--no-file-parallelism", "src/ui/dayNote.test.ts", "tools/mb23c.test.ts"],
        cwd=GAME, capture_output=True, text=True, encoding="utf-8",
        errors="replace", shell=True,
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    m = re.search(r"Tests\s+(\d+)\s+passed", out)
    n = int(m.group(1)) if m else 0
    check("b_tests", n >= 43 and "failed" not in out, "dayNote+mb23c %d passed（要求 ≥43）" % n)


# ---------------- 运行时：一次同步块跑完四个场景 ----------------
# 全部在一个 evaluate 里做完：中间不给 tick 插进来的机会，现金读数才是「渲染前后」而不是「玩了一会儿」。

ENTER = """
() => {
  const card = document.querySelector('.sitecard[data-site="alley"]');
  if (card) card.click();
  const chip = document.querySelector('[data-chips] .chip');
  if (chip) chip.click();
  const go = document.querySelector('[data-open]');
  if (go) go.click();
  return 'ok';
}
"""

ROUND = """
() => {
  const L = window.__laoyou;
  const s = L.state;
  const today = s.month * 30 + (s.day - 1);
  const note = () => (document.querySelector('[data-day-note]') || {}).textContent || '';
  const set = (entries) => {
    s.events.queue = entries.map(([d, id]) => ({ day: today + d, id }));
    L.refresh();
    return note();
  };
  const cash0 = s.cash, rep0 = s.reputation;
  s.dayReport = { month: s.month, day: s.day, revenue: 240, served: 20, lost: 0,
                  avgSat: 60, price: s.price, taste: 70, cash: s.cash };
  L.refresh();
  const hidden0 = document.querySelector('.dayreport').hidden;

  const two = set([[2, "fu_night_crowd"], [5, "fu_classmate_back"]]);
  const five = set([[1, "fu_bamboo_visit"], [2, "fu_blogger_post"], [3, "fu_night_crowd"],
                    [4, "fu_classmate_back"], [5, "fu_spice_bill"]]);
  const expired = set([[-1, "fu_night_crowd"]]);   // 昨天约的：正在被处理，不该再列
  const cleared = set([]);                        // D：只把 hint 清空
  set([[2, "fu_night_crowd"], [5, "fu_classmate_back"]]);  // 截图用

  return { today, hidden0, two, five, expired, cleared,
           cash0, cash1: s.cash, rep0, rep1: s.reputation };
}
"""

CLEAR = """
() => {
  const L = window.__laoyou;
  L.state.events.queue = [];
  L.refresh();
  return 'ok';
}
"""


def part_runtime(browser):
    ctx = browser.new_context(viewport={"width": 1280, "height": 720})
    pg = ctx.new_page()
    pg.goto(URL, wait_until="domcontentloaded")
    pg.wait_for_selector(".sitecard", timeout=20000)
    pg.evaluate(ENTER)
    pg.wait_for_timeout(400)
    pg.evaluate("() => document.querySelector('[data-openpill]')?.click()")
    pg.wait_for_function("() => window.__laoyou && window.__laoyou.state.phase === 'open'", timeout=15000)

    r = pg.evaluate(ROUND)
    pg.screenshot(path=SHOT)
    pg.evaluate(CLEAR)

    check(
        "c_two_entries",
        "约好的账：" in r["two"] and "后天 · 夜市开档" in r["two"] and "5 天后 · 老同学又来了" in r["two"],
        "两条：「%s」" % r["two"][-72:],
    )
    check(
        "c_three_cap",
        "还有 2 条" in r["five"] and r["five"].count(" · ") == 3
        and "老同学又来了" not in r["five"] and "香料账来了" not in r["five"],
        "五条只列最近三条：「%s」" % r["five"][-84:],
    )
    check(
        "c_expired_skipped",
        "约好的账" not in r["expired"] and "夜市开档" not in r["expired"],
        "昨天约的那条不列：「%s」" % r["expired"][-60:],
    )
    check(
        "c_report_shown",
        r["hidden0"] is False,
        "有日结单时 .dayreport 是露出来的（hidden=%s）" % r["hidden0"],
    )
    # D 判别力：同一张单、同一个 rep，只把队列清空
    check(
        "d_row_disappears",
        "约好的账" not in r["cleared"] and "今天站住了" in r["cleared"],
        "清空后日注还在、约好的账那行没了：「%s」" % r["cleared"],
    )
    check(
        "e_cash_untouched",
        r["cash0"] == r["cash1"] and r["rep0"] == r["rep1"],
        "同一次同步块里：现金 %s→%s · 声望 %s→%s" % (r["cash0"], r["cash1"], r["rep0"], r["rep1"]),
    )
    ctx.close()


# ---------------- E 组：改动只落在允许的文件 ----------------

def part_scope():
    # 合并进 main 之后工作树里还有别人的改动，所以只数「自己那次提交」改了哪些文件
    # （批 MB23′ 合并后修：原来用 `git status` 数，一合并就把主窗的文件算成越界）
    own = os.environ.get("MB23C_COMMIT", "960f057")
    status = subprocess.run(
        ["git", "-c", "core.quotepath=false", "show", "--name-only", "--format=", own],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    changed = []
    for line in (status.stdout or "").splitlines():
        if line.strip():
            changed.append(line.strip().strip('"'))
    outside = [p for p in changed if p not in ALLOWED_FILES and not p.startswith(ALLOWED_PREFIX)]
    check(
        "e_scope_only_owned_files",
        not outside,
        "越界改动：%s" % (outside or "无（只动了本批允许的文件）"),
    )


def part_selfcheck(out_dir):
    # 探针自己的输出：证据目录可写。probe.json 由 main 写完后再读回校验（读不回就非零退出）。
    ok = True
    try:
        tmp = os.path.join(out_dir, ".writecheck")
        with io.open(tmp, "w", encoding="utf-8") as f:
            f.write("ok")
        os.remove(tmp)
    except OSError:
        ok = False
    check("e_probe_json", ok, "证据目录可写：%s" % out_dir)


def main():
    global URL, OUT
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--out-dir", default=OUT)
    ap.add_argument("--skip-runs", action="store_true", help="只跑源码/测试判据（不起浏览器）")
    args = ap.parse_args()
    URL = args.url
    OUT = args.out_dir
    os.makedirs(OUT, exist_ok=True)
    json_path = os.path.join(OUT, "probe.json")

    part_source()
    part_tests()
    if not args.skip_runs:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                part_runtime(browser)
            finally:
                browser.close()
        part_scope()
    part_selfcheck(OUT)

    with io.open(json_path, "w", encoding="utf-8") as f:
        json.dump({"url": URL, "checks": CHECKS}, f, ensure_ascii=False, indent=2)
    with io.open(json_path, encoding="utf-8") as f:
        disk = json.load(f)
    if len(disk.get("checks", [])) != len(CHECKS):
        print("✗ probe.json 读回不一致：%s" % json_path)
        return 1

    bad = [c for c in CHECKS if not c["ok"]]
    for c in CHECKS:
        print("%s %s · %s" % ("✓" if c["ok"] else "✗", c["name"], c["detail"]))
    print("%d/%d true · %s" % (len(CHECKS) - len(bad), len(CHECKS), URL))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
