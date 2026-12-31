# -*- coding: utf-8 -*-
"""MB111 online check: deployed bytes == local dist; fresh Chromium confirms
daily V5 select, classic S0 roving tabindex + Arrow/End/Home + Esc refocus,
default zero canvas-pilot DOM, ?canvasPilot=1 today/month dual view via real
hotspot buttons (click + keyboard + focus ring), portrait recipe sub-tab ARIA,
and daily guard. Real clicks / keys only; no mocks."""
import datetime, hashlib, json, os, re, sys, traceback, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
BASE = os.environ.get("MB111_BASE", "http://8.134.86.249/laoyoufen/")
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
        req = urllib.request.Request(BASE + rel + "?mb111check=" + stamp,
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


def open_panel(pg):
    pg.locator('#bottombar [data-tab="recipe"]').click()
    pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=12000)
    pg.wait_for_timeout(300)


SELECT_SNAP = """() => {
  const sh=document.querySelector('.daily-shell'), cv=document.querySelector('[data-v5-select-canvas]');
  return {act:sh?.dataset.act||null, art:sh?.dataset.art||null,
    select:cv?{ready:cv.dataset.v5Ready||'',issues:cv.dataset.v5Issues||''}:null,
    cards:document.querySelectorAll('button.daily-card[data-card-id]')?.length||0};
}"""

ROAM_SNAP = """() => {
  const m=[...document.querySelectorAll('#hud .modal')].find(m=>!m.hidden && m.querySelector('.mtabs'));
  const tabs=m?[...m.querySelectorAll('.mtabs [data-tab2]')]:[];
  const visible=m?[...m.querySelectorAll('.pane[data-pane]')].filter(p=>!p.hidden&&getComputedStyle(p).display!=='none').map(p=>p.dataset.pane):[];
  const a=document.activeElement;
  return {found:!!m, role:m?.getAttribute('role')||null, ariaModal:m?.getAttribute('aria-modal')||null,
    tabs:tabs.map(t=>({tab:t.dataset.tab2,ti:t.tabIndex,sel:t.getAttribute('aria-selected')})),
    activeId:a?.id||null, activeTab:a?.getAttribute?.('data-tab2')||null, visible:visible,
    closeReturn:document.querySelector('#bottombar [data-tab]')?.getAttribute('data-tab')||null};
}"""

CLOSED_SNAP = """() => {
  const ds=[...document.querySelectorAll('#hud .modal[role="dialog"]')];
  const a=document.activeElement;
  return {dialogs:ds.length, hidden:ds.length?ds.map(m=>m.hidden):[], activeTab:a?.getAttribute?.('data-tab')||null,
    activeId:a?.id||null, tag:a?.tagName||null, pilotCount:document.querySelectorAll('.classic-canvas-pilot').length};
}"""

PILOT_SNAP = """() => {
  const modal=[...document.querySelectorAll('#hud .modal')].find(m=>!m.hidden && m.querySelector('.mtabs'));
  const frame=document.querySelector('.classic-canvas-pilot');
  const cv=frame?.querySelector('canvas.classic-canvas-pilot-canvas');
  const fr=frame?frame.getBoundingClientRect():null;
  const body=modal?.querySelector('.modalbody'); const br=body?body.getBoundingClientRect():null;
  const today=frame?.querySelector('.classic-canvas-pilot-tab-today');
  const month=frame?.querySelector('.classic-canvas-pilot-tab-month');
  const rb=el=>{if(!el)return null; const r=el.getBoundingClientRect(); const c=getComputedStyle(el); return {w:+r.width.toFixed(1),h:+r.height.toFixed(1),pe:c.pointerEvents,pressed:el.getAttribute('aria-pressed'),label:el.getAttribute('aria-label')}};
  let nonBlank=null,sig=null;
  if(cv){ try { const ctx=cv.getContext('2d'); const d=ctx.getImageData(0,0,cv.width,cv.height).data; let n=0,s=0; for(let i=0;i<d.length;i+=4){ if(d[i]!==251||d[i+1]!==240||d[i+2]!==205) n++; } for(let i=0;i<d.length;i+=97*4){ s=(s*31 + d[i]+d[i+1]*3+d[i+2]*7)>>>0; } nonBlank=n; sig=s; } catch(e){ nonBlank=-1; sig=-1; } }
  const ledger=modal?.querySelector('.pane[data-pane="ledger"]');
  const fc=frame?getComputedStyle(frame):null;
  return {frameFound:!!frame, hidden:frame?frame.hidden:null, view:frame?.getAttribute('data-classic-canvas-pilot-view')||null,
    framePE:fc?fc.pointerEvents:null, z:frame?fc.zIndex:null,
    frameRect:fr?{x:+fr.x.toFixed(1),y:+fr.y.toFixed(1),w:+fr.width.toFixed(1),h:+fr.height.toFixed(1)}:null,
    bodyRect:br?{x:+br.x.toFixed(1),y:+br.y.toFixed(1),w:+br.width.toFixed(1),h:+br.height.toFixed(1)}:null,
    canvas:cv?{w:cv.width,h:cv.height,nonBlank,sig,ariaHidden:cv.getAttribute('aria-hidden')}:null,
    today:rb(today), month:rb(month), hotspots:frame?frame.querySelectorAll('.classic-canvas-pilot-tab').length:0,
    ledChars:ledger?ledger.innerText.trim().length:0, modalVisible:!!modal && !modal.hidden};
}"""

