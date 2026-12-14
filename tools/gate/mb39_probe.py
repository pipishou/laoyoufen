# -*- coding: utf-8 -*-
"""MB39′ · 极端路径机器化：六段（E1–E6）真 Chromium 探针（只读，不改产品代码）。

背景：批 play-p3（2026-12-14）手工跑过这六段，「手工只证明我跑的那一次没事」；
本支把六段做成每次都能跑的门。

判据（全 true 才算过，见 `.junshi/handoff/fork53-mb39.md` §二 + 主窗 2026-12-14 口径）：
  e1_*  连点开张 5 次 → 只建一店、现金只扣一次、phase 不跳档、无 pageerror、
        toast **事件数 == 实际阻断次数**（不写死 2；栈上限 3 是 UI 细节，按事件数算）
  e2_*  连点引导「下一步 ›」20 次 → 同时最多 1 张引导卡、不卡死、3 秒后三键仍可操作
  e3_*  营业中刷新 3 次 → phase / day / settledThroughDay 单调不减；天没变则现金不许变
        （MB32′ 结算幂等字段，回退到更早的天就是丢进度）
  e4_*  清 localStorage 后刷新 → 回到选铺面；旧键不是被就地改写（键长前后都打印）
  e5_*  坏 JSON 后刷新 → 只记录现象（零提示 / 键长变化 / 截图）；
        e5_flip_watch 是**翻转判据**：要么「有提示文案 + 存在 laoyou.save.bad.*」（P1103 已修），
        要么「两者都没有」（还没修），互斥成立才算 true，并打印当前落在哪一侧。
        这样 P1103 修好后不会莫名变红，而是这一项翻面。
  e6_*  576×432 与 667×375：七枚页签都能滚到并被点中、中心点 elementFromPoint 命中自身
        （P1091：44 px 地板在 --stage-scale ≤ 0.37 会顶穿容器，所以只量高度会假红/假绿）

用法：
    cd D:\\项目\\REA\\REA\\重构\\老友粉店\\.agents\\worktrees\\fork53
    python -X utf8 tools/gate/mb39_probe.py --url http://localhost:4251/
产物：
    game/data/evidence/mb39-2026-12-14/*.png
    game/data/evidence/mb39-2026-12-14/mb39-probe.json
"""
import argparse
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
EVID = os.path.join(GAME, "data", "evidence", "mb39-2026-12-14")
sys.path.insert(0, HERE)

from playwright.sync_api import sync_playwright  # noqa: E402
import probe_watchdog  # noqa: E402
import probe_tree  # noqa: E402

if __name__ == "__main__":
    probe_watchdog.arm("mb39")

checks = {}
detail = {}
notes = []

PHASE_RANK = {"setup": 0, "prep": 1, "open": 2, "closing": 3}
TABS = ["recipe", "staff", "shop", "perk", "contest", "collection", "ledger"]
SAVE_KEY = "laoyou.save.v4"


def ok(name, cond, note=""):
    checks[name] = bool(cond)
    detail[name] = note
    print("%s %s%s" % ("PASS" if cond else "FAIL", name, ("  \u00b7 " + note) if note else ""), flush=True)


# ---------- 页面侧小工具 ----------

JS_STATE = """() => {
  const s = window.__laoyou && window.__laoyou.state;
  if (!s) return null;
  const ls = {};
  for (const k of Object.keys(localStorage)) ls[k] = (localStorage.getItem(k) || "").length;
  return {phase: s.phase, day: s.day, month: s.month, year: s.year, minute: s.minute,
          cash: s.cash, site: s.site && s.site.name ? s.site.name : null,
          shops: (s.branches || []).length,
          settled: typeof s.settledThroughDay === "number" ? s.settledThroughDay : null,
          ls: ls, saveLen: (localStorage.getItem("laoyou.save.v4") || "").length};
}"""

JS_WATCH = """() => {
  window.__mb39 = {toastEvents: [], guideAdds: [], toastNodeMax: 0};
  const box = document.querySelector('#toasts');
  const obs = new MutationObserver((ms) => {
    for (const m of ms) {
      for (const n of m.addedNodes) {
        if (!(n instanceof HTMLElement)) continue;
        if (n.classList && n.classList.contains('toast')) window.__mb39.toastEvents.push((n.innerText || '').trim());
        if (n.classList && n.classList.contains('guide')) window.__mb39.guideAdds.push(1);
        const g = n.querySelectorAll ? n.querySelectorAll('.guide') : [];
        for (const _ of g) window.__mb39.guideAdds.push(1);
      }
    }
  });
  obs.observe(document.body, {childList: true, subtree: true});
  return true;
}"""

