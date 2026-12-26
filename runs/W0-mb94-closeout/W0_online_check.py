# -*- coding: utf-8 -*-
"""W0 MB94 online check: deployed bytes, real click path, real poster PNG/download.
No mocks or route mutations: only a fresh Chromium against the deployed site.
"""
import base64
import datetime
import hashlib
import json
import sys
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(r"D:\项目\REA\REA\重构\老友粉店")
OUT = Path(__file__).resolve().parent
BASE_DIR_URL = "http://8.134.86.249/laoyoufen/"
URL = BASE_DIR_URL + "?mode=daily&daily=live&arm=C&seed=164&livepace=fast"
DIST = ROOT / "game" / "dist"
API_MARK = "/laoyou-api/"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def png_header(data: bytes) -> dict:
    return {
        "bytes": len(data),
        "signature_ok": data[:8] == b"\x89PNG\r\n\x1a\n",
        "width": int.from_bytes(data[16:20], "big") if len(data) >= 24 else 0,
        "height": int.from_bytes(data[20:24], "big") if len(data) >= 24 else 0,
        "sha256": sha(data),
    }


def check_online_bytes() -> dict:
    rows = []
    for f in sorted(p for p in DIST.rglob("*") if p.is_file()):
        rel = f.relative_to(DIST).as_posix()
        local = f.read_bytes()
        req = urllib.request.Request(BASE_DIR_URL + rel, headers={"Cache-Control": "no-cache"})
        with urllib.request.urlopen(req, timeout=25) as resp:
            online = resp.read()
            status = resp.status
        rows.append({"path": rel, "status": status, "bytes": len(local), "same": sha(local) == sha(online),
                     "local_sha256": sha(local), "online_sha256": sha(online)})
    index = (DIST / "index.html").read_text(encoding="utf-8")
    return {"checked": len(rows), "same": sum(1 for r in rows if r["same"]), "rows": rows,
            "index_names_deployed_js": "assets/index-B4qUuC9Q.js" in index}


def tap_sel(pg, sel: str, mobile: bool, timeout: int = 12000) -> None:
    el = pg.locator(sel).first
    el.wait_for(state="visible", timeout=timeout)
    el.scroll_into_view_if_needed(timeout=4000)
    box = el.bounding_box(timeout=5000)
    if not box:
        raise RuntimeError("no box " + sel)
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    if mobile:
        pg.touchscreen.tap(x, y)
    else:
        pg.mouse.click(x, y)


def wait_act(pg, act: str, timeout: int = 12000) -> None:
    pg.wait_for_function("(a)=>{const r=document.querySelector('[data-flow=\"daily\"]');return !!r&&r.dataset.act===a}", arg=act, timeout=timeout)


def play_one_day(pg, mobile: bool, timeout_ms: int = 70000) -> None:
    wait_act(pg, "morning", 15000)
    pg.wait_for_timeout(220)
    tap_sel(pg, '[data-flow-cta="to-cards"]', mobile)
    wait_act(pg, "cards", 10000)
    pg.wait_for_selector("button.daily-card[data-card-id]", timeout=10000)
    cid = pg.evaluate("()=>{const b=document.querySelector('button.daily-card[data-card-id]');return b?b.dataset.cardId:null}")
    tap_sel(pg, 'button.daily-card[data-card-id="%s"]' % cid, mobile)
    try:
        pg.wait_for_function("()=>{const r=document.querySelector('[data-flow=\"daily\"]');return !!r&&r.dataset.flowLive==='1'}", timeout=12000)
    except Exception:
        pg.screenshot(path=str(OUT / "W0-online-mb94-debug.png"))
        dbg = pg.evaluate("""()=>({href:location.href,act:document.querySelector('[data-flow="daily"]')?.dataset.act,flowLive:document.querySelector('[data-flow="daily"]')?.dataset.flowLive,cards:[...document.querySelectorAll('button.daily-card')].map(b=>({id:b.dataset.cardId,cls:b.className})),ctas:[...document.querySelectorAll('[data-flow-cta]')].map(b=>({cta:b.dataset.flowCta,text:(b.textContent||'').trim(),disabled:!!b.disabled})),text:(document.body.innerText||'').replace(/\\s+/g,' ').slice(0,1800)})""")
        print("DEBUG_AFTER_CARD", json.dumps(dbg, ensure_ascii=False))
        raise
    wait_act(pg, "evening", timeout=timeout_ms)
    pg.wait_for_timeout(480)


