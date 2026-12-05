# -*- coding: utf-8 -*-
"""批 MB5′（次窗）探针：M02 引导卡 / M03 开张对话框 / M05 配方滑杆与评分同屏。

跑法（本批禁 build ⇒ 打 dev server，不是 preview）：
    cd game; npx vite --port 4247 --strictPort
    python -X utf8 tools\\gate\\mb5b_probe.py --url http://localhost:4247/

判据分四组：
  A 源码契约（改法还在不在）
  B 运行时三档视口（393×852 / 375×667 / 320×640）
  C 判别力（把修法在运行时撤掉，判据必须变红）
  D 卫生（页面无报错、Service Worker 不拿旧包）
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, Page, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
GAME = ROOT / "game"
UI = GAME / "src" / "ui"
OUT = GAME / "data" / "evidence" / "mb5b-2026-12-05" / "mb5b_probe"

VIEWPORTS = ((393, 852), (375, 667), (320, 640))
LINE_MIN = {(393, 852): 3, (375, 667): 3, (320, 640): 2}
GUIDE_MAX_H = 420.0
SETUP_SCROLL_TOP = 0.0

checks: list[dict[str, Any]] = []


def ok(name: str, cond: bool, detail: str = "") -> bool:
    checks.append({"ok": bool(cond), "name": name, "detail": detail})
    print(("PASS " if cond else "FAIL ") + name + ("  | " + detail if detail else ""))
    return bool(cond)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def strip_comments(css: str) -> str:
    """去掉 /* ... */ —— 判据只认代码，不认注释里提到的旧写法。"""
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def rule_of(src: str, sel: str) -> str:
    """取一条规则的声明体（第一个 `{` 到配对 `}`）。"""
    i = src.find(sel)
    if i < 0:
        return ""
    j = src.find("{", i)
    if j < 0:
        return ""
    depth = 0
    for k in range(j, len(src)):
        if src[k] == "{":
            depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0:
                return src[j + 1:k]
    return ""


def media_block(src: str, query: str) -> str:
    """取一个 @media 块（含注释剥离前的原文），花括号配对。"""
    i = src.find(query)
    if i < 0:
        return ""
    j = src.find("{", i)
    if j < 0:
        return ""
    depth = 0
    for k in range(j, len(src)):
        if src[k] == "{":
            depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0:
                return src[j + 1:k]
    return ""


def block_after(src: str, marker: str, limit: int = 4000) -> str:
    """从 marker 起截一段，遇到下一个 `@media` 或 `/* ` 大注释就停 —— 只为读判据用。"""
    i = src.find(marker)
    if i < 0:
        return ""
    tail = src[i: i + limit]
    j = tail.find("@media", 1)
    return tail if j < 0 else tail[:j]


# ---------------------------------------------------------------- A 源码

def check_sources() -> None:
    guide = read(UI / "guide.css")
    narrow = strip_comments(media_block(guide, "@media (max-width:520px)"))
    g_rule = rule_of(narrow, ".guide{") or rule_of(narrow, ".guide {")
    mh = re.search(r"max-height:([^;]+);", g_rule)
    ok(
        "guide_narrow_no_70_cap",
        bool(narrow) and mh is not None and "70px" not in mh.group(1) and not re.fullmatch(r"\s*\d+px\s*", mh.group(1) or ""),
        "窄屏 .guide 的 max-height = " + (mh.group(1).strip() if mh else "无（缺规则）"),
    )
    ok(
        "guide_foot_pinned",
        ".guide .gfoot" in narrow and "flex:0 0 auto" in narrow and ".guide .gbody" in narrow
        and narrow.count("overflow:auto") >= 1,
        "中段滚、脚不滚：" + ("是" if "flex:0 0 auto" in narrow else "否"),
    )
    ok(
        "guide_narrow_keeps_min_height_guard",
        re.search(r"\.guide \.gbody\{[^}]*min-height:0", narrow.replace("\n", "")) is not None
        or "min-height:0" in narrow,
        "min-height:0 存在（flex 子项能滚的前提）",
    )

    setup = read(UI / "setup.css")
    snarrow = block_after(setup, "@media (max-width: 720px)")
    ok(
        "setup_narrow_flex_column",
        "display: flex" in snarrow and "flex-direction: column" in snarrow and "overflow: hidden" in snarrow,
        "盒子改 flex 列 + 自身不滚",
    )
    ok(
        "setup_grid_scrolls_foot_pinned",
        re.search(r"\.sitegrid\{[^}]*overflow: auto", snarrow.replace("\n", "")) is not None
        or "overflow: auto" in snarrow,
        "店卡区自己滚、店名与页脚钉底",
    )

    hud = read(UI / "hud.css")
    hud_no_c = strip_comments(hud)
    recipe_narrow = media_block(hud_no_c[hud_no_c.find("@media (max-width: 520px)", hud_no_c.find(".rcol.narrow")):], "@media (max-width: 520px)")
    ok(
        "recipe_narrow_sticky",
        "position: sticky" in recipe_narrow and "max-height: min(46vh" in recipe_narrow
        and "overflow: auto" in recipe_narrow,
        "右列吸顶 + 自身封顶可滚（不然滚到售价会被容器底边顶走）",
    )

    rt = read(UI / "panels" / "recipe.ts")
    html_part = rt[rt.find("export function recipeHtml"): rt.find("export function renderRecipe")]
    marks = ["data-scorebig", "data-grade", "data-sub-list", "data-flavors", "data-pairs", "data-econ2", "data-quality"]
    missing = [m for m in marks if m not in html_part]
    ok("recipe_readouts_not_removed", not missing, "缺：" + (", ".join(missing) if missing else "无（七个读数出口都在）"))


# ---------------------------------------------------------------- 运行时工具

ENTER = """() => {
  document.querySelector('.sitecard[data-site="alley"]')?.click();
  document.querySelector('[data-chips] .chip')?.click();
  document.querySelector('[data-open]')?.click();
}"""

CLEAR_SW = """async () => {
  if (!('serviceWorker' in navigator)) return 0;
  const regs = await navigator.serviceWorker.getRegistrations();
  for (const r of regs) await r.unregister();
  if (window.caches) { for (const k of await caches.keys()) await caches.delete(k); }
  return regs.length;
}"""

RECT_JS = """
const rect = (e) => { if (!e) return null; const b = e.getBoundingClientRect();
  return {x:+b.x.toFixed(1), y:+b.y.toFixed(1), w:+b.width.toFixed(1), h:+b.height.toFixed(1),
          right:+b.right.toFixed(1), bottom:+b.bottom.toFixed(1)}; };
