# -*- coding: utf-8 -*-
"""批 OA2′ 的探针：「等不及」那一支说什么（P730）+ 扩建第几步（P727）。

为什么要有这一条：
- **P730** 打烊单的「等不及」支原来只到「出碗慢的时候，人站着就烦」就没了，什么动作都不给。
  可是「加灶」这个直觉在**本作里是错的** —— 量尺（216 天、2/6/10 座三种店）显示：
  流失 > 三成的 142 天里 `wait` 当主因 **0 天**，`capacityOf().tight` 分布是
  `{"seats": 120, "demand": 22}`；灶那道闸一天能出 **360 碗**、2 座只坐得下 **33 碗**。
  座位加到 24 / 30 / 40 座（96 天）流失干脆全在 30% 以下，`wait` 依旧没当过主因。
  ⇒ 批 OA2′ 当时的判据是「升一档真能多卖一碗时才提灶」；批 MB3′ 用终局矩阵（24 格：
  座 15–30 × 产能 200–900）证明那句话**一整局也用不上** —— 灶增益 ≥ 1 的格子里
  `tight` 全是 `demand`，升灶多出来的 33–80 碗一碗也卖不出去。所以判据反过来：
  **「今天卡在灶上」必须不存在**，改成「座位真能多卖」（带两个读数）与
  「街上就这么多人」（`demandBlocked`）两档。开罗的口径同向（`help.txt`：煮技决定一次能下几碗、
  服务决定一次能端几碗、香り只管排队时间）—— 三件事分开说，不混成一句「升级灶」。
- **P727** 打烊单只说「下一档」，不说第几步；开罗 `rank.txt` 的 17 条奖励里
  `Ramen Hall Expansion` 出现 7 次 —— 进度感靠反复小步给，靠的正是「还差几步」看得见。

判据分四组（14 条）：

A 源码（7 条）
  1. p730_wait_branch_has_clause —— `dayNote.ts` 的 wait 支挂 `waitClause(expand, wait)`，
                                    queue 支仍只挂 `expandClause(expand)`（两件事不互相顶掉）
  2. p732_no_stove_advice      —— 批 MB3′ 起：「今天卡在灶上」与 `stoveHintOf()` **都不许存在**，
                                    取而代之是 `if (wait.seatGain >= 1)` 与 `if (wait.demandBlocked)`
                                    两档（终局矩阵里灶增益 ≥ 1 的格子 `tight` 全是 `demand`，
                                    多出来的 33–80 碗一碗也卖不出去）
  3. p730_ceiling_words          —— 座位档带两个读数（灶一天能出 / 座位只坐得下）+「加座比加灶管用」；
                                    天花板档写「街上今晚就这么些人」+「添什么都不多卖」
  4. p727_step_in_clause         —— `expandClause()` 里出现「第 ${expand.step}/${expand.steps} 步」
  5. p727_hint_fills_step        —— `expandHintOf()` 里 `step: expansionLevel(state) + 1` 与
                                    `steps: EXPANSION_ORDER.length`，两个 import 都在
  6. hud_passes_wait_hint        —— `hud.ts` 把 `waitHintOf(s)` 递进 `dayNoteOf`
  7. no_brand_in_copy            —— `dayNote.ts` / `hud.ts` 的玩家可见文案没有别的作品名

B 行为（3 条）
  8. day_note_tests_green        —— `src/ui/dayNote.test.ts`（≥32 例）
  9. expansion_tests_green       —— `src/sim/expansion-free.test.ts`（≥15 例，跨批不退化）
 10. premise_on_model           —— `dayNote.test.ts` 里那条「2 座的小店灶不是那道闸」的断言在
                                   （P730 那句「加座比加灶管用」的依据被钉在模型上，不是钉在印象里）

C 判别力（3 条，证明上面几条不是恒真）
 11. discriminative_wait_removed —— 把 `waitClause(expand, wait)` 摘掉 ⇒ 判据 1 必红
 12. discriminative_stove_back   —— 把「今天卡在灶上」那句塞回 `waitClause` ⇒ 判据 2 必红
 13. discriminative_step_removed —— 把「（第 … 步）」摘掉 ⇒ 判据 4 必红

D 数值（1 条）
 14. econ_untouched              —— `queueMax: 12` / `patienceScale: 1.5` /
                                   `MARKET_CHANCE = 0.34` / `MARKET_CAP = 0.35` 四个常量原样

产物落 `game/data/evidence/oa2-2026-12-04/oa2_probe/probe.json`。
"""
import json
import os
import re
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")

