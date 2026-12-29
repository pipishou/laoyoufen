# -*- coding: utf-8 -*-
"""MB104：诊断扫描（横屏 recipe 溢出源、虚线/软影残留、绿底白字、低透明度文字）。只读，不改页面。"""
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
  if(!pane) return {pane:null};
  const path = (e) => { const parts=[]; let n=e; while(n && n!==pane && parts.length<4){ const c=(n.className||'').toString().trim().split(/\s+/).slice(0,2).join('.'); parts.unshift(n.tagName.toLowerCase()+(c?'.'+c:'')); n=n.parentElement; } return parts.join('>'); };
  const out = {pane: pane.dataset.pane, dash: [], shadowRgba: [], greenBg: [], lowOp: [], inlineOp: [], iElems: [], bOns: []};
  for (const e of Array.from(pane.querySelectorAll('*')).filter(vis)) {
    const c = getComputedStyle(e);
    const bs = ['Top','Right','Bottom','Left'];
    for (const s of bs) {
      const st = c['border'+s+'Style'], w = parseFloat(c['border'+s+'Width']);
      if ((st==='dotted'||st==='dashed') && w>0) { out.dash.push({p:path(e), side:s, style:st, w:w, color:c['border'+s+'Color'], text:(e.innerText||'').replace(/\s+/g,' ').trim().slice(0,22)}); break; }
    }
    if (c.boxShadow && c.boxShadow !== 'none' && /rgba\(/.test(c.boxShadow)) out.shadowRgba.push({p:path(e), sh:c.boxShadow});
    if (c.backgroundColor === 'rgb(61, 125, 80)') out.greenBg.push({p:path(e), text:(e.innerText||'').trim().slice(0,16), border:c.borderTopColor});
    if (parseFloat(c.opacity) < 1) out.lowOp.push({p:path(e), op:c.opacity, text:(e.innerText||'').replace(/\s+/g,' ').trim().slice(0,18), bg:c.backgroundColor, color:c.color, shadow:c.boxShadow});
    if (e.getAttribute && (e.getAttribute('style')||'').includes('opacity')) out.inlineOp.push({p:path(e), style:e.getAttribute('style')});
    if (e.tagName === 'I') out.iElems.push({p:path(e), text:(e.innerText||'').trim().slice(0,18), color:c.color, bg:c.backgroundColor});
    if (e.tagName === 'B' && (e.innerText||'').includes('正在用')) out.bOns.push({p:path(e), text:(e.innerText||'').trim(), color:c.color, bg:c.backgroundColor});
  }
  return out;
}"""

OVER = r"""() => {
  const vis = (e) => { const r=e.getBoundingClientRect(), c=getComputedStyle(e);
    return r.width>0 && r.height>0 && c.display!=='none'; };
  const pane = Array.from(document.querySelectorAll('#hud .modal .pane')).find(vis);
  if(!pane) return null;
  const mb = pane.closest('.modalbody');
  const r = (e) => { const b=e.getBoundingClientRect(); return {l:+b.left.toFixed(1), r:+b.right.toFixed(1), w:+b.width.toFixed(1)}; };
  const out = {pane:pane.dataset.pane, mb: mb ? {r:r(mb), sw:mb.scrollWidth, cw:mb.clientWidth, pad:getComputedStyle(mb).padding, ox:getComputedStyle(mb).overflowX} : null,
               paneBox: {r:r(pane), sw:pane.scrollWidth, cw:pane.clientWidth, pad:getComputedStyle(pane).padding, ox:getComputedStyle(pane).overflowX}, kids:[]};
  const pr = pane.getBoundingClientRect();
  const cs = getComputedStyle(pane);
  const contentRight = pr.right - parseFloat(cs.paddingRight) - 0;
  for (const e of Array.from(pane.querySelectorAll('*')).filter(vis)) {
    const b = e.getBoundingClientRect();
    const over = b.right > contentRight + 0.5;
    const selfScroll = e.scrollWidth > e.clientWidth + 1;
    if (over || selfScroll) {
      out.kids.push({t:e.tagName, c:(e.className||'').toString().slice(0,40), right:+b.right.toFixed(1), overBy:+(b.right-contentRight).toFixed(1), sw:e.scrollWidth, cw:e.clientWidth, left:+b.left.toFixed(1), w:+b.width.toFixed(1), pad:getComputedStyle(e).padding, mar:getComputedStyle(e).margin, text:(e.innerText||'').replace(/\s+/g,' ').trim().slice(0,24)});
    }
  }
  out.contentRight = +contentRight.toFixed(1);
  return out;
}"""


def main():
    url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:4268/"
    diag = {}
    over = {}
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        pg = ctx.new_page()
        de.enter_classic(pg, url)
        for t in de.TABS:
            de.open_tab(pg, t)
            diag[t] = pg.evaluate(JS)
        ctx.close()

        ctx = b.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1)
        pg = ctx.new_page()
        de.enter_classic(pg, url)
        for t in de.TABS:
            de.open_tab(pg, t)
            over[t] = pg.evaluate(OVER)
        ctx.close()
        b.close()
    (HERE / "deep-diag.json").write_text(json.dumps({"desktop": diag, "land": over}, ensure_ascii=False, indent=2), encoding="utf-8")
    for t, v in diag.items():
        print("==", t, "dash", len(v["dash"]), "shadowRgba", len(v["shadowRgba"]), "greenBg", len(v["greenBg"]), "lowOp", len(v["lowOp"]), "inlineOp", v["inlineOp"][:2])
        for d in v["dash"][:6]:
            print("   DASH", json.dumps(d, ensure_ascii=False))
        for s in v["shadowRgba"][:4]:
            print("   SHRGBA", json.dumps(s, ensure_ascii=False))
        for g in v["greenBg"][:4]:
            print("   GREEN", json.dumps(g, ensure_ascii=False))
        for o in v["lowOp"][:6]:
            print("   LOWOP", json.dumps(o, ensure_ascii=False))
    for t, v in over.items():
        if v and v["pane"]:
            print("LAND", t, json.dumps(v["mb"], ensure_ascii=False), json.dumps(v["paneBox"], ensure_ascii=False), "contentRight", v["contentRight"])
            if v["kids"]:
                print("   KIDS", json.dumps(v["kids"][:6], ensure_ascii=False)[:1200])


if __name__ == "__main__":
    main()
