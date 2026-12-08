#!/usr/bin/python
# -*- coding: utf-8 -*-
"""批 MB17′ 探针（P868 派活看门狗 + P866 自检跨平台）。

跑法（不需要 preview —— 两条缺口都在工具层，一行产品代码没动）：
    python -X utf8 tools/gate/mb17_probe.py

结构：
    A 源码 5 · B 行为 1 · C 运行时 4 · D 判别力 3 · E 经济 1 = 14 条

要点：
  · C 段**真跑**：五状态是用临时目录 + 注入 `now` 造出来的（不真等 20 分钟），
    `parse_ps_rows` 喂的是真 macOS `ps -eo pid=,args=` 的输出样本。
  · D 段照 P757 纪律：只换一个条件（把 `PS_FORMAT` 换回 `comm`、把阈值归零、
    把交付痕迹摘掉），判决必须翻过来。
  · 本批一行产品代码没改，E 段四个数必须原样。
"""
from __future__ import annotations

import io
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
MARKET = os.path.join(GAME, "src", "sim", "market.ts")
BALANCE = os.path.join(GAME, "src", "data", "balance.ts")
WATCH = os.path.join(HERE, "dispatch_watch.py")
PLAYTHROUGH = os.path.join(HERE, "playthrough_gate.py")

SLUG = "mb17-2026-12-08"
OUT = os.path.join(GAME, "data", "evidence", SLUG, "mb17_probe")

OK, FAIL, DETAIL, READ = [], [], {}, {}

#: macOS 上真跑 `ps -eo pid=,args=` 会看到的东西（含一条路径带空格的 GUI 程序）
PS_SAMPLE = "\n".join(
    [
        "  123 /Applications/Google Chrome.app/Contents/MacOS/Google Chrome --remote-debugging-port=9222 --x",
        "  456 /usr/bin/node /a/b.js",
        "  789 chrome --remote-debugging-pipe --no-sandbox",
        "  790 /home/u/.cache/ms-playwright/chromium-1234/chrome-linux/chrome --headless",
    ]
)

#: 同一批进程，如果还取 `comm`（macOS 被截断成 15 字符、且路径带空格会被切）
PS_COMM_SAMPLE = "\n".join(
    [
        "  123 Google Chrome",
        "  456 node",
        "  789 chrome",
        "  790 chrome",
    ]
)


def check(name, fn):
    try:
        res = fn()
    except Exception as exc:  # noqa: BLE001 探针要报得出来，不吞
        FAIL.append(name)
        DETAIL[name] = f"{type(exc).__name__}: {exc}"
        print(f"  X  {name} · {type(exc).__name__}: {exc}")
        return
    verdict, note = res if isinstance(res, tuple) else (bool(res), "")
    (OK if verdict else FAIL).append(name)
    DETAIL[name] = note
    print(f"  {'OK' if verdict else 'X '} {name} · {note}")


def read(path):
    with io.open(path, encoding="utf-8") as f:
        return f.read()


def mod(script, name):
    """import 一个 gate 脚本成模块（不跑它的 main）。"""
    sys.path.insert(0, HERE)
    return __import__(name)


# ---------------------------------------------------------------- A 源码
def a_ps_parsers():
    src = read(PLAYTHROUGH)
    need = ["def parse_win_rows(", "def parse_ps_rows(", "def posix_name(", 'PS_FORMAT = "pid=,args="']
    miss = [n for n in need if n not in src]
    legacy = re.search(r'(?m)^PS_FORMAT\s*=\s*"[^"]*comm', src)
    return (not miss and not legacy), "缺 %s · 旧 comm 赋值 %s" % (miss or "无", "有" if legacy else "无")


def a_watch_states():
    src = read(WATCH)
    need = ['STATES = ("active", "quiet", "stalled", "done", "missing")',
            '"stalled": 2', '"missing": 3',
            "DEFAULT_QUIET_MINUTES = 5.0", "DEFAULT_STALL_MINUTES = 20.0"]
    miss = [n for n in need if n not in src]
    return not miss, "缺 %s" % (miss or "无")


def a_watch_cli():
    src = read(WATCH)
    need = ['"--watch"', '"--json"', '"--once"', '"--quiet-minutes"', '"--stall-minutes"']
    miss = [n for n in need if n not in src]
    return not miss, "缺 %s" % (miss or "无")


def a_watch_honest():
    """写清「它不做什么」—— 一个不自动杀进程/回收工作树的门才敢放在夜里跑。"""
    src = read(WATCH)
    hit = [w for w in ("它**不**做什么", "不自动杀进程", "`git worktree remove --force`") if w in src]
    return len(hit) == 3, "命中 %d/3（%s）" % (len(hit), "、".join(hit) or "无")


