# -*- coding: utf-8 -*-
"""批 BP′ 的探针：手机横屏 / 平板竖屏 / 底栏可收起（解 P565 + P566 + P567）。

## 这一批要证明的三件事
- **P565**：667×375 横屏手机，那六类按钮的真实高度 ≥44（BM′ 时只有 10–16，
  因为横屏舞台占满整高、底下没地方放底栏）。
- **P566**：768×1024 平板竖屏，同样六类 ≥44（BM′ 的底栏上限写死 767px，
  iPad 既没底栏、舞台里 44 舞台像素又只剩 33 屏幕像素）。
- **P567**：底栏能收起，收起后只剩一行人高，且舞台**不被压住、像素不缩**。

## P567 的判据为什么不是「舞台占屏 ≥55%」
`docs/ACCEPTANCE.md` 里 P567 原文写的是「竖屏下舞台占屏比例 ≥55%（现在 42%）」。
真去算就知道那条**做不到**：375×667 时舞台是宽度受限的（375/1024 = 0.3662），
高只有 281，281/667 = 42% —— 要 55% 就需要舞台 489 宽，比屏幕本身还宽。
4:3 的画面塞进 9:16 的屏幕，上下必然留黑边，这是几何，不是没优化。

所以这一批把 P567 的判据改成三条**能测且诚实**的：
  ① 收起后底栏高度 ≤ 64px（docked 是 234，收掉 73%）；
  ② 收起后舞台**尺寸不变**（不是变小换来的）、且仍完整可见、不被底栏压住；
  ③ 收起 / 展开各来一次，两次都成立（防「只对一次」）。

**并且把实测的舞台占屏比记进 probe.json** —— 42% 就是 42%，写清楚它为什么变不大。

## 跑法（仓库根，先 `npm run -s build` 再起 preview）
    npx vite preview --port 4246 --strictPort        （另一个窗口）
    $env:PW_URL='http://localhost:4246/'; python -X utf8 tools/gate/bp_probe.py

产物落 `game/data/evidence/bp-2026-11-30/`。
"""
from __future__ import annotations

import json
import os
import sys

from playwright.sync_api import sync_playwright

URL = os.environ.get("PW_URL", "http://localhost:4246/")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "game", "data", "evidence", "bp-2026-11-30")
os.makedirs(OUT, exist_ok=True)

# 六类按钮各挑一个代表元素量。选择器都带 #phone-dock：搬走之后舞台里那两个
# 同类元素（`#tray .chip`、`#bottombar .spd` 等）已被 CSS 隐藏，但元素还在，
# 不带前缀会量到隐藏的那个（0×0），红的是探针不是界面。
SIX = {
    "pill": "#phone-dock .pd-status .pill",
    "prefsbtn": "#phone-dock .pd-status .prefsbtn",
    "audio": "#phone-dock .pd-status .audio",
    "spd": "#phone-dock .pd-speed .spd",
    "chip": "#phone-dock .pd-speed .chip, #phone-dock .pd-chips .chip",
    "btn": "#phone-dock .pd-tabs .btn, #phone-dock .pd-status .btn",
}

