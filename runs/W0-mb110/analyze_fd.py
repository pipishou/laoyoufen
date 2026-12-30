from PIL import Image, ImageChops
from pathlib import Path
root=Path(r"D:\项目\REA\REA\重构\老友粉店\game\data\evidence\framediff\framediff_probe")
a=Image.open(root/"baseline"/"shop"/"1440x900.png").convert("RGB")
b=Image.open(root/"shots"/"shop"/"1440x900.png").convert("RGB")
print("sizes",a.size,b.size)
d=ImageChops.difference(a,b)
bb=d.getbbox(); print("bbox",bb)
px=d.load(); w,h=d.size
rows=[]
for y in range(h):
    c=sum(1 for x in range(w) if px[x,y]!=(0,0,0))
    if c: rows.append((y,c))
print("rows diff",len(rows),"first",rows[:12],"last",rows[-16:])
# sample colors at y 0,1,804,805,806,817,818 for x=500
for y in [0,1,2,803,804,805,806,807,816,817,818,819]:
    if y<h: print(y,"base",a.getpixel((500,y)),"shot",b.getpixel((500,y)))
