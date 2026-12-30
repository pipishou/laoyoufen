# -*- coding: utf-8 -*-
import sys, json
from pathlib import Path
from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

ROOT = Path(r"D:\项目\REA\REA\重构\老友粉店")
sys.path.insert(0, str(ROOT / "tools" / "gate"))
import framediff_probe as fd  # noqa: E402

OUT = ROOT / "runs" / "W0-mb110"
BASE = "http://localhost:4278/?mode=classic"
SHOP_PIN = fd.STATES[[s.name for s in fd.STATES].index("shop")].script

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
    ctx.add_init_script(fd.SEED_PIN)
    pg = ctx.new_page()
    pg.goto(BASE, wait_until="load", timeout=30000)
    pg.evaluate("window.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))")
    pg.wait_for_selector("#game canvas", timeout=15000)
    pg.wait_for_timeout(1200)
    fd.wait_fonts(pg)
    fd.enter_and_pin(pg, "shop")
    pg.evaluate(fd.COUNT_REFRESH)
    pg.evaluate(fd.PIN)
    pg.wait_for_timeout(200)
    pg.evaluate(SHOP_PIN)
    pg.wait_for_timeout(200)
    pg.evaluate(fd.REFRESH_ONCE)
    pg.wait_for_timeout(300)
    pg.evaluate(fd.AFTER_REFRESH)
    pg.evaluate("() => document.querySelector('[data-tab=\"recipe\"]')?.click()")
    pg.wait_for_selector(".modal:not([hidden]) [data-tab2]", timeout=5000)
    pg.wait_for_timeout(300)
    pg.evaluate("() => document.querySelector('[data-tab2=\"shop\"]')?.click()")
    pg.wait_for_timeout(450)
    fd.wait_fonts(pg, 1500)
    print("settle", fd.settle(pg, ".pane[data-pane='shop']"))
    print("active", pg.evaluate("() => { const a=document.activeElement; return {tag:a&&a.tagName, cls:a&&a.className, id:a&&a.id, fv:a&&a.matches(':focus-visible'), html:a&&a.outerHTML.slice(0,160)}; }"))
    print("focused", pg.evaluate("() => [...document.querySelectorAll(':focus, :focus-visible')].map(e=>({tag:e.tagName,cls:e.className,id:e.id,outline:getComputedStyle(e).outline,shadow:getComputedStyle(e).boxShadow}))"))
    print("scroll", pg.evaluate("() => { const mb=document.querySelector('.modalbody'); const p=document.querySelector('.pane[data-pane=\"shop\"]'); const box=document.querySelector('.modalbox'); return {mbTop:mb&&mb.scrollTop, winY:window.scrollY, paneRect:p&&p.getBoundingClientRect().toJSON(), boxRect:box&&box.getBoundingClientRect().toJSON()}; }"))
    pg.locator(".pane[data-pane='shop']").screenshot(path=str(OUT / "framediff-shop-on.png"))
    pg.evaluate("() => document.activeElement && document.activeElement.blur && document.activeElement.blur()")
    pg.wait_for_timeout(300)
    pg.locator(".pane[data-pane='shop']").screenshot(path=str(OUT / "framediff-shop-blur.png"))
    print("blur vs base bbox", ImageChops.difference(Image.open(OUT / "framediff-shop-blur.png").convert("RGB"), Image.open(ROOT / "game/data/evidence/framediff/framediff_probe/baseline/shop/1440x900.png").convert("RGB")).getbbox())
    pg.evaluate("""() => { const w=document.querySelector('#hud .modal:not([hidden])'); if(w){ w.removeAttribute('role'); w.removeAttribute('aria-modal'); w.removeAttribute('aria-label'); w.removeAttribute('tabindex'); } document.querySelectorAll('#hud .modal [role],#hud .modal [aria-label],#hud .modal [aria-selected],#hud .modal [aria-controls],#hud .modal [aria-labelledby],#hud .modal [id]').forEach(e=>{ if(e.id && /^pane-|^mtab-/.test(e.id)) e.removeAttribute('id'); ['role','aria-label','aria-selected','aria-controls','aria-labelledby'].forEach(a=>e.removeAttribute(a)); }); }""")
    pg.wait_for_timeout(300)
    pg.locator(".pane[data-pane='shop']").screenshot(path=str(OUT / "framediff-shop-noaria.png"))
    print("noaria vs base bbox", ImageChops.difference(Image.open(OUT / "framediff-shop-noaria.png").convert("RGB"), Image.open(ROOT / "game/data/evidence/framediff/framediff_probe/baseline/shop/1440x900.png").convert("RGB")).getbbox())
    print("noaria rect", pg.evaluate("() => { const p=document.querySelector('.pane[data-pane=\"shop\"]'); const b=document.querySelector('.modalbox'); return {p:p.getBoundingClientRect().toJSON(), b:b.getBoundingClientRect().toJSON()}; }"))
    pg.add_style_tag(content="html[data-classic-skin='v5'] #hud .modal :focus-visible, html[data-classic-skin='v5'] #hud .modal .mtabs button:focus-visible, html[data-classic-skin='v5'] #hud .modal .mclose:focus-visible { outline: none !important; box-shadow: none !important; }")
    pg.wait_for_timeout(300)
    pg.locator(".pane[data-pane='shop']").screenshot(path=str(OUT / "framediff-shop-nofocus.png"))
    print("focus neutralized bbox", ImageChops.difference(Image.open(OUT / "framediff-shop-on.png").convert("RGB"), Image.open(OUT / "framediff-shop-nofocus.png").convert("RGB")).getbbox())
    print("nofocus vs base bbox", ImageChops.difference(Image.open(OUT / "framediff-shop-nofocus.png").convert("RGB"), Image.open(ROOT / "game/data/evidence/framediff/framediff_probe/baseline/shop/1440x900.png").convert("RGB")).getbbox())
    pg.evaluate("() => { for (const l of document.querySelectorAll('link[rel=stylesheet]')) { if (l.href.includes('classic-v5-a11y')) l.disabled = true; } }")
    pg.wait_for_timeout(300)
    pg.locator(".pane[data-pane='shop']").screenshot(path=str(OUT / "framediff-shop-off.png"))
    print("hit", pg.evaluate("() => { const p=document.querySelector('.pane[data-pane=\"shop\"]'); const r=p.getBoundingClientRect(); return [5, 400, 805, 809, 817].map(y=>{ const e=document.elementFromPoint(r.left+500, r.top+y); return {y, tag:e&&e.tagName, cls:e&&String(e.className).slice(0,60), html:e&&e.outerHTML.slice(0,120)}; }); }"))
    b.close()

a = Image.open(OUT / "framediff-shop-on.png").convert("RGB")
c = Image.open(OUT / "framediff-shop-off.png").convert("RGB")
base = Image.open(ROOT / "game/data/evidence/framediff/framediff_probe/baseline/shop/1440x900.png").convert("RGB")
print("sizes", a.size, c.size, base.size)
print("on/off bbox", ImageChops.difference(a, c).getbbox())
print("on vs base bbox", ImageChops.difference(a, base).getbbox())
print("off vs base bbox", ImageChops.difference(c, base).getbbox())
