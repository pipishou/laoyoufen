# -*- coding: utf-8 -*-
"""MB104：按 deep-explore 同样的手机横屏路径（is_mobile 844×390，phone-dock）复现 recipe modalbody 溢出并定位来源。"""
from __future__ import annotations

import json
import sys
import importlib.util
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("de", str(HERE / "deep-explore.py"))
de = importlib.util.module_from_spec(spec)
spec.loader.exec_module(de)

JS = r"""() => {
  const vis = (e) => { const r=e.getBoundingClientRect(), c=getComputedStyle(e);
    return r.width>0 && r.height>0 && c.display!=='none'; };
  const pane = Array.from(document.querySelectorAll('#hud .modal .pane')).find(vis);
  if(!pane) return null;
  const mb = pane.closest('.modalbody');
  const mbcs = getComputedStyle(mb);
  const mbr = mb.getBoundingClientRect();
  const pcs = getComputedStyle(pane);
  const pr = pane.getBoundingClientRect();
  const out = {pane: pane.dataset.pane,
    mb: {sw:mb.scrollWidth, cw:mb.clientWidth, pad:mbcs.padding, mar:mbcs.margin, border:mbcs.borderWidth, ox:mbcs.overflowX, oy:mbcs.overflowY, l:+mbr.left.toFixed(1), r:+mbr.right.toFixed(1)},
    pane: {sw:pane.scrollWidth, cw:pane.clientWidth, pad:pcs.padding, mar:pcs.margin, ox:pcs.overflowX, oy:pcs.overflowY, l:+pr.left.toFixed(1), r:+pr.right.toFixed(1), display:pcs.display, cols:pcs.gridTemplateColumns},
    mbKids: Array.from(mb.children).filter(vis).map(e=>{ const r=e.getBoundingClientRect(); const c=getComputedStyle(e); return {t:e.tagName, cls:(e.className||'').toString().slice(0,30), sw:e.scrollWidth, cw:e.clientWidth, l:+r.left.toFixed(1), r:+r.right.toFixed(1), w:+r.width.toFixed(1), mar:c.margin, pad:c.padding, ox:c.overflowX}; }),
    paneKids: [], over: [], docs: document.documentElement.scrollWidth + '/' + document.documentElement.clientWidth};
  const contentRight = pr.right - parseFloat(pcs.paddingRight);
  out.contentRight = +contentRight.toFixed(1);
  for (const e of Array.from(pane.querySelectorAll('*')).filter(vis)) {
    const r = e.getBoundingClientRect();
    if (r.right > contentRight + 0.5) out.over.push({t:e.tagName, c:(e.className||'').toString().slice(0,36), right:+r.right.toFixed(1), over:+(r.right-contentRight).toFixed(1), w:+r.width.toFixed(1), sw:e.scrollWidth, cw:e.clientWidth, pos:getComputedStyle(e).position, text:(e.innerText||'').replace(/\s+/g,' ').trim().slice(0,22)});
    if (e.scrollWidth > e.clientWidth + 1 && e.children.length <= 4) out.paneKids.push({t:e.tagName, c:(e.className||'').toString().slice(0,36), sw:e.scrollWidth, cw:e.clientWidth, w:+r.width.toFixed(1), ox:getComputedStyle(e).overflowX, text:(e.innerText||'').replace(/\s+/g,' ').trim().slice(0,22)});
  }
  return out;
}"""


def main():
    url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:4268/"
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        ctx = b.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1, is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        de.enter_classic(pg, url, open_shop=True)
        if pg.evaluate("()=>document.body.classList.contains('dock-collapsed')"):
            pg.locator("#phone-dock [data-dock-toggle]").click()
            pg.wait_for_timeout(250)
        pg.locator('#phone-dock [data-tab="recipe"]').click()
        pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=10000)
        pg.wait_for_timeout(450)
        r = pg.evaluate(JS)
        r["rg"] = pg.evaluate(r"""() => { const pane=Array.from(document.querySelectorAll('#hud .modal .pane')).find(e=>e.getBoundingClientRect().width>0); const rg=pane.querySelector('.rgrid'); if(!rg) return null; const c=getComputedStyle(rg); const r=rg.getBoundingClientRect(); return {cols:c.gridTemplateColumns, gap:c.columnGap+' '+c.rowGap, w:r.width, display:c.display, ox:c.overflowX, kids:Array.from(rg.children).map(e=>{const b=e.getBoundingClientRect(); const cc=getComputedStyle(e); return {c:(e.className||'').toString(), l:+b.left.toFixed(1), r:+b.right.toFixed(1), w:+b.width.toFixed(1), sw:e.scrollWidth, cw:e.clientWidth, minW:cc.minWidth, maxW:cc.maxWidth};})}; }""")
        (HERE / "deep-land.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        print("PANE", r["pane"], "MB", r["mb"])
        print("RG", json.dumps(r.get("rg"), ensure_ascii=False))
        print("OVER", len(r["over"]), json.dumps(r["over"][:14], ensure_ascii=False))
        pg.screenshot(path=str(HERE / "deep-land-recipe.png"))
        ctx.close()
        b.close()


if __name__ == "__main__":
    main()
