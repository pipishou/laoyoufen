# -*- coding: utf-8 -*-
import json
from playwright.sync_api import sync_playwright
JS="""() => {
  const f=document.querySelector('#hud > #float'); if(!f) return null;
  const out=[];
  for (const sel of ['.t2[data-subs]','.t2[data-econ]']) {
    const el=f.querySelector(sel); const c=getComputedStyle(el); const r=el.getBoundingClientRect();
    out.push({sel, fs:c.fontSize, lh:c.lineHeight, w:+r.width.toFixed(1), h:+r.height.toFixed(1), sw:el.scrollWidth, cw:el.clientWidth, text:el.textContent});
  }
  return {float:f.getBoundingClientRect().toJSON(), t2:out};
}"""
with sync_playwright() as pw:
 b=pw.chromium.launch(headless=True); ctx=b.new_context(viewport={'width':1440,'height':900}); p=ctx.new_page(); p.goto('http://localhost:4281/?mode=classic&seed=11',wait_until='load',timeout=30000); p.wait_for_selector('.sitecard',timeout=20000); p.locator('[data-site="alley"]').click(); p.wait_for_selector('[data-chips] .chip',timeout=8000); p.locator('[data-chips] .chip').first.click(); p.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}",timeout=15000); p.locator('[data-open]').click(); p.wait_for_function("()=>!document.querySelector('.sitecard')",timeout=15000); p.wait_for_timeout(1200)
 print(json.dumps(p.evaluate(JS),ensure_ascii=False,indent=1))
 # try font size candidates and white-space nowrap
 res=p.evaluate("""() => { const f=document.querySelector('#hud > #float'); const els=[...f.querySelectorAll('.t2')]; const out=[]; for (const fs of [13.5,13,12.5,12,11.5,11,10.5]) { for(const el of els){ el.style.fontSize=fs+'px'; el.style.whiteSpace='nowrap'; } out.push({fs, rows: els.map(el=>({sw:el.scrollWidth,cw:el.clientWidth,h:+el.getBoundingClientRect().height.toFixed(1)}))}); } els.forEach(el=>{el.style.fontSize='';el.style.whiteSpace=''}); return out; }""")
 print('fit',json.dumps(res,ensure_ascii=False))
 b.close()
