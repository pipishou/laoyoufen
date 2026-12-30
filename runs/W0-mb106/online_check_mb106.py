# -*- coding: utf-8 -*-
"""MB106 online check: deployed bytes == local dist; fresh Chromium confirms
daily V5 select regression, classic today-cards read-only panel (honest empty
before open, three real cards after open, no card actions), S2 topbar values,
portrait #datahud fallback and 844x390 landscape dock entry 44px without
rescaling the stage. Real clicks only; no mocks."""
import datetime, hashlib, json, os, sys, traceback, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
BASE = os.environ.get("MB106_BASE", "http://8.134.86.249/laoyoufen/")
DIST = ROOT / "game" / "dist"
API_MARK = "/laoyou-api/"
EXPECTED_IDS = ["open_regular", "sour_up", "supplier_basket"]
EXPECTED_NAMES = ["照常开门", "酸笋发酵拨到 60", "跟料商多留一筐"]


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check_online_bytes() -> dict:
    rows = []
    stamp = str(int(datetime.datetime.now().timestamp()))
    for f in sorted(p for p in DIST.rglob("*") if p.is_file()):
        rel = f.relative_to(DIST).as_posix()
        local = f.read_bytes()
        req = urllib.request.Request(BASE + rel + "?mb106check=" + stamp, headers={"Cache-Control": "no-cache"})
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


SELECT_SNAP = """() => {
  const sh=document.querySelector('.daily-shell'), cv=document.querySelector('[data-v5-select-canvas]');
  return {act:sh?.dataset.act||null, art:sh?.dataset.art||null,
    select:cv?{ready:cv.dataset.v5Ready||'',issues:cv.dataset.v5Issues||''}:null,
    cards:document.querySelectorAll('button.daily-card[data-card-id]')?.length||0};
}"""

OVERLAY_SNAP = """() => {
  const o=document.querySelector('.todaycards-overlay');
  if(!o) return {exists:false};
  const d=o.querySelector('.todaycards-dialog'), cs=d?getComputedStyle(d):null, r=d?d.getBoundingClientRect():null;
  const close=o.querySelector('.todaycards-close'), cr=close?close.getBoundingClientRect():null;
  const cards=[...o.querySelectorAll('.todaycards-card')].map(c=>({
    id:c.dataset.cardId||'', avail:c.dataset.available||'',
    name:(c.querySelector('.todaycards-card-name')?.innerText||'').trim(),
    badge:(c.querySelector('.todaycards-badge')?.innerText||'').trim(),
    stake:(c.querySelector('.todaycards-card-stake')?.innerText||'').trim(),
    buttons:c.querySelectorAll('button,[role=button]').length}));
  const body=o.querySelector('.todaycards-body');
  const triggers=[...document.querySelectorAll('[data-today-open]')].map(e=>({
    expanded:e.getAttribute('aria-expanded'), hidden:!e.getClientRects().length}));
  return {exists:true, visible:!o.hidden&&getComputedStyle(o).display!=='none',
    dialog:r?{x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1)}:null,
    bg:cs?cs.backgroundColor:'', title:(o.querySelector('.todaycards-title')?.innerText||'').trim(),
    notice:(o.querySelector('.todaycards-notice')?.innerText||'').trim(),
    cards, cardCount:cards.length,
    allCardButtons:cards.reduce((n,c)=>n+c.buttons,0),
    buttonsInOverlay:o.querySelectorAll('button').length,
    buttonClasses:[...o.querySelectorAll('button')].map(b=>b.className),
    empty:(o.querySelector('.todaycards-empty')?.innerText||'').trim(),
    close:cr?{w:+cr.width.toFixed(1),h:+cr.height.toFixed(1)}:null,
    body:body?{sw:body.scrollWidth,cw:body.clientWidth}:null,
    vw:innerWidth,vh:innerHeight,docSW:document.documentElement.scrollWidth,triggers};
}"""

ENTRY_SNAP = """(sel) => {
  const e=document.querySelector(sel); if(!e) return null;
  const r=e.getBoundingClientRect(), c=getComputedStyle(e);
  return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),
    display:c.display,text:(e.innerText||'').trim(),parent:(e.closest('.pd-row')?.className||''),
    inTopbar:!!e.closest('#topbar'),inDock:!!e.closest('#phone-dock'),inDatahud:!!e.closest('#datahud')};
}"""

