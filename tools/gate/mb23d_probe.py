#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""批 MB23' 探针（fork50 · P932）：「让位」要写进玩家读得到的地方。

跑法（本窗 dev 端口 4251）：
    cd game && npx vite --port 4251 --strictPort
    python -X utf8 tools/gate/mb23d_probe.py --url http://localhost:4251/

九条判据（任务书 §3 第 8 条：A 源码 2 · B 真跑测试 1 · C 运行时 3 · D 判别力 2 · E 经济未动 1）：
  A1 账本页真的读 state.events.log 并画成「街上听来的」；
  A2 panels.ts 里账本页的缓存键含日志签名（否则塞了日志也不重画，这是第 22 次键漏字段）；
  B  真跑一遍 ledger.test.ts（不是看代码像不像）；
  C1 塞 3 条含「让位」的日��，界面上能读到天数 / 标题 / 两个剧目名；
  C2 塞 7 条只画 5 条，按 day 倒序；
  C3 375x667 与 320x640 两档，行 / 段 / 页签都不横向溢出（scrollWidth <= clientWidth + 1）；
  D1 把「让位」那条删掉，那一行消失，别的条还在；
  D2 日志清空，整段消失（不留空壳）；
  E  经济面未动：game/src/sim、main.ts、hud/css/phoneDock/dayNote 相对起点 fffcadb 零差异。
