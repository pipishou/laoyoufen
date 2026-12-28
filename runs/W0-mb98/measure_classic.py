# -*- coding: utf-8 -*-
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent
URL = "http://localhost:4261/?mode=classic&seed=11"

def rects(pg):
    return pg.evaluate("""() => {
      const out={};
      const R=(s)=>{const e=document.querySelector(s); if(!e) return null; const r=e.getBoundingClientRect(), cs=getComputedStyle(e); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),display:cs.display,visibility:cs.visibility,fs:cs.fontSize,overflow:cs.overflow};};
      ['#stage','#hud','#topbar','#left','#cook','#right','#float','#tray','#bottombar','#float .t1','#float .t2','#float .tierrow','#float .mktrow','#tray .chips','#tray .chip','.morebtn','#float .dishmore','#right .frenzy','#cook .cookstage','#cook .cooknow'].forEach(s=>out[s]=R(s));
      out.chipCount=document.querySelectorAll('#tray .chip').length;
      out.rightText=document.querySelector('#right')?.innerText.slice(0,200);
      out.floatText=document.querySelector('#float')?.innerText.slice(0,300);
      out.leftText=document.querySelector('#left')?.innerText.slice(0,200);
      return out;
    }""")

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    pg = b.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
    errs=[]
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL, wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(900)
    print("PREP", json.dumps(rects(pg), ensure_ascii=False, indent=1))
    pg.screenshot(path=str(OUT / "measure-prep-1440.png"))
    btn = pg.locator('[data-openpill]')
    if btn.count() and not btn.is_disabled():
        btn.click()
        pg.wait_for_timeout(1200)
        print("OPEN", json.dumps(rects(pg), ensure_ascii=False, indent=1))
        pg.screenshot(path=str(OUT / "measure-open-1440.png"))
    print("ERRORS", errs)
    b.close()
