# -*- coding: utf-8 -*-
"""MB98 online check: deployed bytes match local dist; fresh Chromium confirms
default daily still opens V5 and classic (1440x900) shows the workbench layout
with real HUD, a working 热潮 drawer, and a real bottom tab modal. No mocks/force.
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
            BASE_DIR_URL + rel + "?mb98check=" + stamp,
            headers={"Cache-Control": "no-cache"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            online = resp.read()
            status = resp.status
        rows.append({
            "path": rel, "status": status, "bytes": len(local),
            "same": sha(local) == sha(online),
            "local_sha256": sha(local), "online_sha256": sha(online),
        })
    index = (DIST / "index.html").read_text(encoding="utf-8")
    js = sorted(p.name for p in (DIST / "assets").glob("index-*.js"))
    css = sorted(p.name for p in (DIST / "assets").glob("index-*.css"))
    return {
        "checked": len(rows), "same": sum(1 for r in rows if r["same"]), "rows": rows,
        "index_names_deployed_js": any(n in index for n in js),
        "index_names_deployed_css": any(n in index for n in css),
        "local_index_assets": js + css,
    }


SELECT_SNAP = """() => {
  const sh=document.querySelector('.daily-shell');
  const cv=document.querySelector('[data-v5-select-canvas]');
  return {vw:innerWidth,vh:innerHeight,act:sh?.dataset.act||null,art:sh?.dataset.art||null,
    stage:(()=>{const e=document.querySelector('#stage');if(!e)return null;const r=e.getBoundingClientRect();return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1)};})(),
    select:cv?{ready:cv.dataset.v5Ready||'',issues:cv.dataset.v5Issues||''}:null,
    cards:document.querySelectorAll('button.daily-card[data-card-id]').length};
}"""

SNAP = """() => {
  const d=document.documentElement;
  const R=(s)=>{const e=document.querySelector(s); if(!e) return null; const r=e.getBoundingClientRect(), cs=getComputedStyle(e); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),right:+r.right.toFixed(1),bottom:+r.bottom.toFixed(1),disp:cs.display,vis:cs.visibility};};
  const cv=document.querySelector('.classic-v5-bg');
  return {vw:innerWidth,vh:innerHeight,sw:d.scrollWidth,skin:d.dataset.classicSkin||'',stage:R('#stage'),bg:R('.classic-v5-bg'),bgReady:cv?.dataset.v5Ready||'',bgIssues:cv?.dataset.v5Issues||'',
    more:R('.morebtn'),left:R('#left'),float:R('#float'),cook:R('#cook'),right:R('#right'),tray:R('#tray'),bottom:R('#bottombar'),pd:document.body.classList.contains('pd-more'),
    leftText:document.querySelector('#left')?.innerText||'',floatText:document.querySelector('#float')?.innerText||'',
    tabs:Array.from(document.querySelectorAll('#bottombar [data-tab]')).map(e=>({t:e.textContent.trim(),r:(()=>{const r=e.getBoundingClientRect();return {w:+r.width.toFixed(1),h:+r.height.toFixed(1)}})()})),
    modals:Array.from(document.querySelectorAll('.modal')).filter(e=>!e.hidden && getComputedStyle(e).display!=='none').length};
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
    pg.wait_for_timeout(500)


