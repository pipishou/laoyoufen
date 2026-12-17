# -*- coding: utf-8 -*-
"""批 MB40′（P1105 月报可验算 / P1107 本月至今）· 副窗1 / fork51 的探针。

判据（任务书 §三 定稿版，A1 作废、A3 从 5 格收窄成 3 格）：
  a_cost_rows_order    五格顺序与文案 = 房租 / 工资 / 分店 / 维护 / 回礼（源码表）
  b_no_estimate_calls  界面源码里**不许调** monthlyRentOf / monthlyUpkeepOf / branchMonthlyCost
                       （渲染时重算就是拿今天的段位编一个月底的数 —— 这条把规矩写进机器）
  c_key_has_offbook    账本页缓存键含 offBook / monthRevenue / monthWages（P940 键漏字段）
  d_sim_untouched      `game/src/sim/**` 一个字节没动（本批不加字段、不升 SAVE_VERSION）
  e_tree_assert        建树断言（env > cwd git > SKIP，不写死分支名）
  f_cost_rows_on_screen 屏上真有五格，且一格不差、正文不出现驼峰字段名
  g_calc_line          「营收 − 四项支出 + 回礼 = 利润」这一行能按计算器；差 ¥1 时明说「营收取整」
  h_legacy_dash        老档缺三个可选字段 ⇒ **3 格**「—」、这几格不出现 ¥0
  i_so_far_live        「本月至今」跟着月内累加器走（改 state 再 refresh，屏上数字必须变）
  j_no_pageerror       控制台 0 条 pageerror
  k_discriminative     判别力自证：把 `data-month-calc` 改名 ⇒ g 必须红；还原 ⇒ 绿
  m_seeds_unchanged    四种子逐位不变（69 889 / 81 324 / 85 613 / 83 044）
                       · 缓存过期（sim 指纹变了）时红样带「缓存来自 commit … 请跑 --run-seeds」提示；
                         `--auto-reseed` 可让探针自动重跑（默认关）

用法：
    python -X utf8 tools/gate/mb40_probe.py --url http://localhost:4247/
    python -X utf8 tools/gate/mb40_probe.py --url http://localhost:4247/ --run-seeds   # 现跑替身
    python -X utf8 tools/gate/mb40_probe.py --url http://localhost:4247/ --auto-reseed    # 过期自动重跑
    python -X utf8 tools/gate/mb40_probe.py --only f_cost_rows_on_screen

三条本批当场写下的防假绿（前两条来自 MB38′ 踩过的坑）：
  ① 面板有缓存键（`panels.ts` 的账本 key）：探针自己改 state 之后**必须** `__laoyou.refresh()`
     再读 DOM，不刷新读到的是上一屏。
  ② 判「五格齐不齐」不能只数 `[data-cost]` 的个数 —— `data-cost="branchCost"` 本身就是字段名，
     玩家看得见的是标签。所以既数个数、又比标签文字，还要求正文里没有驼峰字段名。
  ③ 判「算式对得上」不能只认 `¥` 数字：本批最容易假绿的地方是**利润差 1 元时屏上什么都没说**，
     所以 g 项既要比数字、又要读「逐位相符 / 营收取整 ±¥1」这句结语。
"""
import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
EVID = os.path.join(GAME, "data", "evidence", "mb40-2026-12-14")
SEED_CACHE = os.path.join(GAME, "data", "standin-mb40.txt")
LEDGER = os.path.join(GAME, "src", "ui", "panels", "ledger.ts")
PANELS = os.path.join(ROOT, "game", "src", "ui", "panels.ts")
sys.path.insert(0, HERE)

from playwright.sync_api import sync_playwright  # noqa: E402
import probe_watchdog  # noqa: E402
import probe_tree as _T  # noqa: E402
import probe_scope as _S  # noqa: E402  批内判据的适用范围（批 MB45′ 收口起）  建树断言（不写死分支名）

if __name__ == "__main__":
    probe_watchdog.arm("mb40")

checks = {}
detail = {}


def ok(name, cond, note=""):
    checks[name] = bool(cond)
    detail[name] = note
    print("%s %s%s" % ("PASS" if cond else "FAIL", name, ("  · " + note) if note else ""), flush=True)


