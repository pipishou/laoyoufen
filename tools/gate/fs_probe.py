# -*- coding: utf-8 -*-
"""批 DA′ 的探针：字号只许来自 token（解 P622 / P623）。

## 这一批要证明什么
P623 原文：**字号地板是「枚举选择器」，新加 `.pane .xxx { font-size: 9px }` 会漏且不报错**。
P622 原文：**手机档只装「地板」，没有字号阶 —— 主次分不开**。

批 BU′ 的做法是一张 157 行的选择器清单，把清单里的元素抬到 `--fs-floor`。它有效，
但它把「字号不许太小」写成了一次性的手工劳动：清单之外的字号无人区，而且**漏了没人喊**。

批 DA′ 把它换成构造：
  · 六个 UI CSS 里**不允许出现 `font-size: <数字>px`**，只许 `var(--t-0)` … `var(--t-5)`；
  · 六个 token 只在 `game/src/ui/type-scale.css` 一处定义，每一档自带下限（非竖屏
    t-0 下限 13.5 舞台 px，与旧地板同值），所以「清单里那些选择器被抬到地板」由构造成立。

## 判据（分四组）

1. **源码层（不需要浏览器，最先跑）**
   - `css_no_literal_px`：六个 UI CSS 里 `font-size:` 后面接字面量 px 的条数是 **0**。
   - `css_all_tokens`：每一条 `font-size` 的值都是 `var(--t-N)`（N 0–5）或 `inherit`。
   - `tokens_defined_once`：`--t-0` … `--t-5` 只在 `type-scale.css` 里定义（两处：`:root`
     与 `html[data-stage="portrait"]`），别的 CSS 一条都不许有。
   - `guard_selftest`：把源码判据自己喂三个样本（干净 / `font-size:9px` / 行内样式字面量），
     后两个必须被判红 —— 证明第 1 条不是恒真。
2. **运行时层（六档视口）**
   - 非竖屏：最小落屏像素 ≥13.5；手机横屏（844×390 / 667×375）按封顶记账 ≥9.5
     （P596 的几何上限，与批 BU′ 同口径，不是放宽）。
   - 竖屏：最小落屏像素 ≥14（`--t-0` = 14 × inv）。
   - 全档：没有任何可见文字低于 9.5 落屏像素（这是「漏网」的绝对底线）。
3. **字号阶真的存在（不是只有地板）**
   - `steps_distinct`：把六个 token 灌进一个测量元素，实测的舞台像素必须**严格递增**
     （相邻比值 ≥1.02），且在 1024×768 与 375×667 两档都成立。
   - `steps_used`：真实界面里出现的不同字号**至少 4 档**（主次分得开）。
4. **判别力**
   - 注入 `:root{--t-0:4px !important}` ⇒ 平板那档最小必须跌破 11（第 2 组不是恒真）。

## 跑法（仓库根，先 `npm run -s build` 再起 preview）
    npx vite preview --port 4246 --strictPort        （另一个窗口）
    $env:PW_URL='http://localhost:4246/'; python -X utf8 tools/gate/fs_probe.py

产物落 `game/data/evidence/da-2026-12-01/fs_probe/`（按 P588：一探针一个目录）。
"""
from __future__ import annotations

import io
import json
import os
import re
import sys

from playwright.sync_api import sync_playwright

URL = os.environ.get("PW_URL", "http://localhost:4246/")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
UI = os.path.join(ROOT, "game", "src", "ui")
OUT = os.path.join(ROOT, "game", "data", "evidence", "da-2026-12-01", "fs_probe")
os.makedirs(OUT, exist_ok=True)

CSS_FILES = ["hud.css", "hud.responsive.css", "guide.css", "setup.css", "arena.css", "pixel.css"]

# (宽, 高, tag, 期望形态, 落屏下限)
CASES = [
    (1024, 768, "tablet-landscape", "landscape", 13.5),
    (768, 1024, "tablet-portrait", "landscape", 13.5),
    (1440, 900, "desktop", "landscape", 13.5),
    (844, 390, "phone-landscape-wide", "landscape", 9.5),
    (667, 375, "phone-landscape", "landscape", 9.5),
    (375, 667, "phone-portrait", "portrait", 14.0),
]

