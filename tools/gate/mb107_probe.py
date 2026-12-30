# -*- coding: utf-8 -*-
"""MB107′ 真界面探针：深层残项 CSS 在构建产物里真正生效 + 设置弹窗 + 横屏守卫。"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "game" / "data" / "evidence" / "mb107-2026-12-30"
TABS = ["recipe", "staff", "shop", "perk", "contest", "collection", "ledger"]


def enter_classic(pg, base, seed=11, open_shop=False):
    pg.goto(f"{base.rstrip('/')}/?mode=classic&seed={seed}", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(650)
    if open_shop:
        b = pg.locator("[data-openpill]")
        if b.count() and not b.is_disabled():
            b.click()
            pg.wait_for_timeout(800)


def open_tab(pg, tab):
    if pg.locator('#hud .modal:not([hidden]) .modalhd [data-tab2]').count() == 0:
        pg.locator('#bottombar [data-tab="recipe"]').click()
        pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=12000)
    pg.wait_for_timeout(200)
    pg.locator(f'#hud .modal:not([hidden]) .modalhd [data-tab2="{tab}"]').click()
    pg.wait_for_function(
        """(t)=>{const m=[...document.querySelectorAll('#hud .modal')].find(e=>!e.hidden&&getComputedStyle(e).display!=='none');
        if(!m)return false;const p=[...m.querySelectorAll('.pane[data-pane]')].find(e=>!e.hidden&&getComputedStyle(e).display!=='none');
        return !!p&&p.dataset.pane===t;}""",
        arg=tab,
        timeout=8000,
    )
    pg.wait_for_timeout(250)


PANE_SNAP = """() => {
  const modal=[...document.querySelectorAll('#hud .modal')].find(m=>!m.hidden&&getComputedStyle(m).display!=='none');
  if(!modal)return {modal:false};
  const pane=[...modal.querySelectorAll('.pane[data-pane]')].find(e=>!e.hidden&&getComputedStyle(e).display!=='none');
  if(!pane)return {modal:true,pane:''};
  const bgOf=(el)=>{let p=el;while(p){const c=getComputedStyle(p).backgroundColor;if(c&&c!=='rgba(0, 0, 0, 0)'&&!c.startsWith('rgba(0, 0, 0, 0'))return c;p=p.parentElement;}return '';};
  const hints=[...pane.querySelectorAll('.sechint')].map(e=>{const c=getComputedStyle(e);return {text:(e.innerText||'').trim().slice(0,40),color:c.color,bg:bgOf(e),opacity:c.opacity,fs:c.fontSize};});
  const badLines=[...pane.querySelectorAll('.lrow,.empty2,.nrow2,.mpage')].map(e=>{const c=getComputedStyle(e);return {cls:String(e.className||''),bt:c.borderTopStyle,bb:c.borderBottomStyle};}).filter(x=>['dotted','dashed'].includes(x.bt)||['dotted','dashed'].includes(x.bb));
  const locks=[...pane.querySelectorAll('.mcell.lock')].map(e=>{const c=getComputedStyle(e);return {opacity:c.opacity,borderStyle:c.borderTopStyle,bg:c.backgroundColor,color:c.color};});
  const tcards=[...pane.querySelectorAll('.tcard:not(.on)')].map(e=>{const c=getComputedStyle(e);return {opacity:c.opacity,borderStyle:c.borderTopStyle,bg:c.backgroundColor,color:c.color};});
  const shopmap=pane.querySelector('.shopmap');const sm=shopmap?getComputedStyle(shopmap).boxShadow:'';
  const pcs=[...pane.querySelectorAll('.ptree .pc')].map(e=>{const c=getComputedStyle(e);return {cls:String(e.className||''),opacity:c.opacity,borderStyle:c.borderTopStyle,color:c.color,shadow:c.boxShadow};});
  const box=modal.querySelector('.modalbox');
  return {modal:true,tab:pane.dataset.pane,hints,badLines,locks,tcards,shopShadow:sm,pcs,
    box:box?{bg:getComputedStyle(box).backgroundColor,border:getComputedStyle(box).borderTopWidth+' '+getComputedStyle(box).borderTopStyle+' '+getComputedStyle(box).borderTopColor}:null,
    paneScroll:pane?{sw:pane.scrollWidth,cw:pane.clientWidth}:null,
    mbScroll:(()=>{const b=modal.querySelector('.modalbody');return b?{sw:b.scrollWidth,cw:b.clientWidth}:null;})(),
    viewport:{w:innerWidth,h:innerHeight,sw:document.documentElement.scrollWidth}};
}"""

PREFS_SNAP = """() => {
  const box=document.querySelector('#hud .prefmodal .prefbox');
  if(!box)return {open:false};
  const cs=getComputedStyle(box);const vw=innerWidth,vh=innerHeight;const r=box.getBoundingClientRect();
  const rows=[...box.querySelectorAll('.prefrow')].map(e=>{const c=getComputedStyle(e);return {bb:c.borderBottomStyle,bc:c.borderBottomColor};});
  return {open:true,bg:cs.backgroundColor,border:cs.borderTopWidth+' '+cs.borderTopStyle+' '+cs.borderTopColor,shadow:cs.boxShadow,
    x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),
    inViewport:r.x>=-0.5&&r.y>=-0.5&&r.right<=vw+0.5&&r.bottom<=vh+0.5,
    rows:rows.length,badRows:rows.filter(x=>x.bb==='dotted'||x.bb==='dashed').length};
}"""


def rgb(s):
    m = re.search(r"rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)", s or "")
    return tuple(float(x) for x in m.groups()) if m else None


def lum(c):
    if not c:
        return None
    vals = []
    for v in c[:3]:
        v = v / 255.0
        vals.append(v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4)
    return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]


def contrast(a, b):
    la, lb = lum(rgb(a)), lum(rgb(b))
    if la is None or lb is None:
        return 0.0
    hi, lo = max(la, lb), min(la, lb)
    return round((hi + 0.05) / (lo + 0.05), 2)


def hook(pg, bucket):
    pg.on("pageerror", lambda e: bucket.append("pageerror: " + str(e)))
    def on_console(m):
        if m.type != "error":
            return
        loc = m.location or {}
        url = str(loc.get("url") or "")
        if "/laoyou-api/" in url or "/laoyou-api/" in m.text:
            return
        bucket.append("console: " + m.text + " @ " + url)
    pg.on("console", on_console)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4275/")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()
    base = args.url.rstrip("/")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    errors = []
    checks = []

    def add(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)

        # ---------- desktop 1440×900 ----------
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        pg = ctx.new_page()
        hook(pg, errors)
        enter_classic(pg, base)
        snaps = {}
        for tab in TABS:
            open_tab(pg, tab)
            snaps[tab] = pg.evaluate(PANE_SNAP)
        # 深层七页：sechint 显式色 + 对比 >= 4.5
        hints = []
        for tab, s in snaps.items():
            for h in s.get("hints", []):
                hints.append({"tab": tab, **h, "contrast": contrast(h["color"], h["bg"])})
        bad_hints = [h for h in hints if h["contrast"] < 4.5 or h["color"] not in ("rgb(244, 228, 188)", "rgb(38, 48, 60)")]
        add("d01_sechint_explicit_v5_contrast", len(hints) > 0 and not bad_hints,
            {"count": len(hints), "bad": bad_hints[:6], "sample": hints[:3]})
        # 点线/虚线
        bad_lines = [{"tab": t, **x} for t, s in snaps.items() for x in s.get("badLines", [])]
        add("d02_dotted_dashed_separators_gone", not bad_lines, bad_lines[:10])
        # 图鉴锁态/图卡
        coll = snaps["collection"]
        locks, tcards = coll.get("locks", []), coll.get("tcards", [])
        add("d03_locked_cells_and_cards_opacity1_solid",
            len(locks) > 0 and len(tcards) > 0
            and all(x["opacity"] == "1" and x["borderStyle"] == "solid" for x in locks + tcards),
            {"locks": locks[:2], "lockCount": len(locks), "tcards": tcards[:2], "tcardCount": len(tcards)})
        # 店铺硬影
        shop = snaps["shop"]
        add("d04_shopmap_hard_shadow_no_old_soft",
            "rgb(53, 34, 36)" in shop.get("shopShadow", "") and "rgba(47, 33, 24" not in shop.get("shopShadow", ""),
            shop.get("shopShadow"))
        # 手艺树
        pcs = snaps["perk"].get("pcs", [])
        plain = [p for p in pcs if "can" not in p["cls"].split() and "on" not in p["cls"].split()]
        add("d05_perk_nodes_solid_hard_shadow_no_dim",
            len(pcs) > 0 and all(p["opacity"] == "1" and p["borderStyle"] == "solid" and "rgb(53, 34, 36)" in p["shadow"] for p in plain),
            {"count": len(pcs), "plain": plain[:2], "bad": [p for p in plain if not (p["opacity"] == "1" and p["borderStyle"] == "solid" and "rgb(53, 34, 36)" in p["shadow"])][:4]})
        # 关掉 modal，打开设置
        pg.locator("#hud .modal:not([hidden]) .mclose").first.click()
        pg.wait_for_function("()=>![...document.querySelectorAll('#hud .modal')].some(e=>!e.hidden&&getComputedStyle(e).display!=='none')", timeout=8000)
        pg.locator("#hud [data-prefs]").first.click()
        pg.wait_for_selector("#hud .prefmodal .prefbox", state="visible", timeout=8000)
        pg.wait_for_timeout(300)
        prefs = pg.evaluate(PREFS_SNAP)
        add("d06_settings_hard_paper_and_solid_rows",
            prefs.get("open") and prefs.get("bg") == "rgb(251, 240, 205)" and "rgb(23, 24, 32)" in prefs.get("border", "")
            and "rgb(53, 34, 36)" in prefs.get("shadow", "") and prefs.get("rows", 0) > 0 and prefs.get("badRows") == 0 and prefs.get("inViewport"),
            prefs)
        pg.screenshot(path=str(out / "mb107-desktop-settings.png"))
        pg.locator("#hud [data-prefs-close]").first.click()
        pg.wait_for_function("()=>{const b=document.querySelector('#hud .prefmodal .prefbox');return !b||b.offsetParent===null||getComputedStyle(b).display==='none';}", timeout=8000)
        pg.screenshot(path=str(out / "mb107-desktop-perk.png"))
        ctx.close()

        # ---------- mobile landscape 844×390 ----------
        ctx2 = browser.new_context(viewport={"width": 844, "height": 390}, is_mobile=True, has_touch=True, device_scale_factor=1)
        pg2 = ctx2.new_page()
        hook(pg2, errors)
        enter_classic(pg2, base)
        if pg2.evaluate("()=>document.body.classList.contains('dock-collapsed')"):
            pg2.locator("#phone-dock [data-dock-toggle]").click()
            pg2.wait_for_timeout(250)
        pg2.locator('#phone-dock [data-tab="recipe"]').click()
        pg2.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=10000)
        pg2.wait_for_timeout(400)
        ls = pg2.evaluate(PANE_SNAP)
        add("l01_landscape_recipe_no_overflow_after_residual",
            ls.get("tab") == "recipe" and ls.get("paneScroll", {}).get("sw", 1) <= ls["paneScroll"].get("cw", 0) + 1
            and ls.get("mbScroll", {}).get("sw", 1) <= ls["mbScroll"].get("cw", 0) + 1
            and ls.get("viewport", {}).get("sw") <= 844,
            {"pane": ls.get("paneScroll"), "mb": ls.get("mbScroll"), "vp": ls.get("viewport")})
        pg2.screenshot(path=str(out / "mb107-landscape-recipe-844x390.png"))
        ctx2.close()

        # ---------- daily guard ----------
        ctx3 = browser.new_context(viewport={"width": 1440, "height": 900})
        pg3 = ctx3.new_page()
        hook(pg3, errors)
        pg3.goto(f"{base}/?mode=daily&seed=11", wait_until="load", timeout=30000)
        pg3.wait_for_selector("#stage", timeout=15000)
        pg3.wait_for_timeout(900)
        daily = pg3.evaluate("""() => ({skin:document.documentElement.getAttribute('data-classic-skin'), site:!!document.querySelector('.sitecard, [data-site]'), today:document.querySelectorAll('#todaycards').length, overlay:document.querySelectorAll('.todaycards-overlay').length})""")
        add("z01_daily_not_hit_by_classic_residual_or_todaycards", daily["skin"] is None and daily["site"] and daily["today"] == 0 and daily["overlay"] == 0, daily)
        ctx3.close()
        browser.close()

    add("z_no_page_or_console_errors", not errors, errors)
    ok = all(c["ok"] for c in checks)
    result = {"ok": ok, "url": args.url, "checks": checks, "errors": errors}
    (out / "mb107-probe.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    for c in checks:
        print(("PASS " if c["ok"] else "FAIL ") + c["id"] + " " + json.dumps(c["detail"], ensure_ascii=False)[:500])
    print(f"RESULT ok={ok} checks={sum(1 for c in checks if c['ok'])}/{len(checks)} errors={len(errors)}")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
