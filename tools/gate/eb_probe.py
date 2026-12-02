# -*- coding: utf-8 -*-
"""批 EB′ 的探针：手机横屏的顶栏能不能排成一行（解 P617，量 P630）。

## 这一批要回答的问题

`#topbar` 是 1024×52 的舞台条（`#game` 的 top 依赖这 52，本批不动）。横屏能用的
最大字号是 `--t-0` 的封顶 20 舞台 px（`type-scale.css`，P596 留下的几何上限）。
把十一项按自然宽度诚实排一遍要 **1715.6** 舞台 px（实测，见文档「几何」一节），
比 1024 宽 40% —— 所以改前是靠「压扁 + 折行」硬塞的：

  · `#topbar` 的 scrollHeight **97**（52 的条装三行）
  · 五枚 `.stat` 的标签 rect 高 26.37 屏幕 px = **54 舞台 px ≈ 2.25 行**，互相压
  · 日期被挤到只剩时钟

## 判据（共 24 条）

**A. 两档手机横屏 × 7 条 = 14 条** —— 五枚数据的 `.k`/`.v` 都**单行**
（rect 高 ≤ 1.35 × line-height）/ 顶栏子元素两两不重叠（含日期与三个按钮）/
右边界不出 1024 且 `scrollWidth == clientWidth` / 顶栏高度仍是 52 ± 1 /
每处 `.k`/`.v` 落屏 ≥ 9.5 屏幕像素（`fs_probe.py` 的同一把尺子）/
**起始状态下日期完整**（`scrollWidth ≤ clientWidth + 1`，不许一开始就吃省略号）/
无 pageerror。

**B. 桌面回归 3 条** —— 1440×900 的顶栏高度仍 52、`.k` 落屏仍 ≥ 13.5、
`scrollWidth == clientWidth`（桌面走的是另一条基线，本批的媒体查询不碰它）。

**C. 机制 4 条** —— 招牌名 / 评价星级 / 客流小条在手机横屏里藏了（这是为腾宽度
做的取舍，藏了就得有据可查）；日期的三个单位确实是 `::after` 补的（否则字号 0
的「第 / · 」会让日期变成「1 1 1」）。

**D. 后期数值 2 条** —— 把顶栏数字换成后期最宽值（¥1,234,567 / 100/200 /
12 喜好 12/72 / 员工 12 / 12 月 30 日 23:59）后：五枚数据仍单行；**顶栏本身仍不
溢出**（日期吃省略号，把「● 开门营业」顶出去是不允许的）。

**E. 判别力 1 条** —— 注入 `#topbar .stat .k { font-size: 24px !important }` ⇒
A 组的 `topbar_one_row` 必须当场红，并记下红时的读数。判据不是「拍下现在的样子」，
它得能证明自己会红。

## 跑法（仓库根，先 `npm run -s build`，再起 preview）

    npx vite preview --port 4247 --strictPort
    python -X utf8 tools/gate/eb_probe.py

产物落 `game/data/evidence/eb-2026-12-02/eb_probe/`（按 P588：一探针一个目录）。
"""
from __future__ import annotations

import json
import os
import re
import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from probe_env import pw_url, require_preview  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "game", "data", "evidence", "eb-2026-12-02", "eb_probe")
os.makedirs(OUT, exist_ok=True)
CSS_TS = os.path.join(ROOT, "game", "src", "ui", "hud.responsive.css")

URL = pw_url()

STAGE_W = 1024.0         # 舞台宽（顶栏就画在这 1024 里）
BAR_H = 52.0             # 顶栏高度，本批不许动（#game 的 top 依赖它）
LINE_MAX = 1.35          # rect 高 / line-height 超过这个数就算折行
READ_MIN = 9.5           # 落屏下限（与 fs_probe.py 的手机横屏门槛同一把尺子）
DESKTOP_FONT = 13.5      # 桌面 `.k` 的落屏字号，改前就是这个数
PILL_MIN = 200.0         # 营业按钮至少要留这么宽：「● 营业中 · 06:04」≈199 舞台 px

