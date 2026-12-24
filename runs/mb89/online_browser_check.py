# -*- coding: utf-8 -*-
"""MB89' W0 online check: open the LIVE site in a clean Chromium profile,
click once through the real player path (mouse hit, no debug exits, no storage injection),
and record screenshots + console/page errors + visible readings."""
import json, sys, time, datetime
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "http://8.134.86.249/laoyoufen/"
OUT = Path(__file__).resolve().parent / "evidence"
OUT.mkdir(parents=True, exist_ok=True)
console_errors, page_errors, responses_bad, expected_api = [], [], [], []
steps = []


def shot(pg, name):
    p = OUT / name
    pg.screenshot(path=str(p))
    return str(p)


def click_center(pg, sel, label):
    el = pg.locator(sel).first
    el.wait_for(state="visible", timeout=20000)
    el.scroll_into_view_if_needed(timeout=4000)
    box = el.bounding_box(timeout=4000)
    if not box:
        raise RuntimeError("no box " + sel)
    txt = ""
    try:
        txt = (el.inner_text(timeout=2000) or "").strip().replace("\n", " | ")[:120]
    except Exception:
        pass
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    pg.mouse.click(x, y)
    steps.append({"label": label, "selector": sel, "text": txt, "clicked_xy": [round(x, 1), round(y, 1)], "at": datetime.datetime.now().isoformat(timespec="seconds")})
    return txt


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        ver = browser.version
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN")
        pg = ctx.new_page()

        def on_console(msg):
            if msg.type != "error":
                return
            try:
                loc = str(msg.location.get("url") or "")
            except Exception:
                loc = ""
            rec = {"text": msg.text[:300], "loc": loc[:220]}
            if "/laoyou-api/" in loc or "/laoyou-api/" in msg.text or "/daily" in loc or "/daily" in msg.text or "/line" in loc or "/line" in msg.text:
                expected_api.append(rec)
            else:
                console_errors.append(rec)

        def on_response(r):
            if r.status >= 400:
                rec = {"status": r.status, "url": r.url[:220]}
                if "/laoyou-api/" in r.url:
                    expected_api.append(rec)
                else:
                    responses_bad.append(rec)

        pg.on("console", on_console)
        pg.on("pageerror", lambda e: page_errors.append(str(e)[:400]))
        pg.on("response", on_response)
        t0 = datetime.datetime.now().isoformat(timespec="seconds")
        pg.goto(BASE, wait_until="load", timeout=40000)
        pg.wait_for_selector(".sitecard", timeout=30000)
        s1 = shot(pg, "online-01-start.png")
        steps.append({"label": "页面打开", "url": pg.url, "title": pg.title(), "at": datetime.datetime.now().isoformat(timespec="seconds")})
        click_center(pg, ".sitecard", "选一处铺面（第一张可见铺面卡）")
        pg.wait_for_selector("[data-chips] .chip", timeout=12000)
        pg.wait_for_timeout(350)
        click_center(pg, "[data-chips] .chip", "选一个可见配置项")
        pg.wait_for_timeout(350)
        pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=20000)
        open_text = click_center(pg, "[data-open]", "点开门")
        pg.wait_for_selector('[data-flow="daily"]', timeout=20000)
        pg.wait_for_function("()=>{const r=document.querySelector('[data-flow=\"daily\"]');return !!r&&r.dataset.act==='morning'}", timeout=15000)
        pg.wait_for_timeout(400)
        s2 = shot(pg, "online-02-morning.png")
        morning_text = pg.evaluate("()=>{const r=document.querySelector('[data-flow=\"daily\"]');return (r?r.innerText:'').slice(0,400)}")
        cta = pg.locator('[data-flow-cta="to-cards"]').first
        cta.wait_for(state="visible", timeout=9000)
        cta_text = click_center(pg, '[data-flow-cta="to-cards"]', "晨报底部继续按钮")
        pg.wait_for_function("()=>{const r=document.querySelector('[data-flow=\"daily\"]');return !!r&&r.dataset.act==='cards'}", timeout=9000)
        pg.wait_for_selector("button.daily-card[data-card-id]", timeout=12000)
        pg.wait_for_timeout(300)
        s3 = shot(pg, "online-03-cards.png")
        card_text = click_center(pg, "button.daily-card[data-card-id]", "选第一张今日牌")
        pg.wait_for_function("()=>{const r=document.querySelector('[data-flow=\"daily\"]');return !!r&&r.dataset.flowLive==='1'}", timeout=12000)
        pg.wait_for_timeout(5000)
        s4 = shot(pg, "online-04-live.png")
        live = pg.evaluate("""()=>{
          const r=document.querySelector('[data-flow="daily"]');
          const txt = (sel)=>{const e=document.querySelector(sel);return e?(e.innerText||'').trim().slice(0,200):null};
          const vis = Array.from(document.querySelectorAll('[data-live-talk],[data-live-money],[data-live-amo]')).filter(e=>{const b=e.getBoundingClientRect();return b.width>0&&b.height>0}).length;
          return {act:r?r.dataset.act:null, flowLive:r?r.dataset.flowLive:null, rootText:(document.body.innerText||'').replace(/\\s+/g,' ').slice(0,700), liveNodes:vis, canvas:document.querySelectorAll('canvas').length};
        }""")
        rec = {
            "url": BASE, "started_at": t0, "finished_at": datetime.datetime.now().isoformat(timespec="seconds"),
            "browser": "Chromium " + ver, "viewport": "1440x900", "profile": "fresh context (no storage injection, no debug exits)",
            "steps": steps, "open_button_text": open_text, "morning_text": morning_text, "cta_text": cta_text, "card_text": card_text,
            "live": live, "screenshots": [s1, s2, s3, s4],
            "pageerrors": page_errors, "console_errors_non_api": console_errors, "bad_responses_non_api": responses_bad,
            "expected_api_noise": expected_api,
        }
        (OUT / "online-browser.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({k: rec[k] for k in ("url", "browser", "open_button_text", "cta_text", "card_text", "live", "pageerrors", "console_errors_non_api", "bad_responses_non_api")}, ensure_ascii=False, indent=1))
        print("expected_api_noise count =", len(expected_api))
        browser.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("ONLINE_BROWSER_FAIL:", repr(e))
        sys.exit(3)
