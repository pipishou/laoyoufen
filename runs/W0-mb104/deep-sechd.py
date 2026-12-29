# -*- coding: utf-8 -*-
"""MB104：列出全部非深底 .sechd 与其内 .sechint / .tag2 的对比。"""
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
  const parse = (s) => { const m = s.match(/rgba?\(([^)]+)\)/); if(!m) return null; const p = m[1].split(',').map(x=>parseFloat(x));
    return {r:p[0], g:p[1], b:p[2], a: p.length>3 ? p[3] : 1}; };
  const blend = (fg, bg) => ({r: fg.r*fg.a + bg.r*(1-fg.a), g: fg.g*fg.a + bg.g*(1-fg.a), b: fg.b*fg.a + bg.b*(1-fg.a), a:1});
  const effBg = (e) => { let n=e; let acc=null; while(n && n.nodeType===1){ const p=parse(getComputedStyle(n).backgroundColor);
      if(p && p.a>0){ acc = acc ? blend(acc, p) : p; if(acc.a>=0.999) break; } n=n.parentElement; } return acc || {r:255,g:255,b:255,a:1}; };
  const lum = (c) => { const f=(v)=>{v/=255; return v<=0.04045 ? v/12.92 : Math.pow((v+0.055)/1.055, 2.4);};
    return 0.2126*f(c.r)+0.7152*f(c.g)+0.0722*f(c.b); };
  const contrast = (a,b) => { const la=lum(a), lb=lum(b); return +(((Math.max(la,lb)+0.05)/(Math.min(la,lb)+0.05)).toFixed(2)); };
  const pane = Array.from(document.querySelectorAll('#hud .modal .pane')).find(vis);
  if(!pane) return {pane:null};
  const light = [];
  for (const sd of Array.from(pane.querySelectorAll('.sechd')).filter(vis)) {
    const c = getComputedStyle(sd);
    if (c.backgroundColor !== 'rgb(38, 48, 60)') {
      const kids = Array.from(sd.querySelectorAll('.sechint, .tag2, .tag2.soft')).filter(vis).map(k=>{
        const kc=getComputedStyle(k); const bg=effBg(k); let fg=parse(kc.color); const op=parseFloat(kc.opacity);
        if(op<1&&fg) fg=blend({r:fg.r,g:fg.g,b:fg.b,a:fg.a*op}, bg);
        return {cls:(k.className||'').toString(), color:kc.color, opacity:op, contrast:contrast({r:fg.r,g:fg.g,b:fg.b,a:1},bg), text:(k.innerText||'').trim().slice(0,26)};
      });
      light.push({cls:(sd.className||'').toString(), bg:c.backgroundColor, color:c.color, parent:(sd.parentElement?.className||'').toString().slice(0,30), kids, text:(sd.innerText||'').replace(/\s+/g,' ').trim().slice(0,40)});
    }
  }
  return {pane:pane.dataset.pane, light};
}"""


def main():
    url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:4268/"
    res = {}
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        pg = ctx.new_page()
        de.enter_classic(pg, url)
        for t in de.TABS:
            de.open_tab(pg, t)
            res[t] = pg.evaluate(JS)
        ctx.close()
        b.close()
    (HERE / "deep-sechd.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    for t, v in res.items():
        for item in v.get("light", []):
            print("==", t, json.dumps(item, ensure_ascii=False))


if __name__ == "__main__":
    main()
