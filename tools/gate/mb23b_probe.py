# -*- coding: utf-8 -*-
"""批 MB23′（副窗1）探针：横屏 .fzbtn（P910）。

这批的结论是「**没量过，量了是好的**」：1440×900 / 1280×720 两档不改一行产品代码就达标，
667×375 被 P921（`#phone-dock` 高 456 > 视口 375）盖着 —— 那是主窗在修的底栏环路，不是按钮。

判据分五组：
  A 源码（3）：地板在 `.fzbtn` 上 / 三枚按钮都在 `#right` 里 / 横屏竖排、横排只在竖屏守卫块
  B 单测（1）：真跑 `tools/mb23b.test.ts`
  C 运行时（5）：1440×900、1280×720 各三枚 w/h/命中/字号/不重叠；667×375 是**状态判据**
                （底栏还有病 ⇒ 只要求「挡它的是底栏」并记读数；病好了 ⇒ 必须全绿）；
                引导卡那一档复现主窗 §2 的 `hitSelf=False`（挡它的是 `.guide`，按 Esc 后命中自身）
  D 判别力（2）：注掉 `.fzbtn{min-height}` ⇒ 1440 与 1280 的高度都必须塌回 <44
  E 无 pageerror（1）

跑法：python -X utf8 tools/gate/mb23b_probe.py --url http://localhost:4247/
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
EVID = ROOT / "game" / "data" / "evidence" / "mb23b-2026-12-10" / "mb23b_probe"
EVID.mkdir(parents=True, exist_ok=True)

TAP_MIN = 44.0
TOL = 0.6          # max(44px…) 经 transform: scale() 会有 0.01–0.02 亚像素（MB8′ 踩过）
FONT_MIN = 13.5

ROWS = []
PAGE_ERRORS = []
RUNTIME = {}


def check(name, ok, detail=""):
    ROWS.append({"name": name, "ok": bool(ok), "detail": detail})
    print(("  OK  " if ok else "  RED ") + name + (" · " + detail if detail else ""))
    return bool(ok)


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8").replace("\r\n", "\n")


def strip_css_comments(css):
    return re.sub(r"/\*[\s\S]*?\*/", "", css)


def rule_bodies(css, selector):
    out, at = [], css.find(selector)
    while at >= 0:
        open_at = css.find("{", at)
        close_at = css.find("}", open_at)
        if open_at < 0 or close_at < 0:
            break
        out.append(css[open_at + 1:close_at])
        at = css.find(selector, close_at)
    return out


# ---------------- A 组：源码 ----------------

def part_a():
    css = strip_css_comments(read("game/src/ui/hud.css"))
    hud = read("game/src/ui/hud.ts")

    body = (rule_bodies(css, ".fzbtn {") or [""])[0]
    has_floor = "min-height: var(--tap-floor, max(44px, var(--tap-min)))" in body
    check("a_floor_on_fzbtn", has_floor and "pointer-events: auto" in body and "!important" not in body,
          "地板在 `.fzbtn` 上 路 pointer-events:auto 路 无 !important")

    from_at = hud.find('id="right"')
    to_at = hud.find('id="float"')
    right = hud[from_at:to_at] if 0 <= from_at < to_at else ""
    n = len(re.findall(r'class="fzbtn', right))
    ok3 = all(k in right for k in ('class="fzacts"', "data-frenzy-open",
                                   'data-shift="serve"', 'data-shift="pull"')) and n == 3
    check("a_three_buttons_in_right", ok3, "`#right` 里 %d 枚 .fzbtn 路 三个 data 属性齐" % n)

    acts = (rule_bodies(css, ".fzacts {") or [""])[0]
    portrait = rule_bodies(css, 'html[data-stage="portrait"] #right .frenzy {')
    # 批 MB46′ 换口径：原判据要求竖屏守卫块里**字面写着** `flex-wrap: nowrap`，且全文件恰好 1 处。
    # 实测现状是 `.frenzy` 不再声明 wrap（flex 的默认值就是 nowrap，行为一致），那一处 nowrap 已挪去
    # 日记标题行（MB32′）。按字面量判会把「默认值」判成错。改成按**语义**判：竖屏块里不许出现
    # `flex-wrap: wrap`（出现就是把三颗按钮又允许换行）。
    portrait_no_wrap = bool(portrait) and not any("flex-wrap: wrap" in b for b in portrait)
    ok_dir = ("flex-direction: column" in acts
              and portrait_no_wrap
              and "width: 100%" in body)
    check("a_landscape_vertical", ok_dir,
          "`.fzacts` 列方向 路 竖屏 `.frenzy` 不换行（显式 nowrap 或默认值均可） 路 `.fzbtn` 宽 100%%"
          " ｜竖屏块 %d 段、wrap 字面 %s"
          % (len(portrait), "有" if any("flex-wrap: wrap" in b for b in portrait) else "无"))


# ---------------- B 组：单测 ----------------

def part_b():
    proc = subprocess.run(
        ["npx.cmd", "vitest", "run", "--no-file-parallelism", "tools/mb23b.test.ts"],
        cwd=str(ROOT / "game"), capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=300, shell=True,
    )
    out = proc.stdout + proc.stderr
    m = re.search(r"Tests\s+(\d+) passed", out)
    passed = int(m.group(1)) if m else 0
    failed = re.search(r"Tests\s+.*?(\d+) failed", out)
    check("b_unit_tests", passed >= 3 and not failed,
          "%d passed（地板 / 三枚在 #right / 横屏竖排 / [hidden]）%s"
          % (passed, " · 有 failed" if failed else ""))


# ---------------- 运行时公共 ----------------

MEASURE = r"""
() => {
  const stage = document.querySelector('#stage');
  const m = new DOMMatrix(getComputedStyle(stage).transform);
  const scale = m.a || 1;
  const btns = [...document.querySelectorAll('.fzbtn')].map((b, i) => {
    const r = b.getBoundingClientRect();
    const cx = Math.round(r.left + r.width / 2);
    const cy = Math.round(r.top + r.height / 2);
    const hit = document.elementFromPoint(cx, cy);
    const chain = [];
    let n = hit;
    while (n && chain.length < 4) { chain.push(n.tagName + (n.id ? '#' + n.id : '') + (n.className ? '.' + String(n.className).split(' ')[0] : '')); n = n.parentElement; }
    const cs = getComputedStyle(b);
    return { i, label: (b.textContent || '').trim().slice(0, 10),
             x: +r.left.toFixed(1), y: +r.top.toFixed(1), w: +r.width.toFixed(2), h: +r.height.toFixed(2),
             right: +r.right.toFixed(1), bottom: +r.bottom.toFixed(1),
             hitSelf: !!(hit && (hit === b || b.contains(hit))),
             hitTag: hit ? hit.tagName + '.' + String(hit.className || '').split(' ')[0] : null,
             hitChain: chain,
             fontScreen: +(parseFloat(cs.fontSize) * scale).toFixed(2),
             inView: r.left >= -0.6 && r.top >= -0.6 && r.right <= innerWidth + 0.6 && r.bottom <= innerHeight + 0.6,
             disabled: !!b.disabled, hidden: b.hidden };
  });
  const pairs = [];
  for (let a = 0; a < btns.length; a++) for (let b = a + 1; b < btns.length; b++) {
    const A = btns[a], B = btns[b];
    const w = Math.min(A.right, B.right) - Math.max(A.x, B.x);
    const h = Math.min(A.bottom, B.bottom) - Math.max(A.y, B.y);
    pairs.push(+(Math.max(0, w) * Math.max(0, h)).toFixed(2));
  }
  const dock = document.querySelector('#phone-dock');
  const dockR = dock ? dock.getBoundingClientRect() : null;
  const g = document.querySelector('.guide');
  const gr = g ? g.getBoundingClientRect() : null;
  return { scale: +scale.toFixed(4), stage: document.documentElement.getAttribute('data-stage'),
           vw: innerWidth, vh: innerHeight, btns, pairs,
           dock: dock ? { mode: dock.getAttribute('data-mode'), h: +dockR.height.toFixed(1),
                          top: +dockR.top.toFixed(1), bottom: +dockR.bottom.toFixed(1) } : null,
           guide: g ? { hidden: g.hidden, x: +gr.left.toFixed(1), y: +gr.top.toFixed(1),
                        w: +gr.width.toFixed(1), h: +gr.height.toFixed(1) } : null };
}
"""

PIN = """
() => {
  const s = window.__laoyou && window.__laoyou.state;
  if (!s) return 'no-state';
  if (s.frenzy) s.frenzy.gauge = 40;   // 60 是手动门槛，40 只影响文案，不影响按钮尺寸
  window.__laoyou.refresh();
  return 'ok';
}
"""


def open_case(browser, w, h, mobile=False, skip_guide=True):
    kw = dict(viewport={"width": w, "height": h})
    if mobile:
        kw.update(is_mobile=True, has_touch=True, device_scale_factor=2)
    ctx = browser.new_context(**kw)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: PAGE_ERRORS.append("%dx%d %s" % (w, h, e)))
    pg.goto(URL, wait_until="domcontentloaded")
    pg.wait_for_selector(".sitecard", timeout=20000)
    pg.evaluate(M.ENTER)
    pg.wait_for_timeout(400)
    pg.evaluate("() => document.querySelector('[data-openpill]')?.click()")
    pg.wait_for_function("() => window.__laoyou && window.__laoyou.state.phase === 'open'", timeout=15000)
    if skip_guide:
        pg.evaluate("() => { const k = document.querySelector('[data-guide-skip]'); if (k) k.click(); }")
        pg.wait_for_timeout(250)
    pg.evaluate(PIN)
    pg.wait_for_timeout(400)
    return ctx, pg


def boxes_ok(d, font=True):
    """三枚全部：宽高 ≥44（容差 0.6）、命中自身、在视口内、字号 ≥13.5、两两不重叠。

    font=False 时不查字号 —— 667×375 上整块舞台只有 0.3346 倍，20 舞台 px 的字落到屏幕上
    是 6.69 px，那是「小横屏整屏不可读」的账（新缺口 P950），不是这三枚按钮的账。
    """
    bad = []
    for b in d["btns"]:
        if b["w"] < TAP_MIN - TOL:
            bad.append("%s 宽 %.2f" % (b["label"], b["w"]))
        if b["h"] < TAP_MIN - TOL:
            bad.append("%s 高 %.2f" % (b["label"], b["h"]))
        if not b["hitSelf"]:
            bad.append("%s 命中 %s" % (b["label"], b["hitTag"]))
        if not b["inView"]:
            bad.append("%s 出视口" % b["label"])
        if font and b["fontScreen"] < FONT_MIN - TOL:
            bad.append("%s 字号 %.2f" % (b["label"], b["fontScreen"]))
    if any(a > 0 for a in d["pairs"]):
        bad.append("重叠 %s" % d["pairs"])
    return bad


def brief(d):
    return " 路 ".join("%s %.2f×%.2f 命%s 字%.2f" % (b["label"], b["w"], b["h"],
                                                    "自" if b["hitSelf"] else b["hitTag"],
                                                    b["fontScreen"]) for b in d["btns"])


# ---------------- C 组：运行时 ----------------

def part_c(browser):
    # 1440×900
    ctx, pg = open_case(browser, 1440, 900)
    d = pg.evaluate(MEASURE)
    RUNTIME["1440x900"] = d
    bad = boxes_ok(d)
    check("c_1440_hit", not bad, "%.2f×%.2f 三枚 路 %s" % (d["btns"][0]["w"], d["btns"][0]["h"], brief(d)) if not bad else "；".join(bad))
    pg.screenshot(path=str(EVID / "fzbtn-1440x900.png"))
    ctx.close()

    # 1280×720
    ctx, pg = open_case(browser, 1280, 720)
    d = pg.evaluate(MEASURE)
    RUNTIME["1280x720"] = d
    bad = boxes_ok(d)
    check("c_1280_hit", not bad, "%.2f×%.2f 三枚 路 %s" % (d["btns"][0]["w"], d["btns"][0]["h"], brief(d)) if not bad else "；".join(bad))
    pg.screenshot(path=str(EVID / "fzbtn-1280x720.png"))
    ctx.close()

    # 667×375：状态判据 —— 底栏病还在就只验「挡它的确实是底栏」，病好了就必须全绿
    ctx, pg = open_case(browser, 667, 375, mobile=True)
    d = pg.evaluate(MEASURE)
    RUNTIME["667x375"] = d
    dock = d["dock"]
    # 病征是「底栏比视口还高」（456 > 375 ⇒ top 被顶到 -81），不是 bottom 越界
    dock_bug = bool(dock and dock["h"] > d["vh"] + 0.6)
    blocked = all(not b["hitSelf"] for b in d["btns"])
    by_dock = all(any("phone-dock" in c.lower() for c in b["hitChain"]) for b in d["btns"])
    if dock_bug:
        ok = blocked and by_dock
        detail = ("底栏病仍在：dock h %.1f > 视口 %d，三枚被它盖住（P921，主窗在修）路 "
                  "%s" % (dock["h"], d["vh"], brief(d)))
    else:
        # 判据只看「点得到 + 尺寸够」：小横屏的字号是整块舞台缩放的账（P950），不是按钮的账
        bad = boxes_ok(d, font=False)
        ok = not bad
        detail = ("底栏已修：dock %.1f 路 %s 路 字号 %.2f（整块舞台 %.4f 倍，另记 P950）"
                  % (dock["h"], "全绿" if ok else "；".join(bad), d["btns"][0]["fontScreen"],
                     d["scale"]))
    check("c_667_state", ok, detail)
    pg.screenshot(path=str(EVID / "fzbtn-667x375.png"))
    ctx.close()

    # 引导卡那一档：复现主窗 §2 的 hitSelf=False，再证明按掉引导卡就命中自身
    ctx, pg = open_case(browser, 1440, 900, skip_guide=False)
    d_guide = pg.evaluate(MEASURE)
    RUNTIME["1440x900_guide"] = d_guide
    # 批 MB46′ 定性（a）：断言前提过时，不是回归 —— 见 docs/引导卡结案MB46′-2026-12-14.md。
    # 当年（2026-12-10）引导卡固定压在右下底栏；MB24′ 的 placeGuide() 之后卡片绕开锚点，
    # 1440×900 实测与三颗 .fzbtn 交叠 0 px²（卡 351.57×209.73 @417.6,72.6），命中链 6 层直落
    # BUTTON.fzbtn，卡中心仍可命中 DIV.gbody（它是可命中的真卡片，只是被摆开了）。
    # 新判据：卡**可见** ⇒ 三颗按钮既不许被盖（交叠 0）又必须各自命中自身；收起后同样命中自身。
    def _ov(b, g):
        if not g or g["w"] <= 0:
            return 0.0
        w = min(b["right"], g["x"] + g["w"]) - max(b["x"], g["x"])
        h = min(b["bottom"], g["y"] + g["h"]) - max(b["y"], g["y"])
        return round(max(0.0, w) * max(0.0, h), 2)

    gbox = d_guide.get("guide")
    overlaps = [_ov(b, gbox) for b in d_guide["btns"]]
    self_vis = [b["hitSelf"] for b in d_guide["btns"]]
    card_visible = bool(gbox) and not gbox["hidden"] and gbox["w"] > 0
    pg.evaluate("() => { const k = document.querySelector('[data-guide-skip]'); if (k) k.click(); }")
    pg.wait_for_timeout(300)
    d_after = pg.evaluate(MEASURE)
    RUNTIME["1440x900_after_skip"] = d_after
    self_after = all(b["hitSelf"] for b in d_after["btns"])
    check("c_guide_is_the_old_blocker",
          card_visible and all(o == 0 for o in overlaps) and all(self_vis) and self_after,
          "卡可见=%s 交叠 %s px² ｜ 可见时命中 %s 自身 %s ｜ 按掉后全自身 %s"
          % (card_visible, overlaps, [b["hitTag"] for b in d_guide["btns"]], self_vis, self_after))
    pg.screenshot(path=str(EVID / "fzbtn-1440-guide-on.png"))
    ctx.close()

    # 字号地板单列一条（1440 与 1280 都要 ≥13.5 屏幕 px）
    f1440 = min(b["fontScreen"] for b in RUNTIME["1440x900"]["btns"])
    f1280 = min(b["fontScreen"] for b in RUNTIME["1280x720"]["btns"])
    check("c_font_floor", f1440 >= FONT_MIN - TOL and f1280 >= FONT_MIN - TOL,
          "1440 最小 %.2f 路 1280 最小 %.2f（地板 %.1f）" % (f1440, f1280, FONT_MIN))


# ---------------- D 组：判别力 ----------------

def part_d(browser):
    for tag, w, h in (("1440", 1440, 900), ("1280", 1280, 720)):
        ctx, pg = open_case(browser, w, h)
        before = pg.evaluate(MEASURE)
        tag_el = pg.add_style_tag(content=".fzbtn{min-height:0 !important}")
        pg.wait_for_timeout(200)
        after = pg.evaluate(MEASURE)
        pg.evaluate("(el) => el.remove()", tag_el)
        ok = (before["btns"][0]["h"] >= TAP_MIN - TOL) and (after["btns"][0]["h"] < TAP_MIN - TOL)
        check("d_floor_removed_%s" % tag, ok,
              "改前 %.2f 路 注掉地板后 %.2f（阈值 %.1f）"
              % (before["btns"][0]["h"], after["btns"][0]["h"], TAP_MIN))
        RUNTIME["disc_%s" % tag] = {"before": before["btns"][0]["h"], "after": after["btns"][0]["h"]}
        if tag == "1440":
            pg.screenshot(path=str(EVID / "red-no-floor-1440.png"))
        ctx.close()


# ---------------- E 组 ----------------

def part_e():
    check("e_no_pageerror", not PAGE_ERRORS, "%d 条 路 %s" % (len(PAGE_ERRORS), PAGE_ERRORS[:3]) if PAGE_ERRORS else "0 条")


def main():
    global URL
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    args = ap.parse_args()
    URL = args.url

    print("URL", URL)
    part_a()
    part_b()
    with sync_playwright() as p:
        b = p.chromium.launch()
        part_c(b)
        part_d(b)
        b.close()
    part_e()

    ok_all = all(r["ok"] for r in ROWS)
    payload = {"url": URL, "ok": ok_all, "rows": ROWS, "runtime": RUNTIME,
               "pageErrors": PAGE_ERRORS, "tol": TOL, "tapMin": TAP_MIN, "fontMin": FONT_MIN}
    (EVID / "probe.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    passed = sum(1 for r in ROWS if r["ok"])
    print("\n%d/%d true%s" % (passed, len(ROWS), "" if ok_all else "  —— 有红"))
    print("probe.json ->", EVID / "probe.json")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
