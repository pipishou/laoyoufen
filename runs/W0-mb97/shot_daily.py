# -*- coding: utf-8 -*-
"""MB97': real daily V5 at desktop and landscape phone, no force on V5 hotzones."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "http://localhost:4260/"
OUT = Path(r"D:\项目\REA\REA\重构\老友粉店\runs\W0-mb97")
OUT.mkdir(parents=True, exist_ok=True)
IGNORE = ("laoyou-api", "GPU stall due to ReadPixels")


def snap(pg, name):
    data = pg.evaluate("""() => {
      const d=document.documentElement, sh=document.querySelector('.daily-shell');
      const rect=(s)=>{const e=document.querySelector(s); if(!e) return null; const r=e.getBoundingClientRect(); const cs=getComputedStyle(e); return {text:(e.innerText||e.textContent||'').trim().slice(0,40),x:Math.round(r.x),y:Math.round(r.y),w:Math.round(r.width),h:Math.round(r.height),fs:cs.fontSize,disp:cs.display,vis:cs.visibility};};
      const cv=(s)=>{const e=document.querySelector(s); if(!e) return null; const r=e.getBoundingClientRect(); return {ready:e.dataset.v5Ready,issues:e.dataset.v5Issues||'',bw:e.width,bh:e.height,x:Math.round(r.x),y:Math.round(r.y),w:Math.round(r.width),h:Math.round(r.height)};};
      return {vw:innerWidth,vh:innerHeight,sw:d.scrollWidth,iw:innerWidth,stage:d.dataset.v5Stage||'',skin:d.dataset.classicSkin||'',act:sh?.dataset.act||'',art:sh?.dataset.art||'',view:sh?.dataset.view||'',
        stageRect:rect('#stage'),shell:rect('.daily-shell'),panel:rect('.daily-v5-cards'),frame:rect('.daily-v5-frame'),canvas:cv('[data-v5-select-canvas]')||cv('[data-v5-live-canvas]')||cv('[data-v5-evening-canvas]'),
        cards:[rect('.v5-card-0'),rect('.v5-card-1'),rect('.v5-card-2')],deck:rect('.v5-deck-hit'),back:rect('.v5-back-hit'),primary:rect('.v5-primary-hit'),
        close:rect('[data-live-close]'),pace:rect('[data-live-pace]'),hand:rect('[data-live-hand]'),next:rect('.v5-next-hit'),poster:rect('.v5-poster-hit'),morning:rect('.daily-v5-morning')};
    }""")
    pg.screenshot(path=str(OUT / name))
    print(name, json.dumps(data, ensure_ascii=False))
    return data


def enter(pg, seed=11):
    pg.goto(f"{BASE}?mode=daily&daily=live&seed={seed}&arm=C&livepace=slow", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click(force=True)
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click(force=True)
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click(force=True)
    pg.wait_for_selector('[data-act="flow-to-cards"]', timeout=20000)
    pg.locator('[data-act="flow-to-cards"]').click(force=True)
    pg.wait_for_selector('[data-v5-select-canvas]', timeout=10000)
    pg.wait_for_function("()=>document.querySelector('[data-v5-select-canvas]')?.dataset.v5Ready==='1'", timeout=10000)
    pg.wait_for_timeout(350)


def err_ok(text):
    return not text.startswith("console.") or not any(x in text for x in IGNORE)


with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    errs = []
    pg = b.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
    pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    pg.on("console", lambda m: errs.append("console." + m.type + ": " + m.text) if m.type in ("error", "warning") and err_ok(m.text) else None)
    enter(pg)
    snap(pg, "daily-select-1440.png")
    pg.locator(".v5-deck-hit").click()
    pg.wait_for_selector(".daily-v5-deck", timeout=5000)
    pg.wait_for_timeout(250)
    snap(pg, "daily-deck-1440.png")
    pg.locator(".v5-deck-back-hit").click()
    pg.wait_for_selector(".v5-card-0", timeout=5000)
    pg.wait_for_timeout(250)
    pg.locator(".v5-card-1").click()
    pg.wait_for_selector("[data-v5-live-canvas]", timeout=15000)
    pg.wait_for_function("()=>document.querySelector('[data-v5-live-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
    pg.wait_for_timeout(600)
    snap(pg, "daily-live-1440.png")
    pg.locator("[data-live-pace]").click()
    pg.wait_for_timeout(300)
    pg.locator("[data-live-close]").click()
    pg.wait_for_selector("[data-v5-evening-canvas]", timeout=15000)
    pg.wait_for_function("()=>document.querySelector('[data-v5-evening-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
    pg.wait_for_timeout(400)
    snap(pg, "daily-evening-1440.png")
    pg.locator(".v5-next-hit").click()
    pg.wait_for_selector(".daily-v5-morning", timeout=15000)
    pg.wait_for_timeout(350)
    snap(pg, "daily-morning-1440.png")
    pg.close()

    for (w, h, tag) in [(844, 390, "844x390"), (667, 375, "667x375")]:
        ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, is_mobile=True, has_touch=True)
        mp = ctx.new_page()
        mp.on("pageerror", lambda e: errs.append(f"mobile-{tag} pageerror: " + str(e)))
        mp.on("console", lambda m: errs.append(f"mobile-{tag} console." + m.type + ": " + m.text) if m.type in ("error", "warning") and err_ok(m.text) else None)
        enter(mp)
        snap(mp, f"daily-select-{tag}.png")
        if tag == "844x390":
            mp.set_viewport_size({"width": 390, "height": 844})
            mp.wait_for_timeout(250)
            mp.screenshot(path=str(OUT / "daily-rotate-390x844.png"))
            mp.set_viewport_size({"width": 844, "height": 390})
            mp.wait_for_timeout(250)
        mp.locator(".v5-card-0").click()
        mp.wait_for_selector("[data-v5-live-canvas]", timeout=15000)
        mp.wait_for_function("()=>document.querySelector('[data-v5-live-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        mp.wait_for_timeout(500)
        snap(mp, f"daily-live-{tag}.png")
        mp.locator("[data-live-close]").click()
        mp.wait_for_selector("[data-v5-evening-canvas]", timeout=15000)
        mp.wait_for_function("()=>document.querySelector('[data-v5-evening-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        mp.wait_for_timeout(350)
        snap(mp, f"daily-evening-{tag}.png")
        ctx.close()

    print("ERRORS", json.dumps(errs, ensure_ascii=False))
    b.close()
