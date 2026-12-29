# -*- coding: utf-8 -*-
"""MB102 online check: deployed bytes == local dist; fresh Chromium confirms
daily V5 select, desktop classic deep panes/perk, and 390x844 portrait classic
(touch-readable steps/chips, seven 44px tabs, wrapped collection legend)."""
import datetime, hashlib, json, os, sys, traceback, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
BASE = os.environ.get("MB102_BASE", "http://8.134.86.249/laoyoufen/")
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
        req = urllib.request.Request(BASE + rel + "?mb102check=" + stamp, headers={"Cache-Control": "no-cache"})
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

PANE_SNAP = """() => {
  const m=[...document.querySelectorAll('#hud .modal')].find(e=>!e.hidden&&getComputedStyle(e).display!=='none');
  if(!m) return {modal:false};
  const box=m.querySelector('.modalbox'), panes=[...m.querySelectorAll('.pane[data-pane]')].filter(e=>!e.hidden&&getComputedStyle(e).display!=='none');
  const pane=panes[0], csb=box?getComputedStyle(box):null;
  const heads=pane?[...pane.querySelectorAll('.sechd')].map(e=>{const c=getComputedStyle(e);return {bg:c.backgroundColor,color:c.color,bb:c.borderBottomWidth+' '+c.borderBottomStyle+' '+c.borderBottomColor};}):[];
  return {modal:true,tab:pane?.dataset.pane||'',title:(m.querySelector('.mtitle')?.innerText||'').trim(),
    boxBg:csb?.backgroundColor||'',boxBorder:csb?.borderTopWidth+' '+csb?.borderTopStyle+' '+csb?.borderTopColor,
    headCount:heads.length,badHeads:heads.filter(h=>h.bg!=='rgb(38, 48, 60)'||h.color!=='rgb(244, 228, 188)'||h.bb!=='3px solid rgb(215, 163, 67)').length,
    pane:pane?{sw:pane.scrollWidth,cw:pane.clientWidth}:null,vw:innerWidth,sw:document.documentElement.scrollWidth};
}"""

PERK_SNAP = """() => {
  const m=[...document.querySelectorAll('#hud .modal')].find(e=>!e.hidden&&getComputedStyle(e).display!=='none');
  if(!m) return {modal:false};
  const pane=[...m.querySelectorAll('.pane[data-pane]')].find(e=>!e.hidden&&getComputedStyle(e).display!=='none');
  const cells=pane?[...pane.querySelectorAll('.ptree .pc')]:[];
  const rects=cells.map(e=>{const r=e.getBoundingClientRect();return {x:+r.x.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),sw:e.scrollWidth,cw:e.clientWidth,sh:e.scrollHeight,ch:e.clientHeight,nowrap:getComputedStyle(e.querySelector('.pcname')||e).whiteSpace};});
  return {tab:pane?.dataset.pane||'',count:cells.length,cols:new Set(rects.map(r=>Math.round(r.x))).size,
    minW:rects.length?Math.min(...rects.map(r=>r.w)):0,minH:rects.length?Math.min(...rects.map(r=>r.h)):0,
    maxOverflow:Math.max(0,...rects.map(r=>r.sw-r.cw)),allNowrap:rects.length>0&&rects.every(r=>r.nowrap==='nowrap')};
}"""

