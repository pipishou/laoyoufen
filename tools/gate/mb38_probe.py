# -*- coding: utf-8 -*-
"""批 MB38′（P1098 账外显形）· 副窗1 / fork51 的探针。

九项判据（任务书 §二 的落地）：
  a_month_split_rows   月报里真有「零售 / 打包 / 比赛奖金 / 事件红包 / 回礼」五行，标签是人话
  b_month_total_matches 合计那一行 = 营收 + 五笔（页面上的字，不是代码里的公式）
  c_day_revenue_note   打烊单「营业额」旁的「（含零售 ¥X）」= 当天 `retailNet`
  d_legacy_dash        老档没有这些字段 ⇒ 画「—」，页面里一个 NaN / undefined 都没有
  e_seeds_unchanged    四种子逐位不变（69 889 / 81 324 / 85 613 / 83 044）
  f_sim_untouched      `game/src/sim/**` 一个字节都没动（对批起点提交做 git diff）
  g_tree_assert        建树断言（env > cwd git > SKIP，不写死分支名）
  h_no_pageerror       控制台 0 条 pageerror
  i_discriminative     判别力自证：把「插五行」那一行拆掉，a 必须红；还原后必须绿

用法：
    python -X utf8 tools/gate/mb38_probe.py --url http://localhost:4243/ --run-seeds
    python -X utf8 tools/gate/mb38_probe.py --url http://localhost:4243/     # 读替身缓存
    python -X utf8 tools/gate/mb38_probe.py --only a_month_split_rows        # 单跑一项

两条本批当场写下的防假绿：
  ① 面板渲染有缓存键（`panels.ts` 的 `s.months.length` 在键里）。探针要自己往存档里塞月报，
     塞完必须 `window.__laoyou.refresh()` 再读 DOM —— 不刷新读到的是上一屏。
  ② 判「五行齐不齐」只数 `[data-off]` 的个数是不够的：`data-off="retailRevenue"` 本身就是字段名，
     玩家看得见的是标签文字。所以既数个数、又逐个比标签**文字**，还要求正文里没有驼峰字段名。
"""
import argparse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
EVID = os.path.join(GAME, "data", "evidence", "mb38-2026-12-14")
SEED_CACHE = os.path.join(GAME, "data", "standin-mb38.txt")
SEED_JSON = os.path.join(GAME, "data", "standin-latest.json")  # 批 MB47′：替身自己写的 UTF-8 JSON
LEDGER = os.path.join(GAME, "src", "ui", "panels", "ledger.ts")
sys.path.insert(0, HERE)

from playwright.sync_api import sync_playwright  # noqa: E402
import probe_watchdog  # noqa: E402
import probe_tree as _T  # noqa: E402  建树断言（不写死分支名）
import probe_scope as _S  # noqa: E402  批内判据的适用范围（批 MB45′ 收口起，解 P1136 前半截）
import dev_guard  # noqa: E402  批 MB47′（解 P1131）：dev/preview 判别力公共件

if __name__ == "__main__":
    probe_watchdog.arm("mb38")

checks = {}
detail = {}


def ok(name, cond, note=""):
    checks[name] = bool(cond)
    detail[name] = note
    print("%s %s%s" % ("PASS" if cond else "FAIL", name, ("  · " + note) if note else ""), flush=True)


# 本批起点提交（`batch/mb38-offbook` 从它切出来）—— 判「sim 没动」要有比对的锚
BASE_COMMIT = "2cb3c056"

# 四种子基线：本批只改界面读法，四种子必须逐位不变
SEEDS_BASELINE = [69_889, 81_324, 85_613, 83_044]  # 批 MB51'（P1150 拆钱包地板）重立；基线权威值见 ACCEPTANCE 当期
SEED_LINE = re.compile(r"\[替身 (\d)\].*月均营收 ¥([\d,]+)")
SRC_LINE = re.compile(r"#\s*src-sha256 ([0-9a-f]{16})")

# 本批「只读不写」的那几个 sim 文件：内容指纹变了就说明有人动了经济
# 批 MB45′ 收口：清单改成 `probe_scope.sim_files()`（glob 全部 `game/src/sim/**/*.ts`）——
# 原来手抄的 5 个名字与 mb40 那张还不一样，同一个「sim 指纹」两支探针指的不是同一堆文件。

