# -*- coding: utf-8 -*-
"""MB99 online check: deployed bytes == local dist; fresh Chromium confirms
default daily V5 select still works, desktop classic modal shell + settings,
and 844x390 touch classic fills the viewport with readable side pages, a
44px dock, real start-day tap, and skinned modal that yields the full screen.
No mocks/force.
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
# 默认跑线上；本地预演可用 MB99_BASE=http://localhost:4262/ 覆盖（结果文件会被随后线上运行覆盖）。
BASE_DIR_URL = os.environ.get("MB99_BASE", "http://8.134.86.249/laoyoufen/")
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
            BASE_DIR_URL + rel + "?mb99check=" + stamp,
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

MOBILE_SNAP = """() => {
  const R=(s)=>{const e=document.querySelector(s); if(!e) return null; const r=e.getBoundingClientRect(), cs=getComputedStyle(e); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),right:+r.right.toFixed(1),bottom:+r.bottom.toFixed(1),disp:cs.display,vis:cs.visibility,fs:cs.fontSize,pe:cs.pointerEvents};};
  const eff=(s)=>{const e=document.querySelector(s); if(!e) return null; const r=e.getBoundingClientRect(); const k=r.width/Math.max(1,e.offsetWidth); return +(parseFloat(getComputedStyle(e).fontSize)*k).toFixed(2);};
  const d=document.documentElement; const dock=document.getElementById('phone-dock');
  const cv=document.querySelector('.classic-v5-bg');
  return {vw:innerWidth,vh:innerHeight,sw:d.scrollWidth,sh:d.scrollHeight,skin:d.dataset.classicSkin||'',
    stage:R('#stage'),game:R('#game'),bg:R('.classic-v5-bg'),bgReady:cv?.dataset.v5Ready||'',bgIssues:cv?.dataset.v5Issues||'',
    topbar:R('#topbar'),left:R('#left'),float:R('#float'),cook:R('#cook'),right:R('#right'),tray:R('#tray'),bottombar:R('#bottombar'),
    leftText:document.querySelector('#left')?.innerText||'',floatText:document.querySelector('#float')?.innerText||'',
    cookText:document.querySelector('#cook')?.innerText||'',rightText:document.querySelector('#right')?.innerText||'',
    eff:{leftTitle:eff('#left .ttl'),floatTitle:eff('#float .t1'),cookTitle:eff('#cook .cookttl'),rightTitle:eff('#right .ttl')},
    dock:dock?{mode:dock.dataset.mode||'',rect:(()=>{const r=dock.getBoundingClientRect();return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1)}})(),disp:getComputedStyle(dock).display}:null,
    hasDock:document.body.classList.contains('has-dock'),collapsed:document.body.classList.contains('dock-collapsed'),
    toggle:(()=>{const e=document.querySelector('[data-dock-toggle]');if(!e)return null;const r=e.getBoundingClientRect();return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),aria:e.getAttribute('aria-expanded')}})(),
    openpill:(()=>{const e=document.querySelector('[data-openpill]');if(!e)return null;const r=e.getBoundingClientRect();return {text:e.innerText.slice(0,40),w:+r.width.toFixed(1),h:+r.height.toFixed(1),vis:getComputedStyle(e).visibility}})(),
    dockTabs:Array.from(document.querySelectorAll('#phone-dock [data-tab]')).map(e=>{const r=e.getBoundingClientRect();return {tab:e.dataset.tab,w:+r.width.toFixed(1),h:+r.height.toFixed(1)}}),
    modals:Array.from(document.querySelectorAll('#hud .modal')).filter(e=>!e.hidden && getComputedStyle(e).display!=='none').map(e=>e.className)};
}"""

MODAL_SNAP = """() => {
  const vis=(e)=>!!e && !e.hidden && getComputedStyle(e).display!=='none' && getComputedStyle(e).visibility!=='hidden';
  const R=(e)=>{if(!e)return null;const r=e.getBoundingClientRect(),cs=getComputedStyle(e);return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),right:+r.right.toFixed(1),bottom:+r.bottom.toFixed(1),display:cs.display};};
  const m=Array.from(document.querySelectorAll('#hud .modal')).find(e=>vis(e) && e.querySelector('.modalbox'));
  if(!m) return {modal:false};
  const box=m.querySelector('.modalbox'), hd=m.querySelector('.modalhd'), title=m.querySelector('.mtitle');
  const tabs=Array.from(m.querySelectorAll('[data-tab2]')).map(e=>{const r=e.getBoundingClientRect(),cs=getComputedStyle(e);return {tab:e.dataset.tab2,text:e.innerText.trim(),on:e.classList.contains('on'),w:+r.width.toFixed(1),h:+r.height.toFixed(1),bg:cs.backgroundColor,color:cs.color};});
  const panes=Array.from(m.querySelectorAll('.pane[data-pane]')).filter(e=>getComputedStyle(e).display!=='none').map(e=>e.dataset.pane);
  const close=m.querySelector('[data-mclose]'); const cr=close?.getBoundingClientRect();
  const dock=document.getElementById('phone-dock');
  return {modal:true,cls:m.className,box:R(box),boxBg:getComputedStyle(box).backgroundColor,boxBorder:getComputedStyle(box).borderTopWidth,boxShadow:getComputedStyle(box).boxShadow,
    hd:R(hd),hdBg:getComputedStyle(hd).backgroundColor,title:title?.innerText||'',titleColor:title?getComputedStyle(title).color:'',tabs,panes,
    bodyScroll:box.querySelector('.modalbody')?{sh:box.querySelector('.modalbody').scrollHeight,ch:box.querySelector('.modalbody').clientHeight}:null,
    close:close?{w:+cr.width.toFixed(1),h:+cr.height.toFixed(1),bg:getComputedStyle(close).backgroundColor,color:getComputedStyle(close).color}:null,
    dock: dock ? {display:getComputedStyle(dock).display,collapsed:document.body.classList.contains('dock-collapsed')} : null,
    stage:R(document.getElementById('stage')),vw:innerWidth,vh:innerHeight,sw:document.documentElement.scrollWidth};
}"""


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


def main() -> int:
    rec = {"started_at": datetime.datetime.now().isoformat(timespec="seconds")}
    rec["deployed"] = check_online_bytes()
    page_errors, console_errors, bad_non_api, api_rows, reqs = [], [], [], [], []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        rec["browser"] = "Chromium " + browser.version

        # 1) 默认 daily 选牌回归（V5 仍就绪）
        cd = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, locale="zh-CN")
        pg = cd.new_page()
        hook_page(pg, page_errors, console_errors, bad_non_api, api_rows, reqs)
        pg.goto(BASE_DIR_URL + "?mode=daily&seed=165", wait_until="load", timeout=45000)
        pg.wait_for_selector(".sitecard", timeout=30000)
        pg.locator('[data-site="alley"]').click()
        pg.wait_for_selector("[data-chips] .chip", timeout=8000)
        pg.locator("[data-chips] .chip").first.click()
        pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
        pg.locator("[data-open]").click()
        pg.wait_for_selector('[data-act="flow-to-cards"]', timeout=20000)
        pg.locator('[data-act="flow-to-cards"]').click()
        pg.wait_for_selector(".v5-card-hot", timeout=10000)
        pg.wait_for_function("()=>document.querySelector('[data-v5-select-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
        pg.wait_for_timeout(300)
        s = pg.evaluate(SELECT_SNAP)
        pg.screenshot(path=str(OUT / "W0-online-mb99-daily-select.png"))
        rec["daily_select"] = s
        cd.close()

        # 2) 桌面 classic 1440×900：七页签弹窗壳 + 设置卡纸
        cc = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, locale="zh-CN")
        cp = cc.new_page()
        hook_page(cp, page_errors, console_errors, bad_non_api, api_rows, reqs)
        enter_classic(cp, BASE_DIR_URL)
        openpill = cp.locator("[data-openpill]")
        if openpill.count() and not openpill.is_disabled():
            openpill.click()
            cp.wait_for_timeout(900)
        cp.locator('#bottombar [data-tab="recipe"]').click()
        # 线上首跑（online-check-fail1.log）：点下页签后 500ms 快照仍是 modal:false，
        # 但随后 Playwright 自动等待到弹窗出现并真点关闭成功——是等待不足，不是弹窗没开。
        # 改为等真实 .modalbox 可见再取快照，断言一字不放宽。
        cp.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=15000)
        cp.wait_for_timeout(200)
        dm = cp.evaluate(MODAL_SNAP)
        cp.screenshot(path=str(OUT / "W0-online-mb99-desktop-modal.png"))
        cp.locator('#hud .modal [data-mclose]').click()
        cp.wait_for_selector("#hud .modal .modalbox", state="hidden", timeout=10000)
        dm_closed = cp.evaluate(MODAL_SNAP)
        cp.locator("[data-prefs]").click()
        cp.wait_for_timeout(300)
        prefs = cp.evaluate("""() => {const w=document.querySelector('.prefmodal');const b=w?.querySelector('.prefbox');if(!b)return null;const cs=getComputedStyle(b);return {vis:!!w&&!w.hidden, bg:cs.backgroundColor, border:cs.borderTopWidth, color:cs.borderTopColor, title: w.querySelector('.prefhd')?.innerText||''};}""")
        cp.locator("[data-prefs-close]").click()
        rec["desktop_modal"] = dm
        rec["desktop_modal_closed"] = not dm_closed.get("modal")
        rec["desktop_prefs"] = prefs
        cc.close()

        # 3) 手机横屏 844×390（真触屏模拟）：满屏三栏 + 44 操作栏 + 弹窗让位
        mc = browser.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1, is_mobile=True, has_touch=True, locale="zh-CN")
        mp = mc.new_page()
        hook_page(mp, page_errors, console_errors, bad_non_api, api_rows, reqs)
        enter_classic(mp, BASE_DIR_URL)
        m0 = mp.evaluate(MOBILE_SNAP)
        mp.locator("[data-dock-toggle]").click()
        mp.wait_for_timeout(300)
        m1 = mp.evaluate(MOBILE_SNAP)
        mp.locator("#phone-dock [data-openpill]").click()
        mp.wait_for_timeout(900)
        m2 = mp.evaluate(MOBILE_SNAP)
        mp.screenshot(path=str(OUT / "W0-online-mb99-classic-mobile.png"))
        mp.locator('#phone-dock [data-tab="recipe"]').click()
        mp.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=15000)
        mp.wait_for_timeout(250)
        m3 = mp.evaluate(MODAL_SNAP)
        mp.locator('#hud .modal [data-tab2="staff"]').click()
        mp.wait_for_function(
            "()=>Array.from(document.querySelectorAll('#hud .modal .pane[data-pane]')).some(e=>e.dataset.pane==='staff' && getComputedStyle(e).display!=='none')",
            timeout=10000,
        )
        m4 = mp.evaluate(MODAL_SNAP)
        mp.screenshot(path=str(OUT / "W0-online-mb99-modal-844.png"))
        mp.locator("#hud .modal [data-mclose]").click()
        mp.wait_for_selector("#hud .modal .modalbox", state="hidden", timeout=10000)
        mp.wait_for_selector("#phone-dock", state="visible", timeout=10000)
        mp.wait_for_timeout(200)
        m5 = mp.evaluate(MOBILE_SNAP)
        mp.screenshot(path=str(OUT / "W0-online-mb99-classic-mobile-restored.png"))
        mc.close()
        browser.close()

    rec["mobile_before"] = m0
    rec["mobile_expanded"] = m1
    rec["mobile_open"] = m2
    rec["mobile_modal"] = m3
    rec["mobile_modal_staff"] = m4
    rec["mobile_restored"] = m5

    rec["page_errors"] = page_errors
    rec["console_errors_non_api"] = console_errors
    rec["bad_responses_non_api"] = bad_non_api
    rec["api_request_count"] = len(api_rows)
    rec["api_rows"] = api_rows[:40]
    rec["api_non_2xx"] = [x for x in api_rows if not (200 <= x["status"] < 400)]
    rec["requests_total"] = len(reqs)

    d = rec["deployed"]
    rec["classic_checks"] = {
        "desktop_modal_shell": "ok" if (dm.get("modal") and dm.get("boxBg") == "rgb(251, 240, 205)" and dm.get("boxBorder") == "3px"
            and dm.get("hdBg") == "rgb(38, 48, 60)" and dm.get("titleColor") == "rgb(255, 230, 169)" and "配方研发" in (dm.get("title") or "")
            and len(dm.get("tabs") or []) == 7 and all(t["w"] >= 44 and t["h"] >= 44 for t in dm["tabs"])
            and dm.get("close") and dm["close"]["h"] >= 44) else "bad",
        "desktop_modal_closed": "ok" if rec["desktop_modal_closed"] else "bad",
        "desktop_prefs": "ok" if (prefs and prefs["vis"] and prefs["bg"] == "rgb(251, 240, 205)" and prefs["border"] == "3px" and "设置" in prefs["title"]) else "bad",
        "mobile_stage_full": "ok" if (m0["skin"] == "v5" and m0["bgReady"] == "1" and not m0["bgIssues"] and m0["stage"]["w"] == 844 and m0["stage"]["h"] == 390
            and m0["sw"] <= 844 and m0["game"] and abs(m0["game"]["w"] - 446.7) <= 1.5 and abs(m0["game"]["x"] - 198.7) <= 1.5) else "bad",
        "mobile_side_pages": "ok" if (m0["left"] and m0["float"] and m0["cook"] and m0["right"]
            and all(p["disp"] in ("block", "flex") and p["vis"] == "visible" and p["w"] >= 180 and p["pe"] == "auto" for p in [m0["left"], m0["float"], m0["cook"], m0["right"]])
            and m0["left"]["x"] <= 10 and m0["float"]["right"] >= 834 and m0["left"]["right"] <= m0["float"]["x"]
            and m0["cook"]["y"] >= m0["left"]["bottom"] - 1 and m0["right"]["y"] >= m0["float"]["bottom"] - 1
            and m0["cook"]["bottom"] <= 335 and m0["right"]["bottom"] <= 335
            and "本 月 热 潮" in m0["leftText"] and "味道" in m0["floatText"] and "现 炒 现 煮" in m0["cookText"] and "候 餐 顾 客" in m0["rightText"]) else "bad",
        "mobile_titles_readable": "ok" if all(v is not None and v >= 13 for v in m0["eff"].values()) and m0["eff"]["leftTitle"] >= 13.4 else "bad",
        "mobile_dock_collapsed_44": "ok" if (m0["dock"] and m0["dock"]["mode"] == "strip" and m0["collapsed"] and m0["dock"]["rect"]["h"] <= 56
            and m0["toggle"] and m0["toggle"]["w"] >= 44 and m0["toggle"]["h"] >= 44) else "bad",
        "mobile_dock_expanded": "ok" if (not m1["collapsed"] and m1["stage"]["w"] == 844 and m1["stage"]["h"] == 390
            and m1["openpill"] and m1["openpill"]["h"] >= 44 and len(m1["dockTabs"]) == 6 and all(t["w"] >= 44 and t["h"] >= 44 for t in m1["dockTabs"])) else "bad",
        "mobile_start_day": "ok" if "营业中" in (m2["openpill"]["text"] if m2["openpill"] else "") else "bad",
        "mobile_modal_shell": "ok" if (m3.get("modal") and m3.get("boxBg") == "rgb(251, 240, 205)" and m3.get("hdBg") == "rgb(38, 48, 60)"
            and len(m3.get("tabs") or []) == 7 and all(t["w"] >= 44 and t["h"] >= 44 for t in m3["tabs"])
            and m3.get("close") and m3["close"]["h"] >= 44 and m3["box"]["w"] >= 650 and m3["box"]["right"] <= 844 and m3["box"]["bottom"] <= 390
            and (m3.get("dock") is None or m3["dock"]["display"] == "none")) else "bad",
        "mobile_modal_tab_switch": "ok" if m4.get("panes") == ["staff"] else "bad",
        "mobile_close_restores": "ok" if (m5["dock"] and m5["dock"]["disp"] != "none" and m5["dock"]["mode"] == "strip"
            and m5["collapsed"] and m5["stage"]["w"] == 844 and m5["stage"]["h"] == 390 and not m5["modals"]) else "bad",
    }
    rec["ok"] = bool(
        d["checked"] > 0 and d["same"] == d["checked"] and d["index_names_deployed_js"] and d["index_names_deployed_css"]
        and s["art"] == "v5" and s["act"] == "cards" and s["select"] and s["select"]["ready"] == "1" and not s["select"]["issues"] and s["cards"] >= 1
        and all(v == "ok" for v in rec["classic_checks"].values())
        and not page_errors and not console_errors and not bad_non_api and not rec["api_non_2xx"]
    )
    rec["finished_at"] = datetime.datetime.now().isoformat(timespec="seconds")
    (OUT / "W0-online-mb99.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {
        k: rec[k] for k in (
            "ok", "browser", "deployed", "daily_select", "classic_checks", "page_errors",
            "console_errors_non_api", "bad_responses_non_api", "api_request_count", "api_non_2xx", "requests_total",
        )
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
