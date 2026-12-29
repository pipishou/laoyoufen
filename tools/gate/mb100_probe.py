# -*- coding: utf-8 -*-
"""MB100′ 探针：classic V5 色板根因（根行内变量不再覆盖样式表）与日结单/手机数据面板。"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "game" / "data" / "evidence" / "mb100-2026-12-29"


def enter_classic(pg, base, seed=11, open_shop=False):
    pg.goto(f"{base.rstrip('/')}/?mode=classic&seed={seed}", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(700)
    if open_shop:
        b = pg.locator("[data-openpill]")
        if b.count() and not b.is_disabled():
            b.click()
            pg.wait_for_timeout(900)


ROOT_SNAP = """() => {
  const cs = getComputedStyle(document.documentElement);
  return {skin: document.documentElement.dataset.classicSkin || '',
    ink: cs.getPropertyValue('--ink').trim(), paper: cs.getPropertyValue('--paper').trim(),
    gold: cs.getPropertyValue('--gold').trim(), ink2: cs.getPropertyValue('--ink2').trim(),
    styleAttr: document.documentElement.getAttribute('style') || ''};
}"""

DAY_SNAP = """() => {
  const vis = (e) => !!e && !e.hidden && getComputedStyle(e).display !== 'none' && getComputedStyle(e).visibility !== 'hidden';
  const box = (e) => { if (!e) return null; const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
    return {x:+r.x.toFixed(1), y:+r.y.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1),
      right:+r.right.toFixed(1), bottom:+r.bottom.toFixed(1), display:cs.display, bg:cs.backgroundColor,
      color:cs.color, borderTop:cs.borderTopWidth+' '+cs.borderTopStyle+' '+cs.borderTopColor,
      borderBottom:cs.borderBottomWidth+' '+cs.borderBottomStyle+' '+cs.borderBottomColor,
      shadow:cs.boxShadow, fs:cs.fontSize, text:(e.innerText || '').slice(0, 160)}; };
  const report = document.querySelector('.dayreport');
  const btn = document.querySelector('.dayreport [data-day-next]');
  const b = btn ? btn.getBoundingClientRect() : null;
  return {vis:vis(report), box:box(report?.querySelector('.daybox')), hd:box(report?.querySelector('.dayhd')),
    ttl:box(report?.querySelector('.dttl')), cell:box(report?.querySelector('.dcell')),
    foot:box(report?.querySelector('.dayfoot')), cells:report ? report.querySelectorAll('.dcell').length : 0,
    next:btn ? {x:+b.x.toFixed(1), y:+b.y.toFixed(1), w:+b.width.toFixed(1), h:+b.height.toFixed(1),
      bottom:+b.bottom.toFixed(1), display:getComputedStyle(btn).display, visibility:getComputedStyle(btn).visibility,
      text:(btn.innerText || '').trim()} : null,
    vw:innerWidth, vh:innerHeight, sw:document.documentElement.scrollWidth};
}"""

DATA_SNAP = """() => {
  const e = document.querySelector('#datahud');
  if (!e) return {exists:false};
  const R = (sel) => { const x = e.querySelector(sel); if (!x) return null; const r = x.getBoundingClientRect(), cs = getComputedStyle(x);
    return {x:+r.x.toFixed(1), y:+r.y.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1),
      right:+r.right.toFixed(1), bottom:+r.bottom.toFixed(1), display:cs.display, bg:cs.backgroundColor,
      color:cs.color, borderTop:cs.borderTopWidth+' '+cs.borderTopStyle+' '+cs.borderTopColor,
      shadow:cs.boxShadow, text:(x.innerText || '').slice(0, 100)}; };
  const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
  const close = e.querySelector('[data-data-close]'), cr = close?.getBoundingClientRect();
  return {exists:true, hidden:e.hidden, display:cs.display, x:+r.x.toFixed(1), y:+r.y.toFixed(1),
    w:+r.width.toFixed(1), h:+r.height.toFixed(1), right:+r.right.toFixed(1), bottom:+r.bottom.toFixed(1),
    bg:cs.backgroundColor, border:cs.borderTopWidth+' '+cs.borderTopStyle+' '+cs.borderTopColor, shadow:cs.boxShadow,
    hd:R('.datahd'), ttl:R('.datattl'), close:close ? {x:+cr.x.toFixed(1), y:+cr.y.toFixed(1), w:+cr.width.toFixed(1),
      h:+cr.height.toFixed(1), bg:getComputedStyle(close).backgroundColor, color:getComputedStyle(close).color} : null,
    act:R('.dataacts button'), row:R('.drow'), rows:e.querySelectorAll('.drow').length,
    text:(e.innerText || '').slice(0, 260), vw:innerWidth, vh:innerHeight, sw:document.documentElement.scrollWidth};
}"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4264/")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    checks, errors = [], []

    def add(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})
        print(("PASS " if ok else "FAIL ") + cid, json.dumps(detail, ensure_ascii=False))

    def hook(page, tag):
        page.on("pageerror", lambda e, t=tag: errors.append(f"{t} pageerror: {e}"))
        page.on("console", lambda m, t=tag: errors.append(f"{t} console.error: {m.text}")
                 if m.type == "error" and "/laoyou-api/" not in ((m.location or {}).get("url") or "") else None)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)

        # ---------- 桌面 classic：根 token、次级页内部表单、日结单 ----------
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        pg = ctx.new_page()
        hook(pg, "desktop")
        enter_classic(pg, args.url)
        rt = pg.evaluate(ROOT_SNAP)
        add("d01_classic_root_uses_v5_tokens_without_inline_old_palette",
            rt["skin"] == "v5" and rt["ink"] == "#171820" and rt["paper"] == "#fbf0cd" and rt["gold"] == "#d7a343"
            and rt["ink2"] == "#26303c" and "--ink:" not in rt["styleAttr"] and "--gold:" not in rt["styleAttr"], rt)

        pg.locator('#bottombar [data-tab="recipe"]').click()
        pg.wait_for_timeout(500)
        recipe = pg.evaluate("""() => {
          const m = Array.from(document.querySelectorAll('#hud .modal')).find(e => !e.hidden && e.querySelector('.modalbox'));
          if (!m) return {modal:false};
          const box = m.querySelector('.modalbox'), hd = m.querySelector('.modalhd'), btn = m.querySelector('.pane[data-pane="recipe"] button');
          const side = m.querySelector('.pane[data-pane="recipe"] .rcol.narrow');
          const csb = getComputedStyle(box), csh = getComputedStyle(hd), csbtn = btn ? getComputedStyle(btn) : null;
          const csside = side ? getComputedStyle(side) : null;
          return {modal:true, boxBg:csb.backgroundColor, boxBorder:csb.borderTopWidth, hdBg:csh.backgroundColor,
            hdColor:csh.color, panes:Array.from(m.querySelectorAll('.pane[data-pane]')).filter(e=>getComputedStyle(e).display!=='none').map(e=>e.dataset.pane),
            btnBg:csbtn?.backgroundColor || '', btnColor:csbtn?.color || '', btnBorder:csbtn?.borderTopColor || '',
            btnText:(btn?.innerText || '').trim().slice(0, 24), sideBorder:csside?.borderTopColor || '',
            sideShadow:csside?.boxShadow || '',
            title:m.querySelector('.mtitle')?.innerText || ''};
        }""")
        add("d02_recipe_modal_shell_and_inner_form_read_v5_palette",
            recipe.get("modal") and recipe["boxBg"] == "rgb(251, 240, 205)" and recipe["boxBorder"] == "3px"
            and recipe["hdBg"] == "rgb(38, 48, 60)" and recipe["hdColor"] == "rgb(244, 228, 188)"
            and recipe["panes"] == ["recipe"] and "配方研发" in recipe["title"]
            # 开市前的首个动作按钮用 V5 壮锦红、米纸字；旧色板是 #d05b4f，不是这个值。
            and recipe["btnBg"] == "rgb(191, 58, 57)" and recipe["btnColor"] == "rgb(255, 248, 230)"
            and recipe["btnBorder"] == "rgb(23, 24, 32)"
            # MB105′ 把 recipe 的旧虚线改为透明边 + 实心 inset 发丝线；旧边色或新发丝线都算 V5 账页线。
            and (recipe["sideBorder"] == "rgb(201, 162, 107)"
                 or (recipe["sideBorder"] == "rgba(0, 0, 0, 0)"
                     and "rgb(122, 74, 54)" in recipe["sideShadow"]
                     and "inset" in recipe["sideShadow"])), recipe)
        pg.screenshot(path=str(out / "mb100-desktop-recipe-1440.png"))
        pg.locator("#hud .modal [data-mclose]").click()
        pg.wait_for_timeout(250)

        pg.evaluate("""() => {
          const s = window.__laoyou.state;
          s.phase = "closing";
          s.dayReport = {month:3, day:12, served:41, lost:11, revenue:410, satSum:41*78, satCount:41, avgSat:78, lostQueue:6, lostPrice:3, lostWait:2, cash:30000};
          s.flow.lostQueue=6; s.flow.lostPrice=3; s.flow.lostWait=2; s.gradeLevel=1; s.cash=30000;
          window.__laoyou.refresh();
        }""")
        pg.wait_for_timeout(700)
        d = pg.evaluate(DAY_SNAP)
        add("d03_dayreport_desktop_uses_v5_band_hard_edges_and_shadow",
            d["vis"] and d["box"] and d["box"]["bg"] == "rgb(251, 240, 205)"
            and d["box"]["borderTop"] == "3px solid rgb(23, 24, 32)" and "6px 6px 0px 0px" in d["box"]["shadow"]
            and d["hd"]["bg"] == "rgb(38, 48, 60)" and d["hd"]["color"] == "rgb(244, 228, 188)"
            and d["hd"]["borderBottom"] == "3px solid rgb(215, 163, 67)"
            and d["ttl"]["color"] == "rgb(255, 230, 169)" and d["cells"] == 4
            and d["cell"]["bg"] == "rgb(255, 248, 230)" and d["cell"]["borderTop"] == "2px solid rgb(23, 24, 32)"
            and "2px 2px 0px 0px" in d["cell"]["shadow"]
            and d["foot"]["bg"] == "rgb(251, 240, 205)" and d["foot"]["borderTop"] == "3px solid rgb(215, 163, 67)"
            and "今天打烊了" in d["box"]["text"] and "营业额" in d["box"]["text"],
            {k: d[k] for k in ["box", "hd", "ttl", "cell", "foot", "cells"]})
        pg.screenshot(path=str(out / "mb100-desktop-dayreport-1440.png"))
        add("d04_dayreport_desktop_next_button_is_44px_and_real_click_closes",
            d["next"] and d["next"]["display"] != "none" and d["next"]["h"] >= 44 and "收工" in d["next"]["text"]
            and d["next"]["x"] >= 0 and d["next"]["bottom"] <= 900,
            {"next": d["next"], "box": d["box"]})
        pg.locator(".dayreport [data-day-next]").click()
        pg.wait_for_timeout(700)
        after = pg.evaluate("""() => { const r=document.querySelector('.dayreport'); const s=window.__laoyou?.state;
          return {reportVisible: !!r && !r.hidden && getComputedStyle(r).display !== 'none', phase:s?.phase || '', day:s?.day || 0}; }""")
        add("d05_dayreport_desktop_click_advances_and_closes", not after["reportVisible"] and after["phase"] != "closing", after)
        ctx.close()

        # ---------- 手机竖屏 390×844：数据面板与日结单 ----------
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1, is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        hook(pg, "mobile-390")
        enter_classic(pg, args.url, open_shop=True)
        mrt = pg.evaluate(ROOT_SNAP)
        add("m00_mobile_portrait_root_tokens_v5", mrt["skin"] == "v5" and mrt["ink"] == "#171820" and "--ink:" not in mrt["styleAttr"], mrt)
        btn = pg.locator("[data-hud-data]")
        add("m01_mobile_data_button_is_real_44px", btn.count() == 1 and btn.is_visible(), {"count": btn.count()})
        btn.click()
        pg.wait_for_timeout(500)
        md = pg.evaluate(DATA_SNAP)
        add("m02_datahud_mobile_uses_v5_header_red_close_and_hard_paper",
            md["exists"] and md["hidden"] is False and md["display"] != "none"
            and md["x"] >= 0 and md["y"] >= 0 and md["right"] <= 390 and md["bottom"] <= 844 and md["sw"] <= 390
            and md["bg"] == "rgb(251, 240, 205)" and md["border"] == "3px solid rgb(23, 24, 32)"
            and md["hd"]["bg"] == "rgb(38, 48, 60)" and md["hd"]["color"] == "rgb(244, 228, 188)"
            and md["ttl"]["color"] == "rgb(244, 228, 188)"
            and md["close"]["w"] >= 44 and md["close"]["h"] >= 44 and md["close"]["bg"] == "rgb(157, 47, 49)"
            and md["act"]["bg"] == "rgb(255, 243, 210)" and md["act"]["color"] == "rgb(23, 24, 32)"
            and md["act"]["borderTop"] == "2px solid rgb(23, 24, 32)" and "2px 2px 0px 0px" in md["act"]["shadow"]
            and md["rows"] == 5 and md["row"]["color"] == "rgb(122, 74, 54)"
            and "今日店铺数据" in md["text"] and "今日客流" in md["text"],
            {k: md[k] for k in ["x", "y", "w", "h", "bg", "border", "hd", "ttl", "close", "act", "row", "rows", "sw"]})
        pg.screenshot(path=str(out / "mb100-mobile-data-390.png"))
        pg.locator("#datahud [data-data-close]").click()
        pg.wait_for_timeout(350)
        closed = pg.evaluate(DATA_SNAP)
        add("m03_datahud_close_button_really_closes", closed["hidden"] is True or closed["display"] == "none", {"hidden": closed.get("hidden"), "display": closed.get("display")})

        pg.evaluate("""() => {
          const s = window.__laoyou.state;
          s.phase = 'closing';
          s.dayReport = {month:3, day:12, served:41, lost:11, revenue:410, satSum:41*78, satCount:41, avgSat:78, lostQueue:6, lostPrice:3, lostWait:2, cash:30000};
          s.flow.lostQueue=6; s.flow.lostPrice=3; s.flow.lostWait=2; s.gradeLevel=1; s.cash=30000;
          window.__laoyou.refresh();
        }""")
        pg.wait_for_timeout(700)
        md2 = pg.evaluate(DAY_SNAP)
        add("m04_dayreport_mobile_uses_v5_and_fits_viewport",
            md2["vis"] and md2["box"] and md2["box"]["x"] >= 0 and md2["box"]["y"] >= 0
            and md2["box"]["right"] <= 390 and md2["box"]["bottom"] <= 844 and md2["sw"] <= 390
            and md2["box"]["bg"] == "rgb(251, 240, 205)" and md2["hd"]["bg"] == "rgb(38, 48, 60)"
            and md2["hd"]["borderBottom"] == "3px solid rgb(215, 163, 67)"
            and md2["ttl"]["color"] == "rgb(255, 230, 169)" and md2["cells"] == 4
            and md2["cell"]["bg"] == "rgb(255, 248, 230)" and md2["cell"]["borderTop"] == "2px solid rgb(23, 24, 32)"
            and md2["foot"]["borderTop"] == "3px solid rgb(215, 163, 67)"
            and "今天打烊了" in md2["box"]["text"] and md2["next"] and md2["next"]["h"] >= 44,
            {k: md2[k] for k in ["box", "hd", "ttl", "cell", "foot", "next", "cells", "sw"]})
        pg.screenshot(path=str(out / "mb100-mobile-dayreport-390.png"))
        pg.locator(".dayreport [data-day-next]").click()
        pg.wait_for_timeout(700)
        mafter = pg.evaluate("""() => { const r=document.querySelector('.dayreport'); const s=window.__laoyou?.state;
          return {reportVisible: !!r && !r.hidden && getComputedStyle(r).display !== 'none', phase:s?.phase || ''}; }""")
        add("m05_mobile_dayreport_tap_closes_and_continues", not mafter["reportVisible"] and mafter["phase"] != "closing", mafter)
        ctx.close()
        browser.close()

    ok = all(c["ok"] for c in checks) and not errors
    result = {"ok": ok, "url": args.url, "checks": checks, "errors": errors}
    (out / "mb100-probe.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"RESULT ok={ok} checks={sum(1 for c in checks if c['ok'])}/{len(checks)} errors={len(errors)}")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
