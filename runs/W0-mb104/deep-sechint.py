# -*- coding: utf-8 -*-
"""MB104：列出全部 .sechint / .tag2.soft / .lmeta 的底色与对比，定位浅底低对比实例。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from playwright.sync_api import sync_playwright  # noqa: E402

import importlib.util
spec = importlib.util.spec_from_file_location("de", str(Path(__file__).resolve().parent / "deep-explore.py"))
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
  const rgbaStr = (c) => `rgb(${Math.round(c.r)},${Math.round(c.g)},${Math.round(c.b)})`;
  const describe = (e) => { const c=getComputedStyle(e); const bg=effBg(e); let fg=parse(c.color); const op=parseFloat(c.opacity);
    if(op<1 && fg) fg = blend({r:fg.r,g:fg.g,b:fg.b,a:fg.a*op}, bg);
    const eff = {r:fg.r,g:fg.g,b:fg.b,a:1};
    return {color:c.color, opacity:op, bg:rgbaStr(bg), contrast:contrast(eff,bg), text:(e.innerText||'').replace(/\s+/g,' ').trim().slice(0,28)}; };
  const pane = Array.from(document.querySelectorAll('#hud .modal .pane')).find(vis);
  if(!pane) return {pane:null};
  const pick = (sel) => Array.from(pane.querySelectorAll(sel)).filter(vis).map(e=>{ const d=describe(e);
    d.parentCls = e.parentElement ? (e.parentElement.className||'').toString().slice(0,30) : ''; return d; });
  const sechd = Array.from(pane.querySelectorAll('.sechd')).filter(vis).map(e=>{ const c=getComputedStyle(e); return {bg:c.backgroundColor, color:c.color, cls:(e.className||'').toString()}; });
  return {pane:pane.dataset.pane, sechint:pick('.sechint'), tag2soft:pick('.tag2.soft'), lmeta:pick('.lmeta').slice(0,12), sechd:sechd.slice(0,8)};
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
    out = Path(__file__).resolve().parent / "deep-sechint.json"
    out.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    for t, v in res.items():
        bad = [x for x in v["sechint"] if x["contrast"] < 4.5]
        print("==", t, "sechint", len(v["sechint"]), "bad", len(bad), json.dumps(bad[:4], ensure_ascii=False))
        print("   sechd", json.dumps(v["sechd"], ensure_ascii=False))
        bad2 = [x for x in v["tag2soft"] if x["contrast"] < 4.5]
        if v["tag2soft"]:
            print("   tag2soft", len(v["tag2soft"]), "bad", len(bad2), json.dumps(v["tag2soft"][:3], ensure_ascii=False))
        bad3 = [x for x in v["lmeta"] if x["contrast"] < 4.5]
        if bad3:
            print("   lmeta bad", json.dumps(bad3[:4], ensure_ascii=False))


if __name__ == "__main__":
    main()
