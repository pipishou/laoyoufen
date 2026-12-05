# -*- coding: utf-8 -*-
"""批 MB6′（主窗）探针：P751（配方滑杆热区 10.9）+ P752（引导三键 29）+ P757（判别力不许假绿）+ P754（探针要在构建产物上跑过）。

判据分四组：
  A 源码（5 条）—— 44 真实像素这件事的**写法**必须还在（要乘 `--stage-inv`），且注释不算数
  B 结构测试（1 条）—— `game/tools/tap-target.test.ts` 真跑一遍
  C 运行时（3 条，Playwright，393×852 / 375×667 / 320×640 三档）—— 滑杆盒 ≥44、三键 ≥44 且不出卡、滑杆上边缘也能点中
  D 判别力（3 条）—— 把两处的病重注回去必须当场变红（用 `probe_diff` 证明「注入的确实是那个病」）；
                   第三条反过来：注一个**不改变任何读数的写法**，`probe_diff` 必须拒绝放行

跑法（`--url` 默认 dev 4247；给 4246 就是构建产物，P754 要的就是这一遍）：
    npx vite preview --port 4246 --strictPort
    python -X utf8 tools/gate/mb6_probe.py --url http://localhost:4246/ --tag preview
产物：game/data/evidence/mb6-2026-12-05/mb6_probe/probe.json + 每档一张截图
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from probe_diff import InjectionNotFound, assert_injection_changes  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
GAME = os.path.join(ROOT, "game")
UI = os.path.join(GAME, "src", "ui")
OUT = os.path.join(GAME, "data", "evidence", "mb6-2026-12-05", "mb6_probe")
DEFAULT_URL = "http://localhost:4247/"

VIEWPORTS = [(393, 852), (375, 667), (320, 640)]
TAP = re.compile(r"max\(44px,\s*calc\(44px\s*\*\s*var\(--stage-inv\s*,\s*1\)\)\)")

MEASURE_JS = r"""
() => {
  const r1 = (v) => Math.round(v * 10) / 10;
  const box = (el) => {
    if (!el) return null;
    const b = el.getBoundingClientRect();
    return { x: r1(b.left), y: r1(b.top), w: r1(b.width), h: r1(b.height), r: r1(b.right), b: r1(b.bottom) };
  };
  const out = { slider: null, sliders: 0, btns: [], card: null, gbody: null, hitTop: null, hitBottom: null, hitMid: null };
  const inputs = Array.from(document.querySelectorAll(".pane[data-pane='recipe'] input[type=range]"));
  out.sliders = inputs.length;
  const el = inputs[0];
  if (el) {
    // 滑杆在 1100+ px 的长页里，不滚进视口 elementFromPoint 只会返回 null（批 MB6′ 第一次就栽在这）
    el.scrollIntoView({ block: "center" });
    const b = el.getBoundingClientRect();
    out.slider = box(el);
    const at = (y) => {
      const hit = document.elementFromPoint(b.left + b.width / 2, y);
      return hit === el || (hit && el.contains(hit)) ? "self" : (hit ? (hit.className || hit.tagName) : null);
    };
    out.hitTop = at(b.top + 3);
    out.hitMid = at(b.top + b.height / 2);
    out.hitBottom = at(b.bottom - 3);
  }
  for (const btn of Array.from(document.querySelectorAll(".guide .gbtn"))) {
    out.btns.push({ txt: (btn.textContent || "").trim().slice(0, 6), h: r1(btn.getBoundingClientRect().height), box: box(btn) });
  }
  out.card = box(document.querySelector(".guide"));
  out.gbody = box(document.querySelector(".guide .gbody"));
  return out;
}
"""


# --------------------------------------------------------------------------- util


def read(path: str) -> str:
    with open(path, "r", encoding="utf-8", newline="") as fh:
        return fh.read()


def strip_comments(src: str) -> str:
    return re.sub(r"/\*[\s\S]*?\*/", "", src)


def rule_of(src: str, head: str) -> str:
    """取 `head { ... }` 的第一段（朴素配平，够 CSS 用）。"""
    i = src.find(head)
    if i < 0:
        return ""
    j = src.find("{", i)
    depth = 0
    for k in range(j, len(src)):
        if src[k] == "{":
            depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0:
                return src[i : k + 1]
    return ""


def run_vitest(rel: str) -> tuple[int, str]:
    proc = subprocess.run(
        ["npx.cmd", "vitest", "run", rel, "--no-file-parallelism"],
        cwd=GAME, capture_output=True, text=True, encoding="utf-8", errors="replace", shell=False,
    )
    text = (proc.stdout or "") + (proc.stderr or "")
    m = re.search(r"Tests\s+(\d+) passed", text)
    n = int(m.group(1)) if m else 0
    return n, text[-400:]


# --------------------------------------------------------------------------- A 源码


def check_slider_tap() -> tuple[bool, str]:
    css = strip_comments(read(os.path.join(UI, "hud.css")))
    rule = rule_of(css, '.sl input[type="range"]')
    ok = bool(TAP.search(rule))
    only_px = bool(re.search(r"height:\s*44px", rule))
    return (ok and not only_px), f"写法在={ok} 只写 44px={only_px}"


def check_guide_base_tap() -> tuple[bool, str]:
    css = strip_comments(read(os.path.join(UI, "guide.css")))
    rule = rule_of(css, ".guide .gbtn")
    return bool(TAP.search(rule)), rule.replace("\n", " ")[:120]


def check_guide_narrow_tap() -> tuple[bool, str]:
    css = strip_comments(read(os.path.join(UI, "guide.css")))
    blocks = [m.group(1) for m in re.finditer(r"\.guide \.gbtn\{([^}]*)\}", css)]
    if len(blocks) < 2:
        return False, f"只找到 {len(blocks)} 条 .gbtn 规则"
    bad = [b for b in blocks if not TAP.search(b) or re.search(r"min-height:\s*34px", b)]
    return not bad, f"共 {len(blocks)} 条，未抬高的 {len(bad)} 条"


def check_gbody_still_scrolls() -> tuple[bool, str]:
    """`.gbody` 有两条规则（基础配色 + 窄屏可滚），必须**存在**一条真的可滚。"""
    css = strip_comments(read(os.path.join(UI, "guide.css")))
    rules = [m.group(1) for m in re.finditer(r"\.guide \.gbody\{([^}]*)\}", css)]
    good = [r for r in rules if re.search(r"min-height:\s*0", r) and re.search(r"overflow:\s*auto", r)]
    return bool(good), f"{len(rules)} 条规则里可滚的 {len(good)} 条"


def check_probe_diff_self() -> tuple[bool, str]:
    """P757 自证：注入一个不改任何读数的写法，`probe_diff` 必须拒绝放行。"""
    before = {"a": {"h": 44.0}, "b": [{"w": 87.6}]}
    same = {"a": {"h": 44.0}, "b": [{"w": 87.6}]}
    try:
        assert_injection_changes(before, same, what="no-op")
        return False, "没有差却放行了"
    except InjectionNotFound:
        pass
    diffs = assert_injection_changes(before, {"a": {"h": 10.9}, "b": [{"w": 87.6}]}, what="slider")
    return bool(diffs), diffs[0]


# --------------------------------------------------------------------------- 运行时


def open_page(browser, port_url: str, w: int, h: int):
    ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=2,
                              is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    pg.goto(port_url, wait_until="load")
    pg.wait_for_selector(".sitecard", timeout=10000)
    pg.click('.sitecard[data-site="alley"]')
    pg.wait_for_timeout(200)
    pg.click("[data-open]")
    pg.wait_for_timeout(600)
    return ctx, pg


def measure(pg) -> dict:
    return pg.evaluate(MEASURE_JS)


def goto_recipe(pg) -> None:
    if pg.query_selector("[data-guide-skip]"):
        pg.click("[data-guide-skip]")
        pg.wait_for_timeout(150)
    pg.click('.btn[data-tab="recipe"]')
    pg.wait_for_timeout(400)


def runtime_all(url: str) -> dict:
    """三档各量一次（基础），返回 {'393x852': {...}}。"""
    out: dict = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for w, h in VIEWPORTS:
            ctx, pg = open_page(browser, url, w, h)
            guide = measure(pg)
            goto_recipe(pg)
            recipe = measure(pg)
            out[f"{w}x{h}"] = {"guide": {k: guide[k] for k in ("btns", "card", "gbody")},
                               "recipe": {k: recipe[k] for k in ("slider", "sliders", "hitTop", "hitMid", "hitBottom")}}
            os.makedirs(OUT, exist_ok=True)
            pg.screenshot(path=os.path.join(OUT, f"01-tap-{w}x{h}.png"))
            ctx.close()
        browser.close()
    return out


def injected(url: str, css: str, viewport=(393, 852)) -> dict:
    """注一段 CSS 后再量一次（判别力用）。"""
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx, pg = open_page(browser, url, viewport[0], viewport[1])
        # 先注入再量：先量引导再注入的话，引导那组读数永远是注入前的（批 MB6′ 自己踩到）
        pg.add_style_tag(content=css)
        pg.wait_for_timeout(250)
        guide = measure(pg)
        goto_recipe(pg)
        recipe = measure(pg)
        ctx.close()
        browser.close()
    return {"slider": recipe["slider"], "btns": guide["btns"]}


# --------------------------------------------------------------------------- main


def main() -> int:
    args = sys.argv[1:]
    url = DEFAULT_URL
    tag = "dev"
    for i, a in enumerate(args):
        if a == "--url" and i + 1 < len(args):
            url = args[i + 1]
        elif a == "--tag" and i + 1 < len(args):
            tag = args[i + 1]
    print(f"[mb6] url={url} tag={tag}")

    rows: list[tuple[str, bool, str]] = []

    rows.append(("p751_slider_tap_source",) + check_slider_tap())
    rows.append(("p752_guide_base_source",) + check_guide_base_tap())
    rows.append(("p752_guide_narrow_source",) + check_guide_narrow_tap())
    rows.append(("guide_body_still_scrolls",) + check_gbody_still_scrolls())
    rows.append(("p757_probe_diff_self_check",) + check_probe_diff_self())

    n, tail = run_vitest("tools/tap-target.test.ts")
    rows.append(("tap_target_tests_green", n >= 4, f"{n} passed · {tail.strip()[-120:]}"))

    base = runtime_all(url)
    ok_slider, det_slider = True, []
    ok_btn, det_btn = True, []
    for vp, m in base.items():
        s = m["recipe"]["slider"] or {}
        hs = s.get("h", 0)
        hits = [m["recipe"]["hitTop"], m["recipe"]["hitMid"], m["recipe"]["hitBottom"]]
        good = hs >= 44 and all(x == "self" for x in hits) and m["recipe"]["sliders"] >= 12
        det_slider.append(f"{vp} h={hs} w={s.get('w')} hits={hits}")
        ok_slider = ok_slider and good
        btns = m["guide"]["btns"]
        card = m["guide"]["card"] or {}
        inside = all(b["box"]["y"] >= card.get("y", 0) - 1 and b["box"]["b"] <= card.get("b", 0) + 1 for b in btns)
        good_btn = len(btns) == 3 and all(b["h"] >= 44 for b in btns) and inside \
            and (m["guide"]["gbody"] or {}).get("h", 0) >= 50
        det_btn.append(f"{vp} h={[b['h'] for b in btns]} inside={inside} body={m['guide']['gbody'] and m['guide']['gbody']['h']}")
        ok_btn = ok_btn and good_btn
    rows.append(("p751_slider_tap_44_runtime", ok_slider, " · ".join(det_slider)))
    rows.append(("p752_guide_tap_44_runtime", ok_btn, " · ".join(det_btn)))

    # D 判别力：注入当年那个病，必须变；而且用 probe_diff 证明「变的正是那个字段」
    before = {"slider": (base["393x852"]["recipe"]["slider"] or {}).get("h"),
              "btns": [b["h"] for b in base["393x852"]["guide"]["btns"]]}
    try:
        inj_slider = injected(url, '.sl input[type="range"]{height:auto !important}')
        diffs = assert_injection_changes(before, {"slider": (inj_slider["slider"] or {}).get("h"),
                                                  "btns": before["btns"]}, what="slider height:auto")
        ok_a, det_a = True, f"{before['slider']} → {inj_slider['slider'] and inj_slider['slider']['h']}（{len(diffs)} 处差异）"
    except InjectionNotFound as exc:
        ok_a, det_a = False, f"注入没变：{exc}"
    rows.append(("discriminative_slider_height", ok_a, det_a))

    try:
        inj_btn = injected(url, ".guide .gbtn{min-height:34px !important}")
        diffs = assert_injection_changes({"btns": before["btns"]}, {"btns": [b["h"] for b in inj_btn["btns"]]},
                                         what="guide min-height 34px")
        ok_b, det_b = True, f"{before['btns']} → {[b['h'] for b in inj_btn['btns']]}（{len(diffs)} 处差异）"
    except InjectionNotFound as exc:
        ok_b, det_b = False, f"注入没变：{exc}"
    rows.append(("discriminative_guide_min_height", ok_b, det_b))

    # E 数值纪律：本批只碰 CSS 与工具，平衡常量必须一字未动
    bal = read(os.path.join(GAME, "src", "data", "balance.ts"))
    mkt = read(os.path.join(GAME, "src", "sim", "market.ts"))
    keys = ["patienceScale: 1.5", "queueMax: 12"]
    mkeys = ["MARKET_CAP = 0.35", "MARKET_CHANCE = 0.34"]
    hits = [k for k in keys if k in bal] + [k for k in mkeys if k in mkt]
    total = len(keys) + len(mkeys)
    rows.append(("econ_untouched", len(hits) == total, f"{len(hits)}/{total} 命中"))

    os.makedirs(OUT, exist_ok=True)
    payload = {"url": url, "tag": tag, "rows": [{"id": i, "ok": o, "detail": d} for i, o, d in rows],
               "runtime": base}
    with open(os.path.join(OUT, f"probe-{tag}.json"), "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=1)

    bad = [r for r in rows if not r[1]]
    for i, o, d in rows:
        print(("  ok " if o else "  XX ") + f"{i}: {d}")
    print(f"[mb6] {len(rows) - len(bad)} / {len(rows)} passed · url={url} tag={tag}")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
