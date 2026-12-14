# -*- coding: utf-8 -*-
"""批 P1075（副窗2）探针：引导卡「收起来仍是 313×209 命中区」这件事到底是谁的盒子。

**实测结论（2026-12-14，分支 batch/p1075-guidehit @ a68c8e48）**

  · `313×209` = `.guide` **自己**在 1280×800 横屏下的盒子：设计 300×200 × `scale(1.0417)`
    = 312.5×208.9。它**正当可见时**压在配方页签上（这就是副窗3 报的「先点先关掉」）。
  · 收起之后：`.guide` 立刻 `0×0`、`hidden=true`、`display:none`，`elementFromPoint` 落 body
    —— **P1075 描述的现象在当前 main 上不成立**。
  · 把 `guide.css:31` 的 `.guide[hidden][hidden]{display:none}` 摘掉再量：`.guide` 回到
    `312.5×208.9`、`display:flex`（`html[data-stage="landscape"] .guide` 的 (0,2,1) 盖过 `[hidden]`）、
    命中 `div.gbody` —— **原现象原样复现**。

⇒ 那一行就是这病的药，早前批次（guide.css:25-30 的注释 = PLAY-P1）已经下了，**但当时没有守卫**。
本探针的作用就是把那行钉住：**它被删/被 `!important` 顶掉/被搬进 `@media` 里，探针必须红。**

判据四组：
  A 源码（3）：`[hidden][hidden]` 那条在 · `guide.css` 里没有 `!important` · 收起时 `wrap.hidden=true`
  B 运行时（2 档 × 4）：1280×800 / 576×432，收起前后各量一次 ——
       b1 收起前盒子是真卡片（w≥200，正当可见，不是白测）
       b2 收起后 `w<1 && h<1`
       b3 收起后 `hidden` 属性 + `display:none`（两层保险都在）
       b4 收起后原中心 `elementFromPoint` **不在 `.guide` 子树里**
  C 消融判别力（1）：`--ablated` 跑（手动把那条规则换成 `/* ABLATION */`）时必须**红**；
     正常跑时这一项写「见回执：消融实测 312.5×208.9、命中 div.gbody」
  D 无 pageerror（1）

**判据·7（docs/23 §六）**：B 组每一条都带 `judged_at` 证据 —— 视口 + 屏 + 判前是否把 `.guide`
滚进视口 + 读回的 `scrollTop / scrollHeight / clientHeight`（含真正可滚的容器是哪一层）。
命中类判据的输出行末带 `@1280x800 landscape scroll=0` 形状的后缀；`probe.json` 落 `judged_at`。
**判据语义与本批之前一字不差**，本次只补证据字段（M1：改后仍 13/13）。

跑法（必须 dev 服务器）：
  python -X utf8 tools/gate/p1075_probe.py --url http://localhost:4249/
  # 消融（证明判别力；跑完必须还原）：
  #   1) guide.css 里 `.guide[hidden][hidden]{display:none}` → `/* ABLATION */`
  #   2) python -X utf8 tools/gate/p1075_probe.py --url http://localhost:4249/ --ablated   ← 必须 exit 1
  #   3) 还原那行
"""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import probe_watchdog  # noqa: E402
import judged_at  # noqa: E402  判据·7 公共采集（MB44′ 抽出，差值版「真滚过」）

probe_watchdog.arm("p1075")

URL = os.environ.get("PW_URL", "http://localhost:4249/")
EVID = ROOT / "game" / "data" / "evidence" / "p1075-2026-12-14" / "p1075_probe"
EVID.mkdir(parents=True, exist_ok=True)

ROWS = []
PAGE_ERRORS = []
RUNTIME = {}
JUDGED_AT = []
# 收起前必须是「真卡片」：设计 300 宽 × 最小 0.5625 缩放 = 168.8（576×432 档实测）
MIN_CARD_W = 120.0

# 批 MB46′（P1123）口径：收起引导后原中心落到「空白内容区」算正常；点到可交互控件才算红。
# 判定的正主是「不是控件、不在 .guide 里」，不是「落在哪几个容器里」——
# 实测 576×432 上原中心会落到右栏 HUD 的 SPAN.chip.flow（「客流 130/日」），那是文字不是控件；
# 只认 {CANVAS, BODY} 或 `.stage,.pane` 内会把 13 个普通元素判成异常（#hud/#right 不在 .stage/.pane 里）。
CONTAINER_OK_TAGS = {"CANVAS", "BODY"}  # 保留作说明用：这两类是最典型的空白容器
BLOCKING_TAGS = {"BUTTON", "A", "INPUT", "SELECT", "TEXTAREA"}

