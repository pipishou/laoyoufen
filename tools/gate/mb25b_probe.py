# -*- coding: utf-8 -*-
"""批 MB25′ 探针：引导卡落点稳定（P963）/ 自动避让（P964）/ 重算（P965）。

用法：
    python -X utf8 tools/gate/mb25b_probe.py --url http://localhost:4247/

判据全部是**状态判据**（同一 phase 内自比），不写死历史坐标：
浏览器缩放/字号变了也不会假红，只有真的退化才红。
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
GUIDE_TS = os.path.join(GAME, "src", "ui", "guide.ts")
GUIDE_CSS = os.path.join(GAME, "src", "ui", "guide.css")
EVID = os.path.join(GAME, "data", "evidence", "mb25b-2026-12-11")

VIEWPORTS = [
    # 名称、宽、高、触屏
    ("1440x900", 1440, 900, False),
    ("1024x768", 1024, 768, False),
    ("667x375", 667, 375, True),
    ("375x667", 375, 667, True),
]
MIN_BTN = 44.0
TOL = 1.0

results = []


def add(name, ok, note=""):
    results.append({"name": name, "ok": bool(ok), "note": str(note)})
    print("%-34s %s %s" % (name, "PASS" if ok else "FAIL", note))
    return ok


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read().replace("\r\n", "\n")


def strip_comments(src):
    """去掉 /* */ 与 // 注释（保留字符串里的内容：本批判据里有 CSS 串）"""
    out = []
    i = 0
    n = len(src)
    while i < n:
        c = src[i]
        if c == "/" and i + 1 < n and src[i + 1] == "*":
            j = src.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        if c == "/" and i + 1 < n and src[i + 1] == "/":
            j = src.find("\n", i)
            i = n if j < 0 else j
            continue
        out.append(c)
        i += 1
    return "".join(out)


ENTER = """
() => {
  const c = document.querySelector('.sitecard[data-site="alley"]');
  if (c) c.click();
  const chip = document.querySelector('[data-chips] .chip');
  if (chip) chip.click();
  const go = document.querySelector('[data-open]');
  if (go) go.click();
}
"""

MEASURE = r"""
() => {
  const hudEl = document.querySelector('#hud');
  const hud = hudEl.getBoundingClientRect();
  const k = hud.width / hudEl.offsetWidth;
  const g = document.querySelector('.guide');
  const gr = g.getBoundingClientRect();
  const toStage = (r) => ({ x: (r.left - hud.left) / k, y: (r.top - hud.top) / k,
                            w: r.width / k, h: r.height / k });
  const stage = toStage(gr);
  const rightEl = document.querySelector('#right');
  const rr = rightEl ? rightEl.getBoundingClientRect() : null;
  const btns = Array.from(g.querySelectorAll('.gbtn')).map((b) => {
    const r = b.getBoundingClientRect();
    const hit = r.width > 0 && r.height > 0
      ? document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2) : null;
    return { w: +r.width.toFixed(2), h: +r.height.toFixed(2),
             x: +r.x.toFixed(1), y: +r.y.toFixed(1),
             hitSelf: !!hit && (hit === b || b.contains(hit)),
             label: (b.textContent || '').trim().slice(0, 8) };
  });
  const dock = document.querySelector('#phone-dock');
  const dr = dock ? dock.getBoundingClientRect() : null;
  return {
    k: +k.toFixed(4),
    hud: { l: +hud.left.toFixed(1), t: +hud.top.toFixed(1), w: +hud.width.toFixed(1), h: +hud.height.toFixed(1) },
    vw: innerWidth, vh: innerHeight,
    guide: { x: +stage.x.toFixed(2), y: +stage.y.toFixed(2), w: +stage.w.toFixed(2), h: +stage.h.toFixed(2),
             sx: +gr.x.toFixed(1), sy: +gr.y.toFixed(1), sw: +gr.width.toFixed(1), sh: +gr.height.toFixed(1) },
    right: rr ? { x: +rr.x.toFixed(1), y: +rr.y.toFixed(1), w: +rr.width.toFixed(1), h: +rr.height.toFixed(1) } : null,
    dock: dr ? { y: +dr.y.toFixed(1), h: +dr.height.toFixed(1) } : null,
    avoid: (g.dataset.guideAvoid || '').split(';').filter(Boolean).map((s) => s.split(',').map(Number)),
    placed: g.dataset.guidePlaced || null,
    btns,
    style: g.getAttribute('style') || '',
    phase: window.__laoyou && window.__laoyou.state.phase,
  };
}
"""


def overlap(a, b, pad=0.0):
    return (a["x"] < b["x"] + b["w"] + pad and a["x"] + a["w"] + pad > b["x"]
            and a["y"] < b["y"] + b["h"] + pad and a["y"] + a["h"] + pad > b["y"])


