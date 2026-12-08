# -*- coding: utf-8 -*-
"""批 MB17′ / P868：派活之后有没有人在干活，别靠人盯。

## 为什么要有这个

批 MB16′ 的真实事故：副窗量完 before、改好一行 CSS 之后 turn 停住，**半个多小时没有新产物**，
直到主窗自己去看才发现（三次后台任务全 exit 1 且无输出）。当时的判据只有一句「靠人盯」——

> stalled 与「正在想」在文件系统上分不出来。

这句话是对的，但它不该成为不做的理由：**分不出来可以判「安静」，而安静本身值得看一眼**。
这个脚本做的就是这件事：把「多久没有文件变化」变成一个明确的、可复跑的状态，
而不是让主窗每隔十分钟去 `git status` 一次。

## 状态怎么定（三个阈值，全是时间）

| 状态 | 含义 | 退出码 |
| --- | --- | --- |
| `active` | 最近 `--quiet-minutes`（默认 5）内有文件变化 | 0 |
| `quiet` | 超过 quiet，但没到 `--stall-minutes`（默认 20）—— 可能在读代码/思考 | 1 |
| `stalled` | 超过 stall —— 该问一句了 | 2 |
| `done` | 安静下来了，但交付文件里已有「已交付 / 九格 / commit <hash>」 | 0 |
| `missing` | 工作树或交付文件都不存在（派活没落地） | 3 |

交付文件里出现「已交付 / 九格 / commit <hash>」时 `delivered=True`，此时 stalled 也算完事。

## 它**不**做什么（诚实声明）

- 不去问模型「你在干嘛」—— 那需要会话接口，不属于门；
- 不判断「想法质量」，只判断「文件有没有动」；
- 不自动杀进程、不自动回收 worktree —— 回收一条带未提交改动的工作树是不可逆操作，
  真要回收请人看着跑 `git worktree remove --force`。

用法：

    python -X utf8 tools/gate/dispatch_watch.py --worktree .agents/worktrees/fork38 \\
        --handoff .junshi/handoff/fork38-DELIVER.md --once --json

    # 盯梢模式：每 60 秒打一行，状态变了才多打一句
    python -X utf8 tools/gate/dispatch_watch.py --worktree ... --handoff ... --watch
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from typing import Any, Iterable

# ---------------------------------------------------------------- 阈值与状态

STATES = ("active", "quiet", "stalled", "done", "missing")
DEFAULT_QUIET_MINUTES = 5.0
DEFAULT_STALL_MINUTES = 20.0
EXIT_BY_STATE = {"active": 0, "quiet": 1, "stalled": 2, "done": 0, "missing": 3}

#: 交付文件里出现这些词，就认为这一窗已经交了东西
DELIVERED_PAT = re.compile(r"(已交付|九格交付|commit\s+[0-9a-f]{7,40})", re.I)


def classify(idle_seconds: float, quiet_minutes: float = DEFAULT_QUIET_MINUTES,
             stall_minutes: float = DEFAULT_STALL_MINUTES) -> str:
    """纯函数：按「多久没动」判状态（批 MB17′ / P868）。

    边界取**闭区间在右**：正好等于 quiet 算 quiet，正好等于 stall 算 stalled ——
    这样 5.0 分钟这个数在报告里是稳定的，不会因为浮点抖动一会儿 active 一会儿 quiet。
    """
    quiet_s = max(0.0, float(quiet_minutes)) * 60.0
    stall_s = max(quiet_s, float(stall_minutes) * 60.0)
    idle = max(0.0, float(idle_seconds))
    if idle >= stall_s:
        return "stalled"
    if idle >= quiet_s:
        return "quiet"
    return "active"


def advice(state: str, delivered: bool = False) -> str:
    """纯函数：每个状态给一句能照着做的话（不是安慰，是动作）。"""
    if state == "missing":
        return "工作树或交付文件不存在 —— 派活没落地，先确认 worktree / 分支名对不对"
    if state == "done" or delivered:
        return "交付文件里已有 commit/交付段 —— 去读它，别再问进度"
    if state == "stalled":
        return "超过阈值没有文件变化：先 `git -C <工作树> status` 看一眼，再决定是问一句还是收工"
    if state == "quiet":
        return "安静但没过阈值：多半在读代码。再过一轮还没动就按 stalled 处理"
    return "有文件在动，继续等"


def is_delivered(text: str) -> bool:
    """纯函数：交付文件里有没有「交了」的痕迹（批 MB17′ / P868）。"""
    return bool(DELIVERED_PAT.search(text or ""))


# ---------------------------------------------------------------- 指纹

def _tree_mtime(root: str, skip: Iterable[str] = ("node_modules", ".git", "dist", ".agents")) -> float:
    """工作树里最新的 mtime（跳过依赖/产物目录）。

    用 mtime 而不是 hash：一次全树 hash 在 4 000 个文件的仓库上要几秒，
    而「有没有动」只需要最新一条时间戳；真正需要内容比对时再 `git diff`。
    """
    newest = 0.0
    if not os.path.isdir(root):
        return newest
    skip_set = set(skip)
    for cur, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in skip_set]
        for name in files:
            try:
                m = os.path.getmtime(os.path.join(cur, name))
            except OSError:
                continue
            if m > newest:
                newest = m
    return newest


def git_dirty(root: str) -> list[str]:
    """工作树里有没有未提交改动（拿不到 git 就返回空表，别把 watchdog 卡死）。"""
    try:
        out = subprocess.run(
            ["git", "-C", root, "status", "--porcelain"],
            capture_output=True,
            text=True,
            timeout=20,
        ).stdout
    except Exception:  # noqa: BLE001
        return []
    return [line for line in out.splitlines() if line.strip()]


def verdict(
    worktree: str,
    handoff: str | None = None,
    now: float | None = None,
    quiet_minutes: float = DEFAULT_QUIET_MINUTES,
    stall_minutes: float = DEFAULT_STALL_MINUTES,
) -> dict[str, Any]:
    """把「一窗现在什么状态」算成一个 dict（批 MB17′ / P868；纯逻辑，`now` 可注入）。"""
    now = time.time() if now is None else float(now)
    handoff_text = ""
    handoff_mtime = 0.0
    if handoff and os.path.isfile(handoff):
        try:
            handoff_mtime = os.path.getmtime(handoff)
        except OSError:
            handoff_mtime = 0.0
        try:
            with open(handoff, "r", encoding="utf-8", errors="replace") as f:
                handoff_text = f.read()
        except OSError:
            handoff_text = ""

    tree_mtime = _tree_mtime(worktree)
    if not os.path.isdir(worktree) and not handoff_mtime:
        state = "missing"
        idle = 0.0
        newest = 0.0
    else:
        newest = max(tree_mtime, handoff_mtime)
        idle = now - newest if newest else float("inf")
        state = classify(idle, quiet_minutes, stall_minutes)

    delivered = is_delivered(handoff_text)
    if delivered and state in ("quiet", "stalled"):
        state = "done"
    return {
        "worktree": os.path.abspath(worktree),
        "handoff": os.path.abspath(handoff) if handoff else None,
        "state": state,
        "idle_seconds": None if idle == float("inf") else round(idle, 1),
        "idle_minutes": None if idle == float("inf") else round(idle / 60.0, 2),
        "newest_mtime": newest,
        "handoff_exists": bool(handoff_mtime),
        "delivered": delivered,
        "dirty": git_dirty(worktree) if os.path.isdir(worktree) else [],
        "advice": advice(state, delivered),
        "thresholds": {"quiet_minutes": quiet_minutes, "stall_minutes": stall_minutes},
    }


# ---------------------------------------------------------------- CLI

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="派活看门狗：多久没文件变化就算 stalled（P868）")
    ap.add_argument("--worktree", required=True, help="副窗工作树路径")
    ap.add_argument("--handoff", default=None, help="交付/心跳文件（.junshi/handoff/<批>-DELIVER.md）")
    ap.add_argument("--quiet-minutes", type=float, default=DEFAULT_QUIET_MINUTES)
    ap.add_argument("--stall-minutes", type=float, default=DEFAULT_STALL_MINUTES)
    ap.add_argument("--interval", type=float, default=60.0, help="--watch 的采样间隔（秒）")
    ap.add_argument("--once", action="store_true", help="只量一次（默认行为，写清楚更好读）")
    ap.add_argument("--watch", action="store_true", help="一直盯，状态变化时多打一句")
    ap.add_argument("--json", action="store_true", help="输出 JSON（给别的脚本吃）")
    ap.add_argument("--now", type=float, default=None, help=argparse.SUPPRESS)  # 单测注入
    args = ap.parse_args(argv)

    last = None
    while True:
        v = verdict(
            args.worktree,
            args.handoff,
            now=args.now,
            quiet_minutes=args.quiet_minutes,
            stall_minutes=args.stall_minutes,
        )
        if args.json:
            print(json.dumps(v, ensure_ascii=False))
        else:
            idle = "∞" if v["idle_minutes"] is None else f'{v["idle_minutes"]:g}'
            print(f'[watch] {v["state"]:8s} 安静 {idle} 分钟 · 未提交 {len(v["dirty"])} 项 · {v["advice"]}')
        if not args.watch:
            return EXIT_BY_STATE[v["state"]]
        if v["state"] != last:
            print(f'[watch] 状态变化：{last} → {v["state"]}')
            last = v["state"]
        time.sleep(max(1.0, args.interval))


if __name__ == "__main__":
    sys.exit(main())
