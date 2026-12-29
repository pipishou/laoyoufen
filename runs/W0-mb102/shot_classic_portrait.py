# -*- coding: utf-8 -*-
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent
BASE = "http://localhost:4266"

def enter(pg):
    pg.goto(BASE + "/?mode=classic&seed=11", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(900)
    btn = pg.locator("[data-openpill]")
    if btn.count() and not btn.is_disabled():
        btn.click()
        pg.wait_for_timeout(1600)

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    enter(pg)
    pg.screenshot(path=str(OUT / "current-portrait-open-390.png"))
    info = pg.evaluate("""() => {
      const out={vw:innerWidth,vh:innerHeight,sw:document.documentElement.scrollWidth,sh:document.documentElement.scrollHeight,stage:document.querySelector('#stage')?.getBoundingClientRect().toJSON(), skin:document.documentElement.dataset.classicSkin, stageAttr:document.documentElement.dataset.stage};
      const R=(s)=>{const e=document.querySelector(s); if(!e)return null; const r=e.getBoundingClientRect(), cs=getComputedStyle(e); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),display:cs.display,fs:cs.fontSize,ov:cs.overflow};};
      for(const s of ['#topbar','#left','#cook','#float','#right','#tray','#bottombar','#phone-dock','.modal','#datahud']) out[s]=R(s);
      out.dockMode=document.querySelector('#phone-dock')?.dataset.mode||null;
      out.dockText=document.querySelector('#phone-dock')?.innerText.slice(0,200)||null;
      out.topText=document.querySelector('#topbar')?.innerText.slice(0,200)||null;
      return out;
    }""")
    print(json.dumps(info, ensure_ascii=False, indent=1))
    print("ERRORS", json.dumps(errs, ensure_ascii=False))
    ctx.close(); b.close()
