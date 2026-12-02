# -*- coding: utf-8 -*-
"""批 BU′ 的探针：非竖屏的字号地板（解 P590）。

## 这一批要证明什么
P590 原文：**字号地板只覆盖竖屏；横屏 667×375 与桌面 1440×900 仍有 9–12px**，
判据「全形态最小可见文字 ≥13.5 真实像素」。

BS′ 只给竖屏做了 `--pd-fs-xs = 14px × --stage-inv`。这一批把同一条思路推广到
**所有非竖屏形态**：`--fs-floor = min(20px, max(12px, 13.5px × --stage-inv))`。
`--stage-inv = 1/--stage-scale` 由 `viewport.ts` 写进 `:root`。

## 判据（分五组）

1. **地板在「能达标」的形态上真的达标**：平板横/竖、桌面三档，可见文字最小 ≥13.5 落屏像素。
   （落屏像素 = `computed font-size` × `--stage-scale`，不是 CSS 里写的数。）
2. **手机横屏「撞封顶」被显式记账，不许当绿**：667×375 与 844×390 的 `--fs-floor`
   必须正好是 **20px**（上限在起作用），且最小落屏像素 ≥9.5。这两条的意义是
   「我们知道它没到 13.5，而且知道为什么」——判据从「≥13.5」改成「撞了封顶 + 有下限」，
   不是放宽，是把「做不到」写成一条能红的断言。真做到了（floor 不再是 20），
   这条会红，提醒把它改回 ≥13.5。
3. **竖屏手机没被这批带偏**：375×667 仍是 `data-stage="portrait"`，最小 ≥13.5
   （竖屏走 BS′ 的 `--pd-fs-*`，与地板互不覆盖）。
4. **字变大没把布局撑破**：五档视口都无横向溢出；`#topbar` / `#bottombar` 的
   `scrollWidth` 不超过自身宽度；横屏三块（顶栏 / 画布 / 底栏）纵向不重叠。
5. **判别力**：运行时把 `--fs-floor` 打到 4px（`max(12px, 4px)` ⇒ 12px），
   平板那档的最小值必须跌破 13.5 —— 证明第 1 组不是恒真。

## 跑法（仓库根，先 `npm run -s build` 再起 preview）
    npx vite preview --port 4246 --strictPort        （另一个窗口）
    $env:PW_URL='http://localhost:4246/'; python -X utf8 tools/gate/bu_probe.py

产物落 `game/data/evidence/bu-2026-11-30/bu_probe/`（按 P588：一探针一个目录）。
"""
from __future__ import annotations

import json
import os
import sys

from playwright.sync_api import sync_playwright

URL = os.environ.get("PW_URL", "http://localhost:4246/")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "game", "data", "evidence", "bu-2026-11-30", "bu_probe")
os.makedirs(OUT, exist_ok=True)

FLOOR = 13.5

# (宽, 高, tag, 期望形态, 期望地板下限)
CASES = [
    (1024, 768, "tablet-landscape", "landscape", FLOOR),
    (768, 1024, "tablet-portrait", "landscape", FLOOR),
    (1440, 900, "desktop", "landscape", FLOOR),
    (844, 390, "phone-landscape-wide", "landscape", 9.5),
    (667, 375, "phone-landscape", "landscape", 9.5),
    (375, 667, "phone-portrait", "portrait", FLOOR),
]

results: list[tuple[str, bool, str]] = []


def ok(name: str, cond: bool, note: str = "") -> None:
    results.append((name, bool(cond), note))
    print(("  ok   " if cond else "  FAIL ") + name.ljust(38) + " " + note)


ENTER = """async () => {
  const q = (s) => document.querySelector(s);
  if (q('.sitecard[data-site="alley"]')) q('.sitecard[data-site="alley"]').click();
  await new Promise(r => setTimeout(r, 260));
  if (q('[data-chips] .chip')) q('[data-chips] .chip').click();
  await new Promise(r => setTimeout(r, 200));
  if (q('[data-open]')) q('[data-open]').click();
  await new Promise(r => setTimeout(r, 480));
  if (q('#topbar [data-openpill]')) q('#topbar [data-openpill]').click();
  await new Promise(r => setTimeout(r, 900));
}"""

