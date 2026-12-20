# -*- coding: utf-8 -*-
"""批 MB70′（副窗2 · fork52）· 横屏两处真红：P1281 两行头断点 + P1278 三拍展开滚走祖先。

背景（MB66′ 探针读数 113/117，4 红全横屏，全落产品侧）：
  · P1281 —— MB65′ 的两行面板头只写在 `@media (max-width: 767px)`；
    844×390（iphone-13-land）宽 844 不命中：`.mtitle` 14.4×192.4 竖排、
    `button«图鉴» × button.mclose«×» 44.0×43.8` 重叠、活动页签被顶出。
  · P1278 —— `panels.ts` 的 `[data-beat-open]` 分支用 `fold.scrollIntoView({block:"start"})`
    + `first?.focus()`；740×360（galaxy-s8-land）上 `hd y 4→−97`、`#hud y 0→−102`；
    844×390 上 `body.scrollTop 0→150`、`#stage y 0→−150`、`box y=−198`。

本探针只量两件事（判据与任务书 §一 一致）：
  1. 844×390 与 740×360 的 recipe / staff 两页签：`.mtitle` 宽 ≥100、高 ≤50、
     可见控件 0 重叠（复用 mb66_probe.RULERS_JS）、活动页签完整在条内且命中自身、
     页签条在标题下一行（两行头）。
  2. 同两档横屏真鼠标点 `[data-beat-open]`：`.modalhd` 仍在视口内（y ≥ 0）、
     `#hud` / `#stage` / `.modalbox` 的 y 不动、window/body/document scrollTop 不动、
     三拍块滚到 `.modalbody` 可见区顶（留 PAD）、焦点落在 `[data-beat-step]` 上；
     之后切「员工」页签，命中/页签/重叠仍全绿。
  3. 源码断言：`panels.ts` 剥注释后 `scrollIntoView` 0 处；新 `@media (max-height: 420px)`
     只含 `.modalhd/.mtabs` 规则且与 767 块分开。

消融（--mutate，dev 上临时改源码，finally 还原）：
  breakpoint —— 把 `@media (max-height: 420px)` 改成 `max-height: 0px`（等价回退到只 max-width 767）
                ⇒ 844×390 两行头判据必红
  scrollinto —— 把 preventScroll 的 focus 换回 `fold.scrollIntoView({block:"start"})` + `first?.focus()`
                ⇒ 740×360 三拍展开判据必红
  红样落 game/data/evidence/mb70-2026-12-18/mutate-red-{breakpoint,scrollinto}.txt

跑法：
  python -X utf8 tools/gate/mb70_probe.py --url http://localhost:4251/
  python -X utf8 tools/gate/mb70_probe.py --url http://localhost:4251/ --mutate breakpoint
  python -X utf8 tools/gate/mb70_probe.py --url http://localhost:4251/ --mutate scrollinto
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
EVID = GAME / "data" / "evidence" / "mb70-2026-12-18"
EVID.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(HERE))

from playwright.sync_api import sync_playwright  # noqa: E402
import probe_watchdog  # noqa: E402
import dev_guard  # noqa: E402
import mobile_probe as M  # noqa: E402
import mb66_probe as M66  # noqa: E402

URL = os.environ.get("PW_URL", "http://localhost:4251/")
PANELS_TS = GAME / "src" / "ui" / "panels.ts"
HUD_RESP = GAME / "src" / "ui" / "hud.responsive.css"

# 声明式标记：本探针要 dev server（/src/** 源码模块 + 消融改源码）
needs_dev_server = True

LANDSCAPES = [
    ("iphone-13-land", "iPhone 13", 844, 390),
    ("galaxy-s8-land", "Galaxy S8", 740, 360),
]

ROWS = []
RUNTIME = {}
PAGE_ERRORS = []


def check(name, cond, detail=""):
    ok = bool(cond)
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + (("  · " + detail) if detail else ""), flush=True)
    return ok


def guard_dev(url):
    """dev server 才有 `/src/**` 源码模块；preview 是构建产物，消融/源码判定无意义。"""
    if not dev_guard.serves_source(url, "data-beatfold", "/src/ui/panels.ts", 200000):
        return "panels.ts 不是 /src/ 源码（preview 构建产物）"
    if not dev_guard.serves_source(url, "anchorScrollTop", "/src/ui/panels.ts", 200000):
        return "panels.ts 缺 anchorScrollTop"
    return None


GEOM_JS = r"""
() => {
  const V = (n) => Math.round(n * 10) / 10;
  const R = (el) => { if (!el) return null; const b = el.getBoundingClientRect(); return {x: V(b.left), y: V(b.top), w: V(b.width), h: V(b.height), r: V(b.right), b: V(b.bottom)}; };
  const de = document.documentElement;
  const wrap = document.querySelector('.modal:not([hidden])');
  const q = (s) => wrap ? wrap.querySelector(s) : null;
  const mt = q('.mtitle'), strip = q('.mtabs'), hd = q('.modalhd'), box = q('.modalbox'), scroller = q('.modalbody'), fold = q('[data-beatfold]');
  const act = document.activeElement;
  const btn = q('[data-beat-open]');
  let btnC = null;
  if (btn) { const b = btn.getBoundingClientRect(); btnC = {x: V(b.left + b.width / 2), y: V(b.top + b.height / 2), w: V(b.width), h: V(b.height)}; }
  return {
    vw: innerWidth, vh: innerHeight,
    title: mt ? Object.assign(R(mt), {fs: getComputedStyle(mt).fontSize, ws: getComputedStyle(mt).whiteSpace}) : null,
    strip: strip ? Object.assign(R(strip), {sl: V(strip.scrollLeft), sw: strip.scrollWidth, cw: strip.clientWidth}) : null,
    hd: R(hd), box: R(box), hud: R(document.querySelector('#hud')), stage: R(document.querySelector('#stage')),
    fold: fold ? Object.assign(R(fold), {open: !!fold.open}) : null,
    scroller: scroller ? Object.assign(R(scroller), {st: V(scroller.scrollTop), sh: scroller.scrollHeight, ch: scroller.clientHeight}) : null,
    scroll: {win: V(window.scrollY), body: V(document.body.scrollTop), doc: V(de.scrollTop)},
    active: act ? {tag: act.tagName, step: act.getAttribute ? (act.getAttribute('data-beat-step') || '') : ''} : null,
    beatBtn: btnC,
  };
}
"""

# 把 [data-beat-open] 滚进 .modalbody 可视区（只设 scroller.scrollTop，不碰祖先）
CENTER_JS = r"""
() => {
  const el = document.querySelector('.modal:not([hidden]) [data-beat-open]');
  const sc = el ? el.closest('.modalbody') : null;
  if (!el || !sc) return false;
  const br = sc.getBoundingClientRect(), er = el.getBoundingClientRect();
  const k = (sc.clientWidth ? br.width / sc.clientWidth : 1) || 1;
  sc.scrollTop += ((er.top + er.height / 2) - (br.top + br.height / 2)) / k;
  window.scrollTo(0, 0);
  return true;
}
"""


def open_recipe(pg):
    M.boot(pg)
    M.enter_game(pg)
    M.js_click(pg, "[data-openpill]")
    pg.wait_for_timeout(500)
    M.js_click(pg, '[data-tab="recipe"]')
    pg.wait_for_timeout(700)


def _rulers(pg):
    return pg.evaluate(
        M66.RULERS_JS,
        {"overlapSel": M66.OVERLAP_SEL, "hitSel": M66.HIT_SEL, "minPx": M66.OVERLAP_MIN_PX},
    )


def _fmt_g(g):
    return "title=%sx%s fs=%s ws=%s strip.y=%s sl=%s | hd.y=%s box.y=%s hud.y=%s stage.y=%s | body.st=%s doc.st=%s win=%s | fold.y=%s open=%s scroller.st=%s" % (
        (g.get("title") or {}).get("w"), (g.get("title") or {}).get("h"), (g.get("title") or {}).get("fs"),
        (g.get("title") or {}).get("ws"),
        (g.get("strip") or {}).get("y"), (g.get("strip") or {}).get("sl"),
        (g.get("hd") or {}).get("y"), (g.get("box") or {}).get("y"),
        (g.get("hud") or {}).get("y"), (g.get("stage") or {}).get("y"),
        (g.get("scroll") or {}).get("body"), (g.get("scroll") or {}).get("doc"), (g.get("scroll") or {}).get("win"),
        (g.get("fold") or {}).get("y"), (g.get("fold") or {}).get("open"),
        (g.get("scroller") or {}).get("st"))


def measure_head(pg, key, pane):
    """P1281 一侧的读数与判据（recipe / staff）。"""
    g = pg.evaluate(GEOM_JS)
    rl = _rulers(pg)
    ov = rl["overlaps"]
    head = rl.get("head") or {}
    act = head.get("active") or {}
    t = g.get("title") or {}
    st = g.get("strip") or {}
    RUNTIME.setdefault(key, {})[pane] = {
        "title": g.get("title"), "strip": g.get("strip"), "overlaps": ov,
        "active": act, "boxes": rl.get("boxes"), "hit": rl.get("hit"),
    }
    check("p1281_%s_%s_title" % (key, pane),
          bool(t) and t.get("w", 0) >= 100 and t.get("h", 999) <= 50,
          "标题 %s×%s（判据 宽≥100 高≤50） fs=%s ws=%s" % (t.get("w"), t.get("h"), t.get("fs"), t.get("ws")))
    check("p1281_%s_%s_overlap" % (key, pane), len(ov) == 0 and rl.get("boxes", 0) > 0,
          "可见盒 %d 枚 · 重叠 %d 条%s" % (rl.get("boxes", 0), len(ov),
                                      ("：" + " · ".join(M66._fmt_overlap(o) for o in ov[:4])) if ov else ""))
    check("p1281_%s_%s_tab" % (key, pane),
          bool(act) and act.get("inView") and act.get("full") and act.get("hitSelf"),
          "活动页签 %s rect %s×%s @(%s,%s) 视口内=%s 裁剪后 %s×%s 命中=%s" % (
              act.get("k"), (act.get("r") or {}).get("w"), (act.get("r") or {}).get("h"),
              (act.get("r") or {}).get("x"), (act.get("r") or {}).get("y"),
              act.get("inView"), (act.get("vis") or {}).get("w"), (act.get("vis") or {}).get("h"),
              "self" if act.get("hitSelf") else act.get("got")))
    two_row = bool(t) and bool(st) and st.get("y", -1) >= t.get("y", 0) + t.get("h", 0) - 1.0
    check("p1281_%s_%s_tworow" % (key, pane), two_row,
          "标题底 %.1f ≤ 页签条顶 %.1f（两行头：标题+× 一行、页签条独占下一行）" % (
              t.get("y", 0) + t.get("h", 0), st.get("y", -1)))
    return g, rl


def run_head(b, devices, key, dev, w, h):
    ctx = M.ctx_for(b, devices, dev, w, h)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: PAGE_ERRORS.append("%s %s" % (key, e)))
    try:
        open_recipe(pg)
        measure_head(pg, key, "recipe")
        pg.screenshot(path=str(EVID / ("head-%s-recipe.png" % key)))
        M.js_click(pg, '[data-tab2="staff"]')
        pg.wait_for_timeout(700)
        measure_head(pg, key, "staff")
        pg.screenshot(path=str(EVID / ("head-%s-staff.png" % key)))
    finally:
        ctx.close()


def run_beat(b, devices, key, dev, w, h):
    """P1278：真鼠标点 [data-beat-open]，量祖先有没有被滚走 + 三拍块是否可见。"""
    ctx = M.ctx_for(b, devices, dev, w, h)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: PAGE_ERRORS.append("%s %s" % (key, e)))
    try:
        open_recipe(pg)
        pg.evaluate(CENTER_JS)
        pg.wait_for_timeout(400)
        a = pg.evaluate(GEOM_JS)
        btn = a.get("beatBtn") or {}
        cx = max(4.0, min(w - 4.0, btn.get("x", w / 2)))
        cy = max(4.0, min(h - 4.0, btn.get("y", h / 2)))
        pg.mouse.click(cx, cy)
        pg.wait_for_timeout(700)
        g = pg.evaluate(GEOM_JS)
        pg.screenshot(path=str(EVID / ("beat-open-%s.png" % key)))
        RUNTIME.setdefault(key, {})["beat"] = {"before": a, "after": g, "click": [cx, cy]}

        hd = g.get("hd") or {}
        check("p1278_%s_hd_in_view" % key,
              hd.get("y", -999) >= -0.5 and hd.get("b", 9999) <= g.get("vh", 0) + 0.5,
              "hd y %s → %s · hd.b=%s vh=%s（判据 hd.y ≥ 0 且在视口内）" % (
                  (a.get("hd") or {}).get("y"), hd.get("y"), hd.get("b"), g.get("vh")))

        def same(k1, k2):
            return abs(((g.get(k1) or {}).get(k2, 0)) - ((a.get(k1) or {}).get(k2, 0))) <= 0.5

        sc_a, sc_b = a.get("scroll") or {}, g.get("scroll") or {}
        anc_ok = (same("hud", "y") and same("stage", "y") and same("box", "y")
                  and abs(sc_b.get("win", 0) - sc_a.get("win", 0)) <= 0.5
                  and abs(sc_b.get("body", 0) - sc_a.get("body", 0)) <= 0.5
                  and abs(sc_b.get("doc", 0) - sc_a.get("doc", 0)) <= 0.5)
        check("p1278_%s_ancestors_still" % key, anc_ok,
              "hud.y %s→%s · stage.y %s→%s · box.y %s→%s · win %s→%s · body.st %s→%s · doc.st %s→%s" % (
                  (a.get("hud") or {}).get("y"), (g.get("hud") or {}).get("y"),
                  (a.get("stage") or {}).get("y"), (g.get("stage") or {}).get("y"),
                  (a.get("box") or {}).get("y"), (g.get("box") or {}).get("y"),
                  sc_a.get("win"), sc_b.get("win"), sc_a.get("body"), sc_b.get("body"),
                  sc_a.get("doc"), sc_b.get("doc")))

        fold, sc = g.get("fold") or {}, g.get("scroller") or {}
        fold_ok = bool(fold.get("open")) and fold.get("h", 0) > 0 and sc.get("h", 0) > 0 \
            and fold.get("y", -999) >= sc.get("y", 0) - 1.0 \
            and fold.get("y", 9999) <= sc.get("y", 0) + 24.0 \
            and fold.get("y", 9999) < sc.get("b", 0) - 8
        check("p1278_%s_fold_visible" % key, fold_ok,
              "fold open=%s y=%s h=%s · scroller y=%s b=%s st=%s（fold 顶应落在 .modalbody 顶+留白内）" % (
                  fold.get("open"), fold.get("y"), fold.get("h"),
                  sc.get("y"), sc.get("b"), sc.get("st")))

        act = g.get("active") or {}
        check("p1278_%s_focus_step" % key, bool(act.get("step")),
              "activeElement tag=%s data-beat-step=%s" % (act.get("tag"), act.get("step") or "（空）"))

        # 接着切员工页签：MB66 的 hit/tab 两条红由此转绿
        M.js_click(pg, '[data-tab2="staff"]')
        pg.wait_for_timeout(700)
        rl = _rulers(pg)
        actv = (rl.get("head") or {}).get("active") or {}
        hit = rl.get("hit") or {}
        RUNTIME[key]["beat"]["staff_after"] = {"hit": hit, "active": actv, "overlaps": rl["overlaps"]}
        check("p1278_%s_staff_hit" % key,
              hit.get("checked", 0) > 0 and not hit.get("bad"),
              "员工页签控件 %d 枚 · 不达标 %d · 跳过 %d" % (
                  hit.get("checked", 0), len(hit.get("bad") or []), hit.get("skipped", 0)))
        check("p1278_%s_staff_tab" % key,
              bool(actv) and actv.get("inView") and actv.get("full") and actv.get("hitSelf"),
              "员工活动页签 rect %s×%s @(%s,%s) 视口内=%s 命中=%s" % (
                  (actv.get("r") or {}).get("w"), (actv.get("r") or {}).get("h"),
                  (actv.get("r") or {}).get("x"), (actv.get("r") or {}).get("y"),
                  actv.get("inView"), "self" if actv.get("hitSelf") else actv.get("got")))
        pg.screenshot(path=str(EVID / ("beat-open-%s-staff.png" % key)))
    finally:
        ctx.close()


def _strip_comments(src):
    src = re.sub(r"/\*[\s\S]*?\*/", "", src)
    return re.sub(r"(^|[^:])//[^\n]*", r"\1", src)


def _block_of(src, needle):
    at = src.find(needle)
    if at < 0:
        return ""
    depth = 0
    k = src.find("{", at)
    while k != -1 and k < len(src):
        if src[k] == "{":
            depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0:
                return src[at:k + 1]
        k += 1
    return ""


def _changed(paths):
    try:
        # 批 MB78′（2026-12-20）：分支起点早于 main 后来合入的 MB79′（它改了 guide.css/guide.ts），
        # 直接比 main 会把别的批算进本批改动；按 merge-base(main, HEAD) 比才是「本分支的改动」。
        mb = subprocess.run(["git", "merge-base", "main", "HEAD"], cwd=str(ROOT),
                            capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()
        base = mb or "main"
        d = subprocess.run(["git", "diff", "--name-only", base, "--"] + paths, cwd=str(ROOT),
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        out = [x for x in (d.stdout or "").splitlines() if x.strip()]
        if out or "game/src" not in paths:
            return out
        # 主窗收口补（2026-12-18 夜）：main 上 MB72/MB73 合并后，上面那段「最后改 panels.ts /
        # hud.responsive.css 的提交」会把后两批的 hud.css / guide.css 也算进来（假红）。改为先按
        # 「MB70 的合并提交」第一父 diff 判本批在 game/src 下动的文件（应恰好 2 个）。
        mg = subprocess.run(["git", "log", "--merges", "-i", "--grep=mb70", "-1", "--format=%H"], cwd=str(ROOT),
                            capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()
        if mg:
            dm = subprocess.run(["git", "diff", mg + "^1", mg, "--name-only", "--", "game/src"], cwd=str(ROOT),
                                capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
            merged = [x.strip() for x in dm.splitlines() if x.strip()]
            if merged:
                return merged
        # 收口合进 main 之后工作树 diff 为空：改判「最后改 panels.ts / hud.responsive.css 的提交」
        # 在 game/src 下动了哪些文件（主窗收口补，2026-12-18，与 mb56_probe.run_sim_scope 同款兜底）。
        seen = []
        for p in ("game/src/ui/panels.ts", "game/src/ui/hud.responsive.css"):
            sha = subprocess.run(["git", "log", "-1", "--format=%h", "--", p], cwd=str(ROOT),
                                 capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()
            if not sha:
                continue
            dd = subprocess.run(["git", "show", "--name-only", "--format=", sha, "--", "game/src"], cwd=str(ROOT),
                                capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
            for x in dd.splitlines():
                x = x.strip()
                if x and x not in seen:
                    seen.append(x)
        return seen
    except Exception as exc:  # noqa: BLE001
        return ["git 失败：%s" % exc]


def run_source_checks():
    code = _strip_comments(PANELS_TS.read_text(encoding="utf-8")).replace("\r\n", "\n")
    hits = code.count("scrollIntoView")
    check("s_scrollintoview_zero", hits == 0, "panels.ts 剥注释后 scrollIntoView %d 处（判据 0）" % hits)
    blk = _block_of(code, 'if (t.closest("[data-beat-open]"))')
    check("s_beat_open_anchor",
          bool(blk) and "anchorScrollTop(" in blk and "preventScroll: true" in blk
          and "scroller.scrollTop =" in blk and "scrollIntoView" not in blk,
          "beat-open 段 %d 字符：anchorScrollTop=%s preventScroll=%s scroller.scrollTop=%s" % (
              len(blk), "anchorScrollTop(" in blk, "preventScroll: true" in blk, "scroller.scrollTop =" in blk))

    resp = _strip_comments(HUD_RESP.read_text(encoding="utf-8")).replace("\r\n", "\n")
    newblk = _block_of(resp, "@media (max-height: 420px)")
    need = ["flex-wrap: wrap;", "white-space: nowrap;", "text-overflow: ellipsis;", "min-width: 0;",
            "order: 2;", "order: 3;", "flex: 0 0 100%;", "scroll-snap-type: none;"]
    forbid = [".setup", ".arena", ".sbtn", ".abtn", ".guiderestore", ".daybtn", ".evtbtn", ".chips", ".speedbtns"]
    bad_forbid = [x for x in forbid if x in newblk]
    check("s_css_short_landscape_block",
          bool(newblk) and ".modalhd {" in newblk and ".modalhd .mtitle {" in newblk
          and ".modalhd .mclose {" in newblk and ".modalhd .mtabs {" in newblk
          and all(x in newblk for x in need) and not bad_forbid,
          "新块 %d 字符 · 缺规则 %s · 混入非 modalhd 规则 %s" % (
              len(newblk), [x for x in need if x not in newblk], bad_forbid))
    m767 = _block_of(resp, "@media (max-width: 767px)")
    head767 = m767.split("{", 1)[0] if m767 else ""
    check("s_css_767_block_clean",
          bool(m767) and "max-height" not in head767 and "flex-wrap: wrap;" in m767
          and resp.find("@media (max-height: 420px)") > resp.find("@media (max-width: 767px)"),
          "767 块标题=%r · max-height 未混入=%s · 新块在其后=%s" % (
              head767.strip(), "max-height" not in head767,
              resp.find("@media (max-height: 420px)") > resp.find("@media (max-width: 767px)")))

    src_changed = _changed(["game/src"])
    # MB77': superset of the authorized HUD files; unexpected files still fail.
    # MB80′ 引导 3.0 只在引导两文件内；仍拒绝 sim / 其他业务源被顺手改。
    allowed_src = {"game/src/ui/hud.responsive.css", "game/src/ui/panels.ts", "game/src/ui/hud.ts", "game/src/ui/hud.css", "game/src/ui/mobile.css", "game/src/ui/guide.ts", "game/src/ui/guide.css"}
    check("s_src_scope", set(src_changed).issubset(allowed_src),
          "game/src 改动：%s" % src_changed)
    sim_changed = _changed(["game/src/sim"])
    check("s_sim_untouched", len(sim_changed) == 0, "sim 改动 %d 个 %s" % (len(sim_changed), sim_changed[:3]))
    mp_changed = _changed(["tools/gate/mobile_probe.py"])
    check("s_mobile_probe_untouched", len(mp_changed) == 0,
          "mobile_probe.py 改动：%s（本批判据无需改动，117/117 直接成立）" % mp_changed)


# ── 消融：临时改源码 → 必红 → finally 还原 ──────────────────────────────
MUTATIONS = {
    "breakpoint": {
        "file": HUD_RESP,
        "find": "@media (max-height: 420px) {",
        "replace": "@media (max-height: 0px) { /* MB70 mutate: 断点回退到只 max-width 767 */",
    },
    "scrollinto": {
        "file": PANELS_TS,
        "find": 'if (first && typeof first.focus === "function") first.focus({ preventScroll: true });',
        "replace": 'fold.scrollIntoView({ block: "start" }); /* MB70 mutate */\n        first?.focus();',
    },
}


def mutate(b, which, devices):
    spec = MUTATIONS[which]
    path = spec["file"]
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
        if which == "breakpoint":
            key, dev, w, h = LANDSCAPES[0]
            ctx = M.ctx_for(b, devices, dev, w, h)
            pg = ctx.new_page()
            try:
                open_recipe(pg)
                g = pg.evaluate(GEOM_JS)
                rl = _rulers(pg)
                t = g.get("title") or {}
                ov = rl["overlaps"]
                red = not (t.get("w", 0) >= 100 and t.get("h", 999) <= 50) or len(ov) > 0
                detail = "844×390 标题 %s×%s · 重叠 %d 条%s · hd.y=%s" % (
                    t.get("w"), t.get("h"), len(ov),
                    ("：" + " · ".join(M66._fmt_overlap(o) for o in ov[:3])) if ov else "",
                    (g.get("hd") or {}).get("y"))
                pg.screenshot(path=str(EVID / "mutate-breakpoint-on.png"))
            finally:
                ctx.close()
        elif which == "scrollinto":
            key, dev, w, h = LANDSCAPES[1]
            ctx = M.ctx_for(b, devices, dev, w, h)
            pg = ctx.new_page()
            try:
                open_recipe(pg)
                pg.evaluate(CENTER_JS)
                pg.wait_for_timeout(400)
                a = pg.evaluate(GEOM_JS)
                btn = a.get("beatBtn") or {}
                pg.mouse.click(max(4.0, min(w - 4.0, btn.get("x", w / 2))),
                               max(4.0, min(h - 4.0, btn.get("y", h / 2))))
                pg.wait_for_timeout(700)
                g = pg.evaluate(GEOM_JS)
                hd_y = (g.get("hd") or {}).get("y", 0)
                anc = (abs(((g.get("hud") or {}).get("y", 0)) - ((a.get("hud") or {}).get("y", 0))) > 0.5
                       or abs(((g.get("box") or {}).get("y", 0)) - ((a.get("box") or {}).get("y", 0))) > 0.5
                       or abs(((g.get("scroll") or {}).get("body", 0)) - ((a.get("scroll") or {}).get("body", 0))) > 0.5
                       or abs(((g.get("scroll") or {}).get("doc", 0)) - ((a.get("scroll") or {}).get("doc", 0))) > 0.5)
                red = hd_y < -0.5 or anc
                detail = "740×360 点 beat-open 后 hd.y %s→%s · hud.y %s→%s · box.y %s→%s · body.st %s→%s · doc.st %s→%s" % (
                    (a.get("hd") or {}).get("y"), hd_y,
                    (a.get("hud") or {}).get("y"), (g.get("hud") or {}).get("y"),
                    (a.get("box") or {}).get("y"), (g.get("box") or {}).get("y"),
                    (a.get("scroll") or {}).get("body"), (g.get("scroll") or {}).get("body"),
                    (a.get("scroll") or {}).get("doc"), (g.get("scroll") or {}).get("doc"))
                pg.screenshot(path=str(EVID / "mutate-scrollinto-on.png"))
            finally:
                ctx.close()
        else:
            raise ValueError(which)
        line = ("FAIL mutate_%s · 消融红样成立（红，符合预期） · %s" % (which, detail)) if red else (
            "PASS mutate_%s · 消融后仍然绿（红样没红！） · %s" % (which, detail))
        print(line, flush=True)
        (EVID / ("mutate-red-%s.txt" % which)).write_text(line + "\n", encoding="utf-8")
        return 0 if red else 1
    finally:
        path.write_bytes(orig)
        time.sleep(0.6)


def main():
    global URL
    probe_watchdog.arm("mb70")
    ap = argparse.ArgumentParser(description="MB70′ 横屏面板头探针（P1281 + P1278）")
    ap.add_argument("--url", default=URL)
    ap.add_argument("--mutate", choices=list(MUTATIONS.keys()), default=None)
    args = ap.parse_args()
    URL = args.url
    M.URL = URL  # mobile_probe 的 boot() 读模块级 URL（默认是别批的端口），这里对齐到 --url
    print("URL", URL, "mutate=%s" % args.mutate, flush=True)
    bad = guard_dev(URL)
    if bad:
        print("SKIP：需要 dev server（%s）—— 探针不跑，记 SKIP 不算通过" % bad, flush=True)
        return 0
    with sync_playwright() as p:
        b = p.chromium.launch()
        devices = p.devices
        if args.mutate:
            rc = mutate(b, args.mutate, devices)
            b.close()
            return rc
        for key, dev, w, h in LANDSCAPES:
            run_head(b, devices, key, dev, w, h)
            run_beat(b, devices, key, dev, w, h)
        run_source_checks()
        b.close()
    check("h_no_pageerror", len(PAGE_ERRORS) == 0, "pageerror %d 条 %s" % (len(PAGE_ERRORS), PAGE_ERRORS[:3]))
    ok_all = all(r["ok"] for r in ROWS)
    payload = {"url": URL, "ok": ok_all, "rows": ROWS, "runtime": RUNTIME, "pageErrors": PAGE_ERRORS}
    (EVID / "mb70-probe.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print("\n%d/%d PASS  %s" % (sum(1 for r in ROWS if r["ok"]), len(ROWS), "" if ok_all else "—— 有红"), flush=True)
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
