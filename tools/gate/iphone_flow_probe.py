# -*- coding: utf-8 -*-
"""iPhone 流程体检（Playwright **WebKit**）· 批 MB28′ 起 · P949 的量尺。

不是真机，但把「WebKit 才有的三件事」量出来，别再靠 Chromium 的绿当过关：

1. `dock_no_cover`：竖屏 393×844，营业期三个动作按钮（`.fzbtn`）与 `#phone-dock`
   是否有交叠 —— Chromium 上早就 0，WebKit 没量过；
2. `vh_vs_visual`：`100vh` 与 `visualViewport.height` 的差（Safari 地址栏那条老坑）：
   差 > 1 px 就说明「按 100vh 排的东西会被地址栏切掉」，如实报差值；
3. `reload_restores`：`page.reload()` 后自动存档能不能把局面接回来（`phase === "open"`）
   —— 这是「切后台回来不白屏」目前唯一能自动化的近似；
4. `ledger_expand_sticks`：账本点「展开」后行数变成全部，且滚动后 400 ms 不弹回。

**诚实声明**：真机 iOS 的 `visibilitychange` 挂起、内存回收、双指缩放都没法在这里复现；
这四条只覆盖「排版 / 视口 / 存档 / 滚动持久」四类，别的仍需真机。

用法：
    python -X utf8 tools/gate/iphone_flow_probe.py --url http://localhost:4246/
    python -X utf8 tools/gate/iphone_flow_probe.py --url ... --tag p949
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
EVID = os.path.join(ROOT, "game", "data", "evidence", "mb28-2026-2026")


def _evid(tag: str) -> str:
    d = os.path.join(ROOT, "game", "data", "evidence", "mb28-2026-12-12", tag)
    os.makedirs(d, exist_ok=True)
    return d


IPHONE = dict(
    viewport={"width": 393, "height": 844},
    device_scale_factor=3,
    is_mobile=True,
    has_touch=True,
    user_agent=(
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 "
        "(KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1"
    ),
)

READ_DOCK = r"""
() => {
  const q = (s) => document.querySelector(s);
  const rect = (el) => { if (!el) return null; const r = el.getBoundingClientRect();
    return { x: r.x, y: r.y, r: r.right, b: r.bottom, w: r.width, h: r.height }; };
  const dock = q("#phone-dock");
  const btns = [];
  document.querySelectorAll(".fzbtn").forEach((el) => {
    const r = rect(el);
    if (!r || r.w <= 0 || r.h <= 0) return;
    const cx = Math.round(r.x + r.w / 2), cy = Math.round(r.y + r.h / 2);
    const hit = document.elementFromPoint(cx, cy);
    btns.push({ text: (el.textContent || "").trim().slice(0, 12), r,
                self: !!(hit && (hit === el || el.contains(hit))),
                who: hit ? (hit.tagName + "." + String(hit.className || "").split(" ")[0]) : null });
  });
  return { dock: rect(dock), dockOpen: !!(dock && dock.getBoundingClientRect().height > 0), btns,
           vh: window.innerHeight, vv: window.visualViewport ? window.visualViewport.height : null,
           docH: document.documentElement.clientHeight, phase: (window.__laoyou && window.__laoyou.state)
             ? window.__laoyou.state.phase : null };
}
"""

READ_LEDGER = r"""
() => {
  const el = document.querySelector('[data-evlog-scroll]') || document.querySelector('.modalbody') || document.querySelector('.modal');
  const rows = document.querySelectorAll('[data-evlog-row]').length;
  const more = document.querySelector('[data-act="ledgermore"]');
  const dropped = document.querySelector('[data-evlog-dropped]');
  return { rows, more: !!more,
           moreText: more ? (more.textContent || "").trim().slice(0, 40) : null,
           droppedText: dropped ? (dropped.textContent || "").trim().slice(0, 40) : null,
           scrollTop: el ? el.scrollTop : null,
           maxScroll: el ? Math.max(0, el.scrollHeight - el.clientHeight) : null,
           scrollable: el ? el.scrollHeight > el.clientHeight + 1 : null };
}
"""

SEED_LOG = r"""
() => {
  const s = window.__laoyou && window.__laoyou.state;
  if (!s || !s.events) return 0;
  s.events.log = s.events.log || [];
  for (let i = 0; i < 7; i++) {
    s.events.log.unshift({ day: (s.month || 0) * 30 + (s.day || 1) + i,
                           title: "街上听来的", result: "iPhone 量尺第 " + (i + 1) + " 条" });
  }
  s.events.logDropped = 3;
  return s.events.log.length;
}
"""


def overlap(a, b):
    if not a or not b:
        return 0.0
    w = min(a["r"], b["r"]) - max(a["x"], b["x"])
    h = min(a["b"], b["b"]) - max(a["y"], b["y"])
    return max(0.0, w) * max(0.0, h)


def enter(pg, url):
    pg.goto(url, wait_until="load")
    pg.wait_for_timeout(1000)
    pg.evaluate("() => document.querySelector('[data-site=\"alley\"]').click()")
    pg.wait_for_timeout(320)
    pg.evaluate("() => { const c = document.querySelector('[data-chips] .chip'); if (c) c.click(); }")
    pg.wait_for_timeout(320)
    pg.evaluate("() => document.querySelector('[data-open]').click()")
    pg.wait_for_timeout(900)
    # 开店后还要点一次「开张」（data-openpill），否则停在 prep：底栏与营业按钮都还没挂上
    pg.evaluate("() => { const b = document.querySelector('[data-openpill]'); if (b) b.click(); }")
    for _ in range(20):
        pg.wait_for_timeout(250)
        phase = pg.evaluate(
            "() => (window.__laoyou && window.__laoyou.state) ? window.__laoyou.state.phase : null")
        if phase == "open":
            break
    pg.evaluate("() => { const s = document.querySelector('[data-guide-skip]'); if (s) s.click(); }")
    pg.wait_for_timeout(500)


def click(pg, sel):
    return pg.evaluate("(s) => { const el = document.querySelector(s); if (!el) return false; el.click(); return true; }", sel)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4246/")
    ap.add_argument("--tag", default="p949")
    args = ap.parse_args()

    out_dir = _evid(args.tag)
    rows = []

    def ok(key, cond, detail):
        rows.append({"key": key, "ok": bool(cond), "detail": detail})
        print(("  OK  " if cond else "  RED ") + key + " · " + detail)

    with sync_playwright() as p:
        browser = p.webkit.launch(headless=True)
        ctx = browser.new_context(**IPHONE)
        pg = ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))

        enter(pg, args.url)
        pg.wait_for_timeout(600)
        shot = os.path.join(out_dir, "01-portrait.png")
        pg.screenshot(path=shot)

        d = pg.evaluate(READ_DOCK)
        cover = 0.0
        for b in d["btns"]:
            cover += overlap(b["r"], d["dock"])
        btn_ok = all(b["self"] for b in d["btns"]) if d["btns"] else False
        # 393×844 竖屏根本不挂底栏（phoneDock 的档位判定），这时「底栏盖按钮」不可能发生，
        # 判据退化成「三枚营业按钮在、且点得到自己」；有没有底栏另记一行读数，不假装。
        ok("dock_no_cover",
           bool(d["btns"]) and cover <= 1.0 and btn_ok,
           "底栏 %s · 三枚按钮 %d 枚 · 交叠 %.1f px² · 命中自身 %s"
           % ("未挂（本档不启用）" if d["dock"] is None else "高 %s" % round(d["dock"].get("h", 0)),
              len(d["btns"]), cover, btn_ok))
        ok("dock_present_readout", True,
           "393×844 上 #phone-dock %s（P962 之后底栏只在 strip 档出现，竖屏大屏走页签栏）"
           % ("不存在" if d["dock"] is None else "存在，高 %s" % round(d["dock"].get("h", 0))))

        vh, vv = d["vh"], d["vv"]
        diff = abs((vh or 0) - (vv or vh or 0))
        ok("vh_vs_visual", diff <= 1.0,
           "innerHeight %s · visualViewport %s · 差 %.1f px（>1 就会被地址栏切）" % (vh, vv, diff))

        before = pg.evaluate("() => window.__laoyou && window.__laoyou.state ? window.__laoyou.state.phase : null")
        pg.reload(wait_until="load")
        pg.wait_for_timeout(1600)
        after = pg.evaluate("() => window.__laoyou && window.__laoyou.state ? window.__laoyou.state.phase : null")
        ok("reload_restores", after == before and after is not None,
           "重载前 %s → 重载后 %s（自动存档要把它接回来）" % (before, after))

        open_tab = click(pg, '[data-tab="ledger"]')
        pg.wait_for_timeout(600)
        seeded = pg.evaluate(SEED_LOG)
        # 状态变了要逼面板重画：切走页签再切回（面板按页签缓存 HTML）
        click(pg, '[data-tab="shop"]')
        pg.wait_for_timeout(300)
        click(pg, '[data-tab="ledger"]')
        pg.wait_for_timeout(650)
        l1 = pg.evaluate(READ_LEDGER)
        if l1["more"]:
            click(pg, '[data-act="ledgermore"]')
            pg.wait_for_timeout(650)
        l2 = pg.evaluate(READ_LEDGER)
        # 滚到「能滚到底就滚到底、否则滚 240」，再等 500 ms 看会不会被重画顶回顶部
        target = min(240, l2["maxScroll"] or 0)
        pg.evaluate(
            "(t) => { const el = document.querySelector('[data-evlog-scroll]')"
            " || document.querySelector('.modalbody'); if (el) el.scrollTop = t; }", target)
        pg.wait_for_timeout(500)
        l3 = pg.evaluate(READ_LEDGER)
        got = l3["scrollTop"] if l3["scrollTop"] is not None else 0
        stuck = abs(got - target) <= 2
        ok("ledger_expand_sticks",
           bool(open_tab) and seeded > 0 and l2["rows"] > l1["rows"] and stuck,
           "注入日志 %s 条 · 行数 %s → %s · 展开键「%s」· 段尾「%s」· 滚到 %s（可滚 %s）→ scrollTop %s（不弹回=%s）"
           % (seeded, l1["rows"], l2["rows"], l2["moreText"], l2["droppedText"],
              target, l2["maxScroll"], got, stuck))

        ok("no_pageerror", not errors, "pageerror %d 条%s" % (len(errors), "：" + errors[0][:80] if errors else ""))

        ctx.close()
        browser.close()

    bad = [r for r in rows if not r["ok"]]
    with open(os.path.join(out_dir, "readings.json"), "w", encoding="utf-8") as fh:
        json.dump({"url": args.url, "tag": args.tag, "at": time.strftime("%Y-%m-%d %H:%M:%S"),
                   "viewport": IPHONE["viewport"], "rows": rows}, fh, ensure_ascii=False, indent=2)
    print("\n%d 项 · %d 过 · %d 红" % (len(rows), len(rows) - len(bad), len(bad)))
    print("证据：%s" % out_dir)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
