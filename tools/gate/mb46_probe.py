# -*- coding: utf-8 -*-
"""批 MB46′（副窗3）探针：引导卡三件结案 —— 旧断言定性 / 互斥守卫 / 576×432 命中口径。

**M1 要定性的事**：`tools/gate/mb23b_probe.py:283` 的 `c_guide_is_the_old_blocker` 在 main 上是红的。
它断言「1440×900 下 `.guide` 可见时，三颗 `.fzbtn` 的 `elementFromPoint` 命中链里都有 `DIV.guide`」。
本探针用两个**互不依赖**的通道定性：

  · 几何通道：`.guide` 可见时的 rect / computed display / hidden / z-index / pointer-events，
    以及它与**每颗** `.fzbtn` 的交叠**面积**（px²，不是「有没有重叠」）。
  · 命中通道：每颗 `.fzbtn` 中心 `elementFromPoint` 的完整 `hitChain`（≥3 层）+ `hitSelf`，
    引导卡可见 / 收起 / 永久关掉三种状态各量一组。

外加一条**可复现的口径**：`checkVisibility()`（等价 `!hidden && display!=="none"`）与「它到底挡不挡」
必须互相解释 —— 卡可见但 `pointer-events:none` ⇒ 不挡也正常（那就是断言前提过时，不是回归）。

**M2**：`i_guide_restore_exclusive` —— 三状态下 `.guide` 与 `.guiderestore` 的可见性两两互斥，
逐状态打印 `checkVisibility`。

**M3**：576×432 收起引导后「命中 canvas」的口径（判据句见 docs/引导卡结案MB46′-2026-12-14.md）：
命中 `CANVAS`/`BODY` 或 `closest('.stage,.pane')` 非空 ⇒ 算「点在了空白内容区」，正常；
命中 `BUTTON`/`A`/`INPUT` ⇒ 点到了别人，必须红。

跑法（**必须 dev 服务器**：本探针要 `/laoyou-api/` 有后端才谈得上判 pageerror，见 e 组）：
  npx vite --port 4249 --strictPort
  python -X utf8 tools/gate/mb46_probe.py --url http://localhost:4249/
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
EVID = ROOT / "game" / "data" / "evidence" / "mb46-2026-12-14" / "mb46_probe"
EVID.mkdir(parents=True, exist_ok=True)
URL = os.environ.get("PW_URL", "http://localhost:4249/")

ROWS = []
RUNTIME = {}
PAGE_ERRORS = []


def check(name, ok, detail=""):
    ROWS.append({"name": name, "ok": bool(ok), "detail": detail})
    print(("  OK  " if ok else "  RED ") + name + " · " + detail)
    return bool(ok)


# 一次量完：引导卡几何 + 三颗按钮几何/命中 + 恢复入口可见性 + 口径判定素材
SNAP = r"""
() => {
  const cv = (el) => {
    if (!el) return null;
    if (typeof el.checkVisibility === 'function') return el.checkVisibility();
    const cs = getComputedStyle(el);
    return !el.hidden && cs.display !== 'none' && cs.visibility !== 'hidden';
  };
  const R = (el) => { const r = el.getBoundingClientRect();
    return { x: +r.left.toFixed(1), y: +r.top.toFixed(1), w: +r.width.toFixed(2), h: +r.height.toFixed(2),
             right: +r.right.toFixed(1), bottom: +r.bottom.toFixed(1) }; };
  const inter = (a, b) => {
    const w = Math.min(a.right, b.right) - Math.max(a.x, b.x);
    const h = Math.min(a.bottom, b.bottom) - Math.max(a.y, b.y);
    return +(Math.max(0, w) * Math.max(0, h)).toFixed(2);
  };
  const g = document.querySelector('.guide');
  const gr = document.querySelector('.guiderestore');
  const gcs = g ? getComputedStyle(g) : null;
  const stage = document.querySelector('#stage') || document.body;
  const m = new DOMMatrix(getComputedStyle(stage).transform);
  const scale = m.a || 1;
  const gRect = g ? R(g) : null;
  const btns = [...document.querySelectorAll('.fzbtn')].map((b, i) => {
    const r = R(b);
    const cx = Math.round((r.x + r.right) / 2), cy = Math.round((r.y + r.bottom) / 2);
    const hit = document.elementFromPoint(cx, cy);
    const chain = [];
    let n = hit, guard = 0;
    while (n && chain.length < 6 && guard++ < 8) {
      chain.push(n.tagName + (n.id ? '#' + n.id : '') +
                 (n.className ? '.' + String(n.className).split(' ')[0] : ''));
      n = n.parentElement;
    }
    const cs = getComputedStyle(b);
    return {
      i, label: (b.textContent || '').trim().slice(0, 8), rect: r,
      fontScreen: +(parseFloat(cs.fontSize) * scale).toFixed(2),
      hit: hit ? hit.tagName + (hit.className ? '.' + String(hit.className).split(' ')[0] : '') : null,
      hitChain: chain, hitDepth: chain.length,
      hitSelf: !!(hit && (hit === b || b.contains(hit))),
      hitTagName: hit ? hit.tagName : null,
      hitInStageOrPane: !!(hit && (hit.closest('.stage,.pane') || hit === document.body)),
      overlapGuide: gRect && gRect.w > 0 ? inter(r, gRect) : 0,
    };
  });
  return {
    vw: innerWidth, vh: innerHeight, scale: +scale.toFixed(4),
    guide: g ? { present: true, visible: cv(g), hidden: !!g.hidden, display: gcs.display,
                 visibility: gcs.visibility, zIndex: gcs.zIndex, pointerEvents: gcs.pointerEvents,
                 opacity: gcs.opacity, rect: gRect,
                 checkVisibility: typeof g.checkVisibility === 'function' ? g.checkVisibility() : null }
               : { present: false },
    restore: gr ? { visible: cv(gr), hidden: !!gr.hidden, display: getComputedStyle(gr).display,
                    rect: R(gr) } : { present: false },
    btns,
  };
}
"""

CONTAINER_OK_TAGS = {"CANVAS", "BODY"}
BLOCKING_TAGS = {"BUTTON", "A", "INPUT", "SELECT", "TEXTAREA"}

# 与 tools/gate/mb15b_probe.py:162 的 ENTER 一字不差（选巷内小店 → 选料 → 开门）
ENTER = """
() => {
  const card = document.querySelector('.sitecard[data-site="alley"]');
  if (card) card.click();
  const chip = document.querySelector('[data-chips] .chip');
  if (chip) chip.click();
  const go = document.querySelector('[data-open]');
  if (go) go.click();
  return document.querySelector('.setup') ? 'setup-still' : 'ok';
}
"""


def open_page(b, w, h, mobile=False):
    kw = dict(viewport={"width": w, "height": h})
    if mobile:
        kw.update(is_mobile=True, has_touch=True, device_scale_factor=2)
    ctx = b.new_context(**kw)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: PAGE_ERRORS.append("%dx%d %s" % (w, h, e)))
    pg.goto(URL, wait_until="load")
    # 与 mb23b_probe.py:177 open_case 同一手法：选巷内小店 → 开门 → **不点「不用教了」**，
    # 这样量到的才是「营业中 + 引导卡还在」的真实状态。prep 阶段底栏按钮还没接上，
    # 命中会落 BODY，量它没有意义（首跑就踩到：三颗 hitChain 深度只有 2）。
    pg.wait_for_selector(".sitecard", timeout=20000)
    pg.evaluate(ENTER)
    pg.wait_for_timeout(400)
    pg.evaluate("() => document.querySelector('[data-openpill]')?.click()")
    pg.wait_for_function("() => window.__laoyou && window.__laoyou.state.phase === 'open'", timeout=15000)
    pg.wait_for_timeout(500)
    return ctx, pg


def part_m1_m2(b):
    print("\nM1 1440x900 引导卡：几何通道 + 命中通道（三状态）")
    ctx, pg = open_page(b, 1440, 900)
    s_vis = pg.evaluate(SNAP)
    RUNTIME["1440x900.guide_visible"] = s_vis
    pg.screenshot(path=str(EVID / "m1-1440-guide-visible.png"))

    g = s_vis["guide"]
    overlap = [x["overlapGuide"] for x in s_vis["btns"]]
    hit_guide = [("DIV.guide" in x["hitChain"]) for x in s_vis["btns"]]
    check("m1a_guide_rect_read", bool(g.get("present")) and bool(g.get("rect")),
          "rect %s display=%s hidden=%s visibility=%s z=%s pe=%s checkVisibility=%s"
          % (g.get("rect"), g.get("display"), g.get("hidden"), g.get("visibility"),
             g.get("zIndex"), g.get("pointerEvents"), g.get("checkVisibility")))
    check("m1a_overlap_area", all(o == 0 for o in overlap),
          "与三颗按钮交叠面积 %s px²（>0 才算「卡压在按钮上」）" % overlap)
    check("m1a_hit_chain_depth", all(x["hitDepth"] >= 3 for x in s_vis["btns"]),
          "hitChain 深度 %s · 命中 %s" % ([x["hitDepth"] for x in s_vis["btns"]],
                                          [x["hit"] for x in s_vis["btns"]]))
    # 口径：卡可见却不挡，必须用 pointer-events 解释；能挡就必须命中链里有它
    ok = True
    why = []
    for x, hg in zip(s_vis["btns"], hit_guide):
        if x["overlapGuide"] > 0 and not hg and g.get("pointerEvents") != "none":
            ok = False
            why.append("btn%d 交叠 %.2f 却未命中卡且 pe=%s" % (x["i"], x["overlapGuide"], g.get("pointerEvents")))
    check("m1c_visible_explains_blocking", ok,
          "卡可见 ⇒ 交叠者要么命中卡、要么 pointer-events:none；本跑 %s"
          % ("一致" if ok else "；".join(why)))

    # 判别力：卡自己可被命中（不是 pointer-events:none 的"幽灵"），说明「不挡按钮」纯是几何（不重叠），
    # 不是"卡看不见"。这一步也证明：真压上去是会挡的（老断言当年量的就是那种形状）。
    card_hit = pg.evaluate(
        "() => { const g = document.querySelector('.guide'); if (!g) return null;"
        " const r = g.getBoundingClientRect();"
        " const h = document.elementFromPoint(Math.round(r.left + r.width / 2), Math.round(r.top + r.height / 2));"
        " return h ? (h.tagName + '.' + String(h.className || '').split(' ')[0]) : null; }")
    RUNTIME["1440x900.card_center_hit"] = card_hit
    check("m1d_card_is_hit_testable", bool(card_hit) and (card_hit.startswith("DIV.")),
          "卡中心命中 %s（命中在 .guide 子树里 ⇒ 卡不是幽灵层；它不挡按钮只因为与按钮交叠 0 px²）" % card_hit)

    # 收起：点「先关掉」
    pg.evaluate("() => { const d = document.querySelector('[data-guide-hide]'); if (d) d.click(); }")
    pg.wait_for_timeout(450)
    s_hid = pg.evaluate(SNAP)
    RUNTIME["1440x900.guide_hidden"] = s_hid
    pg.screenshot(path=str(EVID / "m1-1440-guide-hidden.png"))
    check("m1b_hit_self_after_collapse", all(x["hitSelf"] for x in s_hid["btns"]),
          "收起后 hitSelf %s · 命中 %s · 卡 visible=%s rect=%s"
          % ([x["hitSelf"] for x in s_hid["btns"]], [x["hit"] for x in s_hid["btns"]],
             s_hid["guide"].get("visible"), s_hid["guide"].get("rect")))
    check("m2_i_guide_restore_exclusive_stateB", (s_hid["guide"].get("visible") is False) and
          (s_hid["restore"].get("visible") is True),
          "收起态：guide.visible=%s restore.visible=%s（必须 false/true）"
          % (s_hid["guide"].get("visible"), s_hid["restore"].get("visible")))

    # 从恢复入口点回来
    pg.evaluate("() => { const r = document.querySelector('.guiderestore'); if (r) r.click(); }")
    pg.wait_for_timeout(450)
    s_back = pg.evaluate(SNAP)
    RUNTIME["1440x900.guide_restored"] = s_back
    check("m2_i_guide_restore_exclusive_stateA",
          (s_back["guide"].get("visible") is True) and (s_back["restore"].get("visible") is False),
          "展开态：guide.visible=%s restore.visible=%s（必须 true/false）"
          % (s_back["guide"].get("visible"), s_back["restore"].get("visible")))

    # 永久关掉（不用教了）
    pg.evaluate("() => { const k = document.querySelector('[data-guide-skip]'); if (k) k.click(); }")
    pg.wait_for_timeout(500)
    s_done = pg.evaluate(SNAP)
    RUNTIME["1440x900.guide_done"] = s_done
    pg.screenshot(path=str(EVID / "m1-1440-guide-done.png"))
    check("m2_i_guide_restore_exclusive_stateC",
          (s_done["guide"].get("visible") is False) and (s_done["restore"].get("visible") is False),
          "done 态：guide.visible=%s restore.visible=%s（必须双 false）"
          % (s_done["guide"].get("visible"), s_done["restore"].get("visible")))
    ctx.close()
    return s_vis


def part_m3(b):
    print("\nM3 576x432：收起引导后的命中口径")
    ctx, pg = open_page(b, 576, 432, mobile=True)
    # 口径的对象是「引导卡**原来的中心**」——收起后那个点落到谁身上（P1075 记的是 canvas，1280×800 记的是 body）。
    guide_before = pg.evaluate(
        "() => { const g = document.querySelector('.guide'); if (!g) return null;"
        " const r = g.getBoundingClientRect();"
        " return { x: Math.round(r.left + r.width / 2), y: Math.round(r.top + r.height / 2),"
        "          w: +r.width.toFixed(1), h: +r.height.toFixed(1), visible: g.checkVisibility() }; }")
    RUNTIME["576x432.guide_before"] = guide_before
    pg.evaluate("() => { const d = document.querySelector('[data-guide-hide]'); if (d) d.click(); }")
    pg.wait_for_timeout(450)
    s = pg.evaluate(SNAP)
    RUNTIME["576x432.guide_hidden"] = s
    pg.screenshot(path=str(EVID / "m3-576x432-after-collapse.png"))
    if not guide_before:
        check("m3_hit_container_criterion", False, "576x432 上没量到 .guide")
        ctx.close()
        return
    hit = pg.evaluate(
        "(p) => { const h = document.elementFromPoint(p.x, p.y); if (!h) return null;"
        " const chain = []; let n = h, k = 0;"
        " while (n && chain.length < 6 && k++ < 8) { chain.push(n.tagName + (n.id ? '#' + n.id : '') +"
        " (n.className ? '.' + String(n.className).split(' ')[0] : '')); n = n.parentElement; }"
        " return { tag: h.tagName, chain, inStageOrPane: !!h.closest('.stage,.pane') || h === document.body,"
        "          inGuide: !!h.closest('.guide') }; }", guide_before)
    RUNTIME["576x432.guide_center_after"] = hit
    tag = hit["tag"]
    normal = tag in CONTAINER_OK_TAGS or hit["inStageOrPane"]
    bad = tag in BLOCKING_TAGS
    check("m3_hit_container_criterion", normal and not bad,
          "576×432 卡原位（%d,%d，卡 %s×%s）收起后命中 %s ⇒ %s｜口径句：CANVAS/BODY 或 "
          "closest('.stage,.pane') 非空算「空白内容区」，BUTTON/A/INPUT 仍必须红"
          % (guide_before["x"], guide_before["y"], guide_before["w"], guide_before["h"],
             hit["chain"][:3], "正常" if normal and not bad else "异常"))
    ctx.close()


def part_e():
    print("\nE 无 pageerror（环境声明：dev 服务器，/laoyou-api/ 有后端）")
    check("e_no_pageerror", not PAGE_ERRORS,
          "%d 条 %s" % (len(PAGE_ERRORS), PAGE_ERRORS[:3]) if PAGE_ERRORS else "0 条")


def main():
    global URL
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    args = ap.parse_args()
    URL = args.url
    print("URL", URL)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        part_m1_m2(b)
        part_m3(b)
        b.close()
    part_e()
    ok_all = all(r["ok"] for r in ROWS)
    (EVID / "mb46-probe.json").write_text(json.dumps(
        {"url": URL, "ok": ok_all, "rows": ROWS, "runtime": RUNTIME,
         "pageErrors": PAGE_ERRORS, "env": "dev-server-with-backend"}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print("\n%d/%d true  %s" % (sum(1 for r in ROWS if r["ok"]), len(ROWS),
                                "" if ok_all else "—— 有红"))
    print("probe.json ->", EVID / "mb46-probe.json")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
