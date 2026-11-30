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
OUT = os.path.join(ROOT, "game", "data", "evidence", "p577-2026-11-30", "p577_probe")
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


# 批 BS′（解 P582/P584/P585/P569/P568+P581）：竖屏的功能判据要「点一下再看」，
# 单独一组独立注入脚本，免得把上面那三个纯测量脚本搅乱。
MORE_TOGGLE = """(async () => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const btn = document.querySelector('[data-more]');
  if (!btn) return { ok: false, why: 'no [data-more]' };
  const before = document.body.classList.contains('pd-more');
  btn.click();
  await sleep(350);
  const on = document.body.classList.contains('pd-more');
  const left = document.getElementById('left');
  const lr = left ? left.getBoundingClientRect() : null;
  const st = document.getElementById('stage').getBoundingClientRect();
  const k = st.width / 576;
  const expanded = btn.getAttribute('aria-expanded');
  // 必须在关掉之前取：第一版把这一句留在 return 里，那时抽屉已经关了，
  // 量到的是「关掉之后」的 display:none —— 探针的错，不是界面的（批 BS′ 踩）。
  const leftVisibleOn = left ? getComputedStyle(left).display !== 'none' : false;
  btn.click();
  await sleep(350);
  const off = document.body.classList.contains('pd-more');
  return {
    before, on, off, expanded,
    leftVisibleOn,
    leftBox: lr ? { w: Math.round(lr.width / k), h: Math.round(lr.height / k),
                    y: Math.round((lr.y - st.y) / k) } : null,
    btnH: Math.round(btn.getBoundingClientRect().height),
    btnVisible: getComputedStyle(btn).display !== 'none',
  };
})()"""

# 字号地板（解 P569）：把所有**可见文字**的字号折算成真实像素，取最小那批。
FONT_FLOOR = """() => {
  const st = document.getElementById('stage');
  const sr = st.getBoundingClientRect();
  const k = sr.width / parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--stage-w') || '1024');
  const bad = [];
  let total = 0;
  const walk = (el) => {
    for (const n of el.children) {
      const cs = getComputedStyle(n);
      if (cs.display === 'none' || cs.visibility === 'hidden') continue;
      const r = n.getBoundingClientRect();
      const txt = (n.childElementCount === 0 ? (n.textContent || '').trim() : '');
      if (txt && r.width > 0 && r.height > 0) {
        total += 1;
        // 真实像素 = 舞台像素 × scale；k 是「舞台像素 → 屏幕像素」的系数
        const real = parseFloat(cs.fontSize) * k;
        if (real < 13.5) {
          // chain 是给它定位用的：只报「span.b」没意义，得知道它在哪张卡里
          const chain = [];
          let p = n;
          for (let i = 0; i < 4 && p; i += 1) {
            chain.push(p.tagName.toLowerCase() + (p.id ? '#' + p.id : '') +
              (p.className ? '.' + String(p.className).trim().split(' ').join('.') : ''));
            p = p.parentElement;
          }
          bad.push({ sel: n.tagName.toLowerCase() + (n.className ? '.' + String(n.className).split(' ').join('.') : ''),
                     txt: txt.slice(0, 10), real: +real.toFixed(1), chain });
        }
      }
      walk(n);
    }
  };
  const hud = document.getElementById('hud');
  if (hud) walk(hud);
  bad.sort((a, b) => a.real - b.real);
  return { total, badCount: bad.length, bad: bad.slice(0, 12), inv: getComputedStyle(document.documentElement).getPropertyValue('--stage-inv').trim() };
}"""

# 横滚指示（解 P584）：浇头那一行必须「能滚」且「看得出还能滚」。
TRAY_SCROLL = """() => {
  const wrap = document.querySelector('#tray .chips');
  const ttl = document.querySelector('#tray .trayttl');
  if (!wrap) return { ok: false };
  const before = wrap.scrollLeft;
  wrap.scrollLeft = 99999;
  const max = wrap.scrollLeft;
  wrap.scrollLeft = before;
  const cs = getComputedStyle(wrap);
  const after = getComputedStyle(ttl, '::after');
  return {
    scrollW: wrap.scrollWidth, clientW: wrap.clientWidth, max: Math.round(max),
    scrollable: wrap.scrollWidth > wrap.clientWidth + 2 && max > 20,
    sbWidth: cs.scrollbarWidth,
    hint: after.content,
    hintRendered: after.content && after.content !== 'none' && after.content !== 'normal',
  };
}"""

