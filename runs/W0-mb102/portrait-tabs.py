# -*- coding: utf-8 -*-
"""MB102' probe: modal tab geometry + guard styles after injecting the portrait stylesheet.

Usage: python -X utf8 runs/W0-mb102/portrait-tabs.py --w 390 --h 844 [--css game/src/ui/classic-v5-portrait.css]
       [--shot portrait-after-recipe-390.png] [--url-query "mode=classic&seed=11"] [--no-mobile]
Read-only against preview 4266; the stylesheet is injected via add_style_tag (dist untouched).
"""
import argparse, json
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "http://localhost:4266"
OUT = Path(__file__).resolve().parent

MODAL_JS = r"""() => {
  const out = [];
  for (const m of document.querySelectorAll('#hud .modal')) {
    if (m.hidden || getComputedStyle(m).display === 'none') continue;
    const tabs = m.querySelector('.mtabs');
    const btns = tabs ? [...tabs.querySelectorAll('button')] : [];
    out.push({
      cls: m.className, id: m.id, tabSel: tabs ? tabs.querySelector('button.on') ? (tabs.querySelector('button.on').innerText) : '' : '',
      tabs: tabs ? {sw: tabs.scrollWidth, cw: tabs.clientWidth, sl: tabs.scrollLeft, more: tabs.getAttribute('data-more-right'),
        rect: [Math.round(tabs.getBoundingClientRect().x), Math.round(tabs.getBoundingClientRect().y), Math.round(tabs.getBoundingClientRect().width), Math.round(tabs.getBoundingClientRect().height)]} : null,
      btns: btns.map(b => ({t: b.innerText, x: Math.round(b.getBoundingClientRect().x), w: Math.round(b.getBoundingClientRect().width), h: Math.round(b.getBoundingClientRect().height), r: Math.round(b.getBoundingClientRect().right), fs: getComputedStyle(b).fontSize})),
    });
  }
  return out;
}"""

GUARD_JS = r"""() => {
  const q = (s) => { const e = document.querySelector(s); if (!e) return null; const c = getComputedStyle(e), r = e.getBoundingClientRect();
    return {x:+r.x.toFixed(1), y:+r.y.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1), color:c.color, bg:c.backgroundColor, border:c.borderTopColor, shadow:c.boxShadow, fs:c.fontSize, transform:c.transform}; };
  const st = document.querySelector('#stage'); const sr = st.getBoundingClientRect(); const sc = getComputedStyle(st);
  return {skin: document.documentElement.getAttribute('data-classic-skin'),
    stage: {x:+sr.x.toFixed(1), y:+sr.y.toFixed(1), w:+sr.width.toFixed(1), h:+sr.height.toFixed(1), transform: sc.transform},
    pill: q('#topbar button.pill'), cstep: q('#cook .cookstage .cstep'), chip: q('#tray .chips .chip'), cta: q('.guide-goal .gg-cta'), goal: q('#hud .guide-goal'),
    cw: document.documentElement.clientWidth, ch: document.documentElement.clientHeight};
}"""


def run(a):
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        mobile = not a.no_mobile
        ctx = b.new_context(viewport={"width": a.w, "height": a.h}, device_scale_factor=1, is_mobile=mobile, has_touch=mobile)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(BASE + "/?" + a.query, wait_until="load", timeout=30000)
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
        if a.css:
            pg.add_style_tag(path=a.css)
            pg.wait_for_timeout(400)
        guard = pg.evaluate(GUARD_JS)
        pg.screenshot(path=str(OUT / (a.shot or "portrait-tabs-shot.png")))
        pg.locator('#bottombar [data-tab="recipe"]').click()
        pg.wait_for_timeout(700)
        modals = pg.evaluate(MODAL_JS)
        shots = []
        if a.shot:
            pg.screenshot(path=str(OUT / a.shot.replace(".png", "-recipe.png")))
            shots.append(a.shot.replace(".png", "-recipe.png"))
        # walk every visible tab button in the recipe modal's tab bar to make sure none is unreachable
        seen = []
        if modals:
            tabs = pg.locator('#hud .modal:not([hidden]) .mtabs button')
            n = tabs.count()
            for i in range(n):
                t = tabs.nth(i)
                try:
                    t.scroll_into_view_if_needed(timeout=2000)
                    t.click(timeout=3000)
                    pg.wait_for_timeout(350)
                    seen.append({"i": i, "label": t.inner_text().strip(), "ok": True, "sl": pg.evaluate("()=>document.querySelector('#hud .modal:not([hidden]) .mtabs').scrollLeft")})
                except Exception as e:
                    seen.append({"i": i, "label": t.inner_text().strip(), "ok": False, "err": str(e)[:120]})
        print(json.dumps({"viewport": [a.w, a.h], "css": a.css, "errs": errs, "guard": guard, "modals": modals, "tabsWalk": seen}, ensure_ascii=False, indent=1))
        ctx.close(); b.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--css", default=None)
    ap.add_argument("--w", type=int, default=390)
    ap.add_argument("--h", type=int, default=844)
    ap.add_argument("--shot", default=None)
    ap.add_argument("--query", default="mode=classic&seed=11")
    ap.add_argument("--no-mobile", action="store_true")
    run(ap.parse_args())
