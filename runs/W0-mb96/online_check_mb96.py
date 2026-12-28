# -*- coding: utf-8 -*-
"""MB96 online check: deployed bytes equal local dist, then a fresh Chromium
walks the real flow from site choice to V5 cards -> V5 deck -> V5 live -> V5 evening.
No mocks, no route mutations, no force clicks.
"""
import datetime
import hashlib
import json
import sys
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
BASE_DIR_URL = "http://8.134.86.249/laoyoufen/"
DIST = ROOT / "game" / "dist"
API_MARK = "/laoyou-api/"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check_online_bytes() -> dict:
    rows = []
    for f in sorted(p for p in DIST.rglob("*") if p.is_file()):
        rel = f.relative_to(DIST).as_posix()
        local = f.read_bytes()
        req = urllib.request.Request(
            BASE_DIR_URL + rel + "?mb96check=" + str(int(datetime.datetime.now().timestamp())),
            headers={"Cache-Control": "no-cache"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            online = resp.read()
            status = resp.status
        rows.append({
            "path": rel,
            "status": status,
            "bytes": len(local),
            "same": sha(local) == sha(online),
            "local_sha256": sha(local),
            "online_sha256": sha(online),
        })
    index = (DIST / "index.html").read_text(encoding="utf-8")
    js = sorted(p.name for p in (DIST / "assets").glob("index-*.js"))
    css = sorted(p.name for p in (DIST / "assets").glob("index-*.css"))
    return {
        "checked": len(rows),
        "same": sum(1 for r in rows if r["same"]),
        "rows": rows,
        "index_names_deployed_js": any(n in index for n in js),
        "index_names_deployed_css": any(n in index for n in css),
        "local_index_assets": js + css,
    }


def snap(pg):
    return pg.evaluate(
        """() => {
      const sh=document.querySelector('.daily-shell');
      const c=(s)=>{const e=document.querySelector(s);return e?{ready:e.dataset.v5Ready||'',issues:e.dataset.v5Issues||''}:null;};
      const txt=(s)=>{const e=document.querySelector(s);return e?(e.innerText||e.textContent||'').trim():null;};
      const hit=(s)=>{const e=document.querySelector(s);if(!e)return null;const r=e.getBoundingClientRect();return {w:Math.round(r.width),h:Math.round(r.height)};};
      return {act:sh?.dataset.act||null, art:sh?.dataset.art||null,
        select:c('[data-v5-select-canvas]'), live:c('[data-v5-live-canvas]'),
        deck:c('[data-v5-deck-canvas]'), evening:c('[data-v5-evening-canvas]'),
        deckRows:document.querySelectorAll('[data-deck-card]').length,
        deckLocked:document.querySelectorAll('[data-deck-card][data-deck-avail="0"]').length,
        deckUnlocked:document.querySelectorAll('[data-deck-card][data-deck-avail="1"]').length,
        pace:document.querySelector('[data-live-pace]')?.dataset.pace||null,
        headline:txt('[data-flow-headline]'), body:txt('[data-flow-body]'), served:txt('[data-flow-stat="served"]'),
        deckBackHit:hit('.v5-deck-back-hit')};
    }"""
    )


def main() -> int:
    rec = {
        "url": BASE_DIR_URL + "?mode=daily&daily=live&seed=165&arm=C&livepace=fast",
        "started_at": datetime.datetime.now().isoformat(timespec="seconds"),
    }
    rec["deployed"] = check_online_bytes()
    page_errors, console_errors, bad_non_api, api_rows, reqs = [], [], [], [], []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        rec["browser"] = "Chromium " + browser.version
        ctx = browser.new_context(
            viewport={"width": 1440, "height": 900},
            device_scale_factor=1,
            locale="zh-CN",
            accept_downloads=True,
        )
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: page_errors.append(str(e)[:500]))

        def on_console(m):
            if m.type == "error":
                loc = str((m.location or {}).get("url") or "")
                item = {"text": m.text[:320], "url": loc[:260]}
                if API_MARK not in loc:
                    console_errors.append(item)

        pg.on("console", on_console)

        def on_response(r):
            url = r.url
            if API_MARK in url:
                api_rows.append({"status": r.status, "url": url[:260]})
            elif r.status >= 400:
                bad_non_api.append({"status": r.status, "url": url[:260]})

        pg.on("response", on_response)
        pg.on("request", lambda r: reqs.append(r.url))
        pg.goto(rec["url"], wait_until="load", timeout=45000)
        pg.wait_for_selector(".sitecard", timeout=30000)
        pg.locator('[data-site="alley"]').click()
        pg.wait_for_selector("[data-chips] .chip", timeout=8000)
        pg.locator("[data-chips] .chip").first.click()
        pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
        pg.locator("[data-open]").click()
        pg.wait_for_selector('[data-act="flow-to-cards"]', timeout=20000)
        pg.locator('[data-act="flow-to-cards"]').click()
        pg.wait_for_selector(".v5-card-hot", timeout=10000)
        pg.wait_for_function("()=>document.querySelector('[data-v5-select-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        pg.wait_for_timeout(300)
        s1 = snap(pg)
        pg.screenshot(path=str(OUT / "W0-online-mb96-select.png"))
        rec["select"] = s1

        pg.locator(".v5-deck-hit").click()
        pg.wait_for_selector("[data-v5-deck-canvas]", timeout=10000)
        pg.wait_for_function("()=>document.querySelector('[data-v5-deck-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        pg.wait_for_timeout(300)
        d1 = snap(pg)
        pg.screenshot(path=str(OUT / "W0-online-mb96-deck.png"))
        rec["deck"] = d1

        pg.locator(".v5-deck-back-hit").click()
        pg.wait_for_selector(".v5-card-hot", timeout=10000)
        pg.wait_for_function("()=>document.querySelector('[data-v5-select-canvas]')?.dataset.v5Ready==='1'", timeout=15000)

        pg.locator(".v5-card-hot.v5-card-1").click()
        pg.wait_for_selector("[data-v5-live-canvas]", timeout=15000)
        pg.wait_for_function("()=>document.querySelector('[data-v5-live-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        pg.wait_for_timeout(300)
        s2 = snap(pg)
        pg.screenshot(path=str(OUT / "W0-online-mb96-live.png"))
        rec["live"] = s2

        before_pace = s2["pace"]
        pg.locator("[data-live-pace]").click()
        pg.wait_for_timeout(300)
        pg.wait_for_function("()=>document.querySelector('[data-v5-live-canvas]')?.dataset.v5Ready==='1'", timeout=10000)
        s3 = snap(pg)
        rec["pace"] = {"before": before_pace, "after": s3["pace"], "live": s3["live"]}

        pg.locator("[data-live-close]").click()
        pg.wait_for_selector("[data-v5-evening-canvas]", timeout=20000)
        pg.wait_for_function("()=>document.querySelector('[data-v5-evening-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        pg.wait_for_timeout(300)
        s4 = snap(pg)
        pg.screenshot(path=str(OUT / "W0-online-mb96-evening.png"))
        rec["evening"] = s4
        rec["page_errors"] = page_errors
        rec["console_errors_non_api"] = console_errors
        rec["bad_responses_non_api"] = bad_non_api
        rec["api_request_count"] = len(api_rows)
        rec["api_rows"] = api_rows[:40]
        rec["api_non_2xx"] = [x for x in api_rows if not (200 <= x["status"] < 400)]
        rec["requests_total"] = len(reqs)
        browser.close()

    d = rec["deployed"]
    rec["ok"] = bool(
        d["checked"] > 0 and d["checked"] == d["same"]
        and d["index_names_deployed_js"] and d["index_names_deployed_css"]
        and s1["art"] == "v5" and s1["act"] == "cards" and s1["select"] and s1["select"]["ready"] == "1" and not s1["select"]["issues"]
        and d1["art"] == "v5" and d1["act"] == "deck" and d1["deck"] and d1["deck"]["ready"] == "1" and not d1["deck"]["issues"]
        and d1["deckRows"] == 12 and d1["deckLocked"] > 0 and d1["deckUnlocked"] > 0
        and d1["deckBackHit"] and d1["deckBackHit"]["w"] > 40 and d1["deckBackHit"]["h"] > 20
        and s2["art"] == "v5" and s2["act"] == "running" and s2["live"] and s2["live"]["ready"] == "1" and not s2["live"]["issues"]
        and rec["pace"]["before"] != rec["pace"]["after"] and rec["pace"]["live"] and rec["pace"]["live"]["ready"] == "1"
        and s4["art"] == "v5" and s4["act"] == "evening" and s4["evening"] and s4["evening"]["ready"] == "1" and not s4["evening"]["issues"]
        and bool(s4.get("headline") and s4.get("body") and s4.get("served"))
        and not page_errors and not console_errors and not bad_non_api and not rec["api_non_2xx"]
    )
    rec["finished_at"] = datetime.datetime.now().isoformat(timespec="seconds")
    (OUT / "W0-online-mb96.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {
        k: rec[k]
        for k in (
            "ok", "browser", "deployed", "select", "deck", "live", "pace", "evening",
            "page_errors", "console_errors_non_api", "bad_responses_non_api",
            "api_request_count", "api_non_2xx", "requests_total",
        )
    }
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if rec["ok"] else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        import traceback
        traceback.print_exc()
        print("W0_ONLINE_FAIL:", repr(e))
        sys.exit(3)
