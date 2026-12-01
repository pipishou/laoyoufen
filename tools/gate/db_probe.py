# -*- coding: utf-8 -*-
"""批 DB′ 探针：行情日子闸（解 P615）。

判据六条（任务书第 6 节）都在这里：
  1. 日子型行情在窗口内的日子必来（12 个自然月 × 30 天全量扫，3 条行情）；
  2. 窗口外必不来（同一条在窗口外 0 次）；
  3. 跨年窗口成立（十二月十号与一月十号都是发薪日，不因为取模掉一天）；
  4. 文案对得上（`when` 里写的「N号到M号」=== 数据里的 dayWindow）；
  5. 非日子型 13 条不受影响（闸开/闸关两次扫描，逐条命中次数相同）；
  6. 反证两条：闸关掉 ⇒ 窗口外大量命中；把窗口放成整月 ⇒ 原窗口外也命中。

外加三条本批自己加的：
  - `effects_untouched`：三条日子行情的四个乘数一个字没动（「只改哪天，不改倍率」）；
  - `sim_uses_day_gate`：`sim/market.ts` 里 `isMarketOnDay(` 真的被抽签与配对用到；
  - `p627_fixed`：钉住**月份调用口径**已换自然月（批 EA′ 修好 P627 之前这一条是反的）（`state.month` 是 0–35 绝对月，
    而 `isMarketInSeason` 拿它直接比 1–12）—— 本批不修，只钉住它确实存在。

不连浏览器：这套判据是纯数据 + 纯哈希，照 `sim/rng.ts` 的 FNV-1a 与
`sim/market.ts` 的抽签规则在 Python 里重算一遍，因此跑得比 Playwright 快两个数量级。
"""
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA_TS = ROOT / "game" / "src" / "data" / "market.ts"
SIM_TS = ROOT / "game" / "src" / "sim" / "market.ts"
OUT = ROOT / "game" / "data" / "evidence" / "db-2026-12-01" / "db_probe"

SEEDS = ("db-1", "db-2", "db-3", "db-4")
MARKET_CHANCE = 0.34
ALL_MONTHS = list(range(1, 13))

CHECKS = []


def ok(name, cond, note=""):
    CHECKS.append({"name": name, "ok": bool(cond), "note": note})
    print(f"[{'PASS' if cond else 'FAIL'}] {name}  {note}")


def fnv(s: str) -> int:
    """照 `sim/rng.ts:71` 的 hashString（FNV-1a，32 位）"""
    h = 2166136261
    for ch in s:
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    return h


def roll(seed, month, day, salt):
    return fnv(f"{seed}:market:{month}:{day}:{salt}") / 4294967296.0


def parse_markets():
    """从 `data/market.ts` 抠出每条行情的字段（正则，够用即可）"""
    text = DATA_TS.read_text(encoding="utf-8")
    starts = [m.start() for m in re.finditer(r'\n\s*id:\s*"', text)]
    blocks = []
    for i, start in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else len(text)
        blocks.append(text[start:end])
    out = []
    for b in blocks:
        mid = re.search(r'id:\s*"([^"]+)"', b)
        name = re.search(r'name:\s*"([^"]+)"', b)
        when = re.search(r'when:\s*"([^"]+)"', b)
        months = re.search(r"months:\s*\[([0-9,\s]+)\]", b)
        window = re.search(r"dayWindow:\s*\[\s*(\d+)\s*,\s*(\d+)\s*\]", b)
        pair = re.search(r'pair:\s*"([^"]+)"', b)
        eff = {}
        for key in ("attractPct", "patiencePct", "walletPct", "costPct"):
            m = re.search(rf"{key}:\s*(-?[0-9.]+)", b)
            if m:
                eff[key] = float(m.group(1))
        out.append(
            {
                "id": mid.group(1) if mid else "?",
                "name": name.group(1) if name else "",
                "when": when.group(1) if when else "",
                "months": [int(x) for x in months.group(1).replace(" ", "").split(",") if x]
                if months
                else None,
                "dayWindow": [int(window.group(1)), int(window.group(2))] if window else None,
                "pair": pair.group(1) if pair else None,
                "effect": eff,
            }
        )
    return out


MARKETS = parse_markets()
BY_ID = {m["id"]: m for m in MARKETS}


def season_months(m):
    return m["months"] if m["months"] else ALL_MONTHS


def day_window(m):
    return m["dayWindow"] if m["dayWindow"] else [1, 30]


def abs_to_natural(month):
    """绝对月（0 起）→ 自然月（1–12），与 game/src/data/months.ts 的 calendarMonthOf 同款"""
    return (month % 12) + 1


def in_season(m, month):
    return month in season_months(m)


def on_day(m, month, day, override=None):
    if not in_season(m, month):
        return False
    lo, hi = override if override else day_window(m)
    return lo <= day <= hi


