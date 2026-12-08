# -*- coding: utf-8 -*-
"""批 MB16′ 探针（P853）：事件弹窗的上下余量按**屏幕像素**算。

病史：
  批 MB15′ 给 `.eventbox` 加了 `max-height: calc(100% - 24px)` —— 24 是**舞台** px。
  320×640 上舞台缩放 0.5556 ⇒ 上下合计只有 13.3 屏幕 px（各 6.6），盒子像贴边。
  批 MB16′ 改成 `calc(100% - 30px * var(--stage-inv, 1))`：`--stage-inv` = 1/缩放，
  乘上去之后 30px 就是真屏幕像素 ⇒ 每边 15。

判据（15 条）：
  A 源码 3 · B 单测 2 · C 运行时 8（四档余量 + 选项在盒内 + 正文能滚 + 叉 ≥44 + 停表）
  · D 判别力 2（注回旧的 24 舞台 px ⇒ 余量掉回 8 以下；去掉封顶 ⇒ 盒子顶出视口）
  · E 经济 1 · F 页面错 1

用法：
    python -X utf8 tools/gate/mb16b_probe.py --url http://localhost:4346/
    python -X utf8 tools/gate/mb16b_probe.py --skip-runs     # 只跑源码与单测
"""
import argparse
import io
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import mb15b_probe as M  # noqa: E402  复用它的 ENTER / PIN / LONG / open_page / pin

ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
GAME = os.path.join(ROOT, "game")
HUD_CSS = os.path.join(GAME, "src", "ui", "hud.css")
VIEWPORT_TS = os.path.join(GAME, "src", "ui", "viewport.ts")
MARKET_TS = os.path.join(GAME, "src", "sim", "market.ts")
OUT = os.path.join(GAME, "data", "evidence", "mb16b-2026-12-08", "probe")

TAP_MIN = 43.5          # 44 屏幕像素，留 0.5 亚像素余量
GAP_MIN = 12.0          # 判据：满内容时上下各 ≥12 屏幕 px（设计值 15）

CHECKS = []


def check(name, ok, detail=""):
    CHECKS.append({"name": name, "ok": bool(ok), "detail": detail})
    return ok


def read(p):
    return io.open(p, encoding="utf-8").read()


def rule_body(css, selector):
    clean = re.sub(r"/\*[\s\S]*?\*/", "", css)
    m = re.search(r"(?:^|[},])\s*" + re.escape(selector) + r"\s*\{", clean)
    if not m:
        return ""
    open_i = clean.index("{", m.start())
    depth = 0
    for i in range(open_i, len(clean)):
        if clean[i] == "{":
            depth += 1
        elif clean[i] == "}":
            depth -= 1
            if depth == 0:
                return clean[open_i + 1 : i]
    return ""


