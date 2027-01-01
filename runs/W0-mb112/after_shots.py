# -*- coding: utf-8 -*-
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(r"D:\项目\REA\REA\重构\老友粉店\runs\W0-mb112\after")
OUT.mkdir(parents=True, exist_ok=True)
BASE = "http://localhost:4280"
report = {}

def snap(pg, name):
    pg.wait_for_timeout(700)
    pg.screenshot(path=str(OUT / f"{name}.png"), full_page=False)
    report[name] = pg.evaluate("""() => {
      const r = (s) => { const e=document.querySelector(s); if(!e) return null; const b=e.getBoundingClientRect(); const c=getComputedStyle(e); return {x:+b.x.toFixed(1),y:+b.y.toFixed(1),w:+b.width.toFixed(1),h:+b.height.toFixed(1),objectFit:c.objectFit,objectPosition:c.objectPosition}; };
      const tb=document.querySelector('#topbar');
      return {
        skin: document.documentElement.dataset.classicSkin || null,
        docW: document.documentElement.scrollWidth, innerW: innerWidth,
        bg: r('.classic-v5-bg'), topbar: r('#topbar'),
        topbarTight: tb ? tb.hasAttribute('data-tight') : null,
        topbarSW: tb ? tb.scrollWidth : null, topbarCW: tb ? tb.clientWidth : null,
        text: (document.body.innerText || '').trim().slice(0, 400)
      };
    }""")

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    for label, vp, mobile in [("desktop", {"width": 1440, "height": 900}, False), ("portrait", {"width": 390, "height": 844}, True)]:
        ctx = b.new_context(viewport=vp, is_mobile=mobile, has_touch=mobile, device_scale_factor=2 if mobile else 1)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(f"{BASE}/?mode=classic&seed=11", wait_until="load", timeout=30000)
        pg.wait_for_selector(".sitecard", timeout=25000)
        pg.locator('[data-site="alley"]').click()
        pg.wait_for_selector("[data-chips] .chip", timeout=8000)
        pg.locator("[data-chips] .chip").first.click()
        pg.wait_for_function("() => { const b=document.querySelector('[data-open]'); return !!b && !b.disabled; }", timeout=15000)
        pg.locator("[data-open]").click()
        pg.wait_for_function("() => !document.querySelector('.sitecard')", timeout=15000)
        pg.wait_for_timeout(1800)
        snap(pg, f"{label}-classic-hud-prep")
        # 干净店景（关闭两张引导卡）以展示竖屏铺满效果
        if label == "portrait":
            for txt in ("先关掉", "不用教了"):
                try:
                    pg.get_by_text(txt, exact=True).first.click(timeout=1200)
                    pg.wait_for_timeout(250)
                except Exception:
                    pass
            snap(pg, "portrait-classic-clean")
        report[f"{label}-errs"] = errs
        ctx.close()
    b.close()
(OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({k: v for k, v in report.items() if k.endswith("errs") or k.endswith("error")}, ensure_ascii=False))
