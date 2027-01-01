from PIL import Image, ImageChops
from pathlib import Path
root=Path("game/data/evidence/framediff/framediff_probe")
for state in ("recipe","recipe-price","recipe-score"):
    a=Image.open(root/"baseline"/state/"375x667.png").convert("RGBA")
    b=Image.open(root/"shots"/state/"375x667.png").convert("RGBA")
    print(state, a.size, b.size)
    if a.size!=b.size:
        w=min(a.width,b.width); h=min(a.height,b.height)
        a=a.crop((0,0,w,h)); b=b.crop((0,0,w,h))
    d=ImageChops.difference(a,b)
    rows=[]
    for y in range(d.height):
        n=sum(1 for x in range(d.width) if d.getpixel((x,y))[:3]!=(0,0,0))
        if n: rows.append((y,n))
    print(" diff rows", len(rows), "first", rows[:12], "last", rows[-6:])
    # sample colors at a text pixel on both
    pts=[(8,12),(10,20),(20,30),(30,130),(100,50)]
    print(" samples", [(p, a.getpixel(p), b.getpixel(p)) for p in pts])
