# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent
URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:4252/"
errors = []


def enter(pg, base):
    pg.goto(f"{base.rstrip('/')}/?mode=daily&daily=live&seed=11&arm=C&livepace=slow", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_selector('[data-act="flow-to-cards"]', timeout=20000)
    pg.locator('[data-act="flow-to-cards"]').click()
    pg.wait_for_selector(".v5-card-hot", timeout=10000)
    pg.wait_for_function("()=>document.querySelector('[data-v5-select-canvas]')?.dataset.v5Ready==='1'", timeout=15000)


def snap(pg):
    return pg.evaluate(
        """() => {
      const sh=document.querySelector('.daily-shell');
      const c=document.querySelector('[data-v5-deck-canvas]');
      const r=(e)=>{if(!e) return null; const b=e.getBoundingClientRect(); return {x:+b.x.toFixed(1),y:+b.y.toFixed(1),w:+b.width.toFixed(1),h:+b.height.toFixed(1)};};
      return {act:sh?.dataset.act, art:sh?.dataset.art, ready:c?.dataset.v5Ready||'', issues:c?.dataset.v5Issues||'',
        canvas:r(c), docSW:document.documentElement.scrollWidth, innerWidth:innerWidth,
        rows:Array.from(document.querySelectorAll('[data-deck-card]')).map(e=>({id:e.dataset.deckCard,avail:e.dataset.deckAvail,name:e.querySelector('[data-deck-name]')?.textContent,lock:e.querySelector('[data-deck-lock]')?.textContent||''})),
        back:r(document.querySelector('.v5-deck-back-hit'))};
    }"""
    )


with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True)
    for label, w, h in [("desktop", 1440, 900), ("mobile-landscape", 844, 390)]:
        ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errors.append("console.error: " + m.text) if m.type == "error" and "/laoyou-api/" not in ((m.location or {}).get("url") or "") else None)
        enter(pg, URL)
        pg.locator(".v5-deck-hit").click()
        pg.wait_for_selector("[data-v5-deck-canvas]", timeout=10000)
        pg.wait_for_function("()=>document.querySelector('[data-v5-deck-canvas]')?.dataset.v5Ready!==undefined", timeout=15000)
        s = snap(pg)
        pg.screenshot(path=str(OUT / f"deck-{label}.png"))
        print(label, json.dumps({k: v for k, v in s.items() if k != "rows"}, ensure_ascii=False))
        print("rows", json.dumps([(r["id"], r["avail"], r["name"], r["lock"][:24]) for r in s["rows"]], ensure_ascii=False))
        ctx.close()
    browser.close()
print("errors", json.dumps(errors, ensure_ascii=False))
