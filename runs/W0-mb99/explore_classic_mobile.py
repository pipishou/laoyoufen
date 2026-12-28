# -*- coding: utf-8 -*-
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent
BASE = "http://localhost:4262"
SELS = ["#stage", "#hud", "#topbar", "#left", "#float", "#cook", "#right", "#tray", "#bottombar", "#float .t1", "#float .t2", "#float .tierrow", "#cook .cookstage", "#cook .cooknow", "#right .frenzy", "#tray .chips", "#tray .chip", "#topbar .morebtn", "[data-openpill]", "#cook .cook-btn", "#tray .pot"]

def snap(pg):
    return pg.evaluate("""(sels) => {
      const R=(s)=>{const e=document.querySelector(s); if(!e) return null; const r=e.getBoundingClientRect(), cs=getComputedStyle(e); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),display:cs.display,vis:cs.visibility,fs:cs.fontSize,ov:cs.overflow,pos:cs.position,pe:cs.pointerEvents,op:cs.opacity};};
      const out={vw:innerWidth,vh:innerHeight,sw:document.documentElement.scrollWidth,sh:document.documentElement.scrollHeight,stage:document.getElementById('stage')?.getBoundingClientRect().toJSON()};
      sels.forEach(s=>out[s]=R(s));
      out.chips=[...document.querySelectorAll('#tray .chip')].map(e=>{const r=e.getBoundingClientRect();return {t:e.innerText.trim().slice(0,8),x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1)}});
      out.bot=[...document.querySelectorAll('#bottombar button')].map(e=>{const r=e.getBoundingClientRect();return {t:e.innerText.trim().slice(0,8),x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1)}});
      out.tabs=[...document.querySelectorAll('#hud [data-tab]')].map(e=>({t:e.innerText.trim(),h:e.getBoundingClientRect().height}));
      out.errors=window.__laoyou?.errors||'';
      return out;
    }""", SELS)

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    pg.goto(BASE + "/?mode=classic&seed=11", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(900)
    pg.screenshot(path=str(OUT / "current-classic-land-prep-844.png"))
    print("PREP", json.dumps(snap(pg), ensure_ascii=False, indent=1))
    btn = pg.locator("[data-openpill]")
    print("openpill count", btn.count())
    if btn.count() and not btn.is_disabled():
        btn.click()
        pg.wait_for_timeout(900)
    print("OPEN", json.dumps(snap(pg), ensure_ascii=False, indent=1))
    pg.screenshot(path=str(OUT / "current-classic-land-open-844.png"))
    ctx.close(); b.close()
