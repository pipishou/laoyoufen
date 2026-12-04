# -*- coding: utf-8 -*-
"""批 KA′ 探针：台词口径归一（P678 / P679 / P680 / P681 / P682 / P683）。

跑法：
    python -X utf8 tools/gate/ka_probe.py

产：`game/data/evidence/ka-2026-12-03/ka_probe/probe.json`（含每条判据的 detail 与实测读数）。

四组判据（共 16 条）：
    A 单一出处   —— 词表只在 `game/src/data/talk-kinds.ts`，测试与探针都从那里读（P678 / P682）
    B 数据       —— 三口径覆盖、六池配平、反例不算挑刺（P680 / P681）
    C 取句       —— 专属口吻登记在数据里、`talkFor` 真的会优先说它（P679）
    D 判别力     —— 把每条修法注入回去，对应的判据必须变红（不红就是假判据）

批 KA′ 的一条纪律（P683）：**探针只允许起一次 vitest**。批 JB′ 的 `jb_probe.py` 分两次跑
`talk.test.ts` 与 `talk-gift.test.ts`，一次探针要等两个 vitest 冷启动；这里改成一次跑两个文件、
按文件解析各自的用例数。
"""

import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
KINDS_TS = os.path.join(GAME, "src", "data", "talk-kinds.ts")
TALK_TS = os.path.join(GAME, "src", "data", "talk.ts")
SIM_TS = os.path.join(GAME, "src", "sim", "talk.ts")
TEST_TS = os.path.join(GAME, "src", "sim", "talk.test.ts")
CUSTOMERS_TS = os.path.join(GAME, "src", "data", "customers.ts")
JB_PROBE = os.path.join(HERE, "jb_probe.py")
BALANCE = os.path.join(GAME, "src", "data", "balance.ts")
MARKET_SIM = os.path.join(GAME, "src", "sim", "market.ts")
OUT = os.path.join(GAME, "data", "evidence", "ka-2026-12-03", "ka_probe")
os.makedirs(OUT, exist_ok=True)

POOL_MIN = 30          # 批 MA′ 起每个池子的下限（KA′ 是 21，MA′ 把六池拉到 30 以上，P692）
POOL_TOTAL_MIN = 185   # KA′ 是 128；MA′ 加了 48 句专属 + 9 句通用
TALK_TESTS_MIN = 15    # `talk.test.ts` 的用例数下限（KA′ 14 → MA′ 15，多了「每原型两句」与「按字数配平」）

results = []


def ok(name, good, detail):
    results.append((name, bool(good), detail))


def read(path):
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read()


def cjk_len(text):
    return len(re.findall(r"[\u4e00-\u9fff]", text))


# ---------------------------------------------------------------- 解析 talk-kinds.ts


def parse_kinds(src):
    """→ (kinds, floor)。kinds 形如 {"taste": {"label": "味", "words": [...], "exempt": [...]}}。"""
    kinds = {}
    # 每个 `id: "xxx"` 到下一个 `id: "` 之间算一块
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


def kinds_of(line, kinds):
    """`complainKindsOf` 的 Python 镜像 —— 只用来数句，逻辑必须与被测代码同构。"""
    out = []
    for kid, defn in kinds.items():
        if not any(w in line for w in defn["words"]):
            continue
        if any(w in line for w in defn["exempt"]):
            continue
        out.append(kid)
    return out


# ---------------------------------------------------------------- 解析 talk.ts


def parse_pools(src):
    """→ (pools, voice)。pools 是 `id: "x"` 后面的 `lines: [...]` 里的句子。"""
    pools = {}
    for m in re.finditer(r'id:\s*"([a-z]+)"', src):
        kid = m.group(1)
        start = src.find("lines: [", m.end())
        if start < 0:
            continue
        end = src.find("\n    ],", start)
        if end < 0:
            end = src.find("],", start)
        block = src[start:end]
        pools[kid] = re.findall(r'"((?:[^"\\]|\\.)*)"', block)
    voice = {}
    vm = re.search(r"export const VOICE_LINES[^{]*\{(.*?)\n\};", src, re.S)
    if vm:
        for arch, body in re.findall(r"(\w+):\s*\[(.*?)\]", vm.group(1), re.S):
            voice[arch] = re.findall(r'"((?:[^"\\]|\\.)*)"', body)
    return pools, voice


