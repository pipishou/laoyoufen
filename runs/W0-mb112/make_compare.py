# -*- coding: utf-8 -*-
"""MB112′ 前后对比图合成（只读真截图，不改像素内容，仅裁切/等比缩放/排版标注）。"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "compare"
OUT.mkdir(exist_ok=True)
FONT = r"C:\Windows\Fonts\msyh.ttc"
FONT_B = r"C:\Windows\Fonts\msyhbd.ttc"


def f(size: int, bold: bool = False):
    return ImageFont.truetype(FONT_B if bold else FONT, size)


def text(draw, xy, s, font, fill):
    draw.text(xy, s, font=font, fill=fill)


def portrait_compare() -> Path:
    ph = 1060
    pw = int(780 * ph / 1688)  # 490
    gap = 40
    margin = 32
    header = 138
    footer = 70
    W = margin * 2 + pw * 2 + gap
    H = header + ph + footer
    im = Image.new("RGB", (W, H), "#171820")
    d = ImageDraw.Draw(im)
    text(d, (margin, 18), "竖屏 390×844 · 默认背景：改造前 vs 改造后", f(28, True), "#f5c84d")
    text(d, (margin, 62), "同一真实流程截图（seed=11，准备阶段含引导卡）；真机/真实 Safari 仍 not_run", f(15), "#c7b9a4")
    left = Image.open(ROOT / "baseline" / "portrait-prep-A_current.png").convert("RGB").resize((pw, ph), Image.LANCZOS)
    right = Image.open(ROOT / "after" / "portrait-classic-clean.png").convert("RGB").resize((pw, ph), Image.LANCZOS)
    x1 = margin
    x2 = margin + pw + gap
    y = header
    for x, label, color in ((x1, "改造前 · 顶部一条像素店景", "#f0a6a0"), (x2, "改造后 · 整屏像素餐厅铺满", "#9bd6a8")):
        d.rectangle([x - 2, y - 2, x + pw + 2, y + ph + 2], outline="#d7a343", width=2)
        im.paste(left if x == x1 else right, (x, y))
    d.rectangle([x1, header - 32, x1 + pw, header - 8], fill="#3a2326")
    d.rectangle([x2, header - 32, x2 + pw, header - 8], fill="#1f3a2c")
    text(d, (x1 + 8, header - 31), "改造前 · 只有顶部 244 屏px 有店景，下方露出裸画布", f(14, True), "#ffd9d4")
    text(d, (x2 + 8, header - 31), "改造后 · cover 铺满 390×844，无裸地板与硬切缝", f(14, True), "#d8f5e2")
    text(d, (margin, H - 48), "门店图仍是同一套像素 V5；只改皮肤排版（object-fit: cover），不改经济/存档/玩法。", f(15), "#e8dcc0")
    out = OUT / "portrait-bg-before-after.png"
    im.save(out, optimize=True)
    return out


def desktop_topbar_compare() -> Path:
    src_box = (110, 0, 1330, 84)  # x0,y0,x1,y1
    cw = src_box[2] - src_box[0]
    ch = src_box[3] - src_box[1]
    scale = 1.5
    w = int(cw * scale)
    h = int(ch * scale)
    margin = 32
    header = 104
    label_h = 34
    gap = 22
    W = margin * 2 + w
    H = header + label_h + h + gap + label_h + h + 104
    im = Image.new("RGB", (W, H), "#171820")
    d = ImageDraw.Draw(im)
    text(d, (margin, 18), "桌面 1440×900 · 顶栏：改造前 vs 改造后（真截图裁切 ×1.5）", f(28, True), "#f5c84d")
    text(d, (margin, 60), "同一状态：开店前准备阶段（现金 ¥15,000 / 评价 3.0 / 今日客流 0/200 / 常客 0 / 喜好 0/72 / 员工 0）", f(15), "#c7b9a4")
    before = Image.open(ROOT / "baseline" / "desktop-classic-hud-prep.png").convert("RGB").crop(src_box).resize((w, h), Image.LANCZOS)
    after = Image.open(ROOT / "after" / "desktop-classic-hud-prep.png").convert("RGB").crop(src_box).resize((w, h), Image.LANCZOS)
    y = header
    d.rectangle([margin, y, margin + w, y + label_h - 6], fill="#3a2326")
    text(d, (margin + 10, y + 2), "改造前 · 数据标签被压成竖排，营业胶囊被挤窄；字号 11px 且标签可折行", f(16, True), "#ffd9d4")
    y += label_h
    d.rectangle([margin - 2, y - 2, margin + w + 2, y + h + 2], outline="#d7a343", width=2)
    im.paste(before, (margin, y))
    y += h + gap
    d.rectangle([margin, y, margin + w, y + label_h - 6], fill="#1f3a2c")
    text(d, (margin + 10, y + 2), "改造后 · 12/13px、nowrap 单行、不再挤压；设置/音乐文字保留，数值没有变", f(16, True), "#d8f5e2")
    y += label_h
    d.rectangle([margin - 2, y - 2, margin + w + 2, y + h + 2], outline="#d7a343", width=2)
    im.paste(after, (margin, y))
    y += h + 22
    text(d, (margin, y), "只改皮肤 CSS（宽屏媒体查询内、仅 classic V5 命中）；不改 DOM 顺序、不改文案/数值、不改 topbar 高度。", f(15), "#e8dcc0")
    text(d, (margin, y + 28), "注：店名由开局随机取名（左「老友粉店」/ 右「秀灵饮食店」），两次会话取名不同；对比只看顶栏排版。", f(14), "#c7b9a4")
    out = OUT / "desktop-topbar-before-after.png"
    im.save(out, optimize=True)
    return out


if __name__ == "__main__":
    for p in (portrait_compare(), desktop_topbar_compare()):
        print(p, Image.open(p).size)