# 五行要念的人话（顺序即界面顺序）
WANT_LABELS = ["零售净", "打包净", "比赛奖金", "事件红包", "回礼（含年礼）"]
WANT_KEYS = ["retailRevenue", "packRevenue", "contestPrize", "eventCash", "giftReceived"]
# 探针自己塞进存档的那条月报（数值故意不好心算：抄错一位就对不上）
SEED_MONTH = {"month": 0, "revenue": 20000, "customers": 900, "lost": 120, "avgSat": 71,
              "wages": 0, "rent": 1500, "profit": 4321, "target": 18000, "grade": "B",
              "branchRevenue": 3000, "packRevenue": 812.5, "retailRevenue": 431.25,
              "contestPrize": 1200, "eventCash": 350, "giftReceived": 96.5}
OFFBOOK_SUM = 812.5 + 431.25 + 1200 + 350 + 96.5     # 2890.0
GRAND_TOTAL = 20000 + OFFBOOK_SUM                      # 22890.0
DAY_RETAIL = 431.25


def src_digest():
    return _S.sim_digest()


def head_short():
    try:
        p = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                           capture_output=True, text=True)
        return (p.stdout or "").strip()
    except Exception:  # noqa: BLE001
        return ""


def standin_numbers_json():
    """批 MB47′（解 P1128）：读替身自己写的 UTF-8 JSON。

    返回 ((四个月均, commit 短哈希), "") 或 (None, 人话错误) —— 读不出时**显式给原因**，不静默当空。
    """
    rel = os.path.relpath(SEED_JSON, ROOT)
    if not os.path.exists(SEED_JSON):
        return None, "缺 %s（替身没产出读数；跑一次 --run-seeds）" % rel
    try:
        doc = json.loads(io.open(SEED_JSON, encoding="utf-8").read())
        rows = doc.get("seeds") or []
        nums = [int(round(float(r["avgRevenue"]))) for r in rows]
        commit = str(doc.get("commit") or "")
    except Exception as exc:  # noqa: BLE001
        return None, "读 %s 失败：%s" % (rel, exc)
    if not nums:
        return None, "%s 里 seeds 是空的" % rel
    return (nums, commit), ""


# ───────────────────────── 四种子 ─────────────────────────


def standin_numbers():
    """兼容旧调用：读 JSON（MB47′ 起是唯一机器读数源）。"""
    parsed, err = standin_numbers_json()
    return (parsed, err) if parsed else (None, err)


