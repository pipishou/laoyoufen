# -*- coding: utf-8 -*-
"""批 BR′ 的探针：竖屏纵向布局（解 P577）。

## 这一批要证明什么
`docs/ACCEPTANCE.md` 的 P577 原文：**竖屏 375×667 舞台占屏仍是 42.1%**，
判据「竖屏 375×667 舞台占屏 ≥55%」。批 BP′ 已经证明过那条 55% 在
1024×768 舞台上**几何上做不到**（375 宽先撞墙，舞台只有 375×281）。

所以这一批换的不是数值而是**舞台本身**：竖屏改用 576×1024 的竖版舞台
（`viewport.ts` 的 `stageKindFor()` / `stageSizeOf()`），375 宽下 scale = 0.651，
舞台 375×667 —— 占屏 100%。

## 判据（分四组）
1. **换装**：375×667 / 360×640 / 390×844 三档竖屏，`html[data-stage="portrait"]`、
   `--stage-w/h` 是 576/1024、舞台矩形装得进视口且占屏 ≥ 95%。
2. **纵向预算**（这是本批真正的新东西）：六块（顶栏 / 画布 / 现炒+这一碗 / 候餐 /
   浇头 / 底栏）从上到下**严格不重叠**、总高正好铺满 1024、每块都在舞台内。
3. **热区**：竖屏下六类按钮真实高度 ≥44 —— 但这次**是在舞台内部**量的
   （不再有 `#phone-dock`），这才是 P577 相对 P555 的本质区别。
4. **回归**：横屏 667×375 与桌面 1440×900 仍是横版舞台（1024×768），不被这批带歪；
   竖屏 `#phone-dock` 必须不存在（竖屏退休）。

## 跑法（仓库根，先 `npm run -s build` 再起 preview）
    npx vite preview --port 4246 --strictPort        （另一个窗口）
    $env:PW_URL='http://localhost:4246/'; python -X utf8 tools/gate/p577_probe.py

产物落 `game/data/evidence/p577-2026-11-30/`。
"""
from __future__ import annotations

import json
import os
import re
import sys

from playwright.sync_api import sync_playwright

URL = os.environ.get("PW_URL", "http://localhost:4246/")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "game", "data", "evidence", "p577-2026-11-30")
os.makedirs(OUT, exist_ok=True)

# 竖屏舞台里六类按钮各挑一个代表。**不带 #phone-dock 前缀** ——
# 这一批竖屏已经没有底栏了，量的就是舞台里那几个。
SIX = {
    "pill": "#topbar [data-openpill]",
    "prefsbtn": "#topbar [data-prefs]",
    "audio": "#topbar [data-audio]",
    "spd": "#bottombar [data-speed]",
    "chip": "#tray .chip[data-top]",
    "btn": "#bottombar [data-tab]",
}

# 竖屏的七块：从上到下必须依次排开。选择器与 hud.ts 的模板对得上。
BLOCKS = [
    ("topbar", "#topbar"),
    ("game", "#game"),
    ("cook", "#cook"),
    ("float", "#float"),
    ("right", "#right"),
    ("tray", "#tray"),
    ("bottombar", "#bottombar"),
]

# 视觉**行**：`cook` 与 `float` 并排（同一行），拿它们互相比 y 会把「并排」当成
# 「重叠」。判不重叠要按行比，纵向预算本身也是按行算的：
#   0..148 顶栏 / 148..580 画布 / 580..664 现炒+这一碗 / 664..784 候餐 / 784..872 浇头 / 872..1024 底栏
ROWS = [
    ("topbar",),
    ("game",),
    ("cook", "float"),
    ("right",),
    ("tray",),
    ("bottombar",),
]