NOTE_TS = os.path.join(GAME, "src", "ui", "dayNote.ts")
WORDS_TS = os.path.join(GAME, "src", "data", "bottleneck-words.ts")
HUD_TS = os.path.join(GAME, "src", "ui", "hud.ts")
NOTE_TEST = "src/ui/dayNote.test.ts"
EXP_TEST = "src/sim/expansion-free.test.ts"
BALANCE = os.path.join(GAME, "src", "data", "balance.ts")
MARKET_SIM = os.path.join(GAME, "src", "sim", "market.ts")
OUT = os.path.join(GAME, "data", "evidence", "oa2-2026-12-04", "oa2_probe")
os.makedirs(OUT, exist_ok=True)

NOTE_TESTS_MIN = 32
EXP_TESTS_MIN = 15

BANNED = re.compile(r"ramen|ラーメン|kairosoft|kairo|开罗|rank\s*bonus", re.IGNORECASE)
STRING_LIT = re.compile(r'"([^"\\]|\\.)*"|\'([^\'\\]|\\.)*\'|`[^`]*`')
BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
DEV_NOTE = re.compile(r"devNote\([^()]*\)")

results = []


def ok(name, good, detail, raw=None):
    results.append({"name": name, "passed": bool(good), "detail": detail})
    if raw is not None:
        results[-1]["raw"] = raw
    print(("PASS " if good else "FAIL ") + name + "  " + detail)


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def strip_line_comment(src):
    out = []
    for line in src.splitlines():
        cut = line.find("//")
        out.append(line if cut < 0 else line[:cut])
    return "\n".join(out)


def strip_comments(src):
    return strip_line_comment(BLOCK_COMMENT.sub("", src))


def body_of(src, signature):
    start = src.find(signature)
    if start < 0:
        return ""
    nxt = src.find("\nexport ", start + len(signature))
    return src[start:] if nxt < 0 else src[start:nxt]


# ------------------------------------------------------------------ A 源码判据

def check_wait_branch(src):
    """判据 1：wait 支挂 waitClause，queue 支挂 expandClause。"""
    body = body_of(src, "function dayNoteBody(")
    wait = "waitClause(expand, wait)" in body
    queue = "expandClause(expand)" in body
    # queue 那一行不该同时挂 waitClause
    queue_line = next((ln for ln in body.splitlines() if 'top === "queue"' in ln), "")
    clean = "waitClause" not in queue_line
    return wait and queue and clean, "wait 支有 waitClause=%s · queue 支有 expandClause=%s · queue 行没混进 waitClause=%s" % (
        wait,
        queue,
        clean,
    )


def check_no_stove_advice(src):
    """判据 2（批 MB3′ 改写）：不再劝人升灶，改成「座位真能多卖 / 街上人不够」三档。

    批 OA2′ 的写法是「灶增益 ≥ 1 才提灶」——批 MB3′ 把 24 格终局矩阵摆上桌之后发现：
    灶增益 ≥ 1 的格子里 `tight` 全是 `demand`，多出来的 33–80 碗一碗也卖不出去。
    所以判据反过来了：**「今天卡在灶上」必须消失**，取而代之的是座位档与「街上就这么多人」档。
    """
    wait = body_of(src, "function waitClause(")
    code = strip_comments(src)  # 注释里可以写「上一批那句是什么」，玩家看不到
    gone = "今天卡在灶上" not in code and "export function stoveHintOf(" not in code
    seat_tier = "if (wait.seatGain >= 1)" in wait
    demand_tier = "if (wait.demandBlocked)" in wait
    return gone and seat_tier and demand_tier, (
        "灶那句已从代码里删掉=%s · 有座位档=%s · 有『街上就这么多人』档=%s" % (gone, seat_tier, demand_tier)
    )


