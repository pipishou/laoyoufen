# -*- coding: utf-8 -*-
"""MB104′ 探针：P1434 深层子页 V5 收口（对比 / 锁态 / 分隔线 / 硬影 / 溢出）。

判据（每条一行 PASS/FAIL，脚本末尾 RESULT 汇总；exit 0 = 全过，1 = 有 FAIL）：
  A  desk_<tab>_no_overflow     1440×900：documentElement.scrollWidth ≤ vw+1，modalbody / 可见 pane 的
                                 scrollWidth ≤ clientWidth+1（7 个 pane 逐个量）
  B  desk_<tab>_contrast        每个 pane 里「带直接文本的可见元素」有效对比度 ≥ 4.5（含祖先/自身
                                 opacity 累积 + 背景色逐层混合；WCAG 相对亮度公式）
  C  desk_<tab>_lock_opacity    锁态/未达成/禁用态父级 opacity 全部为 1（.tcard:not(.on) / .mcell.lock /
                                 .lrow.locked / .ptree .pc.blk / .ncard.locked|bcard|mcard / .nbody /
                                 .mpage[data-read="1"]>summary / 各 pane 的 :disabled 按钮）
  D  desk_<tab>_solid_lines     关键分隔线（.lrow / .empty2 / .nrow2 / .nrow2.locked / .mpage）可见
                                 dotted/dashed 数 = 0，且每条都有 inset 1px 硬线 box-shadow
  E  desk_<tab>_hard_shadow     pane 内所有 box-shadow 的 blur 半径 = 0，且无旧沙影 rgb(217,199,160)；
                                 #topbar / #bottombar 的阴影 blur = 0
  F  land_<tab>_no_overflow     844×390（is_mobile，phone-dock）：modalbody / pane 无横向溢出（7 个 pane）
  G  port_<tab>_no_overflow     390×844（is_mobile）：同上（7 个 pane）

观察项（不算判据，进日志）：残留虚线(非关键选择器)清单、pane 内 rgba 阴影数、比赛关闭提示的有效 opacity。

用法：
    python -X utf8 tools/gate/mb104_deep_probe.py --url http://localhost:4268/
    python -X utf8 tools/gate/mb104_deep_probe.py --url http://localhost:4268/ --out runs/W0-mb104/deep-probe.log
    python -X utf8 tools/gate/mb104_deep_probe.py --save-json runs/W0-mb104/deep-probe.json
"""
from __future__ import annotations

import argparse
import json
import sys
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

try:
    import probe_watchdog
    probe_watchdog.arm("mb104_deep")
except Exception:  # noqa: BLE001 - 探针独立可跑
    probe_watchdog = None

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_URL = "http://localhost:4268/"
DEFAULT_LOG = ROOT / "runs" / "W0-mb104" / "deep-probe.log"

TABS = ["recipe", "staff", "shop", "perk", "contest", "collection", "ledger"]

LOCK_SELS = {
    "recipe": [".ncard.locked", ".ncard.bcard", ".ncard.mcard", ".nline", ".lbtns button:disabled",
               ".macts .mact:disabled", ".dacts .dbtn:disabled", ".flavlist .flav i"],
    "staff": [".lbtns button:disabled"],
    "shop": [".lrow.locked", ".ptree .pc.blk", ".lbtns button:disabled", ".sechd .tag2.soft"],
    "perk": [".ptree .pc.blk"],
    "contest": [".widebtn:disabled", ".lbtns button:disabled"],
    "collection": [".tcard:not(.on)", ".mmap .mcell.lock", ".nbody", '.mpage[data-read="1"] > summary'],
    "ledger": [],
}


def enter_classic(pg, base, seed=11, open_shop=True):
    pg.goto(f"{base.rstrip('/')}/?mode=classic&seed={seed}", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(650)
    if open_shop:
        b = pg.locator("[data-openpill]")
        if b.count() and not b.is_disabled():
            b.click()
            pg.wait_for_timeout(850)
        s = pg.locator("[data-guide-skip]")
        if s.count():
            s.first.click()
            pg.wait_for_timeout(250)


def open_modal_recipe(pg):
    """按指针类型选入口：竖屏 #bottombar；横屏 #phone-dock 先展开再点。"""
    if pg.locator("#phone-dock").count():
        if pg.evaluate("() => document.body.classList.contains('dock-collapsed')"):
            pg.locator("#phone-dock [data-dock-toggle]").click()
            pg.wait_for_timeout(250)
        pg.locator('#phone-dock [data-tab="recipe"]').click()
    else:
        pg.locator('#bottombar [data-tab="recipe"]').click()
    pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=10000)
    pg.wait_for_timeout(400)


