# -*- coding: utf-8 -*-
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:4270"
OUT = Path(__file__).resolve().parent


def enter(pg, seed=11):
    pg.goto(f"{BASE}/?mode=classic&seed={seed}", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(700)


def open_shop(pg):
    for sel in ("#phone-dock [data-openpill]", "[data-openpill]"):
        loc = pg.locator(sel)
        if loc.count() and loc.first.is_visible() and not loc.first.is_disabled():
            loc.first.click()
            pg.wait_for_timeout(900)
            return sel
    return None


def snap_btn(pg, sel):
    return pg.evaluate("""(sel)=>{const e=document.querySelector(sel); if(!e) return null; const r=e.getBoundingClientRect(),c=getComputedStyle(e); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),display:c.display,visibility:c.visibility,text:(e.innerText||'').trim(),bg:c.backgroundColor,color:c.color};}""", sel)


res = {}
with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    errs = []
    for label, vp, mobile in (("desktop", {"width": 1440, "height": 900}, False), ("landscape", {"width": 844, "height": 390}, True), ("portrait", {"width": 390, "height": 844}, True)):
        ctx = b.new_context(viewport=vp, is_mobile=mobile, has_touch=mobile)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        enter(pg)
        rec = {"prep_btn": snap_btn(pg, "#todaycards [data-today-open]"), "topbar": pg.evaluate("()=>{const t=document.querySelector('#topbar');return {sw:t.scrollWidth,cw:t.clientWidth,tight:t.hasAttribute('data-tight')}}")}
        rec["openpill_click"] = open_shop(pg)
        rec["open_btn"] = snap_btn(pg, "#todaycards [data-today-open]")
        rec["data_btn"] = snap_btn(pg, "[data-hud-data]")
        # open datahud on mobile to inspect fallback trigger
        rec["data_fallback"] = None
        if mobile:
            db = pg.locator("[data-hud-data]")
            if db.count() and db.first.is_visible():
                db.first.click()
                pg.wait_for_timeout(300)
                rec["data_hud"] = pg.evaluate("()=>{const h=document.querySelector('#datahud');return {hidden:h.hidden,display:getComputedStyle(h).display,triggers:[...h.querySelectorAll('[data-today-open]')].map(e=>({text:e.innerText,rect:(()=>{const r=e.getBoundingClientRect();return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1)}})(),vis:getComputedStyle(e).display!=='none'}))}}")
                rec["data_fallback"] = snap_btn(pg, "#datahud [data-today-open]")
        # click an entry (prefer topbar, else datahud)
        ent = pg.locator("#todaycards [data-today-open]")
        if not (ent.count() and ent.first.is_visible()):
            ent = pg.locator("#datahud [data-today-open]")
        rec["entry"] = snap_btn(pg, "#todaycards [data-today-open]") if ent.locator("#todaycards").count() else snap_btn(pg, "#datahud [data-today-open]")
        if ent.count() and ent.first.is_visible():
            ent.first.click()
            pg.wait_for_timeout(350)
            rec["panel"] = pg.evaluate("""()=>{const o=document.querySelector('.todaycards-overlay'); if(!o) return null; const d=o.querySelector('.todaycards-dialog'), r=o.getBoundingClientRect(), dbr=d?d.getBoundingClientRect():null; const cs=d?getComputedStyle(d):null; const cards=[...o.querySelectorAll('.todaycard')].map(e=>({text:(e.innerText||'').replace(/\\s+/g,' ').trim().slice(0,120),w:+e.getBoundingClientRect().width.toFixed(1),h:+e.getBoundingClientRect().height.toFixed(1)})); const cb=o.querySelector('.todaycards-close'); const cbr=cb?cb.getBoundingClientRect():null; return {overlay:{x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1)},dialog:dbr?{x:+dbr.x.toFixed(1),y:+dbr.y.toFixed(1),w:+dbr.width.toFixed(1),h:+dbr.height.toFixed(1),bg:cs.backgroundColor,border:cs.borderTopWidth+' '+cs.borderTopStyle+' '+cs.borderTopColor}:null,cards,bodyText:(o.innerText||'').replace(/\\s+/g,' ').trim().slice(0,300),close:cbr?{w:+cbr.width.toFixed(1),h:+cbr.height.toFixed(1),text:(cb.innerText||'').trim()}:null,bodyOverflow:o.querySelector('.todaycards-body')?{sw:o.querySelector('.todaycards-body').scrollWidth,cw:o.querySelector('.todaycards-body').clientWidth}:null,vw:innerWidth,vh:innerHeight,docSW:document.documentElement.scrollWidth};}""")
            rec["screenshot"] = f"inspect-{label}-open.png"
            pg.screenshot(path=str(OUT / rec["screenshot"]))
            close = pg.locator(".todaycards-overlay .todaycards-close")
            if close.count():
                close.first.click()
                pg.wait_for_timeout(250)
            rec["closed"] = pg.evaluate("()=>{const o=document.querySelector('.todaycards-overlay'); return !o || getComputedStyle(o).display==='none' || o.hidden || o.getAttribute('aria-hidden')==='true';}")
        res[label] = rec
        ctx.close()
    # daily regression
    ctx = b.new_context(viewport={"width": 1440, "height": 900})
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(f"{BASE}/?mode=daily&seed=11", wait_until="load", timeout=30000)
    pg.wait_for_timeout(1200)
    res["daily"] = pg.evaluate("()=>({skin:document.documentElement.getAttribute('data-classic-skin'),today:document.querySelectorAll('#todaycards .todaycards-trigger, .todaycards-overlay, [data-today-open]').length,site:!!document.querySelector('.sitecard, [data-site]')})")
    ctx.close()
    b.close()
res["errors"] = errs
(OUT / "inspect-ui.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(res, ensure_ascii=False, indent=2))
