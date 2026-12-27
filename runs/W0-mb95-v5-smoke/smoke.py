# -*- coding: utf-8 -*-
import json, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "http://localhost:4251/"
OUT = Path(r"D:\项目\REA\REA\重构\老友粉店\runs\W0-mb95-v5-smoke")
OUT.mkdir(parents=True, exist_ok=True)


def info(pg):
    return pg.evaluate("""() => {
      const d=document.documentElement, sh=document.querySelector('.daily-shell');
      const q=(s)=>document.querySelector(s);
      const inn=(s)=>{const e=q(s); if(!e) return null; const r=e.getBoundingClientRect(); const cs=getComputedStyle(e); return {text:(e.innerText||e.textContent||'').trim().slice(0,120),x:Math.round(r.x),y:Math.round(r.y),w:Math.round(r.width),h:Math.round(r.height),vis:cs.visibility,disp:cs.display,op:cs.opacity,fs:cs.fontSize,ov:cs.overflow};};
      return {
        vw:innerWidth,vh:innerHeight,sw:d.scrollWidth,sh:d.scrollHeight,
        bodySW:document.body.scrollWidth,bodySH:document.body.scrollHeight,
        act:sh?.dataset.act,art:sh?.dataset.art,view:sh?.dataset.view,
        shell:inn('.daily-shell'),panel:inn('.daily-v5-cards'),
        selCanvas:q('[data-v5-select-canvas]')?{ready:q('[data-v5-select-canvas]').dataset.v5Ready,issues:q('[data-v5-select-canvas]').dataset.v5Issues||'',w:q('[data-v5-select-canvas]').width,h:q('[data-v5-select-canvas]').height}:null,
         liveCanvas:q('[data-v5-live-canvas]')?{ready:q('[data-v5-live-canvas]').dataset.v5Ready,issues:q('[data-v5-live-canvas]').dataset.v5Issues||'',w:q('[data-v5-live-canvas]').width,h:q('[data-v5-live-canvas]').height}:null,
         eveCanvas:q('[data-v5-evening-canvas]')?{ready:q('[data-v5-evening-canvas]').dataset.v5Ready,issues:q('[data-v5-evening-canvas]').dataset.v5Issues||'',w:q('[data-v5-evening-canvas]').width,h:q('[data-v5-evening-canvas]').height}:null,
         next:inn('.v5-next-hit'),posterBtn:inn('.v5-poster-hit'),
         eveHeadline:inn('[data-flow-headline]'),eveBody:inn('[data-flow-body]'),eveStat:q('[data-flow-stat="served"]')?q('[data-flow-stat="served"]').textContent:null,
        card0:inn('.v5-card-0'),card1:inn('.v5-card-1'),card2:inn('.v5-card-2'),
        name0:inn('.v5-card-0 [data-card-name]'),why0:inn('.v5-card-0 [data-card-why]'),
        deck:inn('.v5-deck-hit'),back:inn('.v5-back-hit'),primary:inn('.v5-primary-hit'),
        closeBtn:inn('[data-live-close]'),paceBtn:inn('[data-live-pace]'),hand:inn('[data-live-hand]'),
        frame:inn('.daily-v5-frame'),liveTop:inn('.daily-live-top'),liveStage:inn('.daily-live-stage'),
        liveText:q('.daily-live-top')?q('.daily-live-top').innerText:null,
      };
    }""")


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
    pg.wait_for_selector('[data-act="flow-pick-card"]', timeout=10000)
    pg.wait_for_function("()=>{const c=document.querySelector('[data-v5-select-canvas]');return !c || c.dataset.v5Ready==='1'}", timeout=10000)
    pg.wait_for_timeout(350)


with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    errs = []
    pg = b.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
    pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    pg.on("console", lambda m: errs.append("console." + m.type + ": " + m.text) if m.type in ("error", "warning") else None)
    enter(pg, 11)
    print("CARDS", json.dumps(info(pg), ensure_ascii=False))
    pg.screenshot(path=str(OUT / "01-select-1440.png"))
    pg.locator('[data-act="flow-pick-card"]').first.click(force=True)
    pg.wait_for_selector("[data-v5-live-canvas]", timeout=15000)
    pg.wait_for_function("()=>{const c=document.querySelector('[data-v5-live-canvas]');return !!c && c.dataset.v5Ready==='1'}", timeout=15000)
    pg.wait_for_timeout(700)
    print("LIVE", json.dumps(info(pg), ensure_ascii=False))
    pg.screenshot(path=str(OUT / "02-live-1440.png"))
    pg.locator("[data-live-close]").click(force=True)
    pg.wait_for_selector("[data-v5-evening-canvas]", timeout=15000)
    pg.wait_for_function("()=>{const c=document.querySelector('[data-v5-evening-canvas]');return !!c && c.dataset.v5Ready==='1'}", timeout=15000)
    pg.wait_for_timeout(500)
    print("EVENING", json.dumps(info(pg), ensure_ascii=False))
    pg.screenshot(path=str(OUT / "03-evening-1440.png"))
    pg.close()

    # mobile landscape (same V5 art, fit by viewport height); portrait shows a rotate prompt.
    mob = b.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1, is_mobile=True, has_touch=True)
    mp = mob.new_page()
    mp.on("pageerror", lambda e: errs.append("mobile pageerror: " + str(e)))
    enter(mp, 11)
    print("MOBILE LANDSCAPE CARDS", json.dumps(info(mp), ensure_ascii=False))
    mp.screenshot(path=str(OUT / "04-select-844x390.png"))
    mp.set_viewport_size({"width": 390, "height": 844})
    mp.wait_for_timeout(350)
    print("MOBILE PORTRAIT PROMPT", json.dumps(info(mp), ensure_ascii=False))
    mp.screenshot(path=str(OUT / "05-rotate-390x844.png"))
    mp.set_viewport_size({"width": 844, "height": 390})
    mp.wait_for_timeout(350)
    mp.locator('[data-act="flow-pick-card"]').first.click(force=True)
    mp.wait_for_selector('[data-flow-act="running"]', timeout=15000)
    mp.wait_for_function("()=>{const c=document.querySelector('[data-v5-live-canvas]');return !c || c.dataset.v5Ready==='1'}", timeout=15000)
    mp.wait_for_timeout(500)
    print("MOBILE LANDSCAPE LIVE", json.dumps(info(mp), ensure_ascii=False))
    mp.screenshot(path=str(OUT / "06-live-844x390.png"))
    mob.close()
    print("ERRORS", json.dumps(errs, ensure_ascii=False))
    b.close()
