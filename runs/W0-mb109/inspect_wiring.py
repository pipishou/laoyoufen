# -*- coding: utf-8 -*-
import json
from playwright.sync_api import sync_playwright

BASE = "http://localhost:4277"
with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.goto(BASE + "/?mode=classic&seed=11", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(700)
    def snap():
        return pg.evaluate("""() => {
          const q=s=>document.querySelector(s);
          return {
            openpill: q('[data-openpill]')?.textContent,
            openpillClass: q('[data-openpill]')?.className,
            fzTitle: q('[data-frenzytxt]')?.getAttribute('title'),
            fzText: q('[data-frenzytxt]')?.textContent,
            econTitle: q('[data-econ]')?.getAttribute('title'),
            econ: q('[data-econ]')?.textContent,
            custHas: q('[data-custlist]')?.hasAttribute('data-has-cust'),
            custCount: document.querySelectorAll('[data-custlist] .cust').length,
            cookManualBtn: q('[data-cookmanual]') ? (()=>{const b=q('[data-cookmanual] .cookmanual-trigger'); const r=b.getBoundingClientRect(); const c=getComputedStyle(b); return {text:b.textContent.trim(), label:b.getAttribute('aria-label'), rect:{x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1)}, display:c.display, visibility:c.visibility};})() : null,
            cookManualSlot: q('[data-cookmanual]')?.parentElement?.id,
            stage: q('#stage')?.getBoundingClientRect().toJSON(),
            pixelFit: document.documentElement.dataset.pixelFit || null,
            skin: document.documentElement.dataset.classicSkin || null,
          };
        }""")
    print("PREP", json.dumps(snap(), ensure_ascii=False))
    pg.locator("[data-openpill]").click()
    pg.wait_for_timeout(900)
    print("OPEN", json.dumps(snap(), ensure_ascii=False))
    b.close()