def check_ceiling_words(src, words_src=""):
    """判据 3（批 MB3′ 改写）：座位档带两个读数；天花板档直说街上就这么多人。

    批 MB3′ 合并后（P733 / P737）：两句**骨架**搬去了唯一出处
    `game/src/data/bottleneck-words.ts` 的 `night` 语体，`dayNote.ts` 只留两个读数与尾巴。
    所以这里两边都认 —— 找得到就算，但**必须能找到**（骨架没了照样红）。
    """
    body = body_of(src, "function waitClause(")
    both = body + "\n" + words_src
    stove_ceil = "灶一天能出" in body
    seat_ceil = "座位只坐得下" in body
    advice = "加座比加灶管用" in both
    demand = "街上今晚就这么些人" in both and "添什么都不多卖" in body
    sourced = 'stoveNotBindingWords("night")' in body and 'demandBlockedWords("night")' in body
    return stove_ceil and seat_ceil and advice and demand and sourced, (
        "灶读数=%s · 座位读数=%s · 建议=%s · 天花板档=%s · 取自唯一出处=%s"
        % (stove_ceil, seat_ceil, advice, demand, sourced)
    )


def check_step_in_clause(src):
    """判据 4：扩建设句里有「第 N/M 步」。"""
    body = body_of(src, "function expandClause(")
    hit = "第 ${expand.step}/${expand.steps} 步" in body
    return hit, "expandClause 里有「第 step/steps 步」=%s" % hit


def check_hint_fills_step(src):
    """判据 5：step / steps 由状态与表长算出来，不是手写。"""
    body = body_of(src, "export function expandHintOf(")
    step = "step: expansionLevel(state) + 1" in body
    steps = "steps: EXPANSION_ORDER.length" in body
    imports = ("expansionLevel" in src.split("export interface")[0]) and ("EXPANSION_ORDER" in src.split("export interface")[0])
    return step and steps and imports, "step 由 expansionLevel 算=%s · steps 取表长=%s · 两个 import 都在=%s" % (
        step,
        steps,
        imports,
    )


def check_hud(src):
    """判据 6：hud 把 waitHintOf 递进去。"""
    line = next((ln.strip() for ln in src.splitlines() if "dayNoteOf(rep" in ln), "")
    good = "waitHintOf(s)" in line and "expandHintOf(s)" in line
    return good, "调用：%s" % (line[:110] or "（没找到）")


def check_no_brand(src, label):
    hits = []
    for line in strip_comments(src).splitlines():
        scan = DEV_NOTE.sub("", line)
        for m in STRING_LIT.finditer(scan):
            if BANNED.search(m.group(0)):
                hits.append(line.strip()[:90])
                break
    return not hits, "%s：命中 %d 处%s" % (label, len(hits), "" if not hits else "：" + hits[0])


# ------------------------------------------------------------------ B 行为

