# -*- coding: utf-8 -*-
"""MB110 online check: deployed bytes == local dist; fresh Chromium confirms
daily V5 select, classic P1432 a11y roles/focus trap/Esc refocus, default
no canvas pilot, ?canvasPilot=1 ledger pilot visibility, P1433 integer tier
at DPR2, and daily guard. Real clicks only; no mocks."""
import datetime, hashlib, json, os, re, sys, traceback, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
BASE = os.environ.get("MB110_BASE", "http://8.134.86.249/laoyoufen/")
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
        req = urllib.request.Request(BASE + rel + "?mb110check=" + stamp,
                                     headers={"Cache-Control": "no-cache"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            online = resp.read(); status = resp.status
        rows.append({"path": rel, "status": status, "bytes": len(local), "same": sha(local) == sha(online)})
    html = (DIST / "index.html").read_text(encoding="utf-8")
    names = re.findall(r"assets/index-[A-Za-z0-9_-]+\.(?:js|css)", html)
    js = [n for n in names if n.endswith(".js")]
    css = [n for n in names if n.endswith(".css")]
    return {"base": BASE, "rows": rows, "checked": len(rows), "same": sum(1 for r in rows if r["same"]),
            "html_bytes": len(html.encode("utf-8")),
            "index_names_deployed_js": bool(js) and all(any(r["path"] == n for r in rows) for n in js),
            "index_names_deployed_css": bool(css) and all(any(r["path"] == n for r in rows) for n in css),
            "local_index_assets": js + css}


def hook(pg, bucket, name):
    pg.on("pageerror", lambda e: bucket["page_errors"].append({"where": name, "msg": str(e)}))

    def on_console(m):
        if m.type != "error":
            return
        loc = m.location or {}
        url = str(loc.get("url") or "")
        if API_MARK in url or API_MARK in m.text:
            return
        bucket["console_errors_non_api"].append({"where": name, "text": m.text, "url": url})

    def on_response(r):
        bucket["requests_total"] += 1
        if API_MARK in r.url:
            bucket["api_request_count"] += 1
            if not (200 <= r.status < 400):
                bucket["api_non_2xx"].append({"url": r.url, "status": r.status})
            return
        if r.status >= 400:
            bucket["bad_responses_non_api"].append({"url": r.url, "status": r.status})

    pg.on("console", on_console)
    pg.on("response", on_response)


def enter_classic(pg, seed=11, query=""):
    pg.goto(BASE + f"?mode=classic&seed={seed}{query}", wait_until="load", timeout=45000)
    pg.wait_for_selector(".sitecard", timeout=30000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=9000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=18000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=18000)
    pg.wait_for_selector("#game canvas", state="attached", timeout=30000)
    pg.wait_for_timeout(700)


SELECT_SNAP = """() => {
  const sh=document.querySelector('.daily-shell'), cv=document.querySelector('[data-v5-select-canvas]');
  return {act:sh?.dataset.act||null, art:sh?.dataset.art||null,
    select:cv?{ready:cv.dataset.v5Ready||'',issues:cv.dataset.v5Issues||''}:null,
    cards:document.querySelectorAll('button.daily-card[data-card-id]')?.length||0};
}"""

A11Y_SNAP = """() => {
  const modals=[...document.querySelectorAll('#hud .modal')].filter(m=>!m.hidden && m.getAttribute('role')==='dialog');
  const m=modals[0]||null;
  const tabs=m?[...m.querySelectorAll('.mtabs [role="tab"]')]:[];
  const panes=m?[...m.querySelectorAll('.pane')]:[];
  const a=document.activeElement;
  return {
    found:!!m, role:m?.getAttribute('role')||null, ariaModal:m?.getAttribute('aria-modal')||null,
    label:m?.getAttribute('aria-label')||null,
    tabCount:tabs.length,
    tabRolesOk:tabs.length>0 && tabs.every(t=>t.getAttribute('role')==='tab'),
    selected:tabs.filter(t=>t.getAttribute('aria-selected')==='true').map(t=>t.id),
    controlsOk:tabs.length>0 && tabs.every(t=>{const id=t.getAttribute('aria-controls'); return !!id && !!m.querySelector('#'+id);}),
    paneCount:panes.length,
    paneRolesOk:panes.length>0 && panes.every(p=>p.getAttribute('role')==='tabpanel'),
    activeInModal:!!(m && a && m.contains(a)),
    activeTag:a?.tagName||null, activeTab:a?.getAttribute?.('data-tab')||null,
    pilotCount:document.querySelectorAll('.classic-canvas-pilot').length,
  };
}"""

PILOT_SNAP = """() => {
  const f=document.querySelector('.classic-canvas-pilot');
  const c=f?.querySelector('canvas.classic-canvas-pilot-canvas');
  const r=f?f.getBoundingClientRect():null;
  const cs=f?getComputedStyle(f):null;
  return {
    count:document.querySelectorAll('.classic-canvas-pilot').length,
    hidden:f?f.hidden:null,
    visible:!!(f && !f.hidden && r && r.width>0 && r.height>0),
    w:r?+r.width.toFixed(1):0, h:r?+r.height.toFixed(1):0,
    canvasW:c?c.width:0, canvasH:c?c.height:0,
    pointerEvents:cs?cs.pointerEvents:null,
    ariaHidden:f?f.getAttribute('aria-hidden'):null,
    domLedgerVisible:!!document.querySelector('#hud .modal:not([hidden]) .pane[data-pane="ledger"]'),
  };
}"""

PIXEL_SNAP = """() => {
  const root=document.documentElement;
  const bg=document.querySelector('#hud > .classic-v5-bg');
  const r=bg?bg.getBoundingClientRect():null;
  const cs=bg?getComputedStyle(bg):null;
  return {
    pixelFit:root.dataset.pixelFit||null,
    tier:root.dataset.pixelFitTier||null,
    fallback:root.dataset.pixelFitFallback||null,
    label:root.dataset.pixelFitLabel||'',
    bg:r?{w:+r.width.toFixed(1),h:+r.height.toFixed(1),fit:cs.objectFit,pos:cs.objectPosition}:null,
    docSW:root.scrollWidth, innerW:window.innerWidth,
    stageW:document.querySelector('#stage')?.getBoundingClientRect().width||0,
  };
}"""


def main() -> int:
    rec = {"started_at": datetime.datetime.now().isoformat(timespec="seconds"),
           "browser": None, "base": BASE, "deployed": check_online_bytes()}
    d = rec["deployed"]
    errs = {"page_errors": [], "console_errors_non_api": [], "bad_responses_non_api": [],
            "api_request_count": 0, "api_non_2xx": [], "requests_total": 0}
    checks, details = {}, {}

    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        rec["browser"] = "Chromium " + b.version

        # 1) daily V5 select regression
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN")
        pg = ctx.new_page(); hook(pg, errs, "daily")
        pg.goto(BASE + "?mode=daily&seed=165", wait_until="load", timeout=45000)
        pg.wait_for_selector(".sitecard", timeout=35000); pg.locator('[data-site="alley"]').click()
        pg.wait_for_selector("[data-chips] .chip", timeout=10000); pg.locator("[data-chips] .chip").first.click()
        pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=20000)
        pg.locator("[data-open]").click(); pg.wait_for_selector('[data-act="flow-to-cards"]', timeout=25000)
        pg.locator('[data-act="flow-to-cards"]').click(); pg.wait_for_selector(".v5-card-hot", timeout=12000)
        pg.wait_for_function("()=>document.querySelector('[data-v5-select-canvas]')?.dataset.v5Ready==='1'", timeout=20000)
        daily = pg.evaluate(SELECT_SNAP)
        pg.screenshot(path=str(OUT / "W0-online-mb110-daily-select.png")); ctx.close()
        details["daily_select"] = daily
        checks["daily_v5_select_regression"] = bool(daily.get("select") and daily["select"].get("ready") == "1" and daily["select"].get("issues") == "" and daily.get("cards", 0) >= 3)

        # 2) desktop classic default: a11y roles, focus trap, Esc refocus, no pilot
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN")
        pg = ctx.new_page(); hook(pg, errs, "desktop-a11y"); enter_classic(pg)
        pg.locator('#bottombar [data-tab="ledger"]').click()
        pg.wait_for_selector('#hud .modal:not([hidden]) .pane[data-pane="ledger"]', state="visible", timeout=12000)
        pg.wait_for_timeout(450)
        a11y = pg.evaluate(A11Y_SNAP)
        pg.screenshot(path=str(OUT / "W0-online-mb110-desktop-ledger.png"))
        escaped = 0
        for _ in range(30):
            pg.keyboard.press("Tab")
            inside = pg.evaluate("()=>{const m=[...document.querySelectorAll('#hud .modal')].find(x=>!x.hidden&&x.getAttribute('role')==='dialog'); const a=document.activeElement; return !!(m&&a&&m.contains(a));}")
            if not inside:
                escaped += 1
        pg.keyboard.press("Escape"); pg.wait_for_timeout(350)
        after_esc = pg.evaluate("""() => {
          const m=[...document.querySelectorAll('#hud .modal')].find(x=>!x.hidden);
          const a=document.activeElement;
          return {modalHidden: !m, activeTag:a?.tagName||null, activeTab:a?.getAttribute?.('data-tab')||null,
            pilotCount:document.querySelectorAll('.classic-canvas-pilot').length};
        }""")
        details["desktop_a11y"] = {"open": a11y, "escaped": escaped, "afterEsc": after_esc}
        checks["desktop_default_no_canvas_pilot"] = a11y.get("pilotCount") == 0 and after_esc.get("pilotCount") == 0
        checks["desktop_a11y_roles"] = (
            a11y.get("found") and a11y.get("role") == "dialog" and a11y.get("ariaModal") == "true"
            and a11y.get("tabCount") == 7 and a11y.get("tabRolesOk") and a11y.get("controlsOk")
            and a11y.get("paneCount") >= 7 and a11y.get("paneRolesOk")
            and a11y.get("selected") == ["mtab-ledger"]
        )
        checks["desktop_focus_trap_30_tabs"] = escaped == 0
        checks["desktop_esc_closes_and_refocus"] = after_esc.get("modalHidden") is True and after_esc.get("activeTab") == "ledger"
        ctx.close()

        # 3) desktop classic ?canvasPilot=1: ledger pilot appears, hides on other tab/close
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN")
        pg = ctx.new_page(); hook(pg, errs, "desktop-pilot"); enter_classic(pg, query="&canvasPilot=1")
        pg.locator('#bottombar [data-tab="ledger"]').click()
        pg.wait_for_selector('#hud .modal:not([hidden]) .pane[data-pane="ledger"]', state="visible", timeout=12000)
        pg.wait_for_timeout(700)
        on = pg.evaluate(PILOT_SNAP)
        pg.screenshot(path=str(OUT / "W0-online-mb110-desktop-canvas-pilot.png"))
        pg.locator('#hud .modal:not([hidden]) [data-tab2="shop"]').click(); pg.wait_for_timeout(500)
        shop = pg.evaluate(PILOT_SNAP)
        pg.locator('#hud .modal:not([hidden]) [data-tab2="ledger"]').click(); pg.wait_for_timeout(500)
        back = pg.evaluate(PILOT_SNAP)
        pg.locator('#hud .modal:not([hidden]) [data-mclose]').click(); pg.wait_for_timeout(500)
        closed = pg.evaluate(PILOT_SNAP)
        details["desktop_pilot"] = {"on": on, "shop": shop, "back": back, "closed": closed}
        checks["desktop_canvas_pilot_ledger"] = (
            on.get("count") == 1 and on.get("visible") is True and on.get("canvasW") == 960 and on.get("canvasH") == 600
            and on.get("pointerEvents") == "none" and on.get("domLedgerVisible") is True
            and on.get("w", 0) > 100 and on.get("h", 0) > 60
        )
        checks["desktop_canvas_pilot_hides_on_shop_and_close"] = (
            shop.get("hidden") is True and back.get("visible") is True and closed.get("hidden") is True
        )
        ctx.close()

        # 4) portrait 390x844 DPR2 ?pixelFit=integer: device pixel integer tier 1x
        ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2, locale="zh-CN")
        pg = ctx.new_page(); hook(pg, errs, "portrait-integer"); enter_classic(pg, query="&pixelFit=integer")
        px = pg.evaluate(PIXEL_SNAP)
        pg.screenshot(path=str(OUT / "W0-online-mb110-portrait-integer.png"))
        details["portrait_integer"] = px
        checks["portrait_p1433_integer_device_tier"] = (
            px.get("pixelFit") == "integer" and bool(px.get("tier")) and not px.get("fallback")
            and "设备像素整数档 1×" in px.get("label", "")
            and px.get("bg") and 355 <= px["bg"]["w"] <= 365 and px["bg"].get("fit") == "contain"
            and px.get("docSW", 9999) <= px.get("innerW", 0) + 1
        )
        ctx.close()

        # 5) portrait 390x844 DPR2 default: no pixelFit tier, no pilot
        ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2, locale="zh-CN")
        pg = ctx.new_page(); hook(pg, errs, "portrait-default"); enter_classic(pg)
        pdef = pg.evaluate(PIXEL_SNAP)
        details["portrait_default"] = pdef
        checks["portrait_default_pixel_fit_untouched"] = (
            pdef.get("pixelFit") is None and pdef.get("tier") is None and not pdef.get("fallback")
        )
        ctx.close()

        # 6) daily guard: classic a11y/pilot/pixelFit must not hit daily
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN")
        pg = ctx.new_page(); hook(pg, errs, "daily-guard")
        pg.goto(BASE + "?mode=daily&seed=165", wait_until="load", timeout=45000)
        pg.wait_for_selector(".sitecard", timeout=35000)
        guard = pg.evaluate("""() => ({skin:document.documentElement.dataset.classicSkin??null,
          pilot:document.querySelectorAll('.classic-canvas-pilot').length,
          classicTabs:document.querySelectorAll('#hud [role="tab"][id^="mtab-"]').length,
          site:document.querySelectorAll('.sitecard').length,
          pixelFit:document.documentElement.dataset.pixelFit??null})""")
        details["daily_guard"] = guard; ctx.close()
        checks["daily_guard_not_hit"] = guard.get("skin") is None and guard.get("pilot") == 0 and guard.get("classicTabs") == 0 and guard.get("site", 0) >= 1 and guard.get("pixelFit") is None

        b.close()

    rec["checks"] = checks
    rec["details"] = details
    rec["page_errors"] = errs["page_errors"]
    rec["console_errors_non_api"] = errs["console_errors_non_api"]
    rec["bad_responses_non_api"] = errs["bad_responses_non_api"]
    rec["api_request_count"] = errs["api_request_count"]
    rec["api_non_2xx"] = errs["api_non_2xx"]
    rec["requests_total"] = errs["requests_total"]
    rec["finished_at"] = datetime.datetime.now().isoformat(timespec="seconds")
    rec["ok"] = bool(
        d["checked"] > 0 and d["same"] == d["checked"] and d["index_names_deployed_js"] and d["index_names_deployed_css"]
        and all(checks.values()) and not rec["page_errors"] and not rec["console_errors_non_api"]
        and not rec["bad_responses_non_api"] and not rec["api_non_2xx"]
    )
    (OUT / "W0-online-mb110.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"ok": rec["ok"], "browser": rec["browser"], "started_at": rec["started_at"], "finished_at": rec["finished_at"],
                      "deployed": {"checked": d["checked"], "same": d["same"], "index_names_deployed_js": d["index_names_deployed_js"],
                                   "index_names_deployed_css": d["index_names_deployed_css"], "local_index_assets": d["local_index_assets"]},
                      "checks": checks, "page_errors": rec["page_errors"], "console_errors_non_api": rec["console_errors_non_api"],
                      "bad_responses_non_api": rec["bad_responses_non_api"], "api_request_count": rec["api_request_count"],
                      "api_non_2xx": rec["api_non_2xx"], "requests_total": rec["requests_total"]}, ensure_ascii=False, indent=1))
    return 0 if rec["ok"] else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        traceback.print_exc(); print("W0_ONLINE_FAIL:", repr(e)); sys.exit(3)