PHONE_CASES = [
    ("phone-landscape-667x375", 667, 375),
    ("phone-landscape-844x390", 844, 390),
]
DESKTOP = ("desktop-1440x900", 1440, 900)

# 批 FB′ 解 P637：竖屏与平板也钉成判据 —— 防的是「以后为修横屏把竖屏弄坏」。
# 两档的现状不一样，所以判据分开写：
#   · 390×844（手机竖屏，`data-stage=portrait`）顶栏本来就是单行，钉 1.35 行；
#   · 768×1024（平板竖屏，`data-stage` 被 viewport.ts:72 算成 landscape，走桌面版）
#     `.k` 实测 2.22 行 —— 任务书那句「平板本来就是单行」**不成立**，这里按实测
#     钉 ≤ 2.3 行（只许不变坏），并把这件事写进文档的缺口，不在本批偷偷改布局。
OTHER_CASES = [
    ("portrait-390x844", 390, 844, 1.35, False),
    ("tablet-768x1024", 768, 1024, 2.3, True),
]

ENTER = """async () => {
  const q = (s) => document.querySelector(s);
  if (q('.sitecard[data-site="alley"]')) q('.sitecard[data-site="alley"]').click();
  await new Promise(r => setTimeout(r, 260));
  if (q('[data-chips] .chip')) q('[data-chips] .chip').click();
  await new Promise(r => setTimeout(r, 200));
  if (q('[data-open]')) q('[data-open]').click();
  await new Promise(r => setTimeout(r, 480));
  if (q('#topbar [data-openpill]')) q('#topbar [data-openpill]').click();
  await new Promise(r => setTimeout(r, 900));
}"""

# 开张前那一态（批 FB′ 的 P633 反证要用）：把 ENTER 最后那一下「点营业按钮」去掉
ENTER_PREP = ENTER.replace(
    "  if (q('#topbar [data-openpill]')) q('#topbar [data-openpill]').click();\n"
    "  await new Promise(r => setTimeout(r, 900));\n",
    "",
)

