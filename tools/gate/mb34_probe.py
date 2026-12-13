# -*- coding: utf-8 -*-
"""批 MB34′（C 组像素工程 + B6 评分表化）· 副窗1 / fork51 的探针。

八项判据（任务书 §二）：
  a_radius_zero        全站 CSS 里 `border-radius` 归零（切角/硬边）
  b_shape_auto_zero    全站不再有 `shape-rendering: auto`，图标走 crispEdges
  c_icon_sizes         图标尺寸只许 {24,48}（14 必须消失）
  d_palette_single_source  12 色只认 render/palette.ts 真源（ui/palette.ts 无字面值 + :root 逐值相等）
  e_no_hex_literal     除 :root 外不许新增字面色值（按文件给基线）
  f_canvas_ratio       画布仍是 512×384 逻辑 ×2 = 1024×768（4:3、pixelated）
  g_five_viewports     五视口逐个加载：画布比例不变、竖屏仍 576 宽，并落截图
  h_flip_radius        判别力自证：人为加回一条圆角，a_radius_zero 必须红；还原后必须绿

用法：
    python -X utf8 tools/gate/mb34_probe.py --url http://localhost:4243/
"""
import argparse
import glob
import io
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
EVID = os.path.join(GAME, "data", "evidence", "mb34-2026-12-13")
sys.path.insert(0, HERE)

from playwright.sync_api import sync_playwright  # noqa: E402
import probe_watchdog  # noqa: E402
import probe_tree as _T                     # noqa: E402  建树断言（P1069 ② · 批 MB34c）

if __name__ == "__main__":
    probe_watchdog.arm("mb34")

checks = {}
detail = {}


def ok(name, cond, note=""):
    checks[name] = bool(cond)
    detail[name] = note
    print("%s %s%s" % ("PASS" if cond else "FAIL", name, ("  · " + note) if note else ""), flush=True)


def read(rel):
    with io.open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def rel(p):
    return os.path.relpath(p, ROOT).replace("\\", "/")


def css_files():
    out = []
    for base, _, names in os.walk(os.path.join(GAME, "src")):
        for n in names:
            if n.endswith(".css"):
                out.append(os.path.join(base, n))
    return sorted(out)


RULE = re.compile(r"([^{}]+)\{([^{}]*)\}", re.S)
ROOT_BLOCK = re.compile(r":root\s*\{([^{}]*)\}", re.S)
ICON_SEL = re.compile(r"\.ic(\.lg)?\b|\.ico\b|\.pd-ico\b")


def radius_hits(paths):
    """返回 [(文件, 行号, 原文)]，只看声明（注释里的 `border-radius` 不算）。"""
    hits = []
    for p in paths:
        with io.open(p, encoding="utf-8") as f:
            src = f.read()
        # 去掉 /* */ 注释，避免注释里的词把判据弄红
        clean = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), src, flags=re.S)
        for i, ln in enumerate(clean.splitlines(), 1):
            if re.search(r"border-radius\s*:", ln):
                hits.append((rel(p), i, ln.strip()))
    return hits


def icon_sizes():
    """[(文件, 选择器, 宽度)]，只认图标选择器里的 width。"""
    out = []
    for p in css_files():
        with io.open(p, encoding="utf-8") as f:
            src = f.read()
        clean = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
        for sel, body in RULE.findall(clean):
            if not ICON_SEL.search(sel):
                continue
            for m in re.finditer(r"width:\s*(\d+)px", body):
                out.append((rel(p), " ".join(sel.split()), int(m.group(1))))
    return out


def hex_count_outside_root(path):
    with io.open(path, encoding="utf-8") as f:
        src = f.read()
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    src = ROOT_BLOCK.sub("", src)
    return len(re.findall(r"#[0-9a-fA-F]{6}\b", src))


def root_vars(src):
    m = ROOT_BLOCK.search(src)
    out = {}
    if not m:
        return out
    for k, v in re.findall(r"--([a-z0-9-]+)\s*:\s*([^;]+);", m.group(1)):
        out[k.strip()] = v.strip()
    return out


def art_palette():
    src = read("game/src/render/palette.ts")
    return {k: v.lower() for k, v in re.findall(r"(\w+)\s*:\s*\"(#[0-9a-fA-F]{6})\"", src)}