def hook_page(pg, page_errors, console_errors, bad_non_api, api_rows, reqs):
    pg.on("pageerror", lambda e: page_errors.append(str(e)[:500]))

    def on_console(m):
        if m.type == "error":
            loc = str((m.location or {}).get("url") or "")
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
    rec = {"started_at": datetime.datetime.now().isoformat(timespec="seconds")}
    rec["deployed"] = check_online_bytes()
    page_errors, console_errors, bad_non_api, api_rows, reqs = [], [], [], [], []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        rec["browser"] = "Chromium " + browser.version

        cd = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, locale="zh-CN")
        pg = cd.new_page()
        hook_page(pg, page_errors, console_errors, bad_non_api, api_rows, reqs)
        pg.goto(BASE_DIR_URL + "?mode=daily&seed=165", wait_until="load", timeout=45000)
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
        s = pg.evaluate(SELECT_SNAP)
        pg.screenshot(path=str(OUT / "W0-online-mb98-daily-select.png"))
        rec["daily_select"] = s
        cd.close()

        cc = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, locale="zh-CN")
        cp = cc.new_page()
        hook_page(cp, page_errors, console_errors, bad_non_api, api_rows, reqs)
        enter_classic(cp, BASE_DIR_URL)
        openpill = cp.locator("[data-openpill]")
        if openpill.count() and not openpill.is_disabled():
            openpill.click()
            cp.wait_for_timeout(900)
        c1 = cp.evaluate(SNAP)
        cp.screenshot(path=str(OUT / "W0-online-mb98-classic-1440.png"))
        cp.locator(".morebtn").click()
        cp.wait_for_timeout(250)
        c2 = cp.evaluate(SNAP)
        cp.screenshot(path=str(OUT / "W0-online-mb98-monthly-drawer-1440.png"))
        cp.locator(".morebtn").click()
        cp.wait_for_timeout(250)
        c3 = cp.evaluate(SNAP)
        cp.locator('#bottombar [data-tab="staff"]').click()
        cp.wait_for_timeout(500)
        c4 = cp.evaluate(SNAP)
        rec["classic_closed"] = c1
        rec["classic_drawer"] = c2
        rec["classic_closed_again"] = c3
        rec["classic_modal"] = {"visible_modals": c4["modals"]}
        cc.close()
        browser.close()

    rec["page_errors"] = page_errors
    rec["console_errors_non_api"] = console_errors
    rec["bad_responses_non_api"] = bad_non_api
    rec["api_request_count"] = len(api_rows)
    rec["api_rows"] = api_rows[:40]
    rec["api_non_2xx"] = [x for x in api_rows if not (200 <= x["status"] < 400)]
    rec["requests_total"] = len(reqs)

    d = rec["deployed"]
    sc = c1["stage"]["w"] / 1024.0 if c1["stage"] else 0
    rec["classic_checks"] = {
        "more": "ok" if c1["more"] and c1["more"]["disp"] == "block" and c1["more"]["h"] >= 44 else "bad",
        "float": "ok" if c1["float"] and abs(c1["float"]["x"] - (c1["stage"]["x"] + 8 * sc)) <= 2 and "味道" in c1["floatText"] and "售价" in c1["floatText"] else "bad",
        "cook": "ok" if c1["cook"] and c1["cook"]["bottom"] <= c1["tray"]["y"] + 1 and c1["cook"]["right"] <= c1["tray"]["x"] + 1 else "bad",
        "drawer_open": "ok" if c2["pd"] and c2["left"] and c2["left"]["disp"] == "block" and "本 月 热 潮" in c2["leftText"] and "本 月 营 收" in c2["leftText"] else "bad",
        "drawer_close": "ok" if (not c3["pd"] and c3["left"] and c3["left"]["disp"] == "none") else "bad",
        "modal": "ok" if c4["modals"] > 0 else "bad",
    }
    rec["ok"] = bool(
        d["checked"] > 0 and d["same"] == d["checked"] and d["index_names_deployed_js"] and d["index_names_deployed_css"]
        and s["art"] == "v5" and s["act"] == "cards" and s["select"] and s["select"]["ready"] == "1" and not s["select"]["issues"] and s["cards"] >= 1
        and c1["skin"] == "v5" and c1["bgReady"] == "1" and not c1["bgIssues"]
        and len(c1["tabs"]) == 6 and all(t["r"]["h"] >= 44 for t in c1["tabs"])
        and c1["left"]["disp"] == "none" and c1["float"]["disp"] == "block" and c1["cook"]["disp"] == "block"
        and c1["right"]["x"] > c1["stage"]["x"] + c1["stage"]["w"] * 0.8 and c1["bottom"]["disp"] == "flex"
        and all(v == "ok" for v in rec["classic_checks"].values())
        and not page_errors and not console_errors and not bad_non_api and not rec["api_non_2xx"]
    )
    rec["finished_at"] = datetime.datetime.now().isoformat(timespec="seconds")
    (OUT / "W0-online-mb98.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {
        k: rec[k] for k in (
            "ok", "browser", "deployed", "daily_select", "classic_checks", "page_errors",
            "console_errors_non_api", "bad_responses_non_api", "api_request_count", "api_non_2xx", "requests_total",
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