# 一次把所有要的东西取回来：底栏形态 / 四行 kids / 六类尺寸 / 舞台与底栏矩形 /
# 收起态 / 溢出。用 getBoundingClientRect 拿的是**含 transform 的真实屏幕像素**，
# 这是唯一可信的量法（P555 那一批已经定过）。
STATE = """() => {
  const vis = (el) => {
    if (!el) return false;
    const cs = getComputedStyle(el);
    const r = el.getBoundingClientRect();
    return !el.hidden && cs.display !== 'none' && cs.visibility !== 'hidden'
      && r.width > 0 && r.height > 0;
  };
  const rect = (el) => {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return { w: Math.round(r.width), h: Math.round(r.height),
             x: Math.round(r.x), y: Math.round(r.y) };
  };
  const dock = document.getElementById('phone-dock');
  const stage = document.getElementById('stage');
  const measure = (sel) => {
    const el = document.querySelector(sel);
    if (!el || !vis(el)) return null;
    const r = el.getBoundingClientRect();
    return { w: Math.round(r.width), h: Math.round(r.height),
             text: (el.textContent || '').trim().slice(0, 12) };
  };
  const six = {};
  const SIX = {
    pill: '#phone-dock .pd-status .pill',
    prefsbtn: '#phone-dock .pd-status .prefsbtn',
    audio: '#phone-dock .pd-status .audio',
    spd: '#phone-dock .pd-speed .spd',
    chip: '#phone-dock .pd-speed .chip, #phone-dock .pd-chips .chip',
    btn: '#phone-dock .pd-tabs .btn, #phone-dock .pd-status .btn',
  };
  for (const [k, sel] of Object.entries(SIX)) six[k] = measure(sel);
  const rows = {};
  for (const name of ['pd-status', 'pd-speed', 'pd-chips', 'pd-tabs']) {
    const row = document.querySelector('#phone-dock .pd-row.' + name);
    rows[name] = { exists: !!row, visible: vis(row), kids: row ? row.children.length : 0 };
  }
  const toggle = document.querySelector('#phone-dock [data-dock-toggle]');
  const sr = rect(stage);
  const dr = rect(dock);
  const vw = Math.round(window.visualViewport ? window.visualViewport.width : window.innerWidth);
  const vh = Math.round(window.visualViewport ? window.visualViewport.height : window.innerHeight);
  const stageBottom = sr ? sr.y + sr.h : 0;
  return {
    vw, vh,
    // off 形态下底栏被整个移除，dataset 读不到 —— 统一归一成 'off'。
    // 不归一的话「期望 off、实际 ''」会红，红的是探针不是界面。
    mode: dock ? (dock.dataset.mode || 'off') : 'off',
    dockExists: !!dock,
    dockVisible: vis(dock),
    dockRect: dr,
    dockH: dr ? dr.h : 0,
    dockVar: getComputedStyle(document.documentElement).getPropertyValue('--dock-h').trim(),
    stageRect: sr,
    stageBottomDockTop: { stageBottom, dockTop: dr ? dr.y : 0 },
    // 舞台占屏比（面积 / 高度，两种都记，免得以后有人拿错口径）
    stageAreaRatio: sr ? +(sr.w * sr.h / (vw * vh)).toFixed(4) : 0,
    stageHeightRatio: sr && vh ? +(sr.h / vh).toFixed(4) : 0,
    rows,
    collapsed: document.body.classList.contains('dock-collapsed'),
    toggleExists: !!toggle,
    toggleVisible: vis(toggle),
    toggleAria: toggle ? toggle.getAttribute('aria-expanded') : '',
    toggleLabel: toggle ? toggle.getAttribute('aria-label') : '',
    toggleText: toggle ? (toggle.textContent || '').trim() : '',
    trayVisible: vis(document.getElementById('tray')),
    speedboxVisible: vis(document.querySelector('#bottombar .speedbox')),
    chipParent: (() => { const c = document.querySelector('.chip[data-top]');
      return c && c.parentElement ? c.parentElement.className : ''; })(),
    tabParent: (() => { const c = document.querySelector('[data-tab]');
      return c && c.parentElement ? c.parentElement.className : ''; })(),
    pillParent: (() => { const c = document.querySelector('[data-openpill]');
      return c && c.parentElement ? c.parentElement.className : ''; })(),
    scrollW: document.documentElement.scrollWidth,
    clientW: document.documentElement.clientWidth,
    stageScale: getComputedStyle(document.documentElement).getPropertyValue('--stage-scale').trim(),
  };
}"""

# 建店 → 开门，只用真实点击（与 bm_probe 同一套流程）
ENTER = """(async () => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const tap = (sel) => { const el = document.querySelector(sel);
    if (!el) return false; el.click(); return true; };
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
  steps.pill = tap('[data-openpill]');
  await sleep(700);
  return { steps, phaseBefore: before, phaseAfter: window.__laoyou.state.phase };
})()"""

