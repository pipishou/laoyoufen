# -*- coding: utf-8 -*-
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(r"D:\项目\REA\REA\重构\老友粉店\runs\W0-mb112\topbar")
OUT.mkdir(parents=True, exist_ok=True)
BASE = "http://localhost:4280"
SEL = "html[data-classic-skin='v5']"
variants = {
  "A_nowrap_compact": (
    SEL + " #topbar{gap:4px!important;padding:0 8px!important;height:56px!important;}"
    + SEL + " #topbar .stat{flex:0 0 auto!important;gap:3px!important;white-space:nowrap!important;}"
    + SEL + " #topbar .stat .k," + SEL + " #topbar .stat .v," + SEL + " #topbar .stat .stars{white-space:nowrap!important;flex:0 0 auto!important;}"
    + SEL + " #topbar .bar-mini{display:none!important;}"
    + SEL + " #topbar .stat .k{font-size:12px!important;}"
    + SEL + " #topbar .stat .v{font-size:13px!important;}"
    + SEL + " #topbar .prefsbtn," + SEL + " #topbar .audio," + SEL + " #topbar .todaycards-trigger{font-size:12px!important;padding:4px 6px!important;}"
    + SEL + " #topbar .pill{font-size:12px!important;padding:4px 8px!important;white-space:nowrap!important;letter-spacing:0!important;min-width:0!important;flex:0 0 auto!important;}"
    + SEL + " #topbar .date{font-size:14px!important;}"
    + SEL + " #topbar .date b{font-size:15px!important;}"
  ),
  "B_icon_buttons": (
    SEL + " #topbar{gap:4px!important;padding:0 8px!important;height:56px!important;}"
    + SEL + " #topbar .stat{flex:0 0 auto!important;gap:3px!important;white-space:nowrap!important;}"
    + SEL + " #topbar .stat .k," + SEL + " #topbar .stat .v," + SEL + " #topbar .stat .stars{white-space:nowrap!important;flex:0 0 auto!important;}"
    + SEL + " #topbar .bar-mini," + SEL + " #topbar .stars{display:none!important;}"
    + SEL + " #topbar .stat .k{font-size:12px!important;}"
    + SEL + " #topbar .stat .v{font-size:13px!important;}"
    + SEL + " #topbar .prefsbtn," + SEL + " #topbar .audio{font-size:0!important;letter-spacing:0!important;padding:4px 6px!important;min-width:28px!important;}"
    + SEL + " #topbar .prefsbtn::before{content:'\\2699';font-size:14px!important;}"
    + SEL + " #topbar .audio::before{content:'\\266A';font-size:14px!important;}"
    + SEL + " #topbar .todaycards-trigger{font-size:12px!important;padding:4px 6px!important;}"
    + SEL + " #topbar .pill{font-size:12px!important;padding:4px 8px!important;white-space:nowrap!important;letter-spacing:0!important;min-width:0!important;flex:0 0 auto!important;}"
    + SEL + " #topbar .date{font-size:14px!important;}"
    + SEL + " #topbar .date b{font-size:15px!important;}"
  ),
}
with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    for name, css in variants.items():
        ctx = b.new_context(viewport={"width": 1440, "height": 900})
        pg = ctx.new_page()
        pg.goto(f"{BASE}/?mode=classic&seed=11", wait_until="load", timeout=30000)
        pg.wait_for_selector(".sitecard", timeout=25000)
        pg.locator('[data-site="alley"]').click()
        pg.wait_for_selector("[data-chips] .chip", timeout=8000)
        pg.locator("[data-chips] .chip").first.click()
        pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
        pg.locator("[data-open]").click()
        pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
        pg.wait_for_timeout(1500)
        pg.add_style_tag(content=css)
        pg.wait_for_timeout(300)
        data = pg.evaluate("""() => {
          const tb=document.querySelector('#topbar'); const r0=tb.getBoundingClientRect(); const c0=getComputedStyle(tb);
          return {tb:{x:+r0.x.toFixed(1),w:+r0.width.toFixed(1),h:+r0.height.toFixed(1),sw:tb.scrollWidth,cw:tb.clientWidth,tight:tb.hasAttribute('data-tight')},
            kids:[...tb.children].filter(el=>getComputedStyle(el).display!=='none').map(el=>{const r=el.getBoundingClientRect();return {cls:el.className,text:(el.innerText||'').replace(/\\s+/g,' ').trim().slice(0,24),x:+r.x.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1)};})};
        }""")
        (OUT / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        pg.screenshot(path=str(OUT / f"{name}.png"), clip={"x":100,"y":0,"width":1240,"height":160})
        print(name, json.dumps(data["tb"], ensure_ascii=False))
        ctx.close()
    b.close()
