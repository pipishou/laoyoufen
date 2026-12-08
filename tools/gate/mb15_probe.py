#!/usr/bin/python
# -*- coding: utf-8 -*-
"""批 MB15′ 探针（P840：长跑门的端口表可配置 + 认 `--remote-debugging-port`）。

跑法（不需要 preview：P840 只在开跑前自检这一段，用 `--preflight-only`）：
    python -X utf8 tools/gate/mb15_probe.py

结构：
    A 源码 5 · B 行为 1 · C 运行时 4 · D 判别力 3 · E 经济 1 · F 现场 1 = 15 条

要点：
  · C/D 段全部**真跑子进程** `playthrough_gate.py --preflight-only`，端口监听用本进程内的
    `http.server` 造，残留浏览器用真的 chromium 起 `--remote-debugging-port` 造 ——
    不靠读源码猜「应该能发现」。
  · 判别力照 P757 纪律：同一台机器、同一批监听，只换 `--gate-ports` 一个参数，
    判决必须从「干净」翻成「端口被占」；翻不过来就是判据没打在真正的病上。
  · 本批一行产品代码没改，所以 E 段必须原样（queueMax 12 / patienceScale 1.5 /
    MARKET_CHANCE 0.34 / MARKET_CAP 0.35）。
"""
from __future__ import annotations

import http.server
import io
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
PLAYTHROUGH = os.path.join(HERE, "playthrough_gate.py")
MARKET = os.path.join(GAME, "src", "sim", "market.ts")
BALANCE = os.path.join(GAME, "src", "data", "balance.ts")

SLUG = "mb15-2026-12-08"
OUT = os.path.join(GAME, "data", "evidence", SLUG, "mb15_probe")

OK, FAIL, DETAIL = [], [], {}
READ = {}

PORT_A = 4310  # 假装是「--url 那个端口」（避开副窗的 4247 dev server：本探针不许假设机器干净）
PORT_B = 4311  # 假装是「多开的那个 preview」


def check(name, fn):
    try:
        res = fn()
    except Exception as exc:  # noqa: BLE001 探针要报得出来，不要吞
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


def strip_comments(src):
    src = re.sub(r"/\*[\s\S]*?\*/", "", src)
    return re.sub(r"(?<!:)//[^\n]*", "", src)


def run(cmd, timeout=180):
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return proc.returncode, (proc.stdout or ""), (proc.stderr or "")


def preflight(url="http://localhost:4300/", ports=None, extra=None, timeout=120):
    cmd = [sys.executable, "-X", "utf8", PLAYTHROUGH, "--url", url, "--preflight-only"]
    if ports:
        cmd += ["--gate-ports", ports]
    cmd += list(extra or [])
    started = time.time()
    rc, out, err = run(cmd, timeout=timeout)
    return rc, out + err, round(time.time() - started, 2)


def issues_count(text):
    m = re.search(r"问题 (\d+) 条", text)
    return int(m.group(1)) if m else None


# ---------------------------------------------------------------- 假的监听端
class _Quiet(http.server.BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802 - 标准库名字
        body = b"ok"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):  # noqa: D401 - 静音
        return


class Listener:
    """在 127.0.0.1 上开一个真监听；关掉时连线程一起收。"""

    def __init__(self, port):
        self.port = port
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), _Quiet)
        self.th = threading.Thread(target=self.srv.serve_forever, daemon=True)

    def __enter__(self):
        self.th.start()
        for _ in range(40):
            if self.listening(self.port):
                return self
            time.sleep(0.05)
        raise RuntimeError("端口 %d 起不来" % self.port)

    def __exit__(self, *exc):
        self.srv.shutdown()
        self.srv.server_close()
        self.th.join(timeout=3)
        return False

    @staticmethod
    def listening(port):
        with socket.socket() as s:
            return s.connect_ex(("127.0.0.1", port)) == 0


# ------------------------------------------------------------ 残留浏览器清理
def stray_browsers():
    sys.path.insert(0, HERE)
    import playthrough_gate as gate  # noqa: PLC0415 - 用到才导

    return gate.stray_rows(), gate.stray_hits


