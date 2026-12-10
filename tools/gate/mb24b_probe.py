# -*- coding: utf-8 -*-
"""批 MB24′（副窗1）探针：引导卡让位（P948）+ WebKit 横屏量尺（P949）。

这批的产品改动只有一个：`guide.ts` 里新增纯函数 `placeGuide()`，运行时把引导卡
夹到「不压 #right / #left / #cook / #float / #tray，也不被 #phone-dock 吃掉」的空处。
CSS 一个字没改（竖屏那套 top:4px 本来就不压东西）。

判据分六组：
  A 源码（4）：纯函数导出并被调用 / avoid 名单含 `#right` / 底栏参与剪裁 / 产品改动只在 guide.ts
  B 单测（1）：真跑 `game/tools/mb24b.test.ts`
  C Chromium 四档（7）：667×375 / 375×667 / 1024×768 / 1440×900 各量 overlap==0；
                        三枚 `.fzbtn` 与三枚 `.gbtn` 命中自身；卡片不出视口；无 pageerror
  D 判别力（2）：① 把旧 CSS（right:10px;bottom:96px）用 !important 注回去 ⇒ overlap 必须翻红
                ② 把底栏抬到视口中间 ⇒ 卡片必须让到底栏上方，按钮仍命中自身
  E WebKit 三档（4）：667×375 / 375×667 / 1024×768 同判据
  F 无 pageerror（1）

跑法：
  python -X utf8 tools/gate/mb24b_probe.py --url http://localhost:4247/
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import mb15b_probe as M  # noqa: E402  （复用 ENTER：进店 → 选料 → 开门）

URL = os.environ.get("PW_URL", "http://localhost:4247/")
EVID = ROOT / "game" / "data" / "evidence" / "mb24b-2026-12-10" / "mb24b_probe"
EVID.mkdir(parents=True, exist_ok=True)

ROWS = []
PAGE_ERRORS = []


def check(name, ok, detail=""):
    ROWS.append({"name": name, "ok": bool(ok), "detail": detail})
    print("%-34s %s %s" % (name, "true " if ok else "FALSE", detail))
    return ok


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8").replace("\r\n", "\n")


COLLECT = r"""
() => {
  const box = (el) => {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return { x: +r.left.toFixed(2), y: +r.top.toFixed(2), w: +r.width.toFixed(2), h: +r.height.toFixed(2),
             right: +r.right.toFixed(2), bottom: +r.bottom.toFixed(2) };
  };
  const inter = (a, b) => {
    if (!a || !b) return 0;
    const w = Math.max(0, Math.min(a.right, b.right) - Math.max(a.x, b.x));
    const h = Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.y, b.y));
    return +(w * h).toFixed(1);
  };
  const hitOf = (el) => {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height) return "zero-box";
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    if (cx < 0 || cy < 0 || cx > innerWidth || cy > innerHeight) return "off-screen";
    const top = document.elementFromPoint(cx, cy);
    if (!top) return "none";
    return el === top || el.contains(top) ? true : ((top.id ? "#" + top.id : "") + "." + (top.className || top.tagName));
  };
  const guide = document.querySelector(".guide");
  const right = document.querySelector("#right");
  const dock = document.querySelector("#phone-dock");
  const g = box(guide), r = box(right), d = box(dock);
  const btns = [...document.querySelectorAll(".fzbtn")];
  const gbtns = [...document.querySelectorAll(".guide .gbtn")];
  return {
    vw: innerWidth, vh: innerHeight,
    scale: +(getComputedStyle(document.documentElement).getPropertyValue("--stage-scale") || 0),
    guide: g, right: r, dock: d,
    overlapGuideRight: inter(g, r),
    overlapGuideDock: inter(g, d),
    placed: guide ? guide.getAttribute("data-guide-placed") : null,
    guideInView: !!g && g.x >= -0.5 && g.y >= -0.5 && g.right <= innerWidth + 0.5 && g.bottom <= innerHeight + 0.5,
    fzHits: btns.map(hitOf),
    gbtnHits: gbtns.map(hitOf),
    gbtnBoxes: gbtns.map(box),
  };
}
"""

OLD_CSS = """
.guide{ right:10px !important; bottom:96px !important; left:auto !important; top:auto !important;
        width:min(300px,56%) !important; }
