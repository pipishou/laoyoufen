# -*- coding: utf-8 -*-
"""批 MB65′（P1274 / P1275）· 窄屏面板头探针。

判据（真界面 Playwright，dev 或 preview）：
  a_<w>x<h>_title_readable   标题 ≥120×≤50、可见、不压任何可见页签（重叠 >2px 即红）
  b_<w>x<h>_recipe_visible   当前「配方」页签完整落在 .mtabs 可视框内
  e_<w>x<h>_tab_floor        7 枚页签点按区都 ≥44 屏幕 px（宽高都量）
  c_<w>x<h>_click_all        逐一点 7 枚（配方→员工→店铺→手艺→比赛→图鉴→账本）：
                             激活页签、、pane、可视框都在，每次点击后 active 仍完整在条内
  f_1440x900_desktop_unchanged 桌面 1440×900：头高 ≤69.8、标题和页签仍同一行
  --mutate head              把窄屏 .modalhd 的 flex-wrap: wrap 换成 nowrap → 390 必红（红样落证据）

用法：
  python -X utf8 tools/gate/mb65_probe.py --url http://localhost:4250/
  python -X utf8 tools/gate/mb65_probe.py --url http://localhost:4249/ --mutate head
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
EVID = GAME / "data" / "evidence" / "mb65-2026-12-18"
EVID.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(HERE))

from playwright.sync_api import sync_playwright  # noqa: E402

import dev_guard  # noqa: E402
import probe_watchdog  # noqa: E402
import probe_tree  # noqa: E402

URL = os.environ.get("PW_URL", "http://localhost:4250/")
PANELS_TS = GAME / "src" / "ui" / "panels.ts"
HUD_RESP = GAME / "src" / "ui" / "hud.responsive.css"
TABS = ["recipe", "staff", "shop", "perk", "contest", "collection", "ledger"]
VIEWPORTS = [
    (390, 664, True),
    (375, 667, True),
    (320, 568, True),
    (430, 932, True),
    (667, 375, True),
    (768, 1024, False),
    (1440, 900, False),
]

ROWS = []
PAGE_ERRORS = []
RUNTIME = {}


def check(name, cond, detail=""):
    ok = bool(cond)
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + (("  · " + detail) if detail else ""), flush=True)
    return ok


def new_page(b, w=390, h=664, mobile=False):
    kw = dict(viewport={"width": w, "height": h}, accept_downloads=True, service_workers="block")
    if mobile:
        kw.update(is_mobile=True, has_touch=True, device_scale_factor=3)
    ctx = b.new_context(**kw)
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


def click_panel_tab(pg, tab):
    pg.evaluate(
        """(tab) => { const b = document.querySelector('.modal:not([hidden]) .modalhd [data-tab2="' + tab + '"]'); if (b) b.click(); }""",
        tab,
    )
    pg.wait_for_timeout(460)


def open_panel_recipe(pg):
    open_tab(pg, "shop")
    click_panel_tab(pg, "recipe")


STATE_JS = r"""
() => {
  const q = (s) => document.querySelector(s);
  const cv = (el) => el ? (el.checkVisibility ? !!el.checkVisibility() : el.getClientRects().length > 0) : false;
  const rect = (el) => {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return {x: r.left, y: r.top, w: r.width, h: r.height, r: r.right, b: r.bottom};
  };
  const inside = (a, b) => !!a && !!b && a.x >= b.x - 0.5 && a.r <= b.r + 0.5 && a.y >= b.y - 0.5 && a.b <= b.b + 0.5;
  const modal = q('.modal:not([hidden])');
  const scope = modal || document;
  const hd = scope.querySelector('.modalhd');
  const title = hd && hd.querySelector('.mtitle');
  const strip = hd && hd.querySelector('.mtabs');
  const close = hd && hd.querySelector('.mclose');
  const hdR = rect(hd), titleR = rect(title), stripR = rect(strip);
  const titleStyle = title ? getComputedStyle(title) : null;
  const stripStyle = strip ? getComputedStyle(strip) : null;
  const tabs = strip ? [...strip.querySelectorAll('[data-tab2]')] : [];
  const infos = tabs.map((el) => {
    const rr = rect(el);
    const st = getComputedStyle(el);
    return {
      id: el.dataset.tab2 || '', text: (el.textContent || '').trim(), visible: cv(el), rect: rr,
      w: rr ? rr.w : 0, h: rr ? rr.h : 0, minW: st.minWidth, minH: st.minHeight,
    };
  });
  const activeEl = strip ? strip.querySelector('[data-tab2].on') : null;
  const activeR = rect(activeEl);
  const activeInside = inside(activeR, stripR);
  const overlaps = [];
  if (titleR && cv(title) && stripR) {
    for (const t of infos) {
      if (!t.visible || !t.rect) continue;
      const clip = {
        x: Math.max(t.rect.x, stripR.x), r: Math.min(t.rect.r, stripR.r),
        y: Math.max(t.rect.y, stripR.y), b: Math.min(t.rect.b, stripR.b),
      };
      const ix = Math.min(titleR.r, clip.r) - Math.max(titleR.x, clip.x);
      const iy = Math.min(titleR.b, clip.b) - Math.max(titleR.y, clip.y);
      if (ix > 2 && iy > 2) overlaps.push(t.id);
    }
  }
  const paneEl = modal ? modal.querySelector('.pane:not([hidden])') : null;
  const singleRow = !!(titleR && stripR) && (Math.min(titleR.b, stripR.b) - Math.max(titleR.y, stripR.y) > 0);
  return {
    vw: window.innerWidth, vh: window.innerHeight,
    modalOpen: !!modal, pane: paneEl ? paneEl.dataset.pane : null,
    hd: hdR, hdWrap: hd ? getComputedStyle(hd).flexWrap : null,
    titleRect: titleR, titleVisible: cv(title),
    titleStyle: titleStyle ? {
      whiteSpace: titleStyle.whiteSpace, textOverflow: titleStyle.textOverflow,
      overflow: titleStyle.overflow, minWidth: titleStyle.minWidth, flex: titleStyle.flex,
    } : null,
    stripRect: stripR,
    stripStyle: stripStyle ? {
      overflowX: stripStyle.overflowX, scrollSnapType: stripStyle.scrollSnapType,
      scrollLeft: strip.scrollLeft, scrollWidth: strip.scrollWidth, clientWidth: strip.clientWidth,
      flex: stripStyle.flex, minWidth: stripStyle.minWidth,
    } : null,
    activeId: activeEl ? activeEl.dataset.tab2 : null,
    activeRect: activeR, activeVisible: cv(activeEl), activeInside,
    tabs: infos, tabCount: tabs.length, titleTabOverlaps: overlaps,
    closeRect: rect(close), closeVisible: cv(close),
    singleRow,
  };
}
"""


def state(pg):
    return pg.evaluate(STATE_JS)


def title_ok(s):
    tr = s.get("titleRect")
    return bool(
        s.get("titleVisible") and tr and tr["w"] >= 120 and 0 < tr["h"] <= 50
        and not s.get("titleTabOverlaps")
    )


def floor_ok(s):
    tabs = s.get("tabs") or []
    return bool(
        s.get("tabCount") == 7 and len(tabs) == 7
        and all(t["visible"] and t["w"] >= 43.5 and t["h"] >= 43.5 for t in tabs)
    )


def recipe_ok(s):
    return bool(
        s.get("activeId") == "recipe" and s.get("activeVisible") and s.get("activeInside")
        and s.get("pane") == "recipe"
    )


def brief(s):
    tr = s.get("titleRect") or {}
    sr = s.get("stripRect") or {}
    ar = s.get("activeRect") or {}
    return "title=%.1fx%.1f overlaps=%s strip=x%.1f..%.1f sl=%s active=%s x%.1f..%.1f inside=%s pane=%s" % (
        tr.get("w", 0), tr.get("h", 0), s.get("titleTabOverlaps"),
        sr.get("x", 0), sr.get("r", 0),
        (s.get("stripStyle") or {}).get("scrollLeft"),
        s.get("activeId"), ar.get("x", 0), ar.get("r", 0), s.get("activeInside"), s.get("pane"),
    )


def run_viewport(b, w, h, mobile, tree, first):
    ctx, pg = new_page(b, w, h, mobile)
    try:
        boot(pg)
        if first:
            tree[0] = probe_tree.check_tree(pg)
        enter_game(pg)
        open_panel_recipe(pg)
        s = state(pg)
        tag = "%dx%d" % (w, h)
        RUNTIME[tag] = s
        check("a_%s_title_readable" % tag, title_ok(s), brief(s))
        check("b_%s_recipe_visible" % tag, recipe_ok(s), brief(s))
        check("e_%s_tab_floor" % tag, floor_ok(s),
              "tabs=%s" % [(t["id"], round(t["w"], 1), round(t["h"], 1)) for t in s["tabs"]])

        if (w, h) == (390, 664):
            pg.screenshot(path=str(EVID / "mb65-390-recipe.png"))
            click_panel_tab(pg, "staff")
            ss = state(pg)
            pg.screenshot(path=str(EVID / "mb65-390-staff.png"))
            check("c_390_staff_click", ss["activeId"] == "staff" and ss["pane"] == "staff" and ss["activeInside"], brief(ss))
            click_panel_tab(pg, "recipe")
        if (w, h) == (1440, 900):
            pg.screenshot(path=str(EVID / "mb65-1440-recipe.png"))
            check(
                "f_1440x900_desktop_unchanged",
                bool(s["hd"] and s["hd"]["h"] <= 69.8 and s["singleRow"]),
                "hd=%.1f singleRow=%s hdWrap=%s" % ((s["hd"] or {}).get("h", 0), s["singleRow"], s.get("hdWrap")),
            )

        fails = []
        for tab in TABS:
            click_panel_tab(pg, tab)
            cur = state(pg)
            ok = cur["activeId"] == tab and cur["pane"] == tab and cur["activeVisible"] and cur["activeInside"]
            if not ok:
                fails.append("%s:%s/%s" % (tab, cur["activeId"], cur["pane"]))
        check("c_%s_click_all" % tag, not fails, "failed=%s; last=%s" % (fails[:4], brief(state(pg))))
    finally:
        ctx.close()


def block_of(src, needle):
    at = src.find(needle)
    if at < 0:
        return ""
    depth = 0
    for k in range(src.find("{", at), len(src)):
        if src[k] == "{":
            depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0:
                return src[at:k + 1]
    return ""


def run_source_checks():
    panels = re.sub(r"/\*[\s\S]*?\*/", "", PANELS_TS.read_text(encoding="utf-8")).replace("\r\n", "\n")
    panels = re.sub(r"(^|[^:])//[^\n]*", r"\1", panels)
    fn = block_of(panels, "function centerTab(")
    show = block_of(panels, "const show = (tab: PanelTab")
    check(
        "h_source_centerTab",
        bool(fn and 'if (sib.matches("[data-tab2]")) continue;' in fn
             and "scrollIntoView" not in fn and "scrollIntoView" not in show
             and "strip.scrollLeft +=" in fn),
        "centerTab=%d chars show=%d" % (len(fn), len(show)),
    )
    resp = re.sub(r"/\*[\s\S]*?\*/", "", HUD_RESP.read_text(encoding="utf-8")).replace("\r\n", "\n")
    media = block_of(resp, "@media (max-width: 767px)")
    title = block_of(media, ".modalhd .mtitle {")
    tabs = block_of(media, ".modalhd .mtabs {")
    hd = block_of(media, ".modalhd {")
    check(
        "h_source_narrow_head",
        bool(media and "flex-wrap: wrap;" in hd and "white-space: nowrap;" in title
             and "text-overflow: ellipsis;" in title and "min-width: 0;" in title
             and "order: 3;" in tabs and "flex: 0 0 100%;" in tabs
             and "scroll-snap-type: none;" in tabs),
        "media=%d hd=%d title=%d tabs=%d" % (len(media), len(hd), len(title), len(tabs)),
    )


def _changed(paths):
    try:
        d = subprocess.run(
            ["git", "diff", "--name-only", "main", "--"] + paths, cwd=str(ROOT),
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        return [x for x in (d.stdout or "").splitlines() if x.strip()]
    except Exception as exc:  # noqa: BLE001
        return ["git 失败：%s" % exc]


MUTATIONS = {
    "head": {
        "file": "hud.responsive.css",
        "find": "    .modalhd {\n      flex-wrap: wrap;",
        "replace": "    .modalhd {\n      flex-wrap: nowrap; /* MB65 mutate: 回退单行挤压 */",
    },
}


def mutate(b, which):
    spec = MUTATIONS[which]
    path = HUD_RESP
    orig = path.read_bytes()
    raw = orig.decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    find = spec["find"].replace("\n", nl)
    replace = spec["replace"].replace("\n", nl)
    if find not in raw:
        print("SKIP：%s 找不到消融锚点：%r" % (which, spec["find"]), flush=True)
        return 0
    mut = raw.replace(find, replace, 1)
    try:
        path.write_bytes(mut.encode("utf-8"))
        time.sleep(1.0)
        ctx, pg = new_page(b, 390, 664, True)
        try:
            boot(pg)
            enter_game(pg)
            open_panel_recipe(pg)
            s = state(pg)
            ok = title_ok(s)
            red = not ok
            detail = "title=%s overlaps=%s hdWrap=%s" % (
                (s.get("titleRect") or {}), s.get("titleTabOverlaps"), s.get("hdWrap"))
        finally:
            ctx.close()
        line = ("FAIL a_390_title_readable · 消融后标题被挤/压页签（红，符合预期） · %s" % detail) if red else (
            "PASS a_390_title_readable · 消融后仍然可读（红样没红！） · %s" % detail)
        print(line, flush=True)
        (EVID / ("mutate-red-%s.txt" % which)).write_text(line + "\n", encoding="utf-8")
        return 0 if red else 1
    finally:
        path.write_bytes(orig)
        time.sleep(0.6)


def main():
    global URL
    probe_watchdog.arm("mb65")
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--mutate", choices=list(MUTATIONS.keys()), default=None)
    args = ap.parse_args()
    URL = args.url
    print("URL", URL, "mutate=%s" % args.mutate, flush=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        if args.mutate:
            if not dev_guard.serves_source(URL, "centerTab", "/src/ui/panels.ts", 200000):
                print("SKIP：服务的是构建产物（preview），消融要在 dev 上跑", flush=True)
                b.close()
                return 0
            rc = mutate(b, args.mutate)
            b.close()
            return rc
        first = [None]
        for i, (w, h, mobile) in enumerate(VIEWPORTS):
            run_viewport(b, w, h, mobile, first, i == 0)
        run_source_checks()
        b.close()
    if first[0] is not None:
        check("z_tree_assert", first[0][0], first[0][1])
    sim_changed = _changed(["game/src/sim"])
    check("s_sim_untouched", len(sim_changed) == 0, "sim 改动 %d 个 %s" % (len(sim_changed), sim_changed[:3]))
    check("h_no_pageerror", len(PAGE_ERRORS) == 0, "pageerror %d 条 %s" % (len(PAGE_ERRORS), PAGE_ERRORS[:3]))

    ok_all = all(r["ok"] for r in ROWS)
    payload = {"url": URL, "ok": ok_all, "rows": ROWS, "runtime": RUNTIME, "pageErrors": PAGE_ERRORS}
    (EVID / "mb65-probe.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print("\n%d/%d PASS  %s" % (sum(1 for r in ROWS if r["ok"]), len(ROWS), "" if ok_all else "—— 有红"), flush=True)
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