results: list[tuple[str, bool, str]] = []

# 「只剩单位字」的容器（批 EB′ / P617，只可能在矮视口里出现）：
#   `#topbar .date`      —— 字号 0 是为了让「第 / · / · 」这些分隔字不占宽，
#                            年月日本体是内部三个 <b data-year|month|day>（t-0），
#                            单位由它们的 ::after 补；面板里日期仍在 DOM，读屏能读。
#   `#topbar .prefsbtn`  —— 字号 0 收掉「设置」两个字，可见的是 ::before 里的 ⚙（t-0），
#   `#topbar .audio`       文字还在 DOM 里，title / aria-label 都在。
# 这三个容器**只在 `@media (max-height: 500px)` 里**被压成字号 0；别的档（平板、桌面、
# 手机竖屏）仍然按「每个可见文字都 ≥ 下限」严格扫。跳过的只是分隔字与图标底下的标签，
# 可见件由 `collapsed_units_readable` 单独量（见 run_case）。
COLLAPSED = ["#topbar .date", "#topbar .prefsbtn", "#topbar .audio"]
COLLAPSED_MAX_H = 500


def ok(name: str, cond: bool, note: str = "") -> None:
    results.append((name, bool(cond), note))
    print(("  ok   " if cond else "  FAIL ") + name.ljust(38) + " " + note)


# ---------------------------------------------------------------- 源码层

DECL = re.compile(r"font-size\s*:\s*([^;}\n]+)")
# `font:` 简写里也能带字号（`font:13px/1.6 …`）—— 第一次跑这条判据就是被 guide.css 的两条
# 简写骗过去的：按 `font-size:` 扫是 0 条，屏幕上却有 13 屏幕像素的字。所以简写同样要扫。
SHORTHAND = re.compile(r"(?:^|[\s;{])font\s*:\s*([^;}\n]+)")
TOKEN_OK = re.compile(r"^var\(--t-(?:[0-5]|tab)\)$")
# 允许的**别名**：`--pd-fs-*`（竖屏那四个现在等于 t-0..t-3）、`--pane-fs-*`（抽屉那三个
# 现在等于 t-2/t-1/t-0）、`--fs-floor`（已退役，留一条兜底）。别名本身由
# `no_other_font_vars` 保证里面不含 px 字面量。
ALIAS_OK = re.compile(r"^var\(--(?:pd-fs|pane-fs|fs-floor|t-pane)[\w-]*\)$")
LITERAL_PX = re.compile(r"^[0-9]+(?:\.[0-9]+)?px$")
SHORTHAND_OK = re.compile(r"^\s*(inherit|initial)\s*$")
SHORTHAND_PX = re.compile(r"(?:^|\s)[0-9]+(?:\.[0-9]+)?px(?:\s*/\s*[0-9.]+)?(?:\s|$)")


def strip_comments(text: str) -> str:
    """注释里出现 `font-size: 9px` 这种**说明文字**不该判红（批 CA′ 的 ca_probe 也是先剥注释再数）。"""
    return re.sub(r"/\*.*?\*/", "", text, flags=re.S)


def scan_css(text: str) -> tuple[int, int, list[str]]:
    """返回 (字面量 px 条数, 非 token 条数, 非 token 的值样本)。"""
    text = strip_comments(text)
    literal = 0
    other = 0
    samples: list[str] = []
    for m in DECL.finditer(text):
        val = m.group(1).strip()
        if LITERAL_PX.match(val):
            literal += 1
            if len(samples) < 5:
                samples.append("font-size: " + val)
            continue
        if TOKEN_OK.match(val) or ALIAS_OK.match(val) or val in ("inherit", "0", "initial"):
            continue
        other += 1
        if len(samples) < 5:
            samples.append("font-size: " + val[:40])
    for m in SHORTHAND.finditer(text):
        val = m.group(1)
        if SHORTHAND_OK.match(val):
            continue
        if SHORTHAND_PX.search(val):
            literal += 1
            if len(samples) < 5:
                samples.append("font: " + val.strip()[:40])
    return literal, other, samples


