# -*- coding: utf-8 -*-
"""MB109 online check: deployed bytes == local dist; fresh Chromium confirms
daily V5 select, classic P1432 VM-wired HUD values, P1431 four-ingredient entry
fallback + dialog, P1433 ?pixelFit=half/contain switches, and daily guard.
Real clicks only; no mocks."""
import datetime, hashlib, json, os, re, sys, traceback, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
BASE = os.environ.get("MB109_BASE", "http://8.134.86.249/laoyoufen/")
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
        req = urllib.request.Request(BASE + rel + "?mb109check=" + stamp,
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


def enter_classic(pg, seed=11, open_shop=False, query=""):
    pg.goto(BASE + f"?mode=classic&seed={seed}{query}", wait_until="load", timeout=45000)
    pg.wait_for_selector(".sitecard", timeout=30000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=9000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=18000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=18000)
    # 线上冷启动要等 Phaser 渲染包动态加载完成：#game canvas 挂上之前没有 onMinute 驱动，时钟停在 06:00。
    pg.wait_for_selector("#game canvas", state="attached", timeout=30000)
    pg.wait_for_timeout(700)
    if open_shop:
        b = pg.locator("[data-openpill]")
        if b.count() and not b.is_disabled():
            b.click()
            try:
                pg.wait_for_function("()=>document.querySelectorAll('[data-custlist] .cust').length >= 1", timeout=12000)
            except Exception:
                pass
            pg.wait_for_timeout(800)


SELECT_SNAP = """() => {
  const sh=document.querySelector('.daily-shell'), cv=document.querySelector('[data-v5-select-canvas]');
  return {act:sh?.dataset.act||null, art:sh?.dataset.art||null,
    select:cv?{ready:cv.dataset.v5Ready||'',issues:cv.dataset.v5Issues||''}:null,
    cards:document.querySelectorAll('button.daily-card[data-card-id]')?.length||0};
}"""

SNAP = """() => {
  const q = (s) => document.querySelector(s);
  const pill = q('[data-openpill]');
  const fz = q('[data-frenzytxt]');
  const econ = q('[data-econ]');
  const cust = q('[data-custlist]');
  const trig = q('#cookmanual [data-cookmanual-open]');
  const tr = trig ? trig.getBoundingClientRect() : null;
  const host = q('#cookmanual');
  const cook = q('#cook');
  return {
    pill: { text: pill?.textContent ?? '', cls: pill?.className ?? '' },
    fz: { title: fz?.getAttribute('title') ?? '', text: fz?.textContent ?? '' },
    econ: { title: econ?.getAttribute('title') ?? '', text: econ?.textContent ?? '' },
    cust: { has: cust?.hasAttribute('data-has-cust') ?? false, rows: document.querySelectorAll('[data-custlist] .cust').length },
    trigger: {
      host: host ? (host.parentElement?.id ?? '') : null,
      inCook: !!(host && cook && cook.contains(host)),
      rect: tr ? { x: +tr.x.toFixed(1), y: +tr.y.toFixed(1), w: +tr.width.toFixed(1), h: +tr.height.toFixed(1) } : null,
      display: host ? getComputedStyle(host).display : null,
    },
    topbar: (() => { const t = q('#topbar'); return t ? { sw: t.scrollWidth, cw: t.clientWidth, h: +t.getBoundingClientRect().height.toFixed(1) } : null; })(),
    skin: document.documentElement.dataset.classicSkin ?? null,
    pixelFit: document.documentElement.dataset.pixelFit ?? null,
  };
}"""

DIALOG = """() => {
  const o = document.querySelector('#cookmanual-dialog');
  if (!o) return { found: false };
  const r = o.getBoundingClientRect(); const c = getComputedStyle(o);
  return {
    found: true, visible: !o.hidden && r.width > 0 && r.height > 0,
    role: o.getAttribute('role'), ariaModal: o.getAttribute('aria-modal'),
    w: +r.width.toFixed(1), h: +r.height.toFixed(1), x: +r.x.toFixed(1), y: +r.y.toFixed(1),
    bg: c.backgroundColor, border: `${c.borderTopWidth} ${c.borderTopColor}`,
    title: o.querySelector('#cookmanual-title')?.textContent ?? '',
    notice: o.querySelector('#cookmanual-notice')?.textContent ?? '',
    mats: [...o.querySelectorAll('[data-cook-manual]')].map((b) => ({ id: b.getAttribute('data-cook-manual'), text: b.textContent.trim() })),
  };
}"""

MOBILE = """() => {
  const q = (s) => document.querySelector(s);
  const bg = q('#hud > .classic-v5-bg');
  const cv = q('#game canvas');
  const bgc = bg ? getComputedStyle(bg) : null;
  const cvc = cv ? getComputedStyle(cv) : null;
  const slot = q('#cookmanual');
  const fb = q('#datahud [data-cookmanual-open]');
  const fbr = fb ? fb.getBoundingClientRect() : null;
  const fbc = fb ? getComputedStyle(fb) : null;
  return {
    pixelFit: document.documentElement.dataset.pixelFit ?? null,
    bg: bgc ? { objectFit: bgc.objectFit, position: bgc.objectPosition, rendering: bgc.imageRendering || bgc.getPropertyValue('image-rendering') } : null,
    canvas: cvc ? { objectFit: cvc.objectFit, position: cvc.objectPosition } : null,
    slotDisplay: slot ? getComputedStyle(slot).display : null,
    fallback: fb ? { text: fb.textContent.trim(), w: +fbr.width.toFixed(1), h: +fbr.height.toFixed(1), display: fbc.display } : null,
    docSW: document.documentElement.scrollWidth, innerW: window.innerWidth,
    stage: q('#stage')?.getBoundingClientRect().toJSON() ?? null,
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
        pg.screenshot(path=str(OUT / "W0-online-mb109-daily-select.png")); ctx.close()
        details["daily_select"] = daily
        checks["daily_v5_select_regression"] = bool(daily.get("select") and daily["select"].get("ready") == "1" and daily["select"].get("issues") == "" and daily.get("cards", 0) >= 3)

        # 2) desktop classic: P1432 wiring, P1431 entry/dialog/Esc
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN")
        pg = ctx.new_page(); hook(pg, errs, "desktop"); enter_classic(pg)
        pre = pg.evaluate(SNAP)
        pg.screenshot(path=str(OUT / "W0-online-mb109-desktop-prep.png"))
        checks["desktop_prep_opens_honestly"] = (
            pre["pill"]["text"].strip() == "● 开门营业" and "prep" in pre["pill"]["cls"]
            and "今日动作" not in pre["fz"]["title"] and "热卖槽" in pre["fz"]["title"]
            and "一碗 " in pre["econ"]["title"] and "最慢" in pre["econ"]["title"]
            and pre["cust"]["has"] is False and pre["cust"]["rows"] == 0
        )
        pg.locator("[data-openpill]").click()
        try:
            pg.wait_for_function("()=>document.querySelectorAll('[data-custlist] .cust').length >= 1", timeout=12000)
        except Exception:
            pass
        pg.wait_for_timeout(600)
        opened = pg.evaluate(SNAP)
        pg.screenshot(path=str(OUT / "W0-online-mb109-desktop-open.png"))
        checks["desktop_p1432_pill_frenzy_econ_cust"] = (
            opened["pill"]["text"].startswith("● 营业中 · ") and "还剩" in opened["pill"]["text"]
            and "live" in opened["pill"]["cls"]
            and "今日动作 0/3" in opened["fz"]["title"] and opened["fz"]["title"] == opened["fz"]["text"]
            and opened["econ"]["title"] == pre["econ"]["title"]
            and opened["cust"]["has"] == (opened["cust"]["rows"] > 0) and opened["cust"]["rows"] >= 1
        )
        tr = opened["trigger"]
        checks["desktop_cook_entry_in_card"] = (
            tr["host"] == "cook" and tr["inCook"] is True
            and tr["rect"] is not None and tr["rect"]["w"] > 100 and tr["rect"]["h"] > 20
            and opened["topbar"]["sw"] <= opened["topbar"]["cw"] + 1
        )
        pg.locator("#cookmanual [data-cookmanual-open]").click(); pg.wait_for_timeout(450)
        dlg = pg.evaluate(DIALOG)
        pg.screenshot(path=str(OUT / "W0-online-mb109-desktop-cook-dialog.png"))
        checks["desktop_cook_dialog_honest"] = (
            dlg.get("visible") and dlg.get("role") == "dialog"
            and dlg.get("title") == "今日四料手操"
            and dlg.get("notice") == "一天一锅 · 只练手，不改营收与评分"
            and [m["id"] for m in dlg.get("mats", [])] == ["soup.sourbamboo", "soup.douchi", "soup.garlic", "soup.chili"]
        )
        pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
        after_esc = pg.evaluate("""() => {
          const overlay=document.querySelector('.cookmanual-overlay'); const t=document.querySelector('#cookmanual [data-cookmanual-open]');
          return {hidden: overlay ? overlay.hidden : null, activeIsTrigger: !!(t && document.activeElement === t)};
        }""")
        checks["desktop_cook_esc_refocus"] = after_esc.get("hidden") is True and after_esc.get("activeIsTrigger") is True
        details["desktop"] = {"prep": pre, "open": opened, "dialog": dlg, "afterEsc": after_esc}
        ctx.close()

        # 3) portrait 390x844 · ?pixelFit=half
        ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2, locale="zh-CN")
        pg = ctx.new_page(); hook(pg, errs, "portrait-half"); enter_classic(pg, open_shop=True, query="&pixelFit=half")
        half = pg.evaluate(MOBILE)
        half_bg = half.get("bg") or {}
        half_cv = half.get("canvas") or {}
        checks["portrait_half_backdrop_only"] = (
            half.get("pixelFit") == "half" and half_bg.get("objectFit") == "contain"
            and half_bg.get("rendering") in ("pixelated", "crisp-edges")
            and half_cv.get("objectFit") == "cover" and half.get("slotDisplay") == "none"
        )
        pg.locator("[data-hud-data]").click(); pg.wait_for_timeout(450)
        mfb = pg.evaluate(MOBILE)
        fb = mfb.get("fallback") or {}
        checks["portrait_fallback_44"] = fb.get("text") == "四料手操" and fb.get("w", 0) >= 43.5 and fb.get("h", 0) >= 43.5 and fb.get("display") != "none"
        pg.locator("#datahud [data-cookmanual-open]").click(); pg.wait_for_timeout(450)
        mdlg = pg.evaluate(DIALOG)
        pg.screenshot(path=str(OUT / "W0-online-mb109-portrait-half-dialog.png"))
        checks["portrait_dialog_fit"] = (
            mdlg.get("visible") is True and mdlg.get("bg") == "rgb(251, 240, 205)"
            and mdlg.get("border") == "3px rgb(23, 24, 32)" and len(mdlg.get("mats", [])) == 4
            and mdlg.get("x", -1) >= -0.5 and mdlg.get("x", 9999) + mdlg.get("w", 0) <= 390.5
            and mdlg.get("y", -1) >= -0.5 and mdlg.get("y", 9999) + mdlg.get("h", 0) <= 844.5
        )
        details["portrait"] = {"half": half, "fallback": fb, "dialog": mdlg}
        ctx.close()

        # 4) portrait 390x844 · ?pixelFit=contain (full 4:3 frame visible)
        ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2, locale="zh-CN")
        pg = ctx.new_page(); hook(pg, errs, "portrait-contain"); enter_classic(pg, open_shop=True, query="&pixelFit=contain")
        contain = pg.evaluate(MOBILE)
        pg.screenshot(path=str(OUT / "W0-online-mb109-portrait-contain.png"))
        contain_cv = contain.get("canvas") or {}
        checks["portrait_contain_canvas"] = (
            contain.get("pixelFit") == "contain" and contain_cv.get("objectFit") == "contain"
            and contain.get("docSW", 0) <= contain.get("innerW", 0) + 1
        )
        details["contain"] = contain
        ctx.close()

        # 5) daily guard: classic V5 / probe hooks must not mount
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN")
        pg = ctx.new_page(); hook(pg, errs, "daily-guard")
        pg.goto(BASE + "?mode=daily", wait_until="load", timeout=45000)
        pg.wait_for_selector(".sitecard", timeout=30000)
        guard = pg.evaluate("""() => ({
          skin: document.documentElement.dataset.classicSkin ?? null,
          cook: document.querySelectorAll('#cookmanual [data-cookmanual-open]').length,
          dialog: document.querySelectorAll('#cookmanual-dialog').length,
          overlays: document.querySelectorAll('.cookmanual-overlay').length,
          site: document.querySelectorAll('.sitecard').length,
        })""")
        checks["daily_guard_not_hit"] = guard["skin"] is None and guard["cook"] == 0 and guard["dialog"] == 0 and guard["site"] >= 1
        details["guard"] = guard
        ctx.close()
        b.close()

    rec.update({"checks": checks, "details": details, **errs,
                "finished_at": datetime.datetime.now().isoformat(timespec="seconds")})
    rec["ok"] = bool(d["checked"] > 0 and d["same"] == d["checked"] and d["index_names_deployed_js"] and d["index_names_deployed_css"]
                     and all(checks.values()) and not rec["page_errors"] and not rec["console_errors_non_api"]
                     and not rec["bad_responses_non_api"] and not rec["api_non_2xx"])
    (OUT / "W0-online-mb109.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"ok": rec["ok"], "browser": rec["browser"], "deployed": {"checked": d["checked"], "same": d["same"],
                     "index_names_deployed_js": d["index_names_deployed_js"], "index_names_deployed_css": d["index_names_deployed_css"],
                     "local_index_assets": d["local_index_assets"]}, "checks": checks, "page_errors": rec["page_errors"],
                     "console_errors_non_api": rec["console_errors_non_api"], "bad_responses_non_api": rec["bad_responses_non_api"],
                     "api_non_2xx": rec["api_non_2xx"], "api_request_count": rec["api_request_count"], "requests_total": rec["requests_total"]},
                    ensure_ascii=False, indent=1))
    return 0 if rec["ok"] else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        traceback.print_exc(); print("W0_ONLINE_FAIL:", repr(e)); sys.exit(3)
