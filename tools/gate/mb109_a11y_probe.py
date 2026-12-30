# -*- coding: utf-8 -*-
"""MB109′ · P1432 S0 无障碍基线探针（只读，不改产品）。

定位：**基线探测**，不是门。它只进入 classic 真界面、打开七个页签、按真实键盘
Tab 走一遍，把当前的无障碍基线如实写进 JSON/日志；不判 PASS/FAIL、不改产品。

记录项（1440×900 与 390×844 两档）：
- 键盘 Tab 可达元素数量（静态候选数 + 实测 Tab 走查去重数）与焦点可见 outline/shadow
- 七个页签与弹层按钮的 aria-label / role / aria-selected 等
- 可见按钮（button / [role=button] / input 按钮）屏幕盒 < 44px 的数量与样例（另附链接）
- 横向溢出（文档 / modalbox / modalbody / 当前 pane）
- 页面错误与非 /laoyou-api/ 的 console 错误（/laoyou-api/ 单列，不混入）

复用 mb107_probe.py 的 enter_classic 与 open_tab 进入方式。输出默认：
  runs/W0-mb109/a11y-baseline.json
  runs/W0-mb109/a11y-baseline.log
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "runs" / "W0-mb109" / "a11y-baseline.json"
TABS = ["recipe", "staff", "shop", "perk", "contest", "collection", "ledger"]
VIEWPORTS = [
    {"id": "desktop-1440x900", "w": 1440, "h": 900, "mobile": False},
    {"id": "mobile-390x844", "w": 390, "h": 844, "mobile": True},
]
TAB_PRESSES = 45
SMALL_PX = 44.0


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
            pg.wait_for_timeout(800)


def open_tab(pg, tab):
    """按指针类型选入口（mb107 同款）：竖屏 #bottombar，手机 dock 先展开再点。"""
    if pg.locator("#hud .modal:not([hidden]) .modalhd [data-tab2]").count() == 0:
        if pg.locator("#phone-dock").count():
            if pg.evaluate("() => document.body.classList.contains('dock-collapsed')"):
                pg.locator("#phone-dock [data-dock-toggle]").click()
                pg.wait_for_timeout(250)
            pg.locator('#phone-dock [data-tab="recipe"]').click()
        else:
            pg.locator('#bottombar [data-tab="recipe"]').click()
        pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=12000)
    pg.wait_for_timeout(200)
    pg.locator(f'#hud .modal:not([hidden]) .modalhd [data-tab2="{tab}"]').first.click()
    pg.wait_for_function(
        """(t)=>{const m=[...document.querySelectorAll('#hud .modal')].find(e=>!e.hidden&&getComputedStyle(e).display!=='none');
        if(!m)return false;const p=[...m.querySelectorAll('.pane[data-pane]')].find(e=>!e.hidden&&getComputedStyle(e).display!=='none');
        return !!p&&p.dataset.pane===t;}""",
        arg=tab,
        timeout=8000,
    )
    pg.wait_for_timeout(250)


