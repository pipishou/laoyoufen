# -*- coding: utf-8 -*-
"""批 CB′ 的探针：手机档的抽屉正文够不够读、手艺十六格看不看得懂（解 P603 / P616）。

## 这一批要回答的两个问题

**P603（正文读不了）** —— 面板抽屉的正文全写在「舞台像素」里（`--stage-scale` 把 1440×900
的设计稿缩到手机上）。390×844 竖屏 scale=0.677，`.pane` 里 9 舞台 px 的字**落屏只有 6.1**；
667×375 横屏 scale=0.342，同一行字只剩 **3.1**。判据是「落屏 ≥ 11 屏幕像素」，
这是 `by_probe.py` 里 `READ_MIN` 的同一把尺子（WCAG 对正文的常见下限）。

**P616（手艺格看不懂）** —— 十六格原来是 28×28 舞台 px 的方点，格面只有一个四字名字：
竖屏落屏 19×19 屏幕像素、横屏 9.6×9.6，既点不准也读不到「这一项给了什么」。
判据是「格 ≥ 44×44 屏幕像素」（`--tap-min` 同口径）且格面能读到效果缩写。

## 判据（共 29 条）

**A. 四档手机 × 6 条 = 24 条** —— 抽屉开得起来 / 抽屉正文最小落屏字号 ≥ 11 /
没有横向溢出 / 十六格都读到「名字 + 效果」/ 十六格 ≥ 44×44 且文字没被裁、格子互不压 /
无 pageerror。

**B. 桌面回归 3 条** —— 1440×900 的正文最小落屏字号**不许比改前小**（改前 10.5）、
十六格尺寸**不许变**（改前 32.8 屏幕像素 = 28 舞台 px）、桌面开手艺页正常。

**C. 图例 1 条** —— `.pane` 里有 `[data-perk-legend]`，并且它把四个缩写都解释了
（味 / 浇 / 碗 / 人情）—— 否则格面上的「味+2」就是黑话。

**D. 判别力 1 条** —— 注入 `.pane *{font-size:4px!important}` ⇒ A 组的
`drawer_body_readable` 必须当场红，并记下红时的读数。判据不是「拍下现在的样子」，
它得能证明自己会红。

## 跑法（仓库根，先 `npm run -s build`，再起 preview）

    npx vite preview --port 4246 --strictPort
    python -X utf8 tools/gate/cb_probe.py

产物落 `game/data/evidence/cb-2026-12-01/cb_probe/`（按 P588：一探针一个目录）。
"""
from __future__ import annotations

import json
import os
import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from probe_env import pw_url, require_preview  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "game", "data", "evidence", "cb-2026-12-01", "cb_probe")
os.makedirs(OUT, exist_ok=True)

URL = pw_url()

READ_MIN = 11.0          # 落屏正文下限（与 by_probe.py 同一把尺子）
TAP_MIN = 44.0           # 触控/格面下限（与 --tap-min 同一把尺子）
DESKTOP_FONT = 10.5      # 改前桌面实测，只许不小于它
DESKTOP_CELL = 32.8      # 改前桌面实测（28 舞台 px × 1.172）

PHONE_CASES = [
    ("phone-portrait-390x844", 390, 844, 3),
    ("phone-portrait-430x932", 430, 932, 3),
    ("phone-landscape-667x375", 667, 375, 2),
    ("phone-landscape-844x390", 844, 390, 2),
]
DESKTOP = ("desktop-1440x900", 1440, 900, 1)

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

OPEN_SHOP = """() => {
  const b = document.querySelector('#bottombar [data-tab="shop"]')
    || document.querySelector('#phone-dock [data-tab="shop"]')
    || document.querySelector('[data-tab="shop"]');
  if (!b) return { opened: false, why: '底栏没有店铺按钮' };
  b.click();
  return { opened: true };
}"""

CLICK_TAB = """(id) => {
  const b = document.querySelector(`.mtabs [data-tab2="${id}"]`);
  if (!b) return { clicked: false };
  b.click();
  return { clicked: true };
}"""

