# -*- coding: utf-8 -*-
"""MB97': classic after opening, verifying the V5 backdrop + skinned real HUD."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "http://localhost:4260/?mode=classic&seed=11"
OUT = Path(r"D:\项目\REA\REA\重构\老友粉店\runs\W0-mb97")


def open_shop(pg):
    pg.goto(BASE, wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click(force=True)
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click(force=True)
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click(force=True)
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(900)


with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    errs = []
    for (w, h, tag) in [(1440, 900, "desktop"), (844, 390, "land"), (390, 844, "port")]:
        ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e, t=tag: errs.append(f"{t} pageerror: {e}"))
        open_shop(pg)
        info = pg.evaluate("""() => {
          const d=document.documentElement, st=document.querySelector('#stage').getBoundingClientRect();
          const cv=document.querySelector('.classic-v5-bg'); const cr=cv?.getBoundingClientRect();
          const bar=document.querySelector('#topbar'); const bot=document.querySelector('#bottombar');
          return {vw:innerWidth,vh:innerHeight,sw:d.scrollWidth,skin:d.dataset.classicSkin,classicBg:!!cv,ready:cv?.dataset.v5Ready,issues:cv?.dataset.v5Issues||'',
            stage:{x:Math.round(st.x),y:Math.round(st.y),w:Math.round(st.width),h:Math.round(st.height)},
            bg:cr?{x:Math.round(cr.x),y:Math.round(cr.y),w:Math.round(cr.width),h:Math.round(cr.height)}:null,
            topbg:bar?getComputedStyle(bar).backgroundColor:null,botbg:bot?getComputedStyle(bot).backgroundColor:null,
            modal:!!document.querySelector('.eventmodal:not([hidden])')};
        }""")
        print(tag, json.dumps(info, ensure_ascii=False))
        pg.screenshot(path=str(OUT / f"classic-open-{tag}.png"))
        ctx.close()
    print("ERRORS", json.dumps(errs, ensure_ascii=False))
    b.close()
