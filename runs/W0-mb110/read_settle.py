import json
from pathlib import Path
root=Path(r"D:\项目\REA\REA\重构\老友粉店\game\data\evidence\framediff\framediff_probe")
s=json.loads((root/"settle.json").read_text(encoding="utf-8"))
for r in s.get("rows",[]):
    if r.get("state")=="shop" and r.get("viewport")=="1440x900": print("settle",r)
for name in ["last-run.json","report.json"]:
    p=root/name
    if p.exists():
        d=json.loads(p.read_text(encoding="utf-8"))
        print(name, "keys", list(d)[:10])
        # find shop 1440 rows
        def walk(o,path=""):
            if isinstance(o,dict):
                if o.get("state")=="shop" and o.get("viewport")=="1440x900": print("  hit",path,{k:o[k] for k in list(o)[:10]})
                for k,v in o.items(): walk(v,path+"/"+k)
            elif isinstance(o,list):
                for i,v in enumerate(o): walk(v,path+f"[{i}]")
        walk(d)