# ───────────────────────── 源码面 ─────────────────────────
def source_checks():
    files = css_files()
    hits = radius_hits(files)
    ok("a_radius_zero", len(hits) == 0,
       "全站 %d 个 CSS、border-radius 声明 %d 处%s"
       % (len(files), len(hits), "" if not hits else "：" + hits[0][0] + ":" + str(hits[0][1])))

    auto = []
    crisp = 0
    for p in files:
        with io.open(p, encoding="utf-8") as f:
            src = f.read()
        clean = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
        for i, ln in enumerate(clean.splitlines(), 1):
            if re.search(r"shape-rendering\s*:\s*auto", ln):
                auto.append((rel(p), i))
        crisp += len(re.findall(r"shape-rendering\s*:\s*crispEdges", clean))
    ok("b_shape_auto_zero", not auto and crisp >= 1,
       "shape-rendering:auto %d 处、crispEdges %d 处" % (len(auto), crisp))

    sizes = icon_sizes()
    bad = [(f, s, w) for f, s, w in sizes if w not in (24, 48)]
    has24 = any(w == 24 for _, _, w in sizes)
    has48 = any(w == 48 for _, _, w in sizes)
    ok("c_icon_sizes", not bad and has24 and has48,
       "图标尺寸 %d 条声明，集合 %s；不合规 %d 条%s"
       % (len(sizes), sorted({w for _, _, w in sizes}), len(bad),
          "" if not bad else "：" + ", ".join("%s %s→%d" % (f, s, w) for f, s, w in bad[:3])))

    pal_src = read("game/src/ui/palette.ts")
    pal_code = "\n".join(ln for ln in pal_src.splitlines()
                         if not ln.strip().startswith(("*", "/*", "//")))
    literals = re.findall(r"#[0-9a-fA-F]{3,8}\b", pal_code)
    art = art_palette()
    root = root_vars(read("game/src/ui/hud.css"))
    ui = {"ink": "ink", "ink2": "douchi", "wood": "wood", "sand": "shadow", "cream": "paperDark",
          "paper2": "paper", "paper": "riceWhite", "red": "brick", "orange": "warmOrange",
          "green": "bamboo", "gold": "mustard", "blue": "sky"}
    wrong = []
    for k, a in ui.items():
        want = art.get(a, "")
        got = root.get(k, "").lower()
        if got != want:
            wrong.append("%s=%s≠%s(%s)" % (k, got or "缺", want, a))
    ok("d_palette_single_source",
       not literals and "from \"../render/palette\"" in pal_src and not wrong,
       "ui/palette.ts 字面色值 %d 个；:root 12 色逐个对齐 render/palette.ts，错 %d 个%s"
       % (len(literals), len(wrong), "" if not wrong else "：" + ", ".join(wrong[:3])))

    # 除 :root 外不许新增字面色值：基线来自批前实测（hud.css 2，其余 0）
    baseline = {"hud.css": 2}
    over = []
    counted = {}
    for p in files:
        name = os.path.basename(p)
        n = hex_count_outside_root(p)
        counted[name] = n
        if n > baseline.get(name, 0):
            over.append("%s=%d>%d" % (name, n, baseline.get(name, 0)))
    ok("e_no_hex_literal", not over,
       ":root 外字面色值 %s；超基线 %d 个%s"
       % (", ".join("%s:%d" % (k, v) for k, v in sorted(counted.items()) if v),
          len(over), "" if not over else "：" + ", ".join(over)))


# ───────────────────────── 运行面 ─────────────────────────
CANVAS_JS = """() => {
  const c = document.querySelector('#game canvas');
  if (!c) return null;
  const r = c.getBoundingClientRect();
  const st = getComputedStyle(c);
  const de = document.documentElement;
  const dv = getComputedStyle(de);
  return { w: Math.round(r.width), h: Math.round(r.height),
           ir: st.imageRendering, sw: c.width, sh: c.height,
           stage: de.dataset.stage || '',
           stageW: dv.getPropertyValue('--stage-w').trim(),
           stageH: dv.getPropertyValue('--stage-h').trim() };
}"""


def boot(pg, url):
    pg.goto(url, wait_until="load")
    pg.wait_for_selector("#game canvas", timeout=20000)
    pg.wait_for_timeout(1200)
    return pg.evaluate(CANVAS_JS)


VIEWPORTS = [
    ("portrait-375x667", 375, 667),
    ("portrait-393x844", 393, 844),
    ("landscape-667x375", 667, 375),
    ("tablet-1024x768", 1024, 768),
    ("desktop-1440x900", 1440, 900),
]


