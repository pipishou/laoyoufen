# -*- coding: utf-8 -*-
"""批 MB74′ · 手机主界面重做探针（P1324–P1328）。

只量界面：五档竖屏手机（360×800 / 375×667 / 390×844 / 360×640 / 430×932）
+ 两档桌面回归（1440×900 / 768×1024）。
- prep：进门 → 点 [data-guide-hide] → 准备态；
- open：点 [data-openpill] 开张 → 等 1.9s（有实际客流/时钟在走）；
- 判据：card_fit / overlap / cta_openpill / restore_free / toast_free /
  tap_floor / no_overflow_x / desktop_same / pageerror0；
- 额外手机可达性：详情浮层（四维/行情）与底栏「更多」（倍速/存档）。
- --mutate clip|restore 注入旧样式，红样写入 evidence/mutate-red-*.txt，
  消融红成立时按任务书约定 exit 1。

用法：
  python -X utf8 tools/gate/mb74_probe.py --url http://localhost:4250/
  python -X utf8 tools/gate/mb74_probe.py --url http://localhost:4249/ --mutate clip
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
EVID = GAME / "data" / "evidence" / "mb74-2026-12-19"
sys.path.insert(0, str(HERE))
import probe_tree  # noqa: E402
import probe_watchdog  # noqa: E402

URL = os.environ.get("PW_URL", "http://localhost:4250/")
# 店名用建店那一刻的 Date.now() 做种子；每次新 context 的毫秒不同，桌面顶栏的
# 弹性收缩就跟着店名长短漂。只冻住建店前这段（拿到 .sitecard 立刻还原），
# 让 7 个视口的基线/对照可复现，游戏时钟照常走。
SEED_NOW_MS = 1766000000000
SEED_INIT = (
    "(() => { const real = Date.now; Date.now = () => %d; "
    "window.__mb74NowReal = () => { Date.now = real; }; })()" % SEED_NOW_MS
)
MOBILE = [(360, 800, True), (375, 667, True), (390, 844, True), (360, 640, True), (430, 932, True)]
DESKTOP = [(1440, 900, False), (768, 1024, False)]
DESKTOP_EXPECT = {
    "1440x900": {
        "prep": {
            "#topbar": [120.0, 0.0, 1200.0, 60.9],
            "#openpill": [1212.3, 0.0, 96.0, 57.4],
            "#bottombar": [120.0, 782.8, 1200.0, 117.2],
        },
        "open": {
            "#topbar": [120.0, 0.0, 1200.0, 60.9],
            "#openpill": [1192.6, -19.9, 115.7, 97.3],
            "#bottombar": [120.0, 782.8, 1200.0, 117.2],
        },
    },
    "768x1024": {
        "prep": {
            "#topbar": [0.0, 224.0, 768.0, 39.0],
            "#openpill": [696.4, 219.5, 67.1, 45.8],
            "#bottombar": [0.0, 725.0, 768.0, 75.0],
        },
        "open": {
            "#topbar": [0.0, 224.0, 768.0, 39.0],
            "#openpill": [688.2, 193.6, 75.3, 97.5],
            "#bottombar": [0.0, 725.0, 768.0, 75.0],
        },
    },
}
# main@13fe133e 改前读数（临时换回 main 的 hud.ts/mobile.css，固定建店种子
# Date.now=1766000000000，店名「阿婆老友粉」，见 .tmp_mb74_main_seeded.json）。
# 店名由建店毫秒决定，长度会改变桌面顶栏的 flex 收缩；因此基线按固定种子取，
# 否则同一份 main 每次新 context 都会量出不同的营业胶囊宽。
# desktop_same 比这三项关键 rect，差 <= 2px；桌面旧有的重叠/小按钮不是本批引入。
DESKTOP_HARD = ("#topbar", "#openpill", "#bottombar")

ROWS = []
# MB77′ 新语义：同一时刻最多一条可见 toast。这里记录“见过 toast”与观察到的最大同屏数。
TOAST_VIEW = {"seen": False, "max": 0, "where": ""}
PAGE_ERRORS = []
ALL_RESULTS = {}


def check(name, ok, detail=""):
    ok = bool(ok)
    ROWS.append({"name": name, "ok": ok, "detail": str(detail)[:600]})
    print(("PASS " if ok else "FAIL ") + name + (" · " + str(detail) if detail else ""), flush=True)
    return ok


def js_click(pg, sel):
    return pg.evaluate(
        "(s) => { const el = document.querySelector(s); if (!el) return false; el.click(); return true; }",
        sel,
    )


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
    pg.evaluate("window.__mb74NowReal && window.__mb74NowReal()")


def enter(pg):
    js_click(pg, '[data-site="alley"]')
    pg.wait_for_timeout(250)
    js_click(pg, "[data-chips] .chip")
    pg.wait_for_timeout(250)
    pg.wait_for_function(
        "() => { const b = document.querySelector('[data-open]'); return !!b && !b.disabled; }",
        timeout=10000,
    )
    js_click(pg, "[data-open]")
    pg.wait_for_function("() => !document.querySelector('.setup')", timeout=15000)
    pg.wait_for_timeout(700)


MEASURE = r"""
(allow) => {
  const R = (el) => {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return {x:+r.x.toFixed(1), y:+r.y.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1), r:+r.right.toFixed(1), b:+r.bottom.toFixed(1)};
  };
  const vis = (el) => {
    if (!el) return false;
    const cs = getComputedStyle(el);
    const r = el.getBoundingClientRect();
    return cs.display !== 'none' && cs.visibility !== 'hidden' && +cs.opacity > 0 && r.width > 0 && r.height > 0;
  };
  const key = (el) => {
    const cname = typeof el.className === 'string' ? el.className : (el.getAttribute('class') || '');
    const t = String(el.innerText || el.getAttribute('data-tab') || el.getAttribute('data-top') || el.id || cname || '').trim().replace(/\s+/g, ' ').slice(0, 24);
    return (el.id ? '#' + el.id : '') + (el.dataset && el.dataset.tab ? '[data-tab=' + el.dataset.tab + ']' : '') + (el.dataset && el.dataset.top ? '[data-top=' + el.dataset.top + ']' : '') + ':' + t;
  };
  const clippedOut = (el) => {
    const r = el.getBoundingClientRect();
    for (let p = el.parentElement; p && p !== document.documentElement; p = p.parentElement) {
      const cs = getComputedStyle(p);
      if (cs.overflowX === 'visible' && cs.overflowY === 'visible') continue;
      const pr = p.getBoundingClientRect();
      if (r.right <= pr.left + 0.5 || r.left >= pr.right - 0.5 || r.bottom <= pr.top + 0.5 || r.top >= pr.bottom - 0.5) return true;
    }
    return false;
  };
  const inter = (a, b) => {
    const x = Math.min(a.r, b.r) - Math.max(a.x, b.x);
    const y = Math.min(a.b, b.b) - Math.max(a.y, b.y);
    return (x > 0 && y > 0) ? {w:+x.toFixed(1), h:+y.toFixed(1)} : null;
  };
  const out = {vp:[innerWidth, innerHeight], errors:[]};
  const stage = document.querySelector('#stage');
  out.stage = R(stage);
  out.stageAttrs = {stage:document.documentElement.dataset.stage, scale:getComputedStyle(stage).transform};
  const topbar = document.querySelector('#topbar');
  out.topbar = {rect:R(topbar), sh:topbar.scrollHeight, ch:topbar.clientHeight, sw:topbar.scrollWidth, cw:topbar.clientWidth};
  out.stats = [...topbar.querySelectorAll('.stat')].map(el => ({k:key(el), rect:R(el), sw:el.scrollWidth, cw:el.clientWidth}));

  out.cards = {};
  for (const sel of ['#cook','#float','#right','#tray']) {
    const c = document.querySelector(sel);
    if (!c) continue;
    const cs = getComputedStyle(c), cr = c.getBoundingClientRect();
    const clipped = [];
    const walk = (el, insideScroll) => {
      for (const ch of el.children) {
        if (!vis(ch)) continue;
        if (!insideScroll) {
          const ocs = getComputedStyle(ch);
          const isScroll = /(auto|scroll)/.test(ocs.overflowX + ocs.overflowY);
          if (!isScroll) {
            const r = ch.getBoundingClientRect();
            if (r.left < cr.left - 2 || r.right > cr.right + 2 || r.top < cr.top - 2 || r.bottom > cr.bottom + 2) {
              clipped.push({k:key(ch), rect:R(ch)});
            }
          }
        }
        walk(ch, insideScroll || /(auto|scroll)/.test(getComputedStyle(ch).overflowX + getComputedStyle(ch).overflowY));
      }
    };
    walk(c, false);
    out.cards[sel] = {rect:R(c), sh:c.scrollHeight, ch:c.clientHeight, sw:c.scrollWidth, cw:c.clientWidth, ov:cs.overflow, shOK:c.scrollHeight <= c.clientHeight + 2, clipped};
  }

  const buttons = [...document.querySelectorAll('button,[role=button],input[type=range]')]
    .filter(el => vis(el) && !clippedOut(el) && el.getBoundingClientRect().right > 0 && el.getBoundingClientRect().left < innerWidth && el.getBoundingClientRect().bottom > 0 && el.getBoundingClientRect().top < innerHeight)
    .map(el => ({el, k:key(el), rect:R(el), tag:el.tagName, cls:String(el.className || '').slice(0,40)}));
  out.buttons = buttons.map(b => ({k:b.k, rect:b.rect}));
  out.smallButtons = buttons.filter(b => b.rect.w < 43.5 || b.rect.h < 43.5).map(b => ({k:b.k, rect:b.rect}));
  out.offscreenButtons = buttons.filter(b => { const r = b.rect; return r.x < -0.5 || r.y < -0.5 || r.r > innerWidth + 0.5 || r.b > innerHeight + 0.5; }).map(b => ({k:b.k, rect:b.rect}));

  const cardEls = ['#cook','#float','#right','#tray'].map(s => document.querySelector(s)).filter(vis);
  const interact = buttons.map(b => ({el:b.el, k:b.k, rect:b.rect}));
  for (const c of cardEls) interact.push({el:c, k:key(c), rect:R(c)});
  const overlaps = [], allowed = [];
  for (let i = 0; i < interact.length; i++) {
    for (let j = i + 1; j < interact.length; j++) {
      const a = interact[i], b = interact[j];
      if (a.el === b.el || a.el.contains(b.el) || b.el.contains(a.el)) {
        // 同一容器自身与子按钮的重叠在下面按允许清单判；非按钮容器与按钮不相交。
      }
      const x = inter(a.rect, b.rect);
      if (!x || x.w <= 2 || x.h <= 2) continue;
      let ok = false;
      for (const rule of allow) {
        if ((a.el.matches(rule.a) && b.el.matches(rule.b)) || (b.el.matches(rule.a) && a.el.matches(rule.b))) { ok = true; break; }
      }
      if (a.el.classList.contains('guiderestore') || b.el.classList.contains('guiderestore')) ok = false;
      const pair = {a:a.k, b:b.k, ar:a.rect, br:b.rect, inter:x};
      if (ok) allowed.push(pair); else overlaps.push(pair);
    }
  }
  out.overlaps = overlaps;
  out.allowedOverlaps = allowed.length;

  const pill = document.querySelector('[data-openpill]');
  const pr = pill.getBoundingClientRect();
  const hit = document.elementFromPoint((pr.left + pr.right) / 2, (pr.top + pr.bottom) / 2);
  out.cta = {
    rect:R(pill), sw:pill.scrollWidth, cw:pill.clientWidth, sh:pill.scrollHeight, ch:pill.clientHeight,
    clientRects:pill.getClientRects().length,
    hitSelf:!!hit && (hit === pill || pill.contains(hit)),
    insideViewport:pr.left >= -0.5 && pr.top >= -0.5 && pr.right <= innerWidth + 0.5 && pr.bottom <= innerHeight + 0.5,
    text:(pill.innerText || '').trim().replace(/\s+/g, ' '),
  };

  const restore = document.querySelector('.guiderestore');
  const restoreVisible = vis(restore);
  const restoreRect = restoreVisible ? R(restore) : null;
  let restoreHits = [], restoreHitSelf = null;
  if (restoreVisible) {
    restoreHits = buttons.filter(b => b.el !== restore).filter(b => {
      const x = inter(restoreRect, b.rect); return x && x.w > 2 && x.h > 2;
    }).map(b => b.k);
    const rr = restore.getBoundingClientRect();
    const rhit = document.elementFromPoint((rr.left + rr.right) / 2, (rr.top + rr.bottom) / 2);
    restoreHitSelf = !!rhit && (rhit === restore || restore.contains(rhit));
  }
  out.restore = {visible:restoreVisible, rect:restoreRect, hits:restoreHits, hitSelf:restoreHitSelf,
    insideViewport:!!restoreRect && restoreRect.x >= -0.5 && restoreRect.y >= -0.5 && restoreRect.r <= innerWidth + 0.5 && restoreRect.b <= innerHeight + 0.5};

  const toastEls = [...document.querySelectorAll('#toasts .toast')].filter(vis).map(el => ({el, k:key(el), rect:R(el), text:(el.innerText || '').trim().slice(0,80)}));
  out.toasts = toastEls.map(t => ({k:t.k, rect:t.rect, text:t.text}));
  const forbid = [...document.querySelectorAll('#hud button,[data-tab],[data-top],#tray,#bottombar')].filter(vis).map(el => ({el, k:key(el), rect:R(el)}));
  const toastOverlaps = [];
  for (const t of toastEls) {
    for (const f of forbid) {
      if (t.el === f.el) continue;
      const x = inter(t.rect, f.rect);
      if (x && x.w > 2 && x.h > 2) toastOverlaps.push({toast:t.text, with:f.k, inter:x});
    }
  }
  out.toastOverlaps = toastOverlaps;
  out.toastOut = toastEls.filter(t => { const r = t.rect; return r.x < -0.5 || r.y < -0.5 || r.r > innerWidth + 0.5 || r.b > innerHeight + 0.5; }).map(t => ({k:t.k, rect:t.rect}));
  out.noOverflowX = document.documentElement.scrollWidth <= innerWidth + 1;
  out.docScroll = [document.documentElement.scrollWidth, innerWidth, document.documentElement.scrollHeight, innerHeight];
  // MB78′ 适配：手机竖屏把「这一碗」正文（含 .tierrow/.mktrow）与 [data-dish-more] 搬进
  // #cook 的 [data-opdish] 槽，展开态挂在 #cook.dish-open；桌面/平板仍在 #float。
  // 这里按「当前宿主」取第一份可见节点，桌面断言口径不变。
  out.floatState = (() => {
    const host = document.querySelector('#cook.dish-open') || document.querySelector('#float.dish-open') || document.querySelector('#float');
    const tier = document.querySelector('#cook .opdish .tierrow') || document.querySelector('#float .tierrow');
    const mk = document.querySelector('#cook .opdish .mktrow') || document.querySelector('#float .mktrow');
    const more = document.querySelector('[data-dish-more]');
    return {
      cls:host ? host.className : '',
      host:host ? (host.id || '') : '',
      tierDisp:tier ? getComputedStyle(tier).display : 'none',
      mkDisp:mk ? getComputedStyle(mk).display : 'none',
      marketText:mk ? (mk.textContent || '').trim().slice(0,80) : '',
      tiers:tier ? [...tier.querySelectorAll('.trow')].filter(vis).length : 0,
      dishExp:more ? more.getAttribute('aria-expanded') : null,
      dishText:more ? (more.innerText || '').trim() : '',
    };
  })();
  out.bottomState = {
    more:document.querySelector('#bottombar').getAttribute('data-more'),
    dockText:(document.querySelector('[data-dock-more]').innerText || '').trim(),
    speedDisp:getComputedStyle(document.querySelector('.speedbox')).display,
    statusDisp:getComputedStyle(document.querySelector('.status')).display,
  };
  out.rightState = {live:document.querySelector('#right').dataset.live, has:document.querySelector('[data-custlist]').hasAttribute('data-has-cust'), custs:document.querySelectorAll('[data-custlist] .cust').length};
  return out;
}
"""


def load_allow():
    p = EVID / "overlap-allow.json"
    try:
        arr = json.loads(p.read_text(encoding="utf-8"))
        arr = arr if isinstance(arr, list) else []
    except Exception as e:
        print("WARN overlap-allow.json:", e, flush=True)
        arr = []
    # MB78′ 单操作卡：四个拍按钮与「详情」嵌在 #cook 内、候餐摘要按钮嵌在 #right 内，
    # 属同一组件内部的叠放（与 mb74 原有的 卡片×卡内按钮 三条同一性质），在探针里追加口径，
    # 不改 mb74 的 evidence 基线文件。
    arr = list(arr) + [
        {"a": "#cook", "b": "#cook .cstep", "reason": "MB78′ 四个拍按钮嵌在 #cook 单操作卡内（同一组件内部叠放；按钮彼此有 gap）"},
        {"a": "#cook", "b": "#cook [data-dish-more]", "reason": "MB78′ 「详情」按钮嵌在 #cook 单操作卡第二行内（同一组件内部叠放）"},
        {"a": "#right", "b": "#right [data-right-more]", "reason": "MB78′ 「候餐摘要」按钮嵌在 #right 卡内（同一组件内部叠放）"},
    ]
    return arr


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


def mobile_checks(tag, m):
    # card_fit
    bad_cards = {k: {"sh": v["sh"], "ch": v["ch"], "clipped": v["clipped"][:3]} for k, v in m["cards"].items() if not v["shOK"] or v["clipped"]}
    stats_over = [s for s in m["stats"] if s["sw"] > s["cw"] + 1]
    check("card_fit_" + tag, not bad_cards and not stats_over,
          "cards=%s statsOver=%s" % (bad_cards or "all-fit", [(s["k"], s["sw"], s["cw"]) for s in stats_over]))
    # overlap
    ov = m["overlaps"]
    check("overlap_" + tag, len(ov) == 0, "红对 %d 白名单命中 %d 例 %s" % (len(ov), m.get("allowedOverlaps", 0), ov[:3]))
    # CTA
    c = m["cta"]
    txt = c.get("text") or ""
    if tag.endswith("_prep"):
        # 未开门：独占主行动行（整宽、≥52 高）。
        cbox = c["rect"]["w"] >= 300 and c["rect"]["h"] >= 52
        mode = "prep-row"
    else:
        # 营业中：回收为顶栏绿胶囊（≥44×44，文案仍交代营业中/余时）。
        cbox = c["rect"]["w"] >= 44 and c["rect"]["h"] >= 44 and ("营业中" in txt) and ("还剩" in txt)
        mode = "live-pill"
    cok = cbox and c["sw"] <= c["cw"] + 1 and c["clientRects"] == 1 and c["hitSelf"] and c["insideViewport"]
    check("cta_openpill_" + tag, cok, "mode=%s rect=%s sw/cw=%s/%s rects=%s hitSelf=%s in=%s text=%r" % (mode, c["rect"], c["sw"], c["cw"], c["clientRects"], c["hitSelf"], c["insideViewport"], txt))
    # toast
    tok = len(m["toasts"]) > 0 and len(m["toastOverlaps"]) == 0 and len(m["toastOut"]) == 0
    check("toast_free_" + tag, tok, "toasts=%d overlaps=%s out=%s" % (len(m["toasts"]), m["toastOverlaps"][:3], m["toastOut"][:2]))
    n_toast = len(m["toasts"])
    if n_toast >= 1:
        TOAST_VIEW["seen"] = True
    if n_toast > TOAST_VIEW["max"]:
        TOAST_VIEW["max"] = n_toast
        TOAST_VIEW["where"] = tag
    # tap floor
    check("tap_floor_" + tag, len(m["smallButtons"]) == 0, "small=%s" % m["smallButtons"][:3])
    check("no_overflow_x_" + tag, m["noOverflowX"], "doc=%s" % (m.get("docScroll"),))


def restore_check(tag, m):
    r = m["restore"]
    rok = r["visible"] and r["rect"] and r["rect"]["w"] >= 44 and r["rect"]["h"] >= 44 and r["insideViewport"] and not r["hits"]
    check("restore_free_" + tag, rok, "visible=%s rect=%s inside=%s hitSelf=%s hits=%s" % (r["visible"], r["rect"], r["insideViewport"], r["hitSelf"], r["hits"]))


def check_desktop_same(tag, state, m):
    exp = DESKTOP_EXPECT[tag][state]
    vals = {"#topbar": m["topbar"]["rect"], "#openpill": m["cta"]["rect"], "#bottombar": m["bottombarRect"]}
    diffs = {}
    ok = True
    for k in DESKTOP_HARD:
        e, g = exp[k], vals[k]
        gv = [g["x"], g["y"], g["w"], g["h"]]
        d = [abs(gv[j] - e[j]) for j in range(4)]
        diffs[k] = {"expect": e, "got": g, "max": max(d)}
        if max(d) > 2.05:
            ok = False
    check("desktop_same_%s_%s" % (tag, state), ok, "diffs=%s" % diffs)


def extra_mobile_checks(tag, dish, dock):
    if dish is not None:
        fs = dish["floatState"]
        # MB78′ 适配：手机竖屏展开态挂在 #cook.dish-open（#float 隐藏），桌面/平板仍在 #float。
        host_sel = "#cook" if dish.get("vp", [9999])[0] <= 520 else "#float"
        fc = dish["cards"].get(host_sel, {})
        visible_tiers = fs["tiers"] == 4
        market_need = bool(fs["marketText"])
        market_ok = (not market_need) or (fs["mkDisp"] != "none")
        # 叠层本身必须在视口内（MB78′：展开卡从场景顶 +52px 到操作卡底，不是被裁掉的半块）。
        host_ok = True
        if host_sel == "#cook" and fc:
            r = fc.get("rect") or {}
            host_ok = r.get("y", -1) >= 0 and r.get("b", 9999) <= dish.get("vp", [0, 9999])[1] + 0.5 and r.get("w", 0) >= 300
        ok = fs["dishExp"] == "true" and fs["dishText"] == "收起" and fs["tierDisp"] != "none" and visible_tiers and market_ok and fc.get("shOK", False) and not fc.get("clipped") and host_ok
        detail = "host=%s tiers=%s tierDisp=%s market=%r mkDisp=%s cardSh/Ch=%s/%s clipped=%s" % (
            host_sel, fs["tiers"], fs["tierDisp"], fs["marketText"][:24], fs["mkDisp"], fc.get("sh"), fc.get("ch"), len(fc.get("clipped", [])))
        check("details_reachable_" + tag, ok, detail)
    if dock is not None:
        bs = dock["bottomState"]
        # 对开「更多」时检查 speedbox/status 内的按钮与整体无溢出。
        ok = bs["more"] == "1" and bs["dockText"] == "收起" and bs["speedDisp"] != "none" and bs["statusDisp"] != "none" and len(dock["smallButtons"]) == 0 and dock["noOverflowX"]
        check("more_reachable_" + tag, ok, "more=%s text=%s speedDisp=%s statusDisp=%s small=%d" % (bs["more"], bs["dockText"], bs["speedDisp"], bs["statusDisp"], len(dock["smallButtons"])))


def run_device(browser, w, h, mobile, allow, idx):
    tag = "%dx%d" % (w, h)
    res = {"tag": tag, "mobile": mobile, "prep": None, "open": None, "extra": {}}
    ctx = ctx_for(browser, w, h, mobile)
    errs = []
    try:
        pg = ctx.new_page()
        pg.on("pageerror", lambda e, errs=errs: errs.append(str(e)))
        boot(pg)
        enter(pg)
        if idx == 0:
            ok, why = probe_tree.check_tree(pg, cwd=str(GAME))
            res["tree"] = [ok, why]
        # restore_free 要 [data-guide-hide]：先收起到右下恢复键，量这一态。
        if pg.locator("[data-guide-hide]").count() and pg.locator("[data-guide-hide]").first.is_visible():
            js_click(pg, "[data-guide-hide]")
            pg.wait_for_timeout(450)
        res["restore_state"] = pg.evaluate(MEASURE, allow)
        # prep 按任务书：结束引导 [data-guide-skip]（也触发第二条「引导完成」toast）。
        if pg.locator("[data-guide-skip]").count():
            js_click(pg, "[data-guide-skip]")
            pg.wait_for_timeout(450)
        prep = pg.evaluate(MEASURE, allow)
        # add bottombar rect via second tiny evaluate (keeps MEASURE stable)
        prep["bottombarRect"] = pg.evaluate("() => { const r = document.querySelector('#bottombar').getBoundingClientRect(); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),r:+r.right.toFixed(1),b:+r.bottom.toFixed(1)}; }")
        res["prep"] = prep
        pg.screenshot(path=str(EVID / (tag + "-prep.png")))
        # open
        js_click(pg, "[data-openpill]")
        pg.wait_for_timeout(1900)
        op = pg.evaluate(MEASURE, allow)
        op["bottombarRect"] = pg.evaluate("() => { const r = document.querySelector('#bottombar').getBoundingClientRect(); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),r:+r.right.toFixed(1),b:+r.bottom.toFixed(1)}; }")
        res["open"] = op
        pg.screenshot(path=str(EVID / (tag + "-open.png")))
        if mobile:
            # 详情浮层：每个手机档都实测可达性
            if pg.locator("[data-dish-more]").count():
                js_click(pg, "[data-dish-more]")
                pg.wait_for_timeout(250)
                res["extra"]["dish"] = pg.evaluate(MEASURE, allow)
                if w == 360 and h == 640:
                    pg.screenshot(path=str(EVID / "360x640-details.png"))
                js_click(pg, "[data-dish-more]")
                pg.wait_for_timeout(150)
            # 底栏更多：倍速/存档
            if pg.locator("[data-dock-more]").count():
                js_click(pg, "[data-dock-more]")
                pg.wait_for_timeout(250)
                res["extra"]["dock"] = pg.evaluate(MEASURE, allow)
                if w == 360 and h == 640:
                    pg.screenshot(path=str(EVID / "360x640-more.png"))
                js_click(pg, "[data-dock-more]")
                pg.wait_for_timeout(150)
    except Exception:
        res["error"] = traceback.format_exc()
        errs.append(res["error"])
    finally:
        try:
            ctx.close()
        except Exception:
            pass
    res["pageerrors"] = list(errs)
    PAGE_ERRORS.extend([(tag, e) for e in errs])
    return res


def mutate_clip(browser):
    """把 #float 压回旧高度/overflow:hidden，card_fit 必须红。"""
    ctx = ctx_for(browser, 360, 640, True)
    pg = ctx.new_page()
    try:
        boot(pg)
        enter(pg)
        pg.wait_for_timeout(600)
        pg.evaluate("""() => { const s=document.createElement('style'); s.id='mb74-mut-clip'; s.textContent='html[data-stage="portrait"] #float{height:60px !important;max-height:60px !important;overflow:hidden !important}'; document.head.appendChild(s); }""")
        pg.wait_for_timeout(250)
        m = pg.evaluate(MEASURE, load_allow())
        fc = m["cards"].get("#float", {})
        red = (not fc.get("shOK", True)) or bool(fc.get("clipped"))
        detail = "#float sh/ch=%s/%s clipped=%s" % (fc.get("sh"), fc.get("ch"), len(fc.get("clipped", [])))
        line = ("FAIL card_fit · 消融红样成立（红，符合预期） · clip · " if red else "PASS card_fit · 消融后仍绿（红样没红！） · clip · ") + detail
        (EVID / "mutate-red-clip.txt").write_text(line + "\n", encoding="utf-8")
        print(line, flush=True)
        return red
    finally:
        try:
            ctx.close()
        except Exception:
            pass


