import json
from playwright.sync_api import sync_playwright
BASE="http://127.0.0.1:4270"
with sync_playwright() as pw:
    b=pw.chromium.launch(headless=True)
    ctx=b.new_context(viewport={"width":844,"height":390},is_mobile=True,has_touch=True)
    pg=ctx.new_page(); errs=[]; pg.on("pageerror",lambda e: errs.append(str(e)))
    pg.goto(BASE+"/?mode=classic&seed=11",wait_until="load",timeout=30000)
    pg.wait_for_selector(".sitecard",timeout=25000); pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip",timeout=8000); pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}",timeout=15000); pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')",timeout=15000); pg.wait_for_timeout(700)
    def snap():
        return pg.evaluate("""()=>{const tr=document.querySelector('[data-today-open]');const dock=document.querySelector('#phone-dock');const r=tr?tr.getBoundingClientRect():null;return {mode:dock?.dataset.mode,collapsed:document.body.classList.contains('dock-collapsed'),trigger:r?{x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),display:getComputedStyle(tr).display,parent:tr.closest('.pd-row')?.className||tr.parentElement?.id}:null,dockH:dock?dock.getBoundingClientRect().height:0,todayInDock:!!document.querySelector('#phone-dock [data-today-open]')};}""")
    print("initial",json.dumps(snap(),ensure_ascii=False))
    pg.locator("[data-dock-toggle]").click(); pg.wait_for_timeout(300)
    print("expanded",json.dumps(snap(),ensure_ascii=False))
    tg=pg.locator('#phone-dock [data-today-open]')
    print("count",tg.count(),"vis",tg.first.is_visible() if tg.count() else None)
    if tg.count() and tg.first.is_visible():
        tg.first.click(); pg.wait_for_timeout(300)
        print("overlay",pg.evaluate("()=>{const o=document.querySelector('.todaycards-overlay');return o?{hidden:o.hidden,display:getComputedStyle(o).display,text:(o.querySelector('.todaycards-dialog')?.innerText||'').slice(0,120),close:(()=>{const c=o.querySelector('.todaycards-close');const r=c.getBoundingClientRect();return {w:r.width,h:r.height}})()}:null}"))
        pg.screenshot(path="runs/W0-mb106/inspect-landscape-dock-today.png")
        pg.locator('.todaycards-close').click(); pg.wait_for_timeout(250)
    print("errors",errs)
    b.close()
