# -*- coding: utf-8 -*-
from pathlib import Path
import json
from playwright.sync_api import sync_playwright

OUT = Path('runs/W0-mb113/after')
OUT.mkdir(parents=True, exist_ok=True)
BASE = 'http://localhost:4281/'
MEASURE = r"""
() => {
  const rect = (el) => { if (!el) return null; const r = el.getBoundingClientRect(); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1)}; };
  const cs = (el) => el ? getComputedStyle(el) : null;
  const f = document.querySelector('#hud > #float');
  const subs = document.querySelector('[data-subs]');
  const econ = document.querySelector('[data-econ]');
  const t2 = (el) => el ? {cls:el.className, rect:rect(el), sw:el.scrollWidth, cw:el.clientWidth, sh:el.scrollHeight, ch:el.clientHeight, display:cs(el).display, grid:cs(el).gridTemplateColumns, fontSize:cs(el).fontSize, lineHeight:cs(el).lineHeight, text:el.innerText} : null;
  const fm = [...document.querySelectorAll('#hud > #float .fm')].map(e => ({text:e.innerText, rect:rect(e), sw:e.scrollWidth, cw:e.clientWidth, overflow:e.scrollWidth > e.clientWidth + 1}));
  const cells = [...document.querySelectorAll('#hud > #float .tcells i')].slice(0,9).map(e => rect(e));
  const rows = [...document.querySelectorAll('#hud > #float .trow')].map(e => ({rect:rect(e), sw:e.scrollWidth, cw:e.clientWidth, text:e.innerText}));
  const gg = document.querySelector('.guide-goal');
  const gc = document.querySelector('.guide-coach:not([hidden])');
  const hideDisp = (host, sel) => { const b = host?.querySelector(sel); return b ? cs(b).display : null; };
  const clips = (el) => el ? {sw:el.scrollWidth, cw:el.clientWidth, sh:el.scrollHeight, ch:el.clientHeight} : null;
  // 账本：找多字中文词是否被拆到两行（首尾字符矩形 top 不同）
  const ledger = document.querySelector('#hud .modal:not([hidden]) .pane[data-pane="ledger"]');
  const splitWords = [];
  if (ledger) {
    const terms = ['比赛奖金', '堂食', '分店营收', '打包净', '零售净', '事件红包', '顾客回礼', '房租', '工资'];
    const walker = document.createTreeWalker(ledger, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = walker.nextNode())) {
      const text = node.nodeValue || '';
      for (const term of terms) {
        let from = 0, at;
        while ((at = text.indexOf(term, from)) >= 0) {
          const r = document.createRange();
          r.setStart(node, at); r.setEnd(node, at + 1);
          const a = r.getBoundingClientRect();
          r.setStart(node, at + term.length - 1); r.setEnd(node, at + term.length);
          const b = r.getBoundingClientRect();
          if (a.width > 0 && b.width > 0 && Math.abs(a.top - b.top) > 3) splitWords.push({term, top1:+a.top.toFixed(1), top2:+b.top.toFixed(1)});
          from = at + term.length;
        }
      }
    }
  }
  return {
    float: rect(f), subs: t2(subs), econ: t2(econ), fm, cells, rows,
    goal: gg ? {hidden:gg.hidden, rect:rect(gg), hideDisp:hideDisp(gg,'.gg-x[data-guide-hide]'), skipDisp:hideDisp(gg,'.gg-skip'), text:gg.querySelector('.gg-text')?.innerText, textRect:rect(gg.querySelector('.gg-text')), pad:cs(gg).padding} : null,
    coach: gc ? {rect:rect(gc), hideDisp:hideDisp(gc,'[data-guide-hide]'), text:gc.querySelector('.gc-text')?.innerText, textRect:rect(gc.querySelector('.gc-text')), textLH:cs(gc.querySelector('.gc-text'))?.lineHeight, pad:cs(gc).padding} : null,
    ledger: ledger ? {rect:rect(ledger), clips:clips(ledger), wordBreak:cs(ledger).wordBreak, splitWords} : null,
    bodyOverflow: {docSW:document.documentElement.scrollWidth, vw:innerWidth},
  };
}
"""

def prep(pg):
    pg.goto(BASE + '?mode=classic&seed=11', wait_until='load', timeout=30000)
    pg.wait_for_selector('.sitecard', timeout=25000); pg.wait_for_timeout(300)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector('[data-chips] .chip', timeout=8000); pg.locator('[data-chips] .chip').first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)

def open_shop(pg):
    pg.locator('[data-open]').click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_selector('#game canvas', state='attached', timeout=20000)
    pg.wait_for_timeout(900)

out = {}
with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    for name, vp, mob in [('desktop', {'width': 1440, 'height': 900}, False), ('portrait', {'width': 390, 'height': 844}, True)]:
        ctx = b.new_context(viewport=vp, is_mobile=mob, has_touch=mob, device_scale_factor=2 if mob else 1)
        pg = ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        prep(pg); pg.screenshot(path=str(OUT / f'{name}-prep.png'))
        open_shop(pg)
        pg.screenshot(path=str(OUT / f'{name}-guide.png'))
        out[f'{name}_open'] = pg.evaluate(MEASURE)
        if name == 'portrait':
            pg.locator('.guide-coach [data-guide-hide]').click(); pg.wait_for_timeout(300)
            pg.screenshot(path=str(OUT / f'{name}-clean.png'))
            out['portrait_clean'] = pg.evaluate(MEASURE)
        else:
            pg.locator('.guide-coach [data-guide-hide]').click(); pg.wait_for_timeout(300)
            pg.screenshot(path=str(OUT / f'{name}-clean.png'))
            out['desktop_clean'] = pg.evaluate(MEASURE)
        pg.locator('#bottombar [data-tab="recipe"]').click()
        pg.wait_for_selector('#hud .modal .modalbox', state='visible', timeout=12000); pg.wait_for_timeout(650)
        pg.screenshot(path=str(OUT / f'{name}-recipe.png'))
        pg.locator('#hud .modal:not([hidden]) [data-tab2="ledger"]').click(); pg.wait_for_timeout(500)
        pg.screenshot(path=str(OUT / f'{name}-ledger.png'))
        out[f'{name}_ledger'] = pg.evaluate(MEASURE)
        if name == 'desktop':
            pg.locator('#hud .modal:not([hidden]) [data-tab2="collection"]').click(); pg.wait_for_timeout(500)
            pg.screenshot(path=str(OUT / f'{name}-collection.png'))
        out[f'{name}_errors'] = errs
        ctx.close()
    b.close()
(Path('runs/W0-mb113/after-measure.json')).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(out, ensure_ascii=False, indent=2)[:7000])
