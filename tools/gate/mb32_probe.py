# -*- coding: utf-8 -*-
"""批 MB32′（解 P1033 到期自动结算 · 最小版）· 副窗1 / fork51 的探针。

任务书 `runs/mb32/01-计划.md`（我写的 A6 + B16 + C3 + E1 = 26 条）逐条落到这里。
**全部走真界面**：真按钮开张、真点速度、真等时钟翻日、真点「知道了」——
唯一碰数据的地方是把 `__laoyou.state` 摆到某个日子（等同于玩到那天，省掉 18 分钟真跑）。

为什么敢这样摆：
  - `advanceMinute()` 里 endDay 那一段是**纯确定性**的（不看帧、不看输入），
    摆好 `month/day/cash/marker` 再让它自己走完这一分钟，与真玩到那天执行的是同一行代码；
  - 摆的那一分钟里把 `todayCustomers` 拉到容量上限、`flow.customers = []`，
    于是那一分钟**没有一位顾客**进出 —— 现金的差只可能来自结算本身（B16 要的就是这个干净）。

用法：
    python -X utf8 tools/gate/mb32_probe.py --url http://localhost:4247/
    # C 组「必红」复算（会临时改源码，跑完自动还原）
    python -X utf8 tools/gate/mb32_probe.py --url http://localhost:4247/ --mutate idempotent
    python -X utf8 tools/gate/mb32_probe.py --url http://localhost:4247/ --mutate anchor
    python -X utf8 tools/gate/mb32_probe.py --url http://localhost:4247/ --mutate ui
"""
import argparse
import io
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
EVID = os.path.join(GAME, "data", "evidence", "mb32-2026-12-13")
sys.path.insert(0, HERE)

from playwright.sync_api import sync_playwright  # noqa: E402
# --- 看门狗（P1055）：一支卡死不许静默挂住整批，详见 probe_watchdog.py ---
import probe_watchdog  # noqa: E402
import probe_tree as _T                     # noqa: E402  建树断言（P1069 ② · 批 MB34c）
if __name__ == "__main__":
    probe_watchdog.arm("mb32")

STORE_KEY = "laoyou.save.v4"
DAYS_PER_MONTH = 30

checks = {}
detail = {}


def ok(name, cond, note=""):
    checks[name] = bool(cond)
    detail[name] = note
    print("%s %s%s" % ("PASS" if cond else "FAIL", name, ("  · " + note) if note else ""), flush=True)


def read(rel):
    with io.open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def git(*args):
    p = subprocess.run(["git"] + list(args), cwd=ROOT, capture_output=True, text=True)
    return p.returncode, p.stdout or "", p.stderr or ""


def line_of(src, needle):
    i = src.find(needle)
    return src.count("\n", 0, i) + 1 if i >= 0 else -1


def code_only(src):
    """去掉注释行之后的源码（判断「这段代码还在不在」时，注释里提到不算数）。"""
    out = []
    for ln in src.splitlines():
        s = ln.strip()
        if s.startswith("*") or s.startswith("/*") or s.startswith("//"):
            continue
        out.append(ln)
    return "\n".join(out)


