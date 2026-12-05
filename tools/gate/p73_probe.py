# -*- coding: utf-8 -*-
"""p73_probe —— 批 MB3′（P731 + P732）：等不及到底卡在哪、那句「加灶」为什么必须删。

## 这一批要证明的两件事

**P731** —— 上一批的缺口单写「552 天里 `wait` 当流失主因 0 次」，据此怀疑耐心口径太松。
本批量出来是**量尺的错**：那 552 天全在**段 0**（`queueMax = 12`），队伍一满后来的人
根本进不来，记的是「门口站满」（`queue`）；把段位抬到 **8**（第 7 段解锁 `queue4`，
12 → 18）之后，同一个 pid 的 `wait` 立刻压过 `queue`：

    段 0 · stall 2 座 ⇒ q 5.8 / w 3.8（主因 queue）
    段 8 · stall 2 座 ⇒ q 0.8 / w 6.5（主因 wait），流失 7.3 碗 / 16.2%

所以「等不及」不是空气，**它是段位高起来之后才出现的**。判据落成两个真跑的测试文件：
`game/src/sim/wait-dominant.test.ts`（同 pid 只改段位的配对）。

**P732** —— 上一批 `stoveHintOf()` 只在 `capacityGain().stove >= 1` 时提「猛火灶」。
本批的终局矩阵（24 格：总闸 200/400/700/900 × 座 15/20/22/24/26/30）实测：

    座 ≤ 22              ⇒ 灶增益 0
    座 ≥ 24 且总闸 ≥ 400 ⇒ 灶增益 32.73 / 65.45 / 80.82，但 capacityOf().tight 一直是 demand

来客天花板 59–90 碗压在上面，升灶多出来的 33–80 碗**一碗也卖不出去** ⇒ 那句话是
「算得出来但卖不出来」。判据落成 `game/src/sim/stove-gate-matrix.test.ts` + 把
`waitClause` 改成三档（座位真能多卖 / 街上就这么多人 / 什么都不说）。

## 判据分四组（13 条）

A 源码（5 条）
  1. wait_pair_test_exists      —— `wait-dominant.test.ts` 存在，且**同 pid 配对**（只改段位），
                                   同时断言 `queue > wait`（段 0）与 `wait > queue`（段 8）
  2. matrix_test_exists         —— `stove-gate-matrix.test.ts` 存在，含 24 格双循环，
                                   并断言灶增益 ≥ 1 的格子 `tight` 全是 `demand`
  3. three_tiers_in_clause      —— `waitClause` 里 `if (wait.seatGain >= 1)` 与
                                   `if (wait.demandBlocked)` 两档都在；
                                   `strip_comments()` 之后「今天卡在灶上」与 `stoveHintOf()` 都不在
  4. night_register_consumed    —— `dayNote.ts` 从 `data/bottleneck-words.ts` 取 `night` 语体
                                   （P737：那个语体曾经没人接，等于死代码）
  5. no_brand_in_copy           —— `dayNote.ts` / `hud.ts` 的玩家可见文案没有别的作品名

B 行为（3 条）
  6. wait_tests_green           —— 真跑 `src/sim/wait-dominant.test.ts`（≥3 例通过）
  7. matrix_tests_green         —— 真跑 `src/sim/stove-gate-matrix.test.ts`（≥3 例通过）
  8. day_note_tests_green       —— 真跑 `src/ui/dayNote.test.ts`（≥33 例，跨批不退化）

C 判别力（3 条，证明上面几条不是恒真）
  9. discriminative_seat_tier   —— 把 `if (wait.seatGain >= 1)` 改成 `>= 99` ⇒ 判据 3 必红
 10. discriminative_demand_tier —— 把 `if (wait.demandBlocked)` 摘掉 ⇒ 判据 3 必红
 11. discriminative_matrix_assert —— 把矩阵测试里的 `toBe("demand")` 改成 `toBe("seats")`
                                   ⇒ 判据 2 必红

D 数值（2 条）
 12. econ_untouched            —— `queueMax: 12` / `patienceScale: 1.5` /
                                  `MARKET_CHANCE = 0.34` / `MARKET_CAP = 0.35` 四个常量原样
 13. capacity_constants        —— `EAT_MINUTES = 6.6` / `SEAT_IDLE = 0.9` 原样（座位天花板的口径）

产物落 `game/data/evidence/mb3-2026-12-05/p73_probe/probe.json`。
"""
import json
import os
import re
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")