JS_WATCH_READ = """() => {
  const w = window.__mb39 || {toastEvents: [], guideAdds: []};
  return {toastEvents: w.toastEvents.slice(), toastEventsN: w.toastEvents.length,
          guideAddsN: w.guideAdds.length,
          toastNodes: document.querySelectorAll('#toasts .toast').length,
          guides: document.querySelectorAll('.guide').length};
}"""


def st(pg):
    return pg.evaluate(JS_STATE)


def text(pg, n=600):
    return pg.evaluate("(n) => document.body.innerText.slice(0, n)", n)


def shot(pg, name):
    pg.screenshot(path=os.path.join(EVID, name + ".png"))


def boot(pg, url, wait=2200):
    pg.goto(url, wait_until="load")
    pg.wait_for_timeout(wait)


def open_shop(pg, site="巷内小店", wait=1000):
    pg.click("[data-site] >> text=%s" % site)
    pg.wait_for_timeout(120)
    pg.click("[data-open]")
    pg.wait_for_timeout(wait)


def hide_guide(pg):
    """引导卡会盖住面板页签中心点（E6 实测），玩家能做的只有「先关掉」。"""
    try:
        g = pg.evaluate("""() => { const g = document.querySelector('.guide');
            return !!g && g.offsetParent !== null; }""")
        if g:
            pg.click("[data-guide-hide]", timeout=2500)
            pg.wait_for_timeout(250)
            return True
    except Exception as e:  # noqa: BLE001
        notes.append("关引导失败：%s" % e)
    return False


def ensure_shop(pg):
    """--only 单段跑时页面停在建店屏，HUD 导航页签还不存在；先替玩家把店开起来。"""
    setup = pg.evaluate("""() => { const b = document.querySelector('[data-open]');
        return !!b && b.offsetParent !== null; }""")
    if setup:
        open_shop(pg, "巷内小店", wait=1200)
        return True
    return False


# ---------- E1 连点开张 ----------

def e1_double_open(pg, errs):
    pre = st(pg)
    fee_expect = -15000  # 巷内小店转让费（district.ts 转让费一次性解锁）
    pg.click("[data-site] >> text=巷内小店")
    pg.wait_for_timeout(150)
    pre_click = st(pg)
    pg.evaluate(JS_WATCH)
    clicked = pg.evaluate("""() => {
      const b = document.querySelector('[data-open]');
      if (!b || b.disabled) return {ok: false, disabled: b ? b.disabled : null};
      for (let i = 0; i < 5; i++) b.click();   // 同帧五连点，不给重绘机会
      return {ok: true};
    }""")
    pg.wait_for_timeout(1200)
    after = st(pg)
    watch = pg.evaluate(JS_WATCH_READ)
    setup_visible = pg.evaluate(
        "() => { const b = document.querySelector('[data-open]'); return !!b && b.offsetParent !== null; }")
    shot(pg, "e1-after-open-x5")

    cash_delta = (after["cash"] - pre_click["cash"]) if (after and pre_click) else None
    blocked = 4 if clicked.get("ok") else 0
    ok("e1_single_shop",
       bool(after) and after["phase"] != "setup" and not setup_visible and after["shops"] == 0,
       "phase=%s setup屏还在=%s 分店数=%s" % (after and after["phase"], setup_visible, after and after["shops"]))
    ok("e1_cash_once", cash_delta == fee_expect,
       "现金 %s → %s（差 %s，应 %s；点前 %s）" % (
           pre_click and pre_click["cash"], after and after["cash"], cash_delta, fee_expect, pre and pre["cash"]))
    ok("e1_phase_stable", bool(after) and after["phase"] == "prep",
       "开张后 phase=%s（应 prep，不许跳到 open/closing）" % (after and after["phase"]))
    # 判据：阻断提示条数 == 实际阻断次数；成功那一句是另一句，不算进阻断
    block_toasts = [t for t in watch["toastEvents"] if "已经开了" in t]
    # 同期还可能有别的系统事件 toast（如「气价上调」），所以只按文案分账，不按总数卡死
    open_toasts = [t for t in watch["toastEvents"] if "开张了" in t]
    ok("e1_block_feedback", len(block_toasts) == blocked,
       "阻断提示 %d 条 / 实际阻断 %d 次；toast 事件共 %d（其中成功 %d、其它系统事件 %d）；节点 %d（栈上限 3）；内容=%s" % (
           len(block_toasts), blocked, watch["toastEventsN"], len(open_toasts),
           watch["toastEventsN"] - len(block_toasts) - len(open_toasts), watch["toastNodes"],
           " | ".join(watch["toastEvents"])[:140]))
    ok("e1_open_toast_once", len(open_toasts) == 1,
       "「开张了」提示 %d 条（五连点只许一次）" % len(open_toasts))
    ok("e1_no_pageerror", not errs.bad(), "pageerror/console.error %d 条 %s" % (len(errs.bad()), errs.bad()[:2]))
    return after


