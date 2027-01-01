# -*- coding: utf-8 -*-
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(r"D:\项目\REA\REA\重构\老友粉店\runs\W0-mb112\baseline")
BASE = "http://localhost:4280"
variants = {
  "A_current": "",
  "B_cover_full": "html[data-classic-skin='v5'][data-stage='portrait'] #hud > .classic-v5-bg{height:100%!important;inset:0!important;object-fit:cover!important;object-position:center!important;}",
  "C_cover_up_to_cook": "html[data-classic-skin='v5'][data-stage='portrait'] #hud > .classic-v5-bg{height:calc(var(--vh, 1vh)*70.7)!important;width:100%!important;inset:0 auto auto 0!important;object-fit:cover!important;object-position:center top!important;}",
}
with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    for name, css in variants.items():
        ctx = b.new_context(viewport={"width":390,"height":844}, is_mobile=True, has_touch=True, device_scale_factor=2)
        pg = ctx.new_page()
        pg.goto(f"{BASE}/?mode=classic&seed=11", wait_until="load", timeout=30000)
        pg.wait_for_selector(".sitecard", timeout=25000)
        if css:
            pg.add_style_tag(content=css)
        pg.locator('[data-site="alley"]').click()
        pg.wait_for_selector("[data-chips] .chip", timeout=8000)
        pg.locator("[data-chips] .chip").first.click()
        pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
        pg.locator("[data-open]").click()
        pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
        pg.wait_for_timeout(1200)
        if css:
            pg.add_style_tag(content=css)
        pg.wait_for_timeout(300)
        pg.screenshot(path=str(OUT / f"portrait-prep-{name}.png"))
        # dismiss tutorial? click 先关掉 twice? keep for comparison
        ctx.close()
    b.close()
print("done")