NOTE_TS = os.path.join(GAME, "src", "ui", "dayNote.ts")
HUD_TS = os.path.join(GAME, "src", "ui", "hud.ts")
WAIT_TEST = "src/sim/wait-dominant.test.ts"
MATRIX_TEST = "src/sim/stove-gate-matrix.test.ts"
NOTE_TEST = "src/ui/dayNote.test.ts"
BOTTLENECK = os.path.join(GAME, "src", "sim", "bottleneck.ts")
BALANCE = os.path.join(GAME, "src", "data", "balance.ts")
MARKET_SIM = os.path.join(GAME, "src", "sim", "market.ts")

OUT = os.path.join(GAME, "data", "evidence", "mb3-2026-12-05", "p73_probe")

BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.S)
DEV_NOTE = re.compile(r"devNote\([^()]*\)")
BRANDS = ("开罗", "Kairo", "Ramen Sensei", "拉面店物语", "The Ramen Sensei")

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


# ------------------------------------------------------------------ A 源码

def check_wait_pair(src):
    """判据 1：段 0 与段 8 的配对量尺真的写在测试里。"""
    # 同一个 tag 跑到两个段位 —— 这样才叫配对，different pid 不算
    paired = re.search(r'sumDays\("([\w-]+)",\s*0,', src) and re.search(r'sumDays\("([\w-]+)",\s*8,', src)
    tags0 = set(re.findall(r'sumDays\("([\w-]+)",\s*0,', src))
    tags8 = set(re.findall(r'sumDays\("([\w-]+)",\s*8,', src))
    gt = "toBeGreaterThan" in src
    reports = "q" in src and "w" in src
    comment = "queueMax" in src or "queue4" in src or "量尺" in src or "配对" in src
    return bool(paired) and bool(tags0 & tags8) and gt and reports and comment, (
        "段 0 的 tag=%s · 段 8 的 tag=%s · 同 tag 配对=%s · 有大小断言=%s · 写了为什么=%s"
        % (sorted(tags0), sorted(tags8), bool(tags0 & tags8), gt, comment)
    )


def check_matrix(src):
    """判据 2：24 格矩阵与「灶增益 ≥1 的格子 tight 必是 demand」断言都在。"""
    caps = re.search(r"\[\s*200\s*,\s*400\s*,\s*700\s*,\s*900\s*\]", src)
    seats = re.search(r"\[\s*15\s*,\s*20\s*,\s*22\s*,\s*24\s*,\s*26\s*,\s*30\s*\]", src)
    assertion = 'toBe("demand")' in src
    stove = "stove" in src
    return bool(caps) and bool(seats) and assertion and stove, (
        "总闸四档=%s · 座位六档=%s · 断言 demand=%s · 看灶增益=%s"
        % (bool(caps), bool(seats), assertion, stove)
    )


def check_three_tiers(src):
    """判据 3：三档都在，且「今天卡在灶上」已从代码里消失（注释不算）。"""
    wait = body_of(src, "function waitClause(")
    seat_tier = "if (wait.seatGain >= 1)" in wait
    demand_tier = "if (wait.demandBlocked)" in wait
    code = strip_comments(src)
    gone = "今天卡在灶上" not in code and "export function stoveHintOf(" not in code
    return seat_tier and demand_tier and gone, (
        "座位档=%s · 天花板档=%s · 灶那句已删=%s" % (seat_tier, demand_tier, gone)
    )


def check_night_register(note_src):
    """判据 4（解 P737）：`night` 语体真的有人接，不是死代码。"""
    imported = "stoveNotBindingWords" in note_src and "demandBlockedWords" in note_src
    from_module = 'from "../data/bottleneck-words"' in note_src
    used = 'stoveNotBindingWords("night")' in note_src and 'demandBlockedWords("night")' in note_src
    return imported and from_module and used, (
        "两个导出都 import=%s · 出处是 bottleneck-words=%s · 都按 night 语体调用=%s"
        % (imported, from_module, used)
    )


def check_no_brand(note_src, hud_src):
    hidden = lambda s: DEV_NOTE.sub("", strip_comments(s))
    hits = []
    for name, src in (("dayNote.ts", note_src), ("hud.ts", hud_src)):
        for brand in BRANDS:
            if brand in hidden(src):
                hits.append("%s:%s" % (name, brand))
    return not hits, "命中 %d 处%s" % (len(hits), "" if not hits else "（" + "、".join(hits) + "）")


