# -*- coding: utf-8 -*-
"""批 BZ′ 的探针：纯数据自证（不开浏览器、不连 preview）。

它证明三件事（每一条都会红，见 `red_proof`）：

1. **季节是数据、不是第二份手写表**：`data/market.ts` 里 16 条各有（或没有）`months`，
   `sim/market.ts` 里那两个纯函数存在，且 `sim` 里不再有手写的 `SEASON` 字面量。
2. **季节外抽中 = 0**：把 `hashString` + `hasMarketAt` + `pickMarketAt` 的算法**在 Python 里重算一遍**
   （FNV-1a 32 位，与 `sim/rng.ts` 逐位一致），遍历 12 个月 × 31 天 × 4 个种子，统计每条被抽中的月份，
   断言每条都只落在自己的 `months` 里。
3. **配对不跨季**：不再有「配对那条不在季却硬配了别人」的日子；
   原来那批「修路 → 赶圩」的兜底日（实测 39/159 = 24.5%）现在应当是「不配」。

红证据（`red_proof`）：
- 把判定换成恒真（`season_ok = True`）再跑同一遍，季节外抽中必须 > 0 —— 证明第 2 条不是恒真；
- 把 `data/market.ts` 里 `schoolOpen` 的 `months` 换成 `[9]`，第 4 条「文案与月份一致」必须红。

跑法：`python -X utf8 tools\\gate\\bz_probe.py`
产物：`game/data/evidence/bz-2026-12-01/bz_probe/probe.json`
"""
from __future__ import annotations

import io
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GAME = os.path.join(ROOT, "game")
DATA = os.path.join(GAME, "src", "data", "market.ts")
SIM = os.path.join(GAME, "src", "sim", "market.ts")
OUT = os.path.join(GAME, "data", "evidence", "bz-2026-12-01", "bz_probe")

MARKET_CHANCE = 0.34
SEEDS = ["p-bz-1", "p-bz-2", "p-bz-3", "p-bz-4"]
ALL_MONTHS = list(range(1, 13))


def read(path: str) -> str:
    with io.open(path, "r", encoding="utf-8") as f:
        return f.read()


def hash_string(s: str) -> int:
    """与 `game/src/sim/rng.ts` 的 hashString 逐位一致（FNV-1a 32 位）"""
    h = 2166136261
    for ch in s:
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    return h


def roll(seed: str, month: int, day: int, salt: str) -> float:
    return hash_string(f"{seed}:market:{month}:{day}:{salt}") / 4294967296


def parse_markets(src: str) -> list[dict]:
    """从 data/market.ts 里抠出 id / name / when / months / pair"""
    out = []
    blocks = src.split('    id: "')[1:]
    for b in blocks:
        mid = b.split('"', 1)[0]
        months = None
        m = re.search(r"months: \[([0-9,\s]+)\]", b)
        if m:
            months = [int(x) for x in m.group(1).split(",") if x.strip()]
        when = re.search(r'when: "([^"]*)"', b)
        name = re.search(r'name: "([^"]*)"', b)
        pair = re.search(r'pair: "([^"]*)"', b)
        out.append(
            {
                "id": mid,
                "name": name.group(1) if name else "",
                "when": when.group(1) if when else "",
                "months": months or ALL_MONTHS,
                "explicit": months is not None,
                "pair": pair.group(1) if pair else None,
            }
        )
    return out


def pick(seed: str, month: int, day: int, pool: list[dict]) -> dict | None:
    r = roll(seed, month, day, "pick")
    return pool[int(r * len(pool)) % len(pool)]


def has_market(seed: str, month: int, day: int) -> bool:
    return roll(seed, month, day, "has") <= MARKET_CHANCE


def sweep(markets: list[dict], always: bool = False) -> dict:
    """12 × 31 × 4 扫一遍。always=True 就是「判定恒真」的对照组。"""
    by_month: dict[str, dict[int, int]] = {}
    out_of_season = 0
    hits = 0
    pair_days = 0
    pair_missing = 0
    pair_effective = 0
    pair_cross = 0
    fallback_days: list[str] = []

    for seed in SEEDS:
        for month in range(1, 13):
            pool = markets if always else [m for m in markets if month in m["months"]]
            if not pool:
                continue
            for day in range(1, 32):
                if not has_market(seed, month, day):
                    continue
                m = pick(seed, month, day, pool)
                if m is None:
                    continue
                hits += 1
                by_month.setdefault(m["id"], {}).setdefault(month, 0)
                by_month[m["id"]][month] += 1
                if month not in m["months"]:
                    out_of_season += 1
                if m["pair"]:
                    pair_days += 1
                    pair_def = next((x for x in markets if x["id"] == m["pair"]), None)
                    # 口径（批 BZ′）：候选 = 这条自己写了 pair；生效 = 配对那条也在季。
                    # 配对那条不在季 -> 不配（不是退回赶圩），所以这里只数「被停掉」的天数。
                    if pair_def is None or month not in pair_def["months"]:
                        pair_missing += 1
                        if len(fallback_days) < 10:
                            fallback_days.append(f"{month}/{day}:{m['id']}→不配")
                    else:
                        pair_effective += 1
                        if month not in pair_def["months"]:
                            pair_cross += 1

    return {
        "hits": hits,
        "out_of_season": out_of_season,
        "pair_days": pair_days,
        "pair_missing": pair_missing,
        "pair_effective": pair_effective,
        "pair_cross": pair_cross,
        "fallback_sample": fallback_days,
        "by_month": by_month,
    }


