# -*- coding: utf-8 -*-
"""MB107' read-only live measurement against preview http://localhost:4275/.

Usage: python -X utf8 runs/W0-mb107/measure_residual.py --css game/src/ui/classic-v5-residual.css --out runs/W0-mb107/after.json
Without --css it measures the current preview baseline and writes before.json.
"""
import argparse
import datetime
import io
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

ROOT = Path(r"D:\项目\REA\REA\重构\老友粉店")
BASE = "http://localhost:4275"

INJECT_JS = r"""
() => {
  const s = window.__laoyou && window.__laoyou.state;
  if (!s) return {err: 'no __laoyou.state'};
  try {
    s.staff.roster = [
      {uid: 's1', templateId: 't1', name: '阿强', role: 'cook', skill: 62, wage: 180, fatigue: 95, resting: false, specialty: '火候'},
      {uid: 's2', templateId: 't2', name: '阿梅', role: 'server', skill: 38, wage: 120, fatigue: 58, resting: false},
      {uid: 's3', templateId: 't3', name: '小陆', role: 'prep', skill: 22, wage: 100, fatigue: 12, resting: true}
    ];
    s.staff.rally = {uid: 's1', at: s.day};
    s.months = [
      {month: 0, revenue: 18650, customers: 420, lost: 37, avgSat: 63.5, wages: 3200, rent: 1800, upkeep: 600, profit: 11950, target: 15000, grade: 'A', branchRevenue: 0, packRevenue: 0, retailRevenue: 0},
      {month: 1, revenue: 12400, customers: 310, lost: 88, avgSat: 54.2, wages: 3600, rent: 1800, upkeep: 700, profit: 5700, target: 15000, grade: 'C', branchCost: 2000, eventCash: -300, packRevenue: 420, retailRevenue: 180, contestPrize: 500, giftReceived: 200},
      {month: 2, revenue: 21300, customers: 505, lost: 9, avgSat: 71.8, wages: 4100, rent: 1800, upkeep: 800, profit: 13800, target: 20000, grade: 'B', branchRevenue: 3200, rivalGift: 150, eventCash: 400, contestPrize: 0}
    ];
    s.years = [{year: 1, revenue: 52350, customers: 1235, avgSat: 63.2, target: 180000, rating: 'C', bonus: 0, final: false}];
    s.events.log = [{day: 5, title: '房东来坐了一会儿', result: '人情 +1'}, {day: 9, title: '隔壁新开了一家粉店', result: '当日客流 -8%'}, {day: 12, title: '老街坊带了一篮酸笋', result: '酸笋 +2'}];
    s.pendingReport = {year: 1, rating: 'A', revenue: 52350, target: 180000, customers: 1235, avgSat: 63.2, bonus: 2000, final: false};
    window.__laoyou.refresh();
    return {ok: true};
  } catch (e) { return {err: String(e)}; }
}
"""

HELPERS = r"""
const parseC = c => { const m = /rgba?\(([^)]+)\)/.exec(c || ''); if (!m) return null; const p = m[1].split(',').map(x => parseFloat(x)); return {r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1}; };
const toHex = c => c ? '#' + [c.r, c.g, c.b].map(v => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, '0')).join('') : null;
const effBg = el => {
  const chain = []; let n = el;
  while (n && n.nodeType === 1) { chain.unshift(n); n = n.parentElement; }
  let c = {r: 255, g: 255, b: 255};
  for (const e of chain) {
    const bg = parseC(getComputedStyle(e).backgroundColor);
    if (bg && bg.a > 0) c = {r: c.r * (1 - bg.a) + bg.r * bg.a, g: c.g * (1 - bg.a) + bg.g * bg.a, b: c.b * (1 - bg.a) + bg.b * bg.a};
  }
  return c;
};
const lum = c => { const f = v => { v = v / 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b); };
const contrast = (a, b) => { const la = lum(a), lb = lum(b), hi = Math.max(la, lb), lo = Math.min(la, lb); return +((hi + 0.05) / (lo + 0.05)).toFixed(2); };
const info = el => {
  const cs = getComputedStyle(el);
  const fg = parseC(cs.color) || {r: 0, g: 0, b: 0, a: 1};
  const bg = effBg(el);
  return {
    cls: (el.className && typeof el.className === 'string') ? el.className : '',
    text: (el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 48),
    color: cs.color, colorHex: toHex(fg), bg: cs.backgroundColor, effBg: toHex(bg),
    contrast: contrast(fg, bg), opacity: cs.opacity,
    borderTop: cs.borderTopWidth + ' ' + cs.borderTopStyle + ' ' + cs.borderTopColor,
    borderBottom: cs.borderBottomWidth + ' ' + cs.borderBottomStyle + ' ' + cs.borderBottomColor,
    borderAll: cs.borderTopWidth + ' ' + cs.borderTopStyle + ' ' + cs.borderTopColor,
    boxShadow: cs.boxShadow, outline: cs.outlineWidth + ' ' + cs.outlineStyle + ' ' + cs.outlineColor,
    display: cs.display, fontSize: cs.fontSize,
  };
};
const pick = (root, sel, n) => [...root.querySelectorAll(sel)].filter(e => e.getClientRects().length).slice(0, n || 1).map(info);
"""