# 本批起点（`batch/mb40-offbook-history` 从 main a68c8e48 切出）—— 判「sim 没动」的锚
BASE_COMMIT = "a68c8e48"
SEEDS_BASELINE = [69_889, 81_324, 85_613, 83_044]  # 批 MB51'（P1150 拆钱包地板）重立；基线权威值见 ACCEPTANCE 当期
SEED_LINE = re.compile(r"\[替身 (\d)\].*月均营收 ¥([\d,]+)")
SRC_LINE = re.compile(r"#\s*src-sha256 ([0-9a-f]{16})")
COMMIT_LINE = re.compile(r"#\s*commit ([0-9a-f]{7,40})")

# 只读指纹：这几个 sim 文件一个字节都不许动（动了就是改经济）
# 批 MB45′ 收口：清单改成 `probe_scope.sim_files()`（glob 全部 `game/src/sim/**/*.ts`）。

WANT_COST_KEYS = ["rent", "wages", "branchCost", "upkeep", "rivalGift"]
WANT_COST_LABELS = ["−房租", "−工资", "−分店", "−维护", "+回礼"]

# 探针自己塞进存档的月报：五格都记了、算式逐位相符（数值故意不好心算）
SEED_MONTH = {"month": 0, "revenue": 20_000, "customers": 900, "lost": 120, "avgSat": 71,
              "wages": 3_000, "rent": 1_500, "branchCost": 3_000, "rivalGift": 97, "upkeep": 180,
              "profit": 20_000 - 3_000 - 1_500 - 3_000 - 180 + 97,
              "target": 18_000, "grade": "B",
              "branchRevenue": 3_000, "packRevenue": 812.5, "retailRevenue": 431.25,
              "contestPrize": 1_200, "eventCash": 350, "giftReceived": 96.5}
SEED_COST_SUM = 3_000 + 1_500 + 3_000 + 180            # 7 680
SEED_PROFIT = SEED_MONTH["profit"]                     # 12 417

# 「差一元」的那条：营收在 .5 上取整、工资带小数 ⇒ 屏上按计算器差 +1
OFF_MONTH = dict(SEED_MONTH, revenue=20_001, wages=3_000.5,
                 profit=round(20_000.5 - 3_000.5 - 1_500 - 3_000 - 180) + 97)

# 老档：缺 branchCost / rivalGift / upkeep 三个可选字段（rent / wages 必填，永远在）
LEGACY_MONTH = {"month": 1, "revenue": 15_000, "customers": 700, "lost": 90, "avgSat": 69,
                "wages": 2_000, "rent": 1_500, "profit": 2_100, "target": 14_000, "grade": "C"}


def catchup_key():
    """本批改了哪些受保护文件（只读指纹，供证据留档）"""
    out = {}
    for rel in _S.sim_files():
        with io.open(os.path.join(ROOT, rel), "rb") as f:
            out[rel] = hashlib.sha256(f.read()).hexdigest()[:16]
    return out


def src_digest():
    return _S.sim_digest()


# ───────────────────────── 源码面 ─────────────────────────


def code_only(src):
    """去掉注释行（本批注释里会**解释**为什么不许调那几个函数，不能把它算成调用）"""
    keep = []
    for line in src.splitlines():
        t = line.strip()
        if t.startswith("*") or t.startswith("/*") or t.startswith("//"):
            continue
        keep.append(line)
    return "\n".join(keep)


def static_checks():
    src = io.open(LEDGER, encoding="utf-8").read()
    body = code_only(src)

    # a：五格的顺序与文案
    m = re.search(r"MONTH_COST_ROWS[^=]*=\s*\[(.*?)\];", src, re.S)
    table = m.group(1) if m else ""
    keys = re.findall(r'key:\s*"(\w+)"', table)
    labels = re.findall(r'kind:\s*"(cost|gift)"', table)
    ok("a_cost_rows_order", keys == WANT_COST_KEYS and labels == ["cost", "cost", "cost", "cost", "gift"],
       "五格 %s（应 %s）· 类别 %s" % (keys, WANT_COST_KEYS, labels))

    # b：不许在界面里重算「月底要扣多少」
    hits = [fn for fn in ("monthlyRentOf", "monthlyUpkeepOf", "branchMonthlyCost")
            if re.search(fn + r"\s*\(", body)]
    ok("b_no_estimate_calls", not hits,
       "调用形态命中 %s%s" % (hits or "无", "" if not hits else " ⇒ 界面在预估月结，等于写谎话"))

    # c：缓存键（P940）
    key_src = io.open(PANELS, encoding="utf-8").read()
    seg = key_src[key_src.find("html = ledgerHtml(s)") - 2500:]
    seg = seg[:seg.find("html = ledgerHtml(s)")]
    need = [w for w in ("offBook", "monthRevenue", "monthWages") if w not in seg]
    ok("c_key_has_offbook", not need,
       "账本页 key 里缺 %s%s" % (need or "无", "" if not need else " ⇒ 月中翻账本永远停在打开那一刻"))
    return keys


