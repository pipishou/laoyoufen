# -*- coding: utf-8 -*-
"""MB110′ 真界面探针：P1432 S0 无障碍 + S3 账本月报 canvas 只读试点 + daily 守卫。

真 Chromium、真构建产物；不 mock、不改 state。覆盖：
  d01 七个页签 role=tab / tablist / aria-selected / aria-controls 指向真实 pane
  d02 切七个页签：每次唯一可见 pane、唯一 aria-selected=true
  d03 弹层 role=dialog / aria-modal / aria-label / 打开焦点进入页签
  d04 Tab/Shift+Tab 焦点留在弹层内（不逃到弹层外）
  d05 Esc 关闭弹层并把焦点还给打开它的底栏按钮
  d06 recipe 改名输入 focus 有可见 outline + box-shadow
  d07 默认无 canvasPilot：不创建 .classic-canvas-pilot 节点
  c01 ?canvasPilot=1 开账本：覆盖层可见、对齐 .modalbody、960×600、有真实绘制像素
  c02 覆盖层 pointer-events:none、aria-hidden=true、原 DOM 账本仍在
  c03 切去配方隐藏、切回账本重现；关闭面板后隐藏
  n01 daily 带 canvasPilot=1：无 classic skin、无试点节点、无 classic 面板
  z  页面/非 API 控制台/非 API HTTP 无错
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_URL = "http://localhost:4278/"
DEFAULT_OUT = ROOT / "game" / "data" / "evidence" / "mb110-2026-12-30" / "mb110-probe.json"
TABS = ["recipe", "staff", "shop", "perk", "contest", "collection", "ledger"]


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
    pg.evaluate("""() => { const b=document.querySelector('#bottombar [data-tab="recipe"]'); if(b){ b.focus(); window.__mb110Opener=b; } }""")
    pg.locator('#bottombar [data-tab="recipe"]').click()
    pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=12000)
    pg.wait_for_timeout(250)


TAB_SNAP = """() => {
  const modal=[...document.querySelectorAll('#hud .modal')].find(m=>!m.hidden && m.querySelector('.mtabs'));
  if(!modal) return {found:false};
  const tabs=[...modal.querySelectorAll('.mtabs [data-tab2]')];
  const panes=[...modal.querySelectorAll('.pane[data-pane]')];
  const visiblePanes=panes.filter(p=>!p.hidden && getComputedStyle(p).display!=='none');
  return {
    found:true,
    role:modal.getAttribute('role'), ariaModal:modal.getAttribute('aria-modal'),
    ariaLabel:modal.getAttribute('aria-label'), tabIndex:modal.getAttribute('tabindex'),
    tablistRole:modal.querySelector('.mtabs')?.getAttribute('role')||null,
    tabs:tabs.map(t=>({id:t.id, tab:t.getAttribute('data-tab2'), role:t.getAttribute('role'),
      selected:t.getAttribute('aria-selected'), controls:t.getAttribute('aria-controls'),
      controlsExists:!!(t.getAttribute('aria-controls') && document.getElementById(t.getAttribute('aria-controls'))),
      text:(t.textContent||'').trim()})),
    panes:panes.map(p=>({id:p.id, pane:p.getAttribute('data-pane'), role:p.getAttribute('role'),
      labelledby:p.getAttribute('aria-labelledby'), hidden:p.hidden,
      labelledExists:!!(p.getAttribute('aria-labelledby') && document.getElementById(p.getAttribute('aria-labelledby'))),
      visible:!p.hidden && getComputedStyle(p).display!=='none'})),
    visiblePane:visiblePanes.length===1 ? visiblePanes[0].getAttribute('data-pane') : null,
    visiblePaneCount:visiblePanes.length,
    selectedCount:tabs.filter(t=>t.getAttribute('aria-selected')==='true').length,
    active:{tag:document.activeElement?.tagName||'', id:document.activeElement?.id||'', inModal:!!(document.activeElement && modal.contains(document.activeElement))}
  };
}"""


CANVAS_SNAP = """() => {
  const frame=document.querySelector('.classic-canvas-pilot');
  const modal=[...document.querySelectorAll('#hud .modal')].find(m=>!m.hidden && m.querySelector('.mtabs'));
  const body=modal?modal.querySelector('.modalbody'):null;
  const ledger=modal?modal.querySelector('.pane[data-pane="ledger"]'):null;
  const fr=frame?frame.getBoundingClientRect():null;
  const br=body?body.getBoundingClientRect():null;
  const cv=frame?frame.querySelector('canvas'):null;
  const hotspots=frame?[...frame.querySelectorAll('.classic-canvas-pilot-tab-today, .classic-canvas-pilot-tab-month')]:[];
  const hs=hotspots[0]?getComputedStyle(hotspots[0]):null;
  let nonBlank=null;
  if(cv){ try { const ctx=cv.getContext('2d'); const d=ctx.getImageData(0,0,cv.width,cv.height).data; let n=0; for(let i=0;i<d.length;i+=4){ if(d[i]!==251||d[i+1]!==240||d[i+2]!==205) n++; } nonBlank=n; } catch(e){ nonBlank=-1; } }
  const fc=frame?getComputedStyle(frame):null;
  return {
    frameFound:!!frame, hidden:frame?frame.hidden:null,
    ariaHidden:frame?frame.getAttribute('aria-hidden'):null,
    canvasAriaHidden:cv?cv.getAttribute('aria-hidden'):null,
    hotspotButtons:hotspots.length,
    hotspotPointerEvents:hs?hs.pointerEvents:null,
    pointerEvents:fc?fc.pointerEvents:null, zIndex:fc?fc.zIndex:null,
    rect:fr?{x:+fr.x.toFixed(1),y:+fr.y.toFixed(1),w:+fr.width.toFixed(1),h:+fr.height.toFixed(1)}:null,
    bodyRect:br?{x:+br.x.toFixed(1),y:+br.y.toFixed(1),w:+br.width.toFixed(1),h:+br.height.toFixed(1)}:null,
    canvas:cv?{w:cv.width,h:cv.height,nonBlank}:null,
    domLedgerPresent:!!ledger && ledger.innerText.trim().length>0,
    domLedgerChars:ledger?ledger.innerText.trim().length:0,
    panelOpen:!!modal,
    modalHidden:modal?modal.hidden:null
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

        # ───── 默认关闭：无障碍 + 默认无试点 ─────
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        pg = ctx.new_page()
        hook(pg, "desktop")
        enter_classic(pg, base)
        open_panel(pg)

        s0 = pg.evaluate(TAB_SNAP)
        detail["open"] = s0
        tabs = s0.get("tabs", [])
        panes = s0.get("panes", [])
        ok_roles = (
            s0.get("found") is True
            and s0.get("tablistRole") == "tablist"
            and len(tabs) == 7 and len(panes) == 7
            and all(t["role"] == "tab" and t["id"] == f"mtab-{t['tab']}" and t["text"] for t in tabs)
            and all(t["controls"] == f"pane-{t['tab']}" and t["controlsExists"] for t in tabs)
            and all(p["id"] == f"pane-{p['pane']}" and p["role"] == "tabpanel" and p["labelledby"] == f"mtab-{p['pane']}" and p["labelledExists"] for p in panes)
            and s0.get("selectedCount") == 1
            and [t["tab"] for t in tabs if t["selected"] == "true"] == ["recipe"]
        )
        add("d01_tab_and_pane_aria", ok_roles, {"tabs": len(tabs), "panes": len(panes), "tablist": s0.get("tablistRole"), "selectedCount": s0.get("selectedCount")})

        ok_dialog = (
            s0.get("role") == "dialog" and s0.get("ariaModal") == "true"
            and bool(s0.get("ariaLabel")) and s0.get("ariaLabel") != "面板"
            and s0.get("active", {}).get("inModal") is True
            and s0.get("active", {}).get("id") == "mtab-recipe"
        )
        add("d03_dialog_semantics_and_focus_in", ok_dialog, {"role": s0.get("role"), "ariaModal": s0.get("ariaModal"), "ariaLabel": s0.get("ariaLabel"), "active": s0.get("active")})

        # 七个页签逐个切：唯一 pane + 唯一 aria-selected
        tab_round = []
        ok_tabs = True
        for t in TABS:
            pg.locator(f'#hud .modal:not([hidden]) [data-tab2="{t}"]').click()
            pg.wait_for_timeout(220)
            st = pg.evaluate(TAB_SNAP)
            one = (st.get("visiblePane") == t and st.get("visiblePaneCount") == 1
                   and st.get("selectedCount") == 1
                   and [x["tab"] for x in st.get("tabs", []) if x["selected"] == "true"] == [t])
            tab_round.append({"tab": t, "ok": one, "visiblePane": st.get("visiblePane"), "selected": st.get("selectedCount")})
            ok_tabs = ok_tabs and one
        add("d02_seven_tabs_switch_sync", ok_tabs, {"round": tab_round})

        # 焦点陷阱：切到账本，Tab 12 次 + Shift+Tab 6 次，焦点始终在弹层内
        pg.locator('#hud .modal:not([hidden]) [data-tab2="ledger"]').click()
        pg.wait_for_timeout(200)
        trap_steps = []
        escaped = 0
        for i in range(12):
            pg.keyboard.press("Tab")
            pg.wait_for_timeout(35)
            a = pg.evaluate("""() => { const m=[...document.querySelectorAll('#hud .modal')].find(x=>!x.hidden&&x.querySelector('.mtabs')); const ae=document.activeElement; return {tag:ae?.tagName||'', id:ae?.id||'', text:(ae?.innerText||ae?.textContent||'').replace(/\\s+/g,' ').trim().slice(0,20), inModal:!!(m&&ae&&m.contains(ae))}; }""")
            trap_steps.append(a)
            if not a.get("inModal"):
                escaped += 1
        for i in range(6):
            pg.keyboard.press("Shift+Tab")
            pg.wait_for_timeout(35)
            a = pg.evaluate("""() => { const m=[...document.querySelectorAll('#hud .modal')].find(x=>!x.hidden&&x.querySelector('.mtabs')); const ae=document.activeElement; return {tag:ae?.tagName||'', id:ae?.id||'', text:(ae?.innerText||ae?.textContent||'').replace(/\\s+/g,' ').trim().slice(0,20), inModal:!!(m&&ae&&m.contains(ae))}; }""")
            trap_steps.append(a)
            if not a.get("inModal"):
                escaped += 1
        add("d04_focus_trap_stays_in_modal", escaped == 0, {"steps": len(trap_steps), "escaped": escaped, "first": trap_steps[:4], "last": trap_steps[-3:]})

        # Esc 关闭 + 焦点回到底栏打开按钮
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(280)
        esc = pg.evaluate("""() => { const m=[...document.querySelectorAll('#hud .modal')].find(x=>x.querySelector('.mtabs')); const ae=document.activeElement; return {modalHidden: m?m.hidden:null, activeTag:ae?.tagName||'', activeTab:ae?.getAttribute('data-tab')||'', sameOpener: ae===window.__mb110Opener, openerConnected: !!(window.__mb110Opener&&window.__mb110Opener.isConnected)}; }""")
        add("d05_esc_closes_and_refocuses_opener", esc.get("modalHidden") is True and esc.get("sameOpener") is True, esc)

        # recipe 改名输入可见焦点环
        open_panel(pg)
        ring = pg.evaluate("""() => {
          const inp=document.querySelector('#hud .modal:not([hidden]) .pane[data-pane="recipe"] [data-rename]');
          if(!inp) return {found:false};
          inp.focus(); const cs=getComputedStyle(inp);
          return {found:true, active:document.activeElement===inp, outlineStyle:cs.outlineStyle, outlineWidth:cs.outlineWidth, outlineColor:cs.outlineColor, boxShadow:cs.boxShadow};
        }""")
        pg.wait_for_timeout(80)
        ring2 = pg.evaluate("""() => { const inp=document.querySelector('#hud .modal:not([hidden]) .pane[data-pane="recipe"] [data-rename]'); const cs=getComputedStyle(inp); return {outlineStyle:cs.outlineStyle, outlineWidth:cs.outlineWidth, boxShadow:cs.boxShadow}; }""")
        ring.update(ring2)
        ok_ring = ring.get("found") and ring.get("active") and ring.get("outlineStyle") == "solid" and float(str(ring.get("outlineWidth", "0")).replace("px", "")) >= 2.5 and ring.get("boxShadow") not in (None, "", "none")
        add("d06_rename_input_visible_focus_ring", bool(ok_ring), ring)

        # 默认没有试点节点（切到账本也一样）
        pg.locator('#hud .modal:not([hidden]) [data-tab2="ledger"]').click()
        pg.wait_for_timeout(350)
        off = pg.evaluate("() => ({frameCount: document.querySelectorAll('.classic-canvas-pilot').length, canvasPilotAttr: document.querySelectorAll('[data-classic-canvas-pilot]').length})")
        add("d07_default_no_canvas_pilot_dom", off.get("frameCount") == 0 and off.get("canvasPilotAttr") == 0, off)
        pg.screenshot(path=str(shots / "mb110-desktop-default-ledger.png"))
        ctx.close()

        # ───── ?canvasPilot=1：账本月报 canvas 试点 ─────
        cctx = browser.new_context(viewport={"width": 1440, "height": 900})
        cp = cctx.new_page()
        hook(cp, "canvas")
        enter_classic(cp, base, query="&canvasPilot=1")
        open_panel(cp)
        cp.locator('#hud .modal:not([hidden]) [data-tab2="ledger"]').click()
        cp.wait_for_function("() => { const f=document.querySelector('.classic-canvas-pilot'); return !!f && !f.hidden; }", timeout=4000)
        cp.wait_for_timeout(300)
        c1 = cp.evaluate(CANVAS_SNAP)
        detail["canvas"] = c1
        ok_c1 = (
            c1.get("frameFound") is True and c1.get("hidden") is False
            and c1.get("rect") is not None and c1.get("bodyRect") is not None
            and abs(c1["rect"]["x"] - c1["bodyRect"]["x"]) <= 1.5
            and abs(c1["rect"]["y"] - c1["bodyRect"]["y"]) <= 1.5
            and abs(c1["rect"]["w"] - c1["bodyRect"]["w"]) <= 1.5
            and abs(c1["rect"]["h"] - c1["bodyRect"]["h"]) <= 1.5
            and c1.get("canvas") is not None and c1["canvas"]["w"] == 960 and c1["canvas"]["h"] == 600
            and (c1["canvas"]["nonBlank"] or 0) > 10000
        )
        add("c01_canvas_pilot_visible_aligned_and_painted", ok_c1, c1)
        # MB111′ S4：frame 内新增可交互的 DOM 热区按钮，所以 frame 不能再 aria-hidden；
        # 改为 canvas 自身 aria-hidden=true，热区按钮真可点，frame 本体仍不拦指针，DOM 账本仍保留。
        ok_c2 = (
            c1.get("pointerEvents") == "none" and c1.get("canvasAriaHidden") == "true"
            and c1.get("hotspotButtons") == 2 and c1.get("hotspotPointerEvents") == "auto"
            and c1.get("zIndex") == "9500"
            and c1.get("domLedgerPresent") is True and (c1.get("domLedgerChars") or 0) > 20
        )
        add("c02_canvas_pilot_noninteractive_and_dom_ledger_kept", ok_c2, {"pointerEvents": c1.get("pointerEvents"), "canvasAriaHidden": c1.get("canvasAriaHidden"), "hotspotButtons": c1.get("hotspotButtons"), "hotspotPointerEvents": c1.get("hotspotPointerEvents"), "zIndex": c1.get("zIndex"), "domLedgerChars": c1.get("domLedgerChars")})
        cp.screenshot(path=str(shots / "mb110-desktop-canvas-ledger.png"))

        # 切配方 → 隐藏；切回账本 → 重现
        cp.locator('#hud .modal:not([hidden]) [data-tab2="recipe"]').click()
        cp.wait_for_timeout(350)
        c_recipe = cp.evaluate(CANVAS_SNAP)
        cp.locator('#hud .modal:not([hidden]) [data-tab2="ledger"]').click()
        cp.wait_for_function("() => { const f=document.querySelector('.classic-canvas-pilot'); return !!f && !f.hidden; }", timeout=3000)
        cp.wait_for_timeout(250)
        c_back = cp.evaluate(CANVAS_SNAP)
        # 关闭面板 → 隐藏
        cp.locator('#hud .modal:not([hidden]) [data-mclose]').click()
        cp.wait_for_timeout(350)
        c_closed = cp.evaluate(CANVAS_SNAP)
        ok_c3 = c_recipe.get("hidden") is True and c_back.get("hidden") is False and c_closed.get("hidden") is True and c_closed.get("panelOpen") is False and c_closed.get("modalHidden") is not False
        add("c03_pilot_hides_on_other_tab_and_close", ok_c3, {"onRecipeHidden": c_recipe.get("hidden"), "backHidden": c_back.get("hidden"), "closedHidden": c_closed.get("hidden"), "panelOpen": c_closed.get("panelOpen"), "modalHidden": c_closed.get("modalHidden")})
        cctx.close()

        # ───── daily 守卫：带 canvasPilot=1 也不挂 classic 试点 ─────
        dctx = browser.new_context(viewport={"width": 1440, "height": 900})
        dp = dctx.new_page()
        hook(dp, "daily")
        dp.goto(f"{base}/?mode=daily&canvasPilot=1", wait_until="load", timeout=30000)
        dp.wait_for_timeout(1200)
        dn = dp.evaluate("""() => ({skin: document.documentElement.dataset.classicSkin||null, site: !!document.querySelector('.sitecard, [data-site]'), pilot: document.querySelectorAll('.classic-canvas-pilot').length, classicModal: document.querySelectorAll('#hud .modal .mtabs').length, a11yRole: document.querySelectorAll('#hud .modal[role="dialog"]').length})""")
        add("n01_daily_guard_no_classic_pilot", dn.get("skin") is None and dn.get("pilot") == 0 and dn.get("classicModal") == 0, dn)
        dctx.close()
        browser.close()

    result = {
        "probe": "mb110",
        "url": args.url,
        "checks": checks,
        "errors": errors,
        "detail": detail,
        "ok": all(c["ok"] for c in checks) and len(errors) == 0,
    }
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    for c in checks:
        print(("PASS " if c["ok"] else "FAIL ") + c["id"] + " " + json.dumps(c["detail"], ensure_ascii=False)[:500])
    print(f"RESULT ok={result['ok']} checks={sum(1 for c in checks if c['ok'])}/{len(checks)} errors={len(errors)}")
    if errors:
        print("ERRORS " + json.dumps(errors, ensure_ascii=False)[:1200])
    raise SystemExit(0 if result["ok"] else 1)


if __name__ == "__main__":
    main()
