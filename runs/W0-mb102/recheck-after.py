# -*- coding: utf-8 -*-
"""MB102′ recheck (read-only audit) of integrated classic-v5-deep.css / classic-v5-portrait.css.

Usage: python -X utf8 runs/W0-mb102/recheck-after.py [desktop|landscape|portrait|daily|all]
Writes recheck-part-<name>.json + recheck-*.png into runs/W0-mb102/.
No product files are touched.
"""
import json, sys, io, datetime
from pathlib import Path
from playwright.sync_api import sync_playwright

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

OUT = Path(r"D:\项目\REA\REA\重构\老友粉店\runs\W0-mb102")
BASE = "http://localhost:4266"
NOW = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

# --------------------------------------------------------------------------- #
# JS: pane census / item measure
# --------------------------------------------------------------------------- #
SCAN_JS = r"""
(args) => {
  const pane = args.pane, sels = args.sels || [];
  const root = document.querySelector('#hud .modal .pane[data-pane="' + pane + '"]');
  if (!root) return {err: 'no pane ' + pane};
  const vis = el => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && el.getClientRects().length > 0; };
  const parseC = c => { const m = /rgba?\(([^)]+)\)/.exec(c || ''); if (!m) return null; const p = m[1].split(',').map(x => parseFloat(x)); return {r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1}; };
  const toHex = c => '#' + [c.r, c.g, c.b].map(v => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, '0')).join('');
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
  const path = el => { let p = []; let n = el; while (n && n.nodeType === 1 && n !== root.parentElement && p.length < 5) { let s = n.tagName.toLowerCase(); if (n.className && typeof n.className === 'string') s += '.' + n.className.trim().split(/\s+/).slice(0, 3).join('.'); p.unshift(s); n = n.parentElement; } return p.join(' > '); };
  const rect = el => { const r = el.getBoundingClientRect(); return {x: +r.x.toFixed(1), y: +r.y.toFixed(1), w: +r.width.toFixed(1), h: +r.height.toFixed(1), right: +r.right.toFixed(1), bottom: +r.bottom.toFixed(1)}; };
  const info = el => {
    const cs = getComputedStyle(el); const fg = parseC(cs.color) || {r: 0, g: 0, b: 0, a: 1}; const bg = effBg(el);
    return {path: path(el), text: (el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 56),
      color: cs.color, colorHex: toHex(fg), effBg: toHex(bg), contrast: contrast(fg, bg), bg: cs.backgroundColor,
      fontSize: cs.fontSize, opacity: cs.opacity, disabled: !!el.disabled,
      borderTop: cs.borderTopWidth + ' ' + cs.borderTopStyle + ' ' + cs.borderTopColor,
      borderBottom: cs.borderBottomWidth + ' ' + cs.borderBottomStyle + ' ' + cs.borderBottomColor,
      borderLeft: cs.borderLeftWidth + ' ' + cs.borderLeftStyle + ' ' + cs.borderLeftColor,
      borderRight: cs.borderRightWidth + ' ' + cs.borderRightStyle + ' ' + cs.borderRightColor,
      boxShadow: cs.boxShadow, rect: rect(el)};
  };
  const out = {pane, vw: innerWidth, vh: innerHeight, items: {}, counts: {}, sandText: [], oldSandBorders: [], oldAmberBg: [], bbDist: {}, shadows: {}};
  for (const s of sels) {
    const els = Array.from(root.querySelectorAll(s)).filter(vis);
    out.counts[s] = els.length;
    out.items[s] = els.slice(0, 4).map(info);
  }
  const seen = {};
  const scrollEl = root.closest('.modalbody');
  out.scroll = scrollEl ? {sh: scrollEl.scrollHeight, ch: scrollEl.clientHeight, sw: scrollEl.scrollWidth, cw: scrollEl.clientWidth} : null;
  for (const el of [root].concat(Array.from(root.querySelectorAll('*')))) {
    if (!vis(el)) continue;
    const cs = getComputedStyle(el);
    for (const side of ['borderTopColor', 'borderRightColor', 'borderBottomColor', 'borderLeftColor']) {
      const v = cs[side];
      if (/^rgba?\(195,\s*173,\s*132/.test(v)) {
        const key = path(el) + '|' + side + '|' + v;
        if (!seen[key]) { seen[key] = 1; out.oldSandBorders.push({path: path(el), side, color: v, style: cs[side.replace('Color', 'Style')], width: cs[side.replace('Color', 'Width')], text: (el.textContent || '').trim().slice(0, 44)}); }
      }
    }
    if (/^rgba?\(255,\s*200,\s*69/.test(cs.backgroundColor)) {
      const key = 'amber|' + path(el) + '|' + cs.backgroundColor;
      if (!seen[key]) { seen[key] = 1; out.oldAmberBg.push({path: path(el), bg: cs.backgroundColor, text: (el.textContent || '').trim().slice(0, 44)}); }
    }
    if (cs.borderBottomStyle !== 'none' && cs.borderBottomWidth !== '0px') {
      const sig = cs.borderBottomWidth + ' ' + cs.borderBottomStyle + ' ' + cs.borderBottomColor;
      out.bbDist[sig] = (out.bbDist[sig] || 0) + 1;
    }
    if (cs.boxShadow && cs.boxShadow !== 'none') out.shadows[cs.boxShadow] = (out.shadows[cs.boxShadow] || 0) + 1;
    if (cs.color === 'rgb(201, 162, 107)' || cs.color === 'rgb(215, 197, 159)' || cs.color === 'rgb(138, 122, 99)' || cs.color === 'rgba(36, 28, 20, 0.45)') {
      const key = 'tan|' + path(el) + '|' + cs.color;
      if (!seen[key]) { seen[key] = 1; out.sandText.push(info(el)); }
    }
  }
  return out;
}
"""