FOCUS_SNAP = """() => {
  const a=document.activeElement; const c=a?getComputedStyle(a):null;
  return {tag:a?.tagName||null, cls:String(a?.className||''), isToday:a?.classList?.contains('classic-canvas-pilot-tab-today')||false,
    isMonth:a?.classList?.contains('classic-canvas-pilot-tab-month')||false,
    outline:c?c.outline:null, boxShadow:c?c.boxShadow:null};
}"""

SUBS_SNAP = """() => {
  const m=[...document.querySelectorAll('#hud .modal')].find(m=>!m.hidden && m.querySelector('.mtabs'));
  const subs=m?[...m.querySelectorAll('[data-recipe-sub]')]:[];
  const panes=m?[...m.querySelectorAll('[data-rsubpane]')]:[];
  return {subs:subs.map(s=>({sub:s.dataset.recipeSub,id:s.id,role:s.getAttribute('role'),controls:s.getAttribute('aria-controls'),ctlExists:!!(s.getAttribute('aria-controls')&&document.getElementById(s.getAttribute('aria-controls'))),sel:s.getAttribute('aria-selected')})),
    panes:panes.map(p=>({sub:p.dataset.rsubpane,id:p.id,role:p.getAttribute('role'),labelledby:p.getAttribute('aria-labelledby'),labExists:!!(p.getAttribute('aria-labelledby')&&document.getElementById(p.getAttribute('aria-labelledby'))),hidden:p.hidden})),
    docSW:document.documentElement.scrollWidth, innerW:window.innerWidth};
}"""


