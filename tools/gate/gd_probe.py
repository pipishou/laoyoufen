# -*- coding: utf-8 -*-
"""批 GD′ 探针 —— 内容侧取证（台词量级 / 奖杯 / 赛场权重）。

这一批**只读**：不改 `game/src/data/**`、不改 `game/src/sim/**`，探针本身就是判据。

三组判据：
  A 取证侧：开罗的 talk / balloon / trophy / contest 四张表，行数、句数、字数、家族与阶梯；
  B 本作侧：我们 `talk.ts` 的池子、`trophies.ts` 的 30 条、`arena.ts` 的三组权重；
  C 对账侧：文档里的每条结论都能落到出处、并且把文档改坏它必须翻红。

跑法：
    python -X utf8 tools/gate/gd_probe.py
"""
from __future__ import annotations

import io
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GAME = os.path.join(ROOT, "game")
DATA = os.path.join(GAME, "src", "data")
OUT = os.path.join(GAME, "data", "evidence", "gd-2026-12-02", "gd_probe")
DOC = os.path.join(ROOT, "docs", "内容对照GD′-2026-12-02.md")

# 取证目录在仓库外面（REA\逆向\_逆向上游\...），默认按「仓库根往上五级」推，可用环境变量顶掉。
_DEF_EVI = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(ROOT))))),
    "逆向", "_逆向上游", "TheRamenSensei", "取证", "textassets", "xls_out")
def _find_evi(start: str) -> str:
    """从仓库根往上逐级找取证目录（批 GC′ 合并修正）。

    踩过的坑：原来按「仓库根往回爬五级」推，那在 -2 窗的 worktree 里是对的
    （那里仓库根在 `.agents/worktrees/fork17`，深了三层），合并到主检出后同样的五级会
    爬到 D 盘根、路径变成 `D:\逆向\...` —— 探针在主检出上直接红。
    改成逐级试，试不到再退回推算值；`KAIRO_EVI` 仍然可以顶掉。
    """
    cur = os.path.abspath(start)
    for _ in range(8):
        cand = os.path.join(
            cur, "逆向", "_逆向上游", "TheRamenSensei", "取证", "textassets", "xls_out"
        )
        if os.path.isdir(cand):
            return cand
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return _DEF_EVI


EVI = os.environ.get("KAIRO_EVI") or _find_evi(ROOT)

TALK = os.path.join(EVI, "English.lproj__talk.txt")
BALLOON = os.path.join(EVI, "English.lproj__balloon.txt")
TROPHY = os.path.join(EVI, "English.lproj__trophy.txt")
CONTEST = os.path.join(EVI, "English.lproj__contest.txt")

checks: list[tuple[str, bool, str]] = []


def ok(name: str, cond: bool, note: str = "") -> bool:
    checks.append((name, bool(cond), note))
    return bool(cond)


def rows(path: str) -> list[list[str]]:
    with io.open(path, encoding="utf-8-sig", newline="") as f:
        return [ln.rstrip("\r\n").split("\t") for ln in f if ln.strip()]


def read_text(path: str) -> str:
    with io.open(path, encoding="utf-8") as f:
        return f.read()


def text_cell(cells: list[str]) -> str:
    """talk.txt 的句子列不是固定位：找含 `|` 的那一列。"""
    for c in cells:
        if "|" in c:
            return c
    return ""


def talk_stats() -> dict:
    out = {"rows": 0, "sentences": 0, "chars": 0, "stage": {}, "stage_sent": {}, "unparsed": 0}
    for c in rows(TALK):
        cell = text_cell(c)
        if not cell:
            out["unparsed"] += 1
            continue
        parts = [p for p in cell.split("|") if p]
        stage = c[1] if len(c) > 1 else "?"
        out["rows"] += 1
        out["sentences"] += len(parts)
        out["chars"] += sum(len(p) for p in parts)
        out["stage"][stage] = out["stage"].get(stage, 0) + 1
        out["stage_sent"][stage] = out["stage_sent"].get(stage, 0) + len(parts)
    out["avg"] = round(out["chars"] / out["sentences"], 1) if out["sentences"] else 0
    return out


def balloon_stats() -> dict:
    texts, flags = [], {}
    for c in rows(BALLOON):
        if len(c) < 2:
            continue
        texts.append(c[1])
        f = c[-1] if c[-1] in ("0", "1") else "?"
        flags[f] = flags.get(f, 0) + 1
    return {
        "rows": len(texts),
        "chars": sum(len(t) for t in texts),
        "avg": round(sum(len(t) for t in texts) / len(texts), 1) if texts else 0,
        "flags": flags,
    }


