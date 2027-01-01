# -*- coding: utf-8 -*-
import json
from pathlib import Path
from playwright.sync_api import sync_playwright
OUT = Path('runs/W0-mb113/other'); OUT.mkdir(parents=True, exist_ok=True)
BASE = 'http://localhost:4281/'
JS = r"""() => {
 const r = e => { if (!e) return null; const b=e.getBoundingClientRect(); return {x:+b.x.toFixed(1),y:+b.y.toFixed(1),w:+b.width.toFixed(1),h:+b.height.toFixed(1),bottom:+b.bottom.toFixed(1)}; };
 const gc = document.querySelector('.guide-coach:not([hidden])');
 const gg = document.querySelector('.guide-goal:not([hidden])');
 const ge = e => e ? {rect:r(e), disp:getComputedStyle(e).display} : null;
 const sub = document.querySelector('[data-subs]');
 const float = document.querySelector('#hud > #float');
 const fms=[...document.querySelectorAll('#hud .fm')];
 const rows=[...document.querySelectorAll('#hud > #float .trow')];
 return {stage:document.documentElement.dataset.stage, skin:document.documentElement.dataset.classicSkin, goal: gg ? {rect:r(gg), hide:ge(gg.querySelector('.gg-x[data-guide-hide]')), cta:ge(gg.querySelector('.gg-cta'))} : null, coach: gc ? {rect:r(gc), hide:ge(gc.querySelector('[data-guide-hide]')), skip:ge(gc.querySelector('[data-guide-skip]')), text:gc.querySelector('.gc-text')?.innerText} : null, subs:{cls:sub?.className, rect:r(sub), sw:sub?.scrollWidth, cw:sub?.clientWidth, display:sub?getComputedStyle(sub).display:null}, float:r(float), fm: fms.map(e=>({t:e.innerText, sw:e.scrollWidth, cw:e.clientWidth, w:r(e).w})), rows: rows.map(e=>({sw:e.scrollWidth,cw:e.clientWidth})), docSW:document.documentElement.scrollWidth, vw:innerWidth, vh:innerHeight};
}"""
with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    out = {}
    for name, vp, mob in [('p360', {'width': 360, 'height': 740}, True), ('p412', {'width': 412, 'height': 915}, True), ('land844', {'width': 844, 'height': 390}, True), ('tablet768', {'width': 768, 'height': 1024}, True)]:
        ctx = b.new_context(viewport=vp, is_mobile=mob, has_touch=mob, device_scale_factor=2 if mob else 1)
        pg = ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(BASE + '?mode=classic&seed=11', wait_until='load', timeout=30000)
        pg.wait_for_selector('.sitecard', timeout=25000)
        pg.locator('[data-site="alley"]').click(); pg.wait_for_selector('[data-chips] .chip', timeout=8000); pg.locator('[data-chips] .chip').first.click()
        pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
        pg.locator('[data-open]').click(); pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000); pg.wait_for_selector('#game canvas', state='attached', timeout=20000); pg.wait_for_timeout(900)
        pg.screenshot(path=str(OUT / f'{name}-open.png'))
        out[name + '_open'] = pg.evaluate(JS)
        if pg.locator('.guide-coach [data-guide-hide]').count() > 0 and pg.locator('.guide-coach [data-guide-hide]').is_visible():
            pg.locator('.guide-coach [data-guide-hide]').click(); pg.wait_for_timeout(250)
        pg.screenshot(path=str(OUT / f'{name}-clean.png'))
        out[name + '_clean'] = pg.evaluate(JS)
        if name.startswith('p'):
            pg.locator('#bottombar [data-tab="recipe"]').click(); pg.wait_for_selector('#hud .modal .modalbox', state='visible', timeout=12000); pg.wait_for_timeout(500)
            pg.locator('#hud .modal:not([hidden]) [data-tab2="ledger"]').click(); pg.wait_for_timeout(500)
            pg.screenshot(path=str(OUT / f'{name}-ledger.png'))
            out[name + '_ledger'] = pg.evaluate("() => { const p=document.querySelector('#hud .modal:not([hidden]) .pane[data-pane=\"ledger\"]'); const r=p?.getBoundingClientRect(); return p ? {sw:p.scrollWidth, cw:p.clientWidth, w:r.width, docSW:document.documentElement.scrollWidth, vw:innerWidth} : null; }")
        out[name + '_errs'] = errs
        ctx.close()
    b.close()
Path('runs/W0-mb113/other.json').write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
for k, v in out.items():
    if k.endswith('_open') or k.endswith('_clean') or k.endswith('_ledger') or k.endswith('_errs'):
        print(k, json.dumps(v, ensure_ascii=False)[:1200])
