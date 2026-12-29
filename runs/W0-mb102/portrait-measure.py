# -*- coding: utf-8 -*-
"""MB102' portrait: before/after measurement + screenshots (read-only on preview 4266).

--css path : optional CSS file injected via add_style_tag (simulates the W0 <link> integration)
--tag name : output prefix
"""
import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent
BASE = "http://localhost:4266"

MEASURE_JS = r"""
() => {
  const R = (s) => {
    const e = document.querySelector(s);
    if (!e) return null;
    const r = e.getBoundingClientRect();
    const cs = getComputedStyle(e);
    return {
      x: +r.x.toFixed(1), y: +r.y.toFixed(1), w: +r.width.toFixed(1), h: +r.height.toFixed(1),
      fs: cs.fontSize, color: cs.color, bg: cs.backgroundColor, border: cs.borderTopWidth + ' ' + cs.borderTopColor,
      shadow: cs.boxShadow, overflow: cs.overflow,
      sw: e.scrollWidth, cw: e.clientWidth, sh: e.scrollHeight, ch: e.clientHeight,
      text: (e.innerText || '').replace(/\s+/g, ' ').slice(0, 60)
    };
  };
  const out = { vw: innerWidth, vh: innerHeight,
    docSW: document.documentElement.scrollWidth, docSH: document.documentElement.scrollHeight,
    skin: document.documentElement.dataset.classicSkin, stageAttr: document.documentElement.dataset.stage };
  for (const s of ['#stage', '#topbar', '#topbar .logo', '#topbar .pdate', '#topbar .pill', '#topbar .databtn',
    '#topbar .stat:has([data-cash]) .v', '#game', '#cook', '#cook .cookttl', '#cook .cookstage .cstep',
    '#cook .opdish .t1', '#cook .opdish .cooknow', '#cook .opdish .dishmore',
    '#right', '#right .rightsum', '#tray', '#tray .trayttl', '#tray .chips .chip',
    '#bottombar', '#bottombar .btn', '#bottombar .dockmore',
    '.guide-goal', '.guide-goal .gg-text', '.guide-goal .gg-cta', '.guide-goal .gg-skip', '.guide-coach']) out[s] = R(s);
  // all csteps
  out.csteps = Array.from(document.querySelectorAll('#cook .cookstage .cstep')).map(e => {
    const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
    return {w:+r.width.toFixed(1), h:+r.height.toFixed(1), fs:cs.fontSize, color:cs.color, bg:cs.backgroundColor, border:cs.borderTopColor, text:e.innerText};
  });
  out.chips = Array.from(document.querySelectorAll('#tray .chips .chip')).slice(0,4).map(e => {
    const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
    return {w:+r.width.toFixed(1), h:+r.height.toFixed(1), fs:cs.fontSize, color:cs.color, bg:cs.backgroundColor, border:cs.borderTopColor, text:e.innerText};
  });
  out.bottoms = Array.from(document.querySelectorAll('#bottombar .btn, #bottombar .dockmore')).map(e => {
    const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
    return {w:+r.width.toFixed(1), h:+r.height.toFixed(1), fs:cs.fontSize, color:cs.color, bg:cs.backgroundColor, border:cs.borderTopColor, text:e.innerText.replace(/\s+/g,' ')};
  });
  // horizontal clips in visible controls
  const clipped = [];
  for (const e of document.querySelectorAll('#topbar *, #cook *, #right *, #tray *, #bottombar *, .guide-goal *')) {
    const cs = getComputedStyle(e);
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    if (e.children.length === 0 && e.scrollWidth > e.clientWidth + 1 && cs.overflow !== 'visible') clipped.push(e.className + ':' + (e.innerText||'').slice(0,20));
  }
  out.clipped = clipped.slice(0, 12);
  return out;
}
"""

def enter(pg):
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
        btn.click()
        pg.wait_for_timeout(1600)

def run(w, h, css, tag, shot):
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        enter(pg)
        if css:
            pg.add_style_tag(path=str(Path(css).resolve()))
            pg.wait_for_timeout(400)
        info = pg.evaluate(MEASURE_JS)
        if shot:
            pg.screenshot(path=str(OUT / shot))
        # open data panel
        pg.locator("#topbar .databtn").click()
        pg.wait_for_timeout(400)
        dinfo = pg.evaluate(r"""() => {
          const q=(s)=>{const e=document.querySelector(s); if(!e) return null; const r=e.getBoundingClientRect(), cs=getComputedStyle(e); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),fs:cs.fontSize,color:cs.color,bg:cs.backgroundColor,text:(e.innerText||'').replace(/\s+/g,' ').slice(0,40)};};
          return {hud:q('#datahud'), hd:q('#datahud .datahd'), ttl:q('#datahud .datattl'), close:q('#datahud .dataclose'), act:q('#datahud .dataacts button'), row:q('#datahud .drow')};
        }""")
        if shot:
            pg.screenshot(path=str(OUT / shot.replace('.png', '-data.png')))
        pg.locator("#datahud .dataclose").click()
        pg.wait_for_timeout(300)
        for s in ['[data-tabs] [data-tab], #bottombar .btn']:
            pass
        print(json.dumps({"tag": tag, "viewport": [w, h], "info": info, "datahud": dinfo, "errors": errs}, ensure_ascii=False, indent=1))
        ctx.close(); b.close()

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--css", default=None)
    ap.add_argument("--tag", default="before")
    ap.add_argument("--w", type=int, default=390)
    ap.add_argument("--h", type=int, default=844)
    ap.add_argument("--shot", default=None)
    a = ap.parse_args()
    run(a.w, a.h, a.css, a.tag, a.shot)
