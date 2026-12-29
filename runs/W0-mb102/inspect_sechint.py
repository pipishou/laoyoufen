# -*- coding: utf-8 -*-
import json
from playwright.sync_api import sync_playwright
BASE="http://localhost:4266"
with sync_playwright() as pw:
    b=pw.chromium.launch(headless=True); pg=b.new_page(viewport={"width":1440,"height":900})
    pg.goto(BASE+"/?mode=classic&seed=11",wait_until="load",timeout=30000)
    pg.wait_for_selector(".sitecard",timeout=25000); pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip",timeout=8000); pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}",timeout=15000)
    pg.locator("[data-open]").click(); pg.wait_for_function("()=>!document.querySelector('.sitecard')",timeout=15000); pg.wait_for_timeout(700)
    pg.locator('#bottombar [data-tab="recipe"]').click(); pg.wait_for_selector("#hud .modal .modalbox",timeout=10000); pg.wait_for_timeout(500)
    for tab in ["recipe","collection"]:
        if tab!="recipe": pg.locator('.modalhd [data-tab2="collection"]').click(); pg.wait_for_timeout(400)
        out=pg.evaluate("""()=>[...document.querySelectorAll('#hud .modal .pane .sechint')].slice(0,8).map(e=>{const c=getComputedStyle(e),p=getComputedStyle(e.parentElement);return {txt:(e.innerText||'').slice(0,40),color:c.color,parent:e.parentElement.className,parentBg:p.backgroundColor,fs:c.fontSize,rect:e.getBoundingClientRect().height}})""")
        print(tab,json.dumps(out,ensure_ascii=False))
    b.close()