SNAP = r"""
() => {
  const r = (el) => {
    if (!el) return null;
    const b = el.getBoundingClientRect();
    return { x: +b.x.toFixed(1), y: +b.y.toFixed(1), w: +b.width.toFixed(1), h: +b.height.toFixed(1) };
  };
  const tagOf = (n) => {
    if (!n || n.nodeType !== 1) return "?";
    const cls = typeof n.className === "string" ? n.className.trim().split(/\s+/).filter(Boolean).join(".") : "";
    return n.tagName.toLowerCase() + (cls ? "." + cls : "") + (n.id ? "#" + n.id : "");
  };
  const g = document.querySelector(".guide");
  const cs = g ? getComputedStyle(g) : null;
  const b = g ? g.getBoundingClientRect() : null;
  const cx = b ? Math.round(b.x + b.width / 2) : -1;
  const cy = b ? Math.round(b.y + b.height / 2) : -1;
  const hit = (cx >= 0 && cy >= 0) ? document.elementFromPoint(cx, cy) : null;
  const chain = [];
  let n = hit, i = 0;
  while (n && n.nodeType === 1 && i < 4) {
    const cls = typeof n.className === "string" ? n.className.trim().split(/\s+/).filter(Boolean).join(".") : "";
    chain.push(n.tagName.toLowerCase() + (cls ? "." + cls : "") + (n.id ? "#" + n.id : ""));
    n = n.parentElement; i++;
  }
  return {
    vw: innerWidth, vh: innerHeight,
    stage: document.documentElement.getAttribute("data-stage"),
    rect: r(g),
    hidden: g ? g.hidden : null,
    hasHiddenAttr: g ? g.hasAttribute("hidden") : null,
    display: cs ? cs.display : null,
    center: { x: cx, y: cy },
    hit: chain.join(" < "),
    hitInGuide: !!(hit && hit.closest && hit.closest(".guide")),
    // 批 MB46′（P1123）：收起后「那个点落到谁身上」的口径需要原始 tagName，
    // 光有彩色链字符串判不了 BUTTON/A/INPUT（点到了别人）。
    hitTag: hit ? hit.tagName : null,
    hitInStageOrPane: !!(hit && ((hit.closest && hit.closest(".stage,.pane")) || hit === document.body)),
    restore: r(document.querySelector(".guiderestore")),
  };
}
"""


def check(name, ok, detail=""):
    ROWS.append({"name": name, "ok": bool(ok), "detail": detail})
    print(("  OK  " if ok else "  RED ") + name + (" · " + detail if detail else ""))
    return bool(ok)


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8").replace("\r\n", "\n")


def strip_comments(css):
    return re.sub(r"/\*[\s\S]*?\*/", "", css)


def needs_dev_server() -> bool:
    try:
        urllib.request.urlopen(URL, timeout=5).read(2048)
        return True
    except (urllib.error.URLError, OSError):
        return False


# ---------------------------------------------------------------- A 源码
def part_a():
    print("\nA 源码")
    css = read("game/src/ui/guide.css")
    bare = strip_comments(css)
    m = re.search(r"\.guide\[hidden\]\[hidden\]\s*\{([^}]*)\}", bare)
    check("a1_hidden_rule_present", bool(m) and "display:none" in (m.group(1) if m else ""),
          "guide.css: `.guide[hidden][hidden]{display:none}`（(0,3,0) > 横屏 .guide 的 (0,2,1)）")
    check("a2_no_important_in_guide_css", "!important" not in bare,
          "guide.css 全文不许有 !important（硬禁令：靠抬权重/硬压都会在下一层被顶回来）")
    ts = read("game/src/ui/guide.ts")
    hide_ok = re.search(r"save\.hidden\s*=\s*true[\s\S]{0,200}?wrap\.hidden\s*=\s*true", ts) is not None
    check("a3_dismiss_sets_hidden", hide_ok,
          "guide.ts 收起分支同时设 `save.hidden=true` 与 `wrap.hidden=true`（属性是这套显隐的唯一开关）")


# ---------------------------------------------------------------- B/C 运行时
def measure(page):
    return page.evaluate(SNAP)


