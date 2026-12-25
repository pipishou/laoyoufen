# -*- coding: utf-8 -*-
"""批 MB91′ · 看得见的锅气 —— 营业幕落碗亮点/轨迹 + 进账金色小点探针。

必须先起 dev（vite --port 4258 --strictPort）：
  python -X utf8 tools/gate/mb91_probe.py --url http://localhost:4258/
  python -X utf8 tools/gate/mb91_probe.py --url http://localhost:4258/ --mutate fx-off

判据（见 runs/mb91/01-计划.md §4.2/§4.3）：
  P-01 canvas 挂载/2D 可用；P-02 几何与命中；P-03 出碗像素耦合；
  P-04 进账金色像素耦合；P-05 固定池≤80；P-06 降动效零粒子零帧；
  P-07 hidden 暂停恢复；P-08 四档+375×667 无遮挡；P-09 无 2D 隔离；
  P-10 短时 fps/长任务；P-11 无新增资源/存储键；A-01 fx-off 有效红。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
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

DEFAULT_URL = "http://localhost:4258/"
START = "7e4155f2"
SLUG = "mb91-2026-12-25"
EVID = GAME / "data" / "evidence" / SLUG
SEED = "164"
SHELL_TS = GAME / "src" / "flow" / "shell.ts"
PAGE_ERRORS: list[str] = []
CONSOLE_ERRORS: list[str] = []
CONSOLE_EXPECTED: list[str] = []

LONGTASK_JS = r'''(() => {
  window.__mb91Long = [];
  try {
    const po = new PerformanceObserver((list) => { for (const e of list.getEntries()) window.__mb91Long.push({start: e.startTime, dur: e.duration}); });
    po.observe({entryTypes: ['longtask']});
  } catch (e) {}
})();'''

NO2D_JS = r'''(() => {
  const orig = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = function (type, ...args) {
    if (type === '2d' && this.classList && this.classList.contains('daily-live-fx')) {
      throw new Error('mb91 injected getContext failure');
    }
    return orig.call(this, type, ...args);
  };
})();'''

SAMPLER_JS = r'''() => {
  window.__mb91Stop && (window.__mb91Stop = true);
  const st = window.__mb91 = {
    samples: [], stopped: false, ended: false, moneySeen: false,
    startedAt: performance.now(),
    resBefore: performance.getEntriesByType('resource').map((e) => e.name),
    storageBefore: Object.keys(localStorage),
    flags: { bowlPx: false, goldPx: false },
  };
  let lastPix = -1e9;
  const num = (sel) => { const el = document.querySelector(sel); if (!el) return null; const m = String(el.textContent || '').match(/\d+/); return m ? Number(m[0]) : null; };
  const tick = (ts) => {
    if (window.__mb91Stop || st.stopped) return;
    const c = document.querySelector('canvas[data-live-fx]');
    if (!c || !c.isConnected) { st.ended = true; st.stopped = true; return; }
    const rec = {
      t: ts,
      served: num('[data-live-served]'),
      revenue: num('[data-live-revenue]'),
      state: c.dataset.fxState || '',
      active: Number(c.dataset.fxActive || 0),
      frames: Number(c.dataset.fxFrames || 0),
      spawned: Number(c.dataset.fxSpawned || 0),
      canvasW: c.width, canvasH: c.height,
      moneyNodes: document.querySelectorAll('[data-live-money]').length,
      talkNodes: document.querySelectorAll('[data-live-talk]').length,
      mql: matchMedia('(prefers-reduced-motion: reduce)').matches,
      hidden: !!document.hidden,
    };
    if (rec.moneyNodes > 0) st.moneySeen = true;
    if (ts - lastPix >= 32) {
      lastPix = ts;
      try {
        const ctx = c.getContext('2d');
        const w = c.width, h = c.height;
        if (ctx && w > 0 && h > 0) {
          const d = ctx.getImageData(0, 0, w, h).data;
          let alpha = 0, gold = 0, hash = 2166136261;
          for (let i = 0; i < d.length; i += 4) {
            const a = d[i + 3];
            if (a > 20) {
              alpha += 1;
              const r = d[i], g = d[i + 1], b = d[i + 2];
              if (r >= 222 && g >= 135 && g <= 228 && b <= 122 && (r - g) >= 22) gold += 1;
            }
            const v = a > 20 ? ((d[i] << 16) | (d[i + 1] << 8) | d[i + 2]) : 0;
            hash ^= v; hash = Math.imul(hash, 16777619);
          }
          rec.alpha = alpha; rec.gold = gold; rec.bowlPx = Math.max(0, alpha - gold); rec.hash = hash >>> 0;
          if (rec.bowlPx >= 20) st.flags.bowlPx = true;
          if (gold >= 8) st.flags.goldPx = true;
        }
      } catch (e) { rec.pixError = String(e); }
    }
    if (st.samples.length < 6000) st.samples.push(rec);
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
  return true;
}'''

READ_SAMPLER_JS = r'''() => {
  const s = window.__mb91 || {};
  return {
    samples: s.samples || [], ended: !!s.ended, moneySeen: !!s.moneySeen,
    startedAt: s.startedAt || 0, flags: s.flags || {}, resBefore: s.resBefore || [], storageBefore: s.storageBefore || [],
    resAfter: performance.getEntriesByType('resource').map((e) => e.name), storageAfter: Object.keys(localStorage),
    longtasks: (window.__mb91Long || []).map((e) => ({start: e.start, dur: e.dur})),
  };
}'''

GEOM_JS = r'''() => {
  const vw = innerWidth, vh = innerHeight;
  const c = document.querySelector('canvas[data-live-fx]');
  const stage = document.querySelector('[data-live-stage]');
  const cr = c && c.getBoundingClientRect();
  const sr = stage && stage.getBoundingClientRect();
  const cs = c && getComputedStyle(c);
  const inStage = !!(cr && sr && cr.left >= sr.left - 1.5 && cr.top >= sr.top - 1.5 && cr.right <= sr.right + 1.5 && cr.bottom <= sr.bottom + 1.5);
  const de = document.documentElement;
  const noScroll = de.scrollWidth <= vw + 1 && de.scrollHeight <= vh + 1;
  const sels = ['[data-live-close]', '[data-live-pace]', '[data-live-hand]', '[data-live-bubble]', '[data-live-event] button'];
  const targets = [];
  for (const sel of sels) {
    for (const el of document.querySelectorAll(sel)) {
      const r = el.getBoundingClientRect();
      if (r.width < 1 || r.height < 1) continue;
      const x = r.left + r.width / 2, y = r.top + r.height / 2;
      const hit = document.elementFromPoint(x, y);
      const hitOk = !!hit && (hit === el || el.contains(hit));
      const inView = r.left >= -1 && r.top >= -1 && r.right <= vw + 1 && r.bottom <= vh + 1;
      targets.push({ sel, inView, hitOk, hitIsCanvas: !!hit && !!hit.matches && hit.matches('canvas[data-live-fx]'), hitTag: hit ? hit.tagName : null, rect: [r.left, r.top, r.right, r.bottom] });
    }
  }
  const required = ['[data-live-close]', '[data-live-pace]'];
  const reqOk = required.every((s) => targets.some((t) => t.sel === s));
  const allOk = targets.length > 0 && targets.every((t) => t.inView && t.hitOk && !t.hitIsCanvas);
  const boxOk = (sel) => { const e = document.querySelector(sel); if (!e) return true; const r = e.getBoundingClientRect(); return r.left >= -1 && r.top >= -1 && r.right <= vw + 1 && r.bottom <= vh + 1; };
  const barsIn = boxOk('[data-live-top]') && boxOk('[data-live-bottom]');
  const canvasOk = !!cr && cr.width > 0 && cr.height > 0 && inStage && cs.pointerEvents === 'none' && c.getAttribute('aria-hidden') === 'true';
  const noNewUi = !!c && c.tagName === 'CANVAS' && c.childElementCount === 0 && c.textContent === '' && c.tabIndex < 0 && c.querySelectorAll('button,a,input,select,textarea,[tabindex]').length === 0;
  const canvasFirst = !!stage && stage.firstElementChild === c;
  const overlays = ['[data-live-overlay]', '[data-live-talk-layer]', '[data-live-money-layer]', '[data-live-amo-layer]'].map((sel) => { const e = stage && stage.querySelector(sel); if (!e) return { sel, ok: true }; return { sel, ok: getComputedStyle(e).zIndex === 'auto' || Number(getComputedStyle(e).zIndex) >= 0 }; });
  return { canvasOk, inStage, noScroll, allOk, reqOk, targets, barsIn, noNewUi, canvasFirst, overlays, canvasRect: cr ? [cr.left, cr.top, cr.width, cr.height] : null, stageRect: sr ? [sr.left, sr.top, sr.width, sr.height] : null, vw, vh, innerScroll: [de.scrollWidth, de.scrollHeight] };
}'''


def qurl(base: str, **updates: str) -> str:
    u = urlsplit(base)
    q = dict(parse_qsl(u.query))
    for k, v in updates.items():
        if v is None:
            q.pop(k, None)
        else:
            q[k] = v
    return urlunsplit((u.scheme, u.netloc, u.path, urlencode(q), ""))


def new_ctx(browser, w: int, h: int, mobile: bool, extra_init: str = ""):
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile, device_scale_factor=1, locale="zh-CN")
    ctx.add_init_script(LONGTASK_JS)
    if extra_init:
        ctx.add_init_script(extra_init)
    pg = ctx.new_page()
    pg.on("pageerror", lambda err: PAGE_ERRORS.append(str(err)))

    def console(msg):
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
            CONSOLE_EXPECTED.append((loc + " " + text)[:200])
            return
        if ("/daily" in text or "/line" in text) and ("404" in text or "ERR_FAILED" in text or "Failed to load" in text):
            CONSOLE_EXPECTED.append((loc + " " + text)[:200])
            return
        CONSOLE_ERRORS.append((loc + " " + text)[:400])

    pg.on("console", console)
    return ctx, pg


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


def wait_act(pg, act: str, timeout: int = 8000) -> None:
    pg.wait_for_function("(a)=>{const r=document.querySelector('[data-flow=\"daily\"]');return !!r&&r.dataset.act===a}", arg=act, timeout=timeout)


def enter_daily(pg, url: str, mobile: bool) -> None:
    pg.goto(url, wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    js_click(pg, '[data-site="alley"]')
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.wait_for_timeout(280)
    js_click(pg, "[data-chips] .chip")
    pg.wait_for_timeout(280)
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    tap_sel(pg, "[data-open]", mobile)
    pg.wait_for_selector('[data-flow="daily"]', timeout=15000)
    wait_act(pg, "morning")
    pg.wait_for_timeout(200)


def start_live(pg, base: str, mobile: bool, pace: str = "fast") -> str:
    url = qurl(base, mode="daily", daily="live", arm="C", seed=SEED, livepace=pace)
    enter_daily(pg, url, mobile)
    tap_sel(pg, '[data-flow-cta="to-cards"]', mobile)
    wait_act(pg, "cards")
    pg.wait_for_selector("button.daily-card[data-card-id]", timeout=9000)
    cid = pg.evaluate("()=>{const b=document.querySelector('button.daily-card[data-card-id]');return b?b.dataset.cardId:null}")
    tap_sel(pg, 'button.daily-card[data-card-id="%s"]' % cid, mobile)
    pg.wait_for_function("()=>{const r=document.querySelector('[data-flow=\"daily\"]');return !!r&&r.dataset.flowLive==='1'}", timeout=9000)
    pg.wait_for_selector("canvas[data-live-fx]", state="attached", timeout=5000)
    return cid


def progress(pg) -> dict:
    return pg.evaluate("""() => {
      const s = (window.__mb91 && window.__mb91.samples) || [];
      let served = 0, revenue = 0, bs = -1, br = -1, maxActive = 0, maxAlpha = 0, maxGold = 0, maxBowl = 0, frames = 0, state = '';
      for (const r of s) {
        if (r.served != null && bs >= 0 && r.served > bs) served += 1; if (r.served != null) bs = r.served;
        if (r.revenue != null && br >= 0 && r.revenue > br) revenue += 1; if (r.revenue != null) br = r.revenue;
        maxActive = Math.max(maxActive, r.active || 0); frames = Math.max(frames, r.frames || 0); state = r.state || state;
        if (r.alpha != null) { maxAlpha = Math.max(maxAlpha, r.alpha); maxGold = Math.max(maxGold, r.gold || 0); maxBowl = Math.max(maxBowl, r.bowlPx || 0); }
      }
      const c = document.querySelector('canvas[data-live-fx]');
      return { n: s.length, servedInc: served, revenueInc: revenue, maxActive, maxAlpha, maxGold, maxBowl, frames, state, canvas: !!c, ended: !!(window.__mb91 && window.__mb91.ended), moneySeen: !!(window.__mb91 && window.__mb91.moneySeen) };
    }""")


def wait_progress(pg, pred, timeout: float = 25.0) -> dict:
    deadline = time.time() + timeout
    last = {}
    while time.time() < deadline:
        last = progress(pg)
        if pred(last):
            return last
        if last.get("ended"):
            return last
        time.sleep(0.12)
    return last


def analyze(samples: list[dict], started_at: float = 0.0, longtasks: list[dict] | None = None) -> dict:
    recs = [s for s in samples if "alpha" in s]
    def event_windows(key: str, kind: str):
        wins = []
        if not samples:
            return wins
        prev = samples[0].get(key)
        for i in range(1, len(samples)):
            cur = samples[i].get(key)
            if prev is not None and cur is not None and cur > prev:
                t0 = samples[i]["t"]
                win = [r for r in recs if t0 - 25 <= r["t"] <= t0 + 1100]
                bowl = max((r.get("bowlPx", 0) for r in win), default=0)
                gold = max((r.get("gold", 0) for r in win), default=0)
                alpha = max((r.get("alpha", 0) for r in win), default=0)
                hashes = {r.get("hash") for r in win if (r.get("alpha") or 0) > 0}
                if kind == "bowl":
                    ok = bowl >= 20 and len(hashes) >= 2
                else:
                    ok = gold >= 8 and len(hashes) >= 2
                wins.append({"t": round(t0, 1), "kind": kind, "bowlPx": bowl, "goldPx": gold, "alpha": alpha, "hashes": len(hashes), "coupled": bool(ok)})
            if cur is not None:
                prev = cur
        return wins

    bowls = event_windows("served", "bowl")
    golds = event_windows("revenue", "cash")
    first_nonzero = next((i for i, r in enumerate(recs) if (r.get("alpha") or 0) > 0), None)
    zero_after = False
    if first_nonzero is not None:
        zero_after = any((r.get("alpha") or 0) == 0 for r in recs[first_nonzero + 1:])
    max_active = max((int(s.get("active") or 0) for s in samples), default=0)
    max_alpha = max((int(r.get("alpha") or 0) for r in recs), default=0)
    max_gold = max((int(r.get("gold") or 0) for r in recs), default=0)
    max_bowl = max((int(r.get("bowlPx") or 0) for r in recs), default=0)
    max_frames = max((int(s.get("frames") or 0) for s in samples), default=0)
    max_spawned = max((int(s.get("spawned") or 0) for s in samples), default=0)
    # 短时 fps：只看活着的 canvas 时间窗；完整 500ms 桶取最小
    ts = [s["t"] for s in samples if s.get("t") is not None]
    fps_avg, fps_min = 0.0, 0.0
    if len(ts) >= 10 and ts[-1] > ts[0]:
        fps_avg = round((len(ts) - 1) * 1000.0 / (ts[-1] - ts[0]), 1)
        buckets: dict[int, int] = {}
        for t in ts:
            k = int((t - ts[0]) // 500)
            buckets[k] = buckets.get(k, 0) + 1
        full = [v / 0.5 for k, v in buckets.items() if k < max(buckets) or (ts[-1] - ts[0]) >= (k + 1) * 500]
        if full:
            fps_min = round(min(full), 1)
        else:
            fps_min = fps_avg
    lt = [e for e in (longtasks or []) if started_at and e.get("start", 0) >= started_at]
    return {
        "bowl_windows": bowls, "gold_windows": golds,
        "bowl_coupled": sum(1 for w in bowls if w["coupled"]),
        "gold_coupled": sum(1 for w in golds if w["coupled"]),
        "max_active": max_active, "max_alpha": max_alpha, "max_gold": max_gold, "max_bowl_px": max_bowl,
        "max_frames": max_frames, "max_spawned": max_spawned, "pixel_samples": len(recs),
        "max_served": max((s.get("served") or 0 for s in samples), default=0),
        "max_revenue": max((s.get("revenue") or 0 for s in samples), default=0),
        "served_increases": len(bowls), "revenue_increases": len(golds),
        "idle_zero_after_burst": zero_after,
        "fps_avg_probe": fps_avg, "fps_min_probe": fps_min, "sample_frames": len(ts),
        "longtask_count": len(lt), "longtask_max_ms": round(max((e.get("dur", 0) for e in lt), default=0.0), 1),
    }


def run_primary(browser, base: str) -> dict:
    global PAGE_ERRORS, CONSOLE_ERRORS, CONSOLE_EXPECTED
    PAGE_ERRORS, CONSOLE_ERRORS, CONSOLE_EXPECTED = [], [], []
    ctx, pg = new_ctx(browser, 390, 844, True)
    out: dict = {"error": None}
    try:
        cid = start_live(pg, base, True)
        out["cid"] = cid
        pg.evaluate(SAMPLER_JS)
        pg.wait_for_function("()=>window.__mb91 && window.__mb91.samples.length>0", timeout=5000)
        # P-01 / P-02 在刚进营业时读
        out["p01"] = pg.evaluate("""() => { const cs=document.querySelectorAll('canvas[data-live-fx]'); const c=cs[0]; let ctxOk=false; try{ctxOk=!!c&&!!c.getContext('2d');}catch(e){} return {count:cs.length,ctxOk,state:c?c.dataset.fxState:'',served:c?Number(document.querySelector('[data-live-served]')?.textContent||0):-1}; }""")
        out["p02"] = pg.evaluate(GEOM_JS)
        # 等真实出碗≥2、进账≥2 且像素窗口足够
        prog = wait_progress(pg, lambda p: p["servedInc"] >= 2 and p["revenueInc"] >= 2, timeout=25.0)
        out["progress_after_events"] = prog
        try:
            pg.screenshot(path=str(EVID / "primary-live-fx.png"), full_page=False)
        except Exception as exc:
            out["shot_live_error"] = repr(exc)
        prog2 = wait_progress(pg, lambda p: p["servedInc"] >= 3 and p["revenueInc"] >= 3, timeout=lambda_secs(6))
        out["progress_more"] = prog2
        wait_act(pg, "evening", timeout=42000)
        pg.wait_for_timeout(250)
        try:
            pg.screenshot(path=str(EVID / "primary-evening.png"), full_page=False)
        except Exception as exc:
            out["shot_eve_error"] = repr(exc)
        out["evening_ok"] = True
        raw = pg.evaluate(READ_SAMPLER_JS)
        out["analysis"] = analyze(raw["samples"], raw.get("startedAt", 0), raw.get("longtasks", []))
        out["raw_meta"] = {"ended": raw["ended"], "moneySeen": raw["moneySeen"], "flags": raw["flags"], "resBefore": raw["resBefore"], "resAfter": raw["resAfter"], "storageBefore": raw["storageBefore"], "storageAfter": raw["storageAfter"], "longtasks": raw["longtasks"]}
        out["samples_count"] = len(raw["samples"])
        (EVID / "mb91-primary-samples.json").write_text(json.dumps({"meta": out["raw_meta"], "samples": raw["samples"]}, ensure_ascii=False), encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        out["error"] = repr(exc)
        try:
            out["progress_on_error"] = progress(pg)
        except Exception:
            pass
    finally:
        out["page_errors"] = list(PAGE_ERRORS)
        out["console_errors"] = list(CONSOLE_ERRORS)
        out["console_expected"] = len(CONSOLE_EXPECTED)
        ctx.close()
    return out


def lambda_secs(n: float) -> float:
    return n


def run_reduced(browser, base: str) -> dict:
    ctx, pg = new_ctx(browser, 390, 844, True)
    out: dict = {"error": None}
    try:
        pg.emulate_media(reduced_motion="reduce")
        start_live(pg, base, True)
        pg.evaluate(SAMPLER_JS)
        pg.wait_for_function("()=>window.__mb91 && window.__mb91.samples.length>0", timeout=5000)
        prog = wait_progress(pg, lambda p: p["servedInc"] >= 1 and p["revenueInc"] >= 1 and p["moneySeen"], timeout=25.0)
        out["progress"] = prog
        wait_act(pg, "evening", timeout=42000)
        out["evening_ok"] = True
        raw = pg.evaluate(READ_SAMPLER_JS)
        an = analyze(raw["samples"], raw.get("startedAt", 0), raw.get("longtasks", []))
        states = sorted({s.get("state") for s in raw["samples"] if s.get("state")})
        out["analysis"] = an
        out["states"] = states
        out["mql_all_true"] = all(s.get("mql") is True for s in raw["samples"]) and len(raw["samples"]) > 0
        out["moneySeen"] = raw["moneySeen"]
    except Exception as exc:  # noqa: BLE001
        out["error"] = repr(exc)
        try:
            out["progress_on_error"] = progress(pg)
        except Exception:
            pass
    finally:
        out["page_errors"] = list(PAGE_ERRORS)
        ctx.close()
    return out


def run_no2d(browser, base: str) -> dict:
    ctx, pg = new_ctx(browser, 390, 844, True, extra_init=NO2D_JS)
    out: dict = {"error": None}
    try:
        start_live(pg, base, True)
        pg.wait_for_function("()=>{const c=document.querySelector('canvas[data-live-fx]');return !!c&&c.dataset.fxState==='disabled'}", timeout=5000)
        pg.evaluate(SAMPLER_JS)
        pg.wait_for_function("()=>window.__mb91 && window.__mb91.samples.length>0", timeout=5000)
        prog = wait_progress(pg, lambda p: p["servedInc"] >= 1 and p["revenueInc"] >= 1, timeout=25.0)
        out["progress"] = prog
        pg.wait_for_timeout(400)
        wait_act(pg, "evening", timeout=42000)
        out["evening_ok"] = True
        raw = pg.evaluate(READ_SAMPLER_JS)
        an = analyze(raw["samples"], raw.get("startedAt", 0), raw.get("longtasks", []))
        out["analysis"] = an
        states = sorted({s.get("state") for s in raw["samples"] if s.get("state")})
        out["states"] = states
    except Exception as exc:  # noqa: BLE001
        out["error"] = repr(exc)
        try:
            out["progress_on_error"] = progress(pg)
        except Exception:
            pass
    finally:
        out["page_errors"] = list(PAGE_ERRORS)
        ctx.close()
    return out


def run_hidden(browser, base: str) -> dict:
    ctx, pg = new_ctx(browser, 390, 844, True)
    out: dict = {"error": None}
    try:
        start_live(pg, base, True)
        pg.wait_for_function("()=>{const c=document.querySelector('canvas[data-live-fx]');return !!c&&Number(c.dataset.fxActive)>0&&c.dataset.fxState==='running'}", timeout=25000)
        def attrs():
            return pg.evaluate("()=>{const c=document.querySelector('canvas[data-live-fx]');return {state:c.dataset.fxState||'',frames:Number(c.dataset.fxFrames||0),active:Number(c.dataset.fxActive||0),hidden:!!document.hidden};}")
        before = attrs()
        pg.evaluate("()=>{Object.defineProperty(document,'hidden',{configurable:true,get:()=>true});document.dispatchEvent(new Event('visibilitychange'));}")
        pg.wait_for_timeout(350)
        during = attrs()
        pg.evaluate("()=>{delete document.hidden;document.dispatchEvent(new Event('visibilitychange'));}")
        pg.wait_for_timeout(260)
        after = attrs()
        out.update({"before": before, "during": during, "after": after})
        out["ok"] = bool(during["state"] == "paused" and during["frames"] == before["frames"] and after["state"] in ("running", "idle") and after["frames"] > during["frames"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = repr(exc)
    finally:
        out["page_errors"] = list(PAGE_ERRORS)
        ctx.close()
    return out


def run_layouts(browser, base: str) -> list[dict]:
    views = [(360, 800, True), (390, 844, True), (768, 1024, False), (1440, 900, False), (375, 667, True)]
    outs: list[dict] = []
    for w, h, mobile in views:
        ctx, pg = new_ctx(browser, w, h, mobile)
        row: dict = {"w": w, "h": h, "mobile": mobile, "error": None}
        try:
            start_live(pg, base, mobile)
            pg.evaluate(SAMPLER_JS)
            pg.wait_for_function("()=>window.__mb91 && window.__mb91.samples.length>0", timeout=5000)
            # 等到出碗像素+金色像素都出现峰值（最多 12s）
            deadline = time.time() + 12.0
            while time.time() < deadline:
                p = progress(pg)
                if p["maxBowl"] >= 20 and p["maxGold"] >= 8:
                    break
                time.sleep(0.12)
            row["progress"] = progress(pg)
            row["geom"] = pg.evaluate(GEOM_JS)
            shot = EVID / ("layout-%dx%d.png" % (w, h))
            pg.screenshot(path=str(shot), full_page=False)
            row["shot"] = str(shot)
            raw = pg.evaluate(READ_SAMPLER_JS)
            row["analysis"] = analyze(raw["samples"])
            row["flags"] = raw["flags"]
        except Exception as exc:  # noqa: BLE001
            row["error"] = repr(exc)
        finally:
            ctx.close()
        outs.append(row)
    return outs


def side_effects(raw_meta: dict) -> dict:
    before, after = set(raw_meta.get("storageBefore") or []), set(raw_meta.get("storageAfter") or [])
    added = sorted(after - before)
    new_res = sorted(set(raw_meta.get("resAfter") or []) - set(raw_meta.get("resBefore") or []))
    bad_res = [u for u in new_res if re.search(r"\.(png|jpe?g|webp|gif|svg|mp3|wav|ogg|glb|woff2?)(\?|$)", u, re.I) or "fx" in u.lower()]
    bad_keys = [k for k in after if "fx" in k.lower()]
    return {"storage_added_during_live": added, "new_resources_during_live": new_res[:20], "bad_resources": bad_res, "bad_storage_keys": bad_keys, "ok": not bad_res and not bad_keys}


def run_mutate(browser, base: str) -> int:
    outp_json = EVID / "mb91-mutate-fx-off.json"
    outp_txt = EVID / "mb91-mutate-fx-off.txt"
    lines: list[str] = []
    summary: dict = {"mutate": "fx-off", "url": base, "start": START}
    valid_red = False
    mut = None
    try:
        mut = SourceMutation(base, SHELL_TS, [("      liveFx.apply(events, now);", "      void events; void now; // mb91 fx-off ablation")])
        with mut:
            res = run_primary(browser, base)
            an = (res.get("analysis") or {})
            p = res.get("progress_after_events") or {}
            ctrl = bool(res.get("evening_ok") and p.get("servedInc", 0) >= 2 and p.get("revenueInc", 0) >= 2 and not res.get("page_errors") and not res.get("console_errors"))
            red = bool(an.get("bowl_coupled", 0) == 0 and an.get("gold_coupled", 0) == 0 and an.get("max_alpha", 0) == 0)
            valid_red = red and ctrl
            summary.update({"red_assertions": red, "control_green": ctrl, "valid_red": valid_red, "analysis": an, "progress_after_events": p, "evening_ok": res.get("evening_ok"), "page_errors": res.get("page_errors"), "console_errors": res.get("console_errors"), "error": res.get("error")})
            lines.append("mutate=fx-off expect P-03/P-04 RED while served/revenue/evening still GREEN")
            lines.append("bowl_coupled=%s gold_coupled=%s max_alpha=%s max_frames=%s max_spawned=%s" % (an.get("bowl_coupled"), an.get("gold_coupled"), an.get("max_alpha"), an.get("max_frames"), an.get("max_spawned")))
            lines.append("control: servedInc=%s revenueInc=%s evening=%s page_errors=%s console_errors=%s" % (p.get("servedInc"), p.get("revenueInc"), res.get("evening_ok"), res.get("page_errors"), res.get("console_errors")))
        summary["mutation_contract"] = mut.witness()
    except Exception as exc:  # noqa: BLE001
        summary["error"] = repr(exc)
        lines.append("MUTATE ERROR: %r" % (exc,))
    finally:
        if mut is not None and mut.original and not mut.restored:
            try:
                mut.restore()
            except Exception as exc:  # noqa: BLE001
                lines.append("RESTORE ERROR: %r" % (exc,))
    summary["restored"] = bool(mut and mut.restored)
    lines.append("RESULT %s mutate=fx-off restored=%s" % ("RED(as expected)" if valid_red else "NOT RED / ERROR", summary.get("restored")))
    outp_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    outp_txt.write_text("\n".join(lines) + "\n", encoding="utf-8")
    for ln in lines:
        print(ln, flush=True)
    return 0 if valid_red else 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--mutate", default="", choices=["", "fx-off"])
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    EVID.mkdir(parents=True, exist_ok=True)
    probe_watchdog.arm("mb91")
    results: list[dict] = []
    def add(name: str, ok: bool, msg: str) -> None:
        results.append({"name": name, "ok": bool(ok), "msg": msg})

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            if args.mutate:
                if not dev_guard.serves_source(args.url, "data-live-fx", "/src/flow/shell.ts", 300000):
                    print("SKIP mb91: needs_dev_server: dev 4258 not serving shell.ts with data-live-fx", flush=True)
                    return 97
                rc = run_mutate(browser, args.url)
                return rc
            ok_dev = dev_guard.serves_source(args.url, "data-live-fx", "/src/flow/shell.ts", 300000)
            if not ok_dev:
                print("SKIP mb91: needs_dev_server: dev server not detected on " + args.url, flush=True)
                return 97
            data: dict = {"url": args.url, "start": START, "seed": SEED, "slug": SLUG}
            primary = run_primary(browser, args.url)
            data["primary"] = primary
            an = primary.get("analysis") or {}
            p01 = primary.get("p01") or {}
            p02 = primary.get("p02") or {}
            add("p01_live_canvas", bool(p01.get("count") == 1 and p01.get("ctxOk", False) and p01.get("state") in ("idle", "running", "reduced", "paused") and not primary.get("page_errors") and not primary.get("console_errors") and primary.get("evening_ok")),
                "canvas=%s ctx=%s state=%s evening=%s page_errors=%s console_errors=%s expected_daily=%s err=%s" % (p01.get("count"), p01.get("ctxOk"), p01.get("state"), primary.get("evening_ok"), (primary.get("page_errors") or [])[:3], (primary.get("console_errors") or [])[:3], primary.get("console_expected"), primary.get("error")))
            geom_ok = bool(p02.get("canvasOk") and p02.get("inStage") and p02.get("noScroll") and p02.get("reqOk") and p02.get("allOk") and p02.get("barsIn") and p02.get("noNewUi") and p02.get("canvasFirst") and all(o.get("ok") for o in (p02.get("overlays") or [])))
            add("p02_geometry_hit", geom_ok, "canvasOk=%s inStage=%s allOk=%s reqOk=%s barsIn=%s noNewUi=%s canvasFirst=%s targets=%s" % (p02.get("canvasOk"), p02.get("inStage"), p02.get("allOk"), p02.get("reqOk"), p02.get("barsIn"), p02.get("noNewUi"), p02.get("canvasFirst"), [(t.get("sel"), t.get("hitOk"), t.get("inView")) for t in (p02.get("targets") or [])]))
            add("p03_bowl_pixel_coupled", an.get("bowl_coupled", 0) >= 2 and an.get("served_increases", 0) >= 2,
                "bowl_coupled=%s/%s max_bowl_px=%s windows=%s idle_zero=%s" % (an.get("bowl_coupled"), an.get("served_increases"), an.get("max_bowl_px"), (an.get("bowl_windows") or [])[:4], an.get("idle_zero_after_burst")))
            add("p04_gold_pixel_coupled", an.get("gold_coupled", 0) >= 2 and an.get("revenue_increases", 0) >= 2,
                "gold_coupled=%s/%s max_gold_px=%s windows=%s" % (an.get("gold_coupled"), an.get("revenue_increases"), an.get("max_gold"), (an.get("gold_windows") or [])[:4]))
            add("p05_pool_cap", 0 < an.get("max_active", 0) <= 80 and geom_ok,
                "max_active=%s<=80 max_frames=%s max_spawned=%s" % (an.get("max_active"), an.get("max_frames"), an.get("max_spawned")))
            # 隐藏暂停
            hid = run_hidden(browser, args.url)
            data["hidden"] = hid
            add("p07_hidden_pause_resume", bool(hid.get("ok") and not hid.get("error")),
                "ok=%s before=%s during=%s after=%s err=%s" % (hid.get("ok"), hid.get("before"), hid.get("during"), hid.get("after"), hid.get("error")))
            # 降动效
            red = run_reduced(browser, args.url)
            data["reduced"] = red
            ran = red.get("analysis") or {}
            red_ok = bool(red.get("evening_ok") and red.get("mql_all_true") and red.get("states") == ["reduced"] and ran.get("max_alpha", 0) == 0 and ran.get("max_frames", 0) == 0 and ran.get("max_spawned", 0) == 0 and ran.get("served_increases", 0) >= 1 and ran.get("revenue_increases", 0) >= 1 and red.get("moneySeen") and not red.get("page_errors") and not red.get("error"))
            add("p06_reduced_zero_particles", red_ok,
                "states=%s mql=%s max_alpha=%s max_frames=%s max_spawned=%s servedInc=%s revenueInc=%s moneySeen=%s evening=%s err=%s" % (red.get("states"), red.get("mql_all_true"), ran.get("max_alpha"), ran.get("max_frames"), ran.get("max_spawned"), ran.get("served_increases"), ran.get("revenue_increases"), red.get("moneySeen"), red.get("evening_ok"), red.get("error")))
            # 四档 + 375
            layouts = run_layouts(browser, args.url)
            data["layouts"] = layouts
            for row in layouts:
                g = row.get("geom") or {}
                a = row.get("analysis") or {}
                ok = bool(not row.get("error") and g.get("canvasOk") and g.get("inStage") and g.get("noScroll") and g.get("reqOk") and g.get("allOk") and g.get("barsIn") and g.get("noNewUi") and g.get("canvasFirst") and all(o.get("ok") for o in (g.get("overlays") or [])) and (row.get("progress") or {}).get("maxBowl", 0) >= 20 and (row.get("progress") or {}).get("maxGold", 0) >= 8)
                add("p08_layout_%dx%d" % (row["w"], row["h"]), ok,
                    "flags=%s maxBowl=%s maxGold=%s inStage=%s allOk=%s noScroll=%s reqOk=%s targets=%s err=%s shot=%s" % (row.get("flags"), (row.get("progress") or {}).get("maxBowl"), (row.get("progress") or {}).get("maxGold"), g.get("inStage"), g.get("allOk"), g.get("noScroll"), g.get("reqOk"), [(t.get("sel"), t.get("hitOk"), t.get("inView")) for t in (g.get("targets") or [])], row.get("error"), row.get("shot")))
            # 无 2D
            no2d = run_no2d(browser, args.url)
            data["no2d"] = no2d
            nan = no2d.get("analysis") or {}
            no2d_ok = bool(no2d.get("evening_ok") and no2d.get("states") == ["disabled"] and nan.get("max_alpha", 0) == 0 and nan.get("max_frames", 0) == 0 and nan.get("max_spawned", 0) == 0 and nan.get("served_increases", 0) >= 1 and nan.get("revenue_increases", 0) >= 1 and not no2d.get("page_errors") and not no2d.get("error"))
            add("p09_no_canvas2d_isolated", no2d_ok,
                "states=%s max_alpha=%s max_frames=%s max_spawned=%s servedInc=%s revenueInc=%s evening=%s page_errors=%s err=%s" % (no2d.get("states"), nan.get("max_alpha"), nan.get("max_frames"), nan.get("max_spawned"), nan.get("served_increases"), nan.get("revenue_increases"), no2d.get("evening_ok"), no2d.get("page_errors"), no2d.get("error")))
            # 短时 fps
            add("p10_short_fps", an.get("fps_min_probe", 0) >= 30 and an.get("fps_avg_probe", 0) >= 30,
                "fps_min_probe=%s fps_avg_probe=%s frames=%s longtask_count=%s longtask_max_ms=%s" % (an.get("fps_min_probe"), an.get("fps_avg_probe"), an.get("sample_frames"), an.get("longtask_count"), an.get("longtask_max_ms")))
            # 副作用
            se = side_effects(primary.get("raw_meta") or {})
            data["side_effects"] = se
            add("p11_side_effects", bool(se.get("ok")), "ok=%s bad_resources=%s bad_storage_keys=%s storage_added=%s new_resources=%s" % (se.get("ok"), se.get("bad_resources"), se.get("bad_storage_keys"), se.get("storage_added_during_live"), se.get("new_resources_during_live")))
        finally:
            browser.close()

    total = len(results)
    passed = sum(1 for r in results if r["ok"])
    reds = [r for r in results if not r["ok"]]
    data.update({"passed": passed, "total": total, "red": len(reds), "results": results})
    outp = Path(args.out) if args.out else EVID / "mb91-probe.json"
    outp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(("ALL PASS %d/%d" % (passed, total)) if not reds else ("FAILED %d/%d" % (len(reds), total)), flush=True)
    for r in results:
        print(("PASS " if r["ok"] else "FAIL ") + r["name"] + " | " + r["msg"], flush=True)
    print("RESULT passed=%d total=%d mutate=%s start=%s" % (passed, total, args.mutate or "none", START), flush=True)
    return 0 if not reds else 1


if __name__ == "__main__":
    raise SystemExit(main())