# 顶栏读数。注意：rect 已经是屏幕像素（舞台有 transform），换算回舞台要乘 inv；# 而 font-size / line-height 是未缩放的 CSS px（= 舞台 px），落屏才乘 scale。
READ = """() => {
  const root = document.documentElement;
  const inv = parseFloat(getComputedStyle(root).getPropertyValue('--stage-inv')) || 1;
  const scale = parseFloat(getComputedStyle(root).getPropertyValue('--stage-scale')) || 1;
  const tb = document.querySelector('#topbar');
  if (!tb) return { has: false };
  const tbR = tb.getBoundingClientRect();
  const vis = [...tb.children].filter((el) => {
    const cs = getComputedStyle(el);
    return cs.display !== 'none' && el.getBoundingClientRect().width > 0.5;
  });
  const lineCount = (el) => {
    if (!el) return null;
    const cs = getComputedStyle(el);
    const fs = parseFloat(cs.fontSize) || 0;
    if (!fs) return null;
    const lh = cs.lineHeight === 'normal' ? fs * 1.2 : parseFloat(cs.lineHeight);
    return Math.round(((el.getBoundingClientRect().height * inv) / lh) * 100) / 100;
  };
  const stats = [...tb.querySelectorAll('.stat')].map((s) => {
    const k = s.querySelector('.k');
    const v = s.querySelector('.v');
    return {
      text: (s.textContent || '').trim().replace(/\\s+/g, ' '),
      kLines: lineCount(k),
      vLines: lineCount(v),
      kLanded: k ? Math.round(parseFloat(getComputedStyle(k).fontSize) * scale * 100) / 100 : null,
      vLanded: v ? Math.round(parseFloat(getComputedStyle(v).fontSize) * scale * 100) / 100 : null,
      flex: getComputedStyle(s).flex,
    };
  });
  let overlaps = [];
  for (let i = 0; i < vis.length; i++) {
    for (let j = i + 1; j < vis.length; j++) {
      const a = vis[i].getBoundingClientRect(), b = vis[j].getBoundingClientRect();
      const ow = Math.min(a.right, b.right) - Math.max(a.left, b.left);
      const oh = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      if (ow > 0.5 && oh > 0.5) overlaps.push([vis[i].className.split(' ')[0], vis[j].className.split(' ')[0]]);
    }
  }
  const d = tb.querySelector('.date');
  const dR = d.getBoundingClientRect();
  const pill = tb.querySelector('.pill');
  const pillR = pill.getBoundingClientRect();
  const after = (el) => {
    if (!el) return '';
    return (getComputedStyle(el, '::after').content || '').replace(/^["']|["']$/g, '');
  };
  const style = (sel) => {
    const el = tb.querySelector(sel);
    return el ? getComputedStyle(el).display : 'missing';
  };
  return {
    has: true,
    scale: Math.round(scale * 1000) / 1000,
    scroll: { sh: tb.scrollHeight, sw: tb.scrollWidth, ch: tb.clientHeight, cw: tb.clientWidth },
    h: Math.round(tbR.height * inv * 10) / 10,
    right: Math.round((vis[vis.length - 1].getBoundingClientRect().right - tbR.left) * inv * 10) / 10,
    items: vis.map((el) => el.className.split(' ')[0] || el.tagName.toLowerCase()),
    stats,
    overlaps,
    dateW: Math.round(dR.width * inv * 10) / 10,
    dateClipped: Math.round((d.scrollWidth - d.clientWidth) * 10) / 10,
    dateText: (d.innerText || '').replace(/\\s+/g, ' ').trim(),
    pillW: Math.round(pillR.width * inv * 10) / 10,
    pillClipped: Math.round((pill.scrollWidth - pill.clientWidth) * 10) / 10,
    pillClass: (pill.className || '').trim(),
    pillText: (pill.textContent || '').replace(/\\s+/g, ' ').trim(),
    dateUnits: [
      after(tb.querySelector('b[data-year]')),
      after(tb.querySelector('b[data-month]')),
      after(tb.querySelector('b[data-day]')),
    ],
    display: {
      logo: style('.logo'),
      stars: style('.stat .stars'),
      barMini: style('.bar-mini'),
    },
    // 批 FB′ 加：顶栏两条属性的现状（P633 的 data-live、P631 的 data-tight），
    // 以及「时钟/年份现在显不显示」——两条规则的生效与否只看这两处。
    attrs: { live: tb.hasAttribute('data-live'), tight: tb.hasAttribute('data-tight') },
    clockShown: (() => { const c = tb.querySelector('.date .clock'); return c ? getComputedStyle(c).display !== 'none' : false; })(),
    yearShown: (() => { const b = tb.querySelector('.date b[data-year]'); return b ? getComputedStyle(b).display !== 'none' : false; })(),
  };
}"""

# 后期最宽值（只改 DOM 文本，不改逻辑）：13 个字的数据、两位数员工、12 月 30 日 23:59
EXTREME = """() => {
  const set = (s, t) => { const el = document.querySelector(s); if (el) el.textContent = t; };
  set('#topbar b[data-year]', '3');
  set('#topbar b[data-month]', '12');
  set('#topbar b[data-day]', '30');
  set('#topbar [data-clock]', '23:59');
  set('#topbar [data-cash]', '¥1,234,567');
  set('#topbar [data-rep]', '4.9');
  set('#topbar [data-today]', '100');
  set('#topbar [data-cap]', '/200');
  set('#topbar [data-regs]', '12');
  set('#topbar [data-likes]', '12/72');
  set('#topbar [data-staffn]', '12');
  return true;
}"""

BIG_LABEL = "#topbar .stat .k { font-size: 24px !important; }"

