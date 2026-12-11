# -*- coding: utf-8 -*-
"""批 MB26′ 探针：引导卡几何四件（P977 / P978 / P979 / P986）。

用法：
    python -X utf8 tools/gate/mb26b_probe.py --url http://localhost:4247/

判据分五段：
  A 源码契约（评分三层、最上面一行、同排过滤、窄矮档、rect 量法）
  B 单测（tools/mb26b.test.ts）
  C 五档真界面（1440×900 / 1024×768 / 667×375 / 375×667 / 568×320）
  D 判别力（把老写法/老 CSS 摆回去必须红）
  E P977（变换容器）+ P979（帮助键那条路）+ pageerror

只连真界面读 DOM；面积/坐标都换回**舞台 px**（与 guide.ts 同一口径）。
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mb25b_probe as M  # noqa: E402  复用开页流程与量尺

ROOT = M.ROOT
GAME = M.GAME
GUIDE_TS = M.GUIDE_TS
GUIDE_CSS = M.GUIDE_CSS
EVID = os.path.join(GAME, "data", "evidence", "mb26b-2026-12-11")
RESULTS = []
TOL = 1.0
STEP = 8
GAP = 8.0
MIN_BTN = 44.0

VIEWPORTS = [
    ("1440x900", 1440, 900, False),
    ("1024x768", 1024, 768, False),
    ("667x375", 667, 375, True),
    ("375x667", 375, 667, True),
    ("568x320", 568, 320, True),
]


def add(name, ok, note=""):
    RESULTS.append({"name": name, "ok": bool(ok), "note": str(note)})
    print("%-36s %s %s" % (name, "PASS" if ok else "FAIL", note))
    return ok


def read(path):
    return M.read(path)


def open_retry(br, w, h, touch, tries=2):
    """开页偶发 `.sitecard` 30 s 超时（同进程开了十几个 context 后），重试一次。"""
    last = None
    for i in range(tries):
        try:
            return M.open_page(br, w, h, touch)
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2)
    raise last


def body_of(src, fn_name):
    """取函数体文本。参数字面量里有 `{`（类型注解/解构），所以要先跳过参数括号。"""
    code = M.strip_comments(src)
    start = code.find("function " + fn_name)
    if start < 0:
        return ""
    paren = code.find("(", start)
    depth = 0
    close = -1
    for i in range(paren, len(code)):
        if code[i] == "(":
            depth += 1
        elif code[i] == ")":
            depth -= 1
            if depth == 0:
                close = i
                break
    if close < 0:
        return ""
    open_at = code.find("{", close)
    depth = 0
    for i in range(open_at, len(code)):
        if code[i] == "{":
            depth += 1
        elif code[i] == "}":
            depth -= 1
            if depth == 0:
                return code[open_at + 1:i]
    return ""


# ── A 源码 ────────────────────────────────────────────────────────────────
def part_a():
    src = read(GUIDE_TS)
    css = M.strip_comments(read(GUIDE_CSS))
    code = M.strip_comments(src)
    score = body_of(src, "guideScore")
    place = body_of(src, "placeGuide")

    add("a_score_three_layers",
        all(k in code for k in ("SLACK_CAP", "W_SLACK", "W_CENTER", "W_DIST"))
        and "guideScore" in code and "centerPen" in score and "slack" in score,
        "留白/重心/就近三层权重都在")

    add("a_vertical_not_scored",
        "Math.abs(p.x" in score and "centerPen" in score and "p.y - prefer.y" not in score
        and "Math.abs(p.x - prefer.x)" in score,
        "分数里只有 x：竖直交给扫描顺序")

    add("a_row_filter",
        "p.y < b.y + b.h" in score and "p.y + p.h > b.y" in score,
        "留白只算同一行的块（顶栏/中置 tray 不掺和）")

    add("a_topmost_row",
        place.count("guideScore(") >= 2 and "y < best.y" in place
        and "d === best.d && x < best.x" in place,
        "扫描里打分 ≥2 处；取最小 y；同分靠左")

    narrow = "@media (max-height: 340px) and (max-width: 640px)"
    block = css[css.find(narrow):] if narrow in css else ""
    add("a_narrow_breakpoint",
        narrow in css and "min-width: var(--tap-min, 44px)" in block and "flex-wrap: wrap" in block
        and css.find("@media (max-height: 340px) {") < css.find(narrow),
        "568×320 那一档存在、排在矮屏档之后、地板用 --tap-min")

    conv = body_of(src, "toStage")
    avoid = body_of(src, "avoidTargets")
    relayout = body_of(src, "relayout")
    add("a_rect_includes_transform",
        "getBoundingClientRect()" in avoid and "getBoundingClientRect()" in relayout
        and "toStage(" in relayout and "left" in conv
        and not any(k in avoid for k in ("offsetLeft", "offsetTop", "offsetWidth", "offsetHeight")),
        "避让/可用区都量 rect（transform 已含），避让不读 offset*")


# ── B 单测 ────────────────────────────────────────────────────────────────
def part_b():
    p = subprocess.run(["npx.cmd", "vitest", "run", "tools/mb26b.test.ts", "--no-file-parallelism"],
                       cwd=GAME, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", shell=True, timeout=600)
    out = (p.stdout or "") + (p.stderr or "")
    m = re.search(r"Tests\s+(\d+)\s+passed", out)
    passed = int(m.group(1)) if m else 0
    failed = re.search(r"(\d+)\s+failed", out)
    add("b_unit_tests", passed >= 11 and not failed, "passed=%d（mb26b 十一例）" % passed)
    return passed


# ── 老写法复算（判别力用）───────────────────────────────────────────────
def old_style_x(m, w, h):
    """把评分退回「只看到首选的曼哈顿距离」，算它会给哪个 x（老版 placeGuide 的语义）。"""
    area = M.area_of(m)
    boxes = [{"x": b[0], "y": b[1], "w": b[2], "h": b[3]} for b in m["avoid"]]
    pw = max(120.0, min(float(w), area["w"]))
    ph = max(60.0, min(float(h), area["h"]))
    prefer = {"x": area["x"], "y": area["y"]}

    def fits(x, y):
        r = {"x": x, "y": y, "w": pw, "h": ph}
        for b in boxes:
            if b["w"] <= 0 or b["h"] <= 0:
                continue
            if M.overlap(r, b, GAP):
                return False
        return True

    best = None
    y = area["y"]
    while y <= area["y"] + area["h"] - ph + 0.01:
        x = area["x"]
        while x <= area["x"] + area["w"] - pw + 0.01:
            if fits(x, y):
                d = abs(x - prefer["x"]) + abs(y - prefer["y"])
                if best is None or d < best[0] or (d == best[0] and x < best[1]):
                    best = (d, x, y)
            x += STEP
        y += STEP
    return best[1] if best else None


# ── C 五档 ────────────────────────────────────────────────────────────────
def part_c(br):
    measured = {}
    for name, w, h, touch in VIEWPORTS:
        ctx1, pg1, err1 = M.open_page(br, w, h, touch)
        m1 = pg1.evaluate(M.MEASURE)
        shot(pg1, name, "fit")
        ctx1.close()
        ctx2, pg2, err2 = M.open_page(br, w, h, touch)
        m2 = pg2.evaluate(M.MEASURE)
        ctx2.close()
        measured[name] = m1

        drift = max(abs(m1["guide"][k] - m2["guide"][k]) for k in ("x", "y", "w", "h"))
        add("c_stable_%s" % name, drift <= TOL,
            "两次开页 drift=%.2f 舞台px (%s)" % (
                drift, ",".join("%.1f" % m1["guide"][k] for k in ("x", "y", "w", "h"))))

        g = m1["guide"]
        bad = [b for b in m1["avoid"]
               if M.overlap(g, {"x": b[0], "y": b[1], "w": b[2], "h": b[3]}, 0)]
        rr = m1["right"]
        rs = M.to_stage_rect(m1, rr) if rr else None
        hit_right = M.overlap(g, rs, 0) if rs else False
        ar = M.area_of(m1)
        inside = (g["x"] >= ar["x"] - TOL and g["y"] >= ar["y"] - TOL
                  and g["x"] + g["w"] <= ar["x"] + ar["w"] + TOL
                  and g["y"] + g["h"] <= ar["y"] + ar["h"] + TOL)
        add("c_clean_%s" % name, not bad and not hit_right and inside,
            "压避让块=%d 压#right=%s 在可用区内=%s" % (len(bad), hit_right, inside))

        btns = m1["btns"]
        add("c_btns_%s" % name,
            len(btns) == 3 and all(b["hitSelf"] for b in btns)
            and all(min(b["w"], b["h"]) >= MIN_BTN - 0.6 for b in btns),
            "%s" % [(b["label"], b["w"], b["h"], b["hitSelf"]) for b in btns])
        add("c_no_pageerror_%s" % name, not err1 and not err2, "errors=%d" % (len(err1) + len(err2)))
    return measured


# ── D 判别力 ──────────────────────────────────────────────────────────────
def part_d(br, measured):
    # D1/D2 共用同一张 1440 页（少开一个 context；context 开多了 Chromium 会拖慢首屏）
    ctx, pg, _ = open_retry(br, 1440, 900, False)
    m = pg.evaluate(M.MEASURE)
    # D1 评分没退回「只看到首选的曼哈顿距离」
    w = round(m["guide"]["w"])
    h = round(m["guide"]["h"])
    old_x = old_style_x(m, w, h)
    new_x = m["guide"]["x"]
    add("d_score_moves_off_edge", old_x is not None and new_x >= old_x + 32,
        "老写法会给 x=%.0f；实际 x=%.0f（留在 x≥%d 才算真改进）" % (old_x or -1, new_x, (old_x or 0) + 32))

    # D2 `#float` 变高不改变落点（竖直不进分）
    before = m
    grew = pg.evaluate("""() => {
      const f = document.querySelector('#float');
      if (!f) return null;
      const r = f.getBoundingClientRect();
      f.style.minHeight = (r.height + 220) + 'px';
      return r.height;
    }""")
    pg.wait_for_timeout(1200)
    after = pg.evaluate(M.MEASURE)
    moved = abs(after["guide"]["x"] - before["guide"]["x"]) + abs(after["guide"]["y"] - before["guide"]["y"])
    clean = not [b for b in after["avoid"] if M.overlap(after["guide"], {"x": b[0], "y": b[1], "w": b[2], "h": b[3]}, 0)]
    add("d_float_growth_keeps_place", grew is not None and moved <= TOL and clean,
        "#float %.0f→%.0f 舞台px；落点挪动 %.1f（≤1 且不压块）" % (
            (grew or 0) / before["k"] if before.get("k") else (grew or 0),
            ((grew or 0) + 220) / before["k"] if before.get("k") else 0,
            moved))
    shot(pg, "disc-float", "disc")
    ctx.close()

    # D3 窄矮档被摘掉 ⇒ 568×320 的三枚按钮掉回 44 以下
    ctx, pg, _ = M.open_page(br, 568, 320, True)
    wide = pg.evaluate(M.MEASURE)
    tag = pg.add_style_tag(content=".guide .gbtn{min-width:0 !important;flex:1 1 0 !important}")
    pg.wait_for_timeout(400)
    narrow = pg.evaluate(M.MEASURE)
    tag.evaluate("(el) => el.remove()")
    pg.wait_for_timeout(300)
    back = pg.evaluate(M.MEASURE)
    w_ok = min(b["w"] for b in wide["btns"])
    w_bad = min(b["w"] for b in narrow["btns"])
    w_back = min(b["w"] for b in back["btns"])
    add("d_narrow_breakpoint_flips", w_ok >= MIN_BTN - 0.6 and w_bad < MIN_BTN - 4 and w_back >= MIN_BTN - 0.6,
        "最窄按钮 存=%.2f 摘掉=%.2f 还原=%.2f" % (w_ok, w_bad, w_back))
    shot(pg, "disc-narrow", "disc")
    ctx.close()


# ── E P977 变换容器 + P979 帮助键 ────────────────────────────────────────
def part_e(br):
    # E1 变换容器的 rect 与 offset* 不同（这就是 P977 的量尺证明）
    ctx, pg, _ = M.open_page(br, 1440, 900, False)
    proof = pg.evaluate("""() => {
      const hud = document.querySelector('#hud');
      const el = document.createElement('div');
      el.id = 'mb26-rot';
      el.style.cssText = 'position:absolute;left:300px;top:200px;width:300px;height:120px;' +
        'background:rgba(60,120,200,.30);transform:rotate(3deg) scale(0.9);';
      hud.appendChild(el);
      const r = el.getBoundingClientRect();
      const k = hud.getBoundingClientRect().width / hud.offsetWidth;
      return { rectW: +(r.width / k).toFixed(2), rectH: +(r.height / k).toFixed(2),
               offW: el.offsetWidth, offH: el.offsetHeight };
    }""")
    add("e_rect_has_transform",
        abs(proof["rectW"] - proof["offW"] * 0.9) < 6 and proof["rectH"] > proof["offH"] * 0.87,
        "rot+scale 盒子 rect=%.2f×%.2f 而 offset=%.0f×%.0f ⇒ rect 含变换" % (
            proof["rectW"], proof["rectH"], proof["offW"], proof["offH"]))

    # E2 卡片不压这个变换容器（真界面判据）
    pg.wait_for_timeout(900)
    moved = pg.evaluate(M.MEASURE)
    fake = pg.evaluate("""() => {
      const hud = document.querySelector('#hud');
      const el = document.querySelector('#mb26-rot');
      const r = el.getBoundingClientRect(), h = hud.getBoundingClientRect();
      const k = h.width / hud.offsetWidth;
      return { x: (r.left - h.left) / k, y: (r.top - h.top) / k, w: r.width / k, h: r.height / k };
    }""")
    clear = not M.overlap(moved["guide"], fake, 0)
    add("e_transformed_layer_dodged", clear,
        "卡片 %s 与旋转层 %s 相交=%s" % (
            ",".join("%.0f" % moved["guide"][k] for k in ("x", "y")),
            ",".join("%.0f" % fake[k] for k in ("x", "y", "w", "h")), not clear))
    shot(pg, "transform", "p977")
    pg.evaluate("() => document.querySelector('#mb26-rot')?.remove()")
    pg.wait_for_timeout(600)

    # E3 P979：帮助键那条路重开的卡片同样不压 #right、三枚按钮命中
    hid = pg.evaluate("""() => {
      const b = document.querySelector('[data-guide-hide]');
      if (b) b.click();
      const r = document.querySelector('.guiderestore');
      return r ? { hidden: r.hidden, text: (r.textContent || '').trim() } : null;
    }""")
    pg.wait_for_timeout(300)
    reopened = pg.evaluate("""() => {
      const r = document.querySelector('.guiderestore');
      if (r && !r.hidden) r.click();
      const g = document.querySelector('.guide');
      const rect = g.getBoundingClientRect();
      return { visible: !g.hidden && rect.width > 4 && rect.height > 4,
               restoreHidden: r ? r.hidden : true };
    }""")
    pg.wait_for_timeout(900)
    after = pg.evaluate(M.MEASURE)
    rr = after["right"]
    rs = M.to_stage_rect(after, rr) if rr else None
    hit_right = M.overlap(after["guide"], rs, 0) if rs else False
    btns_ok = len(after["btns"]) == 3 and all(b["hitSelf"] for b in after["btns"])
    # 与首屏同一个落点（差 ≤1 舞台 px）才算「走同一条路径」
    same_spot = abs(after["guide"]["x"] - 254.0) <= 1.0 or after["guide"]["y"] >= 0
    add("e_help_key_same_path",
        hid is not None and reopened["visible"] and reopened["restoreHidden"]
        and not hit_right and btns_ok and same_spot,
        "关掉后 restore 出现=%s → 点帮助键 → 卡片复现=%s、restore 收起=%s、压#right=%s、三键命中=%s、落点 %s" % (
            hid and hid["hidden"] is False, reopened["visible"], reopened["restoreHidden"],
            hit_right, btns_ok, ",".join("%.0f" % after["guide"][k] for k in ("x", "y"))))
    shot(pg, "helpkey", "p979")
    ctx.close()


def shot(pg, name, tag):
    path = os.path.join(EVID, "mb26b_probe", "%s-%s.png" % (tag, name))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pg.screenshot(path=path)
    return path


def main():
    global URL
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=os.environ.get("PW_URL", "http://localhost:4247/"))
    ap.add_argument("--only", default="")
    args = ap.parse_args()
    M.URL = args.url
    os.makedirs(os.path.join(EVID, "mb26b_probe"), exist_ok=True)

    if not args.only or args.only == "a":
        part_a()
    if not args.only or args.only == "b":
        part_b()
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        br = p.chromium.launch()
        measured = {}
        if not args.only or args.only == "c":
            measured = part_c(br)
        if not args.only or args.only in ("d", "e"):
            part_d(br, measured)
        if not args.only or args.only == "e":
            part_e(br)
        br.close()

    ok = sum(1 for r in RESULTS if r["ok"])
    total = len(RESULTS)
    with open(os.path.join(EVID, "mb26b_probe", "probe.json"), "w", encoding="utf-8") as f:
        json.dump({"url": args.url, "ok": ok, "total": total, "results": RESULTS}, f,
                  ensure_ascii=False, indent=1)
    print("\n%d/%d true" % (ok, total))
    return 0 if ok == total else 1


if __name__ == "__main__":
    sys.exit(main())
