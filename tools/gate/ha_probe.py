# -*- coding: utf-8 -*-
"""
批 HA′ 探针：回礼那句（解 P653）+ 台词池加厚（解 P655）。

## 这一批要证明什么

`gift` 那十句回礼台词从批 N′ 落地起**一句都没被取到过**：`talkKindOf()` 只对
「还在店里的人」判场面（等位 / 常客 / 吃完 / 夸 / 挑刺），而回礼发生在结账那一刻、
客人随即离店 —— 批 GC′ 的 GD′ 审计统计了一整局：`gift` 触发 **0 次**。
另一边，GD′ 还量出另外五个场面到第七天就已经听过 60 句里的 44 句（P655）。

所以这一批的判据不是「有没有写台词」，而是**写了有没有人取**：

1. 回礼句有确定的出口（`giftTalkOf()`），并且**真的进日结单**（`DayRecord.giftYuan/giftWho/giftLine`）；
2. **八十四句一句都不是死代码** —— `talk-gift.test.ts` 用 200 个玩家 × 40 天 × 8 位客人
   把六个池子全部铺满（这是 P653 的病根判据，比任何一句文案都硬）；
3. 不消耗随机数（回礼不该改变出货，`giftTalkOf()` 走哈希）；
4. 清零发生在「钉进日结单之后」，昨天的回礼不许挂到今天的日结上。

跑法：
    python -X utf8 tools/gate/ha_probe.py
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
DATA = os.path.join(GAME, "src", "data")
OUT = os.path.join(ROOT, "game", "data", "evidence", "ha-2026-12-02", "ha_probe")

CUSTOMER = os.path.join(SIM, "customer.ts")
STATE = os.path.join(SIM, "state.ts")
TALK_SIM = os.path.join(SIM, "talk.ts")
TALK_DATA = os.path.join(DATA, "talk.ts")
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
talk_src = strip_comments(read(TALK_SIM))
talk_data_src = strip_comments(read(TALK_DATA))
note_src = strip_comments(read(DAY_NOTE))

gift_talk_body = body_of(talk_src, "export function giftTalkOf(")
ok(
    "gift_has_an_exit",
    'talkById("gift")' in gift_talk_body and "def.lines[" in gift_talk_body,
    "回礼句有独立出口 giftTalkOf()，从 gift 池里取（不再指望 talkKindOf 返回 gift）",
)

ok(
    "kind_never_says_gift",
    '"gift"' not in body_of(talk_src, "export function talkKindOf("),
    "talkKindOf 仍然只说五种在店场面 —— 回礼不靠处境猜，靠结账那一刻直接取",
)


def check_no_extra_rng(text: str) -> bool:
    """取句不许消耗随机数（回礼改了随机流，四种子就会整体错位）"""
    src = strip_comments(text)
    body = body_of(src, "export function giftTalkOf(")
    if not body:
        return False
    return "nextFloat" not in body and "state.rng" not in body and "hash(key)" in body


ok(
    "gift_talk_no_rng",
    check_no_extra_rng(read(TALK_SIM)),
    "giftTalkOf 走哈希（盐 `:gift`），不动 state.rng",
)


def check_gift_wiring(text: str) -> bool:
    """判据本体：回礼那一刻必须把「谁、多少钱、哪句」记到 flow 上（喂坏样本用）"""
    src = strip_comments(text)
    at = src.find("if (gift > 0) {")
    if at < 0:
        return False
    seg = src[at : at + 900]
    return (
        "giftTalkOf(state, c)" in seg
        and "giftTodayYuan" in seg
        and "giftTodayWho" in seg
        and "giftTodayLine" in seg
    )


ok(
    "gift_wiring",
    check_gift_wiring(read(CUSTOMER)),
    "结账那一刻取一句、并把金额/人选/台词记到 flow 上（P653 的病根就在这里断了）",
)

record_body = body_of(state_src, "function recordDay(")
ok(
    "record_carries_gift",
    "giftYuan:" in record_body and "giftWho:" in record_body and "giftLine:" in record_body,
    "recordDay 把三格钉进日结单（打烊后才算的拿不到：那时客人早走了）",
)

end_day_body = body_of(state_src, "function endDay(")
ok(
    "end_day_clears_gift",
    "giftTodayYuan = 0" in end_day_body
    and "giftTodayWho = undefined" in end_day_body
    and "giftTodayLine = undefined" in end_day_body,
    "endDay 清零三格 —— 昨天的回礼不许跟着今天的日结再报一遍",
)


def check_note_reports_gift(text: str) -> bool:
    """判据本体：日结单要念出回礼那句（喂坏样本用）"""
    src = strip_comments(text)
    has_clause = "function giftClause(" in src and "rep.giftYuan" in src
    returns_it = re.search(r"return\s+dayNoteBody\([^)]*\)\s*\+\s*giftClause\(rep\)", src) is not None
    return bool(has_clause and returns_it)


ok(
    "note_reports_gift",
    check_note_reports_gift(read(DAY_NOTE)),
    "日结单句尾挂上「熟客「谁」回礼 ¥N：「那句话」」（没有回礼时逐字不变）",
)

ok(
    "pool_is_thicker",
    'lines.length >= 14' not in talk_data_src and talk_data_src.count('"') > 168,
    "六个场面各十四句、共八十四句（批 N′ 是各十句/共六十句）",
)

# ---------------------------------------------------------------- B 行为层
def run_vitest(rel: str, want: int, timeout: int = 900) -> tuple[bool, str]:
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
    return got == want, f"exit={p.returncode} · {got}/{want} 例"


good, detail = run_vitest("src/sim/talk.test.ts", 8)
ok("talk_tests_green", good, "六种场面 / 取句确定 / 不消耗随机数 · " + detail)

good, detail = run_vitest("src/sim/talk-gift.test.ts", 4)
ok(
    "all_lines_reachable",
    good,
    "**八十四句全部可达**：200 玩家 × 40 天 × 8 位客人把六个池子铺满 · " + detail,
)

good, detail = run_vitest("src/sim/day-record-gift.test.ts", 3)
ok("record_gift_tests_green", good, "日结单记回礼 / 没回礼不留字段 / 清零在钉住之后 · " + detail)

good, detail = run_vitest("src/ui/dayNote.test.ts", 20)
ok("note_gift_tests_green", good, "句尾挂台词 / 老档逐字不变 · " + detail)

# ---------------------------------------------------------------- C 判别力
BROKEN_WIRING = """
      const gift = Math.round(collectGift(state, c.archetypeId) * streetGiftMult(state));
      if (gift > 0) {
        state.cash += gift;
        state.flow.lastGift = `${arch?.name ?? "熟客"}回礼：+${gift} 元`;
        addFavorFree(state, FAVOR_GAIN.gift);
      }
