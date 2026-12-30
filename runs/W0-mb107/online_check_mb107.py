# -*- coding: utf-8 -*-
"""MB107 online check: deployed bytes == local dist; fresh Chromium confirms
daily V5 select, classic deep-tab V5 residual finish, settings paper/solid
rows, landscape recipe fit, and the S2 right/stove/toppings smoke render.
Real clicks only; no mocks."""
import datetime, hashlib, json, os, re, sys, traceback, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
BASE = os.environ.get("MB107_BASE", "http://8.134.86.249/laoyoufen/")
DIST = ROOT / "game" / "dist"
API_MARK = "/laoyou-api/"
TABS = ["recipe", "staff", "shop", "perk", "contest", "collection", "ledger"]


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check_online_bytes() -> dict:
    rows = []
    stamp = str(int(datetime.datetime.now().timestamp()))
    for f in sorted(p for p in DIST.rglob("*") if p.is_file()):
        rel = f.relative_to(DIST).as_posix()
        local = f.read_bytes()
        req = urllib.request.Request(BASE + rel + "?mb107check=" + stamp,
                                     headers={"Cache-Control": "no-cache"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            online = resp.read(); status = resp.status
        rows.append({"path": rel, "status": status, "bytes": len(local), "same": sha(local) == sha(online),
                     "local_sha256": sha(local), "online_sha256": sha(online)})
    index = (DIST / "index.html").read_text(encoding="utf-8")
    js = sorted(p.name for p in (DIST / "assets").glob("index-*.js"))
    css = sorted(p.name for p in (DIST / "assets").glob("index-*.css"))
    return {"checked": len(rows), "same": sum(1 for r in rows if r["same"]), "rows": rows,
            "index_names_deployed_js": any(n in index for n in js),
            "index_names_deployed_css": any(n in index for n in css),
            "local_index_assets": js + css}


def hook(pg, label, errs):
    pg.on("pageerror", lambda e: errs["page_errors"].append({"label": label, "error": str(e)[:400]}))
    def on_console(m):
        if m.type != "error":
            return
        loc = m.location or {}
        url = str(loc.get("url") or "")
        if API_MARK in url:
            return
        errs["console_errors_non_api"].append({"label": label, "text": m.text[:240], "url": url[:200]})
    pg.on("console", on_console)
    def on_response(r):
        if API_MARK in r.url:
            errs["api_rows"].append({"status": r.status, "url": r.url[:200]})
        elif r.status >= 400:
            errs["bad_non_api"].append({"status": r.status, "url": r.url[:200]})
    pg.on("response", on_response)
    pg.on("request", lambda r: errs["reqs"].append(r.url))


def enter_classic(pg, base, seed=11, open_shop=False):
    pg.goto(f"{base.rstrip('/')}/?mode=classic&seed={seed}", wait_until="load", timeout=45000)
    pg.wait_for_selector(".sitecard", timeout=35000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=10000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=20000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=20000)
    pg.wait_for_timeout(750)
    if open_shop:
        pg.locator("[data-openpill]").first.click()
        pg.wait_for_function("()=>window.__laoyou?.state?.phase==='open'", timeout=12000)
        pg.wait_for_timeout(500)
        s = pg.locator("[data-guide-skip]")
        if s.count():
            s.first.click(); pg.wait_for_timeout(250)


def open_tab(pg, tab):
    if pg.locator('#hud .modal:not([hidden]) .modalhd [data-tab2]').count() == 0:
        pg.locator('#bottombar [data-tab="recipe"]').click()
        pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=15000)
    pg.wait_for_timeout(200)
    pg.locator(f'#hud .modal:not([hidden]) .modalhd [data-tab2="{tab}"]').click()
    pg.wait_for_function(
        """(t)=>{const m=[...document.querySelectorAll('#hud .modal')].find(e=>!e.hidden&&getComputedStyle(e).display!=='none');
        if(!m)return false;const p=[...m.querySelectorAll('.pane[data-pane]')].find(e=>!e.hidden&&getComputedStyle(e).display!=='none');
        return !!p&&p.dataset.pane===t;}""", arg=tab, timeout=10000)
    pg.wait_for_timeout(250)


PANE_SNAP = """() => {
  const modal=[...document.querySelectorAll('#hud .modal')].find(m=>!m.hidden&&getComputedStyle(m).display!=='none');
  if(!modal)return {modal:false};
  const pane=[...modal.querySelectorAll('.pane[data-pane]')].find(e=>!e.hidden&&getComputedStyle(e).display!=='none');
  if(!pane)return {modal:true,pane:''};
  const bgOf=(el)=>{let p=el;while(p){const c=getComputedStyle(p).backgroundColor;if(c&&c!=='rgba(0, 0, 0, 0)'&&!c.startsWith('rgba(0, 0, 0, 0'))return c;p=p.parentElement;}return '';};
  const hints=[...pane.querySelectorAll('.sechint')].map(e=>{const c=getComputedStyle(e);return {text:(e.innerText||'').trim().slice(0,40),color:c.color,bg:bgOf(e),opacity:c.opacity,fs:c.fontSize};});
  const badLines=[...pane.querySelectorAll('.lrow,.empty2,.nrow2,.mpage')].map(e=>{const c=getComputedStyle(e);return {cls:String(e.className||''),bt:c.borderTopStyle,bb:c.borderBottomStyle};}).filter(x=>['dotted','dashed'].includes(x.bt)||['dotted','dashed'].includes(x.bb));
  const locks=[...pane.querySelectorAll('.mcell.lock')].map(e=>{const c=getComputedStyle(e);return {opacity:c.opacity,borderStyle:c.borderTopStyle,bg:c.backgroundColor,color:c.color};});
  const tcards=[...pane.querySelectorAll('.tcard:not(.on)')].map(e=>{const c=getComputedStyle(e);return {opacity:c.opacity,borderStyle:c.borderTopStyle,bg:c.backgroundColor,color:c.color};});
  const shopmap=pane.querySelector('.shopmap');const sm=shopmap?getComputedStyle(shopmap).boxShadow:'';
  const pcs=[...pane.querySelectorAll('.ptree .pc')].map(e=>{const c=getComputedStyle(e);return {cls:String(e.className||''),opacity:c.opacity,borderStyle:c.borderTopStyle,color:c.color,shadow:c.boxShadow};});
  return {modal:true,tab:pane.dataset.pane,hints,badLines,locks,tcards,shopShadow:sm,pcs,
    paneScroll:{sw:pane.scrollWidth,cw:pane.clientWidth},
    mbScroll:(()=>{const b=modal.querySelector('.modalbody');return b?{sw:b.scrollWidth,cw:b.clientWidth}:null;})(),
    viewport:{w:innerWidth,h:innerHeight,sw:document.documentElement.scrollWidth}};
}"""

PREFS_SNAP = """() => {
  const box=document.querySelector('#hud .prefmodal .prefbox');
  if(!box)return {open:false};
  const cs=getComputedStyle(box);const vw=innerWidth,vh=innerHeight;const r=box.getBoundingClientRect();
  const rows=[...box.querySelectorAll('.prefrow')].map(e=>{const c=getComputedStyle(e);return {bb:c.borderBottomStyle,bc:c.borderBottomColor};});
  return {open:true,bg:cs.backgroundColor,border:cs.borderTopWidth+' '+cs.borderTopStyle+' '+cs.borderTopColor,shadow:cs.boxShadow,
    x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),
    inViewport:r.x>=-0.5&&r.y>=-0.5&&r.right<=vw+0.5&&r.bottom<=vh+0.5,
    rows:rows.length,badRows:rows.filter(x=>x.bb==='dotted'||x.bb==='dashed').length};
}"""

SELECT_SNAP = """() => {
  const sh=document.querySelector('.daily-shell'), cv=document.querySelector('[data-v5-select-canvas]');
  return {act:sh?.dataset.act||null, art:sh?.dataset.art||null,
    select:cv?{ready:cv.dataset.v5Ready||'',issues:cv.dataset.v5Issues||''}:null,
    cards:document.querySelectorAll('button.daily-card[data-card-id]')?.length||0};
}"""

S2_SNAP = """() => {
  const s=window.__laoyou.state, txt=(sel)=>document.querySelector(sel)?.innerText?.trim()||'';
  return {cash:txt('[data-cash]'), rev:txt('[data-rev]'), target:txt('[data-target]'), grade:txt('[data-grade]'),
    stateCash:s.cash, stateMonthRevenue:s.monthRevenue, stateMonthTarget:s.monthTarget, stateGrade:s.gradeLevel,
    rightText:txt('#right').slice(0,220), cookText:txt('#cook').slice(0,220), trayText:txt('#tray').slice(0,220),
    trayChips:document.querySelectorAll('#tray .chip,#tray [data-topping],#tray button').length,
    todayEntry:document.querySelectorAll('#todaycards [data-today-open]').length};
}"""


def rgb(s):
    m = re.search(r"rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)", s or "")
    return tuple(float(x) for x in m.groups()) if m else None


def lum(c):
    if not c:
        return None
    vals = []
    for v in c[:3]:
        v = v / 255.0
        vals.append(v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4)
    return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]