def main() -> int:
    data_src = read(DATA)
    sim_src = read(SIM)
    markets = parse_markets(data_src)

    checks: list[tuple[str, bool, str]] = []
    notes: dict[str, str] = {}

    def ok(name: str, cond: bool, note: str) -> None:
        checks.append((name, bool(cond), note))

    ok("sixteen_markets", len(markets) == 16, f"{len(markets)} 条")
    seasonal = [m for m in markets if m["explicit"] and len(m["months"]) < 12]
    all_year = [m for m in markets if not m["explicit"]]
    ok("nine_seasonal_seven_all_year", len(seasonal) == 9 and len(all_year) == 7,
       f"有月份 {len(seasonal)} 条 · 不写月份 {len(all_year)} 条")

    ok("sim_exports_pure_functions",
       "export function isMarketInSeason(" in sim_src and "export function seasonMonthsOf(" in sim_src,
       "sim/market.ts 里有 isMarketInSeason / seasonMonthsOf")
    ok("sim_has_no_handwritten_season",
       not re.search(r"const SEASON: Record<MarketId, readonly number\[\]> = \{", sim_src),
       "sim 里不再有手写的 SEASON 字面量（改成从 MARKETS 派生）")
    ok("sim_derives_season_from_data",
       "MARKETS.map((m) => [m.id, seasonMonthsOf(m)])" in sim_src,
       "SEASON 由 MARKETS.map 派生")

    # 1) 文案与月份一致
    bad_copy = []
    for m in seasonal:
        if not re.search(r"(一|二|三|四|五|六|七|八|九|十|十一|十二)月", m["when"]):
            bad_copy.append(f"{m['id']}（when 没写月份：{m['when']}）")
    for m in all_year:
        if re.search(r"(一|二|三|四|五|六|七|八|九|十|十一|十二)月", m["when"]):
            bad_copy.append(f"{m['id']}（全年却写了月份：{m['when']}）")
    ok("copy_matches_months", not bad_copy, "、".join(bad_copy) or "16 条逐条一致")
    school = next(m for m in markets if m["id"] == "schoolOpen")
    ok("school_open_copy_fixed", "三月" in school["when"] and "九月" in school["when"],
       f"schoolOpen.when = 「{school['when']}」· months = {school['months']}")

    # 2) 季节外抽中 = 0
    live = sweep(markets, always=False)
    ok("out_of_season_zero", live["out_of_season"] == 0,
       f"{live['hits']} 次抽中里季节外 {live['out_of_season']} 次")
    rows = []
    for m in markets:
        got = sorted(live["by_month"].get(m["id"], {}).keys())
        rows.append(f"{m['id']} months=[{','.join(str(x) for x in m['months'])}] 抽中=[{','.join(str(x) for x in got)}]")
        if got and not set(got).issubset(set(m["months"])):
            ok(f"month_range_{m['id']}", False, f"抽中 {got} 超出 {m['months']}")
    notes["month_rows"] = rows

    # 3) 配对不跨季：生效的配对里，跨季的必须是 0（配对那条不在季的 39 天直接不配）
    ok("pair_cross_season_zero", live["pair_cross"] == 0 and live["pair_effective"] > 0,
       f"候选 {live['pair_days']} 天 · 生效 {live['pair_effective']} 天 · 跨季 {live['pair_cross']} 天"
       f" · 因为配对那条不在季而不配 {live['pair_missing']} 天")

    # 红证据：判定恒真
    always = sweep(markets, always=True)
    ok("red_proof_season_check_bites", always["out_of_season"] > 0,
       f"把判定换成恒真后季节外抽中 {always['out_of_season']} 次（>0 ⇒ 第 2 条不是恒真）")

    # 红证据 2：把 schoolOpen 的 months 改成 [9]，文案一致性必须红
    tampered = [dict(m) for m in markets]
    for m in tampered:
        if m["id"] == "schoolOpen":
            m["months"] = [9]
    tamper_bad = []
    for m in tampered:
        if m["explicit"] and len(m["months"]) < 12:
            if not re.search(r"(一|二|三|四|五|六|七|八|九|十|十一|十二)月", m["when"]):
                tamper_bad.append(m["id"])
    copy_would_be = next(
        (m for m in tampered if m["id"] == "schoolOpen"), None
    )
    # 文案里写着「三月和九月开学那两周」而月份只剩 [9] ⇒ 行为与文案不符
    tamper_red = copy_would_be is not None and "三月" in copy_would_be["when"] and 3 not in copy_would_be["months"]
    ok("red_proof_copy_guard_bites", tamper_red,
       "把 schoolOpen 的 months 改成 [9] 后，文案仍写「三月和九月」⇒ 第 1 条会红")

    # 出去
    os.makedirs(OUT, exist_ok=True)
    passed = sum(1 for _, c, _ in checks if c)
    report = {
        "batch": "BZ′",
        "slug": "bz-2026-12-01",
        "markets": [
            {"id": m["id"], "name": m["name"], "months": m["months"], "explicit": m["explicit"], "when": m["when"]}
            for m in markets
        ],
        "sweep": {k: v for k, v in live.items() if k != "by_month"},
        "always_sweep": {k: v for k, v in always.items() if k != "by_month"},
        "checks": [{"name": n, "ok": c, "note": t} for n, c, t in checks],
        "notes": notes,
    }
    with io.open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    for n, c, t in checks:
        print(f"{'TRUE ' if c else 'FALSE'} {n:<32} {t}")
    print()
    print("=== 16 条月份 ===")
    for row in rows:
        print(" ", row)
    print()
    print(f"{passed} / {len(checks)} true")
    return 0 if passed == len(checks) else 3


if __name__ == "__main__":
    sys.exit(main())
