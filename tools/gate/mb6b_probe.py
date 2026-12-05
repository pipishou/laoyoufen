# -*- coding: utf-8 -*-
"""批 MB6′（次窗）探针：P753 店卡「还能往下」提示 + P756 窄屏焦点环被裁。

对着 **dev server** 跑（本批禁 `npm run build`，没有 dist）：

    cd fork27\\game
    npx vite --port 4247 --strictPort          # 另开一个窗口
    cd ..
    python -X utf8 tools\\gate\\mb6b_probe.py
    python -X utf8 tools\\gate\\mb6b_probe.py --url http://localhost:4246/   # 构建产物（P754）

口径三条：
1. **真实 Tab**，不许 `el.focus()` 冒充 —— 本机 Chromium 里程序化聚焦也命中
   `:focus-visible`，但位置不经过浏览器的「滚进视口」逻辑，量到的不是键盘那一圈
   （批 LB′ 的教训，`lb_probe` 有一条扫描器专门钉这件事）。
2. 环的外沿 = `max(outlineOffset + outlineWidth, box-shadow spread)`：本仓是两色环，
   `outline 3px + offset 2px` 外带 `box-shadow 0 0 0 2px var(--paper)` ⇒ 要 5px 空地。
3. 判据只看「落在裁切框内」：对每个 `overflow != visible` 的祖先按 **padding box** 算，
   另外单独判视口。
"""
import argparse
import json
import os
import pathlib
import re
import subprocess
import sys

from playwright.sync_api import Page, sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
GAME = ROOT / "game"
UI = GAME / "src" / "ui"
OUT = GAME / "data" / "evidence" / "mb6b-2026-12-05" / "mb6b_probe"
VIEWPORTS = [(393, 852), (375, 667), (320, 640)]
TOOLS = ROOT / "tools" / "gate"

# 判别力自证（P757 的口径）：每条注入都要留下「改前读数 ≠ 改后读数」，最后一条判据拿它兜底，
# 免得写出「注入了但读数没变」的假判别力。
RED_DELTAS: list[tuple[str, object, object]] = []

checks = []
notes = {}


def ok(name: str, cond: object, detail: object = "") -> bool:
    checks.append({"name": name, "ok": bool(cond), "detail": detail})
    notes[name] = detail
    print(("  ok  " if cond else " FAIL ") + name + (f" · {detail}" if detail != "" else ""))
    return bool(cond)


KILL_SW = """
(() => {
  try {
    if (navigator.serviceWorker) navigator.serviceWorker.getRegistrations().then((rs) => rs.forEach((r) => r.unregister()));
    if (window.caches) caches.keys().then((ks) => ks.forEach((k) => caches.delete(k)));
  } catch (e) {}
})();
"""