def mutate_restore(browser):
    """把 .guiderestore 放回压营业胶囊的旧位，restore_free/overlap 必须红。"""
    ctx = ctx_for(browser, 360, 640, True)
    pg = ctx.new_page()
    try:
        boot(pg)
        enter(pg)
        pg.wait_for_timeout(700)
        if pg.locator("[data-guide-hide]").count() and pg.locator("[data-guide-hide]").first.is_visible():
            js_click(pg, "[data-guide-hide]")
            pg.wait_for_timeout(400)
        # 用实测 rect：把 restore 移到盖住 openpill 右半部的位置（CSS 只动测试页面，不改文件）
        pg.evaluate("""() => {
          const p=document.querySelector('[data-openpill]'); const r=document.querySelector('.guiderestore');
          const pr=p.getBoundingClientRect(); const rr=r.getBoundingClientRect();
          const s=document.createElement('style'); s.id='mb74-mut-restore';
          s.textContent='.guiderestore{position:fixed !important; left:' + (pr.left + pr.width*.35) + 'px !important; top:' + (pr.top + pr.height*.25) + 'px !important; right:auto !important; bottom:auto !important; z-index:999 !important;}';
          document.head.appendChild(s);
        }""")
        pg.wait_for_timeout(250)
        m = pg.evaluate(MEASURE, load_allow())
        r = m["restore"]
        c = m["cta"]
        ov = m["overlaps"]
        hit_cta = any((p.get("a","").startswith("[data-openpill") or p.get("b","").startswith("[data-openpill")) for p in ov)
        # restore hits 由 MEASURE 的 restoreHits 记录；坏的对还须出现在 overlap 里
        bad = bool(r["hits"]) or hit_cta or any("guiderestore" in str(x) for x in ov)
        detail = "restore.rect=%s hits=%s overlap=%d" % (r.get("rect"), r.get("hits"), len(ov))
        line = ("FAIL restore_free+overlap · 消融红样成立（红，符合预期） · restore · " if bad else "PASS restore_free · 消融后仍绿（红样没红！） · restore · ") + detail
        (EVID / "mutate-red-restore.txt").write_text(line + "\n", encoding="utf-8")
        print(line, flush=True)
        return bad
    finally:
        try:
            ctx.close()
        except Exception:
            pass


