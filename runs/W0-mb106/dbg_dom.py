import json
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b=pw.chromium.launch(headless=True); ctx=b.new_context(viewport={"width":844,"height":390},is_mobile=True,has_touch=True); pg=ctx.new_page()
    pg.goto("http://127.0.0.1:4270/?mode=classic&seed=11",wait_until="load",timeout=30000)
    pg.wait_for_selector(".sitecard",timeout=25000); pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip",timeout=8000); pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}",timeout=15000); pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')",timeout=15000); pg.wait_for_timeout(700)
    pg.locator("[data-dock-toggle]").click(); pg.wait_for_timeout(400)
    print(json.dumps(pg.evaluate("""()=>{const tr=document.querySelector('[data-today-open]');const d=document.querySelector('#phone-dock');return {all:document.querySelectorAll('[data-today-open]').length, path:(()=>{let a=[];let e=tr;while(e){a.push(e.tagName+(e.id?'#'+e.id:'')+(e.className&&typeof e.className==='string'?'.'+e.className.split(' ').join('.'):''));e=e.parentElement;}return a.slice(0,8);})(), html:tr.parentElement.parentElement.outerHTML.slice(0,600), dock:d?d.outerHTML.slice(0,900):null, rect:tr.getBoundingClientRect().toJSON()};}"""),ensure_ascii=False,indent=1))
    b.close()