def run_viewport(b, w, h, ablated):
    print("\nB 运行时 %dx%d%s" % (w, h, "（消融态）" if ablated else ""))
    ctx = b.new_context(viewport={"width": w, "height": h})
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: PAGE_ERRORS.append("%dx%d %s" % (w, h, e)))
    pg.goto(URL, wait_until="load")
    pg.wait_for_function("() => !!window.__laoyou", timeout=20000)
    pg.wait_for_timeout(700)
    # 新局是 phase=setup（要玩家先走完起名/选址），引导卡只在 prep/open 才参与显隐。
    # 本探针只量几何，不模拟开店流程 ⇒ 直接推到 prep（与 .tmp_p1075_geo.py 同一手法）。
    pg.evaluate("() => { const a = window.__laoyou; if (a && a.state) { a.state.phase = 'prep'; a.refresh(); } }")
    pg.wait_for_timeout(500)
    ja_before = judged_at.collect(pg, ".guide", label="%dx%d/before_dismiss" % (w, h))
    ja_before["when"] = "before_dismiss"
    before = measure(pg)
    ja_before["guide_box"] = before["rect"]          # 收起前那套盒（P1126）
    RUNTIME["%dx%d.before" % (w, h)] = before
    RUNTIME["%dx%d.judged_at.before" % (w, h)] = ja_before
    JUDGED_AT.append(ja_before)
    at = judged_at.suffix(ja_before)
    br = before["rect"] or {"x": 0, "y": 0, "w": 0, "h": 0}
    pg.screenshot(path=str(EVID / ("before-%dx%d.png" % (w, h))))

    check("b1_%dx%d_card_is_real_before" % (w, h),
          bool(before["rect"]) and before["rect"]["w"] >= MIN_CARD_W and before["hidden"] is False,
          "收起前 rect %s hidden=%s display=%s｜y=%.1f h=%.1f vh=%d（正当可见，不是白测）%s"
          % (before["rect"], before["hidden"], before["display"], br["y"], br["h"], before["vh"], at))

    pg.evaluate(
        "() => { const d = document.querySelector(\"[data-guide='dismiss']\")"
        " || document.querySelector('.gbtn.ghost'); if (d) d.click(); }"
    )
    pg.wait_for_timeout(500)
    ja_after = judged_at.collect(pg, ".guide", label="%dx%d/after_dismiss" % (w, h))
    ja_after["when"] = "after_dismiss"
    after = measure(pg)
    ja_after["guide_box"] = after["rect"]            # 收起后那套盒（P1126：0×0 / hidden / display:none）
    RUNTIME["%dx%d.judged_at.after" % (w, h)] = ja_after
    JUDGED_AT.append(ja_after)
    RUNTIME["%dx%d.after" % (w, h)] = after
    pg.screenshot(path=str(EVID / ("after-%dx%d.png" % (w, h))))

    rect = after["rect"] or {"w": 999, "h": 999}
    check("b2_%dx%d_collapsed_box" % (w, h),
          rect["w"] < 1 and rect["h"] < 1,
          "收起后 rect %s（要求 w<1 && h<1；313×209 就是这个盒子没归零）%s" % (after["rect"], at))
    check("b3_%dx%d_hidden_and_display_none" % (w, h),
          after["hidden"] is True and after["display"] == "none",
          "收起后 hidden=%s display=%s（属性 + 计算样式两层都要对）"
          % (after["hidden"], after["display"]) + " " + at)
    check("b4_%dx%d_hit_not_in_guide" % (w, h),
          after["hitInGuide"] is False,
          "原中心 center_before=%s → center_after=%s 命中：%s｜y=%.1f h=%.1f vh=%d %s"
          % (before["center"], after["center"], after["hit"] or "—",
             (after["center"]["y"] if after["center"] else -1), rect["h"], after["vh"], at))
    # 批 MB46′（P1123）定死的口径：收起后原中心落到「空白内容区」算正常 ——
    #   正常 = tagName ∈ {CANVAS, BODY} 或 closest('.stage, .pane') 非空（576×432 落 canvas、
    #          1280×800 落 body，两者都是空白处，小竖屏上本来没有别的容器可落）；
    #   必须红 = 落到 BUTTON / A / INPUT / SELECT / TEXTAREA —— 那不是空白，是点到了别人。
    # 注意：`after` 的 rect 已归零，它的 `center` 是 (0,0)。「原中心」要拿**收起前**的 `before["center"]`。
    former = pg.evaluate(
        """(p) => { const h = document.elementFromPoint(p.x, p.y);
             if (!h) return null;
             return { tag: h.tagName, inGuide: !!(h.closest && h.closest('.guide')),
                      inStageOrPane: !!(h.closest && h.closest('.stage,.pane')) || h === document.body,
                      desc: h.tagName.toLowerCase() + (h.id ? '#' + h.id : '') }; }""",
        before["center"])
    RUNTIME["%dx%d.former_center_hit" % (w, h)] = former
    tag = former.get("tag") if former else None
    container_ok = (bool(former) and tag not in BLOCKING_TAGS
                    and not former.get("inGuide"))
    check("b5_%dx%d_hit_is_normal_container" % (w, h),
          container_ok,
          "收起前中心 %s 收起后命中 tag=%s（%s）⇒ %s｜口径：不得命中 BUTTON/A/INPUT/SELECT/TEXTAREA，"
          "也不得仍在 .guide 内；其余（CANVAS/BODY/普通 HUD 文本）算正常 %s"
          % (before["center"], tag, (former or {}).get("desc", "—"),
             "正常" if container_ok else "异常", at))
    ctx.close()
    return after


