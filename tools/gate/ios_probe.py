# -*- coding: utf-8 -*-
"""iOS Safari 近似体检（Playwright **WebKit** 引擎 + iPhone 16 尺寸）。

这不是真机，但也不是「随便缩小窗口」：
- 引擎换成 WebKit（Safari 的排版/动画/`-webkit-*` 前缀行为都在这里对）；
- 视口 393×852 + `has_touch` + `is_mobile` + `device_scale_factor=3`（iPhone 16 CSS 尺寸）；
- `reduced_motion` 两轮：一轮关（看动画）、一轮开（看退化路径）。

六项判据（每项都打印读数，不合格就红）：
1. `tap_floor[hud|prefs|dayreport|reduced]`：当前屏能看见的可点元素 ≥44 屏幕像素（粗指针口径 44×28）；
2. `pill_two_lines`：营业胶囊在竖屏是两行「● 营业中 / 还剩 N 分」且不溢出；
3. `bar_no_overflow`：`#bottombar` 的 `scrollHeight ≤ clientHeight`（P783 那条「速度行被切」）；
4. `dayfoot_one_line`：打烊单三件（现金 / 门路 / 明天继续）垂直重叠且各一行；
5. `anim_fallback`：`animation-timeline` 的支持情况如实上报（支持→单行；不支持→退化路径不许把胶囊撑破）；
6. `tap_floor[shop|recipe]`（批 MB11′ 加的）：**店铺**与**配方面板**整页滚到底扫一遍，
   按去重后的 `(cls, act, w, h, text)` 计数，同样按 44×28 判 —— 这两屏是长页，
   只在首屏量会漏掉「滚下去才出现的按钮」（`.pickbtn` 就是那种从来没人设计过尺寸的）。

**滚动扫页的三条纪律**（写在这里，别再犯）：
- 步数有上限（`SCROLL_MAX_STEPS`），到上限就停并如实报 `steps`/`atBottom`，不无限滚；
- 面板内点击**一律走 `el.click()`**：WebKit 上长页 + `position: fixed` 的 dock/引导层会把
  Playwright 的命中测试卡到超时（Chromium 那套真点击在这里不可用）；
- 去重键含尺寸：同一枚按钮滚两次量到的高度必须一致，不一致说明它被压扁了（那是另一种病）。

真机路径（探针跑不出真机，文档里要写清楚）：
- iPhone Safari 直接开 `http://8.134.86.249/laoyoufen/`（HTTP 可开；HTTPS 上 `service worker` 才有）；
- Windows 侧看 Safari 的 DOM：装 `ios_webkit_debug_proxy`（`npm i -g remotedebug-ios-webkit-adapter`），
  `ios_webkit_debug_proxy -c <设备 UDID>:9222`，然后 Chrome 打开 `chrome://inspect`；
- 或者 Mac + Safari「开发 → 你的 iPhone → 页面」；
- 云真机：BrowserStack / LambdaTest 的 iPhone 16 Safari（免装，按分钟计费）。

用法：
    python -X utf8 tools/gate/ios_probe.py --url http://localhost:4247/
    python -X utf8 tools/gate/ios_probe.py --url http://localhost:4246/ --out-dir game/data/evidence/mb11b-2026-12-07/ios_probe
"""
import argparse
import io
import json
import os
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

