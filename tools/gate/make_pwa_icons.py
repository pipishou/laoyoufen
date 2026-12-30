#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从可审计的 16×16 像素网格重建四个 PWA 图标（P1437）。

事实来源
--------
* docs/手机BJ′-2026-11-28.md §2.1：四个图标由 game/.tmp_make_icons.py
  以 PIL、16 格像素网格生成；maskable 主体占画布 0.66，其余占 0.94。
  该临时脚本已不在仓库中，本文件是根据现存 PNG 像素反推出来的可复现版本。
* 画布始终是 size×size 的不透明 RGBA；底色墨褐，网格以画布中心居中，
  每个逻辑格占 size*coverage/16，格边界取 floor(origin + i*step)。
  用 Fraction 做精确有理数运算，避免浮点边界误差。
* 文档只点名了墨底、米白、红汤、绿酸笋、金豆豉五色；现存四张 PNG 还含
  第六色 #c9b28f（沙色，用于碗脚和两处小点），故色板也把它固定下来。
  网格与六色都是对现存 PNG 的逐像素实测（见 test_pwa_icons.py），
  不是新增授权或改变原图。

安全边界
--------
--out 是必填项：脚本没有默认输出目录，不会默认覆盖 game/public/icons。
需要更新正式图标时，由人显式指定路径或自行拷贝生成结果。

用法
----
    python -X utf8 tools/gate/make_pwa_icons.py --out <临时目录>
"""

from __future__ import annotations

import argparse
import hashlib
from fractions import Fraction
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

from PIL import Image, ImageDraw


GRID_SIZE = 16

# 符号 -> RGBA。b=墨底，w=米白，r=红汤，s=沙色，g=绿酸笋，y=金豆豉。
PALETTE: Dict[str, Tuple[int, int, int, int]] = {
    "b": (47, 33, 24, 255),      # #2f2118
    "w": (255, 253, 246, 255),   # #fffdf6
    "r": (181, 73, 58, 255),     # #b5493a
    "s": (201, 178, 143, 255),   # #c9b28f (文档未点名；现存 PNG 实测)
    "g": (47, 125, 79, 255),     # #2f7d4f
    "y": (184, 145, 47, 255),    # #b8912f
}

# 16 行 × 16 列。该网格同时适用于 32 和 512 像素输出；尺寸差异只在几何缩放。
PIXEL_GRID: Tuple[str, ...] = (
    "bbbbbbbbbbbbbbbb",
    "bbbbsbbbbbbsbbbb",
    "bbbbbbbbbbbbbbbb",
    "bbbbbggbbbyybbbb",
    "bbbbbggbbbbbbbbb",
    "bbbwwwwbwwwwwbbb",
    "bbrrrrrrrrrrrrbb",
    "bwwwwwwwwwwwwwwb",
    "bwwwwwwwwwwwwwwb",
    "bbwwwwwwwwwwwwbb",
    "bbbwwwwwwwwwwbbb",
    "bbbbwwwwwwwwbbbb",
    "bbbbbwwwwwwbbbbb",
    "bbbbbbssssbbbbbb",
    "bbbbbbbbbbbbbbbb",
    "brrrrrrrrrrrrrrb",
)


class IconSpec:
    """一个 PWA 图标的输出规格。coverage 用精确有理数表示 0.94 / 0.66。"""

    __slots__ = ("filename", "size", "coverage", "purpose")

    def __init__(self, filename: str, size: int, coverage: Fraction, purpose: str) -> None:
        self.filename = filename
        self.size = size
        self.coverage = coverage
        self.purpose = purpose


ICON_SPECS: Tuple[IconSpec, ...] = (
    IconSpec("favicon-32.png", 32, Fraction(47, 50), "any"),
    IconSpec("icon-192.png", 192, Fraction(47, 50), "any"),
    IconSpec("icon-512.png", 512, Fraction(47, 50), "any"),
    IconSpec("icon-512-maskable.png", 512, Fraction(33, 50), "maskable"),
)


def _validate_grid() -> None:
    if len(PIXEL_GRID) != GRID_SIZE:
        raise ValueError("PIXEL_GRID must have 16 rows")
    for row_index, row in enumerate(PIXEL_GRID):
        if len(row) != GRID_SIZE:
            raise ValueError(
                "PIXEL_GRID row %d has %d cells, expected %d"
                % (row_index, len(row), GRID_SIZE)
            )
        unknown = sorted(set(row) - set(PALETTE))
        if unknown:
            raise ValueError(
                "PIXEL_GRID row %d uses unknown symbols: %r" % (row_index, unknown)
            )


def grid_bounds(size: int, coverage: Fraction) -> List[int]:
    """返回 17 个像素边界，第 i 格为 [b[i], b[i+1])。

    origin 和 step 都是 Fraction：先精确计算网格在画布中的居中位置与格宽，
    再对每个边界向下取整。这样三张 0.94 图和一张 0.66 图都能逐像素对齐。
    """

    if size <= 0:
        raise ValueError("size must be positive")
    if not (Fraction(0) < coverage <= Fraction(1)):
        raise ValueError("coverage must be in (0, 1]")
    origin = Fraction(size) * (Fraction(1) - coverage) / 2
    step = Fraction(size) * coverage / GRID_SIZE
    bounds = [int(origin + i * step) for i in range(GRID_SIZE + 1)]
    if len(set(bounds)) != GRID_SIZE + 1:
        raise ValueError("coverage/size collapses a grid cell to zero pixels")
    return bounds


def render_icon(size: int, coverage: Fraction) -> Image.Image:
    """按网格和色板绘制一张 size×size 的不透明 RGBA 图。"""

    _validate_grid()
    bounds = grid_bounds(size, coverage)
    image = Image.new("RGBA", (size, size), PALETTE["b"])
    draw = ImageDraw.Draw(image)
    for row in range(GRID_SIZE):
        for col in range(GRID_SIZE):
            symbol = PIXEL_GRID[row][col]
            if symbol == "b":
                continue
            x0, x1 = bounds[col], bounds[col + 1]
            y0, y1 = bounds[row], bounds[row + 1]
            # Pillow rectangle 的两端都含；转成半开区间 [x0,x1) × [y0,y1)。
            draw.rectangle((x0, y0, x1 - 1, y1 - 1), fill=PALETTE[symbol])
    return image


def write_icons(out_dir: Path) -> List[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    written: List[Path] = []
    for spec in ICON_SPECS:
        target = out_dir / spec.filename
        image = render_icon(spec.size, spec.coverage)
        image.save(target, format="PNG")
        written.append(target)
    return written


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Reconstruct the four PWA icons from the audited 16x16 pixel grid."
    )
    parser.add_argument(
        "--out",
        required=True,
        type=Path,
        help="输出目录（必填；不会默认写入 game/public/icons）",
    )
    return parser


def main(argv: Sequence[str] = None) -> int:
    args = build_parser().parse_args(argv)
    out_dir = args.out.expanduser().resolve()
    written = write_icons(out_dir)
    for spec, path in zip(ICON_SPECS, written):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        print(
            "wrote %s  %dx%d  purpose=%s  coverage=%.2f  bytes=%d  sha256=%s"
            % (
                path,
                spec.size,
                spec.size,
                spec.purpose,
                float(spec.coverage),
                path.stat().st_size,
                digest,
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
