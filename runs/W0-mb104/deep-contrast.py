# -*- coding: utf-8 -*-
"""MB104 对比度扫描：逐 pane 统计"有直接文本的可见元素"的有效对比度（含祖先/自身 opacity 累积 + 背景色混合）。"""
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
  const vis = (e) => { if(!e) return false; const r=e.getBoundingClientRect(), c=getComputedStyle(e);
    return r.width>0 && r.height>0 && c.display!=='none' && c.visibility!=='hidden'; };
  const parse = (s) => {
    let m = s.match(/rgba?\(([^)]+)\)/);
    if (m) { const p = m[1].split(/[,\s\/]+/).filter(x=>x.length).map(x=>parseFloat(x));
      return {r:p[0], g:p[1], b:p[2], a: p.length>3 ? p[3] : 1}; }
    m = s.match(/color\(srgb\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)(?:\s*\/\s*([\d.]+))?\)/);
    if (m) { return {r:m[1]*255, g:m[2]*255, b:m[3]*255, a: m[4] !== undefined ? parseFloat(m[4]) : 1}; }
    return null;
  };
  const blend = (fg, bg) => ({r: fg.r*fg.a + bg.r*(1-fg.a), g: fg.g*fg.a + bg.g*(1-fg.a), b: fg.b*fg.a + bg.b*(1-fg.a), a:1});
  const lum = (c) => { const f=(v)=>{v/=255; return v<=0.04045 ? v/12.92 : Math.pow((v+0.055)/1.055, 2.4);};
    return 0.2126*f(c.r)+0.7152*f(c.g)+0.0722*f(c.b); };
  const contrast = (a,b) => { const la=lum(a), lb=lum(b); return +(((Math.max(la,lb)+0.05)/(Math.min(la,lb)+0.05)).toFixed(2)); };
  const effBg = (e) => { let n=e; let acc=null; while(n && n.nodeType===1){ const p=parse(getComputedStyle(n).backgroundColor);
      if(p && p.a>0){ acc = acc ? blend(acc, p) : p; if(acc.a>=0.999) break; } n=n.parentElement; }
    return acc || {r:255,g:255,b:255,a:1}; };
  const pane = Array.from(document.querySelectorAll('#hud .modal .pane')).find(vis);
  if (!pane) return {pane:null, low:[], n:0};
  const accOpacity = (e) => { let a=1, n=e; while(n && n!==pane){ const c=getComputedStyle(n); const o=parseFloat(c.opacity); if(!isNaN(o)) a*=o; n=n.parentElement; } return a; };
  const path = (e) => { const p=[]; let n=e; while(n && n!==pane){ let s=n.tagName.toLowerCase(); if(n.id) s+='#'+n.id; const cls=(n.className||'').toString().trim(); if(cls) s+='.'+cls.split(/\s+/).slice(0,3).join('.'); p.unshift(s); n=n.parentElement; } return p.slice(-3).join(' > '); };
  const out = [];
  for (const e of Array.from(pane.querySelectorAll('*'))) {
    if (!vis(e)) continue;
    let direct = '';
    for (const ch of e.childNodes) if (ch.nodeType === 3) direct += ch.textContent;
    direct = direct.replace(/\s+/g, ' ').trim();
    if (!direct) continue;
    const c = getComputedStyle(e);
    const bg = effBg(e);
    const fg = parse(c.color);
    if (!fg) continue;
    const ao = accOpacity(e);
    const effFg = blend({r:fg.r, g:fg.g, b:fg.b, a: fg.a * ao}, bg);
    const cr = contrast(effFg, bg);
    out.push({sel: path(e), text: direct.slice(0, 26), color: c.color, bg: `rgb(${Math.round(bg.r)},${Math.round(bg.g)},${Math.round(bg.b)})`, op: +ao.toFixed(2), contrast: cr});
  }
  out.sort((a,b)=> a.contrast - b.contrast);
  return {pane: pane.dataset.pane, n: out.length, min: out.length ? out[0].contrast : null, low: out.filter(x=>x.contrast<4.5).slice(0, 20)};
}"""


def main():
    url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:4271/"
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
    (HERE / "deep-contrast.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for t in de.TABS:
        v = res[t]
        print(f"== {t}: n={v.get('n')} min={v.get('min')} low={len(v.get('low', []))}")
        for x in v.get("low", []):
            print(f"   {x['contrast']} op{x['op']} {x['sel']} | {x['text']!r} | {x['color']} on {x['bg']}")


if __name__ == "__main__":
    main()