PAGE_SNAP_JS = r"""
(tab) => {
  const styleVisible = (el) => {
    if (!el) return false;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };
  const inViewport = (r) => r.right > 0 && r.bottom > 0 && r.left < innerWidth && r.top < innerHeight;
  const rectOf = (el) => { const r = el.getBoundingClientRect(); return {x:+r.x.toFixed(1), y:+r.y.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1), r:+r.right.toFixed(1), b:+r.bottom.toFixed(1)}; };
  const short = (s, n) => String(s == null ? '' : s).replace(/\s+/g, ' ').trim().slice(0, n);
  const desc = (el) => ({
    tag: el.tagName.toLowerCase(),
    id: el.id || '',
    cls: short(typeof el.className === 'string' ? el.className : '', 70),
    text: short(el.innerText || el.textContent || '', 40),
    role: el.getAttribute('role') || '',
    ariaLabel: el.getAttribute('aria-label') || '',
    ariaSelected: el.getAttribute('aria-selected'),
    ariaPressed: el.getAttribute('aria-pressed'),
    ariaExpanded: el.getAttribute('aria-expanded'),
    ariaControls: el.getAttribute('aria-controls'),
    tabindex: el.getAttribute('tabindex'),
    title: short(el.getAttribute('title') || '', 40),
  });
  const modal = [...document.querySelectorAll('#hud .modal')].find(m => !m.hidden && getComputedStyle(m).display !== 'none');
  const de = document.documentElement;
  const body = document.body;
  const pane = modal ? [...modal.querySelectorAll('.pane[data-pane]')].find(e => !e.hidden && getComputedStyle(e).display !== 'none') : null;
  const mbody = modal ? modal.querySelector('.modalbody') : null;
  const mbox = modal ? modal.querySelector('.modalbox') : null;
  const scrollOf = (el) => el ? {sw: el.scrollWidth, cw: el.clientWidth, delta: el.scrollWidth - el.clientWidth} : null;
  const visPaneCount = modal ? [...modal.querySelectorAll('.pane[data-pane]')].filter(e => !e.hidden && getComputedStyle(e).display !== 'none').length : 0;

  const tabEls = modal ? [...modal.querySelectorAll('.modalhd [data-tab2]')].filter(styleVisible) : [];
  const tablist = modal ? modal.querySelector('[role="tablist"]') : null;
  const tabs = tabEls.map(b => ({...desc(b), tab: b.getAttribute('data-tab2'), rect: rectOf(b)}));

  const btnSel = 'button, [role="button"], input[type="button"], input[type="submit"]';
  const vis = [...document.querySelectorAll('button, [role="button"], a[href], input[type="button"], input[type="submit"]')]
    .filter(el => styleVisible(el) && inViewport(el.getBoundingClientRect()));
  const isBtn = (el) => el.matches('button, [role="button"], input[type="button"], input[type="submit"]');
  const smallOf = (el) => { const r = el.getBoundingClientRect(); return (r.width < 44 - 0.5) || (r.height < 44 - 0.5); };
  const btns = vis.filter(isBtn).map(el => ({...desc(el), rect: rectOf(el), tooSmall: smallOf(el), inModal: !!(modal && modal.contains(el))}));
  const links = vis.filter(el => el.matches('a[href]')).map(el => ({...desc(el), rect: rectOf(el), tooSmall: smallOf(el), inModal: !!(modal && modal.contains(el))}));

  const tabbables = [...document.querySelectorAll('a[href], button, input, select, textarea, [tabindex]')].filter(el => {
    if (el.disabled) return false;
    const ti = el.getAttribute('tabindex');
    if (ti !== null && Number(ti) < 0) return false;
    if (el.closest('[hidden]')) return false;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  });

  const modalButtons = modal ? [...modal.querySelectorAll(btnSel + ', a[href]')].filter(styleVisible).map(el => ({
    ...desc(el), rect: rectOf(el), tooSmall: smallOf(el),
  })) : [];

  const ae = document.activeElement;
  const active = (ae && ae !== body && ae !== de) ? {...desc(ae), inModal: !!(modal && modal.contains(ae))} : null;

  return {
    tab,
    modalOpen: !!modal,
    pane: pane ? pane.getAttribute('data-pane') : null,
    visPaneCount,
    doc: {innerWidth, innerHeight, docSW: de.scrollWidth, docCW: de.clientWidth, bodySW: body.scrollWidth, overflowX: de.scrollWidth > innerWidth + 1},
    modalBox: scrollOf(mbox),
    modalBody: scrollOf(mbody),
    paneScroll: scrollOf(pane),
    modalAria: modal ? {
      modalRole: modal.getAttribute('role'), modalAriaLabel: modal.getAttribute('aria-label'), modalAriaModal: modal.getAttribute('aria-modal'),
      boxRole: mbox ? mbox.getAttribute('role') : null, boxAriaLabel: mbox ? mbox.getAttribute('aria-label') : null,
      hasTablistRole: !!tablist, tabButtonCount: tabEls.length,
    } : null,
    tabs,
    buttons: {
      visibleCount: btns.length,
      smallCount: btns.filter(b => b.tooSmall).length,
      smallSamples: btns.filter(b => b.tooSmall).slice(0, 12),
      smallAll: btns.filter(b => b.tooSmall),
      heightRange: btns.length ? [Math.min(...btns.map(b => b.rect.h)), Math.max(...btns.map(b => b.rect.h))] : null,
    },
    links: {
      visibleCount: links.length,
      smallCount: links.filter(l => l.tooSmall).length,
      smallSamples: links.filter(l => l.tooSmall).slice(0, 12),
      smallAll: links.filter(l => l.tooSmall),
    },
    modalButtons,
    tabbables: {count: tabbables.length, samples: tabbables.slice(0, 40).map(desc)},
    active,
  };
}
"""

