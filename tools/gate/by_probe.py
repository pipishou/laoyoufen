# -*- coding: utf-8 -*-
"""批 BY′ 的探针：面板抽屉的页签条在手机上够不够得着（解 P602）。

## 这一批要回答的问题

底栏六枚页签是 `hud.ts` 的 `MENU_ITEMS`，而面板抽屉里其实有**七页**
（`panels.ts` 的 `TABS`：配方 / 员工 / 店铺 / 手艺 / 比赛 / 图鉴 / 账本）。
第七页「手艺」是段位加成与点数树的家 —— BX′ 把它的内容接进了店铺页，
但从页签走不到；这一批要解决的就是**手机上的可达性**。

改前实测（390×844 竖屏，Chromium / DPR3）：

    每枚页签 30×18 屏幕 px（= 20×12 真实触控尺寸）
    七枚在 221 屏幕像素宽的条里排到 326（舞台值）⇒ 第四枚「手艺」落在可视区外

`.mtabs button` 从头到尾没吃到 `--tap-min`（那是 `calc(44px / var(--stage-scale))`，
为「44 屏幕像素」反算的）。所以这一批不是「设计新交互」，是**触控热区没接上**。

## 判据（三组，共 22 条）

**A. 触控热区（每档手机 4 条 × 4 档 = 16 条）** —— 抽屉能开（底栏「店铺」一击）；
七枚页签每一枚 `rect.w >= 44 && rect.h >= 44`（CSS 屏幕像素，这就是 W3C / Apple HIG
的触控下限）；页签文字的有效字号 ≥ 11 屏幕像素（`font-size × stage-scale`）；
「手艺」那枚**不滚动就整枚在可视区内**。

**B. 两步之内到得了手艺（每档手机 2 条 × 4 档 = 8 条）** —— 底栏「店铺」→ 页签「手艺」
两击之后 `.pane[data-pane='perk']` 必须显示且正文 ≥60 字；点最后一枚「账本」之后
它自己滚进可视区（`scrollIntoView` 生效，否则右手边的页签永远点不到）。

**C. 桌面回归（2 条）** —— 1440×900 上页签仍是紧凑尺寸（`h < 44`，不许被这批撑大）；
桌面开手艺页正常。

## 判别力（第 22 条）

`discriminative_small_tabs`：注入 `.mtabs button { min-height: 12px; min-width: 10px }`
⇒ A 组的 `tabs_hit_area` 必须**当场红**，并记下红时的读数。
这一条是给未来的自己看的：判据不是「拍下现在的样子」，它得能证明自己会红。

## 跑法（仓库根，先 `npm run -s build`，再起 preview）

    npx vite preview --port 4246 --strictPort
    python -X utf8 tools/gate/by_probe.py

产物落 `game/data/evidence/by-2026-12-01/by_probe/`（按 P588：一探针一个目录）。
"""
from __future__ import annotations

import json
import os
import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from probe_env import pw_url, require_preview  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "game", "data", "evidence", "by-2026-12-01", "by_probe")
os.makedirs(OUT, exist_ok=True)

URL = pw_url()

