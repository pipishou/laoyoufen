# -*- coding: utf-8 -*-
"""MB108′ 快速真界面核验：四料手操入口在 desktop / portrait / landscape 都能打开并点完四步。"""
import json, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:4276"
EVID = OUT.parents[1] / "game" / "data" / "evidence" / "mb108-2026-12-30"
EVID.mkdir(parents=True, exist_ok=True)


def enter(browser, w, h, mobile=False):
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile)
    p = ctx.new_page()
    errs = []
    p.on("pageerror", lambda e: errs.append(str(e)))
    p.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" and "/laoyou-api/" not in ((m.location or {}).get("url") or "") and "laoyou-api" not in m.text else None)
    p.goto(BASE + "/?mode=classic&seed=11", wait_until="load", timeout=30000)
    p.wait_for_selector(".sitecard", timeout=25000)
    p.locator('[data-site="alley"]').click()
    p.wait_for_selector("[data-chips] .chip", timeout=8000)
    p.locator("[data-chips] .chip").first.click()
    p.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    p.locator("[data-open]").click()
    p.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    p.wait_for_timeout(800)
    return ctx, p, errs


SNAP = """() => {
  const q=s=>document.querySelector(s);
  const box=e=>{ if(!e) return null; const r=e.getBoundingClientRect(); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),right:+r.right.toFixed(1),bottom:+r.bottom.toFixed(1)}; };
  const d=q('#cookmanual-dialog'); const ov=q('.cookmanual-overlay');
  const tb=q('#topbar');
  const tr=q('#cook > #cookmanual .cookmanual-trigger');
  const fb=q('#datahud .cookmanual-data-trigger');
  const dk=q('#phone-dock .cookmanual-trigger');
  return {
    skin: document.documentElement.dataset.classicSkin || null,
    stage: document.documentElement.dataset.stage || null,
    triggerPrimary: {box:box(tr), display: tr?getComputedStyle(tr).display:null},
    triggerFallback: {box:box(fb), display: fb?getComputedStyle(fb).display:null},
    triggerDock: {box:box(dk), display: dk?getComputedStyle(dk).display:null, row: dk?dk.closest('.pd-row')?.className:null},
    overlay: {hidden: ov?ov.hidden:null, box:box(ov), bg: ov?getComputedStyle(ov).backgroundColor:null},
    dialog: d?{id:d.id, status:d.dataset.status, canTap:d.dataset.canTap, box:box(d), bg:getComputedStyle(d).backgroundColor, border:getComputedStyle(d).borderTopWidth+' '+getComputedStyle(d).borderTopStyle+' '+getComputedStyle(d).borderTopColor, sw:d.scrollWidth, cw:d.clientWidth, sh:d.scrollHeight, ch:d.clientHeight}:null,
    title: (q('#cookmanual-title')||{}).textContent||'',
    notice: (q('#cookmanual-notice')||{}).textContent||'',
    status: (q('#cookmanual-dialog .cookmanual-status')||{}).textContent||'',
    progress: (q('#cookmanual-dialog .cookmanual-progress')||{}).getAttribute?q('#cookmanual-dialog .cookmanual-progress').getAttribute('aria-valuenow'):null,
    fill: q('.cookmanual-progress-fill')?q('.cookmanual-progress-fill').style.width:null,
    verdict: (q('.cookmanual-verdict')||{}).textContent||'',
    feedback: (q('.cookmanual-feedback')||{}).textContent||'',
    close: box(q('.cookmanual-close')),
    btns: [...document.querySelectorAll('#cookmanual-dialog [data-cook-manual]')].map(b=>{const r=b.getBoundingClientRect();return {id:b.dataset.cookManual,name:(b.querySelector('.cookmanual-btn-name')||{}).textContent||'',st:(b.querySelector('.cookmanual-btn-state')||{}).textContent||'',state:b.dataset.state,disabled:b.disabled,aria:b.getAttribute('aria-pressed'),box:{w:+r.width.toFixed(1),h:+r.height.toFixed(1),y:+r.y.toFixed(1)},sw:b.scrollWidth,cw:b.clientWidth,shadow:getComputedStyle(b).boxShadow};}),
    active: document.activeElement?document.activeElement.className:null,
    topbar: tb?{sw:tb.scrollWidth,cw:tb.clientWidth,tight:tb.dataset.tight}:null,
    docSW: document.documentElement.scrollWidth, vw: innerWidth, vh: innerHeight,
  };
}"""


def open_entry(pg, name):
    if name == "portrait":
        pg.locator("[data-hud-data]").click()
        pg.wait_for_timeout(350)
        fb = pg.locator("#datahud .cookmanual-data-trigger")
        fb.scroll_into_view_if_needed()
        return fb
    if name == "landscape":
        if pg.locator("#phone-dock .cookmanual-trigger").count():
            if pg.locator("[data-dock-toggle]").count():
                pg.locator("[data-dock-toggle]").click()
                pg.wait_for_timeout(350)
            return pg.locator("#phone-dock .cookmanual-trigger")
    return pg.locator("#cook > #cookmanual .cookmanual-trigger")


