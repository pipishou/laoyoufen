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
    pg.wait_for_timeout(800)
    b = pg.locator("[data-openpill]")
    if b.count() and not b.is_disabled():
        b.click()
        pg.wait_for_timeout(1600)

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    enter(pg)
    print("phase pill:", pg.locator("[data-openpill]").inner_text()[:60] if pg.locator("[data-openpill]").count() else "none")
    pg.screenshot(path=str(OUT / "current-open-844.png"))
    info = pg.evaluate("""() => {
      const r=(e)=>{const b=e.getBoundingClientRect();return {x:+b.x.toFixed(1),y:+b.y.toFixed(1),w:+b.width.toFixed(1),h:+b.height.toFixed(1)}};
      const dock=document.querySelector('#phone-dock'); if(!dock) return {dock:null};
      return {dock:{mode:dock.dataset.mode, rect:r(dock), text:dock.innerText.slice(0,500)}, rows:[...dock.querySelectorAll('.pd-row')].map(e=>({cls:e.className,rect:r(e),text:e.innerText.slice(0,100),children:e.children.length})), toggle: [...dock.querySelectorAll('button')].map(e=>({id:e.dataset.dockToggle!==undefined?'toggle':'',txt:e.innerText.trim().slice(0,10),rect:r(e),aria:e.getAttribute('aria-expanded')})).slice(0,12), bodyClass:document.body.className, padB:getComputedStyle(document.body).paddingBottom, dockH:getComputedStyle(document.documentElement).getPropertyValue('--dock-h')};
    }""")
    print("DOCK", json.dumps(info, ensure_ascii=False, indent=1))
    t = pg.locator("#phone-dock [data-dock-toggle]")
    if t.count():
        t.first.click()
        pg.wait_for_timeout(500)
        pg.screenshot(path=str(OUT / "current-open-dock-expanded-844.png"))
        print("expanded", pg.evaluate("() => ({cls:document.querySelector('#phone-dock')?.innerText.slice(0,600), body:document.body.className, dockH:getComputedStyle(document.documentElement).getPropertyValue('--dock-h'), rect:document.querySelector('#stage').getBoundingClientRect().toJSON()})"))
    # open first tab on dock or stage
    tab = pg.locator("button[data-tab]").first
    if tab.count():
        print("tab visible", tab.is_visible())
        tab.click(force=True)
        pg.wait_for_timeout(500)
        pg.screenshot(path=str(OUT / "current-open-modal-844.png"))
        print("modal count", pg.locator(".modal:not([hidden])").count(), pg.locator(".modal:not([hidden]) .card, .modal:not([hidden])").first.inner_text()[:200] if pg.locator(".modal:not([hidden])").count() else "")
    ctx.close(); b.close()
