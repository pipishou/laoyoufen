# -*- coding: utf-8 -*-
"""MB101 pre-audit: real Chromium walks every classic deep secondary screen at
1440x900 and prints computed skin/geometry facts. Read-only against the game.
"""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent / "audit"
OUT.mkdir(exist_ok=True)
BASE = "http://localhost:4265"

TABS = ["recipe", "staff", "shop", "perk", "contest", "collection", "ledger"]

SNAP = """(tab) => {
  const m = Array.from(document.querySelectorAll('.modal')).find(e => !e.hidden && e.querySelector('.modalbox'));
  if (!m) return {tab, modal:false};
  const pane = m.querySelector('.pane[data-pane="'+tab+'"]');
  const R = (el) => {
    if (!el) return null;
    const r = el.getBoundingClientRect(), cs = getComputedStyle(el);
    return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),
      display:cs.display,bg:cs.backgroundColor,color:cs.color,fs:cs.fontSize,
      border:cs.borderTopWidth+' '+cs.borderTopStyle+' '+cs.borderTopColor,shadow:cs.boxShadow,
      overflowX:cs.overflowX,overflowY:cs.overflowY};
  };
  const $ = (sel) => pane?.querySelector(sel) || null;
  const $$ = (sel) => pane ? Array.from(pane.querySelectorAll(sel)) : [];
  const btnInfo = (e) => { const r=e.getBoundingClientRect(); return {text:(e.innerText||'').trim().slice(0,18),x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1)}; };
  const buttons = $$('button').filter(e => e.offsetParent !== null);
  const small = buttons.filter(e => { const r=e.getBoundingClientRect(); return r.width>0 && (r.width<44 || r.height<44); }).slice(0,8).map(btnInfo);
  const allBtns = buttons.length;
  const secs = $$('.sec').slice(0,4).map(e => ({cls:e.className, r:R(e), hd:(()=>{const x=e.querySelector('.sechd'); if(!x)return null; const r=x.getBoundingClientRect(), cs=getComputedStyle(x); return {text:(x.innerText||'').slice(0,20),x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),bg:cs.backgroundColor,color:cs.color,fs:cs.fontSize,border:cs.borderBottomWidth+' '+cs.borderBottomStyle+' '+cs.borderBottomColor};})()}));
  return {tab, modal:true, box:R(m.querySelector('.modalbox')), hd:R(m.querySelector('.modalhd')), body:R(m.querySelector('.modalbody')),
    pane:R(pane), paneBg:getComputedStyle(pane||m).backgroundColor,
    scroll:{sw:pane?.scrollWidth||0,cw:pane?.clientWidth||0,sh:pane?.scrollHeight||0,ch:pane?.clientHeight||0},
    text:(pane?.innerText||'').slice(0,160), secCount:secs.length, secs, buttons:allBtns, small,
    secHdR:R($('.sechd')), secR:R($('.sec')), lrow:R($('.lrow')), widebtn:R($('.widebtn')),
    firstText:(pane?.innerText||'').split('\\n').filter(Boolean).slice(0,6)
  };
}"""

PREF = """() => {
  const m = Array.from(document.querySelectorAll('.prefmodal')).find(e => !e.hidden && getComputedStyle(e).display !== 'none');
  if (!m) return {modal:false};
  const box = m.querySelector('.prefbox') || m.querySelector('.card') || m.firstElementChild;
  const R = (el) => { if(!el)return null; const r=el.getBoundingClientRect(), cs=getComputedStyle(el); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),bg:cs.backgroundColor,color:cs.color,border:cs.borderTopWidth+' '+cs.borderTopStyle+' '+cs.borderTopColor,shadow:cs.boxShadow,fs:cs.fontSize,display:cs.display}; };
  return {modal:true, box:R(box), head:R(m.querySelector('.prefhd,.modalhd,.preftitle')), firstRow:R(m.querySelector('.prefrow,.prow,.prefbody > div')),
    close:R(m.querySelector('.mclose,.prefclose,[data-prefclose]')), text:(m.innerText||'').slice(0,240)};
}"""


def enter(pg):
    pg.goto(BASE + "/?mode=classic&seed=11", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_function("()=>document.querySelector('.classic-v5-bg')?.dataset.v5Ready==='1'", timeout=15000)
    pg.wait_for_timeout(700)
    b = pg.locator("[data-openpill]")
    if b.count() and not b.is_disabled():
        b.click()
        pg.wait_for_timeout(900)

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, locale="zh-CN")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
    enter(pg)
    print("ENTERED", pg.title(), "root", pg.evaluate("()=>({skin:document.documentElement.dataset.classicSkin,ink:getComputedStyle(document.documentElement).getPropertyValue('--ink')})"))
    snapshots = {}
    for tab in TABS:
        if tab == "perk":
            pg.locator('#bottombar [data-tab="recipe"]').click()
            pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=10000)
            pg.locator('.modalhd [data-tab2="perk"]').click()
        else:
            pg.locator(f'#bottombar [data-tab="{tab}"]').click()
        pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=10000)
        pg.wait_for_timeout(450)
        s = pg.evaluate(SNAP, tab)
        snapshots[tab] = s
        pg.screenshot(path=str(OUT / f"classic-{tab}-1440.png"))
        print("===", tab, "box", s.get("box"), "pane", s.get("scroll"), "small", s.get("small"))
        print(" text:", (s.get("text") or "").replace("\n", " | ")[:160])
        if tab != TABS[-1]:
            pg.locator(".modalhd [data-mclose]").click()
            pg.wait_for_selector("#hud .modal .modalbox", state="hidden", timeout=8000)
            pg.wait_for_timeout(200)
        else:
            pg.locator(".modalhd [data-mclose]").click()
            pg.wait_for_selector("#hud .modal .modalbox", state="hidden", timeout=8000)
            pg.wait_for_timeout(200)
    pg.locator("[data-prefs]").click()
    pg.wait_for_timeout(500)
    pref = pg.evaluate(PREF)
    pg.screenshot(path=str(OUT / "classic-prefs-1440.png"))
    print("=== PREFS", json.dumps(pref, ensure_ascii=False))
    (OUT / "audit.json").write_text(json.dumps({"panels": snapshots, "prefs": pref, "page_errors": errs}, ensure_ascii=False, indent=2), encoding="utf-8")
    print("ERRORS", errs)
    b.close()
