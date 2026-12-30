import json
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b=pw.chromium.launch(headless=True); ctx=b.new_context(viewport={"width":844,"height":390},is_mobile=True,has_touch=True); pg=ctx.new_page()
    pg.goto("http://127.0.0.1:4270/?mode=classic&seed=11",wait_until="load",timeout=30000)
    pg.wait_for_selector(".sitecard",timeout=25000); pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip",timeout=8000); pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}",timeout=15000); pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')",timeout=15000); pg.wait_for_timeout(700)
    def s():
        return pg.evaluate("""()=>{const tr=document.querySelector('#phone-dock [data-today-open]');const r=tr?.getBoundingClientRect();return {path:(()=>{let a=[];let e=tr;while(e&&a.length<5){a.push(e.tagName+(e.id?'#'+e.id:'')+(e.className&&typeof e.className==='string'?'.'+e.className.split(' ').join('.'):''));e=e.parentElement;}return a;})(),rect:r?{x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1)}:null,collapsed:document.body.classList.contains('dock-collapsed'),dockH:document.querySelector('#phone-dock').getBoundingClientRect().height};}""")
    print("init",json.dumps(s(),ensure_ascii=False))
    pg.locator("[data-dock-toggle]").click(); pg.wait_for_timeout(350)
    print("exp",json.dumps(s(),ensure_ascii=False))
    pg.locator('#phone-dock [data-today-open]').click(); pg.wait_for_timeout(300)
    print("overlay",json.dumps(pg.evaluate("()=>{const o=document.querySelector('.todaycards-overlay');const d=o?.querySelector('.todaycards-dialog');const r=d?.getBoundingClientRect();return o?{hidden:o.hidden,text:(d?.innerText||'').replace(/\\s+/g,' ').slice(0,160),d:r?{x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1)}:null}:null}"),ensure_ascii=False))
    pg.screenshot(path="runs/W0-mb106/inspect-landscape-dock-today.png")
    b.close()
