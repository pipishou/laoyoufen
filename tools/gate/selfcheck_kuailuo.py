# -*- coding: utf-8 -*-
"""开罗拉面店 46 张表 ↔ 本作模块的对照自检（入库版）。

来源：批 MB12′ 做过一轮逐条对照（结论落在
`game/data/evidence/mb12-2026-12-07/selfcheck/alignment.md`），但那个生成脚本是一次性的
`.tmp_*.py`，批末按仓库规约删掉了（记成 P819）。本文件把那轮的映射表入库成
`tools/gate/kuailuo_map.json`，脚本只做**可复跑**的三件事：

1. 每个声明的模块**真的在**（`game/<path>` 存在），并现算 字节数 / 行数 / `export` 行数——
   映射表里不写死这些数字，代码一动，读数自己跟着动。
2. 结论分布**与那一轮一致**（`full 25 / part 16 / skip 6 / none 0`）；分布变了说明有人改了
   verdict 却没更新文档，`--check` 会红。
3. 能重新生成 `alignment.md` / `alignment.json`（`--md` / `--json` / `--slug`），下次对表不必再写
   一次性脚本。

用法：

    python -X utf8 tools/gate/selfcheck_kuailuo.py --check
    python -X utf8 tools/gate/selfcheck_kuailuo.py --md out.md --json out.json
    python -X utf8 tools/gate/selfcheck_kuailuo.py --slug mb13-2026-12-07   # 落证据目录

退出码：0 = 全部对得上；1 = 有模块缺失 / 分布漂移 / 结构矛盾（`full` 没模块、`none` 有模块）。

---

开罗那边的取证出处（只读，别改）：
`D:\\项目\\REA\\REA\\逆向\\_逆向上游\\TheRamenSensei\\取证\\textassets\\xls_out\\English.lproj__*.txt`
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
MAP_PATH = os.path.join(HERE, "kuailuo_map.json")

# 批 MB12′ 那一轮的结论分布；改 verdict 必须同时改这里（这是「不许悄悄漂移」的钉子）
EXPECTED_COUNTS = {"full": 25, "part": 16, "skip": 6, "none": 0}

EXPORT_RE = re.compile(r"^export\s+(?:const|function|type|interface|class|enum|abstract)\b", re.M)


def load_map(path: str = MAP_PATH) -> dict:
    return json.load(io.open(path, encoding="utf-8"))


def module_stats(rel: str) -> dict:
    """现算一个模块的行数 / 导出行数 / 字节数；文件不在就返回 {exists: False}。"""
    path = os.path.join(GAME, rel.replace("/", os.sep))
    if not os.path.isfile(path):
        return {"path": rel, "exists": False}
    src = io.open(path, encoding="utf-8", newline="").read()
    return {
        "path": rel,
        "exists": True,
        "bytes": len(src.encode("utf-8")),
        "lines": len(src.replace("\r\n", "\n").split("\n")),
        # 注释掉的 export 不该算数：剥掉行注释与块注释再数
        "exports": len(EXPORT_RE.findall(strip_comments(src))),
    }


def strip_comments(src: str) -> str:
    """去掉 `/* */` 与 `//`（不碰字符串里的 `//`，够用就行）。"""
    out = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    out = re.sub(r"(?<!:)//[^\n]*", "", out)
    return out


def audit(data: dict) -> tuple[list[dict], dict, list[str]]:
    """返回 (逐行结果, 分布, 问题列表)。问题列表为空才算过。"""
    rows = data["rows"]
    counts: dict[str, int] = {}
    problems: list[str] = []
    result: list[dict] = []
    for r in rows:
        verdict = r["verdict"]
        counts[verdict] = counts.get(verdict, 0) + 1
        mods = [module_stats(p) for p in r["modules"]]
        missing = [m["path"] for m in mods if not m["exists"]]
        if missing:
            problems.append(f"{r['table']}: 模块不存在 {missing}")
        if verdict == "full" and not r["modules"]:
            problems.append(f"{r['table']}: verdict=full 却没有任何模块")
        if verdict == "none" and r["modules"]:
            problems.append(f"{r['table']}: verdict=none 却挂了模块 {r['modules']}")
        if verdict not in ("full", "part", "skip", "none"):
            problems.append(f"{r['table']}: 未知 verdict {verdict!r}")
        result.append({
            "table": r["table"],
            "rows": r["rows"],
            "what": r["what"],
            "verdict": verdict,
            "note": r["note"],
            "modules": mods,
            "all_present": not missing,
        })
    # 没出现的档要补 0，否则 dict 直接比会因为「缺键」判漂移（本批自己踩过）
    counts = {k: counts.get(k, 0) for k in EXPECTED_COUNTS}
    if counts != EXPECTED_COUNTS:
        problems.append(f"结论分布漂移：现在 {counts}，基线 {EXPECTED_COUNTS}")
    return result, counts, problems


def to_md(result: list[dict], counts: dict) -> str:
    total = len(result)
    lines = [
        "# 开罗拉面店 46 张表 ↔ 本作对照（自动生成）",
        "",
        f"> 由 `tools/gate/selfcheck_kuailuo.py` 生成，映射表在 `tools/gate/kuailuo_map.json`；"
        f"结论分布：**有 {counts.get('full', 0)} / 部分 {counts.get('part', 0)} / "
        f"刻意不做 {counts.get('skip', 0)} / 缺 {counts.get('none', 0)}**（共 {total} 行）。",
        "> 数字是脚本现算的（字节 / 行 / `export`），表里只存路径。",
        "",
        "| 开罗表 | 原表行数 | 是什么 | 结论 | 本作模块（行数 / 导出） | 说明 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    label = {"full": "有", "part": "部分", "skip": "刻意不做", "none": "缺"}
    for r in result:
        mods = "、".join(
            f"`{m['path']}`（{m.get('lines', 0)} / {m.get('exports', 0)}）" if m.get("exists")
            else f"`{m['path']}`（**不在**）"
            for m in r["modules"]) or "—"
        lines.append(f"| `{r['table']}` | {r['rows']} | {r['what']} | {label[r['verdict']]} | {mods} | {r['note']} |")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="开罗 46 张表 ↔ 本作 对照自检")
    ap.add_argument("--check", action="store_true", help="只校验：模块都在、分布没漂、结构不矛盾")
    ap.add_argument("--md", default="", help="把 Markdown 写到这个路径")
    ap.add_argument("--json", default="", help="把 JSON 写到这个路径")
    ap.add_argument("--slug", default="", help="落到 game/data/evidence/<slug>/selfcheck/ 下（写 md + json）")
    ap.add_argument("--quiet", action="store_true", help="不打印逐行表")
    ap.add_argument("--map", default=MAP_PATH, help="用别的映射表（判别力自检用：塞一张坏表看会不会红）")
    args = ap.parse_args(argv)

    data = load_map(args.map)
    result, counts, problems = audit(data)

    if not args.quiet:
        label = {"full": "有", "part": "部分", "skip": "刻意不做", "none": "缺"}
        for r in result:
            mods = ",".join(m["path"] for m in r["modules"]) or "-"
            print(f"[{label[r['verdict']]}] {r['table']:<14} {r['rows']:>5} 行  {mods}")
    print(f"共 {len(result)} 行 · 分布 {counts} · 模块 "
          f"{sum(len(r['modules']) for r in result)} 个 · 缺失 "
          f"{sum(1 for r in result for m in r['modules'] if not m['exists'])} 个")

    payload = {"rows": result, "counts": counts, "expected": EXPECTED_COUNTS,
               "problems": problems, "ok": not problems}

    if args.md or args.json or args.slug:
        if args.slug:
            out_dir = os.path.join(GAME, "data", "evidence", args.slug, "selfcheck")
            os.makedirs(out_dir, exist_ok=True)
            args.md = args.md or os.path.join(out_dir, "alignment.md")
            args.json = args.json or os.path.join(out_dir, "alignment.json")
        if args.md:
            os.makedirs(os.path.dirname(os.path.abspath(args.md)) or ".", exist_ok=True)
            io.open(args.md, "w", encoding="utf-8", newline="\n").write(to_md(result, counts))
            print("→", args.md)
        if args.json:
            os.makedirs(os.path.dirname(os.path.abspath(args.json)) or ".", exist_ok=True)
            io.open(args.json, "w", encoding="utf-8", newline="\n").write(
                json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
            print("→", args.json)

    for p in problems:
        print("✗", p)
    print("== ok ==" if not problems else f"== {len(problems)} 个问题 ==")
    if args.check and problems:
        return 1
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
