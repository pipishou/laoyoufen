# -*- coding: utf-8 -*-
"""批 NA′ 的探针：把「不用段位就能扩建」指给玩家看（解 P722）。

为什么要有这一条：批 P648 的决策地图把「段 0–8 没有第二条产能通道」这个前提量掉了 ——
`hall`（¥12,000 / +2 座）与 `kitchen`（¥35,000 / +2 座 +1 灶）`minGrade` 都是 0，
开局现金 ¥30,000 就够第一档；替身 `M00` 就有 8 座。可是**玩家在屏幕上看到的**是
「走了 20 位：18 位是门口站满了没进来」，然后没有任何下一步 —— 界面只在有门槛时写
「需第 N 段」，两档免段位的行反而什么都没写，读起来像「一样要看段位」。

开罗的产能就是这个形状（取证 `storeequip.txt`）：柜台位 4-Spot 免费 / 6-Spot ¥700 /
8-Spot ¥1,750 / 12-Spot ¥7,800 —— 只看钱、不看排名。所以这一批只改**说法与标签**，
不动一行数值：四种子必须逐位不变。

判据分四组（13 条）：

A 源码（6 条）
  1. free_helper_exists      —— `sim/expansion.ts` 有 `gradeFreeExpansions()` 与
                               `nextGradeFreeExpansion(state)`，过滤条件是 `minGrade === 0`
  2. panel_shows_free_tag    —— `panels/shop.ts` 的两处阶梯行带 `data-exp-free-tag`「随时可动工」，
                               且这枚标签的条件就是 `def.minGrade === 0`（不许条件写反）
  3. panel_shows_summary     —— 店面段开头那句解释带 `data-exp-free`，并写明「前两步随时可动工」
  4. day_note_has_clause     —— `dayNote.ts` 有 `expandClause()`，文案含「随时能买」与价钱
  5. clause_only_for_queue   —— 这句只挂在「主因是队满」那一支（`top === "queue"`），
                               不许挂到看价牌 / 等不及（那两支答的是别的问题）
  6. no_brand_in_copy        —— 两处玩家可见文案里没有别的作品名（`开罗` / `kairo` / `ramen` …）；
                               注释里写取证出处是允许的（与 `copy_gate` 同口径）

B 行为（3 条）
  7. day_note_tests_green    —— 跑 `src/ui/dayNote.test.ts`（≥27 例）
  8. expansion_tests_green   —— 跑 `src/sim/expansion-free.test.ts`（≥15 例）
  9. table_has_two_free      —— 用 Python 读 `data/expansion.ts`：`minGrade === 0` 的正好 hall 与 kitchen，
                               后巷 3 段、二楼 6 段（与 `sim/expansion.ts` 的出口同口径）

C 判别力（3 条，证明上面几条不是恒真）
 10. discriminative_filter   —— 把 `minGrade === 0` 改成 `>= 0`（四档全算）⇒ 判据 1 必红
 11. discriminative_tag      —— 把标签条件改成 `minGrade > 0`（贴到有门槛的档上）⇒ 判据 2 必红
 12. discriminative_wiring   —— 把这句从句尾摘掉 ⇒ 判据 5 必红

D 数值（1 条）
 13. econ_untouched          —— `queueMax: 12` / `patienceScale: 1.5` / `MARKET_CHANCE = 0.34` /
                                `MARKET_CAP = 0.35` 四个常量原样（本批只改说法）

产物落 `game/data/evidence/na-2026-12-04/na_probe/probe.json`。
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")

SIM_EXP = os.path.join(GAME, "src", "sim", "expansion.ts")
DATA_EXP = os.path.join(GAME, "src", "data", "expansion.ts")
SHOP_TS = os.path.join(GAME, "src", "ui", "panels", "shop.ts")
NOTE_TS = os.path.join(GAME, "src", "ui", "dayNote.ts")
HUD_TS = os.path.join(GAME, "src", "ui", "hud.ts")
BALANCE = os.path.join(GAME, "src", "data", "balance.ts")
MARKET_SIM = os.path.join(GAME, "src", "sim", "market.ts")
NOTE_TEST = "src/ui/dayNote.test.ts"
EXP_TEST = "src/sim/expansion-free.test.ts"
OUT = os.path.join(GAME, "data", "evidence", "na-2026-12-04", "na_probe")
os.makedirs(OUT, exist_ok=True)

NOTE_TESTS_MIN = 27
EXP_TESTS_MIN = 15

# 玩家可见文案里不许出现的别的作品名（与 copy_gate 的 BANNED 同源）
BANNED = re.compile(r"ramen|ラーメン|kairosoft|kairo|开罗|rank\s*bonus", re.IGNORECASE)
STRING_LIT = re.compile(r'"([^"\\]|\\.)*"|\'([^\'\\]|\\.)*\'|`[^`]*`')
BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
DEV_NOTE = re.compile(r"devNote\([^()]*\)")

results = []


def ok(name, good, detail):
    results.append((name, bool(good), detail))


def read(path):
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read()


def strip_line_comment(src):
    """去掉 `//` 行注释（保留字符串里的 `//` 不去管：这两处文案里没有）。"""
    out = []
    for line in src.splitlines():
        idx = line.find("//")
        out.append(line if idx < 0 else line[:idx])
    return "\n".join(out)


def strip_comments(src):
    src = BLOCK_COMMENT.sub("", src)
    return strip_line_comment(src)


# ------------------------------------------------------------------ 纯判据

def body_of(src, signature):
    """从一个 `export function …` 起截到下一个顶层 `export `（够这两条判据用）。"""
    start = src.find(signature)
    if start < 0:
        return ""
    nxt = src.find("\nexport ", start + len(signature))
    return src[start:] if nxt < 0 else src[start:nxt]


def check_helper(src):
    """判据 1：出口在，且只认 minGrade === 0。"""
    has_free = "export function gradeFreeExpansions(" in src
    has_next = "export function nextGradeFreeExpansion(" in src
    free_body = body_of(src, "export function gradeFreeExpansions(")
    next_body = body_of(src, "export function nextGradeFreeExpansion(")
    cond = "minGrade === 0" in free_body
    next_cond = re.search(r"def\.minGrade\s*===\s*0\s*\?\s*def\s*:\s*null", next_body) is not None
    return has_free and has_next and cond and next_cond, (
        "gradeFreeExpansions=%s nextGradeFreeExpansion=%s body含minGrade===0=%s next(def.minGrade===0)=%s"
        % (has_free, has_next, cond, next_cond)
    )


def check_panel_tag(src):
    """判据 2：下一档那行与「先买上面那一步」那行都带「随时可动工」，条件就是 `def.minGrade === 0`。"""
    defines = re.search(
        r'const freeTag = def\.minGrade === 0 \? `<span class="tag2" data-exp-free-tag>随时可动工</span>` : "";',
        src,
    ) is not None
    in_next = ": freeTag}" in src  # 下一档那行：`${lockText ? … : freeTag}`
    in_future = "${freeTag}" in src  # 还要买的那几行
    return defines and in_next and in_future, "条件受 minGrade===0 控制=%s · 下一档行=%s · 后几步行=%s" % (
        defines,
        in_next,
        in_future,
    )


def check_panel_summary(src):
    """判据 3：店面段开头那句解释要写明「前两步随时可动工」。"""
    has_mark = "data-exp-free" in src
    has_words = "前两步随时可动工" in src
    return has_mark and has_words, "带 data-exp-free=%s · 写明「前两步随时可动工」=%s" % (has_mark, has_words)


def check_clause_text(src):
    """判据 4：`expandClause()` 在，文案给出名字、价钱、能多几张桌。"""
    has_fn = "function expandClause(" in src
    has_words = "随时能买" in src and "就能动工" in src
    has_gain = "座位 +" in src
    return has_fn and has_words and has_gain, "expandClause=%s 随时能买=%s 就能动工=%s 座位+=%s" % (
        has_fn,
        "随时能买" in src,
        "就能动工" in src,
        "座位 +" in src,
    )


def check_clause_wiring(src):
    """判据 5：这句只挂在「队满」那一支。"""
    queue_line = ""
    other = []
    for line in src.splitlines():
        if "expandClause(expand)" in line:
            if 'top === "queue"' in line:
                queue_line = line.strip()
            else:
                other.append(line.strip())
    good = bool(queue_line) and not other
    return good, "队满那支挂上了=%s · 挂到别支上 %d 处" % (bool(queue_line), len(other))


def check_no_brand(src):
    """判据 6：剥掉注释与 `devNote(...)` 后，字符串字面量里没有别的作品名。

    `devNote(...)` 是 `?dev=1` 才显示的开发者注记（`copy_gate` 也豁免它），
    玩家看不到，所以不算越界。
    """
    hits = []
    for line in strip_comments(src).splitlines():
        scan = DEV_NOTE.sub("", line)
        for m in STRING_LIT.finditer(scan):
            if BANNED.search(m.group(0)):
                hits.append(line.strip()[:90])
                break
    return not hits, "命中 %d 处%s" % (len(hits), "" if not hits else "：" + hits[0])


def check_table(src):
    """判据 9：数据表里免段位的正好两档，后巷 3 段、二楼 6 段。"""
    tiers = {}
    for m in re.finditer(r'id:\s*"([a-z]+)"', src):
        chunk = src[m.end() : m.end() + 600]
        g = re.search(r"minGrade:\s*(\d+)", chunk)
        if g:
            tiers[m.group(1)] = int(g.group(1))
    free = sorted([k for k, v in tiers.items() if v == 0])
    good = free == ["hall", "kitchen"] and tiers.get("backyard") == 3 and tiers.get("upstairs") == 6
    return good, "minGrade 表=%s · 免段位=%s" % (
        ", ".join("%s:%d" % (k, tiers[k]) for k in sorted(tiers)),
        "/".join(free),
    )


def check_econ(balance_src, market_src):
    pairs = [
        ("queueMax: 12", "queueMax: 12" in balance_src),
        ("patienceScale: 1.5", "patienceScale: 1.5" in balance_src),
        ("MARKET_CHANCE = 0.34", "MARKET_CHANCE = 0.34" in market_src),
        ("MARKET_CAP = 0.35", "MARKET_CAP = 0.35" in market_src),
    ]
    bad = [k for k, v in pairs if not v]
    return not bad, "原样 %d/4%s" % (4 - len(bad), "" if not bad else " · 改动：" + ", ".join(bad))


# ------------------------------------------------------------------ 探针外壳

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
    n = int(m.group(1)) if m else -1
    return n, out


def main():
    sim_src = read(SIM_EXP)
    data_src = read(DATA_EXP)
    shop_src = read(SHOP_TS)
    note_src = read(NOTE_TS)
    hud_src = read(HUD_TS)
    balance_src = read(BALANCE)
    market_src = read(MARKET_SIM)

    # A 源码
    got, detail = check_helper(sim_src)
    ok("free_helper_exists", got, detail)

    got, detail = check_panel_tag(shop_src)
    ok("panel_shows_free_tag", got, detail)

    got, detail = check_panel_summary(shop_src)
    ok("panel_shows_summary", got, detail)

    got, detail = check_clause_text(note_src)
    ok("day_note_has_clause", got, detail)

    got, detail = check_clause_wiring(note_src)
    ok("clause_only_for_queue", got, detail)

    got_shop, detail_shop = check_no_brand(shop_src)
    got_note, detail_note = check_no_brand(note_src)
    ok("no_brand_in_copy", got_shop and got_note, "shop.ts：%s ／ dayNote.ts：%s" % (detail_shop, detail_note))

    # hud 接线（判据 5 的一半，写在 6 后面）
    wired = "dayNoteOf(rep, score.margin, undefined, expandHintOf(s))" in hud_src
    ok("hud_passes_expand_hint", wired, "hud 调用：%s" % ("有" if wired else "没有（打烊单永远拿不到那一档）"))

    # B 行为
    n, out = run_vitest(NOTE_TEST)
    ok("day_note_tests_green", n >= NOTE_TESTS_MIN, "%s：%d 例（下限 %d）" % (NOTE_TEST, n, NOTE_TESTS_MIN))
    n2, out2 = run_vitest(EXP_TEST)
    ok("expansion_tests_green", n2 >= EXP_TESTS_MIN, "%s：%d 例（下限 %d）" % (EXP_TEST, n2, EXP_TESTS_MIN))

    got, detail = check_table(data_src)
    ok("table_has_two_free", got, detail)

    # C 判别力
    bad = sim_src.replace("def.minGrade === 0", "def.minGrade >= 0").replace(
        "filter((def): def is ExpansionDef => !!def && def.minGrade === 0)", "filter((def): def is ExpansionDef => !!def)"
    )
    got, _ = check_helper(bad)
    ok("discriminative_filter", not got, "把过滤条件放宽成「全都要」⇒ 判据 1 %s" % ("红" if not got else "仍绿（恒真！）"))

    flipped = shop_src.replace(
        'const freeTag = def.minGrade === 0 ? `<span class="tag2" data-exp-free-tag>随时可动工</span>` : "";',
        'const freeTag = def.minGrade > 0 ? `<span class="tag2" data-exp-free-tag>随时可动工</span>` : "";',
    )
    got, _ = check_panel_tag(flipped)
    ok("discriminative_tag", not got, "把标签条件写反 ⇒ 判据 2 %s" % ("红" if not got else "仍绿（恒真！）"))

    unwired = "\n".join(
        line.replace("${expandClause(expand)}", "") for line in note_src.splitlines()
    )
    got, _ = check_clause_wiring(unwired)
    ok("discriminative_wiring", not got, "把这句从句尾摘掉 ⇒ 判据 5 %s" % ("红" if not got else "仍绿（恒真！）"))

    # D 数值
    got, detail = check_econ(balance_src, market_src)
    ok("econ_untouched", got, detail)

    total = len(results)
    passed = sum(1 for _, good, _ in results if good)
    payload = {
        "batch": "NA'",
        "slug": "na-2026-12-04",
        "passed": passed,
        "total": total,
        "items": [{"name": n, "ok": g, "detail": d} for n, g, d in results],
    }
    with open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=1)

    width = max(len(n) for n, _, _ in results)
    for name, good, detail in results:
        print("%s %-*s  %s" % ("PASS" if good else "FAIL", width, name, detail))
    print("\n%d / %d passed" % (passed, total))
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
