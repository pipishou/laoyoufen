# -*- coding: utf-8 -*-
import json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:4276"
EVID = OUT.parents[1] / "game" / "data" / "evidence" / "mb108-2026-12-30"
EVID.mkdir(parents=True, exist_ok=True)


def enter(browser, w, h, mobile=False):
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile)
    p = ctx.new_page()
    errs = []
    p.on("pageerror", lambda e: errs.append(str(e)))
    p.goto(BASE + "/?mode=classic&seed=11", wait_until="load", timeout=30000)
    p.wait_for_selector(".sitecard", timeout=25000)
    p.locator('[data-site="alley"]').click()
    p.wait_for_selector("[data-chips] .chip", timeout=8000)
    p.locator("[data-chips] .chip").first.click()
    p.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    p.locator("[data-open]").click()
    p.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    p.wait_for_timeout(700)
    return ctx, p, errs


SNAP = """() => {
  const q=s=>document.querySelector(s);
  const box=e=>{ if(!e) return null; const r=e.getBoundingClientRect(); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1)}; };
  const m=q('#cookManual'); const cook=q('#cook');
  const cs=m?getComputedStyle(m):null;
  return {
    cook: box(cook), cookSW: cook?cook.scrollWidth:0, cookCH: cook?cook.clientWidth:0, cookSH: cook?cook.scrollHeight:0, cookCHt: cook?cook.clientHeight:0,
    manual: box(m), manualText: m?m.innerText:'',
    status: m?m.dataset.status:null,
    hint: (q('[data-cookmanual-hint]')||{}).textContent||'',
    verdict: (q('[data-cookmanual-verdict]')||{}).textContent||'',
    buttons: [...document.querySelectorAll('[data-cook-manual]')].map(b=>{const r=b.getBoundingClientRect();return {id:b.dataset.cookManual,text:b.textContent,state:b.dataset.state,disabled:b.disabled,w:+r.width.toFixed(1),h:+r.height.toFixed(1),x:+r.x.toFixed(1),y:+r.y.toFixed(1),sw:b.scrollWidth,cw:b.clientWidth,fs:getComputedStyle(b).fontSize};}),
    docSW: document.documentElement.scrollWidth, vw: innerWidth,
    cookStyle: cs?{color:cs.color,fs:cs.fontSize}:null,
  };
}"""

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    out = {}
    for name, w, h, mobile in [("desktop", 1440, 900, False), ("portrait", 390, 844, True), ("landscape", 844, 390, True)]:
        ctx, pg, errs = enter(b, w, h, mobile)
        pg.wait_for_timeout(600)
        before = pg.evaluate(SNAP)
        pg.screenshot(path=str(EVID / f"mb108-{name}-idle.png"))
        # open the shop
        pill = pg.locator("[data-openpill]")
        opened = False
        if pill.count() and not pill.is_disabled():
            pill.click(); opened = True
        # wait for first served bowl
        try:
            pg.wait_for_function("()=>{const m=document.querySelector('#cookManual');return m&&m.dataset.status!=='idle'}", timeout=25000)
        except Exception:
            pass
        pg.wait_for_timeout(400)
        after_open = pg.evaluate(SNAP)
        pg.screenshot(path=str(EVID / f"mb108-{name}-cooking.png"))
        out[name] = {"opened": opened, "before": before, "after": after_open, "errs": errs}
        ctx.close()
    b.close()
    (OUT / "inspect-cook.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False)[:3000])
