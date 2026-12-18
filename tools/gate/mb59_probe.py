# -*- coding: utf-8 -*-
"""批 MB59′ 探针 · 直达与紧凑补全（P1218 / P1219 / P1220 / P1221 / P1222）。

判据（任务书 fork52-mb59.md）：
  a_compact_tight_entry_844
      844×390 + 极端夹具（fixtures/extreme-topbar.json）：data-tight 成立，顶栏
      [data-regs-jump] 可见可点（elementFromPoint 命中它或后代），文本含「常客 15」「喜好 72/72」。
  a2_normal_tight_entry_1440
      1440×900 + 极端夹具：同一入口仍可见可点（MB55′ 读数不退）。
  b_note_shop_entry_375
      375×667 打烊单里日注含「店铺页的…」→ [data-day-note-shop] 可见可点；点击后打烊单关、
      店铺 pane 打开、.modalbody scrollTop > 0、扩店段抬头落在滚动容器顶 40% 内。
  b2_note_shop_hidden_without_clause
      日注不含「店铺页的」时，[data-day-note-shop] hidden。
  c_p1221_fixture_shared
      game/tools/fixtures/extreme-topbar.json 存在且字段齐；mb55_probe.py 改读同一份 JSON
      （批 MB63′ P1243：不再内联数值字面），mb59_probe.py 也读它。
  d_collection_regs_visible_375
      375×667 图鉴页 [data-collection-regs] 可见文本含「常客 15 位」（不是只有 title）。
  e_p1218_source
      main.ts 无 `as (tab: PanelTab`，有 `p.open("shop", "shop-expand")`；
      panels/types.ts 的 Panels.open 有 anchor 第二参。
  f_no_topbar_overflow
      844×390 与 576×432 极端夹具下顶栏 scrollWidth <= clientWidth + 2（mb52 裁切判据不退）。
  g_sim_untouched
      git diff HEAD -- game/src/sim 为空（本批不动 sim）。
  h_no_pageerror
      pageerror 0 条。
  --mutate compact|notelink|regs|ascast|fixture
      compact  → 往 compact 块的 .regsjump 规则里塞 display:none !important ⇒ a 必红
      notelink → 把 dayNoteShop.hidden 恒置 true ⇒ b 必红
      regs     → 把图鉴页的 data-collection-regs 行改名（选择器找不到）⇒ d 必红（批 MB63′ P1242）
      ascast   → 在 main.ts 备注里塞回禁用字面 as (tab: PanelTab ⇒ e 必红（批 MB63′ P1242）
      fixture  → 把夹具 JSON 的 roster 键删掉 ⇒ c 必红（批 MB63′ P1242）
      （只在 dev 上跑：preview 是构建产物，改了源码看不见）

用法：
    cd game; npx vite --port 4251 --strictPort        # dev
    python -X utf8 tools/gate/mb59_probe.py --url http://localhost:4251/
    python -X utf8 tools/gate/mb59_probe.py --url http://localhost:4251/ --mutate compact
    python -X utf8 tools/gate/mb59_probe.py --url http://localhost:4251/ --mutate notelink

证据默认落 game/data/evidence/mb59-2026-12-18/；--evid <目录名|路径>（或 MB59_EVID）可换本批目录，不覆盖旧批。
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
DEFAULT_EVID = GAME / "data" / "evidence" / "mb59-2026-12-18"
EVID = DEFAULT_EVID


def _evid_dir(value: str) -> Path:
    p = Path(value)
    if p.is_absolute():
        return p
    if len(p.parts) == 1:
        return GAME / "data" / "evidence" / p
    return ROOT / p
FIXTURE = GAME / "tools" / "fixtures" / "extreme-topbar.json"
sys.path.insert(0, str(HERE))

from playwright.sync_api import sync_playwright  # noqa: E402
import dev_guard  # noqa: E402
import probe_watchdog  # noqa: E402

URL = os.environ.get("PW_URL", "http://localhost:4251/")
HUD_TS = GAME / "src" / "ui" / "hud.ts"
MAIN_TS = GAME / "src" / "main.ts"
TYPES_TS = GAME / "src" / "ui" / "panels" / "types.ts"
RESP_CSS = GAME / "src" / "ui" / "hud.responsive.css"
MB55_PROBE = HERE / "mb55_probe.py"

ROWS = []
PAGE_ERRORS = []
RUNTIME = {}


def check(name, cond, detail=""):
    ROWS.append({"name": name, "ok": bool(cond), "detail": detail})
    print("%s %s · %s" % ("PASS" if cond else "FAIL", name, detail), flush=True)
    return bool(cond)


def new_page(b, w=1440, h=900):
    ctx = b.new_context(viewport={"width": w, "height": h}, service_workers="block")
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


def to_dayreport(pg):
    pg.evaluate("""() => {
      const s = window.__laoyou.state;
      s.phase = 'open';
      s.flow.minuteOfDay = 119;
      const sp = document.querySelector('[data-speed="16"]');
      if (sp) sp.click();
      window.__laoyou.refresh();
    }""")
    pg.wait_for_selector(".dayreport:not([hidden])", timeout=25000)
    pg.wait_for_timeout(300)


# --------------- 极端夹具（读共享 JSON，不另抄一份数字） ---------------

def load_fixture():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def set_extreme(pg, fx):
    pg.evaluate(
        """(fx) => {
          const s = window.__laoyou.state;
          s.shopName = fx.shopName;
          s.cash = fx.cash;
          s.reputation = fx.reputation;
          s.todayCustomers = fx.todayCustomers;
          s.capacity = fx.capacity;
          s.collection.likes = [];
          for (let i = 0; i < fx.likes; i++) s.collection.likes.push('mb55like' + i);
          s.regulars = {};
          for (let i = 0; i < fx.regulars; i++) {
            s.regulars['mb55reg' + i] = Object.assign({}, fx.regular);
          }
          const base = (s.staff.candidates && s.staff.candidates[0]) ||
            { uid: 'x', templateId: 't', name: '帮工', role: 'server', skill: 20, wage: 100, fatigue: 0, resting: false };
          s.staff.roster = [];
          for (let i = 0; i < fx.roster; i++) {
            const mm = Object.assign({}, base);
            mm.uid = 'mb55-' + i;
            s.staff.roster.push(mm);
          }
          window.__laoyou.refresh();
          window.__laoyou.refresh();
        }""",
        fx,
    )
    pg.wait_for_timeout(300)


MEASURE_JUMP_JS = r"""() => {
  const tb = document.querySelector('#topbar');
  const btn = document.querySelector('[data-regs-jump]');
  const r = btn ? btn.getBoundingClientRect() : null;
  let hitInside = false;
  let hit = null;
  if (btn && r && r.width > 0) {
    const el = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    hit = el ? el.tagName + '.' + String(el.className).replace(/\s+/g, '.') : null;
    hitInside = !!el && (el === btn || btn.contains(el));
  }
  const cs = btn ? getComputedStyle(btn) : null;
  return {
    tight: tb.hasAttribute('data-tight'),
    sw: tb.scrollWidth,
    cw: tb.clientWidth,
    btnDisplay: cs ? cs.display : null,
    btnPe: cs ? cs.pointerEvents : null,
    btnVis: !!(btn && btn.checkVisibility && btn.checkVisibility()),
    btnRect: r ? [r.left, r.top, r.width, r.height].map((v) => +v.toFixed(1)) : null,
    btnText: btn ? (btn.textContent || '').replace(/\s+/g, ' ').trim() : '',
    hit: hit,
    hitInside: hitInside,
  };
}"""


def _entry_ok(m):
    txt = m.get("btnText") or ""
    return bool(
        m.get("tight")
        and m.get("btnVis")
        and re.search(r"常客\s*15", txt)
        and re.search(r"喜好\s*72/72", txt)
        and m.get("hitInside")
    )


def run_entry_checks(b, fx):
    # a：844×390（compact 矮横屏，P1219 的核心判据）
    ctx, pg = new_page(b, 844, 390)
    boot(pg)
    enter_game(pg)
    set_extreme(pg, fx)
    m844 = pg.evaluate(MEASURE_JUMP_JS)
    pg.screenshot(path=str(EVID / "compact-entry-844x390.png"))
    RUNTIME["extreme_844"] = m844
    ok_a = bool(_entry_ok(m844) and m844.get("btnPe") == "auto")
    check(
        "a_compact_tight_entry_844",
        ok_a,
        "tight=%s display=%s pe=%s vis=%s rect=%s hit=%s inside=%s text=%r"
        % (m844.get("tight"), m844.get("btnDisplay"), m844.get("btnPe"), m844.get("btnVis"),
           m844.get("btnRect"), m844.get("hit"), m844.get("hitInside"), m844.get("btnText")),
    )
    ctx.close()

    # a2：1440×900（MB55′ 读数不退）
    ctx, pg = new_page(b, 1440, 900)
    boot(pg)
    enter_game(pg)
    set_extreme(pg, fx)
    m1440 = pg.evaluate(MEASURE_JUMP_JS)
    RUNTIME["extreme_1440"] = m1440
    check(
        "a2_normal_tight_entry_1440",
        _entry_ok(m1440),
        "tight=%s display=%s pe=%s rect=%s inside=%s text=%r"
        % (m1440.get("tight"), m1440.get("btnDisplay"), m1440.get("btnPe"),
           m1440.get("btnRect"), m1440.get("hitInside"), m1440.get("btnText")),
    )
    ctx.close()

    # f 补：576×432（mb52 a/b 的 compact 读数：别溢出）
    ctx, pg = new_page(b, 576, 432)
    boot(pg)
    enter_game(pg)
    set_extreme(pg, fx)
    m576 = pg.evaluate(MEASURE_JUMP_JS)
    RUNTIME["extreme_576"] = m576
    check(
        "f_no_topbar_overflow",
        bool(m844.get("sw", 10 ** 9) <= m844.get("cw", 0) + 2
             and m576.get("sw", 10 ** 9) <= m576.get("cw", 0) + 2),
        "844 sw=%s/%s · 576 sw=%s/%s"
        % (m844.get("sw"), m844.get("cw"), m576.get("sw"), m576.get("cw")),
    )
    ctx.close()


# --------------- 打烊单「店铺页的…」入口（P1220） ---------------

NOTE_MEASURE_JS = r"""() => {
  const d = document.querySelector('.dayreport');
  const note = document.querySelector('[data-day-note]');
  const btn = document.querySelector('[data-day-note-shop]');
  let r = null, hitInside = false;
  if (btn && !btn.hidden) {
    const rr = btn.getBoundingClientRect();
    r = [rr.left, rr.top, rr.width, rr.height].map((v) => +v.toFixed(1));
    const el = document.elementFromPoint(rr.left + rr.width / 2, rr.top + rr.height / 2);
    hitInside = !!el && (el === btn || btn.contains(el));
  }
  return {
    reportHidden: d ? d.hidden : null,
    noteText: note ? (note.textContent || '') : '',
    btnHidden: btn ? btn.hidden : null,
    btnVis: !!(btn && btn.checkVisibility && btn.checkVisibility()),
    btnText: btn ? (btn.textContent || '').trim() : '',
    btnRect: r,
    hitInside: hitInside,
  };
}"""

ANCHOR_MEASURE_JS = r"""() => {
  const body = document.querySelector('.modal .modalbody');
  const pane = document.querySelector('.pane[data-pane="shop"]');
  const d = document.querySelector('.dayreport');
  const wrap = body ? body.closest('.modal') : null;
  const sec = pane && pane.querySelector('[data-anchor="shop-expand"]');
  const hd = sec && sec.querySelector('.sechd');
  const out = { hasBody: !!body, paneHidden: pane ? pane.hidden : null,
                modalHidden: wrap ? wrap.hidden : null,
                reportHidden: d ? d.hidden : null };
  if (body) {
    const b = body.getBoundingClientRect();
    out.scrollTop = body.scrollTop;
    out.bodyRect = [b.left, b.top, b.width, b.height].map((v) => +v.toFixed(1));
    if (hd) {
      const r = hd.getBoundingClientRect();
      const topBand = b.top + b.height * 0.40;
      out.hdRect = [r.left, r.top, r.width, r.height].map((v) => +v.toFixed(1));
      out.hdText = (hd.textContent || '').trim().slice(0, 48);
      out.inTopBand = r.top >= b.top - 0.5 && r.top <= topBand;
      out.inView = r.bottom <= b.bottom + 0.5 && r.top >= b.top - 0.5;
    }
  }
  return out;
}"""


def _force_note_with_clause(pg, has_clause):
    pg.evaluate(
        """(hasClause) => {
          const s = window.__laoyou.state;
          const rep = s.dayReport;
          if (rep) {
            rep.served = 20;
            rep.lost = hasClause ? 20 : 0;
            rep.lostQueue = hasClause ? 12 : 0;
            rep.lostPrice = 0;
            rep.lostWait = hasClause ? 8 : 0;
            rep.revenue = 200;
            rep.avgSat = 60;
          }
          window.__laoyou.refresh();
          window.__laoyou.refresh();
        }""",
        has_clause,
    )
    pg.wait_for_timeout(300)


def run_note_link(b):
    # b2：日注不含「店铺页的」→ 按钮隐藏
    ctx, pg = new_page(b, 375, 667)
    boot(pg)
    enter_game(pg)
    to_dayreport(pg)
    _force_note_with_clause(pg, False)
    m0 = pg.evaluate(NOTE_MEASURE_JS)
    RUNTIME["note_no_clause"] = m0
    check(
        "b2_note_shop_hidden_without_clause",
        bool("店铺页的" not in (m0.get("noteText") or "") and m0.get("btnHidden") is True),
        "note=%r btnHidden=%s" % ((m0.get("noteText") or "")[:60], m0.get("btnHidden")),
    )

    # b：日注含「店铺页的」→ 按钮可见可点 → 点了关单 + 开店铺页滚到扩店段
    _force_note_with_clause(pg, True)
    m1 = pg.evaluate(NOTE_MEASURE_JS)
    RUNTIME["note_with_clause"] = m1
    pg.screenshot(path=str(EVID / "note-shop-entry-375.png"))
    ok_visible = bool(
        "店铺页的" in (m1.get("noteText") or "")
        and m1.get("btnHidden") is False
        and m1.get("btnVis")
        and m1.get("hitInside")
    )
    pg.evaluate("() => document.querySelector('[data-day-note-shop]')?.click()")
    pg.wait_for_function(
        """() => { const p = document.querySelector('.pane[data-pane="shop"]');
                   const w = p && p.closest('.modal');
                   const d = document.querySelector('.dayreport');
                   return !!p && !p.hidden && !!w && !w.hidden && !!d && d.hidden; }""",
        timeout=15000,
    )
    pg.wait_for_timeout(500)
    a = pg.evaluate(ANCHOR_MEASURE_JS)
    RUNTIME["note_click_anchor"] = a
    pg.screenshot(path=str(EVID / "note-shop-opened-375.png"))
    ok_click = bool(
        a.get("hasBody")
        and a.get("paneHidden") is False
        and a.get("modalHidden") is False
        and a.get("reportHidden") is True
        and a.get("scrollTop", 0) > 0
        and a.get("inTopBand") is True
        and a.get("inView") is True
    )
    check(
        "b_note_shop_entry_375",
        ok_visible and ok_click,
        "visible=%s(btnHidden=%s hitInside=%s note含=%s) · click=%s scrollTop=%s inTopBand=%s inView=%s"
        % (ok_visible, m1.get("btnHidden"), m1.get("hitInside"),
           "店铺页的" in (m1.get("noteText") or ""), ok_click,
           a.get("scrollTop"), a.get("inTopBand"), a.get("inView")),
    )
    ctx.close()


# --------------- 图鉴「常客 N 位」可见（P1222） ---------------

COLLECTION_MEASURE_JS = r"""() => {
  const p = document.querySelector('.pane[data-pane="collection"]');
  const w = p && p.closest('.modal');
  const el = document.querySelector('[data-collection-regs]');
  let rect = null, vis = false, inView = false;
  if (el) {
    const b = el.getBoundingClientRect();
    rect = [b.left, b.top, b.width, b.height].map((v) => +v.toFixed(1));
    vis = !!(el.checkVisibility && el.checkVisibility());
    inView = b.top >= 0 && b.bottom <= innerHeight && b.left >= 0 && b.right <= innerWidth;
  }
  return {
    paneVisible: !!p && !p.hidden && !!w && !w.hidden,
    regsVis: vis,
    regsInView: inView,
    regsText: el ? (el.textContent || '').trim() : '',
    regsRect: rect,
  };
}"""


def run_collection(b, fx):
    ctx, pg = new_page(b, 375, 667)
    boot(pg)
    enter_game(pg)
    set_extreme(pg, fx)
    pg.evaluate("() => document.querySelector('[data-tab=\"collection\"]')?.click()")
    pg.wait_for_timeout(700)
    m = pg.evaluate(COLLECTION_MEASURE_JS)
    RUNTIME["collection_375"] = m
    pg.screenshot(path=str(EVID / "collection-regs-375x667.png"))
    ok = bool(
        m.get("paneVisible")
        and m.get("regsVis")
        and m.get("regsInView")
        and re.search(r"常客\s*15\s*位", m.get("regsText") or "")
    )
    check(
        "d_collection_regs_visible_375",
        ok,
        "pane=%s vis=%s inView=%s text=%r"
        % (m.get("paneVisible"), m.get("regsVis"), m.get("regsInView"), (m.get("regsText") or "")[:70]),
    )
    ctx.close()


# --------------- 源码与夹具的一致性 ---------------

def _e_p1218_ok():
    main_src = MAIN_TS.read_text(encoding="utf-8")
    types_src = TYPES_TS.read_text(encoding="utf-8")
    ok_e = (
        "as (tab: PanelTab" not in main_src
        and 'p.open("shop", "shop-expand")' in main_src
        and "open(tab: PanelTab, anchor?: string): void;" in types_src
    )
    note = ("main无as断言=%s 带锚点调用=%s types带anchor=%s"
            % ("as (tab: PanelTab" not in main_src,
               'p.open("shop", "shop-expand")' in main_src,
               "open(tab: PanelTab, anchor?: string): void;" in types_src))
    return ok_e, note


def _c_p1221_ok():
    try:
        fx = json.loads(FIXTURE.read_text(encoding="utf-8"))
        need_keys = ("shopName", "cash", "reputation", "todayCustomers", "capacity",
                     "likes", "regulars", "roster", "regular")
        miss = [k for k in need_keys if k not in fx]
        reg = fx.get("regular") or {}
        need_reg = ("visits", "satSum", "likeHits", "giftCount", "lastDay", "favTopping")
        miss_reg = [k for k in need_reg if k not in reg]
        probe = MB55_PROBE.read_text(encoding="utf-8")
        reads_fixture = ("extreme-topbar.json" in probe and "load_fixture" in probe
                         and "pg.evaluate(SET_EXTREME_JS, load_fixture())" in probe)
        inline_gone = ("collection.likes = []" not in probe
                       and ("s.cash = %s;" % fx.get("cash")) not in probe)
        ok_c = (not miss and not miss_reg and reads_fixture and inline_gone
                and fx["shopName"] == "五里亭老友粉店"
                and int(fx["likes"]) > 0 and int(fx["regulars"]) > 0 and int(fx["roster"]) > 0)
        note = ("fixture=%s（likes=%s regulars=%s roster=%s）缺键=%s/%s；"
                "mb55_probe 读同一份 JSON=%s；内联字面已删=%s"
                % (FIXTURE.name, fx.get("likes"), fx.get("regulars"), fx.get("roster"),
                   miss, miss_reg, reads_fixture, inline_gone))
        return ok_c, note
    except Exception as exc:  # noqa: BLE001
        return False, "读夹具失败：%s" % exc


def source_checks():
    ok_e, note_e = _e_p1218_ok()
    check("e_p1218_source", ok_e, note_e)
    ok_c, note_c = _c_p1221_ok()
    check("c_p1221_fixture_shared", ok_c, note_c)

    try:
        d = subprocess.run(
            ["git", "diff", "--name-only", "HEAD", "--", "game/src/sim"],
            cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        changed = [x for x in (d.stdout or "").splitlines() if x.strip()]
    except Exception as exc:  # noqa: BLE001
        changed = ["git 失败：%s" % exc]
    check("g_sim_untouched", len(changed) == 0, "sim 改动 %d 个 %s" % (len(changed), changed[:3]))


# --------------- 消融自证 ---------------

def _mut_compact():
    orig = RESP_CSS.read_bytes()
    text = orig.decode("utf-8")
    i = text.find("@media (max-height: 500px) {")
    if i < 0:
        return None
    j = text.find("#topbar[data-tight] .regsjump {", i)
    if j < 0:
        return None
    k = text.find("}", j)
    if k < 0:
        return None
    sec = text[j:k]
    if "display: inline-flex;" not in sec:
        return None
    mut = text[:j] + sec.replace("display: inline-flex;", "display: none !important;", 1) + text[k:]
    return orig, mut


def _mut_notelink():
    orig = HUD_TS.read_bytes()
    text = orig.decode("utf-8")
    needle = 'dayNoteShop.hidden = !text.includes("店铺页的");'
    if needle not in text:
        return None
    return orig, text.replace(needle, "dayNoteShop.hidden = true; // mb59 mutate", 1)


COLLECTION_TS = GAME / "src" / "ui" / "panels" / "collection.ts"


def _mut_regs():
    """把图鉴页那行的 data-collection-regs 改名 ⇒ 选择器找不到 ⇒ d 必红。"""
    orig = COLLECTION_TS.read_bytes()
    text = orig.decode("utf-8")
    needle = "data-collection-regs>常客"
    if needle not in text:
        return None
    return orig, text.replace(needle, "data-collection-regx>常客", 1)


def _mut_ascast():
    """往 main.ts 末尾注一行含禁用字面 as (tab: PanelTab 的注释 ⇒ e 必红。"""
    orig = MAIN_TS.read_bytes()
    text = orig.decode("utf-8")
    return orig, text + '\n// mb59 mutate: as (tab: PanelTab\n'


def _mut_fixture():
    """把夹具 JSON 的 roster 键删掉 ⇒ c 必红。"""
    orig = FIXTURE.read_bytes()
    data = json.loads(orig.decode("utf-8"))
    if "roster" not in data:
        return None
    data.pop("roster")
    return orig, json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def mutate(b, which):
    path, fn = {
        "compact": (RESP_CSS, _mut_compact),
        "notelink": (HUD_TS, _mut_notelink),
        "regs": (COLLECTION_TS, _mut_regs),
        "ascast": (MAIN_TS, _mut_ascast),
        "fixture": (FIXTURE, _mut_fixture),
    }[which]
    pair = fn()
    if pair is None:
        print("!! 找不到消融锚点（源码改过？）：%s" % which, flush=True)
        return 1
    orig, mut = pair
    fx = load_fixture()
    try:
        path.write_bytes(mut.encode("utf-8"))
        time.sleep(1.5)
        if which == "compact":
            ctx, pg = new_page(b, 844, 390)
            boot(pg)
            enter_game(pg)
            set_extreme(pg, fx)
            m = pg.evaluate(MEASURE_JUMP_JS)
            ok = _entry_ok(m)
            line = ("PASS " if ok else "FAIL ") + "a_compact_tight_entry_844 · " + (
                "入口仍可见可点（消融后应红，没红！）" if ok
                else "display=%s vis=%s inside=%s（红，符合预期）" % (m.get("btnDisplay"), m.get("btnVis"), m.get("hitInside"))
            )
            ctx.close()
        elif which == "notelink":
            ctx, pg = new_page(b, 375, 667)
            boot(pg)
            enter_game(pg)
            to_dayreport(pg)
            _force_note_with_clause(pg, True)
            m = pg.evaluate(NOTE_MEASURE_JS)
            ok_vis = bool(m.get("btnHidden") is False and m.get("btnVis") and m.get("hitInside"))
            line = ("PASS " if ok_vis else "FAIL ") + "b_note_shop_entry_375 · " + (
                "入口仍可见（消融后应红，没红！）" if ok_vis
                else "btnHidden=%s vis=%s（红，符合预期）" % (m.get("btnHidden"), m.get("btnVis"))
            )
            ctx.close()
        elif which == "regs":
            ctx, pg = new_page(b, 375, 667)
            boot(pg)
            enter_game(pg)
            set_extreme(pg, fx)
            pg.evaluate("() => document.querySelector('[data-tab=\"collection\"]')?.click()")
            pg.wait_for_timeout(700)
            m = pg.evaluate(COLLECTION_MEASURE_JS)
            ok = bool(m.get("paneVisible") and m.get("regsVis") and m.get("regsInView")
                      and re.search(r"常客\s*15\s*位", m.get("regsText") or ""))
            line = ("PASS " if ok else "FAIL ") + "d_collection_regs_visible_375 · " + (
                "「常客 N 位」仍可见（消融后应红，没红！）" if ok
                else "regsVis=%s text=%r（红，符合预期）" % (m.get("regsVis"), (m.get("regsText") or "")[:40])
            )
            ctx.close()
        elif which == "ascast":
            ok_e, note_e = _e_p1218_ok()
            line = ("PASS " if ok_e else "FAIL ") + "e_p1218_source · " + note_e + (
                "（消融后应红，没红！）" if ok_e else "（红，符合预期）")
        else:  # fixture
            ok_c, note_c = _c_p1221_ok()
            line = ("PASS " if ok_c else "FAIL ") + "c_p1221_fixture_shared · " + note_c + (
                "（消融后应红，没红！）" if ok_c else "（红，符合预期）")
        ok_red = "PASS " not in line
        print(line, flush=True)
        (EVID / ("mutate-red-%s.txt" % which)).write_text(line + "\n", encoding="utf-8")
        print(("消融自证：%s 红样成立" if ok_red else "消融自证：%s 没红 —— 判据没有判别力！") % which, flush=True)
        return 0 if ok_red else 1
    finally:
        path.write_bytes(orig)


def main():
    global URL, EVID
    probe_watchdog.arm("mb59")
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--mutate", choices=["compact", "notelink", "regs", "ascast", "fixture"], default=None)
    ap.add_argument("--evid", default=os.environ.get("MB59_EVID", ""),
                    help="证据目录（默认 game/data/evidence/mb59-2026-12-18；可传目录名或路径）")
    args = ap.parse_args()
    URL = args.url
    EVID = _evid_dir(args.evid.strip()) if args.evid.strip() else DEFAULT_EVID
    EVID.mkdir(parents=True, exist_ok=True)
    print("URL", URL, "mutate=%s" % args.mutate, "evid=%s" % EVID, flush=True)
    is_dev = dev_guard.serves_source(URL, "data-day-note-shop", "/src/ui/hud.ts", 60000)
    print("serves_source(dev)=%s" % is_dev, flush=True)

    with sync_playwright() as p:
        b = p.chromium.launch()
        if args.mutate:
            if not is_dev:
                print("SKIP：服务的是构建产物（preview），消融要在 dev 上跑", flush=True)
                b.close()
                return 0
            rc = mutate(b, args.mutate)
            b.close()
            return rc

        fx = load_fixture()
        check("needs_dev_server", is_dev, "dev_guard.serves_source=%s" % is_dev)
        run_entry_checks(b, fx)
        run_note_link(b)
        run_collection(b, fx)
        source_checks()
        b.close()

    check("h_no_pageerror", len(PAGE_ERRORS) == 0, "pageerror %d 条 %s" % (len(PAGE_ERRORS), PAGE_ERRORS[:3]))

    ok_all = all(r["ok"] for r in ROWS)
    payload = {"url": URL, "dev": is_dev, "ok": ok_all, "rows": ROWS, "runtime": RUNTIME,
               "pageErrors": PAGE_ERRORS}
    (EVID / "mb59-probe.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n%d/%d PASS  %s" % (sum(1 for r in ROWS if r["ok"]), len(ROWS), "" if ok_all else "—— 有红"), flush=True)
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