PORTRAIT_SNAP = """() => {
  const q=(s)=>document.querySelector(s); const vis=(e)=>e&&e.getBoundingClientRect().width>0&&getComputedStyle(e).display!=='none';
  const m=[...document.querySelectorAll('#hud .modal')].find(e=>!e.hidden&&getComputedStyle(e).display!=='none');
  const box=m?.querySelector('.modalbox'); const tabs=m?[...m.querySelectorAll('.modalhd .mtabs button')]:[];
  const tr=m?[...tabs.map(b=>{const r=b.getBoundingClientRect();return {t:(b.innerText||'').trim(),x:+r.x.toFixed(1),right:+r.right.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),fs:parseFloat(getComputedStyle(b).fontSize)};})]:[];
  const body=m?.querySelector('.modalbody'); const br=body?.getBoundingClientRect();
  const activePane=m?[...m.querySelectorAll('.pane[data-pane]')].find(e=>!e.hidden&&getComputedStyle(e).display!=='none'):null;
  const tr2=activePane?.querySelector('.trow2'); const tw=activePane?.querySelector('.trow2 .twhat');
  const steps=[...document.querySelectorAll('#cook .cstep')]; const chips=[...document.querySelectorAll('#tray .chip')];
  return {skin:document.documentElement.getAttribute('data-classic-skin'), stage:(()=>{const e=q('#stage'),r=e.getBoundingClientRect();return {w:+r.width.toFixed(1),h:+r.height.toFixed(1),scale:getComputedStyle(document.documentElement).getPropertyValue('--stage-scale').trim()};})(),
    pill:(()=>{const e=q('#topbar .pill');const c=e?getComputedStyle(e):null;return e?{bg:c.backgroundColor,color:c.color}:null;})(),
    stepBgs:steps.map(e=>getComputedStyle(e).backgroundColor), chipCount:chips.length, chipBg:chips[0]?getComputedStyle(chips[0]).backgroundColor:null,
    modal:!!m, modalTitle:m?.querySelector('.mtitle')?.innerText||'', boxRight:box?+box.getBoundingClientRect().right.toFixed(1):0, boxW:box?+box.getBoundingClientRect().width.toFixed(1):0,
    tabs:tr, modalSW:body?body.scrollWidth:0, modalCW:body?body.clientWidth:0,
    trow2Right:tr2?+tr2.getBoundingClientRect().right.toFixed(1):0, whatRight:tw?+tw.getBoundingClientRect().right.toFixed(1):0,
    whatWhiteSpace:tw?getComputedStyle(tw).whiteSpace:null, whatOverflow:tw?getComputedStyle(tw).overflow:null,
    summaries:[...activePane?.querySelectorAll('.mpage > summary')||[]].map(e=>+e.getBoundingClientRect().height.toFixed(1)),
    lbtns:[...activePane?.querySelectorAll('.lbtns button')||[]].map(e=>{const r=e.getBoundingClientRect();return {w:r.width,h:r.height};})};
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
        pg.locator(f'#hud .modal .modalhd [data-tab2="{tab}"]').click(); pg.wait_for_timeout(300)


def main() -> int:
    rec = {"started_at": datetime.datetime.now().isoformat(timespec="seconds"), "deployed": check_online_bytes()}
    errs = {"page_errors": [], "console_errors_non_api": [], "bad_non_api": [], "api_rows": [], "reqs": []}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True); rec["browser"] = "Chromium " + browser.version
        # 1) daily
        cd = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, locale="zh-CN")
        dp = cd.new_page(); hook(dp, "daily", errs)
        dp.goto(BASE + "?mode=daily&seed=165", wait_until="load", timeout=45000)
        dp.wait_for_selector(".sitecard", timeout=30000); dp.locator('[data-site="alley"]').click()
        dp.wait_for_selector("[data-chips] .chip", timeout=8000); dp.locator("[data-chips] .chip").first.click()
        dp.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
        dp.locator("[data-open]").click(); dp.wait_for_selector('[data-act="flow-to-cards"]', timeout=20000)
        dp.locator('[data-act="flow-to-cards"]').click(); dp.wait_for_selector(".v5-card-hot", timeout=10000)
        dp.wait_for_function("()=>document.querySelector('[data-v5-select-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        daily = dp.evaluate(SELECT_SNAP); dp.screenshot(path=str(OUT / "W0-online-mb102-daily-select.png")); cd.close()
        # 2) desktop classic
        cc = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, locale="zh-CN")
        cp = cc.new_page(); hook(cp, "desktop", errs); enter_classic(cp, BASE)
        open_modal(cp, "recipe"); panes = {}
        for tab in ["recipe", "staff", "shop", "perk", "contest", "collection", "ledger"]:
            if tab != "recipe":
                cp.locator(f'#hud .modal .modalhd [data-tab2="{tab}"]').click(); cp.wait_for_timeout(250)
            panes[tab] = cp.evaluate(PANE_SNAP)
        cp.locator('#hud .modal .modalhd [data-tab2="perk"]').click(); cp.wait_for_timeout(300)
        perk = cp.evaluate(PERK_SNAP); cp.screenshot(path=str(OUT / "W0-online-mb102-desktop-perk.png")); cc.close()
        # 3) portrait 390x844
        mc = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1, is_mobile=True, has_touch=True, locale="zh-CN")
        mp = mc.new_page(); hook(mp, "portrait", errs); enter_classic(mp, BASE)
        b = mp.locator("[data-openpill]")
        if b.count() and not b.is_disabled():
            b.click(); mp.wait_for_timeout(1000)
        open_modal(mp, "collection"); mp.wait_for_timeout(300)
        portrait = mp.evaluate(PORTRAIT_SNAP); mp.screenshot(path=str(OUT / "W0-online-mb102-portrait-collection.png"))
        mp.locator('#hud .modal .modalhd [data-tab2="staff"]').click(); mp.wait_for_timeout(250)
        staff = mp.evaluate(PORTRAIT_SNAP)
        mp.locator('#hud .modal .modalhd [data-tab2="contest"]').click(); mp.wait_for_timeout(250)
        contest = mp.evaluate(PORTRAIT_SNAP)
        mc.close(); browser.close()

    tab_ok = all(t["x"] >= 0 and t["right"] <= portrait["boxRight"] + 1 and t["w"] >= 44 and t["h"] >= 43.5 and t["fs"] >= 13.5 for t in portrait["tabs"])
    checks = {
        "desktop_seven_panes_v5_no_overflow": all(p.get("modal") and p.get("boxBg") == "rgb(251, 240, 205)" and p.get("boxBorder") == "3px solid rgb(23, 24, 32)" and p.get("badHeads", 1) == 0 and p.get("pane", {}).get("sw", 99999) <= p.get("pane", {}).get("cw", 0) + 2 and p.get("sw", 9999) <= p.get("vw", 0) for p in panes.values()) and [p.get("tab") for p in panes.values()] == ["recipe", "staff", "shop", "perk", "contest", "collection", "ledger"],
        "desktop_perk_four_columns": perk.get("tab") == "perk" and perk.get("count") == 16 and perk.get("cols") == 4 and perk.get("minW", 0) >= 140 and perk.get("minH", 0) >= 52 and perk.get("maxOverflow") == 0 and perk.get("allNowrap") is True,
        "portrait_skin_and_steps_chips": portrait.get("skin") == "v5" and abs(portrait["stage"]["w"] - 390) <= 1 and abs(portrait["stage"]["h"] - 843.7) <= 2 and len(portrait["stepBgs"]) == 4 and all(x in ("rgb(255, 243, 210)", "rgb(232, 178, 76)", "rgb(61, 125, 80)") for x in portrait["stepBgs"]) and portrait.get("chipBg") == "rgb(255, 243, 210)" and portrait["chipCount"] == 21 and portrait.get("pill", {}).get("color") == "rgb(255, 253, 242)",
        "portrait_seven_tabs_fit_clickable": portrait.get("modal") and len(portrait["tabs"]) == 7 and tab_ok and portrait["modalSW"] <= portrait["modalCW"] + 1,
        "portrait_collection_legend_wraps": portrait["whatWhiteSpace"] == "normal" and portrait["trow2Right"] <= portrait["boxRight"] + 1 and portrait["modalSW"] <= portrait["modalCW"] + 1,
        "portrait_manual_summaries_44px": len(portrait["summaries"]) > 0 and min(portrait["summaries"]) >= 43.5,
        "portrait_staff_contest_lbtns_44px": all(len(x["lbtns"]) >= 3 and min(b["w"] for b in x["lbtns"]) >= 43.5 and min(b["h"] for b in x["lbtns"]) >= 43.5 for x in (staff, contest)),
    }
    rec.update({"daily_select": daily, "desktop_panes": panes, "desktop_perk": perk, "portrait": portrait, "staff": staff, "contest": contest, "checks": checks})
    rec.update({"page_errors": errs["page_errors"], "console_errors_non_api": errs["console_errors_non_api"], "bad_responses_non_api": errs["bad_non_api"], "api_request_count": len(errs["api_rows"]), "api_rows": errs["api_rows"][:30], "api_non_2xx": [x for x in errs["api_rows"] if not (200 <= x["status"] < 400)], "requests_total": len(errs["reqs"])})
    d = rec["deployed"]
    rec["ok"] = bool(d["checked"] > 0 and d["same"] == d["checked"] and d["index_names_deployed_js"] and d["index_names_deployed_css"]
                     and daily.get("art") == "v5" and daily.get("act") == "cards" and daily.get("select") and daily["select"].get("ready") == "1" and not daily["select"].get("issues") and daily.get("cards", 0) >= 1
                     and all(checks.values()) and not rec["page_errors"] and not rec["console_errors_non_api"] and not rec["bad_responses_non_api"] and not rec["api_non_2xx"])
    rec["finished_at"] = datetime.datetime.now().isoformat(timespec="seconds")
    (OUT / "W0-online-mb102.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"ok": rec["ok"], "browser": rec["browser"], "deployed": {"checked": d["checked"], "same": d["same"], "index_names_deployed_js": d["index_names_deployed_js"], "index_names_deployed_css": d["index_names_deployed_css"], "local_index_assets": d["local_index_assets"]}, "daily_select": daily, "checks": checks, "page_errors": rec["page_errors"], "console_errors_non_api": rec["console_errors_non_api"], "bad_responses_non_api": rec["bad_responses_non_api"], "api_request_count": rec["api_request_count"], "api_non_2xx": rec["api_non_2xx"], "requests_total": rec["requests_total"]}, ensure_ascii=False, indent=1))
    return 0 if rec["ok"] else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        traceback.print_exc(); print("W0_ONLINE_FAIL:", repr(e)); sys.exit(3)