RING = """
(panelSel) => {
  const el = document.activeElement;
  const nm = (n) => {
    if (!n) return "?";
    const cls = (n.className || "").toString().trim().split(/\\s+/).filter(Boolean).slice(0, 2).join(".");
    const at = ["data-pref", "data-how", "data-tab", "data-site"].map((a) => (n.getAttribute && n.getAttribute(a) !== null ? `${a}=${n.getAttribute(a)}` : "")).filter(Boolean).join(" ");
    return n.tagName + (cls ? "." + cls : "") + (at ? "[" + at + "]" : "");
  };
  if (!el || el === document.body) return { tag: "BODY", none: true };
  const panel = panelSel ? document.querySelector(panelSel) : null;
  const cs = getComputedStyle(el);
  const ow = parseFloat(cs.outlineWidth) || 0;
  const oo = parseFloat(cs.outlineOffset) || 0;
  const ringOut = ow > 0 ? Math.max(0, oo) + ow : 0;
  let spread = 0;
  const sh = cs.boxShadow || "none";
  if (sh && sh !== "none") {
    const m = sh.match(/(-?[\\d.]+)px\\s+(-?[\\d.]+)px\\s+([\\d.]+)px\\s+(-?[\\d.]+)px/);
    if (m) spread = Math.max(0, parseFloat(m[4]));
  }
  const pad = Math.max(ringOut, spread);
  const b = el.getBoundingClientRect();
  const ring = { l: b.left - pad, t: b.top - pad, r: b.right + pad, b: b.bottom + pad };
  const bad = [];
  let worst = 0;
  for (let n = el.parentElement; n && n !== document.documentElement; n = n.parentElement) {
    const c = getComputedStyle(n);
    if (c.overflowX === "visible" && c.overflowY === "visible") continue;
    const nb = n.getBoundingClientRect();
    const clip = {
      l: nb.left + (parseFloat(c.borderLeftWidth) || 0), t: nb.top + (parseFloat(c.borderTopWidth) || 0),
      r: nb.right - (parseFloat(c.borderRightWidth) || 0), b: nb.bottom - (parseFloat(c.borderBottomWidth) || 0),
    };
    const d = Math.max(clip.l - ring.l, clip.t - ring.t, ring.r - clip.r, ring.b - clip.b);
    if (d > 0.6) { bad.push({ by: nm(n), px: +d.toFixed(1) }); worst = Math.max(worst, d); }
  }
  const dv = Math.max(-ring.l, -ring.t, ring.r - innerWidth, ring.b - innerHeight);
  if (dv > 0.6) { bad.push({ by: "viewport", px: +dv.toFixed(1) }); worst = Math.max(worst, dv); }
  return { tag: nm(el), inPanel: panel ? panel.contains(el) : true, pad: +pad.toFixed(1),
           bad, worst: +worst.toFixed(1), fits: worst <= 0.6 };
}
"""

SITEMORE = """
() => {
  const g = document.querySelector(".sitegrid");
  if (!g) return null;
  const hint = document.querySelector("[data-site-more]");
  const hb = hint ? hint.getBoundingClientRect() : null;
  const hs = hint ? getComputedStyle(hint) : null;
  const center = hb && hb.width > 0 ? document.elementFromPoint(hb.left + hb.width / 2, hb.top + hb.height / 2) : null;
  return {
    scrollable: g.scrollHeight > g.clientHeight + 4,
    sh: g.scrollHeight, ch: g.clientHeight, st: Math.round(g.scrollTop),
    stMax: Math.round(g.scrollHeight - g.clientHeight),
    hint: hint ? {
      exists: true,
      visible: !!(hs.display !== "none" && hs.visibility !== "hidden" && hb.width > 0 && hb.height > 0),
      pe: hs.pointerEvents, pos: hs.position,
      rect: { x: +hb.x.toFixed(1), y: +hb.y.toFixed(1), w: +hb.width.toFixed(1), h: +hb.height.toFixed(1) },
      text: (hint.textContent || "").trim(),
      hitSelf: !!center && (center === hint || hint.contains(center)),
      hit: center ? (center.className || center.tagName) : null,
      insideGrid: (() => {
        const gb = g.getBoundingClientRect();
        return hb.top >= gb.top - 1 && hb.bottom <= gb.bottom + 1;
      })(),
    } : { exists: false },
  };
}
"""

PIN_DAY = """
(rep) => {
  const s = window.__laoyou && window.__laoyou.state;
  if (!s) return false;
  s.phase = "closing";
  s.dayReport = rep;
  window.__laoyou.refresh();
  return true;
}
"""

