# -*- coding: utf-8 -*-
"""MB108′ 真界面探针：P1449 店铺图例硬框、P1432 剩余 VM 接线、P1431 四料手操入口面板（桌面/竖屏/横屏）与 daily 守卫。"""
from __future__ import annotations

import argparse
import datetime
import json
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "game" / "data" / "evidence" / "mb108-2026-12-30"
ORDER = ["soup.sourbamboo", "soup.douchi", "soup.garlic", "soup.chili"]
NAMES = ["酸笋", "豆豉", "蒜米", "辣椒酱"]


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


def hook(pg, bucket):
    pg.on("pageerror", lambda e: bucket.append("pageerror: " + str(e)))

    def on_console(m):
        if m.type != "error":
            return
        loc = m.location or {}
        url = str(loc.get("url") or "")
        if "/laoyou-api/" in url or "/laoyou-api/" in m.text:
            return
        bucket.append("console: " + m.text + " @ " + url)

    pg.on("console", on_console)


COOK_SNAP = """() => {
  const q=s=>document.querySelector(s);
  const box=e=>{ if(!e) return null; const r=e.getBoundingClientRect(); const c=getComputedStyle(e); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),right:+r.right.toFixed(1),bottom:+r.bottom.toFixed(1),display:c.display,visibility:c.visibility}; };
  const dlg=q('#cookmanual-dialog'); const ov=q('.cookmanual-overlay');
  const inDlg=d=>d?d.hidden:null;
  return {
    skin: document.documentElement.dataset.classicSkin || null,
    docSW: document.documentElement.scrollWidth, vw: innerWidth, vh: innerHeight,
    cookSlot: box(q('#cook > #cookmanual')),
    cookTrig: box(q('#cook > #cookmanual .cookmanual-trigger')),
    topTrig: box(q('#topbar #cookmanual')),
    dockTrig: box(q('#phone-dock .cookmanual-trigger')),
    dockRow: (q('#phone-dock .cookmanual-trigger')||{closest:()=>null}).closest?.('.pd-row')?.className || null,
    fb: box(q('#datahud .cookmanual-data-trigger')),
    overlayExists: !!ov, overlayHidden: ov ? ov.hidden : null,
    dialogHidden: inDlg(dlg),
    dialog: dlg ? {sw:dlg.scrollWidth,cw:dlg.clientWidth,sh:dlg.scrollHeight,ch:dlg.clientHeight,status:dlg.dataset.status,canTap:dlg.dataset.canTap,bg:getComputedStyle(dlg).backgroundColor,border:getComputedStyle(dlg).borderTopWidth+' '+getComputedStyle(dlg).borderTopStyle+' '+getComputedStyle(dlg).borderTopColor,box:box(dlg)} : null,
    title: (q('#cookmanual-title')||{}).textContent||'',
    notice: (q('#cookmanual-notice')||{}).textContent||'',
    status: (q('#cookmanual-dialog .cookmanual-status')||{}).textContent||'',
    progress: q('#cookmanual-dialog .cookmanual-progress') ? q('#cookmanual-dialog .cookmanual-progress').getAttribute('aria-valuenow') : null,
    fill: q('.cookmanual-progress-fill') ? q('.cookmanual-progress-fill').style.width : null,
    verdict: (q('.cookmanual-verdict')||{}).textContent||'',
    verdictHidden: q('.cookmanual-verdict') ? q('.cookmanual-verdict').hidden : null,
    feedback: (q('.cookmanual-feedback')||{}).textContent||'',
    close: box(q('.cookmanual-close')),
    btns: [...document.querySelectorAll('#cookmanual-dialog [data-cook-manual]')].map(b=>{const r=b.getBoundingClientRect();return {id:b.dataset.cookManual,name:(b.querySelector('.cookmanual-btn-name')||{}).textContent||'',st:(b.querySelector('.cookmanual-btn-state')||{}).textContent||'',state:b.dataset.state,disabled:b.disabled,aria:b.getAttribute('aria-pressed'),box:{w:+r.width.toFixed(1),h:+r.height.toFixed(1)},sw:b.scrollWidth,cw:b.clientWidth};}),
    active: document.activeElement ? (document.activeElement.className||'') : '',
    expanded: (q('[data-cookmanual-open]')||{getAttribute:()=>null}).getAttribute?.('aria-expanded') ?? null,
    prepPill: box(q('#topbar [data-openpill]')),
    cookSteps: document.querySelectorAll('#cook .cookstage [data-cook-step]').length,
    cookLbls: document.querySelectorAll('#cook .cookstage [data-cook-lbl]').length,
  };
}"""

