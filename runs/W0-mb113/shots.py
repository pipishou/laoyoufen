# -*- coding: utf-8 -*-
from pathlib import Path
from playwright.sync_api import sync_playwright
OUT=Path('runs/W0-mb113/before'); OUT.mkdir(parents=True,exist_ok=True)
BASE='http://localhost:4281/'
def prep(pg):
    pg.goto(BASE+'?mode=classic&seed=11',wait_until='load',timeout=30000)
    pg.wait_for_selector('.sitecard',timeout=25000); pg.wait_for_timeout(300); pg.screenshot(path=str(OUT/'prep-select.png'))
    pg.locator('[data-site="alley"]').click(); pg.wait_for_selector('[data-chips] .chip',timeout=8000); pg.locator('[data-chips] .chip').first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}",timeout=15000)
def open_shop(pg):
    pg.locator('[data-open]').click(); pg.wait_for_function("()=>!document.querySelector('.sitecard')",timeout=15000); pg.wait_for_selector('#game canvas',state='attached',timeout=20000); pg.wait_for_timeout(900)
with sync_playwright() as pw:
    b=pw.chromium.launch(headless=True)
    for name,vp,mob in [('desktop',{'width':1440,'height':900},False),('portrait',{'width':390,'height':844},True)]:
        ctx=b.new_context(viewport=vp,is_mobile=mob,has_touch=mob,device_scale_factor=2 if mob else 1); pg=ctx.new_page()
        prep(pg); open_shop(pg)
        # 保留引导卡（首局开门瞬间）→ 截 open；再关掉引导以截 clean
        if name=='portrait':
            pg.locator('.guide-coach [data-guide-hide]').click(); pg.wait_for_timeout(300); pg.screenshot(path=str(OUT/f'{name}-clean.png'))
        else:
            pg.screenshot(path=str(OUT/f'{name}-guide.png'))
            pg.locator('.guide-coach [data-guide-hide]').click(); pg.wait_for_timeout(300); pg.screenshot(path=str(OUT/f'{name}-clean.png'))
        pg.locator('#bottombar [data-tab="recipe"]').click(); pg.wait_for_selector('#hud .modal .modalbox',state='visible',timeout=12000); pg.wait_for_timeout(650); pg.screenshot(path=str(OUT/f'{name}-recipe.png'))
        if name=='portrait':
            pg.locator('#hud .modal:not([hidden]) [data-tab2="ledger"]').click(); pg.wait_for_timeout(500); pg.screenshot(path=str(OUT/f'{name}-ledger.png'))
        else:
            pg.locator('#hud .modal:not([hidden]) [data-tab2="ledger"]').click(); pg.wait_for_timeout(500); pg.screenshot(path=str(OUT/f'{name}-ledger.png'))
            pg.locator('#hud .modal:not([hidden]) [data-tab2="collection"]').click(); pg.wait_for_timeout(500); pg.screenshot(path=str(OUT/f'{name}-collection.png'))
        ctx.close()
    b.close()
print('done')