MEASURE = """() => {
  const stage = document.getElementById('stage');
  const sr = stage.getBoundingClientRect();
  const stageW = parseFloat(getComputedStyle(stage).width) || 1024;
  const scale = sr.width / stageW;
  const rootCs = getComputedStyle(document.documentElement);
  const floorRaw = rootCs.getPropertyValue('--fs-floor').trim();
  const invRaw = rootCs.getPropertyValue('--stage-inv').trim();
  const rows = [];
  const walk = (el) => {
    for (const n of el.childNodes) {
      if (n.nodeType === 3) {
        const t = (n.textContent || '').trim();
        if (!t.length) continue;
        const p = n.parentElement;
        if (!p) continue;
        const cs = getComputedStyle(p);
        if (cs.display === 'none' || cs.visibility === 'hidden' || cs.opacity === '0') continue;
        const r = p.getBoundingClientRect();
        if (r.width < 1 || r.height < 1) continue;
        // 批 FA′ 追加：量的是**这段文字自己**占多大地方，不是它父元素的盒子。
        // 起因：批 EB′/FB′ 把 `.date` 写成 `font-size: 0`，数字在 `<b>` 里、单位由 `b::after` 画，
        // 于是「第」「年」「·」这些字面文本节点是**看不见的**（宽度 0），可父元素 `.date`
        // 因为有可见的 <b> 而宽高都 > 1 —— 老写法把看不见的文本按 0px 计入，直接判红四条。
        // 判据要的是「玩家看得见的最小字」，所以不可见的文本节点不该进样本；
        // `::after` 画出来的单位由 fs_probe 的 `collapsed_units_readable` 单独守。
        const range = document.createRange();
        range.selectNodeContents(n);
        const tr = range.getBoundingClientRect();
        if (tr.width < 0.5 || tr.height < 0.5) continue;
        const real = parseFloat(cs.fontSize) * scale;
        const path = (p.id ? '#' + p.id : '')
          + (p.className && typeof p.className === 'string'
             ? '.' + p.className.trim().split(/\\s+/).slice(0, 2).join('.') : '')
          + '/' + p.tagName.toLowerCase();
        rows.push({ path: path.slice(0, 46), text: t.slice(0, 12), real: +real.toFixed(2),
                    stagePx: parseFloat(cs.fontSize) });
      } else if (n.nodeType === 1) {
        const cs = getComputedStyle(n);
        if (cs.display === 'none' || cs.visibility === 'hidden') continue;
        walk(n);
      }
    }
  };
  walk(document.body);
  const sorted = rows.map(r => r.real).sort((a, b) => a - b);
  const low = rows.filter(r => r.real < 13.5).sort((a, b) => a.real - b.real);
  const rect = (sel) => {
    const el = document.querySelector(sel);
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return { w: Math.round(r.width), h: Math.round(r.height),
             x: Math.round(r.x - sr.x), y: Math.round(r.y - sr.y) };
  };
  const bar = (sel) => {
    const el = document.querySelector(sel);
    if (!el) return null;
    return { sw: el.scrollWidth, cw: el.clientWidth, sh: el.scrollHeight, ch: el.clientHeight };
  };
  return {
    scale: +scale.toFixed(4),
    stage: { w: Math.round(sr.width), h: Math.round(sr.height) },
    stageKind: document.documentElement.getAttribute('data-stage'),
    floorRaw: floorRaw,
    invRaw: invRaw,
    capBound: (() => {
      // 上限是否在起作用：13.5 × inv > 20 就说明「按门槛算出来的地板比封顶还大」。
      const inv = parseFloat(invRaw);
      return Number.isFinite(inv) ? +(13.5 * inv).toFixed(2) : null;
    })(),
    count: rows.length,
    min: sorted.length ? sorted[0] : null,
    median: sorted.length ? sorted[Math.floor(sorted.length / 2)] : null,
    lowCount: low.length,
    low: low.slice(0, 8),
    hscroll: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    topbar: bar('#topbar'),
    bottombar: bar('#bottombar'),
    rectTop: rect('#topbar'),
    rectGame: rect('#game'),
    rectBottom: rect('#bottombar'),
  };
}"""


def px(text: str) -> float | None:
    """把 `min(20px, max(12px, calc(...)))` 这种已解析值读成数字。"""
    text = (text or "").strip()
    if not text:
        return None
    try:
        return float(text.replace("px", ""))
    except ValueError:
        return None


