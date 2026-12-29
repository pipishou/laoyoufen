# -*- coding: utf-8 -*-
"""MB102' same-page before/after inject check at landscape 844x390 and desktop 1440x900 (rules must be inert)."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "http://localhost:4266"
OUT = Path(__file__).resolve().parent
CSS = str(OUT.parent.parent / "game" / "src" / "ui" / "classic-v5-portrait.css")

G = r"""() => {
  const q = (s) => { const e = document.querySelector(s); if (!e) return null; const c = getComputedStyle(e);
    return {color:c.color, bg:c.backgroundColor, border:c.borderTopColor, shadow:c.boxShadow, fs:c.fontSize, w:+e.getBoundingClientRect().width.toFixed(1), h:+e.getBoundingClientRect().height.toFixed(1)}; };
  return {pill:q('#topbar button.pill'), cstep:q('#cook .cookstage .cstep'), chip:q('#tray .chips .chip'), goal:q('#hud .guide-goal'), cta:q('.guide-goal .gg-cta'), dish:q('#cook .opdish .dishmore')};
}"""

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    out = []
    for (w, h, mobile) in [(844, 390, True), (1440, 900, False)]:
        ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, is_mobile=mobile, has_touch=mobile)
        pg = ctx.new_page()
        pg.goto(BASE + "/?mode=classic&seed=11", wait_until="load", timeout=30000)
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
        before = pg.evaluate(G)
        pg.add_style_tag(path=CSS)
        pg.wait_for_timeout(400)
        after = pg.evaluate(G)
        diffs = {}
        for k in before:
            if before[k] is None or after[k] is None:
                diffs[k] = {"base": before[k], "with": after[k]}
                continue
            d = {f: (before[k][f], after[k][f]) for f in before[k] if before[k][f] != after[k][f]}
            if d:
                diffs[k] = d
        out.append({"viewport": [w, h], "before": before, "after": after, "diffs": diffs})
        ctx.close()
    b.close()
    print(json.dumps(out, ensure_ascii=False, indent=1))
