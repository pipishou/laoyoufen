# -*- coding: utf-8 -*-
"""批 MB52′（外测前五条界面事 · P1197–P1201）· 副窗1 / fork51 的探针。

判据（任务书 fork51-mb52.md）：
  a_topbar_1440 / a_topbar_1280
      1440×900 与 1280×800 下，五例（南铁粉铺 / 五里亭老友粉店 / 长名+喜好 72/72 /
      长名+常客 15 / 长名+全部极端数值）的 `.date` 都在 `#topbar` 内（clipped=false）
      且折行 ≤ 2 行。
  a_topbar_576x432 / a_topbar_375x667
      矮横屏（≤500px 高，compact 方案）与竖屏仍是 1 行、不裁。
  b_toast_hidden_under_modal
      开面板（账本、图鉴）或设置弹窗时 #toasts 的 computed display 为 none（新塞的 toast
      checkVisibility() 为 false）；关掉面板后新 toast 又能看见。
  c_dayreport_goto_shop
      打烊单上点 `[data-day-goto-shop]`（「去店铺 ↳」）⇒ 打烊单关掉、店铺面板可见。
  d_ledger_words
      月报屏含「结余（未扣料钱）」「料钱按碗从现金里扣，不在这一行」；屏上不再出现
      无定语的「利润」；算式行数字仍逐位可复算（营收 − 支出 + 回礼 = 结余）。
  e_ledger_total_note
      月报合计行含「含账外收入，不是到手钱」（P1201 的括注）。
  h_no_pageerror       pageerror 0 条
  s_sim_untouched      git diff main -- game/src/sim 里不在 tools/gate/allow-sim.json 登记表内的为空
                       （批 MB61′ 起读登记表，不再在判断里写死 sim 文件名；登记表为空 = 一个都不许改）
  z_tree_assert        建树断言（env > cwd git > SKIP；由 probe_tree 给）
  --mutate css|copy|toast|goto   消融自证（只在 dev 上跑）：
      css   → 拆掉 @media (min-height: 501px) 顶栏日期块 ⇒ a_topbar_1440 必红
      copy  → 把月报「结余（未扣料钱）」改回「利润」 ⇒ d 必红
      toast → 拆掉 html:has(.modal:not([hidden])) #toasts{display:none} ⇒ b 必红
      goto  → 拆掉 [data-day-goto-shop] 按钮 ⇒ c 必红

用法：
    cd game; npx vite --port 4249 --strictPort                 # dev（消融要在这里跑）
    npx vite preview --port 4250 --strictPort                  # preview（主判据）
    python -X utf8 tools/gate/mb52_probe.py --url http://localhost:4250/
    python -X utf8 tools/gate/mb52_probe.py --url http://localhost:4249/ --mutate css

证据落 game/data/evidence/mb52-2026-12-16/。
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
EVID = GAME / "data" / "evidence" / "mb52-2026-12-16"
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
RESP_CSS = GAME / "src" / "ui" / "hud.responsive.css"
LEDGER_TS = GAME / "src" / "ui" / "panels" / "ledger.ts"

# 月报种子（批 MB40′：五项支出 + 回礼 = 逐位相符，营收 20 000）
SEED_MONTH = {
    "month": 0, "revenue": 20_000, "customers": 900, "lost": 120, "avgSat": 71,
    "wages": 3_000, "rent": 1_500, "branchCost": 3_000, "rivalGift": 97, "upkeep": 180,
    "profit": 20_000 - 3_000 - 1_500 - 3_000 - 180 + 97,
    "target": 18_000, "grade": "B",
    "branchRevenue": 3_000, "packRevenue": 813, "retailRevenue": 431,
    "contestPrize": 1_200, "eventCash": 350, "giftReceived": 97,
}

CASES = [
    ("base", "南铁粉铺"),
    ("long", "五里亭老友粉店"),
    ("long_likes", "五里亭老友粉店 · 喜好 72/72"),
    ("long_regs", "五里亭老友粉店 · 常客 15"),
    ("all", "五里亭老友粉店 · 全部极端数值"),
]

ROWS = []
PAGE_ERRORS = []
RUNTIME = {}


def check(name, cond, detail=""):
    ok = bool(cond)
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + (("  · " + detail) if detail else ""), flush=True)
    return ok


def skip(name, reason):
    ROWS.append({"name": name, "ok": True, "detail": "SKIP：" + reason, "skipped": True})
    print("SKIP " + name + "  · " + reason, flush=True)


def new_page(b, w=1440, h=900, mobile=False):
    kw = dict(viewport={"width": w, "height": h}, accept_downloads=True, service_workers="block")
    if mobile:
        kw.update(is_mobile=True, has_touch=True, device_scale_factor=3)
    ctx = b.new_context(**kw)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: PAGE_ERRORS.append("%dx%d %s" % (w, h, e)))
    return ctx, pg


def boot(pg):
    """批 MB50′ 起新档首屏要等玩家第一次点按才拉 Phaser；dev 下 load 可能早于监听注册，
    一次性事件会丢 ⇒ 轮询重发 pointerdown 直到 #game canvas 出现（同 mb38/mb42/mb49）。"""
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


