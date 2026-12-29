# -*- coding: utf-8 -*-
import json
from playwright.sync_api import sync_playwright

BASE = "http://localhost:4267/"


def enter(pg):
    pg.goto(BASE + "?mode=classic&seed=11", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(650)


SNAP = """() => {
  const vis=(e)=>{const r=e.getBoundingClientRect(),c=getComputedStyle(e);return r.width>0&&r.height>0&&c.display!=='none'&&c.visibility!=='hidden';};
  const mod=Array.from(document.querySelectorAll('#hud .prefmodal, #hud .modal')).find(e=>!e.hidden&&vis(e)&&(e.classList.contains('prefmodal')||e.querySelector('.prefbox')));
  if(!mod) return {open:false};
  const box=mod.querySelector('.prefbox');
  const one=(sel)=>{const e=mod.querySelector(sel); if(!e) return null; const c=getComputedStyle(e),r=e.getBoundingClientRect(); return {bg:c.backgroundColor,color:c.color,border:c.borderTopWidth+' '+c.borderTopStyle+' '+c.borderTopColor,shadow:c.boxShadow,fs:c.fontSize,w:+r.width.toFixed(1),h:+r.height.toFixed(1),text:(e.innerText||'').replace(/\\s+/g,' ').trim().slice(0,36)};};
  return {open:true, cls:mod.className, box:one('.prefbox'), hd:one('.prefhd'), row:one('.prefrow'), val:one('.prefval'), help:one('.prefhelp'), reset:one('.prefreset'),
    close:one('.prefclose'), btn:one('.prefbox button'), counts:{row:mod.querySelectorAll('.prefrow').length,btn:mod.querySelectorAll('button').length}, sw:box?.scrollWidth,cw:box?.clientWidth};
}"""

with sync_playwright() as pw:
    br = pw.chromium.launch(headless=True)
    pg = br.new_page(viewport={"width": 1440, "height": 900})
    enter(pg)
    # locate settings entry
    cand = pg.locator('#topbar [data-prefs], #topbar [data-pref]')
    print("cand count", cand.count())
    if cand.count() == 0:
        cand = pg.locator('[data-prefs], [data-pref]')
        print("global cand count", cand.count())
    print("cand0", cand.first.get_attribute("class"), cand.first.inner_text()[:20] if cand.count() else "")
    cand.first.click()
    pg.wait_for_timeout(500)
    out = pg.evaluate(SNAP)
    pg.screenshot(path="runs/W0-mb103/current-prefs-1440.png")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    br.close()
