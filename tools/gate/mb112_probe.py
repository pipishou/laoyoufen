# -*- coding: utf-8 -*-
"""MB112′ 真界面探针：全链路打磨（只改皮肤排版）。
- 桌面 1440×900 classic：顶栏单行可读（不换行、不重叠、不溢出、营业胶囊不压扁）
- 竖屏 390×844 classic：默认背景整幅铺满店景（cover、覆盖整屏、无未换肤空地板）
- 竖屏 ?pixelFit=half 仍按开关缩为 0.5× 并右留深底（试验开关行为不回退）
- daily 无 skin / 无 classic 背景，行不受影响
- 页面/非 API 控制台/非 API HTTP 无错
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_URL = "http://localhost:4280/"
DEFAULT_OUT = ROOT / "game" / "data" / "evidence" / "mb112-2026-12-31" / "mb112-probe.json"


def goto_classic(pg, base: str, query: str = "", seed: int = 11) -> None:
    pg.goto(f"{base.rstrip('/')}/?mode=classic&seed={seed}{query}", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=30000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=10000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("() => { const b=document.querySelector('[data-open]'); return !!b && !b.disabled; }", timeout=18000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("() => !document.querySelector('.sitecard')", timeout=18000)
    pg.wait_for_timeout(1500)


TOPBAR_JS = """() => {
  const tb=document.querySelector('#topbar'); if(!tb) return {found:false};
  const r0=tb.getBoundingClientRect(); const cs=getComputedStyle(tb);
  const kids=[...tb.children].filter(el=>{
    const c=getComputedStyle(el); const r=el.getBoundingClientRect();
    return c.display!=='none' && c.position!=='absolute' && r.width>0 && r.height>0;
  }).map(el=>{ const c=getComputedStyle(el), r=el.getBoundingClientRect(); return {cls:String(el.className), text:(el.innerText||'').replace(/\\s+/g,' ').trim().slice(0,32), x:+r.x.toFixed(1), right:+r.right.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1), lh:c.lineHeight}; });
  const labels=[...tb.querySelectorAll('.stat .k')].filter(el=>el.getClientRects().length>0).map(el=>{ const r=el.getBoundingClientRect(), c=getComputedStyle(el); return {t:(el.textContent||'').trim(), rects:el.getClientRects().length, h:+r.height.toFixed(1), fs:c.fontSize, lh:c.lineHeight}; });
  const vals=[...tb.querySelectorAll('.stat .v')].filter(el=>el.getClientRects().length>0).map(el=>{ const r=el.getBoundingClientRect(); return {t:(el.textContent||'').trim(), rects:el.getClientRects().length, h:+r.height.toFixed(1)}; });
  const pill=tb.querySelector('.pill'); const pr=pill?pill.getBoundingClientRect():null;
  const pillLines=pill?Math.round(pr.height / parseFloat(getComputedStyle(pill).lineHeight||'1')):0;
  let overlaps=[];
  for(let i=0;i<kids.length;i++) for(let j=i+1;j<kids.length;j++){
    const a=kids[i], b=kids[j];
    if(a.x < b.right-0.6 && b.x < a.right-0.6) overlaps.push([a.cls,b.cls]);
  }
  return {
    found:true, x:+r0.x.toFixed(1), w:+r0.width.toFixed(1), h:+r0.height.toFixed(1),
    sw:tb.scrollWidth, cw:tb.clientWidth, gap:cs.gap, padding:cs.padding,
    tight:tb.hasAttribute('data-tight'), kids, labels, vals, overlaps,
    pill: pill ? {text:(pill.innerText||'').trim(), x:+pr.x.toFixed(1), w:+pr.width.toFixed(1), h:+pr.height.toFixed(1),
      fs:getComputedStyle(pill).fontSize, ws:getComputedStyle(pill).whiteSpace, rects:pill.getClientRects().length, right:+pr.right.toFixed(1)} : null,
    statsHidden:[...tb.querySelectorAll('.stat')].filter(el=>getComputedStyle(el).display==='none').map(el=>(el.innerText||'').replace(/\\s+/g,' ').trim().slice(0,24)),
  };
}"""

BG_JS = """() => {
  const d=document.documentElement, bg=document.querySelector('#hud > .classic-v5-bg'), hud=document.querySelector('#hud'), stage=document.querySelector('#stage');
  const R=(el)=>{ if(!el) return null; const r=el.getBoundingClientRect(), c=getComputedStyle(el); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),fit:c.objectFit,pos:c.objectPosition,ir:c.imageRendering}; };
  return {skin:d.dataset.classicSkin||null, pixelFit:d.dataset.pixelFit||null, vw:innerWidth, vh:innerHeight,
    docW:d.scrollWidth, bg:R(bg), hud:R(hud), stage:R(stage), v5Ready:bg?bg.dataset.v5Ready||null:null, bgCount:document.querySelectorAll('.classic-v5-bg').length};
}"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--shots", default="")
    args = ap.parse_args()
    base = args.url.rstrip("/")
    out = Path(args.out); out.parent.mkdir(parents=True, exist_ok=True)
    shots = Path(args.shots) if args.shots else None
    if shots: shots.mkdir(parents=True, exist_ok=True)

    checks, errors, detail = [], [], {}

    def add(cid, ok, d=None):
        checks.append({"id": cid, "ok": bool(ok), "detail": d or {}})

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)

        # 1) 桌面 1440×900：顶栏单行可读
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        pg = ctx.new_page(); hook = lambda what, msg: errors.append({"kind": what, "msg": msg, "url": pg.url}) if what == "pageerror" else None
        pg.on("pageerror", lambda e: errors.append({"kind": "pageerror", "msg": str(e), "url": pg.url}))
        pg.on("console", lambda m: errors.append({"kind": "console", "msg": m.text, "url": pg.url}) if m.type == "error" and "/laoyou-api/" not in (m.location or {}).get("url", "") else None)
        pg.on("response", lambda r: errors.append({"kind": "http", "status": r.status, "url": r.url}) if r.status >= 400 and "/laoyou-api/" not in r.url else None)
        goto_classic(pg, base)
        tb = pg.evaluate(TOPBAR_JS); detail["desktop_topbar"] = tb
        if tb.get("found"):
            labels_single = bool(tb["labels"]) and all(x["rects"] == 1 and x["h"] <= 20 for x in tb["labels"])
            vals_single = bool(tb["vals"]) and all(x["rects"] == 1 and x["h"] <= 22 for x in tb["vals"])
            no_overlap = len(tb["overlaps"]) == 0
            inside = all(k["x"] >= tb["x"] - 0.6 and k["right"] <= tb["x"] + tb["w"] + 0.6 for k in tb["kids"])
            pill = tb.get("pill") or {}
            # 胶囊随顶栏 flex 行高自然有 35px 高，不要求矮；关键是「宽大于高、单行、nowrap、不出顶栏」
            pill_ok = (bool(pill) and pill.get("text") == "● 开门营业" and pill.get("rects") == 1
                       and 30 <= (pill.get("h") or 0) <= 40 and (pill.get("w") or 0) >= 90
                       and (pill.get("w") or 0) > (pill.get("h") or 0) and pill.get("ws") == "nowrap"
                       and (pill.get("right") or 1e9) <= tb["x"] + tb["w"] + 0.6)
            no_overflow = tb.get("sw", 1) <= tb.get("cw", 0) + 1
            add("d01_topbar_single_line_labels_values", labels_single and vals_single,
                {"labels": tb["labels"], "vals": tb["vals"]})
            add("d02_topbar_no_overlap_inside_no_overflow", no_overlap and inside and no_overflow,
                {"overlaps": tb["overlaps"], "sw": tb.get("sw"), "cw": tb.get("cw"), "kids": len(tb["kids"])})
            add("d03_openpill_not_squeezed_vertical", pill_ok, pill)
            add("d04_topbar_data_real_values", all(any(v["t"] == want for v in tb["vals"]) for want in ("¥15,000", "3.0", "0", "0")),
                {"vals": [v["t"] for v in tb["vals"]]})
        else:
            add("d01_topbar_single_line_labels_values", False, {"error": "topbar missing"})
            add("d02_topbar_no_overlap_inside_no_overflow", False, {"error": "topbar missing"})
            add("d03_openpill_not_squeezed_vertical", False, {"error": "topbar missing"})
            add("d04_topbar_data_real_values", False, {"error": "topbar missing"})
        pg.wait_for_timeout(200)
        if shots: pg.screenshot(path=str(shots / "mb112-desktop-topbar.png"), clip={"x": 100, "y": 0, "width": 1240, "height": 160})
        pg.screenshot(path=str(shots / "mb112-desktop-full.png")) if shots else None
        ctx.close()

        # 2) 竖屏 390×844：背景整幅铺满
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errors.append({"kind": "pageerror", "msg": str(e), "url": pg.url}))
        pg.on("console", lambda m: errors.append({"kind": "console", "msg": m.text, "url": pg.url}) if m.type == "error" and "/laoyou-api/" not in (m.location or {}).get("url", "") else None)
        pg.on("response", lambda r: errors.append({"kind": "http", "status": r.status, "url": r.url}) if r.status >= 400 and "/laoyou-api/" not in r.url else None)
        goto_classic(pg, base)
        bg = pg.evaluate(BG_JS); detail["portrait_default"] = bg
        b = bg.get("bg") or {}
        covers = abs((b.get("h") or 0) - bg.get("vh", 0)) <= 3 and abs((b.get("w") or 0) - bg.get("vw", 0)) <= 2 and (b.get("h") or 0) > 800
        add("p01_portrait_bg_fills_screen_cover", bg.get("skin") == "v5" and bg.get("pixelFit") is None and covers and b.get("fit") == "cover" and b.get("pos") in ("50% 50%", "center center"),
            {"bg": b, "vw": bg.get("vw"), "vh": bg.get("vh"), "pixelFit": bg.get("pixelFit"), "v5Ready": bg.get("v5Ready")})
        add("p02_portrait_no_h_overflow", (bg.get("docW") or 0) <= (bg.get("vw") or 0), {"docW": bg.get("docW"), "vw": bg.get("vw")})
        add("p03_portrait_bg_pixelated", ("pixelated" in (b.get("ir") or "") or "crisp-edges" in (b.get("ir") or "")), {"imageRendering": b.get("ir")})
        # 关闭引导卡后仍铺满（干净店景）
        for txt in ("先关掉", "不用教了"):
            try:
                pg.get_by_text(txt, exact=True).first.click(timeout=1200); pg.wait_for_timeout(250)
            except Exception:
                pass
        pg.wait_for_timeout(300)
        pg.screenshot(path=str(shots / "mb112-portrait-clean.png")) if shots else None
        ctx.close()

        # 3) 竖屏 ?pixelFit=half：仍为试验开关显式缩到 0.5×
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errors.append({"kind": "pageerror", "msg": str(e), "url": pg.url}))
        goto_classic(pg, base, "&pixelFit=half")
        half = pg.evaluate(BG_JS); detail["portrait_half"] = half
        hb = half.get("bg") or {}
        add("h01_pixelFit_half_still_half_width_contain", half.get("pixelFit") == "half" and abs((hb.get("w") or 0) - 360) <= 1.5 and hb.get("fit") == "contain" and (hb.get("w") or 0) < 390,
            {"pixelFit": half.get("pixelFit"), "bg": hb})
        pg.screenshot(path=str(shots / "mb112-portrait-half.png")) if shots else None
        ctx.close()

        # 4) daily 守卫
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errors.append({"kind": "pageerror", "msg": str(e), "url": pg.url}))
        pg.goto(f"{base}/?mode=daily&seed=11", wait_until="load", timeout=30000)
        pg.wait_for_selector(".sitecard", timeout=30000)
        dg = pg.evaluate("() => ({skin:document.documentElement.dataset.classicSkin||null, bg:document.querySelectorAll('.classic-v5-bg').length, site:!!document.querySelector('.sitecard')})")
        detail["daily_guard"] = dg
        add("n01_daily_guard_no_v5_bg", dg.get("skin") is None and dg.get("bg") == 0 and dg.get("site") is True, dg)
        ctx.close()
        browser.close()

    add("z_errors_zero", len(errors) == 0, {"errors": errors[:5]})
    result = {"ok": all(c["ok"] for c in checks) and not errors, "url": base, "checks": checks, "errors": errors, "detail": detail}
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    for c in checks:
        print(("PASS " if c["ok"] else "FAIL ") + c["id"] + " " + json.dumps(c["detail"], ensure_ascii=False)[:520])
    print(f"RESULT ok={result['ok']} checks={sum(1 for c in checks if c['ok'])}/{len(checks)} errors={len(errors)}")
    if errors: print("ERRORS " + json.dumps(errors, ensure_ascii=False)[:900])
    raise SystemExit(0 if result["ok"] else 1)


if __name__ == "__main__":
    main()