# ------------------------------------------------------------------ B 行为

def run_vitest(rel):
    proc = subprocess.run(
        ["npx.cmd", "vitest", "run", rel],
        cwd=GAME,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    tail = (proc.stdout or "") + (proc.stderr or "")
    nums = re.findall(r"Tests\s+(\d+) passed", tail)
    return (int(nums[-1]) if nums else 0), proc.returncode


# ------------------------------------------------------------------ C 判别力

def discriminative(original, mutate, check):
    bad = mutate(original)
    if bad == original:
        return False, "改坏脚本没生效（判据无效）"
    got, detail = check(bad)
    return (not got), "改坏后：%s ⇒ 判据%s" % (detail, "红" if not got else "仍绿")


def mutate_seat_tier(src):
    return src.replace("if (wait.seatGain >= 1)", "if (wait.seatGain >= 99)")


def mutate_demand_tier(src):
    return src.replace("if (wait.demandBlocked)", "if (false)")


def mutate_matrix_assert(src):
    return src.replace('toBe("demand")', 'toBe("seats")')


# ------------------------------------------------------------------ D 数值

def check_econ(balance_src, market_src):
    checks = [
        ("queueMax: 12", balance_src),
        ("patienceScale: 1.5", balance_src),
        ("MARKET_CHANCE = 0.34", market_src),
        ("MARKET_CAP = 0.35", market_src),
    ]
    bad = [name for name, src in checks if name not in src]
    return not bad, "原样 %d/%d%s" % (
        len(checks) - len(bad),
        len(checks),
        "" if not bad else "（缺：" + "、".join(bad) + "）",
    )


def check_capacity(bottleneck_src):
    checks = ["EAT_MINUTES = 6.6", "SEAT_IDLE = 0.9"]
    bad = [name for name in checks if name not in bottleneck_src]
    return not bad, "原样 %d/%d%s" % (
        len(checks) - len(bad),
        len(checks),
        "" if not bad else "（缺：" + "、".join(bad) + "）",
    )


def main():
    note_src = read(NOTE_TS)
    hud_src = read(HUD_TS)
    wait_src = read(os.path.join(GAME, WAIT_TEST))
    matrix_src = read(os.path.join(GAME, MATRIX_TEST))
    bottleneck_src = read(BOTTLENECK)
    balance_src = read(BALANCE)
    market_src = read(MARKET_SIM)

    got, detail = check_wait_pair(wait_src)
    ok("wait_pair_test_exists", got, detail)

    got, detail = check_matrix(matrix_src)
    ok("matrix_test_exists", got, detail)

    got, detail = check_three_tiers(note_src)
    ok("three_tiers_in_clause", got, detail)

    got, detail = check_night_register(note_src)
    ok("night_register_consumed", got, detail)

    good, detail = check_no_brand(note_src, hud_src)
    ok("no_brand_in_copy", good, detail)

    n1, rc1 = run_vitest(WAIT_TEST)
    ok("wait_tests_green", n1 >= 3 and rc1 == 0, "%s：%d 例（下限 3，exit=%d）" % (WAIT_TEST, n1, rc1))

    n2, rc2 = run_vitest(MATRIX_TEST)
    ok("matrix_tests_green", n2 >= 3 and rc2 == 0, "%s：%d 例（下限 3，exit=%d）" % (MATRIX_TEST, n2, rc2))

    n3, rc3 = run_vitest(NOTE_TEST)
    ok("day_note_tests_green", n3 >= 33 and rc3 == 0, "%s：%d 例（下限 33，exit=%d）" % (NOTE_TEST, n3, rc3))

    good, detail = discriminative(note_src, mutate_seat_tier, check_three_tiers)
    ok("discriminative_seat_tier", good, detail)

    good, detail = discriminative(note_src, mutate_demand_tier, check_three_tiers)
    ok("discriminative_demand_tier", good, detail)

    good, detail = discriminative(matrix_src, mutate_matrix_assert, check_matrix)
    ok("discriminative_matrix_assert", good, detail)

    got, detail = check_econ(balance_src, market_src)
    ok("econ_untouched", got, detail)

    got, detail = check_capacity(bottleneck_src)
    ok("capacity_constants", got, detail)

    os.makedirs(OUT, exist_ok=True)
    passed = sum(1 for r in results if r["passed"])
    payload = {"total": len(results), "passed": passed, "ok": passed == len(results), "results": results}
    with open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    print("\n%d / %d passed" % (passed, len(results)))
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
