# -*- coding: utf-8 -*-
"""批 FB′ 的探针：横屏顶栏四个遗留（P633 / P631 / P635 / P637）。

跑法（preview 必须是本 worktree 的那一份，端口 4247）：

    cd D:\\项目\\REA\\REA\\重构\\老友粉店\\.agents\\worktrees\\fork15\\game
    npx vite preview --port 4247 --strictPort
    cd ..
    $env:PW_URL='http://localhost:4247/'      # 不设就会打到主窗的 4246
    python -X utf8 tools/gate/fb_probe.py

产物落 `game/data/evidence/fb-2026-12-02/fb_probe/`（按 P588：一探针一个目录）。

四条判据对应四个缺口：

* **P633**：营业中「日期里的时钟让给营业按钮」这条规则以前写成
  `#topbar:has(.pill.live) .date .clock`，`:has()` 要 Chrome ≥105；老安卓
  （Android 8/9 自带 WebView 在 90 上下）不认 ⇒ 时钟回来，顶栏从 1024 顶到 1079。
  现在由 `hud.ts` 每次 render 打 `data-live`，CSS 只认属性。
* **P631**：后期数值（¥1,234,567 / 客流 1,234 / 常客 999 喜好 999/999 / 员工 12）
  下顶栏装不下：不紧时 667×375 实测 scrollWidth 1114（开张前）/ 1055（营业中），
  营业按钮被压到 120（地板）还溢 31。`hud.ts` 量出「装不下」就打 `data-tight`，
  CSS 让出年份、时钟、间距、内边距。
* **P635**：记账说「桌面与平板也被藏了」——**证伪**：那块规则在
  `@media (max-height: 500px)` 里，1440×900 / 768×1024 都不命中，`.logo` 仍显示。
  探针把这件事钉住，防以后有人把规则挪出媒体查询。
* **P637**：竖屏（390×844）与平板（768×1024）也钉成判据，防「以后为修横屏把
  别的弄坏」。平板那档 `data-stage` 被算成 landscape、`.k` 折 2.22 行 —— 那是现状，
  按 ≤2.3 行钉住并记进文档缺口。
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
OUT = os.path.join(ROOT, "game", "data", "evidence", "fb-2026-12-02", "fb_probe")
os.makedirs(OUT, exist_ok=True)
HUD_TS = os.path.join(ROOT, "game", "src", "ui", "hud.ts")
CSS_TS = os.path.join(ROOT, "game", "src", "ui", "hud.responsive.css")

URL = pw_url()

STAGE_W = 1024.0     # 顶栏舞台宽
BAR_H = 52.0         # 顶栏高（本批不许动）
PILL_FLOOR = 120.0   # 营业按钮的地板（CSS 里写死的那条 min-width）
LINE_MAX = 1.35      # rect 高 / line-height 超过它就算折行
READ_MIN = 9.5       # 落屏字号下限（与 fs_probe 的手机横屏门槛同一把尺子）
PORTRAIT_LINE_MAX = 1.35
TABLET_LINE_MAX = 2.3    # 平板现状 2.22 行（任务书那句「本来就单行」不成立）

PHONE_CASES = [
    ("phone-landscape-667x375", 667, 375),
    ("phone-landscape-844x390", 844, 390),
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

# 开张前那一态：把最后那一下「点营业按钮」去掉
ENTER_PREP = ENTER.replace(
    "  if (q('#topbar [data-openpill]')) q('#topbar [data-openpill]').click();\n"
    "  await new Promise(r => setTimeout(r, 900));\n",
    "",
)

# 顶栏读数。rect 是屏幕像素（舞台有 transform），乘 inv 换回舞台 px；
# font-size / line-height 是未缩放的 CSS px（= 舞台 px），落屏才乘 scale。
READ = """() => {
  const root = document.documentElement;
  const inv = parseFloat(getComputedStyle(root).getPropertyValue('--stage-inv')) || 1;
  const scale = parseFloat(getComputedStyle(root).getPropertyValue('--stage-scale')) || 1;
  const tb = document.querySelector('#topbar');
  if (!tb) return { has: false };
  const tbR = tb.getBoundingClientRect();
  const pill = tb.querySelector('.pill');
  const date = tb.querySelector('.date');
  const year = tb.querySelector('.date b[data-year]');
  const clock = tb.querySelector('.date .clock');
  const lineCount = (el) => {
    if (!el) return null;
    const cs = getComputedStyle(el);
    const fs = parseFloat(cs.fontSize) || 0;
    if (!fs) return null;
    const lh = cs.lineHeight === 'normal' ? fs * 1.2 : parseFloat(cs.lineHeight);
    return Math.round(((el.getBoundingClientRect().height * inv) / lh) * 100) / 100;
  };
  const stats = [...tb.querySelectorAll('.stat')].map((s) => ({
    text: (s.textContent || '').trim().replace(/\\s+/g, ' '),
    kLines: lineCount(s.querySelector('.k')),
    vLines: lineCount(s.querySelector('.v')),
    kLanded: Math.round(parseFloat(getComputedStyle(s.querySelector('.k')).fontSize) * scale * 100) / 100,
    vLanded: Math.round(parseFloat(getComputedStyle(s.querySelector('.v')).fontSize) * scale * 100) / 100,
  }));
  return {
    has: true,
    sw: tb.scrollWidth,
    cw: tb.clientWidth,
    h: Math.round(tbR.height * inv * 10) / 10,
    pillW: Math.round(pill.getBoundingClientRect().width * inv * 10) / 10,
    pillClip: Math.round((pill.scrollWidth - pill.clientWidth) * inv * 10) / 10,
    pillText: (pill.textContent || '').replace(/\\s+/g, ' ').trim(),
    dateW: Math.round(date.getBoundingClientRect().width * inv * 10) / 10,
    dateClip: Math.round((date.scrollWidth - date.clientWidth) * inv * 10) / 10,
    dateText: (date.innerText || '').replace(/\\s+/g, ' ').trim(),
    stats,
    live: tb.hasAttribute('data-live'),
    tight: tb.hasAttribute('data-tight'),
    clockShown: clock ? getComputedStyle(clock).display !== 'none' : false,
    yearShown: year ? getComputedStyle(year).display !== 'none' : false,
    logoShown: (() => { const l = tb.querySelector('.logo'); return l ? getComputedStyle(l).display !== 'none' : false; })(),
  };
}"""

# 极端数值 + 「量不紧 / 按规则打紧档 / 量紧档 / 拆掉地板再量」全在**同一次 JS 执行**里：
# HUD 的 render 每秒跑一次，会把注入的文本改回真实值（EB′ 那版分两步量有这种风险）。
MEASURE_EXTREME = """() => {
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
  const tb = document.querySelector('#topbar');
  const loose = read();
  // 与 hud.ts 的 topbarNeedsTight 同一条规则
  const wantTight = loose.sw > loose.cw + 2;
  if (wantTight) tb.setAttribute('data-tight', '');
  const tight = read();
  // 反证用的第三态：回到**不紧档**、再拆掉营业按钮的地板 —— 这时候按钮没有
  // `data-tight` 让出来的宽度可吃，地板一拆就会被压到 120 以下（顶栏照样溢出）。
  tb.removeAttribute('data-tight');
  const style = document.createElement('style');
  style.textContent = '#topbar .pill { min-width: 0 !important; }';
  document.head.appendChild(style);
  const noFloor = read();
  style.remove();
  return { loose, tight, noFloor, wantTight };
}"""

# 反证：抹掉 data-live ⇒ 时钟回来、顶栏溢出；再打回去 ⇒ 时钟消失、顶栏又装下。
# 这条同时回答「老浏览器不支持 :has() 会怎样」：现在开关是属性，`:has()` 已经不参与，
# 所以「不支持」= 这条规则照常生效（探针用「抹属性/打属性」模拟开关的两端）。
FALLBACK_JS = """() => {
  const tb = document.querySelector('#topbar');
  const clock = tb.querySelector('.date .clock');
  const read = () => ({
    clock: clock ? getComputedStyle(clock).display : null,
    sw: tb.scrollWidth,
    cw: tb.clientWidth,
  });
  const on = read();
  tb.removeAttribute('data-live');
  const off = read();
  tb.setAttribute('data-live', '');
  const back = read();
  return { on, off, back };
}"""

# 判别力：把 EB′ 之前的规则注入回来（可压 + 允许折行），行数必须涨回去
OLD_RULES = """() => {
  const style = document.createElement('style');
  style.textContent = '#topbar .stat { flex: 1 1 auto !important; min-width: 0 !important; }'
    + '#topbar .stat .k, #topbar .stat .v { white-space: normal !important; }';
  document.head.appendChild(style);
  return true;
}"""

# 竖屏那一档的「现状」：本批不许动竖屏块，所以把量到的关键 rect 钉死（±2 舞台 px）。
# 数字来自 375×667、开张前的实测；真改了竖屏就会红，届时连同文档一起改。
PORTRAIT_375 = {"h": 162.8, "pillW": 224.0, "dateW": 318.9}

results: list[tuple[str, bool, str]] = []


def ok(name: str, cond: bool, note: str) -> None:
    results.append((name, bool(cond), note))
    print(f"  {'✓' if cond else '✗'} {name} —— {note}")


def session(browser, w: int, h: int):
    ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=2)
    page = ctx.new_page()
    errs: list[str] = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    return ctx, page, errs


def open_shop(page, prep: bool = False) -> None:
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(700)
    page.evaluate(ENTER_PREP if prep else ENTER)


def main() -> int:
    require_preview(URL)
    print(f"[fb] url = {URL}")
    print(f"[fb] out = {OUT}")
    dump: dict[str, object] = {}
    errs_all: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch()

        print("\n== A. P633：营业中藏时钟不再靠 `:has()` ==")
        ctx, page, errs = session(browser, 667, 375)
        open_shop(page)
        live = page.evaluate(READ)
        page.screenshot(path=os.path.join(OUT, "01-live-base.png"))
        ok("live_attr_set", live["live"] is True, f"营业中 `#topbar` 的 data-live = {live['live']}")
        ok("live_clock_hidden", live["clockShown"] is False,
           f"营业中日期里时钟隐藏 = {not live['clockShown']}（时间在营业按钮里）")
        fb = page.evaluate(FALLBACK_JS)
        page.screenshot(path=os.path.join(OUT, "01b-fallback-off.png"))
        ok("fallback_hides_clock",
           fb["on"]["clock"] == "none" and fb["off"]["clock"] != "none" and fb["back"]["clock"] == "none",
           f"抹掉 data-live ⇒ 时钟 {fb['on']['clock']} → {fb['off']['clock']}（回来）→ 打回去 → {fb['back']['clock']}；"
           f"时钟回来时顶栏 {fb['off']['sw']} vs {fb['off']['cw']}"
           f"（溢出 {fb['off']['sw'] - fb['off']['cw']}）—— 这就是要藏它的原因，也是「老浏览器不认 `:has()`」的模拟："
           f"现在开关是属性，不认 `:has()` 也照样藏")
        ctx.close()

        ctx, page, errs2 = session(browser, 667, 375)
        open_shop(page, prep=True)
        prep = page.evaluate(READ)
        page.screenshot(path=os.path.join(OUT, "02-prep-base.png"))
        ok("prep_attr_clear_clock_back", prep["live"] is False and prep["clockShown"] is True,
           f"开张前 data-live = {prep['live']} · 时钟显示 = {prep['clockShown']}"
           f"（同一条规则的另一方向：属性就是开关）")
        ctx.close()
        errs_all += errs + errs2
        dump["p633"] = {"live": live, "prep": prep}

        css = open(CSS_TS, encoding="utf-8").read()
        code = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
        ok("css_no_has_selector", code.count(":has(") == 0,
           f"`hud.responsive.css` 选择器里 `:has(` {code.count(':has(')} 次"
           f"（全文 {css.count(':has(')} 次，其余在注释里）")
        hud = open(HUD_TS, encoding="utf-8").read()
        ok("js_toggles_live_attr", 'toggleAttribute("data-live"' in hud,
           "`hud.ts` 的 render 里有 `el.topbar.toggleAttribute(\"data-live\", phase === \"open\")`")

        print("\n== B. P631：极端数值下 0 溢出、按钮 ≥120 ==")
        for name, w, h in PHONE_CASES:
            ctx, page, errs = session(browser, w, h)
            open_shop(page)
            m = page.evaluate(MEASURE_EXTREME)
            loose, tight, no_floor = m["loose"], m["tight"], m["noFloor"]
            page.screenshot(path=os.path.join(OUT, f"03-{name}-extreme-tight.png"))
            ok(f"{name} · extreme_rule_wants_tight", m["wantTight"] is True,
               f"不紧时 scrollWidth {loose['sw']} vs clientWidth {loose['cw']}"
               f" ⇒ 规则判「装不下」= {m['wantTight']}")
            ok(f"{name} · extreme_fits_tight", tight["sw"] == tight["cw"],
               f"紧档 scrollWidth {tight['sw']} vs {tight['cw']}（不紧时 {loose['sw']}，溢出 {loose['sw'] - loose['cw']}）")
            ok(f"{name} · extreme_pill_ge_120", tight["pillW"] >= PILL_FLOOR,
               f"紧档按钮宽 {tight['pillW']} 舞台 px（地板 {PILL_FLOOR:g}）· 被裁 {tight['pillClip']}"
               f"（不紧时 {loose['pillW']} / 被裁 {loose['pillClip']}）·「{tight['pillText'][:16]}」")
            worst = max([v for s in tight["stats"] for v in (s["kLines"], s["vLines"]) if v is not None] or [0])
            ok(f"{name} · extreme_one_row", worst <= LINE_MAX, f"紧档 `.k`/`.v` 最多 {worst} 行（判据 ≤ {LINE_MAX:g}）")
            min_landed = min([v for s in tight["stats"] for v in (s["kLanded"], s["vLanded"])] or [999])
            ok(f"{name} · extreme_font_not_shrunk", min_landed >= READ_MIN,
               f"紧档最小落屏 {min_landed}（门槛 {READ_MIN:g}，与不紧时同档 —— 紧档让的是年份与时钟，不是字号）")
            ok(f"{name} · extreme_height_52", abs(tight["h"] - BAR_H) <= 1.0, f"紧档顶栏高 {tight['h']} 舞台 px")
            # 反证一：不打紧档就是装不下
            ok(f"{name} · proof_without_tight_overflows", loose["sw"] > loose["cw"],
               f"不紧时 scrollWidth {loose['sw']} > clientWidth {loose['cw']}"
               f"（溢出 {loose['sw'] - loose['cw']} 舞台 px）⇒ 紧档不是装饰")
            # 反证二：不紧档下拆掉按钮地板，按钮立刻被压到 120 以下（顶栏仍溢出）
            # 注：紧档下拆地板是没用的 —— 那时顶栏已经排满，pill 只分到 135，
            # 地板 120 根本没被触发（我第一版就在这儿判错了，读数是 135 = 地板没生效）。
            ok(f"{name} · proof_pill_floor_matters", no_floor["pillW"] < PILL_FLOOR,
               f"不紧档 + 拆掉 `min-width` ⇒ 按钮被压到 {no_floor['pillW']}"
               f"（地板 {PILL_FLOOR:g}；同一档有地板时是 {loose['pillW']}）"
               f"· 顶栏 {no_floor['sw']} vs {no_floor['cw']}")
            errs_all += errs
            dump[name] = {"loose": loose, "tight": tight, "no_floor": no_floor, "want_tight": m["wantTight"]}
            ctx.close()

        print("\n== C. P635：桌面与平板没被藏（记账说要先证伪） ==")
        for name, w, h, line_max in (("desktop-1440x900", 1440, 900, None), ("tablet-768x1024", 768, 1024, TABLET_LINE_MAX)):
            ctx, page, errs = session(browser, w, h)
            open_shop(page)
            st = page.evaluate(READ)
            page.screenshot(path=os.path.join(OUT, f"04-{name}.png"))
            ok(f"{name} · logo_still_visible", st["logoShown"] is True,
               f".logo 显示 = {st['logoShown']}（横屏那块规则在 `@media (max-height: 500px)` 里，"
               f"{h} 高不命中 ⇒ 桌面/平板本来就没被藏，记账那条已证伪）")
            ok(f"{name} · topbar_fits", st["sw"] == st["cw"], f"scrollWidth {st['sw']} vs clientWidth {st['cw']}")
            ok(f"{name} · date_complete", st["dateClip"] <= 1.0,
               f"日期宽 {st['dateW']} 舞台 px · 被裁 {st['dateClip']} ·「{st['dateText']}」")
            if line_max is not None:
                worst = max([v for s in st["stats"] for v in (s["kLines"], s["vLines"]) if v is not None] or [0])
                ok(f"{name} · topbar_one_row", worst <= line_max,
                   f"`.k`/`.v` 最多 {worst} 行（判据 ≤ {line_max:g}；平板现状本来就不是单行，"
                   f"任务书那句不成立 —— 见文档缺口）")
            errs_all += errs
            dump[name] = st
            ctx.close()

        print("\n== D. P637：竖屏钉住（防以后为修横屏把竖屏弄坏） ==")
        ctx, page, errs = session(browser, 390, 844)
        open_shop(page)
        st = page.evaluate(READ)
        page.screenshot(path=os.path.join(OUT, "05-portrait-390x844.png"))
        worst = max([v for s in st["stats"] for v in (s["kLines"], s["vLines"]) if v is not None] or [0])
        ok("portrait_one_row", worst <= PORTRAIT_LINE_MAX, f"竖屏 `.k`/`.v` 最多 {worst} 行（判据 ≤ {PORTRAIT_LINE_MAX:g}）")
        ok("portrait_fits", st["sw"] == st["cw"], f"scrollWidth {st['sw']} vs clientWidth {st['cw']}")
        ok("portrait_clock_visible", st["clockShown"] is True,
           f"竖屏营业中时钟仍显示 = {st['clockShown']}（横屏那条 `data-live` 规则在媒体查询里，竖屏不碰）")
        ok("portrait_year_visible", st["yearShown"] is True, f"竖屏年份仍显示 = {st['yearShown']}")
        errs_all += errs
        dump["portrait"] = st
        ctx.close()

        print("\n== D2. 375×667 竖屏「一个字都没动」 ==")
        ctx, page, errs = session(browser, 375, 667)
        open_shop(page)
        st = page.evaluate(READ)
        page.screenshot(path=os.path.join(OUT, "06-portrait-375x667.png"))
        worst = max([v for s in st["stats"] for v in (s["kLines"], s["vLines"]) if v is not None] or [0])
        ok("portrait375_one_row", worst <= PORTRAIT_LINE_MAX, f"375×667 `.k`/`.v` 最多 {worst} 行")
        ok("portrait375_fits", st["sw"] == st["cw"], f"scrollWidth {st['sw']} vs clientWidth {st['cw']}")
        for key, want in (("h", PORTRAIT_375["h"]), ("pillW", PORTRAIT_375["pillW"]), ("dateW", PORTRAIT_375["dateW"])):
            ok(f"portrait375_{key}_unchanged", abs(st[key] - want) <= 2.0,
               f"{key} = {st[key]}（钉 {want}，±2）—— 竖屏块本批一个字没改，"
               f"这条红了说明有人动了它")
        errs_all += errs
        dump["portrait375"] = st
        ctx.close()

        print("\n== E. 判别力（探针自己也要能被证明会红） ==")
        ctx, page, errs = session(browser, 667, 375)
        open_shop(page)
        page.evaluate(OLD_RULES)
        old = page.evaluate(READ)
        page.screenshot(path=os.path.join(OUT, "07-old-rules-fold.png"))
        worst_old = max([v for s in old["stats"] for v in (s["kLines"], s["vLines"]) if v is not None] or [0])
        ok("discriminative_old_rules_fold", worst_old > LINE_MAX,
           f"注入改前的「可压 + 允许折行」⇒ `.k`/`.v` 涨到 {worst_old} 行（判据 ≤ {LINE_MAX:g}）"
           f" ⇒ `extreme_one_row` 那类判据不是恒真")
        errs_all += errs
        dump["old_rules"] = old
        ctx.close()

        print("\n== E. 通用 ==")
        ok("no_pageerror", not errs_all, f"五档合计 pageerror {len(errs_all)} 条" + (f"：{errs_all[:2]}" if errs_all else ""))
        hud_has_tight = "data-tight" in hud and "topbarNeedsTight" in hud
        ok("js_has_tight_rule", hud_has_tight,
           "`hud.ts` 里有 `topbarNeedsTight()` 与 `data-tight`（量测在 render 里，量前先摘属性，所以不会来回抖）")
        css_has_tight = "[data-tight]" in css
        ok("css_has_tight_block", css_has_tight, "`hud.responsive.css` 里有 `#topbar[data-tight]` 那一档")
        ok("css_live_selector_present", "#topbar[data-live] .date .clock" in code,
           "CSS 里 `#topbar[data-live] .date .clock` 那一档在（P633 的开关落到属性上）")
        ok("css_pill_floor_120", bool(re.search(r"\.pill\s*\{[^}]*min-width:\s*120px", css)),
           "营业按钮的 120 舞台 px 地板在（极端数值下它撑住最后一点可读宽度）")
        at_remove = hud.find('removeAttribute("data-tight")')
        at_set = hud.find('setAttribute("data-tight"')
        ok("js_measures_before_marks", 0 <= at_remove < at_set,
           f"`hud.ts` 里先 `removeAttribute(\"data-tight\")`（@ {at_remove}）再 `setAttribute`（@ {at_set}）"
           f" —— 否则量的宽度是自己紧过的，永远不会松回去")

        browser.close()

    total = len(results)
    passed = sum(1 for _, c, _ in results if c)
    print(f"\n[fb] {passed} / {total} true")
    with open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as f:
        json.dump(
            {
                "url": URL,
                "bar_h": BAR_H,
                "pill_floor": PILL_FLOOR,
                "line_max": LINE_MAX,
                "read_min": READ_MIN,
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