PANE_SELS = {
    "recipe": [".lrow", ".empty2", ".beatbtn.off", ".beatbtn", ".beatmeter .bzone", ".beatmeter .bcore", ".beatfold", ".widebtn"],
    "staff": [".lrow", ".lrow.resting", ".lrow.locked", ".empty2", ".crewbox", ".rallybox", ".lbtns button", ".widebtn"],
    "shop": [".lrow", ".empty2", ".lmeta[style*=\"color\"]", ".shopmap", ".shopmap .sm", ".smk", ".dpick", ".pickbtn", ".lbtns button"],
    "perk": [".ptree", ".ptree .pc", ".ptree .pc.blk", ".ptree .pc.can", ".ptree .pc.on", ".empty2", ".pblock"],
    "contest": [".lrow", ".empty2", ".tgname", ".widebtn", ".lbtns button"],
    "collection": [".cchip", ".cchip.on", ".tgname", ".tcard", ".tcard.on", ".tcard .tprog", ".mcell", ".mcell.lock", ".mcell.lock b", ".mcell.lock .mlock", ".mcell.here", ".mcell .mplace",
                   ".nrow", ".nrow2", ".nrow2.locked", ".nrow2.locked .ntitle", ".nrow2.locked .nbody", ".nghd", ".trow2", ".trow2 .tdim2", ".trow2 .twhat", ".trow2 .tcells2",
                   ".mpage", ".mpage summary", ".mpage .mread", ".mpage .mgist", ".mpage .mbody"],
    "ledger": [".report", ".report .rt", ".report .rline", ".report .rline.strong", ".report .widebtn", ".lrow", ".lrow.compact", ".empty2", ".lsi"],
}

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


def enter(pg, mode="classic"):
    pg.goto(f"{BASE}/?mode={mode}&seed=11", wait_until="load", timeout=30000)
    if mode == "classic":
        pg.wait_for_selector(".sitecard", timeout=25000)
        pg.locator('[data-site="alley"]').click()
        pg.wait_for_selector("[data-chips] .chip", timeout=8000)
        pg.locator("[data-chips] .chip").first.click()
        pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
        pg.locator("[data-open]").click()
        pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
        pg.wait_for_timeout(900)


def dismiss_guide(pg):
    r = pg.evaluate("""() => {
      const hit = [];
      const trySel = s => { const b = document.querySelector(s); if (b && b.getClientRects().length) { b.click(); hit.push(s); return true; } return false; };
      if (!trySel('#hud [data-guide-skip]')) trySel('#hud [data-guide-hide]');
      if (!hit.length) {
        for (const b of document.querySelectorAll('#hud button')) {
          const t = (b.textContent || '').trim();
          if ((t === '不用教了' || t === '先关掉') && b.getClientRects().length) { b.click(); hit.push('text:' + t); break; }
        }
      }
      return hit;
    }""")
    pg.wait_for_timeout(250)
    return r


def shot(pg, name):
    pg.screenshot(path=str(OUT / name))
    return name


def scroll_to(pg, pane, sel, index=0, block="center"):
    ok = pg.evaluate("""(a) => {
      const root = document.querySelector('#hud .modal .pane[data-pane="' + a.pane + '"]');
      if (!root) return false;
      const els = Array.from(root.querySelectorAll(a.sel)).filter(e => e.getClientRects().length);
      const el = els[a.index || 0];
      if (!el) return false;
      el.scrollIntoView({block: a.block || 'center'});
      return true;
    }""", {"pane": pane, "sel": sel, "index": index, "block": block})
    pg.wait_for_timeout(250)
    return ok


def scan(pg, pane, sels=None):
    r = pg.evaluate(SCAN_JS, {"pane": pane, "sels": sels if sels is not None else PANE_SELS.get(pane, [])})
    try:
        r["kit"] = len(pg.evaluate(SCAN_JS, {"pane": pane, "sels": []}).get("sandText", []))
    except Exception:
        pass
    return r