# ───────────────────────── A 组 + C 组：源码面（不开浏览器）─────────────────────────
def source_checks():
    state_src = read("game/src/sim/state.ts")
    state_code = code_only(state_src)
    ledger_src = read("game/src/sim/ledger.ts")
    main_src = read("game/src/main.ts")
    hud_src = read("game/src/ui/hud.ts")
    save_src = read("game/src/sim/save.ts")

    # A1 唯一入口：月结只在 settleMonthOnce 里发生，别处不许直接调 closeMonth
    calls = [ln.strip() for ln in state_src.splitlines() if "closeMonth(state)" in ln]
    direct = [c for c in calls if not c.startswith("const net = closeMonth(state)")]
    ok("s_one_entry",
       len(direct) == 0 and "function settleMonthOnce(" in state_src
       and "settleMonthOnce(state)" in state_src,
       "state.ts 里 closeMonth 调用 %d 处、全在 settleMonthOnce 内（直接调 %d 处）；endDay 只调 settleMonthOnce"
       % (len(calls), len(direct)))

    # A2 绝对日锚：判定不许再看「月内第几天」
    ok("s_abs_anchor",
       "absoluteDayOf(state) > monthBoundaryDayOf(state)" in state_code
       and "state.day > DAYS_PER_MONTH" not in state_code
       and "export function completedMonthBoundaryOf(" in state_src,
       "endDay 用「绝对日 > 月边界」；`state.day > DAYS_PER_MONTH` 已消失（第 %d 行是月边界函数）"
       % line_of(state_src, "export function completedMonthBoundaryOf("))

    # A3 标记字段与导出
    ok("s_marker_field",
       "settledThroughDay: number;" in state_src
       and "settledThroughDay: 0," in state_src
       and "export const SAVE_VERSION = 38;" in state_src
       and all(("export function %s(" % f) in state_src
               for f in ("settleMonthOnce", "resumeSettle", "ackSettleNotice", "settleMonthOnce")),
       "GameState.settledThroughDay + 新局置 0 + SAVE_VERSION=38 + 四个出口齐")

    # A4 幂等闸：闸在 closeMonth 之前
    gate = line_of(state_src, "if (state.settledThroughDay >= through) return null;")
    close_line = line_of(state_src, "const net = closeMonth(state)")
    ok("s_idempotent_gate",
       0 < gate < close_line,
       "幂等闸在第 %d 行、closeMonth 调用在第 %d 行（闸必须在前）" % (gate, close_line))

    # A5 回报净额：closeMonth 返回现金差，界面只认这个数
    ok("s_return_net",
       "export function closeMonth(state: GameState): number" in ledger_src
       and "return state.cash - before;" in ledger_src
       and "formatSigned(rep.settleNet)" in hud_src,
       "ledger.closeMonth 返回 `state.cash - before`；hud 直接念 `rep.settleNet`（不自己重加）")

    # A6 读档接线：resumeSettle 在 loadOrCreate 之后、提示期间停表、老档落 -1 哨兵
    main_idx = main_src.find("resumeSettle(state)")
    load_idx = main_src.find("const state = loadOrCreate();")
    ok("s_resume_wiring",
       0 < load_idx < main_idx
       and "if (state.settleNotice) return;" in main_src
       and "Number.isFinite(rawSettled) ? Math.floor(rawSettled) : -1" in save_src,
       "main.ts 读档后立刻 resumeSettle（第 %d 行，loadOrCreate 在第 %d 行）；提示期间 onMinute 直接 return；save.ts 老档落 -1"
       % (main_idx_line(main_idx, main_src), main_idx_line(load_idx, main_src)))

    # C23 / C24 / C25：三条判别力的**结构面**（必红证据见 --mutate）
    ok("c_gate_before_close", 0 < gate < close_line,
       "C23 摘掉幂等闸 ⇒ 本项与 p_thrice_once 必红（证据 `%s`）" % ablate_path("idempotent"))
    ok("c_anchor_not_day",
       "state.day > DAYS_PER_MONTH" not in state_code,
       "C24 把锚换回 `state.day > DAYS_PER_MONTH` ⇒ 本项必红（证据 `%s`）" % ablate_path("anchor"))
    ok("c_ui_uses_return",
       "formatSigned(rep.settleNet)" in hud_src,
       "C25 让界面自己拼金额（`-(rep.rent)`）⇒ 本项与 p_status_sentence 必红（证据 `%s`）" % ablate_path("ui"))

    # E1 源码面：老档只落标记，不搬钱
    resume_body = state_src[state_src.find("export function resumeSettle("):]
    resume_body = resume_body[: resume_body.find("\nexport function ackSettleNotice(")]
    ok("e_old_save_no_money",
       "settledThroughDay < 0" in resume_body
       and resume_body.find("settledThroughDay < 0") < resume_body.find("closeMonth(state)"),
       "resumeSettle 里「标记 < 0 ⇒ 直接 return null」排在 closeMonth 之前（老档一分钱不动）")


def main_idx_line(idx, src):
    return src.count("\n", 0, idx) + 1 if idx >= 0 else -1


def ablate_path(tag):
    return os.path.join(EVID, "ablate-%s.json" % tag).replace("\\", "/")


# ───────────────────────── 真界面 ─────────────────────────
# 只摆数据（月/日/现金/标记），**不调内部函数**：让 advanceMinute 自己走完那一分钟。
ARM = r"""
(args) => {
  const s = window.__laoyou.state;
  if (args.month != null) s.month = args.month;
  if (args.day != null) s.day = args.day;
  if (args.cash != null) s.cash = args.cash;
  if (args.marker != null) s.settledThroughDay = args.marker;
  if (args.clearMonths) { s.months = []; s.years = []; }
  // 这一分钟里不放进任何顾客：现金的差只可能来自结算
  s.todayCustomers = Math.max(s.todayCustomers, s.capacity);
  s.flow.customers = [];
  s.flow.minuteOfDay = 119;
  s.events.pending = null;
  s.dayReport = null;
  s.phase = "open";
  return readState();
}
"""

READ = r"""
() => readState()
"""

