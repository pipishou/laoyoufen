# -*- coding: utf-8 -*-
"""批 MB62′（P1235 / P1236 / P1237 / P1238 / P1239）· 未读浮层尾探针。

判据：
  p1235_expand_survives  1440×900：展开一条 → 再来 1 条新 toast（列表重画）→ 原条目仍 aria-expanded=true
  p1235_new_item_collapsed 1440×900：重画后新来的第 1 条默认折叠（aria-expanded=false）
  p1236_covered_zero     3 条无覆盖时 aria-label / live 仍是旧读法
  p1236_covered_aria_live 连发 4 条（covered=1）→ aria-label 与 live 都含「还有 1 条被覆盖」
  p1237_<w>x<h>_longtext  375/768/1440 长文默认一行省略；展开后全文可见、不裁、不越视口
  p1237_<w>x<h>_live_combo 同视口：展开着再来一条 → 旧条目仍展开、新条目默认折叠
  p1238_guide_source     guide.css 的 .guide / .guiderestore 走 var(--z-*)；无数字 z-index
  p1238_guide_runtime    .guide computed z-index 仍 72
  p1239_esc_only_view    Esc 只关浮层、面板仍开、焦点回标记
  p1239_listener_balance 开浮层 capture 监听 +1、Esc 后回基线
  z_tree_assert / s_sim_untouched / h_no_pageerror
  --mutate expand|covered  消融红样（dev 4249）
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
EVID = GAME / "data" / "evidence" / "mb62-2026-12-17"
EVID.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(HERE))

from playwright.sync_api import sync_playwright  # noqa: E402
import dev_guard  # noqa: E402
import probe_watchdog  # noqa: E402
import probe_tree  # noqa: E402

URL = os.environ.get("PW_URL", "http://localhost:4250/")
HUD_TS = GAME / "src" / "ui" / "hud.ts"
HUD_CSS = GAME / "src" / "ui" / "hud.css"
GUIDE_CSS = GAME / "src" / "ui" / "guide.css"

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
  const coveredEl = q('[data-toast-unread-covered]');
  const active = document.activeElement;
  const live = q('[data-toast-unread-live]');
  const panel = q('.modal:not([hidden])');
  const guide = q('.guide');
  return {
    markVisible: cv(b), markHidden: b ? b.hidden : null,
    markText: b ? (b.textContent || '').trim() : null,
    markAria: b ? b.getAttribute('aria-label') : null,
    liveText: live ? (live.textContent || '').trim() : null,
    viewVisible: cv(v), viewHidden: v ? v.hidden : null,
    items: items.map((e) => (e.textContent || '').trim()),
    itemsExpanded: items.map((e) => e.getAttribute('aria-expanded')),
    itemsWhiteSpace: items.map((e) => getComputedStyle(e).whiteSpace),
    itemsTextOverflow: items.map((e) => getComputedStyle(e).textOverflow),
    itemsOverflow: items.map((e) => getComputedStyle(e).overflow),
    itemsScrollW: items.map((e) => e.scrollWidth),
    itemsClientW: items.map((e) => e.clientWidth),
    itemsScrollH: items.map((e) => e.scrollHeight),
    itemsClientH: items.map((e) => e.clientHeight),
    coveredHidden: coveredEl ? coveredEl.hidden : null,
    coveredText: coveredEl ? (coveredEl.textContent || '').trim() : null,
    viewScrollW: v ? v.scrollWidth : null, viewClientW: v ? v.clientWidth : null,
    viewScrollH: v ? v.scrollHeight : null, viewClientH: v ? v.clientHeight : null,
    viewOverflowY: v ? getComputedStyle(v).overflowY : null,
    viewRect: rect(v),
    activeInView: !!(v && active && v.contains(active)),
    activeIsMark: !!(b && active === b),
    modalOpen: !!panel,
    toasts: [...document.querySelectorAll('#toasts .toast')].map((n) => (n.textContent || '').trim()),
    kb: window.__kbCap ? { live: window.__kbCap.live, added: window.__kbCap.added, removed: window.__kbCap.removed } : null,
    guideZ: guide ? getComputedStyle(guide).zIndex : null,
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


def verdict_1236_covered(s):
    return bool(
        "还有 1 条被覆盖" in (s["markAria"] or "")
        and "还有 1 条被覆盖" in (s["liveText"] or "")
        and "还有 1 条被覆盖" in (s["markText"] or "")
    )


def scenario_1235(b, tree=None):
    ctx, pg, tree_ok, tree_why = boot_to_modal(b)
    if tree is not None:
        check("z_tree_assert", tree_ok, tree_why)
        tree[0] = (tree_ok, tree_why)
    for _ in range(3):
        click_mealdeal(pg)
        pg.wait_for_timeout(160)
    pg.wait_for_timeout(200)
    s0 = state(pg)
    base_kb = s0["kb"]["live"] if s0["kb"] else None
    pg.evaluate("() => document.querySelector('[data-toast-unread]')?.click()")
    pg.wait_for_timeout(250)
    o = state(pg)
    pg.locator("[data-toast-unread-item]").first.click(timeout=3000)
    pg.wait_for_timeout(150)
    exp = state(pg)
    expanded_text = exp["items"][0] if exp["items"] else ""
    click_mealdeal(pg)
    pg.wait_for_timeout(250)
    after = state(pg)
    return {
        "ctx": ctx, "pg": pg, "s0": s0, "open": o, "expanded": exp, "after": after,
        "expandedText": expanded_text, "baseKb": base_kb,
    }


def verdict_1235(r):
    exp = r["expanded"]
    after = r["after"]
    if not exp["items"] or not after["items"]:
        return False, {"why": "no items"}
    if exp["itemsExpanded"][0] != "true" or exp["itemsWhiteSpace"][0] != "normal":
        return False, {"why": "before rerender not expanded", "exp": exp["itemsExpanded"][:3]}
    if after["itemsExpanded"][0] != "false":
        return False, {"why": "new item should be collapsed", "after": after["itemsExpanded"]}
    if len(after["items"]) != 3:
        return False, {"why": "item count", "after": len(after["items"])}
    old_text = r["expandedText"]
    idx = after["items"].index(old_text)
    kept = after["itemsExpanded"][idx] == "true" and after["itemsWhiteSpace"][idx] == "normal"
    return kept, {"expandedText": old_text, "afterItems": after["items"], "afterExpanded": after["itemsExpanded"], "idx": idx}


def run_p1235_1236(b, tree):
    r = scenario_1235(b, tree)
    ctx, pg, s0, o, after, base_kb = r["ctx"], r["pg"], r["s0"], r["open"], r["after"], r["baseKb"]
    s0_ok = (
        s0["markVisible"]
        and s0["markText"] == "新消息 3"
        and s0["markAria"] == "新消息 3 条，点开看"
        and s0["liveText"] == "新消息 3 条"
        and "被覆盖" not in (s0["markAria"] or "")
        and "被覆盖" not in (s0["liveText"] or "")
    )
    check(
        "p1236_covered_zero",
        s0_ok,
        "mark=%r aria=%r live=%r" % (s0["markText"], s0["markAria"], s0["liveText"]),
    )
    v1235, d1235 = verdict_1235(r)
    check(
        "p1235_expand_survives",
        v1235,
        "expandedText=%r afterItems=%s afterExpanded=%s idx=%s" % (
            d1235.get("expandedText"), d1235.get("afterItems"), d1235.get("afterExpanded"), d1235.get("idx")),
    )
    check(
        "p1235_new_item_collapsed",
        bool(after["items"]) and after["itemsExpanded"][0] == "false",
        "afterExpanded[0]=%s" % (after["itemsExpanded"][0] if after["itemsExpanded"] else None),
    )
    check(
        "p1236_covered_aria_live",
        verdict_1236_covered(after),
        "mark=%r aria=%r live=%r" % (after["markText"], after["markAria"], after["liveText"]),
    )
    check(
        "p1238_guide_runtime",
        r["s0"]["guideZ"] == "72",
        "guide computed z-index=%r" % (r["s0"]["guideZ"],),
    )
    # P1239：Esc 只关浮层、面板仍开、焦点回标记；capture 监听回基线
    open_kb = o["kb"]["live"] if o["kb"] else None
    pg.keyboard.press("Escape")
    pg.wait_for_timeout(250)
    e = state(pg)
    check(
        "p1239_esc_only_view",
        (not e["viewVisible"]) and e["modalOpen"] and e["markVisible"] and e["activeIsMark"],
        "viewVis=%s modalOpen=%s markVis=%s activeIsMark=%s" % (
            e["viewVisible"], e["modalOpen"], e["markVisible"], e["activeIsMark"]),
    )
    check(
        "p1239_listener_balance",
        base_kb is not None and open_kb == base_kb + 1 and e["kb"]["live"] == base_kb,
        "base=%s open=%s afterEsc=%s added=%s removed=%s" % (
            base_kb, open_kb, e["kb"]["live"], e["kb"]["added"], e["kb"]["removed"]),
    )
    RUNTIME["p1235_1236"] = {"s0": s0, "open": o, "expanded": r["expanded"], "after": after, "afterEsc": e}
    ctx.close()


LONG = "今天下午的老师傅又来了，说这锅汤火候正好，添了一碗粉还加了两份酸笋，顺便提醒今晚八点前要把明日订单报给合作社。"


def scenario_1237(b, w, h):
    mobile = w <= 480
    ctx, pg, _, _ = boot_to_modal(b, w, h, mobile)
    click_mealdeal(pg)
    pg.wait_for_timeout(200)
    pg.evaluate("() => document.querySelector('[data-toast-unread]')?.click()")
    pg.wait_for_timeout(250)
    before = state(pg)
    pg.evaluate(
        """(t) => { const it = document.querySelector('[data-toast-unread-item]'); if (it) it.textContent = t; }""",
        LONG,
    )
    pg.wait_for_timeout(120)
    col = state(pg)
    ellipsis_ok = (
        col["itemsWhiteSpace"][0] == "nowrap"
        and col["itemsTextOverflow"][0] == "ellipsis"
        and col["itemsScrollW"][0] > col["itemsClientW"][0] + 1
    )
    pg.locator("[data-toast-unread-item]").first.click(timeout=3000)
    pg.wait_for_timeout(200)
    ex = state(pg)
    no_clip = (
        ex["itemsExpanded"][0] == "true"
        and ex["itemsWhiteSpace"][0] == "normal"
        and ex["itemsScrollH"][0] <= ex["itemsClientH"][0] + 2
        and ex["viewScrollW"] <= ex["viewClientW"] + 2
        and (ex["viewScrollH"] <= ex["viewClientH"] + 2 or ex["viewOverflowY"] == "auto")
        and rect_inside(ex["viewRect"], ex["vw"], ex["vh"])
        and ex["items"][0] == LONG
    )
    pg.screenshot(path=str(EVID / ("p1237-%dx%d-expanded.png" % (w, h))))
    click_mealdeal(pg)
    pg.wait_for_timeout(250)
    combo = state(pg)
    combo_ok = (
        len(combo["items"]) == 2
        and combo["itemsExpanded"][0] == "false"
        and combo["itemsExpanded"][1] == "true"
        and combo["itemsWhiteSpace"][1] == "normal"
    )
    return {"ctx": ctx, "before": before, "col": col, "expanded": ex, "combo": combo,
            "ellipsisOk": ellipsis_ok, "noClip": no_clip, "comboOk": combo_ok}


def run_1237(b, w, h):
    r = scenario_1237(b, w, h)
    check(
        "p1237_%dx%d_longtext" % (w, h),
        r["ellipsisOk"] and r["noClip"],
        "ellipsis=%s noClip=%s expanded=%s ws=%s scrollH=%s clientH=%s viewSW=%s viewCW=%s viewSH=%s viewCH=%s" % (
            r["ellipsisOk"], r["noClip"],
            r["expanded"]["itemsExpanded"][:1], r["expanded"]["itemsWhiteSpace"][:1],
            r["expanded"]["itemsScrollH"][:1], r["expanded"]["itemsClientH"][:1],
            r["expanded"]["viewScrollW"], r["expanded"]["viewClientW"],
            r["expanded"]["viewScrollH"], r["expanded"]["viewClientH"],
        ),
    )
    check(
        "p1237_%dx%d_live_combo" % (w, h),
        r["comboOk"],
        "afterCombo itemsExpanded=%s ws=%s items=%s" % (
            r["combo"]["itemsExpanded"], r["combo"]["itemsWhiteSpace"], r["combo"]["items"]),
    )
    RUNTIME["vp%dx%d" % (w, h)] = {k: r[k] for k in ("before", "col", "expanded", "combo")}
    r["ctx"].close()


def run_source_checks():
    guide = re.sub(r"/\*[\s\S]*?\*/", "", GUIDE_CSS.read_text(encoding="utf-8")).replace("\r\n", "\n")
    gblock = re.search(r"\.guide\s*\{([^{}]*)\}", guide)
    rblock = re.search(r"\.guiderestore\s*\{([^{}]*)\}", guide)
    source_ok = (
        bool(gblock) and bool(re.search(r"z-index:\s*var\(--z-guide\)", gblock.group(1)))
        and bool(rblock) and bool(re.search(r"z-index:\s*var\(--z-guide-restore\)", rblock.group(1)))
        and re.search(r"z-index:\s*-?\d+", guide) is None
    )
    check("p1238_guide_source", source_ok, "guide block=%s restore block=%s hasNumeric=%s" % (
        bool(gblock and re.search(r"z-index:\s*var\(--z-guide\)", gblock.group(1))),
        bool(rblock and re.search(r"z-index:\s*var\(--z-guide-restore\)", rblock.group(1))),
        bool(re.search(r"z-index:\s*-?\d+", guide)),
    ))
    hud_css = re.sub(r"/\*[\s\S]*?\*/", "", HUD_CSS.read_text(encoding="utf-8")).replace("\r\n", "\n")
    tokens_ok = (
        re.search(r"--z-guide:\s*72\s*;", hud_css) is not None
        and re.search(r"--z-guide-restore:\s*41\s*;", hud_css) is not None
    )
    check("p1238_tokens_source", tokens_ok, "hud.css :root --z-guide=72 / --z-guide-restore=41")


def _changed(paths):
    try:
        d = subprocess.run(["git", "diff", "--name-only", "main", "--"] + paths, cwd=str(ROOT),
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        return [x for x in (d.stdout or "").splitlines() if x.strip()]
    except Exception as exc:  # noqa: BLE001
        return ["git 失败：%s" % exc]


MUTATIONS = {
    "expand": {
        "file": "hud.ts",
        "find": "if (src && expandedUnread.has(src)) {",
        "replace": "if (false) { // MB62 mutate: 重画一律折叠",
    },
    "covered": {
        "file": "hud.ts",
        "find": "unreadCovered > 0 ? unreadLiveText(n, unreadCovered) : unreadLiveText(n)",
        "replace": "unreadLiveText(n) /* MB62 mutate: 不念覆盖数 */",
    },
}


def mutate(b, which):
    spec = MUTATIONS[which]
    path = HUD_TS if spec["file"] == "hud.ts" else HUD_CSS
    orig = path.read_bytes()
    text = orig.decode("utf-8")
    if spec["find"] not in text:
        print("SKIP：%s 找不到消融锚点：%s" % (which, spec["find"]), flush=True)
        return 0
    mut = text.replace(spec["find"], spec["replace"], 1)
    try:
        path.write_bytes(mut.encode("utf-8"))
        time.sleep(1.0)
        red = False
        detail = ""
        if which == "expand":
            r = scenario_1235(b)
            ok, d = verdict_1235(r)
            red = not ok
            detail = "afterItems=%s afterExpanded=%s idx=%s" % (
                d.get("afterItems"), d.get("afterExpanded"), d.get("idx"))
            r["ctx"].close()
        else:
            ctx, pg, _, _ = boot_to_modal(b)
            for _ in range(4):
                click_mealdeal(pg)
                pg.wait_for_timeout(160)
            pg.wait_for_timeout(200)
            s = state(pg)
            ok = verdict_1236_covered(s)
            red = not ok
            detail = "mark=%r aria=%r live=%r" % (s["markText"], s["markAria"], s["liveText"])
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
    probe_watchdog.arm("mb62")
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--mutate", choices=list(MUTATIONS.keys()), default=None)
    args = ap.parse_args()
    URL = args.url
    print("URL", URL, "mutate=%s" % args.mutate, flush=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        if args.mutate:
            if not dev_guard.serves_source(URL, "renderUnreadRows", "/src/ui/hud.ts", 220000):
                print("SKIP：服务的是构建产物（preview），消融要在 dev 上跑", flush=True)
                b.close()
                return 0
            rc = mutate(b, args.mutate)
            b.close()
            return rc
        tree = [None]
        run_p1235_1236(b, tree)
        for w, h in ((375, 667), (768, 1024), (1440, 900)):
            run_1237(b, w, h)
        run_source_checks()
        b.close()

    sim_changed = _changed(["game/src/sim"])
    check("s_sim_untouched", len(sim_changed) == 0, "sim 改动 %d 个 %s" % (len(sim_changed), sim_changed[:3]))
    check("h_no_pageerror", len(PAGE_ERRORS) == 0, "pageerror %d 条 %s" % (len(PAGE_ERRORS), PAGE_ERRORS[:3]))

    ok_all = all(r["ok"] for r in ROWS)
    payload = {"url": URL, "ok": ok_all, "rows": ROWS, "runtime": RUNTIME, "pageErrors": PAGE_ERRORS}
    (EVID / "mb62-probe.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print("\n%d/%d PASS  %s" % (sum(1 for r in ROWS if r["ok"]), len(ROWS), "" if ok_all else "—— 有红"), flush=True)
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
