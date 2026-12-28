# -*- coding: utf-8 -*-
from playwright.sync_api import sync_playwright

BASE = "http://localhost:4252/"
with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.goto(BASE + "?mode=daily&daily=live&seed=11&arm=C&livepace=slow", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_selector('[data-act="flow-to-cards"]', timeout=20000)
    pg.locator('[data-act="flow-to-cards"]').click()
    pg.wait_for_selector(".v5-card-hot", timeout=10000)
    pg.locator(".v5-deck-hit").click()
    pg.wait_for_selector("[data-v5-deck-canvas]", timeout=10000)
    out = pg.evaluate("""() => {
      const rows=Array.from(document.querySelectorAll('[data-deck-card]'));
      const out=[];
      for (const e of rows) {
        for (const s of ['data-deck-name','data-deck-state','data-deck-do','data-deck-stake','data-deck-lock']) {
          const x=e.querySelector('['+s+']');
          if(x) out.push({id:e.dataset.deckCard, s, sw:x.scrollWidth, cw:x.clientWidth, sh:x.scrollHeight, ch:x.clientHeight});
        }
      }
      return {a11y:getComputedStyle(document.querySelector('.daily-v5-deck .v5-a11y')).width, docSW:document.documentElement.scrollWidth, items:out.slice(0,14)};
    }""")
    print(out)
    b.close()
