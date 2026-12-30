# -*- coding: utf-8 -*-
import io, sys, json
from playwright.sync_api import sync_playwright
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
BASE = "http://localhost:4275"
with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width": 1440, "height": 900})
    pg = ctx.new_page()
    pg.goto(BASE + "/?mode=classic&seed=11", wait_until="load")
    pg.wait_for_selector(".sitecard")
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip")
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}")
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')")
    pg.wait_for_timeout(900)
    pg.evaluate("""() => { const b=document.querySelector('#hud [data-guide-skip]')||document.querySelector('#hud [data-guide-hide]'); if(b) b.click(); }""")
    pg.wait_for_timeout(250)
    pg.locator('#bottombar [data-tab="recipe"]').click()
    pg.wait_for_selector("#hud .modal .modalbox", state="visible")
    pg.wait_for_timeout(500)
    out = {}
    for pane in ["shop", "perk"]:
        pg.locator(f'.modalhd [data-tab2="{pane}"]').click()
        pg.wait_for_timeout(450)
        out[pane] = pg.evaluate("""(pane) => {
          const root = document.querySelector('#hud .modal .pane[data-pane="' + pane + '"]');
          const m = {};
          for (const el of root.querySelectorAll('.ptree .pc')) {
            const cs = getComputedStyle(el);
            const key = '[' + el.className + '] border=' + cs.borderTopWidth + ' ' + cs.borderTopStyle + ' ' + cs.borderTopColor + ' bg=' + cs.backgroundColor + ' color=' + cs.color + ' op=' + cs.opacity + ' shadow=' + cs.boxShadow + ' outline=' + cs.outlineWidth + ' ' + cs.outlineStyle + ' ' + cs.outlineColor;
            m[key] = (m[key] || 0) + 1;
          }
          return m;
        }""", pane)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    b.close()