def sim_untouched():
    """自基线（env LAOYOU_SIM_BASELINE → 本地 main → origin/main）以来 sim 有没有被越界动过。

    批 MB61′（同 P1233）：不再拿本批当初的 BASE_COMMIT 比 —— 合并后 main 往前走，
    那个提交已经老得必然对不上，在任何工作分支上都会假红；改按基线 ref 判。
    """
    base, base_src = _S.sim_baseline_ref()
    if base is None:
        ok("d_sim_untouched", True, "SKIP：" + base_src)
        return
    p = subprocess.run(["git", "diff", "--name-only", base, "--", "game/src/sim"],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    changed = [ln.strip() for ln in (p.stdout or "").splitlines() if ln.strip()]
    # 批 MB63′（P1254）：白名单改读登记表 tools/gate/allow-sim.json，和 mb52/53/54 同一把尺。
    other, allow = _S.sim_outside_allowed(changed)
    ok("d_sim_untouched", not other,
       "对 %s（基线来源：%s）比 game/src/sim/：改了 %d 个（登记表允许 %d 个：%s），越界 %d 个%s" % (
           base, base_src, len(changed), len(allow), allow[:3], len(other),
           "" if not other else "：" + ", ".join(other)))


# ───────────────────────── 四种子 ─────────────────────────


def standin_numbers():
    if not os.path.exists(SEED_CACHE):
        return None, "缺缓存 %s（跑一次 --run-seeds）" % os.path.relpath(SEED_CACHE, ROOT)
    nums, digest, commit = [], "", ""
    with io.open(SEED_CACHE, encoding="utf-8") as f:
        for line in f:
            mm = SEED_LINE.search(line)
            if mm:
                nums.append(int(mm.group(2).replace(",", "")))
            dd = SRC_LINE.search(line)
            if dd:
                digest = dd.group(1)
            cc = COMMIT_LINE.search(line)
            if cc:
                commit = cc.group(1)
    return (nums, digest, commit), ""


def run_standin():
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    p = subprocess.run(["npx", "vitest", "run", "--config", "vitest.probe.config.ts", "-t", "替身"],
                       cwd=GAME, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", shell=True, env=env)
    text = (p.stdout or "") + "\n" + (p.stderr or "")
    keep = [ln for ln in text.splitlines() if SEED_LINE.search(ln)]
    os.makedirs(os.path.dirname(SEED_CACHE), exist_ok=True)
    with io.open(SEED_CACHE, "w", encoding="utf-8", newline="\n") as f:
        f.write("# 批 MB40′ 替身读数（36 个月 × 4 种子）\n")
        f.write("# 基线 69889/81324/85613/83044；本批不动经济 ⇒ 必须逐位相同\n")
        try:
            hd = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                                capture_output=True, text=True, encoding="utf-8").stdout.strip()
        except Exception:  # noqa: BLE001
            hd = ""
        f.write("# commit %s\n" % (hd or "?"))
        f.write("# src-sha256 %s\n" % src_digest())
        for ln in keep:
            f.write(ln.strip() + "\n")
    return keep


def seeds_check(run_now, auto_reseed=False):
    if not run_now:
        parsed0, _err0 = standin_numbers()
        if parsed0 and parsed0[1] and parsed0[1] != src_digest() and auto_reseed:
            print("[mb40] 缓存指纹过期（%s ≠ %s）→ --auto-reseed 自动重跑替身"
                  % (parsed0[1], src_digest()), flush=True)
            run_now = True
    if run_now:
        keep = run_standin()
        print("替身跑了 %d 行读数" % len(keep), flush=True)
    parsed, err = standin_numbers()
    nums, digest, cache_commit = parsed if parsed else ([], "", "")
    if not nums:
        ok("m_seeds_unchanged", False, err or "缓存里没解析到四个数")
        return
    now_digest = src_digest()
    fresh = digest == now_digest
    stale_note = ""
    if not fresh:
        try:
            now_commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                                        capture_output=True, text=True, encoding="utf-8").stdout.strip()
        except Exception:  # noqa: BLE001
            now_commit = "?"
        stale_note = ("缓存过期：缓存来自 commit %s（sim 指纹 %s），现在 commit %s / sim 指纹 %s "
                      "—— 请跑 `--run-seeds` 重跑（约 250s），或加 `--auto-reseed` 让探针自动重跑"
                      % (cache_commit or "未记", digest or "未记", now_commit or "?", now_digest))
    ok("m_seeds_unchanged", nums == SEEDS_BASELINE and fresh,
       "四种子 %s vs 基线 %s%s" % (nums, SEEDS_BASELINE,
                                  "" if fresh else "；" + stale_note))


