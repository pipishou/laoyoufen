#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""像素字体子集化（批 MB48b′ · 首屏轻量化）。

来源（留档，勿删）
  TakWolf/fusion-pixel-font 2026.11.10 · 12px-proportional-otf.woff2（4.9 MB）
  → 取 zh_hans 子集，694,824 B，存档为
    game/src/ui/fonts/fusion-pixel-12px-proportional-sc.full.woff2

输入
  字符集 = 扫 `game/src/**/*.{ts,html}` + `game/index.html` 里出现的全部可打印字符
  （含中文 / ASCII / 数字 / 标点；控制字符与换行丢掉）。

输出
  game/src/ui/fonts/fusion-pixel-12px-proportional-sc.woff2（子集，目标是 ≤150 KB）

复现
  python -X utf8 game/scripts/subset-font.py            # 重新生成子集
  python -X utf8 game/scripts/subset-font.py --check    # 只核对：子集 cmap 是否覆盖当前源码字符

说明
  · 子集与原字体字形轮廓一致（只删未用到的字形），所以已有画面逐像素不变；
  · 以后往文案里加新字，单测 `game/tools/font-coverage.test.ts` 与
    `python -X utf8 game/scripts/subset-font.py --check` 都会红 —— 重跑本脚本即可；
  · 本脚本不改 CSS / index.html，只写字体文件本身。
"""
import io
import os
import sys

from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                      # .../game
FONTS = os.path.join(ROOT, "src", "ui", "fonts")
FULL = os.path.join(FONTS, "fusion-pixel-12px-proportional-sc.full.woff2")
OUT = os.path.join(FONTS, "fusion-pixel-12px-proportional-sc.woff2")
SRC = os.path.join(ROOT, "src")
INDEX = os.path.join(ROOT, "index.html")
TARGET = 150 * 1024

# 除了源码里出现的字，再兜底几个一定会用到的（数字/标点/省略号/货币/全角空格）
FALLBACK = set(chr(c) for c in range(0x20, 0x7F)) | set("¥¥·—…「」『』、。《》【】（）℃%／＋－×÷●○★☆▲▼◆◇•")


def scan_chars():
    chars = set()
    for dp, _dn, fn in os.walk(SRC):
        for f in fn:
            if f.endswith((".ts", ".html")):
                chars |= set(io.open(os.path.join(dp, f), encoding="utf-8").read())
    chars |= set(io.open(INDEX, encoding="utf-8").read())
    chars |= FALLBACK
    return set(ch for ch in chars if ord(ch) >= 0x20)


def codepoints(chars):
    return sorted(ord(c) for c in chars)


def subset_cmd(unicodes, out):
    """用 pyftsubset 的同一入口（fontTools.subset）生成子集 woff2。"""
    from fontTools import subset as _subset

    argv = [
        FULL,
        "--output-file=" + out,
        "--flavor=woff2",
        "--unicodes=" + ",".join("U+%04X" % cp for cp in unicodes),
        "--layout-features=*",
        "--glyph-names",
        "--symbol-cmap",
        "--legacy-cmap",
        "--notdef-glyph",
        "--notdef-outline",
        "--recommended-glyphs",
        "--name-IDs=*",
        "--name-legacy",
        "--name-languages=*",
    ]
    return _subset.main(argv)


def main():
    chars = scan_chars()
    # 消融用：--check 时额外塞进几个字，验「缺字判据」真会红（单测 / 探针用）
    if "--inject" in sys.argv:
        i = sys.argv.index("--inject")
        if i + 1 < len(sys.argv):
            chars |= set(ch for ch in sys.argv[i + 1] if ord(ch) >= 0x20)
    cps = codepoints(chars)
    if "--check" in sys.argv:
        if not os.path.exists(OUT):
            print("FAIL 没有子集文件:", OUT)
            return 2
        cmap = TTFont(OUT).getBestCmap()
        full_cmap = TTFont(FULL).getBestCmap() if os.path.exists(FULL) else {}
        # 判据只对「全量字体本来有字形」的字成立；全量也没有的（›−∞🔥 等）本来就靠系统回落，
        # 不算子集缺字（列出来供人看一眼）。
        in_full = [ch for ch in chars if ord(ch) in full_cmap]
        fallback = sorted(ch for ch in chars if ord(ch) not in full_cmap and ord(ch) >= 0x20)
        miss = sorted(ch for ch in in_full if ord(ch) not in cmap)
        print("源码字符 %d 个（全量有条形 %d，全量亦无走回落 %d）；子集字形 %d 个；缺 %d 个" % (
            len(chars), len(in_full), len(fallback), len(cmap), len(miss)))
        if fallback:
            print("走系统回落的字:", "".join(fallback)[:200])
        if miss:
            print("缺字:", "".join(miss)[:200])
            return 1
        print("OK 子集覆盖全部源码字符")
        return 0
    if not os.path.exists(FULL):
        print("找不到原全量字体:", FULL)
        print("请先把原始 694,824 B 的 woff2 改名为 fusion-pixel-12px-proportional-sc.full.woff2")
        return 2
    subset_cmd(cps, OUT)
    size = os.path.getsize(OUT)
    print("字符 %d → %s = %d B (%.1f KB)%s" % (
        len(chars), os.path.basename(OUT), size, size / 1024.0,
        "" if size <= TARGET else "  !! 超过 150 KB 目标"))
    if size > TARGET:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
