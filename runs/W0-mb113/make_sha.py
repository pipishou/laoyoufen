# -*- coding: utf-8 -*-
"""MB113′ 归档 SHA256 清单：对比图、决策记录、文档、源码、探针与候选产物。可重复运行覆盖自身。"""
from pathlib import Path
import hashlib

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs" / "W0-mb113" / "SHA256SUMS.txt"
items = []
fixed = [
    "docs/批MB113-广西像素风-2027-01-01.md",
    "docs/ACCEPTANCE.md",
    ".junshi/ledger.md",
    ".junshi/decision-cards/2027-01-01-MB113-全链路打磨候选是否合并上线.md",
    "runs/W0-mb113/decision-request.md",
    "runs/W0-mb113/decision-card.md",
    "runs/W0-mb113/after-measure.json",
    "runs/W0-mb113/other.json",
    "runs/W0-mb113/summary.json",
    "runs/W0-mb113/make_sha.py",
    "runs/W0-mb113/online_check_mb113.py",
    "runs/W0-mb113/online-check.log",
    "runs/W0-mb113/online-check-fail1.log",
    "runs/W0-mb113/W0-online-mb113.json",
    "runs/W0-mb113/deploy.log",
    "runs/W0-mb113/compare/index.html",
    "game/index.html",
    "game/src/ui/hud.ts",
    "game/src/ui/classic-v5-polish.css",
    "game/tools/mb113-polish.test.ts",
    "game/tools/mb110-a11y.test.ts",
    "tools/gate/mb113_probe.py",
    "tools/gate/mb110_probe.py",
    "tools/gate/mb109_p1433_probe.py",
    "game/data/evidence/mb113-2027-01-01/mb113-probe.json",
    "game/dist/index.html",
    "game/dist/sw.js",
    "game/dist/assets/index-CHJW0cSq.js",
    "game/dist/assets/index-BTFO-rCi.css",
]
for rel in fixed:
    p = ROOT / rel
    if p.exists() and p.is_file():
        items.append(rel)
for pat in [
    "docs/assets/mb113/*.png",
    "runs/W0-mb113/compare/*.png",
    "runs/W0-mb113/before/*.png",
    "runs/W0-mb113/after/*.png",
    "runs/W0-mb113/W0-online-mb113-*.png",
]:
    for p in sorted(ROOT.glob(pat)):
        if p.is_file():
            items.append(p.relative_to(ROOT).as_posix())
seen = set()
lines = []
for rel in items:
    if rel in seen:
        continue
    seen.add(rel)
    h = hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
    lines.append(f"{h}  {rel}")
with open(OUT, "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(lines) + "\n")
print(f"wrote {OUT.relative_to(ROOT)} ({len(lines)} files)")
