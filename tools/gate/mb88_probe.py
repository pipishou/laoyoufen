# -*- coding: utf-8 -*-
"""批 MB88′ · 给话 —— 营业中客人/阿莫开口 + 进账飘字 的探针。

用法（必须先起 dev，vite --port 4255 --strictPort）：
  python -X utf8 tools/gate/mb88_probe.py --url http://localhost:4255/?arm=B
  python -X utf8 tools/gate/mb88_probe.py --url http://localhost:4255/?arm=B --mutate offline
  python -X utf8 tools/gate/mb88_probe.py --url http://localhost:4255/?arm=B --mutate truth
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import Counter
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

DEFAULT_URL = "http://localhost:4255/?arm=B"
START = "0809ed6b"
SLUG = "mb88-2026-12-23"
EVID = GAME / "data" / "evidence" / SLUG
SEED = "164"
SHELL_TS = GAME / "src" / "flow" / "shell.ts"
RUN_TALK_TS = GAME / "src" / "data" / "run-talk.ts"

PAGE_ERRORS: list[str] = []
CONSOLE_ERRORS: list[str] = []
CONSOLE_EXPECTED: list[str] = []
MUTATE = ""

ALLOWED = [
    r"^game/src/data/run-talk\.ts$",
    r"^game/src/flow/",
    r"^game/src/main\.ts$",
    r"^game/src/ui/fonts/",
    r"^game/tools/mb88\.test\.ts$",
    r"^game/tools/mb84\.test\.ts$",
    r"^tools/gate/mb88_probe\.py$",
    r"^game/data/evidence/mb88-2026-12-23/",
    r"^docs/批MB88[^/]*\.md$",
]

INIT_LOG_JS = r'''(() => {
  if (window.__mb88_log) return;
  const log = window.__mb88_log = { talks: {}, moneys: {}, amos: {}, fetches: [], day: { runningEnd: null } };
  try {
    const of = window.fetch;
    window.fetch = function (input, init) {
      try {
        const u = typeof input === 'string' ? input : (input && input.url) || '';
        const r = document.querySelector('[data-flow="daily"]');
        const act = r ? (r.dataset.act || '') : '';
        log.fetches.push({ t: performance.now(), url: String(u), act: act });
      } catch (e) {}
      return of.apply(this, arguments);
    };
  } catch (e) {}
  const mark = (el, t) => {
    if (!(el instanceof Element)) return;
    const rec = (sel, map, keyName, obj) => {
      const e = el.matches && el.matches(sel) ? el : null;
      if (!e) return;
      const k = e.dataset[keyName] || ('x' + Math.random());
      if (!map[k]) map[k] = Object.assign({ t: t, endT: null }, obj(e, k));
      else if (map[k].endT != null && e.isConnected) map[k].endT = null;
    };
    rec('[data-live-talk]', log.talks, 'talkUid', (e, k) => ({ uid: k, kind: e.dataset.talkKind || null, text: (e.textContent || '').trim() }));
    rec('[data-live-money]', log.moneys, 'talkSeq', (e, k) => ({ seq: k, amount: e.dataset.amount || null, text: (e.textContent || '').trim() }));
    rec('[data-live-amo]', log.amos, 'talkSeq', (e, k) => ({ seq: k, text: (e.textContent || '').trim() }));
    if (el.querySelectorAll) el.querySelectorAll('[data-live-talk],[data-live-money],[data-live-amo]').forEach((k) => mark(k, t));
  };
  const end = (el, t) => {
    if (!(el instanceof Element)) return;
    const rec = (sel, map, keyName) => {
      const e = el.matches && el.matches(sel) ? el : null;
      if (!e) return;
      const k = e.dataset[keyName] || null;
      if (k && map[k] && map[k].endT == null) map[k].endT = t;
    };
    rec('[data-live-talk]', log.talks, 'talkUid');
    rec('[data-live-money]', log.moneys, 'talkSeq');
    rec('[data-live-amo]', log.amos, 'talkSeq');
    if (el.querySelectorAll) Array.from(el.querySelectorAll('[data-live-talk],[data-live-money],[data-live-amo]')).forEach((k) => end(k, t));
  };
  const obs = new MutationObserver((muts) => {
    const t = performance.now();
    for (const m of muts) {
      if (m.type === 'attributes') {
        const el = m.target;
        if (el && el.nodeType === 1 && el.dataset && el.dataset.act === 'evening' && log.day.runningEnd == null) log.day.runningEnd = t;
        continue;
      }
      for (const n of m.addedNodes) if (n.nodeType === 1) mark(n, t);
      for (const n of m.removedNodes) if (n.nodeType === 1) end(n, t);
    }
  });
  const begin = () => {
    obs.observe(document.documentElement, { childList: true, subtree: true, attributes: true, attributeFilter: ['data-act'] });
    mark(document.documentElement, performance.now());
  };
  if (document.documentElement) begin();
  else document.addEventListener('DOMContentLoaded', begin);
})();'''

TALK_SAMPLE_JS = r'''() => {
  const root = document.querySelector('[data-flow="daily"]');
  if (!root) return null;
  const R = (el) => { if (!el) return null; const b = el.getBoundingClientRect(); return { x: +b.x.toFixed(2), y: +b.y.toFixed(2), w: +b.width.toFixed(2), h: +b.height.toFixed(2), right: +b.right.toFixed(2), bottom: +b.bottom.toFixed(2) }; };
  const vis = (el) => !!el && el.getClientRects().length > 0;
  const stage = root.querySelector('[data-live-stage]');
  const sr = stage ? stage.getBoundingClientRect() : null;
  const nodes = (sel) => Array.from(root.querySelectorAll(sel)).filter(vis).map((el) => {
    const b = el.getBoundingClientRect();
    const cs = getComputedStyle(el);
    const cx = b.x + b.width / 2, cy = b.y + b.height / 2;
    const inVp = b.width > 0 && b.height > 0 && cx >= 0 && cy >= 0 && cx < window.innerWidth && cy < window.innerHeight;
    const hit = inVp ? document.elementFromPoint(cx, cy) : null;
    return {
      uid: el.dataset.talkUid || null, seq: el.dataset.talkSeq || null, kind: el.dataset.talkKind || null,
      amount: el.dataset.amount || null, text: (el.textContent || '').trim(),
      rect: { x: +b.x.toFixed(2), y: +b.y.toFixed(2), w: +b.width.toFixed(2), h: +b.height.toFixed(2), right: +b.right.toFixed(2), bottom: +b.bottom.toFixed(2) },
      pe: cs.pointerEvents, opacity: +(+cs.opacity).toFixed(3), ariaAnc: !!el.closest('[aria-hidden="true"]'),
      hitSelf: hit === el || !!(hit && el.contains(hit)),
      hitTag: hit ? (typeof hit.className === 'string' && hit.className ? hit.tagName + '.' + hit.className.slice(0, 30) : hit.tagName) : null,
      sw: el.scrollWidth, cw: el.clientWidth, sOverflow: el.scrollWidth - el.clientWidth,
      insideStage: !!(sr && b.x >= sr.x - 1 && b.y >= sr.y - 1 && b.right <= sr.right + 1 && b.bottom <= sr.bottom + 1),
      vwOverflow: b.x < -1 || b.right > window.innerWidth + 1,
    };
  });
  const talk = nodes('[data-live-talk]'), money = nodes('[data-live-money]'), amo = nodes('[data-live-amo]');
  const layerInfo = (sel) => { const el = root.querySelector(sel); if (!el) return null; const cs = getComputedStyle(el); return { pe: cs.pointerEvents, aria: el.getAttribute('aria-hidden'), sw: el.scrollWidth, cw: el.clientWidth }; };
  const layers = { talk: layerInfo('[data-live-talk-layer]'), money: layerInfo('[data-live-money-layer]'), amo: layerInfo('[data-live-amo-layer]') };
  const top = root.querySelector('[data-live-top]'), bottom = root.querySelector('[data-live-bottom]');
  const topText = top ? (top.textContent || '').trim() : '';
  const bottomText = bottom ? (bottom.textContent || '').trim() : '';
  const cm = topText.match(/\d{2}:\d{2}/);
  const canvases = Array.from(document.querySelectorAll('#game canvas')).map((c) => { const b = c.getBoundingClientRect(); const cs = getComputedStyle(c); return { x: +b.x.toFixed(1), y: +b.y.toFixed(1), w: +b.width.toFixed(1), h: +b.height.toFixed(1), disp: cs.display, vis: cs.visibility, op: +cs.opacity }; });
  let live = null;
  try {
    const raw = localStorage.getItem('laoyou.daily.live.v1');
    if (raw) {
      const o = JSON.parse(raw);
      let rev = null;
      try { const st = JSON.parse(o.state); rev = st && st.flow ? st.flow.revenueToday : null; } catch (e) {}
      live = { minute: o.minute, rev: typeof rev === 'number' ? rev : null, fireUsed: o.fireUsed };
    }
  } catch (e) {}
  return {
    t: performance.now(), act: root.dataset.act || null, flowLive: root.dataset.flowLive || null,
    aiOffline: root.dataset.aiOffline || null, dialect: root.dataset.dialect || null,
    clock: cm ? cm[0] : null, topText: topText.slice(0, 100), bottomText: bottomText.slice(0, 120),
    top: R(top), bottom: R(bottom), stage: R(stage), bubble: R(root.querySelector('[data-live-bubble]')), event: R(root.querySelector('[data-live-event]')),
    talk, money, amo, layers, canvases,
    handArm: bottom ? bottom.dataset.handArm || null : null, handUsed: bottom ? bottom.dataset.handUsed || null : null, handMax: bottom ? bottom.dataset.handMax || null : null,
    handCount: root.querySelectorAll('[data-live-hand]').length, bubbleCount: root.querySelectorAll('[data-live-bubble]').length,
    live, docOverflow: document.documentElement.scrollWidth - window.innerWidth, innerW: window.innerWidth, innerH: window.innerHeight,
  };
}'''

EVENING_JS = r'''() => {
  const g = (s) => { const e = document.querySelector(s); return e ? (e.textContent || '').trim() : null; };
  const stats = {};
  document.querySelectorAll('[data-flow-stat]').forEach((e) => { stats[e.dataset.flowStat] = (e.textContent || '').trim(); });
  let save = null, report = null;
  try { save = JSON.parse(localStorage.getItem('laoyou.daily.v1') || 'null'); report = save && save.report ? save.report : null; } catch (e) {}
  const rep = report ? { revenue: report.revenue ?? null, served: report.served ?? null, topDish: report.topDish ?? null, newRegulars: report.newRegulars ?? null, day: report.day ?? null, score: report.score ?? null, cash: report.cash ?? null, cashDelta: report.cashDelta ?? null } : null;
  const root = document.querySelector('[data-flow="daily"]');
  const bestEl = document.querySelector('[data-flow-best]');
  return {
    act: root ? root.dataset.act || null : null, saveAct: save ? save.act : null, day: root ? root.dataset.day || null : null,
    report: rep, stats, best: g('[data-flow-best]'), bestVoice: bestEl ? bestEl.dataset.voice || null : null,
    liveNodes: document.querySelectorAll('[data-live-talk],[data-live-money],[data-live-amo]').length,
    flowLive: root ? root.dataset.flowLive || null : null, liveKey: !!localStorage.getItem('laoyou.daily.live.v1'),
  };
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


def new_ctx(browser, w: int, h: int, mobile: bool, init_log: bool = True):
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile, device_scale_factor=1, locale="zh-CN")
    if init_log:
        ctx.add_init_script(INIT_LOG_JS)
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
        if ("/daily" in text or "/line" in text or "/laoyou-api/" in text) and ("404" in text or "ERR_FAILED" in text or "Failed to load" in text):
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


def start_live(pg, base: str, mobile: bool, arm: str = "B", pace: str = "fast", seed: str = SEED, daily: str = "live", wait_live: bool = True):
    url = qurl(base, mode="daily", daily=daily, arm=arm, seed=seed, livepace=pace)
    enter_daily(pg, url, mobile)
    tap_sel(pg, '[data-flow-cta="to-cards"]', mobile)
    wait_act(pg, "cards")
    pg.wait_for_selector("button.daily-card[data-card-id]", timeout=9000)
    cid = pg.evaluate("()=>{const b=document.querySelector('button.daily-card[data-card-id]');return b?b.dataset.cardId:null}")
    t0 = time.monotonic()
    tap_sel(pg, 'button.daily-card[data-card-id="%s"]' % cid, mobile)
    if wait_live:
        pg.wait_for_function("()=>{const r=document.querySelector('[data-flow=\"daily\"]');return !!r&&r.dataset.flowLive==='1'}", timeout=9000)
    tp0 = float(pg.evaluate("()=>performance.now()"))
    return cid, t0, tp0


def read_log(pg) -> dict:
    log = pg.evaluate("()=>window.__mb88_log?JSON.parse(JSON.stringify(window.__mb88_log)):null")
    return log or {"talks": {}, "moneys": {}, "amos": {}, "fetches": [], "day": {"runningEnd": None}}


def rect_gap(a: dict, b: dict) -> float:
    gx = max(b["x"] - (a["x"] + a["w"]), a["x"] - (b["x"] + b["w"]))
    gy = max(b["y"] - (a["y"] + a["h"]), a["y"] - (b["y"] + b["h"]))
    # 分离时取正的间隙；重叠（两者皆负）时取较浅的穿入深度（max 而非 min）。
    return max(gx, gy)


def new_acc() -> dict:
    return {"peaks": {"talk": 0, "money": 0, "amo": 0}, "seen": {"talk": set(), "money": set(), "amo": set()},
            "viol": [], "vseen": set(), "min_gap": {"talk": 1e9, "money": 1e9, "amo": 1e9}, "max_doc_overflow": 0,
            "layers_seen": {}, "hand": {"arm": set(), "max": set(), "used": set()}, "bubble_seen": False,
            "canvas_at_first": None, "ai_offline_seen": False, "kinds_seen": set()}


def add_viol(acc: dict, code: str, detail: str) -> None:
    key = (code + "|" + detail)[:160]
    if key in acc["vseen"]:
        return
    acc["vseen"].add(key)
    if len(acc["viol"]) < 80:
        acc["viol"].append(code + " " + detail)


def feed_sample(acc: dict, s: dict) -> None:
    if not s or s.get("act") != "running":
        return
    if s.get("aiOffline") == "1":
        acc["ai_offline_seen"] = True
    if acc["canvas_at_first"] is None:
        if s.get("talk") or s.get("money") or s.get("amo"):
            acc["canvas_at_first"] = s.get("canvases")
    acc["max_doc_overflow"] = max(acc["max_doc_overflow"], int(s.get("docOverflow") or 0))
    if int(s.get("docOverflow") or 0) > 1:
        add_viol(acc, "doc_overflow", "docOverflow=%s" % s.get("docOverflow"))
    if s.get("bubbleCount"):
        acc["bubble_seen"] = True
    for hk, dk in (("arm", "handArm"), ("max", "handMax"), ("used", "handUsed")):
        if s.get(dk) is not None:
            acc["hand"][hk].add(str(s.get(dk)))
    for lk, lv in (s.get("layers") or {}).items():
        if lv is None:
            continue
        acc["layers_seen"][lk] = lv
        if lv.get("pe") != "none":
            add_viol(acc, "layer_pe", "%s pe=%s" % (lk, lv.get("pe")))
        if lv.get("aria") != "true":
            add_viol(acc, "layer_aria", "%s aria=%s" % (lk, lv.get("aria")))
        if lv.get("sw", 0) - lv.get("cw", 0) > 1:
            add_viol(acc, "layer_overflow", "%s sw=%s cw=%s" % (lk, lv.get("sw"), lv.get("cw")))
    refs = [(k, s.get(k)) for k in ("top", "bottom", "bubble", "event") if s.get(k)]
    for key in ("talk", "money", "amo"):
        arr = s.get(key) or []
        acc["peaks"][key] = max(acc["peaks"][key], len(arr))
        ids = [(n.get("uid") or n.get("seq") or n.get("text")) for n in arr]
        if len(ids) != len(set(ids)):
            add_viol(acc, "dup_" + key, "per-sample ids=%s" % ids)
        for n in arr:
            ident = n.get("uid") or n.get("seq") or n.get("text")
            acc["seen"][key].add(str(ident))
            if key == "talk" and n.get("kind"):
                acc["kinds_seen"].add(str(n.get("kind")))
            if not n.get("insideStage"):
                add_viol(acc, "outside_stage_" + key, "%s rect=%s" % (ident, n.get("rect")))
            if n.get("vwOverflow"):
                add_viol(acc, "vw_overflow_" + key, "%s rect=%s vw=%s" % (ident, n.get("rect"), s.get("innerW")))
            if (n.get("sOverflow") or 0) > 1:
                add_viol(acc, "text_overflow_" + key, "%s sw=%s cw=%s text=%s" % (ident, n.get("sw"), n.get("cw"), n.get("text")))
            if n.get("pe") != "none":
                add_viol(acc, "pe_" + key, "%s pe=%s" % (ident, n.get("pe")))
            if not n.get("ariaAnc"):
                add_viol(acc, "aria_" + key, "%s ariaAnc=false" % ident)
            if n.get("hitSelf"):
                add_viol(acc, "hit_self_" + key, "%s hit=%s rect=%s" % (ident, n.get("hitTag"), n.get("rect")))
            for rk, rr in refs:
                g = rect_gap(n["rect"], rr)
                if g < acc["min_gap"][key]:
                    acc["min_gap"][key] = round(g, 2)
                if g < 2.0:
                    add_viol(acc, "overlap_%s_%s" % (key, rk), "%s gap=%.2f rect=%s %s=%s" % (ident, g, n.get("rect"), rk, rr))


def acc_public(acc: dict) -> dict:
    return {
        "peaks": acc["peaks"],
        "seen_counts": {k: len(v) for k, v in acc["seen"].items()},
        "seen": {k: sorted(v) for k, v in acc["seen"].items()},
        "kinds_seen": sorted(acc["kinds_seen"]),
        "viol": acc["viol"], "min_gap": acc["min_gap"], "max_doc_overflow": acc["max_doc_overflow"],
        "layers_seen": acc["layers_seen"],
        "hand": {k: sorted(v) for k, v in acc["hand"].items()},
        "bubble_seen": acc["bubble_seen"], "canvas_at_first": acc["canvas_at_first"],
    }


def run_live_day(browser, base: str, w: int = 360, h: int = 800, mobile: bool = True, arm: str = "B", pace: str = "fast",
                 dialect: str | None = None, offline: bool = False, shot_prefix: str = "", layout_mode: bool = False,
                 click_talk: bool = False, max_secs: float = 40.0) -> dict:
    ctx, pg = new_ctx(browser, w, h, mobile, init_log=True)
    if dialect:
        ctx.add_init_script("try{localStorage.setItem('laoyou.ai.dialect','%s')}catch(e){}" % dialect)
    reqs: list[dict] = []
    if offline:
        def abort(route):
            try:
                reqs.append({"t": time.monotonic(), "url": route.request.url})
            except Exception:
                pass
            try:
                route.abort()
            except Exception:
                pass
        pg.route(re.compile(r".*/laoyou-api/.*"), abort)
        pg.route(re.compile(r".*/daily(?:\?.*)?$"), abort)
        pg.route(re.compile(r".*/line(?:\?.*)?$"), abort)
    pg.set_default_timeout(12000)
    acc = new_acc()
    snaps: dict[int, int] = {}
    shots: list[str] = []
    result: dict = {"acc": acc, "shots": shots, "reached": False, "reqs": reqs}
    try:
        cid, t0, tp0 = start_live(pg, base, mobile, arm=arm, pace=pace)
        result.update({"cid": cid, "t0": t0, "tp0": tp0})
        clicktest = None
        shot_first = shot_three = shot_mix = False
        layout_ready = False
        polls = 0
        while time.monotonic() - t0 < max_secs:
            s = pg.evaluate(TALK_SAMPLE_JS)
            polls += 1
            if not s:
                break
            now = time.monotonic()
            result["last_time"] = now
            if s.get("act") == "running":
                feed_sample(acc, s)
                lv = s.get("live")
                if lv and lv.get("minute") is not None and lv.get("rev") is not None:
                    snaps[int(lv["minute"])] = int(lv["rev"])
            if shot_prefix and not layout_mode:
                if not shot_first and (s.get("talk") or s.get("money") or s.get("amo")):
                    shot_first = True
                    p = EVID / ("%s-a-first-talk.png" % shot_prefix)
                    pg.screenshot(path=str(p))
                    shots.append(p.name)
                    result["first_seen_t"] = float(s["t"])
                    result["first_seen_act"] = s.get("act")
                    result["canvas_at_first"] = acc["canvas_at_first"]
                if not shot_three and len(s.get("talk") or []) >= 3:
                    shot_three = True
                    p = EVID / ("%s-b-three-talks.png" % shot_prefix)
                    pg.screenshot(path=str(p))
                    shots.append(p.name)
                if not shot_mix and (s.get("money") and s.get("amo")):
                    shot_mix = True
                    p = EVID / ("%s-c-money-amo.png" % shot_prefix)
                    pg.screenshot(path=str(p))
                    shots.append(p.name)
            if click_talk and clicktest is None and s.get("act") == "running" and s.get("talk"):
                n = s["talk"][0]
                before = {"clock": s.get("clock"), "live": s.get("live"), "handUsed": s.get("handUsed"), "act": s.get("act")}
                r = n["rect"]
                cx, cy = r["x"] + r["w"] / 2, r["y"] + r["h"] / 2
                pg.mouse.click(cx, cy)
                pg.wait_for_timeout(450)
                s2 = pg.evaluate(TALK_SAMPLE_JS) or {}
                after = {"clock": s2.get("clock"), "live": s2.get("live"), "handUsed": s2.get("handUsed"), "act": s2.get("act")}
                if s2.get("act") == "running":
                    feed_sample(acc, s2)
                    lv2 = s2.get("live")
                    if lv2 and lv2.get("minute") is not None and lv2.get("rev") is not None:
                        snaps[int(lv2["minute"])] = int(lv2["rev"])
                bm = (before.get("live") or {}).get("minute")
                am = (after.get("live") or {}).get("minute")
                clicktest = {"clicked": {"uid": n.get("uid"), "kind": n.get("kind"), "text": n.get("text"), "at": [round(cx, 1), round(cy, 1)], "hitTag": n.get("hitTag")},
                             "before": before, "after": after,
                             "moved": bool((bm is not None and am is not None and am > bm) or (before.get("clock") != after.get("clock"))),
                             "handUsedSame": before.get("handUsed") == after.get("handUsed"),
                             "stillRunning": after.get("act") == "running"}
            if layout_mode:
                if len(s.get("talk") or []) > 0 and len(s.get("money") or []) > 0 and len(s.get("amo") or []) > 0 and s.get("act") == "running":
                    layout_ready = True
                    p = EVID / ("h-%dx%d.png" % (w, h))
                    pg.screenshot(path=str(p))
                    shots.append(p.name)
                    result["layout_shot_state"] = {"talk": len(s.get("talk") or []), "money": len(s.get("money") or []), "amo": len(s.get("amo") or []), "clock": s.get("clock"), "rects": {"talk": [x["rect"] for x in s["talk"]], "money": [x["rect"] for x in s["money"]], "amo": [x["rect"] for x in s["amo"]], "top": s.get("top"), "bottom": s.get("bottom"), "bubble": s.get("bubble")}}
                    break
                if time.monotonic() - t0 > 10.0:
                    p = EVID / ("h-%dx%d.png" % (w, h))
                    pg.screenshot(path=str(p))
                    shots.append(p.name)
                    break
            if s.get("act") != "running":
                result["t_running_end_mono"] = time.monotonic()
                wait_act(pg, "evening", timeout=5000)
                pg.wait_for_timeout(180)
                break
            pg.wait_for_timeout(35)
        result["polls"] = polls
        result["layout_ready"] = layout_ready
        result["clicktest"] = clicktest
        result["t_end"] = time.monotonic()
        if not layout_mode:
            try:
                wait_act(pg, "evening", timeout=5000)
                result["reached"] = True
            except Exception:
                result["reached"] = False
            pg.wait_for_timeout(200)
            result["evening"] = pg.evaluate(EVENING_JS)
            result["log"] = read_log(pg)
            result["log_len_t"] = float(pg.evaluate("()=>performance.now()"))
        else:
            pg.wait_for_timeout(60)
            result["log"] = read_log(pg)
        result["snaps"] = {str(k): v for k, v in sorted(snaps.items())}
        result["aiOffline_seen"] = acc["ai_offline_seen"]
        result["kinds_seen"] = sorted(acc["kinds_seen"])
        result["elapsed"] = round(result["t_end"] - t0, 2)
    finally:
        try:
            ctx.close()
        except Exception:
            pass
    return result


def load_pools() -> dict:
    txt = RUN_TALK_TS.read_text(encoding="utf-8")
    i_m = txt.index("mandarin: {")
    i_d = txt.index("dialect: {", i_m)
    i_end = txt.index("\n};", i_d)
    out: dict[str, dict[str, list[str]]] = {}
    for name, blk in (("mandarin", txt[i_m:i_d]), ("dialect", txt[i_d:i_end])):
        d: dict[str, list[str]] = {}
        for m in re.finditer(r"(wait|urge|eat|praise|amo):\s*\[(.*?)\]", blk, re.S):
            d[m.group(1)] = re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(2))
        out[name] = d
    return out


def duration_stats(recs: list[dict]) -> dict:
    ds = [r["endT"] - r["t"] for r in recs if r.get("endT") is not None]
    ds_sorted = sorted(ds)
    complete = sorted(d for d in ds if d >= 1500)
    def med(a):
        return round(a[len(a) // 2], 1) if a else None
    return {"ended": len(ds), "complete": len(complete), "median_all": med(ds_sorted), "median_complete": med(complete),
            "min_complete": round(complete[0], 1) if complete else None, "max_complete": round(complete[-1], 1) if complete else None,
            "min_all": round(ds_sorted[0], 1) if ds_sorted else None, "max_all": round(ds_sorted[-1], 1) if ds_sorted else None}


def money_truth_check(log: dict, snaps: dict, report: dict | None) -> tuple[bool, str, dict]:
    moneys = sorted(log.get("moneys", {}).values(), key=lambda r: r["t"])
    amounts = []
    bad_fmt = []
    for m in moneys:
        try:
            a = int(str(m.get("amount")))
        except Exception:
            bad_fmt.append({"seq": m.get("seq"), "amount": m.get("amount"), "why": "non-int"})
            continue
        amounts.append(a)
        if m.get("text") != "+¥%d" % a:
            bad_fmt.append({"seq": m.get("seq"), "amount": a, "text": m.get("text")})
    ints = sorted((int(k), int(v)) for k, v in snaps.items())
    deltas = []
    prev = 0
    for minute, rev in ints:
        if rev > prev:
            deltas.append({"minute": minute, "delta": rev - prev, "rev": rev})
        prev = rev
    delta_vals = [d["delta"] for d in deltas]
    last_snap = ints[-1][1] if ints else None
    sum_amt = sum(amounts)
    distinct = sorted(set(amounts))
    all11 = bool(amounts) and all(a == 11 for a in amounts)
    rep_rev = report.get("revenue") if report else None
    closing = (rep_rev - sum_amt) if isinstance(rep_rev, (int, float)) else None
    deltas_match = sorted(amounts) == sorted(delta_vals)
    sum_matches = last_snap is not None and sum_amt == last_snap
    closing_ok = closing is not None and closing >= 0 and isinstance(rep_rev, (int, float)) and sum_amt + closing == rep_rev
    ok = bool(moneys) and not bad_fmt and not all11 and len(amounts) >= 2 and deltas_match and sum_matches and closing_ok
    info = {"count": len(moneys), "sum": sum_amt, "distinct": distinct, "all11": all11, "bad_fmt": bad_fmt,
            "deltas_match": deltas_match, "snap_count": len(ints), "last_snap_rev": last_snap, "sum_matches_snap": sum_matches,
            "report_rev": rep_rev, "closing_delta": closing, "closing_ok": closing_ok,
            "deltas": delta_vals, "snap_minutes": [m for m, _ in ints],
            "first_minute": ints[0][0] if ints else None, "last_minute": ints[-1][0] if ints else None}
    msg = "records=%d sum=%d distinct=%s lastSnap=%s reportRev=%s closing=%s deltasMatch=%s sumMatch=%s badFmt=%d" % (
        len(moneys), sum_amt, distinct[:8], last_snap, rep_rev, closing, deltas_match, sum_matches, len(bad_fmt))
    return ok, msg, info


def first_talk_ms(p: dict) -> float | None:
    log = p.get("log") or {}
    ts = [r["t"] for grp in ("talks", "moneys", "amos") for r in (log.get(grp) or {}).values()]
    if not ts:
        return None
    return round(min(ts) - p["tp0"], 1)


def log_counts(p: dict) -> dict:
    log = p.get("log") or {}
    return {k: len(log.get(k) or {}) for k in ("talks", "moneys", "amos")}


def run_primary(browser, base: str, add) -> dict:
    p = run_live_day(browser, base, shot_prefix="mb88", click_talk=True, max_secs=42.0)
    log = p["log"]
    talks = sorted((log.get("talks") or {}).values(), key=lambda r: r["t"])
    moneys = sorted((log.get("moneys") or {}).values(), key=lambda r: r["t"])
    amos = sorted((log.get("amos") or {}).values(), key=lambda r: r["t"])
    pools = load_pools()
    acc = acc_public(p["acc"])
    eve = p.get("evening") or {}
    report = eve.get("report")
    fm = first_talk_ms(p)
    canv = p.get("canvas_at_first") or []
    canvas_ok = any((c.get("w") or 0) >= 200 and (c.get("h") or 0) >= 200 and c.get("disp") != "none" and c.get("vis") != "hidden" and (c.get("op") if c.get("op") is not None else 1) > 0.01 for c in canv)
    a_ok = fm is not None and -300 <= fm <= 8000 and canvas_ok
    add("a_first_talk", a_ok, "firstAppearMs=%s (<=8000) canvasOk=%s canvases=%s firstShot=%s" % (fm, canvas_ok, canv[:2], [s for s in p.get("shots", []) if "a-first" in s]))
    kinds = Counter(t.get("kind") for t in talks)
    tstats = duration_stats(talks)
    t_excl = [v for v in acc["viol"] if v.startswith(("overlap_talk", "outside_stage_talk", "pe_talk", "aria_talk", "dup_talk", "vw_overflow_talk", "text_overflow_talk"))]
    lstat_ok = tstats["complete"] > 0 and tstats["median_complete"] is not None and 2400 <= tstats["median_complete"] <= 3400 and (tstats["max_complete"] or 0) <= 3800
    b_ok = kinds.get("wait", 0) >= 1 and kinds.get("eat", 0) >= 1 and 1 <= acc["peaks"]["talk"] <= 3 and not t_excl and lstat_ok
    add("b_guest_bubbles", b_ok, "kinds=%s peakTalk=%d lifetime=%s viol=%d samples=%s" % (dict(kinds), acc["peaks"]["talk"], tstats, len(t_excl), [t.get("text") for t in talks[:3]]))
    c_ok, c_msg, c_info = money_truth_check(log, p.get("snaps") or {}, report)
    m_excl = [v for v in acc["viol"] if v.startswith(("overlap_money", "outside_stage_money", "pe_money", "aria_money", "dup_money", "vw_overflow_money", "text_overflow_money"))]
    mstats = duration_stats(moneys)
    stat_rev = (eve.get("stats") or {}).get("revenue")
    rep_rev = report.get("revenue") if report else None
    stat_match = rep_rev is not None and stat_rev is not None and str(rep_rev) == re.sub(r"\D", "", str(stat_rev))
    c_ok = c_ok and not m_excl and stat_match
    add("c_money_truth", c_ok, c_msg + " stat=%r statMatch=%s lifetime=%s geomViol=%d" % (stat_rev, stat_match, mstats, len(m_excl)))
    d_excl = [v for v in acc["viol"] if v.startswith(("overlap_amo", "outside_stage_amo", "pe_amo", "aria_amo", "dup_amo", "vw_overflow_amo", "text_overflow_amo"))]
    astats = duration_stats(amos)
    amo_pool = set(pools["mandarin"].get("amo") or [])
    amo_not_in = [a.get("text") for a in amos if a.get("text") not in amo_pool]
    a_life_ok = astats["complete"] > 0 and astats["median_complete"] is not None and 2600 <= astats["median_complete"] <= 3800 and (astats["max_complete"] or 0) <= 4200
    d_ok = len(amos) >= 2 and acc["peaks"]["amo"] == 1 and not amo_not_in and not d_excl and a_life_ok
    add("d_amo_lines", d_ok, "count=%d peakAmo=%d inPool=%s lifetime=%s geomViol=%d texts=%s" % (len(amos), acc["peaks"]["amo"], not amo_not_in, astats, len(d_excl), [a.get("text") for a in amos[:4]]))
    best = eve.get("best") or ""
    top = (report or {}).get("topDish") or ""
    e_ok = p.get("reached") and report is not None and top != "" and "今日之最" in best and top in best and ("最多人点" in best or "最多人点嘅系" in best) and bool(eve.get("stats"))
    add("e_evening_best", e_ok, "best=%r topDish=%r voice=%r reached=%s stats=%s" % (best, top, eve.get("bestVoice"), p.get("reached"), eve.get("stats")))
    ct = p.get("clicktest") or {}
    i_ok = bool(ct) and ct.get("handUsedSame") is True and ct.get("stillRunning") is True and ct.get("moved") is True
    add("i_no_click", i_ok, "click=%s before=%s after=%s moved=%s handUsedSame=%s stillRunning=%s" % (ct.get("clicked"), ct.get("before"), ct.get("after"), ct.get("moved"), ct.get("handUsedSame"), ct.get("stillRunning")))
    data = {"elapsed": p.get("elapsed"), "polls": p.get("polls"), "shots": p.get("shots"), "first_ms": fm, "counts": log_counts(p), "kinds": dict(kinds),
            "talk_lifetime": tstats, "money_lifetime": mstats, "amo_lifetime": astats, "money_truth": c_info,
            "evening": eve, "acc": acc, "clicktest": ct,
            "talk_texts": [t.get("text") for t in talks], "money_records": moneys, "amo_texts": [a.get("text") for a in amos],
            "snaps": p.get("snaps"), "kinds_seen_acc": p.get("kinds_seen"),
            "page_errors": list(PAGE_ERRORS), "console_errors": list(CONSOLE_ERRORS), "console_expected": len(CONSOLE_EXPECTED)}
    return {"p": p, "data": data}


def run_dialect(browser, base: str, add, primary: dict) -> dict:
    q = run_live_day(browser, base, dialect="dialect", max_secs=42.0)
    log = q["log"]
    talks = sorted((log.get("talks") or {}).values(), key=lambda r: r["t"])
    amos = sorted((log.get("amos") or {}).values(), key=lambda r: r["t"])
    pools = load_pools()
    s2 = set(t.get("text") for t in talks) | set(a.get("text") for a in amos)
    s2.discard(None)
    s1 = set(primary["data"]["talk_texts"]) | set(primary["data"]["amo_texts"])
    s1.discard(None)
    dia_all = set()
    for k in ("wait", "urge", "eat", "praise", "amo"):
        dia_all.update(pools["dialect"].get(k) or [])
    man_all = set()
    for k in ("wait", "urge", "eat", "praise", "amo"):
        man_all.update(pools["mandarin"].get(k) or [])
    notin = sorted(x for x in s2 if x not in dia_all)
    s1_notin = sorted(x for x in s1 if x not in man_all)
    overlap = sorted(s1 & s2)
    ok = bool(s1) and bool(s2) and s1 != s2 and (len(s2 - s1) > 0) and not notin and not s1_notin and q.get("reached") is True and len(talks) > 0 and len(amos) > 0
    add("f_dialect", ok, "S1=%d S2=%d overlap=%d diff=%d notInDialectPool=%s S1notInMandarin=%s reached=%s counts=%s sample2=%s" % (
        len(s1), len(s2), len(overlap), len(s2 - s1), notin[:3], s1_notin[:3], q.get("reached"), log_counts(q), sorted(s2)[:4]))
    return {"counts": log_counts(q), "S1": sorted(s1), "S2": sorted(s2), "overlap": overlap, "not_in_pool": notin, "s1_not_in_mandarin": s1_notin,
            "reached": q.get("reached"), "evening": q.get("evening"), "elapsed": q.get("elapsed"), "pair_overlap": len(overlap), "s2_new": sorted(s2 - s1)}


def run_offline(browser, base: str, add) -> dict:
    pe0, ce0 = len(PAGE_ERRORS), len(CONSOLE_ERRORS)
    p = run_live_day(browser, base, offline=True, max_secs=42.0)
    counts = log_counts(p)
    lg = p.get("log") or {}
    fetches = lg.get("fetches", [])
    day = lg.get("day") or {}
    # 营业中的业务请求：fetch 发起瞬间根节点 data-act==='running'（晨报/晚间结算的取句不算营业中）。
    during = [f for f in fetches if str(f.get("act", "")).startswith("running")]
    off_attr = p.get("aiOffline_seen")
    pe_new = PAGE_ERRORS[pe0:]
    ce_new = CONSOLE_ERRORS[ce0:]
    ok = counts["talks"] >= 1 and counts["moneys"] >= 1 and counts["amos"] >= 1 and p.get("reached") is True and len(during) == 0 and not pe_new and not ce_new and off_attr is True
    add("g_offline", ok, "counts=%s reached=%s requestsDuringRunning=%d fetchTotal=%d aiOfflineSeen=%s newPageErrors=%s newConsoleErrors=%s accViol=%d fetches=%s" % (
        counts, p.get("reached"), len(during), len(fetches), off_attr, pe_new[:3], ce_new[:3], len(p["acc"]["viol"]),
        json.dumps(fetches, ensure_ascii=False)))
    return {"counts": counts, "reached": p.get("reached"), "requests_during": during, "fetches": fetches, "day": day,
            "requests_total": [r["url"] for r in p.get("reqs", [])],
            "aiOfflineSeen": off_attr, "new_page_errors": pe_new, "new_console_errors": ce_new, "viol": p["acc"]["viol"],
            "evening": p.get("evening"), "elapsed": p.get("elapsed"), "first_ms": first_talk_ms(p)}


def run_layouts(browser, base: str, add) -> dict:
    specs = [(360, 800, True), (375, 667, True), (390, 844, True), (430, 932, True), (1440, 900, False)]
    out = {}
    all_ok = True
    msgs = []
    for (w, h, mob) in specs:
        pe0, ce0 = len(PAGE_ERRORS), len(CONSOLE_ERRORS)
        p = run_live_day(browser, base, w=w, h=h, mobile=mob, layout_mode=True, max_secs=12.0)
        acc = p["acc"]
        lp = acc_public(acc)
        cats = {k: lp["seen_counts"].get(k, 0) for k in ("talk", "money", "amo")}
        pe_new = PAGE_ERRORS[pe0:]
        ce_new = CONSOLE_ERRORS[ce0:]
        ok = bool(p.get("layout_ready")) and all(v > 0 for v in cats.values()) and not acc["viol"] and not pe_new and not ce_new
        all_ok = all_ok and ok
        out["%dx%d" % (w, h)] = {"ok": ok, "ready": p.get("layout_ready"), "peaks": lp["peaks"], "seen_counts": cats, "viol": acc["viol"], "min_gap": lp["min_gap"],
                                  "max_doc_overflow": lp["max_doc_overflow"], "shots": p.get("shots"), "layout_state": p.get("layout_shot_state"), "elapsed": p.get("elapsed"),
                                  "new_page_errors": pe_new, "new_console_errors": ce_new, "kinds": p.get("kinds_seen")}
        msgs.append("%dx%d ok=%s ready=%s peaks=%s seen=%s minGap=%s viol=%s" % (w, h, ok, p.get("layout_ready"), lp["peaks"], cats, lp["min_gap"], acc["viol"][:3]))
    add("h_layouts", all_ok, " | ".join(msgs))
    return out


def run_hooks_classic(browser, base: str, add, primary: dict) -> dict:
    ctx, pg = new_ctx(browser, 360, 800, True, init_log=True)
    box = {}
    try:
        pg.set_default_timeout(12000)
        cid, t0, tp0 = start_live(pg, base, True, arm="B", pace="fast", daily="box", wait_live=False)
        box["cid"] = cid
        try:
            wait_act(pg, "evening", timeout=12000)
            box["reached_evening"] = True
        except Exception:
            box["reached_evening"] = False
        pg.wait_for_timeout(200)
        log = read_log(pg)
        s = pg.evaluate(TALK_SAMPLE_JS)
        box.update({"counts": {k: len(log.get(k) or {}) for k in ("talks", "moneys", "amos")}, "act": (s or {}).get("act"),
                    "liveNodeCount": int(pg.evaluate("()=>document.querySelectorAll('[data-live-talk],[data-live-money],[data-live-amo]').length")),
                    "flowLive": (s or {}).get("flowLive"), "elapsed": round(time.monotonic() - t0, 2)})
    finally:
        ctx.close()
    box_ok = box.get("reached_evening") is True and box.get("counts") == {"talks": 0, "moneys": 0, "amos": 0} and box.get("liveNodeCount") == 0
    ctx, pg = new_ctx(browser, 360, 800, True, init_log=False)
    classic = {}
    try:
        pg.goto(qurl(base, mode="classic"), wait_until="load", timeout=30000)
        pg.wait_for_timeout(1800)
        classic = pg.evaluate("()=>({flows:document.querySelectorAll('[data-flow]').length, openpill:document.querySelectorAll('[data-openpill]').length, cook:!!document.querySelector('#cook'), liveLayer:document.querySelectorAll('[data-live-talk-layer]').length})")
    finally:
        ctx.close()
    classic_ok = classic.get("flows") == 0 and classic.get("openpill", 0) >= 1
    acc = primary["data"]["acc"]
    hooks_ok = "B" in acc["hand"]["arm"] and "2" in acc["hand"]["max"] and acc["bubble_seen"] is True
    j_ok = box_ok and classic_ok and hooks_ok
    add("j_hooks_box_classic", j_ok, "box=%s boxOk=%s classic=%s classicOk=%s hooks(arm/max/bubble)=%s" % (box, box_ok, classic, classic_ok, hooks_ok))
    return {"box": box, "classic": classic, "hooks": acc["hand"], "bubble_seen": acc["bubble_seen"]}


def git(*args: str) -> str:
    import subprocess
    p = subprocess.run(["git", "-c", "safe.directory=*", *args], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.stdout.strip()


def run_tree_assert(add) -> dict:
    changed = [x for x in git("diff", "--name-only", START, "--").splitlines() if x]
    untracked = [x for x in git("ls-files", "--others", "--exclude-standard").splitlines() if x]
    allc = sorted(set(changed + untracked))
    tmp = [x for x in allc if x.startswith("game/.tmp_")]
    real = [x for x in allc if not x.startswith("game/.tmp_")]
    bad = [x for x in real if not any(re.search(p, x) for p in ALLOWED)]
    simdiff = git("diff", START, "--", "game/src/sim")
    other = git("diff", START, "--", "game/src/data/talk.ts", "game/src/ai", "server")
    add("z_tree_assert", not bad and simdiff == "" and other == "", "start=%s changed=%d bad=%s simDiffEmpty=%s otherDiffEmpty=%s tmp=%s files=%s" % (
        START, len(real), bad, simdiff == "", other == "", tmp, real))
    return {"changed": real, "bad": bad, "tmp": tmp, "sim_diff_empty": simdiff == "", "other_diff_empty": other == ""}


MUT_TRUTH_OLD = ("        span.dataset.amount = String(m.amount);\n        span.dataset.talkSeq = String(m.seq);\n        span.textContent = formatMoney(m.amount);",
                 "        span.dataset.amount = \"11\";\n        span.dataset.talkSeq = String(m.seq);\n        span.textContent = \"+¥11\";")
MUT_OFF_ANCHOR = "    const out = runTalkAt(st, dialect, talkPrev, minute);"
MUT_OFF_INSERT = "    if (!(window as any).__mb88_mut_remote) { fetch(\"/daily\").then((r) => { if (r.ok) (window as any).__mb88_mut_remote = true; }).catch(() => {}); talkLastMinute = minute; return; }"


def patch_file(path: Path, pairs, add_line=None):
    with open(path, "r", encoding="utf-8", newline="") as fh:
        orig = fh.read()
    txt = orig
    eol = "\r\n" if "\r\n" in txt else "\n"
    if add_line:
        anchor, ins = add_line
        if anchor not in txt:
            raise RuntimeError("mutate anchor missing: " + anchor[:50])
        txt = txt.replace(anchor, anchor + eol + ins.replace("\n", eol), 1)
    for old, new in pairs:
        if old not in txt and eol != "\n":
            old, new = old.replace("\n", eol), new.replace("\n", eol)
        if old not in txt:
            raise RuntimeError("mutate pair missing: " + old[:60])
        txt = txt.replace(old, new, 1)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(txt)
    return orig


def restore_file(path: Path, orig: str):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(orig)


def run_mutate(browser, base: str) -> int:
    outp_json = EVID / ("mb88-mutate-%s.json" % MUTATE)
    outp_txt = EVID / ("mb88-mutate-%s.txt" % MUTATE)
    mutation = None
    lines: list[str] = []
    verdict = False
    try:
        if MUTATE == "offline":
            replacements = [(MUT_OFF_ANCHOR, MUT_OFF_ANCHOR + "\n" + MUT_OFF_INSERT)]
        else:
            replacements = [MUT_TRUTH_OLD]
        mutation = SourceMutation(base, SHELL_TS, replacements)
        with mutation:
            # 不等固定秒数：contract 已等到 dev 真正返回新模块。
            if MUTATE == "offline":
                p = run_live_day(browser, base, offline=True, max_secs=34.0)
                counts = log_counts(p)
                red = counts["talks"] == 0 and counts["moneys"] == 0 and counts["amos"] == 0
                verdict = red
                lines.append("mutate=offline expect g_offline RED")
                lines.append("counts=%s reached=%s elapsed=%s requests=%d" % (counts, p.get("reached"), p.get("elapsed"), len(p.get("reqs", []))))
                lines.append("evening=%s" % json.dumps(p.get("evening"), ensure_ascii=False))
                summary = {"mutate": "offline", "red": red, "counts": counts, "reached": p.get("reached"), "elapsed": p.get("elapsed"), "requests": [r["url"] for r in p.get("reqs", [])], "evening": p.get("evening")}
            else:
                p = run_live_day(browser, base, max_secs=42.0)
                log = p["log"]
                eve = p.get("evening") or {}
                ok, msg, info = money_truth_check(log, p.get("snaps") or {}, eve.get("report"))
                moneys = sorted((log.get("moneys") or {}).values(), key=lambda r: r["t"])
                red = (not ok) and any(str(m.get("amount")) == "11" for m in moneys)
                verdict = red
                lines.append("mutate=truth expect c_money_truth RED")
                lines.append("truthOk=%s msg=%s" % (ok, msg))
                lines.append("money sample=%s" % json.dumps(moneys[:4], ensure_ascii=False))
                lines.append("evening=%s" % json.dumps(eve, ensure_ascii=False))
                summary = {"mutate": "truth", "red": red, "truth_ok_under_mutate": ok, "info": info, "moneys": moneys[:8], "evening": eve, "counts": log_counts(p)}
        summary["mutation_contract"] = mutation.witness()
    except Exception as exc:  # noqa: BLE001
        lines.append("MUTATE ERROR: %r" % (exc,))
        summary = {"mutate": MUTATE, "red": False, "error": repr(exc)}
        verdict = False
    finally:
        if mutation is not None and mutation.original and not mutation.restored:
            try:
                mutation.restore()
            except Exception as exc:  # noqa: BLE001
                lines.append("RESTORE ERROR: %r" % (exc,))
    lines.append("RESULT %s mutate=%s" % ("RED(as expected)" if verdict else "NOT RED / ERROR", MUTATE))
    outp_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    outp_txt.write_text("\n".join(lines) + "\n", encoding="utf-8")
    for ln in lines:
        print(ln, flush=True)
    return 1 if verdict else 2


def main() -> int:
    global MUTATE
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--mutate", default="", choices=["", "offline", "truth"])
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    MUTATE = args.mutate
    EVID.mkdir(parents=True, exist_ok=True)
    probe_watchdog.arm("mb88")
    results: list[dict] = []
    data: dict = {"url": args.url, "start": START, "seed": SEED}
    add = lambda name, ok, msg: results.append({"name": name, "ok": bool(ok), "msg": msg})

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            if MUTATE:
                return run_mutate(browser, args.url)
            ok_dev = dev_guard.serves_source(args.url, "runTalkAt", "/src/flow/runTalk.ts", 20000)
            why = "serves /src/flow/runTalk.ts contains runTalkAt" if ok_dev else "dev server not detected on " + args.url
            if not ok_dev:
                print(("SKIP mb88: needs_dev_server: " + str(why)), flush=True)
                return 97
            data["dev_guard"] = why
            primary = run_primary(browser, args.url, add)
            data["primary"] = primary["data"]
            data["dialect"] = run_dialect(browser, args.url, add, primary)
            data["offline"] = run_offline(browser, args.url, add)
            data["layouts"] = run_layouts(browser, args.url, add)
            data["hooks_box_classic"] = run_hooks_classic(browser, args.url, add, primary)
            add("k_console", not PAGE_ERRORS and not CONSOLE_ERRORS, "page_errors=%s console_errors=%s expected_daily=%d" % (PAGE_ERRORS[:4], CONSOLE_ERRORS[:4], len(CONSOLE_EXPECTED)))
        finally:
            browser.close()

    data["z_tree_assert"] = run_tree_assert(add)
    total = len(results)
    passed = sum(1 for r in results if r["ok"])
    red = [r for r in results if not r["ok"]]
    data.update({"passed": passed, "total": total, "red": len(red), "results": results})
    outp = Path(args.out) if args.out else EVID / "mb88-probe.json"
    outp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(("ALL PASS %d/%d" % (passed, total)) if not red else ("FAILED %d/%d" % (len(red), total)), flush=True)
    for r in results:
        print(("PASS " if r["ok"] else "FAIL ") + r["name"] + " | " + r["msg"], flush=True)
    print("RESULT passed=%d total=%d mutate=%s start=%s" % (passed, total, MUTATE or "none", START), flush=True)
    return 0 if not red else 1


if __name__ == "__main__":
    raise SystemExit(main())
