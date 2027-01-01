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
      const g=pane.querySelector('.guide-coach'); const gt=g?.querySelector('.gc-text');
      const sig=pane.querySelector('[data-signature]'); const sl=pane.querySelector('label.sl:has(input[data-price])'); const sb=pane.querySelector('.scorebig');
      const R=e=>{if(!e)return null;const r=e.getBoundingClientRect();const c=getComputedStyle(e);return {x:+r.x.toFixed(2),y:+r.y.toFixed(2),w:+r.width.toFixed(2),h:+r.height.toFixed(2),tw:c.textWrap,lh:c.lineHeight,ff:c.fontFamily,fs:c.fontSize}};
      return {coachAttr:g?{inPane:g.getAttribute('data-guide-in-pane'),hidden:g.hidden,cls:g.className,outer:g.outerHTML.slice(0,160)}:null, coach:R(g), gcText:R(gt), sig:R(sig), sl:R(sl), sb:R(sb)};
    }"""
    print("base", json.dumps(pg.evaluate(js), ensure_ascii=False, indent=1))
    for label,css in [
      ("wrap-all",".guide-goal .gg-text,.guide-coach .gc-text{text-wrap:wrap !important;}"),
      ("revert-pad","@media (orientation:portrait) and (max-width:640px){ html[data-classic-skin='v5'] #hud .guide-goal{padding:7px 9px 8px;box-shadow:4px 4px 0 #352224;} html[data-classic-skin='v5'] #hud .guide-goal .gg-row{gap:8px;} html[data-classic-skin='v5'] #hud .guide-goal .gg-bar{margin-top:6px;height:6px;} html[data-classic-skin='v5'] #hud .guide-coach{padding:7px 9px 8px;box-shadow:4px 4px 0 #352224;} html[data-classic-skin='v5'] #hud .guide-coach .gc-text{line-height:30.1056px;} html[data-classic-skin='v5'] #hud .guide-coach .gc-foot{gap:6px;margin-top:6px;} }"),
      ("revert-ledger","html[data-classic-skin='v5'] #hud .modal .pane[data-pane='ledger']{word-break:normal !important;overflow-wrap:normal !important;}"),
    ]:
        pg.add_style_tag(content=css); pg.wait_for_timeout(200)
        print(label, json.dumps(pg.evaluate(js), ensure_ascii=False))
    b.close()
