from PIL import Image, ImageChops
from pathlib import Path
root=Path(r"D:\项目\REA\REA\重构\老友粉店\runs\W0-mb110")
a=Image.open(root/"shop1440-base.png").convert("RGB")
b=Image.open(root/"shop1440-fail.png").convert("RGB")
print("sizes",a.size,b.size)
d=ImageChops.difference(a,b)
print("bbox",d.getbbox())
px=d.load(); w,h=d.size
rows=[]
for y in range(h):
    c=sum(1 for x in range(w) if px[x,y]!=(0,0,0))
    if c: rows.append((y,c))
print("rows diff",len(rows),"total",sum(c for _,c in rows))
print("first",rows[:20]); print("last",rows[-24:])
for y in sorted(set([0,1,2,3,4,5,6,7,8,9,10,800,801,802,803,804,805,806,807,808,810,812,814,816,817,818,819,820])):
    if y<h and (y<12 or y>795): print(y,"base",a.getpixel((500,y)),"fail",b.getpixel((500,y)))
