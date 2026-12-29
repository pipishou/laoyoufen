# -*- coding: utf-8 -*-
"""Diagnostics on portrait 390: who styles .chip / .cstep, modal tab widths."""
import json, sys
from playwright.sync_api import sync_playwright

BASE = "http://localhost:4266"

RULES_JS = r"""(sel) => {
  const el = document.querySelector(sel);
  if (!el) return {missing: sel};
  const out = [];
  const walk = (rules, media) => {
    for (const r of rules) {
      if (!r.selectorText && r.cssRules) { walk(r.cssRules, r.conditionText || media); continue; }
      if (!r.selectorText) continue;
      try { if (el.matches(r.selectorText)) out.push({sel: r.selectorText, media: media || '', css: r.style.cssText.slice(0,300)}); } catch(e){}
    }
  };
  for (const s of document.styleSheets) { try { walk(s.cssRules, ''); } catch(e){} }
  const cs = getComputedStyle(el);
  return {html: el.outerHTML.slice(0,200), vars: {paper: cs.getPropertyValue('--paper'), cream: cs.getPropertyValue('--cream'), ink: cs.getPropertyValue('--ink'), shadow: cs.getPropertyValue('--shadow'), sand: cs.getPropertyValue('--sand'), tapfloor: cs.getPropertyValue('--tap-floor'), inv: cs.getPropertyValue('--stage-inv'), ttab: cs.getPropertyValue('--t-tab')}, bg: cs.backgroundColor, border: cs.borderTopWidth+' '+cs.borderTopColor, rules: out.filter(r=>/background|border-color|box-shadow|min-width/.test(r.css)).slice(-12)};
}"""

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    pg.goto(BASE + "/?mode=classic&seed=11", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(900)
    btn = pg.locator("[data-openpill]")
    if btn.count() and not btn.is_disabled():
        btn.click(); pg.wait_for_timeout(1600)
    print("chip:", json.dumps(pg.evaluate(RULES_JS, "#tray .chips .chip"), ensure_ascii=False, indent=1))
    print("cstep:", json.dumps(pg.evaluate(RULES_JS, "#cook .cookstage .cstep"), ensure_ascii=False, indent=1))
    # open recipe modal
    pg.locator('#bottombar [data-tab="recipe"]').click()
    pg.wait_for_timeout(700)
    MODAL_JS = r"""() => {
      const out = [];
      for (const m of document.querySelectorAll('#hud .modal')) {
        if (m.hidden || getComputedStyle(m).display === 'none') continue;
        const tabs = m.querySelector('.mtabs');
        const btns = tabs ? [...tabs.querySelectorAll('button')] : [];
        const mb = m.querySelector('.modalbox');
        out.push({
          cls: m.className, id: m.id, box: mb ? [Math.round(mb.getBoundingClientRect().width*10)/10, Math.round(mb.getBoundingClientRect().height*10)/10] : null,
          title: (m.querySelector('.mtitle')||{}).innerText,
          tabs: tabs ? {sw: tabs.scrollWidth, cw: tabs.clientWidth, sl: tabs.scrollLeft, more: tabs.getAttribute('data-more-right'), rect: [Math.round(tabs.getBoundingClientRect().x), Math.round(tabs.getBoundingClientRect().y), Math.round(tabs.getBoundingClientRect().width), Math.round(tabs.getBoundingClientRect().height)]} : null,
          btns: btns.map(b => ({t: b.innerText, x: Math.round(b.getBoundingClientRect().x), w: Math.round(b.getBoundingClientRect().width), h: Math.round(b.getBoundingClientRect().height), r: Math.round(b.getBoundingClientRect().right)})),
          pane: (()=>{const p=m.querySelector('.pane'); if(!p) return null; return {sw:p.scrollWidth,cw:p.clientWidth,sh:p.scrollHeight,ch:p.clientHeight,rect:[Math.round(p.getBoundingClientRect().x),Math.round(p.getBoundingClientRect().y),Math.round(p.getBoundingClientRect().width),Math.round(p.getBoundingClientRect().height)]};})(),
        });
      }
      return out;
    }"""
    print("modal:", json.dumps(pg.evaluate(MODAL_JS), ensure_ascii=False, indent=1))
    ctx.close(); b.close()