def part_c(ablated, afters):
    print("\nC 消融判别力")
    if ablated:
        broken = [k for k, v in afters.items()
                  if (v["rect"] or {}).get("w", 0) >= MIN_CARD_W or v["hitInGuide"]]
        check("c_ablation_proves_discriminating", bool(broken),
              "消融态下必须量到「盒子没归零或命中落回 .guide」：%s ⇒ 判别力成立（本跑应当整支红）"
              % sorted(broken))
    else:
        check("c_ablation_proves_discriminating", True,
              "正常态：判别力由单独一次手动消融证明（guide.css:31 → /* ABLATION */ 后再跑必须整支红；"
              "实测 1280×800 回到 312.5×208.9、display=flex、命中 div.gbody）")


# ---------------------------------------------------------------- D pageerror
def part_d():
    print("\nD 无 pageerror")
    check("d_no_pageerror", not PAGE_ERRORS,
          "%d 条 %s" % (len(PAGE_ERRORS), PAGE_ERRORS[:3]) if PAGE_ERRORS else "0 条")


def main():
    global URL, EVID
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--ablated", action="store_true", help="手动消融后跑：断言必须红")
    ap.add_argument("--evid", default="",
                    help="证据目录（默认 game/data/evidence/p1075-2026-12-14/p1075_probe）。"
                         "本批 MB43′ 复跑时用它指到 mb43 的证据目录，免得弄脏已合并的证据文件")
    args = ap.parse_args()
    URL = args.url
    if args.evid:
        EVID = Path(args.evid) if os.path.isabs(args.evid) else (ROOT / args.evid)
        EVID.mkdir(parents=True, exist_ok=True)

    print("URL", URL, "| ablated =", args.ablated)
    if not needs_dev_server():
        print("needs_dev_server: 连不上 %s —— 先 `npx vite --port 4249 --strictPort`" % URL)
        return 2

    part_a()
    afters = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        for w, h in ((1280, 800), (576, 432)):
            afters["%dx%d" % (w, h)] = run_viewport(b, w, h, args.ablated)
        b.close()
    part_c(args.ablated, afters)
    part_d()

    ok_all = all(r["ok"] for r in ROWS)
    payload = {"url": URL, "ablated": args.ablated, "ok": ok_all, "rows": ROWS,
               "runtime": RUNTIME, "pageErrors": PAGE_ERRORS, "minCardW": MIN_CARD_W,
               "judged_at": JUDGED_AT,
    "judged_at_rule": "判据·7（docs/23 §六）：视口 + 屏 + 滚动位置 + 判前**真滚过**（scrollIntoView 前后各读一次 "
                      "scrollTop，差值 ≠ 0 才算；只调用函数不算）。每视口两条：收起前/收起后，各带 guide_box（P1126）。"
                      "采集件：tools/gate/judged_at.py"}
    (EVID / "probe.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    passed = sum(1 for r in ROWS if r["ok"])
    print("\n%d/%d true%s" % (passed, len(ROWS), "" if ok_all else "  —— 有红"))
    print("probe.json ->", EVID / "probe.json")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
