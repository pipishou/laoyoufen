# -*- coding: utf-8 -*-
"""MB100 online check: deployed bytes == local dist; fresh Chromium confirms
default daily V5 select still works, classic root uses V5 tokens (no inline
old palette), recipe inner form reads V5, and desktop/mobile day report +
mobile data panel are skinned and really clickable. No mocks/force.
"""
import datetime
import hashlib
import json
import os
import sys
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
BASE_DIR_URL = os.environ.get("MB100_BASE", "http://8.134.86.249/laoyoufen/")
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
            BASE_DIR_URL + rel + "?mb100check=" + stamp,
            headers={"Cache-Control": "no-cache"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            online = resp.read()
            status = resp.status
        rows.append({
            "path": rel, "status": status, "bytes": len(local),
            "same": sha(local) == sha(online),
            "local_sha256": sha(local), "online_sha256": sha(online),
        })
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

RECIPE_SNAP = """() => {
  const m = Array.from(document.querySelectorAll('#hud .modal')).find(e => !e.hidden && e.querySelector('.modalbox'));
  if (!m) return {modal:false};
  const box = m.querySelector('.modalbox'), hd = m.querySelector('.modalhd'), btn = m.querySelector('.pane[data-pane="recipe"] button');
  const side = m.querySelector('.pane[data-pane="recipe"] .rcol.narrow');
  const csb = getComputedStyle(box), csh = getComputedStyle(hd), csbtn = btn ? getComputedStyle(btn) : null;
  const csside = side ? getComputedStyle(side) : null;
  return {modal:true, boxBg:csb.backgroundColor, boxBorder:csb.borderTopWidth, hdBg:csh.backgroundColor,
    hdColor:csh.color, panes:Array.from(m.querySelectorAll('.pane[data-pane]')).filter(e=>getComputedStyle(e).display!=='none').map(e=>e.dataset.pane),
    btnBg:csbtn?.backgroundColor || '', btnColor:csbtn?.color || '', btnBorder:csbtn?.borderTopColor || '',
    btnText:(btn?.innerText || '').trim().slice(0, 24), sideBorder:csside?.borderTopColor || '',
    title:m.querySelector('.mtitle')?.innerText || ''};
}"""

DAY_SNAP = """() => {
  const vis = (e) => !!e && !e.hidden && getComputedStyle(e).display !== 'none' && getComputedStyle(e).visibility !== 'hidden';
  const box = (e) => { if (!e) return null; const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
    return {x:+r.x.toFixed(1), y:+r.y.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1),
      right:+r.right.toFixed(1), bottom:+r.bottom.toFixed(1), display:cs.display, bg:cs.backgroundColor,
      color:cs.color, borderTop:cs.borderTopWidth+' '+cs.borderTopStyle+' '+cs.borderTopColor,
      borderBottom:cs.borderBottomWidth+' '+cs.borderBottomStyle+' '+cs.borderBottomColor,
      shadow:cs.boxShadow, fs:cs.fontSize, text:(e.innerText || '').slice(0, 160)}; };
  const report = document.querySelector('.dayreport');
  const btn = document.querySelector('.dayreport [data-day-next]');
  const b = btn ? btn.getBoundingClientRect() : null;
  return {vis:vis(report), box:box(report?.querySelector('.daybox')), hd:box(report?.querySelector('.dayhd')),
    ttl:box(report?.querySelector('.dttl')), cell:box(report?.querySelector('.dcell')),
    foot:box(report?.querySelector('.dayfoot')), cells:report ? report.querySelectorAll('.dcell').length : 0,
    next:btn ? {x:+b.x.toFixed(1), y:+b.y.toFixed(1), w:+b.width.toFixed(1), h:+b.height.toFixed(1),
      bottom:+b.bottom.toFixed(1), display:getComputedStyle(btn).display, visibility:getComputedStyle(btn).visibility,
      text:(btn.innerText || '').trim()} : null,
    vw:innerWidth, vh:innerHeight, sw:document.documentElement.scrollWidth};
}"""

DATA_SNAP = """() => {
  const e = document.querySelector('#datahud');
  if (!e) return {exists:false};
  const R = (sel) => { const x = e.querySelector(sel); if (!x) return null; const r = x.getBoundingClientRect(), cs = getComputedStyle(x);
    return {x:+r.x.toFixed(1), y:+r.y.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1),
      right:+r.right.toFixed(1), bottom:+r.bottom.toFixed(1), display:cs.display, bg:cs.backgroundColor,
      color:cs.color, borderTop:cs.borderTopWidth+' '+cs.borderTopStyle+' '+cs.borderTopColor,
      shadow:cs.boxShadow, text:(x.innerText || '').slice(0, 100)}; };
  const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
  const close = e.querySelector('[data-data-close]'), cr = close?.getBoundingClientRect();
  return {exists:true, hidden:e.hidden, display:cs.display, x:+r.x.toFixed(1), y:+r.y.toFixed(1),
    w:+r.width.toFixed(1), h:+r.height.toFixed(1), right:+r.right.toFixed(1), bottom:+r.bottom.toFixed(1),
    bg:cs.backgroundColor, border:cs.borderTopWidth+' '+cs.borderTopStyle+' '+cs.borderTopColor, shadow:cs.boxShadow,
    hd:R('.datahd'), ttl:R('.datattl'), close:close ? {x:+cr.x.toFixed(1), y:+cr.y.toFixed(1), w:+cr.width.toFixed(1),
      h:+cr.height.toFixed(1), bg:getComputedStyle(close).backgroundColor, color:getComputedStyle(close).color} : null,
    act:R('.dataacts button'), row:R('.drow'), rows:e.querySelectorAll('.drow').length,
    text:(e.innerText || '').slice(0, 260), vw:innerWidth, vh:innerHeight, sw:document.documentElement.scrollWidth};
}"""


def enter_classic(pg, base, seed=11, open_shop=False):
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
    if open_shop:
        b = pg.locator("[data-openpill]")
        if b.count() and not b.is_disabled():
            b.click()
            pg.wait_for_timeout(900)


def hook_page(pg, page_errors, console_errors, bad_non_api, api_rows, reqs):
    pg.on("pageerror", lambda e: page_errors.append(str(e)[:500]))

    def on_console(m):
        if m.type == "error":
            loc = str((m.location or {}).get("url") or "")
            console_errors.append({"text": m.text[:320], "url": loc[:260]})

    def on_response(r):
        url = r.url
        if API_MARK in url:
            api_rows.append({"status": r.status, "url": url[:260]})
        elif r.status >= 400:
            bad_non_api.append({"status": r.status, "url": url[:260]})

    pg.on("console", on_console)
    pg.on("response", on_response)
    pg.on("request", lambda r: reqs.append(r.url))


DAY_STATE = """() => {
  const s = window.__laoyou.state;
  s.phase = 'closing';
  s.dayReport = {month:3, day:12, served:41, lost:11, revenue:410, satSum:41*78, satCount:41, avgSat:78, lostQueue:6, lostPrice:3, lostWait:2, cash:30000};
  s.flow.lostQueue=6; s.flow.lostPrice=3; s.flow.lostWait=2; s.gradeLevel=1; s.cash=30000;
  window.__laoyou.refresh();
}"""

AFTER_DAY = """() => { const r=document.querySelector('.dayreport'); const s=window.__laoyou?.state;
  return {reportVisible: !!r && !r.hidden && getComputedStyle(r).display !== 'none', phase:s?.phase || '', day:s?.day || 0}; }"""


def main() -> int:
    rec = {"started_at": datetime.datetime.now().isoformat(timespec="seconds")}
    rec["deployed"] = check_online_bytes()
    page_errors, console_errors, bad_non_api, api_rows, reqs = [], [], [], [], []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        rec["browser"] = "Chromium " + browser.version

        # 1) 默认 daily 选牌回归
        cd = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, locale="zh-CN")
        dp = cd.new_page()
        hook_page(dp, page_errors, console_errors, bad_non_api, api_rows, reqs)
        dp.goto(BASE_DIR_URL + "?mode=daily&seed=165", wait_until="load", timeout=45000)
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
        dp.screenshot(path=str(OUT / "W0-online-mb100-daily-select.png"))
        cd.close()

        # 2) 桌面 classic 1440×900：root 色板 + 配方内表 + 日结单
        cc = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, locale="zh-CN")
        cp = cc.new_page()
        hook_page(cp, page_errors, console_errors, bad_non_api, api_rows, reqs)
        enter_classic(cp, BASE_DIR_URL)
        root = cp.evaluate(ROOT_SNAP)
        cp.locator('#bottombar [data-tab="recipe"]').click()
        cp.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=15000)
        cp.wait_for_timeout(250)
        recipe = cp.evaluate(RECIPE_SNAP)
        cp.screenshot(path=str(OUT / "W0-online-mb100-desktop-recipe.png"))
        cp.locator("#hud .modal [data-mclose]").click()
        cp.wait_for_selector("#hud .modal .modalbox", state="hidden", timeout=10000)
        # 与离线探针同一状态：开市前的首枚动作是壮锦红；开市后首枚会换成金色「做这一锅」。
        openpill = cp.locator("[data-openpill]")
        if openpill.count() and not openpill.is_disabled():
            openpill.click()
            cp.wait_for_timeout(900)
        cp.evaluate(DAY_STATE)
        cp.wait_for_selector(".dayreport .daybox", state="visible", timeout=15000)
        cp.wait_for_timeout(300)
        day_d = cp.evaluate(DAY_SNAP)
        cp.screenshot(path=str(OUT / "W0-online-mb100-desktop-dayreport.png"))
        cp.locator(".dayreport [data-day-next]").click()
        cp.wait_for_timeout(700)
        after_d = cp.evaluate(AFTER_DAY)
        cc.close()

        # 3) 手机竖屏 390×844：数据面板 + 日结单
        mc = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1, is_mobile=True, has_touch=True, locale="zh-CN")
        mp = mc.new_page()
        hook_page(mp, page_errors, console_errors, bad_non_api, api_rows, reqs)
        enter_classic(mp, BASE_DIR_URL, open_shop=True)
        mroot = mp.evaluate(ROOT_SNAP)
        data_btn = mp.locator("[data-hud-data]")
        data_btn.click()
        mp.wait_for_selector("#datahud", state="visible", timeout=10000)
        mp.wait_for_timeout(250)
        data = mp.evaluate(DATA_SNAP)
        mp.screenshot(path=str(OUT / "W0-online-mb100-mobile-data.png"))
        mp.locator("#datahud [data-data-close]").click()
        mp.wait_for_timeout(350)
        data_closed = mp.evaluate(DATA_SNAP)
        mp.evaluate(DAY_STATE)
        mp.wait_for_selector(".dayreport .daybox", state="visible", timeout=15000)
        mp.wait_for_timeout(300)
        day_m = mp.evaluate(DAY_SNAP)
        mp.screenshot(path=str(OUT / "W0-online-mb100-mobile-dayreport.png"))
        mp.locator(".dayreport [data-day-next]").click()
        mp.wait_for_timeout(700)
        after_m = mp.evaluate(AFTER_DAY)
        mc.close()
        browser.close()

    rec["daily_select"] = daily
    rec["desktop_root"] = root
    rec["desktop_recipe"] = recipe
    rec["desktop_dayreport"] = day_d
    rec["desktop_dayreport_after"] = after_d
    rec["mobile_root"] = mroot
    rec["mobile_data"] = data
    rec["mobile_data_closed"] = data_closed
    rec["mobile_dayreport"] = day_m
    rec["mobile_dayreport_after"] = after_m
    rec["page_errors"] = page_errors
    rec["console_errors_non_api"] = console_errors
    rec["bad_responses_non_api"] = bad_non_api
    rec["api_request_count"] = len(api_rows)
    rec["api_rows"] = api_rows[:40]
    rec["api_non_2xx"] = [x for x in api_rows if not (200 <= x["status"] < 400)]
    rec["requests_total"] = len(reqs)

    checks = {
        "desktop_root_v5_no_inline_old": root.get("skin") == "v5" and root.get("ink") == "#171820"
            and root.get("paper") == "#fbf0cd" and root.get("gold") == "#d7a343" and root.get("ink2") == "#26303c"
            and "--ink:" not in (root.get("styleAttr") or "") and "--gold:" not in (root.get("styleAttr") or ""),
        "desktop_recipe_modal_and_inner_v5": recipe.get("modal") and recipe.get("boxBg") == "rgb(251, 240, 205)" and recipe.get("boxBorder") == "3px"
            and recipe.get("hdBg") == "rgb(38, 48, 60)" and recipe.get("hdColor") == "rgb(244, 228, 188)"
            and recipe.get("panes") == ["recipe"] and "配方研发" in (recipe.get("title") or "")
            and recipe.get("btnBg") == "rgb(191, 58, 57)" and recipe.get("btnColor") == "rgb(255, 248, 230)"
            and recipe.get("btnBorder") == "rgb(23, 24, 32)" and recipe.get("sideBorder") == "rgb(201, 162, 107)",
        "desktop_dayreport_v5": day_d.get("vis") and day_d.get("box") and day_d["box"].get("bg") == "rgb(251, 240, 205)"
            and day_d["box"].get("borderTop") == "3px solid rgb(23, 24, 32)" and "6px 6px 0px 0px" in day_d["box"].get("shadow", "")
            and day_d["hd"].get("bg") == "rgb(38, 48, 60)" and day_d["hd"].get("color") == "rgb(244, 228, 188)"
            and day_d["hd"].get("borderBottom") == "3px solid rgb(215, 163, 67)"
            and day_d["ttl"].get("color") == "rgb(255, 230, 169)" and day_d.get("cells") == 4
            and day_d["cell"].get("bg") == "rgb(255, 248, 230)" and day_d["cell"].get("borderTop") == "2px solid rgb(23, 24, 32)"
            and "2px 2px 0px 0px" in day_d["cell"].get("shadow", "")
            and day_d["foot"].get("bg") == "rgb(251, 240, 205)" and day_d["foot"].get("borderTop") == "3px solid rgb(215, 163, 67)"
            and "今天打烊了" in day_d["box"].get("text", "") and day_d.get("next") and day_d["next"].get("h", 0) >= 44
            and day_d["next"].get("x", -1) >= 0 and day_d["next"].get("bottom", 9999) <= 900,
        "desktop_dayreport_click_closes": not after_d.get("reportVisible") and after_d.get("phase") != "closing",
        "mobile_root_v5_no_inline_old": mroot.get("skin") == "v5" and mroot.get("ink") == "#171820"
            and "--ink:" not in (mroot.get("styleAttr") or ""),
        "mobile_datahud_v5": data.get("exists") and data.get("hidden") is False and data.get("display") != "none"
            and data.get("x", -1) >= 0 and data.get("y", -1) >= 0 and data.get("right", 9999) <= 390 and data.get("bottom", 9999) <= 844
            and data.get("sw", 9999) <= 390 and data.get("bg") == "rgb(251, 240, 205)" and data.get("border") == "3px solid rgb(23, 24, 32)"
            and data["hd"].get("bg") == "rgb(38, 48, 60)" and data["hd"].get("color") == "rgb(244, 228, 188)"
            and data["ttl"].get("color") == "rgb(244, 228, 188)"
            and data["close"] and data["close"].get("w", 0) >= 44 and data["close"].get("h", 0) >= 44
            and data["close"].get("bg") == "rgb(157, 47, 49)"
            and data["act"].get("bg") == "rgb(255, 243, 210)" and data["act"].get("color") == "rgb(23, 24, 32)"
            and data["act"].get("borderTop") == "2px solid rgb(23, 24, 32)" and "2px 2px 0px 0px" in data["act"].get("shadow", "")
            and data.get("rows") == 5 and data["row"].get("color") == "rgb(122, 74, 54)"
            and "今日店铺数据" in data.get("text", "") and "今日客流" in data.get("text", ""),
        "mobile_datahud_close": data_closed.get("hidden") is True or data_closed.get("display") == "none",
        "mobile_dayreport_v5": day_m.get("vis") and day_m.get("box") and day_m["box"].get("x", -1) >= 0 and day_m["box"].get("y", -1) >= 0
            and day_m["box"].get("right", 9999) <= 390 and day_m["box"].get("bottom", 9999) <= 844 and day_m.get("sw", 9999) <= 390
            and day_m["box"].get("bg") == "rgb(251, 240, 205)" and day_m["hd"].get("bg") == "rgb(38, 48, 60)"
            and day_m["hd"].get("borderBottom") == "3px solid rgb(215, 163, 67)"
            and day_m["ttl"].get("color") == "rgb(255, 230, 169)" and day_m.get("cells") == 4
            and day_m["cell"].get("bg") == "rgb(255, 248, 230)" and day_m["cell"].get("borderTop") == "2px solid rgb(23, 24, 32)"
            and day_m["foot"].get("borderTop") == "3px solid rgb(215, 163, 67)"
            and "今天打烊了" in day_m["box"].get("text", "") and day_m.get("next") and day_m["next"].get("h", 0) >= 44,
        "mobile_dayreport_tap_closes": not after_m.get("reportVisible") and after_m.get("phase") != "closing",
    }
    rec["classic_checks"] = {k: ("ok" if v else "bad") for k, v in checks.items()}

    d = rec["deployed"]
    rec["ok"] = bool(
        d["checked"] > 0 and d["same"] == d["checked"] and d["index_names_deployed_js"] and d["index_names_deployed_css"]
        and daily.get("art") == "v5" and daily.get("act") == "cards" and daily.get("select")
        and daily["select"].get("ready") == "1" and not daily["select"].get("issues") and daily.get("cards", 0) >= 1
        and all(checks.values()) and not page_errors and not console_errors and not bad_non_api and not rec["api_non_2xx"]
    )
    rec["finished_at"] = datetime.datetime.now().isoformat(timespec="seconds")
    (OUT / "W0-online-mb100.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {k: rec[k] for k in (
        "ok", "browser", "deployed", "daily_select", "classic_checks", "page_errors",
        "console_errors_non_api", "bad_responses_non_api", "api_request_count", "api_non_2xx", "requests_total",
    )}
    if not rec["ok"]:
        summary["details"] = {
            "desktop_root": root, "desktop_recipe": recipe, "desktop_dayreport": day_d, "desktop_after": after_d,
            "mobile_root": mroot, "mobile_data": data, "mobile_data_closed": data_closed,
            "mobile_dayreport": day_m, "mobile_after": after_m,
        }
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if rec["ok"] else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        import traceback
        traceback.print_exc()
        print("W0_ONLINE_FAIL:", repr(e))
        sys.exit(3)
