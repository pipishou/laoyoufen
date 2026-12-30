# -*- coding: utf-8 -*-
import json
from playwright.sync_api import sync_playwright

BASE = "http://localhost:4278"

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.goto(BASE + "/?mode=classic&seed=11", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(650)
    pg.locator('#bottombar [data-tab="recipe"]').click()
    pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=12000)
    pg.wait_for_timeout(250)
    pg.locator('#hud .modal:not([hidden]) [data-tab2="ledger"]').click()
    pg.wait_for_timeout(250)
    info = pg.evaluate("""() => {
      const modal=[...document.querySelectorAll('#hud .modal')].find(m=>!m.hidden && m.querySelector('.mtabs'));
      const nodes=[...modal.querySelectorAll('button, [href], input, select, textarea, summary, [tabindex]:not([tabindex="-1"])')];
      return {all: nodes.map(n=>({tag:n.tagName, id:n.id, cls:String(n.className||'').slice(0,40), text:(n.innerText||n.textContent||'').replace(/\\s+/g,' ').trim().slice(0,20), disabled:!!n.disabled, hiddenAnc:!!n.closest('[hidden]'), rects:n.getClientRects().length})),
        visible: nodes.filter(n=>!n.disabled && !n.closest('[hidden]') && n.getClientRects().length>0).map(n=>({tag:n.tagName,id:n.id,text:(n.innerText||n.textContent||'').replace(/\\s+/g,' ').trim().slice(0,20)})),
        active:{tag:document.activeElement?.tagName,id:document.activeElement?.id,text:(document.activeElement?.innerText||'').slice(0,20)},
        otherModals:[...document.querySelectorAll('#hud .modal')].map(m=>({cls:m.className,hidden:m.hidden,isPanel:!!m.querySelector('.mtabs')}))};
    }""")
    print(json.dumps(info, ensure_ascii=False, indent=1))
    # step tabs and log
    for i in range(6):
        pg.keyboard.press("Tab")
        pg.wait_for_timeout(60)
        print(i, pg.evaluate("() => ({tag:document.activeElement?.tagName, id:document.activeElement?.id, text:(document.activeElement?.innerText||'').replace(/\\s+/g,' ').slice(0,20), inModal:!!document.activeElement?.closest('#hud .modal:not([hidden])')})"))
    b.close()
