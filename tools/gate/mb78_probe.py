# -*- coding: utf-8 -*-
"""批 MB78′（副窗2）· 手机单操作卡探针（P1349–P1353）。

真界面（Chromium，dev 4252）：
  四档手机竖屏（360×800 / 375×667 / 390×844 / 430×932）+ 两档桌面/平板回归（1440×900 / 768×1024）。
  prep：进门 → 收引导 → skip 引导 → 等瞬态 toast 退场；open：点 [data-openpill] 等 1.9s。
判据：
  a 单操作卡：#cook 96 / #right 48 / #tray 48；#float 不显示；opdish 里有正文/等级/详情/短读，源节点没复制
  b 四步按钮：4 枚 button.cstep，44×44，同一行、命中自身、点完只弹 toast 不改状态
  c 详情叠层：点 [data-dish-more] → #cook.dish-open 盖在场景上（z 80），四维/经济/九档/行情齐全；点外/Esc 可收
  d 候餐摘要：一行「候餐 n/m · 满意 x · 热卖 y%」与隐藏源钩子同源；点开成叠层（z 82）看顾客/排队/满意/热卖；
    点外/Esc 可收
  e 浇头一行：「浇头 n/m」+ 横滑料名同一行；料名 44 地板；可横滑
  f 场景预算：--pd-canvas-h 占满 304 以外全部高度（360×800：prep ≥430 / open ≥482）；canvas 等比 cover 铺满不拉长
  g 计数：MB77 MEASURE 口径（排除瞬态 #toasts）；360×800 prep textEls≤34、各档 ≤36；
    核心控件（去 chips/页码）≤12、全量 ≤24
  h 无重叠：块与块不叠（>2×2）；可见可点中央命中自身；无横向溢出
  i 桌面对照：四张卡 rect 与 HEAD 的 mb74 证据一致（±tol）；新节点桌面 display:none；节点搬回原位
  j aria：详情键/摘要键 aria-expanded 同步；四步按钮有 title
  z 树/模拟未动/页面报错

用法：
  python -X utf8 tools/gate/mb78_probe.py --url http://localhost:4252/
  python -X utf8 tools/gate/mb78_probe.py --url http://localhost:4252/ --mutate budget
  python -X utf8 tools/gate/mb78_probe.py --url http://localhost:4252/ --mutate overlap
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
EVID = GAME / "data" / "evidence" / "mb78-2026-12-20"
EVID.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(HERE))

from playwright.sync_api import sync_playwright  # noqa: E402
import probe_tree  # noqa: E402
import probe_watchdog  # noqa: E402
import dev_guard  # noqa: E402

URL = os.environ.get("PW_URL", "http://localhost:4252/")
needs_dev_server = True

SEED_NOW_MS = 1766000000000
SEED_INIT = (
    "(() => { const real = Date.now; Date.now = () => %d; "
    "window.__mb78NowReal = () => { Date.now = real; }; })()" % SEED_NOW_MS
)

PHONES = [(360, 800), (375, 667), (390, 844), (430, 932)]
DESKTOPS = [(1440, 900), (768, 1024)]

# 桌面基线取 HEAD（main@508650f3 的 mb74 证据 mb74-probe.json → results[vg][state].cards[card].rect）。
DESKTOP_BASE = {
    "1440x900": {
        "prep": {"#cook": [129.4, 464.1, 206.3, 161.7], "#float": [804.4, 75.0, 222.7, 198.9],
                 "#right": [1104.4, 72.6, 206.3, 642.7], "#tray": [354.4, 583.6, 736.0, 192.2]},
        "open": {"#cook": [129.4, 464.1, 206.3, 185.5], "#float": [804.4, 75.0, 222.7, 198.9],
                 "#right": [1104.4, 72.6, 206.3, 798.6], "#tray": [354.4, 583.6, 736.0, 192.2]},
    },
    "768x1024": {
        "prep": {"#cook": [6.0, 521.0, 132.0, 137.3], "#float": [438.0, 272.0, 142.5, 216.1],
                 "#right": [630.0, 270.5, 132.0, 485.4], "#tray": [150.0, 579.5, 471.0, 141.0]},
        "open": {"#cook": [6.0, 521.0, 132.0, 177.8], "#float": [438.0, 272.0, 142.5, 216.1],
                 "#right": [630.0, 270.5, 132.0, 523.5], "#tray": [150.0, 579.5, 471.0, 141.0]},
    },
}
DESKTOP_TOL = 0.8

ALLOWED_SRC = {
    "game/src/ui/hud.ts", "game/src/ui/hud.css", "game/src/ui/hud.responsive.css", "game/src/ui/mobile.css",
}
FORBIDDEN_PREFIX = (
    "game/src/sim/", "game/src/data/", "game/src/render/", "game/src/ui/panels/", "game/src/ui/panels-mobile.css",
)

ROWS = []
PAGE_ERRORS = []
ALL = {}

MEASURE = r"""
(checkBlocks) => {
  const VW = innerWidth, VH = innerHeight;
  const q = (s, r) => (r || document).querySelector(s);
  const qa = (s, r) => Array.from((r || document).querySelectorAll(s));
  const R = (el) => { if (!el) return null; const b = el.getBoundingClientRect(); return {x:+b.x.toFixed(1), y:+b.y.toFixed(1), w:+b.width.toFixed(1), h:+b.height.toFixed(1), r:+b.right.toFixed(1), b:+b.bottom.toFixed(1)}; };
  const cs = (el) => el ? getComputedStyle(el) : null;
  const disp = (el) => { if (!el) return 'missing'; const c = cs(el); if (c.display === 'none' || c.visibility === 'hidden') return 'none'; return el.getClientRects().length ? c.display : 'none'; };
  const inVp = (b) => b.right > 0 && b.bottom > 0 && b.left < VW && b.top < VH;
  const vis = (el) => { if (!el) return false; const c = cs(el); if (c.display === 'none' || c.visibility === 'hidden' || parseFloat(c.opacity || '1') <= 0.05) return false; const b = el.getBoundingClientRect(); return b.width >= 1 && b.height >= 1 && inVp(b); };
  const hitStrict = (el) => { if (!el) return false; const b = el.getBoundingClientRect(); const x = Math.min(Math.max(b.left + b.width/2, 0.5), VW - 0.5); const y = Math.min(Math.max(b.top + b.height/2, 0.5), VH - 0.5); const h = document.elementFromPoint(x, y); return !!h && (h === el || el.contains(h)); };
  const clipOk = (el) => { const b = el.getBoundingClientRect(); const x = b.left + b.width / 2, y = b.top + b.height / 2; if (x < 0 || x > VW || y < 0 || y > VH) return false; let p = el.parentElement; while (p && p !== document.body && p !== de) { const c = cs(p); if (/(auto|scroll|hidden|clip)/.test(c.overflowX + ' ' + c.overflowY)) { const pr = p.getBoundingClientRect(); if (x < pr.left || x > pr.right || y < pr.top || y > pr.bottom) return false; } p = p.parentElement; } return true; };
  const tx = (el) => el ? (el.textContent || '').replace(/\s+/g, ' ').trim() : '';
  const de = document.documentElement;
  const cards = {};
  for (const id of ['#topbar','#openpill','#game','#cook','#right','#tray','#float','#bottombar']) {
    const el = q(id);
    cards[id] = el ? {rect: R(el), vis: vis(el), disp: disp(el)} : null;
  }
  const cv = q('#game canvas');
  const canvas = cv ? {rect: R(cv), bw: cv.width, bh: cv.height, fit: cs(cv).objectFit, pos: cs(cv).objectPosition, disp: disp(cv)} : null;
  const cook = q('#cook'), right = q('#right'), tray = q('#tray'), floatEl = q('#float');
  const opDish = q('[data-opdish]');
  const grade = q('[data-taste-grade]');
  const dm = q('[data-dish-more]');
  const cn = q('[data-cooknow]');
  const rm = q('[data-right-more]');
  const rs = q('[data-right-sum]');
  const top = {
    pdate: {vis: vis(q('[data-pdate]')), text: tx(q('[data-pdate]')), disp: disp(q('[data-pdate]'))},
    dateVis: vis(q('#topbar .date')),
    cashKVis: vis(q('#topbar .stat:has([data-cash]) .k')),
    ratingKVis: vis(q('#topbar .stat:has([data-stars]) .k')),
    openpill: {rect: R(q('#openpill')), vis: vis(q('#openpill')), text: tx(q('#openpill'))},
  };
  const subEl = opDish ? opDish.querySelector('[data-subs]') : null;
  const ecoEl = opDish ? opDish.querySelector('[data-econ]') : null;
  const tierEl = opDish ? opDish.querySelector('[data-tiers]') : null;
  const mktEl = opDish ? opDish.querySelector('[data-market]') : null;
  const op = {
    dishVis: vis(opDish), dishDisp: disp(opDish), dishRect: R(opDish), dishKids: opDish ? opDish.children.length : 0,
    gradeVis: vis(grade), gradeText: tx(grade), gradeDisp: disp(grade),
    dmRect: R(dm), dmVis: vis(dm), dmHit: hitStrict(dm), dmText: tx(dm), dmAria: dm ? dm.getAttribute('aria-expanded') : null,
    dmParent: dm && dm.parentElement ? (dm.parentElement.className || dm.parentElement.id || dm.parentElement.tagName) : null,
    cnRect: R(cn), cnVis: vis(cn), cnText: tx(cn),
    cnParent: cn && cn.parentElement ? (cn.parentElement.className || cn.parentElement.id || cn.parentElement.tagName) : null,
    cnAfterBar: !!(cn && cn.previousElementSibling && cn.previousElementSibling.classList.contains('cookbar')),
    t1: tx(q('#cook .opdish .t1')),
    subs: {vis: vis(subEl), text: tx(subEl)},
    econ: {vis: vis(ecoEl), text: tx(ecoEl)},
    tierVis: vis(tierEl), tierRows: tierEl ? tierEl.querySelectorAll('.trow').length : 0, tierText: tx(tierEl),
    mktVis: vis(mktEl), mktText: tx(mktEl),
    floatBodyParent: (() => { const fb = q('#float > div'); return fb && fb.parentElement ? (fb.parentElement.id || fb.parentElement.className) : null; })(),
    floatDishParent: (() => { const fd = q('#float [data-dish-more]'); return fd && fd.parentElement ? (fd.parentElement.id || fd.parentElement.className) : null; })(),
    floatDisp: disp(floatEl),
    floatCls: floatEl ? floatEl.className : '',
    floatTierVis: vis(q('#float [data-tiers]')), floatTierRows: q('#float [data-tiers]') ? q('#float [data-tiers]').querySelectorAll('.trow').length : 0,
    floatMktVis: vis(q('#float [data-market]')),
    floatDmText: tx(document.querySelector('#float [data-dish-more]')), floatDmAria: (() => { const b = document.querySelector('#float [data-dish-more]'); return b ? b.getAttribute('aria-expanded') : null; })(),
    floatTierText: tx(q('#float [data-tiers]')),
  };
  const steps = qa('[data-cook-step]').map((el) => ({i: el.getAttribute('data-cook-step'), tag: el.tagName, cls: el.className, rect: R(el), vis: vis(el), hit: hitStrict(el), text: tx(el), title: el.getAttribute('title') || ''}));
  const fz = qa('#right .fzbtn').map((el) => ({text: tx(el), rect: R(el), vis: vis(el), hit: hitStrict(el), disabled: el.disabled}));
  const r = {
    rect: R(right), cls: right ? right.className : '', vis: vis(right), z: right ? cs(right).zIndex : '',
    moreRect: R(rm), moreVis: vis(rm), moreHit: hitStrict(rm), moreAria: rm ? rm.getAttribute('aria-expanded') : null,
    sumText: tx(rs),
    ttl: {vis: vis(q('#right .ttl')), disp: disp(q('#right .ttl'))},
    custlist: {vis: vis(q('#right .custlist')), disp: disp(q('#right .custlist'))},
    queueRow: {vis: vis(q('#right .row.queue:not(.sat)')), disp: disp(q('#right .row.queue:not(.sat)'))},
    satRow: {vis: vis(q('#right .row.queue.sat')), disp: disp(q('#right .row.queue.sat'))},
    caprowVis: vis(q('#right .caprow')),
    frenzy: {vis: vis(q('#right .frenzy')), disp: disp(q('#right .frenzy')), text: tx(q('#right .fztxt'))},
    queue: tx(q('[data-queue]')), sat: tx(q('[data-sat]')), fzbtns: fz,
    sw: right ? right.scrollWidth : 0, cw: right ? right.clientWidth : 0, sh: right ? right.scrollHeight : 0, ch: right ? right.clientHeight : 0,
  };
  const ttlLong = q('#tray .trayttl-long'), lead = q('#tray .trayttl-lead'), tc = q('[data-topcount]'), chipsBox = q('#tray .chips');
  const chips = qa('#tray .chips .chip').map((el) => {
    const b = el.getBoundingClientRect();
    const ci = clipOk(el);
    return {text: tx(el), rect: R(el), vis: vis(el), hit: hitStrict(el), centerIn: ci, tapHit: ci && hitStrict(el), cy: +(b.top + b.height / 2).toFixed(1)};
  });
  const tr = {
    rect: R(tray), vis: vis(tray), leadVis: vis(lead), longVis: vis(ttlLong), longDisp: disp(ttlLong),
    tcVis: vis(tc), tcText: tx(tc), chipsRect: R(chipsBox), ttlRect: R(q('#tray .trayttl')),
    sw: chipsBox ? chipsBox.scrollWidth : 0, cw: chipsBox ? chipsBox.clientWidth : 0, sl: chipsBox ? chipsBox.scrollLeft : 0,
    sh: chipsBox ? chipsBox.scrollHeight : 0, ch: chipsBox ? chipsBox.clientHeight : 0, traySh: tray ? tray.scrollHeight : 0, trayCh: tray ? tray.clientHeight : 0,
    chips,
  };
  const overlay = {
    cookOpen: !!(cook && cook.classList.contains('dish-open')),
    rightOpen: !!(right && right.classList.contains('open')),
    cookDisp: disp(cook), cookRect: R(cook), cookZ: cook ? cs(cook).zIndex : '',
    cookScroll: cook ? {sh: cook.scrollHeight, ch: cook.clientHeight, oy: cs(cook).overflowY} : null,
    rightScroll: right ? {sh: right.scrollHeight, ch: right.clientHeight, oy: cs(right).overflowY} : null,
    hitAtCookCenter: (() => { if (!cook || !vis(cook)) return null; const b = cook.getBoundingClientRect(); const x = Math.min(Math.max(b.left + b.width / 2, 0.5), VW - 0.5); const y = Math.min(Math.max(b.top + Math.min(b.height / 2, 120), 0.5), VH - 0.5); const h = document.elementFromPoint(x, y); return !!h && (h === cook || cook.contains(h)); })(),
    hitAtRightCenter: (() => { if (!right || !vis(right)) return null; const b = right.getBoundingClientRect(); const x = Math.min(Math.max(b.left + b.width / 2, 0.5), VW - 0.5); const y = Math.min(Math.max(b.top + 40, 0.5), VH - 0.5); const h = document.elementFromPoint(x, y); return !!h && (h === right || right.contains(h)); })(),
  };
  // 计数：MB77 MEASURE 口径 + 批 MB78′ 排除瞬态 #toasts
  let textEls = 0, textNodes = 0; const textNames = [];
  for (const el of qa('#hud *')) {
    if (el.closest('#toasts')) continue;
    if (!vis(el)) continue;
    let n = 0;
    for (const ch of el.childNodes) { if (ch.nodeType === 3 && (ch.textContent || '').trim()) n++; }
    if (!n) continue;
    textEls++; textNodes += n;
    if (textNames.length < 70) textNames.push((el.id ? '#' + el.id : el.tagName.toLowerCase() + (typeof el.className === 'string' && el.className ? '.' + el.className.split(/\s+/)[0] : '')) + '=' + tx(el).slice(0, 12));
  }
  const SEL = '#hud button,#hud a,#hud input,#hud select,#hud textarea,#hud summary,#hud [role="button"],#hud [data-tab],#hud [data-top],#hud [data-cook-step],#hud [data-dish-more],#hud [data-right-more],#hud [data-openpill],#hud [data-hud-data]';
  const inter = qa(SEL);
  const seen = new Set(); const clickNames = [];
  for (const el of inter) {
    if (seen.has(el)) continue; seen.add(el);
    if (el.closest('#toasts')) continue;
    if (!vis(el)) continue;
    if (!hitStrict(el)) continue;
    let nm = el.tagName.toLowerCase() + '«' + tx(el).slice(0, 12) + '»';
    if (el.closest('#tray .chips')) nm = '[data-top=…]';
    else if (el.hasAttribute('data-tab')) nm = '[data-tab="' + el.getAttribute('data-tab') + '"]';
    else if (el.hasAttribute('data-cook-step')) nm = '[data-cook-step="' + el.getAttribute('data-cook-step') + '"]';
    clickNames.push(nm);
  }
  const core = clickNames.filter((n) => !n.startsWith('[data-top=') && !n.startsWith('[data-tab='));
  const counts = {textEls, textNodes, clicks: clickNames.length, core: core.length, clickNames, textNames};
  const blocks = ['#topbar', '#openpill', '#game', '#cook', '#right', '#tray', '#bottombar'];
  const bl = [];
  for (const id of blocks) { const el = q(id); if (el && vis(el)) bl.push([id, el, el.getBoundingClientRect()]); }
  const blockOvs = [];
  if (checkBlocks) {
    for (let i = 0; i < bl.length; i++) for (let j = i + 1; j < bl.length; j++) {
      const a = bl[i], b = bl[j];
      if (a[1].contains(b[1]) || b[1].contains(a[1])) continue;
      const w = Math.min(a[2].right, b[2].right) - Math.max(a[2].left, b[2].left);
      const h = Math.min(a[2].bottom, b[2].bottom) - Math.max(a[2].top, b[2].top);
      if (w > 2 && h > 2) blockOvs.push([a[0], b[0], +w.toFixed(1), +h.toFixed(1)]);
    }
  }
  const blocked = [];
  for (const el of inter) {
    if (el.closest('#toasts')) continue;
    if (!vis(el)) continue;
    // 被横滑容器裁掉中央点一半的控件（浇头右缘/左缘）不算被挡：玩家点它露出来的那半边。
    if (!clipOk(el)) continue;
    if (!hitStrict(el)) blocked.push(el.tagName.toLowerCase() + '«' + tx(el).slice(0, 12) + '»');
  }
  const docScroll = {sw: de.scrollWidth, cw: de.clientWidth};
  return {vw: VW, vh: VH, stage: de.dataset.stage || '', hudOpen: de.dataset.hudOpen || '', cards, canvas, top, op, steps, right: r, tray: tr, overlay, counts, blockOvs, blocked, docScroll};
}
"""


def check(name, ok, detail=""):
    ok = bool(ok)
    ROWS.append({"name": name, "ok": ok, "detail": str(detail)[:1200]})
    print(("PASS " if ok else "FAIL ") + name + (" · " + str(detail) if detail else ""), flush=True)
    return ok


def js_click(pg, sel):
    return pg.evaluate("(s) => { const el = document.querySelector(s); if (!el) return false; el.click(); return true; }", sel)


def boot(pg):
    pg.goto(URL, wait_until="load", timeout=30000)
    deadline = time.time() + 25
    while time.time() < deadline:
        try:
            pg.evaluate("window.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))")
            c = pg.locator("#game canvas")
            if c.count() and c.first.is_visible():
                break
        except Exception:
            pass
        pg.wait_for_timeout(250)
    pg.wait_for_timeout(500)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.evaluate("window.__mb78NowReal && window.__mb78NowReal()")


def enter(pg):
    js_click(pg, '[data-site="alley"]')
    pg.wait_for_timeout(250)
    js_click(pg, "[data-chips] .chip")
    pg.wait_for_timeout(250)
    pg.wait_for_function("() => { const b = document.querySelector('[data-open]'); return !!b && !b.disabled; }", timeout=10000)
    js_click(pg, "[data-open]")
    pg.wait_for_function("() => !document.querySelector('.setup')", timeout=15000)
    pg.wait_for_timeout(700)


def ctx_for(browser, w, h, mobile):
    ctx = browser.new_context(
        viewport={"width": w, "height": h},
        device_scale_factor=2 if mobile else 1,
        is_mobile=mobile,
        has_touch=mobile,
        user_agent=("Mozilla/5.0 (Linux; Android 12; Pixel 6) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36" if mobile else None),
    )
    ctx.add_init_script(SEED_INIT)
    return ctx


def to_steady(pg):
    if pg.locator("[data-guide-hide]").count() and pg.locator("[data-guide-hide]").first.is_visible():
        js_click(pg, "[data-guide-hide]")
        pg.wait_for_timeout(400)
    if pg.locator("[data-guide-skip]").count():
        js_click(pg, "[data-guide-skip]")
        pg.wait_for_timeout(500)
    pg.wait_for_timeout(1500)  # 等瞬态 toast 退场（计数/截图都不含 #toasts）


def state_snap(pg):
    return pg.evaluate(
        "() => { const s = window.__laoyou.state; return JSON.stringify({phase: s.phase, cash: s.cash, today: s.todayCustomers, bowl: s.flow && s.flow.cooking ? 1 : 0}); }"
    )


def top_toast(pg):
    return pg.evaluate(
        "() => { const ts = [...document.querySelectorAll('#toasts .toast')].filter(n => n.getClientRects().length); const n = ts[ts.length - 1]; return n ? (n.textContent || '').replace(/\\s+/g, ' ').trim() : ''; }"
    )


def overlay_click_point(pg, sel):
    return pg.evaluate(
        "(s) => { const el = document.querySelector(s); if (!el) return null; const r = el.getBoundingClientRect(); return {x: r.left + r.width / 2, y: r.top + Math.min(90, r.height / 2)}; }",
        sel,
    )


def run_phone(browser, w, h):
    tag = "%dx%d" % (w, h)
    out = {"tag": tag, "prep": None, "open": None, "inter": {}, "errors": []}
    ctx = ctx_for(browser, w, h, True)
    errs = []
    pg = ctx.new_page()
    pg.on("pageerror", lambda e, errs=errs: errs.append(str(e)))
    try:
        boot(pg)
        enter(pg)
        to_steady(pg)
        prep = pg.evaluate(MEASURE, True)
        out["prep"] = prep
        pg.screenshot(path=str(EVID / (tag + "-prep.png")))

        # 四步按钮：只弹 toast，不改状态
        steps = {"toasts": [], "snap0": state_snap(pg), "snap1": None, "clsAfter": None}
        for i in range(4):
            js_click(pg, '[data-cook-step="%d"]' % i)
            pg.wait_for_timeout(180)
            steps["toasts"].append(top_toast(pg))
        steps["snap1"] = state_snap(pg)
        steps["clsAfter"] = pg.evaluate("() => ({cook: document.querySelector('#cook').className, right: document.querySelector('#right').className})")
        out["inter"]["steps"] = steps
        pg.wait_for_timeout(3400)  # 最后一条 toast 退场

        # 浇头横滑
        sc = pg.evaluate(
            "() => { const c = document.querySelector('#tray .chips'); if (!c) return null; c.scrollLeft = 80; const a = c.scrollLeft; return {sl: a, sw: c.scrollWidth, cw: c.clientWidth}; }"
        )
        out["inter"]["tray_scroll"] = sc
        pg.wait_for_timeout(150)

        # 详情叠层（手机宿主是 #cook）
        js_click(pg, "[data-dish-more]")
        pg.wait_for_timeout(300)
        out["inter"]["dish_open"] = pg.evaluate(MEASURE, False)
        if (w, h) == (360, 800):
            pg.screenshot(path=str(EVID / "360x800-dish.png"))
        pt = overlay_click_point(pg, "#cook")
        if pt:
            pg.mouse.click(pt["x"], pt["y"])
            pg.wait_for_timeout(200)
        out["inter"]["dish_inside_stays"] = pg.evaluate("() => document.querySelector('#cook').classList.contains('dish-open')")
        # 点外（顶栏中间空白）收
        tb = prep["cards"]["#topbar"]["rect"]
        pg.mouse.click(w * 0.5, tb["y"] + tb["h"] / 2)
        pg.wait_for_timeout(200)
        out["inter"]["dish_out_closes"] = not pg.evaluate("() => document.querySelector('#cook').classList.contains('dish-open')")
        out["inter"]["dish_out_state"] = pg.evaluate("() => { const dm = document.querySelector('[data-dish-more]'); return {aria: dm.getAttribute('aria-expanded'), text: (dm.textContent || '').trim()}; }")
        # 重开 + Esc 收
        js_click(pg, "[data-dish-more]")
        pg.wait_for_timeout(250)
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(200)
        out["inter"]["dish_esc_closes"] = not pg.evaluate("() => document.querySelector('#cook').classList.contains('dish-open')")
        out["inter"]["dish_esc_state"] = pg.evaluate("() => { const dm = document.querySelector('[data-dish-more]'); return {aria: dm.getAttribute('aria-expanded'), text: (dm.textContent || '').trim()}; }")

        # 开门 → open 态
        js_click(pg, "[data-openpill]")
        pg.wait_for_timeout(1900)
        out["open"] = pg.evaluate(MEASURE, True)
        pg.screenshot(path=str(EVID / (tag + "-open.png")))

        # 候餐叠层
        js_click(pg, "[data-right-more]")
        pg.wait_for_timeout(300)
        out["inter"]["right_open"] = pg.evaluate(MEASURE, False)
        if (w, h) == (360, 800):
            pg.screenshot(path=str(EVID / "360x800-right.png"))
        pt2 = overlay_click_point(pg, "#right")
        if pt2:
            pg.mouse.click(pt2["x"], pt2["y"])
            pg.wait_for_timeout(200)
        out["inter"]["right_inside_stays"] = pg.evaluate("() => document.querySelector('#right').classList.contains('open')")
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(200)
        out["inter"]["right_esc_closes"] = not pg.evaluate("() => document.querySelector('#right').classList.contains('open')")
        out["inter"]["right_esc_state"] = pg.evaluate("() => { const rm = document.querySelector('[data-right-more]'); return {aria: rm.getAttribute('aria-expanded')}; }")
        js_click(pg, "[data-right-more]")
        pg.wait_for_timeout(250)
        pg.mouse.click(w * 0.5, tb["y"] + tb["h"] / 2)
        pg.wait_for_timeout(200)
        out["inter"]["right_out_closes"] = not pg.evaluate("() => document.querySelector('#right').classList.contains('open')")
        out["inter"]["right_out_state"] = pg.evaluate("() => { const rm = document.querySelector('[data-right-more]'); return {aria: rm.getAttribute('aria-expanded')}; }")
    except Exception:
        out["error"] = traceback.format_exc()
        errs.append(out["error"])
    finally:
        try:
            ctx.close()
        except Exception:
            pass
    out["errors"] = list(errs)
    PAGE_ERRORS.extend([(tag, e) for e in errs])
    return out


def run_desktop(browser, w, h, idx, tree_box):
    tag = "%dx%d" % (w, h)
    out = {"tag": tag, "prep": None, "open": None, "inter": {}, "errors": []}
    ctx = ctx_for(browser, w, h, False)
    errs = []
    pg = ctx.new_page()
    pg.on("pageerror", lambda e, errs=errs: errs.append(str(e)))
    try:
        boot(pg)
        enter(pg)
        if idx == 0:
            ok, why = probe_tree.check_tree(pg, cwd=str(GAME))
            tree_box.append((ok, why))
        to_steady(pg)
        # 当天「行情行」（.mktrow.on，如「停水 · 进店 −16%」）按随机种子出现；MB74 基线四卡 rect 量的是
        # 无行情行时的卡高，#float 高随行情行有无 +46.2px。桌面卡对照前把它暂摘掉，量完 open 再恢复。
        pg.evaluate("() => { const m = document.querySelector('#float [data-market]'); if (m) m.style.display = 'none'; }")
        out["prep"] = pg.evaluate(MEASURE, True)
        pg.screenshot(path=str(EVID / (tag + "-prep.png")))
        js_click(pg, "[data-openpill]")
        pg.wait_for_timeout(1900)
        out["open"] = pg.evaluate(MEASURE, True)
        pg.screenshot(path=str(EVID / (tag + "-open.png")))
        pg.evaluate("() => { const m = document.querySelector('#float [data-market]'); if (m) m.style.display = ''; }")
        js_click(pg, "[data-dish-more]")
        pg.wait_for_timeout(250)
        out["inter"]["dish_open"] = pg.evaluate(MEASURE, False)
        js_click(pg, "[data-dish-more]")
        pg.wait_for_timeout(200)
    except Exception:
        out["error"] = traceback.format_exc()
        errs.append(out["error"])
    finally:
        try:
            ctx.close()
        except Exception:
            pass
    out["errors"] = list(errs)
    PAGE_ERRORS.extend([(tag, e) for e in errs])
    return out


# ────────────────────────── 判据汇总 ──────────────────────────
def phone_rows_checks(phones):
    # a 单操作卡
    bad = []
    for tag, r in phones.items():
        for st in ("prep", "open"):
            m = r.get(st)
            if not m:
                bad.append(tag + "/" + st + " missing")
                continue
            c = m["cards"]
            op = m["op"]
            ck = {
                "floatHidden": not c["#float"]["vis"],
                "cookVis": c["#cook"]["vis"],
                "cookH": abs(c["#cook"]["rect"]["h"] - 96) <= 2.5,
                "rightH": abs(c["#right"]["rect"]["h"] - 48) <= 2.5,
                "trayH": abs(c["#tray"]["rect"]["h"] - 48) <= 2.5,
                "dishVis": op["dishVis"],
                "gradeVis": op["gradeVis"] and bool(op["gradeText"]),
                "dmVis": op["dmVis"] and op["dmHit"] and op["dmText"] == "详情",
                "cnVis": op["cnVis"] and bool(op["cnText"]),
                "dmInOp": "opdish" in (op["dmParent"] or ""),
                "cnInOp": "opdish" in (op["cnParent"] or ""),
                "t1": "味道" in op["t1"],
                "subsHidden": not op["subs"]["vis"],
                "econHidden": not op["econ"]["vis"],
            }
            failk = [k for k, v in ck.items() if not v]
            if failk:
                bad.append(tag + "/" + st + ":" + ",".join(failk) + " cookH=%s rightH=%s trayH=%s" % (c["#cook"]["rect"]["h"], c["#right"]["rect"]["h"], c["#tray"]["rect"]["h"]))
    check("a_single_op_card", not bad, "4 手机 × prep/open: 单卡 96/48/48，opdish 内含等级/详情/短读；bad=%s" % bad)

    # b 四步按钮
    bad = []
    for tag, r in phones.items():
        for st in ("prep", "open"):
            m = r.get(st) or {}
            steps = m.get("steps") or []
            if len(steps) != 4:
                bad.append(tag + "/" + st + " n=%d" % len(steps))
                continue
            cr = m["cards"]["#cook"]["rect"]
            cys = [s["rect"]["y"] + s["rect"]["h"] / 2 for s in steps]
            ck = {
                "tags": all(s["tag"] == "BUTTON" and "cstep" in s["cls"] for s in steps),
                "size": all(s["rect"]["h"] >= 43.5 and s["rect"]["w"] >= 43.5 for s in steps),
                "visHit": all(s["vis"] and s["hit"] for s in steps),
                "row": (max(cys) - min(cys)) <= 1.5,
                "inCard": all(s["rect"]["x"] >= cr["x"] - 1 and s["rect"]["r"] <= cr["r"] + 1 and s["rect"]["y"] >= cr["y"] - 1 and s["rect"]["b"] <= cr["b"] + 1 for s in steps),
                "titles": all(s["title"] for s in steps),
            }
            fk = [k for k, v in ck.items() if not v]
            if fk:
                bad.append(tag + "/" + st + ":" + ",".join(fk))
        it = r.get("inter") or {}
        s = it.get("steps") or {}
        toasts = s.get("toasts") or []
        want = ["炒料", "煮粉", "合煮", "出餐"]
        if len(toasts) != 4 or any(not (want[i] in toasts[i]) for i in range(min(4, len(toasts)))):
            bad.append(tag + " toasts=%s" % toasts)
        if s.get("snap0") != s.get("snap1"):
            bad.append(tag + " state changed")
        if s.get("clsAfter") and (s["clsAfter"].get("cook") != "card" or "open" in (s["clsAfter"].get("right") or "")):
            bad.append(tag + " clsAfter=%s" % s.get("clsAfter"))
    check("b_steps_buttons", not bad, "4 手机：4×button.cstep 44×44 同行命中自身；点 4 次 toast=炒料/煮粉/合煮/出餐、状态不变；bad=%s" % bad)

    # c 详情叠层
    bad_open = []
    bad_close = []
    for tag, r in phones.items():
        it = r.get("inter") or {}
        d = it.get("dish_open")
        prep = r.get("prep")
        if not d or not prep:
            bad_open.append(tag + " missing")
            continue
        cr = prep["cards"]["#cook"]["rect"]
        gr = prep["cards"]["#game"]["rect"]
        ov = d["overlay"]
        op = d["op"]
        ovr = ov["cookRect"]
        ck = {
            "open": ov["cookOpen"] and ov["cookDisp"] != "none",
            "z": str(ov["cookZ"]) == "80",
            "wide": ovr["w"] >= d["vw"] - 20,
            "top": gr["y"] + 45 <= ovr["y"] <= gr["y"] + 60,
            "bottom": ovr["b"] <= cr["b"] + 2 and ovr["b"] >= gr["y"] + 140,
            "h": ovr["h"] >= 110,
            "tiers": op["tierVis"] and op["tierRows"] == 4,
            "subs": op["subs"]["vis"] and all(x in op["subs"]["text"] for x in ("汤", "粉", "魅", "店")),
            "econ": op["econ"]["vis"] and all(x in op["econ"]["text"] for x in ("售价", "成本", "毛利")),
            "grade": op["gradeVis"] and bool(op["gradeText"]),
            "dm": op["dmText"] == "收起" and op["dmAria"] == "true" and op["dmVis"] and op["dmHit"],
            "dmTopRight": op["dmRect"]["y"] <= ovr["y"] + 12 and op["dmRect"]["r"] >= ovr["r"] - 12,
            "centerHit": ov["hitAtCookCenter"] is True,
            "scroll": (ov["cookScroll"] or {}).get("oy") == "auto",
        }
        fk = [k for k, v in ck.items() if not v]
        if fk:
            bad_open.append(tag + ":" + ",".join(fk) + " rect=%s z=%s" % (ovr, ov["cookZ"]))
        cck = {
            "insideStays": it.get("dish_inside_stays") is True,
            "outCloses": it.get("dish_out_closes") is True,
            "outState": it.get("dish_out_state") == {"aria": "false", "text": "详情"},
            "escCloses": it.get("dish_esc_closes") is True,
            "escState": it.get("dish_esc_state") == {"aria": "false", "text": "详情"},
        }
        fk2 = [k for k, v in cck.items() if not v]
        if fk2:
            bad_close.append(tag + ":" + ",".join(fk2) + " %s %s" % (it.get("dish_out_state"), it.get("dish_esc_state")))
    check("c_detail_open", not bad_open, "4 手机：z80 叠层盖场景（game.top+52 → 操作卡底），四维/经济/等级/详情/收起齐全；bad=%s" % bad_open)
    check("c_detail_close", not bad_close, "4 手机：叠层内点不关；点外/Esc 收起且 aria/文案复位；bad=%s" % bad_close)

    # d 候餐摘要 / 叠层 / 收
    bad_sum = []
    bad_open = []
    bad_close = []
    for tag, r in phones.items():
        for st in ("prep", "open"):
            m = r.get(st)
            if not m:
                continue
            rr = m["right"]
            # 期望摘要：与隐藏源钩子同源
            fz = rr["frenzy"]["text"]
            if fz.startswith("热卖槽 "):
                fz_txt = fz[len("热卖槽 "):].split("（")[0]
            elif fz.startswith("热卖中 "):
                fz_txt = "中 " + fz.split("热卖中 ")[1].split(" 分")[0] + " 分"
            elif fz.startswith("热卖 "):
                fz_txt = fz[len("热卖 "):]
            else:
                fz_txt = "?"
            want = "候餐 %s · 满意 %s · 热卖 %s" % (rr["queue"], rr["sat"], fz_txt)
            ck = {
                "h": abs(m["cards"]["#right"]["rect"]["h"] - 48) <= 2.5,
                "moreVis": rr["moreVis"] and rr["moreHit"],
                "moreSize": rr["moreRect"]["h"] >= 43.5 and rr["moreRect"]["w"] >= m["vw"] - 28,
                "aria": rr["moreAria"] == "false",
                "sumEq": rr["sumText"] == want,
                "hidden": (not rr["ttl"]["vis"]) and (not rr["custlist"]["vis"]) and (not rr["queueRow"]["vis"]) and (not rr["satRow"]["vis"]) and (not rr["frenzy"]["vis"]),
            }
            fk = [k for k, v in ck.items() if not v]
            if fk:
                bad_sum.append(tag + "/" + st + ":" + ",".join(fk) + " got=%r want=%r" % (rr["sumText"], want))
        it = r.get("inter") or {}
        ro = it.get("right_open")
        prep = r.get("prep")
        if not ro or not prep:
            bad_open.append(tag + " missing")
            continue
        rr = ro["right"]
        ov = ro["overlay"]
        ovr = ov["cookRect"] if False else ro["cards"]["#right"]["rect"]
        tb = ro["cards"]["#topbar"]["rect"]
        tray = ro["cards"]["#tray"]["rect"]
        fzbtns = [b for b in rr["fzbtns"] if b["vis"]]
        ck = {
            "open": ov["rightOpen"] and ro["cards"]["#right"]["vis"],
            "z": str(rr["z"]) == "82",
            "wide": ovr["w"] >= ro["vw"] - 20 and ovr["x"] <= 10 and ovr["r"] >= ro["vw"] - 10,
            "top": tb["b"] - 1 <= ovr["y"] <= tb["b"] + 14,
            "bottom": ovr["b"] <= tray["y"] - 2,
            "h": ovr["h"] >= 200,
            "ttl": rr["ttl"]["vis"],
            "cust": rr["custlist"]["vis"],
            "rows": rr["queueRow"]["vis"] and rr["satRow"]["vis"],
            "frenzy": rr["frenzy"]["vis"],
            "fzbtn": any(b["hit"] and b["rect"]["h"] >= 43.5 for b in fzbtns),
            "moreHidden": not rr["moreVis"],
            "centerHit": ov["hitAtRightCenter"] is True,
            "scrollY": (ov["rightScroll"] or {}).get("oy") == "auto",
            "noX": rr["sw"] <= rr["cw"] + 2,
            "capHidden": not rr["caprowVis"],
        }
        fk = [k for k, v in ck.items() if not v]
        if fk:
            bad_open.append(tag + ":" + ",".join(fk) + " rect=%s z=%s fzbtns=%d" % (ovr, rr["z"], len(fzbtns)))
        cck = {
            "insideStays": it.get("right_inside_stays") is True,
            "escCloses": it.get("right_esc_closes") is True,
            "escState": it.get("right_esc_state") == {"aria": "false"},
            "outCloses": it.get("right_out_closes") is True,
            "outState": it.get("right_out_state") == {"aria": "false"},
        }
        fk2 = [k for k, v in cck.items() if not v]
        if fk2:
            bad_close.append(tag + ":" + ",".join(fk2))
    check("d_right_summary", not bad_sum, "4 手机 × prep/open：#right 48px、摘要=源钩子同源文本、详细节点收起；bad=%s" % bad_sum)
    check("d_right_open", not bad_open, "4 手机：z82 叠层铺满（顶栏下 → 浇头上），顾客/排队/满意/热卖/动作可见；bad=%s" % bad_open)
    check("d_right_close", not bad_close, "4 手机：叠层内点不关；Esc/点外收起并复位 aria；bad=%s" % bad_close)

    # e 浇头一行
    bad = []
    for tag, r in phones.items():
        it = r.get("inter") or {}
        sc = it.get("tray_scroll")
        for st in ("prep", "open"):
            m = r.get(st)
            if not m:
                continue
            t = m["tray"]
            vischips = [c for c in t["chips"] if c["vis"]]
            cys = [c["cy"] for c in vischips]
            ttl = t["ttlRect"]
            ttlm = ttl["y"] + ttl["h"] / 2 if ttl else None
            chm = t["chipsRect"]["y"] + t["chipsRect"]["h"] / 2 if t["chipsRect"] else None
            inChips = [c for c in vischips if c.get("centerIn")]
            ck = {
                "h": abs(m["cards"]["#tray"]["rect"]["h"] - 48) <= 2.5,
                "longOff": not t["longVis"],
                "count": t["tcVis"] and ("/" in t["tcText"]),
                "lead": t["leadVis"],
                "sameRow": ttlm is not None and chm is not None and abs(ttlm - chm) <= 2.5,
                "chipsRow": len(cys) >= 3 and (max(cys) - min(cys)) <= 1.5,
                "chipFloor": all(c["rect"]["h"] >= 43.5 and c["rect"]["w"] >= 43.5 for c in vischips),
                "chipTap": len(inChips) >= 3 and all(c["tapHit"] for c in inChips),
                "scrollable": t["sw"] >= t["cw"] and t["cw"] > 0,
                "noY": t["sh"] <= t["ch"] + 2 and t["traySh"] <= t["trayCh"] + 2,
                "rowFits": t["chipsRect"]["r"] <= m["cards"]["#tray"]["rect"]["r"] + 1,
            }
            fk = [k for k, v in ck.items() if not v]
            if fk:
                bad.append(tag + "/" + st + ":" + ",".join(fk) + " chips=%d sw/cw=%s/%s" % (len(vischips), t["sw"], t["cw"]))
        if not sc:
            bad.append(tag + " no scroll probe")
        elif sc["sw"] > sc["cw"] + 1 and sc["sl"] <= 0:
            bad.append(tag + " scrollLeft=%s sw/cw=%s/%s" % (sc["sl"], sc["sw"], sc["cw"]))
    check("e_tray_one_row", not bad, "4 手机 × prep/open：48px 一行「浇头 n/m」+ 横滑料名（44 地板、可横滑）；bad=%s" % bad)

    # f 场景预算
    bad = []
    vals = []
    for tag, r in phones.items():
        for st in ("prep", "open"):
            m = r.get(st)
            if not m or not m["canvas"]:
                bad.append(tag + "/" + st + " no canvas")
                continue
            cv = m["canvas"]
            cr = m["cards"]["#cook"]["rect"]
            gm = m["cards"]["#game"]["rect"]
            vw, vh = m["vw"], m["vh"]
            ratio = (cv["bw"] / cv["bh"]) if cv["bh"] else 0
            ck = {
                "vis": m["cards"]["#game"]["vis"] and cv["disp"] != "none",
                "fullW": abs(cv["rect"]["w"] - vw) <= 1.5,
                "atTop": abs(cv["rect"]["y"] - gm["y"]) <= 1.0,
                "toCook": abs(cv["rect"]["b"] - cr["y"]) <= 1.2,
                "budget": abs(cv["rect"]["h"] - (vh - 304 - (52 if st == "prep" else 0))) <= 2.0,
                "cover": cv["fit"] == "cover" and (cv["pos"] or "").replace(" ", "").endswith("100%"),
                "ratio43": abs(ratio - 4.0 / 3.0) <= 0.02,
                "coverNotStretch": abs((cv["rect"]["w"] / cv["rect"]["h"]) - ratio) > 0.05,
            }
            hard = True
            if (vw, vh) == (360, 800):
                hard = cv["rect"]["h"] >= (430 if st == "prep" else 482) - 0.5
            ck["hard360"] = hard
            fk = [k for k, v in ck.items() if not v]
            if fk:
                bad.append(tag + "/" + st + ":" + ",".join(fk) + " canvasH=%s vh=%s fit=%s/%s" % (cv["rect"]["h"], vh, cv["fit"], cv["pos"]))
            vals.append("%s/%s=%.1f" % (tag, st, cv["rect"]["h"]))
        p = r.get("prep") or {}
        o = r.get("open") or {}
        if p.get("canvas") and o.get("canvas"):
            if abs((o["canvas"]["rect"]["h"] - p["canvas"]["rect"]["h"]) - 52) > 1.5:
                bad.append(tag + " open-prep=%s" % (o["canvas"]["rect"]["h"] - p["canvas"]["rect"]["h"]))
    check("f_canvas_budget", not bad, "4 手机：canvas 宽=屏宽、顶到顶栏/开门行、底接操作卡、object-fit:cover(bottom)、位图 4:3；%s；bad=%s" % (" ".join(vals), bad))

    # g 计数
    bad = []
    gv = []
    for tag, r in phones.items():
        for st in ("prep", "open"):
            m = r.get(st)
            if not m:
                continue
            c = m["counts"]
            gv.append("%s/%s els=%s nodes=%s clicks=%s core=%s" % (tag, st, c["textEls"], c["textNodes"], c["clicks"], c["core"]))
            lim_els = 34 if tag == "360x800" and st == "prep" else 36
            if not (c["textEls"] <= lim_els and c["core"] <= 12 and c["clicks"] <= 24):
                bad.append("%s/%s els=%s nodes=%s clicks=%s core=%s" % (tag, st, c["textEls"], c["textNodes"], c["clicks"], c["core"]))
    check("g_counts", not bad, "稳态（排除 #toasts）；锚点 360×800 prep textEls≤34、各档≤36、核心≤12、全量≤24；%s；bad=%s" % ("; ".join(gv), bad))

    # h 无重叠 / 可点不挡 / 无横溢
    bad = []
    for tag, r in phones.items():
        for st in ("prep", "open"):
            m = r.get(st)
            if not m:
                continue
            ck = {
                "blockOvs": not m["blockOvs"],
                "blocked": not m["blocked"],
                "noX": m["docScroll"]["sw"] <= m["docScroll"]["cw"] + 1,
            }
            fk = [k for k, v in ck.items() if not v]
            if fk:
                bad.append(tag + "/" + st + ":" + ",".join(fk) + " ovs=%s blocked=%s doc=%s" % (m["blockOvs"], m["blocked"][:4], m["docScroll"]))
    check("h_no_overlap", not bad, "4 手机 × prep/open：块间无 >2×2 重叠、无被挡可点、无横向溢出；bad=%s" % bad)

    # j aria
    bad = []
    for tag, r in phones.items():
        it = r.get("inter") or {}
        ck = {
            "dishInside": it.get("dish_inside_stays") is True,
            "dishOut": it.get("dish_out_state") == {"aria": "false", "text": "详情"},
            "dishEsc": it.get("dish_esc_state") == {"aria": "false", "text": "详情"},
            "rightInside": it.get("right_inside_stays") is True,
            "rightEsc": it.get("right_esc_state") == {"aria": "false"},
            "rightOut": it.get("right_out_state") == {"aria": "false"},
        }
        fk = [k for k, v in ck.items() if not v]
        if fk:
            bad.append(tag + ":" + ",".join(fk))
    check("j_focus_aria", not bad, "4 手机：aria-expanded 与文案/收起同步，叠层内点不误关；bad=%s" % bad)


def desktop_checks(desktops):
    bad = []
    diffs = []
    for tag, r in desktops.items():
        for st in ("prep", "open"):
            m = r.get(st)
            if not m:
                bad.append(tag + "/" + st + " missing")
                continue
            base = DESKTOP_BASE[tag][st]
            for card, exp in base.items():
                got = m["cards"][card]["rect"]
                gv = [got["x"], got["y"], got["w"], got["h"]]
                d = max(abs(gv[i] - exp[i]) for i in range(4))
                diffs.append((tag + "/" + st + card, round(d, 2)))
                if d > DESKTOP_TOL:
                    bad.append("%s/%s/%s got=%s exp=%s d=%.2f" % (tag, st, card, gv, exp, d))
            op = m["op"]
            ck = {
                "opdishOff": op["dishDisp"] == "none" and op["dishKids"] == 0,
                "pdateOff": m["top"]["pdate"]["disp"] == "none",
                "gradeOff": op["gradeDisp"] == "none",
                "rightSumOff": not m["right"]["moreVis"],
                "dateVis": m["top"]["dateVis"],
                "floatVis": op["floatDisp"] != "none",
                "bodyInFloat": op["floatBodyParent"] == "float",
                "dmInFloat": op["floatDishParent"] == "float",
                "cnInCook": "opdish" not in (op["cnParent"] or ""),
                "cnAfterBar": op["cnAfterBar"] is True,
            }
            fk = [k for k, v in ck.items() if not v]
            if fk:
                bad.append("%s/%s:%s parents=%s/%s/%s" % (tag, st, ",".join(fk), op["floatBodyParent"], op["floatDishParent"], op["cnParent"]))
        d = (r.get("inter") or {}).get("dish_open")
        if d:
            ck = {
                "floatOpen": "dish-open" in (d["op"]["floatCls"] or ""),
                "tiersVis": d["op"]["floatTierVis"] and d["op"]["floatTierRows"] == 4,
                "aria": d["op"]["floatDmAria"] == "true" and d["op"]["floatDmText"] == "收起",
            }
            fk = [k for k, v in ck.items() if not v]
            if fk:
                bad.append(tag + "/dish:" + ",".join(fk))
        else:
            bad.append(tag + " dish_open missing")
    worst = max(diffs, key=lambda x: x[1]) if diffs else ("-", 0)
    check("i_desktop_same", not bad, "1440×900/768×1024 × prep/open：四卡 rect vs HEAD mb74 证据 ±%.1fpx（最大差 %s=%.2f）；新节点 display:none、节点搬回原位；bad=%s" % (DESKTOP_TOL, worst[0], worst[1], bad))


def sim_untouched():
    try:
        out = subprocess.run(["git", "status", "--porcelain"], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30).stdout
    except Exception as e:  # noqa: BLE001
        return False, "git status failed: %s" % e
    bad = []
    changed_src = []
    for line in out.splitlines():
        if len(line) < 4:
            continue
        path = line[3:].strip().strip('"')
        if " -> " in path:
            path = path.split(" -> ")[-1]
        if path.startswith(FORBIDDEN_PREFIX) or path in ("game/src/main.ts", "game/index.html"):
            bad.append(path)
        if path.startswith("game/src/"):
            changed_src.append(path)
            if path not in ALLOWED_SRC:
                bad.append(path)
    return not bad, "game/src 改动=%s；禁改命中=%s" % (sorted(set(changed_src)), bad)


def mutate_budget(browser):
    ctx = ctx_for(browser, 360, 800, True)
    pg = ctx.new_page()
    try:
        boot(pg)
        enter(pg)
        to_steady(pg)
        pg.add_style_tag(content="html[data-stage=\"portrait\"] #cook .opdish{display:none !important;} html[data-stage=\"portrait\"] #game{height:calc(var(--stage-w)*0.75) !important;} html[data-stage=\"portrait\"] #game canvas{object-fit:fill !important;}")
        pg.wait_for_timeout(300)
        m = pg.evaluate(MEASURE, True)
        cv, op = m["canvas"], m["op"]
        reds = []
        if not op["dishVis"]:
            reds.append("a_single_op_card(opdish hidden)")
        if not (cv["rect"]["h"] >= m["vh"] - 304 - 3):
            reds.append("f_canvas_budget(canvasH=%.1f < %.1f)" % (cv["rect"]["h"], m["vh"] - 304))
        if cv["fit"] != "cover":
            reds.append("f_canvas_budget(fit=%s)" % cv["fit"])
        line = "mutate=budget canvasH=%.1f fit=%s opdishVis=%s red=%s" % (cv["rect"]["h"], cv["fit"], op["dishVis"], reds)
        (EVID / "mb78-mutate-budget.txt").write_text(line + "\n", encoding="utf-8")
        print(line, flush=True)
        return bool(reds)
    finally:
        ctx.close()


def mutate_overlap(browser):
    ctx = ctx_for(browser, 360, 800, True)
    pg = ctx.new_page()
    try:
        boot(pg)
        enter(pg)
        to_steady(pg)
        pg.add_style_tag(content="html[data-stage=\"portrait\"] #cook{top:calc(var(--pd-y-cook) - 20px * var(--stage-inv, 1)) !important;}")
        pg.wait_for_timeout(300)
        m = pg.evaluate(MEASURE, True)
        reds = ["h_no_overlap(%s)" % (m["blockOvs"],)] if m["blockOvs"] else []
        line = "mutate=overlap blockOvs=%s red=%s" % (m["blockOvs"], reds)
        (EVID / "mb78-mutate-overlap.txt").write_text(line + "\n", encoding="utf-8")
        print(line, flush=True)
        return bool(reds)
    finally:
        ctx.close()


def mutate_merge(browser):
    """拆回两张卡：#float 重新显示、节点搬回 → a_single_op_card 变红（证明 a 真的在量合并）。"""
    ctx = ctx_for(browser, 360, 800, True)
    pg = ctx.new_page()
    try:
        boot(pg)
        enter(pg)
        to_steady(pg)
        pg.add_style_tag(content="html[data-stage=\"portrait\"] #float{display:block !important; height:auto !important; overflow:visible !important;}")
        pg.evaluate("""() => {
          const q = (s) => document.querySelector(s);
          const dish = q('[data-opdish]'), fl = q('#float');
          const fb = dish ? dish.querySelector(':scope > div') : null;
          const dm = dish ? dish.querySelector('[data-dish-more]') : null;
          const cn = dish ? dish.querySelector('[data-cooknow]') : null;
          if (fb) fl.appendChild(fb);
          if (dm) fl.appendChild(dm);
          if (cn) { const cb = q('#cook .cookbar') || q('#cook'); if (cb) cb.after(cn); }
        }""")
        pg.wait_for_timeout(300)
        m = pg.evaluate(MEASURE, True)
        c = m["cards"]
        reds = []
        if c["#float"]["vis"]:
            reds.append("a_single_op_card(#float visible h=%.1f)" % c["#float"]["rect"]["h"])
        line = "mutate=merge floatVis=%s floatH=%.1f cookH=%.1f red=%s" % (c["#float"]["vis"], c["#float"]["rect"]["h"], c["#cook"]["rect"]["h"], reds)
        (EVID / "mb78-mutate-merge.txt").write_text(line + "\n", encoding="utf-8")
        print(line, flush=True)
        return bool(reds)
    finally:
        ctx.close()