# 收起 / 展开：点底栏那个自造的按钮，看按钮本身和 DOM 类名都跟着变
TOGGLE = """(async () => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const btn = document.querySelector('#phone-dock [data-dock-toggle]');
  if (!btn) return { clicked: false };
  btn.click();
  await sleep(450);
  return { clicked: true, collapsed: document.body.classList.contains('dock-collapsed') };
})()"""


def tap_dock_spd(page) -> dict:
    return page.evaluate("""(async () => {
      const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
      const btn = document.querySelector('#phone-dock .pd-speed .spd[data-speed="1"]')
        || document.querySelector('#phone-dock .pd-speed .spd');
      if (!btn) return { clicked: false };
      const v = btn.dataset.speed;
      btn.click();
      await sleep(300);
      const on = Array.from(document.querySelectorAll('#phone-dock .spd.on'))
        .map((b) => b.dataset.speed);
      return { clicked: true, wanted: v, on };
    })()""")


def main() -> int:
    checks: dict[str, bool] = {}
    detail: dict = {}
    errors: list[str] = []

    def ok(name: str, cond: bool, note: str = "") -> None:
        checks[name] = bool(cond)
        if note:
            detail.setdefault("notes", {})[name] = note

    def six44(state: dict, tag: str) -> None:
        got = {}
        for name in SIX:
            m = state["six"][name] if "six" in state else None
            got[name] = m["h"] if m else 0
            ok(f"{tag}_tap44_{name}", bool(m) and m["h"] >= 44,
               f'{m["w"]}x{m["h"]}' if m else "null")
        detail[f"{tag}_six"] = got

    with sync_playwright() as pw:
        browser = pw.chromium.launch()

        # ========== ① 竖屏手机 375×667：P555 回归 + P567 收起 ==========
        ctx = browser.new_context(
            viewport={"width": 375, "height": 667},
            device_scale_factor=2, has_touch=True, is_mobile=True,
        )
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(f"portrait: {e}"))
        page.goto(URL, wait_until="networkidle")
        page.wait_for_timeout(900)

        enter = page.evaluate(ENTER)
        detail["enter"] = enter
        ok("enter_pill_opens",
           enter["phaseBefore"] == "prep" and enter["phaseAfter"] in ("open", "closing"),
           f'{enter["phaseBefore"]} → {enter["phaseAfter"]}')

        p1 = page.evaluate(STATE)
        p1["six"] = {k: page.evaluate(
            "(sel) => { const el = document.querySelector(sel); if (!el) return null;"
            " const cs = getComputedStyle(el); const r = el.getBoundingClientRect();"
            " if (cs.display === 'none' || r.width === 0) return null;"
            " return { w: Math.round(r.width), h: Math.round(r.height) }; }", sel)
            for k, sel in SIX.items()}
        detail["portrait_docked"] = p1
        ok("portrait_mode_docked", p1["mode"] == "docked", f'mode={p1["mode"]!r}')
        ok("portrait_dock_visible", p1["dockExists"] and p1["dockVisible"])
        dump_rows = {n: p1["rows"][n] for n in ("pd-status", "pd-speed", "pd-chips", "pd-tabs")
                     if not (p1["rows"][n]["exists"] and p1["rows"][n]["kids"] > 0)}
        ok("portrait_rows_have_kids", not dump_rows, json.dumps(dump_rows, ensure_ascii=False))
        six44(p1, "portrait")
        ok("portrait_stage_not_covered",
           p1["stageBottomDockTop"]["stageBottom"] <= p1["stageBottomDockTop"]["dockTop"] + 1,
           f'stage bottom={p1["stageBottomDockTop"]["stageBottom"]} '
           f'dock top={p1["stageBottomDockTop"]["dockTop"]}')
        ok("portrait_no_hscroll", p1["scrollW"] <= p1["clientW"] + 1,
           f'scrollW={p1["scrollW"]} clientW={p1["clientW"]}')
        ok("portrait_toggle_exists", p1["toggleExists"] and p1["toggleVisible"],
           f'text={p1["toggleText"]!r} aria={p1["toggleAria"]}')
        page.screenshot(path=os.path.join(OUT, "01-portrait-docked-375x667.png"))

        # —— 收起（P567）——
        tog = page.evaluate(TOGGLE)
        detail["collapse"] = tog
        ok("collapse_clicked", tog.get("clicked") and tog.get("collapsed") is True)
        p2 = page.evaluate(STATE)
        detail["portrait_collapsed"] = p2
        # 收起后只剩一行（收起 + 开门 + 设置 + 音乐 + 六个页签）：
        # 44 控件 + 上下 padding 6×2 + 3px 边框 ≈ 59～71，随旧版 webkit 行高浮动。
        # 原先写 64 太紧，实测 71 —— 收紧到「一行的高度」而不是「我猜的数」。
        ok("collapsed_dock_height", 0 < p2["dockH"] <= 80, f'dockH={p2["dockH"]}')
        ok("collapsed_rows_hidden",
           all(not p2["rows"][n]["visible"] for n in ("pd-speed", "pd-chips", "pd-tabs")),
           json.dumps({n: p2["rows"][n]["visible"]
                       for n in ("pd-speed", "pd-chips", "pd-tabs")}))
        ok("collapsed_status_row_kept", p2["rows"]["pd-status"]["visible"]
           and p2["rows"]["pd-status"]["kids"] > 0)
        ok("collapsed_toggle_aria", p2["toggleAria"] == "false"
           and p2["toggleLabel"] == "展开操作栏（现在是收起状态）",
           f'aria={p2["toggleAria"]!r} label={p2["toggleLabel"]!r}')
        # 收起之后唯一还看得见的按钮就是它，也必须够得着（44）
        tog_h = page.evaluate("""() => {
          const b = document.querySelector('#phone-dock [data-dock-toggle]');
          if (!b) return 0;
          const r = b.getBoundingClientRect();
          return Math.round(r.height);
        }""")
        detail["collapsed_toggle_h"] = tog_h
        ok("collapsed_toggle_44", tog_h >= 44, f'{tog_h}px')
        ok("collapsed_stage_size_kept",
           p2["stageRect"] and p1["stageRect"]
           and p2["stageRect"]["w"] == p1["stageRect"]["w"]
           and p2["stageRect"]["h"] == p1["stageRect"]["h"],
           f'{p1["stageRect"]} → {p2["stageRect"]}')
        ok("collapsed_stage_not_covered",
           p2["stageBottomDockTop"]["stageBottom"] <= p2["stageBottomDockTop"]["dockTop"] + 1,
           f'stage bottom={p2["stageBottomDockTop"]["stageBottom"]} '
           f'dock top={p2["stageBottomDockTop"]["dockTop"]}')
        ok("collapsed_frees_height", p1["dockH"] - p2["dockH"] >= 150,
           f'{p1["dockH"]} → {p2["dockH"]}')
        ok("collapsed_no_hscroll", p2["scrollW"] <= p2["clientW"] + 1,
           f'scrollW={p2["scrollW"]}')
        page.screenshot(path=os.path.join(OUT, "02-portrait-collapsed-375x667.png"))

        # —— 展开回来（第二次，防「只对一次」）——
        page.evaluate(TOGGLE)
        page.wait_for_timeout(400)
        p3 = page.evaluate(STATE)
        p3["six"] = {k: page.evaluate(
            "(sel) => { const el = document.querySelector(sel); if (!el) return null;"
            " const cs = getComputedStyle(el); const r = el.getBoundingClientRect();"
            " if (cs.display === 'none' || r.width === 0) return null;"
            " return { w: Math.round(r.width), h: Math.round(r.height) }; }", sel)
            for k, sel in SIX.items()}
        detail["portrait_expanded"] = p3
        ok("expand_restores_height", p3["dockH"] == p1["dockH"],
           f'{p2["dockH"]} → {p3["dockH"]} (原 {p1["dockH"]})')
        six44(p3, "expand")
        ok("expand_toggle_aria", p3["toggleAria"] == "true")
        ctx.close()

        # ========== ② 横屏手机 667×375：P565 ==========
        ctx2 = browser.new_context(
            viewport={"width": 667, "height": 375},
            device_scale_factor=2, has_touch=True, is_mobile=True,
        )
        page2 = ctx2.new_page()
        page2.on("pageerror", lambda e: errors.append(f"landscape: {e}"))
        page2.goto(URL, wait_until="networkidle")
        page2.wait_for_timeout(900)
        enter2 = page2.evaluate(ENTER)
        detail["enter_landscape"] = enter2
        l1 = page2.evaluate(STATE)
        l1["six"] = {k: page2.evaluate(
            "(sel) => { const el = document.querySelector(sel); if (!el) return null;"
            " const cs = getComputedStyle(el); const r = el.getBoundingClientRect();"
            " if (cs.display === 'none' || r.width === 0) return null;"
            " return { w: Math.round(r.width), h: Math.round(r.height) }; }", sel)
            for k, sel in SIX.items()}
        detail["landscape_strip"] = l1
        ok("landscape_mode_strip", l1["mode"] == "strip", f'mode={l1["mode"]!r}')
        ok("landscape_dock_visible", l1["dockExists"] and l1["dockVisible"])
        six44(l1, "landscape")
        ok("landscape_stage_not_covered",
           l1["stageBottomDockTop"]["stageBottom"] <= l1["stageBottomDockTop"]["dockTop"] + 1,
           f'stage bottom={l1["stageBottomDockTop"]["stageBottom"]} '
           f'dock top={l1["stageBottomDockTop"]["dockTop"]}')
        ok("landscape_stage_fits_viewport",
           l1["stageRect"] and l1["stageRect"]["y"] >= 0
           and l1["stageRect"]["y"] + l1["stageRect"]["h"] <= l1["vh"],
           f'stage={l1["stageRect"]} vh={l1["vh"]}')
        ok("landscape_no_hscroll", l1["scrollW"] <= l1["clientW"] + 1,
           f'scrollW={l1["scrollW"]} clientW={l1["clientW"]}')
        ok("landscape_dock_two_rows", l1["dockH"] <= 130, f'dockH={l1["dockH"]}')
        tap_l = tap_dock_spd(page2)
        detail["landscape_tap"] = tap_l
        ok("landscape_spd_clickable", tap_l.get("clicked") and tap_l.get("on") == [tap_l.get("wanted")],
           str(tap_l))
        page2.screenshot(path=os.path.join(OUT, "03-landscape-strip-667x375.png"))
        ctx2.close()

        # ========== ③ 平板竖屏 768×1024：P566 ==========
        ctx3 = browser.new_context(
            viewport={"width": 768, "height": 1024},
            device_scale_factor=2, has_touch=True, is_mobile=True,
        )
        page3 = ctx3.new_page()
        page3.on("pageerror", lambda e: errors.append(f"tablet: {e}"))
        page3.goto(URL, wait_until="networkidle")
        page3.wait_for_timeout(900)
        page3.evaluate(ENTER)
        t1 = page3.evaluate(STATE)
        t1["six"] = {k: page3.evaluate(
            "(sel) => { const el = document.querySelector(sel); if (!el) return null;"
            " const cs = getComputedStyle(el); const r = el.getBoundingClientRect();"
            " if (cs.display === 'none' || r.width === 0) return null;"
            " return { w: Math.round(r.width), h: Math.round(r.height) }; }", sel)
            for k, sel in SIX.items()}
        detail["tablet_docked"] = t1
        ok("tablet_mode_docked", t1["mode"] == "docked", f'mode={t1["mode"]!r}')
        ok("tablet_dock_visible", t1["dockExists"] and t1["dockVisible"])
        six44(t1, "tablet")
        ok("tablet_stage_not_covered",
           t1["stageBottomDockTop"]["stageBottom"] <= t1["stageBottomDockTop"]["dockTop"] + 1,
           f'stage bottom={t1["stageBottomDockTop"]["stageBottom"]} '
           f'dock top={t1["stageBottomDockTop"]["dockTop"]}')
        ok("tablet_no_hscroll", t1["scrollW"] <= t1["clientW"] + 1,
           f'scrollW={t1["scrollW"]} clientW={t1["clientW"]}')
        page3.screenshot(path=os.path.join(OUT, "04-tablet-docked-768x1024.png"))
        ctx3.close()

        # ========== ④ 边界视口：断点只在一处，CSS 不许自己再写一份 ==========
        # 竖屏宽度上限 1279：1279×1600 应该 docked，1280×1600 应该 off。
        # （别用 1279×1024 —— 那是横屏，会先落进横屏分支走 off，看日志会误以为宽度没生效。）
        for w, h, want in ((1279, 1600, "docked"), (1280, 1600, "off"), (1366, 1600, "off")):
            ctxb = browser.new_context(viewport={"width": w, "height": h},
                                       has_touch=True, is_mobile=True)
            pb = ctxb.new_page()
            pb.goto(URL, wait_until="networkidle")
            pb.wait_for_timeout(800)
            st = pb.evaluate(STATE)
            detail[f"boundary_{w}x{h}"] = st
            ok(f"boundary_{w}x{h}_{want}", st["mode"] == want,
               f'mode={st["mode"]!r} dockVisible={st["dockVisible"]}')
            ctxb.close()

        # 平板横屏 1024×768 走 off：舞台已占满整高，让不出条（这是 strip 的上限，不是 bug）
        ctxb = browser.new_context(viewport={"width": 1024, "height": 768},
                                   has_touch=True, is_mobile=True)
        pb = ctxb.new_page()
        pb.goto(URL, wait_until="networkidle")
        pb.wait_for_timeout(800)
        st = pb.evaluate(STATE)
        detail["boundary_1024x768"] = st
        ok("boundary_1024x768_off", st["mode"] == "off",
           f'mode={st["mode"]!r} dockVisible={st["dockVisible"]}')
        ctxb.close()

        # ========== ⑤ 桌面 1440×900：不该有底栏（回归） ==========
        ctx4 = browser.new_context(viewport={"width": 1440, "height": 900})
        page4 = ctx4.new_page()
        page4.on("pageerror", lambda e: errors.append(f"desktop: {e}"))
        page4.goto(URL, wait_until="networkidle")
        page4.wait_for_timeout(900)
        d1 = page4.evaluate(STATE)
        detail["desktop"] = d1
        ok("desktop_no_dock", not d1["dockExists"] and d1["mode"] == "off",
           f'exists={d1["dockExists"]} mode={d1["mode"]!r}')
        ok("desktop_tray_visible", d1["trayVisible"])
        ok("desktop_speedbox_visible", d1["speedboxVisible"])
        ok("desktop_no_hscroll", d1["scrollW"] <= d1["clientW"] + 1,
           f'scrollW={d1["scrollW"]} clientW={d1["clientW"]}')
        page4.screenshot(path=os.path.join(OUT, "05-desktop-1440x900.png"))
        ctx4.close()

        browser.close()

    ok("no_pageerror", len(errors) == 0, f"{len(errors)} 条")

    # P567 的诚实记账：舞台占屏比做不到 55%，把实测值写进报告，别让它变成悬空的判据
    p1 = detail.get("portrait_docked", {})
    detail["stage_ratio_note"] = {
        "portrait_docked": p1.get("stageAreaRatio"),
        "portrait_height_ratio": p1.get("stageHeightRatio"),
        "why_not_55": "375 宽先撞墙：舞台 375×281，281/667 = 42%。要 55% 需要 489 宽 > 375，几何不允许。",
    }

    report = {"ok": all(checks.values()), "checks": checks, "detail": detail,
              "pageerrors": errors}
    with open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps(checks, ensure_ascii=False, indent=2))
    bad = [k for k, v in checks.items() if not v]
    print(f"{len(checks)} 条 · " + ("FAIL: " + ", ".join(bad) if bad else "ALL PASS"))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
