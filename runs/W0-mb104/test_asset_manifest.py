#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MB104/P1437 自测：真实调用 tools/gate/asset_manifest.py 的 main()，核对退出码 0/1。

用法：python -X utf8 runs/W0-mb104/test_asset_manifest.py
"""
import copy
import importlib.util
import io
import json
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve()
ROOT = HERE.parents[2]  # runs/W0-mb104/test_asset_manifest.py -> 仓库根
TOOL = ROOT / "tools" / "gate" / "asset_manifest.py"
MANIFEST = ROOT / "game" / "public" / "assets.manifest.json"


def load_tool():
    spec = importlib.util.spec_from_file_location("asset_manifest", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(mod, argv):
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = mod.main(argv)
    return rc, buf.getvalue()


def main():
    mod = load_tool()
    base = json.loads(MANIFEST.read_text(encoding="utf-8"))
    results = []

    def check(name, expect_rc, argv):
        rc, out = run(mod, argv)
        ok = rc == expect_rc
        results.append(ok)
        tail = out.strip().splitlines()[-1] if out.strip() else ""
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: rc={rc} (expect {expect_rc}) | {tail}")

    # 1. 正常清单必须过（退出码 0）
    check("baseline-pass", 0, ["--root", str(ROOT), "--manifest", str(MANIFEST)])
    # 2. --self-test 必须全绿（退出码 0）
    check("self-test-mode", 0, ["--root", str(ROOT), "--manifest", str(MANIFEST), "--self-test"])

    def tmp_manifest(mutate):
        data = copy.deepcopy(base)
        mutate(data)
        fh = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.close()
        return fh.name

    # 3. 改坏 sha256 → 必须报红（退出码 1）
    p = tmp_manifest(lambda d: d["assets"][1].__setitem__("sha256", "0" * 64))
    check("bad-sha256-red", 1, ["--root", str(ROOT), "--manifest", p])
    # 4. 删掉 license 字段 → 必须报红
    p = tmp_manifest(lambda d: d["assets"][1].pop("license"))
    check("missing-license-red", 1, ["--root", str(ROOT), "--manifest", p])
    # 5. 路径指向不存在的文件 → 必须报红
    def missing(d):
        d["assets"][1]["path"] = "game/public/icons/nope.png"
    p = tmp_manifest(missing)
    check("missing-file-red", 1, ["--root", str(ROOT), "--manifest", p])
    # 6. commercial=false 却标 approved → 必须报红
    def bad_commercial(d):
        e = d["assets"][1]
        e["status"] = "approved"
        e["source"] = {"type": "original", "author": "test", "model": None, "date": None}
        e["license"] = {"spdx": "MIT", "file": "AGENTS.md", "commercial": False, "territory": "worldwide"}
        e["review"] = {"by": "test", "date": "2026-12-29", "noThirdPartyMarks": True, "aiHumanChecked": True}
    p = tmp_manifest(bad_commercial)
    check("commercial-false-approved-red", 1, ["--root", str(ROOT), "--manifest", p])
    # 7. 把 REA 逆向路径塞进 path → 必须报红
    def rea_path(d):
        d["assets"][1]["path"] = "../REA/逆向/_逆向上游/TheRamenSensei/x.png"
    p = tmp_manifest(rea_path)
    check("rea-path-red", 1, ["--root", str(ROOT), "--manifest", p])
    # 8. 不存在的 manifest 文件 → 退出码 1
    check("missing-manifest-red", 1, ["--root", str(ROOT), "--manifest", str(ROOT / "runs/W0-mb104/nope.json")])

    ok = all(results)
    print(f"UNITTEST RESULT: {'PASS' if ok else 'FAIL'}  cases={len(results)} passed={sum(1 for r in results if r)}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