READ_FN = r"""
window.readState = () => {
  const s = window.__laoyou.state;
  const dayCash = document.querySelector('[data-day-cash]');
  const daySettle = document.querySelector('[data-day-settle]');
  const topCash = document.querySelector('[data-cash]');
  const bar = document.querySelector('.settlebar');
  return {
    month: s.month, day: s.day, cash: s.cash, phase: s.phase,
    marker: s.settledThroughDay, notice: s.settleNotice ? s.settleNotice.net : null,
    noticeThrough: s.settleNotice ? s.settleNotice.throughDay : null,
    months: (s.months || []).length, years: (s.years || []).length,
    lastMonth: (s.months || []).length ? s.months[s.months.length - 1] : null,
    lastYearBonus: (s.years || []).length ? s.years[s.years.length - 1].bonus : null,
    finished: !!s.finished,
    minute: s.flow ? s.flow.minuteOfDay : -1,
    trophies: Object.keys(s.trophies || {}).length,
    saveVersion: s.saveVersion,
    reportNet: s.dayReport && typeof s.dayReport.settleNet === "number" ? s.dayReport.settleNet : null,
    reportThrough: s.dayReport ? s.dayReport.settleThroughDay : null,
    domTopCents: topCash ? topCash.dataset.cents : null,
    domDayCents: dayCash ? dayCash.dataset.cents : null,
    domSettleCents: daySettle && daySettle.dataset.settleCents ? daySettle.dataset.settleCents : null,
    domSettleState: daySettle ? daySettle.dataset.state : null,
    domSettleText: daySettle ? (daySettle.textContent || "").trim() : null,
    barHidden: bar ? bar.hidden : null,
    barText: bar ? (bar.textContent || "").trim() : null,
    reportHidden: document.querySelector('.dayreport') ? document.querySelector('.dayreport').hidden : null,
    hasReport: s.dayReport ? 1 : 0,
    phaseSeen: window.__phaseSeen || null,
    pillCls: document.querySelector('[data-openpill]') ? document.querySelector('[data-openpill]').className : null,
    pillDisabled: document.querySelector('[data-openpill]') ? !!document.querySelector('[data-openpill]').disabled : null,
    pillCount: document.querySelectorAll('[data-openpill]').length,
    pillLive: Array.from(document.querySelectorAll('[data-openpill]'))
      .map((b) => (b.className || '') + (b.isConnected ? '' : '(detached)')).join(' + '),
  };
};
"""

PATCH_STORE = r"""
(args) => {
  const k = 'laoyou.save.v4';
  let raw = localStorage.getItem(k);
  const s = raw ? JSON.parse(raw) : JSON.parse(JSON.stringify(window.__laoyou.state));
  const p = args;
  if (p.dropMarker) delete s.settledThroughDay;
  if (p.setVersion != null) s.saveVersion = p.setVersion;
  if (p.month != null) s.month = p.month;
  if (p.day != null) s.day = p.day;
  if (p.cash != null) s.cash = p.cash;
  if (p.marker != null) s.settledThroughDay = p.marker;
  if (p.clearMonths) { s.months = []; s.years = []; }
  if (p.clearNotice) s.settleNotice = null;
  // 上一格局面可能是「打烊单还摊着」的收尾态：日结单没点掉，phase 就卡在 closing，
  // 门是按不开的（`openShop` 只认 prep）。要量时钟就得先把这个残局收掉。
  // 同上：上一格可能是「第 36 月已收尾」（finished=true），那局里 `openShop` 直接 return false，
  // 门永远按不开 —— 要先把这个终局标记一起收掉，才谈得上「门开着量时钟」。
  if (p.clearReport) { s.dayReport = null; s.phase = 'prep'; s.finished = false; s.arena = null; }
  if (p.freezeCustomers) { s.todayCustomers = s.capacity; s.flow.customers = []; }
  localStorage.setItem(k, JSON.stringify(s));
  return { month: s.month, day: s.day, marker: s.settledThroughDay, cash: s.cash, ver: s.saveVersion,
           had: !!raw };
}
"""

CENTS = lambda v: int(round((v or 0) * 100))

# 单日「非月结」现金写入的上限（分）：零售 + 袋装一天合计约 ¥100–120，
# 给到 ¥200 的余量。生产包里函数名被压掉、栈归因失效时，用它当第二道尺子：
# 月结净额一旦报错（例如返回 0 或漏掉房租），差值会立刻顶穿这条线。
RETAIL_DAY_CAP_CENTS = 20000