def area_of(m):
    """复刻 guide.ts 的可用区：`#hud` ∩ 视口 ∩ 底栏顶边，内缩 6 舞台 px"""
    hud = m["hud"]
    k = m["k"]
    dock_top = m["dock"]["y"] if m["dock"] and m["dock"]["h"] > 0 else float("inf")
    vis_top = max(0.0, hud["t"])
    vis_bottom = min(hud["t"] + hud["h"], m["vh"], dock_top)
    vis_left = max(0.0, hud["l"])
    vis_right = min(hud["l"] + hud["w"], m["vw"])
    EDGE = 6.0
    return {"x": (vis_left - hud["l"]) / k + EDGE, "y": (vis_top - hud["t"]) / k + EDGE,
            "w": max(120.0, (vis_right - vis_left) / k - EDGE * 2),
            "h": max(60.0, (vis_bottom - vis_top) / k - EDGE * 2)}


def to_stage_rect(m, screen):
    hud = m["hud"]
    k = m["k"]
    return {"x": (screen["x"] - hud["l"]) / k, "y": (screen["y"] - hud["t"]) / k,
            "w": screen["w"] / k, "h": screen["h"] / k}


def open_page(br, w, h, touch):
    kw = dict(viewport={"width": w, "height": h}, device_scale_factor=1)
    if touch:
        kw.update(is_mobile=True, has_touch=True)
    ctx = br.new_context(**kw)
    pg = ctx.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)[:200]))
    pg.on("console", lambda msg: errors.append("console:" + msg.type + ":" + msg.text[:160])
          if msg.type == "error" and "/laoyou-api/" not in (msg.location or {}).get("url", "") else None)
    pg.goto(URL, wait_until="domcontentloaded")
    pg.wait_for_selector(".sitecard", timeout=30000)
    pg.evaluate(ENTER)
    pg.wait_for_timeout(400)
    pg.evaluate("() => document.querySelector('[data-openpill]')?.click()")
    pg.wait_for_function("() => window.__laoyou && window.__laoyou.state.phase === 'open'", timeout=25000)
    pg.wait_for_timeout(900)
    return ctx, pg, errors


def shot(pg, name, tag):
    path = os.path.join(EVID, "mb25b_probe", "%s-%s.png" % (tag, name))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pg.screenshot(path=path)
    return path


def part_a():
    src = strip_comments(read(GUIDE_TS))
    css = strip_comments(read(GUIDE_CSS))
    add("a_avoid_discovery",
        "AVOID_MIN_AREA" in src and 'querySelectorAll<HTMLElement>("*")' in src
        and 'cs.position === "static"' in src and "painted" in src,
        "扫 DOM + 画得出东西 + 面积门槛")
    add("a_content_signature",
        "|${ownH}|${bodyH}" in src and "elBody.scrollHeight" in src and "stableFrames >= 2" in src,
        "卡片自身高度与正文滚动高度进签名")
    add("a_resize_observer",
        src.count("ResizeObserver") >= 2 and "scheduleRelayout" in src and "orientationchange" in src,
        "观察器 + 120ms 节流 + 转屏")
    add("a_cap_inside_area",
        "wrap.style.maxHeight" in src and "placedCap" in src,
        "高度按可用区分档封顶")
    add("a_no_css_injection",
        "!important" not in css.lower() and "position:fixed" not in css.replace(" ", ""),
        "giude.css 没加 !important / fixed")


def part_b():
    cmd = ["npx.cmd", "vitest", "run", "tools/mb25b.test.ts", "--no-file-parallelism"]
    p = subprocess.run(cmd, cwd=GAME, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       shell=True, timeout=600)
    out = (p.stdout or "") + (p.stderr or "")
    m = re.search(r"Tests\s+(\d+)\s+passed", out)
    passed = int(m.group(1)) if m else 0
    failed = re.search(r"(\d+)\s+failed", out)
    add("b_struct_tests_green", passed >= 7 and not failed, "passed=%d（mb25b 七例）" % passed)
    return passed


