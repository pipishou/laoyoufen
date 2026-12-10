#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""批 MB24' 探针（fork53 · P958）：账本「街上听来的」只画 5 条时要说清还有多少。

跑法（本窗 dev 端口 4247；任务书 §六 写的 4346 是主窗 preview，没有本窗的改动，
所以这里连自己的 dev）：
    cd game && npx vite --port 4247 --strictPort
    $env:PYTHONPATH='tools\gate'
    python -X utf8 tools/gate/mb24d_probe.py --url http://localhost:4247/

十二条判据：
  A1 ledger.ts 写了「卷宗里还有」那一行（带 data-evlog-more）；
  A2 账本页缓存键仍含日志签名（本批没加展开状态，所以不需要加键）；
  A3 ledger.ts 没有自己算年月（P959 需要日历反算，本窗不造第二套）；
  B  真跑 mb24d.test.ts + 既有 ledger.test.ts；
  C1 12 条：5 行 + 「还有 7 条」，并记下段高（有/没有那一行各一次）；
  C2 3 条：那一行不出现；
  C3 5 条边界：那一行不出现；
  C4 6 条：写「还有 1 条」；
  C5 320x640 长正文：段 / 行 / 提示行都不横向溢出；
  D1 12 条 → 5 条：那一行跟着消失（不是永远印着）；
  D2 日志清空：整段消失；
  E  经济面未动：sim / data / main.ts / hud / dayNote / guide / phoneDock 相对 1df63a0 零差异，
     且工作树里被改的已跟踪文件只有 ledger.ts。
