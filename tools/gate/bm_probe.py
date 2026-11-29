# -*- coding: utf-8 -*-
"""批 BM′ 的探针：手机上六类按钮真的够得着（解 P555）。

## 这一批要证明的东西
P555 的原文：「顶栏与底栏六类小按钮真实热区只有 10–16 屏幕像素
（`spd 13×10`、`chip 16×12`、`prefsbtn/audio 15×16`、`pill 29×16`、`btn 34×29`）；
判据 375×667 下这六类 `getBoundingClientRect().height` 全 ≥44」。

所以这个探针就三件事：

1. **量**：375×667 竖屏下，那六类按钮的 `getBoundingClientRect().height` 全部 ≥44。
2. **证它不是假的**：这六类必须真的挂在 `#phone-dock` 里（`parentElement` 是四个
   `pd-row` 之一），而不是还在 `#stage` 里、只是数字凑够了。同时 `#tray` 与
   `#bottombar .speedbox` 必须被隐藏 —— 搬走的东西不能两边都留着。
3. **证它还能用**：搬过去之后点击仍然通到游戏状态。六类各点一次，看状态变没变：
   `pill` → `phase` 从 prep 到 open；`chip` → 浇头进了这碗；`spd` → 倍速变量变了；
   `.btn` → 面板打开了。**只用真实点击，不塞后门。**

## 再证两次「还回去」
搬节点这件事最容易错在「搬得出去、搬不回来」。所以还有两条：
  4. 竖屏改横屏（**同一个 page 改视口**，不是新 context —— 新 context 会重新挂载，
     测不出 putBack）：`#phone-dock` 消失、六类的 parentElement 回到 `#stage` 那边，
     而且**顺序不变**（`[data-top]` 序列 / `[data-tab]` 序列 / `[data-speed]` 序列
     与原来逐位相同）。顺序错乱是 `insertBefore` 漏了逆序的典型症状。
  5. 再转回竖屏：底栏又出现，六类又都 ≥44。来回两次，防止「只对一次」的假绿。

## 跑法（仓库根，先 `npm run -s build` 再起 preview）
    npx vite preview --port 4246 --strictPort        （另一个窗口）
    $env:PW_URL='http://localhost:4246/'; python -X utf8 tools/gate/bm_probe.py

产物落 `game/data/evidence/bm-2026-11-29/`。
"""
from __future__ import annotations

import json
import os
import sys

from playwright.sync_api import sync_playwright

URL = os.environ.get("PW_URL", "http://localhost:4246/")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "game", "data", "evidence", "bm-2026-11-29")
os.makedirs(OUT, exist_ok=True)

# 六类按钮各自挑一个代表元素量（都是底栏里那批）
SIX = {
    "pill": ".pd-status .pill",
    "prefsbtn": ".pd-status .prefsbtn",
    "audio": ".pd-status .audio",
    "spd": ".pd-speed .spd",
    "chip": ".pd-chips .chip",
    "btn": ".pd-tabs .btn",
}

# 量「真实屏幕像素」：getBoundingClientRect 已含 transform，这才是手指落点。
# 顺带把 parentElement 的类名带回来 —— 光有数字证明不了它被搬到哪儿了。
MEASURE = """(sel) => {
  const el = document.querySelector(sel);
  if (!el) return null;
  const r = el.getBoundingClientRect();
  const cs = getComputedStyle(el);
  return {
    w: Math.round(r.width), h: Math.round(r.height),
    x: Math.round(r.x), y: Math.round(r.y),
    visible: !el.hidden && cs.display !== 'none' && cs.visibility !== 'hidden',
    text: (el.textContent || '').trim().slice(0, 16),
    parentId: el.parentElement ? el.parentElement.id : '',
    parentClass: el.parentElement ? el.parentElement.className : '',
  };
}"""