def tab2(pg, name, wait=450):
    pg.locator(f'.modalhd [data-tab2="{name}"]').click()
    pg.wait_for_timeout(wait)


# --------------------------------------------------------------------------- #
def desktop(pw):
    res = {"at": NOW, "viewport": "1440x900 classic"}
    b = pw.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    enter(pg)
    res["guide_dismissed"] = dismiss_guide(pg)
    pg.locator('#bottombar [data-tab="recipe"]').click()
    pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=10000)
    pg.wait_for_timeout(500)
    res["skin"] = pg.evaluate("() => document.documentElement.dataset.classicSkin || null")
    res["tabs"] = pg.evaluate("""() => [...document.querySelectorAll('#hud .modal .modalhd [data-tab2]')].map(b => ({tab: b.dataset.tab2, text: b.innerText.trim(), vis: b.getClientRects().length > 0}))""")
    res["has_laoyou"] = pg.evaluate("() => typeof window.__laoyou + ':' + (window.__laoyou && !!window.__laoyou.state)")

    panes = {}

    # ---- recipe (default pane; live build has beat buttons directly, no [data-recipe-sub])
    panes["recipe"] = scan(pg, "recipe")
    res["recipe_has_sub"] = pg.evaluate("() => document.querySelectorAll('[data-recipe-sub], [data-rsubpane]').length")
    res["recipe_beat_disabled"] = pg.evaluate("""() => [...document.querySelectorAll('.pane[data-pane="recipe"] .beatbtn')].map(e => ({cls: e.className, text: (e.textContent||'').replace(/\\s+/g,' ').trim(), disabled: e.disabled, attrs: [...e.attributes].map(a=>a.name+'='+a.value).join(' ').slice(0,120)}))""")
    shot(pg, "recheck-desktop-recipe.png")
    pg.evaluate("() => { const b = document.querySelector('.modal .modalbody'); if (b) b.scrollTop = 0; }")
    pg.wait_for_timeout(200)
    # ---- recipe beat controls (D7): scroll disabled beat button into view
    scrolled = scroll_to(pg, "recipe", ".beatbtn.off", 0, "center")
    res["recipe_heat_scrolled"] = scrolled
    shot(pg, "recheck-desktop-recipe-beat.png")

    # ---- staff before injection
    tab2(pg, "staff")
    panes["staff_before"] = scan(pg, "staff")
    shot(pg, "recheck-desktop-staff-before.png")

    # ---- shop (D5 / D6)
    tab2(pg, "shop", 600)
    panes["shop"] = scan(pg, "shop")
    res["shop_quote_scroll"] = scroll_to(pg, "shop", '.lmeta[style*="color"]', 0, "center")
    shot(pg, "recheck-desktop-shop-quote.png")
    res["shop_map_scroll"] = scroll_to(pg, "shop", ".shopmap", 0, "center")
    shot(pg, "recheck-desktop-shop-map.png")
    res["shop_quote_inline_styles"] = pg.evaluate("""() => [...document.querySelectorAll('.pane[data-pane="shop"] .lmeta[style*="color"]')].filter(e => e.getClientRects().length).slice(0, 4).map(e => ({style: e.getAttribute('style'), text: (e.textContent||'').trim().slice(0, 30), color: getComputedStyle(e).color}))""")
    res["shop_quote_count"] = pg.evaluate("""() => document.querySelectorAll('.pane[data-pane="shop"] .lmeta[style*="color"]').length""")

    # ---- perk (D8)
    tab2(pg, "perk", 500)
    panes["perk"] = scan(pg, "perk")
    res["perk_scroll"] = scroll_to(pg, "perk", ".ptree", 0, "center")
    shot(pg, "recheck-desktop-perk.png")
    res["perk_pc"] = pg.evaluate("""() => {
      const p = document.querySelector('.pane[data-pane="perk"]'); if (!p) return null;
      const pcs = [...p.querySelectorAll('.ptree .pc')].filter(e => e.getClientRects().length);
      const info = e => { const c = getComputedStyle(e), r = e.getBoundingClientRect(); return {cls: e.className, text: (e.textContent||'').replace(/\\s+/g,' ').trim().slice(0, 24), shadow: c.boxShadow, border: c.borderTopWidth + ' ' + c.borderTopColor, bg: c.backgroundColor, color: c.color, w: +r.width.toFixed(1), h: +r.height.toFixed(1), x: +r.x.toFixed(1), right: +r.right.toFixed(1)}; };
      const blk = pcs.filter(e => /(^|\\s)(blk|lock|locked)(\\s|$)/.test(e.className) || (!e.classList.contains('can') && !e.classList.contains('on')));
      const tree = p.querySelector('.ptree'); const tr = tree.getBoundingClientRect(); const tc = getComputedStyle(tree);
      return {total: pcs.length, blkCount: blk.length, blk: blk.slice(0, 3).map(info), can: pcs.filter(e => e.classList.contains('can')).slice(0, 1).map(info), on: pcs.filter(e => e.classList.contains('on')).slice(0, 1).map(info),
        tree: {cols: tc.gridTemplateColumns, gap: tc.gap, w: +tr.width.toFixed(1), h: +tr.height.toFixed(1), sw: tree.scrollWidth, cw: tree.clientWidth, overflowX: tree.scrollWidth > tree.clientWidth + 1}};
    }""")

    # ---- contest
    tab2(pg, "contest", 450)
    panes["contest"] = scan(pg, "contest")
    shot(pg, "recheck-desktop-contest.png")

    # ---- collection (D4)
    tab2(pg, "collection", 550)
    panes["collection"] = scan(pg, "collection")
    pg.evaluate("() => { const b = document.querySelector('.modal .modalbody'); if (b) b.scrollTop = 0; }")
    pg.wait_for_timeout(200)
    shot(pg, "recheck-desktop-collection-top.png")
    res["coll_legend_scroll"] = scroll_to(pg, "collection", ".trow2", 0, "center")
    shot(pg, "recheck-desktop-collection-legend.png")
    res["coll_map_scroll"] = scroll_to(pg, "collection", ".mcell.lock", 0, "center")
    shot(pg, "recheck-desktop-collection-map.png")
    res["coll_manual_scroll"] = scroll_to(pg, "collection", "details.mpage", 0, "center")
    shot(pg, "recheck-desktop-collection-manual.png")

    # ---- ledger before injection
    tab2(pg, "ledger", 450)
    panes["ledger_before"] = scan(pg, "ledger")
    pg.evaluate("() => { const b = document.querySelector('.modal .modalbody'); if (b) b.scrollTop = 0; }")
    pg.wait_for_timeout(150)
    shot(pg, "recheck-desktop-ledger-before.png")
    res["ledger_buttons_before"] = pg.evaluate("""() => [...document.querySelectorAll('.pane[data-pane="ledger"] button, .pane[data-pane="ledger"] [data-act], .pane[data-pane="ledger"] [data-sub], .pane[data-pane="ledger"] [data-tab2]')].filter(e => e.getClientRects().length).map(e => ({tag: e.tagName, cls: e.className, act: e.getAttribute('data-act') || e.getAttribute('data-sub') || '', text: (e.textContent||'').trim().slice(0, 16)}))""")

    # ---- inject state (pendingReport / months / years / resting staff)
    res["inject"] = pg.evaluate(INJECT_JS)
    pg.wait_for_timeout(600)
    res["after_inject_has_report"] = pg.evaluate("() => !!document.querySelector('#hud .modal .pane[data-pane=\"ledger\"] .report')")
    # ledger may need re-render: re-click the ledger tab to force panel rebuild
    if not res["after_inject_has_report"]:
        try:
            tab2(pg, "recipe", 250)
            tab2(pg, "ledger", 450)
        except Exception as e:
            res["retab_err"] = str(e)
    res["ledger_after_inject_has_report"] = pg.evaluate("() => !!document.querySelector('#hud .modal .pane[data-pane=\"ledger\"] .report')")
    pg.evaluate("() => { const b = document.querySelector('.modal .modalbody'); if (b) b.scrollTop = 0; }")
    pg.wait_for_timeout(200)
    panes["ledger"] = scan(pg, "ledger")
    shot(pg, "recheck-desktop-ledger-report.png")
    res["ledger_months_scroll"] = scroll_to(pg, "ledger", ".lrow.compact", 0, "start")
    shot(pg, "recheck-desktop-ledger-months.png")

    # ---- staff after injection (D3)
    tab2(pg, "staff", 500)
    panes["staff"] = scan(pg, "staff")
    res["staff_resting_scroll"] = scroll_to(pg, "staff", ".lrow.resting", 0, "center")
    shot(pg, "recheck-desktop-staff-resting.png")
    res["staff_resting_info"] = pg.evaluate("""() => { const e = document.querySelector('.pane[data-pane="staff"] .lrow.resting'); if (!e) return null; const c = getComputedStyle(e); return {bg: c.backgroundColor, borderBottom: c.borderBottomWidth + ' ' + c.borderBottomStyle + ' ' + c.borderBottomColor, color: c.color, text: (e.textContent||'').replace(/\\s+/g,' ').trim().slice(0, 50)}; }""")

    res["panes"] = panes
    res["pageerrors"] = errs
    b.close()
    return res