def run_vitest(rel):
    proc = subprocess.run(
        ["npx.cmd" if os.name == "nt" else "npx", "vitest", "run", "--no-file-parallelism", rel],
        cwd=GAME,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    m = re.search(r"Tests\s+(\d+) passed", out)
    return (int(m.group(1)) if m else -1), out


def check_premise(test_src):
    """判据 10：P730 的前提钉在模型上。"""
    has_case = "2 座的小店灶不是那道闸" in test_src
    has_assert = "cap.stove / cap.seats" in test_src
    return has_case and has_assert, "用例在=%s · 断言是 cap.stove / cap.seats=%s" % (has_case, has_assert)


# ------------------------------------------------------------------ C 判别力

def discriminative(original, mutate, check):
    """把源码改坏一次，看判据会不会红，然后还原（内存里改，不动盘）。"""
    bad = mutate(original)
    if bad == original:
        return False, "改坏脚本没生效（判据无效）"
    got, detail = check(bad)
    return (not got), "改坏后：%s ⇒ 判据%s" % (detail, "红" if not got else "仍绿")


def mutate_wait(src):
    return src.replace("${waitClause(expand, wait)}", "")


def mutate_stove_back(src):
    """把「今天卡在灶上」那句塞回 waitClause —— 批 MB3′ 判它必须消失。"""
    anchor = "if (wait.demandBlocked) {"
    if anchor not in src:
        return src
    return src.replace(anchor, anchor + ' return " 今天卡在灶上：升一档就多卖。";')


def mutate_step(src):
    return src.replace("（第 ${expand.step}/${expand.steps} 步）", "")


# ------------------------------------------------------------------ 数值

def check_econ(balance_src, market_src):
    checks = [
        ("queueMax: 12", balance_src),
        ("patienceScale: 1.5", balance_src),
        ("MARKET_CHANCE = 0.34", market_src),
        ("MARKET_CAP = 0.35", market_src),
    ]
    bad = [name for name, src in checks if name not in src]
    return not bad, "原样 %d/%d%s" % (len(checks) - len(bad), len(checks), "" if not bad else "（缺：" + "、".join(bad) + "）")


def main():
    note_src = read(NOTE_TS)
    words_src = read(WORDS_TS)
    hud_src = read(HUD_TS)
    test_src = read(os.path.join(GAME, NOTE_TEST))
    balance_src = read(BALANCE)
    market_src = read(MARKET_SIM)

    got, detail = check_wait_branch(note_src)
    ok("p730_wait_branch_has_clause", got, detail)

    got, detail = check_no_stove_advice(note_src)
    ok("p732_no_stove_advice", got, detail)

    got, detail = check_ceiling_words(note_src, words_src)
    ok("p730_ceiling_words", got, detail)

    got, detail = check_step_in_clause(note_src)
    ok("p727_step_in_clause", got, detail)

    got, detail = check_hint_fills_step(note_src)
    ok("p727_hint_fills_step", got, detail)

    got, detail = check_hud(hud_src)
    ok("hud_passes_wait_hint", got, detail)

    brand_a, detail_a = check_no_brand(note_src, "dayNote.ts")
    brand_b, detail_b = check_no_brand(hud_src, "hud.ts")
    ok("no_brand_in_copy", brand_a and brand_b, "%s ／ %s" % (detail_a, detail_b))

    n, _ = run_vitest(NOTE_TEST)
    ok("day_note_tests_green", n >= NOTE_TESTS_MIN, "%s：%d 例（下限 %d）" % (NOTE_TEST, n, NOTE_TESTS_MIN))
    n2, _ = run_vitest(EXP_TEST)
    ok("expansion_tests_green", n2 >= EXP_TESTS_MIN, "%s：%d 例（下限 %d）" % (EXP_TEST, n2, EXP_TESTS_MIN))
    got, detail = check_premise(test_src)
    ok("premise_on_model", got, detail)

    good, detail = discriminative(note_src, mutate_wait, check_wait_branch)
    ok("discriminative_wait_removed", good, detail)
    good, detail = discriminative(note_src, mutate_stove_back, check_no_stove_advice)
    ok("discriminative_stove_back", good, detail)
    good, detail = discriminative(note_src, mutate_step, check_step_in_clause)
    ok("discriminative_step_removed", good, detail)

    got, detail = check_econ(balance_src, market_src)
    ok("econ_untouched", got, detail)

    passed = sum(1 for r in results if r["passed"])
    total = len(results)
    payload = {"probe": "oa2", "date": "2026-12-04", "passed": passed, "total": total, "results": results}
    with open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    print("\n%d / %d passed" % (passed, total))
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
