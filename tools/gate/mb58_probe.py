# -*- coding: utf-8 -*-
"""批 MB58′（P1217 / P1228 / P1229 / P1230 / P1231 / P1232）· 未读浮层收口二探针。

判据：
  p1217_covered          弹窗里连点 4 次套餐：标记「新消息 3 · 还有 1 条被覆盖」、读屏 aria/live 也念「还有 1 条被覆盖」、
                         浮层里覆盖说明「还有 1 条被覆盖（只保留最近 3 条）」；列出的 3 条 == #toasts 倒序
  p1228_live_append      浮层开着时再点 1 次：列表实时多出新那条（items == 倒序 toasts）、覆盖数变 2
  p1229_focus_trap       role=dialog + aria-modal=true + aria-label；Tab ×8 / Shift+Tab ×6 焦点始终在浮层内
  p1229_esc_only_view    Esc 只关浮层、标记回来、焦点回标记、面板还开着（mb57 语义不退）
  p1230_375_long_text    375×667：长文默认一行省略；点条目展开后全文可见、无横向溢出、不越视口；再点收起
  p1230_1440_default     1440×900 默认仍是省略号、浮层不撑破（旧行为不退）
  p1231_tokens_source    hud.css 的 :root 有 --z-* token 且数值不变；滚动物规则全走 var(--z-*)
  p1231_tokens_runtime   computed z-index：面板 50 / toast 80 / 事件 82 / 打烊单 90 / 设置 96 / 未读 97 / 补结条 60
  p1232_esc_listener     浮层开时 capture keydown 监听 +1，Esc 关掉后回到基线；源码 add/remove 成对
  z_tree_assert          建树断言（probe_tree）
  h_no_pageerror         pageerror 0 条
  --mutate covered|live|dialog|expand|tokens|esc   消融红样（只在 dev 上跑）

用法：
    cd game; npx vite --port 4249 --strictPort         # dev（消融）
    npx vite preview --port 4250 --strictPort          # preview（主判据）
    python -X utf8 tools/gate/mb58_probe.py --url http://localhost:4250/
    python -X utf8 tools/gate/mb58_probe.py --url http://localhost:4249/ --mutate covered

证据落 game/data/evidence/mb58-2026-12-17/。
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
EVID = GAME / "data" / "evidence" / "mb58-2026-12-17"
EVID.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(HERE))

from playwright.sync_api import sync_playwright  # noqa: E402
import dev_guard  # noqa: E402
import probe_watchdog  # noqa: E402
import probe_tree  # noqa: E402

URL = os.environ.get("PW_URL", "http://localhost:4250/")
HUD_TS = GAME / "src" / "ui" / "hud.ts"
HUD_CSS = GAME / "src" / "ui" / "hud.css"

# 追踪「window 上 capture keydown 监听」的挂/解绑次数（P1232 运行时判据）
TRACK_JS = r"""
(() => {
  const origAdd = window.addEventListener.bind(window);
  const origRemove = window.removeEventListener.bind(window);
  window.__kbCap = { live: 0, added: 0, removed: 0 };
  window.addEventListener = function (type, fn, opts) {
    if (type === "keydown" && (opts === true || (opts && opts.capture))) {
      window.__kbCap.live += 1;
      window.__kbCap.added += 1;
    }
    return origAdd(type, fn, opts);
  };
  window.removeEventListener = function (type, fn, opts) {
    if (type === "keydown" && (opts === true || (opts && opts.capture))) {
      window.__kbCap.live -= 1;
      window.__kbCap.removed += 1;
    }
    return origRemove(type, fn, opts);
  };
})();
"""

ROWS = []
PAGE_ERRORS = []
RUNTIME = {}


def check(name, cond, detail=""):
    ok = bool(cond)
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + (("  · " + detail) if detail else ""), flush=True)
    return ok


def new_page(b, w=1440, h=900, mobile=False):
    kw = dict(viewport={"width": w, "height": h}, accept_downloads=True, service_workers="block")
    if mobile:
        kw.update(is_mobile=True, has_touch=True, device_scale_factor=3)
    ctx = b.new_context(**kw)
    ctx.add_init_script(TRACK_JS)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: PAGE_ERRORS.append("%dx%d %s" % (w, h, e)))
    return ctx, pg


def boot(pg):
    pg.goto(URL, wait_until="load")
    deadline = time.time() + 25
    while time.time() < deadline:
        try:
            pg.evaluate("window.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))")
            c = pg.locator("#game canvas")
            if c.count() and c.first.is_visible():
                break
        except Exception:
            pass
        pg.wait_for_timeout(300)
    pg.wait_for_selector("#game canvas", timeout=5000)
    pg.wait_for_timeout(800)


def enter_game(pg):
    pg.wait_for_selector(".sitecard", timeout=30000)
    pg.evaluate("() => document.querySelector('.sitecard[data-site=\"alley\"]')?.click()")
    pg.wait_for_timeout(200)
    pg.evaluate("() => document.querySelector('[data-chips] .chip')?.click()")
    pg.wait_for_timeout(200)
    pg.wait_for_function(
        "() => { const b = document.querySelector('[data-open]'); return !!b && !b.disabled; }",
        timeout=10000,
    )
    pg.evaluate("() => document.querySelector('[data-open]')?.click()")
    pg.wait_for_function("() => !document.querySelector('.setup')", timeout=15000)
    pg.wait_for_timeout(400)


def wait_no_toasts(pg):
    try:
        pg.wait_for_function("() => document.querySelectorAll('#toasts .toast').length === 0", timeout=9000)
        return True
    except Exception:
        return False


def open_tab(pg, tab):
    pg.evaluate(
        """(tab) => { const b = document.querySelector('[data-tab="' + tab + '"]'); if (b) b.click(); }""",
        tab,
    )
    pg.wait_for_function(
        """(tab) => { const p = document.querySelector('.pane[data-pane="' + tab + '"]'); const w = p && p.closest('.modal'); return !!p && !p.hidden && !!w && !w.hidden; }""",
        arg=tab, timeout=15000,
    )
    pg.wait_for_timeout(350)


def close_modal_js(pg):
    pg.evaluate(
        "() => { const b = document.querySelector('.modal:not([hidden]) [data-mclose], .modal:not([hidden]) [data-prefs-dismiss]'); if (b) b.click(); }"
    )
    pg.wait_for_timeout(200)


def click_mealdeal(pg):
    pg.evaluate("() => document.querySelector('[data-act=\"mealdeal\"]')?.click()")


STATE_JS = r"""
() => {
  const q = (s) => document.querySelector(s);
  const cv = (el) => el ? (el.checkVisibility ? !!el.checkVisibility() : el.getClientRects().length > 0) : false;
  const rect = (el) => { if (!el) return null; const r = el.getBoundingClientRect(); return {x: r.left, y: r.top, w: r.width, h: r.height, r: r.right, b: r.bottom}; };
  const b = q('[data-toast-unread]');
  const v = q('[data-toast-unread-view]');
  const items = [...document.querySelectorAll('[data-toast-unread-item]')];
  const first = items[0] || null;
  const fc = first ? getComputedStyle(first) : null;
  const coveredEl = q('[data-toast-unread-covered]');
  const active = document.activeElement;
  const toastNodes = [...document.querySelectorAll('#toasts .toast')];
  const live = q('[data-toast-unread-live]');
  const rootStyle = getComputedStyle(document.documentElement);
  const tok = (n) => (rootStyle.getPropertyValue(n) || '').trim();
  const panel = q('.modal:not([hidden])');
  const z = (el) => (el ? getComputedStyle(el).zIndex : null);
  return {
    markVisible: cv(b), markHidden: b ? b.hidden : null,
    markText: b ? (b.textContent || '').trim() : null,
    markAria: b ? b.getAttribute('aria-label') : null,
    liveText: live ? (live.textContent || '').trim() : null,
    viewVisible: cv(v), viewHidden: v ? v.hidden : null,
    viewRole: v ? v.getAttribute('role') : null,
    viewAriaModal: v ? v.getAttribute('aria-modal') : null,
    viewAria: v ? v.getAttribute('aria-label') : null,
    items: items.map((e) => (e.textContent || '').trim()),
    itemTags: items.map((e) => e.tagName),
    itemExpanded: first ? first.getAttribute('aria-expanded') : null,
    itemWhiteSpace: fc ? fc.whiteSpace : null,
    itemTextOverflow: fc ? fc.textOverflow : null,
    itemOverflow: fc ? fc.overflow : null,
    itemScrollW: first ? first.scrollWidth : null,
    itemClientW: first ? first.clientWidth : null,
    itemScrollH: first ? first.scrollHeight : null,
    itemClientH: first ? first.clientHeight : null,
    coveredHidden: coveredEl ? coveredEl.hidden : null,
    coveredText: coveredEl ? (coveredEl.textContent || '').trim() : null,
    viewScrollW: v ? v.scrollWidth : null, viewClientW: v ? v.clientWidth : null,
    viewScrollH: v ? v.scrollHeight : null, viewClientH: v ? v.clientHeight : null,
    viewRect: rect(v),
    activeInView: !!(v && active && v.contains(active)),
    activeIsMark: !!(b && active === b),
    activeTag: active ? active.tagName : null,
    modalOpen: !!panel, modalName: panel ? (panel.className || '') : '',
    toasts: toastNodes.map((n) => (n.textContent || '').trim()),
    toastWrapDisplay: q('#toasts') ? getComputedStyle(q('#toasts')).display : null,
    kb: window.__kbCap ? { live: window.__kbCap.live, added: window.__kbCap.added, removed: window.__kbCap.removed } : null,
    tokens: {
      modal: tok('--z-modal'), settle: tok('--z-settle'), dayBase: tok('--z-dayreport-base'),
      guide: tok('--z-guide'), toast: tok('--z-toast'), event: tok('--z-event'),
      day: tok('--z-dayreport'), prefs: tok('--z-prefs'), unread: tok('--z-unread'),
    },
    z: {
      panel: z(panel), toasts: z(q('#toasts')), event: z(q('.eventmodal')),
      dayreport: z(q('.modal.dayreport')), prefmodal: z(q('.modal.prefmodal')),
      settle: z(q('.settlebar')), mark: z(b), view: z(v),
    },
    vw: window.innerWidth, vh: window.innerHeight,
  };
}
"""


def state(pg):
    return pg.evaluate(STATE_JS)


def rect_inside(r, vw, vh):
    return bool(r) and r["x"] >= -0.5 and r["y"] >= -0.5 and r["r"] <= vw + 0.5 and r["b"] <= vh + 0.5


def boot_to_modal(b, w=1440, h=900, mobile=False):
    ctx, pg = new_page(b, w, h, mobile)
    boot(pg)
    tree_ok, tree_why = probe_tree.check_tree(pg)
    enter_game(pg)
    wait_no_toasts(pg)
    open_tab(pg, "shop")
    return ctx, pg, tree_ok, tree_why


def verdict_1217(s):
    return bool(
        "新消息 3" in (s["markText"] or "")
        and "还有 1 条被覆盖" in (s["markText"] or "")
        and "还有 1 条被覆盖" in (s["markAria"] or "")
        and s["liveText"] == "新消息 3 条，还有 1 条被覆盖"
        and s["viewVisible"]
        and s["coveredHidden"] is False
        and "还有 1 条被覆盖" in (s["coveredText"] or "")
        and s["items"] == list(reversed(s["toasts"]))[:3]
        and len(s["items"]) == 3
    )


def verdict_1228(before, after):
    if not after["viewVisible"] or len(after["items"]) < 3:
        return False
    return bool(
        after["items"] == list(reversed(after["toasts"]))[:3]
        and after["items"][0] == after["toasts"][-1]
        and after["items"][0] != (before["items"][0] if before["items"] else None)
        and "还有 2 条被覆盖" in (after["coveredText"] or "")
        and "还有 2 条被覆盖" in (after["markText"] or "")
    )


def run_1217_1228(b):
    ctx, pg, tree_ok, tree_why = boot_to_modal(b)
    check("z_tree_assert", tree_ok, tree_why)
    for _ in range(4):
        click_mealdeal(pg)
        pg.wait_for_timeout(160)
    pg.wait_for_timeout(200)
    m = state(pg)
    base_kb = m["kb"]["live"] if m["kb"] else None
    # 点标记开浮层（P1229 的 dialog / focus trap / Esc 也在这一步之后量）
    pg.evaluate("() => document.querySelector('[data-toast-unread]')?.click()")
    pg.wait_for_timeout(250)
    o = state(pg)
    pg.screenshot(path=str(EVID / "unread-covered-1440.png"))
    check(
        "p1217_covered",
        verdict_1217(o),
        "mark=%r aria=%r live=%r covered=%r items=%d toasts=%d"
        % (o["markText"], o["markAria"], o["liveText"], o["coveredText"], len(o["items"]), len(o["toasts"])),
    )
    RUNTIME["after_open"] = o

    check(
        "p1229_dialog_attrs",
        o["viewVisible"] and o["viewRole"] == "dialog" and o["viewAriaModal"] == "true" and o["viewAria"] == "未读消息",
        "role=%r aria-modal=%r aria-label=%r viewVis=%s" % (o["viewRole"], o["viewAriaModal"], o["viewAria"], o["viewVisible"]),
    )

    # P1228：浮层开着时再来 1 条
    click_mealdeal(pg)
    pg.wait_for_timeout(250)
    after = state(pg)
    check(
        "p1228_live_append",
        verdict_1228(o, after),
        "items=%s toasts=%s covered=%r mark=%r"
        % (after["items"][:3], after["toasts"], after["coveredText"], after["markText"]),
    )

    # P1229：Tab 打环（以当前打开的浮层）
    tab_inside = True
    for _ in range(8):
        pg.keyboard.press("Tab")
        pg.wait_for_timeout(40)
        if not state(pg)["activeInView"]:
            tab_inside = False
            break
    shift_inside = True
    for _ in range(6):
        pg.keyboard.press("Shift+Tab")
        pg.wait_for_timeout(40)
        if not state(pg)["activeInView"]:
            shift_inside = False
            break
    check("p1229_focus_trap", tab_inside and shift_inside, "tab×8 inside=%s · shift+tab×6 inside=%s" % (tab_inside, shift_inside))

    # P1232：开浮层时 capture keydown 监听应 +1
    kb_open = state(pg)["kb"]
    check(
        "p1232_esc_listener_bound",
        base_kb is not None and kb_open["live"] == base_kb + 1,
        "base=%s open=%s added=%s removed=%s" % (base_kb, kb_open["live"], kb_open["added"], kb_open["removed"]),
    )

    # P1229 Esc：只关浮层（面板还在）、焦点回标记；P1232 解绑
    pg.keyboard.press("Escape")
    pg.wait_for_timeout(250)
    e = state(pg)
    check(
        "p1229_esc_only_view",
        (not e["viewVisible"]) and e["markVisible"] and e["activeIsMark"] and e["modalOpen"],
        "viewVis=%s markVis=%s activeIsMark=%s modal=%s" % (e["viewVisible"], e["markVisible"], e["activeIsMark"], e["modalName"]),
    )
    kb_closed = e["kb"]
    check(
        "p1232_esc_listener_unbound",
        base_kb is not None and kb_closed["live"] == base_kb,
        "base=%s after-esc=%s added=%s removed=%s" % (base_kb, kb_closed["live"], kb_closed["added"], kb_closed["removed"]),
    )
    ctx.close()


def run_1230(b):
    ctx, pg, _, _ = boot_to_modal(b, 375, 667, mobile=True)
    click_mealdeal(pg)
    pg.wait_for_timeout(200)
    pg.evaluate("() => document.querySelector('[data-toast-unread]')?.click()")
    pg.wait_for_timeout(250)
    before = state(pg)

    LONG = "今天下午的老师傅又来了，说这锅汤火候正好，添了一碗粉还加了两份酸笋，顺便提醒今晚八点前要把明日订单报给合作社。"
    pg.evaluate(
        """(t) => { const it = document.querySelector('[data-toast-unread-item]'); if (it) it.textContent = t; }""",
        LONG,
    )
    pg.wait_for_timeout(120)
    col = state(pg)
    ellipsis_ok = (
        col["itemWhiteSpace"] == "nowrap"
        and col["itemTextOverflow"] == "ellipsis"
        and col["itemScrollW"] > col["itemClientW"] + 1
    )
    # 点条目展开（真鼠标点）
    pg.locator("[data-toast-unread-item]").first.click(timeout=3000)
    pg.wait_for_timeout(200)
    ex = state(pg)
    pg.screenshot(path=str(EVID / "unread-375-expanded.png"))
    full_ok = (
        ex["itemExpanded"] == "true"
        and ex["itemWhiteSpace"] == "normal"
        and ex["itemScrollH"] <= ex["itemClientH"] + 2
        and ex["viewScrollW"] <= ex["viewClientW"] + 2
        and rect_inside(ex["viewRect"], ex["vw"], ex["vh"])
        and ex["items"] and ex["items"][0] == LONG
    )
    pg.locator("[data-toast-unread-item]").first.click(timeout=3000)
    pg.wait_for_timeout(150)
    re = state(pg)
    collapse_ok = re["itemExpanded"] == "false" and re["itemWhiteSpace"] == "nowrap"
    check(
        "p1230_375_long_text",
        ellipsis_ok and full_ok and collapse_ok,
        "collapse ellipsis=%s · expanded full=%s (expanded=%s ws=%s itemScrollH=%s clientH=%s viewScrollW=%s clientW=%s) · recollapse=%s"
        % (ellipsis_ok, full_ok, ex["itemExpanded"], ex["itemWhiteSpace"], ex["itemScrollH"], ex["itemClientH"],
           ex["viewScrollW"], ex["viewClientW"], collapse_ok),
    )
    RUNTIME["vp375"] = {"before": before, "after_inject": col, "expanded": ex, "collapsed_again": re}
    ctx.close()


def run_1230_1440(b):
    ctx, pg, _, _ = boot_to_modal(b)
    click_mealdeal(pg)
    pg.wait_for_timeout(200)
    pg.evaluate("() => document.querySelector('[data-toast-unread]')?.click()")
    pg.wait_for_timeout(250)
    s = state(pg)
    ok = (
        s["viewVisible"]
        and s["itemWhiteSpace"] == "nowrap"
        and s["itemTextOverflow"] == "ellipsis"
        and s["viewScrollW"] <= s["viewClientW"] + 2
        and rect_inside(s["viewRect"], s["vw"], s["vh"])
    )
    check("p1230_1440_default", ok, "ws=%s overflow=%s viewScrollW=%s clientW=%s" % (
        s["itemWhiteSpace"], s["itemTextOverflow"], s["viewScrollW"], s["viewClientW"]))
    ctx.close()


Z_EXPECT = {
    "--z-modal": "50", "--z-settle": "60", "--z-dayreport-base": "70", "--z-guide": "72",
    "--z-toast": "80", "--z-event": "82", "--z-dayreport": "90", "--z-prefs": "96", "--z-unread": "97",
}


def css_strip_comments(css):
    return re.sub(r"/\*[\s\S]*?\*/", "", css)


def run_1231(b, css_text):
    # 源码
    code = css_strip_comments(css_text).replace("\r\n", "\n")
    toks = {m.group(1): m.group(2) for m in re.finditer(r"(--z-[a-z0-9-]+):\s*(-?\d+)\s*;", code)}
    tok_ok = all(toks.get(k) == v for k, v in Z_EXPECT.items())
    rules = {
        ".modal": "--z-modal", ".eventmodal": "--z-event", "#toasts": "--z-toast",
        ".dayreport": "--z-dayreport-base", ".settlebar": "--z-settle",
        ".modal.dayreport": "--z-dayreport", ".modal.prefmodal": "--z-prefs",
        ".toastunread": "--z-unread", ".toastunreadview": "--z-unread",
    }
    rule_ok = True
    details = []
    for sel, tok in rules.items():
        mm = re.search(re.escape(sel) + r"\s*\{([^{}]*)\}", code)
        body = mm.group(1) if mm else ""
        good = re.search(r"z-index:\s*var\(" + re.escape(tok) + r"\)", body) is not None
        details.append("%s=%s" % (sel, good))
        if not good:
            rule_ok = False
    check("p1231_tokens_source", tok_ok and rule_ok, "tokens=%s · rules=%s" % (
        {k: toks.get(k) for k in Z_EXPECT}, "; ".join(details)))

    ctx, pg = new_page(b)
    boot(pg)
    enter_game(pg)
    open_tab(pg, "shop")
    z = state(pg)
    want = {"panel": "50", "toasts": "80", "event": "82", "dayreport": "90", "prefmodal": "96", "settle": "60"}
    z_ok = all(z["z"].get(k) == v for k, v in want.items())
    tok_rt_ok = all(z["tokens"].get(k) == v.strip("-") for k, v in {
        "modal": "50", "settle": "60", "dayBase": "70", "guide": "72", "toast": "80",
        "event": "82", "day": "90", "prefs": "96", "unread": "97",
    }.items())
    check("p1231_tokens_runtime", z_ok and tok_rt_ok, "computed=%s tokens=%s" % (z["z"], z["tokens"]))
    ctx.close()


def run_source_p1232():
    ts = HUD_TS.read_text(encoding="utf-8")
    ok = (
        'window.addEventListener("keydown", onUnreadEsc, true);' in ts
        and 'window.removeEventListener("keydown", onUnreadEsc, true);' in ts
        and "const bindUnreadEsc = (): void => {" in ts
        and "const unbindUnreadEsc = (): void => {" in ts
        and "function onUnreadEsc(e: KeyboardEvent): void {" in ts
    )
    check("p1232_source_pair", ok, "add/remove 成对 + bind/unbind + handler")


def _changed(paths):
    try:
        d = subprocess.run(["git", "diff", "--name-only", "main", "--"] + paths, cwd=str(ROOT),
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        return [x for x in (d.stdout or "").splitlines() if x.strip()]
    except Exception as exc:  # noqa: BLE001
        return ["git 失败：%s" % exc]


# ---------------- 消融（dev only） ----------------

MUTATIONS = {
    "covered": {
        "file": "hud.ts",
        "find": "if (rec?.unread) unreadCovered += 1;",
        "replace": "// MB58 mutate: 不记被覆盖",
    },
    "live": {
        "file": "hud.ts",
        "find": "const sig = unreadSigOf(texts, unreadCovered);",
        "replace": "const sig = unreadViewSig; // MB58 mutate: 浮层开着时不重画",
    },
    "dialog": {
        "file": "hud.ts",
        "find": 'unreadView.setAttribute("role", "dialog");',
        "replace": 'unreadView.setAttribute("role", "group"); // MB58 mutate',
    },
    "expand": {
        "file": "hud.ts",
        "find": 'item.setAttribute("aria-expanded", expanded ? "false" : "true");',
        "replace": 'item.setAttribute("aria-expanded", "false"); // MB58 mutate: 不展开',
    },
    "tokens": {
        "file": "hud.css",
        "find": "--z-toast: 80;",
        "replace": "--z-toast: 1; /* MB58 mutate: 改坏 token 值 */",
    },
    "esc": {
        "file": "hud.ts",
        "find": 'window.removeEventListener("keydown", onUnreadEsc, true);',
        "replace": "// MB58 mutate: 不解绑",
    },
}


def mutate(b, which):
    spec = MUTATIONS[which]
    path = HUD_TS if spec["file"] == "hud.ts" else HUD_CSS
    orig = path.read_bytes()
    text = orig.decode("utf-8")
    find = spec["find"]
    if find not in text:
        print("SKIP：%s 找不到消融锚点（源码改过？）：%s" % (which, find), flush=True)
        return 0
    mut = text.replace(find, spec["replace"], 1)
    try:
        path.write_bytes(mut.encode("utf-8"))
        time.sleep(1.0)
        red = False
        detail = ""
        if which == "covered":
            ctx, pg, _, _ = boot_to_modal(b)
            for _ in range(4):
                click_mealdeal(pg)
                pg.wait_for_timeout(160)
            pg.wait_for_timeout(200)
            m = state(pg)
            ok = verdict_1217(m)
            red = not ok
            detail = "mark=%r covered=%r items=%d" % (m["markText"], m["coveredText"], len(m["items"]))
            ctx.close()
        elif which == "live":
            ctx, pg, _, _ = boot_to_modal(b)
            for _ in range(4):
                click_mealdeal(pg)
                pg.wait_for_timeout(160)
            pg.wait_for_timeout(200)
            pg.evaluate("() => document.querySelector('[data-toast-unread]')?.click()")
            pg.wait_for_timeout(250)
            o = state(pg)
            click_mealdeal(pg)
            pg.wait_for_timeout(250)
            after = state(pg)
            red = not verdict_1228(o, after)
            detail = "items=%s toasts=%s covered=%r" % (after["items"][:3], after["toasts"], after["coveredText"])
            ctx.close()
        elif which == "dialog":
            ctx, pg, _, _ = boot_to_modal(b)
            for _ in range(4):
                click_mealdeal(pg)
                pg.wait_for_timeout(160)
            pg.evaluate("() => document.querySelector('[data-toast-unread]')?.click()")
            pg.wait_for_timeout(250)
            o = state(pg)
            ok = o["viewRole"] == "dialog" and o["viewAriaModal"] == "true"
            red = not ok
            detail = "role=%r aria-modal=%r" % (o["viewRole"], o["viewAriaModal"])
            ctx.close()
        elif which == "expand":
            ctx, pg, _, _ = boot_to_modal(b, 375, 667, mobile=True)
            click_mealdeal(pg)
            pg.wait_for_timeout(200)
            pg.evaluate("() => document.querySelector('[data-toast-unread]')?.click()")
            pg.wait_for_timeout(250)
            pg.evaluate(
                """() => { const it = document.querySelector('[data-toast-unread-item]'); if (it) it.textContent = '今天下午的老师傅又来了，说这锅汤火候正好，添了一碗粉还加了两份酸笋，顺便提醒今晚八点前要把明日订单报给合作社。'; }"""
            )
            pg.wait_for_timeout(100)
            pg.locator("[data-toast-unread-item]").first.click(timeout=3000)
            pg.wait_for_timeout(200)
            ex = state(pg)
            ok = ex["itemExpanded"] == "true" and ex["itemWhiteSpace"] == "normal"
            red = not ok
            detail = "expanded=%r ws=%r" % (ex["itemExpanded"], ex["itemWhiteSpace"])
            ctx.close()
        elif which == "tokens":
            css = HUD_CSS.read_text(encoding="utf-8")
            ctx, pg = new_page(b)
            boot(pg)
            enter_game(pg)
            open_tab(pg, "shop")
            z = state(pg)
            want = {"panel": "50", "toasts": "80", "event": "82", "dayreport": "90", "prefmodal": "96", "settle": "60"}
            ok = all(z["z"].get(k) == v for k, v in want.items())
            red = not ok
            detail = "computed=%s tokens=%s" % (z["z"], z["tokens"])
            ctx.close()
        else:  # esc
            ctx, pg, _, _ = boot_to_modal(b)
            for _ in range(4):
                click_mealdeal(pg)
                pg.wait_for_timeout(160)
            pg.wait_for_timeout(200)
            base = state(pg)["kb"]["live"]
            pg.evaluate("() => document.querySelector('[data-toast-unread]')?.click()")
            pg.wait_for_timeout(250)
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(250)
            e = state(pg)
            ok = e["kb"]["live"] == base
            red = not ok
            detail = "base=%s after=%s added=%s removed=%s viewHidden=%s" % (
                base, e["kb"]["live"], e["kb"]["added"], e["kb"]["removed"], e["viewHidden"])
            ctx.close()
        line = ("FAIL p_%s  · 消融后没能通过（红，符合预期） · %s" % (which, detail)) if red else (
            "PASS p_%s  · 消融后仍然通过（红样没红！） · %s" % (which, detail))
        print(line, flush=True)
        (EVID / ("mutate-red-%s.txt" % which)).write_text(line + "\n", encoding="utf-8")
        return 0 if red else 1
    finally:
        path.write_bytes(orig)
        time.sleep(0.6)


def main():
    global URL
    probe_watchdog.arm("mb58")
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--mutate", choices=list(MUTATIONS.keys()), default=None)
    args = ap.parse_args()
    URL = args.url
    print("URL", URL, "mutate=%s" % args.mutate, flush=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        if args.mutate:
            if not dev_guard.serves_source(URL, "unreadMarkText", "/src/ui/hud.ts", 200000):
                print("SKIP：服务的是构建产物（preview），消融要在 dev 上跑", flush=True)
                b.close()
                return 0
            rc = mutate(b, args.mutate)
            b.close()
            return rc

        run_1217_1228(b)
        run_1230(b)
        run_1230_1440(b)
        run_1231(b, HUD_CSS.read_text(encoding="utf-8"))
        run_source_p1232()
        b.close()

    sim_changed = _changed(["game/src/sim"])
    check("s_sim_untouched", len(sim_changed) == 0, "sim 改动 %d 个 %s" % (len(sim_changed), sim_changed[:3]))
    check("h_no_pageerror", len(PAGE_ERRORS) == 0, "pageerror %d 条 %s" % (len(PAGE_ERRORS), PAGE_ERRORS[:3]))

    ok_all = all(r["ok"] for r in ROWS)
    payload = {"url": URL, "ok": ok_all, "rows": ROWS, "runtime": RUNTIME, "pageErrors": PAGE_ERRORS}
    (EVID / "mb58-probe.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print("\n%d/%d PASS  %s" % (sum(1 for r in ROWS if r["ok"]), len(ROWS), "" if ok_all else "—— 有红"), flush=True)
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