# --------------------------------------------------------------------------- #
def landscape(pw):
    res = {"at": NOW, "viewport": "844x390 classic mobile"}
    b = pw.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=2, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    enter(pg)
    res["skin"] = pg.evaluate("() => document.documentElement.dataset.classicSkin || null")
    res["body_class"] = pg.evaluate("() => document.body.className")
    res["dock_before"] = pg.evaluate("""() => { const d = document.querySelector('#phone-dock'); if (!d) return null; const r = d.getBoundingClientRect(); return {cls: d.className, mode: d.dataset.mode || '', w: +r.width.toFixed(1), h: +r.height.toFixed(1), x: +r.x.toFixed(1), y: +r.y.toFixed(1), bottom: +r.bottom.toFixed(1)}; }""")
    shot(pg, "recheck-landscape-01-entered.png")
    # open dock
    tog = pg.locator("#phone-dock [data-dock-toggle]").first
    res["dock_toggle_count"] = pg.locator("#phone-dock [data-dock-toggle]").count()
    if res["dock_toggle_count"]:
        tog.click()
        pg.wait_for_timeout(450)
    res["dock_after"] = pg.evaluate("""() => { const d = document.querySelector('#phone-dock'); if (!d) return null; const r = d.getBoundingClientRect(); return {cls: d.className, mode: d.dataset.mode || '', w: +r.width.toFixed(1), h: +r.height.toFixed(1), x: +r.x.toFixed(1), y: +r.y.toFixed(1), bottom: +r.bottom.toFixed(1)}; }""")
    res["dock_tabs"] = pg.evaluate("""() => [...document.querySelectorAll('#phone-dock [data-tab]')].filter(e => e.getClientRects().length).map(e => { const r = e.getBoundingClientRect(); return {tab: e.dataset.tab, text: (e.textContent||'').trim().slice(0, 12), x: +r.x.toFixed(1), y: +r.y.toFixed(1), w: +r.width.toFixed(1), h: +r.height.toFixed(1), right: +r.right.toFixed(1), bottom: +r.bottom.toFixed(1)}; })""")
    shot(pg, "recheck-landscape-02-dock-open.png")

    MODAL_JS = r"""
    () => {
      const box = document.querySelector('#hud .modal .modalbox');
      if (!box) return {err: 'no modalbox'};
      const r = box.getBoundingClientRect();
      const body = box.querySelector('.modalbody');
      const tabs = box.querySelector('.mtabs');
      const tr = tabs ? tabs.getBoundingClientRect() : null;
      const close = box.querySelector('.mclose'); const cr = close ? close.getBoundingClientRect() : null;
      const br = body ? body.getBoundingClientRect() : null;
      const tabBtns = tabs ? [...tabs.querySelectorAll('button')].filter(b => b.getClientRects().length) : [];
      return {
        vw: innerWidth, vh: innerHeight, docW: document.documentElement.scrollWidth, docH: document.documentElement.scrollHeight,
        box: {x: +r.x.toFixed(1), y: +r.y.toFixed(1), w: +r.width.toFixed(1), h: +r.height.toFixed(1), right: +r.right.toFixed(1), bottom: +r.bottom.toFixed(1)},
        fits: r.x >= -1 && r.y >= -1 && r.right <= innerWidth + 1 && r.bottom <= innerHeight + 1,
        body: body ? {x: +br.x.toFixed(1), right: +br.right.toFixed(1), sw: body.scrollWidth, cw: body.clientWidth, sh: body.scrollHeight, ch: body.clientHeight, ox: body.scrollWidth > body.clientWidth + 1} : null,
        tabs: tabs ? {sw: tabs.scrollWidth, cw: tabs.clientWidth, x: +tr.x.toFixed(1), right: +tr.right.toFixed(1), w: +tr.width.toFixed(1), overflow: tabs.scrollWidth > tabs.clientWidth + 1, rightFits: tr.right <= innerWidth + 1, boxRightFits: tr.right <= r.right + 1,
          n: tabBtns.length, items: tabBtns.map(b => { const br2 = b.getBoundingClientRect(); const cs = getComputedStyle(b); const cx = br2.x + br2.width / 2, cy = br2.y + br2.height / 2; const top = document.elementFromPoint(cx, cy); return {tab: b.dataset.tab2 || '', text: (b.textContent||'').trim(), x: +br2.x.toFixed(1), right: +br2.right.toFixed(1), y: +br2.y.toFixed(1), bottom: +br2.bottom.toFixed(1), w: +br2.width.toFixed(1), h: +br2.height.toFixed(1), inViewport: br2.x >= 0 && br2.right <= innerWidth + 1 && br2.y >= 0 && br2.bottom <= innerHeight + 1, hitSelf: !!top && (top === b || b.contains(top)), fs: cs.fontSize}; }) } : null,
        close: cr ? {w: +cr.width.toFixed(1), h: +cr.height.toFixed(1)} : null,
        visiblePane: (() => { const p = [...box.querySelectorAll('.pane')].find(x => x.getClientRects().length); return p ? p.dataset.pane : null; })(),
      };
    }
    """

    # open a modal from dock: prefer shop, else recipe
    dock_tabs = [t["tab"] for t in (res["dock_tabs"] or [])]
    res["dock_tab_values"] = dock_tabs
    opener = "recipe" if "recipe" in dock_tabs else (dock_tabs[0] if dock_tabs else None)
    res["opener"] = opener
    tab_targets = ["recipe", "staff", "shop", "perk", "contest", "collection", "ledger"]
    tab_clicks = {}
    res["tabs_flow"] = {}
    if opener:
        pg.locator(f'#phone-dock [data-tab="{opener}"]').first.click()
        pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=6000)
        pg.wait_for_timeout(450)
        res["modal_open_measure"] = pg.evaluate(MODAL_JS)
        # click through ALL seven .mtabs buttons to verify each is clickable & opens the right pane
        for t in tab_targets:
            loc = pg.locator(f'.modalhd [data-tab2="{t}"]').first
            r = {"exists": loc.count() > 0}
            try:
                bb = loc.bounding_box()
                r["box"] = bb
                before = pg.evaluate(MODAL_JS).get("visiblePane")
                # elementFromPoint hit test
                r["hit"] = pg.evaluate("""(t) => { const b = document.querySelector('.modalhd [data-tab2="' + t + '"]'); if (!b) return null; const r = b.getBoundingClientRect(); const el = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); return {self: !!el && (el === b || b.contains(el) || el.contains(b)), tag: el ? el.tagName + '.' + el.className : null}; }""", t)
                loc.click(timeout=3000)
                pg.wait_for_timeout(380)
                m = pg.evaluate(MODAL_JS)
                r["after"] = {"visiblePane": m.get("visiblePane"), "fits": m.get("fits"), "box": m.get("box"), "tabsOverflow": (m.get("tabs") or {}).get("overflow"), "bodyOx": (m.get("body") or {}).get("ox")}
                if t in ("shop", "contest", "perk"):
                    r["full"] = m
                    shot(pg, f"recheck-landscape-tab-{t}.png")
                    if t == "perk":
                        res["perk_ptree"] = pg.evaluate(r"""() => {
                          const p = document.querySelector('#hud .modal .pane[data-pane="perk"]'); if (!p) return null;
                          const tree = p.querySelector('.ptree'); if (!tree) return null;
                          const tc = getComputedStyle(tree), tr = tree.getBoundingClientRect();
                          const pcs = [...tree.querySelectorAll('.pc')].filter(e => e.getClientRects().length);
                          const rects = pcs.map(e => { const r = e.getBoundingClientRect(); return {x: +r.x.toFixed(1), y: +r.y.toFixed(1), w: +r.width.toFixed(1), h: +r.height.toFixed(1), right: +r.right.toFixed(1), bottom: +r.bottom.toFixed(1), cls: e.className}; });
                          const cols = [...new Set(rects.map(r => Math.round(r.x)))].sort((a, b) => a - b);
                          const rows = [...new Set(rects.map(r => Math.round(r.y)))].sort((a, b) => a - b);
                          const maxRight = Math.max(...rects.map(r => r.right));
                          const minX = Math.min(...rects.map(r => r.x));
                          return {tree: {x: +tr.x.toFixed(1), right: +tr.right.toFixed(1), w: +tr.width.toFixed(1), h: +tr.height.toFixed(1), sw: tree.scrollWidth, cw: tree.clientWidth, cols: tc.gridTemplateColumns, fontSize: tc.fontSize, overflowX: tree.scrollWidth > tree.clientWidth + 1},
                            cells: pcs.length, columns: cols.length, colXs: cols.slice(0, 8), rows: rows.length,
                            cellOverflowRight: +(maxRight - tr.right).toFixed(1), cellOverflowLeft: +(tr.x - minX).toFixed(1), anyCellOutOfTree: rects.some(r => r.right > tr.right + 1 || r.x < tr.x - 1),
                            minCellW: Math.min(...rects.map(r => r.w)), maxCellW: Math.max(...rects.map(r => r.w)), sample: rects.slice(0, 3)};
                        }""")
                        shot(pg, "recheck-landscape-perk-top.png")
            except Exception as e:
                r["err"] = str(e)
            tab_clicks[t] = r
        res["tab_clicks"] = tab_clicks
    res["pageerrors"] = errs
    b.close()
    return res


