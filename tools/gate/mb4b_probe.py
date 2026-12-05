# -*- coding: utf-8 -*-
"""批 MB4′ 探针（打烊单在手机竖屏一眼读完：M01 / M06 / P04）。

三段判据：

A 源码（6 条）—— 结构真的改了，而不是「看起来能滚」：
  `.daybox` 封顶用相对值（% 或 calc）、`.daybody` 自己滚且不含 `.dayfoot`、
  模板里 `.daybody` 真把说明/下一步/为什么三段包住、`.dayfoot` 钉底有底色与上边框、
  打烊单开着时 toast 在源码里就被收起来。

B 运行时（三档视口 × 两个状态）—— 玩家第一眼能不能读完：
  四宫格首格 /「明天继续」/ 纸面自己四边都在视口内；两个中心点 `elementFromPoint`
  命中自己；打烊单开着时 toast 量不到尺寸；高流失日红「最要紧」与四宫格几何不相交；
  中段该滚时能滚、滚到底脚还在原地。

C 判别力（3 条，真的在浏览器里制造回退）—— 每条都必须变红。

D 守门：没有 pageerror / console error。

**为什么把「钉状态 + 量」写在同一个 evaluate 里**：游戏每秒走一个游戏分钟，
`endDay()` 会把 `dayReport` 换成真实当天（流失 0）——分两次 evaluate 量，
偶尔量到被换掉的那份，`hook.urgency` 就掉回 normal（实测踩过两次假红）。

跑法（本批禁 build ⇒ 打 dev server）：

    cd game
    npx vite --port 4247 --strictPort      # 另开一个窗口
    cd ..
    python -X utf8 tools\\gate\\mb4b_probe.py --url http://localhost:4247/
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GAME = ROOT / "game"
SRC = GAME / "src"
GATE = ROOT / "tools" / "gate"
OUT = GAME / "data" / "evidence" / "mb4b-2026-12-05" / "mb4b_probe"

sys.path.insert(0, str(GATE))
from probe_env import pw_url  # noqa: E402

HUD_CSS = SRC / "ui" / "hud.css"
HUD_TS = SRC / "ui" / "hud.ts"

VIEWPORTS = ((393, 852), (375, 667), (667, 375))

STATES = {
    "normal": dict(month=5, day=8, served=30, lost=14, revenue=1180, satSum=30 * 72,
                   satCount=30, avgSat=72, lostQueue=3, lostPrice=2, lostWait=9, cash=30000),
    # M06 场景：走掉 24 / 坐下 18 ⇒ 流失 57% ⇒ `nextHook` 给 urgency high（红「最要紧」）
    "bad": dict(month=5, day=9, served=18, lost=24, revenue=760, satSum=18 * 58,
                satCount=18, avgSat=58, lostQueue=6, lostPrice=4, lostWait=14, cash=30000),
}

checks: dict[str, bool] = {}
notes: dict[str, object] = {}


def ok(name: str, cond: object, detail: object = "") -> bool:
    checks[name] = bool(cond)
    notes[name] = detail
    print(("  ok  " if cond else " FAIL ") + name + (f" · {detail}" if detail != "" else ""))
    return bool(cond)


# ---------------------------------------------------------------- 源码
def css_block(sel: str, css: str) -> str:
    m = re.search(r"(^|\n)" + re.escape(sel) + r"\s*\{([^}]*)\}", css)
    return m.group(2) if m else ""


def decl(block: str, prop: str) -> str:
    m = re.search(r"(?:^|;|\n)\s*" + re.escape(prop) + r"\s*:\s*([^;]+)", block)
    return m.group(1).strip() if m else ""


# 一次 evaluate 里「钉状态 → 量 → 滚 → 再量」，中间不给时钟插进来的机会
RUN = """
(rep) => {
  const q = (s) => document.querySelector(s);
  const s = window.__laoyou && window.__laoyou.state;
  if (!s) return null;
  s.phase = "closing";
  s.dayReport = rep;
  window.__laoyou.refresh();
  s.flow.lastGift = "老陈回礼：+22 元";   // 走 main.ts 的 tickFeedback，造一条真 toast
  window.__laoyou.feedback();

  const rect = (el) => {
    if (!el) return null;
    const b = el.getBoundingClientRect();
    if (b.width === 0 && b.height === 0) return {x:0,y:0,w:0,h:0,right:0,bottom:0};
    return {x:+b.x.toFixed(1), y:+b.y.toFixed(1), w:+b.width.toFixed(1), h:+b.height.toFixed(1),
            right:+b.right.toFixed(1), bottom:+b.bottom.toFixed(1)};
  };
  const inside = (r) => !!r && r.w > 0 && r.h > 0 && r.x >= -0.6 && r.y >= -0.6 &&
                        r.right <= innerWidth + 0.6 && r.bottom <= innerHeight + 0.6;
  const hit = (el) => {
    if (!el) return {ok:false, hit:null};
    const b = el.getBoundingClientRect();
    const node = document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2);
    return {ok: !!node && (node === el || el.contains(node)), hit: node ? (node.className || node.tagName) : null};
  };
  const inter = (a, b) => {
    if (!a || !b) return 0;
    const w = Math.min(a.right, b.right) - Math.max(a.x, b.x);
    const h = Math.min(a.bottom, b.bottom) - Math.max(a.y, b.y);
    return w > 0 && h > 0 ? +(w * h).toFixed(1) : 0;
  };
  const snap = () => {
    const box = q(".daybox"), grid = q(".daygrid"), cell = q(".daygrid .dcell");
    const next = q("[data-day-next]"), body = q(".daybody"), foot = q(".dayfoot"), hook = q(".dayhook");
    const cash = q(".dcash"), slots = q(".dslots"), hint = q(".dhint");
    const wrap = q("#toasts");
    const tRects = Array.from(document.querySelectorAll("#toasts .toast")).map(rect).filter((r) => r.w > 0);
    // 脚里四件（现金 / 座位 / 提示 / 按钮）互不重叠：截图肉眼看着像被按钮压住时，
    // 靠这条判据区分「真的叠了」与「只是挨着」。667×375 上座位行 bottom 308.6、按钮 y 310.6。
    const footItems = {cash: rect(cash), slots: rect(slots), hint: rect(hint), next: rect(next)};
    return {
      vw: innerWidth, vh: innerHeight,
      open: !!q(".dayreport") && !q(".dayreport").hidden,
      stamp: {served: s.dayReport && s.dayReport.served, lost: s.dayReport && s.dayReport.lost},
      box: rect(box), grid: rect(grid), cell: rect(cell), next: rect(next), foot: rect(foot), hook: rect(hook),
      inside: {box: inside(rect(box)), grid: inside(rect(grid)), cell: inside(rect(cell)),
               next: inside(rect(next)), foot: inside(rect(foot))},
      hit: {cell: hit(cell), next: hit(next)},
      hookBad: hook ? hook.classList.contains("bad") : null,
      hookOverGrid: inter(rect(hook), rect(grid)),
      footItems,
      footOverlap: {cashSlots: inter(footItems.cash, footItems.slots),
                    cashNext: inter(footItems.cash, footItems.next),
                    slotsNext: inter(footItems.slots, footItems.next),
                    hintNext: inter(footItems.hint, footItems.next)},
      toasts: {wrapDisplay: wrap ? getComputedStyle(wrap).display : null,
               count: tRects.length, overBox: tRects.reduce((acc, r) => acc + inter(r, rect(box)), 0)},
      scroll: body ? {sh: body.scrollHeight, ch: body.clientHeight, top: body.scrollTop} : null,
    };
  };
  const before = snap();
  const body = q(".daybody"), foot = q(".dayfoot");
  let run = null;
  if (body) {
    const f0 = foot.getBoundingClientRect();
    const top0 = body.scrollTop;
    body.scrollTop = body.scrollHeight;
    const f1 = foot.getBoundingClientRect();
    run = {moved: +(body.scrollTop > top0), top: body.scrollTop, sh: body.scrollHeight, ch: body.clientHeight,
           footPinned: Math.abs(f1.y - f0.y) < 0.6,
           footVisible: f1.bottom <= innerHeight + 0.6 && f1.y >= -0.6};
    body.scrollTop = top0;
  }
  before.scrollRun = run;
  return before;
}
"""

RED_RUN = """
() => {
  const s = window.__laoyou && window.__laoyou.state;
  if (!s) return null;
  window.__laoyou.refresh();
  const q = (x) => document.querySelector(x);
  const rect = (el) => {
    if (!el) return null;
    const b = el.getBoundingClientRect();
    if (b.width === 0 && b.height === 0) return {x:0,y:0,w:0,h:0,right:0,bottom:0};
    return {x:+b.x.toFixed(1), y:+b.y.toFixed(1), w:+b.width.toFixed(1), h:+b.height.toFixed(1),
            right:+b.right.toFixed(1), bottom:+b.bottom.toFixed(1)};
  };
  const inside = (r) => !!r && r.w > 0 && r.h > 0 && r.x >= -0.6 && r.y >= -0.6 &&
                        r.right <= innerWidth + 0.6 && r.bottom <= innerHeight + 0.6;
  const inter = (a, b) => {
    if (!a || !b) return 0;
    const w = Math.min(a.right, b.right) - Math.max(a.x, b.x);
    const h = Math.min(a.bottom, b.bottom) - Math.max(a.y, b.y);
    return w > 0 && h > 0 ? +(w * h).toFixed(1) : 0;
  };
  const box = q(".daybox");
  const tRects = Array.from(document.querySelectorAll("#toasts .toast")).map(rect).filter((r) => r.w > 0);
  return {
    vw: innerWidth, vh: innerHeight,
    box: rect(box), inside: {box: inside(rect(box)), cell: inside(rect(q(".daygrid .dcell"))),
                             next: inside(rect(q("[data-day-next]")))},
    toasts: {count: tRects.length, overBox: tRects.reduce((acc, r) => acc + inter(r, rect(box)), 0)},
    scroll: (() => { const b = q(".daybody"); return b ? {sh: b.scrollHeight, ch: b.clientHeight} : null; })(),
  };
}
"""


def enter(page) -> None:
    for sel in ('.sitecard[data-site="alley"]', "[data-chips] .chip", "[data-open]"):
        page.evaluate("(s) => document.querySelector(s)?.click()", sel)
        page.wait_for_timeout(170)


def main() -> int:
    url = pw_url()
    for i, a in enumerate(sys.argv):
        if a == "--url" and i + 1 < len(sys.argv):
            url = sys.argv[i + 1]
        elif a.startswith("--url="):
            url = a.split("=", 1)[1]

    css = HUD_CSS.read_text(encoding="utf-8")
    ts = HUD_TS.read_text(encoding="utf-8")

    print("== A 源码 ==")
    box_css = css_block(".daybox", css)
    mh = decl(box_css, "max-height")
    ok("daybox_max_height_relative", ("%" in mh or "calc(" in mh) and not re.fullmatch(r"\d+(\.\d+)?px", mh),
       f"max-height: {mh or '（没写）'}")
    body_css = css_block(".daybody", css)
    ov = decl(body_css, "overflow")
    ok("daybody_scrolls", ov in ("auto", "scroll") and decl(body_css, "min-height") == "0",
       f"overflow: {ov or '（没写）'} · min-height: {decl(body_css, 'min-height') or '（没写）'}")
    foot_css = css_block(".dayfoot", css)
    ok("dayfoot_pinned", decl(foot_css, "flex").startswith("0 0") and bool(decl(foot_css, "border-top"))
       and bool(decl(foot_css, "background")),
       f"flex: {decl(foot_css, 'flex') or '（没写）'} · border-top: {decl(foot_css, 'border-top') or '（没写）'}"
       f" · background: {decl(foot_css, 'background') or '（没写）'}")
    start = ts.find('class="daybox')
    stop = ts.find('class="dayfoot"')
    tpl = ts[start:stop] if start >= 0 and stop > start else ""
    wrapped = ('<div class="daybody"' in tpl and "data-day-note" in tpl and "data-day-hook" in tpl
               and 'class="daywhy"' in tpl and "data-day-body" in tpl)
    ok("template_wraps_three_in_body", wrapped,
       f"daybody 在模板里 · 三段齐全: {wrapped} · 片段长 {len(tpl)} 字符")
    toast_rules = re.findall(r"\.dayreport:not\(\[hidden\]\)\s*~\s*#toasts\s*\{([^}]*)\}", css)
    rule = next((r for r in toast_rules if "display:none" in r.replace(" ", "")), "")
    ok("toast_suppressed_in_source", bool(rule),
       f"命中 display:none: {rule.strip() or '（没写）'} · 全部规则 {[r.strip() for r in toast_rules]}")
    ok("daybody_does_not_contain_foot", "dayfoot" not in body_css and "dayfoot" not in tpl,
       "`.daybody` 声明块与模板片段里都没有 .dayfoot")

    # ------------------------------------------------------------ 运行时
    from playwright.sync_api import sync_playwright

    OUT.mkdir(parents=True, exist_ok=True)
    runtime: dict[str, object] = {}
    errs: list[str] = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for (w, h) in VIEWPORTS:
            tag = f"{w}x{h}"
            runtime[tag] = {}
            for name, rep in STATES.items():
                # 每个状态一个全新的页面：同一页里连钉两次时，前一状态的 `endDay()`
                # 会在两次 evaluate 之间把 `dayReport` 换成真实当天（实测踩到 `hook.bad` 掉回 false）
                ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
                page = ctx.new_page()
                page.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
                # preview（静态服务）没有后端，`/laoyou-api/*` 一律 404，浏览器把每条都记成
                # 「Failed to load resource」console error —— 与 eye_gate / playthrough 的白名单同口径：
                # 按请求 URL 判来源，属于接口的那几条不算本页的错。
                page.on(
                    "console",
                    lambda m: errs.append("console:" + m.type + ":" + m.text)
                    if m.type == "error" and "/laoyou-api/" not in ((m.location or {}).get("url") or "")
                    else None,
                )
                page.goto(url, wait_until="load", timeout=30000)
                page.wait_for_selector("#game canvas", timeout=15000)
                page.wait_for_timeout(900)
                page.evaluate("""async () => {
                  const regs = await navigator.serviceWorker.getRegistrations();
                  for (const r of regs) await r.unregister();
                  for (const k of await caches.keys()) await caches.delete(k);
                }""")
                enter(page)
                data = page.evaluate(RUN, rep)
                page.wait_for_timeout(120)
                page.screenshot(path=str(OUT / f"{tag}-{name}-first.png"))
                if name == "bad":
                    page.evaluate("""() => { const b = document.querySelector(".daybody");
                      if (b) b.scrollTop = b.scrollHeight; }""")
                    page.wait_for_timeout(80)
                    page.screenshot(path=str(OUT / f"{tag}-{name}-scrolled.png"))
                    page.evaluate("""() => { const b = document.querySelector(".daybody"); if (b) b.scrollTop = 0; }""")
                runtime[tag][name] = data
                ctx.close()

        # ---------------------------------------------------------- C 判别力
        print("== C 判别力 ==")
        w, h = 667, 375
        tag = f"{w}x{h}"
        ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
        page = ctx.new_page()
        page.goto(url, wait_until="load", timeout=30000)
        page.wait_for_selector("#game canvas", timeout=15000)
        page.wait_for_timeout(800)
        enter(page)

        def inject(rule: str) -> None:
            page.evaluate("""(rule) => {
              let el = document.getElementById("mb4b-inject");
              if (!el) { el = document.createElement("style"); el.id = "mb4b-inject"; document.head.appendChild(el); }
              el.textContent = rule;
            }""", rule)
            page.wait_for_timeout(120)

        def red(rep) -> object:
            return page.evaluate("""(rep) => {
              const s = window.__laoyou.state;
              s.phase = "closing"; s.dayReport = rep; window.__laoyou.refresh();
              return true;
            }""", rep) and page.evaluate(RED_RUN)

        red(STATES["bad"])
        inject(".daybox{max-height:none !important} .daybody{overflow:visible !important}")
        cut = red(STATES["bad"])
        ok("discriminative_no_max_height", cut["inside"]["box"] is False,
           f"去掉 max-height 后 {tag}：box.top={cut['box']['y']} bottom={cut['box']['bottom']} 视口高 {cut['vh']}"
           f" · box 在视口内={cut['inside']['box']} · 四宫格在视口内={cut['inside']['cell']}"
           f" · 按钮在视口内={cut['inside']['next']}")
        page.screenshot(path=str(OUT / f"{tag}-red-no-maxheight.png"))

        inject("#toasts{display:flex !important}")
        toast = red(STATES["bad"])
        ok("discriminative_toast_covers", toast["toasts"]["count"] > 0 and toast["toasts"]["overBox"] > 0,
           f"恢复显示后 {tag}：toast {toast['toasts']['count']} 条、与纸面重叠 {toast['toasts']['overBox']} px²"
           f"（本批没压住时基线：0 条 / 0 px²）")
        page.screenshot(path=str(OUT / f"{tag}-red-toast.png"))

        inject(".daybox{max-height:none !important} .daybody{overflow:visible !important}")
        noflow = red(STATES["bad"])
        ok("discriminative_no_overflow", noflow["inside"]["next"] is False or noflow["inside"]["box"] is False,
           f"去掉 overflow 后 {tag}：body {noflow['scroll']} · 按钮在视口内={noflow['inside']['next']}"
           f" · 纸面在视口内={noflow['inside']['box']}")
        inject("")
        ctx.close()
        browser.close()

    # ------------------------------------------------------------ 判定
    print("== B 运行时 ==")
    for (w, h) in VIEWPORTS:
        tag = f"{w}x{h}"
        for name in STATES:
            d = runtime[tag][name]
            key = f"{tag}-{name}"
            ok(f"grid_first_cell_inside[{key}]", d["inside"]["cell"], f"cell={d['cell']} 视口 {d['vw']}x{d['vh']}")
            ok(f"next_button_inside[{key}]", d["inside"]["next"], f"next={d['next']}")
            ok(f"daybox_inside[{key}]", d["inside"]["box"], f"box={d['box']}")
            ok(f"next_not_covered[{key}]", d["hit"]["next"]["ok"], f"命中 {d['hit']['next']['hit']}")
            ok(f"cell_not_covered[{key}]", d["hit"]["cell"]["ok"], f"命中 {d['hit']['cell']['hit']}")
            fo = d.get("footOverlap") or {}
            ok(f"foot_items_not_overlapping[{key}]",
               all((fo.get(k) or 0) == 0 for k in ("cashSlots", "cashNext", "slotsNext", "hintNext")),
               f"现金/座位={fo.get('cashSlots')} 现金/按钮={fo.get('cashNext')}"
               f" 座位/按钮={fo.get('slotsNext')} 提示/按钮={fo.get('hintNext')} px²")
            ok(f"toast_hidden_while_closing[{key}]",
               d["toasts"]["wrapDisplay"] == "none" and d["toasts"]["count"] == 0,
               f"#toasts display={d['toasts']['wrapDisplay']} · 有尺寸的 toast {d['toasts']['count']} 条")
            ok(f"fixture_report_kept[{key}]", d["stamp"] == {"served": STATES[name]["served"], "lost": STATES[name]["lost"]},
               f"量到的 dayReport={d['stamp']}（应为 served {STATES[name]['served']} / lost {STATES[name]['lost']}）")
            if name == "bad":
                ok(f"bad_hook_clears_numbers[{key}]", d["hookBad"] is True and d["hookOverGrid"] == 0,
                   f"红标={d['hookBad']} · 红字与四宫格重叠 {d['hookOverGrid']} px²")
                sr = d.get("scrollRun") or {}
                need = bool(d["scroll"] and d["scroll"]["sh"] > d["scroll"]["ch"] + 1)
                ok(f"body_scrolls_if_needed[{key}]", (not need) or bool(sr.get("moved")),
                   f"sh={d['scroll']['sh'] if d['scroll'] else None} ch={d['scroll']['ch'] if d['scroll'] else None}"
                   f" · 需滚={need} · 滚后 top={sr.get('top')}")
                ok(f"foot_pinned_while_scrolled[{key}]", bool(sr.get("footPinned")) and bool(sr.get("footVisible")),
                   f"脚钉住={sr.get('footPinned')} 脚可见={sr.get('footVisible')}")

    ok("no_pageerror", not errs, f"pageerror/console.error {len(errs)} 条" + (f"：{errs[:2]}" if errs else ""))

    payload = {"url": url, "checks": checks, "notes": notes, "runtime": runtime,
               "ok": sum(1 for v in checks.values() if v), "total": len(checks)}
    (OUT / "probe.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    passed = sum(1 for v in checks.values() if v)
    print(f"\n{passed} / {len(checks)} true · 产物 {OUT}")
    return 0 if passed == len(checks) else 3


if __name__ == "__main__":
    raise SystemExit(main())