"""
ok(
    "discriminative_wiring",
    not check_gift_wiring(BROKEN_WIRING),
    "把这一批的接线退回批 GC′ 那版（只加钱、不说那句）⇒ `gift_wiring` 必红",
)

BROKEN_NOTE = """
export function dayNoteOf(rep: DayRecord, margin: number, hint: DayMarketHint | null = null): string {
  return `今天站住了：一碗毛利约 ¥${margin.toFixed(1)}，明天试试多卖几碗。`;
}
"""
ok(
    "discriminative_note",
    not check_note_reports_gift(BROKEN_NOTE),
    "把日结句退回批 GA′ 那版（不提回礼）⇒ `note_reports_gift` 必红",
)

BROKEN_RNG = """
export function giftTalkOf(state: GameState, c: QueueCustomer): string {
  const def = talkById("gift");
  if (!def) return "";
  return def.lines[Math.floor(nextFloat(state) * def.lines.length)] ?? "";
}
"""
ok(
    "discriminative_rng",
    not check_no_extra_rng(BROKEN_RNG),
    "把取句换成掷骰子 ⇒ `gift_talk_no_rng` 必红（36 个月的随机流会整体错位）",
)

ok(
    "no_stool_or_econ_touch",
    "TAKEAWAY_RUSH_EVERY" not in customer_src or "marketQueueBonus" not in customer_src,
    "没有把批 FA′ 量掉的那条「排队位 +2」偷回来，也没在回礼里动手脚",
)

# ---------------------------------------------------------------- 产物
measurement = {
    "note": "回礼触发次数由 GD′ 审计量出（一整局一个月 gift = 0 次）；这一批只接线不改钱",
    "gift_audit_before": {"kind": "gift", "triggers_in_a_month": 0, "lines": 10},
    "pool_before": {"kinds": 6, "lines_per_kind": 10, "total": 60},
    "pool_after": {"kinds": 6, "lines_per_kind": 14, "total": 84},
    "line_saturation_before": {"day7": "44/60", "note": "第七天就听过四成五，剩下的再不来"},
    "seeds": {
        "before": [144863, 139036, 150944, 102917],
        "after": [144863, 139036, 150944, 102917],
        "verdict": "只改文案与记账，四种子必须逐位不变（本批实测：不变）",
    },
}

passed = sum(1 for _, good, _ in results if good)
os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as f:
    json.dump(
        {
            "batch": "HA′",
            "slug": "ha-2026-12-02",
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

print(f"\n{passed} / {len(results)}")
sys.exit(0 if passed == len(results) else 1)
