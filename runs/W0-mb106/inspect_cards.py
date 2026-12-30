import json
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b=pw.chromium.launch(headless=True); pg=b.new_context(viewport={"width":1440,"height":900}).new_page()
    pg.goto("http://127.0.0.1:4270/?mode=classic&seed=11",wait_until="load",timeout=30000)
    pg.wait_for_selector(".sitecard",timeout=25000); pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip",timeout=8000); pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}",timeout=15000); pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')",timeout=15000); pg.wait_for_timeout(700)
    pg.locator('[data-openpill]').click(); pg.wait_for_function("()=>window.__laoyou.state.phase==='open'",timeout=10000); pg.wait_for_timeout(500)
    pg.locator('#todaycards [data-today-open]').click(); pg.wait_for_timeout(300)
    print(json.dumps(pg.evaluate("""()=>{const o=document.querySelector('.todaycards-overlay'),d=o.querySelector('.todaycards-dialog');return {phase:window.__laoyou.state.phase,day:window.__laoyou.state.day,title:d.querySelector('.todaycards-title')?.innerText,notice:d.querySelector('.todaycards-notice')?.innerText,cards:[...o.querySelectorAll('.todaycards-card')].map(c=>({id:c.dataset.cardId,avail:c.dataset.available,html:c.innerText.replace(/\\s+/g,' '),btns:c.querySelectorAll('button').length})),btns:o.querySelectorAll('button').length,buttons:[...o.querySelectorAll('button')].map(x=>({cl:x.className,txt:x.innerText})),overlay:d.querySelector('.todaycards-body').scrollWidth+'/'+d.querySelector('.todaycards-body').clientWidth};}"""),ensure_ascii=False,indent=1))
    pg.screenshot(path="runs/W0-mb106/inspect-desktop-open-cards.png")
    b.close()
