# -*- coding: utf-8 -*-
import json
from playwright.sync_api import sync_playwright
BASE = "http://localhost:4280"
with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.goto(f"{BASE}/?mode=classic&seed=11", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(1200)
    data = pg.evaluate("""() => {
      const tb = document.querySelector('#topbar');
      const r0 = tb.getBoundingClientRect();
      const cs = getComputedStyle(tb);
      const kids = [...tb.children].map(el => {
        const r = el.getBoundingClientRect(); const c = getComputedStyle(el);
        return {id: el.id || null, cls: el.className, tag: el.tagName,
          text: (el.innerText||'').replace(/\\s+/g,' ').trim().slice(0,40),
          x:+r.x.toFixed(1), y:+r.y.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1),
          sw: el.scrollWidth, cw: el.clientWidth, disp:c.display, fs:c.fontSize, lh:c.lineHeight,
          ws:c.whiteSpace, flex:c.flex, gap:c.gap, pad:c.padding};
      });
      const stats = [...tb.querySelectorAll('.stat')].map(el => {
        const r = el.getBoundingClientRect(); const c = getComputedStyle(el);
        const right = el.getBoundingClientRect().right;
        return {text:(el.innerText||'').replace(/\\s+/g,' ').trim().slice(0,40), x:+r.x.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1), sw:el.scrollWidth, cw:el.clientWidth, fs:c.fontSize, lh:c.lineHeight, ws:c.whiteSpace, flex:c.flex, minw:c.minWidth, maxw:c.maxWidth, pad:c.padding, gap:c.gap, bg:c.backgroundColor};
      });
      return {tb:{x:+r0.x.toFixed(1),w:+r0.width.toFixed(1),h:+r0.height.toFixed(1),sw:tb.scrollWidth,cw:tb.clientWidth,display:cs.display,gap:cs.gap,pad:cs.padding,fs:cs.fontSize,flexWrap:cs.flexWrap,overflow:cs.overflow,tight:tb.hasAttribute('data-tight')},kids,stats};
    }""")
    print(json.dumps(data, ensure_ascii=False, indent=1))
    b.close()
