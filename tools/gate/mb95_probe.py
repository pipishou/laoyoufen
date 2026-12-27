# -*- coding: utf-8 -*-
"""MB95′ 广西像素风 V5 真实热区探针：不 force，只点用户看得见、点得到的 V5 热区。"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "game" / "data" / "evidence" / "mb95-2026-12-27"


def snap(pg):
    return pg.evaluate(
        """() => {
      const sh=document.querySelector('.daily-shell');
      const c=(s)=>{const e=document.querySelector(s);return e?{ready:e.dataset.v5Ready||'',issues:e.dataset.v5Issues||''}:null;};
      const txt=(s)=>{const e=document.querySelector(s);return e?(e.innerText||e.textContent||'').trim():null;};
      return {act:sh?.dataset.act||null, art:sh?.dataset.art||null,
        select:c('[data-v5-select-canvas]'), live:c('[data-v5-live-canvas]'), evening:c('[data-v5-evening-canvas]'),
        deckRows:document.querySelectorAll('[data-deck-card]').length,
        pace:document.querySelector('[data-live-pace]')?.dataset.pace||null,
        headline:txt('[data-flow-headline]'), body:txt('[data-flow-body]'), served:txt('[data-flow-stat="served"]')};
    }"""
    )


def enter(pg, base, seed=11):
    pg.goto(
        f"{base.rstrip('/')}/?mode=daily&daily=live&seed={seed}&arm=C&livepace=slow",
        wait_until="load",
        timeout=30000,
    )
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_selector('[data-act="flow-to-cards"]', timeout=20000)
    pg.locator('[data-act="flow-to-cards"]').click()
    pg.wait_for_selector(".v5-card-hot", timeout=10000)
    pg.wait_for_function("()=>document.querySelector('[data-v5-select-canvas]')?.dataset.v5Ready==='1'", timeout=15000)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4251/")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    checks = []
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        pg = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        pg.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
        pg.on(
            "console",
            lambda m: errors.append("console.error: " + m.text)
            if m.type == "error" and "/laoyou-api/" not in ((m.location or {}).get("url") or "")
            else None,
        )
        enter(pg, args.url)
        s = snap(pg)
        checks.append({"id": "p01_select_v5_ready", "ok": s["art"] == "v5" and s["act"] == "cards" and s["select"] and s["select"]["ready"] == "1" and not s["select"]["issues"], "detail": s})

        pg.locator(".v5-deck-hit").click()
        pg.wait_for_selector("[data-deck-card]", timeout=10000)
        deck_rows = snap(pg)["deckRows"]
        checks.append({"id": "p02_deck_real_click_12", "ok": deck_rows == 12, "detail": {"deckRows": deck_rows}})
        pg.locator(".daily-deck-back").click()
        pg.wait_for_selector(".v5-card-hot", timeout=10000)
        pg.wait_for_function("()=>document.querySelector('[data-v5-select-canvas]')?.dataset.v5Ready==='1'", timeout=15000)

        pg.locator(".v5-card-hot.v5-card-1").click()
        pg.wait_for_selector("[data-v5-live-canvas]", timeout=15000)
        pg.wait_for_function("()=>document.querySelector('[data-v5-live-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        s = snap(pg)
        checks.append({"id": "p03_card1_real_click_live_v5", "ok": s["act"] == "running" and s["art"] == "v5" and s["live"] and s["live"]["ready"] == "1" and not s["live"]["issues"], "detail": s})

        before = snap(pg)["pace"]
        pg.locator("[data-live-pace]").click()
        pg.wait_for_timeout(350)
        pg.wait_for_function("()=>document.querySelector('[data-v5-live-canvas]')?.dataset.v5Ready==='1'", timeout=10000)
        s = snap(pg)
        checks.append({"id": "p04_pace_real_click_redraw", "ok": before != s["pace"] and s["live"] and s["live"]["ready"] == "1", "detail": {"before": before, "after": s["pace"], "live": s["live"]}})

        pg.locator("[data-live-close]").click()
        pg.wait_for_selector("[data-v5-evening-canvas]", timeout=20000)
        pg.wait_for_function("()=>document.querySelector('[data-v5-evening-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        s = snap(pg)
        checks.append({"id": "p05_close_real_click_evening_v5", "ok": s["act"] == "evening" and s["art"] == "v5" and s["evening"] and s["evening"]["ready"] == "1" and not s["evening"]["issues"], "detail": s})
        checks.append({"id": "p06_evening_real_data_present", "ok": bool(s["headline"] and s["body"] and s["served"]), "detail": {"headline": s["headline"], "body": s["body"], "served": s["served"]}})
        pg.screenshot(path=str(out / "mb95-real-evening.png"))
        browser.close()

    report = {
        "ok": all(c["ok"] for c in checks) and not errors,
        "checks": checks,
        "errors": errors,
        "url": args.url,
    }
    (out / "mb95-probe.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