SAME_SCREEN = """
([selA, selB]) => {
  const a = document.querySelector(selA), b = document.querySelector(selB);
  if (!a || !b) return { found: false, a: !!a, b: !!b };
  const ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect();
  const inView = (r) => r.width > 0 && r.height > 0 && r.top >= -0.6 && r.bottom <= innerHeight + 0.6;
  const overlap = Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top);
  return {
    found: true, vh: innerHeight,
    a: { top: +ra.top.toFixed(1), bottom: +ra.bottom.toFixed(1), h: +ra.height.toFixed(1) },
    b: { top: +rb.top.toFixed(1), bottom: +rb.bottom.toFixed(1), h: +rb.height.toFixed(1) },
    aIn: inView(ra), bIn: inView(rb), overlap: overlap > 0 ? +overlap.toFixed(1) : 0,
    text: (a.textContent || "").trim().slice(0, 16) + " / " + (b.textContent || "").trim().slice(0, 12),
  };
}
"""

DAY_REP = {
    "day": 8, "served": 30, "revenue": 1200, "lost": 14,
    "lostQueue": 3, "lostPrice": 2, "lostWait": 9,
    "bowls": 118, "cash": 30000, "avgSat": 72, "satSum": 30 * 72,
    "topDish": "老友粉", "month": 5, "giftYuan": 0, "giftWho": "", "giftLine": "",
}


def strip_comments(text: str) -> str:
    return re.sub(r"/\*[\s\S]*?\*/", "", text)


def close_panel(pg: Page) -> None:
    """关面板只认 `[data-mclose]` —— Escape 只关设置弹窗，面板会留着挡住后面的点击。"""
    pg.evaluate("() => { const b = document.querySelector('[data-mclose]'); if (b) b.click(); }")
    pg.wait_for_timeout(220)


def walk(pg: Page, panel: str, stops: int, presses: int = 140) -> list[dict]:
    out: list[dict] = []
    for _ in range(presses):
        pg.keyboard.press("Tab")
        pg.wait_for_timeout(18)
        info = pg.evaluate(RING, panel)
        if not info or info.get("tag") == "BODY" or not info.get("inPanel"):
            continue
        out.append(info)
        if len(out) >= stops:
            break
    return out


def ring_summary(w: list[dict]) -> dict:
    bad = [x for x in w if not x["fits"]]
    return {"n": len(w), "bad": len(bad), "worst": max([x["worst"] for x in bad], default=0),
            "who": [{"tag": x["tag"], "worst": x["worst"], "bad": x["bad"]} for x in bad][:4]}


# ------------------------------------------------------------------ A 源码
def check_sources() -> None:
    setup_ts = (UI / "setup.ts").read_text(encoding="utf-8")
    setup_css = strip_comments((UI / "setup.css").read_text(encoding="utf-8"))
    hud_css = strip_comments((UI / "hud.css").read_text(encoding="utf-8"))
    tools_ts = GAME / "tools" / "tap-and-hints.test.ts"
    tts = tools_ts.read_text(encoding="utf-8") if tools_ts.exists() else ""

    ok("p753_hint_markup", 'data-site-more' in setup_ts and ".sitemore" in setup_css,
       f'setup.ts 有 data-site-more={("data-site-more" in setup_ts)}；setup.css 有 .sitemore={(".sitemore" in setup_css)}')

    cond_scroll = "scrollHeight > sitesEl.clientHeight + 4" in setup_ts
    cond_bottom = "atBottom" in setup_ts and "scrollTop + sitesEl.clientHeight" in setup_ts
    no_fixed = not re.search(r"\.sitemore\{[^}]*position\s*:\s*fixed", setup_css)
    pe_none = bool(re.search(r"\.sitemore\s*\{[^}]*pointer-events\s*:\s*none", setup_css))
    ok("p753_hint_only_when_scrollable", cond_scroll and cond_bottom and no_fixed and pe_none,
       f"能滚才显示={cond_scroll}、到底就收={cond_bottom}、不是 fixed={no_fixed}、pointer-events:none={pe_none}")

    # 焦点环那块在文件末尾的窄屏媒体块里（注释已经被 strip_comments 剥掉了，不能靠注释定位）
    tail = hud_css[hud_css.rfind("@media (max-width: 720px)") :] if "@media (max-width: 720px)" in hud_css else ""
    has_pad = bool(re.search(r"\.prefbody[^{]*\{[^}]*padding\s*:", tail)) or bool(re.search(r"\.prefbody,\s*\.prefhelp\{[^}]*padding", tail))
    has_scrollpad = "scroll-padding" in tail
    has_margin = "scroll-margin" in tail
    ok("p756_ring_offsets", has_pad and has_scrollpad and has_margin,
       f"末尾窄屏块里：设置区真内边距={has_pad}、scroll-padding={has_scrollpad}、scroll-margin={has_margin}")

    ok("p755_order_test_exists",
       tools_ts.exists() and "data-guide-hide" in tts and "data-guide-next" in tts and "flex-wrap" in tts,
       f"{tools_ts.name} 存在={tools_ts.exists()}；断言三键顺序={'data-guide-skip' in tts}；断言 flex-wrap={'flex-wrap' in tts}")