def a_delivered_pat():
    src = read(WATCH)
    return ("已交付" in src and "九格交付" in src and "0-9a-f]{7,40}" in src), "交付痕迹正则三条是否都在"


# ---------------------------------------------------------------- B 行为
def run_vitest(rel):
    cmd = ["npx.cmd", "vitest", "run", rel, "--no-file-parallelism"]
    proc = subprocess.run(cmd, cwd=GAME, capture_output=True, text=True, timeout=600)
    text = (proc.stdout or "") + (proc.stderr or "")
    m = re.search(r"Tests\s+(\d+) passed", text)
    return proc.returncode, int(m.group(1)) if m else 0, text


def b_mb17_tests():
    rc, n, _ = run_vitest("tools/mb17.test.ts")
    READ["b_mb17"] = n
    return (rc == 0 and n >= 10), "mb17.test.ts %d 例 · rc=%d" % (n, rc)


# ---------------------------------------------------------------- C 运行时
def c_watch_states_live():
    """临时目录 + 注入 now：五状态各命中一次（不真等 20 分钟）。"""
    w = mod(WATCH, "dispatch_watch")
    import tempfile

    tmp = tempfile.mkdtemp(prefix="mb17-probe-")
    wt = os.path.join(tmp, "wt")
    os.makedirs(os.path.join(wt, "src"))
    with io.open(os.path.join(wt, "src", "a.ts"), "w", encoding="utf-8") as f:
        f.write("x")
    now = time.time()
    got = {
        "active": w.verdict(wt, None, now=now)["state"],
        "quiet": w.verdict(wt, None, now=now + 8 * 60)["state"],
        "stalled": w.verdict(wt, None, now=now + 25 * 60)["state"],
        "missing": w.verdict(os.path.join(tmp, "nope"), None, now=now)["state"],
    }
    hf = os.path.join(tmp, "d.md")
    with io.open(hf, "w", encoding="utf-8") as f:
        f.write("P852 已交付 · commit 9f2a337")
    got["done"] = w.verdict(wt, hf, now=now + 25 * 60)["state"]
    READ["c_states"] = got
    want = {"active": "active", "quiet": "quiet", "stalled": "stalled", "missing": "missing", "done": "done"}
    return got == want, "五态 %s" % json.dumps(got, ensure_ascii=False)


def c_ps_parse_mac():
    g = mod(PLAYTHROUGH, "playthrough_gate")
    rows = g.parse_ps_rows(PS_SAMPLE)
    hits = g.stray_hits(rows)
    vias = sorted(set(re.findall(r"via=(\w+)", "\n".join(hits))))
    READ["c_ps"] = {"rows": len(rows), "first": rows[0][1] if rows else None, "vias": vias}
    ok = (
        len(rows) == 4
        and rows[0][1] == "Google Chrome"
        and vias == ["debug_pipe", "debug_port", "playwright_browsers"]
    )
    return ok, "行数 %d · 首名 %s · via %s" % (len(rows), rows[0][1] if rows else "?", ",".join(vias))


def c_stray_rows_real():
    """在本机真跑 `stray_rows()`：Windows 走 PowerShell，不该抛。"""
    g = mod(PLAYTHROUGH, "playthrough_gate")
    rows = g.stray_rows()
    hits = g.stray_hits(rows)
    READ["c_real"] = {"rows": len(rows), "hits": len(hits)}
    return isinstance(rows, list) and isinstance(hits, list), "本机 %d 行 · 命中 %d" % (len(rows), len(hits))


def c_cli_json():
    proc = subprocess.run(
        [sys.executable, "-X", "utf8", WATCH, "--worktree", HERE, "--json"],
        capture_output=True,
        text=True,
        timeout=120,
    )
    first = (proc.stdout or "").strip().splitlines()[0] if proc.stdout.strip() else "{}"
    v = json.loads(first)
    READ["c_cli"] = {"rc": proc.returncode, "state": v.get("state")}
    return (proc.returncode in (0, 1, 2) and v.get("state") in ("active", "quiet", "stalled", "done")), (
        "rc=%d · state=%s" % (proc.returncode, v.get("state"))
    )


