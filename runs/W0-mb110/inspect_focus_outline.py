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
    pg.evaluate("() => document.querySelector('[data-tab=\"recipe\"]')?.click()")
    pg.wait_for_selector(".modal:not([hidden]) [data-tab2]", timeout=5000)
    pg.evaluate("() => document.querySelector('[data-tab2=\"shop\"]')?.click()")
    pg.wait_for_timeout(500)
    out = pg.evaluate("""() => {
      const res=[];
      for (const el of document.querySelectorAll('#hud .modal, #hud .modal *')) {
        const cs=getComputedStyle(el);
        if (cs.outlineStyle !== 'none' && cs.outlineWidth !== '0px') {
          const r=el.getBoundingClientRect();
          res.push({tag:el.tagName, cls:String(el.className||'').slice(0,60), id:el.id, fv:el.matches(':focus-visible'), focus:el===document.activeElement, outline:cs.outline, offset:cs.outlineOffset, rect:{x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1)}});
        }
      }
      const ae=document.activeElement;
      return {active:{tag:ae?.tagName,cls:String(ae?.className||'').slice(0,60),fv:ae?.matches?.(':focus-visible')}, outlines:res};
    }""")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    b.close()
