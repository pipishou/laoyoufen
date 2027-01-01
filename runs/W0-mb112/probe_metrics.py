# -*- coding: utf-8 -*-
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(r"D:\项目\REA\REA\重构\老友粉店\runs\W0-mb112\baseline")
BASE = "http://localhost:4280"

JS = r"""() => {
  const q = (s) => document.querySelector(s);
  const box = (s) => { const e=q(s); if(!e) return null; const r=e.getBoundingClientRect(), c=getComputedStyle(e);
    return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),display:c.display,vis:c.visibility,op:c.opacity,z:c.zIndex,pe:c.pointerEvents,ov:c.overflow,pos:c.position,fs:c.fontSize,lh:c.lineHeight,text:(e.innerText||'').trim().slice(0,80)}; };
  const sels = ['#stage','#game','#game canvas','#hud','.classic-v5-bg','#topbar','#left','#right','#cook','#tray','#bottombar','#phone-dock','#datahud','#cookmanual','#todaycards','#coachmark','.coach','.tut','.guide'];
  const out = {};
  for (const s of sels) out[s]=box(s);
  out.buttons = [...document.querySelectorAll('#hud button, #stage button')].slice(0,80).map(b=>{const r=b.getBoundingClientRect(),c=getComputedStyle(b);return {t:(b.innerText||b.getAttribute('aria-label')||'').trim().slice(0,18),cls:b.className,w:+r.width.toFixed(1),h:+r.height.toFixed(1),x:+r.x.toFixed(1),y:+r.y.toFixed(1),fs:c.fontSize,hidden:b.hidden||c.display==='none'}});
  out.overlays = [...document.querySelectorAll('#hud > *, #stage > *')].map(e=>{const r=e.getBoundingClientRect(),c=getComputedStyle(e);return {tag:e.tagName,id:e.id,cls:String(e.className).slice(0,40),x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),z:c.zIndex,disp:c.display,vis:c.visibility,op:c.opacity};});
  return out;
}"""

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    res={}
    for label, vp, mobile in [("desktop", {"width":1440,"height":900}, False), ("portrait", {"width":390,"height":844}, True)]:
        ctx=b.new_context(viewport=vp,is_mobile=mobile,has_touch=mobile,device_scale_factor=2 if mobile else 1)
        pg=ctx.new_page()
        pg.goto(f"{BASE}/?mode=classic&seed=11",wait_until="load",timeout=30000)
        pg.wait_for_selector(".sitecard",timeout=25000)
        pg.locator('[data-site="alley"]').click()
        pg.wait_for_selector("[data-chips] .chip",timeout=8000)
        pg.locator("[data-chips] .chip").first.click()
        pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}",timeout=15000)
        pg.locator("[data-open]").click()
        pg.wait_for_function("()=>!document.querySelector('.sitecard')",timeout=15000)
        pg.wait_for_timeout(1800)
        res[label]=pg.evaluate(JS)
        ctx.close()
    b.close()
(OUT/"metrics.json").write_text(json.dumps(res,ensure_ascii=False,indent=2),encoding="utf-8")
for label in res:
    print("===",label)
    for k,v in res[label].items():
        if k in ("buttons","overlays"): continue
        print(k, v)
    print("buttons<44:", [b for b in res[label]["buttons"] if b["w"]>0 and b["h"]>0 and (b["w"]<44 or b["h"]<44)][:30])
    print("overlays:", res[label]["overlays"])
