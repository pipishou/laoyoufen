# -*- coding: utf-8 -*-
"""批 GA′ 探针 —— 行情日的产能缺口（解 P638 / P639 的一半 + P640）。

这一批主窗量清了一件统计话：**行情日 4 座档的流失不是耐心问题，是座位这一侧到顶**。

| 组（40 个玩家 × 行情日 × 第一天） | churn | served | 队满 q | 等超时 w |
| --- | --- | --- | --- | --- |
| alley 4 座 · 段 0（打包没解锁） | 22.02% | 67.8 | 19.2 | **0.0** |
| alley 4 座 · 段 9（打包 1/10） | 3.76% | 76.9 | 2.0 | 1.0 |
| alley 4 座 · 段 9（加宽到 1/4，本批改的） | **0.00%** | **85.4** | 0.0 | 0.0 |
| stall 2 座 · 段 0 | 35.72% | 37.0 | 12.6 | 8.0 |
| stall 2 座 · 段 9（加宽后） | **8.56%** | **53.4** | 0.0 | 5.0 |

上一批试过「排队位 +2」，卖出去的碗数一个没变（37.0 → 37.0）；
这一批走的是**真产能通道**：圩日街上的人本来就行色匆匆，端走的比平日多（1/10 → 1/4），
他站在窗口拿走、不占桌。段 0 的数字**一动不动**（22.02% / 35.72%），所以前期与老档不受影响。

判据分三组：
  A 源码层：加宽只发生在「行情日且打包已解锁」；密度用 `id % every` 不许掷骰子
      （`arriveOne` 的纪律是**来一个人固定消耗 4 个随机数**，多掷一次 36 个月全变）；
      密度每分钟只算一次；日结单记下当天端走几份并在好日子里报出来。
  B 行为层：三个单元测试文件当判据跑（`takeaway-rush` / `day-record-market` / `dayNote`）。
  C 判别力：把 A 的三条判据拿去喂故意改坏的样本，它们必须红。

跑法：
    python -X utf8 tools/gate/ga_probe.py
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GAME = os.path.join(ROOT, "game")
SIM = os.path.join(GAME, "src", "sim")
UI = os.path.join(GAME, "src", "ui")
OUT = os.path.join(ROOT, "game", "data", "evidence", "ga-2026-12-02", "ga_probe")

CUSTOMER = os.path.join(SIM, "customer.ts")
STATE = os.path.join(SIM, "state.ts")
DAY_NOTE = os.path.join(UI, "dayNote.ts")

results: list[tuple[str, bool, str]] = []


def ok(name: str, cond: bool, detail: str = "") -> None:
    results.append((name, bool(cond), detail))


def read(path: str) -> str:
    return open(path, encoding="utf-8").read()


def strip_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"(?m)^\s*//.*$", "", text)


def body_of(src: str, signature: str) -> str:
    """从 `signature` 起截到第一个顶格的 `}`（够用：这些函数体里没有顶格大括号）"""
    at = src.find(signature)
    if at < 0:
        return ""
    end = src.find("\n}", at)
    return src[at : end + 2 if end > 0 else len(src)]


# ---------------------------------------------------------------- A 源码层
customer_src = strip_comments(read(CUSTOMER))
state_src = strip_comments(read(STATE))
note_src = strip_comments(read(DAY_NOTE))

rush_body = body_of(customer_src, "export function takeawayEveryOf(")
ok(
    "rush_every_constant",
    "export const TAKEAWAY_RUSH_EVERY = 4;" in customer_src
    and "Math.min(base, TAKEAWAY_RUSH_EVERY)" in rush_body,
    "行情日的端走密度是 1/4，且只在「比招牌更密」的方向上加宽（Math.min）",
)

ok(
    "rush_needs_attract",
    "marketTotals(state).attract > 0" in rush_body,
    "只有「进店加成 > 0」的日子才加宽（台风、停水这类冷清行情不加）",
)

def check_lock_before_widen(text: str) -> bool:
    """解锁判必须在加宽之前（判据本体，喂坏样本用）"""
    src = strip_comments(text)
    guard = src.find('if (!isUnlocked(state, "takeaway")) return base;')
    water = src.find("marketTotals(state).attract > 0")
    return guard > 0 and water > guard and (water - guard) < 400


ok(
    "widening_only_after_unlock",
    check_lock_before_widen(read(CUSTOMER)),
    "解锁判在加宽之前 —— 打包窗口没解锁时一口都不算（前期与老档逐位不变）",
)


def check_no_extra_rng(text: str) -> bool:
    """端走判定不许掷骰子（判据本体，喂坏样本用）"""
    src = strip_comments(text)
    body = body_of(src, "export function isTakeawayGuest(")
    return "c.id % every === 0" in body and "nextFloat(" not in body


ok(
    "no_extra_rng",
    check_no_extra_rng(read(CUSTOMER)),
    "端走按客人 id 取模，确定性；多掷一次随机数会让 36 个月整体错位",
)

ok(
    "every_once_per_minute",
    customer_src.count("takeawayEveryOf(state)") == 2  # 默认参数 + tick 里那一次
    and "const taEvery = takeawayEveryOf(state);" in customer_src
    and customer_src.count("taEvery)") >= 4,
    "tick 里算一次、四个调用点复用（不许按客人按分钟重算 marketTotals）",
)

ok(
    "record_counts_takeaway",
    "takeawayToday: number;" in state_src
    and "takeawayToday: 0," in state_src
    and "state.flow.takeawayToday = 0;" in state_src
    and "takeaway?: number;" in state_src
    and "takeaway: f.takeawayToday," in state_src,
    "流水账记今天端走几份，日结单把它带出去（老档读不到就是 undefined）",
)


def check_note_reports(text: str) -> bool:
    """好日子里要报出端走份数（判据本体，喂坏样本用）"""
    src = strip_comments(text)
    return (
        "const takeaway = rep.takeaway ?? 0;" in src
        and "打包带走 ${takeaway} 份" in src
        and src.find("hint.attractPct > 0") < src.find("打包带走 ${takeaway} 份")
    )


ok(
    "note_reports_takeaway",
    check_note_reports(read(DAY_NOTE)),
    "好日子的句子点名行情并报出端走份数（只有正面行情才这么说）",
)

# ---------------------------------------------------------------- B 行为层
def run_vitest(rel: str, want: int, timeout: int = 600) -> tuple[bool, str]:
    p = subprocess.run(
        ["npx.cmd", "vitest", "run", rel],
        cwd=GAME,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        shell=False,
    )
    out = (p.stdout or "") + (p.stderr or "")
    m = re.search(r"Tests\s+(\d+) passed", out)
    got = int(m.group(1)) if m else -1
    # 下限而不是等于：仓库规矩是「用例数只增不减」，判据要守的是「别删」，不是「别加」
    # （批 HA′ 给 dayNote 补了 4 例、给 day-record-market 补了 2 例，等号会让后批次白白撞红）。
    return got >= want, f"exit={p.returncode} · {got} 例（下限 {want}）"


good, detail = run_vitest("src/sim/takeaway-rush.test.ts", 2)
ok("throughput_tests_green", good, "段 9 行情日：端走发生、churn 掉、产量涨 · " + detail)

good, detail = run_vitest("src/sim/day-record-market.test.ts", 4)
ok("record_tests_green", good, "日结单钉住当天行情 + 记下端走份数 · " + detail)

good, detail = run_vitest("src/ui/dayNote.test.ts", 20)
ok("note_tests_green", good, "好日子/坏日子/老存档的句子 · " + detail)

# ---------------------------------------------------------------- C 判别力
BROKEN_RNG = """
export function isTakeawayGuest(state: GameState, c: QueueCustomer, every = 1): boolean {
  return isUnlocked(state, "takeaway") && nextFloat(state) < 0.25;
}
"""
ok(
    "discriminative_rng",
    not check_no_extra_rng(BROKEN_RNG),
    "把取模换成掷骰子 ⇒ `no_extra_rng` 必红（36 个月的随机流会整体错位）",
)

BROKEN_LOCK = """
export function takeawayEveryOf(state: GameState): number {
  if (marketTotals(state).attract > 0) return Math.min(signatureTakeawayEvery(state), TAKEAWAY_RUSH_EVERY);
  return signatureTakeawayEvery(state);
}
"""
ok(
    "discriminative_lock",
    not check_lock_before_widen(BROKEN_LOCK),
    "把解锁判删掉（加宽对所有人生效）⇒ `widening_only_after_unlock` 必红",
)

BROKEN_NOTE = """
export function dayNoteOf(rep: DayRecord, margin: number, hint: DayMarketHint | null = null): string {
  return `今天站住了：一碗毛利约 ¥${margin.toFixed(1)}，明天试试多卖几碗。`;
}
"""
ok(
    "discriminative_note",
    not check_note_reports(BROKEN_NOTE),
    "把好日子的句子改回 FA′ 那句 ⇒ `note_reports_takeaway` 必红",
)

# ---------------------------------------------------------------- 产物
measurement = {
    "note": "40 个玩家 × 行情日 × 第一天；段 0 与段 9 对照；本批只改端走密度",
    "alley4_g0": {"churn": "22.02%", "served": 67.8, "q": 19.2, "w": 0.0, "takeaway": 0.0},
    "alley4_g9_before": {"churn": "3.76%", "served": 76.9, "q": 2.0, "w": 1.0},
    "alley4_g9_after": {"churn": "0.00%", "served": 85.4, "takeaway": 25.1},
    "stall2_g0": {"churn": "35.72%", "served": 37.0, "q": 12.6, "w": 8.0, "takeaway": 0.0},
    "stall2_g9_before": {"churn": "20.78%", "served": 44.7, "q": 1.4, "w": 10.4},
    "stall2_g9_after": {"churn": "8.56%", "served": 53.4, "takeaway": 17.6},
}

passed = sum(1 for _, good, _ in results if good)
os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as f:
    json.dump(
        {
            "batch": "GA′",
            "slug": "ga-2026-12-02",
            "passed": passed,
            "total": len(results),
            "measurement": measurement,
            "results": [{"name": n, "ok": g, "detail": d} for n, g, d in results],
        },
        f,
        ensure_ascii=False,
        indent=2,
    )

for name, good, detail in results:
    print(f"  {'OK  ' if good else 'FAIL'}  {name:<26} {detail}")
print(f"\nGA′ {passed} / {len(results)}")
sys.exit(0 if passed == len(results) else 1)
