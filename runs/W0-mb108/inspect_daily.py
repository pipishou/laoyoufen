# -*- coding: utf-8 -*-
import json, sys
from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:4276"
with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width": 1440, "height": 900})
    p = ctx.new_page()
    errs = []
    p.on("pageerror", lambda e: errs.append(str(e)))
    p.goto(BASE + "/?mode=daily", wait_until="load", timeout=30000)
    p.wait_for_timeout(3000)
    snap = """() => {
      const vis = e => { if(!e) return null; const r=e.getBoundingClientRect(); const c=getComputedStyle(e); return {w:+r.width.toFixed(1),h:+r.height.toFixed(1),display:c.display,vis:c.visibility}; };
      const actions = document.querySelector('#datahud [data-data-actions]');
      return {
        skin: document.documentElement.dataset.classicSkin || null,
        cook: !!document.querySelector('#cook'),
        slot: vis(document.querySelector('#cookmanual')),
        slotTrig: vis(document.querySelector('#cookmanual .cookmanual-trigger')),
        fb: vis(document.querySelector('#datahud .cookmanual-data-trigger')),
        fbCount: document.querySelectorAll('.cookmanual-data-trigger').length,
        overlay: document.querySelectorAll('.cookmanual-overlay').length,
        dialog: vis(document.querySelector('#cookmanual-dialog')),
        actionsHtml: actions ? actions.innerHTML.slice(0, 300) : null,
      };
    }"""
    out = {"before": p.evaluate(snap)}
    bd = p.locator('[data-hud-data]')
    if bd.count():
        bd.first.click()
        p.wait_for_timeout(500)
        out["afterData"] = p.evaluate(snap)
        fb = p.locator('#datahud .cookmanual-data-trigger')
        if fb.count() and fb.first.is_visible():
            fb.first.click()
            p.wait_for_timeout(400)
            out["afterFbClick"] = p.evaluate(snap)
            p.screenshot(path=str(__import__("pathlib").Path(__file__).resolve().parents[2] / "runs" / "W0-mb108" / "daily-cookmanual.png"))
    out["errs"] = errs
    print(json.dumps(out, ensure_ascii=False, indent=1))
    b.close()
