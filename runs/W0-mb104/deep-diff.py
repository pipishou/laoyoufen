# -*- coding: utf-8 -*-
"""对比 deep-style.before.json / deep-style.json，列出变化的 computed style 字段。"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
a = json.loads((HERE / "deep-style.before.json").read_text(encoding="utf-8"))
b = json.loads((HERE / "deep-style.json").read_text(encoding="utf-8"))
for tab in a:
    for k in a[tab]:
        if k == "pane":
            continue
        x, y = a[tab].get(k), b[tab].get(k)
        if x is None or y is None:
            if x != y:
                print(f"{tab:10s} {k:34s} {x} -> {y}")
            continue
        for f in ("bg", "color", "opacity", "bt", "bb", "bl", "br", "shadow"):
            if x.get(f) != y.get(f):
                print(f"{tab:10s} {k:34s} {f:8s} {x.get(f)} -> {y.get(f)}")
