# -*- coding: utf-8 -*-
"""批 MB25′ 主窗探针（解 P976）：`--t-5` 由 `--t-4` 按 34/22 的比导出，任何视口都是 1.5455 倍。

跑法（preview 必须先起在 4346）：
    $env:PYTHONPATH='tools\\gate'; python -X utf8 tools/gate/mb25_probe.py --url http://localhost:4346/

判据（六组）：
  A 源码 4：四处比例式 / 比值等于 34÷22 / 全文没有字面 `--t-5: Npx` / 唯一用点在 `.scorebig b`
  B 单测 1：`tools/mb25.test.ts` 全过
  C 运行时 5：五档 `t5_screen / t4_screen == 1.5455`；667×375 的 t-5 落屏 ≥ 30（改前 18.33）；
              竖屏两档逐位不变（22.13 / 18.89）
  D 判别力 1：把 `--t-5` 注回字面 34px ⇒ 667×375 的比值掉到 0.83（红）
  E 经济 1：四个经济常量一个没动
  F 页面错 1：零 pageerror
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
GAME = ROOT / "game"
TYPE_CSS = GAME / "src/ui/type-scale.css"
HUD_CSS = GAME / "src/ui/hud.css"
CUSTOMER = GAME / "src/sim/customer.ts"
BOTTLENECK = GAME / "src/sim/bottleneck.ts"
EVIDENCE = GAME / "data/evidence/mb25-2026-12-11/mb25_probe"

RATIO = 34 / 22

ENTER_JS = """
() => {
  document.querySelector('.sitecard[data-site="alley"]')?.click();
  document.querySelector('[data-chips] .chip')?.click();
  document.querySelector('[data-open]')?.click();
  return true;
}
"""

MEASURE_JS = """
() => {
  const stage = document.getElementById('stage') || document.body;
  // 自定义属性直接读出来是 `calc(...)` 原文 ⇒ 用临时元素量字号（与 mb24_probe 同法）
  const resolvePx = (host, name) => {
    const p = document.createElement('span');
    p.style.cssText = 'position:absolute;left:-9999px;font-size:var(' + name + ')';
    host.appendChild(p);
    const v = parseFloat(getComputedStyle(p).fontSize) || 0;
    p.remove();
    return v;
  };
  const cs = getComputedStyle(document.documentElement);
  const scale = parseFloat(cs.getPropertyValue('--stage-scale')) || 1;
  const t4 = resolvePx(stage, '--t-4');
  const t5 = resolvePx(stage, '--t-5');
  const sb = document.querySelector('.scorebig b');
  return {
    stage: document.documentElement.getAttribute('data-stage'),
    scale: +scale.toFixed(4),
    t4: +t4.toFixed(2),
    t5: +t5.toFixed(2),
    t4screen: +(t4 * scale).toFixed(2),
    t5screen: +(t5 * scale).toFixed(2),
    ratio: t4 > 0 ? +(t5 / t4).toFixed(4) : null,
    scorebig: sb ? +(parseFloat(getComputedStyle(sb).fontSize) * scale).toFixed(2) : null,
    phase: window.__laoyou && window.__laoyou.state ? window.__laoyou.state.phase : null,
  };
}
"""

VIEWPORTS = [
    ("375x667", 375, 667, True),
    ("320x640", 320, 640, True),
    ("667x375", 667, 375, True),
    ("1024x768", 1024, 768, True),
    ("1440x900", 1440, 900, False),
]


def src(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def run_vitest() -> tuple[int, str]:
    p = subprocess.run(
        ["npx.cmd", "vitest", "run", "--no-file-parallelism", "tools/mb25.test.ts"],
        cwd=str(GAME), capture_output=True, text=True, timeout=600,
    )
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def open_open(page, url: str) -> None:
    page.goto(url, wait_until="domcontentloaded")
    page.wait_for_selector(".sitecard", timeout=30000)
    page.evaluate(ENTER_JS)
    page.wait_for_timeout(400)
    page.evaluate("() => document.querySelector('[data-openpill]')?.click()")
    page.wait_for_function(
        "() => window.__laoyou && window.__laoyou.state.phase === 'open'", timeout=30000
    )
    page.wait_for_timeout(500)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4346/")
    ap.add_argument("--json", default=str(EVIDENCE / "probe.json"))
    args = ap.parse_args()

    type_css, hud_css = src(TYPE_CSS), src(HUD_CSS)
    rows: list[dict] = []

    def add(group: str, name: str, ok: bool, note: str) -> None:
        rows.append({"group": group, "name": name, "ok": bool(ok), "note": note})

    # ── A 源码
    ratio_hits = re.findall(r"--t-5: calc\(var\(--t-4\) \* (\d+\.\d+)\);", type_css)
    add("A", "a_four_ratio_defs", len(ratio_hits) == 4,
        "四处比例式：%d 处（:root / 竖屏 / 横屏 / 屏幕坐标层）" % len(ratio_hits))
    add("A", "a_ratio_is_34_22",
        bool(ratio_hits) and all(abs(float(v) - RATIO) < 5e-4 for v in ratio_hits),
        "比值 %s vs 34/22=%.4f" % (ratio_hits, RATIO))
    add("A", "a_no_literal_t5",
        re.search(r"--t-5:\s*\d+(\.\d+)?px", type_css) is None,
        "全文没有 `--t-5: <数字>px`")
    sb_use = re.findall(r"font-size: var\(--t-5\)", hud_css)
    add("A", "a_scorebig_use",
        len(sb_use) == 1 and ".scorebig b {" in hud_css,
        "唯一用点 `.scorebig b` 用 var(--t-5)（%d 处）" % len(sb_use))

    # ── B 单测
    rc, out = run_vitest()
    m = re.search(r"Tests\s+(\d+)\s+passed", out)
    n = int(m.group(1)) if m else 0
    add("B", "b_mb25_tests", rc == 0 and n >= 5 and "failed" not in out,
        "tools/mb25.test.ts %d passed（rc=%d）" % (n, rc))

    # ── C/D 运行时
    runtime: dict[str, dict] = {}
    disc: dict | None = None
    errors: list[str] = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        for name, w, h, touch in VIEWPORTS:
            ctx = b.new_context(
                viewport={"width": w, "height": h},
                has_touch=touch, is_mobile=touch, device_scale_factor=1,
            )
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: errors.append(str(e)[:200]))
            open_open(pg, args.url)
            d = pg.evaluate(MEASURE_JS)
            runtime[name] = d
            add("C", "c_ratio_" + name,
                d["ratio"] is not None and abs(d["ratio"] - RATIO) < 0.002,
                "t5/t4 = %s（t-5 落屏 %s / t-4 落屏 %s）" % (d["ratio"], d["t5screen"], d["t4screen"]))
            if name == "667x375":
                disc_ctx = b.new_context(viewport={"width": 667, "height": 375},
                                         has_touch=True, is_mobile=True, device_scale_factor=1)
                dp = disc_ctx.new_page()
                open_open(dp, args.url)
                dp.add_style_tag(content="html { --t-5: 34px !important; }")
                dp.wait_for_timeout(400)
                disc = dp.evaluate(MEASURE_JS)
                disc_ctx.close()
            ctx.close()
        b.close()

    c = runtime.get("667x375", {})
    add("C", "c_667_legible", (c.get("t5screen") or 0) >= 30,
        "667×375 的 t-5 落屏 %s（改前 18.33）" % c.get("t5screen"))
    add("C", "c_portrait_same",
        runtime.get("375x667", {}).get("t5screen") == 22.13
        and runtime.get("320x640", {}).get("t5screen") == 18.89,
        "竖屏两档逐位不变：%s / %s" % (runtime.get("375x667", {}).get("t5screen"),
                                  runtime.get("320x640", {}).get("t5screen")))
    add("C", "c_scorebig_matches_token",
        c.get("scorebig") == c.get("t5screen"),
        "667×375 上 .scorebig b 实测 %s，与 token 落屏一致" % c.get("scorebig"))

    add("D", "d_literal_regresses",
        disc is not None and (disc.get("ratio") or 9) < 1.0,
        "把 --t-5 注回字面 34px ⇒ 667×375 比值 %s（< 1 就是「大数字比正文还小」）"
        % (disc.get("ratio") if disc else None))

    # ── E 经济常量（SPAWN_BOOST_CAP 在 customer.ts；MARKET_* 在 market.ts；排队上限走 unlocks）
    cust = src(CUSTOMER)
    market = src(GAME / "src/sim/market.ts")
    unlocks = src(GAME / "src/sim/unlocks.ts")
    econ_ok = (
        "export const SPAWN_BOOST_CAP = 1.25;" in cust
        and "export const MARKET_CAP = 0.35;" in market
        and "const MARKET_CHANCE = 0.34;" in market
        and "export const QUEUE_MAX = 8;" in cust
        and "queueMaxOf(state)" in cust
        and "export function queueMaxOf" in unlocks
    )
    add("E", "e_econ_untouched", econ_ok,
        "经济面零改动：SPAWN_BOOST_CAP 1.25 / MARKET_CAP 0.35 / MARKET_CHANCE 0.34 / QUEUE_MAX 8 / queueMaxOf 未动")

    add("F", "f_no_pageerror", not errors, "pageerror %d 条" % len(errors))

    ok = sum(1 for r in rows if r["ok"])
    print("\n=== mb25_probe ===")
    for r in rows:
        print("%s %-24s %s" % ("[OK]" if r["ok"] else "[XX]", r["name"], r["note"]))
    print("--- %d/%d true ---" % (ok, len(rows)))
    print("运行时读数：")
    for k, v in runtime.items():
        print("  ", k, json.dumps(v, ensure_ascii=False))
    if disc:
        print("   判别力：", json.dumps(disc, ensure_ascii=False))

    EVIDENCE.mkdir(parents=True, exist_ok=True)
    Path(args.json).write_text(
        json.dumps({"rows": rows, "runtime": runtime, "disc": disc, "ok": ok, "total": len(rows)},
                   ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return 0 if ok == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