# ---------- E2 连点引导 ----------

def e2_guide_double(pg, errs):
    ensure_shop(pg)
    has = pg.evaluate("() => !!document.querySelector('[data-guide-next]')")
    if not has:
        ok("e2_guide_present", False, "开张后没有 [data-guide-next]，本段前置不成立")
        return
    pg.evaluate(JS_WATCH)
    clicked = pg.evaluate("""() => {
      const b = document.querySelector('[data-guide-next]');
      if (!b) return 0;
      let n = 0;
      for (let i = 0; i < 20; i++) { if (document.querySelector('[data-guide-next]')) { document.querySelector('[data-guide-next]').click(); n++; } }
      return n;
    }""")
    pg.wait_for_timeout(3000)
    watch = pg.evaluate(JS_WATCH_READ)
    max_guides = watch["guides"]
    ok("e2_no_dup_card", max_guides <= 1,
       "连点 %d 次后同时挂着 %d 张 .guide（应 ≤1）；guide 新增事件 %d" % (clicked, max_guides, watch["guideAddsN"]))

    # 3 秒后三键仍可操作：开门营业 / 设置 / 账本（HUD 导航 [data-tab]，点开面板模态）
    alive = pg.evaluate("""() => {
      const out = {};
      const pill = document.querySelector('[data-openpill]');
      out.pill = !!pill && pill.offsetParent !== null && !pill.disabled;
      const prefs = document.querySelector('[data-prefs]');
      out.prefs = !!prefs && prefs.offsetParent !== null && !prefs.disabled;
      const tab = document.querySelector('[data-tab="ledger"]');
      out.tab = !!tab && tab.offsetParent !== null;
      return out;
    }""")
    tab_ok = False
    tab_probe = {}
    guide_was_up = hide_guide(pg)
    if alive.get("tab"):
        try:
            pg.click('[data-tab="ledger"]', timeout=6000)
        except Exception as e:  # noqa: BLE001
            notes.append("e2 点 HUD 账本页签异常：%s" % e)
        pg.wait_for_timeout(700)
        tab_probe = pg.evaluate("""() => {
          const b = document.querySelector('.mtabs [data-tab2="ledger"]');
          const pane = document.querySelector('[data-pane="ledger"]');
          const modals = [...document.querySelectorAll('.modal')];
          return {tabOn: !!b && b.classList.contains('on'),
                  paneHidden: !pane || pane.hidden,
                  modalCount: modals.length,
                  anyModalVisible: modals.some(m => !m.hidden),
                  panelTitle: (document.querySelector('.modal .pttl, .modal .ttl') || {}).innerText || null};
        }""")
        tab_ok = bool(tab_probe.get("tabOn") and not tab_probe.get("paneHidden") and tab_probe.get("anyModalVisible"))
    ok("e2_keys_alive", all([alive.get("pill"), alive.get("prefs"), alive.get("tab")]) and tab_ok,
       "pill=%s prefs=%s tab=%s 点后账本模态开=%s；引导卡先前是否要关=%s；读数=%s" % (
           alive.get("pill"), alive.get("prefs"), alive.get("tab"), tab_ok, guide_was_up,
           tab_probe or "未点"))
    ok("e2_no_pageerror", not errs.bad(), "pageerror/console.error %d 条 %s" % (len(errs.bad()), errs.bad()[:2]))
    shot(pg, "e2-after-guide-x20")