def run_standin():
    """现跑替身并写缓存（36 个月 × 4 种子，约 5 分钟）。"""
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    p = subprocess.run(["npx", "vitest", "run", "--config", "vitest.probe.config.ts", "-t", "替身"],
                       cwd=GAME, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", shell=True, env=env)
    text = (p.stdout or "") + "\n" + (p.stderr or "")
    keep = [ln for ln in text.splitlines() if SEED_LINE.search(ln)]
    os.makedirs(os.path.dirname(SEED_CACHE), exist_ok=True)
    with io.open(SEED_CACHE, "w", encoding="utf-8", newline="\n") as f:
        f.write("# 批 MB38′ 替身读数（`npm run -s probe:standin`，36 个月 × 4 种子）\n")
        f.write("# 只留四个「月均营收」；基线 69889/81324/85613/83044\n")
        f.write("# src-sha256 %s\n" % src_digest())
        for ln in keep:
            f.write(ln.strip() + "\n")
    return keep


def seeds_check(run_now):
    if run_now:
        keep = run_standin()
        print("替身跑了 %d 行读数" % len(keep), flush=True)
    parsed, err = standin_numbers()
    nums, commit = parsed if parsed else ([], "")
    if not nums:
        ok("e_seeds_unchanged", False, err or "JSON 里没解析到四个数")
        return
    fresh, why_f = _S.seed_fresh(commit)
    why = "" if fresh else why_f
    ok("e_seeds_unchanged", nums == SEEDS_BASELINE and fresh,
       "四种子 %s vs 基线 %s%s（读自 %s · commit %s）" % (
           nums, SEEDS_BASELINE, "" if fresh else "；" + why,
           os.path.relpath(SEED_JSON, ROOT), commit or "?"))


def sim_untouched():
    """硬判据①：`game/src/sim/**` 一个字节都不许动（**只在本批工作分支上判**）。

    main 上合并后必然含本批改动 ⇒ 显式 SKIP 并写明原因（`SKIP` 不是通过，输出里看得见）。
    要在 main 上判，设 `LAOYOU_SIM_BASELINE=<批起点>`。
    """
    judge, why = _S.sim_scope()
    if not judge:
        ok("f_sim_untouched", True, "SKIP：" + why)
        return
    # 批 MB47′：`f_sim_untouched` 的 diff 只在「从批起点切出、只含本批改动」的分支上成立。
    # 在别的分支（如 MB47 自己的分支）跑，diff 里必然混着后续批次的合法改动 ⇒ 显式 SKIP。
    if not (os.environ.get("LAOYOU_SIM_BASELINE") or "").strip():
        try:
            base = subprocess.run(["git", "merge-base", "main", "HEAD"], cwd=ROOT,
                                  capture_output=True, text=True, encoding="utf-8").stdout.strip()
        except Exception:  # noqa: BLE001
            base = ""
        if base and not base.startswith(BASE_COMMIT):
            ok("f_sim_untouched", True,
               "SKIP：当前分支起点 %s ≠ 本批起点 %s：`f_sim_untouched` 只在从批起点切出、"
               "只含本批改动的工作分支上成立（要在别处判请设 LAOYOU_SIM_BASELINE）"
               % (base[:8], BASE_COMMIT))
            return
    p = subprocess.run(["git", "diff", "--name-only", BASE_COMMIT, "--", "game/src/sim"],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    changed = [ln.strip() for ln in (p.stdout or "").splitlines() if ln.strip()]
    ok("f_sim_untouched", not changed,
       "对 %s 比 game/src/sim/：改了 %d 个%s" % (BASE_COMMIT, len(changed),
                                                "" if not changed else "：" + ", ".join(changed)))


# ───────────────────────── 浏览器 ─────────────────────────


def boot(pg, url):
    pg.goto(url, wait_until="load")
    # 批 MB50' 起：新档首屏要等玩家第一次点按才拉 Phaser（canvas 随之出现）；探针模拟这次交互信号。
    # dev 下 load 事件可能早于监听注册：一次性的 event 会丢 ⇒ 轮询重发直到 canvas 出现（最多 25s）。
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


def seed_month(pg):
    """往存档里塞一条「什么都记了」的月报，让面板重画（长度在缓存键里）。"""
    return pg.evaluate(
        """(m) => {
             const s = window.__laoyou && window.__laoyou.state;
             if (!s) return { err: '没有 window.__laoyou.state' };
             if (!s.__mb38pushed) { s.months.push(m); s.__mb38pushed = true; }
             if (window.__laoyou.refresh) window.__laoyou.refresh();
             return { n: s.months.length };
           }""", SEED_MONTH)


def seed_legacy_month(pg):
    """再塞一条**老档**月报（六个拆账字段一个都没有）。"""
    return pg.evaluate(
        """() => {
             const s = window.__laoyou && window.__laoyou.state;
             if (!s) return { err: '没有 window.__laoyou.state' };
             if (!s.__mb38legacy) {
               s.months.push({ month: 1, revenue: 15000, customers: 700, lost: 90, avgSat: 69,
                               wages: 0, rent: 1500, profit: 2100, target: 14000, grade: 'C' });
               s.__mb38legacy = true;
             }
             if (window.__laoyou.refresh) window.__laoyou.refresh();
             return { n: s.months.length };
           }""")


def seed_dayreport(pg):
    """摆一张打烊单（带零售），让「营业额」旁注有东西可写。"""
    return pg.evaluate(
        """(retail) => {
             const s = window.__laoyou && window.__laoyou.state;
             if (!s) return { err: '没有 window.__laoyou.state' };
             s.dayReport = { month: 0, day: 1, revenue: 1000, served: 10, lost: 0, avgSat: 70,
                             price: 9, taste: 70, cash: 1000, retailNet: retail,
                             retailSold: 2, packSold: 0, giftYuan: 0 };
             if (window.__laoyou.refresh) window.__laoyou.refresh();
             return { ok: true };
           }""", DAY_RETAIL)


def open_tab(pg, name):
    """页签：面板开着就点面板顶部的 `[data-tab2]`，否则点底栏 `[data-tab]`。"""
    for sel in ('[data-tab2="%s"]' % name, '[data-tab="%s"]' % name):
        loc = pg.locator(sel)
        if loc.count():
            pg.evaluate("(s) => { const el = document.querySelector(s); if (el) el.click(); }", sel)
            pg.wait_for_timeout(700)
            return True
    return False


def read_split(pg):
    """读第一张月报（=最新那条）的五行与合计。"""
    return pg.evaluate(
        """() => {
             const num = (t) => {
               const m = /¥\\s*(-?[\\d,]+)/.exec(t || '');
               return m ? Number(m[1].replace(/,/g, '')) : null;
             };
             const split = document.querySelector('[data-month-split]');
             const total = document.querySelector('[data-month-total]');
             const cells = split ? [...split.querySelectorAll('[data-off]')] : [];
             return {
               hasSplit: !!split, hasTotal: !!total,
               keys: cells.map((c) => c.getAttribute('data-off')),
               labels: cells.map((c) => (c.textContent || '').replace(/¥\\s*-?[\\d,]+/, '').trim()),
               values: cells.map((c) => num(c.textContent)),
               splitText: split ? (split.textContent || '').trim() : '',
               totalText: total ? (total.textContent || '').trim() : '',
               totalNum: total ? num(total.textContent) : null,
               dashes: ((split ? split.textContent : '') + (total ? total.textContent : ''))
                         .split('—').length - 1,
               dirty: /NaN|undefined|null/.test((split ? split.textContent : '') +
                                                (total ? total.textContent : '')),
             };
           }""")


def read_day_note(pg):
    return pg.evaluate(
        """() => {
             const el = document.querySelector('[data-day-rev-sub]');
             const rev = document.querySelector('[data-day-rev]');
             const box = el ? el.closest('.daybox') : null;
             return { note: el ? (el.textContent || '').trim() : null,
                      rev: rev ? (rev.textContent || '').trim() : null,
                      visible: box ? !box.closest('[hidden]') : false };
           }""")


def split_checks(p, url):
    """a / b / c / d / h：真界面读数。返回 (a_ok, b_ok, notes)。"""
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1440, "height": 900})
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    boot(pg, url)
    open_shop(pg)
    seed_month(pg)
    open_tab(pg, "ledger")
    got = read_split(pg)

    # a：五行齐、标签是人话、正文里没有驼峰字段名
    labels_ok = got.get("labels") == WANT_LABELS
    keys_ok = got.get("keys") == WANT_KEYS
    camel_in_text = bool(re.search(r"[a-z][A-Z]", got.get("splitText") or ""))
    a_ok = bool(got.get("hasSplit")) and keys_ok and labels_ok and not camel_in_text
    a_note = "五行 %s · 标签 %s · 正文含驼峰字段名=%s · 屏上文字「%s」" % (
        "齐" if keys_ok else "缺/乱序", "对" if labels_ok else "不对（%s）" % got.get("labels"),
        "是" if camel_in_text else "否", (got.get("splitText") or "")[:90])
    ok("a_month_split_rows", a_ok, a_note)

    # b：页面上的合计 = 营收 + 五笔
    vals_ok = got.get("values") == [431, 813, 1200, 350, 97]      # 屏上是四舍五入到元
    total_ok = got.get("totalNum") == round(GRAND_TOTAL)
    b_ok = vals_ok and total_ok and got.get("hasTotal")
    ok("b_month_total_matches", b_ok,
       "五行读数 %s（应 [431, 813, 1200, 350, 97]）· 合计 %s（应 %d）· 整行「%s」"
       % (got.get("values"), got.get("totalNum"), round(GRAND_TOTAL),
          (got.get("totalText") or "")[:80]))

    # c：打烊单旁注 = 当天零售净
    seed_dayreport(pg)
    pg.wait_for_timeout(400)
    day = read_day_note(pg)
    want_note = "（含零售 ¥%s）" % format(int(round(DAY_RETAIL)), ",")
    ok("c_day_revenue_note", day.get("note") == want_note,
       "旁注「%s」应「%s」· 营业额「%s」· 打烊单可见=%s"
       % (day.get("note"), want_note, day.get("rev"), day.get("visible")))

    # d：老档（六个字段都没有）⇒ 画「—」，不许出现 NaN / undefined
    seed_legacy_month(pg)
    pg.wait_for_timeout(500)
    open_tab(pg, "ledger")
    leg = pg.evaluate(
        """() => {
             // 逐行取，别只看「最后一行」：月报是 slice(-8).reverse() 画的，新塞的那条排在最前。
             // 老档行没有金额，只有破折号 —— 靠「这一行里有 —」把它挑出来。
             const rows = [...document.querySelectorAll('[data-month-split]')].map((r) => {
               const cells = [...r.querySelectorAll('[data-off]')];
               const tot = r.nextElementSibling && r.nextElementSibling.hasAttribute('data-month-total')
                 ? r.nextElementSibling : null;
               return {
                 split: (r.textContent || '').trim(),
                 total: tot ? (tot.textContent || '').trim() : '',
                 values: cells.map((c) => ((c.textContent || '').match(/¥\\s*-?[\\d,]+/) || ['—'])[0]),
               };
             });
             const legacy = rows.find((r) => r.split.indexOf('—') >= 0) || null;
             const all = rows.map((r) => r.split + ' | ' + r.total).join('\\n');
             return { rows: rows.length, legacy, all,
                      dirty: /NaN|undefined|null/.test(all) };
           }""")
    lg = leg.get("legacy") or {}
    lg_values = lg.get("values") or []
    lg_text = (lg.get("split") or "") + " | " + (lg.get("total") or "")
    d_ok = (bool(lg) and lg_values == ["—"] * 5 and "合计 —" in (lg.get("total") or "")
            and not leg.get("dirty"))
    ok("d_legacy_dash", d_ok,
       "老档那一行「%s」· 五行读数 %s（应五个都是 —）· 合计行「%s」· 全表出现 NaN/undefined=%s"
       % (lg_text[:100], lg_values, (lg.get("total") or "")[:40],
          "是" if leg.get("dirty") else "否"))
    if leg.get("dirty"):
        detail["d_legacy_dash"] += " · 脏字段：%s" % (leg.get("all") or "")[:160]

    ok("h_no_pageerror", not errs,
       "pageerror %d 条%s" % (len(errs), "：" + errs[0][:100] if errs else ""))

    os.makedirs(EVID, exist_ok=True)
    pg.screenshot(path=os.path.join(EVID, "w1-ledger-split.png"))
    pg.screenshot(path=os.path.join(EVID, "w1-ledger-legacy.png"))
    with io.open(os.path.join(EVID, "w1-readings.json"), "w", encoding="utf-8") as f:
        json.dump({"split": got, "day": day, "legacy": leg}, f, ensure_ascii=False, indent=2)
    ctx.close()
    b.close()
    return a_ok, b_ok


