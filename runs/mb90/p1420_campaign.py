# -*- coding: utf-8 -*-
"""MB90′ P1420：八项源码/运行期消融的固定顺序实跑。日志是原始证据，不代改阈值。"""
from __future__ import annotations

import datetime
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / "evidence" / "p1420"
DEV = "http://127.0.0.1:4249/"
DEV_BOX = DEV + "?daily=box&z=/"
B88 = DEV + "?arm=B"

CASES = [
    ("mb84-base", ["tools/gate/mb84_probe.py", "--url", DEV_BOX], 0),
    ("mb84-pops", ["tools/gate/mb84_probe.py", "--url", DEV_BOX, "--mutate", "pops"], 1),
    ("mb84-market", ["tools/gate/mb84_probe.py", "--url", DEV_BOX, "--mutate", "market"], 1),
    ("mb86-base", ["tools/gate/mb86_probe.py", "--url", DEV, "--out", str(OUT / "mb86-base.json")], 0),
    ("mb86-cover", ["tools/gate/mb86_probe.py", "--url", DEV, "--mutate", "cover", "--out", str(OUT / "mb86-cover-rerun.json")], 1),
    ("mb86-instant", ["tools/gate/mb86_probe.py", "--url", DEV, "--mutate", "instant", "--out", str(OUT / "mb86-instant-rerun.json")], 1),
    ("mb87-base", ["tools/gate/mb87_probe.py", "--url", DEV, "--out", str(OUT / "mb87-base.json")], 0),
    ("mb87-all-ok", ["tools/gate/mb87_probe.py", "--url", DEV, "--mutate", "all-ok"], 1),
    ("mb87-no-arm", ["tools/gate/mb87_probe.py", "--url", DEV, "--mutate", "no-arm"], 1),
    ("mb88-base", ["tools/gate/mb88_probe.py", "--url", B88, "--out", str(OUT / "mb88-base.json")], 0),
    ("mb88-offline", ["tools/gate/mb88_probe.py", "--url", B88, "--mutate", "offline"], 1),
    ("mb88-truth", ["tools/gate/mb88_probe.py", "--url", B88, "--mutate", "truth"], 1),
]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    only = {x for x in sys.argv[1:] if not x.startswith("-")}
    for name, args, want in CASES:
        if only and name not in only:
            continue
        cmd = [sys.executable, "-X", "utf8", *args]
        started = time.monotonic()
        now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
        try:
            p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=360)
            rc, out, timed_out = p.returncode, p.stdout + ("\n--- STDERR ---\n" + p.stderr if p.stderr else ""), False
        except subprocess.TimeoutExpired as exc:
            rc, timed_out = 124, True
            raw = exc.stdout or ""
            out = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else str(raw)
        elapsed = round(time.monotonic() - started, 2)
        log = OUT / f"{name}.log"
        log.write_text(f"[{now}] {' '.join(cmd)}\nrc={rc} elapsed={elapsed}s expected={want}\n{out}\n", encoding="utf-8")
        keys = [ln for ln in out.splitlines() if any(k in ln for k in ("ALL PASS", "ALL OK", "FAILED", "SOME RED", "RED-OK", "MUTATION-CONTRACT", "RESTORED", "RED-OK", "mutate=", "FAIL ", "Error", "Traceback"))]
        rows.append({"case": name, "command": " ".join(args), "rc": rc, "want": want, "elapsed": elapsed, "timed_out": timed_out, "log": str(log.relative_to(ROOT)), "keys": keys[-12:]})
        (OUT / "campaign-rows.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"{name}: rc={rc} want={want} elapsed={elapsed}s" + (" TIMEOUT" if timed_out else ""), flush=True)
        for k in keys[-6:]:
            print("  " + k, flush=True)
    return 0 if rows and all(r["rc"] == r["want"] and not r["timed_out"] for r in rows) else 2


if __name__ == "__main__":
    raise SystemExit(main())
