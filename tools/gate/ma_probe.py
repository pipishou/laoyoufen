# -*- coding: utf-8 -*-
"""批 MA′ 的探针：一口气一个人（P692 / P693 / P694）。

判据分三组：

A 源码与数据（7 条）
  1. every_archetype_two_lines   —— 24 个原型每个 ≥2 句专属，而且每句都在某个池子里
  2. voice_keys_match_table      —— `VOICE_LINES` 的键与 `data/customers.ts` 的原型表逐个对上（不多不少）
  3. pools_double_balanced       —— 六池「句数差 ≤2」且「字数中位数相差 ≤20%」（P692 的两把尺）
  4. voice_rule_single_source    —— `sim/talk.ts` 只有一个 `voicePickOf(`，`talkFor` 与 `giftTalkOf` 都调它（P694）
  5. voice_chance_is_third       —— 那条规则里是 `% 3`，不是「总是」也不是「从不」
  6. entry_counts_synced         —— `game/data/entry-counts.json` 的长对白句 = 池子实际句数（P685 的坑）
  7. kairo_note_present          —— 文件头写清出处：`customers.ts` 的 note 与开罗 `customer.txt` 的一类型一句

B 行为（2 条）
  8. talk_tests_green            —— 一次 vitest 跑 `talk.test.ts`（≥15）与 `talk-gift.test.ts`（≥5）
  9. every_line_reachable        —— 全可达那条断言还在（没有死代码）

C 判别力（4 条，证明上面几条不是恒真）
 10. discriminative_archetype    —— 抹掉两个原型的专属句 ⇒ 判据 1 必红
 11. discriminative_chance       —— 把 `% 3` 改成 `% 1` ⇒ 判据 5 必红
 12. discriminative_median       —— 给某个池塞五句很短的话 ⇒ 字数配平判据必红
 13. econ_untouched              —— 经济四个常量没被动过

产物落 `game/data/evidence/ma-2026-12-04/ma_probe/probe.json`。
"""
import json
import os
import re
import statistics
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")

TALK_TS = os.path.join(GAME, "src", "data", "talk.ts")
SIM_TS = os.path.join(GAME, "src", "sim", "talk.ts")
TEST_TS = os.path.join(GAME, "src", "sim", "talk.test.ts")
GIFT_TEST_TS = os.path.join(GAME, "src", "sim", "talk-gift.test.ts")
CUSTOMERS_TS = os.path.join(GAME, "src", "data", "customers.ts")
COUNTS_JSON = os.path.join(GAME, "data", "entry-counts.json")
BALANCE = os.path.join(GAME, "src", "data", "balance.ts")
MARKET_SIM = os.path.join(GAME, "src", "sim", "market.ts")
OUT = os.path.join(GAME, "data", "evidence", "ma-2026-12-04", "ma_probe")
os.makedirs(OUT, exist_ok=True)

POOL_SPREAD_MAX = 2      # 六池句数最大最小差
CHAR_SPREAD_MAX = 1.20   # 字数中位数最大值 / 最小值
TALK_TESTS_MIN = 15
GIFT_TESTS_MIN = 5

results = []


def ok(name, good, detail):
    results.append((name, bool(good), detail))


def read(path):
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read()


def cjk_len(text):
    return len(re.findall(r"[\u4e00-\u9fff]", text))


# ------------------------------------------------------------------ 解析

def parse_pools(src):
    """→ {poolId: [line, ...]}。按 `id: "x"` 切块，块里 `lines: [ … ]` 是句子。"""
    pools = {}
    for m in re.finditer(r'id:\s*"([a-z]+)"', src):
        pid = m.group(1)
        chunk = src[m.end() : m.end() + 24000]
        lm = re.search(r"lines:\s*\[(.*?)\n    \],", chunk, re.S)
        if not lm:
            continue
        body = lm.group(1)
        lines = re.findall(r'"((?:[^"\\]|\\.)*)"', body)
        if lines:
            pools[pid] = lines
    return pools


def parse_voice(src):
    """→ {archetypeId: [line, ...]}"""
    voice = {}
    vm = re.search(r"export const VOICE_LINES[^{]*\{(.*?)\n\};", src, re.S)
    if not vm:
        return voice
    for am in re.finditer(r"([a-z]+):\s*\[(.*?)\]", vm.group(1), re.S):
        voice[am.group(1)] = re.findall(r'"((?:[^"\\]|\\.)*)"', am.group(2))
    return voice


def archetype_ids(src):
    return re.findall(r'\{\s*id:\s*"([a-z]+)"', src)