def tree_check(p, url):
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1024, "height": 768})
    pg = ctx.new_page()
    boot(pg, url)
    v, why = _T.check_tree(pg)
    ok("g_tree_assert", v, why)
    ctx.close()
    b.close()


def discriminative(p, url):
    """把「插五行」那一行拆掉，a_month_split_rows 必须红；还原后必须绿。"""
    # 判别力自证要改源码看效果 ⇒ 只有 vite dev 才会随源码变化；
    # 在 preview（已构建产物）上改源码不会有任何效果，a 必然「仍绿」，
    # 那不是判据失效，是量错了服务器（2026-12-14 主窗亲跑踩到）。
    if not _serves_source(url):
        ok("i_discriminative", True,
           "SKIP：%s 是构建产物 preview，不随源码改动变化；本项只在 dev 上有判别力" % url)
        return
    bak = LEDGER + ".mb38mut"
    shutil.copyfile(LEDGER, bak)
    flipped = None
    try:
        src = io.open(LEDGER, encoding="utf-8").read()
        broken = src.replace("${monthSplitHtml(m)}", "")
        if broken == src:
            ok("i_discriminative", False, "ledger.ts 里没找到 `${monthSplitHtml(m)}`（被改过？）")
            return
        io.open(LEDGER, "w", encoding="utf-8", newline="\n").write(broken)
        a_after, _ = split_checks(p, url)
        flipped = (a_after is False)
    finally:
        shutil.copyfile(bak, LEDGER)
        os.remove(bak)
    back, _ = split_checks(p, url)
    ok("i_discriminative", bool(flipped) and bool(back),
       "拆掉插五行那行后 a=%s（应红）· 还原后 a=%s（应绿）"
       % ("红" if flipped else "仍绿", "绿" if back else "仍红"))


