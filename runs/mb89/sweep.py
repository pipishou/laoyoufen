#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MB89′ 全量扫批器：逐支真跑，不并行，不自改源码/阈值。

清单在 sweep-manifest.tsv。每支独立日志落到 evidence/sweep/<name>.txt，
增量写 evidence/sweep-summary.tsv。超时由本脚本自设（不是靠人盯流）。

建议用 --probe-root 指向与测试对象同一 commit 的干净 worktree：
探针的生产代码/单测/证据原样，只把 git diff 范围守卫与 MB89 自己的
未提交运行记录隔开。执行前后只清理该临时 worktree；当前工作树与
4250 preview 都不碰。
"""
from __future__ import annotations

import argparse
import csv
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
MANIFEST = HERE / "sweep-manifest.tsv"
EVID = HERE / "evidence"
SWEEP = EVID / "sweep"
SUMMARY = EVID / "sweep-summary.tsv"
FIELDS = ["probe", "command", "rc", "elapsed_s", "key_reading", "attribution", "log"]


def rows_from_manifest() -> list[dict[str, str]]:
    with MANIFEST.open("r", encoding="utf-8", newline="") as f:
        data = [line for line in f if line.strip() and not line.startswith("#")]
    return list(csv.DictReader(data, fieldnames=[
        "name", "script", "target", "base_url", "mode", "owner",
        "expected", "timeout_s", "note",
    ], delimiter="\t"))


def git(root: Path, *args: str) -> str:
    p = subprocess.run(["git", *args], cwd=str(root), stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                       errors="replace", timeout=40)
    if p.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} rc={p.returncode}: {p.stdout[-500:]}")
    return p.stdout.strip()


def remove_probe_deps(root: Path) -> None:
    """只摘掉 runner 自建的依赖 junction，绝不递归碰真实 node_modules。"""
    link = root / "game" / "node_modules"
    if os.name == "nt" and link.exists():
        attrs = os.lstat(link).st_file_attributes
        if attrs & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            os.rmdir(link)
    elif getattr(link, "is_junction", lambda: False)():
        os.rmdir(link)
    elif link.is_symlink():
        link.unlink()


def ensure_probe_deps(probe_root: Path, repo_here: Path) -> None:
    """临时隔离树默认没有 gitignore 的 node_modules；为需要页内/盒内真跑
    vitest 的旧探针挂一个 junction。仅在单支执行期间存在，前后都只摘链接。"""
    link = probe_root / "game" / "node_modules"
    target = repo_here / "game" / "node_modules"
    if probe_root == repo_here or not target.is_dir():
        return
    if link.exists() or link.is_symlink():
        remove_probe_deps(probe_root)
    if os.name != "nt":
        link.symlink_to(target, target_is_directory=True)
        return
    mk = subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(link), str(target)],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        encoding="utf-8", errors="replace", timeout=30,
    )
    if mk.returncode != 0:
        raise RuntimeError("创建临时依赖 junction 失败: " + (mk.stdout or "")[-300:])


def reset_probe_tree(root: Path, expected: str) -> None:
    remove_probe_deps(root)
    if git(root, "rev-parse", "--short=8", "HEAD") != expected[:8]:
        raise RuntimeError("probe-root HEAD 不符预期 " + expected[:8])
    git(root, "reset", "--hard", "HEAD")
    git(root, "clean", "-fd")
    if git(root, "status", "--porcelain"):
        raise RuntimeError("probe-root 清理后仍脏")


def reading(output: str, rc: int, timed_out: bool) -> str:
    """只做读数提取，不把预期值当实测；原日志是事实源。"""
    if timed_out:
        return "TIMEOUT（无最终汇总；见原始日志）"
    pats = [
        r"ALL PASS\s+(\d+\s*/\s*\d+)",
        r"ALL OK\s+(\d+\s*/\s*\d+)",
        r"SUMMARY\s+(\d+\s*/\s*\d+)",
        r"RESULT\s+passed=(\d+)\s+total=(\d+)",
        r"(\d+)\s*/\s*(\d+)\s*(?:PASS|passed|tests? passed)",
        r"passed\s+(\d+)\s*/\s*(\d+)",
        r"(\d+)/(\d+)\s+passed",
    ]
    found: list[str] = []
    for pat in pats:
        for m in re.finditer(pat, output, re.I):
            if m.lastindex == 2:
                val = f"{m.group(1)}/{m.group(2)}"
            else:
                val = re.sub(r"\s+", "", m.group(1))
            if val not in found:
                found.append(val)
    failed = len(re.findall(r"(?m)^FAIL\b", output))
    if found:
        return ("; ".join(found[:3]) + (f"; FAIL行={failed}" if failed else ""))[:300]
    tail = [x.strip() for x in output.splitlines() if x.strip()]
    if tail:
        # 优先含 pass/fail/rc/all ok 的末尾行，否则末行。
        preferred = [x for x in tail if re.search(r"(?i)\b(?:pass|passed|failed|fail|ok|rc\s*=|done)\b", x)]
        return (preferred[-1] if preferred else tail[-1])[-300:]
    return f"无 stdout（rc={rc}）"


def attribution(expected: str, rc: int, timed_out: bool) -> tuple[str, bool]:
    """返回 (归属, 是否意外红)。旧债只在清单预登记；不拿本脚本新增豁免。"""
    if expected == "pass":
        if rc == 0 and not timed_out:
            return "绿（现行/卫生口径）", False
        return ("超时—待W0判定（非已入账旧债）" if timed_out else "新红—未入账，停报W0"), True
    if rc == 0 and not timed_out:
        return f"旧债{expected}—本次已绿（待W0核账）", False
    if timed_out:
        return f"旧债{expected}—本次超时，未确认原红项（非新判定）", False
    return f"旧债{expected}—已入账，不计新红", False


def write_summary(rows: list[dict[str, object]]) -> None:
    EVID.mkdir(parents=True, exist_ok=True)
    # --only 是续扫/复核：按探针名替换实测行，其余已实测行保留；最终顺序仍取43支清单。
    # 注意每支生效 URL 以本表行的 command 为准（若旧表来自旧清单，--only 重跑会更新它）。
    merged: dict[str, dict[str, object]] = {}
    if SUMMARY.is_file():
        with SUMMARY.open("r", encoding="utf-8", newline="") as f:
            merged = {x["probe"]: x for x in csv.DictReader(f, delimiter="\t")}
    merged.update({str(x["probe"]): x for x in rows})
    order = [x["name"] for x in rows_from_manifest()]
    rows = [merged[n] for n in order if n in merged]
    tmp = SUMMARY.with_suffix(".tsv.tmp")
    with tmp.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    tmp.replace(SUMMARY)


def main() -> int:
    global MANIFEST
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe-root", default="", help="与 preview 同 commit 的干净 worktree；省略则当前工作树")
    ap.add_argument("--expected-head", default="0809ed6b")
    ap.add_argument("--only", default="", help="逗号分隔 probe 名；留空跑全部")
    ap.add_argument("--timeout-scale", type=float, default=1.0)
    ap.add_argument("--manifest", default=str(MANIFEST))
    args = ap.parse_args()
    MANIFEST = Path(args.manifest).resolve()
    repo_here = HERE.parents[1]
    # preview 4250 由仓库根 main 工作树提供（dist 是 gitignore 产物）；隔离树只取同一份
    # 已构建页面用于需要读取 dist 做体积/哈希对照的探针。不复制进提交、不重建页面。
    # B 段合并后在本树重建：优先用本树新 dist 供隔离树对照，避免拿根树旧产物。
    preview_repo = repo_here if (repo_here / "game" / "dist").is_dir() else repo_here.parents[2]
    probe_root = Path(args.probe_root).resolve() if args.probe_root else repo_here
    if probe_root == repo_here and not args.probe_root:
        raise SystemExit("拒绝在带 MB89 运行记录的当前树直接测 m_tree；请给 --probe-root 干净同commit worktree")
    if not (probe_root / "tools" / "gate").is_dir():
        raise SystemExit("probe-root 无 tools/gate: " + str(probe_root))
    rows = rows_from_manifest()
    if len(rows) != 43 or len({r["name"] for r in rows}) != 43:
        raise SystemExit("清单应恰为 43 支且无重名")
    only = {x.strip() for x in args.only.split(",") if x.strip()}
    if only:
        rows = [r for r in rows if r["name"] in only]
    SWEEP.mkdir(parents=True, exist_ok=True)
    EVID.mkdir(parents=True, exist_ok=True)
    print(f"[sweep] {len(rows)} probes probe_root={probe_root}", flush=True)
    done: list[dict[str, object]] = []
    unexpected = False
    for r in rows:
        name, script, timeout_s = r["name"], r["script"], max(1, round(float(r["timeout_s"]) * args.timeout_scale))
        if not (probe_root / script).is_file():
            raise SystemExit(f"清单缺脚本 {script}")
        reset_probe_tree(probe_root, args.expected_head)
        # P1410 续（W0 授权）：mb82 是盒时代探针，固定盒口径；只给临时测试树
        # 叠加本窗的这一个已审补丁，不提交进产品、不改旧断言或阈值。
        if name == "mb82" and probe_root != repo_here:
            shutil.copyfile(repo_here / "tools/gate/mb82_probe.py",
                            probe_root / "tools/gate/mb82_probe.py")
        preview_dist = preview_repo / "game" / "dist"
        if probe_root != preview_repo and preview_dist.is_dir():
            if (probe_root / "game" / "dist").exists():
                shutil.rmtree(probe_root / "game" / "dist")
            shutil.copytree(preview_dist, probe_root / "game" / "dist")
        ensure_probe_deps(probe_root, repo_here)
        argv = [sys.executable, "-X", "utf8", script, "--url", r["base_url"]]
        cmd_display = "python -X utf8 " + script + " --url " + r["base_url"]
        t0 = time.monotonic()
        tstamp = datetime.now().astimezone().isoformat(timespec="seconds")
        timed_out = False
        # 新进程组，超时可连同浏览器/子进程一并收掉；输出走管道而非终端流。
        p = subprocess.Popen(argv, cwd=str(probe_root), stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                             errors="replace", creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
        try:
            out, _ = p.communicate(timeout=timeout_s)
            rc = p.returncode
        except subprocess.TimeoutExpired:
            timed_out = True
            rc = 124
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
            else:
                os.killpg(p.pid, signal.SIGKILL)
            out, _ = p.communicate()
        elapsed = time.monotonic() - t0
        out = out or ""
        key = reading(out, rc, timed_out)
        attribution_text, is_unexpected = attribution(r["expected"], rc, timed_out)
        log_path = SWEEP / f"{name}.txt"
        header = (
            f"# MB89′ sweep · {name}\n"
            f"# when={tstamp} probe_root={probe_root} head={args.expected_head[:8]} target={r['target']}\n"
            f"# URL口径={r['mode']} owner={r['owner']} expected={r['expected']}\n"
            f"# command: {cmd_display}\n"
            f"# timeout_s={timeout_s} rc={rc} elapsed_s={elapsed:.2f} key={key}\n"
            f"# attribution={attribution_text}\n"
            "=" * 72 + "\n"
        )
        with log_path.open("w", encoding="utf-8", newline="\n") as lf:
            lf.write(header + out + ("" if out.endswith("\n") else "\n") +
                     f"\n# end rc={rc} elapsed_s={elapsed:.2f}\n")
        row = {
            "probe": name, "command": cmd_display, "rc": rc,
            "elapsed_s": f"{elapsed:.1f}", "key_reading": key,
            "attribution": attribution_text,
            "log": log_path.relative_to(repo_here).as_posix(),
        }
        done.append(row)
        write_summary(done)
        print(f"[{len(done):02d}/{len(rows):02d}] {name}: rc={rc} {elapsed:.1f}s {key} | {attribution_text}", flush=True)
        reset_probe_tree(probe_root, args.expected_head)
        if is_unexpected:
            unexpected = True
            print(f"[sweep] UNEXPECTED RED {name}; stop and report W0. See {log_path}", flush=True)
            break
    ok = sum(1 for x in done if x["rc"] == 0)
    old_debt = sum(1 for x in done if "旧债" in str(x["attribution"]) and x["rc"] != 0)
    print(f"[sweep] finished {len(done)}/{len(rows)} rc0={ok} old_debt_red={old_debt} unexpected={unexpected}", flush=True)
    return 2 if unexpected else 0


if __name__ == "__main__":
    raise SystemExit(main())