def open_tab(pg, tab, first="recipe"):
    if pg.locator(f'#hud .modal:not([hidden]) .modalhd [data-tab2="{tab}"]').count() == 0:
        open_modal_recipe(pg)
    sel = f'#hud .modal:not([hidden]) .modalhd [data-tab2="{tab}"]'
    try:
        pg.locator(sel).first.click(timeout=4000)
    except Exception:  # noqa: BLE001 - 移动端缩放后可能不可点，退回 DOM click
        pg.evaluate("(t)=>{const b=document.querySelector('.modalhd [data-tab2=\"'+t+'\"]'); if(b) b.click();}", tab)
    pg.wait_for_timeout(420)


TEXT_JS = r"""() => {
  const vis = (e) => { if(!e) return false; const r=e.getBoundingClientRect(), c=getComputedStyle(e);
    return r.width>0 && r.height>0 && c.display!=='none' && c.visibility!=='hidden'; };
  const parse = (s) => {
    let m = s.match(/rgba?\(([^)]+)\)/);
    if (m) { const p = m[1].split(/[,\s\/]+/).filter(x=>x.length).map(x=>parseFloat(x));
      return {r:p[0], g:p[1], b:p[2], a: p.length>3 ? p[3] : 1}; }
    m = s.match(/color\(srgb\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)(?:\s*\/\s*([\d.]+))?\)/);
    if (m) { return {r:m[1]*255, g:m[2]*255, b:m[3]*255, a: m[4] !== undefined ? parseFloat(m[4]) : 1}; }
    return null;
  };
  const blend = (fg, bg) => ({r: fg.r*fg.a + bg.r*(1-fg.a), g: fg.g*fg.a + bg.g*(1-fg.a), b: fg.b*fg.a + bg.b*(1-fg.a), a:1});
  const lum = (c) => { const f=(v)=>{v/=255; return v<=0.04045 ? v/12.92 : Math.pow((v+0.055)/1.055, 2.4);};
    return 0.2126*f(c.r)+0.7152*f(c.g)+0.0722*f(c.b); };
  const contrast = (a,b) => { const la=lum(a), lb=lum(b); return +(((Math.max(la,lb)+0.05)/(Math.min(la,lb)+0.05)).toFixed(2)); };
  const effBg = (e) => { let n=e; let acc=null; while(n && n.nodeType===1){ const p=parse(getComputedStyle(n).backgroundColor);
      if(p && p.a>0){ acc = acc ? blend(acc, p) : p; if(acc.a>=0.999) break; } n=n.parentElement; }
    return acc || {r:255,g:255,b:255,a:1}; };
  const pane = Array.from(document.querySelectorAll('#hud .modal .pane')).find(vis);
  if (!pane) return {pane:null, n:0, min:null, low:[]};
  const accOpacity = (e) => { let a=1, n=e; while(n && n!==pane){ const c=getComputedStyle(n); const o=parseFloat(c.opacity); if(!isNaN(o)) a*=o; n=n.parentElement; } return a; };
  const path = (e) => { const p=[]; let n=e; while(n && n!==pane){ let s=n.tagName.toLowerCase(); if(n.id) s+='#'+n.id; const cls=(n.className||'').toString().trim(); if(cls) s+='.'+cls.split(/\s+/).slice(0,3).join('.'); p.unshift(s); n=n.parentElement; } return p.slice(-3).join(' > '); };
  const out = [];
  for (const e of Array.from(pane.querySelectorAll('*'))) {
    if (!vis(e)) continue;
    let direct = '';
    for (const ch of e.childNodes) if (ch.nodeType === 3) direct += ch.textContent;
    direct = direct.replace(/\s+/g, ' ').trim();
    if (!direct) continue;
    const c = getComputedStyle(e);
    const bg = effBg(e);
    const fg = parse(c.color);
    if (!fg) continue;
    const ao = accOpacity(e);
    const effFg = blend({r:fg.r, g:fg.g, b:fg.b, a: fg.a * ao}, bg);
    out.push({sel: path(e), text: direct.slice(0, 24), color: c.color,
      bg: `rgb(${Math.round(bg.r)},${Math.round(bg.g)},${Math.round(bg.b)})`, op: +ao.toFixed(2), contrast: contrast(effFg, bg)});
  }
  out.sort((a,b)=> a.contrast - b.contrast);
  return {pane: pane.dataset.pane, n: out.length, min: out.length ? out[0].contrast : null, low: out.filter(x=>x.contrast<4.5).slice(0, 12)};
}"""