# ───────────────────────── 浏览器 ─────────────────────────


def boot(pg, url):
    pg.goto(url, wait_until="load")
    # 批 MB50' 起：新档首屏要等玩家第一次点按才拉 Phaser（canvas 随之出现）；探针模拟这次交互信号。
    pg.evaluate("window.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))")
    pg.wait_for_selector("#game canvas", timeout=25000)
    pg.wait_for_timeout(1200)


def open_shop(pg):
    """开张：选第一个铺面 → 点「开张营业」；已经开过张就直接走。"""
    if pg.locator("button[data-open]").count():
        stalls = pg.locator("[data-site]")
        if stalls.count():
            stalls.first.click()
            pg.wait_for_timeout(200)
        btn = pg.locator("button[data-open]")
        if btn.count() and btn.first.is_enabled():
            btn.first.click()
        pg.wait_for_timeout(800)


def open_tab(pg, name):
    for sel in ('[data-tab2="%s"]' % name, '[data-tab="%s"]' % name):
        if pg.locator(sel).count():
            pg.evaluate("(s) => { const el = document.querySelector(s); if (el) el.click(); }", sel)
            pg.wait_for_timeout(700)
            return True
    return False


def reopen_ledger(pg):
    """`window.__laoyou.refresh()` 只重画 HUD，**不重画面板正文**（面板靠 `open()` 与缓存键重画）。
    所以探针改完 state 必须「切走再切回」，否则读到的是上一屏 —— MB38′ 的第一版就是这么假绿的。"""
    open_tab(pg, "shop")
    pg.wait_for_timeout(250)
    return open_tab(pg, "ledger")


def seed_month(pg, month, tag):
    """往存档里塞一条月报（用 tag 打标避免重复塞），塞完 refresh 让面板重画。"""
    return pg.evaluate(
        """([m, tag]) => {
             const s = window.__laoyou && window.__laoyou.state;
             if (!s) return { err: '没有 window.__laoyou.state' };
             if (!s['__mb40_' + tag]) { s.months.push(m); s['__mb40_' + tag] = true; }
             if (window.__laoyou.refresh) window.__laoyou.refresh();
             return { n: s.months.length };
           }""", [month, tag])


def read_rows(pg):
    """读第一张月报（slice(-8).reverse() ⇒ DOM 里第一条就是最新塞进去的）"""
    return pg.evaluate(
        """() => {
             const num = (t) => { const m = /¥\\s*(-?[\\d,]+)/.exec(t || ''); return m ? Number(m[1].replace(/,/g, '')) : null; };
             const cost = document.querySelector('[data-month-cost]');
             const calc = document.querySelector('[data-month-calc]');
             const cells = cost ? [...cost.querySelectorAll('[data-cost]')] : [];
             const label = (c) => (c.textContent || '').replace(/¥\\s*-?[\\d,]+/, '').trim();
             return {
               hasCost: !!cost, hasCalc: !!calc,
               keys: cells.map((c) => c.getAttribute('data-cost')),
               labels: cells.map(label),
               values: cells.map((c) => num(c.textContent)),
               costText: cost ? (cost.textContent || '').trim() : '',
               calcText: calc ? (calc.textContent || '').trim() : '',
               dashCells: cells.filter((c) => (c.textContent || '').indexOf('—') >= 0)
                               .map((c) => c.getAttribute('data-cost')),
               hasZeroInDash: cells.some((c) => (c.textContent || '').indexOf('¥0') >= 0
                                                && (c.textContent || '').indexOf('—') >= 0),
               dirty: /NaN|undefined|null/.test((cost ? cost.textContent : '') + (calc ? calc.textContent : '')),
             };
           }""")