MEASURE_PANE_JS = r"""
(args) => {
  """ + HELPERS + r"""
  const pane = document.querySelector('#hud .modal .pane[data-pane="' + args.pane + '"]');
  if (!pane) return {err: 'no pane ' + args.pane};
  const out = {pane: args.pane, counts: {}};
  const one = (key, sel) => { const list = pick(pane, sel, 2); out[key] = list; };
  one('sechint', '.sechint', 6);
  out.sechintSplit = [...pane.querySelectorAll('.sechint')].filter(e => e.getClientRects().length).map(e => {
    const i = info(e); i.inSechd = !!e.closest('.sechd'); return i;
  }).slice(0, 12);
  one('lrow', '.lrow', 3);
  one('empty2', '.empty2', 2);
  one('nrow2', '.nrow2', 3);
  one('nrow2locked', '.nrow2.locked', 2);
  one('mpage', '.mpage', 2);
  one('tcard', '.tcard:not(.on)', 3);
  one('tcardOn', '.tcard.on', 2);
  one('mcellLock', '.mcell.lock', 2);
  one('mcellLockB', '.mcell.lock b', 2);
  one('mcellLockMlock', '.mcell.lock .mlock', 2);
  one('shopmap', '.shopmap', 1);
  one('shopmapSm', '.shopmap .sm', 2);
  one('smk', '.smlegend .smk', 2);
  one('pc', '.ptree .pc', 2);
  out.pcByClass = {};
  for (const c of ['pc blk', 'pc rec', 'pc can', 'pc on']) {
    out.pcByClass[c] = pick(pane, '.ptree .' + c.split(' ').join('.'), 2);
  }
  // border style census for the dotted/dashed targets in this pane
  out.lineCensus = {};
  for (const el of pane.querySelectorAll('.lrow, .empty2, .nrow2, .nrow2.locked, .mpage, .tcard')) {
    if (!el.getClientRects().length) continue;
    const cs = getComputedStyle(el);
    const key = el.className + ' | bt=' + cs.borderTopStyle + ' bb=' + cs.borderBottomStyle + ' | ' + cs.boxShadow;
    out.lineCensus[key] = (out.lineCensus[key] || 0) + 1;
  }
  return out;
}
"""

MEASURE_CHROME_JS = r"""
() => {
  """ + HELPERS + r"""
  return {
    skin: document.documentElement.getAttribute('data-classic-skin'),
    topbar: pick(document, '#topbar', 1),
    bottombar: pick(document, '#bottombar', 1),
  };
}
"""