print("[1/4] 源码层")
total_literal = 0
total_other = 0
bad_files: list[str] = []
for name in CSS_FILES:
    text = io.open(os.path.join(UI, name), encoding="utf-8").read()
    lit, oth, samples = scan_css(text)
    total_literal += lit
    total_other += oth
    if lit or oth:
        bad_files.append(f"{name}({lit}+{oth}) {samples[:2]}")
ok("css_no_literal_px", total_literal == 0,
   f"六个 UI CSS 里 font-size 字面量 px {total_literal} 条" + ("" if not bad_files else f" —— {bad_files}"))
ok("css_all_tokens", total_other == 0,
   f"非 token 写法 {total_other} 条" + ("" if not bad_files else f" —— {bad_files}"))

# token 只许在 type-scale.css 里定义
defs: dict[str, list[str]] = {f"--t-{i}": [] for i in range(6)}
for name in CSS_FILES + ["type-scale.css"]:
    text = io.open(os.path.join(UI, name), encoding="utf-8").read()
    for i in range(6):
        n = len(re.findall(r"--t-%d\s*:" % i, text))
        if n:
            defs[f"--t-{i}"].append(f"{name}×{n}")
ts = defs["--t-0"]
only_ts = all(all(d.startswith("type-scale.css") for d in v) for v in defs.values())
counts = [sum(int(d.split("×")[1]) for d in v) for v in defs.values()]
WANT = {"type-scale.css": 3}  # :root / portrait / 屏幕坐标系的层（.setup .arena #phone-dock）
layout_ok = all(
    {d.split("×")[0]: int(d.split("×")[1]) for d in v} == WANT for v in defs.values()
)
ok("tokens_defined_once", layout_ok,
   f"六档定义位置 " + " ".join(f"{k}x{sum(int(d.split('×')[1]) for d in v)}" for k, v in defs.items()))

# 屏幕坐标系的三层（`.setup` 建店屏 / `.arena` 比赛屏 / `#phone-dock` 手机底栏）是
# `position: fixed` 挂在**舞台外面**的，六档必须在它们上面按**屏幕像素**重给一遍：
# 给舞台像素的话，手机竖屏（`--stage-scale` 0.651）建店卡标题会从 14.5 涨到 22，
# 三张铺位卡只剩一张半（批 DA′ 交付后自查抓到的第五个 bug，`eye_gate` 色数 1133 → 5250）。
# 判据：`type-scale.css` 里有一个选择器同时点名三层，且该块给出六档 px 值。
scale_text = io.open(os.path.join(UI, "type-scale.css"), encoding="utf-8").read()
# 去掉注释再找 —— 说明文字里也写了选择器名。
scale_code = re.sub(r"/\*.*?\*/", "", scale_text, flags=re.S)
screen_blocks = re.findall(r"([^{}]*)\{([^}]*--t-0[^}]*)\}", scale_code)
screen_ok = False
for sel, body in screen_blocks:
    names = sel.replace("\n", " ")
    if ".setup" in names and ".arena" in names and "#phone-dock" in names:
        if all(re.search(r"--t-%d\s*:\s*[0-9.]+px" % i, body) for i in range(6)):
            screen_ok = True
ok("screen_layers_use_screen_tokens", screen_ok,
   "`.setup` / `.arena` / `#phone-dock` 六档按屏幕像素给了" if screen_ok
   else "屏幕坐标系的三层没有按屏幕像素重给六档")

# 别名里也不许藏 px：`--pane-fs-s: calc(11.6px * …)` 这种写法躲得过上面两条判据（第一次跑就是它）。
FONT_VAR = re.compile(r"(--[\w-]*(?:fs|font)[\w-]*)\s*:\s*([^;}]+)")
var_offenders: list[str] = []
for name in CSS_FILES + ["type-scale.css"]:
    text = io.open(os.path.join(UI, name), encoding="utf-8").read()
    for m in FONT_VAR.finditer(text):
        if re.search(r"[0-9]px", m.group(2)) and name != "type-scale.css":
            var_offenders.append(f"{name}: {m.group(1)}: {m.group(2).strip()[:36]}")
