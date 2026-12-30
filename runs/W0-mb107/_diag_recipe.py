# -*- coding: utf-8 -*-
import io, sys, json
from playwright.sync_api import sync_playwright
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
BASE = "http://localhost:4275"
with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width": 1440, "height": 900})
    pg = ctx.new_page()
    pg.goto(BASE + "/?mode=classic&seed=11", wait_until="load")
    pg.wait_for_selector(".sitecard")
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip")
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}")
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')")
    pg.wait_for_timeout(900)
    pg.evaluate("""() => { const b=document.querySelector('#hud [data-guide-skip]')||document.querySelector('#hud [data-guide-hide]'); if(b) b.click(); }""")
    pg.wait_for_timeout(250)
    pg.locator('#bottombar [data-tab="recipe"]').click()
    pg.wait_for_selector("#hud .modal .modalbox", state="visible")
    pg.wait_for_timeout(600)
    d = pg.evaluate("""() => ({
      skin: document.documentElement.getAttribute('data-classic-skin'),
      modals: [...document.querySelectorAll('.modal')].map(m => ({cls: m.className, vis: m.getClientRects().length>0, hidden: m.hidden})),
      panes: [...document.querySelectorAll('#hud .modal .pane')].map(p => ({pane: p.dataset.pane, vis: p.getClientRects().length>0, kids: p.children.length, htmlLen: p.innerHTML.length, rect: (()=>{const r=p.getBoundingClientRect(); return [r.x,r.y,r.width,r.height];})()})),
      sechintAll: [...document.querySelectorAll('#hud .modal .pane[data-pane="recipe"] .sechint')].length,
      sechintVis: [...document.querySelectorAll('#hud .modal .pane[data-pane="recipe"] .sechint')].filter(e=>e.getClientRects().length).length,
      recipeText: (document.querySelector('#hud .modal .pane[data-pane="recipe"]')?.innerText||'').slice(0,200),
    })""")
    print(json.dumps(d, ensure_ascii=False, indent=1))
    b.close()
