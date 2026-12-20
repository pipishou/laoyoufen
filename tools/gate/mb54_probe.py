# -*- coding: utf-8 -*-
"""批 MB54′（解 P1209 弹窗未读标记 / P1208 淡出同步）· 副窗1 / fork51 的探针。

判据（任务书 fork51-mb54.md）：
  a_unread_hidden_initially  无弹窗时 [data-toast-unread] 不可见
  b_unread_appears           开店铺页签 → 点 [data-act="mealdeal"] 触发 toast（弹窗开着）
                             → 标记可见、文案含「1」
  c_unread_click_shows_text  点标记 → [data-toast-unread-view] 可见且正文就是那条 toast 原文
  d_unread_clears            看过后标记不可见
  e_unread_clickable         elementFromPoint 标记中心命中它自己
  f_modal_still_hides_toasts  弹窗开着 #toasts 仍 display:none、toast checkVisibility false
  g_after_close_resumes      关弹窗后 toast 可见、1.2s 仍在、3.2s 已消失（MB53′ 语义）
  h_count_two                连点两次 → 标记数字变 2
  i_no_early_fade            弹窗藏 3.8s 关掉（left≈2.8s）：关后 0.2s / 1.5s opacity 都 >0
  j_fade_synced              关后自 close 起每帧采样：最后 350ms 单调下降、删节点时 opacity ≤0.15、
                             节点不早于剩余时间被删
  k_paused_left_small        先等 2.3s（left≈0.5s）再开弹窗藏 3.8s → 关后 0.2s 还在且 opacity>0.2
  l_source_sync              源码：.toast 不含 toastout / forwards；hud.ts 每帧写 toastFadeOpacity
  z_tree_assert              建树断言（probe_tree：env > cwd git > SKIP）
  s_sim_untouched            git diff main -- game/src/sim 里不在 tools/gate/allow-sim.json 登记表内的为空
  h_no_pageerror             pageerror 0 条
  --mutate unread | fade     消融自证（只在 dev 跑）：
                              unread → 标记永远不出现 ⇒ b 必红；
                              fade   → 删节点前把 opacity 写死 1 ⇒ j 必红。

用法：
    cd game; npx vite --port 4249 --strictPort                 # dev（消融在 dev）
    npx vite preview --port 4250 --strictPort                  # preview（主判据）
    python -X utf8 tools/gate/mb54_probe.py --url http://localhost:4250/
    python -X utf8 tools/gate/mb54_probe.py --url http://localhost:4249/ --mutate unread
    python -X utf8 tools/gate/mb54_probe.py --url http://localhost:4249/ --mutate fade

证据落 game/data/evidence/mb54-2026-12-16/。
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
EVID = GAME / "data" / "evidence" / "mb54-2026-12-16"
EVID.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(HERE))

from playwright.sync_api import sync_playwright  # noqa: E402
import dev_guard  # noqa: E402
import probe_watchdog  # noqa: E402
import probe_tree  # noqa: E402
import probe_scope as _S  # noqa: E402

URL = os.environ.get("PW_URL", "http://localhost:4250/")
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


def new_page(b, w=1440, h=900, mobile=False):
    kw = dict(viewport={"width": w, "height": h}, accept_downloads=True, service_workers="block")
    if mobile:
        kw.update(is_mobile=True, has_touch=True, device_scale_factor=3)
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
    pg.wait_for_timeout(300)


TOAST_STATE_JS = r"""
() => {
  const tw = document.querySelector('#toasts');
  const nodes = tw ? Array.from(tw.querySelectorAll('.toast')) : [];
  const cs = tw ? getComputedStyle(tw) : null;
  // MB77′：容器可见时只显示一条；未读排队仍在 DOM，但不把隐藏节点当作当前可见 toast。
  const visibleNodes = nodes.filter((n) => (n.checkVisibility ? !!n.checkVisibility() : getComputedStyle(n).display !== 'none'));
  const first = visibleNodes[0] || null;
  const modal = document.querySelector('.modal:not([hidden])');
  const fcs = first ? getComputedStyle(first) : null;
  return {
    count: nodes.length,
    texts: nodes.map((n) => (n.textContent || '').trim()),
    visibleCount: visibleNodes.length,
    visibleTexts: visibleNodes.map((n) => (n.textContent || '').trim()),
    firstCheckVis: first && first.checkVisibility ? !!first.checkVisibility() : null,
    firstOpacity: fcs ? Number(fcs.opacity) : null,
    display: cs ? cs.display : null,
    modalOpen: !!modal,
    modalName: modal ? (modal.className || '') : '',
  };
}
"""

UNREAD_STATE_JS = r"""
() => {
  const b = document.querySelector('[data-toast-unread]');
  const v = document.querySelector('[data-toast-unread-view]');
  const t = document.querySelector('[data-toast-unread-text]');
  const modal = document.querySelector('.modal:not([hidden])');
  const tw = document.querySelector('#toasts');
  const cv = (el) => (el && el.checkVisibility ? !!el.checkVisibility() : null);
  const r = b ? b.getBoundingClientRect() : null;
  let hit = null;
  if (b && r && r.width > 0 && r.height > 0) {
    const el = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    hit = el ? (el === b || b.contains(el) ? 'self' : (el.tagName + '.' + (el.className || ''))) : 'none';
  }
  return {
    exists: !!b,
    hidden: b ? b.hasAttribute('hidden') : null,
    text: b ? (b.textContent || '').trim() : null,
    display: b ? getComputedStyle(b).display : null,
    checkVis: cv(b),
    px: r ? {x: r.left, y: r.top, w: r.width, h: r.height} : null,
    hit,
    viewExists: !!v,
    viewHidden: v ? v.hasAttribute('hidden') : null,
    viewVis: cv(v),
    viewText: t ? (t.textContent || '').trim() : null,
    modalOpen: !!modal,
    modalName: modal ? (modal.className || '') : '',
    toastDisplay: tw ? getComputedStyle(tw).display : null,
  };
}
"""


def toast_state(pg):
    return pg.evaluate(TOAST_STATE_JS)


def unread_state(pg):
    return pg.evaluate(UNREAD_STATE_JS)


def wait_toast(pg, needle=None, timeout_ms=5000):
    deadline = time.time() + timeout_ms / 1000.0
    while time.time() < deadline:
        st = toast_state(pg)
        if st["count"] > 0 and (not needle or any(needle in t for t in st["texts"])):
            return st
        pg.wait_for_timeout(60)
    return toast_state(pg)


def _has_needle(st, needle):
    return any(needle in t for t in (st.get("texts") or []))


def _toast_visible(st):
    return st["count"] > 0 and st["display"] != "none" and st["firstCheckVis"] is True and st.get("visibleCount", 1) == 1


def _marker_visible(u):
    return bool(u.get("exists") and not u.get("hidden") and u.get("display") != "none" and u.get("checkVis") is True)


def _view_visible(u):
    return bool(u.get("viewExists") and not u.get("viewHidden") and u.get("viewVis") is True)


def click_meal_deal(pg):
    return pg.evaluate(
        """() => { const b = document.querySelector('.pane[data-pane="shop"] [data-act="mealdeal"]') || document.querySelector('[data-act="mealdeal"]'); if (!b) return false; b.click(); return true; }"""
    )


def click_guide_skip(pg):
    return pg.evaluate(
        """() => { const b = document.querySelector('[data-guide-skip]'); if (!b) return false; b.click(); return true; }"""
    )


# --------------- 帧采样器：给 #toasts 里第一条 toast 每帧记 opacity ---------------

REC_START_JS = r"""
(needle) => {
  const tw = document.querySelector('#toasts');
  const node = tw
    ? Array.from(tw.querySelectorAll('.toast')).filter((n) => !needle || (n.textContent || '').includes(needle)).pop()
    : null;
  if (!node) return false;
  const rec = { samples: [], removedAt: null, closeAt: null };
  window.__mb54rec = rec;
  const loop = () => {
    const live = !!window.__mb54rec;
    if (!live) return;
    const connected = node.isConnected;
    window.__mb54rec.samples.push({
      t: performance.now(),
      connected,
      opacity: connected ? Number(getComputedStyle(node).opacity) : null,
      display: tw ? getComputedStyle(tw).display : null,
    });
    if (!connected) {
      if (window.__mb54rec.removedAt === null) window.__mb54rec.removedAt = performance.now();
      return;
    }
    window.requestAnimationFrame(loop);
  };
  window.requestAnimationFrame(loop);
  return true;
}
"""


def start_rec(pg, needle=None):
    return pg.evaluate(REC_START_JS, needle)


def close_with_mark(pg):
    return pg.evaluate(
        r"""() => {
      const b = document.querySelector('.modal:not([hidden]) [data-mclose], .modal:not([hidden]) [data-prefs-dismiss]');
      if (!b) return false;
      if (window.__mb54rec) window.__mb54rec.closeAt = performance.now();
      b.click();
      return true;
    }"""
    )


def read_rec(pg):
    return pg.evaluate("() => window.__mb54rec")


def analyze_fade(rec):
    """把每帧采样折成 i / j / k 要的几个数（纯 Python，不碰浏览器）。"""
    if not rec:
        return {"ok": False, "why": "no rec"}
    close_at = rec.get("closeAt")
    removed_at = rec.get("removedAt")
    samples = rec.get("samples") or []
    connected = [s for s in samples if s.get("connected") and isinstance(s.get("t"), (int, float))]
    out = {"closeAt": close_at, "removedAt": removed_at, "nSamples": len(samples)}
    if not close_at or not connected:
        out["ok"] = False
        out["why"] = "no closeAt / no connected samples"
        return out
    conn_sorted = sorted(connected, key=lambda s: s["t"])

    def near(delta):
        return min(conn_sorted, key=lambda s: abs(s["t"] - (close_at + delta)))

    s200 = near(200)
    s1500 = near(1500)
    last = conn_sorted[-1]
    removed = removed_at if isinstance(removed_at, (int, float)) else last["t"]
    out["at200"] = {"dt": round(s200["t"] - close_at, 1), "opacity": s200.get("opacity"), "display": s200.get("display")}
    out["at1500"] = {"dt": round(s1500["t"] - close_at, 1), "opacity": s1500.get("opacity"), "display": s1500.get("display")}
    out["last"] = {"dt": round(last["t"] - close_at, 1), "opacity": last.get("opacity")}
    out["removedDelayMs"] = round(removed - close_at, 1)

    fade = [s for s in conn_sorted if s["t"] >= removed - 420]
    ops = [float(s.get("opacity") or 0) for s in fade]
    mono = True
    for a, b in zip(ops, ops[1:]):
        if b > a + 0.06:
            mono = False
            break
    out["fade"] = {
        "n": len(ops),
        "first": round(ops[0], 3) if ops else None,
        "last": round(ops[-1], 3) if ops else None,
        "min": round(min(ops), 3) if ops else None,
        "max": round(max(ops), 3) if ops else None,
        "mono": mono,
    }
    out["noEarlyFade"] = bool(
        (s200.get("opacity") or 0) > 0.02
        and (s1500.get("opacity") or 0) > 0.02
        and s200.get("display") != "none"
        and s1500.get("display") != "none"
    )
    out["fadeOk"] = bool(fade and mono and min(ops) <= 0.15 and max(ops) >= 0.6)
    out["notEarlyRemoval"] = bool(2500 <= (removed - close_at) <= 3400)
    out["ok"] = True
    return out


# --------------- A) 未读标记：出现 → 点击 → 数字 → 真点关闭键 → 关后恢复 ---------------

def run_unread_a(b):
    ctx, pg = new_page(b, 1440, 900)
    boot(pg)
    tree_ok, tree_why = probe_tree.check_tree(pg)
    check("z_tree_assert", tree_ok, tree_why)
    enter_game(pg)

    init = unread_state(pg)
    check(
        "a_unread_hidden_initially",
        not _marker_visible(init) and not _view_visible(init),
        "exists=%s hidden=%s display=%s checkVis=%s text=%s viewVis=%s"
        % (init["exists"], init["hidden"], init["display"], init["checkVis"], init["text"], init["viewVis"]),
    )

    open_tab(pg, "shop")
    clicked = click_meal_deal(pg)
    trig = wait_toast(pg, "套餐", 5000)
    u = unread_state(pg)
    check(
        "b_unread_appears",
        clicked and _marker_visible(u) and "1" in (u["text"] or ""),
        "clicked=%s marker=%s text=%s px=%s modal=%s"
        % (clicked, _marker_visible(u), u["text"], u["px"], u["modalName"]),
    )
    tst = toast_state(pg)
    check(
        "f_modal_still_hides_toasts",
        tst["modalOpen"] and (tst["display"] == "none" or tst["firstCheckVis"] is False),
        "modal=%s #toasts display=%s firstCheckVis=%s texts=%s"
        % (tst["modalName"], tst["display"], tst["firstCheckVis"], tst["texts"]),
    )
    check(
        "e_unread_clickable",
        _marker_visible(u) and u.get("hit") == "self",
        "hit=%s px=%s" % (u.get("hit"), u.get("px")),
    )
    pg.screenshot(path=str(EVID / "unread-marker-1440.png"))

    # 连点第二次 → 未读数 2
    click_meal_deal(pg)
    pg.wait_for_timeout(220)
    u2 = unread_state(pg)
    check(
        "h_count_two",
        _marker_visible(u2) and "2" in (u2["text"] or ""),
        "text=%s visible=%s texts=%s" % (u2["text"], _marker_visible(u2), toast_state(pg)["texts"]),
    )

    # 标记还在的时候，用真鼠标点弹窗关闭键（被挡住 Playwright 会点不下去）
    close_err = ""
    try:
        pg.locator(".modal:not([hidden]) [data-mclose]").first.click(timeout=3000)
        real_click_ok = True
    except Exception as exc:  # noqa: BLE001
        real_click_ok = False
        close_err = str(exc)[:200]
    pg.wait_for_timeout(320)
    closed = pg.evaluate("() => !document.querySelector('.modal:not([hidden])')")
    st_after_close = toast_state(pg)
    u_after = unread_state(pg)
    check(
        "h_close_click_not_blocked",
        real_click_ok and closed and not _marker_visible(u_after),
        "clicked=%s closed=%s err=%s marker=%s"
        % (real_click_ok, closed, close_err, _marker_visible(u_after)),
    )
    check(
        "g_after_close_resumes_0s",
        _toast_visible(st_after_close) and any("套餐" in t for t in (st_after_close.get("visibleTexts") or [])),
        "display=%s checkVis=%s count=%d texts=%s opacity=%s"
        % (st_after_close["display"], st_after_close["firstCheckVis"], st_after_close["count"],
           st_after_close["texts"], st_after_close["firstOpacity"]),
    )
    pg.wait_for_timeout(1200)
    mid = toast_state(pg)
    check(
        "g_after_close_resumes_1s2",
        _toast_visible(mid) and mid["count"] >= 1,
        "count=%d display=%s checkVis=%s opacity=%s texts=%s"
        % (mid["count"], mid["display"], mid["firstCheckVis"], mid["firstOpacity"], mid["texts"]),
    )
    pg.wait_for_timeout(1800)
    gone = toast_state(pg)
    check(
        "g_after_close_resumes_gone",
        gone["count"] == 0,
        "关后约 3.3s count=%d texts=%s" % (gone["count"], gone["texts"]),
    )
    RUNTIME["unreadA"] = {"init": init, "marker1": u, "marker2": u2, "after_close": st_after_close,
                          "mid_1s2": mid, "gone": gone, "close_err": close_err}
    ctx.close()


# --------------- B) 点击标记 → 原文摊开 → 未读清零 ---------------

def run_unread_b(b):
    ctx, pg = new_page(b, 1440, 900)
    boot(pg)
    enter_game(pg)
    open_tab(pg, "shop")
    click_meal_deal(pg)
    trig = wait_toast(pg, "套餐", 5000)
    toast_text = next((t for t in (trig["texts"] or []) if "套餐" in t), "")
    u0 = unread_state(pg)
    clicked = False
    try:
        if _marker_visible(u0):
            pg.locator("[data-toast-unread]").click(timeout=3000)
            clicked = True
    except Exception as exc:  # noqa: BLE001
        RUNTIME["click_err"] = str(exc)[:200]
    pg.wait_for_timeout(200)
    u1 = unread_state(pg)
    check(
        "c_unread_click_shows_text",
        clicked and _view_visible(u1) and (u1.get("viewText") or "") == toast_text and "套餐" in (u1.get("viewText") or ""),
        "clicked=%s viewVis=%s viewText=%s toastText=%s" % (clicked, u1.get("viewVis"), u1.get("viewText"), toast_text),
    )
    check(
        "d_unread_clears",
        not _marker_visible(u1),
        "marker hidden=%s display=%s checkVis=%s" % (u1["hidden"], u1["display"], u1["checkVis"]),
    )
    pg.screenshot(path=str(EVID / "unread-view-1440.png"))

    # 点「知道了」收起原文框
    try:
        pg.locator("[data-toast-unread-dismiss]").click(timeout=3000)
    except Exception:  # noqa: BLE001
        pass
    pg.wait_for_timeout(150)
    u2 = unread_state(pg)
    close_modal_js(pg)
    RUNTIME["unreadB"] = {"toast_text": toast_text, "before": u0, "after_click": u1, "after_dismiss": u2}
    ctx.close()


# --------------- D) 关弹窗后淡出同步（i / j） ---------------

def run_fade_default(b):
    ctx, pg = new_page(b, 1440, 900)
    boot(pg)
    enter_game(pg)
    open_tab(pg, "shop")
    click_meal_deal(pg)
    wait_toast(pg, "套餐", 5000)
    # 弹窗开着：toast 暂停在 2.8s
    pg.wait_for_timeout(3800)
    still = toast_state(pg)
    check(
        "i_hidden_still_paused_3s8",
        still["count"] >= 1 and _has_needle(still, "套餐") and (still["display"] == "none" or still["firstCheckVis"] is False),
        "隐藏 3.8s 后 count=%d display=%s texts=%s" % (still["count"], still["display"], still["texts"]),
    )
    started = start_rec(pg, "套餐")
    closed = close_with_mark(pg)
    pg.wait_for_timeout(3300)
    rec = read_rec(pg)
    an = analyze_fade(rec)
    check(
        "i_no_early_fade",
        started and closed and an.get("ok") and an.get("noEarlyFade"),
        "started=%s closed=%s at200=%s at1500=%s"
        % (started, closed, an.get("at200"), an.get("at1500")),
    )
    check(
        "j_fade_synced",
        an.get("ok") and an.get("fadeOk") and an.get("notEarlyRemoval"),
        "last=%s removedDelayMs=%s fade=%s notEarly=%s"
        % (an.get("last"), an.get("removedDelayMs"), an.get("fade"), an.get("notEarlyRemoval")),
    )
    RUNTIME["fadeDefault"] = {"paused": still, "analysis": an}
    ctx.close()


# --------------- C) 先等 2.3s 再藏 3.8s（left 很小）→ 关后不早淡 (k) ---------------

def run_paused_small(b):
    ctx, pg = new_page(b, 1440, 900)
    boot(pg)
    enter_game(pg)
    clicked = click_guide_skip(pg)
    trig = wait_toast(pg, "引导完成", 5000)
    check(
        "k_trigger_visible",
        clicked and _has_needle(trig, "引导完成") and _toast_visible(trig),
        "clicked=%s texts=%s display=%s checkVis=%s" % (clicked, trig["texts"], trig["display"], trig["firstCheckVis"]),
    )
    pg.wait_for_timeout(2300)
    open_tab(pg, "ledger")
    pg.wait_for_timeout(3800)
    under = toast_state(pg)
    check(
        "k_still_there_under_modal_3s8",
        under["count"] >= 1 and _has_needle(under, "引导完成") and (under["display"] == "none" or under["firstCheckVis"] is False),
        "隐藏 3.8s 后 count=%d display=%s texts=%s" % (under["count"], under["display"], under["texts"]),
    )
    started = start_rec(pg, "引导完成")
    closed = close_with_mark(pg)
    pg.wait_for_timeout(900)
    rec = read_rec(pg)
    an = analyze_fade(rec)
    a200 = an.get("at200") or {}
    check(
        "k_paused_left_small",
        started and closed and an.get("ok") and a200.get("display") != "none" and (a200.get("opacity") or 0) > 0.2,
        "started=%s closed=%s at200=%s removedDelayMs=%s"
        % (started, closed, a200, an.get("removedDelayMs")),
    )
    RUNTIME["pausedSmall"] = {"trigger": trig, "under_modal": under, "analysis": an}
    ctx.close()


# --------------- 源码字面（l_source_sync） ---------------

def _strip_css_comments(s):
    out = []
    i = 0
    while i < len(s):
        if s.startswith("/*", i):
            j = s.find("*/", i + 2)
            i = len(s) if j < 0 else j + 2
        else:
            out.append(s[i])
            i += 1
    return "".join(out)


def run_source_sync():
    css = _strip_css_comments(HUD_CSS.read_text(encoding="utf-8")).replace("\r\n", "\n")
    ts = HUD_TS.read_text(encoding="utf-8")
    at = css.find(".toast {")
    block = css[at:css.find("}", at) + 1] if at >= 0 else ""
    anim_ok = ("toastin" in block) and ("toastout" not in block) and ("forwards" not in block)
    js_ok = "toastFadeOpacity(item.left)" in ts
    keyframes_gone = "toastout" not in css
    check(
        "l_source_sync",
        anim_ok and js_ok and keyframes_gone,
        ".toast 规则=%s · js 每帧写 opacity=%s · toastout keyframe 已删=%s" % (anim_ok, js_ok, keyframes_gone),
    )


# --------------- 消融自证（改源码文本，finally 必还原） ---------------

def _mut_plan(which):
    orig = HUD_TS.read_bytes()
    text = orig.decode("utf-8")
    if which == "unread":
        needle = "unreadBtn.hidden = n === 0;"
        if needle not in text:
            return None
        repl = "unreadBtn.hidden = true; // MB54 mutate: 标记永远不出现"
        return orig, text.replace(needle, repl, 1)
    if which == "fade":
        needle = "item.node.style.opacity = String(toastFadeOpacity(item.left));"
        if needle not in text:
            return None
        repl = 'item.node.style.opacity = "1"; // MB54 mutate: 退场不淡出'
        return orig, text.replace(needle, repl, 1)
    return None


def mutate(b, which):
    orig, mut = _mut_plan(which)
    try:
        HUD_TS.write_bytes(mut.encode("utf-8"))
        ctx, pg = new_page(b, 1440, 900)
        boot(pg)
        enter_game(pg)
        open_tab(pg, "shop")
        click_meal_deal(pg)
        wait_toast(pg, "套餐", 5000)
        if which == "unread":
            u = unread_state(pg)
            visible = _marker_visible(u)
            if visible:
                line = "PASS b_unread_appears  · 消融后标记仍出现（text=%s，红样没红！）" % u["text"]
                ok_red = False
            else:
                line = "FAIL b_unread_appears  · 未读标记没出现（红，符合预期）"
                ok_red = True
        else:
            pg.wait_for_timeout(600)
            start_rec(pg, "套餐")
            close_with_mark(pg)
            pg.wait_for_timeout(3300)
            an = analyze_fade(read_rec(pg))
            last = an.get("last") or {}
            late = (last.get("opacity") or 1.0) <= 0.15
            if late:
                line = "PASS j_fade_synced  · 消融后删节点时 opacity 已 ≤0.15（last=%s，红样没红！）" % last
                ok_red = False
            else:
                line = (
                    "FAIL j_fade_synced  · 删节点时 opacity=%s（没淡出，红，符合预期） · removedDelayMs=%s"
                    % (last.get("opacity"), an.get("removedDelayMs"))
                )
                ok_red = True
        ctx.close()
        print(line, flush=True)
        (EVID / ("mutate-red-%s.txt" % which)).write_text(line + "\n", encoding="utf-8")
        print(("消融自证：%s 红样成立" if ok_red else "消融自证：%s 没红 —— 判据没有判别力！") % which, flush=True)
        return 0 if ok_red else 1
    finally:
        HUD_TS.write_bytes(orig)


def _changed(paths, base="main"):
    try:
        d = subprocess.run(["git", "diff", "--name-only", base, "--"] + paths, cwd=str(ROOT),
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        return [x for x in (d.stdout or "").splitlines() if x.strip()]
    except Exception as exc:  # noqa: BLE001
        return ["git 失败：%s" % exc]


def main():
    global URL
    probe_watchdog.arm("mb54")
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--mutate", choices=["unread", "fade"], default=None)
    args = ap.parse_args()
    URL = args.url
    print("URL", URL, "mutate=%s" % args.mutate, flush=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        if args.mutate:
            if not dev_guard.serves_source(URL, "toastFadeOpacity(item.left)", "/src/ui/hud.ts", 200000):
                print("SKIP：服务的是构建产物（preview），消融要在 dev 上跑", flush=True)
                b.close()
                return 0
            rc = mutate(b, args.mutate)
            b.close()
            return rc

        run_unread_a(b)
        run_unread_b(b)
        run_fade_default(b)
        run_paused_small(b)
        b.close()

    run_source_sync()
    # 批 MB63′（P1251）：sim 基线走 probe_scope.sim_baseline_ref()（env → 本地 main → origin/main）
    sim_base, sim_base_src = _S.sim_baseline_ref()
    if sim_base is None:
        check("s_sim_untouched", True, "SKIP：" + sim_base_src)
    else:
        sim_changed = _changed(["game/src/sim"], base=sim_base)
        other_sim, allow_sim = _S.sim_outside_allowed(sim_changed)
        check("s_sim_untouched", len(other_sim) == 0,
              "基线 %s（%s）· sim 改动 %d 个 %s（登记表 allow-sim.json 允许 %d 个：%s）"
              % (sim_base, sim_base_src, len(sim_changed), sim_changed[:3],
                 len(allow_sim), allow_sim[:3]))
    check("h_no_pageerror", len(PAGE_ERRORS) == 0, "pageerror %d 条 %s" % (len(PAGE_ERRORS), PAGE_ERRORS[:3]))

    ok_all = all(r["ok"] for r in ROWS)
    payload = {"url": URL, "ok": ok_all, "rows": ROWS, "runtime": RUNTIME, "pageErrors": PAGE_ERRORS}
    (EVID / "mb54-probe.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n%d/%d PASS  %s" % (sum(1 for r in ROWS if r["ok"]), len(ROWS), "" if ok_all else "—— 有红"), flush=True)
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