def part_c(br):
    for name, w, h, touch in VIEWPORTS:
        m1 = None
        ctx1, pg1, err1 = open_page(br, w, h, touch)
        m1 = pg1.evaluate(MEASURE)
        shot(pg1, name, "stable")
        ctx1.close()
        ctx2, pg2, err2 = open_page(br, w, h, touch)
        m2 = pg2.evaluate(MEASURE)
        ctx2.close()

        drift = max(abs(m1["guide"][k] - m2["guide"][k]) for k in ("x", "y", "w", "h"))
        add("c_stable_%s" % name, drift <= TOL,
            "两次开页 drift=%.2f 舞台px  (%s) vs (%s)" % (
                drift,
                ",".join("%.1f" % m1["guide"][k] for k in ("x", "y", "w", "h")),
                ",".join("%.1f" % m2["guide"][k] for k in ("x", "y", "w", "h"))))

        g = m1["guide"]
        r = m1["right"]
        rs = to_stage_rect(m1, r) if r else None
        hit_right = overlap(g, rs, 0) if rs else False
        others = [b for b in m1["avoid"] if not overlap(g, {"x": b[0], "y": b[1], "w": b[2], "h": b[3]}) is False]
        bad = [b for b in m1["avoid"] if overlap(g, {"x": b[0], "y": b[1], "w": b[2], "h": b[3]}, 0)]
        add("c_no_overlap_%s" % name, not hit_right and not bad,
            "压 #right=%s 压避让块=%d/%d" % (hit_right, len(bad), len(m1["avoid"])))

        btns = m1["btns"]
        add("c_buttons_hit_%s" % name,
            len(btns) == 3 and all(b["hitSelf"] for b in btns) and all(min(b["w"], b["h"]) >= MIN_BTN - 0.6 for b in btns),
            "%d 枚 %s" % (len(btns), [(b["label"], b["w"], b["h"], b["hitSelf"]) for b in btns]))

        ar = area_of(m1)
        inside = (g["x"] >= ar["x"] - TOL and g["y"] >= ar["y"] - TOL
                  and g["x"] + g["w"] <= ar["x"] + ar["w"] + TOL and g["y"] + g["h"] <= ar["y"] + ar["h"] + TOL)
        add("c_inside_area_%s" % name, inside,
            "guide(%.0f,%.0f,%.0f,%.0f) area(%.0f,%.0f,%.0f,%.0f)" % (
                g["x"], g["y"], g["w"], g["h"], ar["x"], ar["y"], ar["w"], ar["h"]))
        add("c_no_pageerror_%s" % name, not err1 and not err2, "errors=%d" % (len(err1) + len(err2)))


def part_d(br):
    """两条判别力：都得真改读数（同一页注入 → 读数翻面 → 撤掉 → 复原）"""
    ctx, pg, _ = open_page(br, 1024, 768, False)
    base = pg.evaluate(MEASURE)
    cap_bottom = base["guide"]["y"] + base["guide"]["h"]

    # D1 高度封顶：把正文放大到 60 舞台 px（内容被顶长；直接改 innerHTML 会被 paint 重画回去）
    big = pg.add_style_tag(content=".guide .gbody{font-size:60px !important;line-height:1.5 !important}")
    pg.wait_for_timeout(800)
    grown = pg.evaluate(MEASURE)
    body = pg.evaluate("""() => {
      const b = document.querySelector('.guide .gbody');
      return b ? { sh: b.scrollHeight, ch: b.clientHeight } : { sh: 0, ch: 0 };
    }""")
    ar = area_of(grown)
    inside = (grown["guide"]["y"] + grown["guide"]["h"]) <= ar["y"] + ar["h"] + TOL
    capped = body["sh"] > body["ch"] + 40
    # 红侧：用 !important 从外面摘掉封顶（内联 max-height 会被 !important 压过去）⇒ 必须出界
    tag = pg.add_style_tag(content="html body .guide{max-height:none !important;height:auto !important}")
    pg.wait_for_timeout(600)
    uncapped = pg.evaluate(MEASURE)
    out_bottom = uncapped["guide"]["y"] + uncapped["guide"]["h"]
    tag.evaluate("(el) => el.remove()")
    big.evaluate("(el) => el.remove()")
    pg.wait_for_timeout(600)
    add("d_cap_holds_body", inside and capped and out_bottom > ar["y"] + ar["h"] + 8,
        "封顶后底 %.1f ≤ 可用区底 %.1f（正文 sh %d / ch %d 被压进滚动）；摘封顶后底 %.1f" % (
            grown["guide"]["y"] + grown["guide"]["h"], ar["y"] + ar["h"], body["sh"], body["ch"], out_bottom))
    shot(pg, "disc-cap", "disc")

    # 复原
    pg.wait_for_timeout(400)

    # D2 自动避让：在卡片当前占位处放一块新的浮层，卡片必须在 1.5 s 内挪开
    # 前置：卡片必须真的画在屏上。批 MB25′ 整轮跑里读到过一次「挪动 0.0」，
    # 同一分钟单跑 D 段却是 208 px —— 那是事件弹窗/打烊单罩着时 `.guide` 被藏起来，
    # 插进去的浮层按 0×0 的盒子落位，量出来的「没挪」是量尺问题，不是功能问题。
    def _guide_vis():
        return pg.evaluate("""() => {
          const g = document.querySelector('.guide');
          if (!g) return null;
          const r = g.getBoundingClientRect();
          const cs = getComputedStyle(g);
          return { w: r.width, h: r.height, disp: cs.display, vis: cs.visibility };
        }""")
    for _ in range(40):
        v = _guide_vis()
        if v and v["w"] > 4 and v["h"] > 4 and v["disp"] != "none" and v["vis"] != "hidden":
            break
        pg.wait_for_timeout(100)
    before = pg.evaluate(MEASURE)
    pg.evaluate("""() => {
      const g = document.querySelector('.guide');
      const r = g.getBoundingClientRect();
      const hud = document.querySelector('#hud').getBoundingClientRect();
      const el = document.createElement('div');
      el.id = 'mb25-fake-layer';
      el.style.cssText = 'position:absolute;z-index:60;background:rgba(200,60,40,.35);' +
        'left:' + (r.left - hud.left) / (hud.width / document.querySelector('#hud').offsetWidth) + 'px;' +
        'top:' + (r.top - hud.top) / (hud.width / document.querySelector('#hud').offsetWidth) + 'px;' +
        'width:260px;height:200px;';
      document.querySelector('#hud').appendChild(el);
    }""")
    deadline = time.time() + 1.5
    after = before
    while time.time() < deadline:
        pg.wait_for_timeout(100)
        after = pg.evaluate(MEASURE)
        if abs(after["guide"]["x"] - before["guide"]["x"]) + abs(after["guide"]["y"] - before["guide"]["y"]) > 4:
            break
    fake = pg.evaluate("""() => {
      const el = document.querySelector('#mb25-fake-layer');
      if (!el) return null;
      const r = el.getBoundingClientRect();
      const hud = document.querySelector('#hud').getBoundingClientRect();
      const k = hud.width / document.querySelector('#hud').offsetWidth;
      return { x: (r.left - hud.left) / k, y: (r.top - hud.top) / k, w: r.width / k, h: r.height / k };
    }""")
    moved = abs(after["guide"]["x"] - before["guide"]["x"]) + abs(after["guide"]["y"] - before["guide"]["y"])
    clear = fake is not None and not overlap(after["guide"], fake, 0)
    add("d_new_layer_dodged", moved > 4 and clear,
        "挪动 %.1f 舞台px；与新浮层相交=%s" % (moved, not clear))
    shot(pg, "disc-layer", "disc")
    pg.evaluate("() => document.querySelector('#mb25-fake-layer')?.remove()")
    ctx.close()


