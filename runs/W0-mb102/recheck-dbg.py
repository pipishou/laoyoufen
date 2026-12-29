# -*- coding: utf-8 -*-
import json, sys, io
from playwright.sync_api import sync_playwright
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
BASE = "http://localhost:4266"
with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.goto(BASE + "/?mode=classic&seed=11", wait_until="load")
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(900)
    pg.locator('#bottombar [data-tab="recipe"]').click()
    pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=10000)
    pg.wait_for_timeout(500)
    print("PANES", pg.evaluate("() => [...document.querySelectorAll('#hud .modal .pane')].map(e => [e.dataset.pane, !!e.getClientRects().length, e.hidden])"))
    print("TABS", pg.evaluate("() => [...document.querySelectorAll('.modalhd [data-tab2]')].map(b=>[b.dataset.tab2,(b.textContent||'').trim(),b.getClientRects().length])"))
    print("SUB", pg.evaluate("() => [...document.querySelectorAll('[data-recipe-sub], .rsub, [data-rsubpane]')].map(e=>[e.tagName, e.className, e.getAttribute('data-recipe-sub'), e.hidden, e.getClientRects().length])"))
    print("BTN", pg.evaluate("() => [...document.querySelectorAll('#hud .modal .pane[data-pane=\"recipe\"] button')].slice(0,20).map(e=>[e.className, (e.textContent||'').trim().slice(0,10), e.getAttribute('data-recipe-sub')||e.getAttribute('data-act')||'']) "))
    b.close()
