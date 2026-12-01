# -*- coding: utf-8 -*-
"""批 EA′ 探针 —— 行情池按「自然月」算，三年都有四季（解 P627）。

判据分三组：
  A 源码层：绝对月不再直接比月份表；`calendarMonthOf` 是唯一换算法；数据值域 1–12。
  B 数学层：按数据 + 日历算式把 36 个绝对月各算一遍 ——
      新口径下每个月都至少有一条行情（36/36），
      旧口径（绝对月直接比 1–12）下至少有 12 个月是空的。
      这两条合起来就是判别力的现场证明：旧写法确实会让一整年一半的月份没有行情。
  C 回归层：季节闸的单元测试仍然全绿（把测试当判据跑，exit 0 才算）。

跑法：
    python -X utf8 tools/gate/ea_probe.py
    python -X utf8 tools/gate/ea_probe.py --url http://localhost:4247/
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GAME = os.path.join(ROOT, "game")
DATA = os.path.join(GAME, "src", "data")
SIM = os.path.join(GAME, "src", "sim")
OUT = os.path.join(ROOT, "game", "data", "evidence", "ea-2026-12-02", "ea_probe")

MARKETS = os.path.join(DATA, "market.ts")
MARKET_SIM = os.path.join(SIM, "market.ts")
SEASON_TEST = os.path.join(SIM, "market-season.test.ts")

results: list[tuple[str, bool, str]] = []


def ok(name: str, cond: bool, detail: str = "") -> None:
    results.append((name, bool(cond), detail))


def read(path: str) -> str:
    return open(path, encoding="utf-8").read()


def strip_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"(?m)^\s*//.*$", "", text)


# ---------------------------------------------------------------- A 源码层
sim_src = strip_comments(read(MARKET_SIM))
data_src = read(MARKETS)

# 换算法只该有一个入口：`marketInSeasonAt` 里把绝对月换成自然月。
# （第一版这里写成 >= 3，是我自己算错了 —— 全仓只需要一处换算。）
ok(
    "uses_calendar_month",
    sim_src.count("calendarMonthOf(") >= 1 and "marketInSeasonAt" in sim_src,
    f"calendarMonthOf 调用 {sim_src.count('calendarMonthOf(')} 处，且在 marketInSeasonAt 里",
)

# `isMarketInSeason` 只许出现在它自己的定义与 marketInSeasonAt 的委托里；
# 业务代码一律走 `marketInSeasonAt` / `marketOnDayAt`（这是 P627 的根因所在）。
bare_season = len(re.findall(r"(?<!At)\bisMarketInSeason\(", sim_src))
bare_day = len(re.findall(r"(?<!At)\bisMarketOnDay\(", sim_src))
# 三处是合理的：定义体 1 + marketInSeasonAt 的委托 1 + isMarketOnDay（旧签名，保留给纯月份调用者）内部 1。
# 四/五个业务点一律走 `*At`，所以 `marketOnDayAt(` 应该至少出现 4 次。
at_calls = len(re.findall(r"\bmarketOnDayAt\(", sim_src))
ok(
    "no_bare_absolute_calls",
    bare_season <= 3 and bare_day <= 1 and at_calls >= 4,
    f"isMarketInSeason( {bare_season} 处（限额 3 = 定义 + 委托 + 旧签名内部）、"
    f"isMarketOnDay( {bare_day} 处（限额 1 = 定义）、marketOnDayAt( {at_calls} 处（业务点 ≥4）",
)

ok(
    "wrapper_names_present",
    "export function marketInSeasonAt(" in sim_src and "export function marketOnDayAt(" in sim_src,
    "marketInSeasonAt / marketOnDayAt 两个换算法的出口都在",
)

# 数据值域：1–12，不许出现 0 月
months = [int(m) for m in re.findall(r"months:\s*\[([0-9,\s]+)\]", data_src) for m in m.split(",") if m.strip()]
ok(
    "data_months_1_to_12",
    len(months) >= 15 and min(months) >= 1 and max(months) <= 12,
    f"数据里 months 共 {len(months)} 个值（9 条季节行情的月份合计），范围 {min(months)}–{max(months)}",
)

ok(
    "no_tmp_residue",
    len(re.findall(r"TMP-[A-Z]{2}-AB", read(MARKET_SIM) + read(SEASON_TEST))) == 0,
    "诊断补丁残留 0 处",
)

# ---------------------------------------------------------------- B 数学层
# 从数据里抠出每条行情的季节集（不写 months = 全年）
defs: list[tuple[str, list[int]]] = []
for chunk in re.split(r"\n  \{\n", data_src):
    mid = re.search(r'id:\s*"([A-Za-z0-9_]+)"', chunk)
    if not mid:
        continue
    mm = re.search(r"months:\s*\[([0-9,\s]+)\]", chunk)
    monthset = [int(x) for x in mm.group(1).split(",")] if mm else list(range(1, 13))
    defs.append((mid.group(1), monthset))

ALL = list(range(1, 13))
new_counts = []
old_counts = []
for abs_month in range(36):
    natural = abs_month % 12 + 1  # = calendarMonthOf
    new_counts.append(sum(1 for _, ms in defs if natural in ms))
    old_counts.append(sum(1 for _, ms in defs if abs_month in ms))

ok(
    "markets_parsed",
    len(defs) >= 16,
    f"从 data/market.ts 解析出 {len(defs)} 条行情",
)
ok(
    "new_rules_cover_all_months",
    min(new_counts) >= 1,
    f"新口径：36 个绝对月里最少的一个月有 {min(new_counts)} 条行情（覆盖 {sum(1 for c in new_counts if c > 0)}/36 个月）",
)
empty_old = sum(1 for c in old_counts if c == 0)
ok(
    "old_rules_leave_months_empty",
    empty_old >= 12,
    f"旧口径（绝对月直接比 1–12）：36 个月里 **{empty_old} 个**是空的 —— 这就是 P627 的判别力，"
    f"空掉的绝对月 {[i for i, c in enumerate(old_counts) if c == 0][:20]}",
)

# 清明 (months=[4]) 在绝对月 3/15/27 都该算四月
qingming = next((ms for mid, ms in defs if mid == "qingming"), None)
ok(
    "qingming_wraps_years",
    qingming == [4] and all((m % 12 + 1) in (qingming or []) for m in (3, 15, 27)),
    f"清明 months={qingming}，绝对月 3/15/27 都落在它的季节里",
)

# ---------------------------------------------------------------- C 回归层
rv = subprocess.run(
    [("npx.cmd" if os.name == "nt" else "npx"), "vitest", "run", "src/sim/market-season.test.ts", "--no-file-parallelism"],
    cwd=GAME,
    capture_output=True,
    text=True,
    encoding="utf-8",
    errors="replace",
    timeout=300,
)
tail = (rv.stdout or "") + (rv.stderr or "")
passed = re.search(r"Tests\s+(\d+) passed", tail)
ok(
    "season_tests_green",
    rv.returncode == 0,
    f"market-season.test.ts exit={rv.returncode} {passed.group(0) if passed else ''}".strip(),
)

# ---------------------------------------------------------------- 收尾
os.makedirs(OUT, exist_ok=True)
bad = [r for r in results if not r[1]]
for name, good, detail in results:
    print(f"{'ok  ' if good else 'FAIL'} {name:<28} {detail}")
print()
print(f"[ea] {len(results) - len(bad)} / {len(results)} 条通过")
json.dump(
    {
        "batch": "EA'",
        "case": "P627 market season against natural month",
        "results": [{"name": n, "ok": g, "detail": d} for n, g, d in results],
        "summary": {"total": len(results), "passed": len(results) - len(bad)},
        "old_empty_months": [i for i, c in enumerate(old_counts) if c == 0],
        "new_min_markets": min(new_counts),
    },
    open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8"),
    ensure_ascii=False,
    indent=2,
)
sys.exit(0 if not bad else 1)
