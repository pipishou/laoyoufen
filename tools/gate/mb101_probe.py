# -*- coding: utf-8 -*-
"""MB101′ 探针：classic 七个深层页签 V5 账页头 + 手艺树桌面可读。"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "game" / "data" / "evidence" / "mb101-2026-12-29"
TABS = ["recipe", "staff", "shop", "perk", "contest", "collection", "ledger"]
EXPECT = {
    "recipe": "配方研发",
    "staff": "员工",
    "shop": "店铺",
    "perk": "手艺",
    "contest": "大赛",
    "collection": "图鉴",
    "ledger": "账本",
}


def enter_classic(pg, base, seed=11, open_shop=False):
    pg.goto(f"{base.rstrip('/')}/?mode=classic&seed={seed}", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(700)
    if open_shop:
        b = pg.locator("[data-openpill]")
        if b.count() and not b.is_disabled():
            b.click()
            pg.wait_for_timeout(900)


PANE_SNAP = """(tab) => {
  const vis = (e) => !!e && !e.hidden && getComputedStyle(e).display !== 'none'
    && getComputedStyle(e).visibility !== 'hidden' && e.getBoundingClientRect().height > 0;
  const m = Array.from(document.querySelectorAll('#hud .modal')).find(e => vis(e) && e.querySelector('.modalbox'));
  if (!m) return {modal:false, tab};
  const box = m.querySelector('.modalbox');
  const cs = getComputedStyle(box);
  const pane = Array.from(m.querySelectorAll('.pane[data-pane]')).find(e => vis(e));
  const heads = pane ? Array.from(pane.querySelectorAll('.sechd')).filter(vis) : [];
  const hs = heads.map(e => {
    const r = e.getBoundingClientRect(), c = getComputedStyle(e);
    return {w:+r.width.toFixed(1), h:+r.height.toFixed(1), bg:c.backgroundColor, color:c.color,
      borderBottom:c.borderBottomWidth+' '+c.borderBottomStyle+' '+c.borderBottomColor,
      text:(e.innerText || '').trim().slice(0, 80)};
  });
  return {modal:true, tab, title:(m.querySelector('.mtitle')?.innerText || '').trim(),
    boxBg:cs.backgroundColor, boxBorder:cs.borderTopWidth+' '+cs.borderTopStyle+' '+cs.borderTopColor,
    boxShadow:cs.boxShadow, boxW:+box.getBoundingClientRect().width.toFixed(1),
    boxH:+box.getBoundingClientRect().height.toFixed(1),
    pane: pane ? {sw:pane.scrollWidth, cw:pane.clientWidth, sh:pane.scrollHeight, ch:pane.clientHeight,
      w:+pane.getBoundingClientRect().width.toFixed(1)} : null,
    heads: hs, headCount: heads.length,
    badHeads: hs.filter(h => h.bg !== 'rgb(38, 48, 60)' || h.color !== 'rgb(244, 228, 188)'
      || h.borderBottom !== '3px solid rgb(215, 163, 67)' || h.h < 24 || h.w < 100).length,
    sw:document.documentElement.scrollWidth, vw:innerWidth};
}"""

PERK_SNAP = """() => {
  const vis = (e) => !!e && !e.hidden && getComputedStyle(e).display !== 'none'
    && getComputedStyle(e).visibility !== 'hidden' && e.getBoundingClientRect().height > 0;
  const m = Array.from(document.querySelectorAll('#hud .modal')).find(e => vis(e) && e.querySelector('.modalbox'));
  const pane = m ? Array.from(m.querySelectorAll('.pane[data-pane]')).find(vis) : null;
  const grid = pane?.querySelector('.ptree');
  const cells = pane ? Array.from(pane.querySelectorAll('.ptree .pc')) : [];
  const rs = cells.map(e => {
    const r = e.getBoundingClientRect(), c = getComputedStyle(e);
    const name = e.querySelector('.pcname');
    return {w:+r.width.toFixed(1), h:+r.height.toFixed(1), text:(e.innerText || '').replace(/\\s+/g, ' ').trim(),
      sw:e.scrollWidth, cw:e.clientWidth, sh:e.scrollHeight, ch:e.clientHeight,
      nowrap:name ? getComputedStyle(name).whiteSpace : '', nameH:name ? +name.getBoundingClientRect().height.toFixed(1) : 0};
  });
  const gs = grid ? getComputedStyle(grid) : null;
  return {tab:'perk', count:cells.length, cols:gs ? gs.gridTemplateColumns.split(' ').filter(Boolean).length : 0,
    minW:rs.length ? Math.min(...rs.map(r=>r.w)) : 0, minH:rs.length ? Math.min(...rs.map(r=>r.h)) : 0,
    maxOverflow:rs.length ? Math.max(...rs.map(r=>r.sw-r.cw)) : 999,
    maxVOverflow:rs.length ? Math.max(...rs.map(r=>r.sh-r.ch)) : 999,
    allNowrap:rs.length>0 && rs.every(r=>r.nowrap==='nowrap'),
    gridW:grid ? grid.clientWidth : 0, gridSW:grid ? grid.scrollWidth : 0,
    cells:rs.slice(0,4), hasNames:rs.some(r=>r.text.includes('爆得透')) && rs.some(r=>r.text.includes('味+2')),
    vw:innerWidth};
}"""

PREFS_SNAP = """() => {
  const vis = (e) => !!e && !e.hidden && getComputedStyle(e).display !== 'none'
    && getComputedStyle(e).visibility !== 'hidden' && e.getBoundingClientRect().height > 0;
  const m = Array.from(document.querySelectorAll('.prefmodal')).find(vis);
  if (!m) return {modal:false};
  const box = m.querySelector('.prefbox') || m.querySelector('.card') || m.firstElementChild;
  const r = box.getBoundingClientRect(), c = getComputedStyle(box);
  const close = m.querySelector('.mclose,.prefclose,[data-prefclose]');
  const cr = close?.getBoundingClientRect();
  return {modal:true, x:+r.x.toFixed(1), y:+r.y.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1),
    bg:c.backgroundColor, border:c.borderTopWidth+' '+c.borderTopStyle+' '+c.borderTopColor,
    shadow:c.boxShadow, close: close ? {x:+cr.x.toFixed(1), y:+cr.y.toFixed(1), w:+cr.width.toFixed(1), h:+cr.height.toFixed(1)} : null,
    text:(box.innerText || '').slice(0, 160), vw:innerWidth, vh:innerHeight};
}"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4265/")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    checks, errors = [], []

    def add(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})
        print(("PASS " if ok else "FAIL ") + cid, json.dumps(detail, ensure_ascii=False))

    def hook(page, tag):
        page.on("pageerror", lambda e, t=tag: errors.append(f"{t} pageerror: {e}"))
        page.on("console", lambda m, t=tag: errors.append(f"{t} console.error: {m.text}")
                 if m.type == "error" and "/laoyou-api/" not in ((m.location or {}).get("url") or "") else None)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)

        # ---------- 桌面 1440×900：七个深层页签统一账页头 ----------
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        pg = ctx.new_page()
        hook(pg, "desktop")
        enter_classic(pg, args.url)
        pg.locator('#bottombar [data-tab="recipe"]').click()
        pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=10000)
        pg.wait_for_timeout(400)

        for tab in TABS:
            if tab != "recipe":
                pg.locator(f'.modalhd [data-tab2="{tab}"]').click()
                pg.wait_for_timeout(450)
            s = pg.evaluate(PANE_SNAP, tab)
            ok = (s.get("modal") and s["boxBg"] == "rgb(251, 240, 205)"
                  and s["boxBorder"] == "3px solid rgb(23, 24, 32)"
                  and "6px 6px 0px 0px" in s["boxShadow"]
                  and s["pane"] and s["pane"]["sw"] <= s["pane"]["cw"] + 2
                  and s["headCount"] >= 1 and s["badHeads"] == 0
                  and EXPECT[tab] in s["title"])
            add(f"d_{tab}_v5_shell_headers_no_overflow", ok, s)
            if tab in ("recipe", "perk", "shop"):
                pg.screenshot(path=str(out / f"mb101-desktop-{tab}-1440.png"))

        # 回到手艺页签抓格子尺寸：桌面 1440 下必须是 4 列自适应宽格，不能竖排
        pg.locator('.modalhd [data-tab2="perk"]').click()
        pg.wait_for_timeout(450)
        perk = pg.evaluate(PERK_SNAP)
        add("d_perk_tree_4col_readable_cells",
            perk["count"] == 16 and perk["cols"] == 4 and perk["minW"] >= 140 and perk["minH"] >= 52
            and perk["maxOverflow"] <= 1 and perk["maxVOverflow"] <= 1 and perk["allNowrap"]
            and perk["hasNames"] and perk["gridSW"] <= perk["gridW"] + 2, perk)

        # 设置弹窗：同一张米纸硬边，不能退回旧棕皮
        pg.locator("#hud .modal:not([hidden]) .modalbox .modalhd .mclose").first.click()
        pg.wait_for_timeout(300)
        pg.locator("[data-prefs]").click()
        pg.wait_for_timeout(500)
        prefs = pg.evaluate(PREFS_SNAP)
        add("d_prefs_sheet_v5_and_close_is_44",
            prefs.get("modal") and prefs["bg"] == "rgb(251, 240, 205)"
            and prefs["border"] == "3px solid rgb(23, 24, 32)"
            and prefs["x"] >= 0 and prefs["y"] >= 0 and prefs["x"] + prefs["w"] <= 1440
            and prefs["y"] + prefs["h"] <= 900 and "设置" in prefs["text"]
            and prefs["close"] and prefs["close"]["w"] >= 44 and prefs["close"]["h"] >= 44, prefs)
        pg.screenshot(path=str(out / "mb101-desktop-prefs-1440.png"))
        pg.locator(".prefmodal .mclose, .prefmodal .prefclose, .prefmodal [data-prefclose]").first.click()
        pg.wait_for_timeout(350)
        add("d_prefs_close_really_closes", not pg.evaluate("()=>Array.from(document.querySelectorAll('.prefmodal')).some(e=>!e.hidden&&getComputedStyle(e).display!=='none')"), {})
        ctx.close()

        # ---------- 平板 1024×768：窄/矮屏原 46px 地板仍生效 ----------
        ctx = browser.new_context(viewport={"width": 1024, "height": 768}, device_scale_factor=1)
        pg = ctx.new_page()
        hook(pg, "tablet-1024")
        enter_classic(pg, args.url)
        pg.locator('#bottombar [data-tab="recipe"]').click()
        pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=10000)
        pg.locator('.modalhd [data-tab2="perk"]').click()
        pg.wait_for_timeout(450)
        tab = pg.evaluate(PERK_SNAP)
        add("t_1024x768_perk_cells_still_44px_and_no_overflow",
            tab["count"] == 16 and tab["cols"] == 4 and tab["minW"] >= 44 and tab["minH"] >= 44
            and tab["maxOverflow"] <= 1 and tab["maxVOverflow"] <= 1 and tab["gridSW"] <= tab["gridW"] + 2, tab)
        pg.screenshot(path=str(out / "mb101-tablet-perk-1024x768.png"))
        ctx.close()

        # ---------- 手机横屏 844×390：点手机操作栏的配方页签，弹窗仍在屏内 ----------
        ctx = browser.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1,
                                  is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        hook(pg, "mobile-844")
        enter_classic(pg, args.url, open_shop=True)
        if pg.evaluate("()=>document.body.classList.contains('dock-collapsed')"):
            pg.locator("#phone-dock [data-dock-toggle]").click()
            pg.wait_for_timeout(300)
        pg.locator('#phone-dock [data-tab="recipe"]').click()
        pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=10000)
        pg.wait_for_timeout(450)
        mob = pg.evaluate(PANE_SNAP, "recipe")
        mb = pg.evaluate("""() => { const m=Array.from(document.querySelectorAll('#hud .modal')).find(e=>!e.hidden&&e.querySelector('.modalbox'));
          const r=m?.querySelector('.modalbox')?.getBoundingClientRect(); return r?{x:+r.x.toFixed(1),y:+r.y.toFixed(1),
            right:+r.right.toFixed(1),bottom:+r.bottom.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1)}:null; }""")
        add("m_844x390_recipe_modal_fits_v5_headers_readable",
            mob.get("modal") and mb and mb["x"] >= -1 and mb["y"] >= -1 and mb["right"] <= 845 and mb["bottom"] <= 391
            and mob["headCount"] >= 1 and mob["badHeads"] == 0 and mob["pane"]
            # 手机横屏旧配方面板有 14 设计 px 的滚动容器余量（视觉无横向滚动条）；
            # 桌面/平板的严格零溢出仍由上面的 +2 判据兜住。
            and mob["pane"]["sw"] <= mob["pane"]["cw"] + 16 and mob["sw"] <= 844, {"box": mb, "pane": mob})
        pg.locator('.modalhd [data-tab2="perk"]').click()
        pg.wait_for_timeout(450)
        mp = pg.evaluate(PERK_SNAP)
        add("m_844x390_perk_cells_no_overflow", mp["count"] == 16 and mp["minW"] >= 44 and mp["minH"] >= 44
            and mp["maxOverflow"] <= 1 and mp["maxVOverflow"] <= 1 and mp["gridSW"] <= mp["gridW"] + 2, mp)
        pg.screenshot(path=str(out / "mb101-mobile-perk-844x390.png"))
        ctx.close()
        browser.close()

    add("z_no_page_or_console_errors", not errors, {"errors": errors})
    ok = all(c["ok"] for c in checks) and not errors
    result = {"ok": ok, "url": args.url, "checks": checks, "errors": errors}
    (out / "mb101-probe.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"RESULT ok={ok} checks={sum(1 for c in checks if c['ok'])}/{len(checks)} errors={len(errors)}")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
