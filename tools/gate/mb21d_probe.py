#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""批 MB21′ 探针：新闻与后续事件做厚（解 P911 / P912 / P913 / P914 / P915）。

跑法（本窗只用 4250，dev 服务器）：
    cd game && npx vite --port 4250 --strictPort
    python -X utf8 tools/gate/mb21d_probe.py --url http://localhost:4250/

判别力（任务书 §八 第 6 格）：
  * 把 hud.ts 里那一行注掉      ⇒ popup_shows_followup 会红；
  * 把 attract 从乘数里拿掉      ⇒ attract_changes_mult / attract_moves_spawn 会红；
  * 把 logYield 拿掉             ⇒ yield_logged 会红。
每条都把注入前 / 注入后的读数打出来，绿了也能看出差多少。
"""
import argparse
import io
import os
import re
import subprocess
import sys

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
EVID = os.path.join(GAME, "data", "evidence", "mb21d-2026-12-09")
os.makedirs(EVID, exist_ok=True)

checks = {}
detail = {}


def ok(name, cond, note=""):
    checks[name] = bool(cond)
    detail[name] = note
    print(("PASS " if cond else "FAIL ") + name + (("  · " + note) if note else ""))


def read(rel):
    with io.open(os.path.join(GAME, rel), encoding="utf-8") as f:
        return f.read()


# ───────────────────────── 源码段 ─────────────────────────
def source_checks():
    ev_base = read(os.path.join("src", "data", "events.ts"))
    ev_more = read(os.path.join("src", "data", "events-more.ts"))
    news_data = read(os.path.join("src", "data", "news.ts"))
    news_sim = read(os.path.join("src", "sim", "news.ts"))
    ev_sim = read(os.path.join("src", "sim", "events.ts"))
    hud = read(os.path.join("src", "ui", "hud.ts"))

    srcs = re.findall(r"followUp:\s*\{\s*id:\s*\"([a-z_]+)\"", ev_base + ev_more)
    ok("followup_sources_20", len(srcs) >= 20, "%d 条事件带后续" % len(srcs))

    ok("hud_followup_row", ("data-evt-followup" in hud) and ("天后会有人来" in hud),
       "hud.ts 事件弹窗那一段接了这一行")

    ok("news_attract_field", "attract?: number" in news_data, "NewsEffect 上有 attract 这一格")
    ok("news_attract_in_mult", ("attractOf" in news_sim) and ("1 + demand + attractOf(e)" in news_sim),
       "newsDemandMult 里接了 attract（也走客流那条出口）")
    ok("yield_log", ("logYield" in ev_sim) and ("让位" in ev_sim), "sim/events.ts 里有让位日志")

    # 口径门：与 news_check.py --check 同源，探针里再跑一遍自证
    p = subprocess.run([sys.executable, "-X", "utf8", os.path.join(HERE, "news_check.py"), "--check"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    tail = ((p.stdout or "").strip().splitlines() or ["rc=%d" % p.returncode])[-1]
    ok("news_check_rc0", p.returncode == 0, tail)


# ───────────────────────── 真界面段 ─────────────────────────
PIN = """
(eid) => {
  const L = window.__laoyou;
  if (!L) return 'no-hook';
  L.state.events.pending = { id: eid, absDay: 0 };
  L.refresh();
  return 'pinned';
}
"""

READ_FU = """
() => {
  const row = document.querySelector('[data-evt-followup]');
  const wrap = document.querySelector('.modal.eventmodal');
  if (!row || !wrap) return null;
  const cs = getComputedStyle(row);
  return {
    text: row.textContent || '',
    display: cs.display,
    h: row.offsetHeight,
    choices: document.querySelectorAll('[data-evt-choice]').length,
    popupHidden: wrap.hidden,
    title: (wrap.querySelector('[data-evt-title]') || {}).textContent || '',
  };
}
"""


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


def runtime_checks(pg):
    # ── P912 正面：带后续的事件，弹窗里多一行 ──
    pg.evaluate(PIN, "typhoon")
    pg.wait_for_timeout(280)
    fu = pg.evaluate(READ_FU) or {}
    ok("popup_shows_followup",
       (not fu.get("popupHidden")) and ("2 天后" in fu.get("text", "")) and fu.get("display") != "none" and fu.get("h", 0) > 0,
       "typhoon：那一行「%s」（高 %s px）" % (fu.get("text", "?"), fu.get("h", 0)))
    pg.screenshot(path=os.path.join(EVID, "01-popup-followup.png"))

    # 红线：弹窗开着，时钟不许走
    m0 = pg.evaluate("() => window.__laoyou.state.flow.minuteOfDay")
    pg.wait_for_timeout(1200)
    m1 = pg.evaluate("() => window.__laoyou.state.flow.minuteOfDay")
    ok("event_popup_pauses_clock", m0 == m1, "弹窗开着 1.2 秒，分钟数 %s -> %s" % (m0, m1))

    # ── P912 负面：没有后续的事件，那一行收起来（老探针量的布局不变）──
    pg.evaluate(PIN, "inspect")
    pg.wait_for_timeout(280)
    fu2 = pg.evaluate(READ_FU) or {}
    ok("popup_hides_when_no_followup",
       fu2.get("display") == "none" and fu2.get("text", "x") == "" and fu2.get("h", 1) == 0,
       "inspect：display=%s，文字「%s」，高 %s px" % (fu2.get("display"), fu2.get("text"), fu2.get("h")))
    pg.screenshot(path=os.path.join(EVID, "02-popup-no-followup.png"))

    # ── P913：attract 也进客流乘数 ──
    r = pg.evaluate(
        """async () => {
          const api = window.__laoyou, s = api.state;
          const M = await import('/src/sim/customer.ts');
          const N = await import('/src/sim/news.ts');
          const today = s.month * 30 + (s.day - 1);
          const base = { day: today, newsId: 'n_rival', topic: '同行散客', tag: '同行', line: 'demand', pct: 0.1 };
          s.newsEffect = null;
          const p0 = M.spawnChanceAt(s, 0);
          s.newsEffect = { ...base };
          const back = N.newsDemandMult(s);
          const wordsBack = N.newsEffectWords(s);
          const p1 = M.spawnChanceAt(s, 0);
          s.newsEffect = { ...base, attract: 0.06 };
          const more = N.newsDemandMult(s);
          const wordsMore = N.newsEffectWords(s);
          const p2 = M.spawnChanceAt(s, 0);
          s.newsEffect = { ...base, attract: -0.05 };
          const less = N.newsDemandMult(s);
          const wordsLess = N.newsEffectWords(s);
          api.refresh();
          return { p0, p1, p2, back, more, less, wordsBack, wordsMore, wordsLess };
        }"""
    )
    ok("attract_changes_mult",
       abs(r["back"] - 1.13) < 1e-9 and abs(r["more"] - 1.16) < 1e-9 and abs(r["less"] - 1.05) < 1e-9,
       "回查 %.3f / 显式 +0.06 → %.3f / 显式 −0.05 → %.3f" % (r["back"], r["more"], r["less"]))
    ok("attract_words",
       ("多招来 3%" in r["wordsBack"]) and ("多招来 6%" in r["wordsMore"]) and ("劝走" in r["wordsLess"]),
       "句子：%s" % r["wordsBack"])
    ok("attract_moves_spawn", r["p2"] > r["p1"] > r["p0"],
       "到店率 %.6f → %.6f → %.6f" % (r["p0"], r["p1"], r["p2"]))

    # ── P914：后续挤掉剧本幕，日志记一条 ──
    y = pg.evaluate(
        """async () => {
          const api = window.__laoyou, s = api.state;
          const E = await import('/src/sim/events.ts');
          s.day = Math.max(2, s.day);
          const today = s.month * 30 + (s.day - 1);
          const run = (cash) => {
            s.cash = cash;
            s.events.pending = null;
            s.events.log = [];
            s.events.queue = [{ day: today, id: 'fu_water_back', note: '两天后还水' }];
            s.flow.minuteOfDay = 0;
            s.flow.actToday = 'a_rain';
            E.tickEvents(s);
            return {
              pending: s.events.pending ? s.events.pending.id : null,
              top: s.events.log[0] || null,
            };
          };
          const yes = run(5000);
          const no = run(100);
          api.refresh();
          return { yes, no };
        }"""
    )
    top = y["yes"]["top"] or {}
    ok("yield_logged",
       y["yes"]["pending"] == "fu_water_back" and top.get("title") == "让位"
       and ("让位给后续" in (top.get("result") or "")) and ("雨天" in (top.get("result") or "")),
       "日志：%s" % (top.get("result") or "（空）"))
    ok("no_yield_when_blocked",
       y["no"]["pending"] == "fu_water_back" and (y["no"]["top"] or {}).get("title") != "让位",
       "现金不到线（剧本幕本来就不来）时不记让位")
    pg.wait_for_timeout(250)
    pg.screenshot(path=os.path.join(EVID, "03-yield-queued-event.png"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4250/")
    args = ap.parse_args()

    source_checks()
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 393, "height": 852})
        pg.goto(args.url, wait_until="load")
        boot(pg)
        runtime_checks(pg)
        b.close()

    bad = [k for k, v in checks.items() if not v]
    print("\n%d 项 · %d 过 · %d 红" % (len(checks), len(checks) - len(bad), len(bad)))
    if bad:
        print("红：" + ", ".join(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