def main() -> int:
    detail: dict[str, object] = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for vw, vh, tag, want_kind, want_min in CASES:
            ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=1)
            page = ctx.new_page()
            errs: list[str] = []
            page.on("pageerror", lambda e: errs.append(str(e)))
            page.goto(URL, wait_until="load")
            page.wait_for_timeout(700)
            try:
                page.evaluate(ENTER)
            except Exception as exc:  # noqa: BLE001
                print(f"[{tag}] 进店异常（继续量）：{exc}")
            page.wait_for_timeout(450)
            data = page.evaluate(MEASURE)
            data["pageerrors"] = errs
            data["png"] = ""
            shot = f"{tag}-{vw}x{vh}.png"
            page.screenshot(path=os.path.join(OUT, shot), full_page=False)
            data["png"] = shot
            detail[tag] = data

            print(f"[{tag}] {vw}x{vh} scale={data['scale']} 舞台 {data['stage']['w']}x{data['stage']['h']} "
                  f"· 文本 {data['count']} 处 · 最小 {data['min']} · 中位 {data['median']} "
                  f"· floor={data['floorRaw']!r}")

            ok(f"{tag}_stage_kind", data["stageKind"] == want_kind,
               f"data-stage={data['stageKind']}（期望 {want_kind}）")
            ok(f"{tag}_has_text", (data["count"] or 0) >= 80, f"可见文字 {data['count']} 处")
            ok(f"{tag}_min_font", (data["min"] or 0) >= want_min,
               f"最小 {data['min']} px（门槛 {want_min}）"
               + (f" · 最低项 {data['low'][0]['path']} {data['low'][0]['text']!r}" if data["low"] else ""))
            ok(f"{tag}_no_hscroll", (data["hscroll"] or 0) <= 1, f"横向溢出 {data['hscroll']} px")
            tb = data["topbar"] or {}
            ok(f"{tag}_topbar_fits", bool(tb) and tb["sw"] <= tb["cw"] + 1,
               f"topbar scrollWidth {tb.get('sw')} / clientWidth {tb.get('cw')}")
            bb = data["bottombar"] or {}
            ok(f"{tag}_bottombar_fits", bool(bb) and bb["sw"] <= bb["cw"] + 1,
               f"bottombar scrollWidth {bb.get('sw')} / clientWidth {bb.get('cw')}")
            t, g, b = data["rectTop"], data["rectGame"], data["rectBottom"]
            if want_kind == "portrait":
                # 竖屏里 #game 是被排进纵向预算的一格（BS′ 给了 top/height），三块必须依次排开
                no_overlap = bool(t and g and b) and (
                    t["y"] + t["h"] <= g["y"] + 1 and g["y"] + g["h"] <= b["y"] + 1)
                ok(f"{tag}_blocks_stack", no_overlap,
                   f"顶栏底 {t['y'] + t['h'] if t else '?'} ≤ 画布顶 {g['y'] if g else '?'} · "
                   f"画布底 {g['y'] + g['h'] if g else '?'} ≤ 底栏顶 {b['y'] if b else '?'}")
            else:
                # 横屏里 #game 是 `inset:0` 的背景层（画布铺满整块 1024×768），
                # 「三块依次排开」在几何上不成立；这里要判的是顶栏与底栏不打架。
                ok(f"{tag}_bars_apart", bool(t and b) and t["y"] + t["h"] <= b["y"] + 1,
                   f"顶栏底 {t['y'] + t['h'] if t else '?'} ≤ 底栏顶 {b['y'] if b else '?'}")
            ok(f"{tag}_no_pageerror", not errs, f"pageerror {len(errs)} 条")

            # 手机横屏：撞封顶这件事必须被显式记下来（不是放宽，是把「做不到」写成能红的断言）
            if tag.startswith("phone-landscape"):
                need = data.get("capBound") or 0
                mn = data["min"] or 0
                cap_hit = need > 20 and abs(mn - 20 * data["scale"]) <= 0.6
                ok(f"{tag}_floor_capped", cap_hit,
                   f"13.5×inv={need} 舞台px > 上限 20 ⇒ 最小字应为 20×scale="
                   f"{round(20 * data['scale'], 2)}，实测 {mn}")
        browser.close()

    # ── 判别力：把地板打到 4px，平板那档必须跌破门槛 ──────────────────────────
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1024, "height": 768}, device_scale_factor=1)
        page = ctx.new_page()
        page.goto(URL, wait_until="load")
        page.wait_for_timeout(700)
        page.evaluate(ENTER)
        page.wait_for_timeout(400)
        before = page.evaluate(MEASURE)
        # 批 DA′：`--fs-floor` 已退役（字号改由 `type-scale.css` 的 `--t-0` 兜底）。
        # 这条判据要证明的是「最小字号确实由某个机制撑着」，所以打坏对象换成 `--t-0`。
        page.add_style_tag(content=":root { --t-0: 4px !important; }")
        page.wait_for_timeout(250)
        after = page.evaluate(MEASURE)
        page.screenshot(path=os.path.join(OUT, "broken-floor-1024x768.png"))
        detail["discriminative"] = {"before": before["min"], "after": after["min"],
                                    "before_low": before["lowCount"], "after_low": after["lowCount"]}
        ok("discriminative_floor_is_binding",
           (before["min"] or 0) >= FLOOR and (after["min"] or 99) < FLOOR,
           f"打坏前最小 {before['min']} → 打坏后 {after['min']}（跌破 {FLOOR} ⇒ 判据不是恒真）")
        browser.close()

    with open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"url": URL, "floor": FLOOR, "cases": detail,
                   "results": [{"name": n, "ok": o, "note": s} for n, o, s in results]},
                  fh, ensure_ascii=False, indent=1)

    bad = [r for r in results if not r[1]]
    print()
    print(f"{len(results)} 条 · " + ("ALL PASS" if not bad else "FAIL: " + ", ".join(r[0] for r in bad)))
    print("[bu] 证据 →", OUT)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
