# -*- coding: utf-8 -*-
import json
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    for mode in ("prep", "open"):
        pg.goto("http://localhost:4276/?mode=classic&seed=11", wait_until="load", timeout=30000)
        pg.wait_for_selector(".sitecard", timeout=25000)
        pg.locator('[data-site="alley"]').click()
        pg.wait_for_selector("[data-chips] .chip", timeout=8000)
        pg.locator("[data-chips] .chip").first.click()
        pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
        pg.locator("[data-open]").click()
        pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
        pg.wait_for_timeout(700)
        if mode == "open":
            pg.locator("[data-openpill]").click()
            pg.wait_for_timeout(800)
        out = pg.evaluate("""() => {
          const pill=document.querySelector('#topbar [data-openpill]'); const tb=document.querySelector('#topbar');
          const info=e=>{const r=e.getBoundingClientRect(),c=getComputedStyle(e);return {tag:e.tagName,cls:e.className,text:(e.textContent||'').trim().slice(0,20),x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),disp:c.display,pos:c.position,ws:c.whiteSpace,fs:c.fontSize};};
          return {pill:info(pill), pills:[...document.querySelectorAll('[data-openpill]')].map(info), topbar:{sw:tb.scrollWidth,cw:tb.clientWidth,tight:tb.getAttribute('data-tight'),cls:tb.className}, kids:[...tb.children].map(info)};
        }""")
        print("==", mode, json.dumps(out, ensure_ascii=False)[:1600])
    b.close()