# --------------- 顶栏日期：设置五例 + 量行数 / 裁切 ---------------

SET_CASE_JS = r"""
(name) => {
  const s = window.__laoyou.state;
  if (!window.__mb52) window.__mb52 = {};
  if (!window.__mb52.likesTotal) {
    const t = (document.querySelector('[data-likes]') || {}).textContent || '';
    const m = /\/\s*(\d+)\s*$/.exec(t);
    window.__mb52.likesTotal = m ? Number(m[1]) : 0;
  }
  const N = window.__mb52.likesTotal || 0;
  // 先把顶栏会读的字段归零，避免上一例残留
  s.shopName = '南铁粉铺';
  s.cash = 3000;
  s.reputation = 5.0;
  s.todayCustomers = 0;
  s.capacity = 200;
  s.collection.likes = [];
  s.regulars = {};
  s.staff.roster = [];
  if (name !== 'base') s.shopName = '五里亭老友粉店';
  const fillLikes = () => {
    const arr = [];
    for (let i = 0; i < N; i++) arr.push('mb52like' + i);
    s.collection.likes = arr;
  };
  const fillRegs = (n) => {
    const m = {};
    for (let i = 0; i < n; i++) m['mb52reg' + i] = { visits: 1, satSum: 100, likeHits: 999999, giftCount: 0 };
    s.regulars = m;
  };
  if (name === 'long_likes' || name === 'all') fillLikes();
  if (name === 'long_regs') fillRegs(15);
  if (name === 'all') {
    fillLikes();
    fillRegs(999);
    s.cash = 1234567;
    s.reputation = 9.9;
    s.todayCustomers = 999;
    s.capacity = 999;
    const base = (s.staff.candidates && s.staff.candidates[0]) ||
      { uid: 'x', templateId: 't', name: '帮工', role: 'server', skill: 20, wage: 100, fatigue: 0, resting: false };
    s.staff.roster = [];
    for (let i = 0; i < 12; i++) {
      const m = Object.assign({}, base);
      m.uid = 'mb52-' + i;
      s.staff.roster.push(m);
    }
  }
  window.__laoyou.refresh();
  // 再刷一次：render 里「顶栏签名」读的是上一帧留在 DOM 里的文字长度（hud.ts:1408），
  // 第一次刷只会换字、不会重量 data-tight；第二次刷才会拿新长度量出紧档。
  window.__laoyou.refresh();
  return { case: name, shopName: s.shopName, likes: s.collection.likes.length, likesTotal: N, regs: Object.keys(s.regulars).length, staff: s.staff.roster.length };
}
"""

