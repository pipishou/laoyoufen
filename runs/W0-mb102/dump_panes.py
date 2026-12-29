# -*- coding: utf-8 -*-
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent
BASE = "http://localhost:4266"

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    pg = b.new_page(viewport={"width":1440,"height":900})
    pg.goto(BASE + "/?mode=classic&seed=11", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(700)
    pg.locator('#bottombar [data-tab="ledger"]').click()
    pg.wait_for_selector("#hud .modal .modalbox", timeout=10000)
    pg.wait_for_timeout(500)
    for tab in ["ledger","collection","shop","recipe","contest"]:
        if tab != "ledger":
            pg.locator(f'.modalhd [data-tab2="{tab}"]').click()
            pg.wait_for_timeout(400)
        info = pg.evaluate("""() => {
          const pane=[...document.querySelectorAll('#hud .modal .pane')].find(e=>!e.hidden && e.offsetParent);
          const bs=[...pane.querySelectorAll('button,details>summary,[role=button],.widebtn,.sechd')].filter(e=>e.offsetParent).map(e=>({tag:e.tagName.toLowerCase(),cls:e.className||'',act:e.getAttribute('data-act')||'',txt:(e.innerText||'').replace(/\\s+/g,' ').trim().slice(0,26)}));
          return {pane:pane?.dataset.pane, buttons:bs.slice(0,30), html:(pane?.innerText||'').slice(0,500)};
        }""")
        print("PANE", tab, json.dumps(info, ensure_ascii=False))
    b.close()