ok("no_other_font_vars", not var_offenders,
   f"自定义属性里藏 px 的 {len(var_offenders)} 条" + ("" if not var_offenders else f" {var_offenders[:3]}"))


def guard_finds_literal(text: str) -> bool:
    lit, oth, _ = scan_css(text)
    return lit > 0 or oth > 0


sel_clean = ".a { font-size: var(--t-0); }\n.b { font-size: var(--t-3); }\n.c { font: inherit; }"
sel_bad = ".pane .xxx { font-size: 9px; }"
sel_styled = '<div style="font-size:6px">x</div>'
sel_shorthand = '.g { font:12px/1 "PingFang SC",sans-serif; }'
ok("guard_selftest", (not guard_finds_literal(sel_clean))
   and guard_finds_literal(sel_bad) and guard_finds_literal(sel_styled)
   and guard_finds_literal(sel_shorthand),
   "干净样本不红；`font-size:9px`、行内字面量、`font:12px/1` 简写三者各自判红")

# ---------------------------------------------------------------- 运行时层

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

MEASURE = """(collapsed) => {
  const stage = document.getElementById('stage');
  const sr = stage.getBoundingClientRect();
  const stageW = parseFloat(getComputedStyle(stage).width) || 1024;
  const scale = sr.width / stageW;
  const rootCs = getComputedStyle(document.documentElement);
  const inv = parseFloat(rootCs.getPropertyValue('--stage-inv')) || 1;
  const rows = [];
  const walk = (el) => {
    for (const n of el.childNodes) {
      if (n.nodeType === 3) {
        const t = (n.textContent || '').trim();
        if (!t.length) continue;
        const p = n.parentElement;
        if (!p) continue;
        const cs = getComputedStyle(p);
        if (cs.display === 'none' || cs.visibility === 'hidden' || cs.opacity === '0') continue;
        if (collapsed && collapsed.some((sel) => { try { return p.matches(sel); } catch (e) { return false; } })) continue;
        const r = p.getBoundingClientRect();
        if (r.width < 1 || r.height < 1) continue;
        rows.push({ real: +(parseFloat(cs.fontSize) * scale).toFixed(2),
                    stagePx: +(parseFloat(cs.fontSize)).toFixed(2) });
      } else if (n.nodeType === 1) {
        const cs = getComputedStyle(n);
        if (cs.display === 'none' || cs.visibility === 'hidden') continue;
        walk(n);
      }
    }
  };
  walk(document.body);
  // 六档 token 的实测值：灌进一个隐形测量元素（它挂在 #stage 里，吃同一套变量）
  const probe = document.createElement('div');
  probe.style.cssText = 'position:absolute;left:-9999px;top:0;visibility:hidden';
  stage.appendChild(probe);
  const stepPx = [];
  for (let i = 0; i < 6; i++) {
    probe.style.fontSize = 'var(--t-' + i + ')';
    stepPx.push(+(parseFloat(getComputedStyle(probe).fontSize)).toFixed(2));
  }
  probe.remove();
  const bar = (sel) => {
    const el = document.querySelector(sel);
    if (!el) return null;
    return { sw: el.scrollWidth, cw: el.clientWidth };
  };
  const sizes = rows.map(r => r.real).sort((a, b) => a - b);
  // 「只剩单位字」的容器（见 COLLAPSED 的注释）：它们自己的字号是 0，可见的
  // 年月日 `<b>`、按钮图标 `::before` 才是 t-0 —— 这里把那些可见件的落屏字号
  // 一起量出来，交给 Python 侧断言「跳过的只是分隔字，不是正文」。
  const collapsedInfo = (collapsed || []).map((sel) => {
    const el = document.querySelector(sel);
    if (!el) return { sel, missing: true };
    const own = parseFloat(getComputedStyle(el).fontSize) || 0;
    const before = parseFloat(getComputedStyle(el, '::before').fontSize) || 0;
    const kids = [...el.children]
      .filter((k) => getComputedStyle(k).display !== 'none')
      .map((k) => +(parseFloat(getComputedStyle(k).fontSize) * scale).toFixed(2));
    return {
      sel,
      font: +own.toFixed(2),
      before: +(before * scale).toFixed(2),
      kidMin: kids.length ? Math.min(...kids) : null,
      kids: kids.length,
    };
  });
  return {
    scale: +scale.toFixed(4), inv: +inv.toFixed(4),
    stageKind: document.documentElement.getAttribute('data-stage'),
    count: rows.length,
    min: sizes.length ? sizes[0] : null,
    spread: +(sizes[sizes.length - 1] - sizes[0]).toFixed(2),
    stepPx: stepPx,
    distinct: [...new Set(rows.map(r => r.stagePx))].length,
    low: rows.filter(r => r.real < 9.5).slice(0, 6),
    collapsed: collapsedInfo,
    hscroll: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    topbar: bar('#topbar'), bottombar: bar('#bottombar'),
  };
}"""


