import json
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b=pw.chromium.launch(headless=True); pg=b.new_context(viewport={"width":1440,"height":900}).new_page()
    pg.goto("http://127.0.0.1:4270/?mode=classic&seed=11",wait_until="load",timeout=30000)
    pg.wait_for_selector(".sitecard",timeout=25000); pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip",timeout=8000); pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}",timeout=15000); pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')",timeout=15000); pg.wait_for_timeout(800)
    print(json.dumps(pg.evaluate("""()=>{const s=window.__laoyou.state;return {cash:s.cash,today:s.today,cap:s.cap,staff:s.staff?.length,day:s.day,month:s.month,year:s.year,phase:s.phase,monthRevenue:s.monthRevenue,monthTarget:s.monthTarget,gradeLevel:s.gradeLevel,reputation:s.reputation,topCash:document.querySelector('[data-cash]')?.innerText,topToday:document.querySelector('[data-today]')?.innerText,topCap:document.querySelector('[data-cap]')?.innerText,topStaff:document.querySelector('[data-staffn]')?.innerText,rev:document.querySelector('[data-rev]')?.innerText,target:document.querySelector('[data-target]')?.innerText,grade:document.querySelector('[data-grade]')?.innerText,topText:document.querySelector('#topbar')?.innerText.slice(0,300)};}"""),ensure_ascii=False,indent=1))
    b.close()