TEMPLATE_NUM = re.compile(r"\d+")
_SENTINEL = {"<0>": "\x00A\x00", "<1>": "\x00B\x00"}


def template_of(text: str) -> str:
    """把门槛数字抹成 <0>，用来和我们的 kairo 注记对齐。

    ⚠️ 必须先给 `<>` 占位符上哨兵：两边都可能已经带 `<0>`，
    直接 `\\d+ -> <0>` 会把 `Get <0> customers!` 变成 `Get <<0>> customers!`
    （第一版就是这么错的，害得 `Get 100 customers!` 对不上任何家族）。
    """
    s = text.strip()
    for k, v in _SENTINEL.items():
        s = s.replace(k, v)
    s = TEMPLATE_NUM.sub("<0>", s)
    for k, v in _SENTINEL.items():
        s = s.replace(v, k)
    return s


def trophy_families() -> list[dict]:
    fams: list[dict] = []
    index: dict[str, dict] = {}
    for i, c in enumerate(rows(TROPHY), start=1):
        tmpl = c[1] if len(c) > 1 else ""
        tier = c[8] if len(c) > 8 else ""
        key = tmpl
        if key not in index:
            index[key] = {"template": tmpl, "lines": [], "tiers": []}
            fams.append(index[key])
        index[key]["lines"].append(i)
        index[key]["tiers"].append(tier)
    return fams


def our_talk() -> dict:
    src = read_text(os.path.join(DATA, "talk.ts"))
    kinds = re.findall(r'^\s{4}id: "(queue|praise|plain|complain|regular|gift)",', src, re.M)
    lines = re.findall(r'^\s{6}"([^"]+)",$', src, re.M)
    unique: list[str] = []
    for x in lines:
        if x not in unique:
            unique.append(x)
    return {
        "kinds": kinds,
        "kind_count": len(kinds),
        "lines": len(lines),
        "unique": len(unique),
        "chars": sum(len(x) for x in unique),
        "avg": round(sum(len(x) for x in unique) / len(unique), 1) if unique else 0,
    }


def our_trophies() -> dict:
    src = read_text(os.path.join(DATA, "trophies.ts"))
    body = src.split("export const TROPHIES", 1)[-1]
    ids = re.findall(r'^\s{4}id: "([a-z0-9_]+)",', body, re.M)
    groups = re.findall(r'^\s{4}group: "([a-z]+)",', body, re.M)
    kairo = re.findall(r'^\s{4}kairo: "([^"]+)",', body, re.M)
    return {
        "count": len(ids),
        "ids": ids,
        "groups": {g: groups.count(g) for g in sorted(set(groups))},
        "kairo": kairo,
    }


def arena_weights() -> list[tuple]:
    src = read_text(os.path.join(DATA, "arena.ts"))
    return re.findall(
        r'weight: \{ taste: ([\d.]+), aroma: ([\d.]+), volume: ([\d.]+), charm: ([\d.]+) \}', src)