def contrast(a, b):
    la, lb = lum(rgb(a)), lum(rgb(b))
    if la is None or lb is None:
        return 0.0
    hi, lo = max(la, lb), min(la, lb)
    return round((hi + 0.05) / (lo + 0.05), 2)


def main() -> int:
    rec = {"started_at": datetime.datetime.now().isoformat(timespec="seconds"),
           "deployed": check_online_bytes()}
    errs = {"page_errors": [], "console_errors_non_api": [], "bad_non_api": [], "api_rows": [], "reqs": []}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        rec["browser"] = "Chromium " + browser.version

        # 1) daily V5 select regression
        cd = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, locale="zh-CN")
        dp = cd.new_page(); hook(dp, "daily", errs)
        dp.goto(BASE + "?mode=daily&seed=165", wait_until="load", timeout=45000)
        dp.wait_for_selector(".sitecard", timeout=35000); dp.locator('[data-site="alley"]').click()
        dp.wait_for_selector("[data-chips] .chip", timeout=10000); dp.locator("[data-chips] .chip").first.click()
        dp.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=20000)
        dp.locator("[data-open]").click(); dp.wait_for_selector('[data-act="flow-to-cards"]', timeout=25000)
        dp.locator('[data-act="flow-to-cards"]').click(); dp.wait_for_selector(".v5-card-hot", timeout=12000)
        dp.wait_for_function("()=>document.querySelector('[data-v5-select-canvas]')?.dataset.v5Ready==='1'", timeout=20000)
        daily = dp.evaluate(SELECT_SNAP); dp.screenshot(path=str(OUT / "W0-online-mb107-daily-select.png")); cd.close()

        # 2) desktop classic: seven deep tabs residual colours + settings + S2 smoke
        cc = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, locale="zh-CN")
        cp = cc.new_page(); hook(cp, "desktop", errs); enter_classic(cp, BASE)
        snaps = {}
        for tab in TABS:
            open_tab(cp, tab); snaps[tab] = cp.evaluate(PANE_SNAP)
        hints = []
        for tab, s in snaps.items():
            for h in s.get("hints", []):
                hints.append({"tab": tab, **h, "contrast": contrast(h["color"], h["bg"])})
        bad_hints = [h for h in hints if h["contrast"] < 4.5 or h["color"] not in ("rgb(244, 228, 188)", "rgb(38, 48, 60)")]
        bad_lines = [{"tab": t, **x} for t, s in snaps.items() for x in s.get("badLines", [])]
        coll = snaps["collection"]; locks, tcards = coll.get("locks", []), coll.get("tcards", [])
        shop = snaps["shop"]
        pcs = snaps["perk"].get("pcs", [])
        plain = [p for p in pcs if "can" not in p["cls"].split() and "on" not in p["cls"].split()]
        deep = {
            "sechints_ok": len(hints) > 0 and not bad_hints,
            "hint_count": len(hints), "bad_hints": bad_hints[:4],
            "bad_lines": bad_lines[:8],
            "locks_ok": len(locks) > 0 and len(tcards) > 0 and all(x["opacity"] == "1" and x["borderStyle"] == "solid" for x in locks + tcards),
            "lock_count": len(locks), "tcard_count": len(tcards),
            "shop_hard": "rgb(53, 34, 36)" in shop.get("shopShadow", "") and "rgba(47, 33, 24" not in shop.get("shopShadow", ""),
            "shop_shadow": shop.get("shopShadow"),
            "perk_ok": len(pcs) > 0 and all(p["opacity"] == "1" and p["borderStyle"] == "solid" and "rgb(53, 34, 36)" in p["shadow"] for p in plain),
            "perk_count": len(pcs),
        }
        cp.screenshot(path=str(OUT / "W0-online-mb107-desktop-perk.png"))
        cp.locator("#hud .modal:not([hidden]) .mclose").first.click()
        cp.wait_for_function("()=>![...document.querySelectorAll('#hud .modal')].some(e=>!e.hidden&&getComputedStyle(e).display!=='none')", timeout=10000)
        cp.locator("#hud [data-prefs]").first.click()
        cp.wait_for_selector("#hud .prefmodal .prefbox", state="visible", timeout=10000)
        cp.wait_for_timeout(350)
        prefs = cp.evaluate(PREFS_SNAP)
        cp.screenshot(path=str(OUT / "W0-online-mb107-desktop-settings.png"))
        cp.locator("#hud [data-prefs-close]").first.click()
        cp.wait_for_function("()=>{const b=document.querySelector('#hud .prefmodal .prefbox');return !b||b.offsetParent===null||getComputedStyle(b).display==='none';}", timeout=10000)
        cp.locator("[data-openpill]").first.click()
        cp.wait_for_function("()=>window.__laoyou?.state?.phase==='open'", timeout=12000)
        cp.wait_for_timeout(500)
        s = cp.locator("[data-guide-skip]")
        if s.count():
            s.first.click(); cp.wait_for_timeout(250)
        s2 = cp.evaluate(S2_SNAP)
        cp.screenshot(path=str(OUT / "W0-online-mb107-desktop-open.png"))
        cc.close()

        # 3) landscape 844x390: recipe pane fit after residual
        lc = browser.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1,
                                 is_mobile=True, has_touch=True, locale="zh-CN")
        lp = lc.new_page(); hook(lp, "landscape", errs); enter_classic(lp, BASE)
        if lp.evaluate("()=>document.body.classList.contains('dock-collapsed')"):
            lp.locator("#phone-dock [data-dock-toggle]").click(); lp.wait_for_timeout(250)
        lp.locator('#phone-dock [data-tab="recipe"]').click()
        lp.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=12000)
        lp.wait_for_timeout(400)
        ls = lp.evaluate(PANE_SNAP)
        lp.screenshot(path=str(OUT / "W0-online-mb107-landscape-recipe.png"))
        lc.close()

        # 4) daily guard
        gd = browser.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN")
        gp = gd.new_page(); hook(gp, "daily-guard", errs)
        gp.goto(BASE + "?mode=daily&seed=11", wait_until="load", timeout=45000)
        gp.wait_for_selector("#stage", timeout=20000); gp.wait_for_timeout(1000)
        guard = gp.evaluate("""() => ({skin:document.documentElement.getAttribute('data-classic-skin'), site:!!document.querySelector('.sitecard, [data-site]'), today:document.querySelectorAll('#todaycards').length, overlay:document.querySelectorAll('.todaycards-overlay').length})""")
        gd.close(); browser.close()

    checks = {
        "daily_v5_select_regression": daily.get("art") == "v5" and daily.get("act") == "cards" and bool(daily.get("select")) and daily["select"].get("ready") == "1" and not daily["select"].get("issues") and daily.get("cards", 0) >= 1,
        "desktop_deep_sechint_v5_contrast": deep["sechints_ok"],
        "desktop_deep_no_dotted_dashed_lines": not deep["bad_lines"],
        "desktop_locked_cells_cards_opacity1_solid": deep["locks_ok"],
        "desktop_shopmap_hard_shadow": deep["shop_hard"],
        "desktop_perk_nodes_solid_hard_shadow": deep["perk_ok"],
        "desktop_settings_paper_hard_and_solid_rows": prefs.get("open") and prefs.get("bg") == "rgb(251, 240, 205)" and "rgb(23, 24, 32)" in prefs.get("border", "") and "rgb(53, 34, 36)" in prefs.get("shadow", "") and prefs.get("rows", 0) > 0 and prefs.get("badRows") == 0 and prefs.get("inViewport"),
        "desktop_s2_values_and_right_stove_toppings_render": s2.get("cash") == "¥15,000" and s2.get("rev") == "0" and s2.get("target") == "¥21,000" and s2.get("grade") == "0" and s2.get("stateCash") == 15000 and s2.get("stateMonthRevenue") == 0 and s2.get("stateMonthTarget") == 21000 and "候餐" in re.sub(r"\s+", "", s2.get("rightText", "")) and "满意" in s2.get("rightText", "") and len(s2.get("cookText", "")) > 4 and s2.get("trayChips", 0) > 0 and s2.get("todayEntry", 0) >= 1,
        "landscape_recipe_no_overflow": ls.get("tab") == "recipe" and ls.get("paneScroll", {}).get("sw", 1) <= ls["paneScroll"].get("cw", 0) + 1 and ls.get("mbScroll", {}).get("sw", 1) <= ls["mbScroll"].get("cw", 0) + 1 and ls.get("viewport", {}).get("sw") <= 844,
        "daily_guard_not_hit_by_classic_residual": guard.get("skin") is None and guard.get("site") and guard.get("today") == 0 and guard.get("overlay") == 0,
    }
    rec.update({"daily_select": daily, "desktop": {"deep": deep, "prefs": prefs, "s2": s2},
                "landscape": {"pane": ls.get("paneScroll"), "mb": ls.get("mbScroll"), "vp": ls.get("viewport")},
                "guard": guard, "checks": checks})
    rec.update({"page_errors": errs["page_errors"], "console_errors_non_api": errs["console_errors_non_api"],
                "bad_responses_non_api": errs["bad_non_api"], "api_request_count": len(errs["api_rows"]),
                "api_rows": errs["api_rows"][:30], "api_non_2xx": [x for x in errs["api_rows"] if not (200 <= x["status"] < 400)],
                "requests_total": len(errs["reqs"])})
    d = rec["deployed"]
    rec["ok"] = bool(d["checked"] > 0 and d["same"] == d["checked"] and d["index_names_deployed_js"] and d["index_names_deployed_css"] and all(checks.values()) and not rec["page_errors"] and not rec["console_errors_non_api"] and not rec["bad_responses_non_api"] and not rec["api_non_2xx"])
    rec["finished_at"] = datetime.datetime.now().isoformat(timespec="seconds")
    (OUT / "W0-online-mb107.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"ok": rec["ok"], "browser": rec["browser"], "deployed": {"checked": d["checked"], "same": d["same"], "index_names_deployed_js": d["index_names_deployed_js"], "index_names_deployed_css": d["index_names_deployed_css"], "local_index_assets": d["local_index_assets"]},
                      "checks": checks, "deep": {k: deep[k] for k in ("hint_count", "lock_count", "tcard_count", "perk_count", "bad_hints", "bad_lines")}, "prefs": prefs, "s2": s2, "landscape": rec["landscape"], "guard": guard,
                      "page_errors": rec["page_errors"], "console_errors_non_api": rec["console_errors_non_api"], "bad_responses_non_api": rec["bad_responses_non_api"], "api_request_count": rec["api_request_count"], "api_non_2xx": rec["api_non_2xx"], "requests_total": rec["requests_total"]}, ensure_ascii=False, indent=1))
    return 0 if rec["ok"] else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        traceback.print_exc(); print("W0_ONLINE_FAIL:", repr(e)); sys.exit(3)