# --------------------------------------------------------------------------- #
def portrait(pw):
    res = {"at": NOW, "viewport": "390x844 classic mobile (deep CSS hit + collection baseline only)"}
    b = pw.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    enter(pg)
    res["skin"] = pg.evaluate("() => document.documentElement.dataset.classicSkin || null")
    res["dims"] = pg.evaluate("() => ({innerW: innerWidth, innerH: innerHeight, docW: document.documentElement.scrollWidth, docH: document.documentElement.scrollHeight})")
    res["portrait_media"] = pg.evaluate("() => matchMedia('(orientation: portrait) and (max-width: 640px)').matches")
    # portrait css hits before opening a modal (stage controls)
    res["portrait_hits"] = pg.evaluate("""() => {
      const pick = (sel) => [...document.querySelectorAll(sel)].filter(e => e.getClientRects().length).slice(0, 2).map(e => { const c = getComputedStyle(e); const r = e.getBoundingClientRect(); return {sel, text: (e.textContent||'').trim().slice(0, 16), bg: c.backgroundColor, color: c.color, border: c.borderTopWidth + ' ' + c.borderTopStyle + ' ' + c.borderTopColor, shadow: c.boxShadow, w: +r.width.toFixed(1), h: +r.height.toFixed(1), fs: c.fontSize}; });
      return {cstep: pick('#hud > #cook .cookstage .cstep'), dishmore: pick('#hud > #cook .opdish .dishmore'), chip: pick('#hud > #tray .chips .chip'), pillLive: pick('#topbar button.pill.live')};
    }""")
    shot(pg, "recheck-portrait-01-entered.png")
    try:
        dismiss_guide(pg)
    except Exception as e:
        res["guide_err"] = str(e)
    pg.locator('#bottombar [data-tab="recipe"]').click()
    pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=8000)
    pg.wait_for_timeout(450)
    res["portrait_hits_modal"] = pg.evaluate("""() => { const t = document.querySelector('.modal .mtabs'); if (!t) return null; const c = getComputedStyle(t); const b = t.querySelector('button'); const bc = b ? getComputedStyle(b) : null; const r = t.getBoundingClientRect(); return {tabsGap: c.gap, tabsPadL: c.paddingLeft, tabFs: bc ? bc.fontSize : null, tabMinW: bc ? bc.minWidth : null, tabsSW: t.scrollWidth, tabsCW: t.clientWidth, tabsW: +r.width.toFixed(1)}; }""")
    shot(pg, "recheck-portrait-02-recipe.png")
    pg.locator('.modalhd [data-tab2="collection"]').click()
    pg.wait_for_timeout(550)
    res["collection_baseline"] = pg.evaluate(r"""() => {
      const p = document.querySelector('#hud .modal .pane[data-pane="collection"]'); if (!p) return null;
      const body = p.closest('.modalbody'); const bR = body.getBoundingClientRect();
      const g = (sel) => { const e = p.querySelector(sel); if (!e) return null; const c = getComputedStyle(e), r = e.getBoundingClientRect(); return {x: +r.x.toFixed(1), right: +r.right.toFixed(1), w: +r.width.toFixed(1), h: +r.height.toFixed(1), bg: c.backgroundColor, color: c.color, border: c.borderTopWidth + ' ' + c.borderTopColor, fs: c.fontSize}; };
      const trow = p.querySelector('.trow2'), twhat = p.querySelector('.trow2 .twhat');
      const tr = trow ? trow.getBoundingClientRect() : null, wr = twhat ? twhat.getBoundingClientRect() : null;
      const sums = [...p.querySelectorAll('details.mpage > summary')].map(e => { const r = e.getBoundingClientRect(); const c = getComputedStyle(e); return {w: +r.width.toFixed(1), h: +r.height.toFixed(1), y: +r.y.toFixed(1), fs: c.fontSize, cursor: c.cursor}; });
      return {body: {x: +bR.x.toFixed(1), right: +bR.right.toFixed(1), w: +bR.width.toFixed(1), sw: body.scrollWidth, cw: body.clientWidth, sh: body.scrollHeight, ch: body.clientHeight, ox: body.scrollWidth > body.clientWidth + 1},
        trow: tr ? {x: +tr.x.toFixed(1), right: +tr.right.toFixed(1), w: +tr.width.toFixed(1), h: +tr.height.toFixed(1), overflowRight: +(tr.right - bR.right).toFixed(1)} : null,
        twhat: wr ? {x: +wr.x.toFixed(1), right: +wr.right.toFixed(1), w: +wr.width.toFixed(1), h: +wr.height.toFixed(1), ws: getComputedStyle(twhat).whiteSpace, color: getComputedStyle(twhat).color, overflowRight: +(wr.right - bR.right).toFixed(1)} : null,
        summaryCount: sums.length, summaryFirst: sums.slice(0, 3), summaryMinH: sums.length ? Math.min(...sums.map(s => s.h)) : null,
        deepHits: {cchip: g('.cchip'), cchipOn: g('.cchip.on'), tgname: g('.tgname'), tcard: g('.tcard'), tcardOn: g('.tcard.on'), mcellLock: g('.mcell.lock'), mlock: g('.mcell.lock .mlock'), mcellHere: g('.mcell.here'), tdim2: g('.trow2 .tdim2'), tWhat: g('.trow2 .twhat'), mpage: g('.mpage'), mread: g('.mpage .mread'), mgist: g('.mpage .mgist')}};
    }""")
    pg.evaluate("() => { const b = document.querySelector('.modal .modalbody'); if (b) b.scrollTop = 0; }")
    pg.wait_for_timeout(200)
    shot(pg, "recheck-portrait-03-collection-top.png")
    res["portrait_legend_scroll"] = scroll_to(pg, "collection", ".trow2", 0, "center")
    shot(pg, "recheck-portrait-04-collection-legend.png")
    res["portrait_manual_scroll"] = scroll_to(pg, "collection", "details.mpage", 0, "start")
    shot(pg, "recheck-portrait-05-collection-manual.png")
    res["pageerrors"] = errs
    b.close()
    return res


