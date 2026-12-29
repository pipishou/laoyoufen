# -*- coding: utf-8 -*-
"""MB102' portrait fixes: measure P1-P4 before/after + guard matrix.

Read-only against preview 4266. --css injects the working copy via add_style_tag.
Writes JSON to stdout; screenshots to runs/W0-mb102/fix-<tag>-*.png.
"""
import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent
BASE = "http://localhost:4266"
CSS = OUT.parent.parent / "game" / "src" / "ui" / "classic-v5-portrait.css"


def enter_classic(pg, w, h):
    pg.goto(BASE + "/?mode=classic&seed=11", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(900)
    btn = pg.locator("[data-openpill]")
    if btn.count() and not btn.is_disabled():
        try:
            btn.first.click(timeout=3000)
            pg.wait_for_timeout(1500)
        except Exception:
            pass


def open_tab(pg, tab):
    # 竖屏底栏页签可见直接点；横屏 / 桌面底栏页签按布局隐藏，用 DOM click 触发同一处理器。
    try:
        pg.locator(f'#bottombar [data-tab="{tab}"]').first.click(timeout=4000)
    except Exception:
        pg.evaluate("(tab)=>{const b=document.querySelector('#bottombar [data-tab=\"'+tab+'\"]'); if(b) b.click();}", tab)
    pg.wait_for_timeout(650)


def close_modal(pg):
    c = pg.locator("#hud .modal:not([hidden]) .mclose")
    if c.count():
        c.first.click(timeout=5000)
        pg.wait_for_timeout(350)


COLLECTION_JS = r"""() => {
  const modal = document.querySelector('#hud .modal:not([hidden])');
  const pane = modal ? modal.querySelector('.pane[data-pane="collection"]') : null;
  const body = modal ? modal.querySelector('.modalbody') : null;
  const R = e => { const r=e.getBoundingClientRect(); return {x:+r.x.toFixed(2), y:+r.y.toFixed(2), w:+r.width.toFixed(2), h:+r.height.toFixed(2), right:+r.right.toFixed(2), bottom:+r.bottom.toFixed(2)}; };
  const out = {paneFound: !!pane, hscroll: document.documentElement.scrollWidth - document.documentElement.clientWidth};
  if (!pane || !body) return out;
  const br = R(body), bcs = getComputedStyle(body);
  out.modalbody = {rect: br, scrollWidth: body.scrollWidth, clientWidth: body.clientWidth, scrollHeight: body.scrollHeight, clientHeight: body.clientHeight, overflowX: bcs.overflowX, overflowY: bcs.overflowY};
  const tleg = pane.querySelector('.tlegend');
  out.tlegend = tleg ? R(tleg) : null;
  out.rows = [...pane.querySelectorAll('.tlegend .trow2')].map(row => {
    const rr = R(row), rcs = getComputedStyle(row);
    const tw = row.querySelector('.twhat');
    const wr = tw ? R(tw) : null, wcs = tw ? getComputedStyle(tw) : null;
    return {
      row: rr, flexWrap: rcs.flexWrap, alignItems: rcs.alignItems, minWidth: rcs.minWidth,
      rowOverflowRight: +(rr.right - br.right).toFixed(2),
      twhat: tw ? {
        rect: wr, right: wr.right, rightBeyondBody: +(wr.right - br.right).toFixed(2),
        sw: tw.scrollWidth, cw: tw.clientWidth, scrollBeyondClient: tw.scrollWidth - tw.clientWidth,
        whiteSpace: wcs.whiteSpace, overflow: wcs.overflow, textOverflow: wcs.textOverflow,
        flex: wcs.flex, flexBasis: wcs.flexBasis, minWidth: wcs.minWidth,
        fontSize: wcs.fontSize, lineHeight: wcs.lineHeight,
        text: (tw.innerText||'').replace(/\s+/g,' ').trim()
      } : null
    };
  });
  out.summaries = [...pane.querySelectorAll('details.mpage > summary')].map(s => {
    const r = R(s), cs = getComputedStyle(s);
    return {rect: r, fs: cs.fontSize, display: cs.display, minHeight: cs.minHeight, paddingTop: cs.paddingTop, paddingBottom: cs.paddingBottom, lineHeight: cs.lineHeight, text: (s.innerText||'').trim()};
  });
  out.detailsCount = pane.querySelectorAll('details.mpage').length;
  out.openDetails = pane.querySelectorAll('details.mpage[open]').length;
  return out;
}"""

SUMMARY_CLICK_JS = r"""() => {
  const pane = document.querySelector('#hud .modal:not([hidden]) .pane[data-pane="collection"]');
  const closed = [...pane.querySelectorAll('details.mpage:not([open])')];
  if (!closed.length) return {clicked:false, reason:'no closed details'};
  const d = closed[0], s = d.querySelector('summary');
  const before = pane.querySelectorAll('details.mpage[open]').length;
  s.click();
  return {clicked:true, text:(s.innerText||'').trim(), openBefore:before, openNow:d.hasAttribute('open'), openCountNow:pane.querySelectorAll('details.mpage[open]').length};
}"""

SHOP_JS = r"""() => {
  const modal = document.querySelector('#hud .modal:not([hidden])');
  const pane = modal ? modal.querySelector('.pane[data-pane="shop"]') : null;
  const body = modal ? modal.querySelector('.modalbody') : null;
  const R = e => { const r=e.getBoundingClientRect(); return {x:+r.x.toFixed(2), y:+r.y.toFixed(2), w:+r.width.toFixed(2), h:+r.height.toFixed(2), right:+r.right.toFixed(2), bottom:+r.bottom.toFixed(2)}; };
  const out = {paneFound: !!pane};
  if (!pane) return out;
  const btn = pane.querySelector('[data-act="restart"]');
  const row = btn ? btn.closest('.lrow') : null;
  const meta = row ? row.querySelector('.lmeta') : null;
  out.restart = btn ? (() => { const r=R(btn), cs=getComputedStyle(btn); return {
    rect:r, fs:cs.fontSize, fontFamily:cs.fontFamily, padding:cs.padding, bg:cs.backgroundColor,
    color:cs.color, border:cs.borderTopWidth+' '+cs.borderTopStyle+' '+cs.borderTopColor,
    shadow:cs.boxShadow, text:(btn.innerText||'').trim(), disabled:btn.disabled,
    minWidth:cs.minWidth, minHeight:cs.minHeight, flex:cs.flex,
    inViewport: r.x >= 0 && r.right <= innerWidth && r.y >= 0 && r.bottom <= innerHeight
  }; })() : null;
  out.row = row ? {rect:R(row), flexWrap:getComputedStyle(row).flexWrap, alignItems:getComputedStyle(row).alignItems} : null;
  out.meta = meta ? (() => { const r=R(meta), cs=getComputedStyle(meta); return {rect:r, flex:cs.flex, minWidth:cs.minWidth, text:(meta.innerText||'').replace(/\s+/g,' ').trim()}; })() : null;
  if (btn && meta) {
    const br = btn.getBoundingClientRect(), mr = meta.getBoundingClientRect();
    out.buttonRightOfMeta = br.left >= mr.right - 1;
    out.gapPx = +(br.left - mr.right).toFixed(2);
    out.sameRowCenterDelta = +Math.abs((br.top+br.bottom)/2 - (mr.top+mr.bottom)/2).toFixed(2);
  }
  out.lbButtons = [...pane.querySelectorAll('.lbtns button')].map(b => { const r=R(b); return {text:(b.innerText||'').replace(/\s+/g,' ').trim().slice(0,24), w:r.w, h:r.h, fs:getComputedStyle(b).fontSize, disabled:b.disabled}; });
  out.lbFs = out.lbButtons.length ? out.lbButtons[0].fs : null;
  out.widebtns = [...pane.querySelectorAll('.widebtn')].map(b => ({fs:getComputedStyle(b).fontSize, text:(b.innerText||'').trim().slice(0,20)}));
  const mb = body ? R(body) : null;
  out.modalbody = mb;
  out.restartInBody = btn && mb ? (btn.getBoundingClientRect().right <= mb.right + 1) : null;
  return out;
}"""

LB_JS = r"""() => {
  const pane = document.querySelector('#hud .modal:not([hidden]) .pane:not([hidden])');
  if (!pane) return null;
  const vis = e => { const r=e.getBoundingClientRect(), cs=getComputedStyle(e); return r.width>0 && r.height>0 && cs.display!=='none' && cs.visibility!=='hidden'; };
  const btns = [...pane.querySelectorAll('.lbtns button')].filter(vis).map(b => { const r=b.getBoundingClientRect(), cs=getComputedStyle(b); return {act:b.getAttribute('data-act')||'', text:(b.innerText||'').replace(/\s+/g,' ').trim().slice(0,20), w:+r.width.toFixed(2), h:+r.height.toFixed(2), fs:cs.fontSize, minWidth:cs.minWidth, disabled:b.disabled}; });
  const small = btns.filter(b => b.w < 44 - 0.05 || b.h < 44 - 0.05);
  const hire = btns.filter(b => b.act === 'hire');
  const tourney = btns.filter(b => b.act === 'tourney');
  const stat = arr => arr.length ? {count:arr.length, minW:Math.min(...arr.map(b=>b.w)), minH:Math.min(...arr.map(b=>b.h))} : null;
  return {pane: pane.getAttribute('data-pane'), count: btns.length, stat: stat(btns), smallCount: small.length, small: small.slice(0,6), hire: stat(hire), tourney: stat(tourney), minWidthCss: btns.length ? btns[0].minWidth : null};
}"""

GUARD_JS = r"""() => {
  const modal = document.querySelector('#hud .modal:not([hidden])');
  const body = modal ? modal.querySelector('.modalbody') : null;
  const out = {skin: document.documentElement.getAttribute('data-classic-skin'), stage: document.documentElement.getAttribute('data-stage'), vw: innerWidth, vh: innerHeight};
  if (!body) return out;
  const pane = body.querySelector('.pane:not([hidden])');
  if (!pane) return out;
  const pick = (sel) => { const e = pane.querySelector(sel); if (!e) return null; const cs=getComputedStyle(e), r=e.getBoundingClientRect(); return {fw:cs.flexWrap, ai:cs.alignItems, mw:cs.minWidth, mh:cs.minHeight, ws:cs.whiteSpace, ov:cs.overflow, to:cs.textOverflow, lh:cs.lineHeight, pt:cs.paddingTop, pb:cs.paddingBottom, fs:cs.fontSize, ff:cs.fontFamily, flex:cs.flex, w:+r.width.toFixed(2), h:+r.height.toFixed(2), bg:cs.backgroundColor, color:cs.color}; };
  out.trow2 = pick('.tlegend .trow2');
  out.twhat = pick('.tlegend .trow2 .twhat');
  out.summary = pick('details.mpage > summary');
  out.restart = pick('[data-act="restart"]');
  out.lbBtn = pick('.lbtns button');
  out.lbBtnMinWidth = out.lbBtn ? out.lbBtn.mw : null;
  out.pane = pane.getAttribute('data-pane');
  return out;
}"""


def collect_measurements(pg, tag, shots):
    res = {}
    # collection
    open_tab(pg, "collection")
    pg.wait_for_selector('#hud .modal:not([hidden]) .pane[data-pane="collection"]', timeout=8000)
    if pg.locator('#hud .modal:not([hidden]) .pane[data-pane="collection"] .tlegend').count():
        pg.evaluate("()=>{const e=document.querySelector('#hud .modal:not([hidden]) .pane[data-pane=\"collection\"] .tlegend'); if(e) e.scrollIntoView({block:'center'});}")
        pg.wait_for_timeout(300)
    if shots:
        pg.screenshot(path=str(OUT / f"fix-{tag}-390-collection-tlegend.png"))
    col = pg.evaluate(COLLECTION_JS)
    # P2 click expand check
    before_open = col.get("openDetails")
    clicked = pg.evaluate(SUMMARY_CLICK_JS)
    pg.wait_for_timeout(250)
    after = pg.evaluate("""() => { const pane=document.querySelector('#hud .modal:not([hidden]) .pane[data-pane="collection"]'); return {openDetails: pane ? pane.querySelectorAll('details.mpage[open]').length : -1}; }""")
    clicked["openBefore"] = before_open
    clicked["openAfter"] = after.get("openDetails")
    clicked["increased"] = isinstance(before_open, int) and isinstance(after.get("openDetails"), int) and after["openDetails"] > before_open
    # 既有行为：第一次点开会 markManualRead -> 整页 innerHTML 重画，details[open] 被重置。
    # 重画后再点一次（已读过不再重画）应保持打开。仅记录证据，不改 TS。
    clicked["secondClick"] = pg.evaluate(SUMMARY_CLICK_JS)
    pg.wait_for_timeout(250)
    after2 = pg.evaluate("""() => { const pane=document.querySelector('#hud .modal:not([hidden]) .pane[data-pane="collection"]'); return {openDetails: pane ? pane.querySelectorAll('details.mpage[open]').length : -1, readCount: pane ? pane.querySelectorAll('details.mpage[data-read="1"]').length : -1}; }""")
    clicked["secondClick"]["openAfter"] = after2.get("openDetails")
    clicked["secondClick"]["readCount"] = after2.get("readCount")
    col["summaryClick"] = clicked
    if shots:
        pg.locator('#hud .modal:not([hidden]) .pane[data-pane="collection"] details.mpage > summary').first.scroll_into_view_if_needed()
        pg.wait_for_timeout(250)
        pg.screenshot(path=str(OUT / f"fix-{tag}-390-collection-manuals.png"))
    res["collection"] = col
    close_modal(pg)

    # shop: P3
    open_tab(pg, "shop")
    pg.wait_for_selector('#hud .modal:not([hidden]) .pane[data-pane="shop"]', timeout=8000)
    if pg.locator('#hud .modal:not([hidden]) [data-act="restart"]').count():
        pg.evaluate("()=>{const b=document.querySelector('#hud .modal:not([hidden]) [data-act=\"restart\"]'); if(b) b.scrollIntoView({block:'center'});}")
        pg.wait_for_timeout(350)
    shop = pg.evaluate(SHOP_JS)
    if shots:
        pg.screenshot(path=str(OUT / f"fix-{tag}-390-shop-restart.png"))
    res["shop"] = shop
    res["shop_lbtn"] = pg.evaluate(LB_JS)
    close_modal(pg)

    # P4 all tabs
    res["lbtns"] = {}
    for tab in ["staff", "contest", "shop"]:
        open_tab(pg, tab)
        pg.wait_for_selector(f'#hud .modal:not([hidden]) .pane[data-pane="{tab}"]', timeout=8000)
        lb = pg.evaluate(LB_JS)
        res["lbtns"][tab] = lb
        if shots and tab == "contest":
            pg.evaluate("()=>{const e=document.querySelector('#hud .modal:not([hidden]) .pane[data-pane=\"contest\"] .lbtns button'); if(e) e.scrollIntoView({block:'center'});}")
            pg.wait_for_timeout(200)
            pg.screenshot(path=str(OUT / f"fix-{tag}-390-contest-tourney.png"))
        close_modal(pg)
    return res


def guard_case(browser, name, w, h, mobile, css, mode="classic", shot_prefix=None):
    out = {}
    for tagged in (False, True):
        ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, is_mobile=mobile, has_touch=mobile)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        if mode == "daily":
            pg.goto(BASE + "/?mode=daily", wait_until="load", timeout=30000)
            pg.wait_for_timeout(2500)
            if tagged:
                pg.add_style_tag(path=str(css))
                pg.wait_for_timeout(400)
            g = pg.evaluate("""() => {
              const matched = [];
              for (const s of document.styleSheets) { let rules; try { rules = s.cssRules; } catch(e){ continue; }
                const walk = (rs) => { for (const r of rs) { if (!r.selectorText && r.cssRules) { walk(r.cssRules); continue; } if (!r.selectorText) continue;
                  try { if (r.selectorText.includes('data-classic-skin') && document.querySelector(r.selectorText)) matched.push(r.selectorText); } catch(e){} } };
                walk(rules); }
              const b = getComputedStyle(document.body);
              return {skin: document.documentElement.getAttribute('data-classic-skin'), stage: document.documentElement.getAttribute('data-stage'), matched, bodyFont: b.fontSize, vw: innerWidth, vh: innerHeight};
            }""")
            out["with" if tagged else "base"] = g
            out.setdefault("errs", []).extend(errs)
            if tagged and shot_prefix:
                pg.screenshot(path=str(OUT / f"{shot_prefix}-daily-390.png"))
            ctx.close()
            continue
        enter_classic(pg, w, h)
        if tagged:
            pg.add_style_tag(path=str(css))
            pg.wait_for_timeout(400)
        if w > h:
            # 横屏（844×390）：本批所有新规则都在 @media (orientation: portrait) and (max-width: 640px)，
            # 媒体条件本身不命中；这里记录媒体查询结果 + 主舞台/主面板计算样式，base 与 with 必须逐字段相同。
            g = pg.evaluate("""() => {
              const mq = matchMedia('(orientation: portrait) and (max-width: 640px)');
              const cs = id => { const e=document.querySelector(id); if(!e) return null; const c=getComputedStyle(e); return {display:c.display, bg:c.backgroundColor, color:c.color, font:c.fontSize, minW:c.minWidth, minH:c.minHeight, flexWrap:c.flexWrap, overflow:c.overflow}; };
              return {skin:document.documentElement.getAttribute('data-classic-skin'), stage:document.documentElement.getAttribute('data-stage'), vw:innerWidth, vh:innerHeight, mediaPortrait640:mq.matches, left:cs('#left'), right:cs('#right'), cook:cs('#cook'), topbar:cs('#topbar'), injectedStyleTags:document.querySelectorAll('style').length};
            }""")
            # injected <style> count 属于注入手段本身，不参与 base/with 样式一致性比较
            g.pop("injectedStyleTags", None)
            out["with" if tagged else "base"] = g
            out.setdefault("errs", []).extend(errs)
            if tagged and shot_prefix:
                pg.screenshot(path=str(OUT / f"{shot_prefix}-{name}.png"))
            ctx.close()
            continue
        g = {}
        try:
            open_tab(pg, "collection")
            pg.wait_for_selector('#hud .modal:not([hidden]) .pane[data-pane="collection"]', timeout=8000)
            g["collection"] = pg.evaluate(GUARD_JS)
            close_modal(pg)
            open_tab(pg, "shop")
            pg.wait_for_selector('#hud .modal:not([hidden]) .pane[data-pane="shop"]', timeout=8000)
            pg.evaluate("()=>{const b=document.querySelector('#hud .modal:not([hidden]) [data-act=\"restart\"]'); if(b) b.scrollIntoView({block:'center'});}")
            pg.wait_for_timeout(300)
            g["shop"] = pg.evaluate(GUARD_JS)
            if tagged and shot_prefix:
                pg.screenshot(path=str(OUT / f"{shot_prefix}-{name}.png"))
            close_modal(pg)
        except Exception as e:
            g["error"] = str(e)
        out["with" if tagged else "base"] = g
        out.setdefault("errs", []).extend(errs)
        ctx.close()
    out["identical"] = out.get("base") == out.get("with")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--css", default=None)
    ap.add_argument("--tag", default="before")
    ap.add_argument("--mode", choices=["measure", "guards", "all"], default="all")
    ap.add_argument("--shots", action="store_true")
    ap.add_argument("--out", default=None, help="write UTF-8 JSON to this path instead of stdout")
    a = ap.parse_args()
    css_path = Path(a.css).resolve() if a.css else CSS

    result = {}
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        if a.mode in ("measure", "all"):
            ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1, is_mobile=True, has_touch=True)
            pg = ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            enter_classic(pg, 390, 844)
            if a.css:
                pg.add_style_tag(path=str(css_path))
                pg.wait_for_timeout(400)
            res = collect_measurements(pg, a.tag, a.shots)
            res["errors"] = errs
            result["measure_390"] = res
            ctx.close()
        if a.mode in ("guards", "all"):
            guards = {}
            guards["landscape-844x390"] = guard_case(b, "landscape-844x390", 844, 390, True, css_path, "classic", f"fix-{a.tag}-guard")
            guards["desktop-1440x900"] = guard_case(b, "desktop-1440x900", 1440, 900, False, css_path, "classic", f"fix-{a.tag}-guard")
            guards["daily-390x844"] = guard_case(b, "daily-390x844", 390, 844, True, css_path, "daily", f"fix-{a.tag}-guard")
            result["guards"] = guards
        b.close()
    text = json.dumps(result, ensure_ascii=False, indent=1)
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
    else:
        print(text)


if __name__ == "__main__":
    main()
