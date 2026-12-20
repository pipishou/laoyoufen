# -*- coding: utf-8 -*-
"""批 MB77′ · HUD 瘦身探针（P1344–P1348）。

手机三档（360×800 / 375×667 / 390×844，DPR=1、is_mobile+has_touch）：
  prep  = 真实走完建店 → 点 [data-guide-skip]（引导退场、restore 隐藏）
  open  = 点主行动 [data-openpill] 后 1.9s
  data  = 点顶栏 [data-hud-data]，量五行真实数值、三按钮 44×44、×/Esc/焦点/与页签不打架。
桌面两档（1440×900 / 768×1024）与 main@c20ab4c9 固定建店种子的 rect 基线逐项比。
判据行：a_topbar_h / b_stats_tucked / c_openpill_row / d_openpill_pill / e_data_sheet /
  f_toast_one / g_counts / h_no_overlap / i_desktop_same / j_focus_aria / z_tree_assert /
  s_sim_untouched / h_no_pageerror。正常全绿退出 0。
mutate：
  slim  —— 把 360×800 临时退回旧三行顶栏（106px、常显统计、140×44 胶囊），a/b/c 必红；
  toast —— 临时删掉 hud.ts 的“可见时先摘旧”四行，真 toast 连发后 f 必红；
  红样写 evidence/mb77-mutate-*.txt，红成立按任务书约定退出 1，hud.ts 原字节在 finally 还回。

用法：
  python -X utf8 tools/gate/mb77_probe.py --url http://localhost:4250/
  python -X utf8 tools/gate/mb77_probe.py --url http://localhost:4249/ --mutate slim
  python -X utf8 tools/gate/mb77_probe.py --url http://localhost:4249/ --mutate toast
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
EVID = GAME / "data" / "evidence" / "mb77-2026-12-20"
sys.path.insert(0, str(HERE))
import probe_tree  # noqa: E402
import probe_watchdog  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

URL = os.environ.get("PW_URL", "http://localhost:4250/")
SEED_NOW_MS = 1766000000000
SEED_INIT = (
    "(() => { const real = Date.now; Date.now = () => %d; "
    "window.__mb77NowReal = () => { Date.now = real; }; })()" % SEED_NOW_MS
)
MOBILE = [(360, 800), (375, 667), (390, 844)]
DESKTOP = [(1440, 900), (768, 1024)]
CLICK_SEL = ('button,a,input,select,textarea,summary,[role="button"],[data-tab],[data-openpill],'
             '[data-top],[data-hud-data],[data-beat-input],[data-param],[data-price],[data-speed],'
             '[data-dish-more],[data-dock-more]')

# main@c20ab4c9（HEAD）固定 Date.now=1766000000000 的桌面基线；由一次性脚本把
# hud.ts/hud.css/mobile.css 换回 HEAD 读出，随后原字节还回。桌面新结构全在
# @media (max-width:520px) 内；旧环境本有的胶囊越界/小按钮不动，只比 rect+显隐。
DESKTOP_COMMON = {
    "1440x900": {
        "#topbar": [120.0, 0.0, 1200.0, 60.9], "#bottombar": [120.0, 782.8, 1200.0, 117.2],
        "#topbar [data-more]": [0.0, 0.0, 0.0, 0.0], "#topbar [data-today]": [775.9, 18.7, 11.1, 19.9],
        "#topbar [data-cap]": [792.9, 19.3, 35.2, 18.8], "#topbar [data-rep]": [680.5, 18.7, 33.4, 19.9],
        "#topbar [data-stars]": [586.7, 18.7, 87.9, 19.9], "#topbar [data-cash]": [474.8, 18.7, 77.9, 19.9],
        "#topbar [data-regs-stat]": [909.0, 7.6, 106.1, 42.2], "#topbar [data-regs-jump]": [0.0, 0.0, 0.0, 0.0],
        "#topbar .logo": [131.7, 8.2, 127.7, 41.0], "#topbar .date": [271.2, 3.9, 169.7, 49.7],
    },
    "768x1024": {
        "#topbar": [0.0, 224.0, 768.0, 39.0], "#bottombar": [0.0, 725.0, 768.0, 75.0],
        "#topbar [data-more]": [0.0, 0.0, 0.0, 0.0], "#topbar [data-today]": [496.5, 233.8, 8.2, 17.3],
        "#topbar [data-cap]": [508.5, 234.5, 28.5, 15.8], "#topbar [data-rep]": [429.1, 233.8, 24.5, 17.3],
        "#topbar [data-stars]": [350.4, 233.8, 75.0, 17.3], "#topbar [data-cash]": [271.1, 233.8, 57.2, 17.3],
        "#topbar [data-regs-stat]": [0.0, 0.0, 0.0, 0.0], "#topbar [data-regs-jump]": [656.3, 263.0, 108.7, 19.9],
        "#topbar .logo": [4.5, 226.6, 100.5, 31.5], "#topbar .date": [109.5, 221.2, 139.5, 42.4],
    },
}
DESKTOP_STATE = {
    "1440x900": {
        "prep": {"#topbar [data-openpill]": [1212.3, 0.0, 96.0, 57.4], "#topbar [data-prefs]": [1087.0, 0.0, 50.9, 57.4],
                 "#topbar [data-audio]": [1149.7, 0.0, 50.9, 57.4], "#topbar [data-staffn]": [1052.5, 18.7, 11.1, 19.9]},
        "open": {"#topbar [data-openpill]": [1192.6, -19.9, 115.7, 97.3], "#topbar [data-prefs]": [1083.6, 0.0, 42.8, 57.4],
                 "#topbar [data-audio]": [1138.1, 0.0, 42.8, 57.4], "#topbar [data-staffn]": [1049.0, 18.7, 11.1, 19.9]},
    },
    "768x1024": {
        "prep": {"#topbar [data-openpill]": [696.4, 219.5, 67.1, 45.8], "#topbar [data-prefs]": [617.7, 219.5, 34.8, 45.8],
                 "#topbar [data-audio]": [657.0, 219.5, 34.8, 45.8], "#topbar [data-staffn]": [600.5, 233.8, 8.2, 17.3]},
        "open": {"#topbar [data-openpill]": [688.2, 193.6, 75.3, 97.5], "#topbar [data-prefs]": [617.7, 219.5, 30.8, 45.8],
                 "#topbar [data-audio]": [652.9, 219.5, 30.8, 45.8], "#topbar [data-staffn]": [600.5, 233.8, 8.2, 17.3]},
    },
}
DESK_SEL = list(DESKTOP_COMMON["1440x900"].keys()) + ["#topbar [data-openpill]", "#topbar [data-prefs]", "#topbar [data-audio]", "#topbar [data-staffn]"]

ROWS = []
PAGE_ERRORS = []
ALL = {}


def ck(name, cond, detail=""):
    ok = bool(cond)
    ROWS.append({"name": name, "ok": ok, "detail": str(detail)[:900]})
    print(("PASS " if ok else "FAIL ") + name + (" · " + str(detail) if detail else ""), flush=True)
    return ok


def js_click(pg, sel):
    return pg.evaluate(
        "(s) => { const el = document.querySelector(s); if (!el) return false; el.click(); return true; }", sel)


def real_click(pg, sel):
    r = pg.evaluate(
        "(s) => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }", sel)
    if not r:
        return False
    pg.mouse.click(r[0], r[1])
    return True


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
    pg.evaluate("window.__mb77NowReal && window.__mb77NowReal()")


def enter(pg):
    js_click(pg, '[data-site="alley"]')
    pg.wait_for_timeout(250)
    js_click(pg, "[data-chips] .chip")
    pg.wait_for_timeout(250)
    pg.wait_for_function("() => { const b = document.querySelector('[data-open]'); return !!b && !b.disabled; }", timeout=10000)
    js_click(pg, "[data-open]")
    pg.wait_for_function("() => !document.querySelector('.setup')", timeout=15000)
    pg.wait_for_timeout(700)


def new_ctx(browser, w, h, mobile):
    ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, is_mobile=mobile, has_touch=mobile,
                              user_agent=("Mozilla/5.0 (Linux; Android 12; Pixel 6) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36" if mobile else None))
    ctx.add_init_script(SEED_INIT)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e, tag="%dx%d" % (w, h): PAGE_ERRORS.append(tag + " " + str(e)))
    return ctx, pg


MEASURE = r"""
(allow) => {
  const R = (el) => { if (!el) return null; const r = el.getBoundingClientRect(); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),r:+r.right.toFixed(1),b:+r.bottom.toFixed(1)}; };
  const cs = (el) => getComputedStyle(el);
  const vis = (el) => { if (!el) return false; const s=cs(el), r=el.getBoundingClientRect(); if (s.display==='none'||s.visibility==='hidden'||+s.opacity<=0.05) return false; if (el.getClientRects().length===0||r.width<=0||r.height<=0) return false; return r.right>0&&r.bottom>0&&r.left<innerWidth&&r.top<innerHeight; };
  const key = (el) => { const s=typeof el.className==='string'?el.className:el.getAttribute('class')||''; const t=String(el.innerText||el.getAttribute('aria-label')||el.getAttribute('data-tab')||el.getAttribute('data-top')||el.id||s||'').trim().replace(/\s+/g,' ').slice(0,22); return (el.id?'#'+el.id:'')+(el.dataset&&el.dataset.tab?'[data-tab='+el.dataset.tab+']':'')+(el.dataset&&el.dataset.top?'[data-top='+el.dataset.top+']':'')+':'+t; };
  const hit = (el) => { if (!el||!vis(el)) return false; const r=el.getBoundingClientRect(); const e=document.elementFromPoint((r.left+r.right)/2,(r.top+r.bottom)/2); return !!e&&(e===el||el.contains(e)); };
  const inter = (a,b) => { const x=Math.min(a.r,b.r)-Math.max(a.x,b.x), y=Math.min(a.b,b.b)-Math.max(a.y,b.y); return (x>0&&y>0)?{w:+x.toFixed(1),h:+y.toFixed(1)}:null; };
  const stage=document.querySelector('#stage'), top=document.querySelector('#topbar'), pill=document.querySelector('[data-openpill]'), db=document.querySelector('[data-hud-data]'), dash=document.querySelector('#datahud');
  const m=new DOMMatrixReadOnly(cs(stage).transform), sc=m.a||1;
  const tr=R(top);
  const ownText = (el) => [...el.childNodes].filter(n=>n.nodeType===3).map(n=>n.textContent.trim()).filter(Boolean).join(' ');
  const clickables=[]; const textEls=[]; const textNodes=[];
  for (const el of document.querySelectorAll('#hud *')) {
    if (!vis(el)) continue;
    // 批 MB78′：瞬态 toast（#toasts 子树，几秒后自隐）不计入常驻文字节点口径。
    if (el.closest('#toasts')) continue;
    const t=ownText(el); if (t) textEls.push(key(el).slice(0,36)+'='+t.slice(0,20));
    for (const n of el.childNodes) if (n.nodeType===3 && n.textContent.trim()) textNodes.push(n.textContent.trim().slice(0,22));
  }
  for (const el of document.querySelectorAll('#hud '+allow.clickSel)) {
    if (!vis(el)) continue; const s=cs(el); if (s.pointerEvents==='none'||el.disabled) continue;
    clickables.push({el,k:key(el),rect:R(el),tag:el.tagName,cls:String(el.className||'').slice(0,40)});
  }
  const cards=['#cook','#float','#right','#tray'].map(s=>document.querySelector(s)).filter(vis).map(el=>({el,k:key(el),rect:R(el)}));
  const interact=clickables.map(b=>({el:b.el,k:b.k,rect:b.rect})).concat(cards);
  const overlaps=[],allowed=[];
  for (let i=0;i<interact.length;i++) for (let j=i+1;j<interact.length;j++) {
    const a=interact[i], b=interact[j]; const x=inter(a.rect,b.rect); if (!x||x.w<=2||x.h<=2) continue;
    let ok=false; for (const rule of allow.rules) if ((a.el.matches(rule.a)&&b.el.matches(rule.b))||(b.el.matches(rule.a)&&a.el.matches(rule.b))) {ok=true;break;}
    if (a.el.classList.contains('guiderestore')||b.el.classList.contains('guiderestore')) ok=false;
    const pair={a:a.k,b:b.k,ar:a.rect,br:b.rect,inter:x}; if (ok) allowed.push(pair); else overlaps.push(pair);
  }
  const pr=R(pill); const pillEl=pill; const otherInRow=clickables.filter(b=>b.el!==pillEl&&!pillEl.contains(b.el)).filter(b=>Math.min(pr.b,b.rect.b)-Math.max(pr.y,b.rect.y)>2).map(b=>b.k);
  const stats={today:vis(document.querySelector('#topbar [data-today]')),regs:vis(document.querySelector('#topbar [data-regs-stat]')),staff:vis(document.querySelector('#topbar [data-staffn]')),jump:vis(document.querySelector('#topbar [data-regs-jump]'))};
  const q=(sel)=>{const e=dash.querySelector(sel);return e?e.textContent.trim():null;};
  const active=document.activeElement;
  const dashButtons=[...dash.querySelectorAll('button')].map(b=>{const tag=b.dataset.prefs!==undefined?'prefs':b.dataset.audio!==undefined?'audio':b.dataset.more!==undefined?'more':b.dataset.dataClose!==undefined?'close':'?'; return {tag,text:(b.innerText||'').trim(),aria:b.getAttribute('aria-label')||'',rect:R(b),vis:vis(b),hit:hit(b)};});
  const rows=[...dash.querySelectorAll('.drow')].map(r=>({text:(r.innerText||'').trim().replace(/\s+/g,' '),vis:vis(r),rect:R(r)}));
  const data={today:q('[data-data-today]'),cap:q('[data-data-cap]'),regs:q('[data-data-regs]'),likes:q('[data-data-likes]'),staff:q('[data-data-staffn]'),frenzy:q('[data-data-frenzy]')};
  const src={today:(document.querySelector('[data-today]').textContent||'').trim(),cap:(document.querySelector('[data-cap]').textContent||'').trim(),regs:(document.querySelector('[data-regs]').textContent||'').trim(),likes:(document.querySelector('[data-likes]').textContent||'').trim(),staffn:(document.querySelector('[data-staffn]').textContent||'').trim()};
  const s=window.__laoyou&&window.__laoyou.state;
  const state=s?{today:String(s.todayCustomers),cap:'/'+s.capacity,likes:String(s.collection.likes.length),staff:String(s.staff.roster.length),frenzy:Math.round(s.frenzy.gauge)+'%'}:null;
  const need=[['textEls',textEls],['textNodes',textNodes],['clicks',clickables]];
  return {
    vp:[innerWidth,innerHeight],scale:+sc.toFixed(4),topbar:{rect:tr,sh:top.scrollHeight,ch:top.clientHeight,maxH:+Math.max(tr.h,top.scrollHeight*sc).toFixed(1)},
    stats,pill:{rect:pr,visible:vis(pill),hit:hit(pill),inTopbar:top.contains(pill),otherInRow,text:(pill.innerText||'').trim().replace(/\n/g,'\\n')},
    db:{rect:R(db),visible:vis(db),hit:hit(db),inTopbar:top.contains(db),text:(db.innerText||'').trim(),label:db.getAttribute('aria-label')||'',expanded:db.getAttribute('aria-expanded'),controls:db.getAttribute('aria-controls')},
    dash:{hidden:dash.hidden,visible:vis(dash),rect:R(dash),role:dash.getAttribute('role')||'',labelledby:dash.getAttribute('aria-labelledby')||'',rows,vals:data,src,state,buttons:dashButtons,activeIn:dash.contains(active),active:(active&&(active.id||active.tagName+':'+(active.innerText||'').trim().slice(0,12)))||''},
    counts:{textEls:textEls.length,textNodes:textNodes.length,clicks:clickables.length,textNames:textEls,clickNames:clickables.map(b=>b.k)},
    overlaps,allowed:allowed.length,clickables:clickables.length,noOverflowX:document.documentElement.scrollWidth<=innerWidth+1,docW:document.documentElement.scrollWidth,innerW:innerWidth,
    desk:(()=>{const o={};for(const sel of allow.deskSel){const e=document.querySelector(sel);if(!e){o[sel]=null;continue;}const s=cs(e),r=R(e);o[sel]={r:[r.x,r.y,r.w,r.h],display:s.display};}return o;})(),
  };
}
"""

FOCUS = r"""
() => { const d=document.querySelector('#datahud'), a=document.activeElement, b=document.querySelector('[data-hud-data]'); return {hidden:d.hidden,expanded:b.getAttribute('aria-expanded'),label:b.getAttribute('aria-label'),activeTag:a&&a.tagName,activeText:a?(a.innerText||'').trim().slice(0,12):'',activeIsData:a===b,activeIn:d.contains(a),openPanels:[...document.querySelectorAll('.modal:not([hidden])')].length}; }
"""

TOPSTATE = r"""
() => { const tw=document.querySelector('#toasts'); const fr=t=>{const r=t.getBoundingClientRect(),s=getComputedStyle(t);return s.display!=='none'&&s.visibility!=='hidden'&&+s.opacity>0.05&&t.getClientRects().length>0&&r.width>0&&r.height>0;}; const nodes=tw?[...tw.querySelectorAll('.toast')]:[]; return {count:nodes.length,visibleCount:nodes.filter(fr).length,texts:nodes.map(n=>(n.textContent||'').trim()),visibleTexts:nodes.filter(fr).map(n=>(n.textContent||'').trim()),display:tw?getComputedStyle(tw).display:null,modal:!!document.querySelector('.modal:not([hidden])')}; }
"""


def load_allow():
    try:
        rules = json.loads((GAME / "data/evidence/mb74-2026-12-19/overlap-allow.json").read_text(encoding="utf-8"))
    except Exception as e:
        print("WARN mb74 overlap allow:", e, flush=True)
        rules = []
    # MB78′ 单操作卡：四个拍按钮 / 「详情」键嵌在 #cook 内、候餐摘要键嵌在 #right 内，
    # 属同一组件内部的叠放（与 mb74 原有三条同性质），在探针里追加口径，不改 evidence 基线文件。
    extra = [
        {"a": "#cook", "b": "#cook .cstep", "reason": "MB78′ 四个拍按钮嵌在 #cook 单操作卡内"},
        {"a": "#cook", "b": "#cook [data-dish-more]", "reason": "MB78′ 「详情」键嵌在 #cook 单操作卡内"},
        {"a": "#right", "b": "#right [data-right-more]", "reason": "MB78′ 候餐摘要键嵌在 #right 卡内"},
    ]
    base = rules if isinstance(rules, list) else []
    return {"rules": base + extra, "clickSel": CLICK_SEL, "deskSel": DESK_SEL}


def measure(pg, allow):
    return pg.evaluate(MEASURE, allow)


def sample_mobile(browser, w, h, allow):
    tag = "%dx%d" % (w, h)
    out = {"tag": tag, "errors": []}
    ctx, pg = new_ctx(browser, w, h, True)
    try:
        boot(pg)
        if w == 360 and h == 800:
            out["tree"] = probe_tree.check_tree(pg, cwd=str(GAME))
        enter(pg)
        js_click(pg, "[data-guide-skip]")
        pg.wait_for_timeout(500)
        out["prep"] = measure(pg, allow)
        pg.screenshot(path=str(EVID / (tag + "-prep.png")))
        # 设置/音乐/热潮在数据面板里；prep 也可打开、Esc 后回焦入口。
        real_click(pg, "[data-hud-data]")
        pg.wait_for_timeout(380)
        out["dataPrep"] = measure(pg, allow)
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(280)
        out["escPrep"] = pg.evaluate(FOCUS)
        # 未开门主行动行：点中心开张（上面 pill.hit 已证中心命中自身）。
        real_click(pg, "[data-openpill]")
        pg.wait_for_timeout(1900)
        out["open"] = measure(pg, allow)
        pg.screenshot(path=str(EVID / (tag + "-open.png")))
        real_click(pg, "[data-hud-data]")
        pg.wait_for_timeout(380)
        out["dataOpen"] = measure(pg, allow)
        if w == 360 and h == 800:
            pg.screenshot(path=str(EVID / (tag + "-data.png")))
        # 真实加速让时钟/客流走一段；面板值必须继续等于原 render 写出的源值与状态。
        js_click(pg, '[data-speed="16"]')
        pg.wait_for_timeout(2600)
        out["dataAfter"] = measure(pg, allow)
        # × 关闭：真实坐标点按钮中心。
        real_click(pg, "[data-data-close]")
        pg.wait_for_timeout(320)
        out["closedX"] = pg.evaluate(FOCUS)
        # 再开 → Esc 关闭。
        real_click(pg, "[data-hud-data]")
        pg.wait_for_timeout(350)
        out["reopen"] = pg.evaluate(FOCUS)
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(320)
        out["closedEsc"] = pg.evaluate(FOCUS)
        # 再开数据 → 点底栏配方页签：数据面板要让路，配方面板正常出现。
        real_click(pg, "[data-hud-data]")
        pg.wait_for_timeout(320)
        real_click(pg, '[data-tab="recipe"]')
        pg.wait_for_timeout(550)
        out["afterTab"] = pg.evaluate(FOCUS)
    except Exception as e:
        out["error"] = repr(e)
        PAGE_ERRORS.append(tag + " sample " + repr(e))
        traceback.print_exc()
    finally:
        ctx.close()
    return out


def sample_desktop(browser, w, h, allow):
    tag = "%dx%d" % (w, h)
    out = {"tag": tag}
    ctx, pg = new_ctx(browser, w, h, False)
    try:
        boot(pg)
        enter(pg)
        js_click(pg, "[data-guide-skip]")
        pg.wait_for_timeout(500)
        out["prep"] = measure(pg, allow)
        pg.screenshot(path=str(EVID / (tag + "-prep.png")))
        js_click(pg, "[data-openpill]")
        pg.wait_for_timeout(1900)
        out["open"] = measure(pg, allow)
        pg.screenshot(path=str(EVID / (tag + "-open.png")))
    except Exception as e:
        out["error"] = repr(e)
        PAGE_ERRORS.append(tag + " desktop " + repr(e))
        traceback.print_exc()
    finally:
        ctx.close()
    return out


def toast_burst(browser, w, h, mobile, disable_visual_cap=False):
    """真实 UI：店铺页签的套餐开关触发 showToast；弹窗藏起时仍保留未读，
    关掉弹窗后可见只一条；随后接连再点套餐（不再被弹窗挡住），后到必须让旧让位。"""
    tag = "%dx%d" % (w, h)
    out = {"tag": tag, "live": []}
    ctx, pg = new_ctx(browser, w, h, mobile)
    try:
        boot(pg)
        enter(pg)
        js_click(pg, "[data-guide-skip]")
        pg.wait_for_timeout(450)
        if disable_visual_cap:
            # 生产有两道：JS 摘旧 + CSS 只显示最后一条（隐藏期间积压的未读保留 DOM）。
            # 消融要把两道上限都停掉，否则旧节点只是被 CSS 藏起，看不到“多条同时可见”。
            pg.evaluate("() => { const st=document.createElement('style'); st.textContent='#toasts .toast:not(:last-child){display:block!important}'; document.head.appendChild(st); }")
        js_click(pg, '[data-tab="shop"]')
        pg.wait_for_selector('.pane[data-pane="shop"]:not([hidden])', timeout=12000)
        pg.wait_for_timeout(350)
        deal = "( ) => { const b=document.querySelector('.pane[data-pane=\"shop\"] [data-act=\"mealdeal\"]') || document.querySelector('[data-act=\"mealdeal\"]'); if(!b) return false; b.click(); return true; }".replace("( )", "()")
        out["click_first"] = pg.evaluate(deal)
        pg.wait_for_timeout(220)
        out["modal"] = pg.evaluate(TOPSTATE)
        js_click(pg, ".modal:not([hidden]) [data-mclose]")
        pg.wait_for_timeout(330)
        out["live"].append(pg.evaluate(TOPSTATE))
        for _ in range(3):
            out["click_more"] = pg.evaluate(deal)
            pg.wait_for_timeout(180)
            out["live"].append(pg.evaluate(TOPSTATE))
    except Exception as e:
        out["error"] = repr(e)
        PAGE_ERRORS.append(tag + " toast " + repr(e))
        traceback.print_exc()
    finally:
        ctx.close()
    return out


def toast_sequence_ok(res):
    live = res.get("live") or []
    if len(live) != 4:
        return False, "need 4 live samples"
    ok_all = all(x.get("visibleCount") == 1 and x.get("count", 9) <= 3 for x in live)
    texts = [((x.get("visibleTexts") or [""])[0]) for x in live]
    alternates = all(("套餐" in t) for t in texts) and texts[0] != texts[1] and texts[1] != texts[2] and texts[2] != texts[3]
    return ok_all and alternates, "visible=%s dom=%s texts=%s" % ([x.get("visibleCount") for x in live], [x.get("count") for x in live], [t[:18] for t in texts])


def mutate_slim(browser):
    tag = "slim"
    lines = []
    allow = load_allow()
    ctx, pg = new_ctx(browser, 360, 800, True)
    try:
        boot(pg)
        enter(pg)
        js_click(pg, "[data-guide-skip]")
        pg.wait_for_timeout(450)
        pg.evaluate(r"""() => {
          const top=document.querySelector('#topbar');
          top.style.setProperty('height','106px','important'); top.style.setProperty('min-height','106px','important'); top.style.setProperty('overflow','visible','important');
          for (const sel of ['[data-today]','[data-regs-stat]','[data-staffn]','[data-regs-jump]']) {
            let e=document.querySelector('#topbar '+sel); if(!e) continue;
            for(let i=0;i<3 && e && e!==top;i++,e=e.parentElement) if(i===0||getComputedStyle(e).display==='none') e.style.setProperty('display','flex','important');
          }
          const pill=document.querySelector('[data-openpill]'); pill.style.setProperty('width','140px','important'); pill.style.setProperty('height','44px','important'); pill.style.setProperty('min-height','44px','important');
        }""")
        pg.wait_for_timeout(220)
        m = measure(pg, allow)
        a_red = not (m["topbar"]["maxH"] <= 60)
        b_red = any(m["stats"].values())
        p = m["pill"]
        c_red = not (p["visible"] and p["hit"] and p["rect"]["h"] >= 52 and p["rect"]["w"] >= 300 and not p["otherInRow"])
        if a_red:
            lines.append("FAIL a_topbar_h · 消融红样成立（红，符合预期） · slim topbar maxH=%s > 60" % m["topbar"]["maxH"])
        if b_red:
            lines.append("FAIL b_stats_tucked · 消融红样成立（红，符合预期） · slim stats=%s" % m["stats"])
        if c_red:
            lines.append("FAIL c_openpill_row · 消融红样成立（红，符合预期） · slim pill rect=%s otherInRow=%s" % (p["rect"], p["otherInRow"]))
        red = a_red and b_red and c_red
        if not red:
            lines.append("NOT-RED slim expected a/b/c all red; got a=%s b=%s c=%s" % (a_red, b_red, c_red))
    except Exception as e:
        red = False
        lines.append("ERROR slim mutation: " + repr(e))
        traceback.print_exc()
    finally:
        ctx.close()
    path = EVID / "mb77-mutate-slim.txt"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    for ln in lines:
        print(ln, flush=True)
    return red


def mutate_toast(browser, url):
    """真正去掉 hud.ts 的可见上限块：备份原字节 → 改成无条件不摘旧 → 跑同一支 toast_burst → 原字节还回。"""
    tag = "toast"
    src = GAME / "src" / "ui" / "hud.ts"
    raw = src.read_bytes()
    lines = []
    red = False
    try:
        lf = raw.decode("utf-8").replace("\r\n", "\n")
        old = ("    if (toastWrapShown()) {\n"
               "      for (const old of liveToasts) old.node.remove();\n"
               "      while (toastWrap.firstElementChild) toastWrap.firstElementChild.remove();\n"
               "    }\n")
        if old not in lf:
            raise RuntimeError("hud.ts MB77 visible-toast block not found verbatim")
        src.write_bytes(lf.replace(old, "    /* MB77 probe mutate toast: removal block disabled */\n", 1).encode("utf-8"))
        print("MUTATE toast: patched hud.ts, wait Vite reload", flush=True)
        time.sleep(2.2)
        # URL may point to preview; mutation needs the dev server passed by --url.
        global URL
        saved, URL = URL, url
        try:
            for w, h, mob in [(360, 800, True), (1440, 900, False)]:
                res = toast_burst(browser, w, h, mob, disable_visual_cap=True)
                seq_ok, detail = toast_sequence_ok(res)
                red_here = (not seq_ok) and any(x.get("visibleCount", 0) > 1 for x in (res.get("live") or []))
                if red_here:
                    lines.append("FAIL f_toast_one · 消融红样成立（红，符合预期） · toast %dx%d %s" % (w, h, detail))
                elif res.get("error"):
                    lines.append("ERROR toast mutation %dx%d %s" % (w, h, res.get("error")))
                else:
                    lines.append("NOT-RED toast %dx%d limit disabled but visible stayed <=1: %s" % (w, h, detail))
                red = red or red_here
        finally:
            URL = saved
    except Exception as e:
        lines.append("ERROR toast mutation: " + repr(e))
        traceback.print_exc()
    finally:
        src.write_bytes(raw)
        print("RESTORED hud.ts bytes = %s" % (src.read_bytes() == raw), flush=True)
        time.sleep(1.5)
    path = EVID / "mb77-mutate-toast.txt"
    path.write_text("\n".join(lines or ["NOT-RED toast mutation produced no red line"]) + "\n", encoding="utf-8")
    for ln in lines:
        print(ln, flush=True)
    return red


def compare_desktop(sample):
    tag = sample["tag"]
    common = DESKTOP_COMMON[tag]
    worst = 0.0
    bad = []
    for state in ("prep", "open"):
        m = sample.get(state)
        if not m:
            bad.append(state + ":missing")
            continue
        if not m.get("noOverflowX"):
            bad.append(state + ":overflowX")
        exp = dict(common)
        exp.update(DESKTOP_STATE[tag][state])
        for sel, want in exp.items():
            got = (m.get("desk") or {}).get(sel)
            if not got:
                bad.append(state + ":" + sel + ":missing")
                continue
            diff = max(abs(got["r"][i] - want[i]) for i in range(4))
            worst = max(worst, diff)
            if diff > 2.05:
                bad.append(state + ":" + sel + ":diff=%.1f got=%s want=%s" % (diff, got["r"], want))
        # 新结构必须不在桌面出现；datahud 仍 hidden。
        if m["db"].get("visible"):
            bad.append(state + ":databtn-visible")
        if m["dash"].get("visible") or not m["dash"].get("hidden", True):
            bad.append(state + ":datahud-visible")
    return (not bad), ("max_rect_diff=%.2f bad=%s" % (worst, bad[:5]))


def main():
    global URL
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--mutate", choices=["slim", "toast"], default=None)
    args = ap.parse_args()
    URL = args.url
    probe_watchdog.arm("mb77")
    EVID.mkdir(parents=True, exist_ok=True)
    allow = load_allow()
    if args.mutate:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                red = mutate_slim(browser) if args.mutate == "slim" else mutate_toast(browser, args.url)
            finally:
                browser.close()
        ALL["mutation"] = {"kind": args.mutate, "red": red, "url": args.url}
        (EVID / "mb77-probe-mutate.json").write_text(json.dumps(ALL, ensure_ascii=False, indent=1), encoding="utf-8")
        return 1 if red else 0

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            for w, h in MOBILE:
                s = sample_mobile(browser, w, h, allow)
                ALL[s["tag"]] = s
                print("MOBILE %s done error=%s" % (s["tag"], s.get("error")), flush=True)
            for w, h in DESKTOP:
                s = sample_desktop(browser, w, h, allow)
                ALL[s["tag"]] = s
                print("DESKTOP %s done error=%s" % (s["tag"], s.get("error")), flush=True)
            ALL["toast_mobile"] = toast_burst(browser, 360, 800, True)
            ALL["toast_desktop"] = toast_burst(browser, 1440, 900, False)
        finally:
            browser.close()

    mob = [ALL["%dx%d" % wh] for wh in MOBILE]
    # a 顶栏高度：rect 与 scrollHeight×stage scale 取最大，≤60（三手机档 prep/open）。
    a_bad = []
    for s in mob:
        for state in ("prep", "open"):
            m = s.get(state) or {}
            hgt = (m.get("topbar") or {}).get("maxH")
            if hgt is None or hgt > 60:
                a_bad.append("%s/%s=%s" % (s["tag"], state, hgt))
    top_vals = ["%s:%s/%s" % (s["tag"], (s.get("prep", {}).get("topbar", {}).get("maxH")), (s.get("open", {}).get("topbar", {}).get("maxH"))) for s in mob]
    ck("a_topbar_h", not a_bad, "prep/open=%s bad=%s" % (top_vals, a_bad))

    # b 统计收进数据面板：手机 prep/open 四个旧入口/数据节点全部不可见。
    b_bad = []
    for s in mob:
        for state in ("prep", "open"):
            st = (s.get(state) or {}).get("stats") or {}
            if any(st.get(k) for k in ("today", "regs", "staff", "jump")):
                b_bad.append("%s/%s=%s" % (s["tag"], state, st))
    ck("b_stats_tucked", not b_bad, "mobile prep/open stats flags all false; bad=%s" % b_bad)

    # c prep 开放营业独占一行：≥52 高、≥300 宽（≥83% 视口），中心命中自身，同 y 带无别的可点控件。
    c_bad = []
    c_vals = []
    for s in mob:
        p = (s.get("prep") or {}).get("pill") or {}
        r = p.get("rect") or {}
        vw = (s.get("prep") or {}).get("vp", [0, 0])[0]
        ok = (p.get("visible") and p.get("hit") and r.get("h", 0) >= 52 and r.get("w", 0) >= 300 and r.get("w", 0) >= vw * 0.83 and not p.get("otherInRow") and not p.get("inTopbar") and "开门营业" in p.get("text", ""))
        c_vals.append("%s:%sx%s inTop=%s row=%s" % (s["tag"], r.get("w"), r.get("h"), p.get("inTopbar"), p.get("otherInRow")))
        if not ok:
            c_bad.append(s["tag"] + " " + str(p))
    ck("c_openpill_row", not c_bad, "; ".join(c_vals) + (" bad=" + str(c_bad) if c_bad else ""))

    # d open 绿胶囊：同一 [data-openpill] 在顶栏内、可见、中心命中、≥44×44、含营业中、顶栏仍≤60。
    d_bad = []
    d_vals = []
    for s in mob:
        m = s.get("open") or {}
        p = m.get("pill") or {}
        r = p.get("rect") or {}
        tb = m.get("topbar", {}).get("rect") or {}
        inside = r.get("x", -9) >= tb.get("x", 0) - 0.5 and r.get("y", -9) >= tb.get("y", 0) - 0.5 and r.get("r", 9999) <= tb.get("r", 0) + 0.5 and r.get("b", 9999) <= tb.get("b", 0) + 0.5
        ok = p.get("visible") and p.get("hit") and p.get("inTopbar") and inside and r.get("w", 0) >= 44 and r.get("h", 0) >= 44 and "营业中" in p.get("text", "") and m.get("topbar", {}).get("maxH", 99) <= 60
        d_vals.append("%s:%sx%s at%s,%s top=%s text=%s" % (s["tag"], r.get("w"), r.get("h"), r.get("x"), r.get("y"), m.get("topbar", {}).get("maxH"), p.get("text")))
        if not ok:
            d_bad.append(s["tag"] + " " + str(p))
    ck("d_openpill_pill", not d_bad, "; ".join(d_vals) + (" bad=" + str(d_bad) if d_bad else ""))

    # e 数据面板：prep 入口可开；open 点开五行/真实值/状态/三按钮 44 命中/×/Esc/页签让路。
    e_bad = []
    e_vals = []
    for s in mob:
        tag = s["tag"]
        for pre_key in ("dataPrep", "dataOpen", "dataAfter"):
            m = s.get(pre_key) or {}
            db = m.get("db") or {}
            da = m.get("dash") or {}
            vals = da.get("vals") or {}
            src = da.get("src") or {}
            state = da.get("state") or {}
            rows = da.get("rows") or []
            labels = [r.get("text", "") for r in rows]
            r_ok = len(rows) == 5 and all(r.get("vis") for r in rows) and all(("".join(r.get("text", "").split()).find(lbl) == 0) for r, lbl in zip(rows, ["今日客流", "常客", "喜好", "员工", "热卖槽"])) if len(rows) == 5 else False
            fmt_ok = bool(vals.get("today", "").isdigit() and vals.get("cap", "").startswith("/") and vals.get("cap", "/")[1:].isdigit() and "/" in vals.get("likes", "") and vals.get("staff", "").isdigit() and vals.get("frenzy", "").endswith("%"))
            match_src = (vals.get("today") == src.get("today") and vals.get("cap") == src.get("cap") and vals.get("regs") == src.get("regs") and vals.get("likes") == src.get("likes") and vals.get("staff") == src.get("staffn"))
            likes_ok = bool(state) and str(vals.get("likes", "")).split("/")[0] == state.get("likes")
            match_state = bool(state) and (vals.get("today") == state.get("today") and vals.get("cap") == state.get("cap") and likes_ok and vals.get("staff") == state.get("staff") and vals.get("frenzy") == state.get("frenzy"))
            if not (db.get("visible") and db.get("hit") and db.get("inTopbar") and (db.get("rect") or {}).get("w", 0) >= 43.5 and (db.get("rect") or {}).get("h", 0) >= 43.5):
                e_bad.append(tag + "/" + pre_key + ":databtn")
            if not (da.get("visible") and not da.get("hidden") and da.get("role") == "dialog" and da.get("labelledby") == "datahudtitle"):
                e_bad.append(tag + "/" + pre_key + ":dialog")
            if not (r_ok and fmt_ok and match_src):
                e_bad.append(tag + "/" + pre_key + ":rows/vals rows=%s vals=%s src=%s" % (labels, vals, src))
            if state and not match_state:
                # regs 来自 collection 全量派生、原节点仅当前筛选；不把不可直接读的 regs 纳入 state 比；其余四项必等。
                # state likes 的文本只比 /72 形式的分子；若 state 与 DOM 同值即证面板紧跟状态。
                if not (vals.get("today") == state.get("today") and vals.get("cap") == state.get("cap") and likes_ok and vals.get("staff") == state.get("staff") and vals.get("frenzy") == state.get("frenzy")):
                    e_bad.append(tag + "/" + pre_key + ":state mismatch vals=%s state=%s" % (vals, state))
            if pre_key == "dataOpen":
                buttons = {b.get("tag"): b for b in da.get("buttons") or []}
                for key in ("close", "prefs", "audio", "more"):
                    b = buttons.get(key)
                    if not b or not b.get("vis") or not b.get("hit") or b.get("rect", {}).get("w", 0) < 43.5 or b.get("rect", {}).get("h", 0) < 43.5:
                        e_bad.append(tag + ":" + key + " button not 44/hit")
                if not da.get("activeIn"):
                    e_bad.append(tag + ":active not inside panel")
                e_vals.append("%s vals=%s/%s/%s/%s/%s state=%s active=%s" % (tag, vals.get("today"), vals.get("cap"), vals.get("likes"), vals.get("frenzy"), vals.get("staff"), state, da.get("active")))
        closedX = s.get("closedX") or {}
        closedEsc = s.get("closedEsc") or {}
        if not (closedX.get("hidden") and closedX.get("activeIsData") and closedX.get("expanded") == "false"):
            e_bad.append(tag + ":closeX " + str(closedX))
        if not (closedEsc.get("hidden") and closedEsc.get("activeIsData") and closedEsc.get("expanded") == "false"):
            e_bad.append(tag + ":closeEsc " + str(closedEsc))
        if not (s.get("escPrep") or {}).get("hidden"):
            e_bad.append(tag + ":escPrep")
        if not (s.get("reopen") or {}).get("activeIn"):
            e_bad.append(tag + ":reopen active not inside")
        at = s.get("afterTab") or {}
        if not (at.get("hidden") and at.get("openPanels", 0) >= 1 and at.get("expanded") == "false"):
            e_bad.append(tag + ":tab-conflict " + str(at))
        before_vals = ((s.get("dataPrep") or {}).get("dash") or {}).get("vals") or {}
        after_vals = ((s.get("dataAfter") or {}).get("dash") or {}).get("vals") or {}
        if after_vals.get("today") == before_vals.get("today") and after_vals.get("frenzy") == before_vals.get("frenzy") and after_vals.get("regs") == before_vals.get("regs"):
            e_bad.append(tag + ":data values did not change after real time advance")
    ck("e_data_sheet", not e_bad, "five rows/source+state binding/buttons/closeX/Esc/tab all; " + "; ".join(e_vals) + (" bad=" + str(e_bad[:8]) if e_bad else ""))

    # f toast：真实套餐开关四连点；可见时旧让位，DOM 最多 3（隐藏未读保原语义），实际可见恒 1。
    f_bad = []
    f_vals = []
    for key in ("toast_mobile", "toast_desktop"):
        res = ALL.get(key) or {}
        ok, detail = toast_sequence_ok(res)
        f_vals.append(key + ":" + detail)
        if not ok or res.get("error"):
            f_bad.append(key + ":" + detail + " err=" + str(res.get("error")))
    ck("f_toast_one", not f_bad, "; ".join(f_vals) + (" bad=" + str(f_bad) if f_bad else ""))

    # g 计数（批 MB78′ 改口径，旧→新）：
    #   MB77 旧口径：textEls<=48、clicks<=18（含瞬态 toast、把 7 页签+可见 chips 全算进去）。
    #   MB78 新口径：① 瞬态 toast（#toasts）不计入常驻文字节点；② 文字节点 textEls<=34；
    #   ③ 可点控件拆两行报：核心控件（去掉 [data-top] 浇头 chips 与 [data-tab] 底栏页签）<=12、
    #   全量 clicks<=24（7 页签 + 可见 5–8 枚 chips 是 MB77 底栏/横滑浇头的结构下限，设计稿同构）。
    g_bad = []
    g_vals = []
    for s in mob:
        c = (s.get("prep") or {}).get("counts") or {}
        names = c.get("clickNames") or []
        core = [n for n in names if "[data-top=" not in n and "[data-tab=" not in n]
        g_vals.append("%s textEls=%s textNodes=%s clicks=%s core=%s" % (s["tag"], c.get("textEls"), c.get("textNodes"), c.get("clicks"), len(core)))
        if not (c.get("textEls", 999) <= 34 and len(core) <= 12 and c.get("clicks", 999) <= 24):
            g_bad.append(s["tag"] + " " + str(c.get("textEls")) + "/" + str(len(core)) + "/" + str(c.get("clicks")))
    ck("g_counts", not g_bad, "before 360x800=63/20 → MB77 textEls=46 textNodes=48 clicks=18 → MB78(after) %s; bound textEls<=34 core<=12 all<=24 bad=%s" % ("; ".join(g_vals), g_bad))

    # h 无白名单外 >2×2 可点控件/卡片重叠 + 无横向溢出（三手机档 prep/open）。
    h_bad = []
    h_vals = []
    for s in mob:
        for state in ("prep", "open"):
            m = s.get(state) or {}
            h_vals.append("%s/%s ov=%d allow=%s noX=%s" % (s["tag"], state, len(m.get("overlaps") or []), m.get("allowed"), m.get("noOverflowX")))
            if (m.get("overlaps") or []) or not m.get("noOverflowX"):
                h_bad.append("%s/%s %s" % (s["tag"], state, (m.get("overlaps") or [])[:3]))
    ck("h_no_overlap", not h_bad, "; ".join(h_vals) + (" bad=" + str(h_bad) if h_bad else ""))

    # i 桌面/平板与 main 基线逐项 rect 差 ≤2.05px；新入口隐藏；无横向溢出（prep/open）。
    i_bad = []
    i_vals = []
    for tag in ("1440x900", "768x1024"):
        ok, detail = compare_desktop(ALL.get(tag) or {"tag": tag})
        i_vals.append(tag + ":" + detail)
        if not ok or (ALL.get(tag) or {}).get("error"):
            i_bad.append(tag + ":" + detail)
    ck("i_desktop_same", not i_bad, "; ".join(i_vals) + (" bad=" + str(i_bad) if i_bad else ""))

    # j 新入口/面板 aria 与焦点：label/controls/expanded/role/labelledby/可见文字；开面板焦点在内；Esc 回入口。
    j_bad = []
    for s in mob:
        for key in ("dataPrep", "dataOpen", "dataAfter"):
            m = s.get(key) or {}
            db, da = m.get("db") or {}, m.get("dash") or {}
            if not (db.get("label") and db.get("controls") == "datahud" and db.get("expanded") == "true" and "数据" in db.get("text", "")):
                j_bad.append(s["tag"] + "/" + key + ":databtn aria")
            if not (da.get("activeIn") and da.get("role") == "dialog" and da.get("labelledby") == "datahudtitle"):
                j_bad.append(s["tag"] + "/" + key + ":dialog aria/focus")
            for b in da.get("buttons") or []:
                if key == "dataOpen" and not (b.get("aria") or b.get("text") or "").strip():
                    j_bad.append(s["tag"] + ":" + str(b.get("tag")) + ":no accessible name")
        for key in ("closedX", "closedEsc"):
            f = s.get(key) or {}
            if not (f.get("activeIsData") and f.get("expanded") == "false" and f.get("label")):
                j_bad.append(s["tag"] + "/" + key + ":focus/label " + str(f))
    ck("j_focus_aria", not j_bad, "data btn aria-label/controls/expanded + dialog role/labelledby + visible names + focus inside + close returns to data btn; bad=%s" % j_bad[:6])

    # z 树与范围。
    _tree = mob[0].get("tree")
    if isinstance(_tree, (list, tuple)) and len(_tree) >= 2:
        tree_ok, tree_why = _tree[0], _tree[1]
    else:
        tree_ok, tree_why = False, str(_tree)
    ck("z_tree_assert", bool(tree_ok), str(tree_why))
    try:
        changed = subprocess.check_output(["git", "-C", str(GAME), "diff", "--name-only", "main", "--", "game/src/sim"], text=True).strip().splitlines()
    except Exception as e:
        changed = ["ERR " + repr(e)]
    ck("s_sim_untouched", not [x for x in changed if x.strip()], "sim changed=%s" % changed)
    ck("h_no_pageerror", not PAGE_ERRORS, "page errors=%s" % PAGE_ERRORS[:5])

    summary = {"pass": sum(1 for r in ROWS if r["ok"]), "total": len(ROWS), "url": URL, "rows": ROWS}
    (EVID / "mb77-probe.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    (EVID / "mb77-measure.json").write_text(json.dumps(ALL, ensure_ascii=False, indent=1), encoding="utf-8")
    print("SUMMARY %d/%d" % (summary["pass"], summary["total"]), flush=True)
    return 0 if all(r["ok"] for r in ROWS) else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as _e:
        traceback.print_exc()
        sys.exit(1)