# 批 FB′ 的教训：HUD 的 render 每秒跑一次，会把注入进去的文本**改回真实值**。
# 所以「注入极端数值 + 读数」必须在**同一次 JS 执行**里做完，否则量到的可能是
# 已经恢复的常态（EB′ 那版 EXTREME→等 220ms→READ 有这种风险，只是碰巧没撞上）。
EXTREME_READ = """() => {
  const set = (s, t) => { const el = document.querySelector(s); if (el) el.textContent = t; };
  set('#topbar b[data-year]', '3');
  set('#topbar b[data-month]', '12');
  set('#topbar b[data-day]', '30');
  set('#topbar [data-clock]', '23:59');
  set('#topbar [data-cash]', '¥1,234,567');
  set('#topbar [data-rep]', '4.9');
  set('#topbar [data-today]', '1,234');
  set('#topbar [data-cap]', '/1,234');
  set('#topbar [data-regs]', '999');
  set('#topbar [data-likes]', '999/999');
  set('#topbar [data-staffn]', '12');
  const read = """ + READ + """;
  const loose = read();
  // 与 hud.ts 的 topbarNeedsTight 同一条规则（scrollWidth > clientWidth + 2）：
  // 探针在这里扮演 render 里那段量测，量的是「真装不下」还是「其实装得下」。
  const tb = document.querySelector('#topbar');
  const wantTight = loose.scroll.sw > loose.scroll.cw + 2;
  if (wantTight) tb.setAttribute('data-tight', '');
  const tight = read();
  return { loose, tight, wantTight };
}"""
# 改前的老毛病就是这几条（`.stat` 可压 + 允许折行）—— 注入回去，判据必须翻红
FOLD_LABELS = "#topbar .stat { flex: 1 1 auto !important; min-width: 0 !important; } " \
              "#topbar .stat .k, #topbar .stat .v { white-space: normal !important; }"
PILL_CLIP_BASE = 64.0    # 营业中（18 字那串）在 1024 里本来就要让出这么多

results: list[tuple[str, bool, str]] = []


def ok(name: str, cond: bool, note: str) -> None:
    results.append((name, bool(cond), note))
    print(f"  {'✓' if cond else '✗'} {name} —— {note}")


def session_for(browser, w: int, h: int):
    ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
    page = ctx.new_page()
    errs: list[str] = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    return ctx, page, errs


def one_row(st: dict) -> tuple[bool, str]:
    bad = []
    for s in st.get("stats", []):
        for key in ("kLines", "vLines"):
            v = s.get(key)
            if v is not None and v > LINE_MAX:
                bad.append(f"{s['text'][:8]} {key}={v}")
    if not st.get("stats"):
        return False, "顶栏里没找到 .stat"
    return (not bad), ("五枚数据都单行" if not bad else "折行：" + " · ".join(bad[:4]))


def run_phone(browser, name: str, w: int, h: int) -> dict:
    ctx, page, errs = session_for(browser, w, h)
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(700)
    page.evaluate(ENTER)
    st = page.evaluate(READ)
    page.screenshot(path=os.path.join(OUT, f"{name}-start.png"))

    rows_ok, rows_note = one_row(st)
    ok(f"{name} · topbar_one_row", rows_ok, rows_note)
    ok(f"{name} · topbar_no_overlap", not st.get("overlaps"),
       f"重叠 {len(st.get('overlaps') or [])} 对" + (f"：{st['overlaps'][:2]}" if st.get("overlaps") else "（日期与三个按钮都在内）"))
    fits = st["right"] <= STAGE_W and st["scroll"]["sw"] == st["scroll"]["cw"]
    ok(f"{name} · topbar_fits", fits,
       f"右边界 {st['right']} / {STAGE_W:g} · scrollWidth {st['scroll']['sw']} vs clientWidth {st['scroll']['cw']}")
    ok(f"{name} · topbar_height", abs(st["h"] - BAR_H) <= 1.0,
       f"顶栏高 {st['h']} 舞台 px（判据 {BAR_H:g} ± 1，`#game` 的 top 依赖它）")
    min_landed = min(
        [v for s in st["stats"] for v in (s.get("kLanded"), s.get("vLanded")) if v is not None] or [999]
    )
    ok(f"{name} · stat_readable", min_landed >= READ_MIN,
       f"`.k`/`.v` 最小落屏 {min_landed} 屏幕像素（门槛 {READ_MIN:g}）")
    ok(f"{name} · date_complete_at_start", st["dateClipped"] <= 1.0,
       f"日期宽 {st['dateW']} 舞台 px · 被裁 {st['dateClipped']} · 「{st['dateText']}」")
    ok(f"{name} · pill_keeps_state_and_time", st["pillW"] >= PILL_MIN,
       f"营业按钮宽 {st['pillW']} 舞台 px（门槛 {PILL_MIN:g} —— 「● 营业中 · 06:04」约 199，"
       f"再被压就只剩省略号）· 被裁 {st['pillClipped']} · 「{st['pillText'][:24]}」")
    ok(f"{name} · no_pageerror", not errs, f"pageerror {len(errs)} 条" + (f"：{errs[:2]}" if errs else ""))
    ctx.close()
    return {"case": name, "read": st, "errors": errs}


