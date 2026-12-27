# -*- coding: utf-8 -*-
import json
from playwright.sync_api import sync_playwright

BASE = "http://localhost:4251/"


def enter(pg):
    pg.goto(f"{BASE}?mode=daily&daily=live&seed=11&arm=C&livepace=slow", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click(force=True)
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click(force=True)
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click(force=True)
    pg.wait_for_selector('[data-act="flow-to-cards"]', timeout=20000)
    pg.locator('[data-act="flow-to-cards"]').click(force=True)
    pg.wait_for_selector('[data-act="flow-pick-card"]', timeout=10000)


with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    pg = b.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
    bad = []
    pg.on("response", lambda r: bad.append((r.status, r.url)) if r.status >= 400 else None)
    enter(pg)
    pg.wait_for_timeout(400)
    print("desktop bad", bad)
    print("desktop html", pg.evaluate("()=>({cls:document.documentElement.className, body:document.body.className, shellArt:document.querySelector('.daily-shell')?.dataset.art, cv:[...document.querySelectorAll('canvas')].map(c=>({cid:c.id,cls:c.className,w:c.width,h:c.height,r:(()=>{const r=c.getBoundingClientRect();return [r.x,r.y,r.width,r.height]})()}))})"))

    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1, is_mobile=True, has_touch=True)
    mp = ctx.new_page()
    bad2 = []
    mp.on("response", lambda r: bad2.append((r.status, r.url)) if r.status >= 400 else None)
    enter(mp)
    mp.wait_for_timeout(400)
    print("mobile bad", bad2)
    print("mobile overflow", json.dumps(mp.evaluate("""() => {
      const vw=innerWidth;
      const els=[...document.querySelectorAll('body *')].map(e=>{const r=e.getBoundingClientRect();return {tag:e.tagName.toLowerCase(),id:e.id,cls:(typeof e.className==='string'?e.className:'').slice(0,90),x:Math.round(r.x),y:Math.round(r.y),w:Math.round(r.width),h:Math.round(r.height),sw:e.scrollWidth,cw:e.clientWidth,overflow:getComputedStyle(e).overflow,pos:getComputedStyle(e).position,vis:getComputedStyle(e).visibility,disp:getComputedStyle(e).display};}).filter(x=>x.w>0&&x.h>0&&(x.x+x.w>vw+1||x.sw>x.cw+1)).sort((a,b)=>(b.x+b.w)-(a.x+a.w)).slice(0,30);
      return {vw, bodySW:document.body.scrollWidth, docSW:document.documentElement.scrollWidth, els};
    }"""), ensure_ascii=False))
    print("mobile stage", mp.evaluate("""() => { const ids=['app','stage','game','daily-root']; const o={}; for(const id of ids){const e=document.getElementById(id); if(e){const r=e.getBoundingClientRect();o[id]={x:r.x,y:r.y,w:r.width,h:r.height,sw:e.scrollWidth,cw:e.clientWidth,transform:getComputedStyle(e).transform,pos:getComputedStyle(e).position,overflow:getComputedStyle(e).overflow};}} return o; }"""))
    ctx.close()
    b.close()