LEGEND_SNAP = """() => {
  const pane=document.querySelector('#hud .modal .pane[data-pane="shop"]');
  if(!pane) return {found:false};
  pane.scrollIntoView({block:'start'});
  const lg=pane.querySelector('.smlegend'); if(!lg) return {found:true,legend:false};
  const cs=getComputedStyle(lg); const r=lg.getBoundingClientRect();
  const sw=[...lg.querySelectorAll('.smk')].map(e=>{const c=getComputedStyle(e); const b=e.getBoundingClientRect(); return {cls:e.className,text:e.textContent,bg:c.backgroundColor,shadow:c.boxShadow,w:+b.width.toFixed(1),h:+b.height.toFixed(1),ow:e.offsetWidth,oh:e.offsetHeight};});
  return {found:true,legend:true,color:cs.color,bg:getComputedStyle(pane).backgroundColor,text:lg.innerText,h:+r.height.toFixed(1),swatches:sw.length,sample:sw};
}"""

S2_SNAP = """() => {
  const t=s=>{const e=document.querySelector(s); return e ? (e.textContent||'').trim() : null;};
  const s=window.__laoyou && window.__laoyou.state ? window.__laoyou.state : null;
  const bars=[...document.querySelectorAll('#left [data-trend]')].map(e=>({w:e.style.width,cls:e.className}));
  const pcts=[...document.querySelectorAll('#left [data-trendpct]')].map(e=>e.textContent);
  return {
    hasState: !!s,
    state:s?{cash:s.cash,monthRevenue:s.monthRevenue,monthTarget:s.monthTarget,gradeLevel:s.gradeLevel,day:s.day,month:s.month,connectCode:s.connectCode,hasCook:Object.prototype.hasOwnProperty.call(s,'cook')}:null,
    year:t('#topbar .date .year')||t('[data-year]'), month:t('[data-month]'), day:t('[data-day]'), clock:t('[data-clock]')||t('#topbar .clock'),
    pdate:t('[data-pdate]'),
    cash:t('[data-cash]'), rev:t('[data-rev]'), target:t('[data-target]'), grade:t('[data-grade]'),
    gradeChip:(()=>{const e=document.querySelector('#right .chip.grade, #topbar .chip.grade'); return e?{text:e.textContent.trim(),cls:e.className,title:e.getAttribute('title')||''}:null;})(),
    code:t('[data-code]'), total:t('[data-total]'), tasteGrade:t('[data-taste-grade]'), subs:t('[data-subs]'), econ:t('[data-econ]'),
    dataFrenzy:t('[data-data-frenzy]'), bars, pcts,
    cust:[...document.querySelectorAll('#right .cust')].map(e=>({title:e.getAttribute('title')||'',cls:e.className})),
    rightText:(document.querySelector('#right')||{innerText:''}).innerText,
    leftDish:(document.querySelector('#float')||document.querySelector('#left'))?document.querySelector('#float').innerText.slice(0,80):'',
  };
}"""