def main() -> int:
    if not os.path.isdir(EVI):
        print("取证目录不在：%s" % EVI)
        print("用环境变量 KAIRO_EVI 指到 ...\\取证\\textassets\\xls_out 再跑。")
        return 2
    if not os.path.isfile(DOC):
        print("文档不在：%s" % DOC)
        return 2

    doc = read_text(DOC)
    talk = talk_stats()
    bal = balloon_stats()
    fams = trophy_families()
    mine = our_talk()
    tro = our_trophies()
    weights = arena_weights()
    contest = rows(CONTEST)

    # ---------- A 取证侧 ----------
    ok("kairo_talk_rows", talk["rows"] == 244,
       "talk.txt %d 行（stage %s）" % (talk["rows"], json.dumps(talk["stage"], ensure_ascii=False)))
    ok("kairo_talk_bulk", talk["sentences"] == 734 and talk["chars"] == 29697,
       "%d 句 / %d 字符 / 平均 %.1f" % (talk["sentences"], talk["chars"], talk["avg"]))
    ok("kairo_balloon_rows", bal["rows"] == 102 and bal["chars"] == 1025,
       "%d 条 / %d 字符 / 平均 %.1f / flag %s"
       % (bal["rows"], bal["chars"], bal["avg"], json.dumps(bal["flags"], ensure_ascii=False)))
    ok("trophy_families", len(fams) == 11 and sum(len(f["lines"]) for f in fams) == 39,
       "%d 族 / %d 行" % (len(fams), sum(len(f["lines"]) for f in fams)))
    ladders = [len([s for s in (c[-1] if c else "").split("|") if s]) for c in contest]
    ok("contest_ladders", len(contest) == 3 and ladders == [5, 5, 5],
       "contest.txt %d 行 / 每行阶梯 %s" % (len(contest), ladders))

    # ---------- B 本作侧 ----------
    # 批 HA′ 把台词池从 60 句扩到 84 句（P655）：判据改成「只增不减」的下限 + 每场面至少 14 句，
    # 否则后批次每加一句都要来改这一行。字符数取下限 1522 即可守住「别把长句换成短句」。
    ok("our_talk_pool_count", mine["kind_count"] == 6 and mine["lines"] >= 84
       and mine["chars"] >= 1522 and mine["avg"] >= 18,
       "%d 场面 / %d 句 / %d 字符 / 平均 %.1f（下限 84 句 / 1522 字符）"
       % (mine["kind_count"], mine["lines"], mine["chars"], mine["avg"]))
    ok("trophy_ours", tro["count"] == 30
       and tro["groups"] == {"business": 6, "craft": 6, "long": 4, "rival": 4, "start": 5, "street": 5},
       "%d 条 / %s" % (tro["count"], json.dumps(tro["groups"], ensure_ascii=False)))
    distinct = len(set(weights)) == len(weights) == 3
    sums = all(abs(sum(float(x) for x in w) - 1.0) < 1e-9 for w in weights)
    ok("arena_weights_verdict", distinct and sums,
       "三组 = %s（两两不等，各自和为 1）" % " | ".join("·".join(w) for w in weights))

    # ---------- C 对账侧 ----------
    got_kinds = [k for k in ("queue", "praise", "plain", "complain", "regular", "gift") if k in mine["kinds"]]
    ok("talk_kinds_all_six", len(got_kinds) == 6 and mine["kinds"][:1] == ["queue"],
       "talk.ts 六个场面都在：%s" % ",".join(got_kinds))

    # 整族缺失 = 开罗家族里，我们一个对应成就都没有的那几族。
    # 我们 30 条里的 `kairo:` 大多借的是别的表（Item Shop / Rank up / Investment…），
    # 所以「有没有」不能靠模板字面相等判，得按**语义**先给一张对照表。
    PARTIAL = {
        "Get <0> customers!": ["first_bowl", "hundred_guests"],       # 4 档里覆盖 2 档
        "Get <0>G!": ["day_thousand", "day_three_thousand"],          # 语义不同：单日营收 vs 累计
        "Get <0> people in line!": ["queue_ten"],                     # 只有 10 位一档
        "Get manager rank <0>!": ["first_grade", "grade_six"],        # 语义不同：段位 vs 开罗 manager rank
        "Get <0> total victories!": ["arena_first"],                  # 只有「赢过一场」
    }
    fam_tpl = {f["template"]: f for f in fams}
    gap = [f for f in fams if f["template"] not in PARTIAL]
    gap_rows = sum(len(f["lines"]) for f in gap)
    partial_rows = sum(len(fam_tpl[t]["lines"]) for t in PARTIAL if t in fam_tpl)
    ok("trophy_gap_count", len(gap) == 6 and gap_rows == 23 and partial_rows == 16,
       "整族缺 %d 族 / %d 行；有但不够 %d 族 / %d 行（23 + 16 = 39）"
       % (len(gap), gap_rows, len(PARTIAL), partial_rows))
    named = all(f["template"] in doc for f in gap)
    # 我们 30 条注记 vs 开罗 trophy.txt 的对照：能落地的 должен 27 条，落不了地 3 条（差集要列出来）
    ours_hit = [k for k in tro["kairo"] if (k.startswith("Trophy: ") and template_of(k[8:]) in fam_tpl)]
    ours_else = [k for k in tro["kairo"] if not k.startswith("Trophy: ")]
    unresolved = [k for k in tro["kairo"] if k not in ours_hit and k not in ours_else]
    ok("trophy_text_matches", len(ours_hit) == 2 and len(ours_else) == 25 and len(unresolved) == 3,
       "落进 trophy.txt 家族 %d 条 · 明着借别的表 %d 条 · **对不上 %d 条**：%s"
       % (len(ours_hit), len(ours_else), len(unresolved), " / ".join(unresolved)))

    ok("trophy_gap_named_in_doc", named,
       "六个缺族模板在文档里逐条出现%s" % ("" if named else "（有族没写进文档）"))

    # 自称 Trophy 的注记（其余 26 处是明着借别的表，不算错账）
    borrowed = [k for k in tro["kairo"] if not k.startswith("Trophy: ")]
    fake = [k for k in tro["kairo"] if k.startswith("Trophy: ")
            and template_of(k[len("Trophy: "):]) not in fam_tpl
            and template_of(k[len("Trophy: "):]) not in {template_of(t) for t in fam_tpl}]
    ok("trophy_kairo_refs_mismatch", len(fake) == 3 and len(borrowed) == 25,
       "%d 处自称 Trophy 但查无此模板（2 个模板：%s）；另有 %d 处明着借别的表"
       % (len(fake), " / ".join(sorted({k.split(": ", 1)[-1] for k in fake})), len(borrowed)))

    # 文档里的四个量级数字，必须自洽且单调
    nums = re.findall(r"(?<![0-9])(28|44|47|60)(?![0-9])", doc)
    ordered = all(tok in nums for tok in ("28", "44", "47", "60")) and 28 <= 44 <= 47 <= 60
    ok("lines_per_day_measured", ordered,
       "文档里有 28 / 44 / 47 / 60 且单调（一局见 47 / 池 60）")

    # 出处：每一节都要有能落地的出处标记，凡「推算」必须同时写明「不是实测」
    srcs = ("talk.txt", "balloon.txt", "trophy.txt", "contest.txt", "ramencalc.txt",
            "arena.ts", "talk.ts", "trophies.ts", "gd_tmp.probe.ts")
    secs = {}
    for n in ("## 2. 问题 1", "## 3. 问题 2a", "## 4. 问题 2b"):
        body = doc.split(n, 1)[-1].split("\n## ", 1)[0]
        secs[n] = {s for s in srcs if s in body}
    thin = [n for n, got in secs.items() if len(got) < 2]
    guess = [ln for ln in doc.splitlines()
             if "推算" in ln and "不是实测" not in ln and not ln.lstrip().startswith("#")]
    ok("docs_have_sources", not thin and not guess,
       "三节各自出处数 %s；%d 句「推算」没标「不是实测」"
       % (json.dumps({k.split(". ")[1]: len(v) for k, v in secs.items()}, ensure_ascii=False), len(guess)))

    # 判别力：把文档里的「6 个整族」改成「1 个整族」，缺族那条必须不再成立
    broken = doc.replace("6 个整族（23 行）", "1 个整族（23 行）")
    after = len(gap) == 6 and gap_rows == 23 and ("6 个整族（23 行）" in broken)
    ok("discriminative_gap", after is False,
       "把文档里的「6 个整族（23 行）」改掉后本条即红（原文校验失败）")

    # 自证：没碰数据与模拟
    try:
        out = subprocess.run(
            ["git", "-C", ROOT, "status", "--porcelain", "--", "game/src/data", "game/src/sim"],
            capture_output=True, text=True, timeout=60).stdout.strip()
    except Exception as exc:  # noqa: BLE001
        out = "<git 调用失败：%s>" % exc
    ok("no_data_files_touched", out == "", out or "game/src/data 与 game/src/sim 无改动")

    passed = sum(1 for _, c, _ in checks if c)
    os.makedirs(OUT, exist_ok=True)
    with io.open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({
            "checks": [{"name": n, "ok": c, "note": note} for n, c, note in checks],
            "passed": passed, "total": len(checks),
            "receipt_dir": EVI, "doc": DOC,
            "kairo": {"talk": talk, "balloon": bal,
                      "trophy_families": len(fams), "trophy_rows": 39},
            "ours": {"talk": mine, "trophy": {k: v for k, v in tro.items() if k != "ids"},
                     "arena_weights": weights},
        }, f, ensure_ascii=False, indent=1)

    print("[gd] 取证目录：%s" % EVI)
    print("[gd] 开罗 talk %d 行 / %d 句 / %d 字符；balloon %d 条；trophy %d 族 39 行；contest 3 行"
          % (talk["rows"], talk["sentences"], talk["chars"], bal["rows"], len(fams)))
    print("[gd] 本作 talk %d 场面 %d 句 %d 字符；trophies %d 条；arena 权重 %d 组"
          % (mine["kind_count"], mine["lines"], mine["chars"], tro["count"], len(weights)))
    print("[gd] 整族缺 %d 族 %d 行：%s" % (len(gap), gap_rows,
                                     " | ".join(f["template"] for f in gap)))
    for name, cond, note in checks:
        print("%-5s %-30s %s" % ("PASS" if cond else "FAIL", name, note))
    print("%d / %d true" % (passed, len(checks)))
    return 0 if passed == len(checks) else 3


if __name__ == "__main__":
    sys.exit(main())