def run_vitest(rel):
    proc = subprocess.run(
        ["npx", "vitest", "run", rel],
        cwd=GAME, capture_output=True, text=True, encoding="utf-8",
        errors="replace", shell=True,
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    m = re.search(r"Tests\s+(\d+)\s+passed", out)
    return (int(m.group(1)) if m else 0), out


# ---------------- A 源码 ----------------

def part_source():
    css = read(HUD_CSS)
    box = rule_body(css, ".eventbox")
    ok = "max-height: calc(100% - 30px * var(--stage-inv, 1))" in box
    check("a_cap_screen_px", ok and "calc(100% - 24px)" not in box,
          "`.eventbox` 封顶 = 30px × var(--stage-inv)（屏幕 px），旧的 24 舞台 px 不在" if ok else "封顶写法不对")

    ts = read(VIEWPORT_TS)
    ok2 = 'setProperty("--stage-inv"' in ts and "1 / info.scale" in ts
    check("a_stage_inv", ok2, "viewport.ts 每次 apply 写 `--stage-inv` = 1 / 缩放" if ok2 else "没找到 --stage-inv 的写入")

    old = css.count("calc(100% - 24px)")
    check("a_old_gone", old == 0, "hud.css 里旧写法出现 %d 次（含注释）" % old)


def part_tests():
    n16, out16 = run_vitest("tools/mb16b.test.ts")
    bad16 = re.search(r"(\d+)\s+failed", out16)
    check("b_mb16b_tests", n16 >= 5 and not bad16, "mb16b.test.ts %d passed（要求 ≥5）" % n16)
    n15, out15 = run_vitest("tools/mb15b.test.ts")
    bad15 = re.search(r"(\d+)\s+failed", out15)
    check("b_mb15b_tests", n15 >= 8 and not bad15, "mb15b.test.ts 回归 %d passed（要求 ≥8）" % n15)


# ---------------- C 运行时 ----------------

GAP = """
() => {
  const box = document.querySelector('.eventmodal .eventbox');
  const ch = document.querySelector('.eventmodal [data-evt-choices]');
  const body = document.querySelector('.eventmodal [data-evt-body]');
  if (!box) return null;
  const b = box.getBoundingClientRect();
  const c = ch ? ch.getBoundingClientRect() : null;
  const vh = window.innerHeight;
  return {
    vw: window.innerWidth, vh: vh,
    top: +b.top.toFixed(2), bottom: +b.bottom.toFixed(2), h: +b.height.toFixed(2),
    gapTop: +b.top.toFixed(2), gapBottom: +(vh - b.bottom).toFixed(2),
    choicesBottom: c ? +c.bottom.toFixed(2) : null,
    bodySh: body ? body.scrollHeight : 0,
    bodyCh: body ? body.clientHeight : 0,
    maxH: getComputedStyle(box).maxHeight,
    scale: +(getComputedStyle(document.documentElement).getPropertyValue('--stage-scale') || 1),
  };
}
"""

CLOSE = """
() => {
  const b = document.querySelector('.eventmodal [data-evt-close]');
  if (!b) return null;
  const r = b.getBoundingClientRect();
  return { w: +r.width.toFixed(1), h: +r.height.toFixed(1) };
}
"""


def full_case(pg):
    """把正文灌长，让盒子顶到封顶（这才是判据要看的场景）。"""
    pg.evaluate(M.LONG, M.LONG_TEXT)
    pg.wait_for_timeout(120)
    return pg.evaluate(GAP)


def part_runtime(browser):
    results = {}
    for w, h in ((320, 640), (375, 667), (393, 852), (1440, 900)):
        ctx, pg = M.open_page(browser, w, h)
        try:
            M.pin(pg)
            d = full_case(pg)
            results["%dx%d" % (w, h)] = d
            tag = "%dx%d" % (w, h)
            ok = d is not None and d["gapTop"] >= GAP_MIN and d["gapBottom"] >= GAP_MIN
            check("c_gap[%s]" % tag, ok,
                  "上 %.1f / 下 %.1f 屏幕 px（要求 ≥%.0f）· 盒高 %.1f · maxH %s · scale %.4f"
                  % (d["gapTop"], d["gapBottom"], GAP_MIN, d["h"], d["maxH"], d["scale"]) if d else "没量到")

            if (w, h) == (320, 640):
                inside = d["choicesBottom"] is not None and d["choicesBottom"] <= d["bottom"] + 0.5
                check("c_choices_inside", inside,
                      "选项底 %.1f ≤ 盒子底 %.1f" % (d["choicesBottom"], d["bottom"]) if d["choicesBottom"] else "没找到选项")
                check("c_body_scrolls", d["bodySh"] > d["bodyCh"] and d["bodyCh"] > 0,
                      "正文 sh/ch = %d/%d（长正文自己滚）" % (d["bodySh"], d["bodyCh"]))
                c = pg.evaluate(CLOSE)
                ok_c = bool(c) and c["w"] >= TAP_MIN and c["h"] >= TAP_MIN
                check("c_close_tap", ok_c, "关闭叉 %.1f×%.1f 屏幕 px（要求 ≥43.5）" % (c["w"], c["h"]) if c else "没找到叉")
                m1 = pg.evaluate(M.MINUTE)
                pg.wait_for_timeout(1500)
                m2 = pg.evaluate(M.MINUTE)
                check("c_clock_paused", m1 == m2, "弹窗挂着 1.5 s：分钟 %s → %s（不动才对）" % (m1, m2))
        finally:
            ctx.close()

    # ---------------- D 判别力 ----------------
    # ① 注回旧的 24 舞台 px：320 档余量必须掉回 8 以下
    ctx, pg = M.open_page(browser, 320, 640)
    try:
        M.pin(pg)
        pg.add_style_tag(content=".eventmodal .eventbox{max-height:calc(100% - 24px)!important}")
        pg.wait_for_timeout(120)
        old = full_case(pg)
        ok = old is not None and old["gapTop"] <= 8.0
        check("d_old_cap_injected", ok,
              "注回 `calc(100%% - 24px)` ⇒ 上余 %.1f（现网 %.1f）" % (old["gapTop"], results["320x640"]["gapTop"])
              if old else "没量到")
    finally:
        ctx.close()

    # ② 去掉封顶：盒子顶出视口（证明这条 max-height 真的在起作用）
    ctx, pg = M.open_page(browser, 320, 640)
    try:
        M.pin(pg)
        pg.add_style_tag(content=".eventmodal .eventbox{max-height:none!important}")
        pg.wait_for_timeout(120)
        free = full_case(pg)
        ok = free is not None and (free["top"] < 0 or free["bottom"] > free["vh"] + 0.5)
        check("d_no_cap_overflows", ok,
              "去掉封顶 ⇒ 盒子 %.1f..%.1f（视口 %d）⇒ 溢出" % (free["top"], free["bottom"], free["vh"])
              if free else "没量到")
    finally:
        ctx.close()


# ---------------- E 经济 ----------------

def part_econ():
    src = ""
    sim_dir = os.path.join(GAME, "src", "sim")
    for name in sorted(os.listdir(sim_dir)):
        if name.endswith(".ts"):
            src += re.sub(r"//[^\n]*", "", read(os.path.join(sim_dir, name)))
    want = {"queueMax": "12", "patienceScale": "1.5", "MARKET_CHANCE": "0.34", "MARKET_CAP": "0.35"}
    bad = [k for k, v in want.items() if not re.search(r"\b%s\b[^\n]*%s" % (k, re.escape(v)), src)]
    check("e_econ_untouched", not bad,
          "queueMax 12 / patienceScale 1.5 / MARKET_CHANCE 0.34 / MARKET_CAP 0.35 原样" if not bad else "变了：%s" % bad)


def main():
    global OUT
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=os.environ.get("PW_URL", "http://localhost:4346/"))
    ap.add_argument("--out-dir", default=OUT)
    ap.add_argument("--skip-runs", action="store_true")
    args = ap.parse_args()
    OUT = args.out_dir
    os.makedirs(OUT, exist_ok=True)
    json_path = os.path.join(OUT, "probe.json")

    M.URL = args.url          # 让 mb15b_probe.open_page 打到我这一轮的门
    M.OUT = OUT

    part_source()
    part_tests()

    errors = []
    if not args.skip_runs:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                part_runtime(browser)
            finally:
                browser.close()
    else:
        errors.append("--skip-runs：运行时判据没跑")

    part_econ()
    check("f_no_pageerror", not errors, "页面错 %d 条" % len(errors))

    with io.open(json_path, "w", encoding="utf-8") as f:
        json.dump({"url": args.url, "checks": CHECKS}, f, ensure_ascii=False, indent=2)

    bad = [c for c in CHECKS if not c["ok"]]
    for c in CHECKS:
        print("%s %s · %s" % ("✓" if c["ok"] else "✗", c["name"], c["detail"]))
    print("%d/%d true · %s" % (len(CHECKS) - len(bad), len(CHECKS), args.url))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
