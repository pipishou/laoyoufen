# -*- coding: utf-8 -*-
import json
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
BASE = "http://localhost:4265"

def enter(pg):
    pg.goto(BASE + "/?mode=classic&seed=11", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(700)
    b = pg.locator("[data-openpill]")
    if b.count() and not b.is_disabled():
        b.click(); pg.wait_for_timeout(900)

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    enter(pg)
    if pg.evaluate("()=>document.body.classList.contains('dock-collapsed')"):
        pg.locator("#phone-dock [data-dock-toggle]").click(); pg.wait_for_timeout(300)
    pg.locator('#phone-dock [data-tab="recipe"]').click()
    pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=10000)
    pg.wait_for_timeout(450)
    pg.screenshot(path=str(OUT / "mobile-recipe-844.png"))
    info = pg.evaluate("""() => {
      const vis=e=>!!e&&!e.hidden&&getComputedStyle(e).display!=='none'&&e.getBoundingClientRect().height>0;
      const m=[...document.querySelectorAll('#hud .modal')].find(e=>vis(e)&&e.querySelector('.modalbox'));
      const pane=[...m.querySelectorAll('.pane[data-pane]')].find(vis);
      const pr=pane.getBoundingClientRect();
      const bad=[...pane.querySelectorAll('*')].filter(e=>{const r=e.getBoundingClientRect(); return r.width>0 && (r.right>pr.right+1 || r.left<pr.left-1);}).slice(0,20).map(e=>{const r=e.getBoundingClientRect(); return {tag:e.tagName, cls:e.className?.toString().slice(0,80), x:+r.x.toFixed(1), right:+r.right.toFixed(1), w:+r.width.toFixed(1), sw:e.scrollWidth, cw:e.clientWidth};});
      return {pane:{x:pr.x, right:pr.right, w:pr.width, sw:pane.scrollWidth, cw:pane.clientWidth}, bad};
    }""")
    print(json.dumps(info, ensure_ascii=False, indent=1))
    b.close()