def body_of(src, header):
    """取一个函数的函数体（配对花括号），找不到返回空串。"""
    i = src.find(header)
    if i < 0:
        return ""
    j = src.find("{", i)
    if j < 0:
        return ""
    depth = 0
    for k in range(j, len(src)):
        if src[k] == "{":
            depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0:
                return src[j : k + 1]
    return ""


def medians(pools):
    return {pid: statistics.median(cjk_len(ln) for ln in lines) for pid, lines in pools.items()}


def balanced(pools):
    """→ (句数差, 合计, 字数中位数比)。空池按 0 句算。"""
    sizes = [len(v) for v in pools.values()]
    if not sizes:
        return 99, 0, 99.0
    med = medians(pools)
    lo = min(m for m in med.values() if m > 0) if any(m > 0 for m in med.values()) else 0
    hi = max(med.values())
    return max(sizes) - min(sizes), sum(sizes), (hi / lo if lo else 99.0)


def check_archetype_two(pools, voice, ids):
    """判据 1 的纯函数版（判别力也用它）。"""
    all_lines = set(ln for v in pools.values() for ln in v)
    bad = []
    for arch in ids:
        lines = voice.get(arch, [])
        if len(lines) < 2 or any(ln not in all_lines for ln in lines):
            bad.append(arch)
    return (not bad) and len(ids) > 0, bad


def check_single_source(sim_src):
    """判据 4 的纯函数版：一个定义 + 两个调用。"""
    defs = len(re.findall(r"function voicePickOf\(", sim_src))
    calls = len(re.findall(r"voicePickOf\(", sim_src)) - defs
    return defs == 1 and calls >= 2, f"定义 {defs} 处 · 调用 {calls} 处"


def check_chance(sim_src):
    body = body_of(sim_src, "function voicePickOf(")
    return "% 3" in body, body


# ------------------------------------------------------------------ 主流程

talk_src = read(TALK_TS)
sim_src = read(SIM_TS)
test_src = read(TEST_TS)
gift_src = read(GIFT_TEST_TS)
customers_src = read(CUSTOMERS_TS)

pools = parse_pools(talk_src)
voice = parse_voice(talk_src)
ids = archetype_ids(customers_src)

# 1 每原型两句
good, bad = check_archetype_two(pools, voice, ids)
ok(
    "every_archetype_two_lines",
    good,
    f"{len(ids)} 个原型，每个 ≥2 句专属且都在池子里（池子共 {sum(len(v) for v in pools.values())} 句）"
    if good
    else f"这些原型缺专属句或句子不在池子里：{bad}",
)

# 2 键与表对上
ok(
    "voice_keys_match_table",
    sorted(voice.keys()) == sorted(ids),
    f"`VOICE_LINES` 有 {len(voice)} 个键，原型表有 {len(ids)} 个 id —— "
    + ("逐个对上" if sorted(voice.keys()) == sorted(ids) else f"对不上：多 {sorted(set(voice) - set(ids))} 少 {sorted(set(ids) - set(voice))}"),
)

# 3 双配平
spread, total, ratio = balanced(pools)
ok(
    "pools_double_balanced",
    spread <= POOL_SPREAD_MAX and total >= 185 and ratio <= CHAR_SPREAD_MAX,
    f"六池 {dict((k, len(v)) for k, v in pools.items())} · 句数差 {spread}（上限 {POOL_SPREAD_MAX}）· 合计 {total} · "
    f"字数中位数 {dict((k, round(v, 1)) for k, v in medians(pools).items())} · 比 {ratio:.3f}（上限 {CHAR_SPREAD_MAX}）",
)

# 4 单一出处
ok_src, single_detail = check_single_source(sim_src)
ok("voice_rule_single_source", ok_src, f"`sim/talk.ts` 里 `voicePickOf` 的{(' ' + single_detail)}（P694：两场话同一套规则）")

# 5 1/3 的机会
chance_ok, chance_body = check_chance(sim_src)
ok(
    "voice_chance_is_third",
    chance_ok and "def.lines.includes" in chance_body,
    "取专属句的规则是 `hash(key + ':voice') % 3 !== 0 ⇒ 不说`（1/3 说自己的话）"
    if chance_ok
    else "规则里找不到 `% 3` —— 要么总是说、要么从不说",
)

# 6 条目清单
counts = json.load(open(COUNTS_JSON, encoding="utf-8"))
listed = counts.get("长对白句")
ok(
    "entry_counts_synced",
    listed == total,
    f"`entry-counts.json` 写 {listed}，池子实际 {total}" + ("（对得上）" if listed == total else "（P685：台词变了要重跑 `npm run -s gen:server`）"),
)

