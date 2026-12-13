# -*- coding: utf-8 -*-
"""批 MB27′ 探针：P991（句中 id 不翻）· P994（兜底没线索）。

用法：
    python -X utf8 tools/gate/mb27_probe.py --url http://localhost:4247/

判据分五段：
  A 源码契约：句中 id 正则在、查不到整段退回、兜底线索那一支在、dayNote 不写状态
  B 单测：src/ui/dayNote.test.ts + src/data/people.test.ts + tools/mb27.test.ts 全过（≥57 条）
  C 真界面：把队列换成「人造未知 id」⇒ 打烊单文本不含下划线 id、兜底带「N 天前」、
            只有 1 条过期时老句逐字不变、扫描器本身有牙（塞一句带 id 的话必须报红）
  D 判别力：老写法（原样返回 / 不带线索）拿同一套判据必须红
  E pageerror 0 条

只连真界面读 DOM；不写存档字段、不动经济。
"""
import argparse
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mb25b_probe as M  # noqa: E402  复用开页流程
# --- 看门狗（P1055）：一支卡死不许静默挂住整批，详见 probe_watchdog.py ---
import probe_watchdog  # noqa: E402
if __name__ == "__main__":
    probe_watchdog.arm("mb27")

ROOT = M.ROOT
GAME = M.GAME
PEOPLE_TS = os.path.join(GAME, "src", "data", "people.ts")
DAYNOTE_TS = os.path.join(GAME, "src", "ui", "dayNote.ts")
EVID = os.path.join(GAME, "data", "evidence", "mb27-2026-12-12")
RESULTS = []

# 判据原话：打烊单任意输出里不出现 `_[a-z]` 形状的下划线 id
ID_LEAK = re.compile(r"[A-Za-z][A-Za-z0-9]*_[A-Za-z0-9_]+")
# 兜底的线索形状：天前 / 昨天 / 前天 / 天后 / 「M 月 D 日」
CLUE = re.compile(r"天前|昨天|前天|天后|月 \d+ 日")


def add(name, ok, note=""):
    RESULTS.append({"name": name, "ok": bool(ok), "note": str(note)})
    print("%-34s %s %s" % (name, "PASS" if ok else "FAIL", note))
    return ok


def code(path):
    return M.strip_comments(M.read(path))


# ---------------------------------------------------------------- A 源码契约
def part_a():
    ppl = code(PEOPLE_TS)
    note = code(DAYNOTE_TS)

    add("a_inline_id_regex",
        "INLINE_ID" in ppl and "(?:_[A-Za-z0-9]+)+" in ppl,
        "句中 id 正则带至少一个下划线")

    add("a_whole_string_fallback",
        "missing ? PERSON_FALLBACK" in ppl,
        "查不到 ⇒ 整段退回兜底（不是只换那一个 token）")

    add("a_plain_words_untouched",
        "ID_SHAPE.test(text)" in ppl and "personName(text)" in ppl,
        "整串 id 的老口径还在（人话原样通过）")

    add("a_clue_helper",
        "function daysAgoWords" in note and '"昨天"' in note and '"前天"' in note,
        "兜底线索的「几天前」自成一支援助函数")

    add("a_clue_at_fallback",
        "who === PERSON_FALLBACK ?" in note and "daysAgoWords(today - b.day)" in note,
        "点名那一行只在兜底时补线索（有名有姓的不动）")

    add("a_daynote_readonly",
        "events.queue =" not in note and "events.queue=" not in note,
        "dayNote.ts 只读队列，不写状态、不加存档字段")


