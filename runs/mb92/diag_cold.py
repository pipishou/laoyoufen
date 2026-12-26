import sys
sys.path.insert(0, 'tools/gate')
import mb92_probe as m
from playwright.sync_api import sync_playwright
URL='http://127.0.0.1:4249/'
with sync_playwright() as pw:
    br,page,errs,cerr=m.open_page(pw,URL,block_gesture=True)
    print('goto',m.snap(page)['contexts'],m.snap(page)['state'])
    page.evaluate("()=>{window.__hits=[];window.addEventListener('pointerdown',e=>window.__hits.push('pd'),true);window.addEventListener('keydown',e=>window.__hits.push('kd'),true);}")
    for sel in ['.sitecard[data-site=\"alley\"]','[data-chips] .chip','[data-open]','[data-flow-cta=\"to-cards\"]','button[data-card-id]']:
        page.locator(sel).first.wait_for(state='visible',timeout=12000)
        page.locator(sel).first.click(timeout=8000)
        print(sel, 'hits', page.evaluate('()=>window.__hits'), 'ctx',m.snap(page)['contexts'],'state',m.snap(page)['state'],'act',page.locator('[data-flow=\"daily\"]').get_attribute('data-act') if page.locator('[data-flow=\"daily\"]').count() else 'none')
        if sel=='[data-chips] .chip': page.wait_for_timeout(100)
    br.close()
