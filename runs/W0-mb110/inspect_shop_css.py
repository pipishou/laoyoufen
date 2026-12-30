# -*- coding: utf-8 -*-
from pathlib import Path
from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

BASE = "http://localhost:4278"
OUT = Path(r"D:\项目\REA\REA\重构\老友粉店\runs\W0-mb110")

def enter(pg):
    pg.goto(BASE + "/?mode=classic&seed=11", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(650)
    pg.evaluate("() => document.querySelector('[data-tab=\"recipe\"]')?.click()")
    pg.wait_for_selector(".modal:not([hidden]) [data-tab2]", timeout=5000)
    pg.evaluate("() => document.querySelector('[data-tab2=\"shop\"]')?.click()")
    pg.wait_for_timeout(500)

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    enter(pg)
    pg.locator(".pane[data-pane='shop']").screenshot(path=str(OUT / "shop-a11y-on.png"))
    pg.evaluate("() => { for (const l of document.querySelectorAll('link[rel=stylesheet]')) { if (l.href.includes('classic-v5-a11y')) l.disabled = true; } }")
    pg.wait_for_timeout(300)
    pg.locator(".pane[data-pane='shop']").screenshot(path=str(OUT / "shop-a11y-off.png"))
    b.close()

a = Image.open(OUT / "shop-a11y-on.png").convert("RGB")
c = Image.open(OUT / "shop-a11y-off.png").convert("RGB")
d = ImageChops.difference(a, c)
print("a11y on/off diff bbox:", d.getbbox())
base = Image.open(Path(r"D:\项目\REA\REA\重构\老友粉店\game\data\evidence\framediff\framediff_probe\baseline\shop\1440x900.png")).convert("RGB")
print("on vs base bbox:", ImageChops.difference(a, base).getbbox())
print("off vs base bbox:", ImageChops.difference(c, base).getbbox())
print("sizes", a.size, c.size, base.size)