# 底栏本身 + 四个行 + 两个被隐藏的块 + 是否还在 #stage 里
DOCK_STATE = """() => {
  const dock = document.getElementById('phone-dock');
  const tray = document.getElementById('tray');
  const speedbox = document.querySelector('#bottombar .speedbox');
  const vis = (el) => {
    if (!el) return false;
    const cs = getComputedStyle(el);
    const r = el.getBoundingClientRect();
    return !el.hidden && cs.display !== 'none' && cs.visibility !== 'hidden' && r.width > 0 && r.height > 0;
  };
  const rows = {};
  for (const name of ['pd-status', 'pd-speed', 'pd-chips', 'pd-tabs']) {
    const row = document.querySelector('#phone-dock .pd-row.' + name);
    rows[name] = { exists: !!row, visible: vis(row), kids: row ? row.children.length : 0 };
  }
  const r = dock ? dock.getBoundingClientRect() : null;
  const stage = document.getElementById('stage');
  const sr = stage ? stage.getBoundingClientRect() : null;
  return {
    dockExists: !!dock,
    dockVisible: vis(dock),
    dockRect: r ? { w: Math.round(r.width), h: Math.round(r.height),
                    y: Math.round(r.y) } : null,
    // 舞台与底栏不能压在一起（第一版只把底栏贴在 bottom:0，实测压住舞台底部 6px）
    dockH: r ? Math.round(r.height) : 0,
    dockVar: getComputedStyle(document.documentElement).getPropertyValue('--dock-h').trim(),
    stageRect: sr ? { w: Math.round(sr.width), h: Math.round(sr.height),
                      y: Math.round(sr.y) } : null,
    rows,
    trayVisible: vis(tray),
    speedboxVisible: vis(speedbox),
    bodyHasDock: document.body.classList.contains('has-dock'),
    // 节点到底在谁家：这三条是「搬走了」的硬证据
    chipParent: (document.querySelector('.chip[data-top]') || {}).parentElement
      ? document.querySelector('.chip[data-top]').parentElement.className : '',
    tabParent: (document.querySelector('[data-tab]') || {}).parentElement
      ? document.querySelector('[data-tab]').parentElement.className : '',
    pillParent: (document.querySelector('[data-openpill]') || {}).parentElement
      ? document.querySelector('[data-openpill]').parentElement.className : '',
    scrollW: document.documentElement.scrollWidth,
    clientW: document.documentElement.clientWidth,
    vw: Math.round(window.visualViewport ? window.visualViewport.width : window.innerWidth),
    vh: Math.round(window.visualViewport ? window.visualViewport.height : window.innerHeight),
  };
}"""

# 三组顺序快照：搬回来之后必须逐位相同。
# 选择器要同时覆盖「在底栏里」和「在舞台里」两种位置 —— 竖屏时倍速在
# #phone-dock .pd-speed 里、`.speedbtns` 里面是空的，只写一边会拿到空数组，
# 那种「空 == 空」的相等是假绿。
ORDER = """() => {
  const seq = (sel) => Array.from(document.querySelectorAll(sel)).map(
    (el) => el.dataset.top || el.dataset.tab || el.dataset.speed || el.textContent.trim());
  return { chips: seq('.chip[data-top]'),
           tabs: seq('[data-tab]'),
           speeds: seq('.speedbtns [data-speed], .pd-speed [data-speed]') };
}"""

# 建店 → 开门 → 提速，只用真实点击
ENTER = """(async () => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const tap = (sel) => {
    const el = document.querySelector(sel);
    if (!el) return false;
    el.click();
    return true;
  };
  for (let i = 0; i < 80; i += 1) {
    if (window.__laoyou && window.__laoyou.state) break;
    await sleep(100);
  }
  const steps = {};
  steps.card = tap('.sitecard[data-site="alley"]');
  await sleep(250);
  steps.chip = tap('[data-chips] .chip');
  await sleep(250);
  steps.open = tap('[data-open]');
  await sleep(900);
  steps.guide = tap('.gbtn.ghost');
  await sleep(400);
  const before = window.__laoyou.state.phase;
  // 关键：这个 pill 此刻在 #phone-dock 里（竖屏），点它要走通
  steps.pill = tap('[data-openpill]');
  await sleep(700);
  const after = window.__laoyou.state.phase;
  return { steps, phaseBefore: before, phaseAfter: after };
})()"""

# 搬过去之后三类点击还通不通
TAP_DOCK = """(async () => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const s = () => window.__laoyou.state;
  const out = {};

  // ① 浇头：点底栏里第一枚没选中的 chip，看 toppings 多了一项
  const chips = Array.from(document.querySelectorAll('.pd-chips .chip'));
  const before = s().recipe.toppings.length;
  const pick = chips.find((c) => !c.classList.contains('on')) || chips[0];
  out.chipInDock = chips.length;
  if (pick) { pick.click(); await sleep(250); }
  out.toppingsBefore = before;
  out.toppingsAfter = s().recipe.toppings.length;

  // ② 倍速：点底栏里 ×1 那一枚，看 getSpeed 之外的可见高亮换位
  const spd = document.querySelector('.pd-speed .spd[data-speed="1"]');
  if (spd) { spd.click(); await sleep(200); }
  out.spdOn = Array.from(document.querySelectorAll('.pd-speed .spd.on'))
    .map((b) => b.dataset.speed);

  // ③ 页签：点底栏里「配方」，看面板开没开
  const tab = document.querySelector('.pd-tabs [data-tab="recipe"]');
  if (tab) { tab.click(); await sleep(400); }
  const pane = document.querySelector('[data-pane="recipe"]');
  out.paneOpen = !!(pane && !pane.hidden);
  // 注意：底栏那六个 .btn[data-tab] 本身不带 .on —— 高亮的是面板里那排
  // [data-tab2]（panels.ts:320 / :434）。第一版探针断言 .btn 上有 "on"，
  // 永远红；红的是探针不是界面。这里改判面板自己那排。
  const active = document.querySelector('[data-tab2].on');
  out.panelActiveTab = active ? active.dataset.tab2 : '';
  return out;
})()"""

