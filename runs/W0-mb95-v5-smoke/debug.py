# -*- coding: utf-8 -*-
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "http://localhost:4251/"
OUT = Path(r"D:\项目\REA\REA\重构\老友粉店\runs\W0-mb95-v5-smoke")

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    logs = []
    pg.on("pageerror", lambda e: logs.append("PAGEERR " + str(e)))
    pg.on("console", lambda m: logs.append("CONSOLE " + m.type + " " + m.text))
    pg.goto(f"{BASE}?mode=daily&daily=live&seed=11&arm=C&livepace=slow", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click(force=True)
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click(force=True)
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click(force=True)
    pg.wait_for_selector('[data-act="flow-to-cards"]', timeout=20000)
    pg.locator('[data-act="flow-to-cards"]').click(force=True)
    pg.wait_for_timeout(1200)
    val = pg.evaluate("""() => {
      const sh=document.querySelector('.daily-shell');
      const seq=[...document.querySelectorAll('[data-act]')].map(e=>[e.tagName,e.className,e.dataset.act, e.getBoundingClientRect().width, e.getBoundingClientRect().height]);
      const cv=document.querySelector('[data-v5-select-canvas]');
      return {act:sh?.dataset.act, art:sh?.dataset.art, html:sh?.innerHTML?.slice(0,1200), cv:cv?{ready:cv.dataset.v5Ready,issues:cv.dataset.v5Issues}:null, seq};
    }""")
    print(json.dumps(val, ensure_ascii=False, indent=2))
    print("LOGS", json.dumps(logs, ensure_ascii=False, indent=2))
    pg.screenshot(path=str(OUT / "debug-select.png"))
    b.close()
