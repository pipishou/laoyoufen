# -*- coding: utf-8 -*-
"""这一份 `game/dist` 是谁构建的（批 BT′ / P527）。

两个窗口共享同一个 `game/dist/`：A 窗 `npm run -s build` 出的包，会被 B 窗的 preview 读到，
于是「我验的是谁构建的包」说不清 —— 批 BR′ 已经出现过一次「旧 dist 没重建、两条假红」。

做法：build 之后（或每次开跑前）写一份 `game/dist/.build-stamp.json`：

    {"asset": "assets/index-xxxx.js", "sha256": "…", "bytes": 1774965,
     "built_at": "2026-11-30T…", "cwd": "…", "head": "d776160", "slug": "bt"}

探针开跑前读它、在报告里打印，并和自己看到的那一份做比对：

    python -X utf8 tools/gate/build_stamp.py            # 写 + 打印
    python -X utf8 tools/gate/build_stamp.py --check    # 只读，过期就 exit 3
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "game" / "dist"
STAMP = DIST / ".build-stamp.json"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _git_head() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=str(ROOT), capture_output=True, text=True, timeout=10
        )
        return out.stdout.strip() or "?"
    except Exception:  # noqa: BLE001 —— 没有 git 也要能算 stamp
        return "?"


def snapshot() -> dict:
    """现在这份 dist 的指纹（没有 dist 就返回 {"missing": True}）。"""
    index = DIST / "index.html"
    if not index.is_file():
        return {"missing": True, "dist": str(DIST)}
    html = index.read_text(encoding="utf-8", errors="replace")
    asset = ""
    for token in html.split('"'):
        if token.startswith("./assets/") and token.endswith(".js"):
            asset = token[2:]
            break
    js = DIST / asset if asset else None
    return {
        "missing": False,
        "asset": asset or "(没找到 assets/index-*.js)",
        "sha256": _sha256(js) if js and js.is_file() else "",
        "bytes": js.stat().st_size if js and js.is_file() else 0,
        "built_at": datetime.fromtimestamp(js.stat().st_mtime).isoformat(timespec="seconds") if js and js.is_file() else "",
        "cwd": os.getcwd(),
        "head": _git_head(),
    }


def write(slug: str = "") -> dict:
    snap = snapshot()
    snap["slug"] = slug or os.environ.get("GATE_SLOT", "")
    snap["written_at"] = datetime.now().isoformat(timespec="seconds")
    if not snap["missing"]:
        STAMP.parent.mkdir(parents=True, exist_ok=True)
        STAMP.write_text(json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8")
    return snap


def read() -> dict:
    """读已写的 stamp；没有就现算一份（标 `derived: True`，不冒充「构建时写的」）。"""
    if STAMP.is_file():
        try:
            data = json.loads(STAMP.read_text(encoding="utf-8"))
            data["derived"] = False
            return data
        except Exception:  # noqa: BLE001
            pass
    data = snapshot()
    data["derived"] = True
    return data


def words(snap: dict) -> str:
    """一行字：给探针报告用。"""
    if snap.get("missing"):
        return "dist 不存在（先 npm run -s build）"
    # 前缀 dist/ 是给 P527 用的：指纹必须自己说清「我量的是哪一份产物」，
    # 而不是让读的人自己去猜（批 BS′ 复跑时 bt_probe 就要求这行里有 dist）。
    return "dist/%s · %s B · sha %s · built %s · HEAD %s%s" % (
        snap.get("asset", "?"),
        snap.get("bytes", 0),
        (snap.get("sha256") or "")[:12],
        snap.get("built_at", "?"),
        snap.get("head", "?"),
        "（现算，不是构建时写的）" if snap.get("derived") else "",
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只读；stamp 与 dist 指纹对不上就 exit 3")
    ap.add_argument("--slug", default="", help="哪个窗口写的（记进 stamp）")
    args = ap.parse_args()
    if args.check:
        snap = read()
        print("[build_stamp] " + words(snap))
        live = snapshot()
        if live.get("missing"):
            print("[build_stamp] dist 不存在")
            return 3
        if not snap.get("derived") and snap.get("sha256") != live.get("sha256"):
            print("[build_stamp] stamp 与当前 dist 对不上 —— 有人重新 build 过，stamp 过期了")
            return 3
        return 0
    snap = write(args.slug)
    print("[build_stamp] " + words(snap))
    print("[build_stamp] → %s" % STAMP)
    return 0 if not snap.get("missing") else 3


if __name__ == "__main__":
    sys.exit(main())
