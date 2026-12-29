# -*- coding: utf-8 -*-
import json
from playwright.sync_api import sync_playwright
BASE="http://localhost:4266"
def enter(pg):
    pg.goto(BASE+"/?mode=classic&seed=11", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(900)
    btn=pg.locator("[data-openpill]")
    if btn.count() and not btn.is_disabled():
        try: btn.first.click(timeout=3000); pg.wait_for_timeout(1500)
        except Exception: pass
with sync_playwright() as pw:
    b=pw.chromium.launch(headless=True)
    ctx=b.new_context(viewport={"width":390,"height":844}, device_scale_factor=1, is_mobile=True, has_touch=True)
    pg=ctx.new_page()
    enter(pg)
    for tab in ["recipe","staff","shop","contest","collection"]:
        pg.locator(f'#bottombar [data-tab="{tab}"]').first.click(timeout=8000)
        pg.wait_for_timeout(600)
        r=pg.evaluate("""() => {
          const m=document.querySelector('#hud .modal:not([hidden])');
          const panes=[...m.querySelectorAll('.pane')].map(p=>({pane:p.dataset.pane, hidden:p.hasAttribute('hidden'), display:getComputedStyle(p).display, lbtns:p.querySelectorAll('.lbtns button').length, buttons:p.querySelectorAll('button').length}));
          const active=m.querySelector('.pane:not([hidden])');
          const acts=[...m.querySelectorAll('.lbtns button')].map(b=>({act:b.getAttribute('data-act')||'', text:(b.innerText||'').trim().slice(0,10), w:+b.getBoundingClientRect().width.toFixed(1), h:+b.getBoundingClientRect().height.toFixed(1), pane:b.closest('.pane')?.dataset.pane||''})).slice(0,12);
          return {panes, active:active?active.dataset.pane:null, acts, mtab:[...m.querySelectorAll('.mtabs button')].map(x=>x.innerText.trim())};
        }""")
        print(tab, json.dumps(r, ensure_ascii=False))
        if tab=="collection":
            # test click
            r2=pg.evaluate("""() => {
              const p=document.querySelector('#hud .modal:not([hidden]) .pane[data-pane="collection"]');
              const d=[...p.querySelectorAll('details.mpage')].find(x=>!x.hasAttribute('open'));
              const s=d.querySelector('summary');
              const before=p.querySelectorAll('details.mpage[open]').length;
              s.click();
              const now=d.hasAttribute('open');
              return {before, now, openCount:p.querySelectorAll('details.mpage[open]').length};
            }""")
            print('click immediate', r2)
            pg.wait_for_timeout(300)
            print('after 300ms', pg.evaluate("""()=>{const p=document.querySelector('#hud .modal:not([hidden]) .pane[data-pane="collection"]');return {open:p.querySelectorAll('details.mpage[open]').length, exists:!!p};}"""))
        pg.locator('#hud .modal:not([hidden]) .mclose').first.click()
        pg.wait_for_timeout(300)
    ctx.close(); b.close()