STATE = """() => {
  const root = document.documentElement;
  const vis = (el) => {
    if (!el) return false;
    const cs = getComputedStyle(el);
    const r = el.getBoundingClientRect();
    return !el.hidden && cs.display !== 'none' && cs.visibility !== 'hidden'
      && r.width > 0 && r.height > 0;
  };
  const rr = (el) => {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    // 换算回**舞台内部坐标**：舞台有 transform: scale(--stage-scale)，
    // getBoundingClientRect 给的是缩放后的屏幕像素，量「纵向预算」要用舞台像素。
    const st = document.getElementById('stage');
    const sr = st ? st.getBoundingClientRect() : { x: 0, y: 0, width: 1, height: 1 };
    const k = sr.width > 0 ? sr.width / parseFloat(root.style.getPropertyValue('--stage-w') || '1024') : 1;
    return {
      w: Math.round(r.width / k), h: Math.round(r.height / k),
      x: Math.round((r.x - sr.x) / k), y: Math.round((r.y - sr.y) / k),
      sw: Math.round(r.width), sh: Math.round(r.height),
      sx: Math.round(r.x), sy: Math.round(r.y),
    };
  };
  const vv = window.visualViewport;
  const vw = Math.round(vv ? vv.width : window.innerWidth);
  const vh = Math.round(vv ? vv.height : window.innerHeight);
  const blocks = {};
  for (const [k, sel] of BLOCKS_JSON) {
    const el = document.querySelector(sel);
    blocks[k] = { visible: vis(el), rect: rr(el) };
  }
  const six = {};
  for (const [k, sel] of SIX_JSON) {
    const el = document.querySelector(sel);
    const m = vis(el) ? rr(el) : null;
    six[k] = m ? { w: m.w, h: m.h, sh: m.sh } : null;
  }
  const st = document.getElementById('stage');
  const sr = st ? st.getBoundingClientRect() : null;
  return {
    vw, vh,
    stageKind: root.dataset.stage || '',
    stageW: root.style.getPropertyValue('--stage-w').trim(),
    stageH: root.style.getPropertyValue('--stage-h').trim(),
    stageScale: root.style.getPropertyValue('--stage-scale').trim(),
    stageScreen: sr ? { w: Math.round(sr.width), h: Math.round(sr.height),
                         x: Math.round(sr.x), y: Math.round(sr.y) } : null,
    // 舞台屏幕占屏：面积比与高度比都记（口径不同，免得以后吵）
    stageAreaRatio: sr ? +(sr.width * sr.height / (vw * vh)).toFixed(4) : 0,
    stageHeightRatio: sr ? +(sr.height / vh).toFixed(4) : 0,
    blocks,
    six,
    dockExists: !!document.getElementById('phone-dock'),
    leftVisible: vis(document.getElementById('left')),
    scrollW: document.documentElement.scrollWidth,
    clientW: document.documentElement.clientWidth,
    scrollH: document.documentElement.scrollHeight,
    clientH: document.documentElement.clientHeight,
  };
}"""
STATE = (STATE
         .replace("BLOCKS_JSON", json.dumps(BLOCKS))
         .replace("SIX_JSON", json.dumps(list(SIX.items()))))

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