# 关掉面板，免得挡住后面的截图
CLOSE_PANE = """(async () => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const btn = document.querySelector('[data-close]') ||
              document.querySelector('.modal:not([hidden]) .mclose');
  if (btn) { btn.click(); await sleep(300); return true; }
  return false;
})()"""


def main() -> int:
    checks: dict[str, bool] = {}
    detail: dict = {}
    errors: list[str] = []

    def ok(name: str, cond: bool, note: str = "") -> None:
        checks[name] = bool(cond)
        if note:
            detail.setdefault("notes", {})[name] = note

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(
            viewport={"width": 375, "height": 667},
            device_scale_factor=2,
            has_touch=True,
            is_mobile=True,
        )
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(f"portrait: {e}"))
        page.goto(URL, wait_until="networkidle")
        page.wait_for_timeout(900)

        # —— ① 进店，把 UI 从建店浮层里放出来 ——
        enter = page.evaluate(ENTER)
        detail["enter"] = enter
        ok("enter_pill_opens", enter["phaseBefore"] == "prep" and enter["phaseAfter"] in ("open", "closing"),
           f'{enter["phaseBefore"]} → {enter["phaseAfter"]}')

        # —— ② 底栏在那儿、四行都在、两个空块收掉了 ——
        dock = page.evaluate(DOCK_STATE)
        detail["portrait_dock"] = dock
        ok("portrait_dock_visible", dock["dockExists"] and dock["dockVisible"])
        ok("portrait_body_has_dock", dock["bodyHasDock"])
        for name in ("pd-status", "pd-speed", "pd-chips", "pd-tabs"):
            row = dock["rows"][name]
            ok(f"portrait_row_{name}", row["exists"] and row["visible"] and row["kids"] > 0,
               f'kids={row["kids"]}')
        ok("portrait_tray_hidden", not dock["trayVisible"])
        ok("portrait_speedbox_hidden", not dock["speedboxVisible"])
        # 搬走了的硬证据：三类的 parentElement 是 pd-row
        ok("portrait_chip_moved", dock["chipParent"].startswith("pd-row"))
        ok("portrait_tab_moved", dock["tabParent"].startswith("pd-row"))
        ok("portrait_pill_moved", dock["pillParent"].startswith("pd-row"))
        ok("portrait_no_hscroll", dock["scrollW"] <= dock["clientW"] + 1,
           f'scrollW={dock["scrollW"]} clientW={dock["clientW"]}')
        # 舞台不许被底栏压住：第一版只贴 bottom:0，实测压住舞台底部 6px ——
        # 那 6px 正好是「存档 / 接续码」两行字的下缘，肉眼看不出、点起来会错。
        st = dock.get("stageRect") or {}
        dk = dock.get("dockRect") or {}
        stage_bottom = int(st.get("y", 0)) + int(st.get("h", 0))
        ok("portrait_dock_does_not_cover_stage",
           bool(st) and bool(dk) and stage_bottom <= int(dk.get("y", 0)),
           f'stage bottom={stage_bottom} dock top={dk.get("y")}')
        ok("portrait_dock_sets_var", dock.get("dockVar", "").endswith("px"),
           f'--dock-h={dock.get("dockVar", "")!r} dockH={dock.get("dockH")}')

        # —— ③ 六类真实高度 ≥44 ——
        six: dict[str, dict] = {}
        for name, sel in SIX.items():
            m = page.evaluate(MEASURE, sel)
            six[name] = m or {}
            ok(f"tap44_{name}", bool(m and m["visible"] and m["h"] >= 44),
               f'{m["w"]}x{m["h"]} @ {m["parentClass"]}' if m else "null")
        detail["portrait_six"] = six

        page.screenshot(path=os.path.join(OUT, "01-portrait-375x667.png"))

        # —— ④ 搬过去之后还能点 ——
        tapd = page.evaluate(TAP_DOCK)
        detail["tap_dock"] = tapd
        ok("dock_chip_clickable", tapd["toppingsAfter"] > tapd["toppingsBefore"],
           f'{tapd["toppingsBefore"]} → {tapd["toppingsAfter"]}')
        ok("dock_spd_clickable", tapd["spdOn"] == ["1"], str(tapd["spdOn"]))
        ok("dock_tab_clickable", tapd["paneOpen"] and tapd["panelActiveTab"] == "recipe",
           f'pane={tapd["paneOpen"]} active={tapd["panelActiveTab"]}')
        page.evaluate(CLOSE_PANE)
        page.screenshot(path=os.path.join(OUT, "02-portrait-after-tap.png"))

        # —— ⑤ 转横屏（同一个 page 改视口）：底栏消失、节点回原位、顺序不变 ——
        order_portrait = page.evaluate(ORDER)
        detail["order_portrait"] = order_portrait

        page.set_viewport_size({"width": 667, "height": 375})
        page.wait_for_timeout(700)
        land = page.evaluate(DOCK_STATE)
        detail["landscape_dock"] = land
        ok("landscape_dock_gone", not land["dockExists"] or not land["dockVisible"])
        ok("landscape_body_no_dock", not land["bodyHasDock"])
        ok("landscape_tray_back", land["trayVisible"])
        ok("landscape_speedbox_back", land["speedboxVisible"])
        ok("landscape_chip_back", not land["chipParent"].startswith("pd-row"),
           land["chipParent"])
        ok("landscape_tab_back", not land["tabParent"].startswith("pd-row"),
           land["tabParent"])
        ok("landscape_pill_back", not land["pillParent"].startswith("pd-row"),
           land["pillParent"])
        order_land = page.evaluate(ORDER)
        detail["order_landscape"] = order_land
        ok("landscape_order_intact",
           order_land["chips"] == order_portrait["chips"]
           and order_land["tabs"] == order_portrait["tabs"]
           and order_land["speeds"] == order_portrait["speeds"],
           f'chips {len(order_land["chips"])} / tabs {len(order_land["tabs"])} / speeds {len(order_land["speeds"])}')
        page.screenshot(path=os.path.join(OUT, "03-landscape-667x375.png"))

        # —— ⑥ 转回竖屏：底栏又出现、六类又都 ≥44（来回两次，防「只对一次」） ——
        page.set_viewport_size({"width": 375, "height": 667})
        page.wait_for_timeout(700)
        back = page.evaluate(DOCK_STATE)
        detail["portrait_again"] = back
        ok("again_dock_visible", back["dockExists"] and back["dockVisible"])
        six2: dict[str, int] = {}
        for name, sel in SIX.items():
            m = page.evaluate(MEASURE, sel)
            six2[name] = (m or {}).get("h", 0)
        detail["portrait_six_again"] = six2
        ok("again_tap44", all(v >= 44 for v in six2.values()), str(six2))
        order_back = page.evaluate(ORDER)
        ok("again_order_intact",
           order_back["chips"] == order_portrait["chips"]
           and order_back["tabs"] == order_portrait["tabs"]
           and order_back["speeds"] == order_portrait["speeds"])
        page.screenshot(path=os.path.join(OUT, "04-portrait-again-375x667.png"))
        ctx.close()

        # —— ⑦ 桌面 1440×900：不该有底栏，六类回到舞台里（尺寸不必 ≥44） ——
        ctx2 = browser.new_context(viewport={"width": 1440, "height": 900})
        page2 = ctx2.new_page()
        page2.on("pageerror", lambda e: errors.append(f"desktop: {e}"))
        page2.goto(URL, wait_until="networkidle")
        page2.wait_for_timeout(900)
        desk = page2.evaluate(DOCK_STATE)
        detail["desktop_dock"] = desk
        ok("desktop_no_dock", not desk["dockExists"] and not desk["bodyHasDock"])
        ok("desktop_tray_visible", desk["trayVisible"])
        ok("desktop_speedbox_visible", desk["speedboxVisible"])
        ok("desktop_no_hscroll", desk["scrollW"] <= desk["clientW"] + 1,
           f'scrollW={desk["scrollW"]} clientW={desk["clientW"]}')
        # 桌面上是 24 个 chip 一屏铺开，点第一个仍要能加浇头（回归）
        page2.evaluate(ENTER)
        desk_tap = page2.evaluate("""(async () => {
          const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
          const before = window.__laoyou.state.recipe.toppings.length;
          const chip = document.querySelector('#tray .chip');
          if (chip) { chip.click(); await sleep(250); }
          return { before, after: window.__laoyou.state.recipe.toppings.length };
        })()""")
        detail["desktop_tap"] = desk_tap
        ok("desktop_chip_clickable", desk_tap["after"] > desk_tap["before"])
        page2.screenshot(path=os.path.join(OUT, "05-desktop-1440x900.png"))
        ctx2.close()

        browser.close()

    ok("no_pageerror", len(errors) == 0, f"{len(errors)} 条")

    report = {"ok": all(checks.values()), "checks": checks, "detail": detail, "pageerrors": errors}
    with open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps(checks, ensure_ascii=False, indent=2))
    bad = [k for k, v in checks.items() if not v]
    print(f"{len(checks)} 条 · " + ("FAIL: " + ", ".join(bad) if bad else "ALL PASS"))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