LOCKS_JS = r"""(sels) => {
  const vis = (e) => { if(!e) return false; const r=e.getBoundingClientRect(), c=getComputedStyle(e);
    return r.width>0 && r.height>0 && c.display!=='none' && c.visibility!=='hidden'; };
  const pane = Array.from(document.querySelectorAll('#hud .modal .pane')).find(vis);
  const out = {};
  if (!pane) return out;
  for (const s of sels) {
    const els = Array.from(pane.querySelectorAll(s)).filter(vis);
    if (!els.length) { out[s] = {n: 0}; continue; }
    const ops = els.map(e => parseFloat(getComputedStyle(e).opacity));
    out[s] = {n: els.length, minOp: +Math.min(...ops).toFixed(2), maxOp: +Math.max(...ops).toFixed(2),
      text: (els[0].innerText || '').replace(/\s+/g, ' ').trim().slice(0, 16)};
  }
  return out;
}"""

DECOR_JS = r"""() => {
  const vis = (e) => { if(!e) return false; const r=e.getBoundingClientRect(), c=getComputedStyle(e);
    return r.width>0 && r.height>0 && c.display!=='none' && c.visibility!=='hidden'; };
  const alpha = (s) => { const m = s.match(/rgba?\(([^)]+)\)/); if(!m) return 0; const p = m[1].split(/[,\s\/]+/).filter(x=>x.length).map(x=>parseFloat(x)); return p.length>3 ? p[3] : 1; };
  const isDashed = (st) => st === 'dotted' || st === 'dashed';
  const visibleDashed = (e) => { const c = getComputedStyle(e);
    for (const s of ['Top','Right','Bottom','Left']) { if (isDashed(c['border'+s+'Style']) && alpha(c['border'+s+'Color']) > 0.01) return true; }
    return false; };
  const pane = Array.from(document.querySelectorAll('#hud .modal .pane')).find(vis);
  const res = {pane: pane?.dataset.pane || null, lines: {}, exceptions: {}, shadows: {}};
  if (!pane) return res;
  const keySels = ['.lrow', '.empty2', '.nrow2', '.nrow2.locked', '.mpage'];
  for (const s of keySels) {
    const els = Array.from(pane.querySelectorAll(s)).filter(vis);
    if (!els.length) { res.lines[s] = {n: 0}; continue; }
    const bad = els.filter(visibleDashed).length;
    const hair = els.filter(e => { const c = getComputedStyle(e); return c.boxShadow.includes('inset') && c.boxShadow.includes('rgb(201, 162, 107)'); }).length;
    res.lines[s] = {n: els.length, bad, hair};
  }
  const ex = {};
  for (const e of Array.from(pane.querySelectorAll('*')).filter(vis)) {
    if (!visibleDashed(e)) continue;
    const k = ((e.className || '').toString().trim().split(/\s+/).slice(0, 2).join('.') || e.tagName).slice(0, 30);
    ex[k] = (ex[k] || 0) + 1;
  }
  res.exceptions = ex;
  const blurBad = [];
  let total = 0, sand = 0, rgba = 0;
  for (const e of Array.from(pane.querySelectorAll('*')).filter(vis)) {
    const sh = getComputedStyle(e).boxShadow;
    if (!sh || sh === 'none') continue;
    total++;
    if (sh.includes('rgb(217, 199, 160)')) sand++;
    if (sh.includes('rgba(')) rgba++;
    let depth = 0, cur = '', parts = [];
    for (const ch of sh) { if (ch === '(') depth++; if (ch === ')') depth--; if (ch === ',' && depth === 0) { parts.push(cur); cur = ''; } else cur += ch; }
    parts.push(cur);
    for (const p of parts) {
      const nums = (p.match(/-?[\d.]+px/g) || []).map(parseFloat);
      const blur = nums.length >= 3 ? nums[2] : 0;
      if (blur > 0.01) { blurBad.push({cls: (e.className || e.tagName || '').toString().slice(0, 30), sh: p.trim(), blur}); break; }
    }
  }
  res.shadows = {total, blurBad: blurBad.slice(0, 8), sand, rgba};
  return res;
}"""

