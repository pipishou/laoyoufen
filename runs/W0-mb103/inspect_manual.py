# -*- coding: utf-8 -*-
import json
from playwright.sync_api import sync_playwright

BASE = "http://localhost:4267/"


def enter(pg):
    pg.goto(BASE + "?mode=classic&seed=11", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(650)


SNAP = """() => {
  const d=document.querySelector('#hud .modal .pane[data-pane="collection"] details.mpage[data-manual]');
  const g=d.querySelector('.mgist'), b=d.querySelector('.mbody');
  const info=(e)=>{const c=getComputedStyle(e),r=e.getBoundingClientRect();return {h:+r.height.toFixed(1),w:+r.width.toFixed(1),display:c.display,vis:c.visibility,cv:c.contentVisibility,cv2:c.getPropertyValue('content-visibility'),check:e.checkVisibility?e.checkVisibility():null};};
  return {open:d.open, detailsH:+d.getBoundingClientRect().height.toFixed(1), mgist:info(g), mbody:info(b)};
}"""

with sync_playwright() as pw:
    br = pw.chromium.launch(headless=True)
    pg = br.new_page(viewport={"width": 1440, "height": 900})
    enter(pg)
    pg.locator('#bottombar [data-tab="recipe"]').click()
    pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=10000)
    pg.wait_for_timeout(350)
    pg.locator('.modalhd [data-tab2="collection"]').click()
    pg.wait_for_timeout(450)
    out = {"before": pg.evaluate(SNAP)}
    pg.locator('#hud .modal .pane[data-pane="collection"] details.mpage[data-manual] > summary').first.click()
    pg.wait_for_timeout(500)
    out["open"] = pg.evaluate(SNAP)
    pg.locator('#hud .modal .pane[data-pane="collection"] details.mpage[data-manual] > summary').first.click()
    pg.wait_for_timeout(400)
    out["closed"] = pg.evaluate(SNAP)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    br.close()