def main() -> int:
    rec = {"probe": "mb111-online", "base": BASE, "started_at": datetime.datetime.now().isoformat(timespec="seconds")}
    print("[online] bytes check ...", flush=True)
    d = check_online_bytes()
    rec["deployed"] = {"checked": d["checked"], "same": d["same"], "index_names_deployed_js": d["index_names_deployed_js"],
                       "index_names_deployed_css": d["index_names_deployed_css"], "local_index_assets": d["local_index_assets"],
                       "mismatch": [r["path"] for r in d["rows"] if not r["same"]]}
    checks: dict[str, bool] = {}
    details: dict = {}
    errs = {"page_errors": [], "console_errors_non_api": [], "bad_responses_non_api": [], "api_non_2xx": [],
            "api_request_count": 0, "requests_total": 0}
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        rec["browser"] = f"Chromium {b.version}"

        # 1) daily V5 select unchanged
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN")
        pg = ctx.new_page(); hook(pg, errs, "daily-select")
        pg.goto(BASE + "?mode=daily&seed=165", wait_until="load", timeout=45000)
        pg.wait_for_selector(".sitecard", timeout=35000); pg.locator('[data-site="alley"]').click()
        pg.wait_for_selector("[data-chips] .chip", timeout=10000); pg.locator("[data-chips] .chip").first.click()
        pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=20000)
        pg.locator("[data-open]").click(); pg.wait_for_selector('[data-act="flow-to-cards"]', timeout=25000)
        pg.locator('[data-act="flow-to-cards"]').click(); pg.wait_for_selector(".v5-card-hot", timeout=12000)
        pg.wait_for_function("()=>document.querySelector('[data-v5-select-canvas]')?.dataset.v5Ready==='1'", timeout=20000)
        pg.wait_for_timeout(400)
        sel = pg.evaluate(SELECT_SNAP); details["daily_select"] = sel
        pg.screenshot(path=str(OUT / "W0-online-mb111-daily-select.png"))
        checks["daily_v5_select_regression"] = (sel.get("act") == "cards" and sel.get("art") == "v5" and sel.get("cards", 0) >= 3
                                                and (sel.get("select") or {}).get("ready") == "1" and (sel.get("select") or {}).get("issues") == "")
        ctx.close()

        # 2) desktop default: roving / Arrow / End / Home / Esc refocus / no pilot
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN")
        pg = ctx.new_page(); hook(pg, errs, "desktop-default")
        enter_classic(pg)
        open_panel(pg)
        r0 = pg.evaluate(ROAM_SNAP); details["roam_initial"] = r0
        checks["roving_initial_tab_stop"] = (
            r0.get("found") is True and r0.get("role") == "dialog" and r0.get("ariaModal") == "true"
            and len(r0.get("tabs", [])) == 7
            and [(t["tab"], t["ti"]) for t in r0["tabs"] if t["ti"] == 0] == [("recipe", 0)]
            and r0.get("activeTab") == "recipe" and r0.get("visible") == ["recipe"]
        )
        seq = []
        for key, want in (("ArrowRight", "staff"), ("End", "ledger"), ("ArrowRight", "recipe"), ("ArrowLeft", "ledger"), ("Home", "recipe")):
            pg.keyboard.press(key); pg.wait_for_timeout(180)
            s = pg.evaluate(ROAM_SNAP)
            seq.append({"key": key, "want": want, "activeTab": s.get("activeTab"), "visible": s.get("visible"),
                        "sel": [t["tab"] for t in s.get("tabs", []) if t["sel"] == "true"],
                        "ti0": [t["tab"] for t in s.get("tabs", []) if t["ti"] == 0]})
        details["roam_seq"] = seq
        checks["roving_keys_switch_and_focus"] = all(
            x["activeTab"] == x["want"] and x["visible"] == [x["want"]] and x["sel"] == [x["want"]] and x["ti0"] == [x["want"]] for x in seq
        )
        pg.screenshot(path=str(OUT / "W0-online-mb111-desktop-roving.png"))
        pg.keyboard.press("Escape"); pg.wait_for_timeout(350)
        closed = pg.evaluate(CLOSED_SNAP); details["closed"] = closed
        checks["esc_closes_and_refocuses_tab"] = (
            closed.get("dialogs") == 1 and closed.get("hidden") == [True] and closed.get("activeTab") == "recipe"
            and closed.get("pilotCount") == 0
        )
        open_panel(pg)
        pg.locator('#hud .modal:not([hidden]) [data-tab2="ledger"]').click()
        pg.wait_for_timeout(450)
        no_pilot = pg.evaluate(PILOT_SNAP); details["default_no_pilot"] = no_pilot
        checks["default_canvas_pilot_off"] = (no_pilot.get("frameFound") is False and no_pilot.get("hotspots") == 0
                                               and (no_pilot.get("ledChars") or 0) > 20)
        pg.keyboard.press("Escape"); ctx.close()

        # 3) ?canvasPilot=1 desktop dual view
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN")
        pg = ctx.new_page(); hook(pg, errs, "desktop-canvas")
        enter_classic(pg, query="&canvasPilot=1")
        open_panel(pg)
        pg.locator('#hud .modal:not([hidden]) [data-tab2="ledger"]').click()
        pg.wait_for_function("() => { const f=document.querySelector('.classic-canvas-pilot'); return !!f && !f.hidden; }", timeout=6000)
        pg.wait_for_timeout(350)
        m0 = pg.evaluate(PILOT_SNAP); details["pilot_month"] = m0
        fr, br = m0.get("frameRect") or {}, m0.get("bodyRect") or {}
        aligned = all(abs((fr.get(k) or 0) - (br.get(k) or 0)) <= 1.0 for k in ("x", "y", "w", "h"))
        checks["canvas_pilot_month_default_and_aligned"] = (
            m0.get("frameFound") is True and m0.get("hidden") is False and m0.get("view") == "month"
            and aligned and m0.get("framePE") == "none" and m0.get("z") == "9500"
            and m0.get("hotspots") == 2 and (m0.get("today") or {}).get("pe") == "auto" and (m0.get("month") or {}).get("pe") == "auto"
            and (m0.get("today") or {}).get("pressed") == "false" and (m0.get("month") or {}).get("pressed") == "true"
            and min((m0.get("today") or {}).get("w", 0), (m0.get("today") or {}).get("h", 0), (m0.get("month") or {}).get("w", 0), (m0.get("month") or {}).get("h", 0)) >= 43.5
            and (m0.get("canvas") or {}).get("w") == 960 and (m0.get("canvas") or {}).get("h") == 600
            and ((m0.get("canvas") or {}).get("nonBlank") or 0) > 10000 and (m0.get("canvas") or {}).get("ariaHidden") == "true"
            and (m0.get("ledChars") or 0) > 20 and m0.get("modalVisible") is True
        )
        pg.screenshot(path=str(OUT / "W0-online-mb111-desktop-canvas-month.png"))
        pg.locator(".classic-canvas-pilot-tab-today").click()
        pg.wait_for_function("() => document.querySelector('.classic-canvas-pilot')?.getAttribute('data-classic-canvas-pilot-view')==='today'", timeout=5000)
        pg.wait_for_timeout(350)
        m1 = pg.evaluate(PILOT_SNAP); details["pilot_today"] = m1
        checks["canvas_hotspot_click_switches_to_today"] = (
            m1.get("hidden") is False and m1.get("view") == "today" and m1.get("framePE") == "none"
            and (m1.get("today") or {}).get("pressed") == "true" and (m1.get("month") or {}).get("pressed") == "false"
            and (m1.get("canvas") or {}).get("nonBlank", 0) > 10000
            and (m1.get("canvas") or {}).get("sig") != (m0.get("canvas") or {}).get("sig")
            and m1.get("modalVisible") is True and (m1.get("ledChars") or 0) > 20
        )
        pg.screenshot(path=str(OUT / "W0-online-mb111-desktop-canvas-today.png"))
        # keyboard: today button is focused after click; Tab must reach the portal month button, Enter switches back
        pg.locator(".classic-canvas-pilot-tab-today").focus()
        pg.keyboard.press("Tab"); pg.wait_for_timeout(200)
        k0 = pg.evaluate(FOCUS_SNAP); details["focus_month"] = k0
        key_tab_ok = k0.get("isMonth") is True
        pg.keyboard.press("Enter")
        pg.wait_for_function("() => document.querySelector('.classic-canvas-pilot')?.getAttribute('data-classic-canvas-pilot-view')==='month'", timeout=5000)
        pg.wait_for_timeout(300)
        m2 = pg.evaluate(PILOT_SNAP); k1 = pg.evaluate(FOCUS_SNAP); details["pilot_month_after_key"] = m2; details["focus_after_enter"] = k1
        checks["canvas_hotspot_keyboard_reachable_and_switches"] = (
            key_tab_ok and k1.get("isMonth") is True and "3px" in (k1.get("outline") or "") and "rgb(255, 248, 230)" in (k1.get("outline") or "")
            and "rgb(191, 58, 57)" in (k1.get("boxShadow") or "")
            and m2.get("view") == "month" and (m2.get("month") or {}).get("pressed") == "true"
            and (m2.get("today") or {}).get("pressed") == "false" and m2.get("modalVisible") is True
        )
        # hide on recipe, back shows month, close hides, reopen ledger shows month (memory)
        pg.locator('#hud .modal:not([hidden]) [data-tab2="recipe"]').click()
        pg.wait_for_function("() => { const f=document.querySelector('.classic-canvas-pilot'); return !!f && f.hidden; }", timeout=5000)
        h1 = pg.evaluate(PILOT_SNAP)
        pg.locator('#hud .modal:not([hidden]) [data-tab2="ledger"]').click()
        pg.wait_for_function("() => { const f=document.querySelector('.classic-canvas-pilot'); return !!f && !f.hidden; }", timeout=5000)
        pg.wait_for_timeout(250)
        h2 = pg.evaluate(PILOT_SNAP)
        pg.locator("#hud .modal:not([hidden]) .mclose").click()
        pg.wait_for_function("() => { const f=document.querySelector('.classic-canvas-pilot'); return !!f && f.hidden; }", timeout=5000)
        h3 = pg.evaluate(CLOSED_SNAP)
        open_panel(pg)
        pg.locator('#hud .modal:not([hidden]) [data-tab2="ledger"]').click()
        pg.wait_for_function("() => { const f=document.querySelector('.classic-canvas-pilot'); return !!f && !f.hidden; }", timeout=5000)
        pg.wait_for_timeout(250)
        h4 = pg.evaluate(PILOT_SNAP); details["pilot_hide_cycle"] = {"on_recipe": h1, "back": h2, "closed": h3, "reopen": h4}
        checks["canvas_pilot_hides_and_remembers_view"] = (
            h1.get("hidden") is True and h2.get("hidden") is False and h2.get("view") == "month"
            and all(x is True for x in h3.get("hidden", [])) and h4.get("hidden") is False and h4.get("view") == "month"
            and h4.get("frameFound") is True
        )
        ctx.close()

        # 4) portrait 390x844 DPR2: recipe sub-tab ARIA + portal hotspot click
        ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                            device_scale_factor=2, locale="zh-CN")
        pg = ctx.new_page(); hook(pg, errs, "portrait")
        enter_classic(pg, query="&canvasPilot=1")
        open_panel(pg)
        s0 = pg.evaluate(SUBS_SNAP); details["portrait_subs"] = s0
        subs = s0.get("subs", []); panes = s0.get("panes", [])
        checks["portrait_recipe_subtab_aria_pairs"] = (
            len(subs) == 4 and len(panes) == 4
            and all(x["id"] == f"rsub-{x['sub']}" and x["role"] == "tab" and x["controls"] == f"rsubpane-{x['sub']}" and x["ctlExists"] for x in subs)
            and all(p["id"] == f"rsubpane-{p['sub']}" and p["role"] == "tabpanel" and p["labelledby"] == f"rsub-{p['sub']}" and p["labExists"] for p in panes)
            and sorted(x["sub"] for x in subs) == ["flour", "heat", "price", "taste"]
            and s0.get("docSW", 9999) <= s0.get("innerW", 0) + 1
        )
        pg.locator('#hud .modal:not([hidden]) [data-recipe-sub="heat"]').click()
        pg.wait_for_timeout(300)
        s1 = pg.evaluate(SUBS_SNAP); details["portrait_subs_after_heat"] = s1
        hs = {x["sub"]: x for x in s1.get("subs", [])}; hp = {p["sub"]: p for p in s1.get("panes", [])}
        checks["portrait_subtab_click_switches_pane"] = (
            hs.get("heat", {}).get("sel") == "true" and hs.get("taste", {}).get("sel") == "false"
            and hp.get("heat", {}).get("hidden") is False and hp.get("taste", {}).get("hidden") is True
            and s1.get("docSW", 9999) <= s1.get("innerW", 0) + 1
        )
        pg.screenshot(path=str(OUT / "W0-online-mb111-portrait-recipe.png"))
        pg.locator('#hud .modal:not([hidden]) [data-tab2="ledger"]').click()
        pg.wait_for_function("() => { const f=document.querySelector('.classic-canvas-pilot'); return !!f && !f.hidden; }", timeout=6000)
        pg.wait_for_timeout(300)
        pm = pg.evaluate(PILOT_SNAP); details["portrait_pilot"] = pm
        checks["portrait_canvas_hotspots_44_and_click"] = (
            pm.get("frameFound") is True and pm.get("hidden") is False and pm.get("view") == "month"
            and pm.get("hotspots") == 2 and (pm.get("framePE") == "none")
            and (pm.get("today") or {}).get("pe") == "auto" and (pm.get("month") or {}).get("pe") == "auto"
            and min((pm.get("today") or {}).get("w", 0), (pm.get("today") or {}).get("h", 0), (pm.get("month") or {}).get("w", 0), (pm.get("month") or {}).get("h", 0)) >= 43.5
            and (pm.get("canvas") or {}).get("w") == 960 and ((pm.get("canvas") or {}).get("nonBlank") or 0) > 10000
            and (pm.get("ledChars") or 0) > 20
        )
        pg.locator(".classic-canvas-pilot-tab-today").click()
        pg.wait_for_function("() => document.querySelector('.classic-canvas-pilot')?.getAttribute('data-classic-canvas-pilot-view')==='today'", timeout=5000)
        pg.wait_for_timeout(300)
        pt = pg.evaluate(PILOT_SNAP); details["portrait_pilot_today"] = pt
        pg.screenshot(path=str(OUT / "W0-online-mb111-portrait-canvas-today.png"))
        checks["portrait_canvas_hotspot_click_today"] = (
            pt.get("hidden") is False and pt.get("view") == "today"
            and (pt.get("today") or {}).get("pressed") == "true" and (pt.get("month") or {}).get("pressed") == "false"
            and (pt.get("canvas") or {}).get("sig") != (pm.get("canvas") or {}).get("sig")
        )
        ctx.close()

        # 5) daily guard with canvasPilot=1
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN")
        pg = ctx.new_page(); hook(pg, errs, "daily-guard")
        pg.goto(BASE + "?mode=daily&canvasPilot=1&seed=165", wait_until="load", timeout=45000)
        pg.wait_for_selector(".sitecard", timeout=35000)
        guard = pg.evaluate("""() => ({skin:document.documentElement.dataset.classicSkin??null,
          pilot:document.querySelectorAll('.classic-canvas-pilot').length,
          classicTabs:document.querySelectorAll('#hud [role="tab"][id^="mtab-"]').length,
          rsubs:document.querySelectorAll('[data-recipe-sub]').length,
          site:document.querySelectorAll('.sitecard').length})""")
        details["daily_guard"] = guard; ctx.close()
        checks["daily_guard_not_hit"] = (guard.get("skin") is None and guard.get("pilot") == 0 and guard.get("classicTabs") == 0
                                         and guard.get("rsubs") == 0 and guard.get("site", 0) >= 1)
        b.close()

    rec["checks"] = checks
    rec["details"] = details
    rec["page_errors"] = errs["page_errors"]
    rec["console_errors_non_api"] = errs["console_errors_non_api"]
    rec["bad_responses_non_api"] = errs["bad_responses_non_api"]
    rec["api_non_2xx"] = errs["api_non_2xx"]
    rec["api_request_count"] = errs["api_request_count"]
    rec["requests_total"] = errs["requests_total"]
    rec["finished_at"] = datetime.datetime.now().isoformat(timespec="seconds")
    rec["ok"] = bool(
        d["checked"] > 0 and d["same"] == d["checked"] and d["index_names_deployed_js"] and d["index_names_deployed_css"]
        and checks and all(checks.values()) and not rec["page_errors"] and not rec["console_errors_non_api"]
        and not rec["bad_responses_non_api"] and not rec["api_non_2xx"]
    )
    (OUT / "W0-online-mb111.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"ok": rec["ok"], "browser": rec["browser"], "started_at": rec["started_at"], "finished_at": rec["finished_at"],
                      "deployed": rec["deployed"], "checks": checks, "page_errors": rec["page_errors"],
                      "console_errors_non_api": rec["console_errors_non_api"], "bad_responses_non_api": rec["bad_responses_non_api"],
                      "api_non_2xx": rec["api_non_2xx"], "api_request_count": rec["api_request_count"],
                      "requests_total": rec["requests_total"]}, ensure_ascii=False, indent=1), flush=True)
    return 0 if rec["ok"] else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        traceback.print_exc(); print("W0_ONLINE_FAIL:", repr(e)); sys.exit(3)
