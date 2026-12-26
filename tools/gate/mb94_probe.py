# -*- coding: utf-8 -*-
"""批 MB94′ · 晚报小报 —— 真界面探针（dev 4259，绝不打 preview）.

用法：
  python -X utf8 tools/gate/mb94_probe.py --url http://localhost:4259/
  python -X utf8 tools/gate/mb94_probe.py --url http://localhost:4259/ --mutate placeholder
  python -X utf8 tools/gate/mb94_probe.py --url http://localhost:4259/ --mutate share-fail
  python -X utf8 tools/gate/mb94_probe.py --url http://localhost:4259/ --mutate no-revoke

正常跑：真走 seed=164 fast 四天（MB93 前 2 天无记忆句→入口隐藏，第 3/4 天入口出现），
抓真 Canvas 像素/PNG/浮层触摸/焦点/Esc/返回/下载/分享/长按降级/离线/故障隔离/五视口/减少动效，
并校验零新增网络与 URL 回收。消融三档：placeholder / share-fail / no-revoke 必须变红且恢复。
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import struct
import sys
import time
from copy import deepcopy
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
sys.path.insert(0, str(HERE))
import probe_watchdog  # noqa: E402
import dev_guard  # noqa: E402
from mutation_contract import SourceMutation  # noqa: E402

DEFAULT_URL = "http://localhost:4259/"
SLUG = "mb94-2026-12-26"
EVID = GAME / "data" / "evidence" / SLUG
SEED = "164"
SHELL_TS = GAME / "src" / "flow" / "shell.ts"
MODEL_TS = GAME / "src" / "render" / "posterModel.ts"
EXPORT_TS = GAME / "src" / "render" / "posterExport.ts"
SAVE_KEY = "laoyou.save.v4"
DAILY_KEY = "laoyou.daily.v1"
PNG_SIG = b"\x89PNG\r\n\x1a\n"
FIXTURES = ROOT / "runs" / "mb94-fixtures.tmp.json"


# ---------------------------------------------------------------- JS snippets

CANVAS_STATS_JS = r'''() => {
  const c = document.querySelector('canvas.poster-canvas');
  if (!c) return {missing: true};
  const w = c.width, h = c.height;
  try {
    const ctx = c.getContext('2d');
    const d = ctx.getImageData(0, 0, w, h).data;
    let alpha = 0, dark = 0, hash = 2166136261;
    const buckets = new Map();
    for (let i = 0; i < d.length; i += 4) {
      const a = d[i + 3];
      if (a > 20) {
        alpha += 1;
        const r = d[i], g = d[i + 1], b = d[i + 2];
        hash ^= ((a << 24) | (r << 16) | (g << 8) | b);
        hash = Math.imul(hash, 16777619);
        const lum = 0.299 * r + 0.587 * g + 0.114 * b;
        if (lum < 96) dark += 1;
        const k = ((r >> 4) << 8) | ((g >> 4) << 4) | (b >> 4);
        buckets.set(k, (buckets.get(k) || 0) + 1);
      }
    }
    const vals = [...buckets.values()].sort((x, y) => y - x);
    const top = vals[0] || 0;
    const topColors = [...buckets.entries()].sort((x, y) => y[1] - x[1]).slice(0, 8).map(([k, n]) => ({q: k, ratio: +(n / Math.max(1, alpha)).toFixed(4)}));
    const root = document.querySelector('[data-poster-root]');
    return {
      missing: false, w, h, total: w * h, alpha,
      nonBgRatio: +(((alpha - top) / Math.max(1, alpha))).toFixed(4),
      distinctQuants: buckets.size,
      darkRatio: +((dark / Math.max(1, alpha))).toFixed(4),
      hash: hash >>> 0,
      topColors,
      canvasAttr: c.dataset.posterCanvas || '',
      state: root ? root.dataset.posterState || '' : '',
      ctxOk: !!ctx,
    };
  } catch (e) {
    return {missing: false, error: String(e), w, h};
  }
}'''

OVERLAY_JS = r'''() => {
  const root = document.querySelector('[data-poster-root]');
  if (!root) return {present: false};
  const dialog = root.querySelector('.poster-dialog');
  const canvas = root.querySelector('canvas.poster-canvas');
  const vw = innerWidth, vh = innerHeight;
  const R = (el) => { if (!el) return null; const b = el.getBoundingClientRect(); return {x: b.x, y: b.y, w: b.width, h: b.height, right: b.right, bottom: b.bottom}; };
  const inView = (b) => !!b && b.x >= -1 && b.y >= -1 && b.right <= vw + 1 && b.bottom <= vh + 1;
  const hitOk = (el) => { if (!el) return false; const b = el.getBoundingClientRect(); if (b.width < 1 || b.height < 1) return false; const x = b.left + b.width / 2, y = b.top + b.height / 2; const hit = document.elementFromPoint(x, y); return !!hit && (hit === el || el.contains(hit)); };
  const q = (s) => root.querySelector(s);
  const ctl = (sel, name) => {
    const el = q(sel);
    const b = R(el);
    return el ? {name, rect: b, inView: inView(b), hit: hitOk(el), minDim: Math.min(b.w, b.h), disabled: !!el.disabled, text: (el.textContent || '').trim()} : {name, missing: true};
  };
  const controls = [ctl('[data-poster-close="top"]', 'top'), ctl('[data-poster-save]', 'save'), ctl('[data-poster-close="bottom"]', 'bottom')];
  const active = document.activeElement;
  const cs = active ? getComputedStyle(active) : null;
  const stage = document.getElementById('stage');
  const dialogLet = dialog || root;
  const dialogRect = R(dialogLet);
  const canvasRect = R(canvas);
  const de = document.documentElement;
  const overflowX = de.scrollWidth > vw + 1;
  return {
    present: true,
    state: root.dataset.posterState || '',
    posterExport: root.dataset.posterExport || '',
    posterShare: root.dataset.posterShare || '',
    theme: root.dataset.posterTheme || '',
    role: dialog ? dialog.getAttribute('role') : '',
    ariaModal: dialog ? dialog.getAttribute('aria-modal') : '',
    labelledby: dialog ? dialog.getAttribute('aria-labelledby') : '',
    titleText: (q('[data-poster-title]') && q('[data-poster-title]').textContent || '').trim(),
    labelText: (() => { const id = dialog && dialog.getAttribute('aria-labelledby'); const el = id ? document.getElementById(id) : null; return el ? (el.textContent || '').trim() : ''; })(),
    rootRect: R(root), dialogRect, canvasRect,
    canvasW: canvas ? canvas.width : 0, canvasH: canvas ? canvas.height : 0,
    canvasState: canvas ? canvas.dataset.posterCanvas || '' : '',
    canvasAspect: canvasRect && canvasRect.h > 0 ? +(canvasRect.w / canvasRect.h).toFixed(4) : 0,
    canvasInView: inView(canvasRect),
    controls,
    footRect: R(q('.poster-foot')),
    statusText: (q('[data-poster-status]') && q('[data-poster-status]').textContent || '').trim(),
    longTipHidden: q('[data-poster-longpress]') ? q('[data-poster-longpress]').hidden : null,
    longTipText: (q('[data-poster-longpress]') && q('[data-poster-longpress]').textContent || '').trim(),
    previewHidden: q('[data-poster-preview]') ? q('[data-poster-preview]').hidden : null,
    previewSrc: q('[data-poster-preview]') ? (q('[data-poster-preview]').getAttribute('src') || '') : '',
    viewport: [vw, vh],
    docScroll: [de.scrollWidth, de.scrollHeight],
    bodyScrollW: document.body ? document.body.scrollWidth : 0,
    overflowX,
    stageInert: !!(stage && stage.hasAttribute('inert')),
    stageAriaHidden: stage ? stage.getAttribute('aria-hidden') : null,
    htmlPosterOpen: de.classList.contains('poster-open'),
    bodyPosterOpen: document.body.classList.contains('poster-open'),
    htmlOverflow: getComputedStyle(de).overflow,
    focus: active ? {tag: active.tagName, text: (active.textContent || '').trim().slice(0, 40), inside: dialog ? dialog.contains(active) : root.contains(active), outlineStyle: cs.outlineStyle, outlineWidth: cs.outlineWidth, boxShadow: cs.boxShadow} : null,
    dialogs: document.querySelectorAll('[data-poster-root]').length,
  };
}'''

EVENING_JS = r'''() => {
  const q = (s) => document.querySelector(s);
  const panel = q('[data-flow="daily"]');
  const R = (el) => { if (!el) return null; const b = el.getBoundingClientRect(); return {x: b.x, y: b.y, w: b.width, h: b.height}; };
  const btn = q('[data-flow-cta="poster"]');
  const main = q('[data-flow-cta="next-day"]');
  const st = (window.__laoyou && window.__laoyou.state) || null;
  return {
    act: panel ? panel.dataset.act || '' : '',
    dayAttr: panel ? panel.dataset.day || '' : '',
    posterBtn: btn ? {text: (btn.textContent || '').trim(), rect: R(btn), size: Math.min(R(btn).w, R(btn).h)} : null,
    mainBtn: main ? {text: (main.textContent || '').trim(), rect: R(main), disabled: !!main.disabled} : null,
    stats: {
      revenue: (q('[data-flow-stat="revenue"]') && q('[data-flow-stat="revenue"]').textContent || '').trim(),
      served: (q('[data-flow-stat="served"]') && q('[data-flow-stat="served"]').textContent || '').trim(),
      cash: (q('[data-flow-stat="cash"]') && q('[data-flow-stat="cash"]').textContent || '').trim(),
      score: (q('[data-flow-stat="score"]') && q('[data-flow-stat="score"]').textContent || '').trim(),
    },
    best: (q('[data-flow-best]') && q('[data-flow-best]').textContent || '').trim(),
    amo: (q('[data-amo-line-text]') && q('[data-amo-line-text]').textContent || '').trim(),
    note: q('[data-flow-poster-note]') ? {hidden: q('[data-flow-poster-note]').hidden, text: q('[data-flow-poster-note]').textContent || ''} : null,
    state: st ? {shopName: st.shopName, day: st.day, month: st.month, lastDays: (st.days || []).slice(-3).map((d) => ({day: d.day, month: d.month, served: d.served, revenue: d.revenue, menuSold: d.menuSold || null}))} : null,
    perfPoster: performance.getEntriesByType('resource').map((e) => e.name).filter((n) => /poster(View|Canvas|Export|Layout)/.test(n)),
  };
}'''

ENTRY_GEOM_JS = r'''() => {
  const q = (s) => document.querySelector(s);
  const main = q('[data-flow-cta="next-day"]');
  const btn = q('[data-flow-cta="poster"]');
  if (btn && btn.scrollIntoView) btn.scrollIntoView({block: 'center', inline: 'nearest'});
  const R = (el) => { if (!el) return null; const b = el.getBoundingClientRect(); return {x: b.x, y: b.y, w: b.width, h: b.height, right: b.right, bottom: b.bottom}; };
  const hitOk = (el) => { if (!el) return false; const b = el.getBoundingClientRect(); const h = document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2); return !!h && (h === el || el.contains(h)); };
  const a = R(btn), b = R(main);
  const overlap = !!(a && b && !(a.right <= b.x + 0.5 || b.right <= a.x + 0.5 || a.bottom <= b.y + 0.5 || b.bottom <= a.y + 0.5));
  const vw = innerWidth, vh = innerHeight;
  const inView = (r) => !!r && r.x >= -1 && r.bottom <= vh + 1 && r.right <= vw + 1;
  return {
    poster: a, main: b,
    posterSize: a ? Math.min(a.w, a.h) : 0, mainSize: b ? Math.min(b.w, b.h) : 0,
    overlap, hitPoster: hitOk(btn), hitMain: hitOk(main),
    posterInView: inView(a), mainInView: inView(b),
    vw, vh, scrollW: document.documentElement.scrollWidth, scrollH: document.documentElement.scrollHeight,
    posterText: btn ? (btn.textContent || '').trim() : '', mainText: main ? (main.textContent || '').trim() : '',
  };
}'''

ANIM_JS = r'''() => {
  const els = [...document.querySelectorAll('.poster-backdrop, .poster-dialog, .poster-btn, .poster-title')];
  const rows = els.map((el) => {
    const cs = getComputedStyle(el);
    const d = (v) => v.split(',').map((x) => parseFloat(x) || 0);
    return {cls: el.className || el.tagName, animationName: cs.animationName, animationDuration: cs.animationDuration, transitionDuration: cs.transitionDuration, animDur: Math.max(0, ...d(cs.animationDuration)), transDur: Math.max(0, ...d(cs.transitionDuration))};
  });
  return {match: matchMedia('(prefers-reduced-motion: reduce)').matches, rows};
}'''


def storage_init(snapshot: dict) -> str:
    return "(() => { try { const d = " + json.dumps(snapshot, ensure_ascii=True) + "; for (const k in d) { localStorage.setItem(k, d[k]); } } catch (e) { window.__mb94SeedErr = String(e); } })();"


URL_COUNTER_JS = r'''(() => {
  try {
    const ocreate = URL.createObjectURL.bind(URL), orevoke = URL.revokeObjectURL.bind(URL);
    window.__mb94Url = {created: 0, revoked: 0, live: {}, urls: []};
    URL.createObjectURL = function (b) { const u = ocreate(b); window.__mb94Url.created += 1; window.__mb94Url.live[u] = 1; window.__mb94Url.urls.push(u); return u; };
    URL.revokeObjectURL = function (u) { if (window.__mb94Url.live[u]) { window.__mb94Url.revoked += 1; delete window.__mb94Url.live[u]; } return orevoke(u); };
  } catch (e) { window.__mb94UrlErr = String(e); }
})();'''

NO_SHARE_JS = r'''(() => {
  try { Object.defineProperty(navigator, 'share', {configurable: true, value: undefined}); } catch (e) {}
  try { Object.defineProperty(navigator, 'canShare', {configurable: true, value: undefined}); } catch (e) {}
})();'''

NO_SHARE_NO_URL_JS = NO_SHARE_JS + r'''
(() => {
  try { URL.createObjectURL = undefined; } catch (e) {}
})();'''

FONT_FAIL_JS = r'''(() => {
  try { Object.defineProperty(document.fonts, 'load', {configurable: true, value: function () { return Promise.resolve([]); }}); } catch (e) { window.__mb94FontErr = String(e); }
})();'''

NO_2D_JS = r'''(() => {
  const orig = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = function (type, ...args) {
    if (type === '2d') {
      const stack = (new Error()).stack || '';
      if (/supportsPosterCanvas/.test(stack) || (this.classList && this.classList.contains('poster-canvas'))) return null;
    }
    return orig.call(this, type, ...args);
  };
})();'''


def share_init(mode: str) -> str:
    if mode == "resolve":
        body = "return Promise.resolve();"
    elif mode == "cancel":
        body = "const e = new Error('mb94 cancelled'); e.name = 'AbortError'; return Promise.reject(e);"
    else:
        body = "return Promise.reject(new TypeError('mb94 injected share failure'));"
    return r'''(() => {
  window.__mb94Share = {canCalls: 0, calls: [], mode: "''' + mode + r'''"};
  try {
    Object.defineProperty(navigator, 'canShare', {configurable: true, value: function (d) { window.__mb94Share.canCalls += 1; return true; }});
    Object.defineProperty(navigator, 'share', {configurable: true, value: function (d) {
      const f = d && d.files && d.files[0];
      window.__mb94Share.calls.push({count: d && d.files ? d.files.length : 0, type: f ? f.type : '', name: f ? f.name : '', title: d ? d.title : '', text: d ? d.text : ''});
      ''' + body + r'''
    }});
  } catch (e) { window.__mb94Share.err = String(e); }
})();'''


# ---------------------------------------------------------------- small helpers

def qurl(base: str, **updates: str) -> str:
    u = urlsplit(base)
    q = dict(parse_qsl(u.query))
    for k, v in updates.items():
        if v is None:
            q.pop(k, None)
        else:
            q[k] = v
    return urlunsplit((u.scheme, u.netloc, u.path, urlencode(q), ""))


def origin_of(url: str) -> str:
    u = urlsplit(url)
    return f"{u.scheme}://{u.netloc}"


def new_ctx(browser, w: int, h: int, mobile: bool, inits: list[str] | None = None, reduced: bool = False):
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile, device_scale_factor=1, locale="zh-CN", accept_downloads=True)
    for s in inits or []:
        if s:
            ctx.add_init_script(s)
    if reduced:
        ctx.add_init_script("(() => { try { window.matchMedia; } catch(e){} })();")
    rec: dict = {"page_errors": [], "console_errors": [], "console_expected": [], "requests": [], "downloads": [], "allow_resource_error": False}
    pg = ctx.new_page()
    if reduced:
        try:
            pg.emulate_media(reduced_motion="reduce")
        except Exception:
            pass
    pg.on("pageerror", lambda err: rec["page_errors"].append(str(err)))
    pg.on("request", lambda r: rec["requests"].append({"url": r.url, "method": r.method, "resource": r.resource_type}))

    def on_download(d):
        rec["downloads"].append({"suggested": d.suggested_filename})

    pg.on("download", on_download)

    def on_console(msg):
        if msg.type != "error":
            return
        try:
            loc = str(msg.location.get("url") or "")
        except Exception:
            loc = ""
        text = msg.text
        if "/laoyou-api/" in loc or "/laoyou-api/" in text:
            return
        if loc.rstrip("/").endswith("/daily") or loc.rstrip("/").endswith("/line"):
            rec["console_expected"].append((loc + " " + text)[:200])
            return
        if ("/daily" in text or "/line" in text) and ("404" in text or "ERR_FAILED" in text or "Failed to load" in text):
            rec["console_expected"].append((loc + " " + text)[:200])
            return
        if rec.get("allow_resource_error") and ("Failed to load resource" in text or "ERR_FAILED" in text or "net::ERR" in text):
            rec["console_expected"].append((loc + " " + text)[:200])
            return
        rec["console_errors"].append((loc + " " + text)[:400])

    pg.on("console", on_console)
    return ctx, pg, rec


def js_click(pg, sel: str) -> bool:
    return bool(pg.evaluate("(s)=>{const e=document.querySelector(s);if(!e)return false;e.click();return true}", sel))


def tap_sel(pg, sel: str, mobile: bool, timeout: int = 9000) -> None:
    el = pg.locator(sel).first
    el.wait_for(state="visible", timeout=timeout)
    el.scroll_into_view_if_needed(timeout=3000)
    box = el.bounding_box(timeout=4000)
    if not box:
        raise RuntimeError("no box " + sel)
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    if mobile:
        pg.touchscreen.tap(x, y)
    else:
        pg.mouse.click(x, y)


def wait_act(pg, act: str, timeout: int = 10000) -> None:
    pg.wait_for_function("(a)=>{const r=document.querySelector('[data-flow=\"daily\"]');return !!r&&r.dataset.act===a}", arg=act, timeout=timeout)


def wait_closed(pg, timeout: int = 6000) -> None:
    pg.wait_for_function("()=>!document.querySelector('[data-poster-root]')", timeout=timeout)
    pg.wait_for_timeout(520)


def enter_daily(pg, url: str, mobile: bool) -> None:
    pg.goto(url, wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    js_click(pg, '[data-site="alley"]')
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.wait_for_timeout(260)
    js_click(pg, "[data-chips] .chip")
    pg.wait_for_timeout(260)
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    tap_sel(pg, "[data-open]", mobile)
    pg.wait_for_selector('[data-flow="daily"]', timeout=15000)
    wait_act(pg, "morning")
    pg.wait_for_timeout(220)


def play_one_day(pg, mobile: bool, timeout_ms: int = 65000) -> None:
    wait_act(pg, "morning", timeout=10000)
    pg.wait_for_timeout(200)
    tap_sel(pg, '[data-flow-cta="to-cards"]', mobile)
    wait_act(pg, "cards")
    pg.wait_for_selector("button.daily-card[data-card-id]", timeout=9000)
    cid = pg.evaluate("()=>{const b=document.querySelector('button.daily-card[data-card-id]');return b?b.dataset.cardId:null}")
    tap_sel(pg, 'button.daily-card[data-card-id="%s"]' % cid, mobile)
    pg.wait_for_function("()=>{const r=document.querySelector('[data-flow=\"daily\"]');return !!r&&r.dataset.flowLive==='1'}", timeout=9000)
    wait_act(pg, "evening", timeout=timeout_ms)
    pg.wait_for_timeout(420)


def get_storage(pg) -> dict:
    return pg.evaluate("()=>{const o={};for(let i=0;i<localStorage.length;i++){const k=localStorage.key(i);o[k]=localStorage.getItem(k);}return o;}")


def save_canvas_png(pg, path: Path) -> dict:
    url = pg.evaluate("()=>{const c=document.querySelector('canvas.poster-canvas');return c?c.toDataURL('image/png'):'';}")
    if not isinstance(url, str) or not url.startswith("data:image/png;base64,"):
        return {"ok": False, "len": len(url or "")}
    raw = base64.b64decode(url.split(",", 1)[1])
    path.write_bytes(raw)
    return {"ok": True, "path": str(path), "bytes": len(raw)}


def open_poster(pg, mobile: bool = True, expect_ready: bool = True, timeout: int = 9000) -> None:
    tap_sel(pg, '[data-flow-cta="poster"]', mobile)
    pg.wait_for_selector('[data-poster-root]', state='attached', timeout=timeout)
    if expect_ready:
        pg.wait_for_function("()=>{const r=document.querySelector('[data-poster-root]');const b=document.querySelector('[data-poster-save]');return !!r&&r.dataset.posterState==='ready'&&b&&!b.disabled;}", timeout=timeout)
    pg.wait_for_timeout(260)


def open_fixture(browser, base: str, snapshot: dict, w: int = 390, h: int = 844, mobile: bool = True, inits: list[str] | None = None, reduced: bool = False):
    all_inits = [storage_init(snapshot)] + list(inits or [])
    ctx, pg, rec = new_ctx(browser, w, h, mobile, all_inits, reduced=reduced)
    pg.goto(qurl(base, mode="daily"), wait_until="load", timeout=30000)
    pg.wait_for_selector('[data-flow="daily"]', timeout=15000)
    wait_act(pg, "evening", timeout=15000)
    pg.wait_for_timeout(260)
    return ctx, pg, rec


def png_info(path: Path) -> dict:
    try:
        raw = path.read_bytes()
        sig = raw[:8] == PNG_SIG
        w = h = 0
        if sig and len(raw) >= 24 and raw[12:16] == b"IHDR":
            w, h = struct.unpack(">II", raw[16:24])
        return {"ok": bool(sig and w > 0 and h > 0), "bytes": len(raw), "sig": sig, "w": w, "h": h, "path": str(path)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": repr(exc)}


def allowed_poster_request(url: str, base: str) -> bool:
    """点击后唯一允许的新请求：同源、Vite dev 的 poster 静态模块（生产等价于同源 async chunk/CSS）。"""
    u = urlsplit(url)
    b = urlsplit(base)
    if u.scheme != b.scheme or u.netloc != b.netloc:
        return False
    p = u.path
    if "/laoyou-api" in p or p.rstrip("/").endswith("/daily") or "/daily" in p:
        return False
    return bool(re.search(r"/src/render/poster(View|Canvas|Export|Layout)?\.ts$", p)) or bool(re.search(r"/assets/.*poster.*\.(js|css)$", p))


def forbidden_url(url: str, base: str) -> bool:
    u = urlsplit(url)
    b = urlsplit(base)
    if u.scheme != b.scheme or u.netloc != b.netloc:
        return True
    if "/laoyou-api" in u.path or u.path.rstrip("/").endswith("/daily") or "/daily" in u.path:
        return True
    if re.search(r"\.(png|jpe?g|webp|gif|svg|woff2?|ttf|otf|mp3|wav|ogg)(\?|$)", u.path, re.I):
        return True
    return False


# ---------------------------------------------------------------- primary : real four-day play

def run_primary(browser, base: str) -> dict:
    ctx, pg, rec = new_ctx(browser, 390, 844, True)
    out: dict = {"error": None, "days": {}, "snapshots": {}}
    try:
        url = qurl(base, mode="daily", daily="live", arm="C", seed=SEED, livepace="fast")
        enter_daily(pg, url, True)
        for day in (1, 2, 3, 4):
            t0 = time.time()
            play_one_day(pg, True)
            info = pg.evaluate(EVENING_JS)
            drec: dict = {"elapsed": round(time.time() - t0, 1), "evening": info}
            out["days"][str(day)] = drec
            pg.screenshot(path=str(EVID / ("mb94-evening-day%d.png" % day)), full_page=False)
            if info.get("posterBtn"):
                if day == 3:
                    out["entry_geom"] = pg.evaluate(ENTRY_GEOM_JS)
                    out["perf_before_click"] = info.get("perfPoster")
                    out["req_before_first_open"] = len(rec["requests"])
                    # ---- open #1 : touch entry, ready, pixels, focus ring, Tab trap, Esc
                    open_poster(pg, True)
                    drec["open1"] = pg.evaluate(OVERLAY_JS)
                    drec["stats1"] = pg.evaluate(CANVAS_STATS_JS)
                    drec["canvas_png"] = save_canvas_png(pg, EVID / "mb94-poster-day3.png")
                    pg.screenshot(path=str(EVID / "mb94-poster-overlay-day3.png"), full_page=False)
                    drec["req_after_open"] = [r["url"] for r in rec["requests"][out["req_before_first_open"]:]]
                    tabs = []
                    for _ in range(9):
                        pg.keyboard.press("Tab")
                        tabs.append(pg.evaluate("()=>{const a=document.activeElement;const d=document.querySelector('.poster-dialog');const cs=a?getComputedStyle(a):null;return {tag:a?a.tagName:'',cls:(a&&a.className)||'',text:(a?a.textContent:'').trim().slice(0,24),inside:!!(d&&a&&d.contains(a)),outline:cs?cs.outlineStyle+' '+cs.outlineWidth:'',shadow:cs?cs.boxShadow:'',isSave:!!(a&&a.matches('[data-poster-save]')),isClose:!!(a&&a.matches('[data-poster-close]'))};}"))
                    shifts = []
                    for _ in range(3):
                        pg.keyboard.press("Shift+Tab")
                        shifts.append(pg.evaluate("()=>{const a=document.activeElement;const d=document.querySelector('.poster-dialog');return {tag:a?a.tagName:'',cls:(a&&a.className)||'',inside:!!(d&&a&&d.contains(a))};}"))
                    drec["tab_cycle"] = tabs
                    drec["shift_tab"] = shifts
                    pg.keyboard.press("Escape")
                    wait_closed(pg)
                    drec["after_esc"] = pg.evaluate("()=>{const a=document.activeElement;const st=document.getElementById('stage');return {root:!!document.querySelector('[data-poster-root]'),activeCls:(a&&a.className)||'',activeIsPoster:!!(a&&a.matches('[data-flow-cta=\"poster\"]')),stageInert:!!(st&&st.hasAttribute('inert')),htmlOpen:document.documentElement.classList.contains('poster-open'),bodyOpen:document.body.classList.contains('poster-open')};}")
                    # ---- open #2 : history back closes, focus returns
                    open_poster(pg, True)
                    pg.evaluate("()=>history.back()")
                    wait_closed(pg)
                    drec["after_back"] = pg.evaluate("()=>{const a=document.activeElement;return {root:!!document.querySelector('[data-poster-root]'),activeCls:(a&&a.className)||'',activeIsPoster:!!(a&&a.matches('[data-flow-cta=\"poster\"]')),act:document.querySelector('[data-flow=\"daily\"]')?.dataset.act||''};}")
                    # ---- open #3 : deterministic same-data hash, zero new requests, bottom touch close
                    n_before = len(rec["requests"])
                    open_poster(pg, True)
                    drec["stats_reopen"] = pg.evaluate(CANVAS_STATS_JS)
                    drec["req_reopen"] = rec["requests"][n_before:]
                    tap_sel(pg, '[data-poster-close="bottom"]', True)
                    wait_closed(pg)
                    drec["after_bottom_close"] = pg.evaluate("()=>{const a=document.activeElement;return {root:!!document.querySelector('[data-poster-root]'),activeCls:(a&&a.className)||''};}")
                    # ---- offline cached reopen (module already imported) hash equal, no requests
                    n_before = len(rec["requests"])
                    ctx.set_offline(True)
                    pg.wait_for_timeout(120)
                    open_poster(pg, True)
                    drec["stats_offline_cached"] = pg.evaluate(CANVAS_STATS_JS)
                    drec["req_offline_cached"] = rec["requests"][n_before:]
                    pg.keyboard.press("Escape")
                    wait_closed(pg)
                    ctx.set_offline(False)
                    pg.wait_for_timeout(180)
                else:  # day 4
                    open_poster(pg, True)
                    drec["open4"] = pg.evaluate(OVERLAY_JS)
                    drec["stats4"] = pg.evaluate(CANVAS_STATS_JS)
                    drec["canvas_png"] = save_canvas_png(pg, EVID / "mb94-poster-day4.png")
                    pg.screenshot(path=str(EVID / "mb94-poster-overlay-day4.png"), full_page=False)
                    pg.keyboard.press("Escape")
                    wait_closed(pg)
            if day == 3:
                out["snapshots"]["day3"] = get_storage(pg)
            if day == 4:
                out["snapshots"]["day4"] = get_storage(pg)
            if day < 4:
                tap_sel(pg, '[data-flow-cta="next-day"]', True)
                wait_act(pg, "morning", timeout=10000)
                pg.wait_for_timeout(200)
        out["all_requests_count"] = len(rec["requests"])
        out["forbidden_requests"] = [r["url"] for r in rec["requests"] if forbidden_url(r["url"], base)]
    except Exception as exc:  # noqa: BLE001
        out["error"] = repr(exc)
    finally:
        out["page_errors"] = list(rec["page_errors"])
        out["console_errors"] = list(rec["console_errors"])
        out["console_expected"] = len(rec["console_expected"])
        ctx.close()
    return out


# ---------------------------------------------------------------- fixture scenarios

def snapshot_without_menu_sold(snapshot: dict, day: int = 3) -> dict:
    s = deepcopy(snapshot)
    st = json.loads(s[SAVE_KEY])
    days = st.get("days") or []
    hit = 0
    for rec in reversed(days):
        if rec.get("day") == day:
            rec.pop("menuSold", None)
            hit += 1
            break
    s[SAVE_KEY] = json.dumps(st, ensure_ascii=False, separators=(",", ":"))
    s["__mb94_dropped"] = str(hit)
    return s


def run_drop_menu_sold(browser, base: str, snap3: dict) -> dict:
    ctx, pg, rec = (None, None, None)
    out: dict = {"error": None}
    try:
        snap = snapshot_without_menu_sold(snap3)
        ctx, pg, rec = open_fixture(browser, base, snap)
        out["evening"] = pg.evaluate(EVENING_JS)
        out["main_click"] = js_click(pg, '[data-flow-cta="next-day"]')
        try:
            wait_act(pg, "morning", timeout=8000)
            out["next_morning"] = True
        except Exception as exc:  # noqa: BLE001
            out["next_morning"] = False
            out["next_error"] = repr(exc)
    except Exception as exc:  # noqa: BLE001
        out["error"] = repr(exc)
    finally:
        if rec is not None:
            out["page_errors"] = list(rec["page_errors"])
            out["console_errors"] = list(rec["console_errors"])
        if ctx is not None:
            ctx.close()
    return out


def run_download(browser, base: str, snap3: dict, save_file: bool = True, expect: bool = True) -> dict:
    ctx = pg = rec = None
    out: dict = {"error": None, "downloads": []}
    try:
        ctx, pg, rec = open_fixture(browser, base, snap3, inits=[URL_COUNTER_JS, NO_SHARE_JS])
        open_poster(pg, True)
        out["overlay_ready"] = pg.evaluate(OVERLAY_JS)
        out["req_before_save"] = len(rec["requests"])
        if expect:
            with pg.expect_download(timeout=9000) as dl:
                tap_sel(pg, '[data-poster-save]', True)
            d = dl.value
            out["suggested"] = d.suggested_filename
            path = EVID / "mb94-poster-download.png"
            d.save_as(str(path))
            out["png"] = png_info(path)
            pg.wait_for_function("()=>document.querySelector('[data-poster-root]')?.dataset.posterExport==='downloaded'", timeout=5000)
        else:
            tap_sel(pg, '[data-poster-save]', True)
            try:
                pg.wait_for_function("()=>{const r=document.querySelector('[data-poster-root]');return !!r&&['downloaded','error','longpress','cancelled','shared'].includes(r.dataset.posterExport||'');}", timeout=5000)
            except Exception:
                pass
        pg.wait_for_timeout(1350)
        out["after"] = pg.evaluate(OVERLAY_JS)
        out["urls"] = pg.evaluate("()=>window.__mb94Url||null")
        out["url_err"] = pg.evaluate("()=>window.__mb94UrlErr||null")
        out["req_after_save"] = len(rec["requests"]) - out["req_before_save"]
        out["download_events"] = list(rec["downloads"])
        out["page_errors"] = list(rec["page_errors"])
        out["console_errors"] = list(rec["console_errors"])
        # close, ensure no second revoke / no leak
        pg.keyboard.press("Escape")
        wait_closed(pg)
        pg.wait_for_timeout(200)
        out["urls_after_close"] = pg.evaluate("()=>window.__mb94Url||null")
        out["overlay_after_close_present"] = pg.evaluate("()=>!!document.querySelector('[data-poster-root]')")
    except Exception as exc:  # noqa: BLE001
        out["error"] = repr(exc)
        if pg is not None and rec is not None:
            out["download_events"] = list(rec["downloads"])
            out["page_errors"] = list(rec["page_errors"])
    finally:
        if ctx is not None:
            ctx.close()
    return out


def run_share_mode(browser, base: str, snap3: dict, mode: str, expect_download: bool = True) -> dict:
    ctx = pg = rec = None
    out: dict = {"error": None, "mode": mode}
    try:
        ctx, pg, rec = open_fixture(browser, base, snap3, inits=[URL_COUNTER_JS, share_init(mode)])
        open_poster(pg, True)
        out["overlay_ready"] = bool((pg.evaluate(OVERLAY_JS) or {}).get("state") == "ready")
        out["req_before_save"] = len(rec["requests"])
        if mode == "typeerror" and expect_download:
            with pg.expect_download(timeout=9000) as dl:
                tap_sel(pg, '[data-poster-save]', True)
            d = dl.value
            out["suggested"] = d.suggested_filename
            path = EVID / "mb94-poster-share-fallback.png"
            d.save_as(str(path))
            out["png"] = png_info(path)
            pg.wait_for_function("()=>document.querySelector('[data-poster-root]')?.dataset.posterExport==='downloaded'", timeout=5000)
            pg.wait_for_timeout(1350)
        else:
            tap_sel(pg, '[data-poster-save]', True)
            pg.wait_for_function("()=>{const r=document.querySelector('[data-poster-root]');return !!r&&['shared','cancelled','error','downloaded'].includes(r.dataset.posterExport||'');}", timeout=5000)
            pg.wait_for_timeout(450)
        out["after"] = pg.evaluate(OVERLAY_JS)
        out["share"] = pg.evaluate("()=>window.__mb94Share||null")
        out["urls"] = pg.evaluate("()=>window.__mb94Url||null")
        out["req_after_save"] = len(rec["requests"]) - out["req_before_save"]
        out["download_events"] = list(rec["downloads"])
        out["page_errors"] = list(rec["page_errors"])
        out["console_errors"] = list(rec["console_errors"])
        # close & cleanup
        pg.keyboard.press("Escape")
        wait_closed(pg)
        out["urls_after_close"] = pg.evaluate("()=>window.__mb94Url||null")
    except Exception as exc:  # noqa: BLE001
        out["error"] = repr(exc)
        if pg is not None and rec is not None:
            out["download_events"] = list(rec["downloads"])
            out["page_errors"] = list(rec["page_errors"])
    finally:
        if ctx is not None:
            ctx.close()
    return out


def run_longpress(browser, base: str, snap3: dict) -> dict:
    ctx = pg = rec = None
    out: dict = {"error": None}
    try:
        ctx, pg, rec = open_fixture(browser, base, snap3, inits=[NO_SHARE_NO_URL_JS])
        open_poster(pg, True)
        out["req_before_save"] = len(rec["requests"])
        tap_sel(pg, '[data-poster-save]', True)
        pg.wait_for_function("()=>document.querySelector('[data-poster-root]')?.dataset.posterExport==='longpress'", timeout=5000)
        pg.wait_for_timeout(300)
        out["after"] = pg.evaluate(OVERLAY_JS)
        out["req_after_save"] = len(rec["requests"]) - out["req_before_save"]
        pg.keyboard.press("Escape")
        wait_closed(pg)
        out["root_after_close"] = pg.evaluate("()=>!!document.querySelector('[data-poster-root]')")
        out["page_errors"] = list(rec["page_errors"])
        out["console_errors"] = list(rec["console_errors"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = repr(exc)
        if rec is not None:
            out["page_errors"] = list(rec["page_errors"])
            out["console_errors"] = list(rec["console_errors"])
    finally:
        if ctx is not None:
            ctx.close()
    return out


def run_no2d(browser, base: str, snap3: dict) -> dict:
    ctx = pg = rec = None
    out: dict = {"error": None}
    try:
        ctx, pg, rec = open_fixture(browser, base, snap3, inits=[NO_2D_JS])
        out["evening"] = pg.evaluate(EVENING_JS)
        out["main_click"] = js_click(pg, '[data-flow-cta="next-day"]')
        try:
            wait_act(pg, "morning", timeout=8000)
            out["next_morning"] = True
        except Exception as exc:  # noqa: BLE001
            out["next_morning"] = False
            out["next_error"] = repr(exc)
        out["dialogs"] = pg.evaluate("()=>document.querySelectorAll('[data-poster-root]').length")
    except Exception as exc:  # noqa: BLE001
        out["error"] = repr(exc)
    finally:
        if rec is not None:
            out["page_errors"] = list(rec["page_errors"])
            out["console_errors"] = list(rec["console_errors"])
        if ctx is not None:
            ctx.close()
    return out


def run_font_fail(browser, base: str, snap3: dict) -> dict:
    ctx = pg = rec = None
    out: dict = {"error": None}
    try:
        ctx, pg, rec = open_fixture(browser, base, snap3, inits=[FONT_FAIL_JS])
        tap_sel(pg, '[data-flow-cta="poster"]', True)
        pg.wait_for_selector('[data-poster-root]', state='attached', timeout=8000)
        pg.wait_for_function("()=>{const r=document.querySelector('[data-poster-root]');return !!r&&r.dataset.posterState==='error';}", timeout=8000)
        pg.wait_for_timeout(260)
        out["overlay"] = pg.evaluate(OVERLAY_JS)
        out["font_err"] = pg.evaluate("()=>window.__mb94FontErr||null")
        # close and ensure main flow still works
        tap_sel(pg, '[data-poster-close="top"]', True)
        wait_closed(pg)
        out["mainBtnAfter"] = pg.evaluate("()=>{const b=document.querySelector('[data-flow-cta=\"next-day\"]');return b?{disabled:!!b.disabled,text:(b.textContent||'').trim()}:null;}")
        out["rootAfter"] = pg.evaluate("()=>!!document.querySelector('[data-poster-root]')")
        out["page_errors"] = list(rec["page_errors"])
        out["console_errors"] = list(rec["console_errors"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = repr(exc)
        if rec is not None:
            out["page_errors"] = list(rec["page_errors"])
                # keep console errors if any
            out["console_errors"] = list(rec["console_errors"])
    finally:
        if ctx is not None:
            ctx.close()
    return out


def run_cold_chunk_fail(browser, base: str, snap3: dict) -> dict:
    ctx = pg = rec = None
    out: dict = {"error": None}
    try:
        ctx, pg, rec = new_ctx(browser, 390, 844, True, [storage_init(snap3)])
        ctx.route(re.compile(r".*/src/render/posterView\.ts.*"), lambda route: route.abort())
        pg.goto(qurl(base, mode="daily"), wait_until="load", timeout=30000)
        pg.wait_for_selector('[data-flow="daily"]', timeout=15000)
        wait_act(pg, "evening", timeout=15000)
        pg.wait_for_timeout(260)
        rec["allow_resource_error"] = True
        out["posterBtn"] = pg.evaluate("()=>{const b=document.querySelector('[data-flow-cta=\"poster\"]');return !!b;}")
        tap_sel(pg, '[data-flow-cta="poster"]', True)
        pg.wait_for_function("()=>{const n=document.querySelector('[data-flow-poster-note]');return !!n&&!n.hidden&&(n.textContent||'').trim().length>0;}", timeout=6000)
        out["note"] = pg.evaluate("()=>{const n=document.querySelector('[data-flow-poster-note]');return {hidden:n.hidden,text:(n.textContent||'').trim()};}")
        out["dialog"] = pg.evaluate("()=>!!document.querySelector('[data-poster-root]')")
        out["mainText"] = pg.evaluate("()=>{const b=document.querySelector('[data-flow-cta=\"next-day\"]');return b?(b.textContent||'').trim():null;}")
        js_click(pg, '[data-flow-cta="next-day"]')
        try:
            wait_act(pg, "morning", timeout=8000)
            out["next_morning"] = True
        except Exception as exc:  # noqa: BLE001
            out["next_morning"] = False
            out["next_error"] = repr(exc)
        out["page_errors"] = list(rec["page_errors"])
        out["console_errors"] = list(rec["console_errors"])
        out["console_expected"] = len(rec["console_expected"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = repr(exc)
        if rec is not None:
            out["page_errors"] = list(rec["page_errors"])
            out["console_errors"] = list(rec["console_errors"])
    finally:
        if ctx is not None:
            ctx.close()
    return out


def run_reduced(browser, base: str, snap3: dict) -> dict:
    ctx = pg = rec = None
    out: dict = {"error": None}
    try:
        ctx, pg, rec = open_fixture(browser, base, snap3, reduced=True)
        out["mql"] = pg.evaluate("()=>matchMedia('(prefers-reduced-motion: reduce)').matches")
        open_poster(pg, True)
        out["overlay"] = pg.evaluate(OVERLAY_JS)
        out["anim"] = pg.evaluate(ANIM_JS)
        out["stats"] = pg.evaluate(CANVAS_STATS_JS)
        pg.keyboard.press("Escape")
        wait_closed(pg)
        out["closed"] = True
        out["page_errors"] = list(rec["page_errors"])
        out["console_errors"] = list(rec["console_errors"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = repr(exc)
    finally:
        if ctx is not None:
            ctx.close()
    return out


def run_viewport(browser, base: str, snap3: dict, w: int, h: int, mobile: bool) -> dict:
    ctx = pg = rec = None
    out: dict = {"w": w, "h": h, "mobile": mobile, "error": None}
    try:
        ctx, pg, rec = open_fixture(browser, base, snap3, w=w, h=h, mobile=mobile)
        out["entry"] = pg.evaluate(ENTRY_GEOM_JS)
        open_poster(pg, mobile)
        out["overlay"] = pg.evaluate(OVERLAY_JS)
        out["stats"] = pg.evaluate(CANVAS_STATS_JS)
        shot = EVID / ("mb94-layout-%dx%d.png" % (w, h))
        pg.screenshot(path=str(shot), full_page=False)
        out["shot"] = str(shot)
        if mobile:
            tap_sel(pg, '[data-poster-close="bottom"]', True)
            wait_closed(pg)
            out["closed_by_touch"] = True
        else:
            pg.keyboard.press("Escape")
            wait_closed(pg)
            out["closed_by_esc"] = True
        out["page_errors"] = list(rec["page_errors"])
        out["console_errors"] = list(rec["console_errors"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = repr(exc)
    finally:
        if ctx is not None:
            ctx.close()
    return out


# ---------------------------------------------------------------- mutations

def fixture_hash(browser, base: str, snapshot: dict) -> dict:
    ctx = pg = rec = None
    out: dict = {"error": None}
    try:
        ctx, pg, rec = open_fixture(browser, base, snapshot)
        out["evening"] = pg.evaluate(EVENING_JS)
        if out["evening"].get("posterBtn"):
            open_poster(pg, True)
            out["stats"] = pg.evaluate(CANVAS_STATS_JS)
            out["overlay"] = pg.evaluate(OVERLAY_JS)
            out["ready"] = bool((out["overlay"] or {}).get("state") == "ready")
        else:
            out["ready"] = False
        out["page_errors"] = list(rec["page_errors"])
        out["console_errors"] = list(rec["console_errors"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = repr(exc)
    finally:
        if ctx is not None:
            ctx.close()
    return out


def mutation_output(name: str, summary: dict, lines: list[str]) -> int:
    (EVID / ("mb94-mutate-%s.json" % name)).write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    (EVID / ("mb94-mutate-%s.txt" % name)).write_text("\n".join(lines) + "\n", encoding="utf-8")
    for ln in lines:
        print(ln, flush=True)
    return 0 if summary.get("valid_red") else 2


def run_mutate(browser, base: str, mode: str, snap3: dict, snap4: dict) -> int:
    lines: list[str] = []
    summary: dict = {"mutate": mode, "url": base}
    mut = None
    try:
        if mode == "placeholder":
            old = """      shopName,
      day,
      topDish,
      topDishCount,
      revenue,
      amoLine,
      theme: POSTER_THEME,
      dateLabel: posterDateLabel(day),"""
            new = """      shopName: "占位小报店",
      day: 1,
      topDish: "老友粉",
      topDishCount: 1,
      revenue: "88",
      amoLine: "占位句子。",
      theme: POSTER_THEME,
      dateLabel: posterDateLabel(1),"""
            mut = SourceMutation(base, MODEL_TS, [(old, new)])
            with mut:
                r3 = fixture_hash(browser, base, snap3)
                r4 = fixture_hash(browser, base, snap4)
            control = bool(r3.get("ready") and r4.get("ready") and not r3.get("error") and not r4.get("error") and not r3.get("page_errors") and not r4.get("page_errors"))
            h3 = (r3.get("stats") or {}).get("hash")
            h4 = (r4.get("stats") or {}).get("hash")
            red = bool(h3 is not None and h4 is not None and h3 == h4)
            summary.update({"red_assertions": red, "control_green": control, "valid_red": control and red, "hash_day3": h3, "hash_day4": h4, "r3": r3, "r4": r4})
            lines.append("mutate=placeholder expect P-05 coupling RED (day3 hash == day4 hash) while entry/ready GREEN")
            lines.append("hash_day3=%s hash_day4=%s equal=%s" % (h3, h4, h3 == h4))
            lines.append("control: ready3=%s ready4=%s errors=%s/%s" % (r3.get("ready"), r4.get("ready"), r3.get("page_errors"), r4.get("page_errors")))
        elif mode == "share-fail":
            old = "        // 其它异常（NotAllowedError/TypeError/网络/权限）落二级。"
            new = "        throw err; // mb94 share-fail ablation"
            mut = SourceMutation(base, EXPORT_TS, [(old, new)])
            with mut:
                # fake navigator.share 抛 TypeError → sharePoster 的 catch 中注入 throw → onSave 吞为 export=error
                res = run_share_mode(browser, base, snap3, "typeerror", expect_download=False)
            after = res.get("after") or {}
            export_state = after.get("posterExport") or ""
            dl = res.get("download_events") or []
            control = bool(res.get("error") is None and res.get("overlay_ready") and not res.get("page_errors"))
            red = bool(export_state != "downloaded" and len(dl) == 0)
            summary.update({"red_assertions": red, "control_green": control, "valid_red": control and red, "result": res})
            lines.append("mutate=share-fail expect fallback-download RED while overlay ready GREEN")
            lines.append("posterExport=%r downloads=%s error=%r" % (export_state, dl, res.get("error")))
            lines.append("control: overlay_ready=%s page_errors=%s" % (res.get("overlay_ready"), res.get("page_errors")))
        elif mode == "no-revoke":
            old = """  try {
    entry.api.revokeObjectURL(entry.url);
  } catch {
    /* 回收失败不影响已经完成的下载/预览 */
  }"""
            new = """  try {
    void entry; // mb94 no-revoke ablation
  } catch {
    /* noop */
  }"""
            mut = SourceMutation(base, EXPORT_TS, [(old, new)])
            with mut:
                res = run_download(browser, base, snap3, expect=True)
            urls = res.get("urls") or {}
            created = int(urls.get("created") or 0)
            revoked = int(urls.get("revoked") or 0)
            after = res.get("after") or {}
            control = bool(res.get("error") is None and after.get("posterExport") == "downloaded" and res.get("suggested") == "老友晚报-第3天.png" and not res.get("page_errors"))
            red = bool(created > 0 and revoked < created)
            summary.update({"red_assertions": red, "control_green": control, "valid_red": control and red, "created": created, "revoked": revoked, "result": res})
            lines.append("mutate=no-revoke expect URL revoke RED while download still succeeds GREEN")
            lines.append("createObjectURL=%s revokeObjectURL=%s url_err=%s" % (created, revoked, res.get("url_err")))
            lines.append("control: export=%s suggested=%s error=%r page_errors=%s" % (after.get("posterExport"), res.get("suggested"), res.get("error"), res.get("page_errors")))
        else:
            raise RuntimeError("unknown mutate " + mode)
    except Exception as exc:  # noqa: BLE001
        summary["error"] = repr(exc)
        lines.append("MUTATE ERROR: %r" % (exc,))
    finally:
        if mut is not None and getattr(mut, "original", None) and not getattr(mut, "restored", False):
            try:
                mut.restore()
            except Exception as exc:  # noqa: BLE001
                lines.append("RESTORE ERROR: %r" % (exc,))
    summary["restored"] = bool(mut is not None and getattr(mut, "restored", False))
    if mut is not None:
        try:
            summary["mutation_contract"] = mut.witness()
        except Exception:
            pass
    lines.append("RESULT %s mutate=%s restored=%s" % ("RED(as expected)" if summary.get("valid_red") else "NOT RED / ERROR", mode, summary.get("restored")))
    return mutation_output(mode, summary, lines)


# ---------------------------------------------------------------- main

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--mutate", default="", choices=["", "placeholder", "share-fail", "no-revoke"])
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    EVID.mkdir(parents=True, exist_ok=True)
    probe_watchdog.arm("mb94")

    results: list[dict] = []

    def add(name: str, ok: bool, msg: str) -> None:
        results.append({"name": name, "ok": bool(ok), "msg": msg})

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            ok_dev = dev_guard.serves_source(args.url, 'data-flow-cta="poster"', "/src/flow/shell.ts", 300000)
            if not ok_dev:
                print("SKIP mb94: needs_dev_server: dev 4259 not serving shell.ts with poster entry on " + args.url, flush=True)
                return 97
            if args.mutate:
                # mutations need both real day snapshots；正常跑过会落 runs/mb94-fixtures.tmp.json 以便快速重跑消融
                snaps: dict = {}
                if FIXTURES.exists():
                    try:
                        snaps = json.loads(FIXTURES.read_text(encoding="utf-8"))
                    except Exception:
                        snaps = {}
                if "day3" not in snaps or "day4" not in snaps:
                    prim = run_primary(browser, args.url)
                    snaps = prim.get("snapshots") or {}
                    if prim.get("error") or "day3" not in snaps or "day4" not in snaps:
                        print("MUTATE SETUP ERROR: primary snapshots unavailable: %r" % (prim.get("error"),), flush=True)
                        return 2
                    FIXTURES.write_text(json.dumps(snaps, ensure_ascii=False), encoding="utf-8")
                return run_mutate(browser, args.url, args.mutate, snaps["day3"], snaps["day4"])

            data: dict = {"url": args.url, "seed": SEED, "slug": SLUG, "started": time.strftime("%Y-%m-%d %H:%M:%S")}
            prim = run_primary(browser, args.url)
            data["primary"] = prim
            if (prim.get("snapshots") or {}).get("day3") and (prim.get("snapshots") or {}).get("day4"):
                FIXTURES.parent.mkdir(parents=True, exist_ok=True)
                FIXTURES.write_text(json.dumps(prim["snapshots"], ensure_ascii=False), encoding="utf-8")
            d1, d2, d3, d4 = (prim.get("days") or {}).get("1", {}), (prim.get("days") or {}).get("2", {}), (prim.get("days") or {}).get("3", {}), (prim.get("days") or {}).get("4", {})
            p1, p2, p3, p4 = (d1.get("evening") or {}), (d2.get("evening") or {}), (d3.get("evening") or {}), (d4.get("evening") or {})
            snaps = prim.get("snapshots") or {}
            snap3, snap4 = snaps.get("day3"), snaps.get("day4")

            # P-01 entrance gate: days 1/2 hidden (MB93 memory silent) and day3/4 present, main untouched
            add("p01_entry_gate_days",
                bool(prim.get("error") is None and d1 and d2 and d3 and d4 and p1.get("posterBtn") is None and p2.get("posterBtn") is None and p3.get("posterBtn") is not None and p4.get("posterBtn") is not None and p3.get("mainBtn") is not None and p3["mainBtn"]["text"] == "收下晚报，等明天" and "把今天印成晚报" in p3["posterBtn"]["text"] and not prim.get("page_errors") and not prim.get("console_errors")),
                "d1.poster=%s d2.poster=%s d3.poster=%s d4.poster=%s main=%r amo=%r page_errors=%s console_errors=%s err=%s" % (
                    (p1.get("posterBtn") or {}).get("text"), (p2.get("posterBtn") or {}).get("text"), (p3.get("posterBtn") or {}).get("text"), (p4.get("posterBtn") or {}).get("text"), (p3.get("mainBtn") or {}).get("text"), p3.get("amo"), prim.get("page_errors"), prim.get("console_errors"), prim.get("error")))

            # P-02 lazy load: before click no poster modules/DOM; after click only same-origin poster static modules
            req_open = d3.get("req_after_open") or []
            perf_before = prim.get("perf_before_click") or []
            lazy_ok = bool(perf_before == [] and len(req_open) >= 1 and all(allowed_poster_request(u, args.url) for u in req_open) and any("poster" in u for u in req_open))
            add("p02_lazy_open_only", lazy_ok, "perf_before=%s new_requests=%s" % ([Path(u).name for u in perf_before], [urlsplit(u).path for u in req_open]))

            o1 = d3.get("open1") or {}
            c3 = d3.get("stats1") or {}
            overlay_ok = bool(o1.get("present") and o1.get("role") == "dialog" and o1.get("ariaModal") == "true" and o1.get("labelledby") == "poster-dialog-title" and o1.get("labelText") == "晚报小报" and o1.get("theme") == "paper" and o1.get("canvasW") == 1080 and o1.get("canvasH") == 1440 and o1.get("canvasState") == "ready")
            add("p03_overlay_canvas_1080x1440", overlay_ok, "role=%s ariaModal=%s label=%r theme=%s canvas=%sx%s state=%s controls=%s" % (o1.get("role"), o1.get("ariaModal"), o1.get("labelText"), o1.get("theme"), o1.get("canvasW"), o1.get("canvasH"), o1.get("canvasState"), [(c.get("name"), c.get("missing"), c.get("minDim"), c.get("hit")) for c in (o1.get("controls") or [])]))

            px_ok = bool(c3 and not c3.get("missing") and c3.get("alpha") == 1080 * 1440 and c3.get("nonBgRatio", 0) >= 0.08 and c3.get("distinctQuants", 0) >= 8 and c3.get("darkRatio", 0) >= 0.01 and (d3.get("canvas_png") or {}).get("ok"))
            add("p04_real_pixels_ink", px_ok, "alpha=%s nonBg=%s darkRatio=%s quants=%s hash=%s png=%s" % (c3.get("alpha"), c3.get("nonBgRatio"), c3.get("darkRatio"), c3.get("distinctQuants"), c3.get("hash"), d3.get("canvas_png")))

            c4 = d4.get("stats4") or {}
            couple_ok = bool(c3.get("hash") is not None and c4.get("hash") is not None and c3.get("hash") != c4.get("hash") and p3.get("stats") != p4.get("stats"))
            add("p05_real_data_coupling_two_days", couple_ok, "day3 hash=%s stats=%s ; day4 hash=%s stats=%s" % (c3.get("hash"), p3.get("stats"), c4.get("hash"), p4.get("stats")))
            data["stats_day3"] = c3
            data["stats_day4"] = c4
            data["evening_day3"] = p3
            data["evening_day4"] = p4

            # P-06 drop real menuSold -> entry hidden, main button still advances
            drop_res = run_drop_menu_sold(browser, args.url, snap3) if snap3 else {"error": "no snap3"}
            data["drop_menu_sold"] = drop_res
            de = drop_res.get("evening") or {}
            drop_ok = bool(drop_res.get("error") is None and de.get("posterBtn") is None and de.get("mainBtn") is not None and drop_res.get("next_morning") and not drop_res.get("page_errors"))
            add("p06_missing_data_hides_entry", drop_ok, "poster=%r main=%r next_morning=%s error=%s page_errors=%s" % (de.get("posterBtn"), (de.get("mainBtn") or {}).get("text"), drop_res.get("next_morning"), drop_res.get("error"), drop_res.get("page_errors")))

            # P-07 focus initial + trap + focus-visible ring
            tabs = d3.get("tab_cycle") or []
            shifts = d3.get("shift_tab") or []
            focus_init = o1.get("focus") or {}
            outline_ok = bool(focus_init.get("inside") and (focus_init.get("outlineStyle") != "none" and focus_init.get("outlineWidth") not in ("0px", "", None)) or focus_init.get("boxShadow") not in (None, "none"))
            inside_tabs = bool(tabs and all(t.get("inside") for t in tabs) and all(t.get("inside") for t in shifts))
            visited = sorted({(t.get("tag"), t.get("cls")) for t in tabs if t.get("inside")})
            ring_ok = any((t.get("outline") not in ("none 0px", "none", "", None)) or (t.get("shadow") not in ("none", "", None)) for t in tabs if t.get("isSave") or t.get("isClose"))
            add("p07_focus_trap_and_ring", bool(focus_init.get("inside") and outline_ok and inside_tabs and ring_ok and len(visited) >= 2 and o1.get("stageInert") and o1.get("htmlPosterOpen")),
                "init=%s insideTabs=%s visited=%s ring=%s inert=%s htmlOpen=%s" % (focus_init, inside_tabs, visited, ring_ok, o1.get("stageInert"), o1.get("htmlPosterOpen")))

            # P-08 three close ways + focus return + cleanup
            ae = d3.get("after_esc") or {}
            ab = d3.get("after_back") or {}
            ac = d3.get("after_bottom_close") or {}
            esc_ok = bool(ae.get("root") is False and ae.get("activeIsPoster") and not ae.get("stageInert") and not ae.get("htmlOpen") and not ae.get("bodyOpen"))
            back_ok = bool(ab.get("root") is False and ab.get("activeIsPoster") and ab.get("act") == "evening")
            bottom_ok = bool(ac.get("root") is False and "daily-poster-open" in (ac.get("activeCls") or ""))
            add("p08_esc_button_back_close_restore", bool(esc_ok and back_ok and bottom_ok), "esc=%s back=%s bottom=%s" % (ae, ab, ac))

            # P-09 touch entry + bottom close hit/geometry (primary 390x844)
            eg = prim.get("entry_geom") or {}
            bottom_ctl = next((c for c in (o1.get("controls") or []) if c.get("name") == "bottom"), {})
            foot = o1.get("footRect") or {}
            touch_ok = bool(eg.get("posterSize", 0) >= 44 and eg.get("mainSize", 0) >= 44 and not eg.get("overlap") and eg.get("hitPoster") and eg.get("hitMain") and bottom_ok and bottom_ctl.get("minDim", 0) >= 44 and bottom_ctl.get("hit") and foot.get("bottom", 9999) <= (o1.get("viewport") or [0, 0])[1] + 1)
            add("p09_touch_entry_bottom_reach", touch_ok, "entry poster=%s main=%s overlap=%s hit=%s/%s bottomCtl=%s foot=%s" % (eg.get("posterSize"), eg.get("mainSize"), eg.get("overlap"), eg.get("hitPoster"), eg.get("hitMain"), (bottom_ctl.get("minDim"), bottom_ctl.get("hit")), foot))

            # P-10 download fallback real file + PNG signature/IHDR + URL created==revoked
            dl_res = run_download(browser, args.url, snap3, expect=True) if snap3 else {"error": "no snap3"}
            data["download"] = dl_res
            pg_dl = dl_res.get("png") or {}
            u = dl_res.get("urls") or {}
            u2 = dl_res.get("urls_after_close") or {}
            dl_ok = bool(dl_res.get("error") is None and dl_res.get("suggested") == "老友晚报-第3天.png" and pg_dl.get("ok") and pg_dl.get("w") == 1080 and pg_dl.get("h") == 1440 and pg_dl.get("bytes", 0) > 10000 and (dl_res.get("after") or {}).get("posterExport") == "downloaded" and int(u.get("created") or 0) >= 1 and u.get("created") == u.get("revoked") and not (u.get("live") or {}) and int(dl_res.get("req_after_save") or 0) == 0 and not dl_res.get("page_errors") and u2.get("created") == u2.get("revoked"))
            add("p10_download_png_and_url_revoke", dl_ok, "suggested=%r png=%s urls=%s urls_after_close=%s req_after_save=%s export=%s err=%s" % (dl_res.get("suggested"), pg_dl, u, u2, dl_res.get("req_after_save"), (dl_res.get("after") or {}).get("posterExport"), dl_res.get("error")))

            # P-11 system share first level
            sh_res = run_share_mode(browser, args.url, snap3, "resolve") if snap3 else {"error": "no snap3"}
            data["share_resolve"] = sh_res
            share = sh_res.get("share") or {}
            calls = share.get("calls") or []
            sh_ok = bool(sh_res.get("error") is None and len(calls) == 1 and calls[0].get("count") == 1 and calls[0].get("type") == "image/png" and calls[0].get("name") == "老友晚报-第3天.png" and (sh_res.get("after") or {}).get("posterExport") == "shared" and not (sh_res.get("downloads") or []) and int(sh_res.get("req_after_save") or 0) == 0 and not sh_res.get("page_errors"))
            add("p11_system_share_first", sh_ok, "share=%s export=%s downloads=%s req=%s err=%s" % (share, (sh_res.get("after") or {}).get("posterExport"), sh_res.get("downloads"), sh_res.get("req_after_save"), sh_res.get("error")))

            # P-12 cancel not error + share exception falls back to real download
            canc = run_share_mode(browser, args.url, snap3, "cancel") if snap3 else {"error": "no snap3"}
            data["share_cancel"] = canc
            ca = canc.get("after") or {}
            c_ok = bool(canc.get("error") is None and ca.get("posterExport") == "cancelled" and ca.get("present") is True and "取消" in (ca.get("statusText") or "") and not (canc.get("downloads") or []) and not canc.get("page_errors") and int((canc.get("urls") or {}).get("created") or 0) == 0)
            err_res = sh_res if False else None
            add("p12a_cancel_not_error", c_ok, "export=%s present=%s status=%r downloads=%s urls=%s err=%s" % (ca.get("posterExport"), ca.get("present"), ca.get("statusText"), canc.get("downloads"), canc.get("urls"), canc.get("error")))

            fb = run_share_mode(browser, args.url, snap3, "typeerror") if snap3 else {"error": "no snap3"}
            data["share_typeerror_fallback"] = fb
            fbp = fb.get("png") or {}
            fbu = fb.get("urls") or {}
            fb_ok = bool(fb.get("error") is None and (fb.get("after") or {}).get("posterExport") == "downloaded" and fb.get("suggested") == "老友晚报-第3天.png" and fbp.get("ok") and int(fbu.get("created") or 0) >= 1 and fbu.get("created") == fbu.get("revoked") and not fb.get("page_errors") and int(fb.get("req_after_save") or 0) == 0)
            add("p12b_share_exception_fallback_download", fb_ok, "export=%s suggested=%r png=%s urls=%s err=%s" % ((fb.get("after") or {}).get("posterExport"), fb.get("suggested"), fbp, fbu, fb.get("error")))

            # P-13 longpress third level
            lp = run_longpress(browser, args.url, snap3) if snap3 else {"error": "no snap3"}
            data["longpress"] = lp
            lpa = lp.get("after") or {}
            lp_ok = bool(lp.get("error") is None and lpa.get("posterExport") == "longpress" and lpa.get("state") == "longpress" and lpa.get("longTipHidden") is False and ("长按" in (lpa.get("longTipText") or "") or "截屏" in (lpa.get("longTipText") or "")) and lpa.get("canvasState") == "ready" and lpa.get("previewHidden") is True and not lp.get("page_errors") and int(lp.get("req_after_save") or 0) == 0)
            add("p13_longpress_third_level", lp_ok, "state=%s export=%s tip=%r tipHidden=%s previewHidden=%s canvas=%s rootAfter=%s err=%s" % (lpa.get("state"), lpa.get("posterExport"), lpa.get("longTipText"), lpa.get("longTipHidden"), lpa.get("previewHidden"), lpa.get("canvasState"), lp.get("root_after_close"), lp.get("error")))

            # P-14 zero new network: only click-time same-origin poster module fetches; export/share 0; no forbidden overall
            forbidden_open = [u for u in req_open if forbidden_url(u, args.url)]
            zero_ok = bool(lazy_ok and int(dl_res.get("req_after_save") or 0) == 0 and int(sh_res.get("req_after_save") or 0) == 0 and int((fb.get("req_after_save") if isinstance(fb, dict) else 0) or 0) == 0 and not forbidden_open and len(d3.get("req_reopen") or []) == 0 and len(d3.get("req_offline_cached") or []) == 0)
            data["app_boot_requests_informational"] = prim.get("forbidden_requests")
            add("p14_zero_new_network", zero_ok, "poster_open_new=%s forbidden_open=%s export_new(dl/share/fb)=%s/%s/%s reopen_new=%s offline_new=%s app_boot_informational=%s" % ([urlsplit(u).path for u in req_open], forbidden_open, dl_res.get("req_after_save"), sh_res.get("req_after_save"), fb.get("req_after_save"), len(d3.get("req_reopen") or []), len(d3.get("req_offline_cached") or []), len(prim.get("forbidden_requests") or [])))

            # P-15 offline cached and cold-chunk failure graceful
            cold = run_cold_chunk_fail(browser, args.url, snap3) if snap3 else {"error": "no snap3"}
            data["cold_chunk"] = cold
            co = d3.get("stats_offline_cached") or {}
            off_ok = bool(co.get("hash") == c3.get("hash") and co.get("state") == "ready" and len(d3.get("req_offline_cached") or []) == 0 and cold.get("error") is None and cold.get("dialog") is False and cold.get("note") and cold["note"].get("hidden") is False and "晚报还在" in cold["note"].get("text", "") and cold.get("next_morning") and not cold.get("page_errors") and not cold.get("console_errors"))
            add("p15_offline_cached_and_cold_chunk_safe", off_ok, "offline_hash=%s same=%s req=%s ; cold note=%r dialog=%s next_morning=%s errors=%s/%s err=%s" % (co.get("hash"), co.get("hash") == c3.get("hash"), len(d3.get("req_offline_cached") or []), (cold.get("note") or {}).get("text"), cold.get("dialog"), cold.get("next_morning"), cold.get("page_errors"), cold.get("console_errors"), cold.get("error")))

            # P-16 Canvas2D unavailable hides entry; font failure safe error; neither breaks main flow
            no2 = run_no2d(browser, args.url, snap3) if snap3 else {"error": "no snap3"}
            data["no2d"] = no2
            ne = no2.get("evening") or {}
            no2_ok = bool(no2.get("error") is None and ne.get("posterBtn") is None and ne.get("mainBtn") is not None and no2.get("next_morning") and no2.get("dialogs") == 0 and not no2.get("page_errors") and not no2.get("console_errors"))
            ff = run_font_fail(browser, args.url, snap3) if snap3 else {"error": "no snap3"}
            data["font_fail"] = ff
            fo = ff.get("overlay") or {}
            font_ok = bool(ff.get("error") is None and fo.get("state") == "error" and fo.get("canvasState") == "error" and "暂时画不出来" in (fo.get("statusText") or "") and any(c.get("name") == "save" and c.get("disabled") for c in (fo.get("controls") or [])) and ff.get("rootAfter") is False and ff.get("mainBtnAfter") and not ff.get("mainBtnAfter", {}).get("disabled") and not ff.get("page_errors") and not ff.get("console_errors"))
            add("p16a_canvas2d_unavailable_isolated", no2_ok, "poster=%r main=%r next_morning=%s dialogs=%s errors=%s/%s err=%s" % (ne.get("posterBtn"), (ne.get("mainBtn") or {}).get("text"), no2.get("next_morning"), no2.get("dialogs"), no2.get("page_errors"), no2.get("console_errors"), no2.get("error")))
            add("p16b_font_failure_safe_error", font_ok, "state=%s canvas=%s status=%r saveDisabled=%s rootAfter=%s mainAfter=%r errors=%s/%s err=%s" % (fo.get("state"), fo.get("canvasState"), fo.get("statusText"), [c.get("disabled") for c in (fo.get("controls") or []) if c.get("name") == "save"], ff.get("rootAfter"), ff.get("mainBtnAfter"), ff.get("page_errors"), ff.get("console_errors"), ff.get("error")))

            # P-17 reduced-motion zero animation + five viewports no overlap/overflow
            red_res = run_reduced(browser, args.url, snap3) if snap3 else {"error": "no snap3"}
            data["reduced"] = red_res
            anim = red_res.get("anim") or {}
            rows = anim.get("rows") or []
            no_anim = bool(rows and all((r.get("animDur") or 0) <= 0.001 and (r.get("transDur") or 0) <= 0.001 for r in rows))
            red_ok = bool(red_res.get("error") is None and red_res.get("mql") and (red_res.get("overlay") or {}).get("state") == "ready" and no_anim and red_res.get("closed"))
            add("p17a_reduced_motion_no_animation", red_ok, "mql=%s rows=%s err=%s" % (red_res.get("mql"), [(r.get("cls"), r.get("animDur"), r.get("transDur"), r.get("animationName")) for r in rows], red_res.get("error")))

            views = [(360, 640, True), (375, 667, True), (390, 844, True), (430, 932, True), (1440, 900, False)]
            layout_rows = []
            if snap3:
                for (vw, vh, mobile) in views:
                    row = run_viewport(browser, args.url, snap3, vw, vh, mobile)
                    layout_rows.append(row)
                    o = row.get("overlay") or {}
                    egv = row.get("entry") or {}
                    ctrls = o.get("controls") or []
                    ctl_ok = all(c.get("missing") is not True and c.get("inView") and c.get("hit") and c.get("minDim", 0) >= 44 for c in ctrls)
                    l_ok = bool(row.get("error") is None and o.get("present") and o.get("canvasState") == "ready" and o.get("canvasW") == 1080 and o.get("canvasH") == 1440 and o.get("canvasInView") and 0.70 <= (o.get("canvasAspect") or 0) <= 0.80 and not o.get("overflowX") and ctl_ok and egv.get("posterSize", 0) >= 44 and egv.get("mainSize", 0) >= 44 and not egv.get("overlap") and (o.get("footRect") or {}).get("bottom", 9999) <= vh + 1 and (row.get("closed_by_touch") or row.get("closed_by_esc")) and not row.get("page_errors") and not row.get("console_errors"))
                    add("p17b_layout_%dx%d" % (vw, vh), l_ok, "entry=%s/%s overlap=%s canvasRect=%s aspect=%s overflowX=%s controls=%s foot=%s err=%s" % (egv.get("posterSize"), egv.get("mainSize"), egv.get("overlap"), o.get("canvasRect"), o.get("canvasAspect"), o.get("overflowX"), [(c.get("name"), round(c.get("minDim", 0), 1), c.get("inView"), c.get("hit")) for c in ctrls], o.get("footRect"), row.get("error")))
            else:
                add("p17b_layout", False, "no snap3")
            data["layouts"] = layout_rows

            # P-18 same-data stable hashes + reopen/closed; different day differs already in P-05
            cr = d3.get("stats_reopen") or {}
            open_again_ok = bool(cr.get("hash") == c3.get("hash") and cr.get("state") == "ready" and d4.get("stats4") and d4["stats4"].get("hash") == c4.get("hash") and c4.get("hash") != c3.get("hash"))
            add("p18_reopen_deterministic_and_new_data_differs", open_again_ok, "day3=%s reopen=%s day4=%s" % (c3.get("hash"), cr.get("hash"), c4.get("hash")))

        finally:
            browser.close()

    total = len(results)
    passed = sum(1 for r in results if r["ok"])
    reds = [r for r in results if not r["ok"]]
    data.update({"passed": passed, "total": total, "red": len(reds), "results": results})
    outp = Path(args.out) if args.out else EVID / "mb94-probe.json"
    outp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(("ALL PASS %d/%d" % (passed, total)) if not reds else ("FAILED %d/%d" % (len(reds), total)), flush=True)
    for r in results:
        print(("PASS " if r["ok"] else "FAIL ") + r["name"] + " | " + r["msg"], flush=True)
    print("RESULT passed=%d total=%d mutate=%s seed=%s" % (passed, total, args.mutate or "none", SEED), flush=True)
    return 0 if not reds else 1


if __name__ == "__main__":
    raise SystemExit(main())
