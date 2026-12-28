# -*- coding: utf-8 -*-
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

out = Path(r"D:\项目\REA\REA\重构\老友粉店\runs\W0-mb97")
out.mkdir(parents=True, exist_ok=True)
logs = []
with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True)
    for name, vp in [("desktop", {"width": 1440, "height": 900}), ("land", {"width": 844, "height": 390}), ("port", {"width": 390, "height": 844})]:
        page = browser.new_page(viewport=vp)
        page.on("pageerror", lambda e: logs.append("pageerror: " + str(e)))
        page.on("console", lambda m: logs.append("console." + m.type + ": " + m.text) if m.type == "error" else None)
        page.goto("http://localhost:4260/?mode=classic&seed=11", wait_until="domcontentloaded")
        page.wait_for_timeout(2500)
        data = page.evaluate("""() => ({
          url: location.href,
          stage: (() => { const e = document.querySelector('#stage'); if(!e) return null; const r = e.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; })(),
          hud: !!document.querySelector('#hud'),
          topbar: !!document.querySelector('#topbar'),
          setup: !!document.querySelector('.setup'),
          act: document.querySelector('[data-open]') ? 'has-open' : 'no-open',
          buttons: [...document.querySelectorAll('#hud button')].slice(0, 20).map(b => [b.textContent.trim().slice(0, 24), b.hasAttribute('data-open'), b.hasAttribute('data-tab')]),
          sw: document.documentElement.scrollWidth,
          iw: innerWidth,
        })""")
        print(name, json.dumps(data, ensure_ascii=False))
        page.screenshot(path=str(out / f"classic-{name}.png"))
        page.close()
    browser.close()
print("errors", json.dumps(logs, ensure_ascii=False))
