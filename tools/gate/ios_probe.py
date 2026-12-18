# -*- coding: utf-8 -*-
"""iOS Safari 近似体检（Playwright **WebKit** 引擎 + iPhone 尺寸）。

这不是真机，但也不是「随便缩小窗口」：
- 引擎换成 WebKit（Safari 的排版/动画/`-webkit-*` 前缀行为都在这里对）；
- 视口按 `--viewport` 给（默认 393×852 = iPhone 16），带 `has_touch` + `is_mobile` + `device_scale_factor=3`；
- `reduced_motion` 两轮：一轮关（看动画）、一轮开（看退化路径）。

判据（每项都打印读数，不合格就红）：

1. `tap_floor[hud|prefs|dayreport|reduced]`：当前屏能看见的可点元素 ≥44 屏幕像素（粗指针口径 44×28）；
2. `pill_two_lines`：营业胶囊的 text/rect 与是否溢出（**量化输出**；「是不是真两行」看文档，
   实测 WebKit 里 `#topbar .pill` 是单行 44 高、`● 营业中 / 还剩 N 分` 由两段文本拼成）；
3. `bar_no_overflow`：`#bottombar` 的 `scrollHeight ≤ clientHeight`（P783 那条「速度行被切」）；
4. `dayfoot_one_line`：打烊单三件（现金 / 门路 / 明天继续）垂直重叠且各一行；
5. `anim_fallback`：`animation-timeline` / `dvh` / `env(safe-area)` 的支持情况如实上报；
6. `tap_floor[shop|recipe]`（批 MB11′ 加的）：**店铺**与**配方面板**整页滚到底扫一遍，
   按去重后的 `(tag, cls, act, w, h, text)` 计数，同样按 44×28 判 —— 这两屏是长页，
   只在首屏量会漏掉「滚下去才出现的按钮」（`.pickbtn` 就是那种从来没人设计过尺寸的）；
7. `console_clean`（批 MB12′ 加的）：console error 里除**具名白名单**（`CONSOLE_ALLOW`，每项带
   `reason`）以外一律判红 —— 以前只按 `/laoyou-api/` 放行，任何新资源 404 都会被静默吞掉（P815）。

**滚动扫页的三条纪律**（写在这里，别再犯）：
- 步数有上限（`SCROLL_MAX_STEPS`），到上限就停并如实报 `steps`/`atBottom`，不无限滚；
- 面板内点击**一律走 `el.click()`**：WebKit 上长页 + `position: fixed` 的 dock/引导层会把
  Playwright 的命中测试卡到超时（Chromium 那套真点击在这里不可用）；
- 切页签后先把 `.modalbody.scrollTop` 归零（`scan_panel(..., reset_top=True)` 默认做），
  否则会从上一个页签的位置起扫、上面几千像素等于没量（MB11′ 踩过：recipe 从 5609 起扫）。

**多档视口**（批 MB12′，P813）：`--viewport 320x640` 或 `--viewport 320x640,667x375`。
结果按档存在 `viewports[<tag>]` 里；**第一档**同时摊平到顶层（`shop` / `hud` / …）并保留不带
后缀的判据名，这样老探针（`mb11b_probe.py`）读 `res["shop"]` 仍然有效。

**回溯**（批 MB12′，P816）：`--trace <dir>` 给主视口落 `trace-<tag>.zip`（`context.tracing`）。
**自证**（批 MB12′，P815）：`--inject-404` 在页面里 `fetch('/__not_exist__.png')`，
`console_clean` 必须因此变红 —— 这条用来证明白名单真的在管，而不是一句注释。

真机路径（探针跑不出真机，文档里要写清楚）：
- iPhone Safari 直接开 `http://8.134.86.249/laoyoufen/`（HTTP 可开；HTTPS 上 `service worker` 才有）；
- Windows 侧看 Safari 的 DOM：装 `ios_webkit_debug_proxy`（`npm i -g remotedebug-ios-webkit-adapter`），
  `ios_webkit_debug_proxy -c <设备 UDID>:9222`，然后 Chrome 打开 `chrome://inspect`；
- 或者 Mac + Safari「开发 → 你的 iPhone → 页面」；
- 云真机：BrowserStack / LambdaTest 的 iPhone 16 Safari（免装，按分钟计费）。

用法：
    python -X utf8 tools/gate/ios_probe.py --url http://localhost:4247/
    python -X utf8 tools/gate/ios_probe.py --url http://localhost:4247/ --viewport 320x640
    python -X utf8 tools/gate/ios_probe.py --url http://localhost:4247/ --viewport 393x852,320x640 \
        --trace game/data/evidence/mb12b-2026-12-07/trace
    python -X utf8 tools/gate/ios_probe.py --url http://localhost:4247/ --inject-404   # 应当 exit 1
"""
import argparse
import io
import json
import os
import re
import sys