# --------------------------------------------------------------------------- #
DAILY_RULE_JS = r"""
() => {
  const skin = document.documentElement.getAttribute('data-classic-skin');
  const out = {skinAttr: skin, skinDataset: document.documentElement.dataset.classicSkin || null, rules: 0, rulesInMatchingMedia: 0, matchedElements: 0, mediaPortrait: matchMedia('(orientation: portrait) and (max-width: 640px)').matches, samples: [], matchedRuleSamples: []};
  const checkSel = (sel, mediaOk) => {
    out.rules++;
    if (mediaOk) out.rulesInMatchingMedia++;
    // split top-level commas (our rules' selectors have no commas inside :is()/:where() for the skin-prefixed ones)
    const parts = sel.split(',');
    let n = 0;
    for (const p of parts) {
      const p2 = p.trim();
      if (!p2) continue;
      try { n += document.querySelectorAll(p2).length; } catch (e) {}
    }
    if (n > 0) { out.matchedElements += n; if (out.matchedRuleSamples.length < 8) out.matchedRuleSamples.push({sel: sel.slice(0, 140), n}); }
  };
  const walk = (rules, mediaOk) => {
    for (const r of rules) {
      if (r.cssRules && r.conditionText !== undefined) { // CSSMediaRule
        let m = true; try { m = matchMedia(r.conditionText).matches; } catch (e) {}
        walk(r.cssRules, mediaOk && m);
      } else if (r.selectorText && r.selectorText.indexOf('data-classic-skin') >= 0) {
        checkSel(r.selectorText, mediaOk);
      } else if (r.cssRules) {
        walk(r.cssRules, mediaOk);
      }
    }
  };
  for (const ss of document.styleSheets) {
    let rs = null; try { rs = ss.cssRules; } catch (e) { continue; }
    if (rs) walk(rs, true);
  }
  // sample computed styles of deep-CSS targets if present
  const sample = (sel) => { const e = document.querySelector(sel); if (!e) return null; const c = getComputedStyle(e); const r = e.getBoundingClientRect(); return {sel, text: (e.textContent||'').replace(/\s+/g,' ').trim().slice(0, 24), bg: c.backgroundColor, color: c.color, borderBottom: c.borderBottomWidth + ' ' + c.borderBottomStyle + ' ' + c.borderBottomColor, boxShadow: c.boxShadow, w: +r.width.toFixed(1), h: +r.height.toFixed(1)}; };
  out.samples = ['.lrow', '.empty2', '.report', '.cchip', '.beatbtn.off', '.lmeta[style*="color"]', '#hud > #cook .cookstage .cstep', '#topbar button.pill.live', '.mtabs'].map(sample);
  out.counts = {}; for (const s of ['.lrow', '.empty2', '.report', '.cchip', '.beatbtn.off', '.lmeta[style*="color"]', '.cstep', '.mtabs', '#hud']) { out.counts[s] = document.querySelectorAll(s).length; }
  out.bodyClass = document.body ? document.body.className : null;
  out.doc = {w: innerWidth, h: innerHeight, docW: document.documentElement.scrollWidth, docH: document.documentElement.scrollHeight};
  return out;
}
"""


def daily(pw):
    res = {"at": NOW, "viewport": "390x844 daily mobile"}
    b = pw.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(f"{BASE}/?mode=daily&seed=11", wait_until="load", timeout=30000)
    pg.wait_for_timeout(2500)
    res["url"] = pg.url
    res["rules"] = pg.evaluate(DAILY_RULE_JS)
    shot(pg, "recheck-daily-390.png")
    res["pageerrors"] = errs
    b.close()
    return res


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    with sync_playwright() as pw:
        for name, fn in (("desktop", desktop), ("landscape", landscape), ("portrait", portrait), ("daily", daily)):
            if which not in ("all", name):
                continue
            try:
                r = fn(pw)
            except Exception as e:
                import traceback
                r = {"err": str(e), "tb": traceback.format_exc()}
            (OUT / f"recheck-part-{name}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
            print("PART", name, "OK" if "err" not in r else "ERR " + str(r.get("err")))


if __name__ == "__main__":
    main()