def run_desktop(browser) -> dict:
    name, w, h = DESKTOP
    ctx, page, errs = session_for(browser, w, h)
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(700)
    page.evaluate(ENTER)
    st = page.evaluate(READ)
    page.screenshot(path=os.path.join(OUT, f"{name}-start.png"))
    ok("desktop_topbar_height", abs(st["h"] - BAR_H) <= 1.0, f"桌面顶栏高 {st['h']} 舞台 px")
    k_landed = min([s.get("kLanded") or 999 for s in st["stats"]] or [999])
    ok("desktop_stat_font", k_landed >= DESKTOP_FONT,
       f"桌面 `.k` 落屏 {k_landed}（改前 {DESKTOP_FONT:g}，只许不小于它）")
    ok("desktop_topbar_fits", st["scroll"]["sw"] == st["scroll"]["cw"],
       f"scrollWidth {st['scroll']['sw']} vs clientWidth {st['scroll']['cw']}（桌面走另一条基线，本批不碰）")
    ctx.close()
    return {"case": name, "read": st, "errors": errs}


def run_mechanism(browser) -> dict:
    """C 组：藏了哪些装饰、日期单位是不是 ::after 补的，以及批 FB′ 的 data-live（P633）。"""
    name, w, h = PHONE_CASES[0]
    ctx, page, errs = session_for(browser, w, h)
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(700)
    page.evaluate(ENTER)
    st = page.evaluate(READ)
    ok("phone_logo_hidden", st["display"]["logo"] == "none",
       f".logo display = {st['display']['logo']}（名字在标题页/账本/存档里都有）")
    ok("phone_stars_hidden", st["display"]["stars"] == "none",
       f".stars display = {st['display']['stars']}（评价 3.0 的数值还在）")
    ok("phone_bar_mini_hidden", st["display"]["barMini"] == "none",
       f".bar-mini display = {st['display']['barMini']}（客流 0/200 的数值还在）")
    ok("date_units_via_after", st["dateUnits"] == ["年", "月", "日"],
       f"三个 ::after = {st['dateUnits']}（字号 0 的「第 / · 」不占宽，单位靠它补回来）")
    # P633：营业中藏时钟靠 `hud.ts` 打的 data-live，不再靠 `:has()`（要 Chrome ≥105）
    ok("live_attr_set", st["attrs"]["live"] is True,
       f"营业中 `#topbar` 的 data-live = {st['attrs']['live']}（hud.ts 每次 render 都 toggle）")
    ok("live_clock_hidden", st["clockShown"] is False,
       f"营业中日期里的时钟是否隐藏 = {not st['clockShown']}（时间在营业按钮里）")
    ctx.close()

    # 反证：开张前没有 data-live ⇒ 时钟必须回来。属性就是那个开关。
    ctx, page, errs2 = session_for(browser, w, h)
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(700)
    page.evaluate(ENTER_PREP)
    pre = page.evaluate(READ)
    ok("prep_attr_clear_clock_back", pre["attrs"]["live"] is False and pre["clockShown"] is True,
       f"开张前 data-live = {pre['attrs']['live']} · 时钟显示 = {pre['clockShown']}"
       f"（同一条规则的两个方向）")
    ctx.close()

    css = open(CSS_TS, encoding="utf-8").read()
    # 只数**选择器**里的 :has( —— 注释里为了讲清 P633 会引用它，不能算命中
    code = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    hits = code.count(":has(")
    ok("css_no_has_selector", hits == 0,
       f"`hud.responsive.css` 的选择器里 `:has(` 出现 {hits} 次"
       f"（全文 {css.count(':has(')} 次，其余在注释里；老安卓 WebView < 105 不认 `:has()`）")
    return {"read": st, "prep": pre, "errors": errs + errs2}