BARS_JS = r"""() => {
  const blurOf = (sh) => { if (!sh || sh === 'none') return 0;
    let depth = 0, cur = '', parts = [];
    for (const ch of sh) { if (ch === '(') depth++; if (ch === ')') depth--; if (ch === ',' && depth === 0) { parts.push(cur); cur = ''; } else cur += ch; }
    parts.push(cur); let mx = 0;
    for (const p of parts) { const nums = (p.match(/-?[\d.]+px/g) || []).map(parseFloat); mx = Math.max(mx, nums.length >= 3 ? nums[2] : 0); }
    return +mx.toFixed(2); };
  const g = (id) => { const e = document.querySelector(id); if (!e) return null; const sh = getComputedStyle(e).boxShadow; return {shadow: sh, blur: blurOf(sh)}; };
  return {topbar: g('#topbar'), bottombar: g('#bottombar')};
}"""

BOX_JS = r"""() => {
  const vis = (e) => { const r=e.getBoundingClientRect(), c=getComputedStyle(e); return r.width>0 && r.height>0 && c.display!=='none' && c.visibility!=='hidden'; };
  const pane = Array.from(document.querySelectorAll('#hud .modal .pane')).find(vis);
  const mb = pane ? pane.closest('.modalbody') : null;
  const o = {pane: pane?.dataset.pane || null, docSW: document.documentElement.scrollWidth, vw: window.innerWidth,
    mb: mb ? {sw: mb.scrollWidth, cw: mb.clientWidth} : null, box: pane ? {sw: pane.scrollWidth, cw: pane.clientWidth} : null};
  o.ok = o.docSW <= o.vw + 1 && !!o.mb && o.mb.sw <= o.mb.cw + 1 && !!o.box && o.box.sw <= o.box.cw + 1;
  return o;
}"""


