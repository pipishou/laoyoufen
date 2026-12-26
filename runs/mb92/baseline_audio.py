# -*- coding: utf-8 -*-
"""MB92′ 接线前真实浏览器基线：有 BGM / 关 BGM 开 SFX，日循环真实营业时音频节点情况。"""
import json, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:4260/"
AUDIT = r"""
(() => {
  const A = window.__mb92Baseline = {contexts: 0, resumeCalls: 0, resumeRejects: 0, oscStarts: [], noiseStarts: [], marks: []};
  const OAC = window.AudioContext || window.webkitAudioContext;
  if (!OAC) return;
  const Wrap = new Proxy(OAC, {construct(t, args) { const c = Reflect.construct(t, args, t); A.contexts++; return c; }});
  window.AudioContext = Wrap; if (window.webkitAudioContext === OAC) window.webkitAudioContext = Wrap;
  const rp = OAC.prototype.resume;
  OAC.prototype.resume = function() { A.resumeCalls++; let p; try { p = rp.call(this); } catch (e) { A.resumeRejects++; throw e; } return Promise.resolve(p).catch(e => { A.resumeRejects++; throw e; }); };
  const os = OscillatorNode.prototype.start;
  OscillatorNode.prototype.start = function(when) { try { A.oscStarts.push({ms: performance.now(), ct: this.context.currentTime, when: when || 0, type: this.type, hz: Math.round(this.frequency.value * 10) / 10}); } catch(e) {} return os.apply(this, arguments); };
  const bs = AudioBufferSourceNode.prototype.start;
  AudioBufferSourceNode.prototype.start = function(when) { try { A.noiseStarts.push({ms: performance.now(), ct: this.context.currentTime, when: when || 0, dur: this.buffer ? Math.round(this.buffer.duration * 1000) / 1000 : null}); } catch(e) {} return bs.apply(this, arguments); };
})();
"""

def one(pw, name, music):
    browser = pw.chromium.launch(headless=True)
    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)[:200]))
    page.add_init_script(AUDIT)
    prefs = json.dumps({"music": music, "sfx": True, "volume": "mid", "contrast": False, "bigText": False, "lean": "off", "whyOpen": False})
    page.add_init_script("localStorage.setItem('laoyou.prefs.v1', " + json.dumps(prefs) + "); localStorage.setItem('laoyou.audio.v1', JSON.stringify({muted:false, volume:0.55}));")
    page.goto(URL, wait_until="load", timeout=30000)
    page.wait_for_selector(".sitecard", timeout=20000)
    page.locator('.sitecard[data-site="alley"]').first.click(timeout=5000)
    page.wait_for_selector("[data-chips] .chip", timeout=8000)
    page.locator("[data-chips] .chip").first.click(timeout=5000)
    page.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    page.locator("[data-open]").first.click(timeout=5000)
    page.wait_for_function("()=>document.querySelector('[data-flow=\"daily\"]')?.dataset.act==='morning'", timeout=15000)
    page.locator('[data-flow-cta="to-cards"]').first.click(timeout=5000)
    page.wait_for_selector('button[data-card-id]', timeout=8000)
    page.evaluate("window.__mb92Baseline.marks.push({name:'card-click', ms:performance.now()})")
    page.locator('button[data-card-id]').first.click(timeout=5000)
    page.wait_for_function("()=>document.querySelector('[data-flow=\"daily\"]')?.dataset.flowLive==='1'", timeout=8000)
    page.evaluate("window.__mb92Baseline.marks.push({name:'running', ms:performance.now()})")
    a = page.evaluate("() => ({ctx: __mb92Baseline.contexts, resume: __mb92Baseline.resumeCalls, rejects: __mb92Baseline.resumeRejects, osc: __mb92Baseline.oscStarts.length, noise: __mb92Baseline.noiseStarts.length, act: document.querySelector('[data-flow=\"daily\"]').dataset.act, served: document.querySelector('[data-flow-stat=\"served\"]')?.textContent || '', audioCtl: document.querySelector('[data-flow=\"daily\"]')?.dataset.audioState || null})")
    time.sleep(4.0)
    b = page.evaluate("() => ({ctx: __mb92Baseline.contexts, resume: __mb92Baseline.resumeCalls, rejects: __mb92Baseline.resumeRejects, osc: __mb92Baseline.oscStarts.length, noise: __mb92Baseline.noiseStarts.length, marks: __mb92Baseline.marks, now: performance.now(), sampleOsc: __mb92Baseline.oscStarts.slice(-6), sampleNoise: __mb92Baseline.noiseStarts.slice(-6), act: document.querySelector('[data-flow=\"daily\"]').dataset.act, served: document.querySelector('[data-flow-stat=\"served\"]')?.textContent || '', audioCtl: document.querySelector('[data-flow=\"daily\"]')?.dataset.audioState || null})")
    browser.close()
    return {"name": name, "music": music, "sfx": True, "at_running": a, "after_4s": b, "pageerrors": errors}

with sync_playwright() as pw:
    out = {"url": URL, "phase": "pre-wiring baseline", "runs": [one(pw, "bgm_on_sfx_on", True), one(pw, "bgm_off_sfx_on", False)]}
(ROOT / "evidence").mkdir(exist_ok=True)
with open(ROOT / "evidence" / "baseline-audio.json", "w", encoding="utf-8", newline="\n") as f:
    f.write(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
print(json.dumps(out, ensure_ascii=False))
