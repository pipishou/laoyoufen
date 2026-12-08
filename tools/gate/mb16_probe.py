#!/usr/bin/python
# -*- coding: utf-8 -*-
"""批 MB16′ 探针（P854 残留浏览器只认硬证据 + P855 `--allow-busy` 放行了什么要留痕）。

跑法（不需要 preview：两条缺口都落在开跑前自检这一段，用 `--preflight-only` 就能量）：
    python -X utf8 tools/gate/mb16_probe.py

结构：
    A 源码 5 · B 行为 3 · C 运行时 4 · D 判别力 3 · E 经济 1 · F 现场 1 = 17 条

要点：
  · C/D 段全部**真跑子进程** `playthrough_gate.py --preflight-only`，端口监听用本进程内的
    `http.server` 造。P854 是「误报」型缺陷，误报只能靠**喂一条真命令行**来证明修好了 ——
    读源码看不出「名字带 playwright 的无关进程」会不会被冤。
  · 判别力照 P757 纪律：同一批监听、同一条命令行，只换一个条件（传不传 `--allow-busy` /
    模块里的规则表换回子串版），判决必须翻过来。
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
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
PLAYTHROUGH = os.path.join(HERE, "playthrough_gate.py")
MARKET = os.path.join(GAME, "src", "sim", "market.ts")
BALANCE = os.path.join(GAME, "src", "data", "balance.ts")

SLUG = "mb16-2026-12-08"
OUT = os.path.join(GAME, "data", "evidence", SLUG, "mb16_probe")

OK, FAIL, DETAIL = [], [], {}
READ = {}

PORT_URL = 4314  # 假装是「--url 那个端口」（避开副窗的 4247 dev server）
PORT_HIT = 4315  # 假装是「多开的那个 preview」

# P854 的三条真实误报：都是「名字里带 playwright，但没有硬证据」
FALSE_POSITIVES = [
    (101, "x.exe", r"C:\tools\playwright-helper\x.exe --serve"),
    (102, "node.exe", "node tools/gate/ios_probe.py"),
    (103, "chrome.exe", r'chrome --user-data-dir=C:\Users\u\AppData\Local\Temp\profile'),
]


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


def strip_comments(src):
    src = re.sub(r"/\*[\s\S]*?\*/", "", src)
    return re.sub(r"(?<!:)//[^\n]*", "", src)


def run(cmd, timeout=180):
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return proc.returncode, (proc.stdout or ""), (proc.stderr or "")


def preflight(ports=None, extra=None, url=None, timeout=120):
    cmd = [
        sys.executable,
        "-X",
        "utf8",
        PLAYTHROUGH,
        "--url",
        url or "http://localhost:%d/" % PORT_URL,
        "--preflight-only",
    ]
    if ports is not None:
        cmd += ["--gate-ports", ports]
    cmd += list(extra or [])
    started = time.time()
    rc, out, err = run(cmd, timeout=timeout)
    return rc, out + err, round(time.time() - started, 2)


def issues_count(text):
    m = re.search(r"问题 (\d+) 条", text)
    return int(m.group(1)) if m else None


def gate_module():
    sys.path.insert(0, HERE)
    import playthrough_gate as gate  # noqa: PLC0415 - 用到才导

    return gate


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


def kill_strays():
    """上一轮留下的 Playwright / 调试口浏览器先收掉，免得本探针的「干净」判据被它拖红。"""
    gate = gate_module()
    rows = gate.stray_rows()
    killed = 0
    for pid, _name, _cmd in rows:
        try:
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, timeout=20)
            killed += 1
        except Exception:  # noqa: BLE001
            pass
    return killed


def stray_hits(rows):
    return gate_module().stray_hits(rows)


# ------------------------------------------------------------------ A 源码
def a_rules_four():
    src = read(PLAYTHROUGH)
    ok = (
        "STRAY_RULES: tuple[tuple[str," in src
        and src.count("re.compile(") >= 4
        and "STRAY_VIAS = tuple(via for via, _ in STRAY_RULES)" in src
        and "STRAY_PATTERNS" not in src
    )
    rules_start = src.index("STRAY_RULES: tuple[tuple[str,")
    rules_block = src[rules_start : src.index("STRAY_VIAS", rules_start)]
    vias = re.findall(r'^\s*\(?\s*"(\w+)"', rules_block, re.M)
    READ["vias"] = vias
    return ok, "四条规则 · via=%s · STRAY_PATTERNS 已不在" % (",".join(vias) or "?")


def a_reason_pure():
    src = read(PLAYTHROUGH)
    gate = gate_module()
    ok = (
        "def stray_reason(cmd: str) -> str | None:" in src
        and "via = stray_reason(cmd)" in src
        and gate.stray_reason("") is None
        and gate.stray_reason("chrome --remote-debugging-pipe") == "debug_pipe"
    )
    return ok, "stray_reason 纯函数在 · 空串 None · pipe→debug_pipe"


def a_rows_widened():
    src = read(PLAYTHROUGH)
    start = src.index("def stray_rows()")
    body = src[start : src.index("def stray_browsers()", start)]
    ok = (
        "chromium|brave|node" in body
        and "-like" not in body
        and "CommandLine" in body
    )
    return ok, "PS 过滤放宽到 brave/node · 仍只搬 CommandLine"


def a_waived_field():
    src = read(PLAYTHROUGH)
    ok = (
        "busy_waived: list[str] = []" in src
        and '"邻居占 CPU：%s" % (line[:200],) for line in busy' in src
        and '"开跑前自检：%s" % (line[:200],) for line in issues' in src
        and '"busy_waived": list(busy_waived),' in src
    )
    return ok, "两处来源 + 报告字段都在"


def a_waived_preflight_print():
    src = read(PLAYTHROUGH)
    pre = src.index("if args.preflight_only:")
    rep = src.index("busy_waived: list[str] = []")
    seg = src[pre : pre + 700]
    ok = rep < pre and "放行（--allow-busy）%d 条" in seg and "本轮放行了 %d 条" in src
    return ok, "preflight-only 早退前就打印放行清单"


# ------------------------------------------------------------------ B 行为
def run_vitest(rel):
    cmd = ["npx.cmd", "vitest", "run", rel, "--no-file-parallelism"]
    proc = subprocess.run(cmd, cwd=GAME, capture_output=True, text=True, timeout=600)
    rc, out, err = proc.returncode, (proc.stdout or ""), (proc.stderr or "")
    text = out + err
    m = re.search(r"Tests\s+(\d+) passed", text)
    return rc, int(m.group(1)) if m else 0, text


def b_mb16_tests():
    rc, n, text = run_vitest("tools/mb16.test.ts")
    READ["b_mb16"] = n
    return (rc == 0 and n >= 7), "mb16.test.ts %d 例 · rc=%d" % (n, rc)


def b_mb15_tests():
    rc, n, _ = run_vitest("tools/mb15.test.ts")
    READ["b_mb15"] = n
    return (rc == 0 and n >= 10), "mb15.test.ts 回归 %d 例 · rc=%d" % (n, rc)


def b_mb14_tests():
    """P854 改了三处老断言（mb14 / mb15 / mb15_probe），mb14 这条也要真跑一遍。"""
    rc, n, _ = run_vitest("tools/mb14.test.ts")
    READ["b_mb14"] = n
    return (rc == 0 and n >= 11), "mb14.test.ts 回归 %d 例 · rc=%d" % (n, rc)


# ---------------------------------------------------------------- C 运行时
def c_false_positive_gone():
    hits = stray_hits(FALSE_POSITIVES)
    READ["false_positive"] = hits
    return (len(hits) == 0), "三条误报候选全不报（%d 条）" % len(hits)


def c_hard_evidence_four():
    rows = [
        (201, "chrome.exe", "chrome --remote-debugging-port=9333"),
        (202, "chrome.exe", "chrome --remote-debugging-pipe"),
        (203, "chrome.exe", r"--user-data-dir=C:\Temp\playwright_chromiumdev_profile-a"),
        (204, "chrome.exe", r"--user-data-dir=C:\Users\u\AppData\Local\ms-playwright\chromium-1"),
    ]
    hits = stray_hits(rows)
    READ["hard"] = hits
    vias = [re.search(r"via=(\w+)", h).group(1) for h in hits if "via=" in h]
    ok = len(hits) == 4 and vias == [
        "debug_port",
        "debug_pipe",
        "playwright_profile",
        "playwright_browsers",
    ] and "port=9333" in hits[0]
    return ok, "四条硬证据全中 · %s" % (",".join(vias) or "?")


def c_clean_preflight():
    rc, out, secs = preflight()  # 默认表 4245-4248，本机此时应当是空的
    n = issues_count(out)
    READ["clean"] = {"rc": rc, "issues": n, "secs": secs}
    return (rc == 0 and n == 0), "默认表 4245-4248 干净 · rc=%d · 问题 %s 条 · %.2fs" % (rc, n, secs)


def c_waived_recorded():
    with Listener(PORT_HIT):
        rc, out, _ = preflight(ports=str(PORT_HIT), extra=["--allow-busy"])
    n = issues_count(out)
    waived = "放行（--allow-busy）" in out
    READ["waived"] = {"rc": rc, "issues": n, "printed": waived}
    return (rc == 0 and n == 1 and waived), "占 1 个端口 + --allow-busy ⇒ rc=%d · 问题 %s 条 · 打印放行 %s" % (
        rc,
        n,
        waived,
    )


# ---------------------------------------------------------------- D 判别力
def d_legacy_substring_flips():
    """把规则表换回「子串命中」的旧写法，同一条命令行必须从 0 翻成 1。"""
    gate = gate_module()
    substring_only = [
        (301, "x.exe", r"C:\tools\playwright-helper\x.exe --serve"),
        (302, "notepad.exe", r"C:\Users\u\playwright-backup\notes.txt"),
    ]
    saved = gate.STRAY_RULES
    try:
        gate.STRAY_RULES = (("legacy_substring", re.compile("playwright", re.I)),)
        old_verdict = len(gate.stray_hits(substring_only))
    finally:
        gate.STRAY_RULES = saved
    new_verdict = len(stray_hits(substring_only))
    READ["legacy"] = {"old": old_verdict, "new": new_verdict}
    return (old_verdict == 2 and new_verdict == 0), "旧子串判据报 %d 条 / 新硬证据判据报 %d 条" % (
        old_verdict,
        new_verdict,
    )


def d_waived_only_with_flag():
    """同一批监听，只换「传不传 --allow-busy」：不传必红、传了必绿且留痕。"""
    with Listener(PORT_HIT):
        rc_off, out_off, _ = preflight(ports=str(PORT_HIT))
        rc_on, out_on, _ = preflight(ports=str(PORT_HIT), extra=["--allow-busy"])
    off_clean = "放行（--allow-busy）" not in out_off
    on_waived = "放行（--allow-busy）1 条" in out_on
    READ["waived_ab"] = {"rc_off": rc_off, "rc_on": rc_on, "off_clean": off_clean, "on_waived": on_waived}
    return (
        rc_off == 4 and rc_on == 0 and off_clean and on_waived,
        "不传 rc=%d 且无「放行」/ 传了 rc=%d 且写清 1 条" % (rc_off, rc_on),
    )


def d_port_still_reported():
    """收紧判据不许把「真残留」也放过：占着的端口仍要报出 port=。"""
    with Listener(PORT_HIT):
        rc, out, _ = preflight(ports=str(PORT_HIT))
    ok = rc == 4 and ("port=%d" % PORT_HIT) in out
    return ok, "占用端口仍报 · rc=%d · 报出 port=%d %s" % (rc, PORT_HIT, "是" if ok else "否")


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


# ---------------------------------------------------------------- F 现场
def f_no_strays_left():
    left = stray_hits(gate_module().stray_rows())
    busy = [p for p in (PORT_URL, PORT_HIT) if Listener.listening(p)]
    READ["leftover"] = {"strays": left, "listeners": busy}
    return (not left and not busy), "残留浏览器 %d · 4314/4315 %s" % (len(left), "空" if not busy else busy)


def main():
    os.makedirs(OUT, exist_ok=True)
    killed = kill_strays()
    if killed:
        print(f"[mb16] 清掉上一轮残留浏览器 {killed} 只")

    print("[mb16] A 源码")
    check("a_rules_four", a_rules_four)
    check("a_reason_pure", a_reason_pure)
    check("a_rows_widened", a_rows_widened)
    check("a_waived_field", a_waived_field)
    check("a_waived_preflight_print", a_waived_preflight_print)

    print("[mb16] B 行为（真跑 vitest）")
    check("b_mb16_tests", b_mb16_tests)
    check("b_mb15_tests", b_mb15_tests)
    check("b_mb14_tests", b_mb14_tests)

    print("[mb16] C 运行时（真跑 --preflight-only）")
    check("c_false_positive_gone", c_false_positive_gone)
    check("c_hard_evidence_four", c_hard_evidence_four)
    check("c_clean_preflight", c_clean_preflight)
    check("c_waived_recorded", c_waived_recorded)

    print("[mb16] D 判别力")
    check("d_legacy_substring_flips", d_legacy_substring_flips)
    check("d_waived_only_with_flag", d_waived_only_with_flag)
    check("d_port_still_reported", d_port_still_reported)

    print("[mb16] E 经济")
    check("e_econ_untouched", e_econ_untouched)

    print("[mb16] F 现场")
    check("f_no_strays_left", f_no_strays_left)

    report = {
        "ok": OK,
        "fail": FAIL,
        "detail": DETAIL,
        "read": READ,
        "ports": [PORT_URL, PORT_HIT],
        "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    with io.open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8", newline="") as f:
        f.write(json.dumps(report, ensure_ascii=False, indent=1))
    print("[mb16] %d 条：ok %d / fail %d → %s" % (len(OK) + len(FAIL), len(OK), len(FAIL), OUT))
    return 0 if not FAIL else 1


if __name__ == "__main__":
    raise SystemExit(main())
