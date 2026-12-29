# -*- coding: utf-8 -*-
"""MB102' inertness check: how many rules of classic-v5-portrait.css actually match any element at a given viewport."""
import json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "http://localhost:4266"
OUT = Path(__file__).resolve().parent
CSS = str(OUT.parent.parent / "game" / "src" / "ui" / "classic-v5-portrait.css")

COUNT_JS = r"""() => {
  const sheets = [...document.styleSheets];
  const sheet = sheets[sheets.length - 1];           // the injected portrait sheet (added last)
  const matched = [], total = [];
  const walk = (rs, media) => { for (const r of rs) {
    if (!r.selectorText && r.cssRules) { walk(r.cssRules, r.conditionText || media); continue; }
    if (!r.selectorText) continue;
    total.push(r.selectorText);
    try { if (document.querySelectorAll(r.selectorText).length) matched.push({sel: r.selectorText, n: document.querySelectorAll(r.selectorText).length, media: media || ''}); } catch(e){}
  } };
  walk(sheet.cssRules, '');
  const mq = {portrait640: matchMedia('(orientation: portrait) and (max-width: 640px)').matches, w: innerWidth, h: innerHeight};
  return {href: sheet.href, total: total.length, matched: matched.length, rules: matched.map(m => m.sel + ' x' + m.n + ' @' + m.media), mq};
}"""


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        res = []
        for (w, h, mobile) in [(390, 844, True), (360, 740, True), (412, 915, True), (844, 390, True), (1024, 768, False), (1440, 900, False), (640, 900, True), (641, 900, True)]:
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
            pg.add_style_tag(path=CSS)
            pg.wait_for_timeout(300)
            r = pg.evaluate(COUNT_JS)
            r["viewport"] = [w, h]
            res.append(r)
            ctx.close()
        b.close()
        print(json.dumps(res, ensure_ascii=False, indent=1))


main()
