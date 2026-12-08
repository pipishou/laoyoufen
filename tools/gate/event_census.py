# -*- coding: utf-8 -*-
"""事件正文普查（批 MB17′ · 解 P852 的第一半）—— **纯读**，不执行 TS、不碰产品代码。

为什么需要它：批 MB15′ 给事件弹窗加了 `max-height` + `overflow-y: auto`（P844），
但当时「长正文」只有探针注入的 900 句样本，真实数据从没量过。这份脚本把
`game/src/data/events.ts` + `events-more.ts` 里每条事件的正文长度、选项数、最长选项
label 字符数抖出来，输出分布，供 `mb17b_probe.py` 决定「真实最长那条」是哪条。

用法：
  python -X utf8 tools/gate/event_census.py                     # 默认两个数据文件
  python -X utf8 tools/gate/event_census.py --file game/src/data/events.ts
  python -X utf8 tools/gate/event_census.py --json game/data/evidence/mb17b-2026-12-08/census.json
  python -X utf8 tools/gate/event_census.py --quiet             # 只打一行汇总（给别的脚本抠）
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FILES = (
    ROOT / "game" / "src" / "data" / "events.ts",
    ROOT / "game" / "src" / "data" / "events-more.ts",
)

ID_RE = re.compile(r'^\s{2,}id:\s*"((?:[^"\\]|\\.)*)"', re.M)
BODY_RE = re.compile(r'^\s{4,}body:\s*"((?:[^"\\]|\\.)*)"', re.M)
TITLE_RE = re.compile(r'^\s{4,}title:\s*"((?:[^"\\]|\\.)*)"', re.M)
LABEL_RE = re.compile(r'label:\s*"((?:[^"\\]|\\.)*)"')
BUCKETS = ((1, 30), (31, 40), (41, 50), (51, 60), (61, 70), (71, 80), (81, 10 ** 6))


def unescape(s: str) -> str:
    """只还原 TS 字符串里真会出现的转义（\\" 与 \\\\），不碰中文。"""
    return s.replace('\\"', '"').replace("\\\\", "\\")


def scan_file(path: Path) -> list[dict]:
    """按 `id:` 把源码切成一条条事件，再在段内取 body / title / label。"""
    text = path.read_text(encoding="utf-8")
    marks = list(ID_RE.finditer(text))
    out = []
    for i, m in enumerate(marks):
        start = m.end()
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        seg = text[start:end]
        body = BODY_RE.search(seg)
        title = TITLE_RE.search(seg)
        labels = [unescape(x) for x in LABEL_RE.findall(seg)]
        body_text = unescape(body.group(1)) if body else ""
        out.append({
            "file": path.name,
            "id": unescape(m.group(1)),
            "title": unescape(title.group(1)) if title else "",
            "body": body_text,
            "bodyChars": len(body_text),
            "choices": len(labels),
            "longestLabel": max((len(x) for x in labels), default=0),
            "longestLabelText": max(labels, key=len) if labels else "",
        })
    return out


def histogram(values: list[int]) -> list[dict]:
    rows = []
    for lo, hi in BUCKETS:
        n = sum(1 for v in values if lo <= v <= hi)
        label = "%d–%d" % (lo, hi) if hi < 10 ** 6 else "%d+" % lo
        rows.append({"bucket": label, "count": n})
    return rows


def build(files: list[Path]) -> dict:
    rows = []
    for f in files:
        if not f.exists():
            raise SystemExit("找不到数据文件：%s" % f)
        rows.extend(scan_file(f))
    lens = [r["bodyChars"] for r in rows]
    if not lens:
        raise SystemExit("一个事件都没解析出来 —— 先看正则是不是跟数据形状脱钩了")
    rows_sorted = sorted(rows, key=lambda r: r["bodyChars"], reverse=True)
    return {
        "files": [f.name for f in files],
        "count": len(rows),
        "min": min(lens),
        "median": statistics.median(lens),
        "max": max(lens),
        "mean": round(sum(lens) / len(lens), 1),
        "histogram": histogram(lens),
        "longest": rows_sorted[0],
        "top5": [{k: r[k] for k in ("id", "title", "bodyChars", "choices", "longestLabel", "file")} for r in rows_sorted[:5]],
        "events": rows,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", action="append", default=None,
                    help="只扫这个文件（可重复）；不给就扫 events.ts + events-more.ts")
    ap.add_argument("--json", default=None, help="把完整结果写成 JSON")
    ap.add_argument("--quiet", action="store_true", help="只打一行汇总")
    args = ap.parse_args()

    files = [Path(x) if Path(x).is_absolute() else (ROOT / x) for x in args.file] if args.file else list(DEFAULT_FILES)
    res = build(files)

    if args.quiet:
        lg = res["longest"]
        print("%d 条 · min %d · 中位 %s · max %d · 最长=%s(%s)"
              % (res["count"], res["min"], res["median"], res["max"], lg["id"], lg["bodyChars"]))
    else:
        print("扫描：%s" % "、".join(res["files"]))
        print("事件数 **%d** · 正文字符 min **%d** / 中位 **%s** / max **%d** · 均值 %.1f"
              % (res["count"], res["min"], res["median"], res["max"], res["mean"]))
        print("\n直方图（正文字符数）：")
        for row in res["histogram"]:
            bar = "█" * row["count"]
            print("  %-8s %3d  %s" % (row["bucket"], row["count"], bar))
        print("\n最长五条：")
        for r in res["top5"]:
            print("  %-22s %3d 字 · 选项 %d · 最长 label %d · %s" % (r["id"], r["bodyChars"], r["choices"], r["longestLabel"], r["file"]))
        print("\n最长那条全文（%s · %s · %d 字）：" % (res["longest"]["id"], res["longest"]["title"], res["longest"]["bodyChars"]))
        print("  " + res["longest"]["body"])

    if args.json:
        p = Path(args.json)
        if not p.is_absolute():
            p = ROOT / p
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
        if not args.quiet:
            print("\nwritten %s" % p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
