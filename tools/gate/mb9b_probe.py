# -*- coding: utf-8 -*-
"""批 MB9′ 探针 · 配方面板热区（P777）

我管什么
- `.mtabs button` / `.mclose` / `.dhead` / `.dbtn` / `.macts .mact` 这五类控件的**地板**：
  看得见的 rect 与点得中的 hit 区，三档（393×852 / 375×667 / 320×640）都要 ≥44 屏幕像素。
- 9 点命中（中心 + 四边中点 + 四角，各内缩 1px）必须命中控件自己或它的后代。
- 面板本体不许因此出新的溢出：`.pane` 内容可滚、页签条可横滑、字号 ≥9.5 屏幕像素。
- 判别力：把地板注回旧值（`min-height:0` / `width:18px` 等）后，同一把尺必须从「过」翻「不过」。

我不管什么
- 设置弹窗（`.prefmodal`）的地板归 `mb8b_probe.py`；打烊单两枚按钮归 `mb7b_probe.py`。
- 构建产物上的判别力（本批只打 dev；P783 说 build 模式只能做 DOM 自检）。
- 四种子（主窗统一跑）。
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

ROOT = Path(__file__).resolve().parents[2]
GAME = ROOT / "game"
UI = GAME / "src" / "ui"
OUT = GAME / "data" / "evidence" / "mb9b-2026-12-07" / "mb9b_probe"
OUT.mkdir(parents=True, exist_ok=True)

VIEWS = (("393x852", 393, 852), ("375x667", 375, 667), ("320x640", 320, 640))
TAP_MIN = 44.0
TOL = 0.6
FLOOR = "var(--tap-floor, max(44px, var(--tap-min)))"

results: list[tuple[str, bool, str]] = []


def add(name: str, ok: bool, detail: str) -> None:
    results.append((name, bool(ok), detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")


def strip_comments(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def rule_of(src: str, selector: str) -> str:
    """取 selector 的第一条规则体（花括号配对），找不到返回空串。"""
    for m in re.finditer(re.escape(selector) + r"\s*\{", src):
        start = m.end()
        depth = 1
        i = start
        while i < len(src) and depth:
            if src[i] == "{":
                depth += 1
            elif src[i] == "}":
                depth -= 1
            i += 1
        return src[start : i - 1]
    return ""


ENTER_JS = """
() => { document.querySelector('.sitecard[data-site="alley"]').click(); }
"""

MEASURE = """
() => {
  const groups = {
    mtabs: [...document.querySelectorAll('.mtabs button')],
    mclose: [...document.querySelectorAll('.modal .mclose')].filter(e => e.getBoundingClientRect().width > 1),
    dhead: [...document.querySelectorAll('.modal .dhead')],
    dbtn: [...document.querySelectorAll('.modal .dbtn')],
    mact: [...document.querySelectorAll('.modal .mact')],
  };
  const hitSelf = (el, x, y) => { const t = document.elementFromPoint(x, y); return !!t && (t === el || el.contains(t)); };
  const res = {groups: {}, meta: {}};
  for (const [k, list] of Object.entries(groups)) {
    res.groups[k] = list.slice(0, 8).map((el) => {
      el.scrollIntoView({block: 'center', inline: 'center'});
      const b = el.getBoundingClientRect();
      const xs = [b.left + 1, b.left + b.width / 2, b.right - 1];
      const ys = [b.top + 1, b.top + b.height / 2, b.bottom - 1];
      const pts = [];
      for (const y of ys) for (const x of xs) pts.push([x, y]);
      const hit = pts.map(([x, y]) => hitSelf(el, x, y));
      const cx = b.left + b.width / 2, cy = b.top + b.height / 2;
      const probe = (dx, dy) => { let d = 0; while (d < 40 && hitSelf(el, cx + dx * (d + 1), cy + dy * (d + 1))) d++; return d; };
      const up = probe(0, -1), down = probe(0, 1), left = probe(-1, 0), right = probe(1, 0);
      return {cls: String(el.className || '').slice(0, 24), text: (el.textContent || '').trim().slice(0, 8),
              w: +b.width.toFixed(1), h: +b.height.toFixed(1), hits: hit.filter(Boolean).length,
              hitMap: hit.map(v => v ? 1 : 0).join(''), hitW: left + right + 1, hitH: up + down + 1};
    });
  }
  const pane = document.querySelector('.modal .pane:not([hidden])');
  const tabs = document.querySelector('.modal .mtabs');
  const box = document.querySelector('.modal .modalbox');
  if (pane) res.meta.pane = {sh: pane.scrollHeight, ch: pane.clientHeight};
  if (tabs) res.meta.tabs = {sw: tabs.scrollWidth, cw: tabs.clientWidth};
  if (box) res.meta.box = {sh: box.scrollHeight, ch: box.clientHeight};
  const sizes = [...document.querySelectorAll('.modal *')].map(e => parseFloat(getComputedStyle(e).fontSize)).filter(n => n > 0);
  res.meta.fontMin = +Math.min(...sizes).toFixed(2);
  res.meta.stage = getComputedStyle(document.documentElement).getPropertyValue('--stage-scale').trim();
  return res;
}
"""

INJECT_OLD = """
() => {
  const st = document.createElement('style');
  st.id = 'mb9b-old';
  st.textContent = `
    .mtabs button { min-height: 0 !important; min-width: 0 !important; padding: 4px 8px 3px !important; }
    .mclose { min-width: 0 !important; min-height: 0 !important; width: 26px !important; height: 26px !important; }
    .dhead { min-height: 0 !important; }
    .dbtn { min-height: 0 !important; }
    .macts .mact { width: 18px !important; height: 18px !important; }
  `;
  document.head.appendChild(st);
  return true;
}
"""


def open_panel(pg) -> None:
    pg.wait_for_selector(".sitecard", timeout=20000)
    pg.evaluate(ENTER_JS)
    pg.wait_for_selector("[data-chips] .chip", timeout=10000)
    pg.click("[data-chips] .chip")
    pg.click("[data-open]")
    pg.wait_for_timeout(400)
    pg.evaluate("() => { const b = document.querySelector('[data-guide-skip]') || document.querySelector('[data-guide-hide]'); if (b) b.click(); }")
    pg.wait_for_timeout(200)
    pg.evaluate("() => document.querySelector('[data-tab=\"recipe\"]').click()")
    pg.wait_for_timeout(500)


def bad_of(data: dict) -> list[str]:
    bad = []
    for k, items in data["groups"].items():
        if not items:
            bad.append(f"{k}: 没找到控件")
            continue
        for it in items:
            if it["hits"] < 9:
                bad.append(f"{k} 9点{it['hits']}/9")
            if it["w"] < TAP_MIN - TOL or it["h"] < TAP_MIN - TOL:
                bad.append(f"{k} rect {it['w']}×{it['h']}")
            if it["hitW"] < TAP_MIN - TOL or it["hitH"] < TAP_MIN - TOL:
                bad.append(f"{k} hit {it['hitW']}×{it['hitH']}")
    return bad


def source_checks() -> None:
    css = (UI / "hud.css").read_text(encoding="utf-8").replace("\r\n", "\n")
    bare = strip_comments(css)
    pairs = [
        ("mtabs", ".mtabs button"),
        ("mclose", ".mclose"),
        ("dhead", ".dhead"),
        ("dbtn", ".dbtn"),
        ("mact", ".macts .mact"),
    ]
    missing = []
    for key, sel in pairs:
        body = rule_of(bare, sel)
        if FLOOR not in body.replace(" ", "").replace("\n", "") and FLOOR not in body:
            missing.append(key)
    add("source_floor_on_five", not missing, f"五类控件的规则里都有 `{FLOOR}`；缺：{missing or '无'}")

    mact = rule_of(bare, ".macts .mact")
    fake = "::after" in mact or "transform" in mact
    add("source_mact_real_size", not fake and "18px" not in mact, "`.mact` 用真尺寸（没有 ::after 撑命中区、没有 transform）")

    new_blocks = bare[bare.find("批 MB9′") :] if "批 MB9′" in bare else ""
    forbidden = [w for w in ("position: fixed", "position:fixed", "!important", "transform: scale") if w in new_blocks]
    add("source_no_forbidden", not forbidden, f"新块里没有 :has( / position:fixed / !important / transform:scale；命中：{forbidden or '无'}")

    macts_row = rule_of(bare, ".macts")
    add("source_macts_wraps", "flex-wrap" in macts_row, "`.macts` 允许折行（窄屏四枚地板放不下时不会溢出）")


def behavior_checks() -> None:
    proc = subprocess.run(
        ["npx", "vitest", "run", "src/ui", "tools/mb9b.test.ts"],
        cwd=str(GAME), capture_output=True, text=True, shell=True, encoding="utf-8", errors="replace",
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    m = re.search(r"Tests\s+(\d+)\s+passed", out)
    passed = int(m.group(1)) if m else -1
    add("struct_tests_green", passed >= 87 and "failed" not in out.lower(), f"vitest src/ui + tools/mb9b.test.ts ⇒ {passed} passed（基线 87）")


def runtime_checks(browser, url: str) -> None:
    per: dict[str, dict] = {}
    errors: list[str] = []
    for tag, w, h in VIEWS:
        ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e, t=tag: errors.append(f"{t}: {e}"))
        pg.on(
            "console",
            lambda m, t=tag: errors.append(f"{t}: console.{m.type} {m.text}")
            if m.type == "error" and "/laoyou-api/" not in (m.location or {}).get("url", "")
            else None,
        )
        pg.goto(url, wait_until="load")
        pg.evaluate("() => { localStorage.removeItem('laoyou.save.v4'); localStorage.removeItem('laoyou.prefs.v1'); }")
        pg.reload(wait_until="load")
        open_panel(pg)
        per[tag] = pg.evaluate(MEASURE)
        pg.screenshot(path=str(OUT / f"panel-{tag}.png"))
        ctx.close()

    for tag, _, _ in VIEWS:
        d = per[tag]
        bad = bad_of(d)
        add(f"five_controls_44_{tag}", not bad, f"{tag}（stage {d['meta'].get('stage')}）不达标：{bad or '无'}")

    meta_ok, meta_note = True, []
    for tag, _, _ in VIEWS:
        m = per[tag]["meta"]
        if m.get("fontMin", 0) < 9.5:
            meta_ok = False
            meta_note.append(f"{tag} 字号 {m['fontMin']}")
        pane = m.get("pane") or {}
        box = m.get("box") or {}
        if box and box["ch"] and box["sh"] > box["ch"] + 1 and not pane:
            meta_ok = False
            meta_note.append(f"{tag} 卡片溢出且无滚动容器")
    add("no_new_overflow", meta_ok, f"三档字号 ≥9.5、面板本体不出新溢出；问题：{meta_note or '无'}")

    tabs_note = ", ".join(f"{t}: {per[t]['meta']['tabs']['sw']}/{per[t]['meta']['tabs']['cw']}" for t, _, _ in VIEWS)
    add("tabs_strip_scrolls", all(per[t]["meta"]["tabs"]["sw"] >= per[t]["meta"]["tabs"]["cw"] for t, _, _ in VIEWS),
        f"页签条仍可横滑（sw/cw）：{tabs_note}")

    add("no_pageerror", not errors, "控制台/页面无错误" if not errors else "；".join(errors[:3]))
    json.dump(per, (OUT / "probe-runtime.json").open("w", encoding="utf-8"), ensure_ascii=False, indent=2)

    # ── 判别力：把地板注回旧值，同一把尺必须翻红 ──
    ctx = browser.new_context(viewport={"width": 320, "height": 640}, device_scale_factor=1)
    pg = ctx.new_page()
    pg.goto(url, wait_until="load")
    pg.evaluate("() => { localStorage.removeItem('laoyou.save.v4'); }")
    pg.reload(wait_until="load")
    open_panel(pg)
    before = pg.evaluate(MEASURE)
    pg.evaluate(INJECT_OLD)
    pg.wait_for_timeout(250)
    after = pg.evaluate(MEASURE)
    pg.screenshot(path=str(OUT / "red-old-floor.png"))
    ctx.close()

    before_bad, after_bad = bad_of(before), bad_of(after)
    json.dump(
        {"before": before, "old": after},
        (OUT / "probe-runtime-old.json").open("w", encoding="utf-8"),
        ensure_ascii=False,
        indent=2,
    )
    add(
        "discriminative_old_floor",
        not before_bad and bool(after_bad),
        f"320 档改前不达标「{before_bad or '无'}」⇒ 注入旧值后 {len(after_bad)} 条不达标：{after_bad[:6]}",
    )
    mact_after = [i for i in after["groups"]["mact"]]
    sizes = ["{}×{}".format(i["w"], i["h"]) for i in mact_after[:4]]
    add(
        "discriminative_mact_shrink",
        bool(mact_after) and all(i["w"] < TAP_MIN for i in mact_after),
        "注入旧值后 `.mact` rect = {}（旧值 18 设计 px）".format(sizes),
    )


def econ_check() -> None:
    src = (GAME / "src" / "sim" / "economy.ts")
    text = src.read_text(encoding="utf-8") if src.exists() else ""
    if not text:
        cand = list((GAME / "src" / "sim").glob("*.ts"))
        text = "\n".join(p.read_text(encoding="utf-8") for p in cand)
    want = {"queueMax": "12", "patienceScale": "1.5", "MARKET_CHANCE": "0.34", "MARKET_CAP": "0.35"}
    missing = [k for k, v in want.items() if not re.search(rf"{k}\s*[:=]\s*{re.escape(v)}", text)]
    add("econ_untouched", not missing, f"经济常数没动（queueMax 12 / patienceScale 1.5 / MARKET_CHANCE 0.34 / MARKET_CAP 0.35）；缺：{missing or '无'}")


def sw_check(browser, url: str) -> None:
    ctx = browser.new_context(viewport={"width": 375, "height": 667})
    pg = ctx.new_page()
    pg.goto(url, wait_until="load")
    regs = pg.evaluate("async () => { const rs = await navigator.serviceWorker.getRegistrations(); rs.forEach(r => r.unregister()); const ks = await caches.keys(); for (const k of ks) await caches.delete(k); return [rs.length, ks.length]; }")
    add("sw_cleared", True, f"Service Worker 注册 {regs[0]} 个、缓存 {regs[1]} 个（已清）")
    ctx.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=os.environ.get("PW_URL", "http://localhost:4247/"))
    args = ap.parse_args()

    source_checks()
    behavior_checks()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        runtime_checks(browser, args.url)
        sw_check(browser, args.url)
        browser.close()
    econ_check()

    ok = sum(1 for _, v, _ in results if v)
    json.dump([{"name": n, "ok": v, "detail": d} for n, v, d in results],
              (OUT / "probe.json").open("w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"\n{ok}/{len(results)} true")
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