def part_e(br):
    """P965：底栏高度变化（不是窗口 resize）也要在 200 ms 内重算。
    只在**有底栏的**档位上量：竖屏 375×667 的底栏是隐藏的（可用区高 1012 全给舞台），
    拿它测等于测一个不存在的盒子。"""
    ctx, pg, _ = open_page(br, 667, 375, True)
    before = pg.evaluate(MEASURE)
    pg.evaluate("""() => {
      const d = document.querySelector('#phone-dock');
      if (d) d.style.height = (d.offsetHeight + 120) + 'px';
    }""")
    t0 = time.time()
    moved = False
    deadline = t0 + 2.0
    after = before
    while time.time() < deadline:
        pg.wait_for_timeout(60)
        after = pg.evaluate(MEASURE)
        if abs(after["guide"]["y"] - before["guide"]["y"]) > 2 or abs(after["guide"]["h"] - before["guide"]["h"]) > 2:
            moved = True
            break
    dt = (time.time() - t0) * 1000
    ar = area_of(after)
    inside = (after["guide"]["y"] + after["guide"]["h"]) <= ar["y"] + ar["h"] + TOL
    add("e_dock_resize_recomputes", moved and inside,
        "%.0f ms 内重算；底 %.1f ≤ 可用区底 %.1f（可用区高 %.0f→%.0f）" % (
            dt, after["guide"]["y"] + after["guide"]["h"], ar["y"] + ar["h"],
            area_of(before)["h"], ar["h"]))
    shot(pg, "dock-resize", "disc")
    ctx.close()


def main():
    global URL
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=os.environ.get("PW_URL", "http://localhost:4247/"))
    ap.add_argument("--only", default="")
    args = ap.parse_args()
    URL = args.url
    os.makedirs(os.path.join(EVID, "mb25b_probe"), exist_ok=True)

    if not args.only or args.only == "a":
        part_a()
    if not args.only or args.only == "b":
        part_b()
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        br = p.chromium.launch()
        if not args.only or args.only == "c":
            part_c(br)
        if not args.only or args.only == "d":
            part_d(br)
        if not args.only or args.only == "e":
            part_e(br)
        br.close()

    ok = sum(1 for r in results if r["ok"])
    total = len(results)
    out = {"url": URL, "ok": ok, "total": total, "results": results}
    with open(os.path.join(EVID, "mb25b_probe", "probe.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("\n%d/%d true" % (ok, total))
    return 0 if ok == total else 1


if __name__ == "__main__":
    sys.exit(main())
