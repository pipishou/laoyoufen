# -*- coding: utf-8 -*-
"""逐月对比：改权重前（data/standin-mb37.txt）vs 后（runs/mb35c2/03-standin-raw.txt）。"""
import io
import re
import sys

ROOT = r"D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork52"
OLD = ROOT + r"\game\data\standin-mb37.txt"
NEW = ROOT + r"\runs\mb35c2\03-standin-raw.txt"


def months(path):
    text = io.open(path, encoding="utf-8", errors="replace").read()
    seeds = re.split(r"=== 种子 (\d)[^\n]*", text)
    out = {}
    for i in range(1, len(seeds), 2):
        sid = seeds[i]
        body = seeds[i + 1]
        rows = []
        for line in body.splitlines():
            m = re.search(r"\bM(\d\d) (.*)", line)
            if m:
                rows.append((int(m.group(1)), line.strip()))
        out[sid] = rows
    return out


o, n = months(OLD), months(NEW)
for sid in sorted(n):
    om = dict(o.get(sid, []))
    nm = dict(n[sid])
    same = [k for k in nm if om.get(k) == nm[k]]
    diff = [k for k in nm if k in om and om[k] != nm[k]]
    print(f"种子 {sid}: 新月数 {len(nm)} · 逐字相同 {len(same)} · 不同 {len(diff)} · 月序号 {diff[:6]}")
    for k in diff[:3]:
        print("  旧 M%02d %s" % (k, om[k]))
        print("  新 M%02d %s" % (k, nm[k]))
    print()