# ---------- E3 刷新中断 ----------

def e3_reload_twice(pg, errs):
    ensure_shop(pg)
    # 先把营业开起来（时钟走动）
    pill = pg.evaluate("""() => { const b = document.querySelector('[data-openpill]');
        return b ? {txt: (b.innerText || '').trim(), disabled: b.disabled} : null; }""")
    if pill and not pill["disabled"]:
        pg.click("[data-openpill]")
        pg.wait_for_timeout(2500)
    seq = []
    for i in range(3):
        before = st(pg)
        pg.reload(wait_until="load")
        pg.wait_for_timeout(2200)
        after = st(pg)
        seq.append({"i": i, "before": before, "after": after})
    shot(pg, "e3-after-reload-x3")

    def mono(key, note_key):
        vals = []
        for row in seq:
            for side in ("before", "after"):
                s = row[side]
                vals.append(None if not s else s[key])
        vals = [v for v in vals if v is not None]
        return all(vals[i] <= vals[i + 1] for i in range(len(vals) - 1)), vals

    # phase 是单词不是数，按 state.ts 的阶段次序比，别拿字典序糊
    ORDER = {"setup": 0, "prep": 1, "open": 2, "closing": 3}
    phases = []
    for row in seq:
        for side in ("before", "after"):
            s = row[side]
            if s and s.get("phase") is not None:
                phases.append(s["phase"])
    phase_ok = all(ORDER.get(phases[i], 9) <= ORDER.get(phases[i + 1], 9)
                   for i in range(len(phases) - 1))
    day_ok, days = mono("day", "day")
    settled_ok, settled = mono("settled", "settled")
    # 天没变 ⇒ 现金不许**掉**（营业中卖粉会涨，涨是对的；掉才可能是同一天扣了两次）
    same_day_cash_ok = True
    bad = []
    rises = []
    for row in seq:
        b, a = row["before"], row["after"]
        if b and a and b["day"] == a["day"]:
            if a["cash"] < b["cash"] - 0.01:
                same_day_cash_ok = False
                bad.append({"i": row["i"], "day": a["day"], "before": b["cash"], "after": a["cash"]})
            elif abs(a["cash"] - b["cash"]) > 0.01:
                rises.append({"i": row["i"], "before": round(b["cash"], 2), "after": round(a["cash"], 2)})
    ok("e3_phase_monotonic",
       all(PHASE_RANK.get(p, -1) >= 0 for p in phases)
       and all(PHASE_RANK[phases[i]] <= PHASE_RANK[phases[i + 1]] for i in range(len(phases) - 1)),
       "phase 序列 %s" % phases)
    ok("e3_day_monotonic", day_ok, "day 序列 %s（单调不减）" % days)
    ok("e3_settled_monotonic", settled_ok and all(v is not None for v in settled) or not settled,
       "settledThroughDay 序列 %s" % settled)
    ok("e3_no_double_charge", same_day_cash_ok,
       "同一天内现金下降（疑似重复扣）%s；同天上涨（营业收入，正常）%s" % (bad or "无", rises or "无"))
    ok("e3_no_pageerror", not errs.bad(), "pageerror/console.error %d 条 %s" % (len(errs.bad()), errs.bad()[:2]))


# ---------- E4 清档 ----------