def main() -> int:
    rec = {"url": URL, "started_at": datetime.datetime.now().isoformat(timespec="seconds")}
    rec["deployed"] = check_online_bytes()
    console_errors, page_errors, bad_non_api, reqs = [], [], [], []
    expected_api = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        rec["browser"] = "Chromium " + browser.version
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                                  device_scale_factor=1, locale="zh-CN", accept_downloads=True)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: page_errors.append(str(e)[:400]))
        def on_console(m):
            if m.type == "error":
                loc = str(m.location.get("url") or "")
                (expected_api if API_MARK in loc else console_errors).append({"text": m.text[:320], "url": loc[:240]})
        pg.on("console", on_console)
        def on_response(r):
            url = r.url
            if API_MARK in url:
                expected_api.append({"status": r.status, "url": url[:240]})
            elif r.status >= 400:
                bad_non_api.append({"status": r.status, "url": url[:240]})
        pg.on("response", on_response)
        pg.on("request", lambda r: reqs.append(r.url))
        pg.goto(URL, wait_until="load", timeout=45000)
        pg.wait_for_selector(".sitecard", timeout=30000)
        pg.locator(".sitecard").first.click()
        pg.wait_for_selector("[data-chips] .chip", timeout=15000)
        pg.wait_for_timeout(300)
        pg.locator("[data-chips] .chip").first.click()
        pg.wait_for_timeout(300)
        pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=20000)
        tap_sel(pg, "[data-open]", True)
        pg.wait_for_selector('[data-flow="daily"]', timeout=20000)
        days = []
        for day in range(1, 4):
            play_one_day(pg, True)
            info = pg.evaluate("""()=>({
              act:document.querySelector('[data-flow="daily"]')?.dataset.act,
              day:document.querySelector('[data-flow="daily"]')?.dataset.day||null,
              poster:!!document.querySelector('[data-flow-cta="poster"]'),
              main:(document.querySelector('[data-flow-cta="next-day"]')?.textContent||'').trim(),
              text:(document.querySelector('[data-flow="daily"]')?.innerText||'').replace(/\\s+/g,' ').slice(0,420)
            })""")
            days.append({"reached_day": day, **info})
            if day < 3:
                tap_sel(pg, '[data-flow-cta="next-day"]', True)
                wait_act(pg, "morning", 15000)
        rec["days"] = days
        before = len(reqs)
        tap_sel(pg, '[data-flow-cta="poster"]', True)
        pg.wait_for_selector("[data-poster-root]", timeout=12000)
        pg.wait_for_selector('canvas[data-poster-canvas="ready"]', timeout=20000)
        pg.wait_for_timeout(500)
        req_after_open = reqs[before:]
        rec["requests_after_click"] = req_after_open
        overlay = pg.evaluate("""()=>{
          const c=document.querySelector('canvas.poster-canvas');
          const root=document.querySelector('[data-poster-root]');
          const btns=[...document.querySelectorAll('.poster-btn')].map(b=>({cls:b.className,text:(b.textContent||'').trim(),disabled:!!b.disabled,rect:(()=>{const r=b.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height}})()}));
          return {theme:root?.getAttribute('data-poster-theme'), canvasState:c?.getAttribute('data-poster-canvas'), w:c?.width,h:c?.height,
            save:!!document.querySelector('[data-poster-save]'), top:!!document.querySelector('[data-poster-close="top"]'), bottom:!!document.querySelector('[data-poster-close="bottom"]'),
            buttons:btns, text:(document.body.innerText||'').replace(/\\s+/g,' ').slice(0,700), htmlOpen:document.documentElement.classList.contains('poster-open'), stageInert:document.getElementById('stage')?.hasAttribute('inert')};
        }""")
        rec["overlay"] = overlay
        pg.screenshot(path=str(OUT / "W0-online-mb94-overlay.png"))
        data_url = pg.evaluate("()=>document.querySelector('canvas.poster-canvas').toDataURL('image/png')")
        raw = base64.b64decode(data_url.split(",", 1)[1])
        canvas_png = OUT / "W0-online-mb94-poster.png"
        canvas_png.write_bytes(raw)
        rec["canvas_png"] = png_header(raw)
        reqs_before_save = len(reqs)
        dl_dir = OUT / "downloads"
        dl_dir.mkdir(exist_ok=True)
        with pg.expect_download(timeout=15000) as di:
            tap_sel(pg, "[data-poster-save]", True)
        dl = di.value
        dl_path = dl_dir / "W0-online-mb94-download.png"
        dl.save_as(str(dl_path))
        rec["download"] = {"suggested": dl.suggested_filename, **png_header(dl_path.read_bytes())}
        rec["requests_during_save"] = reqs[reqs_before_save:]
        rec["canvas_equals_download"] = sha(raw) == sha(dl_path.read_bytes())
        pg.wait_for_timeout(400)
        rec["after_save"] = pg.evaluate("""()=>({export:document.querySelector('[data-poster-root]')?.getAttribute('data-poster-export')||'',share:document.querySelector('[data-poster-root]')?.getAttribute('data-poster-share')||'',status:document.querySelector('[data-poster-status]')?.textContent||''})""")
        pg.keyboard.press("Escape")
        pg.wait_for_function("()=>!document.querySelector('[data-poster-root]')", timeout=8000)
        rec["after_esc"] = pg.evaluate("""()=>{const a=document.activeElement;return {closed:!document.querySelector('[data-poster-root]'),focusPoster:!!(a&&a.matches('[data-flow-cta="poster"]')),act:document.querySelector('[data-flow="daily"]')?.dataset.act||''}}""")
        rec["page_errors"] = page_errors
        rec["console_errors_non_api"] = console_errors
        rec["bad_responses_non_api"] = bad_non_api
        rec["api_request_count"] = len(expected_api)
        rec["api_non_2xx"] = [x for x in expected_api if not (200 <= x["status"] < 400)]
        browser.close()
    d = rec["deployed"]
    post_save_reqs = [u for u in rec["requests_during_save"] if API_MARK in u]
    lazy_ok = all(("poster" in u.lower()) for u in rec["requests_after_click"] if u.startswith("http://8.134.86.249/laoyoufen/") and not u.endswith(".woff2"))
    rec["ok"] = bool(
        d["checked"] == 17 and d["same"] == 17 and d["index_names_deployed_js"]
        and len(days) == 3 and all(x.get("act") == "evening" for x in days)
        and days[0].get("poster") is False and days[1].get("poster") is False and days[2].get("poster") is True
        and overlay.get("theme") == "paper" and overlay.get("save") is True
        and rec["canvas_png"]["width"] == 1080 and rec["canvas_png"]["height"] == 1440 and rec["canvas_png"]["signature_ok"]
        and rec["download"]["width"] == 1080 and rec["download"]["height"] == 1440 and rec["download"]["signature_ok"]
        and rec["canvas_equals_download"] and rec["after_esc"].get("closed") is True and rec["after_esc"].get("focusPoster") is True
        and not post_save_reqs and not page_errors and not console_errors
        and len(rec["requests_after_click"]) <= 4 and lazy_ok
    )
    rec["finished_at"] = datetime.datetime.now().isoformat(timespec="seconds")
    (OUT / "W0-online-check.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: rec[k] for k in ("ok", "browser", "deployed", "days", "requests_after_click", "overlay", "canvas_png", "download", "canvas_equals_download", "after_esc", "page_errors", "console_errors_non_api", "bad_responses_non_api", "api_request_count", "api_non_2xx")}, ensure_ascii=False, indent=1))
    return 0 if rec["ok"] else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        import traceback
        traceback.print_exc()
        print("W0_ONLINE_FAIL:", repr(e))
        sys.exit(3)