FOCUS_JS = r"""
() => {
  const el = document.activeElement;
  const de = document.documentElement;
  const modal = [...document.querySelectorAll('#hud .modal')].find(m => !m.hidden && getComputedStyle(m).display !== 'none');
  if (!el || el === document.body || el === de) {
    return {none: true, tag: el ? el.tagName.toLowerCase() : '', inModal: false, focusVisible: false};
  }
  const cs = getComputedStyle(el);
  const r = el.getBoundingClientRect();
  const outlineW = parseFloat(cs.outlineWidth) || 0;
  const outlineStyle = cs.outlineStyle || '';
  const outlineVisible = outlineStyle !== 'none' && outlineW >= 1;
  const shadow = cs.boxShadow || 'none';
  const shadowVisible = shadow !== 'none' && shadow !== '';
  const cls = String(typeof el.className === 'string' ? el.className : '').replace(/\s+/g, ' ').trim().slice(0, 70);
  return {
    none: false,
    tag: el.tagName.toLowerCase(),
    id: el.id || '',
    cls,
    text: String(el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 40),
    role: el.getAttribute('role') || '',
    ariaLabel: el.getAttribute('aria-label') || '',
    tabindex: el.getAttribute('tabindex'),
    inModal: !!(modal && modal.contains(el)),
    inViewport: r.bottom > 0 && r.right > 0 && r.top < innerHeight && r.left < innerWidth,
    outlineStyle,
    outlineWidth: outlineW,
    outlineColor: cs.outlineColor,
    boxShadow: shadow.slice(0, 120),
    outlineVisible,
    shadowVisible,
    focusVisible: outlineVisible || shadowVisible,
    rect: {x:+r.x.toFixed(1), y:+r.y.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1)},
  };
}
"""


def _btn_key(b):
    return "|".join([str(b.get("tag")), str(b.get("cls")), str(b.get("text")), str(b.get("ariaLabel")), str(b.get("rect", {}).get("w")), str(b.get("rect", {}).get("h"))])


def _focus_key(f):
    return "|".join([str(f.get("tag")), str(f.get("id")), str(f.get("cls")), str(f.get("text")), str(f.get("ariaLabel")), str(f.get("tabindex"))])


def summarize(vp_result):
    tabs = vp_result["tabs"]
    doc_over = []
    scroll_over = []
    small_buttons = {}
    small_links = {}
    unnamed_modal_buttons = []
    tab_aria = {"count": 0, "withRole": 0, "withAriaLabel": 0, "withText": 0, "withAriaSelected": 0, "withAriaControls": 0, "withRoleTablist": 0}
    focus = {"presses": 0, "unique": 0, "withIndicator": 0, "withoutIndicator": 0, "noIndicatorSamples": [], "escapedModalSteps": 0, "noneSteps": 0}
    seen_focus = {}
    tabbable_counts = {}
    unnamed_buttons_all = []
    for tab, tr in tabs.items():
        snap = tr["snapshot"]
        doc = snap.get("doc") or {}
        if doc.get("overflowX"):
            doc_over.append({"tab": tab, **doc})
        for key in ("modalBox", "modalBody", "paneScroll"):
            sc = snap.get(key)
            if sc and sc.get("delta", 0) > 1:
                scroll_over.append({"tab": tab, "where": key, **sc})
        for b in (snap.get("buttons") or {}).get("smallAll", []) or []:
            small_buttons.setdefault(_btn_key(b), {"tab": tab, **b})
        for l in (snap.get("links") or {}).get("smallAll", []) or []:
            small_links.setdefault(_btn_key(l), {"tab": tab, **l})
        for b in snap.get("modalButtons") or []:
            if not b.get("ariaLabel") and not b.get("text") and not b.get("title"):
                unnamed_modal_buttons.append({"tab": tab, "tag": b.get("tag"), "cls": b.get("cls"), "role": b.get("role"), "rect": b.get("rect"), "tooSmall": b.get("tooSmall")})
        for t in snap.get("tabs") or []:
            tab_aria["count"] += 1
            if t.get("role") == "tab":
                tab_aria["withRole"] += 1
            if t.get("ariaLabel"):
                tab_aria["withAriaLabel"] += 1
            if t.get("text"):
                tab_aria["withText"] += 1
            if t.get("ariaSelected") is not None:
                tab_aria["withAriaSelected"] += 1
            if t.get("ariaControls"):
                tab_aria["withAriaControls"] += 1
        if (snap.get("modalAria") or {}).get("hasTablistRole"):
            tab_aria["withRoleTablist"] += 1
        tabbable_counts[tab] = (snap.get("tabbables") or {}).get("count", 0)
        fw = tr["focusWalk"]
        for f in fw["steps"]:
            focus["presses"] += 1
            if f.get("none"):
                focus["noneSteps"] += 1
                continue
            if not f.get("inModal"):
                focus["escapedModalSteps"] += 1
            k = _focus_key(f)
            if k not in seen_focus:
                seen_focus[k] = f
    for f in seen_focus.values():
        if f.get("focusVisible"):
            focus["withIndicator"] += 1
        else:
            focus["withoutIndicator"] += 1
            if len(focus["noIndicatorSamples"]) < 15:
                focus["noIndicatorSamples"].append({k: f.get(k) for k in ("tag", "id", "cls", "text", "ariaLabel", "role", "outlineStyle", "outlineWidth", "boxShadow", "rect")})
    focus["unique"] = len(seen_focus)
    for b in (vp_result.get("_all_small_buttons") or {}).values():
        if not b.get("ariaLabel") and not b.get("text") and not b.get("title"):
            unnamed_buttons_all.append({"tab": b.get("tab"), "tag": b.get("tag"), "cls": b.get("cls"), "rect": b.get("rect")})
    errors = vp_result.get("errors") or {}
    return {
        "entered": vp_result.get("entered", False),
        "tabsVisited": list(tabs.keys()),
        "tabsVisitedCount": len(tabs),
        "docOverflowTabs": doc_over,
        "scrollOverflowTabs": scroll_over,
        "tabbableCounts": tabbable_counts,
        "smallButtonsUnique": len(small_buttons),
        "smallButtonsSamples": list(small_buttons.values())[:20],
        "smallLinksUnique": len(small_links),
        "smallLinksSamples": list(small_links.values())[:12],
        "unnamedModalButtonsCount": len(unnamed_modal_buttons),
        "unnamedModalButtonsSamples": unnamed_modal_buttons[:15],
        "unnamedVisibleButtonsUnique": len(unnamed_buttons_all),
        "tabAria": tab_aria,
        "focus": focus,
        "errors": {"pageErrors": errors.get("pageErrors", []), "consoleErrors": errors.get("consoleErrors", []), "apiConsoleErrors": errors.get("apiConsoleErrors", [])},
    }