def main() -> int:
    checks: dict[str, bool] = {}
    detail: dict = {}
    errors: list[str] = []
    noise: list[str] = []
    # 截图按「跑的顺序」编号，而不是按 len(detail) —— 后者会跳号（05/09/013/914）。
    shots: list[str] = []

    # headless Chromium 的 WebGL 有时拿不到 framebuffer（Phaser 建上下文那一刻），
    # 同一份代码重跑就没有 —— 环境噪声，不是游戏代码的错（见 docs/FLAKY.md）。
    # 记进 `noise` 原样打印，`no_pageerror` 仍拦所有其它真错。
    NOISE = re.compile(r"Framebuffer status: Framebuffer Unsupported")

    def on_pageerror(tag: str, e) -> None:
        msg = f"{tag}: {e}"
        (noise if NOISE.search(str(e)) else errors).append(msg)

    def ok(name: str, cond: bool, note: str = "") -> None:
        checks[name] = bool(cond)
        if note:
            detail.setdefault("notes", {})[name] = note

    def six44(state: dict, tag: str) -> None:
        got = {}
        for name in SIX:
            m = state["six"].get(name)
            got[name] = m["sh"] if m else 0
            ok(f"{tag}_tap44_{name}", bool(m) and m["sh"] >= 44,
               f'{m["w"]}x{m["h"]} 舞台 / {m["sh"]} 屏幕' if m else "null")
        detail[f"{tag}_six"] = got

    with sync_playwright() as pw:
        browser = pw.chromium.launch()

        # ========== ① 竖屏三档：换装 + 纵向预算 + 热区 ==========
        for w, h, tag in ((375, 667, "375x667"), (360, 640, "360x640"), (390, 844, "390x844")):
            ctx = browser.new_context(viewport={"width": w, "height": h},
                                      device_scale_factor=2, has_touch=True, is_mobile=True)
            page = ctx.new_page()
            page.on("pageerror", lambda e, t=tag: on_pageerror(t, e))
            page.goto(URL, wait_until="networkidle")
            page.wait_for_timeout(900)
            enter = page.evaluate(ENTER)
            detail[f"enter_{tag}"] = enter
            if tag == "375x667":
                ok("enter_pill_opens",
                   enter["phaseBefore"] == "prep" and enter["phaseAfter"] in ("open", "closing"),
                   f'{enter["phaseBefore"]} → {enter["phaseAfter"]}')

            st = page.evaluate(STATE)
            detail[f"portrait_{tag}"] = st

            # 1) 换装
            ok(f"{tag}_stage_kind", st["stageKind"] == "portrait", f'kind={st["stageKind"]!r}')
            ok(f"{tag}_stage_var", st["stageW"] == "576px" and st["stageH"] == "1024px",
               f'{st["stageW"]} × {st["stageH"]}')
            ok(f"{tag}_no_dock", not st["dockExists"], f'exists={st["dockExists"]}')
            # 2) 占屏 —— P577 的判据本身。
            #
            # 注意：375×667 是 0.5622，与舞台 576×1024（0.5625）几乎同比 ⇒ 铺满 100%；
            # 但 390×844 是 0.462 —— 比 9:16 更细长，等比放大到宽顶格（scale 0.677）后
            # 高只有 693/844 = 82%，剩下 151px 只能是黑边（除非把画布拉长变形，不做）。
            # 所以判据不写死 0.95，而是两条：
            #   a. 至少一个方向贴边（宽度或高度填满 ≥99.9%）—— 说明缩放已经顶格、没白缩；
            #   b. 实际面积 ≥ 这台机器几何上能做到的最大面积（同一个算式，容差 1%）。
            sw, sh = st["stageScreen"]["w"], st["stageScreen"]["h"]
            scale = min(st["vw"] / 576.0, st["vh"] / 1024.0)
            best = (576 * scale) * (1024 * scale) / (st["vw"] * st["vh"])
            ok(f"{tag}_stage_edge_filled",
               sw >= st["vw"] - 1 or sh >= st["vh"] - 1,
               f'舞台 {sw}×{sh} 视口 {st["vw"]}×{st["vh"]}')
            ok(f"{tag}_stage_area_ratio", st["stageAreaRatio"] >= best * 0.99,
               f'面积 {st["stageAreaRatio"]} / 几何上限 {round(best, 4)}')
            ok(f"{tag}_stage_fits_viewport",
               st["stageScreen"] is not None
               and st["stageScreen"]["x"] >= -1 and st["stageScreen"]["y"] >= -1
               and st["stageScreen"]["x"] + st["stageScreen"]["w"] <= st["vw"] + 1
               and st["stageScreen"]["y"] + st["stageScreen"]["h"] <= st["vh"] + 1,
               f'stage={st["stageScreen"]} vw={st["vw"]} vh={st["vh"]}')

            # 3) 纵向预算：从上到下逐行排开不重叠，且最后一行压到 1024。
            #
            # ROWS 是按**视觉行**分组的：`cook` 与 `float` 是并排两卡（同一行），
            # 拿它们互相比 y 会把「并排」误判成「重叠」—— 第一版就是这么红的。
            order = [k for k, _ in BLOCKS if st["blocks"][k]["visible"]]
            detail[f"{tag}_order"] = order
            bad_overlap = []
            prev_bottom = None
            for row in ROWS:
                rects = [st["blocks"][k]["rect"] for k in row
                         if k in st["blocks"] and st["blocks"][k]["visible"]]
                rects = [r for r in rects if r]
                if not rects:
                    continue
                top = min(r["y"] for r in rects)
                bottom = max(r["y"] + r["h"] for r in rects)
                if prev_bottom is not None and top < prev_bottom - 1:
                    bad_overlap.append(f'{"+".join(row)} top={top} 压在 {prev_bottom} 上')
                for r in rects:
                    if r["x"] < -1 or r["x"] + r["w"] > 576 + 1:
                        bad_overlap.append(f'{"+".join(row)} x={r["x"]} w={r["w"]} 出舞台')
                prev_bottom = bottom
            ok(f"{tag}_blocks_no_overlap", not bad_overlap, "; ".join(bad_overlap))
            if prev_bottom is not None:
                ok(f"{tag}_blocks_fill_stage", abs(prev_bottom - 1024) <= 6,
                   f'最低一行底边 = {prev_bottom}（舞台 1024）')

            # 4) 热区：六类 ≥44 屏幕像素
            six44(st, tag)

            # 5) 无横向溢出、舞台内不许有滚动条
            ok(f"{tag}_no_hscroll", st["scrollW"] <= st["clientW"] + 1,
               f'scrollW={st["scrollW"]} clientW={st["clientW"]}')
            ok(f"{tag}_no_vscroll", st["scrollH"] <= st["clientH"] + 1,
               f'scrollH={st["scrollH"]} clientH={st["clientH"]}')

            shots.append(os.path.join(OUT, f'{len(shots) + 1:02d}-portrait-{tag}.png'))
            page.screenshot(path=shots[-1])
            ctx.close()

        # ========== ② 横屏 667×375 与桌面 1440×900：不许被这批带歪 ==========
        for w, h, tag in ((667, 375, "667x375"), (1440, 900, "1440x900")):
            ctx = browser.new_context(viewport={"width": w, "height": h},
                                      has_touch=(tag == "667x375"), is_mobile=(tag == "667x375"))
            page = ctx.new_page()
            page.on("pageerror", lambda e, t=tag: on_pageerror(t, e))
            page.goto(URL, wait_until="networkidle")
            page.wait_for_timeout(900)
            page.evaluate(ENTER)
            st = page.evaluate(STATE)
            detail[f"landscape_{tag}"] = st
            ok(f"{tag}_stage_kind", st["stageKind"] == "landscape",
               f'kind={st["stageKind"]!r}')
            ok(f"{tag}_stage_var", st["stageW"] == "1024px" and st["stageH"] == "768px",
               f'{st["stageW"]} × {st["stageH"]}')
            ok(f"{tag}_left_visible", st["leftVisible"],
               "竖屏才藏侧栏，横屏/桌面必须还在")
            ok(f"{tag}_no_hscroll", st["scrollW"] <= st["clientW"] + 1,
               f'scrollW={st["scrollW"]} clientW={st["clientW"]}')
            shots.append(os.path.join(OUT, f'{len(shots) + 1:02d}-{tag}.png'))
            page.screenshot(path=shots[-1])
            ctx.close()

        browser.close()

    ok("no_pageerror", len(errors) == 0, f"{len(errors)} 条")

    report = {"ok": all(checks.values()), "checks": checks, "detail": detail,
              "shots": [os.path.basename(p) for p in shots], "pageerrors": errors,
              "noise": noise}
    with open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps(checks, ensure_ascii=False, indent=2))
    bad = [k for k, v in checks.items() if not v]
    print(f"{len(checks)} 条 · " + ("FAIL: " + ", ".join(bad) if bad else "ALL PASS"))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
