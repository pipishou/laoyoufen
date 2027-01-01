# -*- coding: utf-8 -*-
"""MB112 online check: deployed bytes == local dist; fresh Chromium verifies
daily V5 select, classic desktop topbar single-line (prep + open live), portrait
full-screen pixel backdrop, ?pixelFit=half still 360 contain, daily guard.
Real clicks / pages only; no mocks."""
import datetime, hashlib, json, os, re, sys, traceback, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
BASE = os.environ.get("MB112_BASE", "http://8.134.86.249/laoyoufen/")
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
        req = urllib.request.Request(BASE + rel + "?mb112check=" + stamp,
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
    pg.wait_for_timeout(800)
    # 进店后是准备阶段（胶囊「● 开门营业」）；再按胶囊开市进入「● 营业中 · 时间（还剩 N 分）」。
    prep = pg.evaluate(TOPBAR_JS)
    pg.locator("[data-openpill]").click()
    pg.wait_for_function("()=>{const p=document.querySelector('[data-openpill]');return !!p && p.innerText.includes('营业中') && p.innerText.includes('还剩');}", timeout=20000)
    pg.wait_for_timeout(800)
    return prep


TOPBAR_JS = """() => {
  const tb=document.querySelector('#topbar'); if(!tb) return {found:false};
  const r0=tb.getBoundingClientRect(); const cs=getComputedStyle(tb);
  const kids=[...tb.children].filter(el=>{
    const c=getComputedStyle(el); const r=el.getBoundingClientRect();
    return c.display!=='none' && c.position!=='absolute' && r.width>0 && r.height>0;
  }).map(el=>{ const c=getComputedStyle(el), r=el.getBoundingClientRect(); return {cls:String(el.className), text:(el.innerText||'').replace(/\\s+/g,' ').trim().slice(0,32), x:+r.x.toFixed(1), right:+r.right.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1), lh:c.lineHeight}; });
  const labels=[...tb.querySelectorAll('.stat .k')].filter(el=>el.getClientRects().length>0).map(el=>{ const r=el.getBoundingClientRect(), c=getComputedStyle(el); return {t:(el.textContent||'').trim(), rects:el.getClientRects().length, h:+r.height.toFixed(1), fs:c.fontSize, lh:c.lineHeight}; });
  const vals=[...tb.querySelectorAll('.stat .v')].filter(el=>el.getClientRects().length>0).map(el=>{ const r=el.getBoundingClientRect(); return {t:(el.textContent||'').trim(), rects:el.getClientRects().length, h:+r.height.toFixed(1)}; });
  const pill=tb.querySelector('.pill'); const pr=pill?pill.getBoundingClientRect():null;
  let overlaps=[];
  for(let i=0;i<kids.length;i++) for(let j=i+1;j<kids.length;j++){
    const a=kids[i], b=kids[j];
    if(a.x < b.right-0.6 && b.x < a.right-0.6) overlaps.push([a.cls,b.cls]);
  }
  return {
    found:true, x:+r0.x.toFixed(1), w:+r0.width.toFixed(1), h:+r0.height.toFixed(1),
    sw:tb.scrollWidth, cw:tb.clientWidth, gap:cs.gap, padding:cs.padding,
    tight:tb.hasAttribute('data-tight'), kids, labels, vals, overlaps,
    pill: pill ? {text:(pill.innerText||'').trim(), x:+pr.x.toFixed(1), w:+pr.width.toFixed(1), h:+pr.height.toFixed(1),
      fs:getComputedStyle(pill).fontSize, ws:getComputedStyle(pill).whiteSpace, rects:pill.getClientRects().length, right:+pr.right.toFixed(1)} : null,
  };
}"""

BG_JS = """() => {
  const d=document.documentElement, bg=document.querySelector('#hud > .classic-v5-bg'), hud=document.querySelector('#hud'), stage=document.querySelector('#stage');
  const R=(el)=>{ if(!el) return null; const r=el.getBoundingClientRect(), c=getComputedStyle(el); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),fit:c.objectFit,pos:c.objectPosition,ir:c.imageRendering}; };
  return {skin:d.dataset.classicSkin||null, pixelFit:d.dataset.pixelFit||null, vw:innerWidth, vh:innerHeight,
    docW:d.scrollWidth, bg:R(bg), hud:R(hud), stage:R(stage), v5Ready:bg?bg.dataset.v5Ready||null:null, bgCount:document.querySelectorAll('.classic-v5-bg').length};
}"""

SELECT_SNAP = """() => {
  const sh=document.querySelector('.daily-shell'), cv=document.querySelector('[data-v5-select-canvas]');
  return {act:sh?.dataset.act||null, art:sh?.dataset.art||null,
    select:cv?{ready:cv.dataset.v5Ready||'',issues:cv.dataset.v5Issues||''}:null,
    cards:document.querySelectorAll('button.daily-card[data-card-id]')?.length||0};
}"""


def topbar_ok(tb, open_phase=False):
    if not tb or not tb.get("found"):
        return False, {"error": "topbar missing"}
    labels = tb.get("labels", [])
    vals = tb.get("vals", [])
    # 营业中 HUD 会收掉「常客/喜好」两个次要统计（线上实测 5 个标签含 /200、4 个数值），
    # 准备阶段是 7 个标签、6 个数值；两态都要求所有可见标签/数值单行且不重叠不溢出。
    need_labels, need_vals = (5, 4) if open_phase else (6, 5)
    labels_single = len(labels) >= need_labels and all(x["rects"] == 1 and x["h"] <= 20 for x in labels)
    vals_single = len(vals) >= need_vals and all(x["rects"] == 1 and x["h"] <= 22 for x in vals)
    no_overlap = len(tb.get("overlaps", [])) == 0
    inside = all(k["x"] >= tb["x"] - 0.6 and k["right"] <= tb["x"] + tb["w"] + 0.6 for k in tb.get("kids", []))
    no_overflow = tb.get("sw", 10**9) <= tb.get("cw", 0) + 1
    pill = tb.get("pill") or {}
    text = pill.get("text", "")
    pill_prefix_ok = text.startswith("● 开门营业") if not open_phase else (text.startswith("● 营业中") and "还剩" in text)
    pill_ok = (bool(pill) and pill_prefix_ok and pill.get("rects") == 1
               and 30 <= (pill.get("h") or 0) <= 40 and (pill.get("w") or 0) >= (90 if not open_phase else 170)
               and (pill.get("w") or 0) > (pill.get("h") or 0) and pill.get("ws") == "nowrap"
               and (pill.get("right") or 10**9) <= tb["x"] + tb["w"] + 0.6)
    detail = {"labels": len(labels), "vals": len(vals), "labelsSingle": labels_single, "valsSingle": vals_single,
              "overlaps": len(tb.get("overlaps", [])), "inside": inside, "noOverflow": no_overflow,
              "sw": tb.get("sw"), "cw": tb.get("cw"), "pill": pill, "vals_text": [v["t"] for v in vals]}
    return bool(labels_single and vals_single and no_overlap and inside and no_overflow and pill_ok), detail


def main() -> int:
    rec = {"probe": "mb112-online", "base": BASE, "started_at": datetime.datetime.now().isoformat(timespec="seconds")}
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
        pg.screenshot(path=str(OUT / "W0-online-mb112-daily-select.png"))
        checks["daily_v5_select_regression"] = (sel.get("act") == "cards" and sel.get("art") == "v5" and sel.get("cards", 0) >= 3
                                                and (sel.get("select") or {}).get("ready") == "1" and (sel.get("select") or {}).get("issues") == "")
        ctx.close()

        # 2) desktop 1440x900 classic: topbar readable in prep and open phase
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN")
        pg = ctx.new_page(); hook(pg, errs, "desktop-classic")
        before = enter_classic(pg)
        details["desktop_prep_topbar"] = before
        ok_prep, d_prep = topbar_ok(before, open_phase=False)
        if ok_prep:
            ok_prep = all(any(v["t"] == want for v in before.get("vals", [])) for want in ("¥15,000", "3.0", "0", "0"))
        details["desktop_prep_check"] = d_prep
        pg.screenshot(path=str(OUT / "W0-online-mb112-desktop-prep.png"))
        after = pg.evaluate(TOPBAR_JS)
        details["desktop_open_topbar"] = after
        ok_open, d_open = topbar_ok(after, open_phase=True)
        details["desktop_open_check"] = d_open
        pg.screenshot(path=str(OUT / "W0-online-mb112-desktop-open.png"))
        checks["desktop_prep_topbar_single_line_clear"] = bool(ok_prep)
        checks["desktop_open_topbar_single_line_pill"] = bool(ok_open)
        ctx.close()

        # 3) portrait 390x844 classic: default full-screen pixel backdrop
        ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                            device_scale_factor=2, locale="zh-CN")
        pg = ctx.new_page(); hook(pg, errs, "portrait-default")
        enter_classic(pg)
        bg = pg.evaluate(BG_JS); details["portrait_default"] = bg
        bgr = bg.get("bg") or {}
        covers = (abs((bgr.get("x") or 0)) <= 1.0 and abs((bgr.get("w") or 0) - bg.get("vw", 0)) <= 2.0
                  and abs((bgr.get("h") or 0) - bg.get("vh", 0)) <= 3.0 and (bgr.get("w") or 0) > 380)
        checks["portrait_bg_fills_screen_cover"] = (
            bg.get("skin") == "v5" and bg.get("pixelFit") is None and covers and bgr.get("fit") == "cover"
            and "50%" in (bgr.get("pos") or "") and bg.get("v5Ready") == "1" and bg.get("bgCount") == 1
        )
        checks["portrait_no_h_overflow"] = (bg.get("docW") or 0) <= (bg.get("vw") or 0) + 1
        checks["portrait_bg_pixelated"] = ("pixelated" in (bgr.get("ir") or "") or "crisp-edges" in (bgr.get("ir") or ""))
        pg.screenshot(path=str(OUT / "W0-online-mb112-portrait-bg.png"))
        ctx.close()

        # 4) portrait with ?pixelFit=half still explicit 360 contain
        ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                            device_scale_factor=2, locale="zh-CN")
        pg = ctx.new_page(); hook(pg, errs, "portrait-half")
        enter_classic(pg, query="&pixelFit=half")
        half = pg.evaluate(BG_JS); details["portrait_half"] = half
        hb = half.get("bg") or {}
        checks["pixelFit_half_still_half_width_contain"] = (
            half.get("pixelFit") == "half" and abs((hb.get("w") or 0) - 360) <= 1.5 and hb.get("fit") == "contain"
            and "0%" in (hb.get("pos") or "") and (half.get("docW") or 0) <= (half.get("vw") or 0) + 1
        )
        pg.screenshot(path=str(OUT / "W0-online-mb112-portrait-half.png"))
        ctx.close()

        # 5) daily guard: no classic-v5 backdrop
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN")
        pg = ctx.new_page(); hook(pg, errs, "daily-guard")
        pg.goto(BASE + "?mode=daily&seed=165", wait_until="load", timeout=45000)
        pg.wait_for_selector(".sitecard", timeout=35000)
        dg = pg.evaluate("""() => ({skin:document.documentElement.dataset.classicSkin??null,
          bg:document.querySelectorAll('.classic-v5-bg').length,
          site:!!document.querySelector('.sitecard')})""")
        details["daily_guard"] = dg; ctx.close()
        checks["daily_guard_no_v5_bg"] = (dg.get("skin") is None and dg.get("bg") == 0 and dg.get("site") is True)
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
    (OUT / "W0-online-mb112.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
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