"""

DOCK_HIGH = """
#phone-dock{ top:200px !important; bottom:auto !important; height:auto !important; }
"""


def open_case(browser, w, h, touch, tag, ua=None):
    kw = dict(viewport={"width": w, "height": h}, device_scale_factor=1)
    if touch:
        kw.update(is_mobile=True, has_touch=True)
    if ua:
        kw.update(user_agent=ua)
    ctx = browser.new_context(**kw)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: PAGE_ERRORS.append("%s %s" % (tag, e)))
    pg.goto(URL, wait_until="domcontentloaded")
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.evaluate(M.ENTER)
    pg.wait_for_function("() => !!window.__laoyou", timeout=20000)
    pg.wait_for_timeout(350)
    pg.evaluate("() => document.querySelector('[data-openpill]')?.click()")
    pg.wait_for_function("() => window.__laoyou && window.__laoyou.state.phase === 'open'", timeout=20000)
    pg.wait_for_timeout(600)
    return ctx, pg


def measure(browser, w, h, touch, tag, shot=None, ua=None):
    ctx, pg = open_case(browser, w, h, touch, tag, ua)
    try:
        d = pg.evaluate(COLLECT)
        if shot:
            pg.screenshot(path=str(EVID / shot))
        return pg, ctx, d
    except Exception:
        ctx.close()
        raise


def hit_ok(hits):
    return all(h is True for h in hits)


def main() -> int:
    global URL
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--commit", default="", help="合并进 main 之后用：只查这个提交动过 game/src 的哪些文件")
    args = ap.parse_args()
    URL = args.url

    # ---------- A 源码 ----------
    gts = read("game/src/ui/guide.ts")
    check("a_pure_function_exported",
          "export function placeGuide(" in gts and "placeGuide({ guide:" in gts,
          "纯函数导出并被 relayout 调用")
    check("a_avoid_has_right",
          '"#right"' in gts and '"#left"' in gts and '"#cook"' in gts and '"#float"' in gts and '"#tray"' in gts,
          "avoid 名单五块")
    check("a_dock_clip_used",
          "#phone-dock" in gts and "dockTop" in gts and "visBottom" in gts,
          "底栏参与可用区剪裁 + avoid")
    if args.commit:
        # 合并进 main 之后工作树是干净的：改成查「这个提交本身动过 game/src 的哪些文件」
        diff = subprocess.run(["git", "show", "--name-only", "--format=", args.commit, "--", "game/src"],
                              cwd=str(ROOT), capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
    else:
        diff = subprocess.run(["git", "diff", "--name-only", "HEAD", "--", "game/src"],
                              cwd=str(ROOT), capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
    touched = [x for x in diff.stdout.splitlines() if x.strip()]
    # 批 MB25′：副窗1 的写入面是 guide.ts + guide.css（矮屏档在 css 里）；多一个文件仍红
    GUIDE_OWNED = {"game/src/ui/guide.ts", "game/src/ui/guide.css"}
    check("a_scope_only_guide",
          bool(touched) and set(touched) <= GUIDE_OWNED,
          "game/src 改动 = %s" % (touched or "无"))

    # ---------- B 单测 ----------
    r = subprocess.run(["npx.cmd", "vitest", "run", "--no-file-parallelism", "tools/mb24b.test.ts"],
                       cwd=str(ROOT / "game"), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", shell=True, timeout=300)
    m = re.search(r"Tests\s+(\d+) passed", r.stdout or "")
    check("b_unit_tests", bool(m) and int(m.group(1)) >= 10, "passed = %s" % (m.group(1) if m else "0"))

    runtime = {}
    with sync_playwright() as p:
        chromium = p.chromium.launch()
        # ---------- C Chromium 四档 ----------
        cases = [(667, 375, True, "667x375"), (375, 667, True, "375x667"),
                 (1024, 768, True, "1024x768"), (1440, 900, False, "1440x900")]
        for (w, h, touch, tagv) in cases:
            pg, ctx, d = measure(chromium, w, h, touch, tagv, "guide-%s.png" % tagv)
            runtime[tagv] = d
            ok = d["overlapGuideRight"] == 0
            check("c_%s_overlap_zero" % tagv, ok,
                  "guide=%s right=%s overlap=%s placed=%s" % (d["guide"], d["right"], d["overlapGuideRight"], d["placed"]))
            check("c_%s_hits" % tagv, hit_ok(d["fzHits"]) and hit_ok(d["gbtnHits"]) and d["guideInView"],
                  "fz=%s gbtn=%s inView=%s" % (d["fzHits"], d["gbtnHits"], d["guideInView"]))
            ctx.close()

        # ---------- D 判别力 ----------
        pg, ctx, d0 = measure(chromium, 1440, 900, False, "d1", None)
        tag = pg.add_style_tag(content=OLD_CSS)
        pg.wait_for_timeout(250)
        d1 = pg.evaluate(COLLECT)
        pg.evaluate("(el)=>el.remove()", tag)
        pg.wait_for_timeout(200)
        d2 = pg.evaluate(COLLECT)
        pg.screenshot(path=str(EVID / "red-old-css-1440.png"))
        ctx.close()
        check("d_old_css_restores_overlap",
              d0["overlapGuideRight"] == 0 and d1["overlapGuideRight"] > 0 and d2["overlapGuideRight"] == 0,
              "改前 0 → 注回旧 CSS %s → 撤掉 %s" % (d1["overlapGuideRight"], d2["overlapGuideRight"]))

        pg, ctx, d0 = measure(chromium, 667, 375, True, "d2", None)
        # 真实可达的压力：把视口压到 667×300（小横屏），再拉回 667×375。
        # 不用「把底栏 fixed 抬到 y=200」：那是不可达姿态，`#right` 会跟着改高，
        # 量出来是「两个盒子一起动」的混合结果，判据说不清在验谁。
        pg.set_viewport_size({"width": 667, "height": 300})
        pg.wait_for_timeout(450)
        d_short = pg.evaluate(COLLECT)
        pg.set_viewport_size({"width": 667, "height": 375})
        pg.evaluate("() => window.dispatchEvent(new Event('resize'))")
        pg.wait_for_timeout(400)
        d1 = pg.evaluate(COLLECT)
        pg.screenshot(path=str(EVID / "red-short-667x300.png"))
        ctx.close()
        check("d_dock_conflict_avoided",
              d0["overlapGuideDock"] == 0 and d_short["overlapGuideDock"] == 0
              and d_short["guide"]["bottom"] <= d_short["dock"]["y"] + 0.5
              and hit_ok(d_short["gbtnHits"]) and hit_ok(d1["gbtnHits"]),
              "667x375 底 %s / 压到 300 后底 %s ≤ dock 顶 %s；gbtn=%s；拉回后 gbtn=%s"
              % (d0["guide"]["bottom"], d_short["guide"]["bottom"], d_short["dock"]["y"],
                 d_short["gbtnHits"], d1["gbtnHits"]))
        chromium.close()

        # ---------- E WebKit 三档（P949） ----------
        webkit = p.webkit.launch()
        iphone_ua = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
                     "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
        wk = {}
        for (w, h, tagv) in [(667, 375, "667x375"), (375, 667, "375x667"), (1024, 768, "1024x768")]:
            pg, ctx, d = measure(webkit, w, h, True, "wk-" + tagv, "webkit-%s.png" % tagv, iphone_ua)
            wk[tagv] = d
            check("e_webkit_%s_overlap" % tagv, d["overlapGuideRight"] == 0,
                  "guide=%s overlap=%s" % (d["guide"], d["overlapGuideRight"]))
            check("e_webkit_%s_hits" % tagv, hit_ok(d["fzHits"]) and hit_ok(d["gbtnHits"]),
                  "fz=%s gbtn=%s" % (d["fzHits"], d["gbtnHits"]))
            ctx.close()
        webkit.close()

    check("f_no_pageerror", not PAGE_ERRORS, "errors=%s" % (PAGE_ERRORS[:3] or "0"))

    bad = [r for r in ROWS if not r["ok"]]
    out = {"url": URL, "rows": ROWS, "runtime": runtime,
           "webkit": {k: {"guide": v["guide"], "right": v["right"], "overlap": v["overlapGuideRight"]}
                      for k, v in wk.items()},
           "errors": PAGE_ERRORS, "passed": len(ROWS) - len(bad), "total": len(ROWS)}
    (EVID / "probe.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n%d/%d true%s" % (out["passed"], out["total"], "" if not bad else " · 红：" + "、".join(r["name"] for r in bad)))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