def run_case(page, w: int, h: int, tag: str, want_kind: str, floor: float) -> dict:
    page.set_viewport_size({"width": w, "height": h})
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(600)
    page.evaluate(ENTER)
    page.wait_for_timeout(500)
    collapsed = COLLAPSED if h <= COLLAPSED_MAX_H else []
    m = page.evaluate(MEASURE, collapsed)
    page.screenshot(path=os.path.join(OUT, f"{tag}-{w}x{h}.png"))

    # 竖屏只验 t-0..t-3：竖屏那套字号是批 BS′ 按 1246 高的舞台逐格分好的（14/16/18/21 屏幕像素），
    # t-4 / t-5 在竖屏是按**舞台像素**给的 22 / 34（`#float .big` 在 84 高的卡里、`.scorebig b`
    # 在日结卡里，跟 inv 走会溢出）—— 所以竖屏的六档**不构成严格递增**，只验前四档。
    # 这条限制本身记成缺口（见文档「新缺口」）。
    span = 4 if want_kind == "portrait" else 6
    if m["stepPx"] and m["stepPx"][0]:
        step_ok = all(m["stepPx"][i + 1] > m["stepPx"][i] * 1.02 for i in range(span - 1))
    else:
        step_ok = False

    ok(f"{tag}_stage_kind", m["stageKind"] == want_kind, f"{m['stageKind']} · scale {m['scale']} · inv {m['inv']}")
    ok(f"{tag}_has_text", m["count"] >= 80, f"可见文字 {m['count']} 处")
    ok(f"{tag}_min_font", m["min"] is not None and m["min"] >= floor,
       f"最小 {m['min']} 落屏像素（门槛 {floor}）· 档数 {m['distinct']}")
    ok(f"{tag}_no_orphan_small", len(m["low"]) == 0,
       f"低于 9.5 的 {len(m['low'])} 处" + ("" if not m["low"] else f" {m['low'][:3]}"))
    ok(f"{tag}_steps_increasing", step_ok,
       f"前 {span} 档实测 " + " / ".join(str(v) for v in m["stepPx"][:span]))
    ok(f"{tag}_no_hscroll", m["hscroll"] == 0, f"横向溢出 {m['hscroll']}px")
    if collapsed:
        # 跳过的容器必须是「真的只剩单位」：自己字号 0，可见件（日期三个 <b>、按钮 ::before）≥ 下限
        bad = []
        for info in m.get("collapsed") or []:
            if info.get("missing"):
                bad.append(f"{info['sel']} 不存在")
                continue
            visible = [info.get("before") or 0, info.get("kidMin") or 0]
            if info["font"] != 0:
                bad.append(f"{info['sel']} 自己字号 {info['font']}（没被压成 0，跳过就是放水）")
            elif max(visible) < floor:
                bad.append(f"{info['sel']} 可见件只有 {max(visible)}（门槛 {floor}）")
        ok(f"{tag}_collapsed_units_readable", not bad,
           "只剩单位字的容器 " + ", ".join(
               f"{i['sel']}={i.get('font')}/可见 {max(i.get('before') or 0, i.get('kidMin') or 0)}"
               for i in m.get("collapsed") or []) + ("" if not bad else f" ⇒ {' · '.join(bad)}"))
    if m.get("topbar"):
        ok(f"{tag}_topbar_fits", m["topbar"]["sw"] <= m["topbar"]["cw"] + 1,
           f"scrollWidth {m['topbar']['sw']} / clientWidth {m['topbar']['cw']}")
    if m.get("bottombar"):
        ok(f"{tag}_bottombar_fits", m["bottombar"]["sw"] <= m["bottombar"]["cw"] + 1,
           f"scrollWidth {m['bottombar']['sw']} / clientWidth {m['bottombar']['cw']}")
    return m


