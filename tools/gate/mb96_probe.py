# -*- coding: utf-8 -*-
"""MB96′ 探针：V5 牌库页（真实可见热区）+ 无 Canvas / 绘制抛错时的可读旧界面降级。"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "game" / "data" / "evidence" / "mb96-2026-12-28"

NO_CTX = """
(() => {
  const orig = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = function(type, ...args) {
    if (type === '2d' && this.classList && (this.classList.contains('daily-v5-canvas') || this.classList.contains('daily-v5-live-bg'))) return null;
    return orig.call(this, type, ...args);
  };
})();
"""

THROW_FILL = """
(() => {
  const orig = CanvasRenderingContext2D.prototype.fillRect;
  CanvasRenderingContext2D.prototype.fillRect = function(...args) {
    const c = this.canvas;
    if (c && c.classList && (c.classList.contains('daily-v5-canvas') || c.classList.contains('daily-v5-live-bg'))) throw new Error('mb96 forced paint failure');
    return orig.apply(this, args);
  };
})();
"""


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


def snap(pg):
    return pg.evaluate(
        """() => {
      const sh=document.querySelector('.daily-shell');
      const c=(s)=>{const e=document.querySelector(s);return e?{ready:e.dataset.v5Ready||'',issues:e.dataset.v5Issues||'',w:e.width,h:e.height}:null;};
      const rect=(e)=>{if(!e) return null; const b=e.getBoundingClientRect(); return {x:+b.x.toFixed(1),y:+b.y.toFixed(1),w:+b.width.toFixed(1),h:+b.height.toFixed(1)};};
      const vis=(e)=>{if(!e) return false; const c=getComputedStyle(e), r=e.getBoundingClientRect(); return c.display!=='none'&&c.visibility!=='hidden'&&+c.opacity>0.05&&r.width>0&&r.height>0;};
      const deck=document.querySelector('[data-v5-deck-canvas]');
      const oldCard=document.querySelector('button.daily-card[data-card-id]');
      const rows=Array.from(document.querySelectorAll('[data-deck-card]')).map(e=>({id:e.dataset.deckCard||'',avail:e.dataset.deckAvail||'',name:(e.querySelector('[data-deck-name]')?.textContent||'').trim(),lock:(e.querySelector('[data-deck-lock]')?.textContent||'').trim()}));
      return {act:sh?.dataset.act||null, art:sh?.dataset.art||'', fallback:sh?.dataset.v5Fallback||'',
        select:c('[data-v5-select-canvas]'), live:c('[data-v5-live-canvas]'), evening:c('[data-v5-evening-canvas]'),
        deck:c('[data-v5-deck-canvas]'), deckRect:rect(deck), deckBack:rect(document.querySelector('.v5-deck-back-hit')),
        rows:rows, v5canvases:document.querySelectorAll('[data-v5-select-canvas],[data-v5-deck-canvas],[data-v5-live-canvas],[data-v5-evening-canvas]').length,
        oldCardVisible:vis(oldCard), oldCardName:oldCard?(oldCard.querySelector('[data-card-name]')?.textContent||'').trim():'',
        oldLiveVisible:vis(document.querySelector('[data-live-day]')), oldEveningVisible:vis(document.querySelector('[data-flow-stat="served"]')),
        docSW:document.documentElement.scrollWidth, innerWidth:innerWidth};
    }"""
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4252/")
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
        pg.wait_for_selector(".v5-card-hot", timeout=10000)
        pg.wait_for_function("()=>document.querySelector('[data-v5-select-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        s = snap(pg)
        checks.append({"id": "p01_select_v5_ready", "ok": s["art"] == "v5" and s["act"] == "cards" and bool(s["select"]) and s["select"]["ready"] == "1" and not s["select"]["issues"], "detail": {"art": s["art"], "act": s["act"], "select": s["select"]}})

        pg.locator(".v5-deck-hit").click()
        pg.wait_for_selector("[data-v5-deck-canvas]", timeout=10000)
        pg.wait_for_function("()=>document.querySelector('[data-v5-deck-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        s = snap(pg)
        checks.append({"id": "p02_deck_real_click_v5_ready", "ok": s["art"] == "v5" and s["act"] == "deck" and bool(s["deck"]) and s["deck"]["ready"] == "1" and not s["deck"]["issues"], "detail": {"art": s["art"], "act": s["act"], "deck": s["deck"], "deckRect": s["deckRect"], "back": s["deckBack"]}})
        rows = s["rows"]
        avail = sum(1 for r in rows if r["avail"] == "1")
        locked = sum(1 for r in rows if r["avail"] == "0")
        ids_unique = len({r["id"] for r in rows}) == len(rows) and all(r["id"] for r in rows)
        notes_ok = all(r["name"] and (r["avail"] == "1" or r["lock"]) for r in rows)
        checks.append({"id": "p03_deck_real_rows_available_locked", "ok": len(rows) == 12 and ids_unique and notes_ok and avail >= 1 and locked >= 1, "detail": {"rows": len(rows), "unique": ids_unique, "available": avail, "locked": locked, "notes": notes_ok}})
        rect = s["deckRect"] or {}
        # MB97′：V5 三幕改为接管真实视口，桌面 1440×900 下牌库画布由 1200×750 改为满屏 1440×900；
        # 逻辑像素仍是 720×450，CSS 最近邻放大 2×。这是明确的视觉布局变更，不是放宽尺寸。
        checks.append({"id": "p04_deck_canvas_720x450_scaled_1440x900", "ok": s["deck"]["w"] == 720 and s["deck"]["h"] == 450 and abs(rect.get("w", 0) - 1440) < 2 and abs(rect.get("h", 0) - 900) < 2 and s["docSW"] == s["innerWidth"] == 1440, "detail": {"canvas": rect, "docSW": s["docSW"], "innerWidth": s["innerWidth"]}})
        pg.screenshot(path=str(out / "mb96-deck-desktop.png"))

        pg.locator(".v5-deck-back-hit").click()
        pg.wait_for_selector(".v5-card-hot", timeout=10000)
        pg.wait_for_function("()=>document.querySelector('[data-v5-select-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        s = snap(pg)
        checks.append({"id": "p05_deck_back_real_click_returns_select_v5", "ok": s["act"] == "cards" and s["art"] == "v5" and s["deck"] is None and bool(s["select"]) and s["select"]["ready"] == "1" and not s["select"]["issues"], "detail": {"act": s["act"], "art": s["art"], "select": s["select"]}})

        pg.locator(".v5-card-hot.v5-card-1").click()
        pg.wait_for_selector("[data-v5-live-canvas]", timeout=15000)
        pg.wait_for_function("()=>document.querySelector('[data-v5-live-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        s = snap(pg)
        checks.append({"id": "p06_card_real_click_live_v5", "ok": s["act"] == "running" and s["art"] == "v5" and bool(s["live"]) and s["live"]["ready"] == "1" and not s["live"]["issues"], "detail": {"act": s["act"], "art": s["art"], "live": s["live"]}})
        pg.screenshot(path=str(out / "mb96-live-desktop.png"))
        pg.locator("[data-live-close]").click()
        pg.wait_for_selector("[data-v5-evening-canvas]", timeout=20000)
        pg.wait_for_function("()=>document.querySelector('[data-v5-evening-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        s = snap(pg)
        checks.append({"id": "p07_close_real_click_evening_v5", "ok": s["act"] == "evening" and s["art"] == "v5" and bool(s["evening"]) and s["evening"]["ready"] == "1" and not s["evening"]["issues"], "detail": {"act": s["act"], "art": s["art"], "evening": s["evening"]}})
        pg.close()

        for mode, script, cid in [("noctx", NO_CTX, "p08_no_canvas_readable_fallback"), ("throw", THROW_FILL, "p09_paint_throw_readable_fallback")]:
            ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
            ctx.add_init_script(script)
            fp = ctx.new_page()
            fp.on("pageerror", lambda e, m=mode: errors.append(f"pageerror[{m}]: " + str(e)))
            fp.on(
                "console",
                lambda cm, m=mode: errors.append(f"console.error[{m}]: " + cm.text)
                if cm.type == "error" and "/laoyou-api/" not in ((cm.location or {}).get("url") or "")
                else None,
            )
            enter(fp, args.url)
            fp.wait_for_function("()=>document.querySelector('.daily-shell')?.dataset.v5Fallback==='1'", timeout=20000)
            fp.wait_for_selector("button.daily-card[data-card-id]", timeout=10000)
            c1 = snap(fp)
            ok_cards = c1["fallback"] == "1" and c1["art"] == "" and c1["v5canvases"] == 0 and c1["oldCardVisible"] and bool(c1["oldCardName"])
            fp.screenshot(path=str(out / f"mb96-fallback-{mode}-cards.png"))
            fp.locator("button.daily-card[data-card-id]").first.click()
            fp.wait_for_selector("[data-live-day]", timeout=15000)
            fp.wait_for_timeout(250)
            c2 = snap(fp)
            ok_live = c2["fallback"] == "1" and c2["art"] == "" and c2["v5canvases"] == 0 and c2["oldLiveVisible"]
            fp.locator("[data-live-close]").click()
            fp.wait_for_selector('[data-flow-stat="served"]', timeout=20000)
            fp.wait_for_timeout(200)
            c3 = snap(fp)
            ok_eve = c3["fallback"] == "1" and c3["art"] == "" and c3["v5canvases"] == 0 and c3["oldEveningVisible"]
            fp.screenshot(path=str(out / f"mb96-fallback-{mode}-evening.png"))
            checks.append({"id": cid, "ok": ok_cards and ok_live and ok_eve, "detail": {"cards": {"fallback": c1["fallback"], "art": c1["art"], "v5canvases": c1["v5canvases"], "oldCardVisible": c1["oldCardVisible"], "cardName": c1["oldCardName"]}, "live": {"fallback": c2["fallback"], "art": c2["art"], "v5canvases": c2["v5canvases"], "oldLiveVisible": c2["oldLiveVisible"]}, "evening": {"fallback": c3["fallback"], "art": c3["art"], "v5canvases": c3["v5canvases"], "oldEveningVisible": c3["oldEveningVisible"]}}})
            ctx.close()
        browser.close()

    report = {"ok": all(c["ok"] for c in checks) and not errors, "checks": checks, "errors": errors, "url": args.url}
    (out / "mb96-probe.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