MEASURE_PREFS_JS = r"""
() => {
  """ + HELPERS + r"""
  const root = document.querySelector('#hud .prefmodal');
  if (!root) return {err: 'no prefmodal'};
  const out = {};
  const one = (key, sel, n) => { out[key] = pick(root, sel, n || 1); };
  one('prefbox', '.prefbox', 1);
  one('prefhd', '.prefhd', 1);
  one('prefrow', '.prefrow', 4);
  one('prefrowDot', '.prefbody > .prefrow, [data-prefs-body] > .prefrow', 3);
  one('prefreset', '.prefrow.prefreset', 1);
  one('prefresetVal', '.prefrow.prefreset .prefval', 1);
  one('prefval', '.prefval', 3);
  one('prefvalOff', '.prefval.off', 2);
  one('prefvalStep', '.prefval.step', 2);
  one('prefhelp', '.prefhelp', 1);
  one('prefhelpRow', '.prefhelp .prefrow', 2);
  one('prefhd2', '.prefhd2', 2);
  one('prefhint', '.prefhint', 3);
  one('preffoot', '.preffoot', 1);
  one('prefname', '.prefname', 2);
  one('prefnote', '.prefnote', 2);
  one('prefclose', '.prefclose', 1);
  out.rowBorders = {};
  for (const el of root.querySelectorAll('.prefrow')) {
    const cs = getComputedStyle(el);
    const key = 'bb=' + cs.borderBottomWidth + ' ' + cs.borderBottomStyle + ' ' + cs.borderBottomColor + ' bt=' + cs.borderTopWidth + ' ' + cs.borderTopStyle + ' ' + cs.borderTopColor;
    out.rowBorders[key] = (out.rowBorders[key] || 0) + 1;
  }
  return out;
}
"""

LANDSCAPE_RECIPE_JS = r"""
() => {
  """ + HELPERS + r"""
  const body = document.querySelector('#hud .modal .modalbody');
  const pane = document.querySelector('#hud .modal .pane[data-pane="recipe"]');
  if (!body || !pane) return {err: 'no modalbody/recipe'};
  const br = body.getBoundingClientRect();
  const pr = pane.getBoundingClientRect();
  const offenders = [];
  for (const el of pane.querySelectorAll('*')) {
    if (!el.getClientRects().length) continue;
    const r = el.getBoundingClientRect();
    if (r.right > br.right + 0.5) {
      const cs = getComputedStyle(el);
      offenders.push({tag: el.tagName.toLowerCase(), cls: (el.className && typeof el.className === 'string') ? el.className : '', right: +r.right.toFixed(1), w: +r.width.toFixed(1), sw: el.scrollWidth, cw: el.clientWidth, display: cs.display, ws: cs.whiteSpace, grid: cs.gridTemplateColumns, ml: cs.marginLeft, mr: cs.marginRight});
    }
  }
  offenders.sort((a, b) => b.right - a.right);
  return {
    vw: innerWidth, vh: innerHeight,
    body: {sw: body.scrollWidth, cw: body.clientWidth, sh: body.scrollHeight, ch: body.clientHeight, overflowX: body.scrollWidth - body.clientWidth, right: +br.right.toFixed(1)},
    pane: {x: +pr.x.toFixed(1), right: +pr.right.toFixed(1), w: +pr.width.toFixed(1), sw: pane.scrollWidth, cw: pane.clientWidth},
    offenderCount: offenders.length,
    offenders: offenders.slice(0, 12),
    rcolNarrow: pick(pane, '.rcol.narrow', 1),
    subrows: [...pane.querySelectorAll('.rcol.narrow .subrow')].slice(0, 4).map(el => { const cs = getComputedStyle(el); const r = el.getBoundingClientRect(); return {right: +r.right.toFixed(1), w: +r.width.toFixed(1), grid: cs.gridTemplateColumns, kids: [...el.children].map(k => ({tag: k.tagName.toLowerCase(), text: (k.textContent || '').trim().slice(0, 12), w: +k.getBoundingClientRect().width.toFixed(1)}))}; }),
  };
}
"""