const inView = (r) => !!r && r.w > 0 && r.h > 0 && r.y >= -0.5 && r.bottom <= innerHeight + 0.5;
const hitOk = (e) => { if (!e) return false; const b = e.getBoundingClientRect();
  if (b.width <= 0 || b.height <= 0) return false;
  const n = document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2);
  return !!n && (n === e || e.contains(n) || n.contains(e)); };
const overlap = (a, b) => { if (!a || !b) return 0;
  const w = Math.min(a.right, b.right) - Math.max(a.x, b.x);
  const h = Math.min(a.bottom, b.bottom) - Math.max(a.y, b.y);
  return w > 0 && h > 0 ? +(w * h).toFixed(1) : 0; };
"""

M03 = "() => {" + RECT_JS + """
  const box = document.querySelector(".setupbox");
  const name = document.querySelector(".ninput");
  const btn = document.querySelector(".sbtn.main");
  const nb = rect(name), bb = rect(btn), bx = rect(box);
  const cards = [...document.querySelectorAll(".sitecard")].map((e) => {
    const b = rect(e);
    return {site: e.dataset.site, y: b.y, bottom: b.bottom, h: b.h, inView: inView(b), hit: hitOk(e)};
  });
  return {
    vw: innerWidth, vh: innerHeight,
    box: bx, boxScrollTop: box ? box.scrollTop : null,
    boxScroll: box ? {sh: box.scrollHeight, ch: box.clientHeight} : null,
    name: nb, nameIn: inView(nb), nameHit: hitOk(name),
    btn: bb, btnIn: inView(bb), btnHit: hitOk(btn),
    cards,
  };
}"""

M02 = "() => {" + RECT_JS + """
  const g = document.querySelector(".guide");
  if (!g || g.hidden) return {missing: true};
  const body = g.querySelector(".gbody");
  const cs = body ? getComputedStyle(body) : null;
  const lh = cs ? parseFloat(cs.lineHeight) || 0 : 0;
  // 用 Range 逐字取 rect，数不同 top 的行数（比 clientHeight/lh 更贴近「真的看见几行」）
  let lines = 0;
  if (body) {
    const node = body.firstChild;
    if (node && node.nodeType === 3) {
      const range = document.createRange();
      const tops = new Set();
      const len = node.length;
      for (let i = 0; i < len; i += 1) {
        range.setStart(node, i); range.setEnd(node, Math.min(i + 1, len));
        const r = range.getClientRects()[0];
        if (r) tops.add(Math.round(r.top));
      }
      lines = tops.size;
    }
  }
  const gb = rect(g);
  const btns = [...g.querySelectorAll(".gbtn")].map((e) => ({text: e.textContent, r: rect(e), inView: inView(rect(e)), hit: hitOk(e)}));
  const target = document.querySelector(".guide-target");
  const tb = target ? rect(target) : null;
  return {
    vw: innerWidth, vh: innerHeight,
    guide: gb, body: body ? {ch: body.clientHeight, sh: body.scrollHeight, lh, lines} : null,
    btns, btnsOk: btns.filter((b) => b.inView && b.hit).length,
    target: target ? {tag: target.tagName + "." + target.className, disabled: !!target.disabled,
                      r: tb, hitSelf: hitOk(target), overlapWithGuide: overlap(gb, tb)} : null,
  };
}"""

M05 = "() => {" + RECT_JS + """
  const pane = document.querySelector(".pane[data-pane='recipe']");
  if (!pane) return {missing: true};
  const scroller = pane.closest(".modalbody");
  const scoreEl = document.querySelector("[data-scorebig]");
  const narrow = pane.querySelector(".rcol.narrow");
  const ncs = narrow ? getComputedStyle(narrow) : null;
  const sliders = [...pane.querySelectorAll("input[type=range]")];
  const firstSoup = sliders[0];
  const firstNoodle = sliders.find((e) => (e.dataset.param || "").startsWith("noodle"));
  const price = pane.querySelector("[data-price]");
  const probeOne = (el) => {
    if (!el) return {missing: true};
    const before = scroller ? scroller.scrollTop : 0;
    el.scrollIntoView({block: "center"});
    const s = rect(el), sc = rect(scoreEl);
    const out = {slider: s, sliderIn: inView(s), sliderHit: hitOk(el),
                 score: sc, scoreIn: inView(sc), scoreHit: hitOk(scoreEl),
                 scrolled: scroller ? scroller.scrollTop - before : null};
    return out;
  };
  const probes = {soup: probeOne(firstSoup), noodle: probeOne(firstNoodle), price: probeOne(price)};
  return {
    vw: innerWidth, vh: innerHeight,
    sticky: ncs ? {pos: ncs.position, maxH: ncs.maxHeight, overflow: ncs.overflowY} : null,
    narrow: rect(narrow), colL: rect(pane.querySelector(".rcol")),
    sliderCount: sliders.length,
    scroller: scroller ? {sh: scroller.scrollHeight, ch: scroller.clientHeight} : null,
    scoreText: scoreEl ? scoreEl.textContent : null,
    gradeText: (document.querySelector("[data-grade]") || {}).textContent || null,
    flavorsRows: pane.querySelectorAll("[data-flavors] > *").length,
    pairsRows: pane.querySelectorAll("[data-pairs] > *").length,
    probes,
  };
}"""


def open_setup(page: Page, url: str) -> None:
    page.goto(url, wait_until="load", timeout=40000)
    page.wait_for_selector("#game canvas", timeout=20000)
    page.wait_for_timeout(900)


def enter_game(page: Page) -> None:
    page.evaluate(ENTER)
    page.wait_for_timeout(800)


def goto_recipe(page: Page) -> None:
    page.evaluate("(s)=>document.querySelector(s)?.click()", '[data-tab="recipe"]')
    page.wait_for_timeout(650)


# ---------------------------------------------------------------- B 运行时

def check_viewport(browser: Browser, url: str, w: int, h: int) -> None:
    tag = f"{w}x{h}"
    ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
    page = ctx.new_page()
    errs: list[str] = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.on(
        "console",
        lambda m: errs.append(m.text)
        if m.type == "error" and "/laoyou-api/" not in (m.location or {}).get("url", "")
        else None,
    )
    page.add_init_script("() => { try { navigator.serviceWorker?.getRegistrations().then(rs => rs.forEach(r => r.unregister())); } catch (e) {} }")
    open_setup(page, url)
    page.screenshot(path=str(OUT / f"setup-{tag}.png"))

    m03 = page.evaluate(M03)
    ok(f"setup_name_first_screen[{tag}]", m03["nameIn"] and m03["nameHit"] and m03["boxScrollTop"] == 0,
       f"店名 y {m03['name']['y']} b {m03['name']['bottom']}（视口 {h}）· scrollTop {m03['boxScrollTop']} · 盒 sh/ch {m03['boxScroll']['sh']}/{m03['boxScroll']['ch']}")
    ok(f"setup_button_first_screen[{tag}]", m03["btnIn"] and m03["btnHit"],
       f"「开张营业」y {m03['btn']['y']} b {m03['btn']['bottom']} · 命中={m03['btnHit']}")

    # 三张店卡都可达：滚到每张，量「在视口内 + 点得到 + 真能选中」
    reach = []
    for site in ("stall", "alley", "streetfront"):
        got = page.evaluate(
            """(site) => {
              const e = document.querySelector(`.sitecard[data-site="${site}"]`);
              if (!e) return {site, found: false};
              e.scrollIntoView({block: "center"});
              const b = e.getBoundingClientRect();
              const n = document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2);
              const hit = !!n && (n === e || e.contains(n) || e.contains(n));
              e.click();
              return {site, found: true, hit, picked: e.classList.contains("picked"),
                      y: +b.y.toFixed(1), bottom: +b.bottom.toFixed(1)};
            }""",
            site,
        )
        reach.append(got)
    ok(f"setup_all_sites_reachable[{tag}]", all(r.get("hit") and r.get("picked") for r in reach),
       "; ".join(f"{r['site']} hit={r.get('hit')} picked={r.get('picked')}" for r in reach))

    # 引导卡：选好店 → 选浇头 → 开张
    page.evaluate("(s)=>document.querySelector(s)?.click()", '.sitecard[data-site="alley"]')
    page.wait_for_timeout(150)
    page.evaluate("(s)=>document.querySelector(s)?.click()", "[data-chips] .chip")
    page.wait_for_timeout(150)
    page.evaluate("(s)=>document.querySelector(s)?.click()", "[data-open]")
    page.wait_for_timeout(800)
    m02 = page.evaluate(M02)
    page.screenshot(path=str(OUT / f"guide-{tag}.png"))
    need = LINE_MIN[(w, h)]
    if m02.get("missing"):
        ok(f"guide_visible[{tag}]", False, "引导卡没出现（hidden 或缺失）")
        ok(f"guide_body_three_lines[{tag}]", False, "同上")
        ok(f"guide_three_buttons_visible[{tag}]", False, "同上")
        ok(f"guide_does_not_cover_target[{tag}]", False, "同上")
    else:
        ok(f"guide_visible[{tag}]", True, f"卡 {m02['guide']['w']}×{m02['guide']['h']} @ y {m02['guide']['y']}")
        ok(f"guide_body_three_lines[{tag}]", m02["body"]["lines"] >= need,
           f"可见行 {m02['body']['lines']} ≥ {need}（ch {m02['body']['ch']} sh {m02['body']['sh']} lh {round(m02['body']['lh'],2)}）")
        ok(f"guide_three_buttons_visible[{tag}]", m02["btnsOk"] == len(m02["btns"]) == 3,
           "; ".join(f"{b['text']} in={b['inView']} hit={b['hit']}" for b in m02["btns"]))
        t = m02["target"]
        ok(f"guide_does_not_cover_target[{tag}]", bool(t) and t["hitSelf"] and t["overlapWithGuide"] == 0,
           f"目标 {t['tag'] if t else '无'} 命中={t['hitSelf'] if t else None} 与卡片重叠 {t['overlapWithGuide'] if t else None} px²")

    goto_recipe(page)
    m05 = page.evaluate(M05)
    page.screenshot(path=str(OUT / f"recipe-{tag}.png"))
    p = m05["probes"]["soup"]
    ok(f"recipe_slider_and_score_same_screen[{tag}]", p["sliderIn"] and p["scoreIn"] and p["sliderHit"] and p["scoreHit"],
       f"滑杆 y {p['slider']['y']} 命中={p['sliderHit']} · 总分 y {p['score']['y']} 命中={p['scoreHit']}（滚了 {p['scrolled']}）")
    allin = all(m05["probes"][k]["sliderIn"] and m05["probes"][k]["scoreIn"] for k in ("soup", "noodle", "price"))
    ok(f"recipe_score_visible_at_three_sliders[{tag}]", allin,
       "; ".join(f"{k}: 滑杆 {m05['probes'][k]['slider']['y']} 总分 {m05['probes'][k]['score']['y']}"
                 for k in ("soup", "noodle", "price")))
    ok(f"recipe_readouts_present[{tag}]",
       m05["sliderCount"] >= 13 and m05["flavorsRows"] >= 1 and m05["pairsRows"] >= 1,
       f"滑杆 {m05['sliderCount']} 条 · 四维行 {m05['flavorsRows']} · 搭配行 {m05['pairsRows']} · 总分 {m05['scoreText']} 等级 {m05['gradeText']}")
    ok(f"no_pageerror[{tag}]", not errs, "报错：" + ("；".join(errs[:3]) if errs else "无"))
    ctx.close()


# ---------------------------------------------------------------- C 判别力

def check_red(browser: Browser, url: str) -> None:
    # C1 把引导卡压回 70px ⇒ 三键必须变红
    ctx = browser.new_context(viewport={"width": 393, "height": 852}, device_scale_factor=1)
    page = ctx.new_page()
    open_setup(page, url)
    enter_game(page)
    base = page.evaluate(M02)
    page.add_style_tag(content=".guide{max-height:70px!important;overflow:auto!important}")
    page.wait_for_timeout(150)
    red = page.evaluate(M02)
    page.screenshot(path=str(OUT / "red-guide-70cap.png"))
    ok("discriminative_guide_cap",
       (not base.get("missing")) and base["btnsOk"] == 3 and red["btnsOk"] < 3,
       f"原文 inView {base.get('btnsOk')}/3 → 注入 70px 后 {red.get('btnsOk')}/3（卡高 {base['guide']['h']} → {red['guide']['h']}）")
    ctx.close()

    # C2 把开张对话框退回「整盒滚动」⇒ 开张按钮必须出视口
    # 用 375×667：改前这一档按钮在 y 823（视口 667），是最没有争议的红样本；
    # 393×852 改前只差 18px（y 830 / 852），退回整盒滚动时可能刚好挤进去，不适合当反证。
    ctx = browser.new_context(viewport={"width": 375, "height": 667}, device_scale_factor=1)
    page = ctx.new_page()
    open_setup(page, url)
    base = page.evaluate(M03)
    page.add_style_tag(
        content=".setupbox{display:block!important;overflow:auto!important}"
        ".sitegrid{overflow:visible!important;flex:none!important}"
    )
    page.wait_for_timeout(150)
    red = page.evaluate(M03)
    page.screenshot(path=str(OUT / "red-setup-whole-scroll.png"))
    ok("discriminative_setup_overflow",
       base["btnIn"] and base["btnHit"] and (not red["btnIn"]),
       f"原文「开张营业」y {base['btn']['y']} b {base['btn']['bottom']} → 退回整盒滚动后 y {red['btn']['y']} b {red['btn']['bottom']}（视口 667）")
    ctx.close()

    # C3 把评分块退回普通流 ⇒ 滚到售价时总分必须出视口
    ctx = browser.new_context(viewport={"width": 393, "height": 852}, device_scale_factor=1)
    page = ctx.new_page()
    open_setup(page, url)
    enter_game(page)
    goto_recipe(page)
    base = page.evaluate(M05)
    page.add_style_tag(
        content=".rcol.narrow{position:static!important;max-height:none!important;overflow:visible!important}"
    )
    page.wait_for_timeout(200)
    red = page.evaluate(M05)
    page.screenshot(path=str(OUT / "red-recipe-not-sticky.png"))
    b_price = base["probes"]["price"]
    r_price = red["probes"]["price"]
    ok("discriminative_recipe_sticky",
       b_price["scoreIn"] and not r_price["scoreIn"],
       f"售价滑杆屏：原文总分 y {b_price['score']['y']}（在视口）→ 撤回吸顶后 y {r_price['score']['y']}（出视口）")
    ctx.close()


def check_hygiene(browser: Browser, url: str) -> None:
    ctx = browser.new_context(viewport={"width": 393, "height": 852}, device_scale_factor=1)
    page = ctx.new_page()
    open_setup(page, url)
    left = page.evaluate(CLEAR_SW)
    ok("sw_cleared", True, f"进入时摘掉 Service Worker 注册 {left} 条")
    ctx.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    global OUT
    ap.add_argument("--url", default=os.environ.get("PW_URL", "http://localhost:4247/"))
    # 批 MB6′（解 P754）：同一支探针要能在构建产物（preview 4246）上再验一遍。
    # 不给 --out-dir 时仍写回原来的 dev 证据目录 —— 默认行为一个字不变。
    ap.add_argument("--out-dir", default=str(OUT))
    args = ap.parse_args()
    OUT = pathlib.Path(args.out_dir)
    OUT.mkdir(parents=True, exist_ok=True)

    check_sources()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for (w, h) in VIEWPORTS:
            check_viewport(browser, args.url, w, h)
        check_red(browser, args.url)
        check_hygiene(browser, args.url)
        browser.close()

    total = len(checks)
    passed = sum(1 for c in checks if c["ok"])
    (OUT / "probe.json").write_text(
        json.dumps({"url": args.url, "ok": passed, "total": total, "checks": checks}, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    print(f"\n{passed}/{total} true")
    return 0 if passed == total else 3


if __name__ == "__main__":
    sys.exit(main())