# ---------------------------------------------------------------- B 单测
def part_b():
    cmd = [os.path.join(GAME, "node_modules", ".bin", "vitest.cmd"), "run",
           "--no-file-parallelism",
           "src/ui/dayNote.test.ts", "src/data/people.test.ts", "tools/mb27.test.ts"]
    r = subprocess.run(cmd, cwd=GAME, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", shell=True, timeout=900)
    out = (r.stdout or "") + (r.stderr or "")
    m = re.search(r"Tests\s+(\d+) passed", out)
    passed = int(m.group(1)) if m else 0
    add("b_unit_tests", passed >= 57 and "failed" not in out.split("Duration")[0],
        "%d passed（判据 ≥57：dayNote 46 + people 9 + mb27 11）" % passed)
    return out


# ---------------------------------------------------------------- C 真界面
JS_QUEUE = """
(rows) => {
  const s = window.__laoyou.state;
  const today = s.month * 30 + s.day - 1;
  s.events.queue = rows.map((r) => ({ day: today + r[0], id: r[1] }));
  s.events.pending = null;
  s.dayReport = { day: s.day, month: s.month, revenue: 1860, cost: 1240, wages: 210,
    served: 120, lost: 0, lostQueue: 0, lostPrice: 0, lostWait: 0,
    avgScore: 74, customers: 120, cash: 30200, margin: 4.2 };
  window.__laoyou.refresh();
  const el = document.querySelector('[data-day-note]');
  return { text: el ? el.textContent : null, today: today };
}
"""

JS_INJECT_LEAK = """
() => {
  const el = document.querySelector('[data-day-note]');
  if (!el) return null;
  const before = el.textContent;
  el.textContent = '夜市开档（fu_night_crowd）';
  const probe = el.textContent;
  el.textContent = before;
  return { injected: probe };
}
"""


def part_c(url):
    from playwright.sync_api import sync_playwright

    rows = [[-3, "fu_unknown_thing"], [0, "fu_unknown_two"], [2, "fu_unknown_future"]]
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        ctx, pg, errors = M.open_page(br, 375, 667, True)
        got = pg.evaluate(JS_QUEUE, rows) or {}
        pg.wait_for_timeout(500)
        text = got.get("text") or ""

        leak = ID_LEAK.findall(text)
        add("c_daynote_no_id_leak", text != "" and not leak,
            "文本 %d 字，下划线 id %d 处%s" % (len(text), len(leak), ("：" + str(leak[:3])) if leak else ""))

        add("c_fallback_has_clue", "一位熟客（3 天前）" in text and "一位熟客（今天）" in text,
            "兜底两条各带「哪天」：%s" % ("命中" if "天前" in text else "缺失"))

        # 只有 1 条过期 ⇒ 老句逐字不变（不点名、不加线索）
        pg.evaluate(JS_QUEUE, [[-1, "fu_unknown_one"]])
        pg.wait_for_timeout(400)
        one = pg.evaluate("() => document.querySelector('[data-day-note]')?.textContent || ''")
        add("c_single_overdue_intact",
            "有 1 件约好的事已经到期，还没来。" in one and "一位熟客" not in one,
            "老句逐字不变（不点名）")

        # 扫描器有牙：塞一句带 id 的话必须被同一支正则抓住
        inj = pg.evaluate(JS_INJECT_LEAK) or {}
        probe_text = inj.get("injected") or ""
        add("c_detector_has_teeth", bool(ID_LEAK.search(probe_text)),
            "注入「夜市开档（fu_night_crowd）」⇒ 命中 %s" % (ID_LEAK.findall(probe_text)[:1] or "无"))

        shot = os.path.join(EVID, "mb27_probe", "daynote-375x667.png")
        os.makedirs(os.path.dirname(shot), exist_ok=True)
        pg.evaluate(JS_QUEUE, rows)
        pg.wait_for_timeout(400)
        pg.screenshot(path=shot)
        ctx.close()
        br.close()

    add("e_no_pageerror", len(errors) == 0, "%d 条%s" % (len(errors), ("：" + str(errors[:2])) if errors else ""))


# ---------------------------------------------------------------- D 判别力
def part_d():
    # 老写法：personWords 只认「整串是 id」，句子原样返回 ⇒ 下划线 id 就印给玩家了
    old_out = "夜市开档（fu_night_crowd）"
    add("d_old_logic_would_leak", bool(ID_LEAK.search(old_out)),
        "老写法原样返回 ⇒ 判据红（这就是 P991 的病根）")

    # 老写法：兜底不带线索
    old_line = "有 2 件约好的事已经到期，还没来：一位熟客、一位熟客。"
    add("d_no_clue_would_leak",
        (not CLUE.search(old_line)) and bool(CLUE.search("有 2 件…：一位熟客（3 天前）、一位熟客（今天）。")),
        "不带线索的兜底 ⇒ 判据红；带线索的 ⇒ 绿")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4247/")
    ap.add_argument("--only", default="")
    args = ap.parse_args()

    global M
    M.URL = args.url
    os.makedirs(EVID, exist_ok=True)
    print("URL:", args.url)

    if args.only in ("", "a"):
        part_a()
    if args.only in ("", "b"):
        part_b()
    if args.only in ("", "c"):
        part_c(args.url)
    if args.only in ("", "d"):
        part_d()

    bad = [r for r in RESULTS if not r["ok"]]
    out = os.path.join(EVID, "mb27_probe", "probe.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(RESULTS, f, ensure_ascii=False, indent=1)
    print("\n%d/%d true → %s" % (len(RESULTS) - len(bad), len(RESULTS), out))
    if bad:
        print("FAIL:", [r["name"] for r in bad])
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