class Log:
    def __init__(self, path: Path):
        self.lines: list[str] = []
        self.path = path
        self.checks: list[dict] = []

    def w(self, s: str = ""):
        self.lines.append(s)
        print(s, flush=True)

    def add(self, cid: str, ok: bool, detail):
        self.checks.append({"id": cid, "ok": bool(ok), "detail": detail})
        self.w(f"[{'PASS' if ok else 'FAIL'}] {cid} :: {json.dumps(detail, ensure_ascii=False)[:600]}")

    def flush(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text("\n".join(self.lines) + "\n", encoding="utf-8")


def run_desktop(pw, url, lg: Log):
    b = pw.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    enter_classic(pg, url)
    lg.w("== 桌面 1440×900 逐 pane")
    bars = pg.evaluate(BARS_JS)
    lg.w("bars :: " + json.dumps(bars, ensure_ascii=False))
    for t in TABS:
        open_tab(pg, t)
        box = pg.evaluate(BOX_JS)
        txt = pg.evaluate(TEXT_JS)
        locks = pg.evaluate(LOCKS_JS, LOCK_SELS[t])
        dec = pg.evaluate(DECOR_JS)
        lg.w(f"-- {t} :: box " + json.dumps(box, ensure_ascii=False))
        lg.add(f"desk_{t}_no_overflow", box["ok"], box)
        lg.add(f"desk_{t}_contrast", txt["n"] > 0 and txt["min"] is not None and txt["min"] >= 4.5 and not txt["low"],
               {"n": txt["n"], "min": txt["min"], "low": txt["low"]})
        if LOCK_SELS[t]:
            present = {k: v for k, v in locks.items() if v.get("n", 0) > 0}
            bad = {k: v for k, v in present.items() if v.get("minOp", 0) != 1}
            lg.add(f"desk_{t}_lock_opacity", bool(present) and not bad, {"present": present, "bad": bad})
        else:
            lg.w(f"   locks skipped (no lock selectors for {t})")
        lines = dec["lines"]
        # 批 MB107′：关键分隔线改为纯实线（box-shadow:none），不再用 inset 沙色 shadow 伪装；
        # 因此重新出现虚线（bad）或旧 inset 沙影（hair）都算回退。
        lbad = {k: v for k, v in lines.items() if v.get("n", 0) > 0 and (v.get("bad", 0) > 0 or v.get("hair", 0) > 0)}
        lg.add(f"desk_{t}_solid_lines", not lbad, {"lines": lines, "bad": lbad})
        sh = dec["shadows"]
        lg.add(f"desk_{t}_hard_shadow", not sh["blurBad"] and sh["sand"] == 0,
               {"total": sh["total"], "blurBad": sh["blurBad"], "sand": sh["sand"], "rgbaObserved": sh["rgba"]})
        if dec["exceptions"]:
            lg.w(f"   dashed-observed(非关键选择器，保留) :: " + json.dumps(dec["exceptions"], ensure_ascii=False))
        if t == "contest":
            pg.evaluate("() => {}")
    lg.add("desk_bars_hard_shadow", all(v is not None and v["blur"] == 0 for v in bars.values()), bars)
    lg.add("desk_pageerror_0", len(errs) == 0, {"pageerrors": errs[:5]})
    ctx.close()
    b.close()


def run_mobile(pw, url, w, h, prefix: str, lg: Log):
    b = pw.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    enter_classic(pg, url)
    open_modal_recipe(pg)
    lg.w(f"== 移动模拟 {w}×{h}（is_mobile + has_touch）逐 pane")
    for t in TABS:
        open_tab(pg, t)
        box = pg.evaluate(BOX_JS)
        lg.w(f"-- {t} :: " + json.dumps(box, ensure_ascii=False))
        if prefix == "land" and t == "recipe":
            extra = pg.evaluate(r"""() => { const vis=(e)=>{const r=e.getBoundingClientRect(),c=getComputedStyle(e);return r.width>0&&r.height>0&&c.display!=='none'&&c.visibility!=='hidden';};
              const pane=Array.from(document.querySelectorAll('#hud .modal .pane')).find(vis); if(!pane) return [];
              const out=[]; for (const e of Array.from(pane.querySelectorAll('*')).filter(vis)) { const c=getComputedStyle(e); if (e.scrollWidth > e.clientWidth + 1 && e.children.length <= 4) out.push({cls:(e.className||e.tagName).toString().slice(0,30), sw:e.scrollWidth, cw:e.clientWidth}); }
              return out.sort((a,b)=>(b.sw-b.cw)-(a.sw-a.cw)).slice(0, 8); }""")
            lg.w("   recipe landscape scroll offenders :: " + json.dumps(extra, ensure_ascii=False))
        lg.add(f"{prefix}_{t}_no_overflow", box["ok"], box)
    lg.add(f"{prefix}_pageerror_0", len(errs) == 0, {"pageerrors": errs[:5]})
    ctx.close()
    b.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--out", default=str(DEFAULT_LOG))
    ap.add_argument("--save-json", default="")
    args = ap.parse_args()
    lg = Log(Path(args.out))
    lg.w(f"# MB104 deep probe :: url={args.url} :: {__import__('datetime').datetime.now().isoformat(timespec='seconds')}")
    with sync_playwright() as pw:
        try:
            run_desktop(pw, args.url, lg)
        except Exception as e:  # noqa: BLE001
            lg.add("desktop_crashed", False, {"err": str(e), "tb": traceback.format_exc()[-800:]})
        try:
            run_mobile(pw, args.url, 390, 844, "port", lg)
        except Exception as e:  # noqa: BLE001
            lg.add("portrait_crashed", False, {"err": str(e), "tb": traceback.format_exc()[-800:]})
        try:
            run_mobile(pw, args.url, 844, 390, "land", lg)
        except Exception as e:  # noqa: BLE001
            lg.add("landscape_crashed", False, {"err": str(e), "tb": traceback.format_exc()[-800:]})
    passed = sum(1 for c in lg.checks if c["ok"])
    failed = [c["id"] for c in lg.checks if not c["ok"]]
    lg.w("")
    lg.w(f"RESULT ok={not failed} passed={passed} total={len(lg.checks)} failed={json.dumps(failed)}")
    lg.flush()
    if args.save_json:
        Path(args.save_json).write_text(json.dumps({"checks": lg.checks, "ok": not failed}, ensure_ascii=False, indent=1), encoding="utf-8")
    sys.exit(0 if not failed else 1)


if __name__ == "__main__":
    main()