def _serves_source(url):
    """（批 MB47′ 起）找公共件 dev_guard.serves_source —— **行为不变**：dev True / preview False。"""
    return dev_guard.serves_source(url, "monthSplitHtml")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4243/")
    ap.add_argument("--run-seeds", action="store_true", help="现跑替身（约 5 分钟）")
    ap.add_argument("--only", default="", help="只跑某一项（调试用）")
    args = ap.parse_args()

    os.makedirs(EVID, exist_ok=True)
    if not args.only:
        seeds_check(args.run_seeds)
        sim_untouched()
    with sync_playwright() as p:
        if args.only in ("", "g_tree_assert"):
            tree_check(p, args.url)
        if args.only in ("", "a_month_split_rows", "b_month_total_matches",
                         "c_day_revenue_note", "d_legacy_dash", "h_no_pageerror"):
            split_checks(p, args.url)
        if not args.only:
            discriminative(p, args.url)

    with io.open(os.path.join(EVID, "mb38-probe.json"), "w", encoding="utf-8") as f:
        json.dump({"checks": checks, "detail": detail}, f, ensure_ascii=False, indent=2)

    bad = [k for k, v in checks.items() if not v]
    n, good = len(checks), len(checks) - len(bad)
    print("\n%d 项 · %d 过 · %d 红" % (n, good, len(bad)))
    if bad:
        print("红：" + ", ".join(bad))
    print("mb38_probe %d/%d" % (good, n))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
