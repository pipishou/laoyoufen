# -*- coding: utf-8 -*-
"""把 MB104′ 块从文件末尾移到 MB103′ 块之前（mb103-deep.test.ts 以 MB103 标记切尾，要求尾段只有 4 条规则）。"""
from pathlib import Path

p = Path(r"D:\项目\REA\REA\重构\老友粉店\game\src\ui\classic-v5-deep.css")
s = p.read_text(encoding="utf-8")
m104 = "/* ---------- 批 MB104′"
m103 = "/* ---------- 批 MB103′"
i104 = s.find(m104)
i103 = s.find(m103)
assert i104 > i103 > 0, (i104, i103)
block = s[i104:].rstrip() + "\n\n"
rest = s[:i104].rstrip() + "\n\n"
s2 = rest[:i103].rstrip() + "\n\n" + block + rest[i103:]
with open(str(p), "w", encoding="utf-8", newline="\n") as f:
    f.write(s2)
print("moved; len", len(s), "->", len(s2), "i104", i104, "i103", i103)
