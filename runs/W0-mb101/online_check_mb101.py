# -*- coding: utf-8 -*-
"""MB101 online check: deployed bytes == local dist; fresh Chromium confirms
default daily V5 select still works, classic deep tabs use V5 ledger headers,
desktop 1440 perk tree is four readable columns, prefs opens/closes, and the
844x390 landscape mobile dock opens recipe -> perk with readable cells.
No mocks/force; real clicks only.
"""
import datetime
import hashlib
import json
import os
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
BASE = os.environ.get("MB101_BASE", "http://8.134.86.249/laoyoufen/")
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
            BASE + rel + "?mb101check=" + stamp,
            headers={"Cache-Control": "no-cache"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            online = resp.read()
            status = resp.status
        rows.append({"path": rel, "status": status, "bytes": len(local),
                     "same": sha(local) == sha(online),
                     "local_sha256": sha(local), "online_sha256": sha(online)})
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

ROOT_SNAP = """() => {
  const cs = getComputedStyle(document.documentElement);
  return {skin: document.documentElement.dataset.classicSkin || '',
    ink: cs.getPropertyValue('--ink').trim(), paper: cs.getPropertyValue('--paper').trim(),
    gold: cs.getPropertyValue('--gold').trim(), ink2: cs.getPropertyValue('--ink2').trim(),
    styleAttr: document.documentElement.getAttribute('style') || ''};
}"""

PANE_SNAP = """() => {
  const m=[...document.querySelectorAll('#hud .modal')].find(e=>!e.hidden&&getComputedStyle(e).display!=='none');
  if(!m) return {modal:false};
  const box=m.querySelector('.modalbox');
  const panes=[...m.querySelectorAll('.pane[data-pane]')].filter(e=>!e.hidden&&getComputedStyle(e).display!=='none');
  const pane=panes[0];
  const csb=box?getComputedStyle(box):null;
  const heads=pane?[...pane.querySelectorAll('.sechd')].map(e=>{const c=getComputedStyle(e);return {bg:c.backgroundColor,color:c.color,bb:c.borderBottomWidth+' '+c.borderBottomStyle+' '+c.borderBottomColor,text:(e.innerText||'').trim().slice(0,80)};}):[];
  return {modal:true,tab:pane?.dataset.pane||'',title:(m.querySelector('.mtitle')?.innerText||'').trim(),
    boxBg:csb?.backgroundColor||'',boxBorder:csb?.borderTopWidth+' '+csb?.borderTopStyle+' '+csb?.borderTopColor,
    boxShadow:csb?.boxShadow||'',heads:heads,headCount:heads.length,
    badHeads:heads.filter(h=>h.bg!=='rgb(38, 48, 60)'||h.color!=='rgb(244, 228, 188)'||h.bb!=='3px solid rgb(215, 163, 67)').length,
    pane:pane?{sw:pane.scrollWidth,cw:pane.clientWidth}:null,vw:innerWidth,sw:document.documentElement.scrollWidth};
}"""

PERK_SNAP = """() => {
  const m=[...document.querySelectorAll('#hud .modal')].find(e=>!e.hidden&&getComputedStyle(e).display!=='none');
  if(!m) return {modal:false};
  const pane=[...m.querySelectorAll('.pane[data-pane]')].find(e=>!e.hidden&&getComputedStyle(e).display!=='none');
  const cells=pane?[...pane.querySelectorAll('.ptree .pc')]:[];
  const rects=cells.map(e=>{const r=e.getBoundingClientRect();return {x:+r.x.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),sw:e.scrollWidth,cw:e.clientWidth,sh:e.scrollHeight,ch:e.clientHeight,text:(e.innerText||'').trim().slice(0,30),nowrap:getComputedStyle(e.querySelector('.pcname')||e).whiteSpace};});
  const cols=rects.length?new Set(rects.map(r=>Math.round(r.x))).size:0;
  const mt=Math.min(...rects.map(r=>r.w),0);
  const mh=Math.min(...rects.map(r=>r.h),0);
  return {modal:true,tab:pane?.dataset.pane||'',count:cells.length,cols:cols,
    minW:rects.length?Math.min(...rects.map(r=>r.w)):0,minH:rects.length?Math.min(...rects.map(r=>r.h)):0,
    maxOverflow:Math.max(0,...rects.map(r=>r.sw-r.cw)),maxVOverflow:Math.max(0,...rects.map(r=>r.sh-r.ch)),
    allNowrap:rects.length>0&&rects.every(r=>r.nowrap==='nowrap'),hasNames:cells.some(e=>/爆得透|锅气不散/.test(e.innerText||'')),
    names:rects.map(r=>r.text),vw:innerWidth,sw:document.documentElement.scrollWidth};
}"""

PREFS_SNAP = """() => {
  const m=document.querySelector('.prefmodal');
  if(!m||m.hidden||getComputedStyle(m).display==='none') return {modal:false};
  const box=m.querySelector('.prefbox')||m.querySelector('.card')||m.firstElementChild;
  const r=box.getBoundingClientRect(), c=getComputedStyle(box);
  const close=m.querySelector('.mclose,.prefclose,[data-prefclose]'); const cr=close?.getBoundingClientRect();
  return {modal:true,x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),
    bg:c.backgroundColor,border:c.borderTopWidth+' '+c.borderTopStyle+' '+c.borderTopColor,shadow:c.boxShadow,
    close:close?{x:+cr.x.toFixed(1),w:+cr.width.toFixed(1),h:+cr.height.toFixed(1)}:null,
    text:(m.innerText||'').slice(0,80)};
}"""


def hook(pg, label, page_errors, console_errors, bad_non_api, api_rows, reqs):
    pg.on("pageerror", lambda e: page_errors.append({"label": label, "error": str(e)[:500]}))
    pg.on("console", lambda m: console_errors.append({"label": label, "text": m.text[:300], "url": str((m.location or {}).get("url") or "")[:260]}) if m.type == "error" and API_MARK not in str((m.location or {}).get("url") or "") else None)

    def on_response(r):
        if API_MARK in r.url:
            api_rows.append({"status": r.status, "url": r.url[:260]})
        elif r.status >= 400:
            bad_non_api.append({"status": r.status, "url": r.url[:260]})
    pg.on("response", on_response)
    pg.on("request", lambda r: reqs.append(r.url))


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
    pg.locator("#bottombar [data-tab]").first.click()
    pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=15000)
    pg.wait_for_timeout(200)
    if tab != "recipe":
        pg.locator(f'#hud .modal .modalhd [data-tab2="{tab}"]').click()
        pg.wait_for_timeout(250)


