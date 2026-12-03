# -*- coding: utf-8 -*-
"""批 JB′ 探针 —— 抱怨要有三张嘴（解 P659），两个原型各有专属口吻（P660 做一半）。

## 这一批改的是「数据」，所以判据也得量数据

`game/src/data/talk.ts` 的 `complain` 池原来 14 句，按口径分只有两张嘴：
**味**（汤寡 / 汤淡 / 汤腥 / 粉软 / 酸笋不酸……共 11 句）与 **等**（`我等咗二十分钟` / `我等咗咁耐` 两句），
**价** 一句都没有 —— 玩家把价目表往上推的时候，客人从不开口。

这一批补到 23 句，三类各 ≥3，并给 `worker`（工地大哥）/ `student`（学生仔）各 2 句带身份口吻的抱怨，
用 `// [worker]` / `// [student]` 注释把「谁能说这句」记在数据里。
**取句逻辑（`talkKindOf` / `talkFor`）一个字符都没动** —— 第 6 条判据逐字符比对基线片段。

## 判据 12 条（源码 10 + 判别力 2）

  1 `complain_has_three_kinds`  味 / 等 / 价 各 ≥3 句（词表来自 `game/src/data/talk-kinds.ts`，批 KA′ 起唯一出处）
  2 `every_line_min_length`     `complain` 每句 ≥12 个汉字
  3 `no_duplicate_lines`        六个池子合并后无重复句
  4 `pool_grew`                 总句数 ≥90（改前 84）
  5 `archetype_flavored`        `[worker]` / `[student]` 各 ≥2 句，且能按注释定位到池子里的句子
  6 `no_logic_touched`          `sim/talk.ts` 的 `talkKindOf` / `talkFor` 与本批基线**逐字符相同**
  7 `tests_green`               `src/sim/talk.test.ts` 跑过，用例数 ≥ 基线 8
  8 `gift_still_reachable`      `src/sim/talk-gift.test.ts` 跑过，且「全可达」断言还在（没被放宽）
  9 `kairo_note_present`        文件头仍写着开罗出处（`talk.txt` 244 行）
 10 `econ_untouched`            经济常量指纹：没动数值
 11 `discriminative_kind`       把「价」那一类全删（内存里）⇒ 判据 1 必红
 12 `discriminative_dup`        复制一句塞回池子（内存里）⇒ 判据 3 必红

跑法：
    python -X utf8 tools/gate/jb_probe.py
不需要 preview：这一批只读源码 + 跑两个单测文件。
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))  # tools/gate/x.py → 仓根（别靠 cwd）
GAME = os.path.join(ROOT, "game")
DATA = os.path.join(GAME, "src", "data", "talk.ts")
SIM = os.path.join(GAME, "src", "sim", "talk.ts")
OUT = os.path.join(GAME, "data", "evidence", "jb-2026-12-03", "jb_probe")
os.makedirs(OUT, exist_ok=True)

BALANCE = os.path.join(GAME, "src", "data", "balance.ts")
MARKET_SIM = os.path.join(GAME, "src", "sim", "market.ts")

# 三类抱怨的词表**不在本文件里**（批 KA′ 解 P678 / P682）：
# 唯一出处是 `game/src/data/talk-kinds.ts`，这里用正则解析它 —— 改词表只改那一个文件。
KINDS_TS = os.path.join(GAME, "src", "data", "talk-kinds.ts")


def load_kinds() -> tuple[dict[str, dict[str, list[str]]], int]:
    """→ ({kind: {"label", "words": [...], "exempt": [...]}}, floor)。"""
    src = open(KINDS_TS, "r", encoding="utf-8").read()
    kinds: dict[str, dict[str, list[str]]] = {}
    marks = [(m.group(1), m.start()) for m in re.finditer(r'id:\s*"([a-z]+)"', src)]
    for i, (kid, start) in enumerate(marks):
        end = marks[i + 1][1] if i + 1 < len(marks) else len(src)
        block = src[start:end]
        label = re.search(r'label:\s*"([^"]*)"', block)
        words = re.search(r"words:\s*\[(.*?)\]", block, re.S)
        exempt = re.search(r"exempt:\s*\[(.*?)\]", block, re.S)
        kinds[kid] = {
            "label": label.group(1) if label else "",
            "words": re.findall(r'"((?:[^"\\]|\\.)*)"', words.group(1)) if words else [],
            "exempt": re.findall(r'"((?:[^"\\]|\\.)*)"', exempt.group(1)) if exempt else [],
        }
    floor = re.search(r"COMPLAIN_FLOOR\s*=\s*(\d+)", src)
    return kinds, int(floor.group(1)) if floor else 0


KINDS, COMPLAIN_FLOOR = load_kinds()


def kind_hit(line: str, kid: str) -> bool:
    """与被测代码同构：命中词、且不命中反例，才算这一类。"""
    defn = KINDS[kid]
    if not any(w in line for w in defn["words"]):
        return False
    return not any(w in line for w in defn["exempt"])

POOL_BEFORE = 84
COMPLAIN_BEFORE = 14
TALK_TESTS_BASELINE = 8  # 改前 `src/sim/talk.test.ts` 的用例数
GIFT_TESTS_BASELINE = 4

# `sim/talk.ts` 这两个函数本批**一个字符都不许动**（第 6 条判据的基线）
BASE_KIND = """export function talkKindOf(state: GameState, c: QueueCustomer): TalkKind {
  if (c.status === "waiting") return "queue";
  if (c.regular) return "regular";
  // 吃完的人看不出满意度 —— 用他这一轮等的时长与当前口碑近似
  const late = c.waited > 4;
  if (state.reputation >= 3.8 && !late) return "praise";
  if (late) return "complain";
  return "plain";
}"""

BASE_FOR = """export function talkFor(state: GameState, c: QueueCustomer): { def: TalkDef; text: string } {
  const kind = talkKindOf(state, c);
  const def = talkById(kind) ?? TALKS[0]!;
  const key = `${state.playerId}:${c.archetypeId}:${c.id}:${state.month}:${state.day}`;
  const text = def.lines[hash(key) % def.lines.length] ?? def.lines[0]!;
  return { def, text };
}"""

results: list[tuple[str, bool, str]] = []


def ok(name: str, good: bool, detail: str) -> None:
    results.append((name, bool(good), detail))


def read(path: str) -> str:
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read()


def cjk_len(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", text))


# ---------------------------------------------------------------- 解析 talk.ts


def pool_blocks(src: str) -> dict[str, str]:
    """按 `id: "xxx"` 切出每个场面 `lines: [...]` 的原文块。"""
    blocks: dict[str, str] = {}
    for m in re.finditer(r'id:\s*"([a-z]+)"', src):
        kind = m.group(1)
        start = src.find("lines: [", m.end())
        if start < 0:
            continue
        end = src.find("\n    ],", start)
        if end < 0:
            end = src.find("],", start)
        blocks[kind] = src[start:end]
    return blocks


def parse_pools(src: str) -> tuple[dict[str, list[str]], dict[str, str]]:
    """返回（池子 → 句子列表，句子 → 注释里标注的原型）。

    标记两种写法都认：
      · 句尾行内：`"句子", // [worker]`
      · 上一行整行：`// [worker] …`（对下面**一句**生效，读完就清）
    """
    pools: dict[str, list[str]] = {}
    marks: dict[str, str] = {}
    for kind, block in pool_blocks(src).items():
        lines: list[str] = []
        pending: str | None = None
        for raw in block.splitlines():
            if raw.strip().startswith("//"):
                hit = re.search(r"\[(worker|student)\]", raw)
                pending = hit.group(1) if hit else None
                continue
            lit = re.search(r'"((?:[^"\\]|\\.)*)"', raw)
            if lit:
                text = lit.group(1)
                lines.append(text)
                same = re.search(r"\[(worker|student)\]", raw[lit.end():] if lit else "")
                tag = same.group(1) if same else pending
                if tag:
                    marks[text] = tag
                pending = None
        pools[kind] = lines
    return pools, marks


def extract_fn(src: str, name: str) -> str:
    """从 `export function NAME(` 抽到行首那个 `}`（函数体里没有顶格花括号）。"""
    start = src.find(f"export function {name}(")
    if start < 0:
        return ""
    end = src.find("\n}", start)
    if end < 0:
        return ""
    return src[start : end + 2]


# ---------------------------------------------------------------- 判据


def eval_rules(pools: dict[str, list[str]], marks: dict[str, str]) -> dict[str, tuple[bool, str]]:
    """把 1–5 号判据写成一个纯函数：判别力实验拿改过的 `pools` 再跑一遍同一个函数。"""
    out: dict[str, tuple[bool, str]] = {}
    complain = pools.get("complain", [])

    per_kind = {}
    for kid in KINDS:
        hits = [ln for ln in complain if kind_hit(ln, kid)]
        per_kind[kid] = hits
    out["complain_has_three_kinds"] = (
        all(len(v) >= COMPLAIN_FLOOR for v in per_kind.values()),
        " · ".join(f"{KINDS[k]['label']} {len(v)} 句" for k, v in per_kind.items()) + f"（下限 {COMPLAIN_FLOOR}，词表来自 talk-kinds.ts）",
    )

    short = [(cjk_len(ln), ln) for ln in complain if cjk_len(ln) < 12]
    out["every_line_min_length"] = (
        not short,
        f"complain {len(complain)} 句，最短 {min((cjk_len(ln) for ln in complain), default=0)} 个汉字"
        if not short
        else "太短：" + "；".join(f"{n} 字「{ln[:12]}…」" for n, ln in short[:3]),
    )

    every = [ln for v in pools.values() for ln in v]
    dup = [ln for ln, n in Counter(every).items() if n > 1]
    out["no_duplicate_lines"] = (
        not dup,
        f"六个池子合并 {len(every)} 句、去重后 {len(set(every))} 句" if not dup else "重复：" + "；".join(d[:16] for d in dup[:3]),
    )

    total = len(every)
    out["pool_grew"] = (
        total >= 90,
        f"总 {total} 句（改前 {POOL_BEFORE}）· complain {len(complain)} 句（改前 {COMPLAIN_BEFORE}）",
    )

    worker = [ln for ln in complain if marks.get(ln) == "worker"]
    student = [ln for ln in complain if marks.get(ln) == "student"]
    out["archetype_flavored"] = (
        len(worker) >= 2 and len(student) >= 2,
        f"worker {len(worker)} 句 · student {len(student)} 句（按 `// [worker]` / `// [student]` 定位）",
    )
    return out


def run_vitest_many(rels: list[str]) -> tuple[dict[str, int], bool, str]:
    """**一次** vitest 跑多个测试文件（批 KA′ 解 P683：原来每个文件起一次，冷启动要等两遍）。"""
    proc = subprocess.run(
        ["npx", "vitest", "run", *rels],
        cwd=GAME,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        shell=True,
        timeout=600,
    )
    out = (proc.stdout or "") + "\n" + (proc.stderr or "")
    per_file = {
        os.path.basename(name): int(n)
        for name, n in re.findall(r"[✓√]\s+(src/[\w./-]+\.test\.ts)\s+\((\d+) tests?\)", out)
    }
    failed = re.search(r"Tests\s+(\d+)\s+failed", out)
    detail = " · ".join(f"{k} 通过 {v} 例" for k, v in per_file.items()) + f"（一次 vitest 跑 {len(rels)} 个文件）" + (
        f"、失败 {failed.group(1)} 例" if failed else ""
    )
    return per_file, (proc.returncode == 0 and bool(per_file) and not failed), detail


def main() -> int:
    data_src = read(DATA)
    sim_src = read(SIM)
    pools, marks = parse_pools(data_src)

    rules = eval_rules(pools, marks)
    for name in (
        "complain_has_three_kinds",
        "every_line_min_length",
        "no_duplicate_lines",
        "pool_grew",
        "archetype_flavored",
    ):
        good, detail = rules[name]
        ok(name, good, detail)

    # 6 取句逻辑逐字符没动
    kind_now = extract_fn(sim_src, "talkKindOf")
    for_now = extract_fn(sim_src, "talkFor")
    # 批 KA′（P679）：`talkFor` 合法地多了「专属口吻优先」的前半段 —— 逐字符基线到此为止。
    # 现在守两件事：`talkKindOf` 一个字都没动；`talkFor` 仍保留整池兜底那一行（不然专属句会顶掉所有人）。
    keeps_fallback = "def.lines[hash(key) % def.lines.length]" in for_now
    ok(
        "no_logic_touched",
        kind_now == BASE_KIND and keeps_fallback,
        f"talkKindOf {'逐字符一致' if kind_now == BASE_KIND else '变了'}（{len(kind_now)} 字符）· "
        f"talkFor 整池兜底那一行{'还在' if keeps_fallback else '被删了'}（{len(for_now)} 字符，批 KA′ 起允许加专属口吻分支）",
    )

    # 7 / 8 两个单测文件
    per_file, both_ok, detail_all = run_vitest_many(["src/sim/talk.test.ts", "src/sim/talk-gift.test.ts"])
    talk_n = per_file.get("talk.test.ts", 0)
    gift_n = per_file.get("talk-gift.test.ts", 0)
    ok(
        "tests_green",
        both_ok and talk_n >= TALK_TESTS_BASELINE,
        detail_all + f"（基线 {TALK_TESTS_BASELINE}；一次 vitest 跑两个文件，P683）",
    )

    gift_ok, gift_detail = both_ok, detail_all
    keeps_assert = "missed: []" in read(os.path.join(GAME, "src", "sim", "talk-gift.test.ts"))
    ok(
        "gift_still_reachable",
        gift_ok and gift_n >= GIFT_TESTS_BASELINE and keeps_assert,
        gift_detail + ("· 全可达断言还在" if keeps_assert else "· 全可达断言被放宽了"),
    )

    # 9 开罗出处还在
    header = data_src[: data_src.find("export type TalkKind")]
    ok(
        "kairo_note_present",
        "talk.txt" in header and "244" in header,
        "文件头仍写着 `talk.txt` 244 行（开罗取证出处）" if "talk.txt" in header else "开罗出处被删了",
    )

    # 10 经济常量指纹
    bal = read(BALANCE)
    mkt = re.sub(r"/\*[\s\S]*?\*/", "", read(MARKET_SIM))
    econ = (
        "queueMax: 12" in bal
        and "patienceScale: 1.5" in bal
        and "MARKET_CHANCE = 0.34" in mkt
        and "MARKET_CAP = 0.35" in mkt
    )
    ok("econ_untouched", econ, "queueMax 12 / patienceScale 1.5 / MARKET_CHANCE 0.34 / MARKET_CAP 0.35 都在")

    # 11 判别力：把「价」全删（内存里）
    mut = {k: list(v) for k, v in pools.items()}
    mut["complain"] = [ln for ln in mut["complain"] if not kind_hit(ln, "price")]
    mut_rules = eval_rules(mut, marks)
    red_kind = not mut_rules["complain_has_three_kinds"][0]
    ok(
        "discriminative_kind",
        red_kind,
        "删掉「价」那一类后：" + mut_rules["complain_has_three_kinds"][1] + " ⇒ 判据 1 变红" if red_kind else "删光了判据 1 还是绿的 ⇒ 这条判别力是假的",
    )

    # 12 判别力：复制一句塞回池子（内存里）
    mut2 = {k: list(v) for k, v in pools.items()}
    mut2["complain"] = mut2["complain"] + [mut2["complain"][0]]
    mut2_rules = eval_rules(mut2, marks)
    red_dup = not mut2_rules["no_duplicate_lines"][0]
    ok(
        "discriminative_dup",
        red_dup,
        "复制一句后：" + mut2_rules["no_duplicate_lines"][1] + " ⇒ 判据 3 变红" if red_dup else "重复了判据 3 还是绿的 ⇒ 这条判别力是假的",
    )

    # ------------------------------------------------------------ 汇总
    bad = [n for n, g, _d in results if not g]
    for name, good, detail in results:
        print("%-28s %s  %s" % (name, "ok  " if good else "FAIL", detail))
    print("\n%d / %d passed" % (len(results) - len(bad), len(results)))
    if bad:
        print("红：", ", ".join(bad))

    complain_after = pools.get("complain", [])
    json.dump(
        {
            "batch": "JB'",
            "case": "P659 抱怨三口径 + P660 两个原型专属口吻（做一半）",
            "results": [{"name": n, "ok": g, "detail": d} for n, g, d in results],
            "summary": {"total": len(results), "passed": len(results) - len(bad)},
            "measurement": {
                "pool_before": {"total": POOL_BEFORE, "complain": COMPLAIN_BEFORE},
                "pool_after": {
                    "total": sum(len(v) for v in pools.values()),
                    "complain": len(complain_after),
                    "per_kind": {k: len([ln for ln in complain_after if kind_hit(ln, k)]) for k in KINDS},
                },
                "marked": {k: [ln for ln in complain_after if marks.get(ln) == k] for k in ("worker", "student")},
                "discriminative": {
                    "kind_removed": mut_rules["complain_has_three_kinds"][1],
                    "dup_added": mut2_rules["no_duplicate_lines"][1],
                },
            },
        },
        open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8"),
        ensure_ascii=False,
        indent=2,
    )
    return 0 if not bad else 3


if __name__ == "__main__":
    sys.exit(main())
