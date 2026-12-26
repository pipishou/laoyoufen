# -*- coding: utf-8 -*-
import json, time
from playwright.sync_api import sync_playwright
URL = "http://localhost:4249/?mode=daily&daily=live&livepace=fast&seed=1&arm=C"
AUD = r"""
(()=>{const A=window.__A={osc:[],buf:[],resumes:0};const S=new WeakMap();const sv=AudioParam.prototype.setValueAtTime;AudioParam.prototype.setValueAtTime=function(v,t){try{S.set(this,v)}catch(e){}return sv.apply(this,arguments)};const os=OscillatorNode.prototype.start;OscillatorNode.prototype.start=function(w){A.osc.push({t:performance.now(),ct:this.context.currentTime,type:this.type,hz:S.get(this.frequency)??this.frequency.value,w:w||0});return os.apply(this,arguments)};const bs=AudioBufferSourceNode.prototype.start;AudioBufferSourceNode.prototype.start=function(w){A.buf.push({t:performance.now(),ct:this.context.currentTime,dur:this.buffer?this.buffer.duration:null,w:w||0});return bs.apply(this,arguments)};})();
"""
with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width":390,"height":844})
    p = ctx.new_page(); errs=[]; p.on("pageerror",lambda e: errs.append(str(e)))
    p.add_init_script(AUD); p.goto(URL,wait_until="load"); p.wait_for_selector('.sitecard[data-site="alley"]',timeout=20000)
    print("before",p.evaluate("()=>({osc:__A.osc.length,buf:__A.buf.length,ctx:typeof AudioContext})"))
    p.locator('.sitecard[data-site="alley"]').click(); p.wait_for_selector('[data-chips] .chip'); p.locator('[data-chips] .chip').first.click(); p.wait_for_function("()=>{const b=document.querySelector('[data-open]');return b&&!b.disabled}"); p.locator('[data-open]').click(); p.wait_for_function("()=>document.querySelector('[data-flow=\"daily\"]')?.dataset.act==='morning'")
    p.locator('[data-flow-cta="to-cards"]').click(); p.wait_for_selector('button[data-card-id]'); p.locator('button[data-card-id]').first.click(); p.wait_for_function("()=>document.querySelector('[data-flow=\"daily\"]')?.dataset.flowLive==='1'")
    print("buttons", p.evaluate("()=>Array.from(document.querySelectorAll('button')).map(b=>({t:b.textContent.trim().slice(0,16),act:b.dataset.act||'',pref:b.dataset.pref||'',cls:b.className})).filter(x=>x.pref||/音|静|设置|暂停|节奏/.test(x.t)||x.act.includes('audio'))"))
    for i in range(600):
        time.sleep(.1)
        d=p.evaluate("()=>{const r=document.querySelector('[data-flow=\"daily\"]');const A=__A;const liveOsc=A.osc.filter(x=>x.type==='triangle'&&((x.hz>=320&&x.hz<430)||(x.hz>=1100&&x.hz<2100)));const liveBuf=A.buf.filter(x=>x.dur&&(Math.abs(x.dur-.24)<.0005||Math.abs(x.dur-.048)<.0005));return {sec:i,act:r.dataset.act,state:r.dataset.audioState,played:r.dataset.audioPlayed,account:r.dataset.audioAccount,active:r.dataset.audioActive,peaks:r.dataset.audioPeaks,throttled:r.dataset.audioThrottled,served:document.querySelector('[data-live-served]')?.textContent,rev:document.querySelector('[data-live-revenue]')?.textContent,clock:document.querySelector('[data-live-clock]')?.textContent,osc:A.osc.length,oscTypes:A.osc.reduce((m,x)=>(m[x.type]=(m[x.type]||0)+1,m),{}),hzLive:liveOsc.map(x=>Math.round(x.hz)).slice(-8),durs:[...new Set(A.buf.map(x=>x.dur))],liveOsc:liveOsc.length,liveBuf:liveBuf.length}}".replace("sec:i",f"sec:{i}"))
        print(json.dumps(d,ensure_ascii=False))
    p.screenshot(path="runs/mb92/evidence/smoke-running.png")
    p.wait_for_function("()=>document.querySelector('[data-flow=\"daily\"]')?.dataset.act==='evening'",timeout=7000)
    time.sleep(.5)
    print("evening",p.evaluate("()=>{const r=document.querySelector('[data-flow=\"daily\"]');const A=__A;const liveOsc=A.osc.filter(x=>x.type==='triangle'&&((x.hz>=320&&x.hz<430)||(x.hz>=1100&&x.hz<2100)));const liveBuf=A.buf.filter(x=>x.dur&&(Math.abs(x.dur-.24)<.0005||Math.abs(x.dur-.048)<.0005));return {act:r.dataset.act,state:r.dataset.audioState,played:r.dataset.audioPlayed,account:r.dataset.audioAccount,active:r.dataset.audioActive,peaks:r.dataset.audioPeaks,throttled:r.dataset.audioThrottled,statServed:document.querySelector('[data-flow-stat=\"served\"]')?.textContent,statRev:document.querySelector('[data-flow-stat=\"revenue\"]')?.textContent,statCash:document.querySelector('[data-flow-stat=\"cash\"]')?.textContent,osc:A.osc.length,oscTypes:A.osc.reduce((m,x)=>(m[x.type]=(m[x.type]||0)+1,m),{}),durs:[...new Set(A.buf.map(x=>x.dur))],liveOsc:liveOsc.length,liveBuf:liveBuf.length}}"))
    print("errors",errs)
    b.close()


