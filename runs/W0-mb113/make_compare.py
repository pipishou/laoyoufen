# -*- coding: utf-8 -*-
"""把 MB113 改前 / 改后真截图拼成带说明的对比板（归档 docs/assets/mb113/）。"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
BEFORE = ROOT / "runs" / "W0-mb113" / "before"
AFTER = ROOT / "runs" / "W0-mb113" / "after"
OUT = ROOT / "docs" / "assets" / "mb113"
OUT.mkdir(parents=True, exist_ok=True)

FONT_B = r"C:\Windows\Fonts\msyhbd.ttc"
FONT_R = r"C:\Windows\Fonts\msyh.ttc"
BG = "#14161f"
PANEL = "#202331"
WHITE = "#f4ead2"
MUTED = "#a9b0c3"
GOLD = "#f5c84d"
RED = "#d9534f"
GREEN = "#4fa36b"


def f(size: int, bold: bool = False):
    return ImageFont.truetype(FONT_B if bold else FONT_R, size)


def text(draw, xy, s, size, color=WHITE, bold=False, anchor="la"):
    draw.text(xy, s, font=f(size, bold), fill=color, anchor=anchor)


def crop_scaled(path: Path, box, scale=1.0) -> Image.Image:
    im = Image.open(path).convert("RGB").crop(box)
    if scale != 1.0:
        im = im.resize((int(round(im.width * scale)), int(round(im.height * scale))), Image.LANCZOS)
    return im


def rounded(draw, xy, radius=18, fill=PANEL, outline="#343a50", width=2):
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def make_board(name, title, sub, left_img, right_img, before_note, after_note, footer, W=1360, img_y=170, footer_lines=2):
    pad = 40
    gap = 40
    lw, lh = left_img.size
    rw, rh = right_img.size
    total = lw + gap + rw
    x0 = (W - total) // 2
    labels_y = img_y - 46
    img_h = max(lh, rh)
    footer_y = img_y + img_h + 26
    H = footer_y + 40 + footer_lines * 34 + 22
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    # 顶部金线
    d.rectangle((0, 0, W, 6), fill=GOLD)
    text(d, (pad, 26), title, 34, WHITE, True)
    text(d, (pad, 76), sub, 19, MUTED)
    # 左右标签
    text(d, (x0, labels_y), "改前", 22, RED, True)
    text(d, (x0 + 58, labels_y), before_note, 18, MUTED)
    rx = x0 + lw + gap
    text(d, (rx, labels_y), "改后", 22, GREEN, True)
    text(d, (rx + 58, labels_y), after_note, 18, MUTED)
    # 图片（圆角裁切背景，再贴图）
    for img, ix, badge_color in ((left_img, x0, RED), (right_img, rx, GREEN)):
        w, h = img.size
        d.rounded_rectangle((ix - 3, img_y - 3, ix + w + 3, img_y + h + 3), radius=10, fill="#0b0c12", outline=badge_color, width=3)
        im.paste(img, (ix, img_y))
    # 底部说明
    d.line((pad, footer_y - 10, W - pad, footer_y - 10), fill="#343a50", width=2)
    for i, line in enumerate(footer):
        color = GOLD if i == 0 else WHITE
        text(d, (pad, footer_y + i * 34), line, 21 if i == 0 else 18, color, i == 0)
    out = OUT / name
    im.save(out, optimize=True)
    print(out, im.size)


# ── ① 桌面 · 味道卡 ─────────────────────────────────────────────
box_d = (118, 100, 360, 380)  # 242×280
make_board(
    "01-desktop-taste.png",
    "① 桌面 · 味道卡：四行折行 → 两行对齐小表",
    "老友粉店 · classic V5 · 1440×900 · 开局等客（同一状态、同一只读 VM，只改呈现）",
    crop_scaled(BEFORE / "desktop-clean.png", box_d, 2.0),
    crop_scaled(AFTER / "desktop-clean.png", box_d, 2.0),
    "main 6e1bad87",
    "MB113 本地候选",
    [
        "卡高 260.4 → 223.0 px（省 37.4 px）｜ 指标文本 4 行 → 2 行 ｜ 0 溢出（7 个字段 scrollWidth = clientWidth）",
        "四维条占宽 4×8 = 32 px → 9×10.9 ≈ 117 px；选中档金底、最高档红底金边；数值与改造前逐项同值。",
    ],
)

# ── ② 竖屏 · 开市引导 ───────────────────────────────────────────
box_p = (0, 200, 780, 660)  # 780×460 → ×0.8 = 624×368
make_board(
    "02-portrait-guide.png",
    "② 竖屏 390×844 · 新手引导：重复关闭键与孤字「60」",
    "同一局开市瞬间；截图按 DPR2 采集后等比缩小。只动 V5 表现层，不改引导文案与按钮事件",
    crop_scaled(BEFORE / "portrait-guide.png", box_p, 0.8),
    crop_scaled(AFTER / "portrait-guide.png", box_p, 0.8),
    "main 6e1bad87",
    "MB113 本地候选",
    [
    "改前：目标条与教练卡各一个「先关掉」，教练尾行孤字「60」；改后：目标条只留「去配方」，教练 2 行均衡",
        "目标条高 61.6 px、教练卡高 94.6 px；3 个主按钮仍 ≥44 px（实际 44.0–51.6 px），无重叠、页宽 390 不横溢。",
    ],
)

# ── ③ 竖屏 · 账本断词 ───────────────────────────────────────────
box_l = (0, 560, 780, 1050)  # 780×490 → ×0.8 = 624×392
make_board(
    "03-portrait-ledger.png",
    "③ 竖屏 390×844 · 账本：中文短语不再从词中间断开",
    "同一账本页（开局第一日）；只给账本正文加 word-break:keep-all，优先在间隔号 / 空格处换行",
    crop_scaled(BEFORE / "portrait-ledger.png", box_l, 0.8),
    crop_scaled(AFTER / "portrait-ledger.png", box_l, 0.8),
    "main 6e1bad87",
    "MB113 本地候选",
    [
        "改前：「…零售净 ¥0 · 比」/「赛奖金…」；改后：「…零售净 ¥0 ·」/「比赛奖金 ¥0 · 事件红包 ¥0 · 顾客回礼 ¥0」",
        "9 个账本词组逐字命中（堂食 / 分店营收 / 打包净 / 零售净 / 比赛奖金 / 事件红包 / 顾客回礼 / 房租 / 工资）；词内跨行 0 处",
        "无文字越出账本右边界（越界 0 行）；页宽 390 = 视口宽，账本 scrollWidth = clientWidth。",
    ],
    footer_lines=3,
)
