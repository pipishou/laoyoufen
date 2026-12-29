# -*- coding: utf-8 -*-
"""MB102' portrait: modal screenshots + rect/overflow sampling (read-only on preview 4266)."""
import argparse, json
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

ap = argparse.ArgumentParser()
ap.add_argument("--css", default=None)
ap.add_argument("--w", type=int, default=390)
ap.add_argument("--h", type=int, default=844)
ap.add_argument("--tabs", default="recipe,staff,shop,perk,contest,collection,ledger")
ap.add_argument("--tag", default="before")
a = ap.parse_args()

JS = r"""() => {
  const q=(s)=>{const e=document.querySelector(s); if(!e) return null; const r=e.getBoundingClientRect(), cs=getComputedStyle(e); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),fs:cs.fontSize,color:cs.color,bg:cs.backgroundColor,border:cs.borderTopWidth+' '+cs.borderTopColor,shadow:cs.boxShadow,sw:e.scrollWidth,cw:e.clientWidth,sh:e.scrollHeight,ch:e.clientHeight,text:(e.innerText||'').replace(/\s+/g,' ').slice(0,40)};};
  const box=document.querySelector('#hud .modal:not([hidden]) .modalbox');
  const out={modal:q('#hud .modal:not([hidden])'), box:q('#hud .modal:not([hidden]) .modalbox'), hd:q('#hud .modal:not([hidden]) .modalhd'), close:q('#hud .modal:not([hidden]) .mclose'), tabs:[]};
  for(const b of document.querySelectorAll('#hud .modal:not([hidden]) .mtabs button')){const r=b.getBoundingClientRect(),cs=getComputedStyle(b); out.tabs.push({text:b.innerText,w:+r.width.toFixed(1),h:+r.height.toFixed(1),fs:cs.fontSize,color:cs.color,bg:cs.backgroundColor,on:b.classList.contains('on')});}
  const pane=document.querySelector('#hud .modal:not([hidden]) .pane');
  if(pane){ const cs=getComputedStyle(pane); out.pane={sw:pane.scrollWidth,cw:pane.clientWidth,sh:pane.scrollHeight,ch:pane.clientHeight,fs:cs.fontSize,color:cs.color,overflow:cs.overflow}; }
  const head=document.querySelector('#hud .modal:not([hidden]) .pane .sechd');
  if(head){ const cs=getComputedStyle(head); out.sechd={fs:cs.fontSize,color:cs.color,bg:cs.backgroundColor,pad:cs.padding}; }
  const pbtn=document.querySelector('#hud .modal:not([hidden]) .pane button');
  if(pbtn){ const cs=getComputedStyle(pbtn), r=pbtn.getBoundingClientRect(); out.firstBtn={text:pbtn.innerText.slice(0,20),w:+r.width.toFixed(1),h:+r.height.toFixed(1),fs:cs.fontSize,color:cs.color,bg:cs.backgroundColor}; }
  return out;
}"""

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width": a.w, "height": a.h}, device_scale_factor=1, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    enter(pg)
    if a.css:
        pg.add_style_tag(path=str(Path(a.css).resolve()))
        pg.wait_for_timeout(300)
    res = {}
    for tab in a.tabs.split(","):
        if tab == "perk":
            pg.locator('#bottombar [data-tab="recipe"]').click()
            pg.wait_for_timeout(500)
            mt = pg.locator('#hud .modal:not([hidden]) .mtabs button', has_text="手艺")
            if mt.count():
                mt.first.click(); pg.wait_for_timeout(400)
            else:
                res[tab] = {"skip": "no perk mtab"}
                pg.locator('#hud .modal:not([hidden]) .mclose').first.click(); pg.wait_for_timeout(300)
                continue
        else:
            pg.locator(f'#bottombar [data-tab="{tab}"]').click()
            pg.wait_for_timeout(600)
        res[tab] = pg.evaluate(JS)
        if tab in ("recipe", "perk"):
            pg.screenshot(path=str(OUT / f"portrait-{a.tag}-{tab}-{a.w}.png"))
        pg.locator('#hud .modal:not([hidden]) .mclose').first.click()
        pg.wait_for_timeout(300)
    print(json.dumps({"errors": errs, "view": [a.w, a.h], "tag": a.tag, "res": res}, ensure_ascii=False, indent=1))
    ctx.close(); b.close()