def kill_strays():
    """把上一轮留下的 Playwright / 调试口浏览器收掉，免得本探针的「干净」判据被它拖红。"""
    rows, hits = stray_browsers()
    killed = 0
    for pid, _name, cmd in rows:
        low = cmd.lower()
        if any(p in low for p in ("remote-debugging-pipe", "remote-debugging-port", "playwright")):
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, text=True)
            killed += 1
    if killed:
        time.sleep(1.5)
    return killed


def spawn_debug_browser():
    """真起一只带 --remote-debugging-port 的 chromium；返回 (进程, 临时目录)。"""
    from playwright.sync_api import sync_playwright  # noqa: PLC0415

    with sync_playwright() as pw:
        exe = pw.chromium.executable_path
    profile = tempfile.mkdtemp(prefix="mb15-cdp-")
    proc = subprocess.Popen(
        [
            exe,
            "--headless=new",
            "--remote-debugging-port=9333",
            "--no-first-run",
            "--no-default-browser-check",
            "--user-data-dir=" + profile,
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(4.0)
    return proc, profile


# ------------------------------------------------------------------ A 源码
def a_ports_config():
    src = read(PLAYTHROUGH)
    ok = (
        'DEFAULT_GATE_PORTS = "4245-4248"' in src
        and "def parse_ports(spec: str) -> tuple[int, ...]:" in src
        and "GATE_PORTS = parse_ports(DEFAULT_GATE_PORTS)" in src
        and "GATE_PORTS = (4245, 4246, 4247, 4248)" not in src
        and "def ports_spec(" in src
    )
    return ok, "默认 %s · parse_ports/ports_spec 在 · 硬写四元组已删" % ("4245-4248" if ok else "?")


def a_ports_behavior():
    code = (
        "import sys;sys.path.insert(0,'tools/gate');import playthrough_gate as g\n"
        "print(g.parse_ports('4245-4248'))\n"
        "print(g.parse_ports('4300, 4301'))\n"
        "print(g.ports_spec([4245,4246,4247,4300]))\n"
    )
    rc, out, err = run([sys.executable, "-X", "utf8", "-c", code])
    lines = [ln.strip() for ln in out.strip().splitlines()]
    READ["parse_ports"] = lines
    ok = rc == 0 and lines[:3] == ["(4245, 4246, 4247, 4248)", "(4300, 4301)", "4245-4247,4300"]
    return ok, " · ".join(lines[:3]) or err[:120]


def a_stray_port():
    src = read(PLAYTHROUGH)
    start = src.index("def stray_rows()")
    body = src[start:src.index("def stray_browsers()", start)]
    ok = (
        '"remote-debugging-port"' in src
        and "def stray_hits(" in src
        and "return stray_hits(stray_rows())" in src
        and "-like" not in body
    )
    return ok, "STRAY_PATTERNS 三条 · 判定搬进 stray_hits · PS 只搬 CommandLine"


def a_preflight_ports():
    src = read(PLAYTHROUGH)
    ok = (
        "ports: tuple[int, ...] | list[int] | None = None," in src
        and "checked = tuple(dict.fromkeys(([port] if port is not None else []) + list(table)))" in src
        and "owners = port_owners(checked) if owners is None else owners" in src
        and "issues = preflight_issues(args.url, ports=gate_ports)" in src
    )
    return ok, "端口表并上 url 端口 · 调用处传 ports=gate_ports"


def a_cli_report():
    src = read(PLAYTHROUGH)
    ok = (
        '"--gate-ports"' in src
        and 'os.environ.get("DS_GATE_PORTS", DEFAULT_GATE_PORTS)' in src
        and '"--preflight-only"' in src
        and '"gate_ports": list(gate_ports),' in src
        and "        return 2" in src
    )
    return ok, "--gate-ports/DS_GATE_PORTS/--preflight-only 在 · 端口表进报告 · 坏表 exit 2"


# ------------------------------------------------------------------ B 行为
def b_tests():
    rc, out, err = run(
        [
            "npx.cmd",
            "vitest",
            "run",
            "--no-file-parallelism",
            "tools/mb15.test.ts",
            "tools/mb14.test.ts",
        ],
        timeout=300,
    )
    text = out + err
    m = re.search(r"Tests\s+(\d+) passed", text)
    n = int(m.group(1)) if m else 0
    READ["vitest"] = n
    return rc == 0 and n >= 18, "%d 例通过（mb15 10 + mb14 11）" % n


# ---------------------------------------------------------------- C 运行时
def c_clean_default():
    rc, out, _ = preflight(ports=str(PORT_A))
    n = issues_count(out)
    return rc == 0 and n == 0, "空端口表 %d · rc=%d · 问题 %s 条" % (PORT_A, rc, n)


def c_table_self_only():
    with Listener(PORT_A):
        rc, out, _ = preflight(url="http://localhost:%d/" % PORT_A, ports=str(PORT_A))
    n = issues_count(out)
    return rc == 0 and n == 0, "只盯 %d 且它自己是 --url · rc=%d · 问题 %s 条" % (PORT_A, rc, n)


def c_table_sees_intruder():
    with Listener(PORT_A), Listener(PORT_B):
        rc, out, _ = preflight(
            url="http://localhost:%d/" % PORT_A, ports="%d-%d" % (PORT_A, PORT_B)
        )
    hit = ("port=%d" % PORT_B) in out
    READ["sees_intruder"] = {"rc": rc, "hit": hit}
    return rc == 4 and hit, "表覆盖 %d–%d · rc=%d · 报出 port=%d：%s" % (
        PORT_A,
        PORT_B,
        rc,
        PORT_B,
        hit,
    )


def c_fast_no_browser():
    rc, out, secs = preflight(ports=str(PORT_A))
    launched = "跑了 " in out
    READ["preflight_seconds"] = secs
    return (rc == 0 and not launched and secs < 30), "%.2f 秒、没起浏览器（%s）" % (
        secs,
        "跑了" if launched else "未跑",
    )


# ---------------------------------------------------------------- D 判别力
def d_table_needed():
    """同一批监听、只换端口表：默认表看不见 → 宽表报出来。

    注意：被判「端口被占」时脚本 `return 4` 在汇总行之前，输出里**没有**「问题 N 条」，
    所以这里用三次跑拿两个证据：窄表（rc0 + 0 条）、宽表（rc4 + 报出 portB）、
    宽表加 `--allow-busy`（rc0 + 1 条）—— 条数差与判决差都是同一批监听给的。
    """
    with Listener(PORT_A), Listener(PORT_B):
        rc_narrow, out_narrow, _ = preflight(
            url="http://localhost:%d/" % PORT_A, ports=str(PORT_A)
        )
        rc_wide, out_wide, _ = preflight(
            url="http://localhost:%d/" % PORT_A, ports="%d-%d" % (PORT_A, PORT_B)
        )
        rc_busy, out_busy, _ = preflight(
            url="http://localhost:%d/" % PORT_A,
            ports="%d-%d" % (PORT_A, PORT_B),
            extra=["--allow-busy"],
        )
    narrow_n = issues_count(out_narrow)
    busy_n = issues_count(out_busy)
    wide_hit = ("port=%d" % PORT_B) in out_wide
    READ["table_needed"] = {
        "narrow": [rc_narrow, narrow_n],
        "wide": [rc_wide, wide_hit],
        "wide_busy": [rc_busy, busy_n],
    }
    ok = rc_narrow == 0 and narrow_n == 0 and rc_wide == 4 and wide_hit and rc_busy == 0 and busy_n == 1
    return ok, "窄表 rc=%d/%s 条 · 宽表 rc=%d 报 portB=%s · 宽表+allow-busy rc=%d/%s 条" % (
        rc_narrow,
        narrow_n,
        rc_wide,
        wide_hit,
        rc_busy,
        busy_n,
    )


def d_stray_port_detected():
    proc, profile = spawn_debug_browser()
    try:
        rc, out, _ = preflight(ports=str(PORT_A))
        hit = "via=remote-debugging-port" in out
        READ["stray_debug"] = {"rc": rc, "hit": hit}
        first = (rc == 4 and hit), "带调试口的浏览器 · rc=%d · via=%s" % (rc, hit)
    finally:
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, text=True)
        time.sleep(1.5)
        try:
            import shutil  # noqa: PLC0415

            shutil.rmtree(profile, ignore_errors=True)
        except Exception:  # noqa: BLE001
            pass
    if not first[0]:
        return first
    rc2, out2, _ = preflight(ports=str(PORT_A))
    n2 = issues_count(out2)
    return (rc2 == 0 and n2 == 0), "杀掉之后 rc=%d · 问题 %s 条" % (rc2, n2)


def d_bad_spec():
    rc, out, _ = preflight(ports="abc")
    return (rc == 2 and "看不懂" in out), "坏端口表 · rc=%d · 说清看不懂" % rc


# ---------------------------------------------------------------- E 经济
def e_econ_untouched():
    """数值纪律：本批一行产品代码没改，四个常数必须原样。

    `queueMax` / `patienceScale` 的**默认值**在 `FLOW_DEFAULTS`（balance.ts:156 起），
    `FLOW` 对象只是运行时可写；`MARKET_CHANCE` / `MARKET_CAP` 在 market.ts。
    """
    bal = read(BALANCE)
    start = bal.index("export const FLOW_DEFAULTS")
    block = bal[start:bal.index("};", start)]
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
    return got == want, "FLOW_DEFAULTS.queueMax %(queueMax)s · patienceScale %(patienceScale)s · MARKET_CHANCE %(MARKET_CHANCE)s · MARKET_CAP %(MARKET_CAP)s" % got


# ---------------------------------------------------------------- F 现场
def f_no_strays_left():
    rows, hits = stray_browsers()
    left = hits(rows)
    busy = [p for p in (PORT_A, PORT_B) if Listener.listening(p)]
    READ["leftover"] = {"strays": left, "listeners": busy}
    return (not left and not busy), "残留浏览器 %d · 4310/4311 %s" % (
        len(left),
        "空" if not busy else busy,
    )


def main():
    os.makedirs(OUT, exist_ok=True)
    killed = kill_strays()
    if killed:
        print(f"[mb15] 清掉上一轮残留浏览器 {killed} 只")

    print("[mb15] A 源码")
    check("a_ports_config", a_ports_config)
    check("a_ports_behavior", a_ports_behavior)
    check("a_stray_port", a_stray_port)
    check("a_preflight_ports", a_preflight_ports)
    check("a_cli_report", a_cli_report)

    print("[mb15] B 行为")
    check("b_tests", b_tests)

    print("[mb15] C 运行时（真跑 --preflight-only）")
    check("c_clean_default", c_clean_default)
    check("c_table_self_only", c_table_self_only)
    check("c_table_sees_intruder", c_table_sees_intruder)
    check("c_fast_no_browser", c_fast_no_browser)

    print("[mb15] D 判别力")
    check("d_table_needed", d_table_needed)
    check("d_stray_port_detected", d_stray_port_detected)
    check("d_bad_spec", d_bad_spec)

    print("[mb15] E 经济")
    check("e_econ_untouched", e_econ_untouched)

    print("[mb15] F 现场")
    kill_strays()
    check("f_no_strays_left", f_no_strays_left)

    report = {
        "ok": OK,
        "fail": FAIL,
        "detail": DETAIL,
        "read": READ,
        "ports": [PORT_A, PORT_B],
        "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    with io.open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8", newline="") as f:
        f.write(json.dumps(report, ensure_ascii=False, indent=1))
    print("[mb15] %d 条：ok %d / fail %d → %s" % (len(OK) + len(FAIL), len(OK), len(FAIL), OUT))
    return 0 if not FAIL else 1


if __name__ == "__main__":
    raise SystemExit(main())