def run_viewport(browser, vp, base, log_lines):
    w, h = vp["w"], vp["h"]
    ctx = browser.new_context(
        viewport={"width": w, "height": h},
        device_scale_factor=2 if vp["mobile"] else 1,
        is_mobile=vp["mobile"],
        has_touch=vp["mobile"],
    )
    pg = ctx.new_page()
    pg.set_default_timeout(15000)
    page_errors = []
    console_errors = []
    api_console_errors = []

    def on_pageerror(e):
        page_errors.append(str(e)[:400])

    def on_console(msg):
        try:
            if msg.type != "error":
                return
            loc = msg.location or {}
            loc_url = loc.get("url") or ""
            text = msg.text or ""
            item = {"text": text[:300], "url": loc_url}
            if "/laoyou-api/" in loc_url or "/laoyou-api/" in text:
                api_console_errors.append(item)
            else:
                console_errors.append(item)
        except Exception as exc:  # noqa: BLE001
            console_errors.append({"text": "listener error: %r" % (exc,), "url": ""})

    pg.on("pageerror", on_pageerror)
    pg.on("console", on_console)
    out = {"id": vp["id"], "viewport": {"width": w, "height": h, "isMobile": vp["mobile"]}, "entered": False, "tabs": {}, "focusWalkNote": "", "errors": {}}
    all_small_buttons = {}
    try:
        enter_classic(pg, base)
        out["entered"] = True
        log_lines.append("[%s] entered classic" % vp["id"])
        for tab in TABS:
            open_tab(pg, tab)
            snap = pg.evaluate(PAGE_SNAP_JS, tab)
            # 键盘 Tab 真实走查：每档每页签按 TAB_PRESSES 次
            steps = []
            for _ in range(TAB_PRESSES):
                pg.keyboard.press("Tab")
                steps.append(pg.evaluate(FOCUS_JS))
            tr = {
                "snapshot": snap,
                "focusWalk": {"presses": TAB_PRESSES, "steps": steps},
            }
            out["tabs"][tab] = tr
            for b in (snap.get("buttons") or {}).get("smallAll", []) or []:
                all_small_buttons.setdefault(_btn_key(b), {"tab": tab, **b})
            log_lines.append(
                "[%s] tab=%s pane=%s docOverflow=%s modalBodyDelta=%s paneDelta=%s btns=%s smallBtns=%s tabbables=%s activeFocus=%s"
                % (
                    vp["id"], tab, snap.get("pane"), (snap.get("doc") or {}).get("overflowX"),
                    (snap.get("modalBody") or {}).get("delta"), (snap.get("paneScroll") or {}).get("delta"),
                    (snap.get("buttons") or {}).get("visibleCount"), (snap.get("buttons") or {}).get("smallCount"),
                    (snap.get("tabbables") or {}).get("count"),
                    (snap.get("active") or {}).get("tag"),
                )
            )
    except Exception as exc:  # noqa: BLE001
        out["error"] = "%s: %s" % (type(exc).__name__, str(exc)[:500])
        log_lines.append("[%s] PROBE ERROR: %s" % (vp["id"], out["error"]))
    finally:
        out["errors"] = {"pageErrors": page_errors, "consoleErrors": console_errors, "apiConsoleErrors": api_console_errors}
        out["_all_small_buttons"] = all_small_buttons
        try:
            ctx.close()
        except Exception:  # noqa: BLE001
            pass
    return out


