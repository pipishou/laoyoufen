# -*- coding: utf-8 -*-
"""W0 MB91 online check: real deployed site, clean Chromium, human click path.
Records whether the new live FX canvas mounts and emits real state after entering business."""
import json, sys, datetime
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "http://8.134.86.249/laoyoufen/"
OUT = Path(__file__).resolve().parent
console_errors, page_errors, responses_bad, expected_api = [], [], [], []


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        ver = browser.version
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=1, locale="zh-CN")
        pg = ctx.new_page()
        pg.on("console", lambda m: (expected_api if ("/laoyou-api/" in str(m.location.get("url") or "") or "/daily" in str(m.location.get("url") or "")) else console_errors).append({"text": m.text[:240], "url": str(m.location.get("url") or "")[:200]}) if m.type == "error" else None)
        pg.on("pageerror", lambda e: page_errors.append(str(e)[:400]))
        pg.on("response", lambda r: (expected_api if "/laoyou-api/" in r.url else responses_bad).append({"status": r.status, "url": r.url[:200]}) if r.status >= 400 else None)
        t0 = datetime.datetime.now().isoformat(timespec="seconds")
        pg.goto(BASE, wait_until="load", timeout=40000)
        pg.wait_for_selector(".sitecard", timeout=30000)
        pg.locator(".sitecard").first.click()
        pg.wait_for_selector("[data-chips] .chip", timeout=12000)
        pg.wait_for_timeout(350)
        pg.locator("[data-chips] .chip").first.click()
        pg.wait_for_timeout(350)
        pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=20000)
        pg.locator("[data-open]").first.click()
        pg.wait_for_selector('[data-flow="daily"]', timeout=20000)
        pg.wait_for_function("()=>{const r=document.querySelector('[data-flow=\"daily\"]');return !!r&&r.dataset.act==='morning'}", timeout=15000)
        cta = pg.locator('[data-flow-cta="to-cards"]').first
        cta.wait_for(state="visible", timeout=9000)
        cta.click()
        pg.wait_for_function("()=>{const r=document.querySelector('[data-flow=\"daily\"]');return !!r&&r.dataset.act==='cards'}", timeout=9000)
        pg.wait_for_selector("button.daily-card[data-card-id]", timeout=12000)
        pg.wait_for_timeout(300)
        pg.locator("button.daily-card[data-card-id]").first.click()
        pg.wait_for_function("()=>{const r=document.querySelector('[data-flow=\"daily\"]');return !!r&&r.dataset.flowLive==='1'}", timeout=12000)
        pg.wait_for_timeout(6000)
        pg.screenshot(path=str(OUT / "W0-online-live.png"))
        live = pg.evaluate("""()=>{
          const r=document.querySelector('[data-flow="daily"]');
          const c=document.querySelector('canvas[data-live-fx]');
          const a=c?c.getAttributeNames().reduce((o,k)=>{o[k]=c.getAttribute(k);return o},{},{}):null;
          return {act:r?r.dataset.act:null, flowLive:r?r.dataset.flowLive:null,
            fxCanvas:!!c, fxAttrs:a, canvasCount:document.querySelectorAll('canvas').length,
            head:(document.body.innerText||'').replace(/\\s+/g,' ').slice(0,220)};
        }""")
        rec = {"url": BASE, "started_at": t0, "finished_at": datetime.datetime.now().isoformat(timespec="seconds"),
               "browser": "Chromium " + ver, "viewport": "390x844 mobile touch, fresh context",
               "live": live, "screenshot": str(OUT / "W0-online-live.png"),
               "pageerrors": page_errors, "console_errors_non_api": console_errors,
               "bad_responses_non_api": responses_bad, "expected_api_noise_count": len(expected_api)}
        (OUT / "W0-online-browser.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(rec, ensure_ascii=False, indent=1))
        browser.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("W0_ONLINE_FAIL:", repr(e))
        sys.exit(3)