def e4_clear_storage(pg, errs):
    ensure_shop(pg)
    before = st(pg)
    before_save = pg.evaluate("() => localStorage.getItem('%s') || ''" % SAVE_KEY)
    pg.evaluate("() => localStorage.clear()")
    after_clear = pg.evaluate("() => Object.keys(localStorage).length")
    pg.reload(wait_until="load")
    pg.wait_for_timeout(2200)
    after = st(pg)
    after_save = pg.evaluate("() => localStorage.getItem('%s') || ''" % SAVE_KEY)
    setup_visible = pg.evaluate(
        "() => { const b = document.querySelector('[data-open]'); return !!b && b.offsetParent !== null; }")
    shot(pg, "e4-after-clear-reload")
    ok("e4_back_to_setup", after is not None and after["phase"] == "setup" and setup_visible,
       "清档后 phase=%s 选铺面在=%s；清后剩余的键 %d 个" % (after and after["phase"], setup_visible, after_clear))
    # 清档 = 玩家自己要求重开，重写键是合规的；此条只断言「清干净了、重开的是新一局，不是旧串原样留下」
    ok("e4_new_game_not_old_bytes",
       after_clear == 0 and len(after_save) > 0 and after_save != before_save,
       "清后剩 %d 键；save 长度 %s B → %s B；旧串与新串相同=%s（应为 False）" % (
           after_clear, len(before_save), len(after_save), after_save == before_save))
    ok("e4_no_pageerror", not errs.bad(), "pageerror/console.error %d 条 %s" % (len(errs.bad()), errs.bad()[:2]))
    return after


# ---------- E5 坏档（只读复现 + 翻转判据） ----------

HINT_WORDS = ["损坏", "读不出", "读取失败", "新的一局", "恢复", "丢失", "不好意思", "无法读取", "已按新局"]


def e5_bad_save(pg, errs):
    open_shop(pg, "街边摊")  # 街边摊免费，快
    good_len = pg.evaluate("() => (localStorage.getItem('%s') || '').length" % SAVE_KEY)
    pg.evaluate("() => localStorage.setItem('%s', '{\"v\":4,\"day\":9,BROKEN:::')" % SAVE_KEY)
    pg.reload(wait_until="load")
    pg.wait_for_timeout(2400)
    txt = pg.evaluate("() => document.body.innerText")
    words = {w: (w in txt) for w in HINT_WORDS}
    bad_keys = pg.evaluate("() => Object.keys(localStorage).filter(k => k.indexOf('laoyou.save.bad') === 0)")
    after_len = pg.evaluate("() => (localStorage.getItem('%s') || '').length" % SAVE_KEY)
    setup_visible = pg.evaluate(
        "() => { const b = document.querySelector('[data-open]'); return !!b && b.offsetParent !== null; }")
    shot(pg, "e5-corrupt-save-reload")

    has_hint = any(words.values())
    has_bad = len(bad_keys) > 0
    side = "已修（有提示/有备份）" if (has_hint and has_bad) else (
        "未修（无提示/无备份）" if (not has_hint and not has_bad) else "半修（提示与备份只出现一个）")
    ok("e5_bad_save_observed",
       after_len != good_len or setup_visible,
       "坏档 %d B → 重开后 save=%d B、回选铺面=%s；提示词 %s；bad 备份键 %s；落在「%s」侧" % (
           good_len, after_len, setup_visible,
           ",".join(w for w in HINT_WORDS if words[w]) or "全无", bad_keys or "无", side))
    # 翻转判据：互斥成立（要么两侧都出现，要么两侧都不出现）
    ok("e5_flip_watch", has_hint == has_bad,
       "提示=%s 备份=%s → 「%s」（P1103 修好后这一项从「未修」翻到「已修」，不是变红）" % (
           has_hint, has_bad, side))
    ok("e5_no_pageerror", not errs.bad(), "pageerror/console.error %d 条 %s" % (len(errs.bad()), errs.bad()[:2]))


# ---------- E6 窄屏两档 ----------

JS_TAB_CHECK = """(tabs) => {
  const out = [];
  for (const id of tabs) {
    const b = document.querySelector('[data-tab2="' + id + '"]');
    if (!b) { out.push({id: id, present: false}); continue; }
    const strip = b.parentElement;
    // 只动条子自己的 scrollLeft（P602 的老教训：scrollIntoView 会连带滚祖先）
    if (strip) {
      const br = b.getBoundingClientRect(), sr = strip.getBoundingClientRect();
      const delta = (br.left + br.width / 2) - (sr.left + sr.width / 2);
      strip.scrollLeft += delta;
    }
    const r = b.getBoundingClientRect();
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    const hit = document.elementFromPoint(cx, cy);
    const covered = !hit || !(hit === b || b.contains(hit));
    const clipped = r.left < -1 || r.right > window.innerWidth + 1 || r.top < -1 || r.bottom > window.innerHeight + 1;
    const paint = getComputedStyle(b).visibility !== 'hidden' && r.width > 0 && r.height > 0;
    out.push({id: id, present: true, covered: covered, clipped: clipped, paint: paint,
              w: Math.round(r.width), h: Math.round(r.height),
              hitTag: hit ? (hit.className || hit.tagName) : null,
              cx: Math.round(cx), cy: Math.round(cy)});
  }
  return out;
}"""


