# -*- coding: utf-8 -*-
"""MB103 online check: deployed bytes == local dist; fresh Chromium confirms
daily V5 select still works, classic manual toggle stays open and marks read,
prefs modal uses V5 ledger shell, deep map/perk shadows are V5, and 390x844
portrait keeps an opened manual across tab switches."""
import datetime, hashlib, json, os, sys, traceback, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
BASE = os.environ.get("MB103_BASE", "http://8.134.86.249/laoyoufen/")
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
        req = urllib.request.Request(BASE + rel + "?mb103check=" + stamp, headers={"Cache-Control": "no-cache"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            online = resp.read(); status = resp.status
        rows.append({"path": rel, "status": status, "same": sha(local) == sha(online),
                     "local_sha256": sha(local), "online_sha256": sha(online)})
    index = (DIST / "index.html").read_text(encoding="utf-8")
    js = sorted(p.name for p in (DIST / "assets").glob("index-*.js"))
    css = sorted(p.name for p in (DIST / "assets").glob("index-*.css"))
    return {"checked": len(rows), "same": sum(1 for r in rows if r["same"]), "rows": rows,
            "index_names_deployed_js": any(n in index for n in js),
            "index_names_deployed_css": any(n in index for n in css), "local_index_assets": js + css}


SELECT_SNAP = """() => {
  const sh=document.querySelector('.daily-shell'), cv=document.querySelector('[data-v5-select-canvas]');
  return {act:sh?.dataset.act||null, art:sh?.dataset.art||null,
    stage:(()=>{const e=document.querySelector('#stage');if(!e)return null;const r=e.getBoundingClientRect();return {w:+r.width.toFixed(1),h:+r.height.toFixed(1)};})(),
    select:cv?{ready:cv.dataset.v5Ready||'',issues:cv.dataset.v5Issues||''}:null,
    cards:document.querySelectorAll('button.daily-card[data-card-id]').length};
}"""

MANUAL_SNAP = """() => {
  const vis=(e)=>!!e&&e.getBoundingClientRect().width>0&&getComputedStyle(e).display!=='none'&&getComputedStyle(e).visibility!=='hidden';
  const pane=[...document.querySelectorAll('#hud .modal .pane')].find(vis);
  const d=pane?Array.from(pane.querySelectorAll('details.mpage[data-manual]')).find(vis):null;
  const body=d?d.querySelector('.mbody'):null;
  return {pane:pane?.dataset.pane||null,exists:!!d,id:d?.dataset.manual||'',open:!!d?.open,
    read:d?.hasAttribute('data-read')||false,mread:!!d?.querySelector('.mread'),
    contentVisible:body&&body.checkVisibility?body.checkVisibility():false,
    summaryH:d?+d.querySelector('summary').getBoundingClientRect().height.toFixed(1):0,
    bodyH:body?+body.getBoundingClientRect().height.toFixed(1):0};
}"""

DEEP_SNAP = """() => {
  const vis=(e)=>!!e&&e.getBoundingClientRect().width>0&&getComputedStyle(e).display!=='none';
  const pane=[...document.querySelectorAll('#hud .modal .pane')].find(vis);
  const shop=pane?.querySelector('.shopmap'), cards=pane?[...pane.querySelectorAll('.tcard')].filter(vis):[];
  const locks=pane?[...pane.querySelectorAll('.mmap .mcell.lock')].filter(vis):[];
  return {pane:pane?.dataset.pane||null,
    shopmap:shop?{border:getComputedStyle(shop).borderTopWidth+' '+getComputedStyle(shop).borderTopStyle+' '+getComputedStyle(shop).borderTopColor,shadow:getComputedStyle(shop).boxShadow}:null,
    tcard:cards.length?cards.map(e=>{const c=getComputedStyle(e);return {on:e.classList.contains('on'),opacity:+c.opacity,bg:c.backgroundColor,color:c.color,border:c.borderTopWidth+' '+c.borderTopStyle+' '+c.borderTopColor};}):[],
    locks:locks.map(e=>{const c=getComputedStyle(e),t=e.querySelector('.mlock')||e.querySelector('b')||e;return {opacity:+c.opacity,bg:c.backgroundColor,textColor:getComputedStyle(t).color};})};
}"""

PERK_SNAP = """() => {
  const vis=(e)=>!!e&&e.getBoundingClientRect().width>0&&getComputedStyle(e).display!=='none';
  const pane=[...document.querySelectorAll('#hud .modal .pane')].find(vis);
  const cells=pane?[...pane.querySelectorAll('.ptree .pc')]:[];
  const notOn=cells.filter(e=>!e.classList.contains('on'));
  return {pane:pane?.dataset.pane||null,count:cells.length,
    oldShadow:cells.filter(e=>getComputedStyle(e).boxShadow.includes('rgb(217, 199, 160)')).length,
    badNotOn:notOn.filter(e=>getComputedStyle(e).boxShadow!=='rgb(53, 34, 36) 3px 3px 0px 0px').length,
    sample:notOn.slice(0,2).map(e=>getComputedStyle(e).boxShadow)};
}"""

PREFS_SNAP = """() => {
  const m=document.querySelector('#hud .prefmodal'), box=m?.querySelector('.prefbox');
  const shown=(e)=>!!e&&getComputedStyle(e).display!=='none'&&getComputedStyle(e).visibility!=='hidden'&&e.getBoundingClientRect().width>0;
  if(!m||!box||!shown(m)||!shown(box)) return {visible:false};
  const one=(sel)=>{const e=m.querySelector(sel);if(!e)return null;const c=getComputedStyle(e);return {bg:c.backgroundColor,color:c.color,border:c.borderTopWidth+' '+c.borderTopStyle+' '+c.borderTopColor,borderBottom:c.borderBottomWidth+' '+c.borderBottomStyle+' '+c.borderBottomColor,shadow:c.boxShadow};};
  const c=getComputedStyle(box);
  return {visible:true,box:{bg:c.backgroundColor,border:c.borderTopWidth+' '+c.borderTopStyle+' '+c.borderTopColor,shadow:c.boxShadow},
    hd:one('.prefhd'),title:one('.prefhd .dttl'),val:one('.prefval'),reset:one('.prefrow.prefreset .prefval'),
    closeBtn:one('.prefclose'),help:one('.prefhelp'),rows:m.querySelectorAll('.prefrow').length,
    buttons:m.querySelectorAll('button').length,docSW:document.documentElement.scrollWidth,vw:innerWidth};
}"""


def hook(pg, label, errs):
    pg.on("pageerror", lambda e: errs["page_errors"].append({"label": label, "error": str(e)[:400]}))
    pg.on("console", lambda m: errs["console_errors_non_api"].append({"label": label, "text": m.text[:240]}) if m.type == "error" and API_MARK not in str((m.location or {}).get("url") or "") else None)
    def on_response(r):
        if API_MARK in r.url: errs["api_rows"].append({"status": r.status, "url": r.url[:200]})
        elif r.status >= 400: errs["bad_non_api"].append({"status": r.status, "url": r.url[:200]})
    pg.on("response", on_response)
    pg.on("request", lambda r: errs["reqs"].append(r.url))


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
    pg.wait_for_timeout(700)


def open_modal(pg, tab):
    pg.locator('#bottombar [data-tab="recipe"]').click()
    pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=15000)
    pg.wait_for_timeout(250)
    if tab != "recipe":
        pg.locator(f'#hud .modal .modalhd [data-tab2="{tab}"]').click(); pg.wait_for_timeout(350)


def main() -> int:
    rec = {"started_at": datetime.datetime.now().isoformat(timespec="seconds"), "deployed": check_online_bytes()}
    errs = {"page_errors": [], "console_errors_non_api": [], "bad_non_api": [], "api_rows": [], "reqs": []}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True); rec["browser"] = "Chromium " + browser.version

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
        daily = dp.evaluate(SELECT_SNAP); dp.screenshot(path=str(OUT / "W0-online-mb103-daily-select.png")); cd.close()

        # 2) desktop classic: manual toggle -> prefs -> shop/perk
        cc = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, locale="zh-CN")
        cp = cc.new_page(); hook(cp, "desktop", errs); enter_classic(cp, BASE)
        open_modal(cp, "collection")
        before = cp.evaluate(MANUAL_SNAP)
        cp.locator('#hud .modal .pane[data-pane="collection"] details.mpage[data-manual] > summary').first.click()
        cp.wait_for_timeout(500)
        first = cp.evaluate(MANUAL_SNAP)
        cp.screenshot(path=str(OUT / "W0-online-mb103-desktop-manual.png"))
        cp.locator('#hud .modal .pane[data-pane="collection"] details.mpage[data-manual] > summary').first.click()
        cp.wait_for_timeout(400)
        closed_manual = cp.evaluate(MANUAL_SNAP)
        cp.locator('#hud .modal .pane[data-pane="collection"] details.mpage[data-manual] > summary').first.click()
        cp.wait_for_timeout(400)
        again = cp.evaluate(MANUAL_SNAP)
        cp.locator('#hud .modal:not(.prefmodal) .mclose').click(); cp.wait_for_timeout(350)
        cp.locator('#hud [data-prefs]').click()
        cp.wait_for_selector('#hud .prefmodal .prefbox', state='visible', timeout=10000); cp.wait_for_timeout(350)
        prefs = cp.evaluate(PREFS_SNAP); cp.screenshot(path=str(OUT / "W0-online-mb103-desktop-prefs.png"))
        cp.locator('#hud .prefmodal [data-prefs-close]').click(); cp.wait_for_timeout(350)
        prefs_closed = cp.evaluate("() => { const m=document.querySelector('#hud .prefmodal'); return {hidden:m?.hidden===true || getComputedStyle(m).display==='none', stageW:+document.querySelector('#stage').getBoundingClientRect().width.toFixed(1)}; }")
        open_modal(cp, "shop"); shop = cp.evaluate(DEEP_SNAP); cp.screenshot(path=str(OUT / "W0-online-mb103-desktop-shop.png"))
        cp.locator('#hud .modal .modalhd [data-tab2="perk"]').click(); cp.wait_for_timeout(350)
        perk = cp.evaluate(PERK_SNAP); cp.screenshot(path=str(OUT / "W0-online-mb103-desktop-perk.png")); cc.close()

        # 3) portrait 390x844: manual persists across a tab switch
        mc = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1, is_mobile=True, has_touch=True, locale="zh-CN")
        mp = mc.new_page(); hook(mp, "portrait", errs); enter_classic(mp, BASE)
        mob = {"skin": mp.evaluate("() => document.documentElement.getAttribute('data-classic-skin')"),
               "stage": mp.evaluate("() => { const r=document.querySelector('#stage').getBoundingClientRect(); return {w:+r.width.toFixed(1),h:+r.height.toFixed(1)}; }")}
        b = mp.locator("[data-openpill]")
        if b.count() and not b.is_disabled():
            b.click(); mp.wait_for_timeout(900)
        open_modal(mp, "collection"); mob["before"] = mp.evaluate(MANUAL_SNAP)
        mp.locator('#hud .modal .pane[data-pane="collection"] details.mpage[data-manual] > summary').first.click(); mp.wait_for_timeout(500)
        mob["open"] = mp.evaluate(MANUAL_SNAP); mp.screenshot(path=str(OUT / "W0-online-mb103-portrait-manual.png"))
        mp.locator('#hud .modal .modalhd [data-tab2="staff"]').click(); mp.wait_for_timeout(300)
        mp.locator('#hud .modal .modalhd [data-tab2="collection"]').click(); mp.wait_for_timeout(400)
        mob["afterTab"] = mp.evaluate(MANUAL_SNAP)
        mp.locator('#hud .modal .pane[data-pane="collection"] details.mpage[data-manual] > summary').first.click(); mp.wait_for_timeout(400)
        mob["closed"] = mp.evaluate(MANUAL_SNAP)
        mob["overflow"] = mp.evaluate("() => ({docSW:document.documentElement.scrollWidth,vw:innerWidth})")
        mc.close(); browser.close()

    pv = prefs.get("val") or {}; pr = prefs.get("reset") or {}; pc = prefs.get("closeBtn") or {}; ph = prefs.get("hd") or {}; pt = prefs.get("title") or {}; phl = prefs.get("help") or {}
    checks = {
        "daily_v5_select_regression": daily.get("art") == "v5" and daily.get("act") == "cards" and bool(daily.get("select")) and daily["select"].get("ready") == "1" and not daily["select"].get("issues") and daily.get("cards", 0) >= 1,
        "desktop_manual_first_toggle_stays_open_and_reads": before.get("exists") and not before["open"] and not before["read"] and first["open"] and first["read"] and first["mread"] and first["contentVisible"] and first["bodyH"] > 10,
        "desktop_manual_close_keeps_read_and_reopen_works": not closed_manual["open"] and closed_manual["read"] and not closed_manual["contentVisible"] and again["open"] and again["read"] and again["contentVisible"],
        "desktop_prefs_v5_ledger_shell": prefs.get("visible") is True and prefs["box"]["bg"] == "rgb(251, 240, 205)" and prefs["box"]["border"] == "3px solid rgb(23, 24, 32)" and ph.get("bg") == "rgb(38, 48, 60)" and ph.get("color") == "rgb(244, 228, 188)" and ph.get("borderBottom") == "3px solid rgb(215, 163, 67)" and pt.get("color") == "rgb(255, 230, 169)" and pv.get("bg") == "rgb(255, 248, 230)" and pv.get("color") == "rgb(23, 24, 32)" and pv.get("border") == "2px solid rgb(23, 24, 32)" and "rgb(53, 34, 36) 2px 2px" in pv.get("shadow", "") and pr.get("bg") == "rgb(157, 47, 49)" and pr.get("color") == "rgb(255, 230, 169)" and pc.get("bg") == "rgb(215, 163, 67)" and pc.get("color") == "rgb(23, 24, 32)" and "rgb(53, 34, 36) 3px 3px" in pc.get("shadow", "") and phl.get("bg") == "rgb(244, 228, 188)" and phl.get("color") == "rgb(38, 48, 60)" and prefs.get("rows", 0) >= 10 and prefs.get("buttons", 0) >= 12 and prefs.get("docSW", 9999) <= 1440,
        "desktop_prefs_close_really_closes": prefs_closed.get("hidden") is True and abs(prefs_closed.get("stageW", 0) - 1200) <= 1.5,
        "desktop_shopmap_v5_ink_edge_and_hard_shadow": shop.get("pane") == "shop" and bool(shop.get("shopmap")) and shop["shopmap"]["border"] == "2px solid rgb(23, 24, 32)" and "rgb(53, 34, 36) 4px 4px 0px 0px" in shop["shopmap"]["shadow"] and "rgba(47, 33, 24" not in shop["shopmap"]["shadow"],
        "desktop_perk_v5_hard_shadow": perk.get("pane") == "perk" and perk.get("count", 0) >= 12 and perk.get("oldShadow") == 0 and perk.get("badNotOn") == 0,
        "portrait_manual_stays_open_across_tab_and_closes_clean": mob.get("skin") == "v5" and abs(mob["stage"]["w"] - 390) <= 1 and abs(mob["stage"]["h"] - 843.7) <= 2 and not mob["before"]["open"] and mob["open"]["open"] and mob["open"]["read"] and mob["open"]["contentVisible"] and mob["afterTab"]["id"] == mob["open"]["id"] and mob["afterTab"]["open"] and mob["afterTab"]["read"] and mob["afterTab"]["contentVisible"] and not mob["closed"]["open"] and mob["closed"]["read"] and not mob["closed"]["contentVisible"],
        "portrait_manual_no_overflow_and_44px_summary": mob["open"]["summaryH"] >= 43.5 and mob.get("overflow", {}).get("docSW", 9999) <= 390,
    }
    rec.update({"daily_select": daily, "manual": {"before": before, "first": first, "closed": closed_manual, "again": again}, "prefs": prefs, "prefs_closed": prefs_closed, "desktop_shop": shop, "desktop_perk": perk, "portrait": mob, "checks": checks})
    rec.update({"page_errors": errs["page_errors"], "console_errors_non_api": errs["console_errors_non_api"], "bad_responses_non_api": errs["bad_non_api"], "api_request_count": len(errs["api_rows"]), "api_rows": errs["api_rows"][:30], "api_non_2xx": [x for x in errs["api_rows"] if not (200 <= x["status"] < 400)], "requests_total": len(errs["reqs"])})
    d = rec["deployed"]
    rec["ok"] = bool(d["checked"] > 0 and d["same"] == d["checked"] and d["index_names_deployed_js"] and d["index_names_deployed_css"] and all(checks.values()) and not rec["page_errors"] and not rec["console_errors_non_api"] and not rec["bad_responses_non_api"] and not rec["api_non_2xx"])
    rec["finished_at"] = datetime.datetime.now().isoformat(timespec="seconds")
    (OUT / "W0-online-mb103.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"ok": rec["ok"], "browser": rec["browser"], "deployed": {"checked": d["checked"], "same": d["same"], "index_names_deployed_js": d["index_names_deployed_js"], "index_names_deployed_css": d["index_names_deployed_css"], "local_index_assets": d["local_index_assets"]}, "daily_select": daily, "checks": checks, "page_errors": rec["page_errors"], "console_errors_non_api": rec["console_errors_non_api"], "bad_responses_non_api": rec["bad_responses_non_api"], "api_request_count": rec["api_request_count"], "api_non_2xx": rec["api_non_2xx"], "requests_total": rec["requests_total"]}, ensure_ascii=False, indent=1))
    return 0 if rec["ok"] else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        traceback.print_exc(); print("W0_ONLINE_FAIL:", repr(e)); sys.exit(3)
