# -*- coding: utf-8 -*-
import json
from playwright.sync_api import sync_playwright

BASE = "http://localhost:4277"
with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2)
    pg = ctx.new_page()
    pg.goto(BASE + "/?mode=classic&seed=11&pixelFit=half", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(700)
    pg.locator("[data-openpill]").click()
    pg.wait_for_timeout(900)
    out = pg.evaluate("""() => {
      const box = s => { const e=document.querySelector(s); if(!e) return null; const r=e.getBoundingClientRect(), c=getComputedStyle(e); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),display:c.display,visibility:c.visibility,html:e.outerHTML.slice(0,160)}; };
      return {
        pixelFit: document.documentElement.dataset.pixelFit,
        halfBg: (()=>{const e=document.querySelector('#hud > .classic-v5-bg'); if(!e) return null; const c=getComputedStyle(e); return {objectFit:c.objectFit,imageRendering:c.imageRendering,width:c.width,inset:c.inset};})(),
        cookSlot: box('#cookmanual'),
        cookSlotTrigger: box('#cookmanual [data-cookmanual-open]'),
        dataBtn: box('[data-hud-data]'),
        allTriggers: [...document.querySelectorAll('[data-cookmanual-open]')].map(e=>{const r=e.getBoundingClientRect(),c=getComputedStyle(e); return {in:e.parentElement?.id||e.parentElement?.className,kind:e.getAttribute('data-cookmanual-open'),text:e.textContent.trim(),w:+r.width.toFixed(1),h:+r.height.toFixed(1),display:c.display,visibility:c.visibility,hidden:e.hidden};}),
      };
    }""")
    print("CLOSED", json.dumps(out, ensure_ascii=False))
    pg.locator("[data-hud-data]").click()
    pg.wait_for_timeout(500)
    out2 = pg.evaluate("""() => {
      const e=document.querySelector('#datahud [data-cookmanual-open]');
      if(!e) return {found:false};
      const r=e.getBoundingClientRect(), c=getComputedStyle(e);
      return {found:true, text:e.textContent.trim(), kind:e.getAttribute('data-cookmanual-open'), w:+r.width.toFixed(1), h:+r.height.toFixed(1), display:c.display, visibility:c.visibility, hidden:e.hidden};
    }""")
    print("DATAHUD", json.dumps(out2, ensure_ascii=False))
    if out2.get("found"):
        pg.locator('#datahud [data-cookmanual-open]').click()
        pg.wait_for_timeout(500)
        dlg = pg.evaluate("""() => {
          const o=document.querySelector('#cookmanual-dialog'); if(!o) return {found:false};
          const r=o.getBoundingClientRect(); const c=getComputedStyle(o);
          return {found:true, hidden: o.hidden || o.closest('[hidden]')!==null, w:+r.width.toFixed(1), h:+r.height.toFixed(1), bg:c.backgroundColor, border:c.borderTopWidth+' '+c.borderTopColor, text:o.innerText.slice(0,300), btnCount:o.querySelectorAll('[data-cook-manual]').length};
        }""")
        print("DIALOG", json.dumps(dlg, ensure_ascii=False))
    b.close()