def read_sofar(pg):
    return pg.evaluate(
        """() => {
             const num = (t) => { const m = /¥\\s*(-?[\\d,]+)/.exec(t || ''); return m ? Number(m[1].replace(/,/g, '')) : null; };
             const box = document.querySelector('[data-month-sofar]');
             const cells = box ? [...box.querySelectorAll('[data-sofar]')] : [];
             const s = window.__laoyou && window.__laoyou.state;
             return {
               hasBox: !!box,
               keys: cells.map((c) => c.getAttribute('data-sofar')),
               values: cells.map((c) => num(c.textContent)),
               text: box ? (box.textContent || '').trim() : '',
               note: box && box.querySelector('[data-sofar-note]')
                     ? (box.querySelector('[data-sofar-note]').textContent || '').trim() : '',
               stateMonthRevenue: s ? s.monthRevenue : null,
             };
           }""")


def bump_month_revenue(pg, delta):
    """月中卖出一碗：只动月内累加器，然后 refresh —— 屏上数字必须跟着走（否则就是键漏字段）"""
    return pg.evaluate(
        """(d) => {
             const s = window.__laoyou && window.__laoyou.state;
             if (!s) return { err: '没有 state' };
             s.monthRevenue = (s.monthRevenue || 0) + d;
             s.offBook = Object.assign({ branchRevenue: 0, branchNet: 0, pack: 0, retail: 0,
                                         contest: 0, event: 0, gift: 0 }, s.offBook || {},
                                       { retail: ((s.offBook && s.offBook.retail) || 0) + d });
             if (window.__laoyou.refresh) window.__laoyou.refresh();
             return { monthRevenue: s.monthRevenue };
           }""", delta)


def runtime_checks(p, url):
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1440, "height": 900})
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    boot(pg, url)
    open_shop(pg)

    # e：建树断言（要 page，不要 Playwright 对象）
    try:
        v, why = _T.check_tree(pg)
        ok("e_tree_assert", v, why)
    except Exception as e:  # noqa: BLE001
        ok("e_tree_assert", False, "建树断言自己出错：%r" % (e,))

    # f：五格齐、标签是人话
    seed_month(pg, SEED_MONTH, "full")
    reopen_ledger(pg)
    got = read_rows(pg)
    camel = bool(re.search(r"[a-z][A-Z]", got.get("costText") or ""))
    f_ok = (bool(got.get("hasCost")) and got.get("keys") == WANT_COST_KEYS
            and got.get("labels") == WANT_COST_LABELS and not camel and not got.get("dirty"))
    ok("f_cost_rows_on_screen", f_ok,
       "网格 %s · 标签 %s · 正文含驼峰=%s · 脏字=%s · 屏上「%s」"
       % (got.get("keys"), got.get("labels"), "是" if camel else "否",
          "有" if got.get("dirty") else "无", (got.get("costText") or "")[:100]))

    # g：算式这一行 — 先看逐位相符那条，再看差一元那条
    calc_ok = (got.get("hasCalc") and "结余（未扣料钱）" in (got.get("calcText") or "")
               and "逐位相符" in (got.get("calcText") or ""))
    seed_month(pg, OFF_MONTH, "off")
    reopen_ledger(pg)
    off = read_rows(pg)
    off_text = off.get("calcText") or ""
    off_ok = ("营收取整" in off_text) and ("+¥1" in off_text or "−¥1" in off_text)
    ok("g_calc_line", calc_ok and off_ok,
       "相符那条「%s」· 差一元那条「%s」（要求含「营收取整 ±¥1」）"
       % ((got.get("calcText") or "")[:90], off_text[:90]))

    # h：老档 ⇒ 3 格「—」、不是 5 格、也不是 ¥0
    seed_month(pg, LEGACY_MONTH, "legacy")
    reopen_ledger(pg)
    leg = read_rows(pg)
    h_ok = (leg.get("dashCells") == ["branchCost", "upkeep", "rivalGift"]
            and not leg.get("hasZeroInDash")
            and "老档没记" in (leg.get("calcText") or ""))
    ok("h_legacy_dash", h_ok,
       "「—」格 %s（应 branchCost/upkeep/rivalGift）· 同格出现 ¥0=%s · 结语「%s」"
       % (leg.get("dashCells"), "是" if leg.get("hasZeroInDash") else "否",
          (leg.get("calcText") or "")[-40:]))

    # i：本月至今跟着累加器走
    before = read_sofar(pg)
    bump_month_revenue(pg, 137)
    reopen_ledger(pg)
    after = read_sofar(pg)
    def mv(rows, key):
        try:
            return rows["values"][rows["keys"].index(key)]
        except (KeyError, ValueError):
            return None
    live_ok = (before.get("hasBox") and after.get("hasBox")
               and mv(after, "monthRevenue") == round(after.get("stateMonthRevenue") or 0)
               and (mv(after, "monthRevenue") or 0) > (mv(before, "monthRevenue") or 0)
               and mv(after, "retail") == (mv(before, "retail") or 0) + 137)
    ok("i_so_far_live", live_ok,
       "六格 %s · 营收 %s→%s（state %s）· 零售 %s→%s · 结语「%s」"
       % (before.get("keys"), mv(before, "monthRevenue"), mv(after, "monthRevenue"),
          after.get("stateMonthRevenue"), mv(before, "retail"), mv(after, "retail"),
          (after.get("note") or "")[:40]))

    ok("j_no_pageerror", not errs, "pageerror %d 条%s" % (len(errs), "" if not errs else "：" + errs[0][:120]))

    # 证据留档
    os.makedirs(EVID, exist_ok=True)
    pg.screenshot(path=os.path.join(EVID, "w1-ledger-costs.png"), full_page=False)
    with io.open(os.path.join(EVID, "w1-readings.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps({"cost": got, "off": off, "legacy": leg, "sofarBefore": before,
                            "sofarAfter": after, "pageerrors": errs, "sim": catchup_key()},
                           ensure_ascii=False, indent=2))
    b.close()


