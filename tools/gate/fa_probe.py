# -*- coding: utf-8 -*-
"""批 FA′ 探针 —— 行情日要自己说出原因（解 P632），并且钉住一条**否掉的修法**。

这一批主窗量了一件统计话：「行情日 2 座档掉三成」。量法换了口径（同一批 playerId、
同一天、同一铺位，只按「这天有没有进店加成」分组），结果：

| 口径 | 行情日 | 平静日 | 差 |
| --- | --- | --- | --- |
| 2 座档，120 个玩家第一天 | 36.37% | 26.68% | +9.69pp |
| 4 座档，同批玩家 | 22.0% | 0.0% | +22.0pp |

顺手试过一个「看起来能解」的修法：行情日排队位 +2（现实里圩日门口多摆两把塑料凳）。
上线量了一遍 —— **卖出去的碗数一个没变**（37.0 → 37.0），走掉的从「队满」改成「等不及」
（q13.2→q9.6 / w8.0→w10.2）。也就是说凳子换的是**记账口径**，不是产能：2 座档接不住的
是人，不是排队位。所以那两把凳子**没有进仓**，下面的判据反过来钉住这件事。

判据分三组：
  A 源码层：日结单在打烊那一刻钉住当天行情（不许界面事后重算）；措辞搬进 `ui/dayNote.ts`；
      只管钱袋子的行情不许进日结；否掉的「凳子补丁」不许悄悄加回来。
  B 行为层：两个新的单元测试文件当判据跑（`day-record-market.test.ts` / `dayNote.test.ts`）。
  C 判别力：把 A 的两条判据拿去喂**故意改坏的样本**，它们必须红。

跑法：
    python -X utf8 tools/gate/fa_probe.py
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
OUT = os.path.join(ROOT, "game", "data", "evidence", "fa-2026-12-02", "fa_probe")

STATE = os.path.join(SIM, "state.ts")
MARKET_SIM = os.path.join(SIM, "market.ts")
CUSTOMER = os.path.join(SIM, "customer.ts")
MARKET_DATA = os.path.join(GAME, "src", "data", "market.ts")
DAY_NOTE = os.path.join(UI, "dayNote.ts")
HUD = os.path.join(UI, "hud.ts")

results: list[tuple[str, bool, str]] = []


def ok(name: str, cond: bool, detail: str = "") -> None:
    results.append((name, bool(cond), detail))


def read(path: str) -> str:
    return open(path, encoding="utf-8").read()


def strip_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"(?m)^\s*//.*$", "", text)


# ---------------------------------------------------------------- A 源码层
def check_record_carries(text: str) -> bool:
    """日结单的字段与写入都在（判据本体，单独成函数是为了能喂坏样本）"""
    src = strip_comments(text)
    has_fields = "marketId?: string;" in src and "pairId?: string;" in src
    has_write = "marketId: marketOf(state)?.id" in src and "pairId: pairedMarketOf(state)?.id" in src
    return has_fields and has_write


state_src = read(STATE)
ok(
    "record_carries_market",
    check_record_carries(state_src),
    "DayRecord 带 marketId/pairId，且 recordDay 用 marketOf/pairedMarketOf 钉住当天那条",
)

note_src = strip_comments(read(DAY_NOTE))
hud_src = strip_comments(read(HUD))
ok(
    "note_module_owns_wording",
    "export function dayNoteOf(" in note_src
    and "export function marketHintOf(" in note_src
    and "function dayNoteOf(" not in hud_src
    and 'from "./dayNote"' in hud_src,
    "措辞在 ui/dayNote.ts（可单测），hud.ts 只递 DayRecord",
)


def check_ignores_wallet_only(text: str) -> bool:
    """钱袋子行情（porkUp / gasUp）不许进日结（判据本体，喂坏样本用）"""
    src = strip_comments(text)
    return "if (attractPct === 0) return null;" in src and "今天${hint.name}" in src


ok(
    "note_ignores_wallet_only",
    check_ignores_wallet_only(note_src),
    "marketHintOf 只认 attractPct，0 就返回 null —— 猪肉起价不解释人来不来",
)

ok(
    "note_gives_an_action",
    "加座或加灶" in note_src and "冷清" in note_src,
    "进店加成那句给动作（加座或加灶），负加成那句说街上冷清",
)

# 否掉的修法不许悄悄回来（这是本批最重要的一条：它看起来解决了，其实只改了记账）
market_src = strip_comments(read(MARKET_SIM))
cust_src = strip_comments(read(CUSTOMER))
ok(
    "no_stool_bandaid",
    "marketQueueBonus" not in market_src
    and "RUSH_STOOLS" not in market_src
    and "marketQueueBonus" not in cust_src,
    "行情日排队位 +2 已量过是否掉的（卖出的碗数不变，只把队满改名叫等不及），不许直接加回来",
)

rush = re.search(r'id: "marketRush"[\s\S]{0,400}?attractPct: ([-\d.]+), patiencePct: ([-\d.]+)', read(MARKET_DATA))
ok(
    "rush_effect_unchanged",
    bool(rush) and rush.group(1) == "0.28" and rush.group(2) == "-0.14",
    f"赶圩日仍是 进店 {rush.group(1) if rush else '?'} / 耐心 {rush.group(2) if rush else '?'}（量尺的前提，别偷偷调松）",
)

# ---------------------------------------------------------------- B 行为层
def run_tests(rel: str, want: int) -> tuple[bool, str]:
    rv = subprocess.run(
        [("npx.cmd" if os.name == "nt" else "npx"), "vitest", "run", rel, "--no-file-parallelism"],
        cwd=GAME,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=420,
    )
    tail = (rv.stdout or "") + (rv.stderr or "")
    m = re.search(r"Tests\s+(\d+) passed", tail)
    n = int(m.group(1)) if m else -1
    # 判据是「别把这几条删了」，不是「一条都不许多」：批 HA′ 给 dayNote / day-record-market
    # 各加了几例，钉死等号会让后批次白白撞红。仓库规矩本来就是「用例数只增不减」，所以取下限。
    return rv.returncode == 0 and n >= want, f"{rel} exit={rv.returncode} 通过 {n} 例（下限 {want}）"


good, detail = run_tests(os.path.join("src", "sim", "day-record-market.test.ts"), 2)
ok("day_record_tests_green", good, detail)

good, detail = run_tests(os.path.join("src", "ui", "dayNote.test.ts"), 12)
ok("day_note_tests_green", good, detail)

# ---------------------------------------------------------------- C 判别力
# 把「钉住当天行情」这条判据喂给去掉 pairId 的坏样本，它必须红
broken_record = state_src.replace("  pairId?: string;", "").replace("    pairId: pairedMarketOf(state)?.id,", "")
ok(
    "discriminative_record",
    check_record_carries(state_src) and not check_record_carries(broken_record),
    "去掉 pairId 之后同一条判据立刻红 —— 它不是恒真",
)

# 把「钱袋子行情不进日结」喂给把 0 改成 999 的坏样本，它必须红
broken_note = note_src.replace("if (attractPct === 0) return null;", "if (attractPct === 999) return null;")
ok(
    "discriminative_wallet",
    check_ignores_wallet_only(note_src) and not check_ignores_wallet_only(broken_note),
    "把 0 改成 999 之后同一条判据立刻红",
)

# ---------------------------------------------------------------- 收尾
os.makedirs(OUT, exist_ok=True)
bad = [r for r in results if not r[1]]
for name, good_, detail in results:
    print(f"{'ok  ' if good_ else 'FAIL'} {name:<26} {detail}")
print()
print(f"[fa] {len(results) - len(bad)} / {len(results)} 条通过")
json.dump(
    {
        "batch": "FA'",
        "case": "P632 rush-day loss says its own reason + the rejected stool patch",
        "results": [{"name": n, "ok": g, "detail": d} for n, g, d in results],
        "summary": {"total": len(results), "passed": len(results) - len(bad)},
        "measurement": {
            "scope": "120 playerIds × day 1, site=stall / alley",
            "stall": {"rush_churn_pct": 36.37, "calm_churn_pct": 26.68, "gap_pp": 9.69},
            "alley": {"rush_churn_pct": 22.0, "calm_churn_pct": 0.0, "gap_pp": 22.0},
            "stool_patch": {
                "stall_rush_churn_pct": 34.61,
                "served_before": 37.0,
                "served_after": 37.0,
                "queue_lost_without": 13.2,
                "queue_lost_with": 9.6,
                "wait_lost_without": 8.0,
                "wait_lost_with": 10.2,
                "verdict": "rejected: 碗数不变，只是把队满改名叫等不及",
            },
        },
    },
    open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8"),
    ensure_ascii=False,
    indent=2,
)
sys.exit(0 if not bad else 1)