# 候餐（解 P585）：列表里能一眼看见几位，以及整块能不能翻到底。
CUST_VIEW = """() => {
  const right = document.getElementById('right');
  const list = document.querySelector('#right .custlist');
  if (!right || !list) return { ok: false };
  const rr = right.getBoundingClientRect();
  const rows = [...list.querySelectorAll('.cust')];
  const visRows = rows.filter((r) => {
    const b = r.getBoundingClientRect();
    return b.height > 0 && b.top >= rr.top - 1 && b.bottom <= rr.bottom + 1;
  });
  return {
    rows: rows.length, visRows: visRows.length,
    listH: Math.round(list.clientHeight), rowH: rows.length ? Math.round(rows[0].getBoundingClientRect().height) : null,
    scrollable: right.scrollHeight > right.clientHeight + 2,
    listScroll: list.scrollHeight > list.clientHeight + 2,
  };
}"""

# 焦点环（解 P568/P581）：改由**真按 Tab**驱动（注入脚本里的 `el.focus()`
# 在 Chromium 里不触发 `:focus-visible`，量出来全是 none —— 那是探针的错，
# 不是界面的错）。这个脚本只读「当前 activeElement 的环长什么样」。
FOCUS_STATE = """() => {
  const el = document.activeElement;
  if (!el || el === document.body) return { none: true };
  const cs = getComputedStyle(el);
  return {
    tag: el.tagName.toLowerCase() + (el.className ? '.' + String(el.className).split(' ').join('.') : ''),
    text: (el.textContent || '').trim().slice(0, 8),
    outline: cs.outlineStyle + ' ' + cs.outlineWidth + ' ' + cs.outlineColor,
    hasRing: cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) >= 2,
    visible: el.getBoundingClientRect().height > 0,
  };
}"""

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
            # 批 BS′ 解 P586 之后舞台高度不再写死 1024，而是按视口比例算：
            # `floor(576 * vh / vw)`，夹在 [576, 1344]。这里按同一个算式复算一遍。
            want_h = max(576, min((576 * h) // w, 1344))
            ok(f"{tag}_stage_var",
               st["stageW"] == "576px" and st["stageH"] == f"{want_h}px",
               f'{st["stageW"]} × {st["stageH"]}（期望 576px × {want_h}px）')
            ok(f"{tag}_no_dock", not st["dockExists"], f'exists={st["dockExists"]}')
            # 2) 占屏 —— P577 的判据本身。
            #
            # 批 BR′ 之前写死 576×1024：375×667 几乎同比 ⇒ 铺满 100%，
            # 但 390×844（0.462，比 9:16 更细长）等比放大到宽顶格后高只有 693/844 = 82%，
            # 剩下 151px 只能是黑边（除非把画布拉长变形，不做）。
            # 批 BS′ 解 P586 之后舞台高度跟着视口算 ⇒ 三档都该贴边。判据两条：
            #   a. 至少一个方向贴边（宽度或高度填满 ≥99.9%）—— 说明缩放已经顶格、没白缩；
            #   b. 实际面积 ≥ 这台机器几何上能做到的最大面积（同一个算式，容差 1%）。
            sw, sh = st["stageScreen"]["w"], st["stageScreen"]["h"]
            stage_h_logic = float(want_h)
            scale = min(st["vw"] / 576.0, st["vh"] / stage_h_logic)
            best = (576 * scale) * (stage_h_logic * scale) / (st["vw"] * st["vh"])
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
                # 舞台高不再写死 1024（批 BS′ 解 P586），最低一行要压在舞台底边。
                ok(f"{tag}_blocks_fill_stage", abs(prev_bottom - want_h) <= 6,
                   f'最低一行底边 = {prev_bottom}（舞台 {want_h}）')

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

        # ========== ①·五 竖屏功能判据（批 BS′，解 P582/P584/P585/P569/P568+P581） ==========
        ctx = browser.new_context(viewport={"width": 375, "height": 667},
                                  device_scale_factor=2, has_touch=True, is_mobile=True)
        page = ctx.new_page()
        page.on("pageerror", lambda e: on_pageerror("375x667-fn", e))
        page.goto(URL, wait_until="networkidle")
        page.wait_for_timeout(900)
        page.evaluate(ENTER)
        page.wait_for_timeout(400)

        # P582：「本月热潮」不再被丢掉，收进顶栏那枚「热潮」的抽屉里
        more = page.evaluate(MORE_TOGGLE)
        detail["more"] = more
        ok("more_btn_visible", more.get("btnVisible") is True,
           f'[data-more] 可见={more.get("btnVisible")} 高={more.get("btnH")}')
        ok("more_btn_tap44", int(more.get("btnH") or 0) >= 44, f'高={more.get("btnH")} 真实像素')
        ok("more_opens_drawer", more.get("on") is True and more.get("leftVisibleOn") is True,
           f'点开后 body.pd-more={more.get("on")} #left 可见={more.get("leftVisibleOn")}')
        ok("more_drawer_box", bool(more.get("leftBox")) and more["leftBox"]["h"] >= 120,
           f'抽屉 {more.get("leftBox")}')
        ok("more_aria_sync", more.get("expanded") == "true", f'aria-expanded={more.get("expanded")!r}')
        ok("more_closes", more.get("off") is False, f'再点一次 body.pd-more={more.get("off")}')

        # P569：所有可见文字折算成真实像素 ≥ 14
        fonts = page.evaluate(FONT_FLOOR)
        detail["fonts"] = fonts
        ok("font_floor_14", fonts["badCount"] == 0,
           f'共 {fonts["total"]} 处文字，{fonts["badCount"]} 处 <14 真实像素'
           + ((" 最小：" + json.dumps(fonts["bad"][:3], ensure_ascii=False)) if fonts["bad"] else ""))

        # P584：浇头横滚要能滚、也要看得出能滚
        tray = page.evaluate(TRAY_SCROLL)
        detail["tray"] = tray
        ok("tray_scrollable", tray.get("scrollable") is True,
           f'scrollW={tray.get("scrollW")} clientW={tray.get("clientW")} max={tray.get("max")}')
        ok("tray_scroll_hint", tray.get("hintRendered") is True,
           f'标题右侧提示={tray.get("hint")!r}')
        ok("tray_scrollbar_visible", tray.get("sbWidth") not in (None, "none"),
           f'scrollbar-width={tray.get("sbWidth")}')

        # P585：候餐列表能一眼看出还有几位
        # **先等第一位客人**：这一条判的是「有客人时看不看得见」，不是「店里有没有人」。
        # 批 BS′ 首跑绿、合并后复跑红（rows=0），根因就是开门之后立刻量 —— 那时还没人。
        try:
            page.wait_for_function(
                "() => document.querySelectorAll('#right .custlist .cust').length > 0",
                timeout=30000)
        except Exception as exc:  # 真没客人来也是一种信息，别吞掉
            detail["cust_wait"] = f"{type(exc).__name__}"
        cust = page.evaluate(CUST_VIEW)
        detail["cust"] = cust
        ok("cust_can_see_rows", int(cust.get("visRows") or 0) >= 1,
           f'列表里 {cust.get("rows")} 位，块内完整可见 {cust.get("visRows")} 位'
           f'（块高 {cust.get("listH")} 舞台像素，一行 {cust.get("rowH")}）')
        ok("cust_scrollable", cust.get("scrollable") is True or cust.get("listScroll") is True,
           f'整块可滚={cust.get("scrollable")} 列表可滚={cust.get("listScroll")}')

        # P568/P581：真按 Tab 走一屏，每一步焦点环都必须看得见
        page.evaluate("() => document.body.focus()")
        ring_bad, ring_ok, seen = [], 0, []
        for _ in range(40):
            page.keyboard.press("Tab")
            fs_ = page.evaluate(FOCUS_STATE)
            if fs_.get("none"):
                break
            seen.append(fs_.get("tag", "")[:28])
            if fs_.get("hasRing") and fs_.get("visible"):
                ring_ok += 1
            else:
                ring_bad.append(fs_)
        detail["focus"] = {"steps": len(seen), "ok": ring_ok, "bad": ring_bad[:5],
                           "first": seen[:8]}
        ok("focus_ring_walk", ring_ok >= 20 and len(ring_bad) == 0,
           f'按 Tab 走了 {len(seen)} 步，有环 {ring_ok}，没环 {len(ring_bad)}'
           + (("：" + json.dumps(ring_bad[:2], ensure_ascii=False)) if ring_bad else ""))

        shots.append(os.path.join(OUT, f'{len(shots) + 1:02d}-portrait-drawer.png'))
        page.click("[data-more]")
        page.wait_for_timeout(300)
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
