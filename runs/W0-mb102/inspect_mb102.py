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


SNAP = """() => {
  const out = {};
  const vis = e => { const r=e.getBoundingClientRect(), c=getComputedStyle(e); return r.width>0 && r.height>0 && c.display!=='none' && c.visibility!=='hidden'; };
  const sels = ['.report','.report .rt','.report .rline.strong','.report .widebtn','.lrow','.lsi','.cchip','.cchip.on','.tcard','.tcard.on','.mmap .mcell','.mmap .mcell.here','.nghd','.mpage .mread','.tgname','.widebtn','.crewbox','.rallybox','.pickbtn','.dpick.on','.lmeta[style*="color"]','.lbtns button','.lbtns button.on','.lbtns button.danger','.beatmeter .bzone','.beatmeter .bcore','.beatbtn.off'];
  for (const s of sels) {
    const els = [...document.querySelectorAll('#hud .modal .pane ' + s)].filter(vis);
    out[s] = els.slice(0,4).map(e => { const c=getComputedStyle(e), r=e.getBoundingClientRect(); return {text:(e.innerText||'').replace(/\\s+/g,' ').trim().slice(0,40), bg:c.backgroundColor, color:c.color, border:c.borderTopWidth+' '+c.borderTopStyle+' '+c.borderTopColor, shadow:c.boxShadow, w:+r.width.toFixed(1), h:+r.height.toFixed(1)}; });
  }
  out.pane = [...document.querySelectorAll('#hud .modal .pane')].filter(vis).map(e=>e.dataset.pane);
  out.subtabs = [...document.querySelectorAll('#hud .modal .pane button')].filter(vis).map(b=>({t:(b.innerText||'').trim().slice(0,12), a:b.getAttribute('data-rsub')||b.getAttribute('data-sub')||b.getAttribute('data-catt')||b.getAttribute('data-tab')||b.getAttribute('data-econ')||''})).filter(x=>x.a);
  return out;
}"""

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    pg = b.new_page(viewport={"width":1440,"height":900})
    enter(pg)
    pg.locator('#bottombar [data-tab="recipe"]').click()
    pg.wait_for_selector("#hud .modal .modalbox", timeout=10000)
    for tab in ["recipe","staff","shop","perk","contest","collection","ledger"]:
        if tab != "recipe":
            pg.locator(f'.modalhd [data-tab2="{tab}"]').click()
            pg.wait_for_timeout(450)
        s = pg.evaluate(SNAP)
        print("TAB", tab, json.dumps(s, ensure_ascii=False))
    print("TAB2", pg.locator('.modalhd [data-tab2]').all_inner_texts())
    # click some sub buttons in each pane just to see what changes? skip
    b.close()
