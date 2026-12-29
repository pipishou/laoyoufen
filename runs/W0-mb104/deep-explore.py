# -*- coding: utf-8 -*-
"""MB104 探索脚本：量 P1434 残余项在当前预览（dist=MB103 build）上的真实 computed style。"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
TABS = ["recipe", "staff", "shop", "perk", "contest", "collection", "ledger"]

PROBE_JS = r"""() => {
  const vis = (e) => { if(!e) return false; const r=e.getBoundingClientRect(), c=getComputedStyle(e);
    return r.width>0 && r.height>0 && c.display!=='none' && c.visibility!=='hidden'; };
  const parse = (s) => { const m = s.match(/rgba?\(([^)]+)\)/); if(!m) return null; const p = m[1].split(',').map(x=>parseFloat(x));
    return {r:p[0], g:p[1], b:p[2], a: p.length>3 ? p[3] : 1}; };
  const blend = (fg, bg) => ({r: fg.r*fg.a + bg.r*(1-fg.a), g: fg.g*fg.a + bg.g*(1-fg.a), b: fg.b*fg.a + bg.b*(1-fg.a), a:1});
  const effBg = (e) => { let n=e; let acc=null; while(n && n.nodeType===1){ const c=getComputedStyle(n).backgroundColor; const p=parse(c);
      if(p && p.a>0){ acc = acc ? blend(acc, p) : p; if(acc.a>=0.999) break; } n=n.parentElement; } return acc || {r:255,g:255,b:255,a:1}; };
  const lum = (c) => { const f=(v)=>{v/=255; return v<=0.04045 ? v/12.92 : Math.pow((v+0.055)/1.055, 2.4);};
    return 0.2126*f(c.r)+0.7152*f(c.g)+0.0722*f(c.b); };
  const contrast = (a,b) => { const la=lum(a), lb=lum(b); return +(((Math.max(la,lb)+0.05)/(Math.min(la,lb)+0.05)).toFixed(2)); };
  const rgbaStr = (c) => c ? `rgb(${Math.round(c.r)},${Math.round(c.g)},${Math.round(c.b)})` : null;
  const describe = (e) => { const c=getComputedStyle(e); const bg=effBg(e); const fg=parse(c.color); const op=parseFloat(c.opacity);
    let effFg = fg; if(op<1 && fg){ effFg = blend({r:fg.r,g:fg.g,b:fg.b,a:fg.a*op}, bg); }
    return {tag:e.tagName, cls:(e.className||'').toString().slice(0,40),
      color:c.color, bg:rgbaStr(bg), opacity:op,
      borderTop:c.borderTopWidth+' '+c.borderTopStyle+' '+c.borderTopColor,
      borderBottom:c.borderBottomWidth+' '+c.borderBottomStyle+' '+c.borderBottomColor,
      borderLeft:c.borderLeftWidth+' '+c.borderLeftStyle+' '+c.borderLeftColor,
      shadow:c.boxShadow, fs:c.fontSize, contrast: contrast(effFg, bg),
      text:(e.innerText||'').replace(/\s+/g,' ').trim().slice(0,36)};
  };
  const pane = Array.from(document.querySelectorAll('#hud .modal .pane')).find(vis);
  const name = pane ? pane.dataset.pane : null;
  const out = {pane:name, items:{}};
  if (!pane) return out;
  const sels = ['.sechint', '.sechd .sechint', '.tcard', '.tcard:not(.on)', '.mpage', '.mpage summary', '.mpage[data-read="1"] > summary',
    '.lrow', '.empty2', '.nrow2', '.nrow2.locked', '.mcell.lock', '.mcell.lock b', '.report', '.rline', '.lsi',
    '.crewbox', '.rallybox', '.shopmap', '.ptree .pc', '.ptree .pc.blk', '.widebtn', '.beatbtn.off', '.cchip', '.tprog',
    '.trow2 .twhat', '.tgname', '.dpick', '.pickbtn', '.lbtns button', '.lbtns button.on', '.lbtns button:disabled',
    '.mread', '.mgist', '.mbody', '.ntitle', '.nbody', '.nghd', '.mghd', '.mplace', '.mlock'];
  for (const s of sels) {
    const els = Array.from(pane.querySelectorAll(s)).filter(vis);
    if (!els.length) continue;
    out.items[s] = {n: els.length, sample: els.slice(0,3).map(describe)};
  }
  const mb = pane.closest('.modalbody');
  out.mb = mb ? {sw:mb.scrollWidth, cw:mb.clientWidth, ox:mb.scrollWidth>mb.clientWidth+1} : null;
  out.paneBox = {sw:pane.scrollWidth, cw:pane.clientWidth, ox:pane.scrollWidth>pane.clientWidth+2};
  out.doc = {sw:document.documentElement.scrollWidth, vw:innerWidth};
  // 浅底 sechint 专项：任意有 opacity<1 或 contrast<4.5 的文字
  const lowText = Array.from(pane.querySelectorAll('*')).filter(e=>{ if(!vis(e)) return false;
    const txt=(e.childElementCount===0?(e.textContent||''):'').trim(); if(!txt) return false; return describe(e).contrast<4.5; })
    .slice(0,25).map(e=>{ const d=describe(e); return {tag:d.tag, cls:d.cls, text:d.text, color:d.color, bg:d.bg, opacity:d.opacity, contrast:d.contrast}; });
  out.lowText = lowText;
  return out;
}"""

BARS_JS = r"""() => {
  const g = (id) => { const e=document.querySelector(id); if(!e) return null; const c=getComputedStyle(e);
    return {bg:c.backgroundColor, shadow:c.boxShadow, border:c.borderTopWidth+' '+c.borderTopStyle+' '+c.borderTopColor, borderBottom:c.borderBottomWidth+' '+c.borderBottomStyle+' '+c.borderBottomColor}; };
  return {topbar:g('#topbar'), bottombar:g('#bottombar'), topbarCSS: document.querySelector('#topbar') ? getComputedStyle(document.querySelector('#topbar')).boxShadow : null};
}"""

OVERFLOW_JS = r"""() => {
  const vis = (e) => { const r=e.getBoundingClientRect(), c=getComputedStyle(e);
    return r.width>0 && r.height>0 && c.display!=='none' && c.visibility!=='hidden'; };
  const pane = Array.from(document.querySelectorAll('#hud .modal .pane')).find(vis);
  if (!pane) return {pane:null};
  const mb = pane.closest('.modalbody');
  const mbr = mb.getBoundingClientRect();
  const offenders = [];
  for (const e of Array.from(pane.querySelectorAll('*')).filter(vis)) {
    const r = e.getBoundingClientRect();
    if (r.right > mbr.right + 0.5 || r.left < mbr.left - 0.5) {
      offenders.push({tag:e.tagName, cls:(e.className||'').toString().slice(0,40), right:+r.right.toFixed(1), left:+r.left.toFixed(1),
        w:+r.width.toFixed(1), mbRight:+mbr.right.toFixed(1), sw:e.scrollWidth, cw:e.clientWidth,
        text:(e.innerText||'').replace(/\s+/g,' ').trim().slice(0,30)});
    }
  }
  offenders.sort((a,b)=> (b.right-b.mbRight)-(a.right-a.mbRight));
  return {pane:pane.dataset.pane, mbSW:mb.scrollWidth, mbCW:mb.clientWidth, delta:mb.scrollWidth-mb.clientWidth,
    mbRight:+mbr.right.toFixed(1), paneSW:pane.scrollWidth, paneCW:pane.clientWidth, offenders:offenders.slice(0,12)};
}"""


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


def open_tab(pg, tab, first="recipe"):
    if pg.locator(f'#hud .modal:not([hidden]) .modalhd [data-tab2="{tab}"]').count() == 0:
        pg.locator(f'#bottombar [data-tab="{first}"]').click()
        pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=10000)
    pg.locator(f'.modalhd [data-tab2="{tab}"]').click()
    pg.wait_for_timeout(350)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4268/")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "deep-explore.json"))
    args = ap.parse_args()
    result = {"url": args.url, "desktop": {}, "bars": None, "landscape": {}}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        pg = ctx.new_page()
        enter_classic(pg, args.url)
        result["bars"] = pg.evaluate(BARS_JS)
        for tab in TABS:
            open_tab(pg, tab)
            result["desktop"][tab] = pg.evaluate(PROBE_JS)
        ctx.close()

        # landscape 844x390
        ctx = browser.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1,
                                  is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        enter_classic(pg, args.url, open_shop=True)
        if pg.evaluate("()=>document.body.classList.contains('dock-collapsed')"):
            pg.locator("#phone-dock [data-dock-toggle]").click()
            pg.wait_for_timeout(250)
        pg.locator('#phone-dock [data-tab="recipe"]').click()
        pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=10000)
        pg.wait_for_timeout(450)
        result["landscape"]["recipe"] = pg.evaluate(OVERFLOW_JS)
        pg.screenshot(path=str(Path(args.out).with_name("deep-explore-landscape-recipe.png")))
        for tab in TABS[1:]:
            pg.locator(f'.modalhd [data-tab2="{tab}"]').click()
            pg.wait_for_timeout(350)
            result["landscape"][tab] = pg.evaluate(OVERFLOW_JS)
        ctx.close()
        browser.close()
    Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print("written", args.out)
    for tab in TABS:
        d = result["desktop"][tab]
        print("==", tab, "mb", d.get("mb"), "pane", d.get("paneBox"))
        for k, v in d.get("items", {}).items():
            print("  ", k, v["n"], json.dumps(v["sample"][0], ensure_ascii=False))
        if d.get("lowText"):
            print("   lowText", len(d["lowText"]), json.dumps(d["lowText"][:4], ensure_ascii=False))
    print("BARS", json.dumps(result["bars"], ensure_ascii=False))
    for tab in TABS:
        l = result["landscape"].get(tab, {})
        print("LAND", tab, {k: l.get(k) for k in ("pane", "mbSW", "mbCW", "delta", "paneSW", "paneCW")}, "offenders", json.dumps(l.get("offenders", [])[:3], ensure_ascii=False))


if __name__ == "__main__":
    main()
