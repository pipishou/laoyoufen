# -*- coding: utf-8 -*-
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent
URL = "http://localhost:4261/?mode=classic&seed=11"

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    pg = b.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL, wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(700)
    def lr():
        return pg.evaluate("""() => { const R=(s)=>{const e=document.querySelector(s); if(!e) return null; const r=e.getBoundingClientRect(); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),disp:getComputedStyle(e).display};}; return {more:R('.morebtn'),left:R('#left'),float:R('#float'),cook:R('#cook'),right:R('#right'),tray:R('#tray'),pd:document.body.classList.contains('pd-more'),leftText:document.querySelector('#left')?.innerText.slice(0,90)};}""")
    before = lr()
    print("BEFORE", json.dumps(before, ensure_ascii=False))
    pg.locator(".morebtn").click()
    pg.wait_for_timeout(300)
    opened = lr()
    print("OPENED", json.dumps(opened, ensure_ascii=False))
    pg.screenshot(path=str(OUT / "drawer-open-1440.png"))
    pg.locator(".morebtn").click()
    pg.wait_for_timeout(300)
    closed = lr()
    print("CLOSED", json.dumps(closed, ensure_ascii=False))
    print("ERRORS", errs)
    b.close()