# 粗指针口径（批 MB11′ 起从 `tap_floor.py` 取，不再在这里写第二份）：
# 高 44、宽 28（比 WCAG 2.5.8 的 24×24 严；44 是 Apple HIG 的胖手指地板）
FLOOR_TOUCH = TOUCH_FLOOR
TOL = 0.5
# 滚动扫页上限：一屏 852 高、面板正文约 700，10 步足够滚完 5 屏；再多就是死循环
SCROLL_MAX_STEPS = 40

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

  // 4) 打烊单三件
  const foot = document.querySelector('.dayfoot');
  if (foot) {
    const cash = foot.querySelector('.dcash'), slots = foot.querySelector('.dslots'), btn = foot.querySelector('[data-day-next]');
    if (cash && slots && btn) {
      const c = cash.getBoundingClientRect(), s = slots.getBoundingClientRect(), b = btn.getBoundingClientRect();
      const overlap = (a, b2) => Math.min(a.bottom, b2.bottom) - Math.max(a.top, b2.top);
      out.foot = {
        cash: box(cash), slots: box(slots), btn: box(btn),
        overlapCS: Math.round(overlap(c, s)*10)/10,
        overlapSB: Math.round(overlap(s, b)*10)/10,
        oneLine: [cash, slots, btn].every(el => el.scrollHeight <= el.clientHeight + 1),
        height: Math.round(foot.getBoundingClientRect().height*10)/10,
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
SCROLL_PANEL = r"""
() => {
  const body = document.querySelector('.modal:not([hidden]) .modalbody');
  if (!body) return null;
  const before = body.scrollTop;
  const step = Math.max(120, Math.round(body.clientHeight * 0.85));
  body.scrollTop = Math.min(body.scrollTop + step, body.scrollHeight);
  return { before: Math.round(before), top: Math.round(body.scrollTop),
           sh: body.scrollHeight, ch: body.clientHeight,
           atBottom: body.scrollTop + body.clientHeight >= body.scrollHeight - 2 };
}
"""


def console_row(msg):
    """控制台错误留成 {text, url} —— 白名单要按 url 判（`/laoyou-api/` 的 404 是没后端的正常现象）。"""
    try:
        loc = msg.location or {}
        url = loc.get("url", "") if isinstance(loc, dict) else str(loc)
    except Exception:  # noqa: BLE001 —— 旧版 Playwright 的 location 形状变过
        url = ""
    return {"text": msg.text, "url": url}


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


def scan_panel(pg, tab, shot_path):
    """打开面板 → 首屏截图 → 滚动扫完整页 → 去重后返回可点元素清单。"""
    if not js_click(pg, f'[data-tab="{tab}"]'):
        return {"taps": [], "steps": 0, "atBottom": False, "opened": False, "scroll": None, "firstScreen": 0}
    pg.wait_for_timeout(700)
    # 必须先把面板正文滚回顶部：切页签时 modalbody 的 scrollTop 会留在上一个页签的位置，
    # 不归零就会「从中间开始扫」，上面那几千像素等于没量过（MB11′ 踩过：recipe 从 5609 起扫）。
    pg.evaluate("() => { const b = document.querySelector('.modal:not([hidden]) .modalbody'); if (b) b.scrollTop = 0; }")
    pg.wait_for_timeout(250)
    opened = pg.evaluate("() => !!document.querySelector('.modal:not([hidden]) .modalbody')")
    pg.screenshot(path=shot_path)
    rows, steps, at_bottom, last, first = [], 0, False, None, 0
    for i in range(SCROLL_MAX_STEPS):
        rows += pg.evaluate(COLLECT_PANEL)
        steps = i + 1
        if i == 0:
            # 首屏（还没滚）时的去重条数：C3/C4 就是拿「滚动后 / 首屏」的倍数证明真的滚了
            first = len(dedupe(rows))
        info = pg.evaluate(SCROLL_PANEL)
        if info is None:
            at_bottom = True          # 短页：没有可滚容器，一次采集就够
            break
        last = info
        if info["atBottom"]:
            at_bottom = True
            rows += pg.evaluate(COLLECT_PANEL)   # 到底那一屏再收一遍
            break
        pg.wait_for_timeout(200)
    return {"taps": dedupe(rows), "steps": steps, "atBottom": at_bottom,
            "opened": opened, "scroll": last, "firstScreen": first}


def close_panel(pg):
    js_click(pg, '.modal:not([hidden]) [data-mclose]')
    pg.wait_for_timeout(300)


def main():
    global URL, OUT
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4248/")
    ap.add_argument("--out-dir", default=None, help="证据目录（默认 mb10-2026-12-07/ios_probe）")
    args = ap.parse_args()
    URL = args.url
    if args.out_dir:
        OUT = args.out_dir if os.path.isabs(args.out_dir) else os.path.join(ROOT, args.out_dir)
    os.makedirs(OUT, exist_ok=True)
    res, fails = {}, []

    with sync_playwright() as pw:
        browser = pw.webkit.launch()

        def page_for(reduced):
            ctx = browser.new_context(reduced_motion="reduce" if reduced else "no-preference", **IPHONE)
            return ctx, ctx.new_page()

        # ---- 主流程：进店 → 跳过引导 → 设置 → 店铺 → 配方 → 打烊单 ----
        ctx, pg = page_for(False)
        console_errs = []
        pg.on("console", lambda m: console_errs.append(console_row(m)) if m.type == "error" else None)
        open_app(pg)
        res["hud"] = pg.evaluate(MEASURE)
        shot_hud = os.path.join(OUT, "01-webkit-hud-393x852.png")
        pg.screenshot(path=shot_hud)

        # 设置
        js_click(pg, '[data-prefs]')
        pg.wait_for_timeout(500)
        res["prefs"] = pg.evaluate(MEASURE)
        pg.screenshot(path=os.path.join(OUT, "02-webkit-prefs.png"))
        js_click(pg, '[data-prefs-close]')
        pg.wait_for_timeout(300)

        # 店铺 / 配方（批 MB11′）：整页滚动扫完，按去重后的条目计数
        res["shop"] = scan_panel(pg, "shop", os.path.join(OUT, "05-webkit-shop.png"))
        close_panel(pg)
        res["recipe"] = scan_panel(pg, "recipe", os.path.join(OUT, "06-webkit-recipe.png"))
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
        pg.screenshot(path=os.path.join(OUT, "03-webkit-dayreport.png"))
        ctx.close()

        # ---- 降级路径：prefers-reduced-motion ----
        ctx2, pg2 = page_for(True)
        pg2.on("console", lambda m: console_errs.append(console_row(m)) if m.type == "error" else None)
        open_app(pg2)
        res["reduced"] = pg2.evaluate(MEASURE)
        pg2.screenshot(path=os.path.join(OUT, "04-webkit-reduced-motion.png"))
        ctx2.close()
        browser.close()

    # ---- 判据 ----
    def tap_fail(rows):
        hmin, wmin = FLOOR_TOUCH
        return [r for r in rows if r["h"] < hmin - TOL or r["w"] < wmin - TOL]

    def judge(tag, ok, note):
        (res.setdefault("verdicts", {}))[tag] = {"ok": bool(ok), "note": note}
        print(f"  {'✓' if ok else '✗'} {tag} · {note}")
        if not ok:
            fails.append(tag)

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
    judge("dayfoot_one_line", bool(f) and f["overlapCS"] > 0 and f["overlapSB"] > 0 and f["oneLine"],
          f"{f}" if f else "打烊单三件没找齐")

    a = res["hud"]["anim"]
    judge("anim_fallback", a["animationTimeline"] or a["dvh"],
          f"animation-timeline={a['animationTimeline']} · dvh={a['dvh']} · env(safe-area)={a['safeArea']}")

    res["console"] = console_errs
    total = len(res["verdicts"])
    print(f"\n{total - len(fails)}/{total} true · UA={res['hud']['ua'][:60]}")
    io.open(os.path.join(OUT, "ios_probe.json"), "w", encoding="utf-8").write(
        json.dumps(res, ensure_ascii=False, indent=1))
    print("→", os.path.join(OUT, "ios_probe.json"))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
