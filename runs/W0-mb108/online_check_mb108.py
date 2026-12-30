# -*- coding: utf-8 -*-
"""MB108 online check: deployed bytes == local dist; fresh Chromium confirms
daily V5 select regression, classic legend hard frames (P1449), S2 remaining VM
values, four-ingredient manual loop entry panel (P1431) on desktop/portrait/landscape
with a wrong-first run and clean runs, plus the daily guard. Real clicks only; no mocks."""
import datetime, hashlib, json, os, re, sys, traceback, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
BASE = os.environ.get("MB108_BASE", "http://8.134.86.249/laoyoufen/")
DIST = ROOT / "game" / "dist"
API_MARK = "/laoyou-api/"
ORDER = ["soup.sourbamboo", "soup.douchi", "soup.garlic", "soup.chili"]


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check_online_bytes() -> dict:
    rows = []
    stamp = str(int(datetime.datetime.now().timestamp()))
    for f in sorted(p for p in DIST.rglob("*") if p.is_file()):
        rel = f.relative_to(DIST).as_posix()
        local = f.read_bytes()
        req = urllib.request.Request(BASE + rel + "?mb108check=" + stamp,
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


def enter_classic(pg, seed=11):
    pg.goto(BASE + f"?mode=classic&seed={seed}", wait_until="load", timeout=45000)
    pg.wait_for_selector(".sitecard", timeout=30000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=9000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=18000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=18000)
    pg.wait_for_timeout(700)


SELECT_SNAP = """() => {
  const sh=document.querySelector('.daily-shell'), cv=document.querySelector('[data-v5-select-canvas]');
  return {act:sh?.dataset.act||null, art:sh?.dataset.art||null,
    select:cv?{ready:cv.dataset.v5Ready||'',issues:cv.dataset.v5Issues||''}:null,
    cards:document.querySelectorAll('button.daily-card[data-card-id]')?.length||0};
}"""

LEGEND_SNAP = """() => {
  const pane=document.querySelector('#hud .modal .pane[data-pane="shop"]');
  if(!pane) return {found:false};
  const lg=pane.querySelector('.smlegend'); if(!lg) return {found:true,legend:false};
  const cs=getComputedStyle(lg);
  const sw=[...lg.querySelectorAll('.smk')].map(e=>{const c=getComputedStyle(e); return {cls:e.className,text:e.textContent,shadow:c.boxShadow,bg:c.backgroundColor};});
  return {found:true,legend:true,color:cs.color,text:lg.innerText,swatches:sw.length,sample:sw};
}"""

S2_SNAP = """() => {
  const t=s=>{const e=document.querySelector(s); return e ? (e.textContent||'').trim() : null;};
  const s=window.__laoyou && window.__laoyou.state ? window.__laoyou.state : null;
  return {cash:t('[data-cash]'), rev:t('[data-rev]'), target:t('[data-target]'), grade:t('[data-grade]'),
    pdate:t('[data-pdate]'), code:t('[data-code]'), total:t('[data-total]'), subs:t('[data-subs]'),
    state:s?{cash:s.cash,monthRevenue:s.monthRevenue,monthTarget:s.monthTarget,gradeLevel:s.gradeLevel,connectCode:s.connectCode}:null};
}"""

COOK_SNAP = """() => {
  const q=s=>document.querySelector(s);
  const box=e=>{ if(!e) return null; const r=e.getBoundingClientRect(); const c=getComputedStyle(e); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),display:c.display}; };
  const dlg=q('#cookmanual-dialog'); const ov=q('.cookmanual-overlay');
  return {skin: document.documentElement.dataset.classicSkin || null,
    docSW: document.documentElement.scrollWidth, vw: innerWidth, vh: innerHeight,
    cookSlot: box(q('#cook > #cookmanual')), trig: box(q('#cook > #cookmanual .cookmanual-trigger')),
    topTrig: box(q('#topbar #cookmanual')), dockTrig: box(q('#phone-dock .cookmanual-trigger')),
    dockRow: (q('#phone-dock .cookmanual-trigger')||{closest:()=>null}).closest?.('.pd-row')?.className || null,
    fb: box(q('#datahud .cookmanual-data-trigger')),
    overlayHidden: ov ? ov.hidden : null,
    dialog: dlg ? {status:dlg.dataset.status, canTap:dlg.dataset.canTap, sw:dlg.scrollWidth, cw:dlg.clientWidth,
      box:box(dlg)} : null,
    progress: (q('#cookmanual-dialog .cookmanual-progress')||{getAttribute:()=>null}).getAttribute('aria-valuenow'),
    fill: (q('.cookmanual-progress-fill')||{style:{}}).style.width||'',
    verdict: (q('.cookmanual-verdict')||{}).textContent||'',
    feedback: (q('.cookmanual-feedback')||{}).textContent||'',
    active: document.activeElement ? (document.activeElement.className||'') : ''};
}"""


def flow(pg, trig_sel, wrong_first=False):
    pg.locator("[data-openpill]").first.click()
    pg.wait_for_timeout(600)
    can = False
    for _ in range(40):
        t = pg.locator(trig_sel).first
        if t.count() == 0 or not t.is_visible():
            pg.wait_for_timeout(500); continue
        t.click(timeout=4000); pg.wait_for_timeout(250)
        if pg.evaluate("()=>document.querySelector('#cookmanual-dialog')?.dataset.canTap") == "1":
            can = True; break
        pg.keyboard.press("Escape"); pg.wait_for_timeout(250)
    out = {"canTap": can, "steps": []}
    if not can:
        return out
    if wrong_first:
        pg.locator('#cookmanual-dialog [data-cook-manual="soup.douchi"]').click()
        pg.wait_for_timeout(250)
        out["wrong"] = pg.evaluate(COOK_SNAP)
    for mid in ORDER:
        pg.locator(f'#cookmanual-dialog [data-cook-manual="{mid}"]').click()
        pg.wait_for_timeout(250)
        s = pg.evaluate(COOK_SNAP)
        out["steps"].append({"progress": s["progress"], "fill": s["fill"], "verdict": s["verdict"], "feedback": s["feedback"]})
    out["done"] = pg.evaluate(COOK_SNAP)
    return out


def main() -> int:
    rec = {"started_at": datetime.datetime.now().isoformat(timespec="seconds"),
           "browser": None, "base": BASE, "deployed": check_online_bytes()}
    errs = {"page_errors": [], "console_errors_non_api": [], "bad_responses_non_api": [],
            "api_request_count": 0, "api_non_2xx": [], "requests_total": 0}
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
        pg.screenshot(path=str(OUT / "W0-online-mb108-daily-select.png")); ctx.close()

        # 2) desktop classic: entry slot, S2 values, legend, wrong-first + clean manual flow
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN")
        pg = ctx.new_page(); hook(pg, errs, "desktop"); enter_classic(pg)
        home = pg.evaluate(COOK_SNAP); s2 = pg.evaluate(S2_SNAP)
        df = flow(pg, "#cook > #cookmanual .cookmanual-trigger", wrong_first=True)
        pg.wait_for_timeout(200)
        pg.screenshot(path=str(OUT / "W0-online-mb108-desktop-cook-done.png"))
        pg.locator(".cookmanual-close").click(); pg.wait_for_timeout(250)
        pg.locator('#bottombar [data-tab="shop"]').click()
        pg.wait_for_selector("#hud .modal .pane[data-pane='shop']", state="visible", timeout=12000)
        pg.wait_for_timeout(400)
        legend = pg.evaluate(LEGEND_SNAP)
        pg.screenshot(path=str(OUT / "W0-online-mb108-desktop-legend.png"))
        ctx.close()

        # 3) portrait 390x844: datahud fallback entry + clean flow
        ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, locale="zh-CN")
        pg = ctx.new_page(); hook(pg, errs, "portrait"); enter_classic(pg)
        ph = pg.evaluate(COOK_SNAP)
        pg.locator("[data-hud-data]").click(); pg.wait_for_timeout(350)
        pd = pg.evaluate(COOK_SNAP)
        pf = flow(pg, "#datahud .cookmanual-data-trigger", wrong_first=False)
        pg.wait_for_timeout(200)
        pg.screenshot(path=str(OUT / "W0-online-mb108-portrait-cook-done.png"))
        pg.locator(".cookmanual-close").click(); pg.wait_for_timeout(250); ctx.close()

        # 4) landscape 844x390: phone-dock entry + clean flow
        ctx = b.new_context(viewport={"width": 844, "height": 390}, is_mobile=True, has_touch=True, locale="zh-CN")
        pg = ctx.new_page(); hook(pg, errs, "landscape"); enter_classic(pg)
        lh = pg.evaluate(COOK_SNAP)
        if lh["dockTrig"] is None or lh["dockTrig"]["w"] == 0 or lh["dockTrig"]["h"] == 0:
            tg = pg.locator("[data-dock-toggle]")
            if tg.count():
                tg.first.click(); pg.wait_for_timeout(350)
        ld = pg.evaluate(COOK_SNAP)
        lf = flow(pg, "#phone-dock .cookmanual-trigger", wrong_first=False)
        pg.wait_for_timeout(200)
        pg.screenshot(path=str(OUT / "W0-online-mb108-landscape-cook-done.png"))
        pg.locator(".cookmanual-close").click(); pg.wait_for_timeout(250); ctx.close()

        # 5) daily guard
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN")
        pg = ctx.new_page(); hook(pg, errs, "daily-guard")
        pg.goto(BASE + "?mode=daily&seed=11", wait_until="load", timeout=45000)
        pg.wait_for_selector("#stage", timeout=20000); pg.wait_for_timeout(1200)
        guard = pg.evaluate("""() => ({skin:document.documentElement.getAttribute('data-classic-skin'),
          cook:!!document.querySelector('#cook > #cookmanual'),
          triggers:[...document.querySelectorAll('[data-cookmanual-open]')].filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0;}).length,
          overlay:document.querySelectorAll('.cookmanual-overlay').length})""")
        ctx.close(); b.close()

    def steps_ok(f):
        st = f.get("steps") or []
        return f.get("canTap") is True and [s["progress"] for s in st] == ["1", "2", "3", "4"]

    def done_snap(f):
        return f.get("done") or {}

    lsw = legend.get("sample") or []
    checks = {
        "daily_v5_select_regression": daily.get("art") == "v5" and daily.get("act") == "cards" and bool(daily.get("select")) and daily["select"].get("ready") == "1" and not daily["select"].get("issues") and daily.get("cards", 0) >= 1,
        "desktop_entry_in_cook_slot": home.get("trig") is not None and home["trig"]["w"] > 150 and home["trig"]["h"] >= 30 and home.get("topTrig") is None,
        "desktop_s2_values_date_code": s2.get("cash") == "¥15,000" and s2.get("rev") == "0" and s2.get("target") == "¥21,000" and s2.get("grade") == "0" and len(s2.get("pdate") or "") > 3 and len(s2.get("code") or "") > 0 and (s2.get("state") or {}).get("cash") == 15000 and (s2.get("state") or {}).get("monthTarget") == 21000,
        "desktop_legend_swatches_hard_frame": legend.get("legend") is True and legend.get("swatches") == 7 and legend.get("color") == "rgb(122, 74, 54)" and all("rgb(23, 24, 32) 0px 0px 0px 2px" in (x.get("shadow") or "") for x in lsw),
        "desktop_manual_wrong_first_fill_and_done": steps_ok(df) and "错序" in ((df.get("wrong") or {}).get("feedback") or "") + ((df.get("wrong") or {}).get("verdict") or "") and (df["steps"][0]["fill"] == "25%" and df["steps"][1]["fill"] == "50%" and df["steps"][2]["fill"] == "75%" and df["steps"][3]["fill"] == "100%") and "四料下齐" in done_snap(df).get("verdict", "") and done_snap(df).get("dialog", {}).get("status") == "done",
        "portrait_fallback_entry_44": (ph.get("cookSlot") is None or ph["cookSlot"]["w"] == 0 or ph["cookSlot"]["display"] == "none") and (ph.get("topTrig") is None or ph["topTrig"]["w"] == 0) and pd.get("fb") is not None and pd["fb"]["w"] >= 44 and pd["fb"]["h"] >= 44,
        "portrait_clean_four_steps_done": steps_ok(pf) and "到位（零错序）" in (pf["steps"][-1]["verdict"] if pf.get("steps") else "") and done_snap(pf).get("dialog", {}).get("status") == "done" and done_snap(pf).get("docSW", 0) <= done_snap(pf).get("vw", 0),
        "landscape_dock_entry_44": ld.get("dockTrig") is not None and ld["dockTrig"]["w"] >= 44 and ld["dockTrig"]["h"] >= 44 and "pd-speed" in (ld.get("dockRow") or ""),
        "landscape_clean_four_steps_done": steps_ok(lf) and "到位（零错序）" in (lf["steps"][-1]["verdict"] if lf.get("steps") else "") and done_snap(lf).get("dialog", {}).get("status") == "done",
        "daily_guard_not_hit": guard.get("skin") is None and guard.get("cook") is False and guard.get("triggers") == 0 and guard.get("overlay") == 0,
    }
    d = rec["deployed"]
    rec.update({
        "daily_select": daily,
        "desktop": {"home": home, "s2": s2, "legend": legend, "flow": df},
        "portrait": {"home": ph, "data": pd, "flow": pf},
        "landscape": {"home": lh, "data": ld, "flow": lf},
        "guard": guard, "checks": checks,
        "page_errors": errs["page_errors"], "console_errors_non_api": errs["console_errors_non_api"],
        "bad_responses_non_api": errs["bad_responses_non_api"], "api_request_count": errs["api_request_count"],
        "api_non_2xx": errs["api_non_2xx"], "requests_total": errs["requests_total"],
    })
    rec["ok"] = bool(d["checked"] > 0 and d["same"] == d["checked"] and d["index_names_deployed_js"] and d["index_names_deployed_css"] and all(checks.values()) and not errs["page_errors"] and not errs["console_errors_non_api"] and not errs["bad_responses_non_api"] and not errs["api_non_2xx"])
    rec["finished_at"] = datetime.datetime.now().isoformat(timespec="seconds")
    (OUT / "W0-online-mb108.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"ok": rec["ok"], "browser": rec["browser"], "deployed": {"checked": d["checked"], "same": d["same"], "index_names_deployed_js": d["index_names_deployed_js"], "index_names_deployed_css": d["index_names_deployed_css"], "local_index_assets": d["local_index_assets"]}, "checks": checks, "page_errors": rec["page_errors"], "console_errors_non_api": rec["console_errors_non_api"], "bad_responses_non_api": rec["bad_responses_non_api"], "api_request_count": rec["api_request_count"], "api_non_2xx": rec["api_non_2xx"], "requests_total": rec["requests_total"]}, ensure_ascii=False, indent=1))
    return 0 if rec["ok"] else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        traceback.print_exc(); print("W0_ONLINE_FAIL:", repr(e)); sys.exit(3)
