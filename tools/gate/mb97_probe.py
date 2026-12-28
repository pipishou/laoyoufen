# -*- coding: utf-8 -*-
"""MB97′ 探针：V5 手机真实视口/可触控件、晨报同壳、classic 的 V5 底皮与整店底图。"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "game" / "data" / "evidence" / "mb97-2026-12-28"


def enter_daily(pg, base, seed=11):
    pg.goto(
        f"{base.rstrip('/')}/?mode=daily&daily=live&seed={seed}&arm=C&livepace=slow",
        wait_until="load",
        timeout=30000,
    )
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_selector('[data-act="flow-to-cards"]', timeout=20000)
    pg.locator('[data-act="flow-to-cards"]').click()
    pg.wait_for_selector(".v5-card-hot", timeout=10000)


def enter_classic(pg, base, seed=11):
    pg.goto(f"{base.rstrip('/')}/?mode=classic&seed={seed}", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(500)


DAILY_SNAP = """(tag) => {
  const d=document.documentElement, sh=document.querySelector('.daily-shell');
  const rect=(s)=>{const e=document.querySelector(s); if(!e) return null; const r=e.getBoundingClientRect(), cs=getComputedStyle(e); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),fs:cs.fontSize,disp:cs.display,vis:cs.visibility};};
  const cv=(s)=>{const e=document.querySelector(s); if(!e) return null; const r=e.getBoundingClientRect(); return {ready:e.dataset.v5Ready||'',issues:e.dataset.v5Issues||'',bw:e.width,bh:e.height,x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1)};};
  return {vw:innerWidth,vh:innerHeight,sw:d.scrollWidth,v5Stage:d.dataset.v5Stage||'',act:sh?.dataset.act||'',art:sh?.dataset.art||'',
    stage:rect('#stage'),canvas:cv('[data-v5-select-canvas]')||cv('[data-v5-deck-canvas]')||cv('[data-v5-live-canvas]')||cv('[data-v5-evening-canvas]'),
    deck:rect('.v5-deck-hit'),back:rect('.v5-back-hit'),primary:rect('.v5-primary-hit'),close:rect('[data-live-close]'),pace:rect('[data-live-pace]'),
    next:rect('.v5-next-hit'),morning:rect('.daily-v5-morning'),morningBg:document.querySelector('.daily-shell[data-act="morning"]')?getComputedStyle(document.querySelector('.daily-v5-morning')).backgroundColor:''};
}"""

CLASSIC_SNAP = """() => {
  const d=document.documentElement;
  const rect=(s)=>{const e=document.querySelector(s); if(!e) return null; const r=e.getBoundingClientRect(); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1)};};
  const cv=document.querySelector('.classic-v5-bg');
  const top=document.querySelector('#topbar'), bot=document.querySelector('#bottombar');
  return {vw:innerWidth,vh:innerHeight,sw:d.scrollWidth,skin:d.dataset.classicSkin||'',stage:rect('#stage'), bg:rect('.classic-v5-bg'),
    bgReady:cv?.dataset.v5Ready||'', bgIssues:cv?.dataset.v5Issues||'', topBg:top?getComputedStyle(top).backgroundColor:'', botBg:bot?getComputedStyle(bot).backgroundColor:'',
    tabs:document.querySelectorAll('#bottombar [data-tab]').length, logo:document.querySelector('#topbar .logo')?.textContent?.trim()||'', sitecard:!!document.querySelector('.sitecard')};
}"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4260/")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    checks = []
    errors = []

    def add(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})
        print(("PASS " if ok else "FAIL ") + cid, json.dumps(detail, ensure_ascii=False))

    def hook(page, tag):
        page.on("pageerror", lambda e, t=tag: errors.append(f"{t} pageerror: {e}"))
        page.on(
            "console",
            lambda m, t=tag: errors.append(f"{t} console.error: {m.text}")
            if m.type == "error" and "/laoyou-api/" not in ((m.location or {}).get("url") or "")
            else None,
        )

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)

        # --- desktop daily: full V5 viewport + deck + morning = V5 paper ---
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        pg = ctx.new_page()
        hook(pg, "desktop-daily")
        enter_daily(pg, args.url)
        pg.wait_for_function("()=>document.querySelector('[data-v5-select-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        pg.wait_for_timeout(250)
        s = pg.evaluate(DAILY_SNAP, "select")
        add("d01_v5_stage_fills_viewport", s["v5Stage"] == "1" and s["stage"]["w"] == 1440 and s["stage"]["h"] == 900 and s["canvas"]["w"] == 1440 and s["canvas"]["h"] == 900 and not s["canvas"]["issues"], {"stage": s["stage"], "canvas": s["canvas"]})
        pg.screenshot(path=str(out / "mb97-daily-select-1440.png"))

        pg.locator(".v5-deck-hit").click()
        pg.wait_for_selector("[data-v5-deck-canvas]", timeout=10000)
        pg.wait_for_function("()=>document.querySelector('[data-v5-deck-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        pg.wait_for_timeout(200)
        s = pg.evaluate(DAILY_SNAP, "deck")
        rows = pg.locator("[data-deck-card]").count()
        add("d02_deck_still_v5_full_viewport", s["act"] == "deck" and s["v5Stage"] == "1" and s["canvas"]["w"] == 1440 and s["canvas"]["h"] == 900 and rows == 12 and not s["canvas"]["issues"], {"act": s["act"], "canvas": s["canvas"], "rows": rows})
        pg.locator(".v5-deck-back-hit").click()
        pg.wait_for_selector(".v5-card-1", timeout=10000)
        pg.wait_for_function("()=>document.querySelector('[data-v5-select-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        pg.locator(".v5-card-1").click()
        pg.wait_for_selector("[data-v5-live-canvas]", timeout=15000)
        pg.wait_for_function("()=>document.querySelector('[data-v5-live-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        pg.wait_for_timeout(450)
        before = pg.locator("[data-live-pace]").get_attribute("data-pace")
        pg.locator("[data-live-pace]").click()
        pg.wait_for_timeout(250)
        after = pg.locator("[data-live-pace]").get_attribute("data-pace")
        s = pg.evaluate(DAILY_SNAP, "live")
        add("d03_live_and_pace_real_click", s["act"] == "running" and s["v5Stage"] == "1" and s["canvas"]["w"] == 1440 and s["canvas"]["h"] == 900 and before != after and not s["canvas"]["issues"], {"act": s["act"], "paceBefore": before, "paceAfter": after, "canvas": s["canvas"]})
        pg.screenshot(path=str(out / "mb97-daily-live-1440.png"))
        pg.locator("[data-live-close]").click()
        pg.wait_for_selector("[data-v5-evening-canvas]", timeout=15000)
        pg.wait_for_function("()=>document.querySelector('[data-v5-evening-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        pg.wait_for_timeout(250)
        pg.locator(".v5-next-hit").click()
        pg.wait_for_selector(".daily-v5-morning", timeout=15000)
        pg.wait_for_timeout(300)
        s = pg.evaluate(DAILY_SNAP, "morning")
        add("d04_morning_back_to_paper_shell", s["act"] == "morning" and s["art"] == "v5" and s["v5Stage"] == "" and s["morning"] is not None and s["morning"]["w"] > 700 and "251" in s["morningBg"], {"act": s["act"], "art": s["art"], "v5Stage": s["v5Stage"], "morning": s["morning"], "bg": s["morningBg"]})
        pg.screenshot(path=str(out / "mb97-daily-morning-1440.png"))
        ctx.close()

        # --- 844×390 landscape phone: 624×390 canvas, 44px real DOM actions ---
        ctx = browser.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1, is_mobile=True, has_touch=True)
        mp = ctx.new_page()
        hook(mp, "land-844")
        enter_daily(mp, args.url)
        mp.wait_for_function("()=>document.querySelector('[data-v5-select-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        mp.wait_for_timeout(250)
        s = mp.evaluate(DAILY_SNAP, "select")
        add("m01_landscape_stage_is_real_viewport", s["v5Stage"] == "1" and s["stage"]["w"] == 844 and s["stage"]["h"] == 390 and abs(s["canvas"]["w"] - 624) <= 1 and abs(s["canvas"]["h"] - 390) <= 1 and abs(s["canvas"]["x"] - 110) <= 1 and not s["canvas"]["issues"], {"stage": s["stage"], "canvas": s["canvas"]})
        acts = [s["deck"], s["back"], s["primary"]]
        add("m02_select_actions_44px_and_15px_text", all(a and a["h"] >= 44 and a["fs"] == "15px" for a in acts), {"deck": s["deck"], "back": s["back"], "primary": s["primary"]})
        mp.screenshot(path=str(out / "mb97-daily-select-844x390.png"))
        mp.locator(".v5-card-1").click()
        mp.wait_for_selector("[data-v5-live-canvas]", timeout=15000)
        mp.wait_for_function("()=>document.querySelector('[data-v5-live-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        mp.wait_for_timeout(350)
        s = mp.evaluate(DAILY_SNAP, "live")
        add("m03_live_real_click_and_actions", s["act"] == "running" and s["canvas"]["w"] == 624 and s["close"] and s["close"]["h"] >= 44 and s["close"]["fs"] == "15px" and s["pace"] and s["pace"]["h"] >= 44 and s["pace"]["fs"] == "15px" and not s["canvas"]["issues"], {"canvas": s["canvas"], "close": s["close"], "pace": s["pace"]})
        mp.screenshot(path=str(out / "mb97-daily-live-844x390.png"))
        before = mp.locator("[data-live-pace]").get_attribute("data-pace")
        mp.locator("[data-live-pace]").click()
        mp.wait_for_timeout(200)
        after = mp.locator("[data-live-pace]").get_attribute("data-pace")
        add("m04_mobile_pace_real_tap", before != after, {"before": before, "after": after})
        mp.locator("[data-live-close]").click()
        mp.wait_for_selector("[data-v5-evening-canvas]", timeout=15000)
        mp.wait_for_function("()=>document.querySelector('[data-v5-evening-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        mp.wait_for_timeout(250)
        s = mp.evaluate(DAILY_SNAP, "evening")
        add("m05_evening_next_action_readable", s["act"] == "evening" and s["next"] and s["next"]["h"] >= 44 and s["next"]["fs"] == "15px" and not s["canvas"]["issues"], {"canvas": s["canvas"], "next": s["next"]})
        mp.screenshot(path=str(out / "mb97-daily-evening-844x390.png"))

        mp.set_viewport_size({"width": 390, "height": 844})
        mp.wait_for_timeout(250)
        prompt = mp.evaluate("""() => {const sh=document.querySelector('.daily-shell'); const first=sh?.firstElementChild; return {v5Stage:document.documentElement.dataset.v5Stage||'', after:getComputedStyle(sh,'::after').content, childDisplay:first?getComputedStyle(first).display:'', sw:document.documentElement.scrollWidth, iw:innerWidth};}""")
        add("m06_portrait_shows_rotate_prompt", prompt["after"] and "横过来" in prompt["after"] and prompt["childDisplay"] == "none" and prompt["sw"] == prompt["iw"], prompt)
        mp.screenshot(path=str(out / "mb97-daily-rotate-390x844.png"))
        ctx.close()

        # --- 667×375 narrower landscape phone ---
        ctx = browser.new_context(viewport={"width": 667, "height": 375}, device_scale_factor=1, is_mobile=True, has_touch=True)
        sp = ctx.new_page()
        hook(sp, "land-667")
        enter_daily(sp, args.url)
        sp.wait_for_function("()=>document.querySelector('[data-v5-select-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        s = sp.evaluate(DAILY_SNAP, "select")
        acts = [s["deck"], s["back"], s["primary"]]
        add("m07_667x375_canvas_and_actions", s["v5Stage"] == "1" and abs(s["canvas"]["w"] - 600) <= 1 and abs(s["canvas"]["h"] - 375) <= 1 and all(a and a["h"] >= 44 for a in acts) and s["sw"] == 667, {"canvas": s["canvas"], "acts": acts, "sw": s["sw"]})
        ctx.close()

        # --- classic desktop: same shop backdrop, skin, real HUD untouched ---
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        cp = ctx.new_page()
        hook(cp, "classic-desktop")
        enter_classic(cp, args.url)
        c = cp.evaluate(CLASSIC_SNAP)
        add("c01_classic_backdrop_v5_ready", c["skin"] == "v5" and c["bgReady"] == "1" and not c["bgIssues"] and c["bg"] and c["bg"]["w"] >= c["stage"]["w"] and c["bg"]["h"] >= c["stage"]["h"], c)
        add("c02_classic_real_hud_still_present", c["tabs"] == 6 and bool(c["logo"]) and not c["sitecard"] and c["topBg"] == "rgb(27, 42, 48)" and "251" in c["botBg"], c)
        cp.screenshot(path=str(out / "mb97-classic-desktop.png"))
        ctx.close()

        # --- classic landscape: backdrop still centered, no V5 stage hijack ---
        ctx = browser.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1)
        lp = ctx.new_page()
        hook(lp, "classic-land")
        enter_classic(lp, args.url)
        c = lp.evaluate(CLASSIC_SNAP)
        add("c03_classic_landscape_backdrop_and_skin", c["skin"] == "v5" and c["bgReady"] == "1" and not c["bgIssues"] and c["bg"] and c["bg"]["w"] >= c["stage"]["w"] and c["bg"]["h"] >= c["stage"]["h"] and c["stage"]["h"] == 390 and c["sw"] == 844, c)
        lp.screenshot(path=str(out / "mb97-classic-land.png"))
        ctx.close()

        browser.close()

    ok = all(c["ok"] for c in checks) and not errors
    result = {"ok": ok, "url": args.url, "checks": checks, "errors": errors}
    (out / "mb97-probe.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"RESULT ok={ok} checks={sum(1 for c in checks if c['ok'])}/{len(checks)} errors={len(errors)}")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
