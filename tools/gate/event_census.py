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
  python -X utf8 tools/gate/event_census.py --check             # 断言口径与基线（不符 exit 1）

口径（批 MB18′ / P871 —— 写死在这里，别再另发明一套）：
  事件正文长度一律报 **chars**（去标记后的字符数，含标点、不含 HTML/标签）；
  「折算行」（lines320）只作旁证 —— 它随字体与宽度漂，跨作品比较**不用**它；
  cjk 是同一段文字里中日韩字符的个数（标点不算），用来验「chars 里有没有混进英文/标记」。
  `--check` 拿 chars 的基线（条数 / min / 中位 / max）比对；换 `--metric` 跑同一份断言
  必然翻红 —— 那是**故意的**：它证明这条断言真的钉住了口径，不是自说自话。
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

# 批 MB18′ / P871：主口径 = chars。折算行只是旁证，别拿它跟别的作品比长度。
METRICS = ("chars", "cjk", "bytes", "lines320")
LINES320_FOLD = 22  # 320×640 实测：正文宽 286 CSS px ÷ 字号 13 px ≈ 22 个全角字一行
CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]")
# `--check` 的基线：全表（events.ts + events-more.ts）按 chars 口径的四个数。
EXPECT = {"count": 83, "min": 20, "median": 31, "max": 73}


def unescape(s: str) -> str:
    """只还原 TS 字符串里真会出现的转义（\\" 与 \\\\），不碰中文。"""
    return s.replace('\\"', '"').replace("\\\\", "\\")


def cjk_count(s: str) -> int:
    """中日韩字符个数（标点与空格不算）—— 用来验 chars 里没混进英文或标记。"""
    return len(CJK_RE.findall(s or ""))


