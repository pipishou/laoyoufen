from PIL import Image, ImageChops
from pathlib import Path
root=Path("game/data/evidence/framediff/framediff_probe")
for state in ("recipe",):
    a=Image.open(root/"baseline"/state/"375x667.png").convert("RGB")
    b=Image.open(root/"shots"/state/"375x667.png").convert("RGB")
    for dy in (-2,-1,0,1,2):
        for dx in (-1,0,1):
            w=a.width-abs(dx); h=a.height-abs(dy)
            ca=a.crop((max(0,-dx),max(0,-dy),max(0,-dx)+w,max(0,-dy)+h))
            cb=b.crop((max(0,dx),max(0,dy),max(0,dx)+w,max(0,dy)+h))
            d=ImageChops.difference(ca,cb)
            px=sum(1 for v in d.getdata() if v!=(0,0,0))
            print(state,"shift",dx,dy,"diff",px)
