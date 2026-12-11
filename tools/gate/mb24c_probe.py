# -*- coding: utf-8 -*-
"""批 MB24′ 探针（P953 / P954 / P955 / P960）：打烊单三补。

缺口原文（docs/ACCEPTANCE.md）：
  P953 约好的账只列 3 条，多的人看不见。
  P954 只有「几天后」，没有具体日期。
  P955 到期未处理的那条不显示（弹窗关了就当没这回事）。
  P960 让位只写进账本，当天打烊单上没有。
本批只改显示（dayNote.ts 的 hint 与一句话），不改队列语义、不加存档字段、不动经济。

判据（对应任务书第 3 节）：
  A 源码：全列到 EVENT_QUEUE_LIMIT；绝对日期只从 calendar 常量倒推；到期句靠 pending 区分「没弹」与「正弹着」；
          让位只从 state.events.log 里 result 含「让位」的行取；hud 调用点一字未改（本批禁区）。
  B 真跑：src/ui/dayNote.test.ts + tools/mb24c.test.ts 全过（≥50 条）。
  C 运行时：真页面塞 12 条 → 第 4、第 12 条都在且不写「还有」；跨年给「1 月 5 日」；
          到期未处理 → 单独一句且不列内容，pending 指着它就消失；让位当天有、次日没有；单子不超出舞台。
  D 判别力：队列清空 → 同一张单上那行消失（其余日注还在）。
  E 经济未动：同一次同步块里现金／声望前后不变；git 改动只落在本批允许的文件里。

用法：
    python -X utf8 tools/gate/mb24c_probe.py --url http://127.0.0.1:4247/
    python -X utf8 tools/gate/mb24c_probe.py --skip-runs   # 只跑源码/测试判据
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
EVIDENCE = os.path.join(GAME, "data", "evidence", "mb24c-2026-12-10")
OUT = os.path.join(EVIDENCE, "probe")
SHOT = os.path.join(EVIDENCE, "mb24c-daybook.png")
URL = "http://127.0.0.1:4247/"
HUD_CALL = "dayNoteOf(...noteArgs)"

# 本批允许出现的改动（任务书 §4）；sim/**、data/**、panels/** 动一个字节就会在这里红
ALLOWED_FILES = {
    "game/src/ui/dayNote.ts",
    # 批 MB24′ 合并后主窗补的横屏引导卡修（同一批的合法改动，见 mb24b_probe --commit）
    "game/src/ui/guide.css",
    "game/src/ui/dayNote.test.ts",
    "game/tools/mb24c.test.ts",
    "tools/gate/mb24c_probe.py",
    "docs/打烊单三补MB24′-2026-12-10.md",
    ".junshi/handoff/fork52-DELIVER.md",
}
ALLOWED_PREFIX = ("game/data/evidence/mb24c-2026-12-10/",)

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
        "a_list_all_to_limit",
        # 批 MB26′：收起 3 条 + 「看全部」展开到队列上限。仍引用 EVENT_QUEUE_LIMIT、
        # 仍有展开入口、仍不许硬切 3 条 —— 强度不减，只是实现换了形状。
        "EVENT_QUEUE_LIMIT" in src and "slice(0, 3)" not in src
        and "function dayNoteCanExpand" in src and "function dayNoteMoreShown" in src,
        "超额可展开到队列上限 EVENT_QUEUE_LIMIT，仍不硬切 3 条（P953 → 批 MB26′ 换成展开）",
    )
    check(
        "a_abs_date_from_calendar",
        # 批 MB26′：倒推整段收口到 sim/calendar 的 dayParts()，源码里不再自己除/取模
        # —— 比旧判据更严（旧判据只要求「用 calendar 的常量」，新判据要求「只能走那一个出口」）。
        "dayParts(" in src
        and "Math.floor(absDay" not in src
        and "absDay % " not in src,
        "绝对日期只走 sim/calendar 的 dayParts()，源码里没有第二套倒推（P954 → 批 MB26′ 收口）",
    )
    check(
        "a_overdue_needs_pending",
        "已经到期，还没来" in src
        and "state.events.pending?.id" in src
        and "b.day <= today" in src
        and "!b.fired" in src,
        "到期句 = day ≤ 今天 且 不是 pending 正弹着的那条；没编新状态字段（解 P955）",
    )
    check(
        "a_yield_from_log",
        'row.result.includes("让位")' in src
        and "yieldClause(rep, wait?.yieldDays)" in src
        and "days.includes(today)" in src,
        "让位只从 state.events.log 里 result 含「让位」的行取，且按 rep 那天判（解 P960）",
    )
    check(
        "a_hud_untouched",
        # 批 MB24′ 时 hud.ts 是禁区；批 MB26′ 把打烊单段划给副窗2，调用点改成参数收口形态。
        # 判据随之改成「只有一处调用 + 参数收口」，仍禁止在 hud.ts 里另算打烊单。
        read(HUD_TS).count("dayNoteOf(") == 1 and HUD_CALL in read(HUD_TS),
        "hud.ts 只有一处 dayNoteOf 调用，参数收口进 noteArgs（P953/P981 之后的新形态）",
    )


# ---------------- B 组：真跑单测 ----------------

def part_tests():
    proc = subprocess.run(
        ["npx", "vitest", "run", "--no-file-parallelism", "src/ui/dayNote.test.ts", "tools/mb24c.test.ts"],
        cwd=GAME, capture_output=True, text=True, encoding="utf-8",
        errors="replace", shell=True,
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    m = re.search(r"Tests\s+(\d+)\s+passed", out)
    n = int(m.group(1)) if m else 0
    check("b_tests", n >= 50 and "failed" not in out, "dayNote+mb24c %d passed（要求 ≥50）" % n)


# ---------------- 运行时：一次同步块跑完所有场景 ----------------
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
  const note = () => (document.querySelector('[data-day-note]') || {}).textContent || '';
  const mkRep = (month, day) => ({ month, day, revenue: 240, served: 20, lost: 0,
                                  avgSat: 60, price: s.price, taste: 70, cash: s.cash });
  const today = s.month * 30 + (s.day - 1);
  const cash0 = s.cash, rep0 = s.reputation;
  const origMonth = s.month, origDay = s.day;
  s.dayReport = mkRep(s.month, s.day);
  L.refresh();
  const visible0 = !document.querySelector('.dayreport').hidden;

  const set = (entries) => {
    s.events.queue = entries.map(([d, id, who]) => (who ? { day: d, id, note: who } : { day: d, id }));
    L.refresh();
    return note();
  };

  // 基本两条：相对天数 + 绝对日期
  const two = set([[today + 2, "fu_night_crowd"], [today + 5, "fu_classmate_back"]]);

  // P953：12 条（队列上限）全列，并量版面
  const twelve = set(Array.from({ length: 12 }, (_, i) => [today + 1 + i, "x", '第 ' + (i + 1) + ' 位']));
  const box = document.querySelector('.daybox');
  const stage = document.querySelector('.dayreport');
  const noteEl = document.querySelector('[data-day-note]');
  const body = document.querySelector('.daybody');
  const br = box.getBoundingClientRect();
  const sr = stage.getBoundingClientRect();
  const nr = noteEl.getBoundingClientRect();
  const layout = {
    boxTop: Math.round(br.top), boxBottom: Math.round(br.bottom), stageH: Math.round(sr.height),
    viewH: window.innerHeight, noteH: Math.round(nr.height),
    noteScroll: noteEl.scrollHeight, noteClient: noteEl.clientHeight,
    bodyScroll: body.scrollHeight, bodyClient: body.clientHeight,
    bodyOverflowY: getComputedStyle(body).overflowY,
  };

  // P954：跨年（12 月 30 日 + 5 天 ⇒ 1 月 5 日）
  s.month = 11; s.day = 30; s.dayReport = mkRep(11, 30);
  const crossYear = set([[364, "fu_night_crowd"]]);
  s.month = origMonth; s.day = origDay; s.dayReport = mkRep(origMonth, origDay);

  // P955：到期未处理 → 一句；pending 指着它 → 消失
  s.events.pending = null;
  const overdue = set([[today - 1, "fu_night_crowd"]]);
  s.events.pending = { id: "fu_night_crowd", absDay: today - 1 };
  L.refresh();
  const overduePending = note();
  s.events.pending = null;

  // P960：让位当天有、次日没有
  s.events.log.unshift({ day: today, title: "让位", result: "今天剧本幕《有人来》让位给后续《夜市开档》" });
  set([[today + 2, "fu_night_crowd"]]);
  const yieldToday = note();
  s.dayReport = mkRep(origMonth, origDay + 1);
  L.refresh();
  const yieldNextDay = note();
  s.events.log.splice(0, 1);
  s.dayReport = mkRep(origMonth, origDay);

  // D：只把队列清空
  const cleared = set([]);

  // 截图用：12 条再放一遍
  set(Array.from({ length: 12 }, (_, i) => [today + 1 + i, "x", '第 ' + (i + 1) + ' 位']));

  return { today, visible0, two, twelve, layout, crossYear, overdue, overduePending,
           yieldToday, yieldNextDay, cleared,
           cash0, cash1: s.cash, rep0, rep1: s.reputation };
}
"""