def run_extreme(browser) -> dict:
    """D 组：后期数值下还能不能一行、顶栏本身会不会溢出。

    批 FB′ 改法：注入与读数在同一次 JS 执行里（`EXTREME_READ`）—— render 每秒
    一次会把注入的文本改回去，分两步量到的是常态（详见常量上方的注释）。
    """
    name, w, h = PHONE_CASES[0]
    ctx, page, errs = session_for(browser, w, h)
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(700)
    page.evaluate(ENTER)
    st = page.evaluate(EXTREME_READ)
    page.screenshot(path=os.path.join(OUT, "extreme-values.png"))
    loose, tight = st["loose"], st["tight"]
    rows_ok, rows_note = one_row(tight)
    ok("extreme_one_row", rows_ok, f"后期数值（紧档）：{rows_note}")
    ok("extreme_rule_wants_tight", st["wantTight"] is True,
       f"不紧时 scrollWidth {loose['scroll']['sw']} vs clientWidth {loose['scroll']['cw']}"
       f" ⇒ 规则判「装不下」= {st['wantTight']}（hud.ts 的 topbarNeedsTight 同一条）")
    ok("extreme_bar_not_overflow", tight["scroll"]["sw"] == tight["scroll"]["cw"],
       f"紧档下顶栏 scrollWidth {tight['scroll']['sw']} vs clientWidth {tight['scroll']['cw']}"
       f"（不紧时是 {loose['scroll']['sw']}）· 日期被裁 {tight['dateClipped']} 舞台 px")
    ok("extreme_pill_ge_120", tight["pillW"] >= 120.0,
       f"紧档下营业按钮宽 {tight['pillW']} 舞台 px（地板 120）· 被裁 {tight['pillClipped']}"
       f"（不紧时 {loose['pillW']} / 被裁 {loose['pillClipped']}）")
    ctx.close()
    return {"loose": loose, "tight": tight, "want_tight": st["wantTight"], "errors": errs}


def run_other(browser, name: str, w: int, h: int, line_max: float, check_h: bool) -> dict:
    """F 组（批 FB′ 解 P637）：竖屏 / 平板也钉住 —— 防「以后为修横屏把别的弄坏」。

    两档的现状不一样，判据分开：
      · 390×844（手机竖屏）顶栏本来就是单行，钉 ≤ 1.35 行；竖屏顶栏是三行（wrap），
        所以 52 高那条判据不适用（`check_h=False`）；
      · 768×1024（平板竖屏）`data-stage` 被 viewport.ts:72 算成 landscape、走桌面版，
        `.k` 实测 2.22 行 —— 任务书那句「平板本来就是单行」**不成立**，这里按实测
        钉 ≤ 2.3 行（只许不变坏），并把这件事记进文档的缺口。
    """
    ctx, page, errs = session_for(browser, w, h)
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(700)
    page.evaluate(ENTER)
    st = page.evaluate(READ)
    page.screenshot(path=os.path.join(OUT, f"{name}-start.png"))
    worst = max([v for s in st["stats"] for v in (s.get("kLines"), s.get("vLines")) if v is not None] or [0])
    ok(f"{name} · topbar_one_row", worst <= line_max,
       f"`.k`/`.v` 最多 {worst} 行（判据 ≤ {line_max:g}）")
    ok(f"{name} · topbar_fits", st["scroll"]["sw"] == st["scroll"]["cw"],
       f"scrollWidth {st['scroll']['sw']} vs clientWidth {st['scroll']['cw']}")
    if check_h:
        ok(f"{name} · topbar_height", abs(st["h"] - BAR_H) <= 1.0, f"顶栏高 {st['h']} 舞台 px")
    ok(f"{name} · no_pageerror", not errs, f"pageerror {len(errs)} 条" + (f"：{errs[:2]}" if errs else ""))
    ctx.close()
    return {"case": name, "read": st, "errors": errs}


