# -*- coding: utf-8 -*-
import json
from playwright.sync_api import sync_playwright

BASE = "http://localhost:4279"
with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.goto(BASE + "/?mode=classic&seed=11&canvasPilot=1", wait_until="load", timeout=30000)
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
    pg.wait_for_function("() => { const f=document.querySelector('.classic-canvas-pilot'); return !!f && !f.hidden; }", timeout=5000)
    pg.wait_for_timeout(300)
    print("outerHTML", pg.evaluate("() => document.querySelector('.classic-canvas-pilot-hotspots')?.outerHTML"))
    print("buttons", pg.evaluate("() => [...document.querySelectorAll('.classic-canvas-pilot-hotspots button')].map(b=>({cls:b.className,tab:b.tabIndex,disabled:b.disabled,rect:b.getBoundingClientRect().toJSON(),pe:getComputedStyle(b).pointerEvents,disp:getComputedStyle(b).display,vis:getComputedStyle(b).visibility}))"))
    pg.locator('.classic-canvas-pilot-tab-today').focus()
    pg.wait_for_timeout(100)
    print("after focus", pg.evaluate("() => ({tag:document.activeElement?.tagName,cls:document.activeElement?.className})"))
    pg.keyboard.press("Tab")
    pg.wait_for_timeout(150)
    print("after Tab", pg.evaluate("() => ({tag:document.activeElement?.tagName,cls:document.activeElement?.className,id:document.activeElement?.id,text:(document.activeElement?.textContent||'').slice(0,20)})"))
    # list tabbable order via keyboard tab 8 times
    seq = [pg.evaluate("() => ({tag:document.activeElement?.tagName,cls:document.activeElement?.className,id:document.activeElement?.id,tab:document.activeElement?.getAttribute?.('data-tab2')||null})")]
    for _ in range(8):
        pg.keyboard.press("Shift+Tab")
        pg.wait_for_timeout(80)
        seq.append(pg.evaluate("() => ({tag:document.activeElement?.tagName,cls:document.activeElement?.className,id:document.activeElement?.id,tab:document.activeElement?.getAttribute?.('data-tab2')||null})"))
    print("shift-tab seq", json.dumps(seq, ensure_ascii=False))
    b.close()
