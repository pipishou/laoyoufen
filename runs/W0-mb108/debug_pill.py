# -*- coding: utf-8 -*-
import json
from playwright.sync_api import sync_playwright


def run(b, use_ctx, tag):
    if use_ctx:
        ctx = b.new_context(viewport={"width": 1440, "height": 900})
        pg = ctx.new_page()
    else:
        ctx = None
        pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.goto("http://localhost:4276/?mode=classic&seed=11", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    rows = []
    for t in range(8):
        pg.wait_for_timeout(300)
        rows.append(pg.evaluate("""() => {
          const e=document.querySelector('#topbar [data-openpill]'); const r=e.getBoundingClientRect(); const c=getComputedStyle(e); const tb=document.querySelector('#topbar');
          return {t:Math.round(performance.now()),w:+r.width.toFixed(1),h:+r.height.toFixed(1),x:+r.x.toFixed(1),ws:c.whiteSpace,fs:c.fontSize,letter:c.letterSpacing,tight:tb.getAttribute('data-tight'),sw:tb.scrollWidth,docSW:document.documentElement.scrollWidth};
        }"""))
    pg.screenshot(path=f"runs/W0-mb108/debug-pill-{tag}.png")
    print(tag, json.dumps(rows, ensure_ascii=False))
    if ctx:
        ctx.close()
    else:
        pg.close()


with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    run(b, True, "ctx")
    run(b, False, "page")
    b.close()