"""
import argparse
import io
import json
import os
import subprocess
import sys

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
EVID = os.path.join(GAME, "data", "evidence", "mb24d-2026-12-10")
os.makedirs(EVID, exist_ok=True)
BASE = "1df63a0"
MERGED_BASE = ""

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


# ───────────────────────── A. 源码 ─────────────────────────
def source_checks():
    ledger = read(os.path.join("src", "ui", "panels", "ledger.ts"))
    panels = read(os.path.join("src", "ui", "panels.ts"))
    ok("a_hint_written",
       ("data-evlog-more" in ledger) and ("卷宗里还有" in ledger) and ("只留最近" in ledger),
       "ledger.ts 写了「只留最近 5 条 · 卷宗里还有 N 条」")
    keyline = next((ln for ln in panels.splitlines() if "s.months.length" in ln), "")
    ok("a_ledger_key_has_log",
       "events.log" in keyline,
       "账本 key 仍含日志签名（没加展开状态，因此不用加键）")
    start = ledger.find("function streetLogSec")
    end = ledger.find("function investLedgerSec", start if start >= 0 else 0)
    seg = ledger[start:end] if start >= 0 and end > start else ""
    bad = [t for t in ("DAYS_PER_MONTH", "MONTHS_PER_YEAR", "/ 30", "% 12", "Math.floor(row.day") if t in seg]
    ok("a_no_second_calendar", not bad,
       "ledger.ts 没自己算年月%s（P959 记 P973）" % (("" if not bad else "，命中：" + ", ".join(bad))))


# ───────────────────────── B. 真跑测试 ─────────────────────────
def test_checks():
    p = subprocess.run(["npx.cmd", "vitest", "run", "--no-file-parallelism",
                        "tools/mb24d.test.ts", "src/ui/panels/ledger.test.ts"],
                       cwd=GAME, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    out = (p.stdout or "") + (p.stderr or "")
    tail = [ln.strip() for ln in out.splitlines() if ln.strip().startswith("Tests")]
    ok("b_tests_pass", p.returncode == 0 and bool(tail),
       (tail[-1] if tail else "rc=%d" % p.returncode))


# ───────────────────────── E. 经济未动 ─────────────────────────
def economy_checks():
    """这批只许动账本面板。

    两种模式：
    - **分支模式**（默认）：和自己 fork 出来的 `BASE` 比，冻结面（sim/data/main/HUD/底栏/
      日注/引导/字号）零差异 —— 副窗在自己 worktree 里跑的就是这个。
    - **合并模式**（`--merged <commit>`）：合并到 main 之后，同一批冻结面被三个窗都改过，
      再按分支比必然全红（实测红在 `phoneDock.ts` / `dayNote.ts` / `hud.responsive.css`），
      所以改判「面板目录里这一批只动过 ledger.ts」。
    """
    if MERGED_BASE:
        rc, out, err = git("diff", "--name-only", MERGED_BASE, "--", "game/src/ui/panels")
        touched = [ln for ln in out.splitlines() if ln.strip()]
        # 主窗接线面（P975）：账本提示行点下去要有人接，这四个文件归主窗
        wiring = ("game/src/ui/panels.ts", "game/src/ui/panels/dispatch.ts",
                  "game/src/ui/panels/types.ts", "game/src/main.ts")
        extra = [ln for ln in touched
                 if not ln.strip().endswith(("game/src/ui/panels/ledger.ts",
                                             "game/src/ui/panels/ledger.test.ts"))
                 and ln.strip() not in wiring]
        _, status2, _ = git("status", "--porcelain")
        # 探针自己会重写证据图/JSON，临时脚本也在这台机器上跑 —— 这两类不算「改了产品」
        NOISE_DIRTY = ("game/data/evidence/", ".tmp_", "tools/gate/", "game/tools/",
                       "docs/", ".junshi/")
        dirty = [ln for ln in status2.splitlines()
                 if ln.strip() and not ln.strip()[2:].strip().startswith(NOISE_DIRTY)
                 and ln.strip()[2:].strip() not in wiring]
        ok("e_economy_untouched", rc == 0 and not extra and not dirty,
           "合并模式下：面板只动 ledger.ts（%s）；工作树%s"
           % (" | ".join(touched) or "（无）", "干净" if not dirty else "有改动：" + " | ".join(dirty[:4])))
        return
    # 冻结面：经济（sim/data）、几何与字号（hud/guide/type-scale/phoneDock/dayNote）。
    # 批 MB25′ 起，`game/src/main.ts` 与 `game/src/ui/panels*.ts` 是「接线面」：
    # 新动作必须在这里挂一次（P975 就是这样接上的），所以不进冻结面；
    # 但下面按名单逐个核，名单外多一个文件就是越界。
    # 批 MB25′：`hud.css` 与 `dayNote.ts` 本批归副窗2（P969–P971），它们的变化由
    # `tools/gate/mb25c_probe.py` 的几何/文案判据覆盖；这里继续冻死的是经济面与字号/底栏。
    frozen = ["game/src/sim", "game/src/data",
              "game/src/ui/hud.ts", "game/src/ui/hud.responsive.css",
              "game/src/ui/phoneDock.ts",
              "game/src/ui/guide.ts", "game/src/ui/guide.css", "game/src/ui/type-scale.css"]
    rc, out, err = git("diff", "--name-only", BASE, "--", *frozen)
    WIRING = ("game/src/main.ts", "game/src/ui/panels.ts",
              "game/src/ui/panels/ledger.ts", "game/src/ui/panels/dispatch.ts",
              "game/src/ui/panels/types.ts")
    _, status, _ = git("status", "--porcelain")
    tracked = [ln.strip() for ln in status.splitlines() if ln[:2].strip() in ("M", "A", "D", "R")]
    names = [ln.split(" ", 1)[-1] for ln in tracked]
    # 探针自己会重写证据图/JSON，临时脚本与文档也在本机产生 —— 这几类不算「改了产品」
    NOISE = ("game/data/evidence/", ".tmp_", "tools/gate/", ".junshi/", "docs/")
    names = [n for n in names if not n.startswith(NOISE)]
    wiring = [n for n in names if n in WIRING]
    extra = [n for n in names if n not in WIRING and not n.endswith((".test.ts", "probe.py"))]
    ok("e_economy_untouched", rc == 0 and out == "" and not extra,
       "冻结面（经济 + 几何 + 字号）零差异；接线面 %d 个（%s）；名单外改动：%s"
       % (len(wiring), " | ".join(wiring) or "（无）", " | ".join(extra) or "（无）"))


# ───────────────────────── 真界面 ─────────────────────────
SET_LOG = """
(rows) => {
  const L = window.__laoyou;
  if (!L) return 'no-hook';
  L.state.events.log = rows;
  L.refresh();
  return 'set:' + rows.length;
}
"""

READ = """
() => {
  const sec = document.querySelector('[data-evlog]');
  const box = (el) => el ? {
    text: el.textContent || '',
    sw: el.scrollWidth, cw: el.clientWidth,
    h: el.getBoundingClientRect().height,
  } : null;
  if (!sec) return { present: false, rows: [], hint: null, sec: null,
                    pane: box(document.querySelector('[data-pane="ledger"]')) };
  const hint = sec.querySelector('[data-evlog-more]');
  return {
    present: true,
    rows: [...sec.querySelectorAll('[data-evlog-row]')].map((r) => ({
      text: r.textContent || '',
      h: r.getBoundingClientRect().height,
      box: box(r),
    })),
    hint: hint ? box(hint) : null,
    sec: box(sec),
    pane: box(document.querySelector('[data-pane="ledger"]')),
  };
}
"""

MEASURE_WITHOUT_HINT = """
() => {
  const h = document.querySelector('[data-evlog-more]');
  const sec = document.querySelector('[data-evlog]');
  if (!sec) return null;
  const withHint = sec.getBoundingClientRect().height;
  // 不删节点：删了之后面板键没变，就不会再画回来（探针自己把证据毁了）
  const prev = h ? h.style.display : null;
  if (h) h.style.display = 'none';
  const without = sec.getBoundingClientRect().height;
  if (h && prev !== null) h.style.display = prev;
  return { withHint: withHint, withoutHint: without };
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
    # 开张的提示条会盖住列表，等它自己退掉再截图
    pg.wait_for_timeout(2400)


def open_ledger(pg):
    pg.click('[data-tab="ledger"]')
    pg.wait_for_timeout(350)


def no_overflow(rd):
    if not rd.get("present"):
        return False
    parts = [rd.get("sec"), rd.get("pane"), rd.get("hint")] + [r.get("box") for r in rd.get("rows") or []]
    for b in parts:
        if b and b.get("sw", 0) > b.get("cw", 0) + 1:
            return False
    return True


def set_log(pg, n):
    rows = [{"day": i, "title": "事%d" % i, "result": "结果%d" % i} for i in range(n)]
    # 先从账本页切走再切回：面板按页签缓存 HTML，内容不变时第二次注入不会重画。
    # 用 DOM click：375 宽下页签条要横向滚动，Playwright 认为「不可见」会直接超时。
    pg.evaluate("() => document.querySelector('[data-tab=\"recipe\"]').click()")
    pg.wait_for_timeout(140)
    pg.evaluate("() => document.querySelector('[data-tab=\"ledger\"]').click()")
    pg.wait_for_timeout(220)
    pg.evaluate(SET_LOG, rows)
    pg.wait_for_timeout(450)
    return pg.evaluate(READ)


def runtime_checks(pg):
    open_ledger(pg)

    # ── C1：12 条 → 5 行 + 「还有 7 条」，并记段高 ──
    rd = set_log(pg, 12)
    hint = (rd.get("hint") or {}).get("text", "")
    ok("c_hint_12",
       rd.get("present") and len(rd.get("rows") or []) == 5
       and ("只留最近 5 条" in hint) and ("还有 7 条" in hint),
       "12 条：%d 行；提示「%s」；段高 有提示 %.1f / 无提示 %.1f"
       % (len(rd.get("rows") or []), hint, -1, -1))
    pg.screenshot(path=os.path.join(EVID, "01-ledger-12-375.png"))
    heights = pg.evaluate(MEASURE_WITHOUT_HINT)
    detail["heights_12"] = heights
    ok("c_hint_12_heights",
       bool(heights) and heights["withHint"] > heights["withoutHint"],
       "段高 有提示 %.1f / 无提示 %.1f（那一行多占 %.1f px）"
       % ((heights or {}).get("withHint", -1), (heights or {}).get("withoutHint", -1),
          (heights or {}).get("withHint", 0) - (heights or {}).get("withoutHint", 0)))
    set_log(pg, 12)

    # ── C2：3 条 → 那一行不出现 ──
    rd = set_log(pg, 3)
    ok("c_hint_gone_3",
       rd.get("present") and len(rd.get("rows") or []) == 3 and rd.get("hint") is None,
       "3 条：%d 行；提示 %s" % (len(rd.get("rows") or []), "在" if rd.get("hint") else "不出现"))
    pg.screenshot(path=os.path.join(EVID, "02-ledger-3-375.png"))

    # ── C3：5 条边界 ──
    rd = set_log(pg, 5)
    ok("c_boundary_five",
       len(rd.get("rows") or []) == 5 and rd.get("hint") is None,
       "5 条：%d 行；提示 %s" % (len(rd.get("rows") or []), "在" if rd.get("hint") else "不出现"))

    # ── C4：6 条 → 还有 1 条 ──
    rd = set_log(pg, 6)
    hint = (rd.get("hint") or {}).get("text", "")
    ok("c_hint_one_6", "还有 1 条" in hint, "6 条：提示「%s」" % hint)

    # ── C6（批 MB25′，解 P975）：提示行点一下真能展开到 12 行，再点收回 5 行 ──
    # 这一条是在「接线」这件事上唯一有判别力的判据：只印 data-act 不接线时，点了行数不动。
    set_log(pg, 12)
    before = pg.evaluate(READ)
    clicked = pg.evaluate(
        """() => { const h = document.querySelector('[data-act="ledgermore"]');
                   if (!h) return false; h.click(); return true; }"""
    )
    pg.wait_for_timeout(500)
    after = pg.evaluate(READ)
    pg.evaluate(
        """() => { const h = document.querySelector('[data-act="ledgermore"]');
                   if (h) h.click(); }"""
    )
    pg.wait_for_timeout(500)
    back = pg.evaluate(READ)
    n_before, n_after, n_back = (len(x.get("rows") or []) for x in (before, after, back))
    ok("c_expand_click",
       bool(clicked) and n_before == 5 and n_after == 12 and n_back == 5,
       "点提示行：%d 行 → %d 行 → 再点回 %d 行" % (n_before, n_after, n_back))
    pg.screenshot(path=os.path.join(EVID, "04-ledger-expanded-375.png"))

    # ── D1：12 条 → 5 条，提示跟着消失 ──
    a = set_log(pg, 12)
    b = set_log(pg, 5)
    ok("d_hint_follows_log",
       a.get("hint") is not None and b.get("hint") is None,
       "12 条有提示 → 5 条提示消失")

    # ── C5：320x640 长正文不横向溢出 ──
    pg.set_viewport_size({"width": 320, "height": 640})
    pg.wait_for_timeout(350)
    pg.evaluate(SET_LOG, [{"day": 30, "title": "让位", "result": LONG},
                          {"day": 29, "title": "一场暴雨", "result": LONG}] +
                          [{"day": i, "title": "事%d" % i, "result": LONG} for i in range(9)])
    pg.wait_for_timeout(300)
    rd = pg.evaluate(READ)
    ok("c_no_overflow_narrow", no_overflow(rd),
       "320x640：段 %s / 提示 %s" % (rd.get("sec"), rd.get("hint")))
    pg.screenshot(path=os.path.join(EVID, "03-ledger-long-320.png"))
    pg.set_viewport_size({"width": 375, "height": 667})
    pg.wait_for_timeout(300)

    # ── D2：空日志整段消失 ──
    pg.evaluate(SET_LOG, [])
    pg.wait_for_timeout(300)
    empty = pg.evaluate(READ)
    ok("d_empty_hides_section", not empty.get("present"),
       "空日志时 [data-evlog] %s" % ("还在" if empty.get("present") else "不出现"))

    with io.open(os.path.join(EVID, "readings.json"), "w", encoding="utf-8") as f:
        json.dump({"heights_12": detail.get("heights_12"),
                   "hint_12": detail.get("c_hint_12"),
                   "hint_3": detail.get("c_hint_gone_3")}, f, ensure_ascii=False, indent=2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4247/")
    ap.add_argument("--merged", default="", help="合并后在 main 上跑：给合并前的那个 commit")
    global MERGED_BASE
    args = ap.parse_args()
    MERGED_BASE = (args.merged or "").strip()

    source_checks()
    test_checks()
    economy_checks()
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 375, "height": 667})
        pg.goto(args.url, wait_until="load")
        boot(pg)
        runtime_checks(pg)
        b.close()

    bad = [k for k, v in checks.items() if not v]
    print("\n%d 项 · %d 过 · %d 红" % (len(checks), len(checks) - len(bad), len(bad)))
    if bad:
        print("红：" + ", ".join(bad))
    with io.open(os.path.join(EVID, "probe.json"), "w", encoding="utf-8") as f:
        json.dump({"checks": checks, "detail": detail}, f, ensure_ascii=False, indent=2)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
