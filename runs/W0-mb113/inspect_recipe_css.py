# -*- coding: utf-8 -*-
import json
from playwright.sync_api import sync_playwright
BASE="http://localhost:4281"
with sync_playwright() as pw:
    b=pw.chromium.launch(headless=True)
    ctx=b.new_context(viewport={"width":375,"height":667}, device_scale_factor=2)
    pg=ctx.new_page()
    pg.goto(BASE+"/?mode=classic&seed=11", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000); pg.wait_for_timeout(300)
    pg.locator('[data-site="alley"]').click(); pg.wait_for_timeout(300)
    pg.locator("[data-chips] .chip").first.click(); pg.wait_for_timeout(200)
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(800)
    pg.locator('#bottombar [data-tab="recipe"]').click()
    pg.wait_for_selector("#hud .modal:not([hidden]) .pane[data-pane='recipe']", state="visible", timeout=12000)
    pg.wait_for_timeout(400)
    js="""() => {
      const pane=document.querySelector("#hud .modal:not([hidden]) .pane[data-pane='recipe']");
      const list=[...pane.querySelectorAll('*')].filter(e=>/guide|gg-|gc-/.test(e.className||'')||e.matches('[class*="dprice"],.dcard'));
      const out=list.map(e=>{const r=e.getBoundingClientRect(),c=getComputedStyle(e);return {tag:e.tagName,cls:String(e.className),text:(e.innerText||'').slice(0,40),rect:{x:+r.x.toFixed(2),y:+r.y.toFixed(2),w:+r.width.toFixed(2),h:+r.height.toFixed(2)},disp:c.display,vis:c.visibility,lh:c.lineHeight,tw:c.textWrap,fs:c.fontSize,pad:c.padding,hidden:e.hidden}});
      const pr=pane.getBoundingClientRect();
      const prices=[...pane.querySelectorAll('.dprice')].map(e=>{const r=e.getBoundingClientRect();return {text:e.innerText, h:r.height, sw:e.scrollWidth,cw:e.clientWidth}});
      return {pane:{x:pr.x,y:pr.y,w:pr.width,h:pr.height}, prices, list:out};
    }"""
    print(json.dumps(pg.evaluate(js), ensure_ascii=False, indent=1)[:9000])
    for label,css in [("wrap-override",".guide-goal .gg-text,.guide-coach .gc-text{text-wrap:wrap !important;}")]:
        pg.add_style_tag(content=css); pg.wait_for_timeout(200)
        print(label, json.dumps(pg.evaluate(js), ensure_ascii=False)[:500])
    b.close()