def e6_narrow(pg, errs, vp, tag):
    pg.set_viewport_size({"width": vp[0], "height": vp[1]})
    pg.wait_for_timeout(700)
    ensure_shop(pg)
    # 面板模态默认 hidden（panels.ts:86 wrap.hidden = true），七枚页签只有先打开才量得到几何
    # 页面上有 4 个 .modal（引导/事件/面板…），必须认「装着 .mtabs 的那一个」
    opened = pg.evaluate("""() => { const s = document.querySelector('.mtabs');
        const m = s && s.closest('.modal'); return !!m && !m.hidden; }""")
    if not opened:
        if hide_guide(pg):
            notes.append("%s 页签先被引导卡盖住，已点「先关掉」才量得到" % tag)
    if not opened:
        try:
            pg.click('[data-tab="recipe"]', timeout=2500)
            pg.wait_for_timeout(700)
        except Exception as e:  # noqa: BLE001
            notes.append("%s 打不开面板模态：%s" % (tag, e))
    rows = pg.evaluate(JS_TAB_CHECK, TABS)
    geo = pg.evaluate("""() => {
      const strip = document.querySelector('.mtabs');
      const m = strip && strip.closest('.modal');
      const r = (el) => el ? (el.getBoundingClientRect().toJSON()) : null;
      return {vh: window.innerHeight, vw: window.innerWidth, modal: r(m), strip: r(strip),
              modalScrollTop: m ? m.scrollTop : null, modalScrollH: m ? m.scrollHeight : null,
              bodyScrollH: document.documentElement.scrollHeight};
    }""")
    notes.append("%s 几何：视口 %sx%s / 模态 rect=%s / 模态 scrollTop=%s scrollH=%s / 页签条 rect=%s / 文档高=%s" % (
        tag, geo.get("vw"), geo.get("vh"),
        {k: round(v) for k, v in (geo.get("modal") or {}).items() if k in ("x", "y", "width", "height")},
        geo.get("modalScrollTop"), geo.get("modalScrollH"),
        {k: round(v) for k, v in (geo.get("strip") or {}).items() if k in ("x", "y", "width", "height")},
        geo.get("bodyScrollH")))
    missing = [r["id"] for r in rows if not r.get("present")]
    covered = [r["id"] for r in rows if r.get("covered")]
    clipped = [r["id"] for r in rows if r.get("clipped")]
    unpainted = [r["id"] for r in rows if not r.get("paint")]
    overflow = pg.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
    # 真点一枚，确认点得中（elementFromPoint 已过）
    click_ok = True
    try:
        pg.click('.mtabs [data-tab2="ledger"]', timeout=2500)
        pg.wait_for_timeout(300)
        click_ok = pg.evaluate("""() => { const b = document.querySelector('.mtabs [data-tab2="ledger"]');
            const p = document.querySelector('[data-pane="ledger"]');
            return !!b && b.classList.contains('on') && !!p && !p.hidden; }""")
    except Exception as e:  # noqa: BLE001
        click_ok = False
        notes.append("%s 点账本页签异常：%s" % (tag, e))
    shot(pg, "e6-tabs-" + tag)
    ok("e6_tabs_hit_" + tag,
       not missing and not covered and not clipped and not unpainted and click_ok,
       "七枚：缺 %s / 被盖 %s / 出框 %s / 没画 %s / 真点 %s；最窄一枚 %dx%d 命中=%s" % (
           missing or "无", covered or "无", clipped or "无", unpainted or "无", click_ok,
           min(r["w"] for r in rows if r.get("present")), min(r["h"] for r in rows if r.get("present")),
           [r.get("hitTag") for r in rows][:3]))
    ok("e6_no_overflow_" + tag, abs(overflow) <= 1,
       "documentElement.scrollWidth - innerWidth = %s px（%dx%d）" % (overflow, vp[0], vp[1]))


# ---------- 错误日志（滤掉无后端环境下的 /laoyou-api/ 404） ----------

