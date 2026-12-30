# -*- coding: utf-8 -*-
import json
from playwright.sync_api import sync_playwright

BASE = "http://localhost:4278"

def open_classic(pg, query=""):
    pg.goto(BASE + "/?mode=classic&seed=11" + query, wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(650)

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    for label, query in [("off", ""), ("on", "&canvasPilot=1")]:
        pg = b.new_page(viewport={"width": 1440, "height": 900})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        open_classic(pg, query)
        pg.locator('#bottombar [data-tab="recipe"]').click()
        pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=12000)
        pg.wait_for_timeout(300)
        pg.locator('#hud .modal:not([hidden]) [data-tab2="ledger"]').click()
        pg.wait_for_timeout(500)
        info = pg.evaluate("""() => {
          const modals=[...document.querySelectorAll('#hud .modal')].map((m,i)=>({i, hidden:m.hidden, cls:m.className, role:m.getAttribute('role'), label:m.getAttribute('aria-label'), pane:(m.querySelector('.pane:not([hidden])')?.getAttribute('data-pane'))||null, isPanel:!!m.querySelector('.mtabs')}));
          const frame=document.querySelector('.classic-canvas-pilot');
          const fr=frame?frame.getBoundingClientRect():null;
          const mb=document.querySelector('#hud .modal:not([hidden]) .modalbody');
          const mr=mb?mb.getBoundingClientRect():null;
          const cv=frame?frame.querySelector('canvas'):null;
          let nonBlank=null;
          if(cv){const ctx=cv.getContext('2d'); const d=ctx.getImageData(0,0,cv.width,cv.height).data; let n=0; for(let i=0;i<d.length;i+=4){ if(d[i]!==251||d[i+1]!==240||d[i+2]!==205) n++; } nonBlank=n;}
          return {modals, frame: frame?{hidden:frame.hidden, w:fr.width,h:fr.height,x:fr.x,y:fr.y,pe:getComputedStyle(frame).pointerEvents, z:getComputedStyle(frame).zIndex}:null,
            modalBody: mr?{x:mr.x,y:mr.y,w:mr.width,h:mr.height}:null,
            canvas: cv?{w:cv.width,h:cv.height, nonBlank}:null,
            tabs:[...document.querySelectorAll('#hud .modal:not([hidden]) [data-tab2]')].map(t=>({id:t.id,role:t.getAttribute('role'),sel:t.getAttribute('aria-selected'),ctrl:t.getAttribute('aria-controls')})),
            active: document.activeElement?.id||document.activeElement?.className||document.activeElement?.tagName};
        }""")
        print(label, json.dumps(info, ensure_ascii=False))
        pg.screenshot(path=f"runs/W0-mb110/inspect-canvas-{label}.png")
        pg.close()
    b.close()