# ---------------------------------------------------------------- D 判别力
def d_comm_regression():
    """只换取样格式（args → comm）：带空格的 Mac 名字立刻变不回来。"""
    g = mod(PLAYTHROUGH, "playthrough_gate")
    good = g.parse_ps_rows(PS_SAMPLE)
    bad = g.parse_ps_rows(PS_COMM_SAMPLE)
    good_name = good[0][1] if good else "?"
    bad_name = bad[0][1] if bad else "?"
    READ["d_comm"] = {"args_name": good_name, "comm_name": bad_name}
    return (good_name == "Google Chrome" and bad_name != "Google Chrome"), (
        "args → %s · comm → %s" % (good_name, bad_name)
    )


def d_thresholds_used():
    """把阈值归零，一切立刻算 stalled —— 证明「多久没动」真的走参数，不是写死。"""
    w = mod(WATCH, "dispatch_watch")
    default = w.classify(0)
    zero = w.classify(0, 0.0, 0.0)
    READ["d_threshold"] = {"default": default, "zero": zero}
    return (default == "active" and zero == "stalled"), "默认 0s → %s · 阈值 0 → %s" % (default, zero)


def d_delivered_false():
    """交付文件里没有「已交付/commit」时不许判 done —— 否则 watchdog 会把『还在想』当成交了。"""
    w = mod(WATCH, "dispatch_watch")
    import tempfile

    tmp = tempfile.mkdtemp(prefix="mb17-probe2-")
    wt = os.path.join(tmp, "wt")
    os.makedirs(os.path.join(wt, "src"))
    with io.open(os.path.join(wt, "src", "a.ts"), "w", encoding="utf-8") as f:
        f.write("x")
    hf = os.path.join(tmp, "d.md")
    with io.open(hf, "w", encoding="utf-8") as f:
        f.write("还在量 before，别催")
    now = time.time()
    v = w.verdict(wt, hf, now=now + 25 * 60)
    READ["d_deliver"] = {"state": v["state"], "delivered": v["delivered"]}
    return (v["state"] == "stalled" and v["delivered"] is False), "空话 → %s（delivered=%s）" % (
        v["state"],
        v["delivered"],
    )


# ---------------------------------------------------------------- E 经济
def e_econ_untouched():
    bal = read(BALANCE)
    start = bal.index("export const FLOW_DEFAULTS")
    block = bal[start : bal.index("};", start)]
    mkt = read(MARKET)

    def pick(src, key):
        m = re.search(r"%s\s*[:=]\s*([\d.]+)" % key, src)
        return m.group(1) if m else "?"

    got = {
        "queueMax": pick(block, "queueMax"),
        "patienceScale": pick(block, "patienceScale"),
        "MARKET_CHANCE": pick(mkt, "MARKET_CHANCE"),
        "MARKET_CAP": pick(mkt, "MARKET_CAP"),
    }
    READ["econ"] = got
    want = {"queueMax": "12", "patienceScale": "1.5", "MARKET_CHANCE": "0.34", "MARKET_CAP": "0.35"}
    return got == want, "queueMax %(queueMax)s · patienceScale %(patienceScale)s · MARKET_CHANCE %(MARKET_CHANCE)s · MARKET_CAP %(MARKET_CAP)s" % got


# ---------------------------------------------------------------- main
def main():
    os.makedirs(OUT, exist_ok=True)
    print("[mb17] A 源码")
    check("a_ps_parsers", a_ps_parsers)
    check("a_watch_states", a_watch_states)
    check("a_watch_cli", a_watch_cli)
    check("a_watch_honest", a_watch_honest)
    check("a_delivered_pat", a_delivered_pat)

    print("[mb17] B 行为")
    check("b_mb17_tests", b_mb17_tests)

    print("[mb17] C 运行时")
    check("c_watch_states_live", c_watch_states_live)
    check("c_ps_parse_mac", c_ps_parse_mac)
    check("c_stray_rows_real", c_stray_rows_real)
    check("c_cli_json", c_cli_json)

    print("[mb17] D 判别力")
    check("d_comm_regression", d_comm_regression)
    check("d_thresholds_used", d_thresholds_used)
    check("d_delivered_false", d_delivered_false)

    print("[mb17] E 经济")
    check("e_econ_untouched", e_econ_untouched)

    report = {
        "ok": OK,
        "fail": FAIL,
        "detail": DETAIL,
        "read": READ,
        "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    with io.open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8", newline="") as f:
        f.write(json.dumps(report, ensure_ascii=False, indent=1))
    print("[mb17] %d 条：ok %d / fail %d → %s" % (len(OK) + len(FAIL), len(OK), len(FAIL), OUT))
    return 0 if not FAIL else 1


if __name__ == "__main__":
    raise SystemExit(main())
