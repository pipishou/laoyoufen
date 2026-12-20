# -*- coding: utf-8 -*-
"""iPhone 流程体检（Playwright **WebKit**）· 批 MB28′ 起 · P949 的量尺。

批 MB31′ 扩成**五档机型矩阵**（解 P1036 的「自动量尺那一半」）：

    iphone393  393×844  老档 —— 口径一字不改（六条 key 原样保留，主窗的历史绿照样能对）
    iphone390  390×844  iPhone 14/15
    iphone430  430×932  iPhone 15 Pro Max
    android360 360×800  常见国产安卓小屏（dpr 3）
    android412 412×915  常见国产安卓大屏（dpr 2.625）

**为什么扩**：P949 起这条量尺只量 393 一档，而「393 是绿的」推不出「360 是绿的」——
安卓 360 的逻辑宽比 393 窄 33 px，恰好是最容易把三枚营业按钮挤出去的那一档。

**口径不变**（任务书原话）：每档仍然只量这四件事 + 一条无报错，判据与话术都不改：

1. `dock_no_cover`：营业期三个动作按钮（`.fzbtn`）与 `#phone-dock` 有没有交叠；
2. `dock_present_readout`：这一档挂不挂底栏（读数，不作判据）；
3. `vh_vs_visual`：`100vh` 与 `visualViewport.height` 的差（Safari 地址栏那条老坑）；
4. `reload_restores`：`page.reload()` 后自动存档能不能把局面接回来（`phase === "open"`）；
5. `ledger_expand_sticks`：账本点「展开」后行数变成全部，且滚动后 400 ms 不弹回；
6. `no_pageerror`：全程没有页面异常。

**老档的 key 不加后缀，新档一律 `key@<档位 id>`** —— 这样任何按老 key 取值的脚本
（含主窗的回执核对）都不会因为多出四档而失配；同时每条新读数都能追到是哪一档。

**诚实声明**：真机 iOS/安卓的 `visibilitychange` 挂起、内存回收、双指缩放、输入法顶起
都没法在这里复现；五档只覆盖「排版 / 视口 / 存档 / 滚动持久」四类，别的仍需真机。

用法：
    python -X utf8 tools/gate/iphone_flow_probe.py --url http://localhost:4247/
    python -X utf8 tools/gate/iphone_flow_probe.py --url ... --tag mb31 --only iphone393
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

from playwright.sync_api import sync_playwright
# --- 看门狗（P1055）：一支卡死不许静默挂住整批，详见 probe_watchdog.py ---
import probe_watchdog  # noqa: E402
if __name__ == "__main__":
    probe_watchdog.arm("iphone_flow")

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def _evid(tag: str) -> str:
    # 批 MB31′（P1036）起，证据落本批 slug 的子目录：<slug>/<tag>/。
    # 老档读数仍按 tag 名称可取（p949 = 393 档历史基线），只是换了外层 slug。
    d = os.path.join(ROOT, "game", "data", "evidence", "mb31-2026-12-13", tag)
    os.makedirs(d, exist_ok=True)
    return d


# 老档：一个字都不许动（P949 的基线，历史读数要能对照）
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

UA_IPHONE = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1"
)
UA_ANDROID = (
    "Mozilla/5.0 (Linux; Android 14; {model}) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36"
)


def _dev(w, h, dpr, ua):
    return dict(
        viewport={"width": w, "height": h},
        device_scale_factor=dpr,
        is_mobile=True,
        has_touch=True,
        user_agent=ua,
    )


# (档位 id, 人读名字, context 参数)
# 老档排第一：万一新档挂了，先跑的那一档读数仍然可与历史对照。
DEVICES = (
    ("iphone393", "iPhone 393×844（老档）", IPHONE),
    ("iphone390", "iPhone 390×844", _dev(390, 844, 3, UA_IPHONE)),
    ("iphone430", "iPhone 430×932", _dev(430, 932, 3, UA_IPHONE)),
    ("android360", "Android 360×800", _dev(360, 800, 3, UA_ANDROID.format(model="PJD110"))),
    ("android412", "Android 412×915", _dev(412, 915, 2.625, UA_ANDROID.format(model="22081212C"))),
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


def run_device(p, args, dev_id, dev_name, ctx_args, out_dir, ok):
    """跑一档，把六条读数交给 ok()。老档的 key 不加后缀，新档加 `@<id>`。"""
    suffix = "" if dev_id == "iphone393" else "@" + dev_id

    def k(name):
        return name + suffix

    print("\n── %s（%s）" % (dev_name, dev_id))
    browser = p.webkit.launch(headless=True)
    ctx = browser.new_context(**ctx_args)
    pg = ctx.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    rows_start = None

    try:
        enter(pg, args.url)
        pg.wait_for_timeout(600)
        shot = os.path.join(out_dir, "%s-portrait.png" % dev_id)
        pg.screenshot(path=shot)

        d = pg.evaluate(READ_DOCK)
        opened_overlay = False
        if not d["btns"]:
            # MB78′（2026-12-20）起：手机竖屏把 候餐/热卖/动作按钮 收进「一行摘要 → 叠层」，
            # 三枚 .fzbtn 默认不挂（旧探针直接找会读到 0 枚）。先点开摘要入口 [data-right-more]，
            # 再量「三枚都在、都点得到自己、不被底栏压」——判据原样保留，只换打开方式。
            more = pg.query_selector("[data-right-more]")
            if more is not None and more.is_visible():
                more.click()
                pg.wait_for_timeout(450)
                opened_overlay = True
                d = pg.evaluate(READ_DOCK)
        cover = 0.0
        for b in d["btns"]:
            cover += overlap(b["r"], d["dock"])
        btn_ok = all(b["self"] for b in d["btns"]) if d["btns"] else False
        # 窄屏这一档底栏会不会挂是另一回事，所以判据保持原口径：
        # 「三枚营业按钮都在、都点得到自己、并且与底栏不交叠」。
        ok(k("dock_no_cover"),
           bool(d["btns"]) and cover <= 1.0 and btn_ok,
           "%s · 底栏 %s · 三枚按钮 %d 枚 · 交叠 %.1f px² · 命中自身 %s"
           % (dev_name, "未挂（本档不启用）" if d["dock"] is None else "高 %s" % round(d["dock"].get("h", 0)),
              len(d["btns"]), cover, btn_ok))
        ok(k("dock_present_readout"), True,
           "%s · #phone-dock %s（P962 之后底栏只在 strip 档出现，竖屏大屏走页签栏）"
           % (dev_name, "不存在" if d["dock"] is None else "存在，高 %s" % round(d["dock"].get("h", 0))))
        if opened_overlay:
            # 量完把叠层收回去（Esc 是产品自己的出口），后面的档位流程仍走常显界面。
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(320)

        vh, vv = d["vh"], d["vv"]
        diff = abs((vh or 0) - (vv or vh or 0))
        ok(k("vh_vs_visual"), diff <= 1.0,
           "%s · innerHeight %s · visualViewport %s · 差 %.1f px（>1 就会被地址栏切）"
           % (dev_name, vh, vv, diff))

        before = pg.evaluate("() => window.__laoyou && window.__laoyou.state ? window.__laoyou.state.phase : null")
        pg.reload(wait_until="load")
        pg.wait_for_timeout(1600)
        after = pg.evaluate("() => window.__laoyou && window.__laoyou.state ? window.__laoyou.state.phase : null")
        ok(k("reload_restores"), after == before and after is not None,
           "%s · 重载前 %s → 重载后 %s（自动存档要把它接回来）" % (dev_name, before, after))

        click(pg, '[data-tab="ledger"]')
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
        ok(k("ledger_expand_sticks"),
           seeded > 0 and l2["rows"] > l1["rows"] and stuck,
           "%s · 注入日志 %s 条 · 行数 %s → %s · 展开键「%s」· 段尾「%s」· 滚到 %s（可滚 %s）→ scrollTop %s（不弹回=%s）"
           % (dev_name, seeded, l1["rows"], l2["rows"], l2["moreText"], l2["droppedText"],
              target, l2["maxScroll"], got, stuck))

        ok(k("no_pageerror"), not errors,
           "%s · pageerror %d 条%s" % (dev_name, len(errors), "：" + errors[0][:80] if errors else ""))
    finally:
        ctx.close()
        browser.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4246/")
    ap.add_argument("--tag", default="p1036")
    ap.add_argument("--only", default="", help="只跑某一档（如 iphone393），排障用")
    args = ap.parse_args()

    out_dir = _evid(args.tag)
    rows = []

    def ok(key, cond, detail):
        rows.append({"key": key, "ok": bool(cond), "detail": detail, "tier": key.split("@")[-1] if "@" in key else "iphone393"})
        print(("  OK  " if cond else "  RED ") + key + " · " + detail)

    todo = [d for d in DEVICES if not args.only or d[0] == args.only]
    with sync_playwright() as p:
        for dev_id, dev_name, ctx_args in todo:
            run_device(p, args, dev_id, dev_name, ctx_args, out_dir, ok)

    bad = [r for r in rows if not r["ok"]]
    tiers = sorted({r["tier"] for r in rows})
    with open(os.path.join(out_dir, "readings.json"), "w", encoding="utf-8") as fh:
        json.dump({"url": args.url, "tag": args.tag, "at": time.strftime("%Y-%m-%d %H:%M:%S"),
                   "devices": [{"id": d[0], "name": d[1], "viewport": d[2]["viewport"],
                                "dpr": d[2]["device_scale_factor"]} for d in todo],
                   "tiers_done": tiers, "tiers_all": [d[0] for d in DEVICES],
                   "rows": rows}, fh, ensure_ascii=False, indent=2)
    print("\n%d 项 · %d 过 · %d 红" % (len(rows), len(rows) - len(bad), len(bad)))
    if bad:
        print("红：" + ", ".join(r["key"] for r in bad))
    print("证据：%s" % out_dir)
    # 末行固定报「档位 N/5」：主窗只看这一行也能判断是不是五档都真跑了（--only 时 N 会小于 5，是真话）
    print("档位 %d/%d" % (len(tiers), len(DEVICES)))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