with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    out = {}
    for name, w, h, mobile in [("desktop", 1440, 900, False), ("portrait", 390, 844, True), ("landscape", 844, 390, True)]:
        ctx, pg, errs = enter(b, w, h, mobile)
        rec = {"errs": errs}
        rec["home"] = pg.evaluate(SNAP)
        pg.screenshot(path=str(EVID / f"mb108-{name}-home.png"))
        entry = open_entry(pg, name)
        rec["entryFound"] = entry.count()
        rec["entryBox"] = pg.evaluate(SNAP)
        entry.first.click()
        pg.wait_for_timeout(350)
        rec["idle"] = pg.evaluate(SNAP)
        pg.screenshot(path=str(EVID / f"mb108-{name}-idle.png"))
        # close with Escape
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(250)
        rec["afterEsc"] = {"hidden": pg.evaluate("()=>document.querySelector('.cookmanual-overlay').hidden"), "active": pg.evaluate("()=>document.activeElement?.className||''")}
        # open shop
        pill = pg.locator("[data-openpill]")
        if pill.count() and not pill.is_disabled():
            try:
                pill.click(timeout=5000)
            except Exception:
                # portrait may have datahud covering; close datahud if it is open
                pg.keyboard.press("Escape")
                pg.wait_for_timeout(200)
        rec["opened"] = pg.evaluate("()=>document.querySelector('[data-openpill]').textContent||''")
        # wait for first bowl: poll the panel's own state by reopening periodically
        can = False
        for _ in range(30):
            pg.wait_for_timeout(600)
            # open portraits need datahud; for desktop/landscape the trigger is clickable
            try:
                if name == "portrait":
                    pg.locator("[data-hud-data]").click(timeout=1500)
                    pg.wait_for_timeout(250)
                    t = pg.locator("#datahud .cookmanual-data-trigger")
                elif name == "landscape":
                    t = pg.locator("#phone-dock .cookmanual-trigger")
                else:
                    t = pg.locator("#cook > #cookmanual .cookmanual-trigger")
                t.first.click(timeout=2500)
                pg.wait_for_timeout(250)
                if pg.evaluate("()=>document.querySelector('#cookmanual-dialog')?.dataset.canTap") == "1":
                    can = True
                    break
                pg.keyboard.press("Escape")
                pg.wait_for_timeout(150)
            except Exception:
                try:
                    pg.keyboard.press("Escape")
                except Exception:
                    pass
        rec["canTap"] = can
        if not can:
            # try opening directly once more for a snapshot
            rec["stuck"] = pg.evaluate(SNAP)
        else:
            rec["cooking"] = pg.evaluate(SNAP)
            pg.screenshot(path=str(EVID / f"mb108-{name}-cooking.png"))
            steps = []
            for mid in ["soup.sourbamboo", "soup.douchi", "soup.garlic", "soup.chili"]:
                pg.locator(f'#cookmanual-dialog [data-cook-manual="{mid}"]').click()
                pg.wait_for_timeout(200)
                s = pg.evaluate(SNAP)
                steps.append({"after": mid, "status": s["status"], "progress": s["progress"], "fill": s["fill"], "verdict": s["verdict"], "feedback": s["feedback"], "btns": [(b["id"], b["state"], b["disabled"], b["box"]["w"], b["box"]["h"]) for b in s["btns"]], "dialog": s["dialog"]})
                if mid == "soup.sourbamboo":
                    pg.screenshot(path=str(EVID / f"mb108-{name}-step1.png"))
                if mid == "soup.chili":
                    pg.screenshot(path=str(EVID / f"mb108-{name}-done.png"))
            rec["steps"] = steps
            pg.locator(".cookmanual-close").click()
            pg.wait_for_timeout(250)
            rec["afterClose"] = {"hidden": pg.evaluate("()=>document.querySelector('.cookmanual-overlay').hidden"), "active": pg.evaluate("()=>document.activeElement?.className||''"), "expanded": pg.evaluate("()=>document.querySelector('[data-cookmanual-open]')?.getAttribute('aria-expanded')")}
        rec["finalErrs"] = errs
        out[name] = rec
        ctx.close()
    b.close()
    (OUT / "inspect-panel.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    for n, r in out.items():
        print("==", n, "errs=", len(r["errs"]), "entryFound=", r.get("entryFound"), "canTap=", r.get("canTap"))
        for k in ("home", "idle", "cooking"):
            s = r.get(k)
            if not s: continue
            print(" ", k, "skin", s["skin"], "stage", s["stage"], "topTrigger", s["triggerPrimary"]["box"], "fb", s["triggerFallback"]["box"], "dock", s["triggerDock"]["box"], "row", s["triggerDock"]["row"], "topbar", s["topbar"])
            if s["dialog"]:
                print("    dialog", s["dialog"], "title", s["title"], "status", s["status"], "progress", s["progress"], "verdict", s["verdict"], "close", s["close"], "docSW", s["docSW"], s["vw"])
                for bb in s["btns"]:
                    print("     ", bb)
        if r.get("steps"):
            for st in r["steps"]:
                print("   step", st["after"], "p", st["progress"], "fill", st["fill"], "verdict", st["verdict"], "fb", st["feedback"])
        if r.get("afterClose"):
            print("  afterClose", r["afterClose"])
        if r.get("finalErrs"):
            print("  ERRS", r["finalErrs"][:5])