class ErrLog(list):
    """console/pageerror 收集器：把「/laoyou-api/ 4xx 引起的资源加载失败」当环境噪声。"""

    def __init__(self):
        list.__init__(self)
        self.api_4xx = []

    def note_response(self, resp):
        try:
            if resp.status >= 400 and "/laoyou-api/" in resp.url:
                self.api_4xx.append("%d %s" % (resp.status, resp.url))
        except Exception:
            pass

    def bad(self):
        out = []
        for e in self:
            if e.startswith("console.error: Failed to load resource") and self.api_4xx:
                continue
            out.append(e)
        return out


# ---------- 主流程 ----------

def fresh(browser, url, viewport=(393, 844), mobile=True):
    ctx = browser.new_context(viewport={"width": viewport[0], "height": viewport[1]},
                              device_scale_factor=2, has_touch=mobile, is_mobile=mobile)
    pg = ctx.new_page()
    errs = ErrLog()
    pg.on("response", errs.note_response)
    pg.on("pageerror", lambda e: errs.append("pageerror: %s" % e))
    pg.on("console", lambda m: errs.append("console.error: %s" % m.text) if m.type == "error" else None)
    boot(pg, url)
    return ctx, pg, errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4251/")
    ap.add_argument("--only", default="", help="e1/e2/e3/e4/e5/e6，逗号分隔；空=全跑")
    a = ap.parse_args()
    only = [x.strip() for x in a.only.split(",") if x.strip()]
    os.makedirs(EVID, exist_ok=True)

    with sync_playwright() as p:
        b = p.chromium.launch()

        # E1 + E2：同一局（E1 开张 → E2 连点引导）
        if not only or "e1" in only or "e2" in only:
            ctx, pg, errs = fresh(b, a.url)
            ok("z_tree_assert", probe_tree.check_tree(pg), probe_tree.head_of())
            if not only or "e1" in only:
                e1_double_open(pg, errs)
            if not only or "e2" in only:
                errs.clear()
                e2_guide_double(pg, errs)
            ctx.close()

        # E3：全新一局，营业中刷新 3 次
        if not only or "e3" in only:
            ctx, pg, errs = fresh(b, a.url)
            open_shop(pg, "街边摊")
            errs.clear()
            e3_reload_twice(pg, errs)
            ctx.close()

        # E4 + E5：清档 / 坏档
        if not only or "e4" in only:
            ctx, pg, errs = fresh(b, a.url)
            open_shop(pg, "街边摊")
            errs.clear()
            e4_clear_storage(pg, errs)
            ctx.close()

        if not only or "e5" in only:
            ctx, pg, errs = fresh(b, a.url)
            errs.clear()
            e5_bad_save(pg, errs)
            ctx.close()

        # E6：窄屏两档（桌面档容器更接近真机横屏的观感）
        if not only or "e6" in only:
            ctx, pg, errs = fresh(b, a.url, viewport=(812, 375), mobile=False)
            open_shop(pg, "街边摊")
            errs.clear()
            e6_narrow(pg, errs, (576, 432), "576x432")
            e6_narrow(pg, errs, (667, 375), "667x375")
            e6_narrow(pg, errs, (393, 844), "393x844")
            ok("e6_no_pageerror", not errs.bad(), "pageerror/console.error %d 条 %s" % (len(errs.bad()), errs.bad()[:2]))
            ctx.close()

        b.close()

    out = os.path.join(EVID, "mb39-probe.json")
    with io.open(out, "w", encoding="utf-8") as f:
        json.dump({"checks": checks, "detail": detail, "notes": notes}, f, ensure_ascii=False, indent=2)
    red = [k for k, v in checks.items() if not v]
    print("\n%d \u9879 \u00b7 %d \u8fc7 \u00b7 %d \u7ea2" % (len(checks), len(checks) - len(red), len(red)), flush=True)
    if red:
        print("\u7ea2\uff1a" + ", ".join(red), flush=True)
    for n in notes:
        print("\u6ce8\uff1a" + n, flush=True)
    print("mb39_probe %d/%d" % (len(checks) - len(red), len(checks)), flush=True)
    return 0 if not red else 1


if __name__ == "__main__":
    sys.exit(main())
