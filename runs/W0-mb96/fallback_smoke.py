# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent
URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:4252/"

NO_CTX = """
(() => {
  const orig = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = function(type, ...args) {
    if (type === '2d' && this.classList && (this.classList.contains('daily-v5-canvas') || this.classList.contains('daily-v5-live-bg'))) return null;
    return orig.call(this, type, ...args);
  };
})();
"""

THROW_FILL = """
(() => {
  const orig = CanvasRenderingContext2D.prototype.fillRect;
  CanvasRenderingContext2D.prototype.fillRect = function(...args) {
    const c = this.canvas;
    if (c && c.classList && (c.classList.contains('daily-v5-canvas') || c.classList.contains('daily-v5-live-bg'))) throw new Error('mb96 forced paint failure');
    return orig.apply(this, args);
  };
})();
"""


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


def snap(pg):
    return pg.evaluate(
        """() => {
      const sh=document.querySelector('.daily-shell');
      const vis=(e)=>{if(!e) return false; const c=getComputedStyle(e), r=e.getBoundingClientRect(); return c.display!=='none'&&c.visibility!=='hidden'&&+c.opacity>0.05&&r.width>0&&r.height>0;};
      const b=document.querySelector('button.daily-card[data-card-id]');
      const r=b?b.getBoundingClientRect():null;
      return {act:sh?.dataset.act, fallback:sh?.dataset.v5Fallback||'', art:sh?.dataset.art||'',
        v5canvas:document.querySelectorAll('[data-v5-select-canvas],[data-v5-deck-canvas],[data-v5-live-canvas],[data-v5-evening-canvas]').length,
        oldCard:vis(b), cardRect:r?{w:+r.width.toFixed(1),h:+r.height.toFixed(1)}:null,
        cardName:(b?.querySelector('[data-card-name]')?.textContent||'').trim(),
        live:vis(document.querySelector('[data-live-day]')),
        evening:vis(document.querySelector('[data-flow-stat="served"]')),
        bodySW:document.body.scrollWidth, docSW:document.documentElement.scrollWidth};
    }"""
    )


with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True)
    for mode, script in [("noctx", NO_CTX), ("throw", THROW_FILL)]:
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        ctx.add_init_script(script)
        pg = ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
        enter(pg, URL)
        pg.wait_for_function("()=>document.querySelector('.daily-shell')?.dataset.v5Fallback==='1'", timeout=15000)
        pg.wait_for_selector("button.daily-card[data-card-id]", timeout=10000)
        cards = snap(pg)
        pg.screenshot(path=str(OUT / f"fallback-{mode}-cards.png"))
        pg.locator("button.daily-card[data-card-id]").first.click()
        pg.wait_for_selector("[data-live-day]", timeout=15000)
        pg.wait_for_timeout(300)
        live = snap(pg)
        pg.screenshot(path=str(OUT / f"fallback-{mode}-live.png"))
        pg.locator("[data-live-close]").click()
        pg.wait_for_selector('[data-flow-stat="served"]', timeout=20000)
        pg.wait_for_timeout(200)
        eve = snap(pg)
        pg.screenshot(path=str(OUT / f"fallback-{mode}-evening.png"))
        print(mode, json.dumps({"cards": cards, "live": live, "evening": eve, "errors": errors}, ensure_ascii=False))
        ctx.close()
    browser.close()
