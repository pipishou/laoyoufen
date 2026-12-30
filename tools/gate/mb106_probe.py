# -*- coding: utf-8 -*-
"""MB106′ 真界面探针：classic 今日牌只读预告（桌面/竖屏/横屏）+ S2 顶栏回读 + daily 隔离。"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "game" / "data" / "evidence" / "mb106-2026-12-30"
EXPECTED_IDS = ["open_regular", "sour_up", "supplier_basket"]
EXPECTED_NAMES = ["照常开门", "酸笋发酵拨到 60", "跟料商多留一筐"]


def hook(page, bucket):
    def on_error(exc):
        bucket.append(f"pageerror: {exc}")

    def on_console(msg):
        url = (msg.location or {}).get("url") or ""
        if msg.type == "error" and "/laoyou-api/" not in url:
            bucket.append(f"console: {msg.text}")

    page.on("pageerror", on_error)
    page.on("console", on_console)


def enter_classic(pg, base, seed=11):
    pg.goto(f"{base.rstrip('/')}/?mode=classic&seed={seed}", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(700)


def open_shop(pg):
    pg.locator("[data-openpill]").first.click()
    pg.wait_for_function("()=>window.__laoyou?.state?.phase==='open'", timeout=10000)
    pg.wait_for_timeout(450)


def wait_overlay(pg, visible=True):
    pg.wait_for_function(
        """(vis)=>{const o=document.querySelector('.todaycards-overlay');
        if(!vis) return !o || o.hidden || getComputedStyle(o).display==='none';
        const d=o&&o.querySelector('.todaycards-dialog');
        return !!d && !o.hidden && getComputedStyle(o).display!=='none' && d.getBoundingClientRect().width>0;}""",
        arg=visible,
        timeout=10000,
    )


OVERLAY_SNAP = """() => {
  const o=document.querySelector('.todaycards-overlay');
  if(!o) return {exists:false};
  const d=o.querySelector('.todaycards-dialog');
  const cs=d?getComputedStyle(d):null;
  const r=d?d.getBoundingClientRect():null;
  const body=o.querySelector('.todaycards-body');
  const close=o.querySelector('.todaycards-close');
  const cr=close?close.getBoundingClientRect():null;
  const cards=[...o.querySelectorAll('.todaycards-card')].map(c=>({
    id:c.dataset.cardId||'', avail:c.dataset.available||'',
    name:(c.querySelector('.todaycards-card-name')?.innerText||'').trim(),
    badge:(c.querySelector('.todaycards-badge')?.innerText||'').trim(),
    stake:(c.querySelector('.todaycards-card-stake')?.innerText||'').trim(),
    buttons:c.querySelectorAll('button,[role=button]').length,
  }));
  const triggers=[...document.querySelectorAll('[data-today-open]')].map(e=>({
    kind:e.className, text:(e.innerText||'').trim(),
    expanded:e.getAttribute('aria-expanded'), hidden:!e.getClientRects().length,
  }));
  return {exists:true, visible:!o.hidden&&getComputedStyle(o).display!=='none',
    overlay: (()=>{const r=o.getBoundingClientRect();return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1)};})(),
    dialog:r?{x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1)}:null,
    bg:cs?cs.backgroundColor:'', border:cs?cs.borderTopWidth+' '+cs.borderTopStyle+' '+cs.borderTopColor:'',
    ariaModal:d?d.getAttribute('aria-modal'):null,
    title:(o.querySelector('.todaycards-title')?.innerText||'').trim(),
    notice:(o.querySelector('.todaycards-notice')?.innerText||'').trim(),
    cards, cardCount:cards.length,
    allCardButtons:cards.reduce((n,c)=>n+c.buttons,0),
    buttonsInOverlay:o.querySelectorAll('button').length,
    buttonClasses:[...o.querySelectorAll('button')].map(b=>b.className),
    empty:(o.querySelector('.todaycards-empty')?.innerText||'').trim(),
    close:cr?{w:+cr.width.toFixed(1),h:+cr.height.toFixed(1)}:null,
    body:body?{sw:body.scrollWidth,cw:body.clientWidth,sh:body.scrollHeight,ch:body.clientHeight}:null,
    vw:innerWidth,vh:innerHeight,docSW:document.documentElement.scrollWidth,triggers};
}"""

ENTRY_SNAP = """(sel) => {
  const e=document.querySelector(sel); if(!e) return null;
  const r=e.getBoundingClientRect(), c=getComputedStyle(e);
  return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),
    display:c.display, visibility:c.visibility, bg:c.backgroundColor, color:c.color,
    border:c.borderTopWidth+' '+c.borderTopStyle+' '+c.borderTopColor,
    text:(e.innerText||'').trim(), parent:(e.closest('.pd-row')?.className||''),
    inTopbar:!!e.closest('#topbar'), inDock:!!e.closest('#phone-dock'), inDatahud:!!e.closest('#datahud')};
}"""


def three_cards_ok(snap):
    cards = snap.get("cards") or []
    return (
        snap.get("visible") is True
        and snap.get("title") == "今日牌 · 只看"
        and snap.get("notice") == "classic 只预告 · 不可点打"
        and snap.get("ariaModal") == "true"
        and len(cards) == 3
        and [c.get("id") for c in cards] == EXPECTED_IDS
        and [c.get("name") for c in cards] == EXPECTED_NAMES
        and all(c.get("avail") == "1" and c.get("badge") == "可执行" and c.get("stake") for c in cards)
        and snap.get("allCardButtons") == 0
        and snap.get("buttonsInOverlay") == 1
        and snap.get("buttonClasses") == ["todaycards-close"]
        and snap.get("empty") == ""
        and (snap.get("body") or {}).get("sw") is not None
        and (snap.get("body") or {}).get("sw") <= (snap.get("body") or {}).get("cw", -1) + 1
    )


def fit_ok(snap, vw, vh):
    d = snap.get("dialog") or {}
    return (
        d.get("x", -1) >= -1
        and d.get("y", -1) >= -1
        and d.get("x", 1e9) + d.get("w", 0) <= vw + 1
        and d.get("y", 1e9) + d.get("h", 0) <= vh + 1
        and snap.get("docSW", 9999) <= vw + 1
        and (snap.get("close") or {}).get("w", 0) >= 44
        and (snap.get("close") or {}).get("h", 0) >= 44
    )


def close_by_button(pg):
    pg.locator(".todaycards-overlay .todaycards-close").click()
    wait_overlay(pg, False)
    pg.wait_for_timeout(150)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:4270/")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()
    base = args.url.rstrip("/")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    checks = []
    errors = []

    def add(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})
        print(("PASS " if ok else "FAIL ") + cid + " " + json.dumps(detail, ensure_ascii=False)[:600])

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)

        # ---------- 桌面 1440×900 ----------
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        pg = ctx.new_page()
        hook(pg, errors)
        enter_classic(pg, base)
        entry = pg.evaluate(ENTRY_SNAP, "#todaycards [data-today-open]")
        add(
            "d01_desktop_today_entry_v5_and_clickable",
            entry and entry["text"] == "今日牌" and entry["w"] >= 44 and entry["h"] >= 34
            and entry["bg"] == "rgb(38, 48, 60)" and entry["border"].startswith("2px solid")
            and entry["inTopbar"] and entry["display"] != "none",
            entry,
        )
        pg.locator("#todaycards [data-today-open]").click()
        wait_overlay(pg, True)
        prep = pg.evaluate(OVERLAY_SNAP)
        add(
            "d02_desktop_prep_shows_honest_reason_no_fake_cards",
            prep["visible"] and prep["title"] == "今日牌 · 只看"
            and prep["notice"] == "classic 只预告 · 不可点打"
            and prep["cardCount"] == 0 and "还没开门营业" in prep["empty"]
            and prep["allCardButtons"] == 0 and prep["buttonsInOverlay"] == 1
            and prep["triggers"] and all(t["expanded"] == "true" for t in prep["triggers"]),
            {"title": prep["title"], "notice": prep["notice"], "cards": prep["cardCount"], "empty": prep["empty"]},
        )
        pg.screenshot(path=str(out / "mb106-desktop-prep.png"))
        close_by_button(pg)
        closed = pg.evaluate(OVERLAY_SNAP)
        add(
            "d03_desktop_close_button_restores_state",
            not closed["visible"] and all(t["expanded"] == "false" for t in closed["triggers"]),
            {"visible": closed["visible"], "triggers": closed["triggers"]},
        )
        open_shop(pg)
        pg.locator("#todaycards [data-today-open]").click()
        wait_overlay(pg, True)
        cards_d = pg.evaluate(OVERLAY_SNAP)
        pg.screenshot(path=str(out / "mb106-desktop-open-cards.png"))
        add("d04_desktop_open_three_real_cards_readonly", three_cards_ok(cards_d), cards_d)
        add("d05_desktop_dialog_fits_viewport", fit_ok(cards_d, 1440, 900) and cards_d["bg"] == "rgb(251, 240, 205)", {"dialog": cards_d["dialog"], "bg": cards_d["bg"], "close": cards_d["close"], "body": cards_d["body"]})
        pg.keyboard.press("Escape")
        wait_overlay(pg, False)
        esc = pg.evaluate(OVERLAY_SNAP)
        focus = pg.evaluate("()=>({tag:document.activeElement?.tagName||'', today:!!document.activeElement?.closest?.('#todaycards')})")
        add("d06_desktop_escape_closes_and_returns_focus", not esc["visible"] and all(t["expanded"] == "false" for t in esc["triggers"]) and focus["today"], {"visible": esc["visible"], "focus": focus})
        s2 = pg.evaluate("""()=>{const s=window.__laoyou.state;const g=(sel)=>document.querySelector(sel)?.innerText?.trim()||'';
          return {cash:g('[data-cash]'), rev:g('[data-rev]'), target:g('[data-target]'), grade:g('[data-grade]'),
            stateCash:s.cash, stateMonthRevenue:s.monthRevenue, stateMonthTarget:s.monthTarget, stateGrade:s.gradeLevel,
            dataCash:document.querySelector('#datahud [data-cash]')?.innerText?.trim()||''};}""")
        add(
            "d07_topbar_s2_workbench_values_still_match_state",
            s2["cash"] == "¥15,000" and s2["rev"] == "0" and s2["target"] == "¥21,000" and s2["grade"] == "0"
            and s2["stateCash"] == 15000 and s2["stateMonthRevenue"] == 0 and s2["stateMonthTarget"] == 21000,
            s2,
        )
        ctx.close()

        # ---------- 手机竖屏 390×844 ----------
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        hook(pg, errors)
        enter_classic(pg, base)
        open_shop(pg)
        top_hidden = pg.evaluate("()=>getComputedStyle(document.querySelector('#todaycards')).display")
        pg.locator("[data-hud-data]").click()
        pg.wait_for_function("()=>{const h=document.querySelector('#datahud');return h&&!h.hidden&&getComputedStyle(h).display!=='none';}", timeout=8000)
        fb = pg.evaluate(ENTRY_SNAP, "#datahud [data-today-open]")
        add(
            "p01_portrait_topbar_entry_hidden_and_datahud_fallback_44",
            top_hidden == "none" and fb and fb["text"] == "今日牌" and fb["h"] >= 43.5 and fb["w"] >= 44 and fb["inDatahud"],
            {"topbarDisplay": top_hidden, "fallback": fb},
        )
        pg.locator("#datahud [data-today-open]").click()
        wait_overlay(pg, True)
        cards_p = pg.evaluate(OVERLAY_SNAP)
        pg.screenshot(path=str(out / "mb106-portrait-cards.png"))
        add("p02_portrait_shows_three_real_cards", three_cards_ok(cards_p), cards_p)
        add("p03_portrait_dialog_fits_viewport", fit_ok(cards_p, 390, 844), {"dialog": cards_p["dialog"], "close": cards_p["close"], "body": cards_p["body"]})
        pg.keyboard.press("Escape")
        wait_overlay(pg, False)
        pclosed = pg.evaluate(OVERLAY_SNAP)
        add("p04_portrait_escape_closes", not pclosed["visible"] and all(t["expanded"] == "false" for t in pclosed["triggers"]), {"visible": pclosed["visible"], "triggers": pclosed["triggers"]})
        ctx.close()

        # ---------- 手机横屏 844×390 ----------
        ctx = browser.new_context(viewport={"width": 844, "height": 390}, is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        hook(pg, errors)
        enter_classic(pg, base)
        dock_before = pg.evaluate("""()=>({mode:document.querySelector('#phone-dock')?.dataset.mode||'',
          collapsed:document.body.classList.contains('dock-collapsed'),
          topToday:document.querySelectorAll('#topbar [data-today-open]').length,
          dockToday:document.querySelectorAll('#phone-dock [data-today-open]').length,
          dockH:document.querySelector('#phone-dock')?.getBoundingClientRect().height||0,
          stage:(()=>{const r=document.querySelector('#stage').getBoundingClientRect();return {w:+r.width.toFixed(1),h:+r.height.toFixed(1)}})()})""")
        pg.locator("#phone-dock [data-dock-toggle]").click()
        pg.wait_for_timeout(350)
        entry_l = pg.evaluate(ENTRY_SNAP, "#phone-dock [data-today-open]")
        dock_after = pg.evaluate("""()=>({mode:document.querySelector('#phone-dock')?.dataset.mode||'',
          collapsed:document.body.classList.contains('dock-collapsed'),
          dockH:document.querySelector('#phone-dock')?.getBoundingClientRect().height||0,
          stage:(()=>{const r=document.querySelector('#stage').getBoundingClientRect();return {w:+r.width.toFixed(1),h:+r.height.toFixed(1)}})()})""")
        add(
            "l01_landscape_entry_moves_to_dock_and_reaches_44px",
            dock_before["mode"] == "strip" and dock_before["topToday"] == 0 and dock_before["dockToday"] == 1
            and dock_before["collapsed"] and entry_l and entry_l["inDock"] and entry_l["parent"] == "pd-row pd-speed"
            and entry_l["w"] >= 44 and entry_l["h"] >= 43.5 and not dock_after["collapsed"]
            and abs(dock_after["stage"]["w"] - 844) <= 1.5 and abs(dock_after["stage"]["h"] - 390) <= 1.5,
            {"before": dock_before, "after": dock_after, "entry": entry_l},
        )
        pg.locator("#phone-dock [data-today-open]").click()
        wait_overlay(pg, True)
        prep_l = pg.evaluate(OVERLAY_SNAP)
        add(
            "l02_landscape_prep_shows_honest_reason",
            prep_l["visible"] and prep_l["cardCount"] == 0 and "还没开门营业" in prep_l["empty"]
            and prep_l["notice"] == "classic 只预告 · 不可点打" and prep_l["buttonsInOverlay"] == 1,
            {"empty": prep_l["empty"], "notice": prep_l["notice"]},
        )
        close_by_button(pg)
        pg.locator("#phone-dock [data-openpill]").click()
        pg.wait_for_function("()=>window.__laoyou?.state?.phase==='open'", timeout=10000)
        pg.wait_for_timeout(450)
        pg.locator("#phone-dock [data-today-open]").click()
        wait_overlay(pg, True)
        cards_l = pg.evaluate(OVERLAY_SNAP)
        pg.screenshot(path=str(out / "mb106-landscape-cards.png"))
        add("l03_landscape_open_three_real_cards", three_cards_ok(cards_l), cards_l)
        add("l04_landscape_dialog_fits_and_close_44px", fit_ok(cards_l, 844, 390), {"dialog": cards_l["dialog"], "close": cards_l["close"], "body": cards_l["body"]})
        close_by_button(pg)
        end_l = pg.evaluate("""()=>{const o=document.querySelector('.todaycards-overlay');const d=document.querySelector('#phone-dock');
          return {overlayVisible:!!o&&!o.hidden&&getComputedStyle(o).display!=='none',dockMode:d?.dataset.mode||'',
            dockH:d?.getBoundingClientRect().height||0,collapsed:document.body.classList.contains('dock-collapsed'),
            stage:(()=>{const r=document.querySelector('#stage').getBoundingClientRect();return {w:+r.width.toFixed(1),h:+r.height.toFixed(1)}})()};}""")
        add(
            "l05_landscape_close_keeps_dock_usable_and_stage_full",
            not end_l["overlayVisible"] and end_l["dockMode"] == "strip" and end_l["dockH"] > 50
            and not end_l["collapsed"] and abs(end_l["stage"]["w"] - 844) <= 1.5 and abs(end_l["stage"]["h"] - 390) <= 1.5,
            end_l,
        )
        ctx.close()

        # ---------- daily 1440×900 隔离 ----------
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        pg = ctx.new_page()
        hook(pg, errors)
        pg.goto(f"{base}/?mode=daily&seed=11", wait_until="load", timeout=30000)
        pg.wait_for_selector("#stage", timeout=15000)
        pg.wait_for_timeout(900)
        daily = pg.evaluate("""()=>({skin:document.documentElement.getAttribute('data-classic-skin'),
          stage:!!document.querySelector('#stage'), site:!!document.querySelector('.sitecard,[data-site]'),
          todayNodes:document.querySelectorAll('#todaycards,[data-today-open],.todaycards-overlay,.todaycards-trigger').length})""")
        add(
            "n01_daily_not_hit_by_todaycards",
            daily["skin"] is None and daily["stage"] and daily["todayNodes"] == 0,
            daily,
        )
        ctx.close()
        browser.close()

    add("z_no_page_or_console_errors", not errors, {"errors": errors})
    ok = all(c["ok"] for c in checks) and not errors
    result = {"ok": ok, "url": args.url, "checks": checks, "errors": errors}
    (out / "mb106-probe.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"RESULT ok={ok} checks={sum(1 for c in checks if c['ok'])}/{len(checks)} errors={len(errors)}")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
