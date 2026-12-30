# -*- coding: utf-8 -*-
"""MB103′ 探针：P1446 手册展开保持 + 深层硬影/锁定态对比 + 竖屏/横屏/daily 守卫。"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "game" / "data" / "evidence" / "mb103-2026-12-29"


def enter_classic(pg, base, seed=11, open_shop=False):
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


def open_tab(pg, tab, first="recipe"):
    if pg.locator(f'#hud .modal:not([hidden]) .modalhd [data-tab2="{tab}"]').count() == 0:
        pg.locator(f'#bottombar [data-tab="{first}"]').click()
        pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=10000)
    pg.locator(f'.modalhd [data-tab2="{tab}"]').click()
    pg.wait_for_timeout(400)


MANUAL_SNAP = """() => {
  const vis = (e) => { const r=e.getBoundingClientRect(), c=getComputedStyle(e);
    return r.width>0 && r.height>0 && c.display!=='none' && c.visibility!=='hidden'; };
  const pane = Array.from(document.querySelectorAll('#hud .modal .pane')).find(vis);
  const d = pane ? Array.from(pane.querySelectorAll('details.mpage[data-manual]')).find(vis) : null;
  const mb = pane ? pane.closest('.modalbody') : null;
  const body = d ? d.querySelector('.mbody') : null;
  return {pane:pane?.dataset.pane||null, exists:!!d, id:d?.dataset.manual||'',
    open:!!d?.open, read:d?.hasAttribute('data-read')||false,
    mread:!!d?.querySelector('.mread'),
    bodyH:body?+body.getBoundingClientRect().height.toFixed(1):0,
    contentVisible:body && body.checkVisibility ? body.checkVisibility() : false,
    summaryH:d?+d.querySelector('summary').getBoundingClientRect().height.toFixed(1):0,
    mbSW:mb?.scrollWidth||0, mbCW:mb?.clientWidth||0,
    docSW:document.documentElement.scrollWidth, vw:innerWidth};
}"""

DEEP103_SNAP = """() => {
  const vis = (e) => { const r=e.getBoundingClientRect(), c=getComputedStyle(e);
    return r.width>0 && r.height>0 && c.display!=='none' && c.visibility!=='hidden'; };
  const pane = Array.from(document.querySelectorAll('#hud .modal .pane')).find(vis);
  const name = pane?.dataset.pane || null;
  const out = {pane:name};
  const shop = pane?.querySelector('.shopmap');
  if (shop) { const c=getComputedStyle(shop); out.shopmap={border:c.borderTopWidth+' '+c.borderTopStyle+' '+c.borderTopColor, shadow:c.boxShadow}; }
  const pcs = pane ? Array.from(pane.querySelectorAll('.ptree .pc')) : [];
  if (pcs.length) out.perk={count:pcs.length,
    notOn:pcs.filter(e=>!e.classList.contains('on')).length,
    on:pcs.filter(e=>e.classList.contains('on')).length,
    badNotOn:pcs.filter(e=>!e.classList.contains('on') && getComputedStyle(e).boxShadow!=='rgb(53, 34, 36) 3px 3px 0px 0px').map(e=>({t:(e.innerText||'').trim().slice(0,16),s:getComputedStyle(e).boxShadow})),
    oldShadow:pcs.filter(e=>getComputedStyle(e).boxShadow.includes('rgb(217, 199, 160)')).length,
    canShadow:pcs.filter(e=>e.classList.contains('can')).slice(0,1).map(e=>getComputedStyle(e).boxShadow),
    onShadow:pcs.filter(e=>e.classList.contains('on')).slice(0,1).map(e=>getComputedStyle(e).boxShadow)};
  const cards = pane ? Array.from(pane.querySelectorAll('.tcard')).filter(vis) : [];
  if (cards.length) {
    const notOn = cards.find(e=>!e.classList.contains('on'));
    const on = cards.find(e=>e.classList.contains('on'));
    const one = (e)=>{ if(!e) return null; const c=getComputedStyle(e); return {bg:c.backgroundColor,color:c.color,opacity:+c.opacity,fs:c.fontSize,border:c.borderTopWidth+' '+c.borderTopStyle+' '+c.borderTopColor}; };
    out.tcard={count:cards.length, notOn:one(notOn), on:one(on)};
  }
  const locks = pane ? Array.from(pane.querySelectorAll('.mmap .mcell.lock')).filter(vis) : [];
  if (locks.length) {
    const e=locks[0], c=getComputedStyle(e), t=e.querySelector('.mlock')||e.querySelector('b')||e, tc=getComputedStyle(t);
    out.lockCell={count:locks.length, bg:c.backgroundColor, color:c.color, opacity:+c.opacity, border:c.borderTopWidth+' '+c.borderTopStyle+' '+c.borderTopColor,
      textColor:tc.color, text:(t.innerText||'').trim().slice(0,20)};
  }
  return out;
}"""

LIGHT_SNAP = """() => {
  const st=document.querySelector('#stage').getBoundingClientRect();
  return {skin:document.documentElement.dataset.classicSkin,
    stage:{x:+st.x.toFixed(1),y:+st.y.toFixed(1),w:+st.width.toFixed(1),h:+st.height.toFixed(1)},
    portraitMQ:matchMedia('(orientation: portrait) and (max-width: 640px)').matches,
    dock:document.querySelector('#phone-dock')?.dataset.mode || null,
    docSW:document.documentElement.scrollWidth, vw:innerWidth};
}"""

PREFS_SNAP = """() => {
  const m=document.querySelector('#hud .prefmodal');
  const box=m?.querySelector('.prefbox');
  const shown=(e)=>!!e && getComputedStyle(e).display!=='none' && getComputedStyle(e).visibility!=='hidden' && e.getBoundingClientRect().width>0;
  if(!m || !box || !shown(m) || !shown(box)) return {visible:false};
  const one=(sel)=>{const e=m.querySelector(sel); if(!e) return null; const c=getComputedStyle(e); const r=e.getBoundingClientRect();
    return {bg:c.backgroundColor,color:c.color,border:c.borderTopWidth+' '+c.borderTopStyle+' '+c.borderTopColor,
      borderBottom:c.borderBottomWidth+' '+c.borderBottomStyle+' '+c.borderBottomColor,shadow:c.boxShadow,
      w:+r.width.toFixed(1),h:+r.height.toFixed(1)};};
  const boxC=getComputedStyle(box);
  return {visible:true, box:{bg:boxC.backgroundColor,color:boxC.color,border:boxC.borderTopWidth+' '+boxC.borderTopStyle+' '+boxC.borderTopColor,shadow:boxC.boxShadow},
    hd:one('.prefhd'),title:one('.prefhd .dttl'),mclose:one('.prefhd .mclose'),val:one('.prefval'),
    reset:one('.prefrow.prefreset .prefval'),closeBtn:one('.prefclose'),help:one('.prefhelp'),
    rows:m.querySelectorAll('.prefrow').length,buttons:m.querySelectorAll('button').length,
    docSW:document.documentElement.scrollWidth,vw:innerWidth};
}"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4267/")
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

        # ---------- 桌面 1440×900 ----------
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        pg = ctx.new_page()
        hook(pg, "desktop")
        enter_classic(pg, args.url)
        open_tab(pg, "collection")

        before = pg.evaluate(MANUAL_SNAP)
        pg.locator('#hud .modal .pane[data-pane="collection"] details.mpage[data-manual] > summary').first.click()
        pg.wait_for_timeout(500)
        first = pg.evaluate(MANUAL_SNAP)
        pg.screenshot(path=str(out / "mb103-desktop-manual-open-1440.png"))
        add("d01_desktop_manual_first_toggle_stays_open_and_marks_read",
            before.get("pane") == "collection" and before.get("exists") and not before["open"] and not before["read"]
            and first.get("id") == before.get("id") and first["open"] and first["read"] and first["mread"]
            and first["bodyH"] > 10 and first["contentVisible"] and not before["contentVisible"],
            {"before": before, "first": first})

        pg.locator('#hud .modal .pane[data-pane="collection"] details.mpage[data-manual] > summary').first.click()
        pg.wait_for_timeout(400)
        closed = pg.evaluate(MANUAL_SNAP)
        pg.locator('#hud .modal .pane[data-pane="collection"] details.mpage[data-manual] > summary').first.click()
        pg.wait_for_timeout(400)
        again = pg.evaluate(MANUAL_SNAP)
        add("d02_desktop_manual_close_keeps_read_and_reopen_stays_open",
            not closed["open"] and closed["read"] and not closed["contentVisible"]
            and again["open"] and again["read"] and again["contentVisible"] and again["bodyH"] > 10,
            {"closed": closed, "again": again})

        open_tab(pg, "shop")
        shop = pg.evaluate(DEEP103_SNAP)
        pg.screenshot(path=str(out / "mb103-desktop-shop-map-1440.png"))
        add("d03_shop_map_uses_v5_ink_edge_and_hard_shadow",
            shop.get("pane") == "shop" and bool(shop.get("shopmap"))
            and shop["shopmap"]["border"] == "2px solid rgb(23, 24, 32)"
            and "rgb(53, 34, 36) 4px 4px 0px 0px" in shop["shopmap"]["shadow"]
            and "rgba(47, 33, 24" not in shop["shopmap"]["shadow"],
            shop)

        open_tab(pg, "perk")
        perk = pg.evaluate(DEEP103_SNAP)
        pg.screenshot(path=str(out / "mb103-desktop-perk-tree-1440.png"))
        p = perk.get("perk") or {}
        add("d04_perk_tree_uses_v5_hard_shadow_no_old_sand",
            perk.get("pane") == "perk" and p.get("count", 0) >= 12 and p.get("notOn", 0) >= 1
            and len(p.get("badNotOn", [])) == 0 and p.get("oldShadow") == 0
            and all(x == "rgb(53, 34, 36) 3px 3px 0px 0px" for x in p.get("canShadow", [])),
            perk)

        open_tab(pg, "collection")
        coll = pg.evaluate(DEEP103_SNAP)
        tcard = (coll.get("tcard") or {}).get("notOn") or {}
        cell = coll.get("lockCell") or {}
        add("d05_locked_collection_states_are_full_opacity",
            coll.get("pane") == "collection" and bool(coll.get("tcard")) and bool(coll.get("lockCell"))
            and tcard.get("opacity") == 1 and tcard.get("bg") == "rgb(251, 240, 205)" and tcard.get("color") == "rgb(122, 74, 54)"
            # 批 MB107′：锁定图卡由旧虚线改为 V5 实线木框（classic-v5-residual.css）；锁态语义仍在
            and "solid" in tcard.get("border", "") and "rgb(122, 74, 54)" in tcard.get("border", "")
            and cell.get("opacity") == 1 and cell.get("bg") == "rgb(244, 228, 188)"
            and cell.get("textColor") == "rgb(122, 74, 54)" and cell.get("count", 0) >= 1,
            {"tcard": coll.get("tcard"), "lockCell": cell})

        pg.locator('#hud .modal:not(.prefmodal) .mclose').click()
        pg.wait_for_timeout(350)
        pg.locator('#hud [data-prefs]').click()
        pg.wait_for_selector('#hud .prefmodal .prefbox', state='visible', timeout=10000)
        pg.wait_for_timeout(350)
        prefs = pg.evaluate(PREFS_SNAP)
        pg.screenshot(path=str(out / "mb103-desktop-prefs-1440.png"))
        hd, val, reset, close_btn, helpt, title = (prefs.get(k) or {} for k in ("hd", "val", "reset", "closeBtn", "help", "title"))
        add("d06_desktop_prefs_uses_v5_ledger_shell_and_paper_buttons",
            prefs.get("visible") is True
            and prefs["box"]["bg"] == "rgb(251, 240, 205)" and prefs["box"]["border"] == "3px solid rgb(23, 24, 32)"
            and hd.get("bg") == "rgb(38, 48, 60)" and hd.get("color") == "rgb(244, 228, 188)" and hd.get("borderBottom") == "3px solid rgb(215, 163, 67)"
            and title.get("color") == "rgb(255, 230, 169)"
            and val.get("bg") == "rgb(255, 248, 230)" and val.get("color") == "rgb(23, 24, 32)"
            and val.get("border") == "2px solid rgb(23, 24, 32)" and "rgb(53, 34, 36) 2px 2px" in val.get("shadow", "")
            and reset.get("bg") == "rgb(157, 47, 49)" and reset.get("color") == "rgb(255, 230, 169)"
            and close_btn.get("bg") == "rgb(215, 163, 67)" and close_btn.get("color") == "rgb(23, 24, 32)"
            and "rgb(53, 34, 36) 3px 3px" in close_btn.get("shadow", "")
            and helpt.get("bg") == "rgb(244, 228, 188)" and helpt.get("color") == "rgb(38, 48, 60)"
            and prefs.get("rows", 0) >= 10 and prefs.get("buttons", 0) >= 12 and prefs.get("docSW", 9999) <= 1440,
            prefs)
        pg.locator('#hud .prefmodal [data-prefs-close]').click()
        pg.wait_for_timeout(350)
        closed_prefs = pg.evaluate("() => { const m=document.querySelector('#hud .prefmodal'); return {hidden:m?.hidden===true || getComputedStyle(m).display==='none', stageW:+document.querySelector('#stage').getBoundingClientRect().width.toFixed(1)}; }")
        add("d07_desktop_prefs_close_really_closes_keeps_stage",
            closed_prefs.get("hidden") is True and abs(closed_prefs.get("stageW", 0) - 1200) <= 1.5,
            closed_prefs)
        ctx.close()

        # ---------- 手机竖屏 390×844：手册展开 + 切页签后仍展开 + 收起 ----------
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1,
                                  is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        hook(pg, "portrait-390")
        enter_classic(pg, args.url, open_shop=True)
        pg.locator('#bottombar [data-tab="recipe"]').click()
        pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=10000)
        pg.wait_for_timeout(350)
        pg.locator('.modalhd [data-tab2="collection"]').click()
        pg.wait_for_timeout(450)
        p0 = pg.evaluate(MANUAL_SNAP)
        pg.locator('#hud .modal .pane[data-pane="collection"] details.mpage[data-manual] > summary').first.click()
        pg.wait_for_timeout(500)
        p1 = pg.evaluate(MANUAL_SNAP)
        pg.screenshot(path=str(out / "mb103-portrait-manual-open-390.png"))
        pg.locator('.modalhd [data-tab2="staff"]').click()
        pg.wait_for_timeout(350)
        pg.locator('.modalhd [data-tab2="collection"]').click()
        pg.wait_for_timeout(450)
        p2 = pg.evaluate(MANUAL_SNAP)
        pg.locator('#hud .modal .pane[data-pane="collection"] details.mpage[data-manual] > summary').first.click()
        pg.wait_for_timeout(400)
        p3 = pg.evaluate(MANUAL_SNAP)
        add("m01_portrait_manual_stays_open_across_tab_and_closes_clean",
            p0.get("pane") == "collection" and not p0["open"]
            and p1["open"] and p1["read"] and p1["contentVisible"] and p1["bodyH"] > 10
            and p2["id"] == p1["id"] and p2["open"] and p2["read"] and p2["contentVisible"] and p2["bodyH"] > 10
            and not p3["open"] and p3["read"] and not p3["contentVisible"],
            {"before": p0, "afterOpen": p1, "afterTabSwitch": p2, "afterClose": p3})
        add("m02_portrait_open_manual_no_horizontal_overflow",
            p1["mbSW"] <= p1["mbCW"] + 1 and p1["docSW"] <= 390 and p1["summaryH"] >= 43.5,
            {"mbSW": p1["mbSW"], "mbCW": p1["mbCW"], "docSW": p1["docSW"], "summaryH": p1["summaryH"]})
        ctx.close()

        # ---------- 手机横屏 844×390：舞台守卫 + 手艺树硬影 ----------
        ctx = browser.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1,
                                  is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        hook(pg, "landscape-844")
        enter_classic(pg, args.url, open_shop=True)
        land = pg.evaluate(LIGHT_SNAP)
        if pg.evaluate("()=>document.body.classList.contains('dock-collapsed')"):
            pg.locator("#phone-dock [data-dock-toggle]").click()
            pg.wait_for_timeout(250)
        pg.locator('#phone-dock [data-tab="recipe"]').click()
        pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=10000)
        pg.wait_for_timeout(350)
        pg.locator('.modalhd [data-tab2="perk"]').click()
        pg.wait_for_timeout(400)
        lperk = pg.evaluate(DEEP103_SNAP)
        lp = lperk.get("perk") or {}
        pg.screenshot(path=str(out / "mb103-landscape-perk-844x390.png"))
        add("g01_landscape_guard_and_perk_hard_shadow",
            land.get("skin") == "v5" and abs(land["stage"]["w"] - 844) <= 1.5 and abs(land["stage"]["h"] - 390) <= 1.5
            and land.get("portraitMQ") is False and land.get("dock") == "strip" and land.get("docSW") <= 844
            and lperk.get("pane") == "perk" and lp.get("count", 0) >= 12 and lp.get("oldShadow") == 0
            and len(lp.get("badNotOn", [])) == 0,
            {"land": land, "perk": lp})
        ctx.close()

        # ---------- daily 390×844 不被经典皮肤命中 ----------
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1,
                                  is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        hook(pg, "daily-390")
        pg.goto(f"{args.url.rstrip('/')}/?mode=daily&seed=11", wait_until="load", timeout=30000)
        pg.wait_for_selector("#stage", timeout=15000)
        pg.wait_for_timeout(1200)
        d = pg.evaluate("""() => ({skin:document.documentElement.getAttribute('data-classic-skin'), entry:!!document.querySelector('.sitecard, [data-site], .daily-shell'), cstep:document.querySelectorAll('.cstep').length, modalPane:document.querySelectorAll('#hud .modal .pane').length})""")
        add("g02_daily_not_hit_by_classic_mb103_rules",
            d["skin"] is None and d["entry"] and d["cstep"] == 0 and d["modalPane"] == 0, d)
        ctx.close()
        browser.close()

    add("z_no_page_or_console_errors", not errors, {"errors": errors})
    ok = all(c["ok"] for c in checks) and not errors
    result = {"ok": ok, "url": args.url, "checks": checks, "errors": errors}
    (out / "mb103-probe.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"RESULT ok={ok} checks={sum(1 for c in checks if c['ok'])}/{len(checks)} errors={len(errors)}")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