S2_SNAP = """() => {const s=window.__laoyou.state;const g=(sel)=>document.querySelector(sel)?.innerText?.trim()||'';
  return {cash:g('[data-cash]'),rev:g('[data-rev]'),target:g('[data-target]'),grade:g('[data-grade]'),
    stateCash:s.cash,stateMonthRevenue:s.monthRevenue,stateMonthTarget:s.monthTarget,stateGrade:s.gradeLevel};}"""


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


def open_shop(pg):
    pg.locator("[data-openpill]").first.click()
    pg.wait_for_function("()=>window.__laoyou?.state?.phase==='open'", timeout=10000)
    pg.wait_for_timeout(450)
    s = pg.locator("[data-guide-skip]")
    if s.count():
        s.first.click(); pg.wait_for_timeout(250)


def wait_overlay(pg, visible=True):
    pg.wait_for_function(
        """(vis)=>{const o=document.querySelector('.todaycards-overlay');
        if(!vis) return !o || o.hidden || getComputedStyle(o).display==='none';
        const d=o&&o.querySelector('.todaycards-dialog');
        return !!d && !o.hidden && getComputedStyle(o).display!=='none' && d.getBoundingClientRect().width>0;}""",
        arg=visible, timeout=10000)


def three_cards_ok(snap):
    cards = snap.get("cards") or []
    return (snap.get("visible") is True and snap.get("title") == "今日牌 · 只看"
            and snap.get("notice") == "classic 只预告 · 不可点打"
            and len(cards) == 3 and [c.get("id") for c in cards] == EXPECTED_IDS
            and [c.get("name") for c in cards] == EXPECTED_NAMES
            and all(c.get("avail") == "1" and c.get("badge") == "可执行" and c.get("stake") for c in cards)
            and snap.get("allCardButtons") == 0 and snap.get("buttonsInOverlay") == 1
            and snap.get("buttonClasses") == ["todaycards-close"] and snap.get("empty") == ""
            and (snap.get("body") or {}).get("sw", 9999) <= (snap.get("body") or {}).get("cw", -1) + 1)


def fit_ok(snap, vw, vh):
    d = snap.get("dialog") or {}
    return (d.get("x", -1) >= -1 and d.get("y", -1) >= -1
            and d.get("x", 1e9) + d.get("w", 0) <= vw + 1 and d.get("y", 1e9) + d.get("h", 0) <= vh + 1
            and snap.get("docSW", 9999) <= vw + 1
            and (snap.get("close") or {}).get("w", 0) >= 44 and (snap.get("close") or {}).get("h", 0) >= 44)


def close_by_button(pg):
    pg.locator(".todaycards-overlay .todaycards-close").click()
    wait_overlay(pg, False)
    pg.wait_for_timeout(150)


