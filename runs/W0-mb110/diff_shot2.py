# -*- coding: utf-8 -*-
from pathlib import Path
from PIL import Image, ImageChops

root = Path(r"D:\项目\REA\REA\重构\老友粉店")
base = root / "game/data/evidence/framediff/framediff_probe/baseline/shop/1440x900.png"
shot = root / "game/data/evidence/framediff/framediff_probe/shots/shop/1440x900.png"
a = Image.open(base).convert("RGB")
b = Image.open(shot).convert("RGB")
d = ImageChops.difference(a, b)
# 逐行统计变化像素，找变化带
rows = []
px = d.load()
for y in range(a.height):
    cnt = 0
    for x in range(a.width):
        if px[x, y] != (0, 0, 0):
            cnt += 1
    if cnt:
        rows.append((y, cnt))
# 合并连续行
bands = []
for y, c in rows:
    if bands and y <= bands[-1][1] + 1:
        bands[-1][1] = y
        bands[-1][2] += c
    else:
        bands.append([y, y, c])
print("bands", bands[:20], "total", len(bands))
# 放大差异
amp = d.point(lambda v: min(255, v * 8))
amp.save(root / "runs/W0-mb110/diff-shop-amplified.png")
# 裁出前三个 band 的范围
for i, (y0, y1, c) in enumerate(bands[:6]):
    crop = b.crop((0, max(0, y0 - 30), a.width, min(a.height, y1 + 30)))
    crop.save(root / f"runs/W0-mb110/diff-band-{i}.png")
    print("band", i, y0, y1, c)
