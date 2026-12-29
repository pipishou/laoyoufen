# -*- coding: utf-8 -*-
"""MB102′ 探针：classic 深层七页签 V5 配色 + 手机竖屏触控/图例修复 + 横屏守卫。"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "game" / "data" / "evidence" / "mb102-2026-12-29"
TABS = ["recipe", "staff", "shop", "perk", "contest", "collection", "ledger"]


def enter_classic(pg, base, seed=11, open_shop=False):
    pg.goto(f"{base.rstrip('/')}/?mode=classic&seed={seed}", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(650)
    if open_shop:
        b = pg.locator("[data-openpill]")
        if b.count() and not b.is_disabled():
            b.click()
            pg.wait_for_timeout(850)


def open_tab(pg, tab):
    if pg.locator(f'#hud .modal:not([hidden]) .modalhd [data-tab2="{tab}"]').count() == 0:
        pg.locator('#bottombar [data-tab="recipe"]').click()
        pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=10000)
    pg.locator(f'.modalhd [data-tab2="{tab}"]').click()
    pg.wait_for_timeout(350)


PANE_SNAP = """() => {
  const vis = (e) => { const r=e.getBoundingClientRect(), c=getComputedStyle(e);
    return r.width>0 && r.height>0 && c.display!=='none' && c.visibility!=='hidden'; };
  const m = Array.from(document.querySelectorAll('#hud .modal')).find(e => !e.hidden && e.querySelector('.modalbox'));
  if (!m) return {modal:false};
  const box = m.querySelector('.modalbox');
  const pc = getComputedStyle(box);
  const pane = Array.from(m.querySelectorAll('.pane[data-pane]')).find(vis);
  const mb = pane ? pane.closest('.modalbody') : null;
  const heads = pane ? Array.from(pane.querySelectorAll('.sechd')).filter(vis) : [];
  const badHeads = heads.filter(e => { const c=getComputedStyle(e); return c.backgroundColor!=='rgb(38, 48, 60)' || c.color!=='rgb(244, 228, 188)' || c.borderBottom!=='3px solid rgb(215, 163, 67)' || e.getBoundingClientRect().height<24; }).length;
  const badText = pane ? Array.from(pane.querySelectorAll('*')).filter(e => {
      if (!vis(e)) return false;
      const txt=(e.childElementCount===0 ? (e.textContent||'') : '').trim();
      if (!txt) return false;
      const c=getComputedStyle(e).color;
      return ['rgb(201, 162, 107)','rgb(138, 122, 99)','rgb(59, 43, 29)','rgb(36, 28, 20)'].includes(c);
    }).map(e=>({tag:e.tagName,cls:e.className,color:getComputedStyle(e).color,text:(e.textContent||'').trim().slice(0,26)})) : [];
  return {modal:true, title:(m.querySelector('.mtitle')?.innerText||'').trim(),
    box:{bg:pc.backgroundColor,border:pc.borderTopWidth+' '+pc.borderTopStyle+' '+pc.borderTopColor,shadow:pc.boxShadow,w:+box.getBoundingClientRect().width.toFixed(1),h:+box.getBoundingClientRect().height.toFixed(1)},
    pane:pane ? pane.dataset.pane : null,
    paneBox:pane ? (()=>{const r=pane.getBoundingClientRect();return {w:+r.width.toFixed(1),h:+r.height.toFixed(1),sw:pane.scrollWidth,cw:pane.clientWidth,ox:pane.scrollWidth>pane.clientWidth+2};})() : null,
    mb:mb ? {sw:mb.scrollWidth,cw:mb.clientWidth,ox:mb.scrollWidth>mb.clientWidth+1} : null,
    headCount:heads.length,badHeads,badText:badText.slice(0,6),badTextCount:badText.length,
    sw:document.documentElement.scrollWidth,vw:innerWidth};
}"""

DEEP_SNAP = """() => {
  const vis=(e)=>{const r=e.getBoundingClientRect(),c=getComputedStyle(e);return r.width>0&&r.height>0&&c.display!=='none'&&c.visibility!=='hidden';};
  const col = (s, n=1) => Array.from(document.querySelectorAll('#hud .modal .pane ' + s)).filter(vis).slice(0,n).map(e=>{const c=getComputedStyle(e);return {bg:c.backgroundColor,color:c.color,border:c.borderTopWidth+' '+c.borderTopStyle+' '+c.borderTopColor,shadow:c.boxShadow,w:+e.getBoundingClientRect().width.toFixed(1),h:+e.getBoundingClientRect().height.toFixed(1),text:(e.innerText||'').replace(/\\s+/g,' ').trim().slice(0,32)};});
  return {cchip:col('.cchip'), tcard:col('.tcard'), twhat:col('.trow2 .twhat'), tgname:col('.tgname'), beatOff:col('.beatbtn.off'), lmeta:col('.lmeta[style*="color"]'), lsi:col('.lsi'), lrow:col('.lrow')};
}"""

COLL_SNAP = """() => {
  const vis=(e)=>{const r=e.getBoundingClientRect(),c=getComputedStyle(e);return r.width>0&&r.height>0&&c.display!=='none'&&c.visibility!=='hidden';};
  const pane=Array.from(document.querySelectorAll('#hud .modal .pane')).find(vis);
  const mb=pane?.closest('.modalbody'); const mbr=mb?.getBoundingClientRect();
  const rows=pane ? Array.from(pane.querySelectorAll('.trow2')).filter(vis) : [];
  const sums=pane ? Array.from(pane.querySelectorAll('details.mpage > summary')).filter(vis) : [];
  const tw=rows[0]?.querySelector('.twhat');
  return {pane:pane?.dataset.pane, mbRight:mbr?+mbr.right.toFixed(1):null, mbSW:mb?.scrollWidth, mbCW:mb?.clientWidth, mbOx:mb?mb.scrollWidth>mb.clientWidth+1:null,
    rows:rows.length, rowOverflow:rows.filter(r=>{const x=r.getBoundingClientRect();return x.right>mbr.right+1||x.left<mbr.left-1;}).length,
    whatWhiteSpace:tw?getComputedStyle(tw).whiteSpace:null, whatOverflow:tw?getComputedStyle(tw).overflow:null,
    sumCount:sums.length, sumMinH:sums.length?Math.min(...sums.map(e=>e.getBoundingClientRect().height)):0,
    readCount:pane?pane.querySelectorAll('details.mpage[data-read]').length:0};
}"""

SHOP_SNAP = """() => {
  const vis=(e)=>{const r=e.getBoundingClientRect(),c=getComputedStyle(e);return r.width>0&&r.height>0&&c.display!=='none'&&c.visibility!=='hidden';};
  const pane=Array.from(document.querySelectorAll('#hud .modal .pane')).find(vis);
  const b=pane?.querySelector('.lrow > button[data-act="restart"]');
  const meta=b?.closest('.lrow')?.querySelector('.lmeta');
  const r=b?.getBoundingClientRect(), mr=meta?.getBoundingClientRect(), c=b?getComputedStyle(b):null;
  return {btn: b?{x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),fs:+parseFloat(c.fontSize).toFixed(2),color:c.color,bg:c.backgroundColor}:null,
    meta: mr?{x:+mr.x.toFixed(1),right:+mr.right.toFixed(1),cy:+((mr.top+mr.bottom)/2).toFixed(1)}:null,
    btnCy:r?+((r.top+r.bottom)/2).toFixed(1):null,
    rightOfMeta: !!(r&&mr&&r.left>=mr.right-1), sameRow: !!(r&&mr&&Math.abs(((r.top+r.bottom)/2)-((mr.top+mr.bottom)/2))<=2)};
}"""

BTN_SNAP = """() => {
  const vis=(e)=>{const r=e.getBoundingClientRect(),c=getComputedStyle(e);return r.width>0&&r.height>0&&c.display!=='none'&&c.visibility!=='hidden';};
  const pane=Array.from(document.querySelectorAll('#hud .modal .pane')).find(vis);
  const bs=pane?Array.from(pane.querySelectorAll('.lbtns button')).filter(vis):[];
  return {pane:pane?.dataset.pane, count:bs.length, minW:bs.length?Math.min(...bs.map(e=>e.getBoundingClientRect().width)):0, minH:bs.length?Math.min(...bs.map(e=>e.getBoundingClientRect().height)):0};
}"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4266/")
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

        # ---------- 桌面 1440×900：七个深层页签 V5 与旧正文色清零 ----------
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        pg = ctx.new_page()
        hook(pg, "desktop")
        enter_classic(pg, args.url)
        pg.locator('#bottombar [data-tab="recipe"]').click()
        pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=10000)
        pg.wait_for_timeout(350)

        all_panes, deep = [], {}
        for tab in TABS:
            if tab != "recipe":
                pg.locator(f'.modalhd [data-tab2="{tab}"]').click()
                pg.wait_for_timeout(400)
            s = pg.evaluate(PANE_SNAP)
            all_panes.append({"tab": tab, **s})
            deep[tab] = pg.evaluate(DEEP_SNAP)
            if tab == "collection":
                pg.screenshot(path=str(out / "mb102-desktop-collection-1440.png"))
            if tab == "shop":
                pg.screenshot(path=str(out / "mb102-desktop-shop-1440.png"))
        add("d01_seven_deep_tabs_v5_shell_and_headers",
            len(all_panes) == 7 and all(p.get("modal") and p["title"] and p["box"]["bg"] == "rgb(251, 240, 205)"
                and p["box"]["border"] == "3px solid rgb(23, 24, 32)" and "6px 6px 0px 0px" in p["box"]["shadow"]
                and p["headCount"] >= 1 and p["badHeads"] == 0 for p in all_panes),
            {"panes": [{k: p.get(k) for k in ("tab","title","headCount","badHeads","box")} for p in all_panes]})
        add("d02_deep_panes_no_old_sand_as_text",
            all(p.get("badTextCount", 0) == 0 for p in all_panes),
            {"bad": {p["tab"]: p.get("badText") for p in all_panes if p.get("badTextCount")}})
        add("d03_desktop_panes_no_horizontal_overflow",
            all(p.get("paneBox") and p["paneBox"]["ox"] is False and p.get("mb") and p["mb"]["ox"] is False for p in all_panes),
            {"panes": [{k:p.get(k) for k in ("tab","pane","paneBox","mb")} for p in all_panes]})

        coll = deep.get("collection", {})
        contest = deep.get("contest", {})
        recipe = deep.get("recipe", {})
        shop = deep.get("shop", {})
        ledger = deep.get("ledger", {})
        add("d04_deep_palette_targets_collection_contest_shop",
            bool(coll.get("cchip")) and coll["cchip"][0]["bg"] == "rgb(255, 248, 230)" and coll["cchip"][0]["color"] == "rgb(38, 48, 60)"
            and bool(coll.get("tcard")) and coll["tcard"][0]["color"] == "rgb(122, 74, 54)"
            and bool(coll.get("twhat")) and coll["twhat"][0]["color"] == "rgb(38, 48, 60)"
            and bool(contest.get("tgname")) and contest["tgname"][0]["color"] == "rgb(38, 48, 60)"
            and bool(shop.get("lmeta")) and shop["lmeta"][0]["color"] == "rgb(122, 74, 54)"
            and bool(ledger.get("lsi")) and ledger["lsi"][0]["color"] == "rgb(38, 48, 60)",
            {"cchip": coll.get("cchip", [])[:1], "tcard": coll.get("tcard", [])[:1], "twhat": coll.get("twhat", [])[:1],
             "tgname": contest.get("tgname", [])[:1], "lmeta": shop.get("lmeta", [])[:1], "lsi": ledger.get("lsi", [])[:1]})
        add("d05_recipe_beat_off_button_v5",
            bool(recipe.get("beatOff")) and recipe["beatOff"][0]["color"] == "rgb(122, 74, 54)"
            and recipe["beatOff"][0]["bg"] == "rgb(244, 228, 188)",
            {"beatOff": recipe.get("beatOff", [])})
        pg.screenshot(path=str(out / "mb102-desktop-recipe-1440.png"))

        # 注入 pendingReport 验证月报卡（仅内存态，不落盘）
        open_tab(pg, "ledger")
        inj = pg.evaluate("""() => {
          try {
            const s = window.__laoyou && window.__laoyou.state;
            if (!s) return {err:'no state'};
            s.pendingReport = {year:1, rating:'A', revenue:52350, target:180000, customers:1235, avgSat:63.2, bonus:2000, final:false};
            window.__laoyou.refresh();
            return {ok:true};
          } catch(e) { return {err:String(e)}; }
        }""")
        pg.wait_for_timeout(350)
        rep = pg.evaluate("""() => {
          const m = [...document.querySelectorAll('#hud .modal')].find(e=>!e.hidden&&e.querySelector('.modalbox'));
          const r = m?.querySelector('.report'); if (!r) return {exists:false};
          const c=getComputedStyle(r), w=r.querySelector('.widebtn'), wc=w?getComputedStyle(w):null;
          return {exists:true, bg:c.backgroundColor, border:c.borderTopWidth+' '+c.borderTopStyle+' '+c.borderTopColor, shadow:c.boxShadow,
            text:(r.innerText||'').replace(/\\s+/g,' ').trim().slice(0,80), wideBtn: wc?{bg:wc.backgroundColor,color:wc.color,border:wc.borderTopWidth+' '+wc.borderTopStyle+' '+wc.borderTopColor}:null};
        }""")
        add("d06_month_report_card_v5",
            inj.get("ok") and rep.get("exists") and rep.get("bg") == "rgb(255, 248, 230)"
            and rep.get("border") == "3px solid rgb(23, 24, 32)" and "4px 4px 0px 0px" in rep.get("shadow", "")
            and rep.get("wideBtn") and rep["wideBtn"]["bg"] == "rgb(215, 163, 67)",
            {"inject": inj, "report": rep})
        pg.screenshot(path=str(out / "mb102-desktop-ledger-report-1440.png"))
        ctx.close()

        # ---------- 手机竖屏 390×844 ----------
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1,
                                  is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        hook(pg, "portrait-390")
        enter_classic(pg, args.url, open_shop=True)
        pbase = pg.evaluate("""() => {
          const cs=(e)=>{const c=getComputedStyle(e), r=e.getBoundingClientRect(); return {bg:c.backgroundColor,color:c.color,border:c.borderTopWidth+' '+c.borderTopStyle+' '+c.borderTopColor,w:+r.width.toFixed(1),h:+r.height.toFixed(1)};};
          const steps=[...document.querySelectorAll('#hud > #cook .cookstage .cstep')].map(cs);
          const chips=[...document.querySelectorAll('#hud > #tray .chips .chip')].map(cs);
          const pill=document.querySelector('#topbar button.pill.live');
          const st=document.querySelector('#stage').getBoundingClientRect();
          const scale=parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--stage-scale'))||1;
          return {skin:document.documentElement.dataset.classicSkin, stage:{w:+st.width.toFixed(1),h:+st.height.toFixed(1)}, scale,
            steps, chips, pill:pill?cs(pill):null, docSW:document.documentElement.scrollWidth, vw:innerWidth};
        }""")
        allowed_steps = {"rgb(255, 243, 210)", "rgb(232, 178, 76)", "rgb(61, 125, 80)"}
        add("p01_portrait_v5_steps_chips_live_readable",
            pbase.get("skin") == "v5" and abs(pbase["stage"]["w"] - 390) <= 1.5 and abs(pbase["stage"]["h"] - 844) <= 2.5
            and pbase["docSW"] <= 390 and len(pbase["steps"]) >= 4 and all(s["bg"] in allowed_steps for s in pbase["steps"])
            and any(s["bg"] == "rgb(232, 178, 76)" for s in pbase["steps"])
            and len(pbase["chips"]) >= 10 and all(c["bg"] == "rgb(255, 243, 210)" and c["color"] == "rgb(23, 24, 32)" and c["h"] >= 43.5 for c in pbase["chips"])
            and pbase["pill"] and pbase["pill"]["color"] == "rgb(255, 253, 242)",
            {"base": {k:v for k,v in pbase.items() if k not in ("steps","chips")}, "stepBgs": [s["bg"] for s in pbase["steps"]], "chipCount": len(pbase["chips"])})
        pg.screenshot(path=str(out / "mb102-portrait-390.png"))

        pg.locator('#bottombar [data-tab="recipe"]').click()
        pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=10000)
        pg.wait_for_timeout(400)
        tabs = pg.evaluate("""() => {
          const scale=parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--stage-scale'))||1;
          const m=[...document.querySelectorAll('#hud .modal')].find(e=>!e.hidden&&e.querySelector('.modalbox'));
          const tb=m.querySelector('.mtabs').getBoundingClientRect();
          return {scale, tabs:[...m.querySelectorAll('.mtabs button')].map(b=>{const r=b.getBoundingClientRect(), c=getComputedStyle(b);
            return {txt:b.innerText.trim(), x:+r.x.toFixed(1), right:+r.right.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1), fs:+parseFloat(c.fontSize).toFixed(2)};}), rightEdge:+tb.right.toFixed(1), sw:m.querySelector('.mtabs').scrollWidth, cw:m.querySelector('.mtabs').clientWidth};
        }""")
        tab_ok = len(tabs["tabs"]) == 7 and tabs["sw"] <= tabs["cw"] + 1 and all(
            t["w"] >= 44 and t["h"] >= 44 and t["right"] <= tabs["rightEdge"] + 1 and t["fs"] * tabs["scale"] >= 13.9
            for t in tabs["tabs"])
        clicked = []
        for tab in TABS:
            pg.locator(f'.modalhd [data-tab2="{tab}"]').click()
            pg.wait_for_timeout(180)
            clicked.append(pg.evaluate("""() => { const p=[...document.querySelectorAll('#hud .modal .pane')].find(e=>!e.hidden&&e.getBoundingClientRect().height>0); return p?p.dataset.pane:null; }"""))
        add("p02_portrait_seven_tabs_fit_44px_14px_and_click",
            tab_ok and clicked == TABS, {"tabs": tabs, "clicked": clicked})
        pg.screenshot(path=str(out / "mb102-portrait-tabs-390.png"))

        # 图鉴四维/手册
        pg.locator('.modalhd [data-tab2="collection"]').click()
        pg.wait_for_timeout(400)
        coll = pg.evaluate(COLL_SNAP)
        pg.screenshot(path=str(out / "mb102-portrait-collection-390.png"))
        add("p03_collection_legend_wraps_no_cutoff",
            coll.get("pane") == "collection" and coll.get("mbOx") is False and coll.get("rowOverflow") == 0
            and coll.get("rows", 0) >= 4 and coll.get("whatWhiteSpace") == "normal" and coll.get("whatOverflow") == "visible",
            coll)
        sum_before = coll.get("readCount", 0)
        pg.locator('details.mpage > summary').first.click()
        pg.wait_for_timeout(450)
        coll2 = pg.evaluate(COLL_SNAP)
        add("p04_manuals_all_44px_and_click_marks_read",
            coll.get("sumCount", 0) >= 1 and coll.get("sumMinH", 0) >= 44 and coll2.get("readCount", 0) > sum_before,
            {"sumCount": coll.get("sumCount"), "sumMinH": coll.get("sumMinH"), "readBefore": sum_before, "readAfter": coll2.get("readCount")})
        pg.screenshot(path=str(out / "mb102-portrait-manuals-390.png"))

        # 店铺换一局
        pg.locator('.modalhd [data-tab2="shop"]').click()
        pg.wait_for_timeout(450)
        pg.locator('button[data-act="restart"]').scroll_into_view_if_needed()
        pg.wait_for_timeout(200)
        shop = pg.evaluate(SHOP_SNAP)
        pg.screenshot(path=str(out / "mb102-portrait-shop-restart-390.png"))
        add("p05_restart_button_44px_right_of_meta_same_row",
            shop.get("btn") and shop["btn"]["w"] >= 44 and shop["btn"]["h"] >= 44 and shop["btn"]["fs"] >= 15
            and shop.get("rightOfMeta") and shop.get("sameRow"),
            shop)

        # 员工/比赛小按钮
        btns = {}
        for tab in ("staff", "contest"):
            pg.locator(f'.modalhd [data-tab2="{tab}"]').click()
            pg.wait_for_timeout(350)
            btns[tab] = pg.evaluate(BTN_SNAP)
        add("p06_staff_contest_lbtns_44px",
            all(v["count"] >= 3 and v["minW"] >= 44 and v["minH"] >= 43.5 for v in btns.values()), btns)
        ctx.close()

        # ---------- daily 390×844 不命中 classic 皮肤 ----------
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1,
                                  is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        hook(pg, "daily-390")
        pg.goto(f"{args.url.rstrip('/')}/?mode=daily&seed=11", wait_until="load", timeout=30000)
        pg.wait_for_selector("#stage", timeout=15000)
        pg.wait_for_timeout(1200)
        d = pg.evaluate("""() => ({skin:document.documentElement.getAttribute('data-classic-skin'), entry:!!document.querySelector('.sitecard, [data-site], .daily-shell'), cstep:document.querySelectorAll('.cstep').length, modalPane:document.querySelectorAll('#hud .modal .pane').length, bodyText:(document.body.innerText||'').slice(0,40)})""")
        add("p07_daily_not_hit_by_classic_deep_or_portrait",
            d["skin"] is None and d["entry"] and d["cstep"] == 0 and d["modalPane"] == 0, d)
        ctx.close()

        # ---------- 横屏 844×390 守卫 ----------
        ctx = browser.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1,
                                  is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        hook(pg, "landscape-844")
        enter_classic(pg, args.url, open_shop=True)
        LIGHT = """() => {
          const st=document.querySelector('#stage').getBoundingClientRect();
          return {skin:document.documentElement.dataset.classicSkin, stage:{x:+st.x.toFixed(1),y:+st.y.toFixed(1),w:+st.width.toFixed(1),h:+st.height.toFixed(1)},
            portraitMQ:matchMedia('(orientation: portrait) and (max-width: 640px)').matches,
            dock:document.querySelector('#phone-dock')?.dataset.mode || null,
            left:getComputedStyle(document.querySelector('#left')).display,
            docSW:document.documentElement.scrollWidth};
        }"""
        land = pg.evaluate(LIGHT)
        if pg.evaluate("()=>document.body.classList.contains('dock-collapsed')"):
            pg.locator("#phone-dock [data-dock-toggle]").click()
            pg.wait_for_timeout(250)
        pg.locator('#phone-dock [data-tab="recipe"]').click()
        pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=10000)
        pg.wait_for_timeout(350)
        pg.locator('.modalhd [data-tab2="perk"]').click()
        pg.wait_for_timeout(350)
        lmodal = pg.evaluate(PANE_SNAP)
        perks = pg.evaluate("""() => {
          const vis=(e)=>{const r=e.getBoundingClientRect(),c=getComputedStyle(e);return r.width>0&&r.height>0&&c.display!=='none';};
          const pane=Array.from(document.querySelectorAll('#hud .modal .pane')).find(vis);
          const g=pane?.querySelector('.ptree'); const cs=[...pane.querySelectorAll('.ptree .pc')];
          return {count:cs.length, cols:g?getComputedStyle(g).gridTemplateColumns.split(' ').filter(Boolean).length:0, pw:pane?.querySelector('.modalbox')?.getBoundingClientRect().width||0,
            ox:g?g.scrollWidth>g.clientWidth+1:true, modalRight:g?+pane.closest('.modalbox').getBoundingClientRect().right.toFixed(1):0};
        }""")
        pg.screenshot(path=str(out / "mb102-landscape-perk-844x390.png"))
        add("p08_landscape_guard_stage_unchanged_and_perk_4col_fit",
            land["skin"] == "v5" and abs(land["stage"]["w"] - 844) <= 1.5 and abs(land["stage"]["h"] - 390) <= 1.5
            and land["portraitMQ"] is False and land["dock"] == "strip" and land["left"] != "none" and land["docSW"] <= 844
            and lmodal.get("modal") and lmodal["title"] and lmodal["mb"] and lmodal["mb"]["ox"] is False
            and perks["count"] >= 12 and perks["cols"] == 4 and perks["ox"] is False and perks["modalRight"] <= 844,
            {"land": land, "modal": {k:lmodal.get(k) for k in ("modal","title","box","pane","mb")}, "perks": perks})
        ctx.close()
        browser.close()

    add("z_no_page_or_console_errors", not errors, {"errors": errors})
    ok = all(c["ok"] for c in checks) and not errors
    result = {"ok": ok, "url": args.url, "checks": checks, "errors": errors}
    (out / "mb102-probe.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"RESULT ok={ok} checks={sum(1 for c in checks if c['ok'])}/{len(checks)} errors={len(errors)}")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
