# -*- coding: utf-8 -*-
import json, collections, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
d = json.loads((HERE / "deep-diag.json").read_text(encoding="utf-8"))["desktop"]
for t, v in d.items():
    c = collections.Counter()
    for x in v["dash"]:
        parts = x["p"].split(">")
        tail = ">".join(parts[-2:]) if len(parts) > 1 else parts[-1]
        c[(tail, x["style"], x["w"], x["side"])] += 1
    print("##", t, len(v["dash"]))
    for k, n in c.most_common(16):
        print("   ", n, k)