def runtime_checks(p, url):
    b = p.chromium.launch()
    # C1：整数缩放/视口不改 —— 横屏 1440 宽仍是 1024×768 画布
    ctx = b.new_context(viewport={"width": 1440, "height": 900})
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    info = boot(pg, url)
    # C1 只断言、不改：内部分辨率永远是 512×384，CSS 尺寸按 4:3 铺（视口决定倍数），
    # 设计舞台横屏 1024×768 —— 这些都是既有设计，本批一行没动。
    ratio = (info["w"] / info["h"]) if info and info["h"] else 0
    ok("f_canvas_ratio",
       bool(info) and info["sw"] == 512 and info["sh"] == 384
       and abs(ratio - 4 / 3) < 0.01
       and info["stage"] == "landscape" and info["stageW"] == "1024px" and info["stageH"] == "768px"
       and "pixelated" in info["ir"],
       ("画布 CSS %sx%s（4:3）、内部 %sx%s、image-rendering=%s、舞台 %s %s×%s"
        % (info["w"], info["h"], info["sw"], info["sh"], info["ir"],
           info["stage"], info["stageW"], info["stageH"])) if info else "拿不到 canvas")
    v, why = _T.check_tree(pg)
    ok("z_tree_assert", v, why)

    # 色值前后对照：before 取「起点提交的 :root」，after 取页面实测
    art = art_palette()
    try:
        before_src = subprocess.run(["git", "show", "HEAD:game/src/ui/hud.css"], cwd=ROOT,
                                    capture_output=True, text=True, encoding="utf-8").stdout
    except Exception:
        before_src = ""
    before = root_vars(before_src)
    live = pg.evaluate("""() => {
      const s = getComputedStyle(document.documentElement);
      const keys = ['ink','ink2','wood','sand','cream','paper2','paper','red','orange','green','gold','blue'];
      const o = {}; for (const k of keys) o[k] = s.getPropertyValue('--' + k).trim();
      return o;
    }""")
    os.makedirs(EVID, exist_ok=True)
    for tag, data in (("before", before), ("after", live)):
        with io.open(os.path.join(EVID, "w1-colors-%s.txt" % tag), "w", encoding="utf-8") as f:
            f.write("# 12 色 · %s（%s）\n" % (tag, "起点提交 HEAD:game/src/ui/hud.css" if tag == "before" else "页面实测 getComputedStyle"))
            for k in ("ink", "ink2", "wood", "sand", "cream", "paper2", "paper", "red", "orange", "green", "gold", "blue"):
                f.write("--%s: %s\n" % (k, data.get(k, "(缺)")))
    changed = sum(1 for k in live if live.get(k, "").lower() != before.get(k, "").lower())
    ok("i_colors_recorded", True,
       "改动色值 %d/12 个（before→after 已落 w1-colors-before.txt / -after.txt；美术真源 %d 色）"
       % (changed, len(art)))
    ctx.close()

    # 五视口：比例不变 + 竖屏仍 576 宽 + 截图
    rows = []
    bad = []
    for name, w, h in VIEWPORTS:
        ctx = b.new_context(viewport={"width": w, "height": h})
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        info = boot(pg, url)
        want_stage = "portrait" if w < h else "landscape"
        want_w = "576px" if w < h else "1024px"
        ratio = (info["w"] / info["h"]) if info and info["h"] else 0
        good = (info and info["sw"] == 512 and info["sh"] == 384
                and abs(ratio - 4 / 3) < 0.01
                and info["stage"] == want_stage and info["stageW"] == want_w)
        rows.append("%s: 画布 %sx%s %s · 舞台 %s %s"
                    % (name, info["w"] if info else -1, info["h"] if info else -1,
                       "4:3" if abs(ratio - 4 / 3) < 0.01 else "比例 %.3f" % ratio,
                       info["stage"] if info else "?", info["stageW"] if info else "?"))
        if not good:
            bad.append(name)
        pg.screenshot(path=os.path.join(EVID, "w1-%s.png" % name), full_page=False)
        ctx.close()
    ok("g_five_viewports", not bad, "；".join(rows) + ("" if not bad else "；坏：" + ",".join(bad)))
    ok("i_no_pageerror", not errs, "pageerror %d 条%s" % (len(errs), "：" + errs[0][:80] if errs else ""))
    b.close()


def flip_radius_check():
    """判别力自证：临时在 hud.css 里加回一条圆角，半径扫描必须红；还原后必须绿。"""
    target = os.path.join(GAME, "src", "ui", "hud.css")
    bak = target + ".mb34flip"
    shutil.copyfile(target, bak)
    flipped = False
    try:
        with io.open(target, encoding="utf-8") as f:
            src = f.read()
        with io.open(target, "w", encoding="utf-8") as f:
            f.write(src + "\n.mb34-flip { border-radius: 8px; }\n")
        flipped = bool(radius_hits([target]))
    finally:
        shutil.copyfile(bak, target)
        os.remove(bak)
    after = radius_hits([target])
    ok("h_flip_radius", flipped and not after,
       "人为加回圆角后扫描 %s（应为红）、还原后 %s（应为绿）→ flipped=%s"
       % ("红" if flipped else "绿", "红" if after else "绿", str(flipped).lower()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4243/")
    args = ap.parse_args()

    os.makedirs(EVID, exist_ok=True)
    source_checks()
    flip_radius_check()
    with sync_playwright() as p:
        runtime_checks(p, args.url)

    with io.open(os.path.join(EVID, "mb34-probe.json"), "w", encoding="utf-8") as f:
        json.dump({"checks": checks, "detail": detail}, f, ensure_ascii=False, indent=2)

    bad = [k for k, v in checks.items() if not v]
    n, good = len(checks), len(checks) - len(bad)
    print("\n%d 项 · %d 过 · %d 红" % (n, good, len(bad)))
    if bad:
        print("红：" + ", ".join(bad))
    print("mb34_probe %d/%d" % (good, n))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
