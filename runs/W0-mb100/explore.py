# -*- coding: utf-8 -*-
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent
BASE = "http://localhost:4264"

def enter(pg, open_shop=True):
    pg.goto(BASE + "/?mode=classic&seed=11", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=20000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(700)
    if open_shop:
        b = pg.locator("[data-openpill]")
        if b.count() and not b.is_disabled():
            b.click()
            pg.wait_for_timeout(1200)

STYLE_JS = """(sel) => {
  const e = document.querySelector(sel);
  if (!e) return null;
  const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
  return {sel, x:+r.x.toFixed(1), y:+r.y.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1),
    display:cs.display, bg:cs.backgroundColor, color:cs.color, border:cs.border, shadow:cs.boxShadow,
    fs:cs.fontSize, text:(e.innerText||'').slice(0,120)};
}"""

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    errs = []
    # desktop classic
    ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
    enter(pg)
    print("DESKTOP shell", pg.evaluate("""() => ({skin:document.documentElement.dataset.classicSkin, stage:document.querySelector('#stage').getBoundingClientRect().toJSON(), dataBtn: (()=>{const e=document.querySelector('[data-hud-data]'); if(!e)return null; const r=e.getBoundingClientRect(), cs=getComputedStyle(e); return {x:r.x,y:r.y,w:r.width,h:r.height,display:cs.display};})()})"""))
    for tab in ["recipe", "staff", "shop", "contest", "collection", "ledger"]:
        pg.locator(f'[data-tab="{tab}"]').click()
        pg.wait_for_timeout(600)
        vis = pg.evaluate("""() => { const m=[...document.querySelectorAll('.modal')].filter(e=>!e.hidden && getComputedStyle(e).display!=='none'); return {count:m.length, pane:m[0]?.querySelector('.pane:not([hidden])')?.getAttribute('data-pane'), title:m[0]?.querySelector('.mtitle')?.innerText}; }""")
        print("TAB", tab, vis)
        pg.screenshot(path=str(OUT / f"desktop-{tab}-modal.png"))
        if tab == "recipe":
            for s in [".modalbox", ".modalhd", ".modalbody", ".pane[data-pane='recipe'] .rcol.narrow", ".pane[data-pane='recipe'] button", ".pane[data-pane='recipe'] input[type=range]"]:
                print("STYLE", json.dumps(pg.evaluate(STYLE_JS, s), ensure_ascii=False))
        pg.locator("[data-mclose]").click()
        pg.wait_for_timeout(400)
    # dayreport via same state injection as framediff
    pg.evaluate("""() => {
      const s = window.__laoyou && window.__laoyou.state;
      s.phase = "closing";
      s.dayReport = {month:3, day:12, served:41, lost:11, revenue:410, satSum:41*78, satCount:41, avgSat:78, lostQueue:6, lostPrice:3, lostWait:2, cash:30000};
      s.flow.lostQueue=6; s.flow.lostPrice=3; s.flow.lostWait=2; s.gradeLevel=1; s.cash=30000;
      window.__laoyou.refresh();
    }""")
    pg.wait_for_timeout(700)
    print("DAY desktop", pg.evaluate("""() => ({report:(()=>{const e=document.querySelector('.dayreport'); if(!e)return null; return {hidden:e.hidden, display:getComputedStyle(e).display};})(), box: (()=>{const e=document.querySelector('.daybox'); if(!e)return null; const r=e.getBoundingClientRect(), cs=getComputedStyle(e); return {x:r.x,y:r.y,w:r.width,h:r.height,bg:cs.backgroundColor,border:cs.border,shadow:cs.boxShadow};})(), text:document.querySelector('.daybox')?.innerText.slice(0,400)})"""))
    for s in [".daybox", ".dayhd", ".dttl", ".daygrid .dcell", ".daybody", ".dayfoot", ".daybtn:not(.quiet)"]:
        print("DAYSTYLE", json.dumps(pg.evaluate(STYLE_JS, s), ensure_ascii=False))
    pg.screenshot(path=str(OUT / "desktop-dayreport.png"))
    ctx.close()

    # mobile portrait classic
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: errs.append("pageerror-m:" + str(e)))
    enter(pg, open_shop=True)
    print("MOBILE shell", pg.evaluate("""() => ({stage: (()=>{const e=document.querySelector('#stage'); const r=e.getBoundingClientRect(); return {x:r.x,y:r.y,w:r.width,h:r.height};})(), dataBtn:(()=>{const e=document.querySelector('[data-hud-data]'); if(!e)return null; const r=e.getBoundingClientRect(), cs=getComputedStyle(e); return {x:r.x,y:r.y,w:r.width,h:r.height,display:cs.display};})()})"""))
    pg.screenshot(path=str(OUT / "mobile-portrait-main.png"))
    db = pg.locator("[data-hud-data]")
    print("databtn count", db.count(), "visible", db.is_visible() if db.count() else None)
    if db.count() and db.is_visible():
        db.click()
        pg.wait_for_timeout(500)
        print("DATA", pg.evaluate("""() => { const e=document.querySelector('#datahud'); if(!e)return null; const r=e.getBoundingClientRect(), cs=getComputedStyle(e); return {hidden:e.hidden,x:r.x,y:r.y,w:r.width,h:r.height,bg:cs.backgroundColor,border:cs.border,shadow:cs.boxShadow,text:e.innerText.slice(0,300)}; }"""))
        for s in ["#datahud", "#datahud .datahd", "#datahud .datattl", "#datahud .dataclose", "#datahud .dataacts button", "#datahud .drow"]:
            print("DATASTYLE", json.dumps(pg.evaluate(STYLE_JS, s), ensure_ascii=False))
        pg.screenshot(path=str(OUT / "mobile-portrait-data.png"))
        pg.locator("[data-data-close]").click()
        pg.wait_for_timeout(400)
    # dayreport mobile portrait
    pg.evaluate("""() => { const s=window.__laoyou.state; s.phase='closing'; s.dayReport={month:3,day:12,served:41,lost:11,revenue:410,satSum:41*78,satCount:41,avgSat:78,lostQueue:6,lostPrice:3,lostWait:2,cash:30000}; s.flow.lostQueue=6; s.flow.lostPrice=3; s.flow.lostWait=2; s.gradeLevel=1; s.cash=30000; window.__laoyou.refresh(); }""")
    pg.wait_for_timeout(700)
    print("DAY mobile", pg.evaluate("""() => { const e=document.querySelector('.daybox'); if(!e)return null; const r=e.getBoundingClientRect(), cs=getComputedStyle(e); return {x:r.x,y:r.y,w:r.width,h:r.height,bg:cs.backgroundColor,text:e.innerText.slice(0,300)}; }"""))
    pg.screenshot(path=str(OUT / "mobile-portrait-dayreport.png"))
    ctx.close()

    print("ERRORS", json.dumps(errs, ensure_ascii=False))
    b.close()
