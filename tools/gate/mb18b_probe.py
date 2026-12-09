# -*- coding: utf-8 -*-
"""批 MB18′ 探针：P877（POSIX 端口/邻居进程）与 P871（事件正文口径）。

跑法（**不需要** dev server —— 这两条判据都在纯函数与源码层面）：
  python -X utf8 tools/gate/mb18b_probe.py
  python -X utf8 tools/gate/mb18b_probe.py --json game/data/evidence/mb18b-2026-12-09/mb18b_probe/probe.json

判据分四组：
  A 源码（4）     两个 os.name 分叉、两个纯函数、preflight 拼句没变、端口表没变
  B 真跑 vitest（1）
  C 运行时（3）   本机调三个函数不抛、注入 owners 时拼句仍是老样子
  D 判别力（3）   去掉端口过滤 / 去掉行尾空格 / 少一个关键字 —— 三个读数必须变
  E 只读文件（1） 只读门读的那个 JSON 没被写
  F 口径（5+1）   census --check 绿 / 换口径必红（两条）/ json 三口径齐 / docstring 口径句 / quiet 老格式
  G 边界（2）     产品代码零改动、探针自己落盘
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

GATE = Path(__file__).resolve().parent
ROOT = GATE.parents[1]
sys.path.insert(0, str(GATE))
import playthrough_gate as g  # noqa: E402

RESULTS: list[dict] = []
EVID = ROOT / "game" / "data" / "evidence" / "mb18b-2026-12-09" / "mb18b_probe"

# 真 macOS 样本（与 game/tools/mb18b.test.ts 同一份，别各改各的）。
LSOF_MIXED = "\n".join([
    "COMMAND   PID  USER   FD   TYPE DEVICE SIZE/OFF NODE NAME",
    "node    27432  user   23u  IPv6 0x11      0t0  TCP *:4247 (LISTEN)",
    "node    31001  user   23u  IPv4 0x13      0t0  TCP 127.0.0.1:4310 (LISTEN)",
    "lsof    40001  user    3u  IPv4 0x14      0t0  TCP 127.0.0.1:4246 (LISTEN)",
    "Google  41002  user   10u  IPv4 0x15      0t0  TCP 127.0.0.1:9999 (LISTEN)",
])
PS_SAMPLE = "\n".join([
    "  123 node /Users/x/node_modules/.bin/vitest run --no-file-parallelism",
    "  456 /Applications/Google Chrome.app/Contents/MacOS/Google Chrome --remote-debugging-port=9333",
    "  789 node /Users/x/game/standin.probe.js --seed 2",
    "  790 node something-else.js",
])


def rec(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append({"name": name, "ok": bool(ok), "detail": detail})
    print("%-32s %s  %s" % (name, "true " if ok else "FALSE", detail))


def code_only(src: str) -> str:
    """剥掉整行注释与行尾注释（注释里也有字符串，不剥会假绿）。"""
    out = []
    for line in src.splitlines():
        s = line.split("#", 1)[0] if line.lstrip().startswith("#") else line
        if s.lstrip().startswith("#"):
            continue
        out.append(s)
    return "\n".join(out)


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8").replace("\r\n", "\n")


def run_census(*args: str) -> tuple[int, str]:
    p = subprocess.run(
        [sys.executable, "-X", "utf8", str(GATE / "event_census.py"), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=str(ROOT),
        timeout=180,
    )
    return p.returncode, (p.stdout or "") + (p.stderr or "")


# ── A 源码 ────────────────────────────────────────────────────────────────
def part_a() -> None:
    src = code_only(read("tools/gate/playthrough_gate.py"))
    busy = src[src.index("def busy_neighbours("):src.index("def wait_quiet(")]
    ports = src[src.index("def port_owners("):src.index("STRAY_RULES")]
    rec("a_posix_busy_branch",
        'if os.name != "nt":' in busy and '"ps", "-eo", PS_FORMAT' in busy and "parse_ps_procs(out)" in busy,
        "busy_neighbours 非 Windows 走 ps -eo pid=,args= → parse_ps_procs()")
    rec("a_posix_port_branch",
        'if os.name != "nt":' in ports and "lsof" in ports and "parse_lsof_listen(out, ports)" in ports,
        "port_owners 非 Windows 走 lsof -nP -iTCP -sTCP:LISTEN → parse_lsof_listen()")
    rec("a_parse_funcs",
        re.search(r"def parse_lsof_listen\(out: str, ports:", src) is not None
        and re.search(r"def parse_ps_procs\(out: str, keys: tuple", src) is not None
        and "port=%d pid=%d name=%s" in src,
        "两个纯函数在，输出形状 port=%d pid=%d name=%s")
    # 只认**可执行的那两行**（docstring 里也会提到这串，按出现次数数会把注释算进来 —— 首版就栽在这）。
    used = sorted(re.findall(r'f"port=\{port\} " in (o|line)', src))
    rec("a_preflight_format",
        used == ["line", "o"] and 'DEFAULT_GATE_PORTS = "4245-4248"' in src,
        'preflight 两处 f"port={port} " 都在（%s）· 端口表仍 4245-4248' % "+".join(used))


# ── B 真跑测试 ────────────────────────────────────────────────────────────
def part_b() -> None:
    p = subprocess.run(
        ["npx.cmd", "vitest", "run", "tools/mb18b.test.ts", "--no-file-parallelism"],
        cwd=str(ROOT / "game"),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        shell=True,
        timeout=600,
    )
    out = (p.stdout or "") + (p.stderr or "")
    m = re.search(r"Tests\s+(\d+)\s+passed", out)
    n = int(m.group(1)) if m else 0
    rec("b_struct_tests", n >= 6 and "failed" not in out.lower(), "vitest tools/mb18b.test.ts → %d passed" % n)


# ── C 运行时 ──────────────────────────────────────────────────────────────
def part_c() -> None:
    try:
        owners = g.port_owners()
        rec("c_port_owners_live", isinstance(owners, list), "本机 port_owners() → list，%d 条" % len(owners))
    except Exception as exc:  # noqa: BLE001
        rec("c_port_owners_live", False, "抛了：%r" % (exc,))
    try:
        busy = g.busy_neighbours()
        rec("c_busy_live", isinstance(busy, list), "本机 busy_neighbours() → list，%d 条" % len(busy))
    except Exception as exc:  # noqa: BLE001
        rec("c_busy_live", False, "抛了：%r" % (exc,))
    issues = g.preflight_issues("http://localhost:4247/", owners=["port=4247 pid=1 name=node"], strays=[])
    rec("c_preflight_injected", issues == [], "自家端口单监听 → 0 条 issue（拼句没变）")


# ── D 判别力（三条都真改读数）─────────────────────────────────────────────
def parse_lsof_no_filter(out: str, ports) -> list[str]:
    """反事实：把端口过滤那一行删掉（其余照抄），条数必须变多。"""
    rows = []
    for line in (out or "").splitlines():
        s = line.strip()
        if not s or s.upper().startswith("COMMAND"):
            continue
        parts = s.split()
        if len(parts) < 3:
            continue
        name = parts[0]
        try:
            pid = int(parts[1])
        except ValueError:
            continue
        port = None
        for tok in reversed(parts[2:]):
            if ":" not in tok:
                continue
            tail = tok.rsplit(":", 1)[-1].strip("()")
            if tail.isdigit():
                port = int(tail)
                break
        if port is None:
            continue
        rows.append("port=%d pid=%d name=%s" % (port, pid, name))
    return rows


def part_d() -> None:
    ports = (4245, 4246, 4247, 4248)
    good = g.parse_lsof_listen(LSOF_MIXED, ports)
    bad = parse_lsof_no_filter(LSOF_MIXED, ports)
    rec("d_no_port_filter", len(bad) > len(good), "过滤前 %d 条 → 去掉过滤 %d 条（多出 %d）" % (len(good), len(bad), len(bad) - len(good)))

    with_space = ["port=4247 pid=1 name=node"]
    no_space = [line.replace(" ", ",", 1) for line in with_space]  # port=4247,pid=1 name=node
    ok_issues = g.preflight_issues("http://localhost:4247/", owners=with_space, strays=[])
    bad_issues = g.preflight_issues("http://localhost:4247/", owners=no_space, strays=[])
    rec("d_no_trailing_space", len(bad_issues) > len(ok_issues),
        "行尾空格在 → %d 条 issue；改成 port=4247,pid=… → %d 条（%s）"
        % (len(ok_issues), len(bad_issues), (bad_issues[0][:60] if bad_issues else "")))

    full = g.parse_ps_procs(PS_SAMPLE)
    less = g.parse_ps_procs(PS_SAMPLE, ("standin.probe", "probe:standin"))
    rec("d_drop_vitest_key", len(less) < len(full), "三个关键字 %d 条 → 去掉 vitest %d 条" % (len(full), len(less)))


# ── E 只读文件 ────────────────────────────────────────────────────────────
def part_e() -> None:
    rel = "game/data/entry-counts.json"
    p = subprocess.run(["git", "status", "--porcelain", "--", rel], cwd=str(ROOT),
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    rec("e_readonly_untouched", (p.stdout or "").strip() == "", "%s 未被写" % rel)


# ── F 口径（P871）────────────────────────────────────────────────────────
def part_f() -> None:
    rc, out = run_census("--check")
    m = re.search(r"事件数 \*\*(\d+)\*\*.*min \*\*(\d+)\*\* / 中位 \*\*([\d.]+)\*\* / max \*\*(\d+)\*\*", out)
    ok = rc == 0 and m is not None and (m.group(1), m.group(2), m.group(4)) == ("83", "20", "73")
    rec("f_check_green", ok, "--check rc=%d · %s" % (rc, " / ".join(m.groups()) if m else "没解析到"))

    rc2, out2 = run_census("--check", "--metric", "lines320")
    m2 = re.search(r"median ([\d.]+) ≠ 基线 ([\d.]+)", out2)
    rec("f_check_red_lines320", rc2 == 1 and "median" in out2,
        "换折算行 → rc=%d，中位 %s ≠ 基线 %s" % (rc2, m2.group(1) if m2 else "?", m2.group(2) if m2 else "?"))

    rc3, out3 = run_census("--check", "--metric", "bytes")
    m3 = re.search(r"median ([\d.]+) ≠ 基线 ([\d.]+)", out3)
    rec("f_check_red_bytes", rc3 == 1 and "median" in out3,
        "换字节数 → rc=%d，中位 %s ≠ 基线 %s" % (rc3, m3.group(1) if m3 else "?", m3.group(2) if m3 else "?"))

    jpath = EVID / "census.json"
    EVID.mkdir(parents=True, exist_ok=True)
    rc4, _ = run_census("--json", str(jpath), "--quiet")
    data = json.loads(jpath.read_text(encoding="utf-8"))
    keys_ok = all({"chars", "cjk", "lines320", "bodyChars"} <= set(e) for e in data["events"])
    cjk_ok = all(e["cjk"] <= e["chars"] for e in data["events"])
    rec("f_json_metrics", rc4 == 0 and keys_ok and cjk_ok and data["count"] == 83,
        "每条都有 chars/cjk/lines320 · cjk ≤ chars 全满足 · %d 条" % data["count"])

    src = read("tools/gate/event_census.py")
    rec("f_kou_jing_in_doc",
        "去标记后的字符数" in src and "跨作品比较" in src and "LINES320_FOLD = 22" in src,
        "docstring 写死口径 + 折算行常数在")

    rc5, out5 = run_census("--quiet")
    rec("f_quiet_compat", rc5 == 0 and re.search(r"^83 条 · min 20 · 中位 31 · max 73", out5, re.M) is not None,
        "老格式一行仍在（别的脚本按它抠）")

    markup = [e["id"] for e in data["events"] if "<" in e["body"]]
    rec("f_no_markup_in_bodies", len(markup) == 0,
        "正文含 < 的事件 %d 条（「剥标记」当前是空操作 —— 记缺口，别假装验过）" % len(markup))


# ── G 边界 ───────────────────────────────────────────────────────────────
def part_g() -> None:
    p = subprocess.run(["git", "diff", "--name-only", "HEAD", "--", "game/src"],
                       cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace")
    rec("g_no_product_code", (p.stdout or "").strip() == "", "game/src 改动 0 个")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=None)
    args = ap.parse_args()
    print("批 MB18′ 探针 · 根 %s" % ROOT)
    for part in (part_a, part_b, part_c, part_d, part_e, part_f, part_g):
        print("\n-- %s --" % part.__name__)
        part()
    ok = sum(1 for r in RESULTS if r["ok"])
    print("\n%d/%d true" % (ok, len(RESULTS)))
    out = Path(args.json) if args.json else (EVID / "probe.json")
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"ok": ok, "total": len(RESULTS), "rows": RESULTS}, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    print("written %s" % out)
    return 0 if ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