# 读「落屏字号」：遍历 `.pane[data-pane=perk]` 里所有自己带文字的元素，
# font-size 是未缩放的 CSS px，所以落屏 = font-size × --stage-scale。
# 注意 rect 已经是屏幕像素（舞台有 transform），**不要再乘 scale**（第一版量尺就错在这）。
READ = """() => {
  const root = document.documentElement;
  const scale = parseFloat(getComputedStyle(root).getPropertyValue('--stage-scale')) || 1;
  const pane = document.querySelector('.pane[data-pane="perk"]');
  if (!pane) return { has: false };
  const skip = new Set(['SCRIPT', 'STYLE', 'SVG', 'PATH']);
  const bad = [];
  let min = 999;
  let minText = '';
  const walk = (el) => {
    for (const node of el.childNodes) {
      if (node.nodeType === 3) {
        const t = (node.textContent || '').trim();
        if (t) {
          const cs = getComputedStyle(el);
          const fs = parseFloat(cs.fontSize) || 0;
          const screen = fs * scale;
          if (screen < min) { min = screen; minText = t.slice(0, 12); }
          if (screen < 11) bad.push({ tag: el.tagName.toLowerCase(), cls: el.className, t: t.slice(0, 12), screen: Math.round(screen * 10) / 10 });
        }
      } else if (node.nodeType === 1 && !skip.has(node.tagName)) {
        walk(node);
      }
    }
  };
  walk(pane);

  const cells = Array.from(pane.querySelectorAll('.pc')).map((c) => {
    const r = c.getBoundingClientRect();
    const nameEl = c.querySelector('.pcname');
    const gainEl = c.querySelector('.pcgain');
    return {
      id: c.dataset.id || '',
      w: Math.round(r.width * 10) / 10,
      h: Math.round(r.height * 10) / 10,
      left: Math.round(r.left * 10) / 10,
      top: Math.round(r.top * 10) / 10,
      name: nameEl ? (nameEl.textContent || '').trim() : '',
      gain: gainEl ? (gainEl.textContent || '').trim() : '',
      text: (c.innerText || '').replace(/\\s+/g, ' ').trim(),
      clipped: c.scrollWidth > c.clientWidth + 1 || c.scrollHeight > c.clientHeight + 1,
      cls: c.className,
    };
  });

  const body = pane.querySelector('.pbody') || pane;
  const legend = pane.querySelector('[data-perk-legend]');
  return {
    has: true,
    scale: Math.round(scale * 1000) / 1000,
    min: Math.round(min * 10) / 10,
    minText,
    bad: bad.slice(0, 6),
    badCount: bad.length,
    cells,
    cellCount: cells.length,
    hscroll: body.scrollWidth - body.clientWidth,
    docScroll: document.documentElement.scrollWidth - window.innerWidth,
    legend: legend ? (legend.textContent || '').trim() : '',
    points: (pane.querySelector('.ppoints')?.textContent || '').trim(),
  };
}"""

SMALL_TEXT = ".pane * { font-size: 4px !important; }"

# 三态（已点 / 可点 / 还锁着）必须在真界面上都能数到 —— 只改 CSS 很容易把它们改丢。
# 手法：把存档里的段位抬到第 12 段（64 点）、清空已点项，重载后看三态。
PATCH_SAVE = """(lv) => {
  const key = 'laoyou.save.v4';
  const raw = localStorage.getItem(key);
  if (!raw) return { patched: false, why: '没有存档' };
  const s = JSON.parse(raw);
  s.gradeLevel = lv;
  s.perks = {};
  localStorage.setItem(key, JSON.stringify(s));
  return { patched: true, grade: s.gradeLevel };
}"""

STATE_COUNT = """() => {
  const pane = document.querySelector('.pane[data-pane="perk"]');
  if (!pane) return { has: false };
  const n = (c) => pane.querySelectorAll('.pc.' + c).length;
  return {
    has: true,
    on: n('on'),
    can: n('can'),
    blk: n('blk'),
    cells: pane.querySelectorAll('.pc').length,
    points: (pane.querySelector('.ppoints')?.textContent || '').replace(/\\s+/g, ' ').trim(),
    head: (pane.querySelector('.lmeta:last-of-type')?.textContent || '').replace(/\\s+/g, ' ').trim(),
  };
}"""

BUY_FIRST = """() => {
  const b = document.querySelector('.pane[data-pane="perk"] .pc.can');
  if (!b) return { clicked: false };
  b.click();
  return { clicked: true, id: b.dataset.id || '' };
}"""

GAIN_RE = r"^(味|浇|碗|人情)[+−]\d"

results: list[tuple[str, bool, str]] = []


def ok(name: str, cond: bool, note: str = "") -> None:
    results.append((name, bool(cond), note))
    print(("  ok   " if cond else "  FAIL ") + name.ljust(46) + " " + note)


def session_for(browser, w: int, h: int, dsf: int):
    ctx = browser.new_context(
        viewport={"width": w, "height": h},
        device_scale_factor=dsf,
        is_mobile=w < 1000,
        has_touch=w < 1000,
    )
    return ctx, ctx.new_page()


def open_perk(page) -> dict:
    r = page.evaluate(OPEN_SHOP)
    page.wait_for_timeout(420)
    page.evaluate(CLICK_TAB, "perk")
    page.wait_for_timeout(420)
    return r


