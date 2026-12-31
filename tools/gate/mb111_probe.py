# -*- coding: utf-8 -*-
"""MB111′ 真界面探针：P1432·S0 页签 roving/子页签 ARIA + S3→S4 账本 canvas 双账页热区。

真 Chromium、真构建产物、真键盘与真点击；不改 state。
  d01 桌面页签 roving tabindex：仅激活页签在 Tab 序
  d02 方向键 / Home / End 在 .mtabs 内循环切页（ArrowRight/End/ArrowRight 回绕/ArrowLeft 回绕/Home）
  d03 roving 后 Tab / Shift+Tab 焦点陷阱仍留在弹层内
  d04 配方 4 组 [data-recipe-sub] ↔ [data-rsubpane] 的 id / aria-controls / aria-labelledby 配对
  m01 竖屏 390×844：rsubs 可点 + heat aria-selected / pane 显隐联动 + focus-visible 焦点环
  c01 默认不带 canvasPilot：账本无试点节点，DOM 账本仍有内容
  c02 ?canvasPilot=1 开账本：覆盖层可见对齐 .modalbody、960×600 有绘制、hotspots 可见 2 枚 ≥44px 按钮
  c03 默认视图 month；真点「今日小结」→ view=today、aria-pressed 互换、画布像素改变、仍在账本且弹层未关
  c04 键盘 Tab 到月报摘要 + Enter 切回 month；focus-visible 有金框；画布回到月报
  c05 切配方隐藏、切回账本仍保持 today 且可见；关闭弹层隐藏；重开账本仍可见 today（内存记忆）
  n01 daily 带 canvasPilot=1：无 classic skin、无试点节点、无 classic 面板
  z  页面/非 API 控制台/非 API HTTP 无错
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_URL = "http://localhost:4279/"
DEFAULT_OUT = ROOT / "game" / "data" / "evidence" / "mb111-2026-12-31" / "mb111-probe.json"


def enter_classic(pg, base: str, query: str = "", seed: int = 11) -> None:
    pg.goto(f"{base.rstrip('/')}/?mode=classic&seed={seed}{query}", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(650)


def open_panel(pg) -> None:
    pg.evaluate("""() => { const b=document.querySelector('#bottombar [data-tab="recipe"]'); if(b){ b.focus(); window.__mb111Opener=b; } }""")
    pg.locator('#bottombar [data-tab="recipe"]').click()
    pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=12000)
    pg.wait_for_timeout(250)


TAB_SNAP = """() => {
  const modal=[...document.querySelectorAll('#hud .modal')].find(m=>!m.hidden && m.querySelector('.mtabs'));
  if(!modal) return {found:false};
  const tabs=[...modal.querySelectorAll('.mtabs [data-tab2]')];
  const panes=[...modal.querySelectorAll('.pane[data-pane]')];
  const visiblePanes=panes.filter(p=>!p.hidden && getComputedStyle(p).display!=='none');
  const ae=document.activeElement;
  return {
    found:true,
    tabs:tabs.map(t=>({tab:t.getAttribute('data-tab2'), tabIndex:t.tabIndex, selected:t.getAttribute('aria-selected'), id:t.id, controls:t.getAttribute('aria-controls')})),
    visiblePane:visiblePanes.length===1 ? visiblePanes[0].getAttribute('data-pane') : null,
    visiblePaneCount:visiblePanes.length,
    selected:[...tabs].filter(t=>t.getAttribute('aria-selected')==='true').map(t=>t.getAttribute('data-tab2')),
    active:{tag:ae?.tagName||'', id:ae?.id||'', tab:ae?.getAttribute?.('data-tab2')||null, inModal:!!(ae&&modal.contains(ae))}
  };
}"""

SUB_SNAP = """() => {
  const modal=[...document.querySelectorAll('#hud .modal')].find(m=>!m.hidden && m.querySelector('.mtabs'));
  if(!modal) return {found:false};
  const subs=[...modal.querySelectorAll('[data-recipe-sub]')];
  const panes=[...modal.querySelectorAll('[data-rsubpane]')];
  return {
    found:true,
    subs:subs.map(b=>({sub:b.dataset.recipeSub,id:b.id,controls:b.getAttribute('aria-controls'),controlsExists:!!(b.getAttribute('aria-controls')&&document.getElementById(b.getAttribute('aria-controls'))),role:b.getAttribute('role'),selected:b.getAttribute('aria-selected'),visible:!!(b.getClientRects().length)})),
    panes:panes.map(p=>({sub:p.dataset.rsubpane,id:p.id,labelledby:p.getAttribute('aria-labelledby'),labelledExists:!!(p.getAttribute('aria-labelledby')&&document.getElementById(p.getAttribute('aria-labelledby'))),hidden:p.hidden,display:getComputedStyle(p).display})),
    visiblePanes:panes.filter(p=>!p.hidden && getComputedStyle(p).display!=='none').map(p=>p.dataset.rsubpane)
  };
}"""

CANVAS_SNAP = """() => {
  const frame=document.querySelector('.classic-canvas-pilot');
  const modal=[...document.querySelectorAll('#hud .modal')].find(m=>!m.hidden && m.querySelector('.mtabs'));
  const body=modal?modal.querySelector('.modalbody'):null;
  const ledger=modal?modal.querySelector('.pane[data-pane="ledger"]'):null;
  const fr=frame?frame.getBoundingClientRect():null;
  const br=body?body.getBoundingClientRect():null;
  const cv=frame?frame.querySelector('.classic-canvas-pilot-canvas'):null;
  const hs=frame?frame.querySelector('.classic-canvas-pilot-hotspots'):null;
  const btns=hs?[...hs.querySelectorAll('button')]:[];
  let nonBlank=null, sig=null;
  if(cv){ try { const ctx=cv.getContext('2d'); const d=ctx.getImageData(0,0,cv.width,cv.height).data; let n=0,s=0; for(let i=0;i<d.length;i+=4){ if(d[i]!==251||d[i+1]!==240||d[i+2]!==205) n++; s=(s+d[i]*3+d[i+1]*5+d[i+2]*7+(i%97))>>>0; } nonBlank=n; sig=s; } catch(e){ nonBlank=-1; } }
  const ae=document.activeElement;
  const aeBtn=ae&&ae.classList&&ae.classList.contains('classic-canvas-pilot-tab')?ae:null;
  return {
    frameFound:!!frame, hidden:frame?frame.hidden:null,
    view:frame?frame.getAttribute('data-classic-canvas-pilot-view'):null,
    ariaHidden:frame?frame.getAttribute('aria-hidden'):null,
    pointerEvents:frame?getComputedStyle(frame).pointerEvents:null,
    rect:fr?{x:+fr.x.toFixed(1),y:+fr.y.toFixed(1),w:+fr.width.toFixed(1),h:+fr.height.toFixed(1)}:null,
    bodyRect:br?{x:+br.x.toFixed(1),y:+br.y.toFixed(1),w:+br.width.toFixed(1),h:+br.height.toFixed(1)}:null,
    canvas:cv?{w:cv.width,h:cv.height,nonBlank,sig}:null,
    hotspots:{found:!!hs,hidden:hs?hs.hidden:null,role:hs?hs.getAttribute('role'):null,ariaLabel:hs?hs.getAttribute('aria-label'):null,
      buttons:btns.map(b=>{const r=b.getBoundingClientRect();return {cls:b.className,label:b.getAttribute('aria-label'),pressed:b.getAttribute('aria-pressed'),w:+r.width.toFixed(1),h:+r.height.toFixed(1),x:+r.x.toFixed(1),y:+r.y.toFixed(1)};})},
    active:{tag:ae?.tagName||'',cls:ae?.className||'',isPilotBtn:!!aeBtn,outline:aeBtn?getComputedStyle(aeBtn).outlineStyle:null,outlineWidth:aeBtn?getComputedStyle(aeBtn).outlineWidth:null,outlineColor:aeBtn?getComputedStyle(aeBtn).outlineColor:null,boxShadow:aeBtn?getComputedStyle(aeBtn).boxShadow:null},
    domLedgerChars:ledger?(ledger.innerText||'').trim().length:0,
    panelOpen:!!modal, visiblePane: modal?[...modal.querySelectorAll('.pane[data-pane]')].filter(p=>!p.hidden&&getComputedStyle(p).display!=='none').map(p=>p.dataset.pane):[]
  };
}"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--shots", default="")
    args = ap.parse_args()
    base = args.url.rstrip("/")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    shots = Path(args.shots) if args.shots else out.parent
    shots.mkdir(parents=True, exist_ok=True)

    checks: list[dict] = []
    errors: list[dict] = []
    detail: dict = {}

    def add(cid: str, ok: bool, d: dict | None = None) -> None:
        checks.append({"id": cid, "ok": bool(ok), "detail": d or {}})

    def hook(pg, tag: str):
        pg.on("pageerror", lambda e: errors.append({"kind": "pageerror", "tag": tag, "text": str(e)}))

        def on_console(m):
            if m.type == "error":
                loc = (m.location or {}).get("url", "")
                if "/laoyou-api/" not in loc and "/laoyou-api/" not in m.text:
                    errors.append({"kind": "console", "tag": tag, "text": m.text, "url": loc})
        pg.on("console", on_console)
        pg.on("response", lambda r: errors.append({"kind": "http", "tag": tag, "status": r.status, "url": r.url})
              if r.status >= 400 and "/laoyou-api/" not in r.url else None)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)

        # ───── 桌面：roving + 键盘切页 + 焦点陷阱 ─────
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        pg = ctx.new_page()
        hook(pg, "desktop")
        enter_classic(pg, base)
        open_panel(pg)

        s0 = pg.evaluate(TAB_SNAP)
        tabs0 = s0.get("tabs", [])
        ok_d01 = (
            s0.get("found") is True and len(tabs0) == 7
            and [t["tab"] for t in tabs0 if t["tabIndex"] == 0] == ["recipe"]
            and sum(1 for t in tabs0 if t["tabIndex"] == -1) == 6
            and all(t["tabIndex"] in (0, -1) for t in tabs0)
            and s0.get("active", {}).get("id") == "mtab-recipe"
        )
        add("d01_roving_tabindex_single_tab_stop", ok_d01, {"tabs": tabs0, "active": s0.get("active")})

        keys = []
        steps = [("ArrowRight", "staff"), ("End", "ledger"), ("ArrowRight", "recipe"), ("ArrowLeft", "ledger"), ("Home", "recipe")]
        ok_d02 = True
        for key, want in steps:
            pg.keyboard.press(key)
            pg.wait_for_timeout(140)
            st = pg.evaluate(TAB_SNAP)
            one = (st.get("active", {}).get("tab") == want and st.get("active", {}).get("id") == f"mtab-{want}"
                   and st.get("visiblePane") == want and st.get("selected") == [want]
                   and [t["tab"] for t in st.get("tabs", []) if t["tabIndex"] == 0] == [want])
            keys.append({"key": key, "want": want, "ok": one, "active": st.get("active", {}).get("tab"), "visiblePane": st.get("visiblePane"), "zero": [t["tab"] for t in st.get("tabs", []) if t["tabIndex"] == 0]})
            ok_d02 = ok_d02 and one
        add("d02_arrow_home_end_roving_switches_tabs", ok_d02, {"steps": keys})

        escaped = 0
        for i in range(10):
            pg.keyboard.press("Tab")
            pg.wait_for_timeout(25)
            if not pg.evaluate("""() => { const m=[...document.querySelectorAll('#hud .modal')].find(x=>!x.hidden&&x.querySelector('.mtabs')); const ae=document.activeElement; return !!(m&&ae&&m.contains(ae)); }"""):
                escaped += 1
        for i in range(6):
            pg.keyboard.press("Shift+Tab")
            pg.wait_for_timeout(25)
            if not pg.evaluate("""() => { const m=[...document.querySelectorAll('#hud .modal')].find(x=>!x.hidden&&x.querySelector('.mtabs')); const ae=document.activeElement; return !!(m&&ae&&m.contains(ae)); }"""):
                escaped += 1
        add("d03_focus_trap_holds_after_roving", escaped == 0, {"modernTabPresses": 10, "shiftTabPresses": 6, "escaped": escaped})

        ctx.close()

        # ───── 竖屏：rsub 真点 + 焦点环 ─────
        mctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        mp = mctx.new_page()
        hook(mp, "portrait")
        enter_classic(mp, base)
        open_panel(mp)
        # 配方 4 组子页签 ARIA 配对（手机模板渲染 .rsubs；桌面模板没有这组节点）
        subs = mp.evaluate(SUB_SNAP)
        detail["subs_portrait"] = subs
        subs_ok = (
            subs.get("found") is True and len(subs.get("subs", [])) == 4 and len(subs.get("panes", [])) == 4
            and all(x["id"] == f"rsub-{x['sub']}" and x["controls"] == f"rsubpane-{x['sub']}" and x["controlsExists"] and x["role"] == "tab" for x in subs.get("subs", []))
            and all(p["id"] == f"rsubpane-{p['sub']}" and p["labelledby"] == f"rsub-{p['sub']}" and p["labelledExists"] for p in subs.get("panes", []))
            and sorted(x["sub"] for x in subs.get("subs", [])) == ["flour", "heat", "price", "taste"]
        )
        add("d04_recipe_subtab_aria_pairs", subs_ok, {"subs": len(subs.get("subs", [])), "panes": len(subs.get("panes", [])), "sample": subs.get("subs", [])[:2]})
        mp.locator('#hud .modal:not([hidden]) [data-recipe-sub="heat"]').click()
        mp.wait_for_timeout(250)
        ms = mp.evaluate(SUB_SNAP)
        heat = next((x for x in ms.get("subs", []) if x["sub"] == "heat"), None)
        heat_pane = next((p for p in ms.get("panes", []) if p["sub"] == "heat"), None)
        ok_m01 = (
            ms.get("found") is True and heat is not None and heat_pane is not None
            and heat.get("visible") is True and heat.get("selected") == "true"
            and heat.get("controls") == "rsubpane-heat" and heat_pane.get("hidden") is False
            and ms.get("visiblePanes") == ["heat"]
        )
        mp.evaluate("""() => { const b=document.querySelector('#hud .modal:not([hidden]) [data-recipe-sub="heat"]'); if(b) b.focus(); }""")
        mp.keyboard.press("Shift+Tab")
        mp.keyboard.press("Tab")
        mp.wait_for_timeout(120)
        ring = mp.evaluate("""() => { const b=document.querySelector('#hud .modal:not([hidden]) [data-recipe-sub="heat"]'); const ae=document.activeElement; const cs=getComputedStyle(b); return {isActive:ae===b,outlineStyle:cs.outlineStyle,outlineWidth:cs.outlineWidth,outlineColor:cs.outlineColor,boxShadow:cs.boxShadow}; }""")
        mp.screenshot(path=str(shots / "mb111-portrait-recipe-subtab.png"))
        ok_m01 = ok_m01 and ring.get("isActive") is True and ring.get("outlineStyle") == "solid" and float(str(ring.get("outlineWidth", "0")).replace("px", "")) >= 2.5
        add("m01_portrait_rsub_click_aria_and_focus_ring", ok_m01, {"heat": heat, "pane": heat_pane, "visiblePanes": ms.get("visiblePanes"), "ring": ring})
        mctx.close()

        # ───── 默认关闭：账本无试点节点 ─────
        octx = browser.new_context(viewport={"width": 1440, "height": 900})
        op = octx.new_page()
        hook(op, "default-off")
        enter_classic(op, base)
        open_panel(op)
        op.locator('#hud .modal:not([hidden]) [data-tab2="ledger"]').click()
        op.wait_for_timeout(350)
        off = op.evaluate(CANVAS_SNAP)
        add("c01_default_off_no_pilot_dom_dom_ledger_kept",
            off.get("frameFound") is False and off.get("domLedgerChars", 0) > 20 and off.get("visiblePane") == ["ledger"],
            {"frameFound": off.get("frameFound"), "domLedgerChars": off.get("domLedgerChars"), "visiblePane": off.get("visiblePane")})
        op.screenshot(path=str(shots / "mb111-desktop-default-ledger.png"))
        octx.close()

        # ───── ?canvasPilot=1：双账页热区 ─────
        cctx = browser.new_context(viewport={"width": 1440, "height": 900})
        cp = cctx.new_page()
        hook(cp, "canvas")
        enter_classic(cp, base, query="&canvasPilot=1")
        open_panel(cp)
        cp.locator('#hud .modal:not([hidden]) [data-tab2="ledger"]').click()
        cp.wait_for_function("() => { const f=document.querySelector('.classic-canvas-pilot'); return !!f && !f.hidden; }", timeout=5000)
        cp.wait_for_timeout(350)
        c1 = cp.evaluate(CANVAS_SNAP)
        detail["canvas_open"] = c1
        r, br = c1.get("rect"), c1.get("bodyRect")
        ok_c02 = (
            c1.get("frameFound") is True and c1.get("hidden") is False
            and r is not None and br is not None
            and abs(r["x"] - br["x"]) <= 1.5 and abs(r["y"] - br["y"]) <= 1.5
            and abs(r["w"] - br["w"]) <= 1.5 and abs(r["h"] - br["h"]) <= 1.5
            and c1.get("canvas") is not None and c1["canvas"]["w"] == 960 and c1["canvas"]["h"] == 600
            and (c1["canvas"]["nonBlank"] or 0) > 10000
            and c1.get("pointerEvents") == "none" and c1.get("ariaHidden") is None
            and c1.get("hotspots", {}).get("found") is True and c1["hotspots"].get("hidden") is False
            and c1["hotspots"].get("role") == "group" and c1["hotspots"].get("ariaLabel") == "账本视图切换"
            and len(c1["hotspots"].get("buttons", [])) == 2
            and all(b["w"] >= 44 and b["h"] >= 44 for b in c1["hotspots"].get("buttons", []))
            and (c1.get("domLedgerChars") or 0) > 20
        )
        add("c02_pilot_visible_aligned_painted_hotspots_44", ok_c02, {"rect": r, "bodyRect": br, "canvas": c1.get("canvas"), "hotspots": c1.get("hotspots"), "domLedgerChars": c1.get("domLedgerChars")})
        cp.screenshot(path=str(shots / "mb111-desktop-canvas-month.png"))

        b0 = c1.get("hotspots", {}).get("buttons", [])
        ok_c03 = (c1.get("view") == "month" and len(b0) == 2 and "月报摘要" in (b0[1].get("label") or "") and b0[0].get("pressed") == "false" and b0[1].get("pressed") == "true")
        add("c03_default_view_month_aria", ok_c03, {"view": c1.get("view"), "buttons": b0})

        sig_month = c1.get("canvas", {}).get("sig")
        cp.locator('.classic-canvas-pilot-tab-today').click()
        cp.wait_for_timeout(350)
        c2 = cp.evaluate(CANVAS_SNAP)
        detail["canvas_today"] = c2
        b2 = c2.get("hotspots", {}).get("buttons", [])
        ok_today = (
            c2.get("view") == "today" and len(b2) == 2 and b2[0].get("pressed") == "true" and b2[1].get("pressed") == "false"
            and c2.get("canvas", {}).get("sig") != sig_month and (c2.get("canvas", {}).get("nonBlank") or 0) > 10000
            and c2.get("panelOpen") is True and c2.get("visiblePane") == ["ledger"] and c2.get("hidden") is False
        )
        cp.screenshot(path=str(shots / "mb111-desktop-canvas-today.png"))
        add("c04_click_today_switches_view_canvas_state_stays_ledger", ok_today, {"view": c2.get("view"), "sig_changed": c2.get("canvas", {}).get("sig") != sig_month, "pressed": [b.get("pressed") for b in b2], "visiblePane": c2.get("visiblePane"), "panelOpen": c2.get("panelOpen")})

        # 键盘：点回月报摘要焦点 → Shift+Tab 到今日 → Tab 回月报，然后 Enter? 当前焦点在月报；按 Space/Enter 不改变（已 month）。
        # 改测：先用键盘激活“今日小结”按钮：click today 后焦点在 today? 点击后焦点在 today；按 Tab 到 month，按 Enter 切回 month。
        cp.locator('.classic-canvas-pilot-tab-today').focus()
        cp.keyboard.press("Tab")
        cp.wait_for_timeout(120)
        k1 = cp.evaluate(CANVAS_SNAP)
        cp.keyboard.press("Enter")
        cp.wait_for_timeout(300)
        c3 = cp.evaluate(CANVAS_SNAP)
        detail["canvas_keyboard"] = {"focused": k1.get("active"), "after": c3.get("view")}
        ok_key = (
            k1.get("active", {}).get("isPilotBtn") is True and "classic-canvas-pilot-tab-month" in (k1.get("active", {}).get("cls", ""))
            and k1.get("active", {}).get("outline") == "solid"
            and float(str(k1.get("active", {}).get("outlineWidth", "0")).replace("px", "")) >= 2.5
            and c3.get("view") == "month"
            and [b.get("pressed") for b in c3.get("hotspots", {}).get("buttons", [])] == ["false", "true"]
            and c3.get("visiblePane") == ["ledger"]
        )
        add("c05_keyboard_tab_focus_ring_and_enter_switches_month", ok_key, {"focused": k1.get("active"), "afterView": c3.get("view"), "pressed": [b.get("pressed") for b in c3.get("hotspots", {}).get("buttons", [])]})

        # 切到 today 再离开/回来/关/开，验证显隐与内存记忆
        cp.locator('.classic-canvas-pilot-tab-today').click()
        cp.wait_for_timeout(250)
        cp.locator('#hud .modal:not([hidden]) [data-tab2="recipe"]').click()
        cp.wait_for_timeout(320)
        crecipe = cp.evaluate(CANVAS_SNAP)
        cp.locator('#hud .modal:not([hidden]) [data-tab2="ledger"]').click()
        cp.wait_for_function("() => { const f=document.querySelector('.classic-canvas-pilot'); return !!f && !f.hidden; }", timeout=3000)
        cp.wait_for_timeout(260)
        cback = cp.evaluate(CANVAS_SNAP)
        cp.locator('#hud .modal:not([hidden]) [data-mclose]').click()
        cp.wait_for_timeout(320)
        cclosed = cp.evaluate(CANVAS_SNAP)
        open_panel(cp)
        cp.locator('#hud .modal:not([hidden]) [data-tab2="ledger"]').click()
        cp.wait_for_function("() => { const f=document.querySelector('.classic-canvas-pilot'); return !!f && !f.hidden; }", timeout=3000)
        cp.wait_for_timeout(300)
        creopen = cp.evaluate(CANVAS_SNAP)
        ok_c06 = (
            crecipe.get("hidden") is True and crecipe.get("hotspots", {}).get("hidden") is True
            and cback.get("hidden") is False and cback.get("view") == "today" and cback.get("hotspots", {}).get("hidden") is False
            and cclosed.get("hidden") is True and cclosed.get("hotspots", {}).get("hidden") is True
            and creopen.get("hidden") is False and creopen.get("view") == "today" and creopen.get("visiblePane") == ["ledger"]
        )
        add("c06_hide_on_other_tab_close_and_memory_on_reopen", ok_c06, {"onRecipeHidden": crecipe.get("hidden"), "backHidden": cback.get("hidden"), "backView": cback.get("view"), "closedHidden": cclosed.get("hidden"), "reopenHidden": creopen.get("hidden"), "reopenView": creopen.get("view")})
        cctx.close()

        # ───── daily 守卫 ─────
        dctx = browser.new_context(viewport={"width": 1440, "height": 900})
        dp = dctx.new_page()
        hook(dp, "daily")
        dp.goto(f"{base}/?mode=daily&canvasPilot=1", wait_until="load", timeout=30000)
        dp.wait_for_timeout(1300)
        dn = dp.evaluate("""() => ({skin: document.documentElement.dataset.classicSkin||null, site: !!document.querySelector('.sitecard, [data-site]'), pilot: document.querySelectorAll('.classic-canvas-pilot').length, classicModal: document.querySelectorAll('#hud .modal .mtabs').length, rsubs: document.querySelectorAll('[data-recipe-sub]').length})""")
        add("n01_daily_guard_no_classic_pilot", dn.get("skin") is None and dn.get("pilot") == 0 and dn.get("classicModal") == 0 and dn.get("site") is True, dn)
        dctx.close()
        browser.close()

    result = {
        "probe": "mb111",
        "url": args.url,
        "checks": checks,
        "errors": errors,
        "detail": detail,
        "ok": all(c["ok"] for c in checks) and len(errors) == 0,
    }
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    for c in checks:
        print(("PASS " if c["ok"] else "FAIL ") + c["id"] + " " + json.dumps(c["detail"], ensure_ascii=False)[:600])
    print(f"RESULT ok={result['ok']} checks={sum(1 for c in checks if c['ok'])}/{len(checks)} errors={len(errors)}")
    if errors:
        print("ERRORS " + json.dumps(errors, ensure_ascii=False)[:1200])
    raise SystemExit(0 if result["ok"] else 1)


if __name__ == "__main__":
    main()
