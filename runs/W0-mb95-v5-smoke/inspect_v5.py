# -*- coding: utf-8 -*-
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "http://localhost:4251/"
OUT = Path(r"D:\项目\REA\REA\重构\老友粉店\runs\W0-mb95-v5-smoke")


def enter(pg, mobile=False):
    pg.goto(f"{BASE}?mode=daily&daily=live&seed=11&arm=C&livepace=slow", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click(force=True)
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click(force=True)
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click(force=True)
    pg.wait_for_selector('[data-act="flow-to-cards"]', timeout=20000)
    pg.locator('[data-act="flow-to-cards"]').click(force=True)
    pg.wait_for_selector('[data-v5-select-canvas]', timeout=10000)
    pg.wait_for_timeout(800)


JS = """() => {
  const row=(e)=>{ if(!e)return null; const r=e.getBoundingClientRect(); const cs=getComputedStyle(e); return {tag:e.tagName,id:e.id,cls:typeof e.className==='string'?e.className.slice(0,70):'',x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),disp:cs.display,pos:cs.position,wcss:cs.width,hcss:cs.height,maxw:cs.maxWidth,minw:cs.minWidth,overflow:cs.overflow,transform:cs.transform,zoom:cs.zoom||'',margin:cs.margin,padding:cs.padding}; };
  const anc=[]; let e=document.querySelector('[data-v5-select-canvas]'); while(e&&anc.length<8){ anc.push(row(e)); e=e.parentElement; }
  const shells=[...document.querySelectorAll('.daily-shell > *')].map(row);
  const why=[...document.querySelectorAll('.daily-shell *')].filter(e=>{const cs=getComputedStyle(e);return cs.display!=='none' && cs.visibility!=='hidden' && Number(cs.opacity)>0 && (e.innerText||'').trim().length>5 && e.children.length<3 && e.getBoundingClientRect().width>30 && e.getBoundingClientRect().height>15}).slice(0,24).map(row);
  const st=document.getElementById('stage'); const scs=st?getComputedStyle(st):null;
  return {inner:[innerWidth,innerHeight],doc:[document.documentElement.scrollWidth,document.documentElement.scrollHeight],body:[document.body.scrollWidth,document.body.scrollHeight],stage:row(st),stageStyle:scs?{w:scs.width,h:scs.height,transform:scs.transform}:null,anc,shells,visibleText:why};
}"""

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    for label, vp, mobile in [("desktop", {"width":1440,"height":900}, False),("mobile", {"width":390,"height":844}, True)]:
        ctx = b.new_context(viewport=vp, device_scale_factor=1, is_mobile=mobile, has_touch=mobile)
        pg = ctx.new_page()
        logs=[]
        pg.on("response", lambda r: logs.append(f"HTTP {r.status} {r.url}") if r.status>=400 else None)
        pg.on("pageerror", lambda e: logs.append("PAGEERR "+str(e)))
        enter(pg, mobile)
        print("==", label, "==")
        print(json.dumps(pg.evaluate(JS), ensure_ascii=False, indent=1))
        print("LOGS", logs)
        ctx.close()
    b.close()