MEASURE_JS = r"""
() => {
  const tb = document.querySelector('#topbar');
  const date = tb && tb.querySelector('.date');
  if (!tb || !date) return { err: 'no topbar/date' };
  const d = date.getBoundingClientRect();
  const t = tb.getBoundingClientRect();
  const cs = getComputedStyle(date);
  let tops = [];
  try {
    const r = document.createRange();
    r.selectNodeContents(date);
    for (const rc of r.getClientRects()) {
      if (rc.width <= 0.01 || rc.height <= 0.01) continue;
      if (!tops.some((x) => Math.abs(x - rc.top) <= 1.5)) tops.push(rc.top);
    }
  } catch (e) {}
  const b = date.querySelector('b');
  const bcs = b ? getComputedStyle(b) : cs;
  const lh = parseFloat(bcs.lineHeight) || parseFloat(bcs.fontSize) * 1.2 || 12;
  // 行数口径：高度 ÷ 行高四舍五入（Range 的 getClientRects 会把每个 inline 元素
  // 各自算一个盒子，单行日期也能数成 2–5 个 top，不能直接当行数）。
  const byHeight = lh > 0.5 ? Math.max(1, Math.round(d.height / lh)) : 1;
  const lines = byHeight;
  return {
    text: (date.textContent || '').replace(/\s+/g, ' ').trim(),
    rect: [d.left, d.top, d.width, d.height].map((v) => +v.toFixed(2)),
    tbRect: [t.left, t.top, t.width, t.height].map((v) => +v.toFixed(2)),
    clipped: d.top < t.top - 0.5 || d.bottom > t.bottom + 0.5,
    linesRange: tops.length,
    byHeight,
    lines,
    h: +d.height.toFixed(2),
    lh: +lh.toFixed(2),
    display: cs.display,
    flexDir: cs.flexDirection,
    nowrap: cs.whiteSpace,
    tight: tb.hasAttribute('data-tight'),
    sw: tb.scrollWidth,
    cw: tb.clientWidth,
  };
}
"""


def topbar_case(pg, name):
    pg.evaluate(SET_CASE_JS, name)
    pg.wait_for_timeout(140)
    return pg.evaluate(MEASURE_JS)


def topbar_verdict(m, max_lines):
    if not m or m.get("err"):
        return False
    if m.get("clipped"):
        return False
    lines = m.get("lines", 99)
    if max_lines == 1:
        return lines == 1
    return lines <= 2


def _summ(rows):
    return "; ".join(
        "%s: lines=%s clipped=%s text=%s" % (k, v.get("lines") if isinstance(v, dict) else v,
                                              v.get("clipped") if isinstance(v, dict) else "?",
                                              (v.get("text") or "")[:30] if isinstance(v, dict) else "")
        for k, v in rows.items()
    )


