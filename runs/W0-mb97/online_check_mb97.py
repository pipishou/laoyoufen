# -*- coding: utf-8 -*-
"""MB97 online check: deployed bytes equal local dist; a fresh Chromium checks
(a) default daily fills the real viewport and still plays cards -> live -> pace -> evening,
(b) classic shows the V5 shop backdrop and paper/ink skin while keeping its real HUD/tabs.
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
    stamp = str(int(datetime.datetime.now().timestamp()))
    for f in sorted(p for p in DIST.rglob("*") if p.is_file()):
        rel = f.relative_to(DIST).as_posix()
        local = f.read_bytes()
        req = urllib.request.Request(
            BASE_DIR_URL + rel + "?mb97check=" + stamp,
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


DAILY_SNAP = """() => {
  const sh=document.querySelector('.daily-shell');
  const rect=(s)=>{const e=document.querySelector(s); if(!e) return null; const r=e.getBoundingClientRect(); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1)};};
  const cv=(s)=>{const e=document.querySelector(s); return e?{ready:e.dataset.v5Ready||'',issues:e.dataset.v5Issues||''}:null;};
  const txt=(s)=>{const e=document.querySelector(s);return e?(e.innerText||e.textContent||'').trim():null;};
  return {vw:innerWidth,vh:innerHeight,act:sh?.dataset.act||null,art:sh?.dataset.art||null,
    stage:rect('#stage'), frame:rect('.daily-v5-frame'), canvas:rect('[data-v5-live-canvas]'),
    select:cv('[data-v5-select-canvas]'),live:cv('[data-v5-live-canvas]'),evening:cv('[data-v5-evening-canvas]'),
    pace:document.querySelector('[data-live-pace]')?.dataset.pace||null,
    headline:txt('[data-flow-headline]'),body:txt('[data-flow-body]'),served:txt('[data-flow-stat="served"]')};
}"""

CLASSIC_SNAP = """() => {
  const d=document.documentElement;
  const rect=(s)=>{const e=document.querySelector(s); if(!e) return null; const r=e.getBoundingClientRect(); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1)};};
  const cv=document.querySelector('.classic-v5-bg');
  const top=document.querySelector('#topbar'), bot=document.querySelector('#bottombar');
  return {vw:innerWidth,vh:innerHeight,sw:d.scrollWidth,skin:d.dataset.classicSkin||'',stage:rect('#stage'),bg:rect('.classic-v5-bg'),
    bgReady:cv?.dataset.v5Ready||'',bgIssues:cv?.dataset.v5Issues||'',
    topBg:top?getComputedStyle(top).backgroundColor:'',botBg:bot?getComputedStyle(bot).backgroundColor:'',
    tabs:document.querySelectorAll('#bottombar [data-tab]').length,
    logo:document.querySelector('#topbar .logo')?.textContent?.trim()||'',
    sitecard:!!document.querySelector('.sitecard')};
}"""


def enter_classic(pg, base, seed=11):
    pg.goto(f"{base.rstrip('/')}/?mode=classic&seed={seed}", wait_until="load", timeout=45000)
    pg.wait_for_selector(".sitecard", timeout=30000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_function("()=>document.querySelector('.classic-v5-bg')?.dataset.v5Ready==='1'", timeout=15000)


def hook_page(pg, page_errors, console_errors, bad_non_api, api_rows, reqs):
    pg.on("pageerror", lambda e: page_errors.append(str(e)[:500]))

    def on_console(m):
        if m.type == "error":
            loc = str((m.location or {}).get("url") or "")
            if API_MARK not in loc:
                console_errors.append({"text": m.text[:320], "url": loc[:260]})

    def on_response(r):
        url = r.url
        if API_MARK in url:
            api_rows.append({"status": r.status, "url": url[:260]})
        elif r.status >= 400:
            bad_non_api.append({"status": r.status, "url": url[:260]})

    pg.on("console", on_console)
    pg.on("response", on_response)
    pg.on("request", lambda r: reqs.append(r.url))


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

        # (a) default daily: true-viewport V5 shell and real interactions
        ctx_d = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, locale="zh-CN")
        pg = ctx_d.new_page()
        hook_page(pg, page_errors, console_errors, bad_non_api, api_rows, reqs)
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
        s1 = pg.evaluate(DAILY_SNAP)
        pg.screenshot(path=str(OUT / "W0-online-mb97-select.png"))
        rec["select"] = s1

        pg.locator(".v5-card-hot.v5-card-1").click()
        pg.wait_for_selector("[data-v5-live-canvas]", timeout=15000)
        pg.wait_for_function("()=>document.querySelector('[data-v5-live-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        pg.wait_for_timeout(300)
        s2 = pg.evaluate(DAILY_SNAP)
        pg.screenshot(path=str(OUT / "W0-online-mb97-live.png"))
        rec["live"] = s2

        before_pace = s2["pace"]
        pg.locator("[data-live-pace]").click()
        pg.wait_for_timeout(300)
        pg.wait_for_function("()=>document.querySelector('[data-v5-live-canvas]')?.dataset.v5Ready==='1'", timeout=10000)
        s3 = pg.evaluate(DAILY_SNAP)
        rec["pace"] = {"before": before_pace, "after": s3["pace"], "live": s3["live"]}

        pg.locator("[data-live-close]").click()
        pg.wait_for_selector("[data-v5-evening-canvas]", timeout=20000)
        pg.wait_for_function("()=>document.querySelector('[data-v5-evening-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        pg.wait_for_timeout(300)
        s4 = pg.evaluate(DAILY_SNAP)
        pg.screenshot(path=str(OUT / "W0-online-mb97-evening.png"))
        rec["evening"] = s4
        ctx_d.close()

        # (b) classic: V5 shop + paper/ink skin, real HUD/tabs still present
        ctx_c = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, locale="zh-CN")
        cp = ctx_c.new_page()
        hook_page(cp, page_errors, console_errors, bad_non_api, api_rows, reqs)
        enter_classic(cp, BASE_DIR_URL)
        cp.wait_for_timeout(300)
        c = cp.evaluate(CLASSIC_SNAP)
        cp.screenshot(path=str(OUT / "W0-online-mb97-classic.png"))
        rec["classic"] = c
        ctx_c.close()
        browser.close()

    rec["page_errors"] = page_errors
    rec["console_errors_non_api"] = console_errors
    rec["bad_responses_non_api"] = bad_non_api
    rec["api_request_count"] = len(api_rows)
    rec["api_rows"] = api_rows[:40]
    rec["api_non_2xx"] = [x for x in api_rows if not (200 <= x["status"] < 400)]
    rec["requests_total"] = len(reqs)

    d = rec["deployed"]
    rec["ok"] = bool(
        d["checked"] > 0 and d["checked"] == d["same"]
        and d["index_names_deployed_js"] and d["index_names_deployed_css"]
        and s1["art"] == "v5" and s1["act"] == "cards" and s1["select"] and s1["select"]["ready"] == "1" and not s1["select"]["issues"]
        and s1["stage"] and s1["stage"]["w"] == 1440 and s1["stage"]["h"] == 900
        and s2["art"] == "v5" and s2["act"] == "running" and s2["live"] and s2["live"]["ready"] == "1" and not s2["live"]["issues"]
        and s2["frame"] and s2["frame"]["w"] == 1440 and s2["frame"]["h"] == 900
        and s2["canvas"] and s2["canvas"]["w"] > 1400 and s2["canvas"]["h"] > 850
        and rec["pace"]["before"] != rec["pace"]["after"] and rec["pace"]["live"] and rec["pace"]["live"]["ready"] == "1"
        and s4["art"] == "v5" and s4["act"] == "evening" and s4["evening"] and s4["evening"]["ready"] == "1" and not s4["evening"]["issues"]
        and bool(s4.get("headline") and s4.get("body") and s4.get("served"))
        and c["skin"] == "v5" and c["bgReady"] == "1" and not c["bgIssues"]
        and c["bg"] and c["stage"] and c["bg"]["w"] >= c["stage"]["w"] and c["bg"]["h"] >= c["stage"]["h"]
        and c["tabs"] == 6 and bool(c["logo"]) and not c["sitecard"]
        and c["topBg"] == "rgb(27, 42, 48)" and "251" in c["botBg"]
        and not page_errors and not console_errors and not bad_non_api and not rec["api_non_2xx"]
    )
    rec["finished_at"] = datetime.datetime.now().isoformat(timespec="seconds")
    (OUT / "W0-online-mb97.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {
        k: rec[k]
        for k in (
            "ok", "browser", "deployed", "select", "live", "pace", "evening", "classic",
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