# ───────────────────────── 判别力自证 ─────────────────────────


def mutate_proof(p, url):
    """把 `data-month-calc` 改名（g 项的定位器失效）⇒ g 必须红；还原 ⇒ 绿。"""
    src = io.open(LEDGER, encoding="utf-8").read()
    broken = src.replace("data-month-calc", "data-month-calcX")
    try:
        io.open(LEDGER, "w", encoding="utf-8", newline="").write(broken)
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 1440, "height": 900})
        pg = ctx.new_page()
        boot(pg, url)
        open_shop(pg)
        seed_month(pg, SEED_MONTH, "mut")
        open_tab(pg, "ledger")
        got = read_rows(pg)
        red = not got.get("hasCalc")
        b.close()
    finally:
        io.open(LEDGER, "w", encoding="utf-8", newline="").write(src)

    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1440, "height": 900})
    pg = ctx.new_page()
    boot(pg, url)
    open_shop(pg)
    seed_month(pg, SEED_MONTH, "mut")
    open_tab(pg, "ledger")
    got = read_rows(pg)
    green = bool(got.get("hasCalc")) and "逐位相符" in (got.get("calcText") or "")
    b.close()
    ok("k_discriminative", red and green,
       "改名后 g 的定位器命中=%s（要求 False）· 还原后命中=%s 且结语在=%s"
       % (not red, bool(got.get("hasCalc")), green))
    return {"flipped": bool(red and green)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4247/")
    ap.add_argument("--only", default="")
    ap.add_argument("--run-seeds", action="store_true")
    ap.add_argument("--auto-reseed", action="store_true",
                    help="缓存 sim 指纹过期时自动重跑替身（默认关：只打印过期提示）")
    ap.add_argument("--mutate", action="store_true", help="只跑判别力自证")
    args = ap.parse_args()

    if not args.mutate:
        static_checks()
        sim_untouched()
        seeds_check(args.run_seeds, args.auto_reseed)

    with sync_playwright() as p:
        if args.mutate:
            mutate_proof(p, args.url)
        else:
            runtime_checks(p, args.url)

    os.makedirs(EVID, exist_ok=True)
    with io.open(os.path.join(EVID, "probe.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps({"checks": checks, "detail": detail}, ensure_ascii=False, indent=2))
    total = len(checks)
    passed = sum(1 for v in checks.values() if v)
    print("\n%d 项 %d 过 %d 红" % (total, passed, total - passed), flush=True)
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
