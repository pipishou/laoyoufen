# -*- coding: utf-8 -*-
"""批 MB61′（P1226）· 替身入口的负载体检 + 耗时拆解（**不改替身模拟逻辑**，只在外面套一层）。

为什么：`npm run -s probe:standin` 是单核拉满的 36 月 × 4 种子纯 CPU 跑（曾 1189s 超 900s），
多窗同时跑时会被抢 CPU 拉长，读数看起来「慢/超时」却不知道是不是竞争。

用法（在仓库根）：
    python -X utf8 tools/gate/standin_wrapper.py --check-load          # 只看负载，不跑（秒回）
    python -X utf8 tools/gate/standin_wrapper.py                      # 查负载 → 跑替身 → 落 standin-run.json
    python -X utf8 tools/gate/standin_wrapper.py --cpu-warn 20        # 自定义告警阈值（CPU %）
    python -X utf8 tools/gate/standin_wrapper.py --fail-on-load       # 竞争时直接退出，不跑
    python -X utf8 tools/gate/standin_wrapper.py --cmd "echo hi"      # 自测：换一条短命令代替替身

批 MB63′（P1250）：`game/package.json` 的 `probe:standin` 改走本 wrapper
（`python -X utf8 ../tools/gate/standin_wrapper.py`，npm 的 cwd 是 game）。
默认命令因此改为直接起 vitest（不再 `npm run probe:standin`，否则会自己调自己）。

退出码：0 正常；3 被 `--fail-on-load` 拦下（有竞争）；其他 = 替身进程的退出码。
`standin-run.json` 默认落 `game/data/evidence/mb63-2026-12-17/standin-run.json`（`--out` 可改）。
"""
import argparse
import datetime
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
EVID = os.path.join(GAME, "data", "evidence", "mb63-2026-12-17")
DEFAULT_CMD = "npx vitest run --config vitest.probe.config.ts -t 替身"

try:
    import psutil  # type: ignore
except Exception:  # noqa: BLE001
    psutil = None


def _now_iso():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def _cpu_count():
    try:
        return os.cpu_count() or 1
    except Exception:  # noqa: BLE001
        return 1


def _cpu_percent(sample_s=0.6):
    """全机 CPU 占用 %（0-100）。psutil 优先；退回 os.getloadavg（Linux/mac）。"""
    if psutil is not None:
        try:
            # 第一次调用是相对上次的增量，先垫一次
            psutil.cpu_percent(interval=None)
            time.sleep(sample_s)
            return round(float(psutil.cpu_percent(interval=None)), 1)
        except Exception:  # noqa: BLE001
            pass
    try:
        la = os.getloadavg()[0]
        return round(min(100.0, 100.0 * la / _cpu_count()), 1)
    except Exception:  # noqa: BLE001
        return -1.0


def _load1():
    """1 分钟负载当量；Windows 没有 loadavg 时用 CPU%×核数/100 近似。"""
    if psutil is not None:
        pct = _cpu_percent(0.1)
        if pct >= 0:
            return round(pct * _cpu_count() / 100.0, 2)
    try:
        return round(float(os.getloadavg()[0]), 2)
    except Exception:  # noqa: BLE001
        return -1.0


def _competitors():
    """正在跑 vitest / standin.probe 的进程（除自己外）。"""
    out = []
    if psutil is None:
        return out
    me = os.getpid()
    # 自己的祖先进程（npm / 壳）不算竞争：`npm run -s probe:standin` 拉起本 wrapper 时，
    # 父 npm 进程的命令行里就带 probe:standin —— 不排掉就会自己报自己。
    ancestors = set()
    try:
        ancestors = {p.pid for p in psutil.Process(me).parents()}
    except Exception:  # noqa: BLE001
        pass
    try:
        for proc in psutil.process_iter(["pid", "name", "cmdline"]):
            try:
                if proc.info["pid"] == me or proc.info["pid"] in ancestors:
                    continue
                name = (proc.info.get("name") or "").lower()
                # 只看真正的可执行进程：cmd/powershell/外壳进程的命令行里常带
                # 「vitest」字样（例如正在敲命令的终端），算进来就会每天误报。
                if not (name.startswith("node") or name.startswith("python")):
                    continue
                cmd = " ".join(proc.info.get("cmdline") or [])
                # 批 MB63′（P1253）：`probe:standin` 改走本 wrapper 后，另一个窗起的替身
                # 最外层是 python `standin_wrapper.py`（命令行里没有 probe:standin / vitest），
                # 只认 probe:standin 会漏掉它 —— 把 wrapper 自己也认进来。
                if ("standin.probe" in cmd or "probe:standin" in cmd
                        or "standin_wrapper" in cmd
                        or ("vitest" in cmd and name.startswith("node"))):
                    out.append({"pid": proc.info["pid"], "name": proc.info.get("name"),
                                "cmd": cmd[:160]})
            except Exception:  # noqa: BLE001
                continue
    except Exception:  # noqa: BLE001
        pass
    return out[:10]


