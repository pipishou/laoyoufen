# -*- coding: utf-8 -*-
"""MB99′ 探针：classic 手机横屏账页、字号/触控，以及七页签次级页的 V5 账册壳。"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "game" / "data" / "evidence" / "mb99-2026-12-29"


def enter_classic(pg, base, seed=11):
    pg.goto(f"{base.rstrip('/')}/?mode=classic&seed={seed}", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(700)


MOBILE_SNAP = """() => {
  const R=(s)=>{const e=document.querySelector(s); if(!e) return null; const r=e.getBoundingClientRect(), cs=getComputedStyle(e); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),right:+r.right.toFixed(1),bottom:+r.bottom.toFixed(1),disp:cs.display,vis:cs.visibility,fs:cs.fontSize,pe:cs.pointerEvents,z:cs.zIndex};};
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
    openpill:(()=>{const e=document.querySelector('[data-openpill]');if(!e)return null;const r=e.getBoundingClientRect();return {text:e.innerText.slice(0,30),w:+r.width.toFixed(1),h:+r.height.toFixed(1),vis:getComputedStyle(e).visibility}})(),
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
  return {modal:true,cls:m.className,box:R(box),boxBg:getComputedStyle(box).backgroundColor,boxBorder:getComputedStyle(box).borderTopWidth,boxBorderColor:getComputedStyle(box).borderTopColor,boxShadow:getComputedStyle(box).boxShadow,
    hd:R(hd),hdBg:getComputedStyle(hd).backgroundColor,title:title?.innerText||'',titleColor:title?getComputedStyle(title).color:'',tabs,panes,bodyScroll:box.querySelector('.modalbody')?{sh:box.querySelector('.modalbody').scrollHeight,ch:box.querySelector('.modalbody').clientHeight}:null,
    close:close?{w:+cr.width.toFixed(1),h:+cr.height.toFixed(1),bg:getComputedStyle(close).backgroundColor,color:getComputedStyle(close).color}:null,
    dock: dock ? {display:getComputedStyle(dock).display,collapsed:document.body.classList.contains('dock-collapsed')} : null,
    stage:R(document.getElementById('stage')),vw:innerWidth,vh:innerHeight,sw:document.documentElement.scrollWidth};
}"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4262/")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    checks, errors = [], []

    def add(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})
        print(("PASS " if ok else "FAIL ") + cid, json.dumps(detail, ensure_ascii=False))

    def hook(page, tag):
        page.on("pageerror", lambda e, t=tag: errors.append(f"{t} pageerror: {e}"))
        page.on("console", lambda m, t=tag: errors.append(f"{t} console.error: {m.text}")
                 if m.type == "error" and "/laoyou-api/" not in ((m.location or {}).get("url") or "") else None)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)

        # ---------- 桌面 classic：七页签次级页共用 V5 账册壳 ----------
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        pg = ctx.new_page()
        hook(pg, "desktop")
        enter_classic(pg, args.url)
        pg.locator('#bottombar [data-tab="recipe"]').click()
        pg.wait_for_timeout(500)
        d = pg.evaluate(MODAL_SNAP)
        add("d01_desktop_recipe_modal_skinned", d.get("modal") and d["boxBg"] == "rgb(251, 240, 205)" and d["boxBorder"] == "3px"
            and d["hdBg"] == "rgb(38, 48, 60)" and d["titleColor"] == "rgb(255, 230, 169)" and "配方研发" in d["title"]
            and len(d["tabs"]) == 7 and d["box"]["h"] <= 900, d)
        pg.screenshot(path=str(out / "mb99-desktop-recipe-1440.png"))
        active_ok, seen = True, []
        for tab in ["staff", "shop", "perk", "contest", "collection", "ledger", "recipe"]:
            pg.locator(f'#hud .modal [data-tab2="{tab}"]').click()
            pg.wait_for_timeout(160)
            mm = pg.evaluate(MODAL_SNAP)
            seen.append(mm.get("panes"))
            active_ok = active_ok and (tab in (mm.get("panes") or [])) and any(t["tab"] == tab and t["on"] for t in mm.get("tabs", []))
        add("d02_seven_tabs_each_switch_real_pane", active_ok and seen[0] == ["staff"] and seen[5] == ["ledger"], seen)
        mm = pg.evaluate(MODAL_SNAP)
        radio = pg.locator('#hud .modal .pane[data-pane="recipe"] input[type="range"]').count()
        add("d03_recipe_internal_form_untouched", len(mm.get("panes", [])) == 1 and mm["panes"][0] == "recipe" and radio > 0,
            {"pane": mm.get("panes"), "sliders": radio, "box": mm.get("box")})
        pg.locator('#hud .modal [data-mclose]').click()
        pg.wait_for_timeout(200)
        add("d04_desktop_modal_closes", not pg.evaluate(MODAL_SNAP).get("modal"), {})
        pg.locator('[data-prefs]').click()
        pg.wait_for_timeout(300)
        prefs = pg.evaluate("""() => {const w=document.querySelector('.prefmodal');const b=w?.querySelector('.prefbox');if(!b)return null;const cs=getComputedStyle(b);return {vis:!!w&&!w.hidden, bg:cs.backgroundColor, border:cs.borderTopWidth, color:cs.borderTopColor, title: w.querySelector('.prefhd')?.innerText||''};}""")
        add("d05_settings_uses_v5_paper_card", prefs and prefs["vis"] and prefs["bg"] == "rgb(251, 240, 205)" and prefs["border"] == "3px" and "设置" in prefs["title"], prefs)
        pg.locator("[data-prefs-close]").click()
        ctx.close()

        # ---------- 手机横屏 844×390 ----------
        ctx = browser.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1, is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        hook(pg, "mobile-844")
        enter_classic(pg, args.url)
        s = pg.evaluate(MOBILE_SNAP)
        add("m01_mobile_stage_fills_viewport", s["skin"] == "v5" and s["bgReady"] == "1" and not s["bgIssues"]
            and s["stage"]["w"] == 844 and s["stage"]["h"] == 390 and s["sw"] <= 844 and s["topbar"]["w"] == 844
            and s["game"]["w"] == 446.7 and abs(s["game"]["x"] - 198.7) <= 1.5, s)
        add("m02_four_panels_are_real_side_pages", s["left"] and s["float"] and s["cook"] and s["right"]
            and all(p["disp"] in ("block", "flex") and p["vis"] == "visible" and p["w"] >= 180 and p["pe"] == "auto" for p in [s["left"], s["float"], s["cook"], s["right"]])
            and s["left"]["x"] <= 10 and s["float"]["right"] >= 834 and s["left"]["right"] <= s["float"]["x"]
            and s["cook"]["y"] >= s["left"]["bottom"] - 1 and s["right"]["y"] >= s["float"]["bottom"] - 1
            and s["cook"]["bottom"] <= 335 and s["right"]["bottom"] <= 335
            and "本 月 热 潮" in s["leftText"] and "味道" in s["floatText"] and "现 炒 现 煮" in s["cookText"]
            and "候 餐 顾 客" in s["rightText"], {k: s[k] for k in ["left", "float", "cook", "right", "eff"]})
        add("m03_mobile_text_has_readable_floor", all(v is not None and v >= 13 for v in s["eff"].values()) and s["eff"]["leftTitle"] >= 13.4, s["eff"])
        add("m04_default_dock_collapsed_44_toggle", s["dock"]["mode"] == "strip" and s["collapsed"] and s["dock"]["rect"]["h"] <= 56
            and s["toggle"]["w"] >= 44 and s["toggle"]["h"] >= 44 and s["toggle"]["aria"] == "false", {"dock": s["dock"], "toggle": s["toggle"]})
        pg.screenshot(path=str(out / "mb99-classic-mobile-844.png"))
        pg.locator("[data-dock-toggle]").click()
        pg.wait_for_timeout(300)
        e = pg.evaluate(MOBILE_SNAP)
        add("m05_expanded_dock_keeps_stage_full", not e["collapsed"] and e["stage"]["w"] == 844 and e["stage"]["h"] == 390
            and e["openpill"] and e["openpill"]["h"] >= 44 and len([t for t in e["dockTabs"] if t["w"] >= 44 and t["h"] >= 44]) == 6
            and all(t["w"] >= 44 and t["h"] >= 44 for t in e["dockTabs"]), {"dock": e["dock"], "openpill": e["openpill"], "tabs": e["dockTabs"]})
        pg.locator("#phone-dock [data-openpill]").click()
        pg.wait_for_timeout(900)
        op = pg.evaluate(MOBILE_SNAP)["openpill"]
        op2 = pg.locator("#phone-dock [data-openpill]").inner_text()
        add("m06_real_tap_starts_the_day", "营业中" in op2, {"pill": op2[:40], "openpill": op})
        pg.locator('#phone-dock [data-tab="recipe"]').click()
        pg.wait_for_timeout(500)
        m = pg.evaluate(MODAL_SNAP)
        add("m07_mobile_modal_skinned_and_dock_tucked", m.get("modal") and m["boxBg"] == "rgb(251, 240, 205)" and m["hdBg"] == "rgb(38, 48, 60)"
            and len(m["tabs"]) == 7 and m["box"]["w"] >= 650 and m["box"]["right"] <= 844 and m["box"]["bottom"] <= 390
            and all(t["w"] >= 44 and t["h"] >= 44 for t in m["tabs"]) and m["close"] and m["close"]["h"] >= 44
            and (m["dock"] is None or m["dock"]["display"] == "none"), m)
        add("m08_mobile_modal_text_fits_above_bottom", m["bodyScroll"] and m["bodyScroll"]["ch"] >= 100 and m["box"]["h"] >= 340,
            {"box": m["box"], "bodyScroll": m["bodyScroll"]})
        pg.screenshot(path=str(out / "mb99-classic-modal-844.png"))
        pg.locator('#hud .modal [data-tab2="staff"]').click()
        pg.wait_for_timeout(220)
        m2 = pg.evaluate(MODAL_SNAP)
        add("m09_mobile_modal_tab_switches", m2.get("panes") == ["staff"], {"panes": m2.get("panes"), "tabs": [t["tab"] for t in m2.get("tabs", []) if t["on"]]})
        pg.locator('#hud .modal [data-mclose]').click()
        pg.wait_for_timeout(250)
        back = pg.evaluate(MOBILE_SNAP)
        add("m10_closing_modal_restores_dock", back["dock"] and back["dock"]["disp"] != "none" and back["dock"]["mode"] == "strip"
            and back["collapsed"] and back["stage"]["w"] == 844 and back["stage"]["h"] == 390 and not back["modals"], {"dock": back["dock"], "collapsed": back["collapsed"]})
        ctx.close()

        # ---------- 手机横屏 667×375（这一档也常见） ----------
        ctx = browser.new_context(viewport={"width": 667, "height": 375}, device_scale_factor=1, is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        hook(pg, "mobile-667")
        enter_classic(pg, args.url)
        q = pg.evaluate(MOBILE_SNAP)
        add("m11_667_stage_full_and_panels_usable", q["stage"]["w"] == 667 and q["stage"]["h"] == 375 and q["sw"] <= 667
            and all(p and p["w"] >= 170 and p["disp"] in ("block", "flex") for p in [q["left"], q["float"], q["cook"], q["right"]])
            and q["left"]["right"] <= q["float"]["x"] and q["cook"]["right"] <= q["float"]["x"]
            and q["cook"]["bottom"] <= 320 and q["right"]["bottom"] <= 320 and q["collapsed"]
            and all(v is not None and v >= 13 for v in q["eff"].values()), q)
        pg.screenshot(path=str(out / "mb99-classic-mobile-667x375.png"))
        pg.locator("[data-dock-toggle]").click()
        pg.wait_for_timeout(250)
        q2 = pg.evaluate(MOBILE_SNAP)
        add("m12_667_dock_expands_without_rescaling_stage", not q2["collapsed"] and q2["stage"]["w"] == 667 and q2["stage"]["h"] == 375
            and all(t["w"] >= 44 and t["h"] >= 44 for t in q2["dockTabs"]), {"tabs": q2["dockTabs"], "stage": q2["stage"]})
        ctx.close()
        browser.close()

    ok = all(c["ok"] for c in checks) and not errors
    result = {"ok": ok, "url": args.url, "checks": checks, "errors": errors}
    (out / "mb99-probe.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"RESULT ok={ok} checks={sum(1 for c in checks if c['ok'])}/{len(checks)} errors={len(errors)}")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
