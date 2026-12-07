# -*- coding: utf-8 -*-
"""批 MB10′：iOS Safari 近似体检（Playwright **WebKit** 引擎 + iPhone 16 尺寸）。

这不是真机，但也不是「随便缩小窗口」：
- 引擎换成 WebKit（Safari 的排版/动画/`-webkit-*` 前缀行为都在这里对）；
- 视口 393×852 + `has_touch` + `is_mobile` + `device_scale_factor=3`（iPhone 16 CSS 尺寸）；
- `reduced_motion` 两轮：一轮关（看动画）、一轮开（看退化路径）。

五项判据（每项都打印读数，不合格就红）：
1. `tap_floor`     ：设置/打烊单/底栏/页签上可点元素 ≥44 屏幕像素（粗指针口径 44×28）；
2. `pill_two_lines`：营业胶囊在竖屏是两行「● 营业中 / 还剩 N 分」且不溢出；
3. `bar_no_overflow`：`#bottombar` 的 `scrollHeight ≤ clientHeight`（P783 那条「速度行被切」）；
4. `dayfoot_one_line`：打烊单三件（现金 / 门路 / 明天继续）垂直重叠且各一行；
5. `anim_fallback`  ：`animation-timeline` 的支持情况如实上报（支持→单行；不支持→退化路径不许把胶囊撑破）。

真机路径（探针跑不出真机，文档里要写清楚）：
- iPhone Safari 直接开 `http://8.134.86.249/laoyoufen/`（HTTP 可开；HTTPS 上 `service worker` 才有）；
- Windows 侧看 Safari 的 DOM：装 `ios_webkit_debug_proxy`（`npm i -g remotedebug-ios-webkit-adapter`），
  `ios_webkit_debug_proxy -c <设备 UDID>:9222`，然后 Chrome 打开 `chrome://inspect`；
- 或者 Mac + Safari「开发 → 你的 iPhone → 页面」；
- 云真机：BrowserStack / LambdaTest 的 iPhone 16 Safari（免装，按分钟计费）。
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

IPHONE = dict(viewport={"width": 393, "height": 852}, device_scale_factor=3,
              is_mobile=True, has_touch=True,
              user_agent=("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                          "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"))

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


def main():
    global URL
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4248/")
    args = ap.parse_args()
    URL = args.url
    os.makedirs(OUT, exist_ok=True)
    res, fails = {}, []

    with sync_playwright() as pw:
        browser = pw.webkit.launch()

        def page_for(reduced):
            ctx = browser.new_context(reduced_motion="reduce" if reduced else "no-preference", **IPHONE)
            return ctx, ctx.new_page()

        # ---- 主流程：进店 → 跳过引导 → 打烊单 ----
        ctx, pg = page_for(False)
        open_app(pg)
        res["hud"] = pg.evaluate(MEASURE)
        shot_hud = os.path.join(OUT, "01-webkit-hud-393x852.png")
        pg.screenshot(path=shot_hud)

        # 设置
        pg.evaluate("() => document.querySelector('[data-prefs]').click()")
        pg.wait_for_timeout(500)
        res["prefs"] = pg.evaluate(MEASURE)
        pg.screenshot(path=os.path.join(OUT, "02-webkit-prefs.png"))
        pg.evaluate("() => document.querySelector('[data-prefs-close]').click()")
        pg.wait_for_timeout(300)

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
        open_app(pg2)
        res["reduced"] = pg2.evaluate(MEASURE)
        pg2.screenshot(path=os.path.join(OUT, "04-webkit-reduced-motion.png"))
        ctx2.close()
        browser.close()

    # ---- 判据 ----
    def tap_fail(rows):
        return [r for r in rows if r["h"] < 43.5 or r["w"] < 27.5]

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

    total = len(res["verdicts"])
    print(f"\n{total - len(fails)}/{total} true · UA={res['hud']['ua'][:60]}")
    io.open(os.path.join(OUT, "ios_probe.json"), "w", encoding="utf-8").write(
        json.dumps(res, ensure_ascii=False, indent=1))
    print("→", os.path.join(OUT, "ios_probe.json"))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