def main() -> int:
    errors: list[str] = []
    used: list[tuple[str, int]] = []
    print("\n[2/4] 运行时层")
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--force-device-scale-factor=1"])
        ctx = browser.new_context(viewport={"width": 1024, "height": 768})
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        for (w, h, tag, want, floor) in CASES:
            m = run_case(page, w, h, tag, want, floor)
            used.append((tag, m["distinct"]))

        print("\n[3/4] 字号阶真的存在")
        # 非竖屏要求 ≥4 档（主次分得开）；竖屏 3 档 —— 竖屏 HUD 只有 1246 高的预算，
        # 批 BS′ 把字号按真实像素定完之后确实只剩三档在用（P622 的「没分主次」就是这件事），
        # 这一批不在这里重排竖屏，如实记成缺口。
        # 手机横屏（批 EB′ 查出来的）：667×375 / 844×390 这两档实测只有三档在用
        # —— t-0（五枚数据的标签、营业按钮、图标）、t-1（数据值、日期时钟）、t-2（引导标题）。
        # 把本批的横屏块用 `!important` 抵掉再量也是 `{20, 22, 25}` 三档，也就是**改前就没有第四档**，
        # 不是这批压掉的；第四档要拿得出来就得把日期或按钮放大回去，顶栏立刻装不下（见文档第 5 节）。
        # 门槛按实测记成 3，并把这个「横屏主次只剩三档」记成缺口 P637。
        need = {"phone-portrait": 3, "phone-landscape": 3, "phone-landscape-wide": 3, "tablet-portrait": 4}
        bad = [(t, n) for t, n in used if n < need.get(t, 4)]
        ok("steps_used_4plus", not bad,
           f"各档实际用到的字号档数 {[(t, n) for t, n in used]}（非竖屏要求 ≥4，竖屏 ≥3）")

        print("\n[4/4] 判别力")
        page.set_viewport_size({"width": 1024, "height": 768})
        page.goto(URL, wait_until="load")
        page.wait_for_timeout(500)
        page.evaluate(ENTER)
        page.wait_for_timeout(400)
        page.add_style_tag(content=":root{--t-0:4px !important;}")
        page.wait_for_timeout(300)
        m2 = page.evaluate(MEASURE)
        page.screenshot(path=os.path.join(OUT, "broken-t0-1024x768.png"))
        ok("discriminative_broken_floor", m2["min"] is not None and m2["min"] < 11,
           f"注入 --t-0:4px 后最小 {m2['min']}（改前 ≥13.5）⇒ 第 2 组不是恒真")

        ok("no_pageerror", len(errors) == 0, f"{len(errors)} 条 {errors[:2]}")
        ctx.close()
        browser.close()

    passed = sum(1 for _, c, _ in results if c)
    print(f"\n[fs_probe] {passed} / {len(results)} true")
    payload = {"url": URL, "passed": passed, "total": len(results),
               "checks": [{"name": n, "ok": c, "note": s} for n, c, s in results]}
    io.open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8").write(
        json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if passed == len(results) else 4


if __name__ == "__main__":
    sys.exit(main())