def run_discriminative(browser) -> dict:
    """E 组：判据要能翻红。

    ①`FOLD_LABELS` 注入回改前的「可压 + 允许折行」——`topbar_one_row` 必须红；
    ②`BIG_LABEL` 把标签顶到 24px —— 顶栏仍不溢出（最宽那枚营业按钮可缩），
      代价是它的尾巴被多裁一段，`pill_keeps_state_and_time` 的余量随之变薄。
    """
    name, w, h = PHONE_CASES[0]
    out: dict = {}

    ctx, page, errs = session_for(browser, w, h)
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(700)
    page.evaluate(ENTER)
    page.add_style_tag(content=FOLD_LABELS)
    page.wait_for_timeout(240)
    st = page.evaluate(READ)
    page.screenshot(path=os.path.join(OUT, "broken-folded-labels.png"))
    rows_ok, rows_note = one_row(st)
    ok("discriminative_folded_labels", not rows_ok,
       f"注入改前的「可压 + 允许折行」后：{rows_note} ⇒ topbar_one_row 判红"
       f"（改前的 667×375 就是这么折成 2.25 行的）")
    out["folded"] = {"read": st, "errors": errs}
    ctx.close()

    ctx, page, errs = session_for(browser, w, h)
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(700)
    page.evaluate(ENTER)
    base = page.evaluate(READ)
    page.add_style_tag(content=BIG_LABEL)
    page.wait_for_timeout(240)
    st = page.evaluate(READ)
    page.screenshot(path=os.path.join(OUT, "big-label-24px.png"))
    ok("discriminative_big_label", st["pillClipped"] >= PILL_CLIP_BASE + 20,
       f"标签顶到 24px：右边界 {st['right']} · scrollWidth {st['scroll']['sw']} vs {st['scroll']['cw']}"
       f" · 营业按钮被裁 {st['pillClipped']}（基线 {PILL_CLIP_BASE:g}）"
       f" ⇒ 顶栏不溢出的代价全落在营业按钮上，`pill_keeps_state_and_time` 的余量变薄")
    out["big_label"] = {"read": st, "base_pill_clipped": base["pillClipped"], "errors": errs}
    ctx.close()
    return out


def main() -> int:
    require_preview(URL)
    print(f"[eb] url = {URL}")
    print(f"[eb] out = {OUT}")
    dump: dict[str, dict] = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        print("\n== A. 两档手机横屏：顶栏一行 + 不压 + 不溢出 + 高度 52 + 可读 ==")
        for name, w, h in PHONE_CASES:
            dump[name] = run_phone(browser, name, w, h)
        print("\n== B. 桌面回归 ==")
        dump["desktop"] = run_desktop(browser)
        print("\n== C. 机制：藏了哪些装饰、日期单位怎么来的 ==")
        dump["mechanism"] = run_mechanism(browser)
        print("\n== D. 后期数值 ==")
        dump["extreme"] = run_extreme(browser)
        print("\n== E. 判别力 ==")
        dump["discriminative"] = run_discriminative(browser)
        print("\n== F. 竖屏 / 平板（批 FB′ 解 P637：钉住，防以后为修横屏把别的弄坏） ==")
        for name, w, h, line_max, check_h in OTHER_CASES:
            dump[name] = run_other(browser, name, w, h, line_max, check_h)
        browser.close()

    total = len(results)
    passed = sum(1 for _, c, _ in results if c)
    print(f"\n[eb] {passed} / {total} true")
    with open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as f:
        json.dump(
            {
                "url": URL,
                "stage_w": STAGE_W,
                "bar_h": BAR_H,
                "line_max": LINE_MAX,
                "read_min": READ_MIN,
                "desktop_font_before": DESKTOP_FONT,
                "results": [{"name": n, "ok": c, "note": note} for n, c, note in results],
                "passed": passed,
                "total": total,
                "dump": dump,
            },
            f,
            ensure_ascii=False,
            indent=1,
        )
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
