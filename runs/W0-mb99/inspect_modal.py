# -*- coding: utf-8 -*-
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent
BASE = "http://localhost:4262"

def enter(pg):
    pg.goto(BASE + "/?mode=classic&seed=11", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(600)

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    enter(pg)
    pg.locator('[data-tab="recipe"]').click()
    pg.wait_for_timeout(500)
    pg.screenshot(path=str(OUT / "desktop-classic-modal.png"))
    info = pg.evaluate("""() => {
      const m=[...document.querySelectorAll('.modal')].filter(e=>!e.hidden);
      return {count:m.length, modals:m.map(e=>({cls:e.className, parent:e.parentElement?.id||e.parentElement?.className, box:e.querySelector('.modalbox')?.className, child:e.querySelector('.modalbox')?.firstElementChild?.className, html:e.querySelector('.modalbox')?.innerHTML.slice(0,1200), z:getComputedStyle(e).zIndex})), bodyClass:document.body.className, stageZ:getComputedStyle(document.querySelector('#stage')).zIndex, dockZ:document.querySelector('#phone-dock')?getComputedStyle(document.querySelector('#phone-dock')).zIndex:null};
    }""")
    print(json.dumps(info, ensure_ascii=False, indent=1))
    b.close()