# 7 出处
header = talk_src[: talk_src.find("export type TalkKind")]
ok(
    "kairo_note_present",
    "customer.txt" in header and "note" in header,
    "文件头写清出处：开罗 `customer.txt` 每个类型一句人设 + 本作 `customers.ts` 的 `note`",
)

# 8/9 行为
def run_vitest(rels):
    proc = subprocess.run(
        ["npx.cmd", "vitest", "run", "--no-file-parallelism", *rels],
        cwd=GAME,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        shell=False,
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    passed = {}
    for m in re.finditer(r"✓\s+src[/\\][^\s(]*[/\\]([\w.-]+\.test\.ts)\s*\((\d+) tests?\)", out):
        passed[m.group(1)] = int(m.group(2))
    return passed, out


per_file, raw = run_vitest(["src/sim/talk.test.ts", "src/sim/talk-gift.test.ts"])
talk_n = per_file.get("talk.test.ts", 0)
gift_n = per_file.get("talk-gift.test.ts", 0)
ok(
    "talk_tests_green",
    talk_n >= TALK_TESTS_MIN and gift_n >= GIFT_TESTS_MIN,
    f"`talk.test.ts` {talk_n} 例（下限 {TALK_TESTS_MIN}）· `talk-gift.test.ts` {gift_n} 例（下限 {GIFT_TESTS_MIN}）",
)
ok(
    "every_line_reachable",
    "全部可达" in gift_src and "死代码" in gift_src,
    "`talk-gift.test.ts` 里「全部可达 —— 没有一句是死代码」那条断言还在",
)

# 10–13 判别力
cut_ids = ids[:2]
cut_pools = dict(pools)
cut_voice = {k: v for k, v in voice.items() if k not in cut_ids}
red_arch, red_bad = check_archetype_two(cut_pools, cut_voice, ids)
ok(
    "discriminative_archetype",
    not red_arch,
    f"抹掉 {cut_ids} 的专属句后 ⇒ 判据 1 变红（缺 {red_bad}）" if not red_arch else "抹掉还是绿的 ⇒ 这条判别力是假的",
)

red_chance, _ = check_chance(sim_src.replace("% 3", "% 1"))
ok(
    "discriminative_chance",
    not red_chance,
    "把 `% 3` 改成 `% 1`（每次都先说自己的话）后 ⇒ 判据 5 变红"
    if not red_chance
    else "改了还是绿的 ⇒ 这条判别力是假的",
)

# 把 queue 池换成 30 句「两个字的话」：句数不变（差仍是 2），只有字数配平该红
fat_pools = dict(pools)
fat_pools["queue"] = ["嗯。", "好。", "得。", "系。", "哦。"] * 6
f_spread, f_total, f_ratio = balanced(fat_pools)
ok(
    "discriminative_median",
    f_ratio > CHAR_SPREAD_MAX and f_spread <= POOL_SPREAD_MAX,
    f"把 `queue` 换成 30 句两个字的话（句数差仍 {f_spread}）后 ⇒ 字数中位数比 {f_ratio:.3f}（上限 {CHAR_SPREAD_MAX}）⇒ 判据 3 变红",
)

econ = read(BALANCE) + read(MARKET_SIM)
econ_bits = ["queueMax: 12", "patienceScale: 1.5", "MARKET_CHANCE = 0.34", "MARKET_CAP = 0.35"]
ok(
    "econ_untouched",
    all(b in econ for b in econ_bits),
    "只改台词与取句、不动经济：" + " / ".join(b for b in econ_bits if b in econ),
)

# ------------------------------------------------------------------ 落盘

passed = sum(1 for _, good, _ in results if good)
payload = {
    "batch": "MA'",
    "slug": "ma-2026-12-04",
    "pools": {k: len(v) for k, v in pools.items()},
    "pool_chars_median": {k: round(v, 1) for k, v in medians(pools).items()},
    "total_lines": total,
    "char_spread_ratio": round(ratio, 4),
    "archetypes": len(ids),
    "voice": {k: len(v) for k, v in voice.items()},
    "talk_tests": talk_n,
    "gift_tests": gift_n,
    "passed": passed,
    "total": len(results),
    "results": [{"name": n, "ok": g, "detail": d} for n, g, d in results],
}
with open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as fh:
    json.dump(payload, fh, ensure_ascii=False, indent=2)

width = max(len(n) for n, _, _ in results)
for name, good, detail in results:
    print(f"{name.ljust(width)}  {'ok  ' if good else 'FAIL'}  {detail}")
print()
print(f"{passed} / {len(results)} passed")
sys.exit(0 if passed == len(results) else 1)