def run_topbar(b):
    plans = [
        (1440, 900, "a_topbar_1440", 2),
        (1280, 800, "a_topbar_1280", 2),
        (576, 432, "a_topbar_576x432", 1),
        (375, 667, "a_topbar_375x667", 1),
    ]
    for i, (w, h, label, max_lines) in enumerate(plans):
        ctx, pg = new_page(b, w, h, mobile=(w == 375))
        boot(pg)
        if i == 0:
            tree_ok, tree_why = probe_tree.check_tree(pg)
            check("z_tree_assert", tree_ok, tree_why)
        enter_game(pg)
        rows = {}
        ok = True
        for cname, ctitle in CASES:
            m = topbar_case(pg, cname)
            rows[cname] = m
            if not topbar_verdict(m, max_lines):
                ok = False
        RUNTIME[label] = rows
        if w == 1440:
            pg.screenshot(path=str(EVID / "topbar-1440.png"))
        check(label, ok, _summ(rows))
        if w == 1440:
            (EVID / "topbar-1440.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        ctx.close()


# --------------- b: modal 开着时 #toasts 不许盖正文 ---------------

TOAST_INFO_JS = r"""
() => {
  const tw = document.querySelector('#toasts');
  const cs = tw ? getComputedStyle(tw) : null;
  const t = tw ? tw.querySelector('.toast') : null;
  const tcs = t ? getComputedStyle(t) : null;
  const r = t ? t.getBoundingClientRect() : null;
  const modal = document.querySelector('.modal:not([hidden])');
  return {
    display: cs ? cs.display : null,
    toastDisplay: tcs ? tcs.display : null,
    checkVis: t && t.checkVisibility ? t.checkVisibility() : null,
    rect: r ? { w: +r.width.toFixed(1), h: +r.height.toFixed(1), top: +r.top.toFixed(1) } : null,
    modal: modal ? modal.className : null,
    modalCount: document.querySelectorAll('.modal:not([hidden])').length,
  };
}
"""

ADD_TOAST_JS = r"""
(text) => {
  const tw = document.querySelector('#toasts');
  if (!tw) return false;
  const old = [...tw.children];
  for (const o of old) o.remove();
  const n = document.createElement('div');
  n.className = 'toast';
  n.textContent = text || 'mb52 probe toast';
  tw.appendChild(n);
  return true;
}
"""


def add_toast(pg, text="mb52 probe toast"):
    pg.evaluate(ADD_TOAST_JS, text)
    pg.wait_for_timeout(80)


def toast_info(pg):
    return pg.evaluate(TOAST_INFO_JS)


def close_modal(pg):
    pg.evaluate("() => { const b = document.querySelector('.modal:not([hidden]) [data-mclose], .modal:not([hidden]) [data-prefs-dismiss]'); if (b) b.click(); }")
    pg.wait_for_timeout(300)


def open_tab(pg, tab):
    ok = pg.evaluate("""(tab) => { const b = document.querySelector('[data-tab="' + tab + '"]'); if (!b) return false; b.click(); return true; }""", tab)
    pg.wait_for_function(
        """(tab) => { const p = document.querySelector('.pane[data-pane="' + tab + '"]'); const w = p && p.closest('.modal'); return !!p && !p.hidden && !!w && !w.hidden; }""",
        arg=tab, timeout=15000,
    )
    pg.wait_for_timeout(350)
    return ok


def open_settings(pg):
    pg.evaluate("() => document.querySelector('[data-prefs]')?.click()")
    pg.wait_for_selector(".prefmodal:not([hidden])", timeout=8000)
    pg.wait_for_timeout(200)


def run_toast(b):
    ctx, pg = new_page(b, 1440, 900)
    boot(pg)
    enter_game(pg)
    # 1) 常态下新 toast 能看见
    add_toast(pg, "mb52 toast base")
    base = toast_info(pg)
    base_ok = base["display"] != "none" and bool(base["checkVis"])
    # 2) 打开账本（modal 面板）
    open_tab(pg, "ledger")
    add_toast(pg, "mb52 toast under ledger")
    under_ledger = toast_info(pg)
    ledger_hidden = under_ledger["display"] == "none" or under_ledger["checkVis"] is False
    # 3) 关面板 → 新 toast 能出来
    close_modal(pg)
    add_toast(pg, "mb52 toast after close")
    after = toast_info(pg)
    after_ok = after["display"] != "none" and bool(after["checkVis"])
    # 4) 设置弹窗
    open_settings(pg)
    add_toast(pg, "mb52 toast under prefs")
    under_prefs = toast_info(pg)
    prefs_hidden = under_prefs["display"] == "none" or under_prefs["checkVis"] is False
    close_modal(pg)
    # 5) 图鉴面板
    open_tab(pg, "collection")
    add_toast(pg, "mb52 toast under collection")
    under_col = toast_info(pg)
    col_hidden = under_col["display"] == "none" or under_col["checkVis"] is False
    pg.screenshot(path=str(EVID / "toast-under-modal.png"))
    close_modal(pg)

    RUNTIME["toast"] = {
        "base": base, "under_ledger": under_ledger, "after_close": after,
        "under_prefs": under_prefs, "under_collection": under_col,
    }
    check("b_toast_base_visible", base_ok, "display=%s checkVis=%s" % (base["display"], base["checkVis"]))
    check("b_toast_under_ledger", ledger_hidden, "display=%s checkVis=%s modal=%s" % (under_ledger["display"], under_ledger["checkVis"], under_ledger["modal"]))
    check("b_toast_under_settings", prefs_hidden, "display=%s checkVis=%s modal=%s" % (under_prefs["display"], under_prefs["checkVis"], under_prefs["modal"]))
    check("b_toast_under_collection", col_hidden, "display=%s checkVis=%s modal=%s" % (under_col["display"], under_col["checkVis"], under_col["modal"]))
    check("b_toast_after_close", after_ok, "display=%s checkVis=%s" % (after["display"], after["checkVis"]))
    check("b_toast_hidden_under_modal", base_ok and ledger_hidden and prefs_hidden and col_hidden and after_ok,
          "base=%s ledger=%s prefs=%s collection=%s after=%s" % (base_ok, ledger_hidden, prefs_hidden, col_hidden, after_ok))
    ctx.close()


# --------------- c: 打烊单「去店铺 ↳」 ---------------

def run_goto(b):
    ctx, pg = new_page(b, 1440, 900)
    boot(pg)
    enter_game(pg)
    pg.evaluate("""() => {
      const s = window.__laoyou.state;
      s.phase = 'open';
      s.flow.minuteOfDay = 119;
      const sp = document.querySelector('[data-speed="16"]');
      if (sp) sp.click();
      window.__laoyou.refresh();
    }""")
    pg.wait_for_selector(".dayreport:not([hidden])", timeout=20000)
    pg.wait_for_timeout(300)
    before = pg.evaluate("""() => {
      const b = document.querySelector('[data-day-goto-shop]');
      const d = document.querySelector('.dayreport');
      const r = b ? b.getBoundingClientRect() : null;
      return {
        hasBtn: !!b && !d.hidden,
        text: b ? (b.textContent || '').trim() : '',
        h: r ? +r.height.toFixed(1) : 0,
        reportVisible: !!d && !d.hidden,
        dayReport: !!window.__laoyou.state.dayReport,
      };
    }""")
    pg.screenshot(path=str(EVID / "dayreport-before-goto.png"))
    clicked = False
    if before["hasBtn"]:
        pg.evaluate("() => document.querySelector('[data-day-goto-shop]')?.click()")
        clicked = True
    shop_ok = False
    shop_detail = None
    try:
        pg.wait_for_function(
            """() => { const p = document.querySelector('.pane[data-pane="shop"]'); const w = p && p.closest('.modal'); return !!p && !p.hidden && !!w && !w.hidden; }""",
            timeout=15000,
        )
        shop_ok = True
    except Exception:
        shop_ok = False
    pg.wait_for_timeout(300)
    after = pg.evaluate("""() => {
      const p = document.querySelector('.pane[data-pane="shop"]');
      const w = p && p.closest('.modal');
      const d = document.querySelector('.dayreport');
      const t = document.querySelector('[data-mtitle]');
      const pr = p ? p.getBoundingClientRect() : null;
      return {
        paneExists: !!p, paneHidden: p ? p.hidden : null,
        modalHidden: w ? w.hidden : null,
        reportHidden: d ? d.hidden : null,
        title: t ? (t.textContent || '').trim() : '',
        paneRect: pr ? { w: +pr.width.toFixed(1), h: +pr.height.toFixed(1) } : null,
        dayReport: !!window.__laoyou.state.dayReport,
      };
    }""")
    shop_detail = json.dumps(after, ensure_ascii=False)
    pg.screenshot(path=str(EVID / "dayreport-after-goto.png"))
    RUNTIME["goto"] = {"before": before, "after": after}
    ok = bool(clicked and before["reportVisible"] and before["text"].startswith("去店铺") and after["paneExists"] and after["paneHidden"] is False and after["modalHidden"] is False and after["reportHidden"] is True and after["dayReport"] is False)
    check("c_dayreport_goto_shop", ok, "按钮 %r h=%.1f · 之后 %s" % (before.get("text"), before.get("h") or 0, shop_detail))
    ctx.close()


# --------------- d/e: 月报口径文案与合计括注 ---------------

LEDGER_READ_JS = r"""
() => {
  const pane = document.querySelector('.pane[data-pane="ledger"]');
  if (!pane) return { err: 'no ledger pane' };
  const text = pane.innerText || '';
  return {
    text,
    calc: [...pane.querySelectorAll('[data-month-calc]')].map((e) => (e.innerText || e.textContent || '').trim()),
    total: [...pane.querySelectorAll('[data-month-total]')].map((e) => (e.innerText || e.textContent || '').trim()),
    splits: [...pane.querySelectorAll('[data-month-split]')].map((e) => (e.innerText || e.textContent || '').trim()),
    lrows: [...pane.querySelectorAll('.lrow')].map((e) => (e.innerText || '').replace(/\s+/g, ' ').trim()),
    months: window.__laoyou.state.months.length,
  };
}
"""


def _ledger_open(pg):
    # 塞一条已结月报（1 月），让月报块渲染出来
    pg.evaluate("""(m) => { const s = window.__laoyou.state; s.months = [m]; window.__laoyou.refresh(); }""", SEED_MONTH)
    pg.evaluate("""() => document.querySelector('[data-tab="ledger"]')?.click()""")
    pg.wait_for_function(
        """() => { const p = document.querySelector('.pane[data-pane="ledger"]'); const w = p && p.closest('.modal'); return !!p && !p.hidden && !!w && !w.hidden; }""",
        timeout=15000,
    )
    pg.wait_for_timeout(400)
    return pg.evaluate(LEDGER_READ_JS)


def _ledger_verdict(read):
    text = read.get("text") or ""
    calc = (read.get("calc") or [""])[0]
    total = (read.get("total") or [""])[0]
    # d1 口径词 + 料钱说明
    d1 = ("结余（未扣料钱）" in text) and ("料钱按碗从现金里扣，不在这一行" in text)
    # d2 屏上无「利润」二字（不问是不是「不是利润」这种否定句：本批口径一个都不留）
    d2 = "利润" not in text
    # d3 算式可复算：营收 − 支出 + 回礼 = 结余
    m = re.search(r"算式\s*¥([\d,]+)\s*−\s*支出\s*¥([\d,]+)\s*\+\s*回礼\s*¥([\d,]+)\s*=\s*结余（未扣料钱）¥([\d,]+)", calc)
    d3 = False
    formula = None
    if m:
        a, b, c, r = (int(x.replace(",", "")) for x in m.groups())
        formula = {"rev": a, "cost": b, "gift": c, "result": r, "calc": a - b + c}
        d3 = (a - b + c == r) and (r == SEED_MONTH["profit"])
    # e 合计行括注
    e1 = ("含账外收入，不是到手钱" in total) or ("含账外收入，不是利润" in total)
    e2 = "其中分店" in total
    return {
        "d1": d1, "d2": d2, "d3": d3, "e1": e1, "e2": e2,
        "formula": formula, "calc": calc, "total": total,
        "bareProfit": ("利润" in text),
    }


def run_ledger(b):
    ctx, pg = new_page(b, 1440, 900)
    boot(pg)
    enter_game(pg)
    read = _ledger_open(pg)
    v = _ledger_verdict(read)
    pg.screenshot(path=str(EVID / "ledger-words.png"))
    RUNTIME["ledger"] = {"verdict": v, "calc": v["calc"], "total": v["total"], "lrows": read.get("lrows"), "sample": (read.get("text") or "")[:800]}
    check("d_ledger_calc_words", v["d1"], "算式 %s" % (v["calc"] or "")[:180])
    check("d_ledger_no_bare_profit", v["d2"], "屏上含『利润』：%s" % v["bareProfit"])
    check("d_ledger_formula", v["d3"], "复算 %s" % (v["formula"] or "无法解析"))
    check("e_ledger_total_note", v["e1"] and v["e2"], "合计 %s" % (v["total"] or "")[:200])
    ctx.close()
    return v


# --------------- 消融自证（只改源码文本，跑完必还原） ---------------

def _cut_braced(text, needle):
    """从 needle 起找到匹配的 }（计花括号），返回切掉后的文本；找不到返回 None。"""
    i = text.find(needle)
    if i < 0:
        return None
    j = text.find("{", i)
    if j < 0:
        return None
    depth = 0
    for k in range(j, len(text)):
        ch = text[k]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[:i] + text[k + 1:]
    return None


def _mut_css():
    orig = RESP_CSS.read_bytes()
    text = orig.decode("utf-8")
    mut = _cut_braced(text, "@media (min-height: 501px)")
    if mut is None:
        return None
    return orig, mut


def _mut_copy():
    orig = LEDGER_TS.read_bytes()
    text = orig.decode("utf-8")
    if "结余（未扣料钱）" not in text:
        return None
    mut = text.replace("结余（未扣料钱）", "利润")
    return orig, mut


def _mut_toast():
    orig = HUD_CSS.read_bytes()
    text = orig.decode("utf-8")
    needle = "html:has(.modal:not([hidden])) #toasts{display:none}"
    if needle not in text:
        return None
    mut = text.replace(needle, "", 1)
    return orig, mut


def _mut_goto():
    orig = HUD_TS.read_bytes()
    text = orig.decode("utf-8")
    needle = '<button type="button" class="daybtn quiet" data-day-goto-shop'
    if needle not in text:
        return None
    # 按整行删掉那颗按钮
    lines = text.splitlines(keepends=True)
    out = [ln for ln in lines if not (needle in ln and "</button>" in ln)]
    mut = "".join(out)
    return orig, mut


def mutate(b, which):
    spec = {"css": (RESP_CSS, _mut_css), "copy": (LEDGER_TS, _mut_copy), "toast": (HUD_CSS, _mut_toast), "goto": (HUD_TS, _mut_goto)}[which]
    path, fn = spec
    pair = fn()
    if pair is None:
        print("!! 找不到消融锚点（源码改过？）：%s" % which, flush=True)
        return 1
    orig, mut = pair
    try:
        path.write_bytes(mut.encode("utf-8"))
        if which == "css":
            ctx, pg = new_page(b, 1440, 900)
            boot(pg)
            enter_game(pg)
            m = topbar_case(pg, "all")
            good = topbar_verdict(m, 2)
            line = ("PASS " if good else "FAIL ") + "a_topbar_1440  · " + (
                "日期仍 ≤2 行不裁（消融后应红，没红！）" if good
                else "lines=%s clipped=%s h=%s（红，符合预期）" % (m.get("lines"), m.get("clipped"), m.get("h")))
            ok_red = not good
            ctx.close()
        elif which == "copy":
            ctx, pg = new_page(b, 1440, 900)
            boot(pg)
            enter_game(pg)
            read = _ledger_open(pg)
            v = _ledger_verdict(read)
            good = v["d2"] and v["d1"]
            line = ("PASS " if good else "FAIL ") + "d_ledger_words  · " + (
                "月报仍无『利润』（消融后应红，没红！）" if good
                else "屏上出现『利润』/缺口径词：d1=%s d2=%s（红，符合预期）" % (v["d1"], v["d2"]))
            ok_red = not good
            ctx.close()
        elif which == "toast":
            ctx, pg = new_page(b, 1440, 900)
            boot(pg)
            enter_game(pg)
            open_tab(pg, "ledger")
            add_toast(pg, "mb52 toast under ledger (mutate)")
            info = toast_info(pg)
            hidden = info["display"] == "none" or info["checkVis"] is False
            line = ("PASS " if hidden else "FAIL ") + "b_toast_hidden_under_modal  · " + (
                "modal 开着 toast 仍被藏（消融后应红，没红！）" if hidden
                else "display=%s checkVis=%s（红，符合预期）" % (info["display"], info["checkVis"]))
            ok_red = not hidden
            ctx.close()
        else:  # goto
            ctx, pg = new_page(b, 1440, 900)
            boot(pg)
            enter_game(pg)
            pg.evaluate("""() => { const s = window.__laoyou.state; s.phase = 'open'; s.flow.minuteOfDay = 119; const sp = document.querySelector('[data-speed="16"]'); if (sp) sp.click(); window.__laoyou.refresh(); }""")
            pg.wait_for_selector(".dayreport:not([hidden])", timeout=20000)
            has_btn = pg.evaluate("() => !!document.querySelector('[data-day-goto-shop]')")
            line = ("PASS " if has_btn else "FAIL ") + "c_dayreport_goto_shop  · " + (
                "去店铺按钮还在（消融后应红，没红！）" if has_btn
                else "打烊单上找不到 [data-day-goto-shop]（红，符合预期）")
            ok_red = not has_btn
            ctx.close()
        print(line, flush=True)
        (EVID / ("mutate-red-%s.txt" % which)).write_text(line + "\n", encoding="utf-8")
        print(("消融自证：%s 红样成立" if ok_red else "消融自证：%s 没红 —— 判据没有判别力！") % which, flush=True)
        return 0 if ok_red else 1
    finally:
        path.write_bytes(orig)


def main():
    global URL
    probe_watchdog.arm("mb52")
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--mutate", choices=["css", "copy", "toast", "goto"], default=None)
    args = ap.parse_args()
    URL = args.url
    print("URL", URL, "mutate=%s" % args.mutate, flush=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        if args.mutate:
            # 消融必须跑在 dev（服务源码）上；preview 只是构建产物 ⇒ 显式 SKIP（SKIP ≠ 通过）
            if not dev_guard.serves_source(URL, "monthSplitHtml", "/src/ui/panels/ledger.ts", 90000):
                print("SKIP：服务的是构建产物（preview），消融要在 dev 上跑", flush=True)
                b.close()
                return 0
            rc = mutate(b, args.mutate)
            b.close()
            return rc

        run_topbar(b)
        run_toast(b)
        run_goto(b)
        run_ledger(b)
        b.close()

    # 批 MB63′（P1251）：基线改走 probe_scope.sim_baseline_ref()（env → 本地 main → origin/main）；
    # 取不到基线就 SKIP（写明原因），不拿写死的 "main" 硬比。
    base, base_src = _S.sim_baseline_ref()
    if base is None:
        check("s_sim_untouched", True, "SKIP：" + base_src)
    else:
        try:
            d = subprocess.run(["git", "diff", "--name-only", base, "--", "game/src/sim"],
                               cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8",
                               errors="replace")
            changed = [x for x in (d.stdout or "").splitlines() if x.strip()]
        except Exception as exc:  # noqa: BLE001
            changed = ["git 失败：%s" % exc]
        other_sim, allow_sim = _S.sim_outside_allowed(changed)
        check("s_sim_untouched", len(other_sim) == 0,
              "基线 %s（%s）· sim 改动 %d 个 %s（登记表 allow-sim.json 允许 %d 个：%s）"
              % (base, base_src, len(changed), changed[:3], len(allow_sim), allow_sim[:3]))
    check("h_no_pageerror", len(PAGE_ERRORS) == 0, "pageerror %d 条 %s" % (len(PAGE_ERRORS), PAGE_ERRORS[:3]))

    ok_all = all(r["ok"] for r in ROWS)
    payload = {"url": URL, "ok": ok_all, "rows": ROWS, "runtime": RUNTIME, "pageErrors": PAGE_ERRORS}
    (EVID / "mb52-probe.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n%d/%d PASS  %s" % (sum(1 for r in ROWS if r["ok"]), len(ROWS), "" if ok_all else "—— 有红"), flush=True)
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