def mutate_right(browser):
    """#right 恢复 178 高 → d_right_summary / 布局判据变红（证明 48px 一行不是空话）。"""
    ctx = ctx_for(browser, 360, 800, True)
    pg = ctx.new_page()
    try:
        boot(pg)
        enter(pg)
        to_steady(pg)
        pg.add_style_tag(content="html[data-stage=\"portrait\"] #right{height:178px !important; max-height:178px !important;}")
        pg.wait_for_timeout(300)
        m = pg.evaluate(MEASURE, True)
        c = m["cards"]
        reds = []
        if abs(c["#right"]["rect"]["h"] - 48) > 2.5:
            reds.append("d_right_summary(rightH=%.1f != 48)" % c["#right"]["rect"]["h"])
        line = "mutate=right rightH=%.1f canvasH=%.1f red=%s" % (c["#right"]["rect"]["h"], (m.get("canvas") or {}).get("rect", {}).get("h", -1), reds)
        (EVID / "mb78-mutate-right.txt").write_text(line + "\n", encoding="utf-8")
        print(line, flush=True)
        return bool(reds)
    finally:
        ctx.close()


def main():
    global URL
    probe_watchdog.arm("mb78")
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--mutate", choices=["merge", "right", "budget", "overlap"], default=None)
    args = ap.parse_args()
    URL = args.url

    if needs_dev_server:
        ok1 = dev_guard.serves_source(URL, "--pd-canvas-h", "/src/ui/mobile.css", 600000)
        ok2 = dev_guard.serves_source(URL, "data-opdish", "/src/ui/hud.ts", 400000)
        if not (ok1 and ok2):
            print("SKIP/FAIL dev guard: %s 的服务不是 Vite dev 源码（mobile.css=%s hud.ts=%s）→ 本探针只在 dev 上有意义" % (URL, ok1, ok2), flush=True)
            return 3

    if args.mutate:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                red = {"merge": mutate_merge, "right": mutate_right, "budget": mutate_budget, "overlap": mutate_overlap}[args.mutate](browser)
            finally:
                browser.close()
        return 1 if red else 0

    t0 = time.time()
    result = {"url": URL, "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "needs_dev_server": True,
              "desktop_base": DESKTOP_BASE, "desktop_tol": DESKTOP_TOL}
    phones = {}
    desktops = {}
    tree_box = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            for (w, h) in PHONES:
                r = run_phone(browser, w, h)
                phones["%dx%d" % (w, h)] = r
            for idx, (w, h) in enumerate(DESKTOPS):
                r = run_desktop(browser, w, h, idx, tree_box)
                desktops["%dx%d" % (w, h)] = r
        finally:
            browser.close()
    print("devices done in %.1fs" % (time.time() - t0), flush=True)

    for tag, r in list(phones.items()) + list(desktops.items()):
        if r.get("error"):
            check("device_" + tag, False, r["error"].splitlines()[-1][:300])
    phone_rows_checks(phones)
    desktop_checks(desktops)

    if tree_box:
        check("z_tree_assert", tree_box[0][0], tree_box[0][1])
    else:
        check("z_tree_assert", False, "no tree box")
    sok, swhy = sim_untouched()
    check("s_sim_untouched", sok, swhy)
    check("z_no_pageerror", not PAGE_ERRORS, "pageerrors=%s" % (PAGE_ERRORS[:3],))

    result["rows"] = ROWS
    result["pass"] = sum(1 for r in ROWS if r["ok"])
    result["total"] = len(ROWS)
    result["phones"] = phones
    result["desktops"] = desktops
    result["pageerrors"] = PAGE_ERRORS
    (EVID / "mb78-probe.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print("SUMMARY %d/%d" % (result["pass"], result["total"]), flush=True)
    return 0 if all(r["ok"] for r in ROWS) else 1


if __name__ == "__main__":
    sys.exit(main())
