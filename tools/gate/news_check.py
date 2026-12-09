#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""新闻句子口径门（批 MB21′，解 P915）。

口径写在 game/src/data/news.ts 顶部；这里把它变成一条能跑的判据：

    python -X utf8 tools/gate/news_check.py --check

全 25 条都过 → rc=0，并打印「25 条 · 最长 N 字」；任何一条越界 → rc=1 并逐条点名。
（任务书 §三 写的是「22 条」，那是按旧表估的；逐条点过数据表，实际是 25 条 —— 这里钉实际条数。）
判据只有五条（口径原文在 news.ts 顶部，改口径要同时改这里）：

  1. 长度：模板字面 10–34 字（{店}{街}{段}{同行} 各按 2 字计）。
  2. 收尾：必须以「。」结尾，一行一句。
  3. 禁词：恭喜/热烈/喜报/再创/佳绩/盛大/火爆/爆款/突破/增长/营业额/本店/你/您/%/¥/￥。
  4. 占位符：只许 {店} {街} {段} {同行}。
  5. 条数：必须正好 25 条，且与数据表里的 id 条数一致（少一条就是有人把报删了）。
"""
import argparse
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NEWS_TS = os.path.join(ROOT, "game", "src", "data", "news.ts")

MIN_LEN = 10
MAX_LEN = 34
EXPECT_COUNT = 25
PLACEHOLDER = re.compile(r"\{(?:店|街|段|同行)\}")
ID_RE = re.compile(r'\bid:\s*"(n_[a-z0-9_]+)"')
ANY_BRACE = re.compile(r"\{[^}]*\}")
# effect 那几格的 line 是 "demand"/"cost"，不是句子
LINE_RE = re.compile(r'\bline:\s*"([^"]*)"')
BANNED = ["恭喜", "热烈", "喜报", "再创", "佳绩", "盛大", "火爆", "爆款", "突破", "增长",
          "营业额", "本店", "你", "您", "%", "¥", "￥"]


def read(path):
    with io.open(path, "r", encoding="utf-8") as f:
        return f.read()


def sentences(src):
    out = []
    for m in LINE_RE.finditer(src):
        text = m.group(1)
        if text in ("demand", "cost"):
            continue
        out.append(text)
    return out


def width(text):
    """占位符按 2 字计（{街} → 街街）"""
    return len(PLACEHOLDER.sub("店店", text))


def check_line(idx, text):
    bad = []
    w = width(text)
    if w < MIN_LEN or w > MAX_LEN:
        bad.append("长度 %d 字（要 %d–%d）" % (w, MIN_LEN, MAX_LEN))
    if not text.endswith("。"):
        bad.append("句末不是「。」")
    for word in BANNED:
        if word in text:
            bad.append("含禁词「%s」" % word)
    for brace in ANY_BRACE.findall(text):
        if not PLACEHOLDER.fullmatch(brace):
            bad.append("非法占位符 %s" % brace)
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="跑全表口径检查")
    args = ap.parse_args()

    src = read(NEWS_TS)
    lines = sentences(src)
    problems = []
    widths = []
    for i, text in enumerate(lines, 1):
        widths.append(width(text))
        for bad in check_line(i, text):
            problems.append("第 %d 条「%s」：%s" % (i, text, bad))

    if len(lines) != EXPECT_COUNT:
        problems.append("条数 %d（要 %d）" % (len(lines), EXPECT_COUNT))
    ids = ID_RE.findall(src)
    if len(ids) != len(lines):
        problems.append("句子 %d 条但 id %d 个（对不上：要么漏了 id，要么漏了 line）" % (len(lines), len(ids)))

    if problems:
        for p in problems:
            print("FAIL " + p)
        print("%d 条 · 最长 %d 字 · 越界 %d 处" % (len(lines), max(widths) if widths else 0, len(problems)))
        return 1

    print("%d 条 · 最长 %d 字" % (len(lines), max(widths)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