# ------------------------------------------------------------------ B 行为
def run_vitest(rel: str) -> tuple[bool, str]:
    proc = subprocess.run(
        ["npx", "vitest", "run", "--no-file-parallelism", rel],
        cwd=str(GAME), capture_output=True, text=True, shell=True,
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    m = re.search(r"Tests\s+(\d+)\s+passed", out)
    n = int(m.group(1)) if m else 0
    return proc.returncode == 0 and n > 0, f"`{rel}` → passed {n}"


def check_behavior() -> None:
    green, detail = run_vitest("tools/tap-and-hints.test.ts")
    ok("order_tests_green", green and "passed 2" in detail, detail)

    guide_tests = sorted(p.name for p in (UI).glob("guide*.test.ts"))
    if not guide_tests:
        ok("guide_tests_green", True, "src/ui 下没有 guide*.test.ts（本仓引导是纯 DOM，无单测）——跳过")
    else:
        green2, detail2 = run_vitest("src/ui/" + guide_tests[0])
        ok("guide_tests_green", green2, detail2)


# ------------------------------------------------------------------ C 运行时
def check_viewport(browser, url: str, w: int, h: int) -> None:
    tag = f"{w}x{h}"
    ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
    ctx.add_init_script(KILL_SW)
    pg = ctx.new_page()
    errs: list[str] = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(url, wait_until="load", timeout=40000)
    pg.wait_for_timeout(600)

    # ---- P753：提示（滚前 / 滚到底）
    st = pg.evaluate(SITEMORE) or {}
    hint = st.get("hint") or {}
    ok(f"p753_hint_visible[{tag}]",
       st.get("scrollable") and hint.get("visible") and hint.get("pe") == "none"
       and hint.get("pos") != "fixed" and not hint.get("hitSelf") and hint.get("insideGrid")
       and bool(hint.get("text")),
       f"可滚={st.get('scrollable')}（{st.get('sh')}/{st.get('ch')}）、提示可见={hint.get('visible')}、"
       f"pe={hint.get('pe')}、pos={hint.get('pos')}、压在卡片上={hint.get('hitSelf')}、"
       f"在滚动区内={hint.get('insideGrid')}、文案「{hint.get('text')}」")
    pg.screenshot(path=str(OUT / f"01-hint-{tag}.png"))

    pg.evaluate("() => { const g = document.querySelector('.sitegrid'); if (g) g.scrollTop = g.scrollHeight; }")
    pg.wait_for_timeout(150)
    st2 = pg.evaluate(SITEMORE) or {}
    hint2 = st2.get("hint") or {}
    ok(f"p753_hint_gone_at_bottom[{tag}]",
       (not st2.get("scrollable")) or (not hint2.get("visible")),
       f"滚到底 st={st2.get('st')}/{st2.get('stMax')}、提示可见={hint2.get('visible')}")
    pg.evaluate("() => { const g = document.querySelector('.sitegrid'); if (g) g.scrollTop = 0; }")

    # ---- P756-1：开店页（真实 Tab，只收面板内落点）
    setup_ring = ring_summary(walk(pg, ".setupbox", 6))
    pg.screenshot(path=str(OUT / f"02-ring-setup-{tag}.png"))
    ok(f"p756_ring_fits_setup[{tag}]", setup_ring["bad"] == 0,
       f"{setup_ring['n']} 个落点、被裁 {setup_ring['bad']}、最大 {setup_ring['worst']}px")

    # ---- 进游戏
    pg.click('.sitecard[data-site="alley"]')
    pg.click("[data-open]")
    pg.wait_for_timeout(450)

    # ---- P756-2：设置弹窗
    pg.click("[data-prefs]")
    pg.wait_for_timeout(250)
    prefs_ring = ring_summary(walk(pg, ".prefmodal", 8, presses=60))
    ok(f"p756_ring_fits_prefs[{tag}]", prefs_ring["bad"] == 0,
       f"{prefs_ring['n']} 个落点、被裁 {prefs_ring['bad']}、最大 {prefs_ring['worst']}px")
    pg.keyboard.press("Escape")
    pg.wait_for_timeout(150)

    # ---- P758：店铺页（`.sechd.hot` 与它点名那一行）
    pg.click('[data-tab="shop"]')
    pg.wait_for_timeout(350)
    # 「一眼看见」= 滚到那段标题时，标题与它点名的那一行在同一屏（不是一打开就要求它在首屏）
    pg.evaluate(
        """() => {
      const h = document.querySelector(".pane[data-pane='shop'] .sechd.hot")
             || document.querySelector(".pane[data-pane='shop'] .sechd");
      if (h) h.scrollIntoView({ block: "start", behavior: "auto" });
    }"""
    )
    pg.wait_for_timeout(250)
    shop = pg.evaluate(SAME_SCREEN, [".pane[data-pane='shop'] .sechd.hot", ".pane[data-pane='shop'] .sechd.hot + *"])
    if not shop.get("found"):
        shop = pg.evaluate(SAME_SCREEN, [".pane[data-pane='shop'] .sechd", ".pane[data-pane='shop'] .sechd + *"])
        shop["fallback"] = "没有 .sechd.hot，退到第一个 .sechd"
    ok(f"p758_same_screen_shop[{tag}]",
       shop.get("found") and shop.get("aIn") and shop.get("bIn") and shop.get("overlap") == 0,
       f"标题 {shop.get('a')} / 行 {shop.get('b')}、两者都在屏内={shop.get('aIn') and shop.get('bIn')}、"
       f"重叠={shop.get('overlap')}px{('；' + shop['fallback']) if shop.get('fallback') else ''}")
    close_panel(pg)

    # ---- P756-3：配方页
    pg.click('[data-tab="recipe"]')
    pg.wait_for_timeout(350)
    recipe_ring = ring_summary(walk(pg, '.pane[data-pane="recipe"]', 14, presses=80))
    pg.screenshot(path=str(OUT / f"03-ring-recipe-{tag}.png"))
    ok(f"p756_ring_fits_recipe[{tag}]", recipe_ring["bad"] == 0,
       f"{recipe_ring['n']} 个落点、被裁 {recipe_ring['bad']}、最大 {recipe_ring['worst']}px")
    close_panel(pg)

    # ---- P758：打烊单（四宫格与「明天继续」）
    pg.evaluate(PIN_DAY, DAY_REP)
    pg.wait_for_timeout(350)
    day = pg.evaluate(SAME_SCREEN, [".daygrid", ".dayfoot"])
    ok(f"p758_same_screen_day[{tag}]",
       day.get("found") and day.get("aIn") and day.get("bIn") and day.get("overlap") == 0,
       f"四宫格 {day.get('a')} / 脚 {day.get('b')}、两者都在屏内={day.get('aIn') and day.get('bIn')}、重叠={day.get('overlap')}px")

    # ---- P756-4：打烊单里的环
    day_ring = ring_summary(walk(pg, ".dayreport", 4, presses=60))
    ok(f"p756_ring_fits_day[{tag}]", day_ring["bad"] == 0,
       f"{day_ring['n']} 个落点、被裁 {day_ring['bad']}、最大 {day_ring['worst']}px")
    pg.screenshot(path=str(OUT / f"04-day-{tag}.png"))

    ok(f"no_pageerror[{tag}]",
       not [e for e in errs if "/laoyou-api/" not in e], f"报错：{'；'.join(errs) if errs else '无'}")
    ctx.close()


# ------------------------------------------------------------------ D 判别力
def check_red(browser, url: str) -> None:
    w, h = VIEWPORTS[1]
    ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
    ctx.add_init_script(KILL_SW)
    pg = ctx.new_page()
    pg.goto(url, wait_until="load", timeout=40000)
    pg.wait_for_timeout(600)

    # D1 提示：注回 display:none ⇒ 判据必须翻红
    before = pg.evaluate(SITEMORE) or {}
    pg.add_style_tag(content=".sitemore{display:none !important;}")
    pg.wait_for_timeout(80)
    after = pg.evaluate(SITEMORE) or {}
    b_hint = (before.get("hint") or {})
    a_hint = (after.get("hint") or {})
    pg.screenshot(path=str(OUT / "red-hint-hidden.png"))
    RED_DELTAS.append(("hint", bool(b_hint.get("visible")), bool(a_hint.get("visible"))))
    ok("discriminative_hint", bool(b_hint.get("visible")) and not bool(a_hint.get("visible")),
       f"原文可见={b_hint.get('visible')}（「{b_hint.get('text')}」）→ 注 display:none 后={a_hint.get('visible')}")

    # D2 焦点环：注回「滚动容器没有内边距、没有 scroll-padding / scroll-margin」⇒ 设置页必红
    pg.click('.sitecard[data-site="alley"]')
    pg.click("[data-open]")
    pg.wait_for_timeout(400)
    pg.click("[data-prefs]")
    pg.wait_for_timeout(200)
    good = ring_summary(walk(pg, ".prefmodal", 8, presses=60))
    pg.keyboard.press("Escape")
    pg.wait_for_timeout(120)
    pg.click("[data-prefs]")
    pg.wait_for_timeout(150)
    pg.add_style_tag(content=(
        "#hud .prefmodal .prefbody, #hud .prefmodal .prefhelp{padding:0 !important;scroll-padding:0 !important;}"
        "#hud .prefmodal .prefbody button, #hud .prefmodal .prefbody [data-how], #hud .prefmodal .prefhelp [data-how]{scroll-margin:0 !important;}"
    ))
    pg.wait_for_timeout(80)
    bad = ring_summary(walk(pg, ".prefmodal", 8, presses=60))
    pg.screenshot(path=str(OUT / "red-ring-clip.png"))
    RED_DELTAS.append(("ring_clip", good["bad"], bad["bad"]))
    ok("discriminative_ring_clip", good["bad"] == 0 and bad["bad"] > 0,
       f"原文被裁 {good['bad']} 个（最大 {good['worst']}px）→ 抹掉内边距与 scroll-padding 后 {bad['bad']} 个"
       f"（最大 {bad['worst']}px，例：{(bad['who'][0]['tag'] if bad['who'] else '—')}）")

    # D3 顺序：把源码里两个按钮对调，用同一套逻辑跑 ⇒ 必须红
    ts = (UI / "guide.ts").read_text(encoding="utf-8")
    i_hide, i_next = ts.index("data-guide-hide"), ts.index("data-guide-next")
    swapped = ts.replace("data-guide-hide", "@@TMP@@").replace("data-guide-next", "data-guide-hide").replace("@@TMP@@", "data-guide-next")

    def order_ok(src: str) -> bool:
        pos = [src.index(a) for a in ("data-guide-hide", "data-guide-skip", "data-guide-next")]
        return pos == sorted(pos)

    ok("discriminative_order", order_ok(ts) and not order_ok(swapped),
       f"原文顺序正确={order_ok(ts)} → 对调「先关掉」与「下一步」后={order_ok(swapped)}"
       f"（原位置 hide@{i_hide} next@{i_next}）")
    RED_DELTAS.append(("button_order", order_ok(ts), order_ok(swapped)))

    # D4 店铺页「同屏」：相邻两元素天然同屏 ⇒ 只有重叠才该红。用负外边距造重叠自证。
    pg.keyboard.press("Escape")
    pg.wait_for_timeout(120)
    pg.click('[data-tab="shop"]')
    pg.wait_for_timeout(300)
    pg.evaluate(
        """() => {
      const h = document.querySelector(".pane[data-pane='shop'] .sechd.hot")
             || document.querySelector(".pane[data-pane='shop'] .sechd");
      if (h) h.scrollIntoView({ block: "start", behavior: "auto" });
    }"""
    )
    pg.wait_for_timeout(200)
    sel = [".pane[data-pane='shop'] .sechd.hot", ".pane[data-pane='shop'] .sechd.hot + *"]
    good_shop = pg.evaluate(SAME_SCREEN, sel)
    if not good_shop.get("found"):
        sel = [".pane[data-pane='shop'] .sechd", ".pane[data-pane='shop'] .sechd + *"]
        good_shop = pg.evaluate(SAME_SCREEN, sel)
    pg.add_style_tag(content=f"{sel[0]}{{margin-bottom:-34px !important;}}")
    pg.wait_for_timeout(90)
    bad_shop = pg.evaluate(SAME_SCREEN, sel)
    pg.screenshot(path=str(OUT / "red-shop-overlap.png"))
    ok("discriminative_shop_overlap",
       good_shop.get("overlap") == 0 and (bad_shop.get("overlap") or 0) > 0,
       f"原文重叠 {good_shop.get('overlap')}px → 给标题注 margin-bottom:-34px 后 {bad_shop.get('overlap')}px")
    RED_DELTAS.append(("shop_overlap", good_shop.get("overlap"), bad_shop.get("overlap")))
    ctx.close()

    # E 判别力自证（P757）：每条注入都必须真的把读数改掉；读数没变 = 假判别力
    same = [n for n, a, b in RED_DELTAS if a == b]
    ok("p757_no_tautology", len(RED_DELTAS) >= 4 and not same,
       f"{len(RED_DELTAS)} 条注入，读数没变的：{same or '无'}｜"
       + "；".join(f"{n} {a}≠{b}" for n, a, b in RED_DELTAS))


# ------------------------------------------------------------------ E 收尾
def check_hygiene(browser, url: str) -> None:
    ctx = browser.new_context(viewport={"width": 375, "height": 667}, device_scale_factor=1)
    pg = ctx.new_page()
    pg.goto(url, wait_until="load", timeout=40000)
    pg.wait_for_timeout(400)
    pg.evaluate(KILL_SW)
    pg.wait_for_timeout(300)
    n = pg.evaluate("() => navigator.serviceWorker.getRegistrations().then((rs) => rs.length)")
    ok("sw_cleared", n == 0, f"页面跑完摘掉 SW 注册 {n} 条")
    ctx.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=os.environ.get("PW_URL", "http://localhost:4247/"))
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    check_sources()
    check_behavior()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for (w, h) in VIEWPORTS:
            check_viewport(browser, args.url, w, h)
        check_red(browser, args.url)
        check_hygiene(browser, args.url)
        browser.close()

    passed = sum(1 for c in checks if c["ok"])
    total = len(checks)
    (OUT / "probe.json").write_text(
        json.dumps({"url": args.url, "ok": passed, "total": total, "checks": checks}, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    print(f"\n{passed}/{total} true")
    return 0 if passed == total else 3


if __name__ == "__main__":
    sys.exit(main())