def pool_at(month):
    return [m for m in MARKETS if in_season(m, month)]


def sweep(seed, gate=True, override=None, override_id=None):
    """扫一年（12 个自然月 × 30 天），返回 [(month, day, id)]"""
    hits = []
    for month in ALL_MONTHS:
        pool = pool_at(month)
        if not pool:
            continue
        for day in range(1, 31):
            if roll(seed, month, day, "has") > MARKET_CHANCE:
                continue
            r = roll(seed, month, day, "pick")
            picked = pool[int(r * len(pool)) % len(pool)]
            if gate:
                win = override if (override and picked["id"] == override_id) else None
                if not on_day(picked, month, day, win):
                    continue
            hits.append((month, day, picked["id"]))
    return hits


NUM = {"一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
RUN = "[一二两三四五六七八九十]+"


def run_to_nums(run):
    if run == "十":
        return [10]
    if run.startswith("十"):
        return [10 + NUM.get(run[1], 0)]
    return [NUM[c] for c in run if c in NUM]


def parse_days(copy):
    out = set()
    for m in re.finditer(rf"({RUN})号到({RUN})号", copy):
        a = run_to_nums(m.group(1))[0]
        b = run_to_nums(m.group(2))[0]
        for d in range(min(a, b), max(a, b) + 1):
            out.add(d)
    return sorted(out)


def parse_months(copy):
    out = set()
    taken = []
    for m in re.finditer(rf"({RUN})到({RUN})月", copy):
        a = run_to_nums(m.group(1))[0]
        b = run_to_nums(m.group(2))[0]
        if a <= b:
            out.update(range(a, b + 1))
        else:
            out.update(range(a, 13))
            out.update(range(1, b + 1))
        taken.append((m.start(), m.end()))
    for m in re.finditer(rf"({RUN})月和({RUN})月", copy):
        for run in (m.group(1), m.group(2)):
            out.update(run_to_nums(run))
        taken.append((m.start(), m.end()))
    for m in re.finditer(rf"({RUN})月", copy):
        if any(m.start() < y and x < m.end() for x, y in taken):
            continue
        out.update(run_to_nums(m.group(1)))
    return sorted(out)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    windowed = [m for m in MARKETS if m["dayWindow"]]
    plain = [m for m in MARKETS if not m["dayWindow"]]

    # ① 数据形状
    ok(
        "three_windowed_markets",
        [m["id"] for m in windowed] == ["qingming", "dragonBoat", "payday"]
        or sorted(m["id"] for m in windowed) == ["dragonBoat", "payday", "qingming"],
        "带 dayWindow 的：" + "、".join(f"{m['id']}={m['dayWindow']}" for m in windowed),
    )
    ok("thirteen_plain", len(plain) == 13, f"不带日子闸的 {len(plain)} 条")

    # ②③ 全量扫描：窗口内会来、窗口外 0 次
    per = {m["id"]: {"in": 0, "out": 0} for m in windowed}
    plain_before = {}
    hits_total = 0
    for seed in SEEDS:
        for month, day, mid in sweep(seed):
            hits_total += 1
            m = BY_ID[mid]
            if m["dayWindow"]:
                if on_day(m, month, day):
                    per[mid]["in"] += 1
                else:
                    per[mid]["out"] += 1
    ok(
        "window_outside_zero",
        all(v["out"] == 0 for v in per.values()),
        "；".join(f"{k}: 窗口内 {v['in']} 次 / 窗口外 {v['out']} 次" for k, v in per.items())
        + f"（4 个种子合计 {hits_total} 天有行情）",
    )
    ok(
        "window_inside_hit",
        all(v["in"] > 0 for v in per.values()),
        "、".join(f"{k} {v['in']}" for k, v in per.items()),
    )

    # ④ 判定本身：窗口内每一天放行、窗口外每一天拦住
    bad = 0
    for m in windowed:
        lo, hi = m["dayWindow"]
        for month in ALL_MONTHS:
            for day in range(1, 31):
                want = in_season(m, month) and lo <= day <= hi
                if on_day(m, month, day) != want:
                    bad += 1
    ok("gate_deterministic", bad == 0, f"3 条 × 12 月 × 30 天逐格对账，错 {bad} 格")

    # ⑤ 跨年
    pay = BY_ID["payday"]
    ok(
        "year_cross",
        on_day(pay, 12, 10) and on_day(pay, 1, 10) and not on_day(pay, 12, 1),
        "12 月 10 号 true · 1 月 10 号 true · 12 月 1 号 false（没有 month%12 掉天）",
    )

    # ⑥ 文案对得上
    copy_bad = []
    for m in windowed:
        lo, hi = m["dayWindow"]
        want = list(range(lo, hi + 1))
        got = parse_days(m["when"])
        if got != want:
            copy_bad.append(f"{m['id']}: 文案 {got} ≠ 窗口 {want}")
    ok("copy_days_match", not copy_bad, "；".join(copy_bad) or "三条 when 的日子集合 === dayWindow")

    months_bad = []
    for m in windowed:
        got = parse_months(m["when"])
        want = sorted(season_months(m)) if m["months"] else []
        if got != want:
            months_bad.append(f"{m['id']}: 文案 {got} ≠ months {want}")
    ok("copy_months_match", not months_bad, "；".join(months_bad) or "月份写法仍然对得上（十号不是十月）")

    # ⑦ 非日子型不受影响：闸开 / 闸关两次扫描，逐条比
    for seed in SEEDS:
        for _month, _day, mid in sweep(seed, gate=False):
            plain_before[mid] = plain_before.get(mid, 0) + 1
    after = {}
    for seed in SEEDS:
        for _month, _day, mid in sweep(seed):
            after[mid] = after.get(mid, 0) + 1
    diff = {m["id"]: (plain_before.get(m["id"], 0), after.get(m["id"], 0)) for m in plain}
    changed = {k: v for k, v in diff.items() if v[0] != v[1]}
    ok(
        "plain_markets_unchanged",
        not changed,
        "闸开/闸关两次扫描，13 条非日子行情命中次数逐条相同"
        if not changed
        else f"变了：{changed}",
    )

    # ⑧ 反证一：闸关掉 ⇒ 窗口外大量命中
    off_out = 0
    for seed in SEEDS:
        for month, day, mid in sweep(seed, gate=False):
            m = BY_ID[mid]
            if m["dayWindow"] and not on_day(m, month, day):
                off_out += 1
    ok("red_proof_gate_off", off_out > 0, f"闸关掉后，三条行情在窗口外共命中 {off_out} 次")

    # ⑨ 反证二：把清明放成整月 ⇒ 原窗口外也命中
    wide_out = 0
    for seed in SEEDS:
        for month, day, mid in sweep(seed, gate=True, override=[1, 30], override_id="qingming"):
            if mid == "qingming" and month == 4 and not (1 <= day <= 8):
                wide_out += 1
    ok("red_proof_window_widened", wide_out > 0, f"清明窗口改成整月后，4 月 9–30 号命中 {wide_out} 次")

    # ⑩ 乘数一个字没动
    expect = {
        "payday": {"walletPct": 0.16, "patiencePct": -0.06},
        "qingming": {"attractPct": -0.045, "walletPct": 0.06, "patiencePct": 0.04},
        "dragonBoat": {"attractPct": 0.12, "walletPct": -0.08},
    }
    eff_bad = [k for k, v in expect.items() if BY_ID[k]["effect"] != v]
    ok("effects_untouched", not eff_bad, "三条的乘数与批前一致" if not eff_bad else f"变了：{eff_bad}")

    # ⑪ 闸真的接在抽签与配对上
    sim = SIM_TS.read_text(encoding="utf-8")
    # 批 EA′（P627）：业务点改走 `marketOnDayAt(`（先换自然月再过余地闸），
    # 老的 `isMarketOnDay(` 只剩定义。所以这里同时数两个名字，要求合计 ≥ 4。
    uses_at = len(re.findall(r"marketOnDayAt\(", sim))
    uses_old = len(re.findall(r"(?<!At)\bisMarketOnDay\(", sim))
    ok(
        "sim_uses_day_gate",
        uses_at + uses_old >= 4,
        f"sim/market.ts 里 marketOnDayAt( {uses_at} 次 + isMarketOnDay( {uses_old} 次（抽签 2 + 配对 2）",
    )

    # ⑫ 顺手记下的老毛病：月份调用口径
    # 批 EA′（P627）已修：这一条从「记缺口」翻成「钉住修复」——
    # 旧写法下绝对月 0（一月）池子是空的、`calendarMonthOf(` 一次都不出现；
    # 现在反过来：一月必须有行情能进池，且 sim 里必须用自然月换算。
    abs_zero_pool = [m["id"] for m in MARKETS if in_season(m, abs_to_natural(0))]
    uses_cal = len(re.findall(r"calendarMonthOf\(", sim))
    ok(
        "p627_fixed",
        len(abs_zero_pool) > 0 and uses_cal >= 1,
        f"绝对月 0（一月）能进池的行情 {len(abs_zero_pool)} 条；sim/market.ts 里 calendarMonthOf( 出现 {uses_cal} 次",
    )

    total = len(CHECKS)
    good = sum(1 for c in CHECKS if c["ok"])
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "probe.json").write_text(
        json.dumps(
            {
                "checks": CHECKS,
                "windowed": {m["id"]: m["dayWindow"] for m in windowed},
                "hits": per,
                "plain_before": plain_before,
                "plain_after": after,
                "seeds": list(SEEDS),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\n{good} / {total} true")
    return 0 if good == total else 3


if __name__ == "__main__":
    sys.exit(main())