def lines320(n_chars: int) -> int:
    """按 320×640 实测折行：每行 `LINES320_FOLD` 个全角字，不足一行按一行算。

    只作旁证（口径见文件头）：同一句话在 375 档会少折一行、在 1440 档一行都不折，
    所以它不能当跨作品比较的尺子；`--check` 的主断言永远在 chars 上。
    """
    return max(1, -(-int(n_chars) // LINES320_FOLD))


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
            # 批 MB18′ / P871：chars 是主口径；bodyChars 留作别名（mb17b 的探针与测试按老名字读）。
            "chars": len(body_text),
            "bodyChars": len(body_text),
            "cjk": cjk_count(body_text),
            "bytes": len(body_text.encode("utf-8")),
            "lines320": lines320(len(body_text)),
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


def stats(values: list[int]) -> dict:
    """四个数一起给：min / 中位 / max / 均值（中位用 statistics.median，别自己排序取中间）。"""
    return {
        "min": min(values),
        "median": statistics.median(values),
        "max": max(values),
        "mean": round(sum(values) / len(values), 1),
    }


def build(files: list[Path], metric: str = "chars") -> dict:
    """`metric` 决定 min/中位/max/直方图算在哪一列上；`byMetric` 永远四种口径都给。"""
    if metric not in METRICS:
        raise SystemExit("metric 只能是 %s，收到 %r" % ("/".join(METRICS), metric))
    rows = []
    for f in files:
        if not f.exists():
            raise SystemExit("找不到数据文件：%s" % f)
        rows.extend(scan_file(f))
    if not rows:
        raise SystemExit("一个事件都没解析出来 —— 先看正则是不是跟数据形状脱钩了")
    lens = [int(r[metric]) for r in rows]
    rows_sorted = sorted(rows, key=lambda r: int(r[metric]), reverse=True)
    res = {
        "files": [f.name for f in files],
        "metric": metric,
        "count": len(rows),
        "histogram": histogram(lens),
        "byMetric": {m: stats([int(r[m]) for r in rows]) for m in METRICS},
        "longest": rows_sorted[0],
        "top5": [{k: r[k] for k in ("id", "title", "chars", "cjk", "lines320", "choices", "longestLabel", "file")} for r in rows_sorted[:5]],
        "events": rows,
    }
    res.update(stats(lens))
    return res


def check(res: dict) -> list[str]:
    """`--check` 的判定本体（纯函数）：返回差在哪；空列表 = 过。

    基线只对 chars 成立；换口径（bytes / lines320 / cjk）跑同一份断言必然列差 ——
    这正是判据的判别力，不是 bug。
    """
    bad: list[str] = []
    if res["count"] != EXPECT["count"]:
        bad.append("条数 %s ≠ 基线 %s" % (res["count"], EXPECT["count"]))
    for k in ("min", "median", "max"):
        if res[k] != EXPECT[k]:
            bad.append("%s %s ≠ 基线 %s" % (k, res[k], EXPECT[k]))
    over = [r["id"] for r in res["events"] if int(r["cjk"]) > int(r["chars"])]
    if over:
        bad.append("cjk > chars 的事件 %d 条：%s" % (len(over), "、".join(over[:5])))
    if res["metric"] != "chars" and bad:
        bad.append("（口径是 %s，不是 chars —— 上面每一条都在说「换了口径」）" % res["metric"])
    return bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", action="append", default=None,
                    help="只扫这个文件（可重复）；不给就扫 events.ts + events-more.ts")
    ap.add_argument("--json", default=None, help="把完整结果写成 JSON")
    ap.add_argument("--quiet", action="store_true", help="只打一行汇总")
    ap.add_argument("--metric", default="chars", choices=METRICS,
                    help="主口径列（默认 chars；换别的跑 --check 会翻红，那是故意的）")
    ap.add_argument("--check", action="store_true", help="断言基线（条数/min/中位/max 与 cjk≤chars），不符 exit 1")
    args = ap.parse_args()

    files = [Path(x) if Path(x).is_absolute() else (ROOT / x) for x in args.file] if args.file else list(DEFAULT_FILES)
    res = build(files, args.metric)

    if args.quiet:
        lg = res["longest"]
        print("%d 条 · min %d · 中位 %s · max %d · 最长=%s(%s)"
              % (res["count"], res["min"], res["median"], res["max"], lg["id"], lg[res["metric"]]))
    else:
        print("扫描：%s" % "、".join(res["files"]))
        print("口径：%s · 折算行只作旁证（每行 %d 个全角字，320×640 实测）" % (res["metric"], LINES320_FOLD))
        print("事件数 **%d** · 正文 %s min **%d** / 中位 **%s** / max **%d** · 均值 %.1f"
              % (res["count"], res["metric"], res["min"], res["median"], res["max"], res["mean"]))
        print("四种口径对照：" + " · ".join(
            "%s 中位 %s/max %s" % (m, res["byMetric"][m]["median"], res["byMetric"][m]["max"]) for m in METRICS))
        print("\n直方图（%s）：" % res["metric"])
        for row in res["histogram"]:
            bar = "█" * row["count"]
            print("  %-8s %3d  %s" % (row["bucket"], row["count"], bar))
        print("\n最长五条：")
        for r in res["top5"]:
            print("  %-22s %3d 字 · %d 行(320) · 选项 %d · 最长 label %d · %s"
                  % (r["id"], r["chars"], r["lines320"], r["choices"], r["longestLabel"], r["file"]))
        print("\n最长那条全文（%s · %s · %d 字）：" % (res["longest"]["id"], res["longest"]["title"], res["longest"]["chars"]))
        print("  " + res["longest"]["body"])

    if args.json:
        p = Path(args.json)
        if not p.is_absolute():
            p = ROOT / p
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
        if not args.quiet:
            print("\nwritten %s" % p)

    if args.check:
        bad = check(res)
        if bad:
            print("\n--check 不过（口径 %s）：" % res["metric"])
            for b in bad:
                print("  · " + b)
            return 1
        print("\n--check 过：%d 条 · %s min %s / 中位 %s / max %s · cjk ≤ chars 全满足"
              % (res["count"], res["metric"], res["min"], res["median"], res["max"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
