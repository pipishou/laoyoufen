# -*- coding: utf-8 -*-
"""MB103 repro: first expand of a manual page must stay open after mark-read re-render."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "http://localhost:4267/"
OUT = Path(__file__).resolve().parent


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


with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    enter(pg)
    pg.locator('#bottombar [data-tab="recipe"]').click()
    pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=10000)
    pg.wait_for_timeout(300)
    pg.locator('.modalhd [data-tab2="collection"]').click()
    pg.wait_for_timeout(400)
    info = lambda: pg.evaluate("""() => {
      const d = document.querySelector('#hud .modal .pane[data-pane="collection"] details.mpage');
      return d ? {id:d.dataset.manual, open:d.open, read:d.dataset.read||'', txt:(d.querySelector('summary')?.innerText||'').trim()} : null;
    }""")
    before = info()
    pg.locator('#hud .modal .pane[data-pane="collection"] details.mpage > summary').first.click()
    pg.wait_for_timeout(450)
    after = info()
    pg.locator('#hud .modal .pane[data-pane="collection"] details.mpage > summary').first.click()
    pg.wait_for_timeout(250)
    closed = info()
    (OUT / "manual-repro-before-fix.json").write_text(json.dumps({"before": before, "after": after, "closed": closed}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"before": before, "after": after, "closed": closed}, ensure_ascii=False))
    b.close()