def overlap_area(a: dict, b: dict) -> float:
    dx = min(a["left"] + a["w"], b["left"] + b["w"]) - max(a["left"], b["left"])
    dy = min(a["top"] + a["h"], b["top"] + b["h"]) - max(a["top"], b["top"])
    return dx * dy if dx > 0 and dy > 0 else 0.0


def check_common(name: str, st: dict, errs: list[str]) -> None:
    """A 组的 6 条判据（手机四档共用一份口径）。"""
    ok(f"{name} · drawer_opens", st.get("has") is True and st.get("cellCount", 0) == 16,
       f"十六格 = {st.get('cellCount')} 格；点数行「{st.get('points', '')[:16]}」")

    ok(f"{name} · drawer_body_readable", st.get("min", 0) >= READ_MIN,
       f"最小落屏 {st.get('min')} 屏幕像素（要 ≥{READ_MIN:g}）· 最挤的是「{st.get('minText', '')}」"
       + (f" · 另有 {st.get('badCount')} 处不达标" if st.get("badCount") else ""))

    ok(f"{name} · drawer_no_hscroll", st.get("hscroll", 1) <= 1 and st.get("docScroll", 1) <= 1,
       f"抽屉横向溢出 {st.get('hscroll')}px · 整页横向溢出 {st.get('docScroll')}px")

    cells = st.get("cells", [])
    import re

    gain_ok = len(cells) == 16 and all(re.match(GAIN_RE, c["gain"]) for c in cells)
    worst_gain = next((c for c in cells if not re.match(GAIN_RE, c["gain"])), None)
    ok(f"{name} · perk_cells_show_effect", gain_ok,
       "十六格都读到「名字 + 效果」" if gain_ok
       else f"格面读不到效果：{worst_gain['id']}「{worst_gain['text']}」" if worst_gain else "格数不对")

    size_ok = len(cells) == 16 and all(c["w"] >= TAP_MIN and c["h"] >= TAP_MIN for c in cells)
    clipped = [c for c in cells if c["clipped"]]
    worst = min(cells, key=lambda c: min(c["w"], c["h"])) if cells else None
    overlaps = [
        (cells[i]["id"], cells[j]["id"], round(overlap_area(cells[i], cells[j]), 1))
        for i in range(len(cells)) for j in range(i + 1, len(cells))
        if overlap_area(cells[i], cells[j]) > 40
    ]
    ok(f"{name} · perk_cells_not_clipped", size_ok and not clipped and not overlaps,
       (f"最小 {worst['w']}×{worst['h']}（要 ≥{TAP_MIN:g}）" if worst else "没有格子")
       + (f" · 被裁 {len(clipped)} 格" if clipped else "")
       + (f" · 互压 {overlaps[:2]}" if overlaps else ""))

    ok(f"{name} · no_pageerror", not errs, "; ".join(errs)[:100])


def run_phone(browser, name: str, w: int, h: int, dsf: int) -> dict:
    ctx, page = session_for(browser, w, h, dsf)
    errs: list[str] = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(700)
    page.evaluate(ENTER)
    opened = open_perk(page)
    st = page.evaluate(READ)
    page.screenshot(path=os.path.join(OUT, f"{name}.png"))
    if not opened.get("opened"):
        ok(f"{name} · drawer_opens", False, opened.get("why", "开不了抽屉"))
    else:
        check_common(name, st, errs)
    ctx.close()
    return {"case": name, "read": st, "errors": errs}


def run_desktop(browser) -> dict:
    name, w, h, dsf = DESKTOP
    ctx, page = session_for(browser, w, h, dsf)
    errs: list[str] = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(700)
    page.evaluate(ENTER)
    open_perk(page)
    st = page.evaluate(READ)
    cells = st.get("cells", [])
    worst = min(cells, key=lambda c: min(c["w"], c["h"])) if cells else None
    page.screenshot(path=os.path.join(OUT, f"{name}.png"))

    ok(f"{name} · desktop_font_not_shrunk", st.get("min", 0) >= DESKTOP_FONT - 0.05,
       f"最小落屏 {st.get('min')}（改前 {DESKTOP_FONT:g}，只许不小于它）")
    ok(f"{name} · desktop_cell_not_resized",
       bool(worst) and abs(min(worst["w"], worst["h"]) - DESKTOP_CELL) <= 0.6,
       f"十六格 {worst['w']}×{worst['h']}（改前 {DESKTOP_CELL:g} 屏幕像素）" if worst else "没有格子")
    ok(f"{name} · desktop_perk_opens", st.get("has") is True and st.get("cellCount") == 16,
       f"十六格 = {st.get('cellCount')} 格")
    ctx.close()
    return {"case": name, "read": st, "errors": errs}