def main() -> int:
    rec = {"started_at": datetime.datetime.now().isoformat(timespec="seconds"), "deployed": check_online_bytes()}
    errs = {"page_errors": [], "console_errors_non_api": [], "bad_non_api": [], "api_rows": [], "reqs": []}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        rec["browser"] = "Chromium " + browser.version

        # 1) daily V5 select regression
        cd = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, locale="zh-CN")
        dp = cd.new_page(); hook(dp, "daily", errs)
        dp.goto(BASE + "?mode=daily&seed=165", wait_until="load", timeout=45000)
        dp.wait_for_selector(".sitecard", timeout=30000); dp.locator('[data-site="alley"]').click()
        dp.wait_for_selector("[data-chips] .chip", timeout=8000); dp.locator("[data-chips] .chip").first.click()
        dp.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
        dp.locator("[data-open]").click(); dp.wait_for_selector('[data-act="flow-to-cards"]', timeout=20000)
        dp.locator('[data-act="flow-to-cards"]').click(); dp.wait_for_selector(".v5-card-hot", timeout=10000)
        dp.wait_for_function("()=>document.querySelector('[data-v5-select-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        daily = dp.evaluate(SELECT_SNAP); dp.screenshot(path=str(OUT / "W0-online-mb106-daily-select.png")); cd.close()

        # 2) desktop classic: honest prep empty -> open -> three real read-only cards -> Esc/S2
        cc = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, locale="zh-CN")
        cp = cc.new_page(); hook(cp, "desktop", errs); enter_classic(cp, BASE)
        cp.locator("#todaycards [data-today-open]").click(); wait_overlay(cp, True)
        desk_prep = cp.evaluate(OVERLAY_SNAP)
        close_by_button(cp)
        open_shop(cp)
        cp.locator("#todaycards [data-today-open]").click(); wait_overlay(cp, True)
        desk_open = cp.evaluate(OVERLAY_SNAP)
        cp.screenshot(path=str(OUT / "W0-online-mb106-desktop-cards.png"))
        cp.keyboard.press("Escape"); wait_overlay(cp, False); cp.wait_for_timeout(150)
        desk_esc = cp.evaluate(OVERLAY_SNAP)
        desk_focus = cp.evaluate("()=>({today:!!document.activeElement?.closest?.('#todaycards')})")
        s2 = cp.evaluate(S2_SNAP)
        cc.close()

        # 3) portrait 390x844: datahud fallback entry -> three cards -> fit
        mc = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1,
                                 is_mobile=True, has_touch=True, locale="zh-CN")
        mp = mc.new_page(); hook(mp, "portrait", errs); enter_classic(mp, BASE)
        mp.locator("[data-openpill]").first.click()
        mp.wait_for_function("()=>window.__laoyou?.state?.phase==='open'", timeout=10000)
        mp.wait_for_timeout(450)
        s = mp.locator("[data-guide-skip]")
        if s.count(): s.first.click(); mp.wait_for_timeout(250)
        top_hidden = mp.evaluate("()=>getComputedStyle(document.querySelector('#todaycards')).display")
        mp.locator("[data-hud-data]").click()
        mp.wait_for_function("()=>{const h=document.querySelector('#datahud');return h&&!h.hidden&&getComputedStyle(h).display!=='none';}", timeout=8000)
        port_entry = mp.evaluate(ENTRY_SNAP, "#datahud [data-today-open]")
        mp.locator("#datahud [data-today-open]").click(); wait_overlay(mp, True)
        port_cards = mp.evaluate(OVERLAY_SNAP)
        mp.screenshot(path=str(OUT / "W0-online-mb106-portrait-cards.png"))
        mc.close()

        # 4) landscape 844x390: entry moved to thumb dock, 44px, no stage rescale
        lc = browser.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1,
                                 is_mobile=True, has_touch=True, locale="zh-CN")
        lp = lc.new_page(); hook(lp, "landscape", errs); enter_classic(lp, BASE)
        before = lp.evaluate("""()=>({mode:document.querySelector('#phone-dock')?.dataset.mode||'',
          collapsed:document.body.classList.contains('dock-collapsed'),
          topToday:document.querySelectorAll('#topbar [data-today-open]').length,
          dockToday:document.querySelectorAll('#phone-dock [data-today-open]').length,
          stage:(()=>{const r=document.querySelector('#stage').getBoundingClientRect();return {w:+r.width.toFixed(1),h:+r.height.toFixed(1)}})()})""")
        lp.locator("#phone-dock [data-dock-toggle]").click(); lp.wait_for_timeout(350)
        land_entry = lp.evaluate(ENTRY_SNAP, "#phone-dock [data-today-open]")
        lp.locator("#phone-dock [data-openpill]").click()
        lp.wait_for_function("()=>window.__laoyou?.state?.phase==='open'", timeout=10000)
        lp.wait_for_timeout(450)
        g = lp.locator("[data-guide-skip]")
        if g.count(): g.first.click(); lp.wait_for_timeout(250)
        lp.locator("#phone-dock [data-today-open]").click(); wait_overlay(lp, True)
        land_cards = lp.evaluate(OVERLAY_SNAP)
        lp.screenshot(path=str(OUT / "W0-online-mb106-landscape-cards.png"))
        close_by_button(lp)
        land_end = lp.evaluate("""()=>({overlayVisible:(()=>{const o=document.querySelector('.todaycards-overlay');return !!o&&!o.hidden&&getComputedStyle(o).display!=='none';})(),
          collapsed:document.body.classList.contains('dock-collapsed'),dockH:document.querySelector('#phone-dock')?.getBoundingClientRect().height||0,
          stage:(()=>{const r=document.querySelector('#stage').getBoundingClientRect();return {w:+r.width.toFixed(1),h:+r.height.toFixed(1)}})()})""")
        lc.close(); browser.close()

    checks = {
        "daily_v5_select_regression": daily.get("art") == "v5" and daily.get("act") == "cards" and bool(daily.get("select")) and daily["select"].get("ready") == "1" and not daily["select"].get("issues") and daily.get("cards", 0) >= 1,
        "desktop_prep_honest_empty_no_fake_cards": desk_prep.get("visible") is True and desk_prep.get("title") == "今日牌 · 只看" and desk_prep.get("notice") == "classic 只预告 · 不可点打" and desk_prep.get("cardCount") == 0 and "还没开门营业" in (desk_prep.get("empty") or "") and desk_prep.get("buttonsInOverlay") == 1,
        "desktop_open_three_real_cards_readonly": three_cards_ok(desk_open),
        "desktop_dialog_fits_and_close_44px": fit_ok(desk_open, 1440, 900) and desk_open.get("bg") == "rgb(251, 240, 205)",
        "desktop_escape_closes_and_focus_returns": not desk_esc.get("visible") and all(t.get("expanded") == "false" for t in desk_esc.get("triggers") or []) and desk_focus.get("today") is True,
        "s2_topbar_values_still_match_state": s2.get("cash") == "¥15,000" and s2.get("rev") == "0" and s2.get("target") == "¥21,000" and s2.get("grade") == "0" and s2.get("stateCash") == 15000 and s2.get("stateMonthRevenue") == 0 and s2.get("stateMonthTarget") == 21000,
        "portrait_datahud_fallback_44_and_three_cards": top_hidden == "none" and bool(port_entry) and port_entry.get("inDatahud") is True and port_entry.get("h", 0) >= 43.5 and port_entry.get("w", 0) >= 44 and three_cards_ok(port_cards) and fit_ok(port_cards, 390, 844),
        "landscape_entry_moves_to_dock_and_reaches_44px": before.get("mode") == "strip" and before.get("collapsed") is True and before.get("topToday") == 0 and before.get("dockToday") == 1 and bool(land_entry) and land_entry.get("inDock") is True and land_entry.get("parent") == "pd-row pd-speed" and land_entry.get("w", 0) >= 44 and land_entry.get("h", 0) >= 43.5 and abs((land_entry.get("x") or 999) - 6) <= 4 and abs(before.get("stage", {}).get("w", 0) - 844) <= 1.5 and abs(before.get("stage", {}).get("h", 0) - 390) <= 1.5,
        "landscape_open_cards_fit_and_close_44px": three_cards_ok(land_cards) and fit_ok(land_cards, 844, 390),
        "landscape_close_keeps_dock_usable_and_stage_full": land_end.get("overlayVisible") is False and land_end.get("collapsed") is False and land_end.get("dockH", 0) > 50 and abs(land_end.get("stage", {}).get("w", 0) - 844) <= 1.5 and abs(land_end.get("stage", {}).get("h", 0) - 390) <= 1.5,
    }
    rec.update({"daily_select": daily, "desktop_prep": desk_prep, "desktop_open": desk_open,
                "desktop_esc": desk_esc, "desktop_focus": desk_focus, "s2": s2,
                "portrait": {"topHidden": top_hidden, "entry": port_entry, "cards": port_cards},
                "landscape": {"before": before, "entry": land_entry, "cards": land_cards, "end": land_end}, "checks": checks})
    rec.update({"page_errors": errs["page_errors"], "console_errors_non_api": errs["console_errors_non_api"],
                "bad_responses_non_api": errs["bad_non_api"], "api_request_count": len(errs["api_rows"]),
                "api_rows": errs["api_rows"][:30], "api_non_2xx": [x for x in errs["api_rows"] if not (200 <= x["status"] < 400)],
                "requests_total": len(errs["reqs"])})
    d = rec["deployed"]
    rec["ok"] = bool(d["checked"] > 0 and d["same"] == d["checked"] and d["index_names_deployed_js"] and d["index_names_deployed_css"] and all(checks.values()) and not rec["page_errors"] and not rec["console_errors_non_api"] and not rec["bad_responses_non_api"] and not rec["api_non_2xx"])
    rec["finished_at"] = datetime.datetime.now().isoformat(timespec="seconds")
    (OUT / "W0-online-mb106.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"ok": rec["ok"], "browser": rec["browser"], "deployed": {"checked": d["checked"], "same": d["same"], "index_names_deployed_js": d["index_names_deployed_js"], "index_names_deployed_css": d["index_names_deployed_css"], "local_index_assets": d["local_index_assets"]}, "checks": checks, "page_errors": rec["page_errors"], "console_errors_non_api": rec["console_errors_non_api"], "bad_responses_non_api": rec["bad_responses_non_api"], "api_request_count": rec["api_request_count"], "api_non_2xx": rec["api_non_2xx"], "requests_total": rec["requests_total"]}, ensure_ascii=False, indent=1))
    return 0 if rec["ok"] else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        traceback.print_exc(); print("W0_ONLINE_FAIL:", repr(e)); sys.exit(3)
