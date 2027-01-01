# -*- coding: utf-8 -*-
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "http://localhost:4281"
OUT = Path(__file__).resolve().parent / "shots"
OUT.mkdir(exist_ok=True)

SNAP = """() => {
  const R = el => { if(!el) return null; const r=el.getBoundingClientRect(); const c=getComputedStyle(el); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),fs:c.fontSize,lh:c.lineHeight,ov:c.overflow,ws:c.whiteSpace,zi:c.zIndex,vis:c.visibility,disp:c.display}; };
  const q = s => document.querySelector(s);
  return {
    vw: innerWidth, vh: innerHeight, sw: document.documentElement.scrollWidth,
    goal: R(q('.guide-goal')), goalText: q('.guide-goal')?.innerText,
    coach: R(q('.guide-coach')), coachText: q('.guide-coach')?.innerText,
    restore: R(q('.guiderestore')),
    topbar: R(q('#topbar')), game: R(q('#game')), cook: R(q('#cook')), right: R(q('#right')), left: R(q('#left')), tray: R(q('#tray')), bar: R(q('#bottombar')), datahud: R(q('#datahud')),
    bg: R(q('.classic-v5-bg')),
  };
}"""

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    for name, vw, vh in [("portrait", 390, 844), ("landscape", 844, 390), ("desktop", 1440, 900)]:
        ctx = b.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=1 if vw > vh else 2, is_mobile=vw < 600, has_touch=vw < 900)
        pg = ctx.new_page()
        pg.goto(f"{BASE}/?mode=classic&seed=11", wait_until="load", timeout=30000)
        pg.wait_for_selector(".sitecard", timeout=20000)
        pg.wait_for_timeout(400)
        pg.screenshot(path=str(OUT / f"{name}-prep.png"))
        prep = pg.evaluate(SNAP)
        pg.locator('[data-site="alley"]').click()
        pg.wait_for_selector("[data-chips] .chip", timeout=8000)
        pg.locator("[data-chips] .chip").first.click()
        pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
        pg.screenshot(path=str(OUT / f"{name}-select.png"))
        pg.locator("[data-open]").click()
        pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
        pg.wait_for_selector("#game canvas", state="attached", timeout=20000)
        pg.wait_for_timeout(900)
        pg.screenshot(path=str(OUT / f"{name}-open.png"))
        opened = pg.evaluate(SNAP)
        # dismiss goal and coach via 先关掉
        for _ in range(3):
            btn = pg.locator(".guide-goal:not([hidden]) [data-guide-hide], .guide-coach:not([hidden]) [data-guide-hide]").first
            if btn.count() > 0:
                try:
                    btn.click(timeout=1500)
                    pg.wait_for_timeout(250)
                except Exception:
                    break
        pg.wait_for_timeout(500)
        pg.screenshot(path=str(OUT / f"{name}-clean.png"))
        clean = pg.evaluate(SNAP)
        print(name, json.dumps({"prep": prep, "open": opened, "clean": clean}, ensure_ascii=False))
        ctx.close()
    b.close()