from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
GAME = os.path.join(ROOT, "game")
OUT = os.path.join(GAME, "data", "evidence", "mb10-2026-12-07", "ios_probe")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tap_floor import TOUCH_FLOOR  # noqa: E402  （批 MB11′：地板只留一处定义，P802）

IPHONE = dict(viewport={"width": 393, "height": 852}, device_scale_factor=3,
              is_mobile=True, has_touch=True,
              user_agent=("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                          "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"))

# 批 MB67′（P1272）：消融自证用 —— 注入「按钮掉行」的坏布局，dayfoot_one_line 必须因此判红。
# 只证判别力；这个 CSS 只在 --mutate dayfoot 时注入，任何正常路径都不会加载。
MUTATE_CSS = {
    "dayfoot": ".dayfoot{display:flex!important;flex-direction:column!important;align-items:flex-start!important;}",
}
DEFAULT_VIEWPORTS = [(393, 852)]

# 粗指针口径（批 MB11′ 起从 `tap_floor.py` 取，不再在这里写第二份）：
# 高 44、宽 28（比 WCAG 2.5.8 的 24×24 严；44 是 Apple HIG 的胖手指地板）
FLOOR_TOUCH = TOUCH_FLOOR
TOL = 0.5
# 滚动扫页上限。批 MB12′ 从 40 抬到 56：320×640 档店铺页 `modalbody` 实测 sh 37,059 / ch 859
# （每步 0.85×ch≈730），40 步只到 29,200 就报「到底 False」—— 那是**上限不够**，不是页面滚不动。
# 56 步仍远小于「死循环」，且下面还有一条自适应步长保底（页更高时把一步放大到刚好 cap 步滚完）。
SCROLL_MAX_STEPS = 56

# console error 白名单（批 MB12′，P815）：**具名 + 理由**，不再按子串一把放行。
# 判据只看「有没有不在这张表里的错误」；表里每项都必须写清为什么可以忽略。
CONSOLE_ALLOW = [
    {"kind": "api",
     "match": "/laoyou-api/",
     "reason": "本地与 iOS 上都没有后端，一句话接口 404 是预期（接上后端会变 200）；其它任何 404 都不许在这里被吞掉"},
]

# 截图基名（默认视口用原名，别的视口加 `-<tag>` 后缀；老探针按 `05-webkit-shop.png` 找文件）
SHOTS = {
    "hud": "01-webkit-hud-393x852.png",
    "prefs": "02-webkit-prefs.png",
    "dayreport": "03-webkit-dayreport.png",
    "reduced": "04-webkit-reduced-motion.png",
    "shop": "05-webkit-shop.png",
    "recipe": "06-webkit-recipe.png",
}

MEASURE = r"""
() => {
  const box = (el) => { const r = el.getBoundingClientRect();
    return { w: Math.round(r.width*10)/10, h: Math.round(r.height*10)/10, x: Math.round(r.x*10)/10, y: Math.round(r.y*10)/10 }; };
  const out = { taps: [], pill: null, bar: null, foot: null, anim: null, ua: navigator.userAgent };

  // 1) 可点元素（只量当前这一屏能看见的）
  const TAGS = new Set(['button','a','input','select','textarea']);
  for (const el of document.querySelectorAll('button, [role="button"], a[href], [data-act], [data-tab], [data-pref]')) {
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    if (el.closest('[hidden]')) continue;
    if (!(r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth)) continue;
    const act = el.getAttribute('data-act') || el.getAttribute('data-tab') || el.getAttribute('data-pref') || '';
    if (!TAGS.has(el.tagName.toLowerCase()) && !act) continue;
    out.taps.push({ cls: (el.className||'').toString().slice(0,20), act, w: Math.round(r.width*10)/10, h: Math.round(r.height*10)/10 });
  }

  // 2) 营业胶囊
  const pill = document.querySelector('#topbar .pill') || document.querySelector('.pill');
  if (pill) {
    const cs = getComputedStyle(pill);
    out.pill = { text: (pill.textContent||'').trim(), ...box(pill), ws: cs.whiteSpace,
                 lines: Math.round(pill.getBoundingClientRect().height / parseFloat(cs.lineHeight || '20')),
                 overflow: pill.scrollWidth - pill.clientWidth };
  }

  // 3) 底栏
  const bar = document.getElementById('bottombar');
  if (bar) out.bar = { ...box(bar), scrollH: bar.scrollHeight, clientH: bar.clientHeight,
                       overflowY: getComputedStyle(bar).overflowY };

  // 4) 打烊单脚（批 MB67′ · P1272 重立几何判据）：
  //    ≤420 窄屏（MB52′）是两行网格：左列「现金 / 门路」竖叠同列（stackedCols），
  //    右两颗按钮（.daybtn.quiet + [data-day-next]）并排一行、纵向跨住左列两行（btnsSpan）；
  //    >420 宽度是旧 flex：现金/门路同行（sameRowCS），按钮同行。
  //    两种排法都算过；唯一判红的是「掉行」—— 按钮掉到块下面 / 按钮自己换行 / 压住左块 / 出脚框。
  //    旧判据 `overlapCS > 0 && overlapSB > 0` 要求现金与门路横向同一行，对 MB52′ 的两行网格是过期的。
  const foot = document.querySelector('.dayfoot');
  if (foot) {
    const cash = foot.querySelector('.dcash'), slots = foot.querySelector('.dslots'), btn = foot.querySelector('[data-day-next]');
    if (cash && slots && btn) {
      const c = cash.getBoundingClientRect(), s = slots.getBoundingClientRect(), b = btn.getBoundingClientRect();
      const fr = foot.getBoundingClientRect();
      const qel = foot.querySelector('.daybtn.quiet');
      const q = qel ? qel.getBoundingClientRect() : null;
      const overlap = (a, b2) => Math.min(a.bottom, b2.bottom) - Math.max(a.top, b2.top);
      const r1 = (v) => Math.round(v*10)/10;
      const btns = q ? [q, b] : [b];
      const sameRowCS = overlap(c, s) > 0 && Math.abs(c.top - s.top) <= 3;
      const stackedCols = s.top >= c.bottom - 1 && Math.abs(s.left - c.left) <= 2;
      const blockRight = Math.max(c.right, s.right);
      const blockTop = Math.min(c.top, s.top), blockBottom = Math.max(c.bottom, s.bottom);
      const btnsSameRow = btns.every(x => Math.abs(x.top - btns[0].top) <= 1) && (!q || q.right <= b.left + 0.5);
      const clearBtns = btns.every(x => blockRight <= x.left + 0.5);
      const btnsSpan = btns.every(x => x.top <= blockTop + 6 && x.bottom >= blockBottom - 6);
      const inside = btns.every(x => x.left >= fr.left - 0.5 && x.right <= fr.right + 0.5 && x.top >= fr.top - 0.5 && x.bottom <= fr.bottom - 0.5);
      out.foot = {
        cash: box(cash), slots: box(slots), btn: box(btn), quiet: qel ? box(qel) : null,
        overlapCS: r1(overlap(c, s)),
        overlapSB: r1(overlap(s, b)),
        layout: stackedCols ? 'stacked-cols' : (sameRowCS ? 'row' : 'other'),
        sameRowCS, stackedCols, btnsSameRow, clearBtns, btnsSpan, inside,
        noWrap: (stackedCols || sameRowCS) && btnsSameRow && clearBtns && btnsSpan && inside,
        oneLine: [cash, slots, btn].every(el => el.scrollHeight <= el.clientHeight + 1),
        height: Math.round(fr.height*10)/10,
      };
    }
  }

  // 5) animation-timeline 支持
  out.anim = { animationTimeline: CSS.supports('animation-timeline: scroll()'),
               dvh: CSS.supports('height: 100dvh'), safeArea: CSS.supports('padding-left: env(safe-area-inset-left)') };
  return out;
}
"""

# 面板里能点的东西比 HUD 多：滑杆（input[type=range]）、勾选框、`[data-mact]`（师傅章）
COLLECT_PANEL = r"""
() => {
  const TAGS = new Set(['button','a','input','select','textarea']);
  const sel = 'button, [role="button"], a[href], input[type="range"], input[type="checkbox"], input[type="radio"], [data-act], [data-tab], [data-pref], [data-mact]';
  const modal = document.querySelector('.modal:not([hidden])');
  if (!modal) return [];
  const out = [];
  for (const el of modal.querySelectorAll(sel)) {
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none' || cs.opacity === '0') continue;
    if (el.closest('[hidden]')) continue;
    if (!(r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth)) continue;
    const act = el.getAttribute('data-act') || el.getAttribute('data-tab') || el.getAttribute('data-pref')
             || el.getAttribute('data-mact') || '';
    if (!TAGS.has(el.tagName.toLowerCase()) && !act) continue;
    out.push({ tag: (el.tagName||'').toLowerCase() + (el.getAttribute('type') ? ':' + el.getAttribute('type') : ''),
               cls: (el.className && el.className.toString ? el.className.toString() : '').split(/\s+/).filter(Boolean).slice(0,2).join('.'),
               act, w: Math.round(r.width*10)/10, h: Math.round(r.height*10)/10,
               text: (el.textContent||'').replace(/\s+/g,' ').trim().slice(0,16) });
  }
  return out;
}
"""

# 滚面板正文。返回 null 表示没有可滚的容器（短页）；否则给出滚动位置与是否到底。
# 步长由 Python 侧算好传进来（见 `scan_panel`：0.85×ch，页特别高时放大到 cap 步滚完）。
SCROLL_PANEL = r"""
(stepIn) => {
  const body = document.querySelector('.modal:not([hidden]) .modalbody');
  if (!body) return null;
  const before = body.scrollTop;
  const step = stepIn || Math.max(120, Math.round(body.clientHeight * 0.85));
  body.scrollTop = Math.min(body.scrollTop + step, body.scrollHeight);
  return { before: Math.round(before), top: Math.round(body.scrollTop),
           sh: body.scrollHeight, ch: body.clientHeight, step: Math.round(step),
           atBottom: body.scrollTop + body.clientHeight >= body.scrollHeight - 2 };
}
"""

# 面板正文的几何（只读）：步长要按「总高 / 上限步数」兜底，窄屏长页也能在 cap 内滚到底。
PANEL_GEOM = r"""
() => {
  const body = document.querySelector('.modal:not([hidden]) .modalbody');
  return body ? { sh: body.scrollHeight, ch: body.clientHeight } : null;
}
"""


def parse_viewports(text):
    """`320x640,667x375` → `[(320, 640), (667, 375)]`。看不懂就退出，不猜。"""
    if not text:
        return list(DEFAULT_VIEWPORTS)
    out = []
    for part in text.replace(" ", "").split(","):
        if not part:
            continue
        m = re.fullmatch(r"(\d{3,4})x(\d{3,4})", part)
        if not m:
            raise SystemExit(f"--viewport 看不懂：{part}（要 `320x640` 这种）")
        w, h = int(m.group(1)), int(m.group(2))
        if not (240 <= w <= 4096 and 320 <= h <= 4096):
            raise SystemExit(f"--viewport 越界：{part}（宽 240–4096、高 320–4096）")
        out.append((w, h))
    return out or list(DEFAULT_VIEWPORTS)


def vp_tag(w, h):
    return f"{w}x{h}"


def console_row(msg):
    """控制台错误留成 {text, url} —— 白名单要按 url/文案判（`/laoyou-api/` 的 404 是没后端的正常现象）。"""
    try:
        loc = msg.location or {}
        url = loc.get("url", "") if isinstance(loc, dict) else str(loc)
    except Exception:  # noqa: BLE001 —— 旧版 Playwright 的 location 形状变过
        url = ""
    return {"text": msg.text, "url": url}


def console_allowed(row):
    """命中的白名单条目（没有就返回 None）。按 url 优先、文案兜底。"""
    hay = f"{row.get('url') or ''} {row.get('text') or ''}"
    for item in CONSOLE_ALLOW:
        if item["match"] and item["match"] in hay:
            return item
    return None


def console_split(rows):
    """分成「白名单内的」与「必须判红的」两堆；白名单条目带上它的理由，证据里能读懂。"""
    allowed, red = [], []
    for r in rows or []:
        hit = console_allowed(r)
        if hit:
            allowed.append({**r, "allow": hit["kind"], "reason": hit["reason"]})
        else:
            red.append(r)
    return allowed, red


def open_app(pg):
    pg.goto(URL, wait_until="load")
    pg.wait_for_timeout(900)
    pg.evaluate("() => document.querySelector('[data-site=\"alley\"]').click()")
    pg.wait_for_timeout(300)
    pg.evaluate("() => { const c = document.querySelector('[data-chips] .chip'); if (c) c.click(); }")
    pg.wait_for_timeout(300)
    pg.evaluate("() => document.querySelector('[data-open]').click()")
    pg.wait_for_timeout(900)
    pg.evaluate("() => { const s = document.querySelector('[data-guide-skip]'); if (s) s.click(); }")
    pg.wait_for_timeout(400)


def js_click(pg, selector):
    """面板/长页里一律走 DOM 点击 —— WebKit 上固定层会把 Playwright 命中测试卡到超时。"""
    return pg.evaluate("(sel) => { const el = document.querySelector(sel); if (!el) return false; el.click(); return true; }",
                       selector)


def dedupe(rows):
    """去重键含尺寸与文案：同一枚按钮滚两次量到的高度必须一致。"""
    out, seen = [], set()
    for r in rows:
        key = (r["tag"], r["cls"], r["act"], r["w"], r["h"], r["text"])
        if key in seen:
            continue
        seen.add(key)
        out.append(r)
    return out


def scan_panel(pg, tab, shot_path, reset_top=True):
    """打开面板 → 首屏截图 → 滚动扫完整页 → 去重后返回可点元素清单。

    `reset_top=False` 是留给判别力的：不归零就会从上一个页签/上次滚到的位置起扫，
    读数会明显变小（MB12′ 的 `d_scroll_from_top` 就是拿它证「归零那条纪律在起作用」）。
    """
    if not js_click(pg, f'[data-tab="{tab}"]'):
        return {"taps": [], "steps": 0, "atBottom": False, "opened": False, "scroll": None, "firstScreen": 0}
    pg.wait_for_timeout(700)
    # 必须先把面板正文滚回顶部：切页签时 modalbody 的 scrollTop 会留在上一个页签的位置，
    # 不归零就会「从中间开始扫」，上面那几千像素等于没量过（MB11′ 踩过：recipe 从 5609 起扫）。
    if reset_top:
        pg.evaluate("() => { const b = document.querySelector('.modal:not([hidden]) .modalbody'); if (b) b.scrollTop = 0; }")
        pg.wait_for_timeout(250)
    opened = pg.evaluate("() => !!document.querySelector('.modal:not([hidden]) .modalbody')")
    if shot_path:
        pg.screenshot(path=shot_path)
    # 步长：默认 0.85×ch（留 15% 重叠，滚两次的按钮高度必须量得一致）；页特别高时放大到
    # 「cap 步刚好滚完」，保证窄屏长页也能报到底（320 档店铺 sh 37,059 / ch 859 就是这种）。
    geom = pg.evaluate(PANEL_GEOM)
    step = 0
    if geom and geom["ch"] > 0:
        need = max(0, geom["sh"] - geom["ch"])
        step = max(120, round(geom["ch"] * 0.85), -(-need // max(1, SCROLL_MAX_STEPS - 2)))
    rows, steps, at_bottom, last, first = [], 0, False, None, 0
    for i in range(SCROLL_MAX_STEPS):
        rows += pg.evaluate(COLLECT_PANEL)
        steps = i + 1
        if i == 0:
            # 首屏（还没滚）时的去重条数：C3/C4 就是拿「滚动后 / 首屏」的倍数证明真的滚了
            first = len(dedupe(rows))
        info = pg.evaluate(SCROLL_PANEL, step)
        if info is None:
            at_bottom = True          # 短页：没有可滚容器，一次采集就够
            break
        last = info
        if info["atBottom"]:
            at_bottom = True
            rows += pg.evaluate(COLLECT_PANEL)   # 到底那一屏再收一遍
            break
        pg.wait_for_timeout(180)
    return {"taps": dedupe(rows), "steps": steps, "atBottom": at_bottom,
            "opened": opened, "scroll": last, "firstScreen": first}


def close_panel(pg):
    js_click(pg, '.modal:not([hidden]) [data-mclose]')
    pg.wait_for_timeout(300)


def shot_path(name, tag, primary):
    """截图路径：**默认视口（393×852）**用原名（老探针按名找文件），其它视口加 `-<tag>`。

    判据是「这个视口是不是默认视口」，不是「是不是列表里第一个」。
    批 MB12′ 踩过：单跑 `--viewport 320x640` 时它算「第一个」，于是 320 的截图被存成
    `05-webkit-shop.png`（名字里暗示 393）—— 看图的人会以为是 393 档。
    """
    base = SHOTS[name]
    if primary:
        return os.path.join(OUT, base)
    stem, ext = os.path.splitext(base)
    return os.path.join(OUT, f"{stem}-{tag}{ext}")


def tap_fail(rows):
    hmin, wmin = FLOOR_TOUCH
    return [r for r in rows if r["h"] < hmin - TOL or r["w"] < wmin - TOL]


def run_viewport(browser, w, h, default_shot, trace_dir=None, inject_404=False, mutate=None):
    """跑一档视口。返回 {res, verdicts, console}；判据就在这里判，主流程只负责汇总。"""
    tag = vp_tag(w, h)
    res, fails = {}, []
    verdicts = {}

    def judge(name, ok, note):
        verdicts[name] = {"ok": bool(ok), "note": note}
        print(f"  {'✓' if ok else '✗'} {name} · {note}")
        if not ok:
            fails.append(name)

    kw = dict(IPHONE)
    kw["viewport"] = {"width": w, "height": h}
    kw["screen"] = {"width": w, "height": h}

    def page_for(reduced):
        ctx = browser.new_context(reduced_motion="reduce" if reduced else "no-preference", **kw)
        return ctx, ctx.new_page()

    console_errs = []

    # ---- 主流程：进店 → 跳过引导 → 设置 → 店铺 → 配方 → 打烊单 ----
    ctx, pg = page_for(False)
    if trace_dir:
        os.makedirs(trace_dir, exist_ok=True)
        ctx.tracing.start(screenshots=True, snapshots=True)
    pg.on("console", lambda m: console_errs.append(console_row(m)) if m.type == "error" else None)
    open_app(pg)
    if mutate in MUTATE_CSS:
        pg.add_style_tag(content=MUTATE_CSS[mutate])
    if inject_404:
        # 自证用：一个没人认识的资源 404，白名单必须把它判红。
        # 只用 fetch 不够 —— 404 是**正常响应**，浏览器不会往 console 里写 error（实测 0 条，
        # 白名单看着「干净」）。所以这里同时做两件事：① <img> 真去请求一次（真 404 时浏览器
        # 会自己记一条 "Failed to load resource"）；② 显式 console.error 一条**不带
        # /laoyou-api/** 的错误，保证即使 dev server 把未知路径回成 index.html（200）也能判红。
        pg.evaluate(
            """async () => {
              let status = 0;
              try {
                const r = await fetch('/__not_exist__.png', { cache: 'no-store' });
                status = r.status;
              } catch (e) {
                status = -1;
              }
              const img = new Image();
              img.src = '/__not_exist__.png?' + Date.now();
              document.body.appendChild(img);
              console.error('iOS 探针自证：/__not_exist__.png 状态 ' + status);
              return status;
            }"""
        )
        pg.wait_for_timeout(1200)
    res["hud"] = pg.evaluate(MEASURE)
    pg.screenshot(path=shot_path("hud", tag, default_shot))

    # 设置
    js_click(pg, '[data-prefs]')
    pg.wait_for_timeout(500)
    res["prefs"] = pg.evaluate(MEASURE)
    pg.screenshot(path=shot_path("prefs", tag, default_shot))
    js_click(pg, '[data-prefs-close]')
    pg.wait_for_timeout(300)

    # 店铺 / 配方（批 MB11′）：整页滚动扫完，按去重后的条目计数
    res["shop"] = scan_panel(pg, "shop", shot_path("shop", tag, default_shot))
    close_panel(pg)
    res["recipe"] = scan_panel(pg, "recipe", shot_path("recipe", tag, default_shot))
    close_panel(pg)

    # 打烊单：合成状态（真跑一天在 WebKit 里太慢，这里只要版面）
    pg.evaluate(
        """() => {
          const s = window.__laoyou.state;
          s.dayReport = Object.assign({}, s.dayReport || {}, {
            day: s.day, revenue: 30432, bowls: 120, lost: 18, cash: 30551,
            items: [], notes: [], extras: [], hookLine: '', mainSlot: '',
            why: [], money: { change: 120 }, hint: '现金变化含熟客回礼与事件，不总等于营业额减料钱',
          });
          window.__laoyou.refresh();
        }"""
    )
    pg.wait_for_timeout(600)
    res["dayreport"] = pg.evaluate(MEASURE)
    pg.screenshot(path=shot_path("dayreport", tag, default_shot))
    if trace_dir:
        trace_file = os.path.join(trace_dir, f"trace-{tag}.zip")
        ctx.tracing.stop(path=trace_file)
        res["trace"] = {"path": trace_file, "bytes": os.path.getsize(trace_file) if os.path.exists(trace_file) else 0}
    ctx.close()

    # ---- 降级路径：prefers-reduced-motion ----
    ctx2, pg2 = page_for(True)
    pg2.on("console", lambda m: console_errs.append(console_row(m)) if m.type == "error" else None)
    open_app(pg2)
    res["reduced"] = pg2.evaluate(MEASURE)
    pg2.screenshot(path=shot_path("reduced", tag, default_shot))
    ctx2.close()

    # ---- 判据 ----
    for key in ("hud", "prefs", "dayreport", "reduced"):
        d = res[key]
        bad = tap_fail(d["taps"])
        judge(f"tap_floor[{key}]", not bad, f"{len(d['taps'])} 枚 · 不达标 {len(bad)}" +
              (f" · 例 {bad[0]}" if bad else ""))

    # 面板两屏：长页滚到底扫完再判
    for key in ("shop", "recipe"):
        d = res[key]
        bad = tap_fail(d["taps"])
        scan = f"滚 {d['steps']} 步 · 到底 {d['atBottom']} · 打开 {d['opened']}"
        judge(f"tap_floor[{key}]", bool(d["opened"]) and not bad,
              f"{len(d['taps'])} 枚 · 不达标 {len(bad)} · {scan}" +
              (f" · 例 {bad[0]}" if bad else ""))

    for key in ("hud", "reduced"):
        p = res[key]["pill"]
        ok = bool(p) and p["overflow"] <= 0 and p["h"] >= 40
        judge(f"pill_two_lines[{key}]", ok, f"{p}" if p else "没有胶囊")
        b = res[key]["bar"]
        if b:
            judge(f"bar_no_overflow[{key}]", b["scrollH"] <= b["clientH"] + 1,
                  f"scroll {b['scrollH']} / client {b['clientH']} · overflow-y {b['overflowY']}")

    f = res["dayreport"]["foot"]
    # 批 MB67′（P1272）：旧判据要 overlapCS>0 && overlapSB>0（现金/门路/按钮同一横行），
    # 对 MB52′ 窄屏两行网格（现金/门路竖叠同列、按钮跨两行）过期 → 按现几何重立：
    # 读 noWrap（两种排法之一 + 按钮同行 + 不压左块 + 纵向跨住左块 + 不出脚框），同样抓「掉行」。
    judge("dayfoot_one_line", bool(f) and bool(f.get("noWrap")) and bool(f.get("oneLine")),
          f"{f}" if f else "打烊单三件没找齐")

    a = res["hud"]["anim"]
    judge("anim_fallback", a["animationTimeline"] or a["dvh"],
          f"animation-timeline={a['animationTimeline']} · dvh={a['dvh']} · env(safe-area)={a['safeArea']}")

    # console（批 MB12′）：具名白名单以外的错误一律判红
    allowed, red = console_split(console_errs)
    judge("console_clean", not red,
          f"白名单 {len(allowed)} 条 · 判红 {len(red)} 条" + (f" · 例 {red[0]}" if red else "") +
          ("" if allowed else " · 白名单一次没命中（正常：本地没接后端时接口 404 才会命中）"))

    return {"res": res, "verdicts": verdicts, "console": console_errs,
            "console_allowed": allowed, "console_red": red, "fails": fails}


def main():
    global URL, OUT
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4248/")
    ap.add_argument("--out-dir", default=None, help="证据目录（默认 mb10-2026-12-07/ios_probe）")
    ap.add_argument("--viewport", default=None,
                    help="视口，可多档用逗号分隔（如 `320x640,667x375`）；默认 393x852")
    ap.add_argument("--trace", default=None, help="给主视口落 Playwright trace 的目录（trace-<tag>.zip）")
    ap.add_argument("--inject-404", action="store_true", dest="inject_404",
                    help="自证：页面里 fetch 一个不存在的资源，console_clean 必须因此判红")
    ap.add_argument("--mutate", default=None, choices=sorted(MUTATE_CSS),
                    help="消融自证：注入坏布局让 dayfoot_one_line 必红（只证判别力，不该见绿）")
    args = ap.parse_args()
    URL = args.url
    if args.out_dir:
        OUT = args.out_dir if os.path.isabs(args.out_dir) else os.path.join(ROOT, args.out_dir)
    os.makedirs(OUT, exist_ok=True)
    viewports = parse_viewports(args.viewport)
    trace_dir = None
    if args.trace:
        trace_dir = args.trace if os.path.isabs(args.trace) else os.path.join(ROOT, args.trace)

    res = {"url": URL, "viewports": {}, "verdicts": {}, "console": [], "console_allowed": [],
           "console_red": [], "flags": {"inject404": bool(args.inject_404), "trace": trace_dir,
                                        "mutate": args.mutate}}
    fails = []

    with sync_playwright() as pw:
        browser = pw.webkit.launch()
        for i, (w, h) in enumerate(viewports):
            tag = vp_tag(w, h)
            primary = i == 0
            # 截图命名看「是不是默认视口」（单跑 320 档时别顶 393 的名字）；
            # 判据名与顶层摊平看「是不是第一个」（老探针读顶层键）。
            default_shot = (w, h) == tuple(DEFAULT_VIEWPORTS[0])
            print(f"\n== {tag}{'（默认/主视口）' if primary else ''} ==")
            r = run_viewport(browser, w, h, default_shot, trace_dir=trace_dir, inject_404=args.inject_404,
                             mutate=args.mutate)
            res["viewports"][tag] = {**r["res"], "verdicts": r["verdicts"],
                                     "console": r["console"], "console_red": r["console_red"],
                                     "console_allowed": r["console_allowed"]}
            if primary:
                # 老探针（mb11b_probe.py）读顶层键与不带后缀的判据名 —— 保持兼容
                for k, v in r["res"].items():
                    res[k] = v
            for name, v in r["verdicts"].items():
                key = name if primary else f"{name}@{tag}"
                res["verdicts"][key] = v
                if not v["ok"]:
                    fails.append(key)
            res["console"] += r["console"]
            res["console_allowed"] += r["console_allowed"]
            res["console_red"] += r["console_red"]
        browser.close()

    total = len(res["verdicts"])
    ua = (res.get("hud") or {}).get("ua", "")[:60]
    print(f"\n{total - len(fails)}/{total} true · 视口 {','.join(vp_tag(w, h) for w, h in viewports)} · UA={ua}")
    io.open(os.path.join(OUT, "ios_probe.json"), "w", encoding="utf-8").write(
        json.dumps(res, ensure_ascii=False, indent=1))
    print("→", os.path.join(OUT, "ios_probe.json"))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
