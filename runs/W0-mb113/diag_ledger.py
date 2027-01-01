# -*- coding: utf-8 -*-
from playwright.sync_api import sync_playwright
JS = r"""
() => {
  const pane = document.querySelector('#hud .modal:not([hidden]) .pane[data-pane="ledger"]');
  const pr = pane.getBoundingClientRect();
  const over = [...pane.querySelectorAll('*')].filter(e => e.scrollWidth > e.clientWidth + 1 && e.clientWidth > 0).slice(0,12).map(e => ({tag:e.tagName, cls:e.className, sw:e.scrollWidth, cw:e.clientWidth, rect:e.getBoundingClientRect().right, text:(e.innerText||'').slice(0,50)}));
  // 找出实际越过 pane 右边界的文本行
  const bad = [];
  const walker = document.createTreeWalker(pane, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = walker.nextNode())) {
    if (!n.nodeValue.trim()) continue;
    const r = document.createRange(); r.selectNodeContents(n);
    for (const b of r.getClientRects()) if (b.right > pr.right + 1 && b.width > 0) { bad.push({right:+b.right.toFixed(1), paneRight:+pr.right.toFixed(1), text:n.nodeValue.trim().slice(0,60)}); break; }
  }
  return {paneSW:pane.scrollWidth, paneCW:pane.clientWidth, paneRect:{w:pr.width,h:pr.height}, over, bad:bad.slice(0,8)};
}
"""
with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, device_scale_factor=2)
    pg = ctx.new_page()
    pg.goto('http://localhost:4281/?mode=classic&seed=11', wait_until='load', timeout=30000)
    pg.wait_for_selector('.sitecard', timeout=25000)
    pg.locator('[data-site="alley"]').click(); pg.wait_for_selector('[data-chips] .chip', timeout=8000); pg.locator('[data-chips] .chip').first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator('[data-open]').click(); pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000); pg.wait_for_selector('#game canvas', state='attached', timeout=20000); pg.wait_for_timeout(900)
    pg.locator('.guide-coach [data-guide-hide]').click(); pg.wait_for_timeout(200)
    pg.locator('#bottombar [data-tab="recipe"]').click(); pg.wait_for_selector('#hud .modal .modalbox', state='visible', timeout=12000); pg.wait_for_timeout(500)
    pg.locator('#hud .modal:not([hidden]) [data-tab2="ledger"]').click(); pg.wait_for_timeout(500)
    print('with keep-all', pg.evaluate(JS))
    pg.add_style_tag(content='html[data-classic-skin="v5"] #hud .modal .pane[data-pane="ledger"]{word-break:normal !important;overflow-wrap:normal !important;}')
    pg.wait_for_timeout(300)
    print('normal', pg.evaluate(JS))
    b.close()
