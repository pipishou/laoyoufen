# -*- coding: utf-8 -*-
"""批 MB7′ 探针 · P672 打烊单「明天继续」的 44 屏幕像素地板。

我管什么：
  · `game/src/ui/hud.css` 的 `.daybtn` / `.evtbtn` 是否自带
    `min-height: max(44px, var(--tap-min))`，以及 `--tap-min` 是否还在 `:root`。
  · 真浏览器五档视口里，`[data-day-next]` 的**屏幕像素高度**是否 ≥44、命中是否落在自己身上、
    是否仍在视口内、`.daybody` 是否还能滚。
  · 两条判别力：页内注掉地板 ⇒ 高度回落（真红）；把 `--tap-min` 钉成 44 舞台像素 ⇒ 缩放后 <44（真红）。

我不管什么：
  · 打烊单的排版/折行/滚动位置（归 `mb4b_probe.py`）。
  · 店卡提示与焦点环裁切（归 `mb6b_probe.py`）。
  · 经济数字（一条都不读）。

跑法（本批禁 build，所以打 dev server）：
  npx vite --port 4247 --strictPort        （workdir: game）
  python -X utf8 tools\\gate\\mb7b_probe.py  [--url http://localhost:4247/]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

GATE = Path(__file__).resolve().parent
ROOT = GATE.parents[1]
UI = ROOT / "game" / "src" / "ui"
HUD_CSS = UI / "hud.css"
RESP_CSS = UI / "hud.responsive.css"
SLUG = "mb7b-2026-12-06"
OUT = ROOT / "game" / "data" / "evidence" / SLUG / "mb7b_probe"

URL = os.environ.get("PW_URL", "http://localhost:4247/")
TOUCH_MIN = 44.0
VIEWPORTS = (
    ("375x667-fine", 375, 667, False),
    ("375x667-coarse", 375, 667, True),
    ("393x852", 393, 852, False),
    ("320x640", 320, 640, False),
    ("1024x500", 1024, 500, False),
)

REP = dict(month=5, day=8, served=30, lost=14, revenue=1180, satSum=30 * 72,
           satCount=30, avgSat=72, lostQueue=3, lostPrice=2, lostWait=9, cash=30000)

PIN = """
(rep) => {
  const s = window.__laoyou && window.__laoyou.state;
  if (!s) return false;
  s.phase = 'closing';
  s.dayReport = rep;
  window.__laoyou.refresh();
  return true;
}
"""

MEASURE = """
() => {
  const q = (s) => document.querySelector(s);
  const stage = q('#stage');
  const btn = q('[data-day-next]');
  const body = q('.daybody');
  const r = (el) => {
    if (!el) return null;
    const b = el.getBoundingClientRect();
    return {x:+b.x.toFixed(1), y:+b.y.toFixed(1), w:+b.width.toFixed(1), h:+b.height.toFixed(1),
            right:+b.right.toFixed(1), bottom:+b.bottom.toFixed(1)};
  };
  const rb = r(btn);
  let hit = null;
  if (rb) {
    const node = document.elementFromPoint(rb.x + rb.w / 2, rb.y + rb.h / 2);
    hit = node ? (node === btn || btn.contains(node)) : false;
  }
  return {
    vw: innerWidth, vh: innerHeight,
    scale: stage ? +(stage.getBoundingClientRect().width / 1024).toFixed(4) : null,
    open: !!q('.dayreport') && !q('.dayreport').hidden,
    daybtn: rb,
    hitSelf: hit,
    inside: !!rb && rb.y >= -0.6 && rb.bottom <= innerHeight + 0.6,
    bodyScroll: body ? {sh: body.scrollHeight, ch: body.clientHeight,
                        oy: getComputedStyle(body).overflowY} : null,
    minHeight: btn ? getComputedStyle(btn).minHeight : null,
    coarse: matchMedia('(pointer: coarse)').matches,
  };
}
"""

INJECT_NO_FLOOR = """
() => {
  const id = 'probe-no-floor';
  let st = document.getElementById(id);
  if (!st) {
    st = document.createElement('style');
    st.id = id;
    st.textContent = '.daybtn{min-height:auto !important}';
    document.head.appendChild(st);
  }
}
"""

INJECT_TAP_MIN_FLAT = """
() => {
  const id = 'probe-tap-min-flat';
  let st = document.getElementById(id);
  if (!st) {
    st = document.createElement('style');
    st.id = id;
    st.textContent = ':root{--tap-min:44px !important}';
    document.head.appendChild(st);
  }
}
"""

CLEAR_INJECT = """
() => {
  for (const id of ['probe-no-floor', 'probe-tap-min-flat']) {
    const el = document.getElementById(id);
    if (el) el.remove();
  }
}
"""


# ---------------------------------------------------------------- 源码侧

def strip_comments(css: str) -> str:
    return re.sub(r"/\*[\s\S]*?\*/", "", css)


def rule_body(css: str, sel: str) -> str | None:
    clean = strip_comments(css)
    idx = clean.find(sel + " {")
    if idx < 0:
        return None
    open_ = clean.find("{", idx)
    close = clean.find("}", open_)
    if open_ < 0 or close < 0:
        return None
    return clean[open_ + 1:close]


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text)


FLOOR_RE = re.compile(r"min-height:\s*max\(\s*44px\s*,\s*var\(--tap-min\s*\)\s*\)")


def coarse_blocks(css: str) -> list[tuple[int, int]]:
    """返回 `@media (pointer: coarse)` 块的 [start, end) 区间。"""
    clean = strip_comments(css)
    spans = []
    for m in re.finditer(r"@media\s*\(pointer:\s*coarse\)\s*\{", clean):
        start = m.start()
        i = clean.find("{", start)
        depth = 0
        while i < len(clean):
            if clean[i] == "{":
                depth += 1
            elif clean[i] == "}":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        spans.append((start, i))
    return spans


# ---------------------------------------------------------------- 浏览器侧

def enter_game(pg) -> bool:
    try:
        pg.wait_for_selector(".sitecard", timeout=15000)
    except Exception:
        return False
    pg.click('.sitecard[data-site="alley"]')
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.click("[data-chips] .chip")
    pg.click("[data-open]")
    pg.wait_for_timeout(350)
    return True


def pin(pg) -> bool:
    ok = pg.evaluate(PIN, REP)
    pg.wait_for_timeout(220)
    return bool(ok)


def measure(pg) -> dict:
    return pg.evaluate(MEASURE)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--out-dir", default=str(OUT))
    args = ap.parse_args()
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    hud = HUD_CSS.read_text(encoding="utf-8")
    resp = RESP_CSS.read_text(encoding="utf-8")
    checks: list[dict] = []
    readings: dict = {}

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        print(("PASS " if ok else "FAIL ") + name + " :: " + detail)

    # ---- A 源码
    day = rule_body(hud, ".daybtn")
    evt = rule_body(hud, ".evtbtn")
    add("source_min_height_floor",
        bool(day) and bool(FLOOR_RE.search(norm(day or ""))),
        f"`.daybtn` 规则体 = {norm(day or '（找不到）')[:160]}")
    clean = strip_comments(hud)
    idx = clean.find(".daybtn {")
    inside_coarse = any(a <= idx < b for a, b in coarse_blocks(hud)) if idx >= 0 else True
    add("source_no_pointer_dependency",
        idx >= 0 and not inside_coarse,
        f"`.daybtn` 在 hud.css 的偏移 {idx}，落在 `@media (pointer: coarse)` 里 = {inside_coarse}")
    root = rule_body(resp, ":root")
    add("source_tap_min_on_root",
        bool(root) and "--tap-min: calc(44px / var(--stage-scale, 1))" in norm(root or ""),
        f":root 的 --tap-min = {re.search(r'--tap-min:[^;]+', norm(root or '')).group(0) if root and '--tap-min' in root else '（找不到）'}")
    add("source_evtbtn_floor",
        bool(evt) and bool(FLOOR_RE.search(norm(evt or ""))),
        f"`.evtbtn` 规则体 = {norm(evt or '（找不到）')[:160]}")
    bad = [s for s in (".daybtn", ".evtbtn")
           if "!important" in norm(rule_body(hud, s) or "") or "position: fixed" in norm(rule_body(hud, s) or "")]
    add("source_no_fixed_or_important", not bad, f"违规选择器 = {bad}")

    # ---- B 结构测试
    test_rel = "tools/mb7b.test.ts"
    proc = subprocess.run(["npx", "vitest", "run", test_rel], cwd=str(ROOT / "game"),
                          capture_output=True, text=True, shell=True, encoding="utf-8", errors="replace")
    m = re.search(r"Tests\s+(\d+)\s+passed", (proc.stdout or "") + (proc.stderr or ""))
    passed = int(m.group(1)) if m else 0
    add("struct_test_green", passed >= 5, f"{test_rel} 通过 {passed} 例（地板 ≥5）")

    # ---- C 运行时五档
    with sync_playwright() as p:
        br = p.chromium.launch()
        for tag, w, h, touch in VIEWPORTS:
            ctx = br.new_context(viewport={"width": w, "height": h}, has_touch=touch,
                                 is_mobile=touch, device_scale_factor=1)
            # 在**构建产物**上跑时 SW 会正常注册并接管（`sw_cleared` 就红）——
            # 与本仓其它探针同一做法：进页面就让注册自己退场，后续读数才可比。
            ctx.add_init_script(
                "if (navigator.serviceWorker) navigator.serviceWorker.getRegistrations()"
                ".then((rs) => rs.forEach((r) => r.unregister()));"
            )
            pg = ctx.new_page()
            errs: list[str] = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(args.url, wait_until="load")
            pg.evaluate("() => localStorage.removeItem('laoyou.save.v4')")
            pg.reload(wait_until="load")
            ok_enter = enter_game(pg)
            ok_pin = pin(pg) if ok_enter else False
            m2 = measure(pg)
            readings[tag] = m2
            btn_h = (m2.get("daybtn") or {}).get("h")
            add(f"hit_44_{tag}",
                bool(ok_pin and m2.get("open") and btn_h is not None and btn_h >= TOUCH_MIN - 0.05),
                f"进店={ok_enter} 钉打烊={ok_pin} 开={m2.get('open')} 高={btn_h} 屏幕 px"
                f"（scale={m2.get('scale')}，min-height={m2.get('minHeight')}，coarse={m2.get('coarse')}）")
            add(f"element_from_point_self_{tag}", m2.get("hitSelf") is True,
                f"中心点命中自己 = {m2.get('hitSelf')}")
            add(f"inside_viewport_{tag}", m2.get("inside") is True,
                f"按钮 {m2.get('daybtn')} vs 视口 {w}x{h}")
            bs = m2.get("bodyScroll") or {}
            add(f"body_still_scrolls_{tag}",
                bs.get("oy") in ("auto", "scroll") and (bs.get("sh") or 0) >= (bs.get("ch") or 0) - 1,
                f".daybody overflowY={bs.get('oy')} sh={bs.get('sh')} ch={bs.get('ch')}")
            pg.screenshot(path=str(out / f"day-{tag}.png"))
            if errs:
                readings.setdefault("errors", {})[tag] = errs
            ctx.close()

        # ---- D 判别力（固定 375×667 fine 一档）
        ctx = br.new_context(viewport={"width": 375, "height": 667}, has_touch=False,
                             is_mobile=False, device_scale_factor=1)
        pg = ctx.new_page()
        errs2: list[str] = []
        pg.on("pageerror", lambda e: errs2.append(str(e)))
        pg.goto(args.url, wait_until="load")
        pg.evaluate("() => localStorage.removeItem('laoyou.save.v4')")
        pg.reload(wait_until="load")
        enter_game(pg)
        pin(pg)
        base = measure(pg)
        pg.evaluate(INJECT_NO_FLOOR)
        pg.wait_for_timeout(120)
        red1 = measure(pg)
        pg.screenshot(path=str(out / "red-no-floor.png"))
        pg.evaluate(CLEAR_INJECT)
        pg.wait_for_timeout(120)
        back1 = measure(pg)
        readings["discriminative_no_floor"] = {
            "before": (base.get("daybtn") or {}).get("h"),
            "red": (red1.get("daybtn") or {}).get("h"),
            "after": (back1.get("daybtn") or {}).get("h"),
            "minHeight_red": red1.get("minHeight"),
        }
        ok_d1 = (base.get("daybtn") or {}).get("h", 0) >= TOUCH_MIN - 0.05 \
            and (red1.get("daybtn") or {}).get("h", 99) < TOUCH_MIN - 0.05 \
            and (back1.get("daybtn") or {}).get("h", 0) >= TOUCH_MIN - 0.05
        add("discriminative_no_floor", ok_d1,
            f"原文 {(base.get('daybtn') or {}).get('h')} → 注掉地板 "
            f"{(red1.get('daybtn') or {}).get('h')}（min-height={(red1.get('minHeight'))}）"
            f" → 撤销 {(back1.get('daybtn') or {}).get('h')}")

        pg.evaluate(INJECT_TAP_MIN_FLAT)
        pg.wait_for_timeout(120)
        red2 = measure(pg)
        pg.screenshot(path=str(out / "red-flat-tap-min.png"))
        pg.evaluate(CLEAR_INJECT)
        pg.wait_for_timeout(120)
        back2 = measure(pg)
        readings["discriminative_tap_min_unscaled"] = {
            "scale": red2.get("scale"),
            "before": (base.get("daybtn") or {}).get("h"),
            "red": (red2.get("daybtn") or {}).get("h"),
            "after": (back2.get("daybtn") or {}).get("h"),
            "minHeight_red": red2.get("minHeight"),
        }
        ok_d2 = (red2.get("daybtn") or {}).get("h", 99) < TOUCH_MIN - 0.05 \
            and (back2.get("daybtn") or {}).get("h", 0) >= TOUCH_MIN - 0.05
        add("discriminative_tap_min_unscaled", ok_d2,
            f"scale={red2.get('scale')}：原文 {(base.get('daybtn') or {}).get('h')} → "
            f"`--tap-min:44px` 舞台像素后 {(red2.get('daybtn') or {}).get('h')} → 撤销 "
            f"{(back2.get('daybtn') or {}).get('h')} 屏幕 px")

        # ---- E 环境
        # 两种环境要分开判：
        #   · dev server（4247）：没有 SW 接管，注册 0、缓存空 —— 这是原判据；
        #   · 构建产物（4246）：SW 正常注册并接管，缓存名是 `laoyoufen-<build id>`。
        #     这时判「只有一条、且是带版本号的缓存」，出现两条或没有版本号前缀
        #     就说明**旧包缓存没清**（批 JA′ 的病），照样红。
        reg, keys = pg.evaluate("""async () => {
          const regs = await navigator.serviceWorker.getRegistrations();
          const names = await caches.keys();
          return [regs.length, names];
        }""")
        clean_dev = reg == 0 and len(keys) == 0
        versioned = reg == 1 and len(keys) == 1 and str(keys[0]).startswith("laoyoufen-")
        add("sw_cleared", clean_dev or versioned,
            f"SW 注册 {reg}，缓存 {keys}"
            + ("（dev：无接管）" if clean_dev else "（构建产物：带版本号的单条缓存）" if versioned else "（有旧缓存残留）"))
        add("no_pageerror", not errs2, f"pageerror = {errs2}")
        ctx.close()
        br.close()

    total = len(checks)
    good = sum(1 for c in checks if c["ok"])
    report = {"url": args.url, "total": total, "passed": good,
              "checks": checks, "readings": readings}
    (out / "probe.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n=== {good}/{total} true ===")
    for c in checks:
        if not c["ok"]:
            print("RED:", c["name"], "::", c["detail"])
    return 0 if good == total else 1


if __name__ == "__main__":
    sys.exit(main())
