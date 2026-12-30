# -*- coding: utf-8 -*-
from pathlib import Path
from PIL import Image, ImageChops

root = Path(r"D:\项目\REA\REA\重构\老友粉店")
base = root / "game/data/evidence/framediff/framediff_probe/baseline/shop/1440x900.png"
shot = root / "game/data/evidence/framediff/framediff_probe/shots/shop/1440x900.png"
a = Image.open(base).convert("RGB")
b = Image.open(shot).convert("RGB")
d = ImageChops.difference(a, b)
bbox = d.getbbox()
print("size", a.size, b.size, "bbox", bbox)
if bbox:
    x0, y0, x1, y1 = bbox
    print("w,h", x1 - x0, y1 - y0)
    crop_a = a.crop((max(0, x0 - 20), max(0, y0 - 20), min(a.width, x1 + 20), min(a.height, y1 + 20)))
    crop_b = b.crop((max(0, x0 - 20), max(0, y0 - 20), min(a.width, x1 + 20), min(a.height, y1 + 20)))
    crop_a.save(root / "runs/W0-mb110/diff-shop-base-crop.png")
    crop_b.save(root / "runs/W0-mb110/diff-shop-shot-crop.png")
    # 统计差异像素
    px = d.load()
    n = 0
    for yy in range(y0, y1):
        for xx in range(x0, x1):
            if px[xx, yy] != (0, 0, 0):
                n += 1
    print("changed pixels", n)