# 44 屏幕像素：W3C WCAG 2.5.5 / Apple HIG 的下限，也是本仓 `--tap-min` 的来历。
TAP_MIN = 44.0
READ_MIN = 11.0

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
  if (!b) return { opened: false, why: 'bottombar 没有店铺按钮' };
  b.click();
  return { opened: true };
}"""

TABS = """() => {
  const box = document.querySelector('.mtabs');
  const pane = document.querySelector('.pane[data-pane="shop"]');
  if (!box) return { has: false };
  const br = box.getBoundingClientRect();
  const scale = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--stage-scale')) || 1;
  const btns = Array.from(box.querySelectorAll('[data-tab2]')).map((b) => {
    const r = b.getBoundingClientRect();
    const cs = getComputedStyle(b);
    const fs = parseFloat(cs.fontSize) || 0;
    return {
      id: b.dataset.tab2,
      w: Math.round(r.width * 10) / 10,
      h: Math.round(r.height * 10) / 10,
      fontScreen: Math.round(fs * scale * 10) / 10,
      fullyInside: r.left >= br.left - 1 && r.right <= br.right + 1
        && r.top >= br.top - 1 && r.bottom <= br.bottom + 1,
    };
  });
  return {
    has: true,
    drawerShown: pane ? !pane.hidden : null,
    boxW: Math.round(br.width),
    scrollW: box.scrollWidth,
    clientW: box.clientWidth,
    overflowX: getComputedStyle(box).overflowX,
    scale,
    tabs: btns,
  };
}"""

CLICK_TAB = """(id) => {
  const b = document.querySelector(`.mtabs [data-tab2="${id}"]`);
  if (!b) return { clicked: false };
  b.click();
  return { clicked: true };
}"""

PANE_STATE = """(id) => {
  const pane = document.querySelector(`.pane[data-pane="${id}"]`);
  if (!pane) return { shown: false, len: 0 };
  return { shown: !pane.hidden, len: (pane.textContent || '').trim().length };
}"""

TAB_IN_VIEW = """(id) => {
  const b = document.querySelector(`.mtabs [data-tab2="${id}"]`);
  const box = document.querySelector('.mtabs');
  if (!b || !box) return { found: false };
  const r = b.getBoundingClientRect();
  const br = box.getBoundingClientRect();
  return {
    found: true,
    fullyInside: r.left >= br.left - 1 && r.right <= br.right + 1,
    left: Math.round(r.left),
    right: Math.round(r.right),
    boxRight: Math.round(br.right),
  };
}"""

SMALL_TABS = ".mtabs button { min-height: 12px !important; min-width: 10px !important; }"

results: list[tuple[str, bool, str]] = []


def ok(name: str, cond: bool, note: str = "") -> None:
    results.append((name, bool(cond), note))
    print(("  ok   " if cond else "  FAIL ") + name.ljust(42) + " " + note)


def session_for(browser, w: int, h: int, dsf: int):
    ctx = browser.new_context(
        viewport={"width": w, "height": h},
        device_scale_factor=dsf,
        is_mobile=w < 1000,
        has_touch=w < 1000,
    )
    return ctx, ctx.new_page()


def open_drawer(page) -> dict:
    r = page.evaluate(OPEN_SHOP)
    page.wait_for_timeout(420)
    return r


def run_phone(browser, name: str, w: int, h: int, dsf: int) -> dict:
    ctx, page = session_for(browser, w, h, dsf)
    errs: list[str] = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(700)
    page.evaluate(ENTER)
    opened = open_drawer(page)
    st = page.evaluate(TABS)
    shot = os.path.join(OUT, f"{name}.png")
    page.screenshot(path=shot)

    ok(f"{name} · drawer_opens", opened.get("opened") and st.get("has") and st.get("drawerShown") is True,
       f"底栏店铺 -> {'开' if st.get('has') else '没找到 .mtabs'}")

    tabs = st.get("tabs", [])
    worst = min(tabs, key=lambda t: min(t["w"], t["h"])) if tabs else None
    hit_ok = bool(tabs) and all(t["w"] >= TAP_MIN and t["h"] >= TAP_MIN for t in tabs)
    ok(f"{name} · tabs_hit_area", hit_ok,
       f"{len(tabs)} 枚，最小 {worst['w']}×{worst['h']}（要 ≥{TAP_MIN:g}）" if worst else "没有页签")

    font_ok = bool(tabs) and all(t["fontScreen"] >= READ_MIN for t in tabs)
    min_font = min((t["fontScreen"] for t in tabs), default=0)
    ok(f"{name} · tabs_text_readable", font_ok, f"最小有效字号 {min_font:g} 屏幕像素（要 ≥{READ_MIN:g}）")

    perk = next((t for t in tabs if t["id"] == "perk"), None)
    ok(f"{name} · perk_tab_in_view", bool(perk) and perk["fullyInside"],
       f"手艺 {perk['w']}×{perk['h']} fullyInside={perk['fullyInside']}" if perk else "没有手艺页签")

    # 第二组：两步之内到得了手艺
    page.evaluate(CLICK_TAB, "perk")
    page.wait_for_timeout(360)
    pane = page.evaluate(PANE_STATE, "perk")
    ok(f"{name} · perk_opens_in_two_taps", pane["shown"] and pane["len"] >= 60,
       f"正文 {pane['len']} 字")

    page.evaluate(CLICK_TAB, "ledger")
    page.wait_for_timeout(360)
    view = page.evaluate(TAB_IN_VIEW, "ledger")
    ok(f"{name} · last_tab_scrolled_into_view", view.get("fullyInside") is True,
       f"账本 {view.get('left')}..{view.get('right')} / 条右边界 {view.get('boxRight')}")

    ok(f"{name} · no_pageerror", not errs, "; ".join(errs)[:100])
    page.screenshot(path=os.path.join(OUT, f"{name}-perk.png"))
    ctx.close()
    return {"case": name, "tabs": st, "pane": pane, "errors": errs}


def run_desktop(browser) -> dict:
    name, w, h, dsf = DESKTOP
    ctx, page = session_for(browser, w, h, dsf)
    errs: list[str] = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(700)
    page.evaluate(ENTER)
    open_drawer(page)
    st = page.evaluate(TABS)
    tabs = st.get("tabs", [])
    hmax = max((t["h"] for t in tabs), default=0)
    ok(f"{name} · desktop_tabs_stay_compact", bool(tabs) and hmax < TAP_MIN,
       f"最高 {hmax:g}（桌面不该被这批撑到 ≥{TAP_MIN:g}）")
    page.evaluate(CLICK_TAB, "perk")
    page.wait_for_timeout(300)
    pane = page.evaluate(PANE_STATE, "perk")
    ok(f"{name} · desktop_perk_opens", pane["shown"] and pane["len"] >= 60, f"正文 {pane['len']} 字")
    page.screenshot(path=os.path.join(OUT, f"{name}.png"))
    ctx.close()
    return {"case": name, "tabs": st, "pane": pane, "errors": errs}


def discriminative(browser) -> dict:
    """把页签压回改前的尺寸，A 组必须红 —— 证明那条判据不是恒真。"""
    name, w, h, dsf = PHONE_CASES[0]
    ctx, page = session_for(browser, w, h, dsf)
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(700)
    page.evaluate(ENTER)
    open_drawer(page)
    page.add_style_tag(content=SMALL_TABS)
    page.wait_for_timeout(220)
    st = page.evaluate(TABS)
    tabs = st.get("tabs", [])
    worst = min(tabs, key=lambda t: min(t["w"], t["h"])) if tabs else None
    red = bool(worst) and (worst["w"] < TAP_MIN or worst["h"] < TAP_MIN)
    ok("discriminative_small_tabs", red,
       f"注入 12×10 后最小 {worst['w']}×{worst['h']} ⇒ hit_area 判红" if worst else "没量到")
    page.screenshot(path=os.path.join(OUT, "broken-small-tabs.png"))
    ctx.close()
    return {"case": "discriminative", "tabs": st}


def main() -> int:
    require_preview(URL)
    print(f"[by] url = {URL}")
    print(f"[by] out = {OUT}")
    dump: dict[str, dict] = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        print("\n== A/B. 手机四档：触控热区 + 两步到得了手艺 ==")
        for name, w, h, dsf in PHONE_CASES:
            dump[name] = run_phone(browser, name, w, h, dsf)
        print("\n== C. 桌面回归 ==")
        dump["desktop"] = run_desktop(browser)
        print("\n== 判别力 ==")
        dump["discriminative"] = discriminative(browser)
        browser.close()

    total = len(results)
    passed = sum(1 for _, c, _ in results if c)
    print(f"\n[by] {passed} / {total} true")
    with open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as f:
        json.dump(
            {
                "url": URL,
                "tap_min": TAP_MIN,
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