def snapshot(cpu_warn):
    pct = _cpu_percent(0.6)
    ld = _load1()
    ncpu = _cpu_count()
    comp = _competitors()
    warned = []
    if pct < 0:
        pass
    elif pct > cpu_warn:
        warned.append("有别的进程在抢 CPU：全机 CPU %.1f%%（阈值 %.0f%%，%d 核，load≈%.2f）"
                      % (pct, cpu_warn, ncpu, ld))
    if comp:
        warned.append("同时有 %d 个 vitest/替身进程在跑：%s"
                      % (len(comp), ", ".join("%s(%s)" % (c["name"], c["pid"]) for c in comp[:3])))
    return {
        "at": _now_iso(),
        "cpu_percent": pct,
        "cpu_count": ncpu,
        "load1": ld,
        "competitors": comp,
        "cpu_warn_threshold": cpu_warn,
        "contended": bool(warned),
        "warn": warned,
    }


def main():
    ap = argparse.ArgumentParser(description="P1226 替身负载体检 + 耗时拆解（不改替身逻辑）")
    ap.add_argument("--check-load", action="store_true", help="只查负载，不跑替身")
    ap.add_argument("--cpu-warn", type=float, default=35.0, help="全机 CPU%% 告警阈值（默认 35）")
    ap.add_argument("--fail-on-load", action="store_true", help="有竞争就退出 3，不跑")
    ap.add_argument("--cmd", default="", help="替换替身命令（自测用）")
    ap.add_argument("--out", default="", help="standin-run.json 输出路径")
    ap.add_argument("--tag", default="", help="写进 JSON 的标签（自测区分）")
    args = ap.parse_args()

    before = snapshot(args.cpu_warn)
    print("[standin] 负载体检：CPU %.1f%% · %d 核 · load1≈%.2f · 竞争进程 %d 个 · 阈值 %.0f%%"
          % (before["cpu_percent"], before["cpu_count"], before["load1"],
             len(before["competitors"]), args.cpu_warn), flush=True)
    for w in before["warn"]:
        print("[standin] ⚠ " + w, flush=True)
    if not before["warn"]:
        print("[standin] ✓ 没看到明显的 CPU 竞争（读数可信）", flush=True)
    if args.check_load:
        return 3 if (args.fail_on_load and before["contended"]) else 0
    if args.fail_on_load and before["contended"]:
        print("[standin] --fail-on-load：检测到竞争，不跑替身（exit 3）", flush=True)
        return 3

    cmd = args.cmd or DEFAULT_CMD
    t0 = time.time()
    started = _now_iso()
    shell = isinstance(cmd, str)
    p = subprocess.run(cmd, cwd=GAME, shell=shell)
    wall = time.time() - t0
    ended = _now_iso()
    after = snapshot(args.cpu_warn)
    out_path = args.out or os.path.join(EVID, "standin-run.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    payload = {
        "tag": args.tag or "standin",
        "cmd": cmd,
        "started_at": started,
        "ended_at": ended,
        "wall_seconds": round(wall, 2),
        "exit_code": p.returncode,
        "before": before,
        "after": after,
        "wall_note": "替身 36 月 × 4 种子纯 CPU 跑；wall_seconds 即本次耗时",
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
    print("[standin] 耗时 %.2fs · exit=%d · 竞争=%s → %s"
          % (wall, p.returncode, before["contended"], out_path), flush=True)
    return p.returncode


if __name__ == "__main__":
    sys.exit(main())
