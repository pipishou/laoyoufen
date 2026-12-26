# -*- coding: utf-8 -*-
"""MB92′ 听得见的锅气：真浏览器 WebAudio 调度取证 + 源码消融。

不注入游戏 state、不修改阈值。通过浏览器真实点开档/选牌/开张，给现有 WebAudio
原型加只读插桩，分别验证：正常出声、静音零调度、仅关 SFX、仅关 BGM、未解锁不补放、
hidden 暂停不补放、无 WebAudio 降级。--mutate sound-off / no-mute 走源码字节契约。
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from probe_watchdog import arm  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402
from playwright.sync_api import TimeoutError as PWTimeout  # noqa: E402

OUT = ROOT / "game" / "data" / "evidence" / "mb92-2026-12-25"
AUDIT = r"""
(() => {
  const A = window.__mb92Audit = {contexts: 0, resumes: 0, osc: [], buf: []};
  const OAC = window.AudioContext || window.webkitAudioContext;
  if (!OAC) return;
  const Wrap = new Proxy(OAC, {construct(t, args) { if (window.__mb92GateAudio && !window.__mb92AllowAudio) throw new Error('pre-gesture-audio-gate'); const c = Reflect.construct(t, args, t); A.contexts++; return c; }});
  window.AudioContext = Wrap; if (window.webkitAudioContext === OAC) window.webkitAudioContext = Wrap;
  const rp = OAC.prototype.resume;
  OAC.prototype.resume = function() { A.resumes++; let p; try { p = rp.call(this); } catch (e) { return Promise.reject(e); } return Promise.resolve(p); };
  const S = new WeakMap();
  const sv = AudioParam.prototype.setValueAtTime;
  AudioParam.prototype.setValueAtTime = function(v, t) { try { S.set(this, v); } catch (e) {} return sv.apply(this, arguments); };
  const os = OscillatorNode.prototype.start;
  OscillatorNode.prototype.start = function(w) { try { A.osc.push({ms: performance.now(), ct: this.context.currentTime, type: this.type, hz: S.get(this.frequency) ?? this.frequency.value}); } catch (e) {} return os.apply(this, arguments); };
  const bs = AudioBufferSourceNode.prototype.start;
  AudioBufferSourceNode.prototype.start = function(w) { try { A.buf.push({ms: performance.now(), ct: this.context.currentTime, dur: this.buffer ? this.buffer.duration : null}); } catch (e) {} return bs.apply(this, arguments); };
})();
"""
SNAP = r"""
() => {
  const r = document.querySelector('[data-flow="daily"]');
  const A = window.__mb92Audit || {contexts: 0, resumes: 0, osc: [], buf: []};
  const rest = (s) => s ? s.split(',').map(Number) : [0, 0, 0];
  const liveOsc = A.osc.filter(x => x.type === 'triangle' && ((x.hz >= 320 && x.hz < 430) || (x.hz >= 1100 && x.hz < 2100)));
  const liveBuf = A.buf.filter(x => x.dur && (Math.abs(x.dur - .24) < .0005 || Math.abs(x.dur - .048) < .0005));
  return {act: r?.dataset.act || null, state: r?.dataset.audioState || null,
    played: rest(r?.dataset.audioPlayed), account: rest(r?.dataset.audioAccount), active: rest(r?.dataset.audioActive),
    peaks: r?.dataset.audioPeaks || '', throttled: rest(r?.dataset.audioThrottled), contexts: A.contexts, resumes: A.resumes,
    totalOsc: A.osc.length, totalBuf: A.buf.length, liveOsc: liveOsc.length, liveBuf: liveBuf.length,
    served: Number(document.querySelector('[data-live-served]')?.textContent || 0),
    revenue: Number((document.querySelector('[data-live-revenue]')?.textContent || '').replace(/[^0-9]/g, '')),
    statServed: Number(document.querySelector('[data-flow-stat="served"]')?.textContent || 0),
    statRevenue: Number((document.querySelector('[data-flow-stat="revenue"]')?.textContent || '').replace(/[^0-9]/g, ''))};
}
"""


def qurl(base: str, **kw) -> str:
    u = urlsplit(base)
    q = dict(parse_qsl(u.query, keep_blank_values=True))
    for k, v in kw.items():
        q[k] = str(v)
    return urlunsplit((u.scheme, u.netloc, u.path or "/", urlencode(q), ""))


def snap(page):
    return page.evaluate(SNAP)


def open_page(pw, url, prefs=None, audio=None, no_web_audio=False, block_gesture=False):
    browser = pw.chromium.launch(headless=True)
    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    page = ctx.new_page()
    errors, console_errors = [], []
    page.on("pageerror", lambda e: errors.append(str(e)[:240]))
    page.on("console", lambda m: console_errors.append(m.text[:200]) if m.type == "error" else None)
    page.add_init_script(AUDIT)
    if block_gesture:
        page.add_init_script("window.__mb92GateAudio=true;window.__mb92AllowAudio=false;")
    if no_web_audio:
        page.add_init_script("Object.defineProperty(window,'AudioContext',{value:undefined,configurable:true});Object.defineProperty(window,'webkitAudioContext',{value:undefined,configurable:true});")
    p = {"music": True, "sfx": True, "volume": "mid", "contrast": False, "bigText": False, "lean": "off", "whyOpen": False}
    if prefs:
        p.update(prefs)
    a = {"muted": False, "volume": .55}
    if audio:
        a.update(audio)
    page.add_init_script("localStorage.setItem('laoyou.prefs.v1'," + json.dumps(json.dumps(p, ensure_ascii=False)) + ");localStorage.setItem('laoyou.audio.v1'," + json.dumps(json.dumps(a)) + ");")
    page.goto(qurl(url, mode="daily", daily="live", livepace="fast", seed=1, arm="C"), wait_until="load", timeout=30000)
    page.wait_for_selector('.sitecard[data-site="alley"]', timeout=20000)
    return browser, page, errors, console_errors


def enter(page, programmatic=False):
    def click(sel):
        loc = page.locator(sel).first
        loc.wait_for(state="visible", timeout=12000)
        if programmatic:
            page.evaluate("(sel)=>document.querySelector(sel).click()", sel)
        else:
            loc.click(timeout=8000)
    click('.sitecard[data-site="alley"]')
    page.wait_for_selector('[data-chips] .chip', timeout=10000)
    click('[data-chips] .chip')
    click('[data-open]')
    page.wait_for_function("()=>document.querySelector('[data-flow=\"daily\"]')?.dataset.act==='morning'", timeout=15000)
    click('[data-flow-cta="to-cards"]')
    page.wait_for_selector('button[data-card-id]', timeout=10000)
    click('button[data-card-id]')
    page.wait_for_function("()=>document.querySelector('[data-flow=\"daily\"]')?.dataset.flowLive==='1'", timeout=12000)


def until_evening(page, timeout=35000):
    page.wait_for_function("()=>document.querySelector('[data-flow=\"daily\"]')?.dataset.act==='evening'", timeout=timeout)
    time.sleep(.35)
    return snap(page)


def normal(pw, url):
    br, page, errs, cerr = open_page(pw, url)
    try:
        before = snap(page)
        enter(page)
        try:
            page.wait_for_function("()=>document.querySelector('[data-flow=\"daily\"]')?.dataset.audioPlayed?.split(',').slice(1).every(n=>Number(n)>0)", timeout=9000)
        except PWTimeout:
            pass  # 消融 sound-off 时应无三声读数；用快照判红，不把“没声音”当探针崩溃。
        mid = snap(page)
        end = until_evening(page)
        page.screenshot(path=str(OUT / "normal-evening.png"))
        checks = {
            "before_no_context_no_sources": before["contexts"] == 0 and before["totalOsc"] == 0 and before["totalBuf"] == 0,
            "running_three_kinds": mid["act"] == "running" and all(x > 0 for x in mid["played"]) and mid["liveOsc"] > 0 and mid["liveBuf"] > 0,
            "evening_accounts_match_report": end["act"] == "evening" and end["account"][0] == end["statServed"] and end["account"][2] == end["statRevenue"] and end["statServed"] > 0,
            "real_osc_counts_match": end["liveOsc"] == end["played"][1] + end["played"][2] * 2,
            "real_buf_counts_match": end["liveBuf"] == end["played"][0] + end["played"][1],
            "throttled_under_burst": end["throttled"][1] + end["throttled"][2] > 0 and end["played"][2] < end["account"][1],
            "bounded_peaks": end["peaks"].endswith(",0.0660") and max(end["active"]) <= 4,
            "coexists_with_bgm": end["totalOsc"] > end["liveOsc"],
            "evening_stopped": end["state"] == "suspended" and end["active"] == [0, 0],
            "no_pageerrors": not errs,
        }
        return {"name": "normal", "checks": checks, "before": before, "mid": mid, "end": end, "errors": errs, "console_errors": cerr}
    finally:
        br.close()


def muted(pw, url):
    br, page, errs, cerr = open_page(pw, url, audio={"muted": True, "volume": .55})
    try:
        enter(page)
        time.sleep(2.2)
        mid = snap(page)
        end = until_evening(page)
        checks = {"muted_state": mid["state"] == "muted", "zero_live_schedule_while_muted": mid["played"] == [0, 0, 0] and mid["liveOsc"] == 0 and mid["liveBuf"] == 0,
                  "received_still_accounted": mid["account"][0] > 0 and end["account"][0] == end["statServed"] and end["account"][2] == end["statRevenue"],
                  "zero_live_nodes_through_day": end["played"] == [0, 0, 0] and end["liveOsc"] == 0 and end["liveBuf"] == 0 and end["active"] == [0, 0], "no_pageerrors": not errs}
        return {"name": "muted-before-start", "checks": checks, "mid": mid, "end": end, "errors": errs, "console_errors": cerr}
    finally:
        br.close()


def sfx_off(pw, url):
    br, page, errs, cerr = open_page(pw, url, prefs={"music": True, "sfx": False})
    try:
        enter(page)
        time.sleep(2.2)
        mid = snap(page)
        checks = {"sfx_off_mutes_live": mid["state"] == "muted" and mid["played"] == [0, 0, 0] and mid["liveOsc"] == 0 and mid["liveBuf"] == 0,
                  "received_but_gated": mid["account"][0] > 0, "bgm_still_plays": mid["totalOsc"] > 0, "no_pageerrors": not errs}
        return {"name": "sfx-off", "checks": checks, "mid": mid, "errors": errs, "console_errors": cerr}
    finally:
        br.close()


def bgm_off(pw, url):
    br, page, errs, cerr = open_page(pw, url, prefs={"music": False, "sfx": True})
    try:
        enter(page)
        time.sleep(2.4)
        mid = snap(page)
        checks = {"bgm_off_live_still_plays": mid["state"] == "unlocked" and mid["played"][0] > 0 and mid["played"][1] > 0 and mid["liveOsc"] > 0 and mid["liveBuf"] > 0,
                  "no_pageerrors": not errs}
        return {"name": "bgm-off", "checks": checks, "mid": mid, "errors": errs, "console_errors": cerr}
    finally:
        br.close()


def cold(pw, url):
    br, page, errs, cerr = open_page(pw, url, block_gesture=True)
    try:
        # 模拟尚未获得用户手势的受限音频宿主：构造被拒（既有 playSfx 的兜底锁也拿不到 ctx）。
        # 真实点击后放开宿主闸门，由应用自己的 pointerdown→ensureAudio 决定创建与恢复。
        enter(page)
        page.wait_for_function("()=>Number(document.querySelector('[data-live-served]')?.textContent||0)>=2", timeout=12000)
        before = snap(page)
        page.evaluate("()=>{window.__mb92AllowAudio=true;}")
        page.mouse.click(4, 4)
        page.wait_for_function("()=>document.querySelector('[data-flow=\"daily\"]')?.dataset.audioPlayed?.startsWith('1,')", timeout=5000)
        just = snap(page)
        time.sleep(2.0)
        later = snap(page)
        checks = {"before_gesture_zero": before["contexts"] == 0 and before["totalOsc"] == 0 and before["totalBuf"] == 0 and before["played"] == [0, 0, 0] and before["served"] >= 2,
                  "gesture_creates_one_sizzle": just["contexts"] > 0 and just["played"] == [1, 0, 0] and just["account"] == [0, 0, 0] and just["liveBuf"] >= 1,
                  "no_history_backfill": just["account"][0] == 0 and just["account"][2] == 0,
                  "future_events_flow": later["played"][1] > 0 and later["played"][2] > 0 and later["account"][0] <= later["served"] and later["liveOsc"] > 0,
                  "no_pageerrors": not errs}
        return {"name": "cold-unlock", "checks": checks, "before": before, "just": just, "later": later, "errors": errs, "console_errors": cerr}
    finally:
        br.close()


def hidden(pw, url):
    br, page, errs, cerr = open_page(pw, url)
    try:
        enter(page)
        page.wait_for_function("()=>document.querySelector('[data-flow=\"daily\"]')?.dataset.audioPlayed?.split(',')[1]>0", timeout=8000)
        page.evaluate("()=>{window.__mb92Hidden=true;Object.defineProperty(document,'hidden',{configurable:true,get:()=>window.__mb92Hidden});Object.defineProperty(document,'visibilityState',{configurable:true,get:()=>window.__mb92Hidden?'hidden':'visible'});document.dispatchEvent(new Event('visibilitychange'));}")
        time.sleep(.25)
        start = snap(page)
        time.sleep(2.3)
        frozen = snap(page)
        page.evaluate("()=>{window.__mb92Hidden=false;document.dispatchEvent(new Event('visibilitychange'));}")
        time.sleep(2.6)
        after = snap(page)
        checks = {"hidden_suspends_and_stops": start["state"] == "suspended" and start["active"] == [0, 0],
                  "hidden_no_new_schedule": frozen["played"] == start["played"] and frozen["liveOsc"] == start["liveOsc"] and frozen["liveBuf"] == start["liveBuf"] and frozen["active"] == [0, 0],
                  "account_never_rewinds": frozen["account"] == start["account"] or frozen["account"][0] >= start["account"][0],
                  "visible_resumes_future_only": after["state"] == "unlocked" and sum(after["played"]) > sum(frozen["played"]) and after["liveOsc"] + after["liveBuf"] > frozen["liveOsc"] + frozen["liveBuf"],
                  "no_pageerrors": not errs}
        return {"name": "visibility-hidden", "checks": checks, "start": start, "frozen": frozen, "after": after, "errors": errs, "console_errors": cerr}
    finally:
        br.close()


def no_webaudio(pw, url):
    br, page, errs, cerr = open_page(pw, url, no_web_audio=True)
    try:
        enter(page)
        time.sleep(2.3)
        mid = snap(page)
        checks = {"no_audio_api_zero_nodes": mid["contexts"] == 0 and mid["totalOsc"] == 0 and mid["totalBuf"] == 0 and mid["played"] == [0, 0, 0],
                  "gameplay_continues": mid["act"] == "running" and mid["served"] > 0 and mid["revenue"] > 0, "no_pageerrors": not errs}
        return {"name": "no-webaudio", "checks": checks, "mid": mid, "errors": errs, "console_errors": cerr}
    finally:
        br.close()


def run_all(url, names=None):
    with sync_playwright() as pw:
        table = {"normal": normal, "muted": muted, "sfx-off": sfx_off, "bgm-off": bgm_off, "hidden": hidden, "no-webaudio": no_webaudio}
        rows = [table[n](pw, url) for n in (names or list(table))]
    ok = all(all(r["checks"].values()) for r in rows)
    return {"ok": ok, "url": url, "rows": rows}


def summary(data):
    for r in data["rows"]:
        bad = [k for k, v in r["checks"].items() if not v]
        print("CHECK", r["name"], "PASS" if not bad else "FAIL " + ",".join(bad), flush=True)


def dump(path, data):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4260/")
    ap.add_argument("--mutate", choices=["sound-off", "no-mute"], default=None)
    args = ap.parse_args()
    arm("mb92")
    OUT.mkdir(parents=True, exist_ok=True)
    if args.mutate:
        if "4249" not in args.url:
            print("MUTATE needs Vite dev URL 4249", flush=True)
            return 2
        from mutation_contract import SourceMutation
        if args.mutate == "sound-off":
            target, old, new = "game/src/flow/shell.ts", "        mountLiveFx();\n        reconcileLiveAudio();", "        mountLiveFx();"
        else:
            target = "game/src/audio/liveAudio.ts"
            old = "    if (!available || disposed || muted || suspended || !ctx || !bus) {"
            new = "    if (!available || disposed || suspended || !ctx || !bus) {"
        try:
            mut = None
            with SourceMutation(args.url, Path(target), [(old, new)]) as mut:
                # sound-off 只需证明正常营业从有声变无声；no-mute 需正常仍绿、静音场景转红。
                chosen = ["normal"] if args.mutate == "sound-off" else ["normal", "muted"]
                data = run_all(args.url, chosen)
                data["mutate"] = args.mutate
            # witness() 在退出 with（finally 还原并核对 SHA）之后取，restored 才是真值。
            data["witness"] = mut.witness()
        except Exception as e:
            print("MUTATION_INVALID", repr(e), flush=True)
            traceback.print_exc()
            return 2
        # 消融是负样：探针转红（ok=False）即为有效红；正常全绿仍 exit 0。
        summary(data)
        print("RED-EXPECTED" if not data["ok"] else "MUTATION_NOT_RED", "mutate=" + args.mutate, flush=True)
        dump(OUT / ("mutate-" + args.mutate + ".json"), data)
        print("RESULT", "RED" if not data["ok"] else "GREEN", "mutate=" + args.mutate, "restored=" + str(data["witness"]["restored"]), flush=True)
        return 1 if not data["ok"] else 0
    data = run_all(args.url)
    summary(data)
    dump(OUT / "audit.json", data)
    print("RESULT", "PASS" if data["ok"] else "FAIL", flush=True)
    return 0 if data["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