def run_flow(pg, trig_sel, wrong_first=False):
    """开市后等第一碗出碗 → 打开面板 → 四步（可选先错一手）→ 返回快照。"""
    pill = pg.locator("[data-openpill]")
    pill.click()
    pg.wait_for_timeout(600)
    can = False
    for _ in range(40):
        t = pg.locator(trig_sel).first
        if t.count() == 0 or not t.is_visible():
            pg.wait_for_timeout(500)
            continue
        t.click(timeout=4000)
        pg.wait_for_timeout(250)
        if pg.evaluate("()=>document.querySelector('#cookmanual-dialog')?.dataset.canTap") == "1":
            can = True
            break
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(250)
    if not can:
        return {"canTap": False, "snap": pg.evaluate(COOK_SNAP)}
    out = {"canTap": True, "cooking": pg.evaluate(COOK_SNAP), "steps": []}
    if wrong_first:
        pg.locator('#cookmanual-dialog [data-cook-manual="soup.douchi"]').click()
        pg.wait_for_timeout(250)
        out["wrong"] = pg.evaluate(COOK_SNAP)
    for mid in ORDER:
        pg.locator(f'#cookmanual-dialog [data-cook-manual="{mid}"]').click()
        pg.wait_for_timeout(200)
        s = pg.evaluate(COOK_SNAP)
        out["steps"].append({"clicked": mid, "progress": s["progress"], "fill": s["fill"], "status": s["status"], "verdict": s["verdict"], "feedback": s["feedback"], "btns": [{k: b[k] for k in ("id", "state", "disabled", "aria", "st", "name")} for b in s["btns"]]})
    out["doneSnap"] = pg.evaluate(COOK_SNAP)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4276/")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    checks = []
    errors = []

    def add(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})

    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)

        # ── 桌面 1440×900 ──
        ctx = b.new_context(viewport={"width": 1440, "height": 900})
        pg = ctx.new_page()
        hook(pg, errors)
        enter_classic(pg, args.url)

        pg.wait_for_timeout(400)
        home = pg.evaluate(COOK_SNAP)
        s2 = pg.evaluate(S2_SNAP)
        # d01 灶台入口 + 顶栏不被挤
        prep = home["prepPill"]
        add("d01_desktop_entry_in_cook_card_not_topbar",
            home["skin"] == "v5" and home["cookSlot"] is not None and home["cookSlot"]["display"] != "none"
            and home["cookTrig"] is not None and home["cookTrig"]["w"] > 150 and home["cookTrig"]["h"] >= 30
            and (home["topTrig"] is None or home["topTrig"]["w"] == 0),
            {"cookSlot": home["cookSlot"], "cookTrig": home["cookTrig"], "topTrig": home["topTrig"], "prepPill": prep})

        # d02 开门前打开：诚实原因、4 键 disabled、标准药名
        pg.locator("#cook > #cookmanual .cookmanual-trigger").click()
        pg.wait_for_timeout(350)
        idle = pg.evaluate(COOK_SNAP)
        add("d02_idle_honest_and_disabled",
            idle["overlayHidden"] is False and idle["dialog"] is not None and idle["dialog"]["status"] == "idle"
            and "开门后出第一碗才开锅" in idle["status"]
            and idle["title"] == "今日四料手操" and "只练手，不改营收与评分" in idle["notice"]
            and [b["name"] for b in idle["btns"]] == NAMES and all(b["disabled"] and b["state"] == "pending" for b in idle["btns"])
            and idle["dialog"]["bg"] == "rgb(251, 240, 205)" and idle["dialog"]["border"] == "3px solid rgb(23, 24, 32)"
            and idle["dialog"]["sw"] <= idle["dialog"]["cw"] and idle["dialog"]["sh"] <= idle["dialog"]["ch"]
            and idle["close"]["w"] >= 44 and idle["close"]["h"] >= 44,
            {"status": idle["status"], "dialog": idle["dialog"], "btns": [(b["name"], b["disabled"], b["state"]) for b in idle["btns"]], "close": idle["close"], "title": idle["title"], "notice": idle["notice"]})
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(250)
        after_esc = pg.evaluate(COOK_SNAP)
        add("d03_esc_closes_and_returns_focus",
            after_esc["overlayHidden"] is True and after_esc["active"] == "cookmanual-trigger" and after_esc["expanded"] == "false",
            {"hidden": after_esc["overlayHidden"], "active": after_esc["active"], "expanded": after_esc["expanded"]})

        # d04 P1449 店铺图例
        pg.locator('#bottombar [data-tab="shop"]').click()
        pg.wait_for_selector("#hud .modal .pane[data-pane='shop']", state="visible", timeout=10000)
        pg.wait_for_timeout(350)
        lg = pg.evaluate(LEGEND_SNAP)
        ring_ok = lg.get("swatches") == 7 and all(
            ("rgb(23, 24, 32) 0px 0px 0px 2px" in (s["shadow"] or "")) and ("rgb(122, 74, 54) -2px -2px 0px 0px inset" in (s["shadow"] or ""))
            and s["ow"] == 10 and s["oh"] == 10 and s["text"] == "" for s in lg.get("sample", []))
        add("d04_p1449_legend_hard_ring_7_no_layout_change",
            bool(lg.get("legend")) and lg.get("color") == "rgb(122, 74, 54)" and ring_ok
            and [c for c in ("sm-seat", "sm-kitchen", "sm-wall", "sm-counter", "sm-decor", "sm-cust", "sm-staff") if c in " ".join(s["cls"] for s in lg["sample"])] == ["sm-seat", "sm-kitchen", "sm-wall", "sm-counter", "sm-decor", "sm-cust", "sm-staff"],
            {"color": lg.get("color"), "h": lg.get("h"), "swatches": lg.get("swatches"), "sample": [(s["cls"], s["shadow"], s["ow"], s["oh"]) for s in lg.get("sample", [])][:3]})
        pg.locator("#hud .modal:not([hidden]) .mclose").first.click()
        pg.wait_for_timeout(250)

        # d05 P1432 S2 剩余字段与状态一致
        st = s2.get("state") or {}
        add("d05_s2_values_and_date_gradechip_dish",
            s2["hasState"] and s2["year"] == "1" and s2["month"] == "1" and s2["day"] == "1" and (s2["clock"] or "").startswith("06:00")
            and s2["cash"] == "¥15,000" and s2["rev"] == "0" and s2["target"] == "¥21,000" and s2["grade"] == "0"
            and st.get("cash") == 15000 and st.get("monthRevenue") == 0 and st.get("monthTarget") == 21000 and st.get("gradeLevel") == 0
            and s2["gradeChip"] is not None and ("比赛" in s2["gradeChip"]["text"]) and "chip grade" in s2["gradeChip"]["cls"]
            and s2["code"] == st.get("connectCode") and s2["total"] not in (None, "", "--") and s2["subs"] and s2["econ"]
            and len(s2["bars"]) >= 4 and len(s2["pcts"]) >= 4 and all(b["w"] == p for b, p in zip(s2["bars"], s2["pcts"]))
            and s2["dataFrenzy"] == "0%",
            {"date": [s2["year"], s2["month"], s2["day"], s2["clock"]], "cash": s2["cash"], "gradeChip": s2["gradeChip"], "code": s2["code"], "bars": s2["bars"], "pcts": s2["pcts"], "frenzy": s2["dataFrenzy"]})

        # d06 桌面四料手操全流程：先错一手 → 四料下齐但记一次错序 → 关闭再开仍在
        flow = run_flow(pg, "#cook > #cookmanual .cookmanual-trigger", wrong_first=True)
        wr = flow.get("wrong") or {}
        steps = flow.get("steps") or []
        done = flow.get("doneSnap") or {}
        add("d06_desktop_flow_wrong_step_then_done",
            flow.get("canTap") is True
            and wr.get("progress") == "0" and wr.get("fill") == "0%" and "顺序不对" in (wr.get("feedback") or "") and "酸笋" in (wr.get("feedback") or "")
            and len(steps) == 4 and steps[-1]["progress"] == "4" and steps[-1]["fill"] == "100%"
            and "及格（错一次）" in (steps[-1]["verdict"] or "") and "及格（错一次）" in (steps[-1]["feedback"] or "")
            and all(b["disabled"] and b["state"] == "done" and b["aria"] == "true" for b in done["btns"])
            and done["dialog"]["status"] == "done",
            {"wrongFb": wr.get("feedback"), "progress": [s["progress"] for s in steps], "fill": [s["fill"] for s in steps], "verdict": steps[-1]["verdict"] if steps else None, "status": (done.get("dialog") or {}).get("status"), "btns": [(b["name"], b["state"], b["disabled"], b["aria"]) for b in done.get("btns", [])]})
        pg.locator(".cookmanual-close").click()
        pg.wait_for_timeout(250)
        closed = pg.evaluate(COOK_SNAP)
        pg.locator("#cook > #cookmanual .cookmanual-trigger").click()
        pg.wait_for_timeout(300)
        reopened = pg.evaluate(COOK_SNAP)
        add("d07_close_via_button_then_reopen_keeps_done",
            closed["overlayHidden"] is True and closed["active"] == "cookmanual-trigger"
            and reopened["dialog"]["status"] == "done" and reopened["progress"] == "4" and "四料下齐" in reopened["verdict"],
            {"closed": closed["overlayHidden"], "active": closed["active"], "reopenStatus": reopened["dialog"]["status"], "reopenProgress": reopened["progress"], "verdict": reopened["verdict"]})
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(200)
        d_end = pg.evaluate(COOK_SNAP)
        add("d08_old_cookstage_contract_untouched",
            d_end["cookSteps"] == 4 and d_end["cookLbls"] == 4 and d_end["docSW"] <= d_end["vw"],
            {"cookSteps": d_end["cookSteps"], "cookLbls": d_end["cookLbls"], "docSW": d_end["docSW"], "vw": d_end["vw"]})
        pg.screenshot(path=str(out / "mb108-desktop-done.png"))
        ctx.close()

        # ── 竖屏 390×844 ──
        ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        hook(pg, errors)
        enter_classic(pg, args.url)
        ph = pg.evaluate(COOK_SNAP)
        pg.locator("[data-hud-data]").click()
        pg.wait_for_timeout(350)
        pd = pg.evaluate(COOK_SNAP)
        add("p01_portrait_entry_fallback_44_no_topbar",
            (ph["cookSlot"] is None or ph["cookSlot"]["w"] == 0 or ph["cookSlot"]["display"] == "none" or ph["cookSlot"]["visibility"] == "hidden")
            and (ph["topTrig"] is None or ph["topTrig"]["w"] == 0 or ph["topTrig"]["display"] == "none")
            and pd["fb"] is not None and pd["fb"]["w"] >= 44 and pd["fb"]["h"] >= 44,
            {"cookSlot": ph["cookSlot"], "topTrig": ph["topTrig"], "fb": pd["fb"]})
        pg.locator("#datahud .cookmanual-data-trigger").click()
        pg.wait_for_timeout(350)
        pi = pg.evaluate(COOK_SNAP)
        add("p02_portrait_idle_fit",
            pi["overlayHidden"] is False and pi["dialog"]["status"] == "idle" and pi["dialog"]["sw"] <= pi["dialog"]["cw"]
            and pi["dialog"]["box"]["x"] >= 0 and pi["dialog"]["box"]["right"] <= pi["vw"] + 0.5
            and pi["dialog"]["box"]["y"] >= 0 and pi["dialog"]["box"]["bottom"] <= pi["vh"] + 0.5
            and pi["close"]["w"] >= 44 and pi["close"]["h"] >= 44 and all(b["box"]["w"] >= 44 and b["box"]["h"] >= 44 for b in pi["btns"]),
            {"dialog": pi["dialog"], "close": pi["close"], "btns": [(b["w"], b["h"]) for b in [x["box"] for x in pi["btns"]]]})
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(250)
        pe = pg.evaluate(COOK_SNAP)
        add("p03_portrait_esc_focus_fallback", pe["overlayHidden"] is True and pe["active"] == "cookmanual-data-trigger", {"active": pe["active"], "hidden": pe["overlayHidden"]})
        pflow = run_flow(pg, "#datahud .cookmanual-data-trigger", wrong_first=False)
        psteps = pflow.get("steps") or []
        pdone = pflow.get("doneSnap") or {}
        add("p04_portrait_clean_four_steps_done",
            pflow.get("canTap") is True and [s["progress"] for s in psteps] == ["1", "2", "3", "4"]
            and [s["fill"] for s in psteps] == ["25%", "50%", "75%", "100%"]
            and "到位（零错序）" in (psteps[-1]["verdict"] if psteps else "")
            and (pdone.get("dialog") or {}).get("status") == "done" and pdone.get("dialog", {}).get("sw", 1) <= pdone.get("dialog", {}).get("cw", 0)
            and pdone.get("docSW", 0) <= pdone.get("vw", 0),
            {"progress": [s["progress"] for s in psteps], "verdict": psteps[-1]["verdict"] if psteps else None, "status": (pdone.get("dialog") or {}).get("status"), "docSW": pdone.get("docSW"), "vw": pdone.get("vw")})
        pg.locator(".cookmanual-close").click()
        pg.wait_for_timeout(200)
        pg.screenshot(path=str(out / "mb108-portrait-done.png"))
        ctx.close()

        # ── 横屏 844×390 ──
        ctx = b.new_context(viewport={"width": 844, "height": 390}, is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        hook(pg, errors)
        enter_classic(pg, args.url)
        lh = pg.evaluate(COOK_SNAP)
        if lh["dockTrig"] is None or lh["dockTrig"]["w"] == 0 or lh["dockTrig"]["h"] == 0:
            tg = pg.locator("[data-dock-toggle]")
            if tg.count():
                tg.first.click()
                pg.wait_for_timeout(350)
        ld = pg.evaluate(COOK_SNAP)
        add("l01_landscape_entry_in_phone_dock_44",
            ld["dockTrig"] is not None and ld["dockTrig"]["w"] >= 44 and ld["dockTrig"]["h"] >= 44
            and ld["dockRow"] is not None and "pd-speed" in ld["dockRow"]
            and (ld["cookSlot"] is None or ld["cookSlot"]["w"] == 0) and (ld["topTrig"] is None or ld["topTrig"]["w"] == 0),
            {"dockTrig": ld["dockTrig"], "dockRow": ld["dockRow"], "cookSlot": ld["cookSlot"], "topTrig": ld["topTrig"]})
        pg.locator("#phone-dock .cookmanual-trigger").click()
        pg.wait_for_timeout(350)
        li = pg.evaluate(COOK_SNAP)
        add("l02_landscape_idle_fit",
            li["overlayHidden"] is False and li["dialog"]["status"] == "idle" and li["dialog"]["sw"] <= li["dialog"]["cw"]
            and li["dialog"]["box"]["x"] >= 0 and li["dialog"]["box"]["right"] <= li["vw"] + 0.5
            and li["dialog"]["box"]["y"] >= 0 and li["dialog"]["box"]["bottom"] <= li["vh"] + 0.5
            and li["close"]["w"] >= 44 and li["close"]["h"] >= 44 and li["docSW"] <= li["vw"],
            {"dialog": li["dialog"], "close": li["close"], "docSW": li["docSW"], "vw": li["vw"]})
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(250)
        le = pg.evaluate(COOK_SNAP)
        add("l03_landscape_esc_focus_dock", le["overlayHidden"] is True and le["active"] == "cookmanual-trigger" and le["dockTrig"]["h"] >= 44, {"active": le["active"], "dock": le["dockTrig"]})
        lflow = run_flow(pg, "#phone-dock .cookmanual-trigger", wrong_first=False)
        lsteps = lflow.get("steps") or []
        ldone = lflow.get("doneSnap") or {}
        add("l04_landscape_clean_four_steps_done",
            lflow.get("canTap") is True and [s["progress"] for s in lsteps] == ["1", "2", "3", "4"]
            and "到位（零错序）" in (lsteps[-1]["verdict"] if lsteps else "")
            and (ldone.get("dialog") or {}).get("status") == "done" and ldone.get("dialog", {}).get("sw", 1) <= ldone.get("dialog", {}).get("cw", 0)
            and ldone.get("dialog", {}).get("box", {}).get("bottom", 9999) <= ldone.get("vh", 0) + 0.5,
            {"progress": [s["progress"] for s in lsteps], "verdict": lsteps[-1]["verdict"] if lsteps else None, "status": (ldone.get("dialog") or {}).get("status"), "dialog": (ldone.get("dialog") or {}).get("box")})
        pg.locator(".cookmanual-close").click()
        pg.wait_for_timeout(200)
        pg.screenshot(path=str(out / "mb108-landscape-done.png"))
        ctx.close()

        # ── daily 守卫 ──
        ctx = b.new_context(viewport={"width": 1440, "height": 900})
        pg = ctx.new_page()
        hook(pg, errors)
        pg.goto(f"{args.url.rstrip('/')}/?mode=daily", wait_until="load", timeout=30000)
        pg.wait_for_timeout(2500)
        dn = pg.evaluate("""() => ({
          skin: document.documentElement.dataset.classicSkin || null,
          cook: !!document.querySelector('#cook'),
          triggers: document.querySelectorAll('[data-cookmanual-open]').length,
          overlay: document.querySelectorAll('.cookmanual-overlay').length,
          cookSlot: !!document.querySelector('#cookmanual'),
          visibleTrig: [...document.querySelectorAll('[data-cookmanual-open]')].filter(e => { const r=e.getBoundingClientRect(); return r.width>0 && r.height>0; }).length,
        })""")
        add("n01_daily_no_cookmanual_entry_or_overlay",
            dn["skin"] is None and dn["cook"] is False and dn["visibleTrig"] == 0 and dn["overlay"] == 0,
            dn)
        ctx.close()
        b.close()

    ok = all(c["ok"] for c in checks) and not errors
    result = {"ok": ok, "at": datetime.datetime.now().isoformat(timespec="seconds"), "checks": checks, "errors": errors}
    (out / "mb108-probe.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    for c in checks:
        print(("PASS " if c["ok"] else "FAIL ") + c["id"] + " " + json.dumps(c["detail"], ensure_ascii=False)[:400])
    print(f"RESULT ok={ok} checks={sum(1 for c in checks if c['ok'])}/{len(checks)} errors={len(errors)}")
    for e in errors[:5]:
        print("ERR", e)
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
