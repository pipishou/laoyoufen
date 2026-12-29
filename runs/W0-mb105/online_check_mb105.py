# -*- coding: utf-8 -*-
"""MB105 online check: deployed bytes == local dist; fresh Chromium confirms
daily V5 select, desktop classic deep panes/hairline side rule, 844x390
landscape recipe/collection fit, and P1448 ledger scroll survival after a real
state-driven panel rewrite. Real walk/clicks only; no mocks."""
import datetime, hashlib, json, os, sys, traceback, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
BASE = os.environ.get("MB105_BASE", "http://8.134.86.249/laoyoufen/")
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
        req = urllib.request.Request(BASE + rel + "?mb105check=" + stamp,
                                     headers={"Cache-Control": "no-cache"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            online = resp.read(); status = resp.status
        rows.append({"path": rel, "status": status, "bytes": len(local),
                     "same": sha(local) == sha(online),
                     "local_sha256": sha(local), "online_sha256": sha(online)})
    index = (DIST / "index.html").read_text(encoding="utf-8")
    js = sorted(p.name for p in (DIST / "assets").glob("index-*.js"))
    css = sorted(p.name for p in (DIST / "assets").glob("index-*.css"))
    return {"checked": len(rows), "same": sum(1 for r in rows if r["same"]), "rows": rows,
            "index_names_deployed_js": any(n in index for n in js),
            "index_names_deployed_css": any(n in index for n in css),
            "local_index_assets": js + css}


SELECT_SNAP = """() => {
  const sh=document.querySelector('.daily-shell'), cv=document.querySelector('[data-v5-select-canvas]');
  return {act:sh?.dataset.act||null, art:sh?.dataset.art||null,
    stage:(()=>{const e=document.querySelector('#stage');if(!e)return null;const r=e.getBoundingClientRect();return {w:+r.width.toFixed(1),h:+r.height.toFixed(1)};})(),
    select:cv?{ready:cv.dataset.v5Ready||'',issues:cv.dataset.v5Issues||''}:null,
    cards:document.querySelectorAll('button.daily-card[data-card-id]')?.length||0};
}"""

DESK_SNAP = """() => {
  const vis=(e)=>!!e&&e.getBoundingClientRect().width>0&&getComputedStyle(e).display!=='none';
  const m=document.querySelector('#hud .modal:not([hidden])');
  const pane=m?[...m.querySelectorAll('.pane[data-pane]')].find(vis):null;
  const box=m?.querySelector('.modalbody');
  const r=(e)=>{if(!e)return null;const b=e.getBoundingClientRect();return {sw:e.scrollWidth,cw:e.clientWidth,ox:e.scrollWidth>e.clientWidth+1,x:+b.x.toFixed(1),y:+b.y.toFixed(1),w:+b.width.toFixed(1),h:+b.height.toFixed(1)};};
  const side=pane?.querySelector('.rcol.narrow'); const sc=side?getComputedStyle(side):null;
  return {pane:pane?.dataset.pane||null, modal:!!m, box:r(box), paneBox:r(pane),
    title:(m?.querySelector('.mtitle')?.innerText||'').trim(), docSW:document.documentElement.scrollWidth, vw:innerWidth,
    side:sc?{bg:sc.backgroundColor,shadow:sc.boxShadow}:null};
}"""

LAND_SNAP = """() => {
  const vis=(e)=>!!e&&e.getBoundingClientRect().width>0&&getComputedStyle(e).display!=='none';
  const m=document.querySelector('#hud .modal:not([hidden])');
  const pane=m?[...m.querySelectorAll('.pane[data-pane]')].find(vis):null;
  const box=m?.querySelector('.modalbody');
  const r=(e)=>{if(!e)return null;const b=e.getBoundingClientRect();return {sw:e.scrollWidth,cw:e.clientWidth,ox:e.scrollWidth>e.clientWidth+1,right:+b.right.toFixed(1),w:+b.width.toFixed(1),h:+b.height.toFixed(1)};};
  const sm=pane?[...pane.querySelectorAll('details.mpage > summary')].map(e=>e.getBoundingClientRect().height):[];
  const stage=document.querySelector('#stage')?.getBoundingClientRect();
  return {pane:pane?.dataset.pane||null, modal:!!m, box:r(box), paneBox:r(pane),
    title:(m?.querySelector('.mtitle')?.innerText||'').trim(), docSW:document.documentElement.scrollWidth, vw:innerWidth,
    stage:stage?{w:+stage.width.toFixed(1),h:+stage.height.toFixed(1)}:null,
    manualCount:sm.length, manualMinH:sm.length?+Math.min(...sm).toFixed(1):0};
}"""

SEED_LOG = """() => {
  const s = window.__laoyou && window.__laoyou.state;
  if (!s || !s.events) return 0;
  s.events.log = s.events.log || [];
  for (let i = 0; i < 7; i++) {
    s.events.log.unshift({ day: (s.month || 0) * 30 + (s.day || 1) + i,
      title: "街上听来的", result: "MB105 online scroll " + (i + 1) });
  }
  s.events.logDropped = 3;
  return s.events.log.length;
}"""

LEDGER_READ = """() => {
  const el = document.querySelector('[data-evlog-scroll]');
  const more = document.querySelector('[data-act="ledgermore"]');
  return {exists: !!el, rows: document.querySelectorAll('[data-evlog-row]').length,
    more: !!more, scrollTop: el ? el.scrollTop : null,
    maxScroll: el ? Math.max(0, el.scrollHeight - el.clientHeight) : null,
    scrollable: el ? el.scrollHeight > el.clientHeight + 1 : null};
}"""


def hook(pg, label, errs):
    pg.on("pageerror", lambda e: errs["page_errors"].append({"label": label, "error": str(e)[:400]}))
    pg.on("console", lambda m: errs["console_errors_non_api"].append({"label": label, "text": m.text[:240]}) if m.type == "error" and API_MARK not in str((m.location or {}).get("url") or "") else None)
    def on_response(r):
        if API_MARK in r.url: errs["api_rows"].append({"status": r.status, "url": r.url[:200]})
        elif r.status >= 400: errs["bad_non_api"].append({"status": r.status, "url": r.url[:200]})
    pg.on("response", on_response)
    pg.on("request", lambda r: errs["reqs"].append(r.url))


def enter_classic(pg, base, seed=11, open_shop=False):
    pg.goto(f"{base.rstrip('/')}/?mode=classic&seed={seed}", wait_until="load", timeout=45000)
    pg.wait_for_selector(".sitecard", timeout=30000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_function("()=>document.querySelector('.classic-v5-bg')?.dataset.v5Ready==='1'", timeout=15000)
    pg.wait_for_timeout(700)
    if open_shop:
        b = pg.locator("[data-openpill]")
        if b.count() and not b.is_disabled():
            b.click(); pg.wait_for_timeout(900)
        s = pg.locator("[data-guide-skip]")
        if s.count():
            s.first.click(); pg.wait_for_timeout(250)


def open_modal(pg, tab="recipe", mobile=False):
    if mobile and pg.locator("#phone-dock").count():
        if pg.evaluate("() => document.body.classList.contains('dock-collapsed')"):
            pg.locator("#phone-dock [data-dock-toggle]").click()
            pg.wait_for_timeout(250)
        pg.locator('#phone-dock [data-tab="recipe"]').click()
    else:
        pg.locator('#bottombar [data-tab="recipe"]').click()
    pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=15000)
    pg.wait_for_timeout(350)
    if tab != "recipe":
        pg.locator(f'#hud .modal .modalhd [data-tab2="{tab}"]').click()
        pg.wait_for_timeout(350)


def main() -> int:
    rec = {"started_at": datetime.datetime.now().isoformat(timespec="seconds"),
           "deployed": check_online_bytes()}
    errs = {"page_errors": [], "console_errors_non_api": [], "bad_non_api": [], "api_rows": [], "reqs": []}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        rec["browser"] = "Chromium " + browser.version

        # 1) default daily V5 select regression
        cd = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, locale="zh-CN")
        dp = cd.new_page(); hook(dp, "daily", errs)
        dp.goto(BASE + "?mode=daily&seed=165", wait_until="load", timeout=45000)
        dp.wait_for_selector(".sitecard", timeout=30000); dp.locator('[data-site="alley"]').click()
        dp.wait_for_selector("[data-chips] .chip", timeout=8000); dp.locator("[data-chips] .chip").first.click()
        dp.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
        dp.locator("[data-open]").click(); dp.wait_for_selector('[data-act="flow-to-cards"]', timeout=20000)
        dp.locator('[data-act="flow-to-cards"]').click(); dp.wait_for_selector(".v5-card-hot", timeout=10000)
        dp.wait_for_function("()=>document.querySelector('[data-v5-select-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        daily = dp.evaluate(SELECT_SNAP); dp.screenshot(path=str(OUT / "W0-online-mb105-daily-select.png")); cd.close()

        # 2) desktop classic: recipe + collection, no overflow, V5 hairline side rule
        cc = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, locale="zh-CN")
        cp = cc.new_page(); hook(cp, "desktop", errs); enter_classic(cp, BASE)
        open_modal(cp, "recipe")
        desk_recipe = cp.evaluate(DESK_SNAP)
        cp.screenshot(path=str(OUT / "W0-online-mb105-desktop-recipe.png"))
        cp.locator('#hud .modal .modalhd [data-tab2="collection"]').click(); cp.wait_for_timeout(400)
        desk_collection = cp.evaluate(DESK_SNAP)
        cp.screenshot(path=str(OUT / "W0-online-mb105-desktop-collection.png"))
        cc.close()

        # 3) landscape 844x390: recipe no horizontal overflow, collection summary 44px
        lc = browser.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1,
                                 is_mobile=True, has_touch=True, locale="zh-CN")
        lp = lc.new_page(); hook(lp, "landscape", errs); enter_classic(lp, BASE, open_shop=True)
        open_modal(lp, "recipe", mobile=True)
        land_recipe = lp.evaluate(LAND_SNAP)
        lp.screenshot(path=str(OUT / "W0-online-mb105-landscape-recipe.png"))
        lp.locator('#hud .modal .modalhd [data-tab2="collection"]').click(); lp.wait_for_timeout(450)
        land_collection = lp.evaluate(LAND_SNAP)
        lp.screenshot(path=str(OUT / "W0-online-mb105-landscape-collection.png"))
        lc.close()

        # 4) portrait 390x844: P1448 ledger scroll survives a state-driven panel rewrite
        mc = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1,
                                 is_mobile=True, has_touch=True, locale="zh-CN")
        mp = mc.new_page(); hook(mp, "portrait_scroll", errs); enter_classic(mp, BASE)
        mp.evaluate("()=>{const b=document.querySelector('[data-openpill]'); if(b) b.click();}")
        mp.wait_for_function("()=>window.__laoyou&&window.__laoyou.state&&window.__laoyou.state.phase==='open'", timeout=15000)
        mp.wait_for_timeout(600)
        mp.evaluate("()=>{const s=document.querySelector('[data-guide-skip]'); if(s) s.click();}")
        mp.wait_for_timeout(250)
        mp.evaluate("()=>{const e=document.querySelector('[data-tab=\"ledger\"]'); if(e) e.click();}")
        mp.wait_for_timeout(600)
        seeded = mp.evaluate(SEED_LOG)
        mp.evaluate("()=>{const e=document.querySelector('[data-tab=\"shop\"]'); if(e) e.click();}")
        mp.wait_for_timeout(300)
        mp.evaluate("()=>{const e=document.querySelector('[data-tab=\"ledger\"]'); if(e) e.click();}")
        mp.wait_for_timeout(650)
        l1 = mp.evaluate(LEDGER_READ)
        if l1["more"]:
            mp.evaluate("()=>{const e=document.querySelector('[data-act=\"ledgermore\"]'); if(e) e.click();}")
            mp.wait_for_timeout(650)
        l2 = mp.evaluate(LEDGER_READ)
        target = min(240, l2["maxScroll"] or 0)
        mp.evaluate("(t)=>{const e=document.querySelector('[data-evlog-scroll]'); if(e){e.setAttribute('data-mb105-old','1'); e.scrollTop=t;}}", target)
        mp.wait_for_timeout(120)
        forced = mp.evaluate("""()=>{
          const s=window.__laoyou&&window.__laoyou.state;
          if(!s) return {ok:false};
          s.monthLost=(s.monthLost||0)+1;
          if(typeof window.__laoyou.refresh==='function') window.__laoyou.refresh();
          const e=document.querySelector('[data-evlog-scroll]');
          return {ok:true, monthLost:s.monthLost, old:e?e.getAttribute('data-mb105-old')==='1':null, scrollTop:e?e.scrollTop:null};
        }""")
        mp.wait_for_timeout(150)
        l4 = mp.evaluate(LEDGER_READ)
        mp.screenshot(path=str(OUT / "W0-online-mb105-portrait-ledger-scroll.png"))
        # leave and re-enter: old semantics reset to top
        mp.evaluate("()=>{const e=document.querySelector('[data-evlog-scroll]'); if(e) e.scrollTop=Math.min(120,e.scrollHeight-e.clientHeight);}")
        mp.wait_for_timeout(80)
        mp.evaluate("()=>{const e=document.querySelector('[data-tab=\"shop\"]'); if(e) e.click();}")
        mp.wait_for_timeout(300)
        mp.evaluate("()=>{const e=document.querySelector('[data-tab=\"ledger\"]'); if(e) e.click();}")
        mp.wait_for_timeout(550)
        l6 = mp.evaluate(LEDGER_READ)
        scroll = {"seeded": seeded, "before": l1, "expanded": l2, "target": target,
                  "forced": forced, "after_rewrite": l4, "reentry": l6}
        mc.close(); browser.close()

    def solid(s): return bool(s and s.get("modal") and s.get("paneBox") and s.get("box"))

    checks = {
        "daily_v5_select_regression": daily.get("art") == "v5" and daily.get("act") == "cards" and bool(daily.get("select")) and daily["select"].get("ready") == "1" and not daily["select"].get("issues") and daily.get("cards", 0) >= 1,
        "desktop_deep_no_overflow": solid(desk_recipe) and solid(desk_collection) and desk_recipe["paneBox"]["ox"] is False and desk_collection["paneBox"]["ox"] is False and desk_recipe["box"]["ox"] is False and desk_collection["box"]["ox"] is False and desk_recipe.get("docSW", 9999) <= 1440 and desk_collection.get("docSW", 9999) <= 1440,
        "desktop_deep_headers_v5": "配方" in (desk_recipe.get("title") or "") and "图鉴" in (desk_collection.get("title") or ""),
        "desktop_recipe_side_hairline_v5": bool(desk_recipe.get("side")) and desk_recipe["side"].get("bg") == "rgba(0, 0, 0, 0)" and "inset" in (desk_recipe["side"].get("shadow") or "") and "rgb(122, 74, 54)" in (desk_recipe["side"].get("shadow") or ""),
        "landscape_recipe_no_overflow": solid(land_recipe) and land_recipe.get("pane") == "recipe" and abs(land_recipe.get("stage", {}).get("w", 0) - 844) <= 1.5 and abs(land_recipe.get("stage", {}).get("h", 0) - 390) <= 1.5 and land_recipe["paneBox"]["ox"] is False and land_recipe["box"]["ox"] is False and land_recipe.get("docSW", 9999) <= 844,
        "landscape_collection_no_overflow_and_44px_summary": solid(land_collection) and land_collection.get("pane") == "collection" and land_collection["paneBox"]["ox"] is False and land_collection["box"]["ox"] is False and land_collection.get("manualCount", 0) >= 1 and land_collection.get("manualMinH", 0) >= 43.5 and land_collection.get("docSW", 9999) <= 844,
        "portrait_ledger_scroll_survives_live_rewrite": scroll["seeded"] >= 7 and scroll["expanded"].get("rows") == 7 and scroll["expanded"].get("scrollable") and scroll["after_rewrite"].get("exists") and scroll["after_rewrite"].get("rows") == 7 and abs((scroll["after_rewrite"].get("scrollTop") or 0) - scroll["target"]) <= 2 and scroll["forced"].get("old") is False,
        "portrait_ledger_reentry_resets_top": scroll["reentry"].get("exists") and (scroll["reentry"].get("scrollTop") or 0) == 0,
    }
    rec.update({"daily_select": daily, "desktop_recipe": desk_recipe, "desktop_collection": desk_collection,
                "landscape_recipe": land_recipe, "landscape_collection": land_collection,
                "portrait_scroll": scroll, "checks": checks})
    rec.update({"page_errors": errs["page_errors"], "console_errors_non_api": errs["console_errors_non_api"],
                "bad_responses_non_api": errs["bad_non_api"], "api_request_count": len(errs["api_rows"]),
                "api_rows": errs["api_rows"][:30], "api_non_2xx": [x for x in errs["api_rows"] if not (200 <= x["status"] < 400)],
                "requests_total": len(errs["reqs"])})
    d = rec["deployed"]
    rec["ok"] = bool(d["checked"] > 0 and d["same"] == d["checked"] and d["index_names_deployed_js"] and d["index_names_deployed_css"] and all(checks.values()) and not rec["page_errors"] and not rec["console_errors_non_api"] and not rec["bad_responses_non_api"] and not rec["api_non_2xx"])
    rec["finished_at"] = datetime.datetime.now().isoformat(timespec="seconds")
    (OUT / "W0-online-mb105.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"ok": rec["ok"], "browser": rec["browser"], "deployed": {"checked": d["checked"], "same": d["same"], "index_names_deployed_js": d["index_names_deployed_js"], "index_names_deployed_css": d["index_names_deployed_css"], "local_index_assets": d["local_index_assets"]}, "daily_select": daily, "checks": checks, "page_errors": rec["page_errors"], "console_errors_non_api": rec["console_errors_non_api"], "bad_responses_non_api": rec["bad_responses_non_api"], "api_request_count": rec["api_request_count"], "api_non_2xx": rec["api_non_2xx"], "requests_total": rec["requests_total"]}, ensure_ascii=False, indent=1))
    return 0 if rec["ok"] else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        traceback.print_exc(); print("W0_ONLINE_FAIL:", repr(e)); sys.exit(3)
