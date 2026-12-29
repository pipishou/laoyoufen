# -*- coding: utf-8 -*-
"""MB102' guard matrix: portrait (390/360/412) with CSS, landscape 844x390, desktop 1440x900, daily (no classic skin).

Read-only against preview 4266; CSS injected via add_style_tag only.
"""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "http://localhost:4266"
OUT = Path(__file__).resolve().parent
CSS = str(OUT.parent.parent / "game" / "src" / "ui" / "classic-v5-portrait.css")

GUARD_JS = r"""() => {
  const q = (s) => { const e = document.querySelector(s); if (!e) return null; const c = getComputedStyle(e), r = e.getBoundingClientRect();
    return {x:+r.x.toFixed(1), y:+r.y.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1), color:c.color, bg:c.backgroundColor, border:c.borderTopColor, shadow:c.boxShadow, fs:c.fontSize}; };
  const st = document.querySelector('#stage'); const sr = st ? st.getBoundingClientRect() : null; const sc = st ? getComputedStyle(st) : null;
  return {skin: document.documentElement.getAttribute('data-classic-skin'),
    stage: sr ? {x:+sr.x.toFixed(1), y:+sr.y.toFixed(1), w:+sr.width.toFixed(1), h:+sr.height.toFixed(1), transform: sc.transform} : null,
    pill: q('#topbar button.pill'), cstep: q('#cook .cookstage .cstep'), chip: q('#tray .chips .chip'), goal: q('#hud .guide-goal'),
    cta: q('.guide-goal .gg-cta'), x: q('.guide-goal .gg-x'), skip: q('.guide-goal .gg-skip'), dishmore: q('#cook .opdish .dishmore'),
    cw: document.documentElement.clientWidth, ch: document.documentElement.clientHeight};
}"""

ENTER = """(pg) => {
  pg.wait_for_selector('.sitecard', timeout: 25000);
  pg.locator('[data-site="alley"]').click();
  pg.wait_for_selector('[data-chips] .chip', timeout: 8000);
  pg.locator('[data-chips] .chip').first.click();
  pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout: 15000);
  pg.locator('[data-open]').click();
  pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout: 15000);
  pg.wait_for_timeout(900);
  const btn = pg.locator('[data-openpill]');
  if (btn.count() && !btn.is_disabled()) { btn.click(); pg.wait_for_timeout(1600); }
}"""


def klass(w, h, mobile):
    return {"width": w, "height": h}


with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    out = []
    # 1) classic: portrait matrix + landscape + desktop, with and without CSS
    cases = [
        ("portrait-390", 390, 844, True),
        ("portrait-360", 360, 740, True),
        ("portrait-412", 412, 915, True),
        ("landscape-844", 844, 390, True),
        ("desktop-1440", 1440, 900, False),
    ]
    for name, w, h, mobile in cases:
        res = {}
        for tagged in (False, True):
            ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, is_mobile=mobile, has_touch=mobile)
            pg = ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(BASE + "/?mode=classic&seed=11", wait_until="load", timeout=30000)
            pg.evaluate(ENTER, None) if False else None
            # inline enter flow (cannot pass pg as arg cleanly)
            pg.wait_for_selector(".sitecard", timeout=25000)
            pg.locator('[data-site="alley"]').click()
            pg.wait_for_selector("[data-chips] .chip", timeout=8000)
            pg.locator("[data-chips] .chip").first.click()
            pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
            pg.locator("[data-open]").click()
            pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
            pg.wait_for_timeout(900)
            btn = pg.locator("[data-openpill]")
            if btn.count() and not btn.is_disabled():
                btn.click()
                pg.wait_for_timeout(1600)
            if tagged:
                pg.add_style_tag(path=CSS)
                pg.wait_for_timeout(400)
            g = pg.evaluate(GUARD_JS)
            res["with" if tagged else "base"] = g
            res.setdefault("errs", []).extend(errs)
            if tagged and name.startswith("portrait"):
                pg.screenshot(path=str(OUT / ("portrait-after-%s.png" % name.split("-")[1])))
            ctx.close()
        out.append({"case": name, "res": res})
    # 2) daily mode at 390x844 with CSS injected: classic guard must not bind
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(BASE + "/?mode=daily", wait_until="load", timeout=30000)
    pg.wait_for_timeout(2500)
    pg.add_style_tag(path=CSS)
    pg.wait_for_timeout(400)
    sels = ['#topbar button.pill', '#cook .cookstage .cstep', '#tray .chips .chip', '#hud .guide-goal', '#hud .modal .mtabs button', '#cook .opdish .dishmore']
    dm = pg.evaluate("""(sels) => {
      const hits = {}; for (const s of sels) hits[s] = document.querySelectorAll(s).length;
      const anyMatched = [];
      for (const s of document.styleSheets) { let rules; try { rules = s.cssRules; } catch(e){ continue; }
        const walk = (rs) => { for (const r of rs) { if (!r.selectorText && r.cssRules) { walk(r.cssRules); continue; } if (!r.selectorText) continue;
          try { if (r.selectorText.includes('data-classic-skin') && document.querySelector(r.selectorText)) anyMatched.push(r.selectorText); } catch(e){} } };
        walk(rules); }
      return {skin: document.documentElement.getAttribute('data-classic-skin'), hits, anyMatched: anyMatched.length, url: location.search};
    }""", sels)
    out.append({"case": "daily-390", "res": {"daily": dm, "errs": errs}})
    ctx.close()
    b.close()
    print(json.dumps(out, ensure_ascii=False, indent=1))