def main() -> int:
    rec = {"started_at": datetime.datetime.now().isoformat(timespec="seconds")}
    rec["deployed"] = check_online_bytes()
    page_errors, console_errors, bad_non_api, api_rows, reqs = [], [], [], [], []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        rec["browser"] = "Chromium " + browser.version

        # 1) default daily select regression
        cd = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, locale="zh-CN")
        dp = cd.new_page(); hook(dp, "daily", page_errors, console_errors, bad_non_api, api_rows, reqs)
        dp.goto(BASE + "?mode=daily&seed=165", wait_until="load", timeout=45000)
        dp.wait_for_selector(".sitecard", timeout=30000)
        dp.locator('[data-site="alley"]').click()
        dp.wait_for_selector("[data-chips] .chip", timeout=8000)
        dp.locator("[data-chips] .chip").first.click()
        dp.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
        dp.locator("[data-open]").click()
        dp.wait_for_selector('[data-act="flow-to-cards"]', timeout=20000)
        dp.locator('[data-act="flow-to-cards"]').click()
        dp.wait_for_selector(".v5-card-hot", timeout=10000)
        dp.wait_for_function("()=>document.querySelector('[data-v5-select-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        dp.wait_for_timeout(300)
        daily = dp.evaluate(SELECT_SNAP)
        dp.screenshot(path=str(OUT / "W0-online-mb101-daily-select.png"))
        cd.close()

        # 2) desktop classic 1440×900: deep tabs, perk, prefs
        cc = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, locale="zh-CN")
        cp = cc.new_page(); hook(cp, "desktop", page_errors, console_errors, bad_non_api, api_rows, reqs)
        enter_classic(cp, BASE)
        root = cp.evaluate(ROOT_SNAP)
        open_modal(cp, "recipe")
        panes = {}
        for tab in ["recipe", "staff", "shop", "perk", "contest", "collection", "ledger"]:
            if tab != "recipe":
                cp.locator(f'#hud .modal .modalhd [data-tab2="{tab}"]').click()
                cp.wait_for_timeout(250)
            panes[tab] = cp.evaluate(PANE_SNAP)
        # The loop ends on ledger; switch back to perk before measuring/screenshotting
        # the perk tree (matches the offline probe, not a relaxed assertion).
        cp.locator('#hud .modal .modalhd [data-tab2="perk"]').click()
        cp.wait_for_timeout(300)
        perk_d = cp.evaluate(PERK_SNAP)
        cp.screenshot(path=str(OUT / "W0-online-mb101-desktop-perk.png"))
        cp.locator("#hud .modal [data-mclose]").click()
        cp.wait_for_selector("#hud .modal .modalbox", state="hidden", timeout=10000)
        cp.locator("[data-prefs]").click()
        cp.wait_for_selector(".prefmodal .prefbox", state="visible", timeout=10000)
        cp.wait_for_timeout(200)
        prefs = cp.evaluate(PREFS_SNAP)
        cp.screenshot(path=str(OUT / "W0-online-mb101-desktop-prefs.png"))
        cp.locator(".prefmodal .mclose, .prefmodal .prefclose, .prefmodal [data-prefclose]").first.click()
        cp.wait_for_timeout(250)
        prefs_closed = not cp.evaluate("()=>Array.from(document.querySelectorAll('.prefmodal')).some(e=>!e.hidden&&getComputedStyle(e).display!=='none')")
        cc.close()

        # 3) mobile landscape 844×390: dock -> recipe -> perk
        mc = browser.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1, is_mobile=True, has_touch=True, locale="zh-CN")
        mp = mc.new_page(); hook(mp, "mobile", page_errors, console_errors, bad_non_api, api_rows, reqs)
        enter_classic(mp, BASE)
        if mp.evaluate("()=>document.body.classList.contains('dock-collapsed')"):
            mp.locator("#phone-dock [data-dock-toggle]").click()
            mp.wait_for_timeout(200)
        mp.locator('#phone-dock [data-tab="recipe"]').click()
        mp.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=15000)
        mp.wait_for_timeout(250)
        pane_recipe_m = mp.evaluate(PANE_SNAP)
        mp.locator('#hud .modal .modalhd [data-tab2="perk"]').click()
        mp.wait_for_timeout(300)
        perk_m = mp.evaluate(PERK_SNAP)
        pane_m = mp.evaluate(PANE_SNAP)
        mp.screenshot(path=str(OUT / "W0-online-mb101-mobile-perk.png"))
        mc.close()
        browser.close()

    rec.update({"daily_select": daily, "desktop_root": root, "desktop_panes": panes,
                "desktop_perk": perk_d, "desktop_prefs": prefs, "desktop_prefs_closed": prefs_closed,
                "mobile_perk": perk_m, "mobile_pane": pane_m, "mobile_pane_recipe": pane_recipe_m,
                "page_errors": page_errors, "console_errors_non_api": console_errors,
                "bad_responses_non_api": bad_non_api, "api_request_count": len(api_rows),
                "api_rows": api_rows[:40], "api_non_2xx": [x for x in api_rows if not (200 <= x["status"] < 400)],
                "requests_total": len(reqs)})

    def good_pane(p, tol=2):
        return (p.get("modal") and p.get("boxBg") == "rgb(251, 240, 205)" and p.get("boxBorder") == "3px solid rgb(23, 24, 32)"
                and p.get("badHeads", 1) == 0 and p.get("pane", {}).get("sw", 99999) <= p.get("pane", {}).get("cw", 0) + tol
                and p.get("sw", 9999) <= p.get("vw", 0))

    checks = {
        "desktop_root_v5_no_inline_old": root.get("skin") == "v5" and root.get("ink") == "#171820"
            and root.get("paper") == "#fbf0cd" and root.get("gold") == "#d7a343" and root.get("ink2") == "#26303c"
            and "--ink:" not in (root.get("styleAttr") or "") and "--gold:" not in (root.get("styleAttr") or ""),
        "desktop_seven_tabs_v5_headers_no_overflow": all(good_pane(p) for p in panes.values())
            and [p.get("tab") for p in panes.values()] == ["recipe", "staff", "shop", "perk", "contest", "collection", "ledger"],
        "desktop_perk_four_readable_columns": perk_d.get("tab") == "perk" and perk_d.get("count") == 16 and perk_d.get("cols") == 4
            and perk_d.get("minW", 0) >= 140 and perk_d.get("minH", 0) >= 52 and perk_d.get("maxOverflow") == 0
            and perk_d.get("maxVOverflow") == 0 and perk_d.get("allNowrap") is True and perk_d.get("hasNames") is True,
        "desktop_prefs_v5_and_close": prefs.get("modal") and prefs.get("bg") == "rgb(251, 240, 205)"
            and prefs.get("border") == "3px solid rgb(23, 24, 32)" and prefs.get("x", -1) >= 0 and prefs.get("y", -1) >= 0
            and prefs.get("x", 9999) + prefs.get("w", 0) <= 1440 and prefs.get("y", 9999) + prefs.get("h", 0) <= 900
            and "设置" in (prefs.get("text") or "") and prefs.get("close") and prefs["close"].get("w", 0) >= 44
            and prefs["close"].get("h", 0) >= 44 and prefs_closed,
        "mobile_landscape_perk_four_readable_columns": perk_m.get("tab") == "perk" and perk_m.get("count") == 16
            and perk_m.get("cols") == 4 and perk_m.get("minW", 0) >= 120 and perk_m.get("minH", 0) >= 44
            and perk_m.get("maxOverflow") == 0 and perk_m.get("maxVOverflow") == 0
            and perk_m.get("allNowrap") is True and perk_m.get("hasNames") is True,
        "mobile_landscape_recipe_v5_shell_within_offset": good_pane(pane_recipe_m, 16),
    }
    rec["classic_checks"] = {k: ("ok" if v else "bad") for k, v in checks.items()}
    d = rec["deployed"]
    rec["ok"] = bool(
        d["checked"] > 0 and d["same"] == d["checked"] and d["index_names_deployed_js"] and d["index_names_deployed_css"]
        and daily.get("art") == "v5" and daily.get("act") == "cards" and daily.get("select")
        and daily["select"].get("ready") == "1" and not daily["select"].get("issues") and daily.get("cards", 0) >= 1
        and all(checks.values()) and not page_errors and not console_errors and not bad_non_api and not rec["api_non_2xx"])
    rec["finished_at"] = datetime.datetime.now().isoformat(timespec="seconds")
    (OUT / "W0-online-mb101.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {k: rec[k] for k in ("ok", "browser", "deployed", "daily_select", "classic_checks", "page_errors",
                                   "console_errors_non_api", "bad_responses_non_api", "api_request_count",
                                   "api_non_2xx", "requests_total")}
    if not rec["ok"]:
        summary["details"] = {"root": root, "panes": panes, "perk_d": perk_d, "prefs": prefs,
                              "prefs_closed": prefs_closed, "perk_m": perk_m, "pane_m": pane_m, "pane_recipe_m": pane_recipe_m}
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if rec["ok"] else 2


if __name__ == "__main__":
    import sys
    try:
        sys.exit(main())
    except Exception as e:
        import traceback
        traceback.print_exc()
        print("W0_ONLINE_FAIL:", repr(e))
        sys.exit(3)
