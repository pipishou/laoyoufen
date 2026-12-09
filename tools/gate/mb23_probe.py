# -*- coding: utf-8 -*-
"""批 MB23′ 探针 · P921（底栏环路 + 横屏营业期三按钮点不到）

跑法（先起 preview，工作目录 game/）：
    npx vite preview --port 4346 --strictPort
    cd ..
    python -X utf8 tools\\gate\\mb23_probe.py --url http://localhost:4346/

判据分六组：
  A 源码 4 条：dock 钉 44 屏幕像素 / 环路注释 / 横屏 #right 上界+自滚 / coarse 下 order 前置
  B 真跑 1 条：mb23.test.ts 全过
  C 运行时 5 条：五个视口的三枚营业期按钮 `elementFromPoint` 命中自身且 ≥44×44
  D 判别力 2 条：把 dock 地板注回变量 ⇒ 667×375 崩；把 order 注回 0 ⇒ 667×375 点不到
  E 经济 1 条：四个常量没被碰
  F 页面错 1 条：pageerror = 0
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GAME = ROOT / "game"
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mb15b_probe as _M  # noqa: E402

_ENTER = _M.ENTER  # 开店那一步（选铺面 + 起名字 + 开门）只维护在 mb15b_probe 里
EVID = GAME / "data" / "evidence" / "mb23-2026-12-10" / "mb23_probe"
RESP = GAME / "src" / "ui" / "hud.responsive.css"
VIEWPORTS = ((667, 375), (1024, 768), (1440, 900), (375, 667), (320, 640))

PROBE_JS = r"""() => {
  const box = (el) => { if (!el) return null; const b = el.getBoundingClientRect(); return { x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height) }; };
  const dock = document.querySelector('#phone-dock');
  const right = document.querySelector('#right');
  const btns = [...document.querySelectorAll('.fzbtn')].map((b) => {
    const bb = b.getBoundingClientRect();
    const cx = Math.round(bb.x + bb.width / 2), cy = Math.round(bb.y + bb.height / 2);
    const hit = document.elementFromPoint(cx, cy);
    return { t: b.textContent.trim(), w: Math.round(bb.width), h: Math.round(bb.height),
      hitSelf: !!hit && (hit === b || b.contains(hit)),
      who: hit ? (hit.id ? '#' + hit.id : (hit.className || hit.tagName)).toString().slice(0, 24) : null };
  });
  return {
    scale: getComputedStyle(document.documentElement).getPropertyValue('--stage-scale').trim(),
    bodyPadB: getComputedStyle(document.body).paddingBottom,
    dock: box(dock),
    right: box(right),
    btns,
  };
}"""

DOCK_BACK = """
#phone-dock { --tap-floor: max(44px, var(--tap-min)) !important; }
"""
ORDER_BACK = """
html[data-stage="landscape"] #right > .frenzy { order: 0 !important; }
"""


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def run_vitest() -> tuple[int, str]:
    r = subprocess.run(
        ["npx.cmd", "vitest", "run", "--no-file-parallelism", "tools/mb23.test.ts"],
        cwd=str(GAME), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
    )
    tail = (r.stdout or "") + (r.stderr or "")
    m = re.search(r"Tests\s+(\d+) passed", tail)
    return (r.returncode, f"{m.group(1) if m else '?'} 例 · rc={r.returncode}")


def start_browser():
    from playwright.sync_api import sync_playwright

    return sync_playwright().start()


def open_open(pw, url: str, w: int, h: int, inject: str = ""):
    """带触屏进入营业中，并关掉引导卡（否则 `.guide` 会把 #right 整块盖住）。"""
    browser = pw.chromium.launch()
    ctx = browser.new_context(viewport={"width": w, "height": h}, has_touch=True, is_mobile=True, device_scale_factor=2)
    pg = ctx.new_page()
    errors: list[str] = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(url, wait_until="domcontentloaded")
    pg.wait_for_selector(".sitecard", timeout=20000)
    pg.evaluate(_ENTER)
    pg.wait_for_timeout(400)
    pg.evaluate("() => document.querySelector('[data-openpill]')?.click()")
    pg.wait_for_function("() => window.__laoyou && window.__laoyou.state.phase === 'open'", timeout=20000)
    pg.wait_for_timeout(300)
    for sel in ("[data-guide-skip]", "[data-guide-hide]"):
        if pg.evaluate("(s) => !!document.querySelector(s)", sel):
            pg.evaluate("(s) => document.querySelector(s).click()", sel)
            pg.wait_for_timeout(150)
    if inject:
        pg.add_style_tag(content=inject)
        pg.wait_for_timeout(350)
    return browser, ctx, pg, errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4346/")
    ap.add_argument("--json", default="")
    args = ap.parse_args()

    rows: list[dict] = []

    def add(name: str, ok: bool, detail: str) -> None:
        rows.append({"name": name, "ok": bool(ok), "detail": detail})
        print(("  PASS " if ok else "  FAIL ") + name + "：" + detail)

    css = read(RESP)

    # ---- A 源码 ----
    at = css.find("#phone-dock {")
    block = css[at:at + 900]
    add("a_dock_floor_screen_px", "--tap-floor: 44px;" in block and "--tap-floor: 44px;" not in "", "dock 自己钉 44 屏幕像素")

    note = block
    add("a_loop_note", ("互为输入" in note or "环路" in note) and "456" in note, "病根注释在（环路 + 实测 456）")

    lat = css.find('html[data-stage="landscape"] #right {')
    lat_block = css[lat:lat + 420] if lat >= 0 else ""
    add("a_landscape_right_scroll", "overflow-y: auto;" in lat_block and "max-height: calc(100% - 70px);" in lat_block, "横屏 #right 有上界 + 自滚")

    frz = css.find("html[data-stage=\"landscape\"] #right > .frenzy")
    frz_around = css[max(0, frz - 520):frz + 120] if frz >= 0 else ""
    add("a_frenzy_order", "order: -1;" in frz_around and "@media (pointer: coarse)" in frz_around, "粗指针横屏把 .frenzy 排到最前")

    # ---- B 真跑测试 ----
    rc, detail = run_vitest()
    add("b_mb23_tests", rc == 0, detail)

    # ---- C 运行时五档 ----
    pw = start_browser()
    runtime: dict[str, dict] = {}
    err_total = 0
    try:
        for w, h in VIEWPORTS:
            browser, ctx, pg, errors = open_open(pw, args.url, w, h)
            d = pg.evaluate(PROBE_JS)
            runtime[f"{w}x{h}"] = d
            err_total += len(errors)
            ok = all(b["w"] >= 44 and b["h"] >= 44 and b["hitSelf"] for b in d["btns"]) and len(d["btns"]) == 3
            worst = "; ".join(f"{b['t']} {b['w']}×{b['h']}" + ("✓" if b["hitSelf"] else f"✗{b['who']}") for b in d["btns"])
            add(f"c_buttons_{w}x{h}", ok, f"scale={d['scale']} dock={d['dock']['h'] if d['dock'] else '-'} · {worst}")
            ctx.close()
            browser.close()

        # ---- D 判别力：把病根注回去，667×375 必须崩 ----
        browser, ctx, pg, _ = open_open(pw, args.url, 667, 375, DOCK_BACK)
        d = pg.evaluate(PROBE_JS)
        dock_h = d["dock"]["h"] if d["dock"] else 0
        bad = [b for b in d["btns"] if not b["hitSelf"]]
        add("d_dock_floor_back", dock_h > 300 and len(bad) >= 1, f"dock 高 {dock_h}（改前 456）· 点不到 {len(bad)}/3")
        ctx.close()
        browser.close()

        browser, ctx, pg, _ = open_open(pw, args.url, 667, 375, ORDER_BACK)
        d = pg.evaluate(PROBE_JS)
        bad = [b for b in d["btns"] if not b["hitSelf"]]
        add("d_order_back", len(bad) >= 1, f"order 注回 0 ⇒ 点不到 {len(bad)}/3（{bad[0]['who'] if bad else '-'}）")
        ctx.close()
        browser.close()
    finally:
        pw.stop()

    # ---- E 经济未动 ----
    flow = (GAME / "src" / "data" / "balance.ts").read_text(encoding="utf-8")
    mkt = (GAME / "src" / "sim" / "market.ts").read_text(encoding="utf-8")

    def pick(text: str, key: str) -> str:
        m = re.search(r"^\s*(?:export\s+)?(?:const\s+)?" + key + r"\s*[:=]\s*([\d.]+)", text, re.M)
        return m.group(1) if m else "?"

    econ = {"queueMax": pick(flow, "queueMax"), "patienceScale": pick(flow, "patienceScale"),
            "MARKET_CHANCE": pick(mkt, "MARKET_CHANCE"), "MARKET_CAP": pick(mkt, "MARKET_CAP")}
    add("e_econ_untouched", econ["queueMax"] == "12" and econ["patienceScale"] == "1.5" and econ["MARKET_CHANCE"] == "0.34" and econ["MARKET_CAP"] == "0.35",
        " · ".join(f"{k} {v}" for k, v in econ.items()))

    # ---- F 页面错 ----
    add("f_no_pageerror", err_total == 0, f"pageerror {err_total} 条")

    EVID.mkdir(parents=True, exist_ok=True)
    out = {"rows": rows, "runtime": runtime, "ok": all(r["ok"] for r in rows)}
    (EVID / "probe.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.json:
        Path(args.json).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"== {sum(1 for r in rows if r['ok'])}/{len(rows)} true ==")
    return 0 if out["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