def enter(pg):
    pg.goto(f"{BASE}/?mode=classic&seed=11", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(900)


def dismiss_guide(pg):
    pg.evaluate("""() => {
      const trySel = s => { const b = document.querySelector(s); if (b && b.getClientRects().length) { b.click(); return true; } return false; };
      if (!trySel('#hud [data-guide-skip]')) trySel('#hud [data-guide-hide]');
      if (!document.querySelector('.guide') || !document.querySelector('.guide').getClientRects().length) return;
      for (const b of document.querySelectorAll('#hud button')) {
        const t = (b.textContent || '').trim();
        if ((t === '不用教了' || t === '先关掉') && b.getClientRects().length) { b.click(); break; }
      }
    }""")
    pg.wait_for_timeout(250)


def inject(pg, css_path):
    if css_path:
        pg.add_style_tag(path=str(css_path))
        pg.wait_for_timeout(150)


def desktop(pw, css_path):
    res = {"viewport": "1440x900 classic", "skin": None}
    b = pw.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    enter(pg)
    dismiss_guide(pg)
    inject(pg, css_path)
    res["skin"] = pg.evaluate("() => document.documentElement.getAttribute('data-classic-skin')")
    res["chrome"] = pg.evaluate(MEASURE_CHROME_JS)

    # settings modal first
    pg.evaluate("() => { const b = document.querySelector('[data-prefs]'); if (b) b.click(); }")
    pg.wait_for_selector("#hud .prefmodal .prefbox", state="visible", timeout=6000)
    pg.wait_for_timeout(300)
    res["prefs"] = pg.evaluate(MEASURE_PREFS_JS)
    pg.keyboard.press("Escape")
    pg.wait_for_timeout(300)

    pg.locator('#bottombar [data-tab="recipe"]').click()
    pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=10000)
    pg.wait_for_timeout(450)
    res["inject"] = pg.evaluate(INJECT_JS)
    pg.wait_for_timeout(400)

    panes = {}
    for pane in ["recipe", "staff", "shop", "perk", "contest", "collection", "ledger"]:
        pg.locator(f'.modalhd [data-tab2="{pane}"]').first.click()
        pg.wait_for_timeout(450)
        panes[pane] = pg.evaluate(MEASURE_PANE_JS, {"pane": pane})
    res["panes"] = panes
    res["pageerrors"] = errs
    b.close()
    return res


def landscape(pw, css_path):
    res = {"viewport": "844x390 classic mobile"}
    b = pw.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=2, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    enter(pg)
    dismiss_guide(pg)
    inject(pg, css_path)
    res["skin"] = pg.evaluate("() => document.documentElement.getAttribute('data-classic-skin')")
    tog = pg.locator("#phone-dock [data-dock-toggle]").first
    if tog.count():
        tog.click()
        pg.wait_for_timeout(450)
    res["dockTabs"] = pg.evaluate("""() => [...document.querySelectorAll('#phone-dock [data-tab]')].filter(e => e.getClientRects().length).map(e => e.dataset.tab)""")
    pg.locator('#phone-dock [data-tab="recipe"]').first.click()
    pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=6000)
    pg.wait_for_timeout(500)
    res["recipeFirstOpen"] = pg.evaluate(LANDSCAPE_RECIPE_JS)
    # click other 6 panes and back to recipe to check stability
    res["others"] = {}
    for pane in ["staff", "shop", "perk", "contest", "collection", "ledger"]:
        pg.locator(f'.modalhd [data-tab2="{pane}"]').first.click()
        pg.wait_for_timeout(380)
        res["others"][pane] = pg.evaluate("""() => { const b = document.querySelector('#hud .modal .modalbody'); return b ? {sw: b.scrollWidth, cw: b.clientWidth, ox: b.scrollWidth - b.clientWidth} : null; }""")
    res["pageerrors"] = errs
    b.close()
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--css", default="")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    css_path = str((ROOT / args.css).resolve()) if args.css else None
    out = {
        "at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "base": BASE,
        "css_injected": css_path,
    }
    with sync_playwright() as pw:
        out["desktop"] = desktop(pw, css_path)
        out["landscape"] = landscape(pw, css_path)
    out_path = (ROOT / args.out).resolve()
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    # compact console summary
    print("WROTE", out_path)
    print("pageerrors desktop/landscape:", out["desktop"]["pageerrors"], out["landscape"]["pageerrors"])
    lf = out["landscape"]["recipeFirstOpen"]
    print("landscape recipe modalbody overflowX:", lf.get("body", {}).get("overflowX"), "offenders:", lf.get("offenderCount"))


if __name__ == "__main__":
    main()
