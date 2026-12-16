# -*- coding: utf-8 -*-
"""批 MB57′（解 P1213/P1214/P1215/P1216）· 未读浮层收口探针（副窗2 / fork52）。

本探针全部判据依赖 dev server 的源码模块（`/src/ui/hud.ts` 会热更），preview 的 dist 不认 ⇒
文件头 `needs_dev_server = True`，开跑前 needs_dev_server() 先探一次 Content-Type，不是 dev 就退出。

判据：
  a_init_hidden              新档无弹窗：未读标记与浮层都不可见
  b_mark_count               弹窗里连点 3 次套餐开关 → 标记可见、数字 = 未读条数、aria-label 含「新消息 N」
  b_live_region              aria-live=polite / role=status 的播报面文字含条数
  c_list_newest_first        点标记 → 浮层列出最多 3 条、最新在前，每条都等于 #toasts 里的原文
  c_focus_in_view            浮层打开后焦点进浮层（activeElement 在浮层里）
  c_mark_hidden_while_view   浮层开着时标记隐藏（不挡视线）
  d_esc_returns_focus        Esc → 浮层关、标记回来、焦点回到 [data-toast-unread]（未读仍在）
  e_enter_dismiss            焦点在「全部知道了」上按 Enter → 浮层关、标记清空、未读清零
  f_entrance_once_seen       首次可见播完 0.18s 后，toast 上有 data-toast-seen
  f_no_replay_on_resume      再次打开弹窗把 toast 藏起、再关掉：animationName 已是 none、opacity 不跳 0
  vp_<w>x<h>_mark_44         三视口：未读标记点击区 ≥ 44 屏幕 px
  vp_<w>x<h>_no_overlap      三视口：标记与浮层不盖 .logo/.date/引导按钮，不越出视口
  vp_<w>x<h>_view_longtext   三视口：注入超长文本后浮层不撑破（scrollWidth ≤ clientWidth）、每条一行省略号
  g_source_multiple          源码：列表走 unreadNewestFirst、点标记不清未读、关闭键才清
  g_mb52_rules_intact        MB52′ 两条隐藏规则字面仍在
  s_sim_untouched            git diff main -- game/src/sim 为空
  h_no_pageerror             pageerror 0 条
  --mutate a11y | anim | list 消融自证（只在 dev 跑，红样落 evidence/）：
      a11y → 去掉焦点归还与 aria-live ⇒ b_live_region / d_esc_returns_focus 必红
      anim → 去掉 data-toast-seen ⇒ f_no_replay_on_resume 必红
      list → 列表退回「只摊最近一条」⇒ c_list_newest_first 必红

用法：
    cd game; npx vite --port 4255 --strictPort
    python -X utf8 tools/gate/mb57_probe.py --url http://localhost:4255/
    python -X utf8 tools/gate/mb57_probe.py --url http://localhost:4255/ --mutate a11y
    python -X utf8 tools/gate/mb57_probe.py --url http://localhost:4255/ --mutate anim
    python -X utf8 tools/gate/mb57_probe.py --url http://localhost:4255/ --mutate list

证据落 game/data/evidence/mb57-2026-12-17/。
"""
needs_dev_server = True

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
EVID = GAME / "data" / "evidence" / "mb57-2026-12-17"
EVID.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(HERE))

from playwright.sync_api import sync_playwright  # noqa: E402
import probe_watchdog  # noqa: E402
import probe_tree  # noqa: E402

URL = os.environ.get("PW_URL", "http://localhost:4255/")
HUD_TS = GAME / "src" / "ui" / "hud.ts"
HUD_CSS = GAME / "src" / "ui" / "hud.css"

ROWS = []
PAGE_ERRORS = []
RUNTIME = {}


def check(name, cond, detail=""):
    ok = bool(cond)
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + (("  · " + detail) if detail else ""), flush=True)
    return ok