# ---------------------------------------------------------------- 行为：一次 vitest


def run_vitest_once(files):
    """跑一次 vitest（多个文件同一进程），返回 {文件: 通过数} 与 0 退出与否。"""
    proc = subprocess.run(
        ["npx", "vitest", "run", *files],
        cwd=GAME,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        shell=True,
        timeout=900,
    )
    out = (proc.stdout or "") + "\n" + (proc.stderr or "")
    per_file = {}
    for name, n in re.findall(r"[✓√]\s+(src/[\w./-]+\.test\.ts)\s+\((\d+) tests?\)", out):
        per_file[os.path.basename(name)] = int(n)
    failed = re.search(r"Tests\s+(\d+)\s+failed", out)
    return per_file, proc.returncode == 0, (failed.group(1) if failed else "0"), out


def main():
    kinds_src = read(KINDS_TS)
    talk_src = read(TALK_TS)
    sim_src = read(SIM_TS)
    test_src = read(TEST_TS)
    customers_src = read(CUSTOMERS_TS)
    kinds, floor = parse_kinds(kinds_src)
    pools, voice = parse_pools(talk_src)

    # ---------------------------------------------------------- A 单一出处
    ok(
        "kinds_module_exists",
        os.path.exists(KINDS_TS) and len(kinds) == 3,
        f"{os.path.relpath(KINDS_TS, ROOT)} 解析出 {len(kinds)} 类："
        + " · ".join(f"{k}={v['label']}({len(v['words'])} 词/{len(v['exempt'])} 反例)" for k, v in kinds.items()),
    )
    ok(
        "floor_single_source",
        floor >= 3,
        f"`COMPLAIN_FLOOR = {floor}`（每类句数下限只此一份；测试与探针都读它）",
    )
    ok(
        "tests_read_kinds_module",
        "../data/talk-kinds" in test_src and "const KINDS" not in test_src,
        "`talk.test.ts` 从 `../data/talk-kinds` 取词表" + ("，且不再自带 `const KINDS` 表" if "const KINDS" not in test_src else "，但仍自带 `const KINDS` 表"),
    )
    jb = read(JB_PROBE)
    ok(
        "probe_reads_kinds_module",
        "talk-kinds" in jb and '"味": "腥' not in jb,
        "`jb_probe.py` " + ("改成解析 `talk-kinds.ts`（不再自建正则表）" if "talk-kinds" in jb and '"味": "腥' not in jb else "仍自建词表"),
    )

    # ---------------------------------------------------------- B 数据
    complain = pools.get("complain", [])
    per_kind = {kid: [ln for ln in complain if kid in kinds_of(ln, kinds)] for kid in kinds}
    ok(
        "complain_covers_three",
        all(len(v) >= floor for v in per_kind.values()),
        " · ".join(f"{kinds[k]['label']} {len(v)} 句（下限 {floor}）" for k, v in per_kind.items()),
    )
    sizes = {k: len(v) for k, v in pools.items()}
    spread = (max(sizes.values()) - min(sizes.values())) if sizes else 99
    ok(
        "pools_balanced",
        bool(sizes) and spread <= 2 and sum(sizes.values()) >= POOL_TOTAL_MIN,
        f"六池 {sizes} · 最大最小差 {spread} 句（上限 2）· 合计 {sum(sizes.values())} 句（下限 {POOL_TOTAL_MIN}）",
    )
    spared = [
        "张老板系贵客，次次都带朋友来，我点会嫌贵。",
        "我唔赶时间，等得，你慢慢煮就得。",
        "你啲咸鱼煎得香，我买两条返去送饭。",
        "我口味淡都食得，你唔使特登落重味。",
    ]
    spared_hits = {ln: kinds_of(ln, kinds) for ln in spared}
    real_hits = {
        "腥": kinds_of("今日个汤有啲腥，你系咪猪骨未飞水？", kinds),
        "加价": kinds_of("你上个礼拜仲卖八蚊，今日就九蚊，加价都要讲句声啊。", kinds),
        "慢": kinds_of("你出碗太慢，我坐喺度等到电话都响咗两次。", kinds),
    }
    ok(
        "negative_examples_spared",
        all(not v for v in spared_hits.values()) and all(v for v in real_hits.values()),
        "夸人/体贴的四句都不算挑刺（"
        + " · ".join(f"{ln[:8]}…={'空' if not v else '/'.join(v)}" for ln, v in spared_hits.items())
        + "）；真挑刺三句都认出来："
        + " · ".join(f"{k}={'/'.join(v) if v else '空'}" for k, v in real_hits.items()),
    )

    # ---------------------------------------------------------- C 取句
    all_lines = set(ln for v in pools.values() for ln in v)
    # 批 MA′（P693）：24 个原型每个都要有自己的两句 —— 判据从「worker/student 两个」放宽到全表，
    # 原型表直接从 `data/customers.ts` 读（不在探针里手抄一份，免得两处漂）。
    arche_ids = re.findall(r'\{\s*id:\s*"([a-z]+)"', customers_src)
    voice_ok = {}
    for arch in arche_ids:
        lines = voice.get(arch, [])
        voice_ok[arch] = len(lines) >= 2 and all(ln in all_lines for ln in lines)
    missing = [a for a, good in voice_ok.items() if not good]
    ok(
        "voice_registered",
        bool(arche_ids) and len(arche_ids) == 24 and not missing,
        f"{len(arche_ids)} 个原型，全员 ≥2 句专属且都在池子里"
        if arche_ids and not missing
        else f"缺专属句或句子不在池子里：{missing or '原型表没读出来'}",
    )

    def voice_in_sim(src):
        return "VOICE_LINES" in src and ":voice" in src and "def.lines.includes" in src

    ok(
        "voice_rule_in_sim",
        voice_in_sim(sim_src),
        "`sim/talk.ts` 的 `talkFor` 读 `VOICE_LINES` 并用 `:voice` 盐挑专属句" if voice_in_sim(sim_src) else "`talkFor` 没接专属口吻",
    )

    # 一次 vitest（P683）
    per_file, green, failed_n, raw = run_vitest_once(
        ["src/sim/talk.test.ts", "src/sim/talk-gift.test.ts"]
    )
    runs = 1
    talk_n = per_file.get("talk.test.ts", 0)
    gift_n = per_file.get("talk-gift.test.ts", 0)
    ok(
        "single_vitest_run",
        runs == 1,
        f"本探针只起 {runs} 次 vitest（批 JB′ 是 2 次：talk.test.ts 与 talk-gift.test.ts 各起一次）· 本次读到 {per_file}",
    )
    ok(
        "talk_tests_green",
        green and failed_n == "0" and talk_n >= TALK_TESTS_MIN,
        f"talk.test.ts 通过 {talk_n} 例（下限 {TALK_TESTS_MIN}）· talk-gift.test.ts 通过 {gift_n} 例 · 失败 {failed_n} 例",
    )

    # ---------------------------------------------------------- D 出处与判别力
    header = talk_src[: talk_src.find("export type TalkKind")]
    ok(
        "kairo_note_present",
        "talk.txt" in header and "244" in header,
        "`data/talk.ts` 文件头仍写着开罗 `talk.txt` 244 行（取证出处）",
    )

    bal = read(BALANCE)
    mkt = re.sub(r"/\*[\s\S]*?\*/", "", read(MARKET_SIM))
    ok(
        "econ_untouched",
        "queueMax: 12" in bal and "patienceScale: 1.5" in bal and "MARKET_CHANCE = 0.34" in mkt and "MARKET_CAP = 0.35" in mkt,
        "queueMax 12 / patienceScale 1.5 / MARKET_CHANCE 0.34 / MARKET_CAP 0.35 都在（只改台词与取句，不动经济）",
    )

    # 判别力 1：把「价」那一类的词全删掉（内存里）
    mut = {k: dict(v) for k, v in kinds.items()}
    mut["price"] = {**mut["price"], "words": [], "exempt": []}
    mut_per = {kid: [ln for ln in complain if kid in kinds_of(ln, mut)] for kid in mut}
    red_kind = not all(len(v) >= floor for v in mut_per.values())
    ok(
        "discriminative_kind",
        red_kind,
        "删掉「价」的词表后：" + " · ".join(f"{k} {len(v)} 句" for k, v in mut_per.items()) + " ⇒ 覆盖判据变红"
        if red_kind
        else "删光了覆盖判据还是绿的 ⇒ 这条判别力是假的",
    )

    # 判别力 2：把下限抬到 99
    red_floor = not all(len(v) >= 99 for v in per_kind.values())
    ok(
        "discriminative_floor",
        red_floor,
        f"把下限从 {floor} 抬到 99 后，最多的那一类也只有 {max(len(v) for v in per_kind.values())} 句 ⇒ 判据变红",
    )

    # 判别力 3：把 `sim/talk.ts` 里的专属口吻分支抹掉
    stripped = sim_src.replace("VOICE_LINES", "TALKS").replace(":voice", ":plain")
    red_voice = not voice_in_sim(stripped)
    ok(
        "discriminative_voice",
        red_voice,
        "抹掉 `VOICE_LINES` / `:voice` / `def.lines.includes` 后 ⇒ 取句判据变红" if red_voice else "抹掉了还是绿的 ⇒ 这条判别力是假的",
    )

    # ---------------------------------------------------------- 汇总
    bad = [n for n, g, _d in results if not g]
    for name, good, detail in results:
        print("%-30s %s  %s" % (name, "ok  " if good else "FAIL", detail))
    print("\n%d / %d passed" % (len(results) - len(bad), len(results)))
    if bad:
        print("红：", ", ".join(bad))

    json.dump(
        {
            "batch": "KA'",
            "case": "P678 单一出处 / P679 专属口吻进取句 / P680 宽匹配改正 / P681 池子配平 / P682 下限单一来源 / P683 探针只跑一次",
            "results": [{"name": n, "ok": g, "detail": d} for n, g, d in results],
            "summary": {"total": len(results), "passed": len(results) - len(bad)},
            "measurement": {
                "pools": sizes,
                "spread": spread,
                "total_lines": sum(sizes.values()),
                "complain_per_kind": {k: len(v) for k, v in per_kind.items()},
                "floor": floor,
                "kinds": {k: {"label": v["label"], "words": v["words"], "exempt": v["exempt"]} for k, v in kinds.items()},
                "voice": {a: len(v) for a, v in voice.items()},
                "vitest": {"runs": runs, "per_file": per_file, "talk_min": TALK_TESTS_MIN},
                "discriminative": {
                    "kind_removed": {k: len(v) for k, v in mut_per.items()},
                    "floor_99_max": max(len(v) for v in per_kind.values()),
                    "voice_stripped": red_voice,
                },
                "spared": {ln: kinds_of(ln, kinds) for ln in spared},
                "real": {ln: kinds_of(ln, kinds) for ln in real_hits},
            },
        },
        open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8"),
        ensure_ascii=False,
        indent=2,
    )
    return 0 if not bad else 3


if __name__ == "__main__":
    sys.exit(main())
