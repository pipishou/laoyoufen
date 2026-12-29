# -*- coding: utf-8 -*-
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent
BASE = "http://localhost:4266"


def enter(pg, mode="classic"):
    pg.goto(f"{BASE}/?mode={mode}&seed=11", wait_until="load", timeout=30000)
    if mode == "classic":
        pg.wait_for_selector(".sitecard", timeout=25000)
        pg.locator('[data-site="alley"]').click()
        pg.wait_for_selector("[data-chips] .chip", timeout=8000)
        pg.locator("[data-chips] .chip").first.click()
        pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
        pg.locator("[data-open]").click()
        pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
        pg.wait_for_timeout(800)


with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    enter(pg)
    pg.locator('[data-openpill]').click()
    pg.wait_for_timeout(900)
    snap = pg.evaluate("""() => {
      const cs=(s)=>{const e=document.querySelector(s); if(!e) return null; const c=getComputedStyle(e), r=e.getBoundingClientRect(); return {bg:c.backgroundColor,color:c.color,border:c.borderTopWidth+' '+c.borderTopStyle+' '+c.borderTopColor,shadow:c.boxShadow,w:+r.width.toFixed(1),h:+r.height.toFixed(1),display:c.display};};
      const tabs=[...document.querySelectorAll('#hud .modal .mtabs button')];
      return {skin:document.documentElement.dataset.classicSkin, stage:(()=>{const r=document.querySelector('#stage').getBoundingClientRect();return {w:+r.width.toFixed(1),h:+r.height.toFixed(1)}})(), cstep:cs('#hud > #cook .cookstage .cstep'), chip:cs('#hud > #tray .chips .chip'), pill:cs('#topbar button.pill.live'), tabCount:tabs.length};
    }""")
    print("BASE", json.dumps(snap, ensure_ascii=False))
    pg.screenshot(path=str(OUT / "after-integrated-390.png"))
    # open recipe modal
    pg.locator('#bottombar [data-tab="recipe"]').click()
    pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=10000)
    pg.wait_for_timeout(500)
    tabs = pg.evaluate("""() => {
      const m=[...document.querySelectorAll('#hud .modal')].find(e=>!e.hidden&&e.querySelector('.modalbox'));
      const t=[...m.querySelectorAll('.mtabs button')];
      const tb=m.querySelector('.mtabs').getBoundingClientRect();
      return t.map(b=>{const r=b.getBoundingClientRect(), c=getComputedStyle(b); return {txt:b.innerText.trim(), x:+r.x.toFixed(1), right:+r.right.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1), rightEdge:+tb.right.toFixed(1), fs:c.fontSize, fsPx:+(parseFloat(c.fontSize)*(390/1024)?0:parseFloat(c.fontSize)).toFixed(1)};});
    }""")
    print("TABS", json.dumps(tabs, ensure_ascii=False, indent=1))
    pg.screenshot(path=str(OUT / "after-integrated-recipe-390.png"))
    # collection P1 / P2 baseline (not fixed yet)
    pg.locator('.modalhd [data-tab2="collection"]').click()
    pg.wait_for_timeout(500)
    col = pg.evaluate("""() => {
      const pane=[...document.querySelectorAll('#hud .modal .pane')].find(e=>!e.hidden&&e.dataset.pane==='collection');
      const mb=pane.closest('.modalbody').getBoundingClientRect();
      const tr=pane.querySelector('.trow2'), tw=pane.querySelector('.trow2 .twhat');
      const sum=pane.querySelector('.mpage summary');
      const r=(e)=>e?{x:+e.getBoundingClientRect().x.toFixed(1),right:+e.getBoundingClientRect().right.toFixed(1),w:+e.getBoundingClientRect().width.toFixed(1),h:+e.getBoundingClientRect().height.toFixed(1)}:null;
      return {mb:r(pane.closest('.modalbody')), row:r(tr), what:r(tw), whatStyle:tw?{ws:getComputedStyle(tw).whiteSpace,fs:getComputedStyle(tw).fontSize}:null, sum:r(sum), sumFont:sum?getComputedStyle(sum).fontSize:null, bodySW:pane.closest('.modalbody').scrollWidth, bodyCW:pane.closest('.modalbody').clientWidth};
    }""")
    print("COLLECTION", json.dumps(col, ensure_ascii=False))
    print("ERRORS", errs)
    b.close()