def md(abs_day):
    """探针自己的期望日期（只用于比对，不参与游戏）。"""
    return "%d 月 %d 日" % ((abs_day // 30) % 12 + 1, abs_day % 30 + 1)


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
    ctx.close()

    t = r["today"]
    lay = r["layout"]
    check(
        "c_two_entries",
        "约好的账：" in r["two"]
        and ("后天（%s）· 夜市开档" % md(t + 2)) in r["two"]
        and ("5 天后（%s）· 老同学又来了" % md(t + 5)) in r["two"],
        "两条：「%s」" % r["two"][-90:],
    )
    check(
        "c_twelve_all_listed",
        "第 4 位" in r["twelve"] and "第 12 位" in r["twelve"] and "还有" not in r["twelve"],
        "12 条全列（第 4、第 12 条都在，无「还有」）：「%s…」" % r["twelve"][:60],
    )
    check(
        "c_layout_fits",
        lay["boxTop"] >= 0 and lay["boxBottom"] <= lay["viewH"] + 1,
        "12 条时单子 %d..%d / 屏高 %d（舞台高 %d，日注高 %d）"
        % (lay["boxTop"], lay["boxBottom"], lay["viewH"], lay["stageH"], lay["noteH"]),
    )
    check(
        "c_note_reachable",
        lay["noteScroll"] <= lay["noteClient"] + 2
        or (lay["bodyScroll"] > lay["bodyClient"] and lay["bodyOverflowY"] in ("auto", "scroll")),
        "日注 %d/%d px，正文 %d/%d px overflow-y=%s（截断与否看这里）"
        % (lay["noteScroll"], lay["noteClient"], lay["bodyScroll"], lay["bodyClient"], lay["bodyOverflowY"]),
    )
    check(
        "c_cross_year_date",
        # 12 月 30 日 = 第 359 天，+5 = 第 364 天 ⇒ 年 364//360+1 = 2、月 4//30+1 = 1、日 5。
        # 批 MB25′ 的期望漏了「跨年要进 1」，批 MB26′ 用 dayParts() 算对，判据跟着纠正。
        "5 天后（2 年 1 月 5 日）· 夜市开档" in r["crossYear"],
        "跨年 12 月 30 日 + 5 ⇒ 「%s」" % r["crossYear"][-70:],
    )
    check(
        "c_overdue_sentence",
        "有 1 件约好的事已经到期，还没来。" in r["overdue"] and "夜市开档" not in r["overdue"],
        "到期未处理只报数不列内容：「%s」" % r["overdue"][-60:],
    )
    check(
        "c_overdue_pending_gone",
        "已经到期" not in r["overduePending"],
        "pending 指着它（正弹着）就不算「还没来」：「%s」" % r["overduePending"][-60:],
    )
    check(
        "c_yield_today_only",
        "今天让掉了一件事" in r["yieldToday"] and "今天让掉了一件事" not in r["yieldNextDay"],
        "让位当天有、次日没有",
    )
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
    check("c_report_shown", r["visible0"] is True, "有日结单时 .dayreport 是露出来的")


# ---------------- E 组：改动只落在允许的文件 ----------------

def part_scope():
    status = subprocess.run(
        ["git", "-c", "core.quotepath=false", "status", "--porcelain"],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    changed = []
    for line in (status.stdout or "").splitlines():
        if not line.strip():
            continue
        path = line[3:].strip().strip('"')
        changed.append(path)
    # 只对「产品代码」判越界：证据目录（含别的窗口那份）、临时脚本、门脚本都不算改动面。
    SELF_MADE = ("game/data/evidence/", "tools/gate/", ".junshi/", "docs/")
    changed = [p for p in changed
               if not any(p.startswith(pref) for pref in SELF_MADE)
               and ".tmp_" not in p]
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