def needs_dev_server(url):
    """不是 dev 就返回原因；是 dev 返回 None。"""
    probe = url.rstrip("/") + "/src/ui/hud.ts"
    cands = [probe]
    if "//localhost" in probe:
        cands.append(probe.replace("//localhost", "//[::1]"))
    last = None
    for p in cands:
        try:
            with urllib.request.urlopen(p, timeout=8) as r:
                ctype = (r.headers.get("Content-Type") or "").lower()
                body = r.read().decode("utf-8", "replace")
            if "javascript" in ctype and "unreadNewestFirst" in body:
                return None
            last = "%s Content-Type=%s" % (p, ctype)
        except Exception as err:  # noqa: BLE001
            last = "%s (%s)" % (p, err)
    return last or "未知"


def new_page(b, w=1440, h=900, mobile=False):
    kw = dict(viewport={"width": w, "height": h}, accept_downloads=True, service_workers="block")
    if mobile:
        kw.update(is_mobile=True, has_touch=True, device_scale_factor=2)
    ctx = b.new_context(**kw)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: PAGE_ERRORS.append("%dx%d %s" % (w, h, e)))
    return ctx, pg


def boot(pg):
    """新档首屏要等第一次点按才拉 Phaser（dev 下一次性事件会丢）⇒ 轮询重发 pointerdown。"""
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
    """新档建店：选巷内小店 → 选店名 → 开张营业。"""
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
  const overlap = (rr) => {
    if (!rr) return [];
    const out = [];
    const targets = document.querySelectorAll('.logo, .date, .guide button, .guiderestore');
    for (const t of targets) {
      const tr = t.getBoundingClientRect();
      if (tr.width <= 0 || tr.height <= 0) continue;
      const cs = getComputedStyle(t);
      if (cs.display === 'none' || cs.visibility === 'hidden') continue;
      if (rr.x < tr.right && rr.r > tr.left && rr.y < tr.bottom && rr.b > tr.top) {
        out.push((t.className || t.tagName || '?').toString().slice(0, 30));
      }
    }
    return out;
  };
  const b = q('[data-toast-unread]');
  const v = q('[data-toast-unread-view]');
  const live = q('[data-toast-unread-live]');
  const close = q('[data-toast-unread-dismiss]');
  const items = [...document.querySelectorAll('[data-toast-unread-item]')].map((e) => (e.textContent || '').trim());
  const toastNodes = [...document.querySelectorAll('#toasts .toast')].map((n) => (n.textContent || '').trim());
  const mr = rect(b);
  const vr = rect(v);
  let hit = null;
  if (b && mr && mr.w > 0 && mr.h > 0) {
    const el = document.elementFromPoint(mr.x + mr.w / 2, mr.y + mr.h / 2);
    hit = el ? (el === b || b.contains(el) ? 'self' : (el.tagName + '.' + (el.className || ''))) : 'none';
  }
  const it = q('[data-toast-unread-item]');
  const itCs = it ? getComputedStyle(it) : null;
  const ae = document.activeElement;
  const stage = q('#stage');
  const stageScale = stage && stage.clientWidth > 0 ? (stage.getBoundingClientRect().width / stage.clientWidth) : null;
  return {
    markExists: !!b, markHidden: b ? b.hidden : null, markVis: cv(b),
    markText: b ? (b.textContent || '').trim() : null,
    markAria: b ? b.getAttribute('aria-label') : null,
    markRect: mr, markHit: hit, markOverlaps: overlap(mr),
    viewExists: !!v, viewHidden: v ? v.hidden : null, viewVis: cv(v), viewRect: vr, viewOverlaps: overlap(vr),
    items, closeRect: rect(close),
    activeIsMark: !!b && ae === b,
    activeInView: !!v && !!ae && v.contains(ae),
    liveRole: live ? live.getAttribute('role') : null,
    liveAria: live ? live.getAttribute('aria-live') : null,
    liveText: live ? (live.textContent || '').trim() : null,
    toasts: toastNodes,
    viewFits: !!v && v.scrollWidth <= v.clientWidth + 2,
    itemEllipsis: !!it && !!itCs && itCs.whiteSpace === 'nowrap' && itCs.textOverflow === 'ellipsis' && it.scrollWidth > it.clientWidth + 1,
    vw: window.innerWidth, vh: window.innerHeight, stageScale,
  };
}
"""

ANIM_JS = r"""
() => {
  const nodes = [...document.querySelectorAll('#toasts .toast')];
  const out = nodes.map((n) => {
    const cs = getComputedStyle(n);
    return {
      text: (n.textContent || '').trim().slice(0, 40),
      animationName: cs.animationName,
      opacity: Number(cs.opacity),
      seen: n.hasAttribute('data-toast-seen'),
      display: cs.display,
      checkVis: n.checkVisibility ? !!n.checkVisibility() : null,
    };
  });
  const tw = document.querySelector('#toasts');
  return { count: nodes.length, toasts: out, wrapDisplay: tw ? getComputedStyle(tw).display : null };
}
"""


def state(pg):
    return pg.evaluate(STATE_JS)


def anim_state(pg):
    return pg.evaluate(ANIM_JS)


def new_game(b, w=1440, h=900):
    ctx, pg = new_page(b, w, h)
    boot(pg)
    tree_ok, tree_why = probe_tree.check_tree(pg)
    enter_game(pg)
    return ctx, pg, tree_ok, tree_why


def rect_inside(r, vw, vh):
    return bool(r) and r["x"] >= -0.5 and r["y"] >= -0.5 and r["r"] <= vw + 0.5 and r["b"] <= vh + 0.5


# --------------- 主流程（1440×900）：列表 / 键盘 / 读屏 / 清空 ---------------

def run_core(b, tree):
    ctx, pg, tree_ok, tree_why = new_game(b, 1440, 900)
    check("z_tree_assert", tree_ok, tree_why)
    tree[0] = (tree_ok, tree_why)

    init = state(pg)
    check(
        "a_init_hidden",
        not init["markVis"] and not init["viewVis"] and init["markHidden"] and init["viewHidden"],
        "markVis=%s viewVis=%s" % (init["markVis"], init["viewVis"]),
    )

    open_tab(pg, "shop")
    for _ in range(3):
        click_mealdeal(pg)
        pg.wait_for_timeout(250)
    m = state(pg)
    n = len(m["toasts"])
    RUNTIME["core_mark"] = m
    check(
        "b_mark_count",
        m["markVis"] and n >= 3 and m["markText"].endswith(str(n)) and m["markHidden"] is False,
        "mark=%r visible=%s toasts=%d" % (m["markText"], m["markVis"], n),
    )
    check(
        "b_mark_aria",
        ("新消息" in (m["markAria"] or "")) and (str(n) in (m["markAria"] or "")) and m["markHit"] == "self",
        "aria=%r hit=%s" % (m["markAria"], m["markHit"]),
    )
    check(
        "b_live_region",
        m["liveRole"] == "status" and m["liveAria"] == "polite" and (str(n) in (m["liveText"] or "")),
        "role=%s aria-live=%s text=%r" % (m["liveRole"], m["liveAria"], m["liveText"]),
    )

    pg.evaluate("() => document.querySelector('[data-toast-unread]')?.click()")
    pg.wait_for_timeout(250)
    o = state(pg)
    exp = list(reversed(o["toasts"]))[:3]
    check(
        "c_list_newest_first",
        o["viewVis"] and len(o["items"]) == min(3, len(exp)) and o["items"] == exp,
        "items=%s expected(newest first)=%s" % (o["items"], exp),
    )
    check("c_focus_in_view", o["activeInView"], "activeInView=%s" % o["activeInView"])
    check("c_mark_hidden_while_view", o["markHidden"] is True, "markHidden=%s" % o["markHidden"])

    pg.keyboard.press("Escape")
    pg.wait_for_timeout(250)
    e = state(pg)
    check(
        "d_esc_returns_focus",
        (not e["viewVis"]) and e["markVis"] and e["activeIsMark"],
        "viewVis=%s markVis=%s activeIsMark=%s" % (e["viewVis"], e["markVis"], e["activeIsMark"]),
    )

    pg.evaluate("() => document.querySelector('[data-toast-unread]')?.click()")
    pg.wait_for_timeout(250)
    pg.evaluate("() => document.querySelector('[data-toast-unread-dismiss]')?.focus()")
    pg.keyboard.press("Enter")
    pg.wait_for_timeout(250)
    c = state(pg)
    check(
        "e_enter_dismiss",
        (not c["viewVis"]) and (not c["markVis"]) and c["markHidden"] is True,
        "viewVis=%s markVis=%s markHidden=%s" % (c["viewVis"], c["markVis"], c["markHidden"]),
    )
    RUNTIME["core_after"] = {"view": o, "esc": e, "dismiss": c}
    ctx.close()


# --------------- P1216：恢复不重播 ---------------

def run_anim_check(b, collect=None):
    ctx, pg, _, _ = new_game(b, 1440, 900)
    open_tab(pg, "shop")
    click_mealdeal(pg)
    pg.wait_for_timeout(400)
    under = anim_state(pg)
    pg.wait_for_timeout(3800)
    close_modal_js(pg)
    pg.wait_for_timeout(120)
    s1 = anim_state(pg)
    pg.wait_for_timeout(450)
    s2 = anim_state(pg)
    open_tab(pg, "shop")
    pg.wait_for_timeout(300)
    close_modal_js(pg)
    pg.wait_for_timeout(80)
    s3 = anim_state(pg)
    pg.wait_for_timeout(400)
    s4 = anim_state(pg)
    ctx.close()
    return {"under": under, "s1": s1, "s2": s2, "s3": s3, "s4": s4}


def run_anim(b):
    r = run_anim_check(b)
    s2 = r["s2"]["toasts"][0] if r["s2"]["toasts"] else {}
    s3 = r["s3"]["toasts"][0] if r["s3"]["toasts"] else {}
    s4 = r["s4"]["toasts"][0] if r["s4"]["toasts"] else {}
    check("f_entrance_once_seen", bool(s2.get("seen")), "after first visible: seen=%s" % s2.get("seen"))
    ok = (not s3) or (s3.get("animationName") == "none" and s3.get("opacity", 0) >= 0.9 and s4.get("opacity", 0) >= 0.9)
    check(
        "f_no_replay_on_resume",
        ok,
        "resume1=%s resume2=%s" % (
            {k: s3.get(k) for k in ("animationName", "opacity", "seen")} if s3 else "gone",
            {k: s4.get(k) for k in ("animationName", "opacity", "seen")} if s4 else "gone",
        ),
    )
    RUNTIME["anim"] = r


# --------------- P1214：三视口 ---------------

def run_viewport(b, w, h):
    ctx, pg, _, _ = new_game(b, w, h)
    open_tab(pg, "shop")
    for _ in range(2):
        click_mealdeal(pg)
        pg.wait_for_timeout(250)
    m = state(pg)
    pg.screenshot(path=str(EVID / ("vp-%dx%d-mark.png" % (w, h))))
    pg.evaluate("() => document.querySelector('[data-toast-unread]')?.click()")
    pg.wait_for_timeout(250)
    v = state(pg)
    pg.evaluate(
        "() => { const it = document.querySelector('[data-toast-unread-item]'); if (it) it.textContent = '今天下午的老师傅又来了，说这锅汤火候正好，添了一碗粉还加了两份酸笋，顺便提醒今晚八点前要把明日订单报给合作社，别忘了让阿明把新到的豆豉搬进仓。'.repeat(3); }"
    )
    pg.wait_for_timeout(150)
    l = state(pg)
    pg.screenshot(path=str(EVID / ("vp-%dx%d-view.png" % (w, h))))

    mr = m["markRect"]
    ok_size = bool(mr) and mr["w"] >= 43.5 and mr["h"] >= 43.5
    check(
        "vp_%dx%d_mark_44" % (w, h),
        ok_size,
        "mark=%.1fx%.1f @%.1f,%.1f scale=%s" % (
            mr["w"] if mr else -1, mr["h"] if mr else -1, mr["x"] if mr else -1, mr["y"] if mr else -1, m.get("stageScale")),
    )

    cl = v["closeRect"]
    ok_close = bool(cl) and cl["w"] >= 43.5 and cl["h"] >= 43.5
    inside = rect_inside(m["markRect"], w, h) and rect_inside(v["viewRect"], w, h) and rect_inside(l["viewRect"], w, h)
    check(
        "vp_%dx%d_no_overlap" % (w, h),
        inside and not m["markOverlaps"] and not v["viewOverlaps"] and ok_close,
        "inside=%s markOverlaps=%s viewOverlaps=%s close=%.1fx%.1f view=(%.1f,%.1f,%.1fx%.1f)" % (
            inside, m["markOverlaps"], v["viewOverlaps"],
            cl["w"] if cl else -1, cl["h"] if cl else -1,
            v["viewRect"]["x"], v["viewRect"]["y"], v["viewRect"]["w"], v["viewRect"]["h"],
        ),
    )
    check(
        "vp_%dx%d_view_longtext" % (w, h),
        l["viewFits"] and l["itemEllipsis"] and rect_inside(l["viewRect"], w, h),
        "viewFits=%s itemEllipsis=%s viewRect=%s" % (
            l["viewFits"], l["itemEllipsis"],
            {k: round(l["viewRect"][k], 1) for k in ("x", "y", "w", "h")} if l["viewRect"] else None,
        ),
    )
    RUNTIME["vp%dx%d" % (w, h)] = {"mark": m, "view": v, "longtext": l}
    ctx.close()


# --------------- 源码字面 & 未动区 ---------------

def run_source():
    ts = HUD_TS.read_text(encoding="utf-8")
    css = HUD_CSS.read_text(encoding="utf-8").replace("\r\n", "\n")
    ok = ("unreadNewestFirst(texts)" in ts) and ("// 全部知道了" in ts or "unreadViewClose" in ts) and ("unreadViewClose.addEventListener" in ts)
    check(
        "g_source_multiple",
        ok,
        "unreadNewestFirst=%s closeHandler=%s" % ("unreadNewestFirst(texts)" in ts, "unreadViewClose.addEventListener" in ts),
    )
    ok2 = (".dayreport:not([hidden]) ~ #toasts{display:none}" in css) and ("html:has(.modal:not([hidden])) #toasts{display:none}" in css)
    check("g_mb52_rules_intact", ok2, "两条隐藏规则字面还在=%s" % ok2)


def _changed(paths):
    try:
        d = subprocess.run(["git", "diff", "--name-only", "main", "--"] + paths, cwd=str(ROOT),
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        return [x for x in (d.stdout or "").splitlines() if x.strip()]
    except Exception as exc:  # noqa: BLE001
        return ["git 失败：%s" % exc]


# --------------- 消融自证 ---------------

def _mut_plan(which):
    orig = HUD_TS.read_bytes()
    text = orig.decode("utf-8")
    if which == "a11y":
        if "unreadBtn.focus();" not in text or 'unreadLive.setAttribute("aria-live", "polite");' not in text:
            return None
        mut = text.replace("unreadBtn.focus();", "// MB57 mutate: 焦点不归还", 1)
        mut = mut.replace('unreadLive.setAttribute("aria-live", "polite");', "// MB57 mutate: 读屏不播报", 1)
        return orig, mut
    if which == "anim":
        needle = 'node.setAttribute("data-toast-seen", "");'
        if needle not in text:
            return None
        return orig, text.replace(needle, "// MB57 mutate: 不记已播", 1)
    if which == "list":
        needle = "for (const text of unreadNewestFirst(texts)) {"
        if needle not in text:
            return None
        return orig, text.replace(needle, "for (const text of texts.slice(-1)) { // MB57 mutate: 只摊最近一条", 1)
    return None


def mutate(b, which):
    plan = _mut_plan(which)
    if not plan:
        print("FAIL 消融 %s：找不到可替换的源码锚点" % which, flush=True)
        return 1
    orig, mut = plan
    try:
        HUD_TS.write_bytes(mut.encode("utf-8"))
        time.sleep(1.2)
        if which == "a11y":
            ctx, pg, _, _ = new_game(b, 1440, 900)
            open_tab(pg, "shop")
            click_mealdeal(pg)
            pg.wait_for_timeout(300)
            m = state(pg)
            live_red = (m["liveAria"] != "polite")
            pg.evaluate("() => document.querySelector('[data-toast-unread]')?.click()")
            pg.wait_for_timeout(200)
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(200)
            e = state(pg)
            focus_red = not e["activeIsMark"]
            ctx.close()
            ok_red = live_red and focus_red
            line = ("FAIL b_live_region / d_esc_returns_focus  · 消融后 aria-live=%r activeIsMark=%s（红样%s）"
                    % (m["liveAria"], e["activeIsMark"], "成立" if ok_red else "没成立！"))
        elif which == "anim":
            r = run_anim_check(b)
            s2 = r["s2"]["toasts"][0] if r["s2"]["toasts"] else {}
            s3 = r["s3"]["toasts"][0] if r["s3"]["toasts"] else {}
            ok_red = (not s2.get("seen")) and (s3.get("animationName") == "toastin")
            line = ("FAIL f_no_replay_on_resume  · 消融后 seen=%s resume animationName=%r opacity=%s（红样%s）"
                    % (s2.get("seen"), s3.get("animationName"), s3.get("opacity"), "成立" if ok_red else "没成立！"))
        else:  # list
            ctx, pg, _, _ = new_game(b, 1440, 900)
            open_tab(pg, "shop")
            for _ in range(3):
                click_mealdeal(pg)
                pg.wait_for_timeout(250)
            pg.evaluate("() => document.querySelector('[data-toast-unread]')?.click()")
            pg.wait_for_timeout(250)
            o = state(pg)
            ctx.close()
            ok_red = len(o["items"]) == 1 and len(o["toasts"]) >= 2
            line = ("FAIL c_list_newest_first  · 消融后浮层只列 %d 条（#toasts 有 %d 条）（红样%s）"
                    % (len(o["items"]), len(o["toasts"]), "成立" if ok_red else "没成立！"))
        print(line, flush=True)
        (EVID / ("mutate-red-%s.txt" % which)).write_text(line + "\n", encoding="utf-8")
        return 0 if ok_red else 1
    finally:
        HUD_TS.write_bytes(orig)


def main():
    global URL
    probe_watchdog.arm("mb57")
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--mutate", choices=["a11y", "anim", "list"], default=None)
    args = ap.parse_args()
    URL = args.url
    reason = needs_dev_server(URL)
    if reason:
        print("SKIP：needs_dev_server —— 当前 %s 不是 dev（%s）。先 cd game; npx vite --port 4255 --strictPort" % (URL, reason), flush=True)
        return 2

    print("URL", URL, "mutate=%s" % args.mutate, flush=True)
    if args.mutate:
        with sync_playwright() as p:
            b = p.chromium.launch()
            rc = mutate(b, args.mutate)
            b.close()
        return rc

    tree = [None]
    with sync_playwright() as p:
        b = p.chromium.launch()
        run_core(b, tree)
        run_anim(b)
        for w, h in ((375, 667), (768, 1024), (1440, 900)):
            run_viewport(b, w, h)
        b.close()

    run_source()
    sim_changed = _changed(["game/src/sim"])
    check("s_sim_untouched", len(sim_changed) == 0, "sim 改动 %d 个 %s" % (len(sim_changed), sim_changed[:3]))
    check("h_no_pageerror", len(PAGE_ERRORS) == 0, "pageerror %d 条 %s" % (len(PAGE_ERRORS), PAGE_ERRORS[:3]))

    ok_all = all(r["ok"] for r in ROWS)
    payload = {"url": URL, "ok": ok_all, "rows": ROWS, "runtime": RUNTIME, "pageErrors": PAGE_ERRORS}
    (EVID / "mb57-probe.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print("\n%d/%d PASS  %s" % (sum(1 for r in ROWS if r["ok"]), len(ROWS), "" if ok_all else "—— 有红"), flush=True)
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