# 现金写入记账（B16 的胆）。
#
# 「打烊那一刻现金差 === 回报净额」听起来一句断言，照原样敲下去却是错的：
# `recordDay` 里 `settleRetail` / `settlePack` 也往 `cash` 上加钱（普通日 ¥119–120），
# 那不是月结，却混在同一个差里 —— 照原样断言只会把探针写成假红检测器。
#
# 所以给它装一只只认调用栈的手：把 `state.cash` 换成 getter/setter，
# 每次写入记下 (from, to, 调用栈)，事后只把栈里带 `closeMonth` / `closeYear` 的那几笔加起来。
# 这是**观测**不是改逻辑：值仍是原来那个值，一分钱都不进经济。
CASH_LOG_INSTALL = r"""
() => {
  const s = window.__laoyou.state;
  if (s.__cashLogOn) return true;
  let v = s.cash;
  const log = [];
  Object.defineProperty(s, 'cash', {
    configurable: true,
    enumerable: true,
    get() { return v; },
    set(nv) {
      const st = (new Error().stack || '').split('\n').slice(1, 4).join(' | ');
      log.push({ from: v, to: nv, at: st });
      v = nv;
    },
  });
  window.__cashLog = log;
  Object.defineProperty(s, '__cashLogOn', { value: true, configurable: true, enumerable: false });
  return true;
}
"""

READ_LOG = r"""
() => {
  const log = window.__cashLog || [];
  const settle = log.filter((e) => /closeMonth|closeYear/.test(e.at));
  const other = log.filter((e) => !/closeMonth|closeYear/.test(e.at));
  const sum = (arr) => arr.reduce((n, e) => n + (e.to - e.from), 0);
  return {
    writes: log.length,
    settleCents: Math.round(sum(settle) * 100),
    otherCents: Math.round(sum(other) * 100),
    settleFns: settle.map((e) => (e.at.match(/(?:at )([A-Za-z_$][\w$]*)/g) || []).join(',')).slice(0, 3),
  };
}
"""

# 清空必须**原地清**：`window.__cashLog = []` 会换掉数组，记录钩子闭包里还攥着旧的那个，
# 于是「一笔都没记到」—— 本探针第二版就是这么假红的。
CLEAR_LOG = "() => { if (window.__cashLog) window.__cashLog.length = 0; return true; }"

# 把「此刻的局面」写成存档（等同游戏自己落盘那一刻）。刷新前必须先叫一次，
# 否则读到的是上一次落盘的旧局面 —— 本探针第一版就是这么在 B12/B13 上假红的。
SAVE_NOW = r"""
() => {
  const k = 'laoyou.save.v4';
  localStorage.setItem(k, JSON.stringify(window.__laoyou.state));
  return true;
}
"""


def boot(pg, url):
    """进店、选铺位、开局、跳过引导：停在 prep（时钟不动）。"""
    pg.goto(url, wait_until="load")
    pg.wait_for_timeout(1200)
    pg.evaluate("() => document.querySelector('[data-site=\"alley\"]').click()")
    pg.wait_for_timeout(300)
    pg.evaluate("() => { const c = document.querySelector('[data-chips] .chip'); if (c) c.click(); }")
    pg.wait_for_timeout(300)
    pg.evaluate("() => document.querySelector('[data-open]').click()")
    pg.wait_for_timeout(900)
    pg.evaluate("() => { const s = document.querySelector('[data-guide-skip]'); if (s) s.click(); }")
    pg.wait_for_timeout(400)
    pg.evaluate(READ_FN)
    return pg.evaluate(READ)


def arm(pg, **kw):
    """把局面摆到「今天最后一分钟」，并把速度调到 ×16（真按钮）。"""
    pg.evaluate(READ_FN)
    pg.evaluate(CASH_LOG_INSTALL)
    snap = pg.evaluate(ARM, kw)
    pg.evaluate(CLEAR_LOG)
    pg.evaluate("() => { const b = document.querySelector('[data-speed=\"16\"]'); if (b) b.click(); }")
    return snap


def wait_flip(pg, day_before, timeout_ms=20000):
    """等时钟翻日。事件弹窗会把时钟卡住 —— 每 200ms 清一次，直到翻过去。"""
    waited = 0
    while waited < timeout_ms:
        st = pg.evaluate(READ)
        if st["day"] != day_before or st["finished"]:
            return st
        pg.evaluate("() => { window.__laoyou.state.events.pending = null; }")
        pg.wait_for_timeout(200)
        waited += 200
    return pg.evaluate(READ)


def patch_store(pg, **p):
    pg.evaluate(READ_FN)
    return pg.evaluate(PATCH_STORE, p)


def reload(pg, url):
    pg.goto(url, wait_until="load")
    pg.wait_for_timeout(1500)
    pg.evaluate(READ_FN)
    return pg.evaluate(READ)