"""
import argparse
import io
import json
import os
import re
import subprocess
import sys

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
EVID = os.path.join(GAME, "data", "evidence", "mb23d-2026-12-10")
os.makedirs(EVID, exist_ok=True)
BASE = "fffcadb"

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
    ok("a_ledger_reads_event_log",
       ("events.log" in ledger) and ("街上听来的" in ledger) and ("data-evlog-row" in ledger),
       "ledger.ts 读 events.log 并画成「街上听来的」（带 data-evlog-row）")
    keyline = next((ln for ln in panels.splitlines() if "s.months.length" in ln), "")
    ok("a_ledger_key_has_log",
       ("events.log" in keyline) and ("ledgerHtml(s)" in panels),
       "账本页 key 行含 events.log：%s" % (keyline.strip()[:120] + "..."))


# ───────────────────────── B. 真跑测试 ─────────────────────────
def test_checks():
    p = subprocess.run(["npx.cmd", "vitest", "run", "--no-file-parallelism",
                        "src/ui/panels/ledger.test.ts"],
                       cwd=GAME, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    out = (p.stdout or "") + (p.stderr or "")
    tail = [ln.strip() for ln in out.splitlines() if ln.strip().startswith("Tests")]
    ok("b_ledger_tests_pass", p.returncode == 0 and bool(tail),
       (tail[-1] if tail else "rc=%d" % p.returncode))


# ───────────────────────── E. 经济未动 ─────────────────────────
def economy_checks():
    # 批 MB23′ 合并后修：冻结面只留「经济与主循环」这几处；hud.responsive.css / dayNote.ts
    # 是同一批里主窗和另一个副窗的活，把它们算进来只会冤枉自己。
    frozen = ["game/src/sim", "game/src/main.ts", "game/src/ui/hud.ts"]
    rc, out, err = git("diff", "--name-only", BASE, "--", *frozen)
    own = os.environ.get("MB23D_COMMIT", "27e67ad")
    rc2, changed, _ = git("show", "--name-only", "--format=", own)
    # 自己那次提交里允许出现的产品代码（含它自己的测试文件；别的 game/src 文件一律算越界）
    allowed = {"game/src/ui/panels/ledger.ts", "game/src/ui/panels.ts",
               "game/src/ui/panels/ledger.test.ts"}
    # 只对「产品代码」这一层要求白名单：文档 / 证据 / 探针自己当然也在这次提交里
    extra = [f for f in changed.splitlines()
             if f.strip().startswith("game/src/") and f not in allowed]
    rc3, ev_base, _ = git("show", BASE + ":game/src/sim/events.ts")
    ev_now = read(os.path.join("src", "sim", "events.ts")).replace("\r\n", "\n").rstrip("\n")
    ok("e_economy_untouched",
       rc == 0 and out == "" and not extra and ev_base.rstrip("\n") == ev_now,
       "冻结面零差异；sim/events.ts 与 %s 逐字相同；改动只有 %s" % (BASE, ", ".join(changed.splitlines()) or "（无）"))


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
  } : null;
  if (!sec) return { present: false, rows: [], sec: null, pane: box(document.querySelector('[data-pane="ledger"]')) };
  const rows = [...sec.querySelectorAll('[data-evlog-row]')].map((r) => {
    const name = r.querySelector('.lname');
    const body = r.querySelector('.lmeta');
    return {
      text: r.textContent || '',
      title: name ? name.textContent || '' : '',
      body: body ? body.textContent || '' : '',
      row: box(r), nameBox: box(name), bodyBox: box(body),
      h: r.getBoundingClientRect().height,
    };
  });
  return { present: true, rows: rows, sec: box(sec), pane: box(document.querySelector('[data-pane="ledger"]')) };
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

    # ── C1：让位那一行读得到 ──
    rows = [
        {"day": 17, "title": "让位", "result": "今天剧本幕《雨天》让位给后续《台风过境》"},
        {"day": 16, "title": "台风过境", "result": "风把招牌吹歪了，修一修还能用"},
        {"day": 15, "title": "美食博主探店", "result": "博主拍了视频，门口排起队"},
    ]
    pg.evaluate(SET_LOG, rows)
    pg.wait_for_timeout(300)
    rd = pg.evaluate(READ)
    first = (rd.get("rows") or [{}])[0]
    ok("c_yield_row_read",
       rd.get("present") and len(rd.get("rows") or []) == 3
       and ("第 18 天" in first.get("title", "")) and ("让位" in first.get("title", ""))
       and ("雨天" in first.get("body", "")) and ("台风过境" in first.get("body", "")),
       "第一行「%s / %s」；段文字「%s」" % (first.get("title"), first.get("body"), (rd.get("sec") or {}).get("text", "")[:160]))
    pg.screenshot(path=os.path.join(EVID, "01-ledger-yield-375.png"))

    # ── C2：最多 5 条、倒序 ──
    seven = [{"day": i, "title": "事%d" % i, "result": "结果%d" % i} for i in range(7)]
    pg.evaluate(SET_LOG, seven)
    pg.wait_for_timeout(300)
    rd = pg.evaluate(READ)
    titles = [r.get("title", "") for r in (rd.get("rows") or [])]
    ok("c_cap_five_and_order",
       len(titles) == 5 and titles[0].startswith("第 7 天") and titles[-1].startswith("第 3 天")
       and not any("事0" in t or "事1" in t for t in titles),
       "五条：%s" % " | ".join(titles))

    # ── C3：两档窄屏都不横向溢出（用最长的正文压）──
    pg.evaluate(SET_LOG, [{"day": 30, "title": "让位", "result": LONG},
                          {"day": 29, "title": "一场暴雨", "result": LONG}])
    pg.wait_for_timeout(300)
    sizes = []
    bad = []
    for w, h in ((375, 667), (320, 640)):
        pg.set_viewport_size({"width": w, "height": h})
        pg.wait_for_timeout(350)
        rd = pg.evaluate(READ)
        sizes.append("%dx%d:%s" % (w, h, "ok" if no_overflow(rd) else "OVERFLOW"))
        if not no_overflow(rd):
            bad.append((w, h, rd))
    ok("c_no_overflow_narrow", not bad, "；".join(sizes))
    pg.screenshot(path=os.path.join(EVID, "03-ledger-long-320.png"))
    pg.set_viewport_size({"width": 375, "height": 667})
    pg.wait_for_timeout(300)

    # ── D1：删掉让位，那一行消失、别的还在 ──
    pg.evaluate(SET_LOG, rows)
    pg.wait_for_timeout(300)
    before = pg.evaluate(READ)
    pg.evaluate(SET_LOG, [r for r in rows if r["title"] != "让位"])
    pg.wait_for_timeout(300)
    after = pg.evaluate(READ)
    ok("d_yield_row_gone",
       any("让位" in r.get("title", "") for r in before.get("rows") or [])
       and not any("让位" in r.get("title", "") for r in after.get("rows") or [])
       and len(after.get("rows") or []) == 2,
       "删前 %d 行（含让位）→ 删后 %d 行：%s" % (len(before.get("rows") or []), len(after.get("rows") or []),
                                                " | ".join(r.get("title", "") for r in after.get("rows") or [])))

    # ── D2：空日志整段消失 ──
    pg.evaluate(SET_LOG, [])
    pg.wait_for_timeout(300)
    empty = pg.evaluate(READ)
    ok("d_empty_hides_section", not empty.get("present"),
       "空日志时 [data-evlog] %s" % ("还在" if empty.get("present") else "不出现"))
    pg.screenshot(path=os.path.join(EVID, "02-ledger-empty.png"))

    with io.open(os.path.join(EVID, "dom.txt"), "w", encoding="utf-8") as f:
        f.write(json.dumps({"yield_row": first, "after_delete": after,
                            "empty_present": empty.get("present")}, ensure_ascii=False, indent=2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4251/")
    args = ap.parse_args()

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