def main():
    global TAB_PRESSES
    ap = argparse.ArgumentParser(description="MB109′ P1432 S0 无障碍基线探测（只读，不是门）")
    ap.add_argument("--url", default="http://localhost:4277/")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--log", default="")
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--tab-presses", type=int, default=TAB_PRESSES)
    args = ap.parse_args()
    TAB_PRESSES = args.tab_presses
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    log_path = Path(args.log) if args.log else out_path.with_suffix(".log")
    base = args.url.rstrip("/")
    log_lines = []
    log_lines.append("MB109 a11y baseline probe (read-only, NOT a gate)")
    log_lines.append("url=%s seed=%s tabs=%s tabPresses=%s" % (base, args.seed, ",".join(TABS), TAB_PRESSES))
    started = time.time()
    viewports = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        for vp in VIEWPORTS:
            vp_res = run_viewport(browser, vp, base, log_lines)
            viewports[vp["id"]] = vp_res
        browser.close()

    summary = {}
    for vid, vp_res in viewports.items():
        summary[vid] = summarize(vp_res)
        del vp_res["_all_small_buttons"]
    result = {
        "probe": "mb109_a11y_probe",
        "kind": "baseline",
        "gate": False,
        "note": "只读基线探测，不是门；记录当前真实无障碍基线，断言留给后续批次。",
        "url": args.url,
        "seed": args.seed,
        "tabs": TABS,
        "tabPresses": TAB_PRESSES,
        "smallButtonThresholdPx": SMALL_PX,
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "elapsedSec": round(time.time() - started, 1),
        "summary": summary,
        "viewports": viewports,
    }
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    log_lines.append("elapsedSec=%s" % result["elapsedSec"])
    for vid, s in summary.items():
        log_lines.append(
            "[%s] SUMMARY entered=%s tabsVisited=%s docOverflowTabs=%s scrollOverflowTabs=%s smallButtonsUnique=%s smallLinksUnique=%s unnamedModalButtons=%s tabAria=%s focus=%s errors(page=%s console=%s apiConsole=%s)"
            % (
                vid, s["entered"], s["tabsVisitedCount"], len(s["docOverflowTabs"]), len(s["scrollOverflowTabs"]),
                s["smallButtonsUnique"], s["smallLinksUnique"], s["unnamedModalButtonsCount"],
                json.dumps(s["tabAria"], ensure_ascii=False),
                json.dumps({k: s["focus"][k] for k in ("presses", "unique", "withIndicator", "withoutIndicator", "escapedModalSteps", "noneSteps")}, ensure_ascii=False),
                len(s["errors"]["pageErrors"]), len(s["errors"]["consoleErrors"]), len(s["errors"]["apiConsoleErrors"]),
            )
        )
        for oe in s["docOverflowTabs"]:
            log_lines.append("[%s] DOC OVERFLOW %s" % (vid, json.dumps(oe, ensure_ascii=False)))
        for oe in s["scrollOverflowTabs"]:
            log_lines.append("[%s] SCROLL OVERFLOW %s" % (vid, json.dumps(oe, ensure_ascii=False)))
    log_path.write_text("\n".join(log_lines) + "\n", encoding="utf-8")
    for line in log_lines:
        print(line)
    print("wrote %s" % out_path)
    print("wrote %s" % log_path)
    # 基线探测：只要跑完就 exit 0；探测自身崩溃（context 未进/异常）才非 0
    crashed = any((not v["entered"]) or v.get("error") for v in viewports.values())
    raise SystemExit(2 if crashed else 0)


if __name__ == "__main__":
    main()