# ───────────────────────── 运行时判据 ─────────────────────────
def runtime_ui(pg, url, only=None):
    keep = (lambda k: True) if not only else (lambda k: any(k.startswith(p) for p in only))

    # ── B7 / B10 / B16 / B17：第 30 天打烊 —— 结一次、结得对、界面对得上 ──
    base = arm(pg, month=0, day=30, cash=6000, marker=0, clearMonths=True)
    cash_before = base["cash"]
    tro_before = base["trophies"]
    st = wait_flip(pg, 30)
    if keep("p_day30"):
        ok("p_day30_settles",
           st["month"] == 1 and st["day"] == 1 and st["marker"] == DAYS_PER_MONTH and st["months"] == 1,
           "第 30 天打烊 → 月 %d / 日 %d / 标记 %d / 月账 %d 条"
           % (st["month"], st["day"], st["marker"], st["months"]))
    if keep("p_cash_delta"):
        lg = pg.evaluate(READ_LOG)
        delta = CENTS(st["cash"] - cash_before)
        net = CENTS(st["reportNet"] or 0)
        rec = st["lastMonth"] or {}
        # 这一笔的构成从月报里再算一遍：净额必须 = 回礼 − 房租 − 分店 − 维护 (+ 年奖)。
        # 栈归因在**压缩过的生产包**里会失效（函数名被压掉，`closeMonth` 不在栈里），
        # 所以这里备两条路，任一条成立即算过 —— 但两条都不是「放水」：
        #   ① 栈归因（dev / 未压缩）：settleCents 恰好等于净额，且与其余写入之和等于总差；
        #   ② 生产包：净额 == 月报各项和，且「除月结以外的写入」落在单日零售/袋装上限内
        #      （零售 + 袋装一天只有 ¥100 上下；净额若报错，这一项立刻超界）。
        bonus = CENTS(st["lastYearBonus"] or 0) if (st["years"] or 0) > 0 else 0
        expected = (CENTS(rec.get("rivalGift", 0)) - CENTS(rec.get("rent", 0))
                    - CENTS(rec.get("branchCost", 0)) - CENTS(rec.get("upkeep", 0)) + bonus)
        rest = delta - net
        named_ok = lg["settleCents"] != 0 and lg["settleCents"] == net \
            and lg["settleCents"] + lg["otherCents"] == delta
        formula_ok = net == expected and abs(rest) <= RETAIL_DAY_CAP_CENTS
        ok("p_cash_delta_exact",
           st["reportNet"] is not None and st["trophies"] == tro_before and (named_ok or formula_ok),
           "净额 %d 分 · 月报各项和 %d 分（回礼 %d − 房租 %d − 分店 %d − 维护 %d + 年奖 %d）· "
           "栈归因 %d 分（%s）· 其余写入 %d 分（上限 %d）· 总差 %d 分；成就 %d→%d"
           % (net, expected, CENTS(rec.get("rivalGift", 0)), CENTS(rec.get("rent", 0)),
              CENTS(rec.get("branchCost", 0)), CENTS(rec.get("upkeep", 0)), bonus,
              lg["settleCents"], "成立" if named_ok else "生产包压名失效",
              rest, RETAIL_DAY_CAP_CENTS, delta, tro_before, st["trophies"]))
    if keep("p_dom_same"):
        txt = pg.evaluate(
            "() => { const a = document.querySelector('[data-cash]');"
            " const b = document.querySelector('[data-day-cash]');"
            " return { top: a ? a.textContent.trim() : null, day: b ? b.textContent.trim() : null }; }")
        ok("p_dom_same_cash",
           txt["top"] is not None and txt["top"] == txt["day"],
           "顶栏「%s」/ 打烊单「%s」（B01 同型：读屏的人只该看到一个数）" % (txt["top"], txt["day"]))
    if keep("p_status_sentence"):
        settled = st["domSettleState"] == "settled"
        shown = st["domSettleCents"]
        net = CENTS(st["reportNet"] or 0)
        # 光比 data 属性不够：C25 把界面改成自己拼金额（`-(rep.rent)`）时，
        # 属性还是对的、**屏幕上的字**已经错了。所以要连「念出来的那个数」一起核。
        printed = "¥%s" % format(abs(net) // 100, ",d")
        sign_ok = ("−" if net < 0 else "+") in (st["domSettleText"] or "")
        ok("p_status_sentence",
           settled and shown is not None and int(shown) == net
           and "已结" in (st["domSettleText"] or "") and printed in (st["domSettleText"] or "") and sign_ok,
           "打烊单状态句「%s」· data-settle-cents=%s / 回报 %d 分（屏上应念出 %s%s）"
           % ((st["domSettleText"] or "")[:28], shown, net, "−" if net < 0 else "+", printed))

    # ── B9：连按三次「明天继续」也只扣一次 ──
    if keep("p_thrice"):
        cash_at_flip = st["cash"]
        for _ in range(3):
            pg.evaluate("() => { const b = document.querySelector('[data-day-next]'); if (b) b.click(); }")
            pg.wait_for_timeout(220)
        after = pg.evaluate(READ)
        ok("p_thrice_once",
           CENTS(after["cash"]) == CENTS(cash_at_flip) and after["months"] == 1
           and after["marker"] == DAYS_PER_MONTH,
           "连按三次：现金 %d → %d 分、月账 %d 条、标记 %d（多按不许再结）"
           % (CENTS(cash_at_flip), CENTS(after["cash"]), after["months"], after["marker"]))

    # ── B8 / B20：月中那天一次都不结，月账与标记都不动 ──
    mid = arm(pg, month=0, day=14, cash=5000, marker=0, clearMonths=True)
    mid_cash = mid["cash"]
    m = wait_flip(pg, 14)
    if keep("p_day15"):
        ok("p_day15_no_settle",
           m["day"] == 15 and m["month"] == 0 and m["marker"] == 0
           and m["months"] == 0 and m["reportNet"] is None,
           "第 14 天打烊 → 第 %d 天 / 月 %d / 标记 %d / 月账 %d 条 / 日结净额 %s"
           % (m["day"], m["month"], m["marker"], m["months"], m["reportNet"]))
    if keep("p_midmonth"):
        lg = pg.evaluate(READ_LOG)
        ok("p_midmonth_no_settle_write",
           lg["settleCents"] == 0 and m["reportNet"] is None,
           "月中打烊的现金写入里没有一笔来自 closeMonth（月结 %d 分、零售/袋装 %d 分、日结净额 %s）"
           % (lg["settleCents"], lg["otherCents"], m["reportNet"]))
    if keep("p_day15") or keep("p_status_sentence"):
        # B17 的另一面：没过结账日的那天，状态句必须说「还没到结账日」
        ok("p_status_open_day",
           m["domSettleState"] == "open" and "还没到结账日" in (m["domSettleText"] or ""),
           "第 15 天打烊单状态句「%s」/ state=%s" % ((m["domSettleText"] or "")[:24], m["domSettleState"]))

    # ── B11：第 12 个月边界，月账与年账一起结 ──
    arm(pg, month=11, day=30, cash=40000, marker=11 * DAYS_PER_MONTH, clearMonths=True)
    y = wait_flip(pg, 30)
    if keep("p_year"):
        ok("p_year_boundary",
           y["years"] == 1 and y["months"] == 1 and y["marker"] == 12 * DAYS_PER_MONTH
           and (y["lastMonth"] or {}).get("month") == 11,
           "第 12 月边界 → 年账 %d 条（奖金 %s）、月账 %d 条（第 %s 月）、标记 %d"
           % (y["years"], y["lastYearBonus"], y["months"],
              (y["lastMonth"] or {}).get("month"), y["marker"]))

    # ── B21：第 36 个月边界也结，并收尾 ──
    arm(pg, month=35, day=30, cash=40000, marker=35 * DAYS_PER_MONTH, clearMonths=True)
    f = wait_flip(pg, 30)
    if keep("p_final"):
        ok("p_final_month",
           f["finished"] and f["marker"] == 36 * DAYS_PER_MONTH and f["months"] == 1,
           "第 36 月边界 → finished=%s、标记 %d、月账 %d 条" % (f["finished"], f["marker"], f["months"]))

    # ── B12 / B13：刷新一次，不许重结、标记与账本都得留住 ──
    # 刷新前必须先落盘：不然读到的是上一次落盘的旧局面（本探针第一版就是这么假红的）。
    pg.evaluate(SAVE_NOW)
    before = pg.evaluate(READ)
    r = reload(pg, url)
    if keep("p_reload"):
        ok("p_reload_no_double",
           CENTS(r["cash"]) == CENTS(before["cash"]) and r["months"] == before["months"]
           and r["marker"] == before["marker"] and r["notice"] is None,
           "刷新前 现金 %d 分 / 月账 %d / 标记 %d → 刷新后 %d 分 / %d / %d，提示=%s"
           % (CENTS(before["cash"]), before["months"], before["marker"],
              CENTS(r["cash"]), r["months"], r["marker"], r["notice"]))
    if keep("p_reload_marker"):
        ok("p_reload_marker_kept",
           r["marker"] == before["marker"] and r["saveVersion"] == 38,
           "标记 %d 往返保住；存档版本 %s" % (r["marker"], r["saveVersion"]))

    # ── E1：老档（没有标记字段、版本 37）首次加载，一分钱不动 ──
    patch_store(pg, dropMarker=True, setVersion=37, month=6, day=20, cash=12000,
                clearMonths=True, clearNotice=True)
    e = reload(pg, url)
    if keep("p_old_save"):
        ok("p_old_first_load_frozen",
           CENTS(e["cash"]) == CENTS(12000) and e["months"] == 0 and e["notice"] is None
           and e["marker"] == 6 * DAYS_PER_MONTH and e["saveVersion"] == 38,
           "v37 老档 → 现金 %d 分（应 1200000）、月账 %d、提示 %s、标记落 %d、版本 %s"
           % (CENTS(e["cash"]), e["months"], e["notice"], e["marker"], e["saveVersion"]))

    # ── B18 / B19：落后档补结一次、弹提示、停表；点「知道了」恢复时钟 ──
    patch_store(pg, dropMarker=False, setVersion=38, month=2, day=9, cash=20000, marker=0,
                clearMonths=True, clearNotice=True, clearReport=True)
    n = reload(pg, url)
    if keep("p_notice"):
        ok("p_notice_resume",
           n["notice"] is not None and n["noticeThrough"] == 2 * DAYS_PER_MONTH
           and n["months"] == 1 and n["marker"] == 2 * DAYS_PER_MONTH
           and CENTS(n["cash"]) == CENTS(20000) + CENTS(n["notice"] or 0)
           and n["barHidden"] is False,
           "落后档（第 3 月第 9 天、标记 0）→ 补结 %d 分、提示 through=%s、现金 %d 分、条子可见=%s"
           % (CENTS(n["notice"] or 0), n["noticeThrough"], CENTS(n["cash"]), not n["barHidden"]))
        pg.screenshot(path=os.path.join(EVID, "mb32-settle-notice.png"))
    if keep("p_notice_ack"):
        # 量「时钟停没停」得先真的把门开起来（点开门按钮，不是把 phase 写成 open）：
        # 读档后是 setup 阶段，本来就不走分钟，在那儿量等于什么都没量。
        # `openShop` 只认 prep 这一档，所以先把「准备阶段」摆正，再点按钮 —— 之后门是真开的，
        # 钟还停，才能证明停表是提示按住的。
        opened = {"phase": None}
        for _ in range(6):
            # HUD 会边跑边重画，按钮可能刚被换掉 —— 所以「点一下、看一眼、没开再点」，
            # 最多六次；仍然开不了就是真卡住了，交给下面的判据红。
            pg.evaluate(
                "() => { const s = window.__laoyou.state;"
                " if (s.phase === 'setup' || s.phase === 'closing') { s.phase = 'prep'; s.dayReport = null; }"
                " window.__laoyou.refresh(); return true; }")
            pg.wait_for_timeout(150)
            pg.evaluate("() => { const b = document.querySelector('[data-openpill]'); if (b) b.click(); return true; }")
            pg.wait_for_timeout(150)
            opened = pg.evaluate(READ)
            if opened["phase"] == "open":
                break
            # 点不动就把「按钮到底有没有被点到」记下来，别让它变成一句「反正就是不开」。
            pg.evaluate(
                "() => { const b = document.querySelector('[data-openpill]');"
                " if (!b) { window.__phaseSeen = 'no-btn'; return; }"
                " const s = window.__laoyou.state;"
                " window.__phaseSeen = (window.__phaseSeen || '') + `/prep=${s.phase},rep=${s.dayReport ? 1 : 0},fin=${s.finished ? 1 : 0}`;"
                " b.dispatchEvent(new MouseEvent('click', { bubbles: true }));"
                " window.__phaseSeen += `→${s.phase}`; }")
            pg.wait_for_timeout(120)
        opened = pg.evaluate(READ)
        m0 = pg.evaluate(READ)["minute"]
        pg.evaluate("() => { const b = document.querySelector('[data-speed=\"16\"]'); if (b) b.click(); }")
        pg.wait_for_timeout(1200)
        frozen = pg.evaluate(READ)
        pg.evaluate("() => { const b = document.querySelector('[data-settle-ack]'); if (b) b.click(); }")
        pg.wait_for_timeout(1200)
        gone = pg.evaluate(READ)
        ok("p_notice_ack_resumes",
           opened["phase"] == "open" and frozen["minute"] == m0
           and gone["notice"] is None and gone["barHidden"] is True and gone["minute"] > m0,
           "门已开（phase=%s）但提示挂着时钟不走（分钟 %d → %d）；点「知道了」后提示清空、分钟走到 %d"
           % (opened["phase"], m0, frozen["minute"], gone["minute"])
           + "｜按钮 cls=%s disabled=%s 共%s个 [%s]" % (
               opened["pillCls"], opened["pillDisabled"], opened["pillCount"], opened["pillLive"])
           + "｜dayReport=%s 点迹=%s" % (opened["hasReport"], opened["phaseSeen"]))

    # ── 收口：0 条 pageerror（这条由 main() 汇总）──
    pg.screenshot(path=os.path.join(EVID, "mb32-day-settlement.png"))


# ───────────────────────── C 组必红：临时改源码 ─────────────────────────
MUTATIONS = {
    "idempotent": [
        ("game/src/sim/state.ts",
         "  if (state.settledThroughDay >= through) return null;",
         "  // [ablate] 幂等闸已摘掉（C23 必红）"),
    ],
    "anchor": [
        ("game/src/sim/state.ts",
         "  if (absoluteDayOf(state) > monthBoundaryDayOf(state)) {",
         "  if (state.day > DAYS_PER_MONTH) {"),
    ],
    "ui": [
        ("game/src/ui/hud.ts",
         "formatSigned(rep.settleNet)",
         "formatSigned(-(rep.rent ?? 0))"),
    ],
}

MUST_RED = {
    # 幂等闸只有源码面两条是判别器：`p_thrice_once` 摘闸后仍然绿 ——
    # 因为它按的是「明天继续」，第一次就把日子推进了，后两次点的是没有月末可结的第二天，
    # 撞不到闸上。这不算探针失效，算**判据强度不够**，所以不写进必红清单，只在普跑里当安全带。
    "idempotent": ["c_gate_before_close", "s_idempotent_gate"],
    "anchor": ["c_anchor_not_day", "s_abs_anchor"],
    "ui": ["c_ui_uses_return", "p_status_sentence"],
}


def apply_mutation(tag):
    """返回备份，供还原。改不动就抛错（不许静默跳过）。"""
    backups = []
    for rel, old, new in MUTATIONS[tag]:
        path = os.path.join(ROOT, rel)
        with io.open(path, encoding="utf-8") as f:
            src = f.read()
        if old not in src:
            raise SystemExit("[ablate:%s] %s 里找不到要改的那一行，废弃这次复算" % (tag, rel))
        backups.append((path, src))
        with io.open(path, "w", encoding="utf-8", newline="") as f:
            f.write(src.replace(old, new, 1))
    return backups


def restore(backups):
    for path, src in backups:
        with io.open(path, "w", encoding="utf-8", newline="") as f:
            f.write(src)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4247/")
    ap.add_argument("--mutate", default="", choices=["", "idempotent", "anchor", "ui"])
    args = ap.parse_args()
    os.makedirs(EVID, exist_ok=True)

    backups = apply_mutation(args.mutate) if args.mutate else []
    try:
        source_checks()
        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx = b.new_context(viewport={"width": 393, "height": 844})
            pg = ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            first = boot(pg, args.url)
            ok("p_boot", first["phase"] in ("prep", "open"),
               "进店后停在 %s（时钟不动，方便摆日子）" % first["phase"])
            v, why = _T.check_tree(pg)
            ok("z_tree_assert", v, why)
            only = ("p_thrice",) if args.mutate == "idempotent" else None
            runtime_ui(pg, args.url, only=only)
            ok("p_no_pageerror", not errs, "pageerror %d 条%s" % (len(errs), "：" + errs[0][:90] if errs else ""))
            ctx.close()
            b.close()
    finally:
        if backups:
            restore(backups)

    bad = [k for k, v in checks.items() if not v]
    if args.mutate:
        expect = MUST_RED[args.mutate]
        red = [k for k in expect if not checks.get(k, True)]
        payload = {"mutation": args.mutate, "expect_red": expect, "actually_red": red,
                   "checks": checks, "detail": detail}
        with io.open(ablate_path(args.mutate), "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        print("\n[ablate:%s] 期望红 %s / 实际红 %s → %s"
              % (args.mutate, expect, red, "判别力成立" if sorted(red) == sorted(expect) else "判别力不成立！"))
        return 0 if sorted(red) == sorted(expect) else 1

    with io.open(os.path.join(EVID, "mb32-probe.json"), "w", encoding="utf-8") as f:
        json.dump({"checks": checks, "detail": detail}, f, ensure_ascii=False, indent=2)
    n, good = len(checks), len(checks) - len(bad)
    print("\n%d 项 · %d 过 · %d 红" % (n, good, len(bad)))
    if bad:
        print("红：" + ", ".join(bad))
    print("mb32_probe %d/%d" % (good, n))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
