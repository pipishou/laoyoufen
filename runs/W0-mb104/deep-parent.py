# -*- coding: utf-8 -*-
"""MB104：查 shop 的 .tag2.soft 祖先链底色，定位浅底低对比 .sechint 的宿主。"""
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
    return r.width>0 && r.height>0 && c.display!=='none' && c.visibility!=='hidden'; };
  const pane = Array.from(document.querySelectorAll('#hud .modal .pane')).find(vis);
  if(!pane) return null;
  const out = {};
  const soft = Array.from(pane.querySelectorAll('.tag2.soft')).filter(vis)[0];
  if (soft) {
    const chain = [];
    let n = soft;
    while (n && n !== pane) { const c = getComputedStyle(n); chain.push({tag:n.tagName, cls:(n.className||'').toString(), bg:c.backgroundColor, color:c.color, op:c.opacity, border:c.borderTopWidth+' '+c.borderTopStyle+' '+c.borderTopColor}); n = n.parentElement; }
    out.soft = chain;
  }
  const light = [];
  for (const sd of Array.from(pane.querySelectorAll('.sechd')).filter(vis)) {
    const c = getComputedStyle(sd);
    if (c.backgroundColor !== 'rgb(38, 48, 60)') light.push({cls:(sd.className||'').toString(), bg:c.backgroundColor, parent:(sd.parentElement?.className||'').toString(), html:sd.outerHTML.slice(0,200)});
  }
  out.light = light; out.nSechd = pane.querySelectorAll('.sechd').length; out.pane = pane.dataset.pane;
  // 所有 .sechint
  out.sechint = Array.from(pane.querySelectorAll('.sechint')).filter(vis).map((e)=>{
    const c = getComputedStyle(e);
    let p = e.parentElement, pbg = '';
    while (p && p !== pane) {
      const pc = getComputedStyle(p);
      if (pc.backgroundColor && pc.backgroundColor !== 'rgba(0, 0, 0, 0)') { pbg = pc.backgroundColor + ' @ ' + (p.className || '').toString(); break; }
      p = p.parentElement;
    }
    return {color: c.color, op: c.opacity, pbg: pbg, text: (e.innerText || '').trim().slice(0, 20)};
  });
  return out;
}"""


def main():
    url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:4268/"
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        pg = ctx.new_page()
        de.enter_classic(pg, url)
        for t in de.TABS:
            de.open_tab(pg, t)
            r = pg.evaluate(JS)
            print("==", t, json.dumps(r, ensure_ascii=False)[:2500])
        ctx.close()
        b.close()


if __name__ == "__main__":
    main()