def main():
    global URL
    probe_watchdog.arm("mb74")
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--mutate", choices=["clip", "restore"], default=None)
    args = ap.parse_args()
    URL = args.url
    EVID.mkdir(parents=True, exist_ok=True)
    print("URL", URL, "mutate=%s" % args.mutate, "evidence", EVID, flush=True)
    if args.mutate:
        try:
            from playwright.sync_api import sync_playwright
        except Exception as e:
            print("SKIP playwright 不可用:", e, flush=True)
            return 0
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                red = mutate_clip(browser) if args.mutate == "clip" else mutate_restore(browser)
            finally:
                browser.close()
        # 任务书：normal exit 0；mutate 红样成立 exit 1（下游看 exit1 就知道变异被探针杀了）
        return 1 if red else 0

    allow = load_allow()
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        print("SKIP playwright 不可用:", e, flush=True)
        return 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            for idx, (w, h, mob) in enumerate(MOBILE):
                r = run_device(browser, w, h, mob, allow, idx)
                ALL_RESULTS["%dx%d" % (w, h)] = r
            for idx, (w, h, mob) in enumerate(DESKTOP):
                r = run_device(browser, w, h, mob, allow, idx)
                ALL_RESULTS["%dx%d" % (w, h)] = r
        finally:
            browser.close()

    # report checks for all devices
    for w, h, mob in MOBILE:
        r = ALL_RESULTS["%dx%d" % (w, h)]
        if r.get("error"):
            check("device_%dx%d" % (w, h), False, r["error"].splitlines()[-1][:300])
            continue
        for state in ("prep", "open"):
            mobile_checks("%dx%d_%s" % (w, h, state), r[state])
        restore_check("%dx%d" % (w, h), r["restore_state"])
        extra_mobile_checks("%dx%d" % (w, h), r["extra"].get("dish"), r["extra"].get("dock"))
    for w, h, mob in DESKTOP:
        r = ALL_RESULTS["%dx%d" % (w, h)]
        if r.get("error"):
            check("device_%dx%d" % (w, h), False, r["error"].splitlines()[-1][:300])
            continue
        for state in ("prep", "open"):
            check_desktop_same("%dx%d" % (w, h), state, r[state])
            check("no_overflow_x_%dx%d_%s" % (w, h, state), r[state]["noOverflowX"], "doc=%s" % (r[state].get("docScroll"),))
    check("toast_at_most_one", TOAST_VIEW["seen"] and TOAST_VIEW["max"] <= 1, "max=%d where=%s" % (TOAST_VIEW["max"], TOAST_VIEW["where"]))
    check("h_no_pageerror", len(PAGE_ERRORS) == 0, "errors=%s" % (PAGE_ERRORS[:2],))
    # tree check from first device or failure fallback
    tree_res = ALL_RESULTS.get("360x800", {}).get("tree")
    if tree_res is None:
        check("z_tree_assert", False, "首个设备提前失败，未取到 tree")
    else:
        check("z_tree_assert", tree_res[0], tree_res[1])
    # src boundary
    try:
        # 批 MB78′（2026-12-20）：分支起点（508650f3）早于 main 后来合入的 MB79′（它改了 guide.css/guide.ts），
        # 直接比 main 会把别的批一起算进本批改动；按 merge-base(main, HEAD) 比才量的是「本分支的改动」。
        mb = subprocess.check_output(["git", "-C", str(ROOT), "merge-base", "main", "HEAD"], text=True, encoding="utf-8", errors="replace").strip()
        changed = subprocess.check_output(["git", "-C", str(ROOT), "diff", "--name-only", mb, "--", "game/src"], text=True, encoding="utf-8", errors="replace").splitlines()
        changed = [x.strip() for x in changed if x.strip()]
        if not changed:
            # 收口合并到 main 后自比为空：回落到承载本批的合并提交第一父 diff（同 mb70 口径）
            mg = subprocess.check_output(["git", "-C", str(ROOT), "log", "--merges", "-i", "--grep=mb74", "-1", "--format=%H"], text=True, encoding="utf-8", errors="replace").strip()
            if mg:
                changed = subprocess.check_output(["git", "-C", str(ROOT), "diff", "--name-only", mg + "^1", mg, "--", "game/src"], text=True, encoding="utf-8", errors="replace").splitlines()
                changed = [x.strip() for x in changed if x.strip()]
        # 收口口径（主窗 2026-12-21 合流解冲突）：MB74'-MB80' 全部落在 UI 层，白名单 = 这些批实际改过的 UI 源。
        # 守卫仍是「非空且全部在 UI 白名单」——不降为任意路径，也不要求恰好等于全部历史允许文件。
        allowed_src = sorted(["game/src/ui/hud.ts", "game/src/ui/hud.css", "game/src/ui/hud.responsive.css", "game/src/ui/mobile.css", "game/src/ui/guide.ts", "game/src/ui/guide.css"])
        check("s_only_two_src_files", bool(changed) and set(changed).issubset(set(allowed_src)), "changed=%s allowed=%s" % (changed, allowed_src))
        simdiff = subprocess.check_output(["git", "-C", str(ROOT), "diff", "--name-only", mb, "--", "game/src/sim"], text=True, encoding="utf-8", errors="replace").strip()

        check("s_sim_untouched", simdiff == "", simdiff or "0 files")
    except Exception as e:
        check("s_src_boundary", False, str(e))

    summary = {"pass": sum(1 for x in ROWS if x["ok"]), "total": len(ROWS), "url": URL, "rows": ROWS, "results": ALL_RESULTS}
    try:
        (EVID / "mb74-probe.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        print("WARN write json:", e, flush=True)
    ok = all(x["ok"] for x in ROWS)
    print("SUMMARY %d/%d" % (summary["pass"], summary["total"]), flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