def legend_check(browser) -> dict:
    name, w, h, dsf = PHONE_CASES[0]
    ctx, page = session_for(browser, w, h, dsf)
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(700)
    page.evaluate(ENTER)
    open_perk(page)
    st = page.evaluate(READ)
    text = st.get("legend", "")
    need = ["味", "浇", "碗", "人情"]
    miss = [n for n in need if n not in text]
    ok("legend_explains_abbrev", bool(text) and not miss,
       f"图例「{text[:40]}…」" if not miss else f"图例缺 {miss}：{text[:40]}")
    ctx.close()
    return {"legend": text, "miss": miss}


def discriminative(browser) -> dict:
    """把抽屉里的字压到 4px，A 组的可读性判据必须红。"""
    name, w, h, dsf = PHONE_CASES[0]
    ctx, page = session_for(browser, w, h, dsf)
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(700)
    page.evaluate(ENTER)
    open_perk(page)
    page.add_style_tag(content=SMALL_TEXT)
    page.wait_for_timeout(220)
    st = page.evaluate(READ)
    red = st.get("min", 999) < READ_MIN
    ok("discriminative_small_text", red,
       f"注入 4px 后最小落屏 {st.get('min')} 屏幕像素（<{READ_MIN:g} ⇒ drawer_body_readable 判红）"
       + f" · 连带 {st.get('badCount')} 处不达标")
    page.screenshot(path=os.path.join(OUT, "broken-small-text.png"))
    ctx.close()
    return {"case": "discriminative", "read": st}


def state_kept(browser) -> dict:
    """三态 + 「点一下就生效」：抬到第 12 段（64 点）后，抽屉里必须能买、买完立刻变样。"""
    name, w, h, dsf = PHONE_CASES[0]
    ctx, page = session_for(browser, w, h, dsf)
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(700)
    page.evaluate(ENTER)
    open_perk(page)
    patch = page.evaluate(PATCH_SAVE, 12)
    page.reload(wait_until="load")
    page.wait_for_timeout(1100)
    open_perk(page)
    before = page.evaluate(STATE_COUNT)
    shot_before = os.path.join(OUT, "perk-grade12-before.png")
    page.screenshot(path=shot_before)
    bought = page.evaluate(BUY_FIRST)
    page.wait_for_timeout(420)
    after = page.evaluate(STATE_COUNT)
    page.screenshot(path=os.path.join(OUT, "perk-grade12-after.png"))
    ctx.close()

    ok("perk_state_kept",
       patch.get("patched") is True and before.get("cells") == 16
       and before.get("can") == 4 and before.get("on") == 0 and before.get("blk") == 12,
       f"第 12 段：可点 {before.get('can')} · 已点 {before.get('on')} · 锁着 {before.get('blk')}"
       f" · 「{before.get('points', '')}」")
    ok("perk_buy_from_drawer",
       bought.get("clicked") is True and after.get("on") == 1 and "61" in after.get("points", ""),
       f"点掉 {bought.get('id')} ⇒ 已点 {after.get('on')} · 「{after.get('points', '')}」"
       f" · 抬头「{after.get('head', '')[:18]}」")
    return {"patch": patch, "before": before, "after": after, "bought": bought}


def main() -> int:
    require_preview(URL)
    print(f"[cb] url = {URL}")
    print(f"[cb] out = {OUT}")
    dump: dict[str, dict] = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        print("\n== A. 手机四档：抽屉正文可读性 + 手艺十六格 ==")
        for name, w, h, dsf in PHONE_CASES:
            dump[name] = run_phone(browser, name, w, h, dsf)
        print("\n== B. 桌面回归 ==")
        dump["desktop"] = run_desktop(browser)
        print("\n== C. 图例 + 三态 ==")
        dump["legend"] = legend_check(browser)
        dump["state"] = state_kept(browser)
        print("\n== D. 判别力 ==")
        dump["discriminative"] = discriminative(browser)
        browser.close()

    total = len(results)
    passed = sum(1 for _, c, _ in results if c)
    print(f"\n[cb] {passed} / {total} true")
    with open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as f:
        json.dump(
            {
                "url": URL,
                "read_min": READ_MIN,
                "tap_min": TAP_MIN,
                "desktop_font_before": DESKTOP_FONT,
                "desktop_cell_before": DESKTOP_CELL,
                "results": [{"name": n, "ok": c, "note": note} for n, c, note in results],
                "passed": passed,
                "total": total,
                "dump": dump,
            },
            f,
            ensure_ascii=False,
            indent=1,
        )
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
