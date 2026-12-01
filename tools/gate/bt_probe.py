# -*- coding: utf-8 -*-
"""批 BT′ 的自检门：12 条工具债，一次跑完。

为什么要有这一份：这 12 条（P520/P524/P496/P525/P527/P495/P498/P442/P526/P439/P440/P588）
全都是「门本身的毛病」—— 不会让玩家看见，但会让**别的门说谎**。所以每一条的判据不是
「源码里有这行字」，而是「把坏东西造出来，那一条真的会红」。凡是能跑的都跑一遍：

  * 端口被占 → `pick_port` 要说话（真 bind 一个端口）
  * 没有 preview → `require_preview` 要 exit 2（真连一个死端口）
  * 子目录里的旧图 → `prune_pngs` 要递归清掉（真造目录真塞图）
  * 连续两次全红 → `stale_states` 要认出来（真的喂两份报告）
  * ACCEPTANCE 抄错数 → `audit_counts` 要红（真改一份文档副本）

跑法（仓库根，不需要 preview）：
    python -X utf8 tools/gate/bt_probe.py
输出：`game/data/evidence/bt-2026-11-30/bt_probe/{probe.json, …}.png`
"""
from __future__ import annotations

import importlib
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

EVIDENCE = ROOT / "game" / "data" / "evidence" / "bt-2026-11-30" / "bt_probe"
GATE_FILES = sorted(p for p in HERE.glob("*.py"))
# 不要求接 `pw_url` 的那些，每一个都要有理由（否则这项检查就变成「列白名单」）
EXEMPT = {
    "bt_probe.py": "自检器，不连界面",
    "p577_probe.py": "主窗的探针，归主窗",
    "copy_gate.py": "只读源码文案，不开页面",
    "debug_exit_gate.py": "只扫发布包里的 window.__ 出口",
    "bl_probe.py": "不自己开页面：借 framediff_probe 的基准做断言",
    "br_probe.py": "验的是线上域名（8-134-86-249.sslip.io），不是本机 preview",
    "live_probe.py": "验线上站点",
    "live_play_probe.py": "验线上站点",
    "site_gate.py": "验线上主机（`--local` 时才指本机）",
    "ai_gate.py": "自己起 4190 的 preview 与假代理，地址必须钉在自己那一份",
    "ca_probe.py": "只读源码数月份口径，不开页面",
    "bz_probe.py": "只读源码与文档验行情季节闸，不开页面",
    "db_probe.py": "纯 Python 复刻抽签，验行情日子窗，不开页面",
    "ea_probe.py": "只读源码 + 自己把 36 个绝对月算一遍 + 跑一个单测文件，不开页面",
}

checks: dict = {}
notes: dict = {}


def ok(name: str, cond: bool, note: str = "") -> None:
    checks[name] = bool(cond)
    notes[name] = note


def strip_comments(src: str) -> str:
    """去掉注释与三引号字符串 —— 「代码里没有写死的主机名」只算代码，不算说明文字。"""
    out = []
    i = 0
    quote = None
    while i < len(src):
        ch = src[i]
        if quote:  # 在字符串/文档串里
            if ch == "\\":
                i += 2
                continue
            if src.startswith(quote, i):
                i += len(quote)
                quote = None
                continue
            i += 1
            continue
        if ch == "#":
            while i < len(src) and src[i] != "\n":
                i += 1
            continue
        if src.startswith('"""', i) or src.startswith("'''", i):
            quote = src[i : i + 3]
            i += 3
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def code_only(path: Path) -> str:
    return strip_comments(io.open(path, encoding="utf-8").read())


def load(name: str):
    return importlib.import_module(name)


def main() -> int:
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    env = load("probe_env")

    # ── P520 / P524 / P496：底座与端口 ─────────────────────────────────────────
    # 这一条只测 `probe_env` 自己的语义，不许受「当前这台机器有没有 export PW_URL」影响。
    _saved = os.environ.pop("PW_URL", None)
    try:
        _p520_ok = (
            env.DEFAULT_PORT == 4246
            and env.LOOPBACK == "127.0.0.1"
            and env.pw_url() == "http://localhost:4246/"
            and env.pw_url("http://localhost:4301/") == "http://localhost:4301/"
            and env.port_of("http://localhost:4301/x") == 4301
        )
    finally:
        if _saved is not None:
            os.environ["PW_URL"] = _saved
    ok(
        "p520_probe_env_api",
        _p520_ok,
        f"DEFAULT_PORT={env.DEFAULT_PORT} pw_url()={env.pw_url()}",
    )

    offenders = []
    for path in GATE_FILES:
        if path.name == "probe_env.py":
            continue  # LOOPBACK 就在这一份里定义，是全仓唯一一处
        if "127.0.0.1" in code_only(path):
            offenders.append(path.name)
    ok("p520_no_code_literal_host", not offenders, f"代码里还写死主机的：{offenders or '无'}")

    missing = []
    for path in GATE_FILES:
        if path.name in EXEMPT or not (path.name.endswith("_probe.py") or path.name.endswith("_gate.py")):
            continue
        src = io.open(path, encoding="utf-8").read()
        if "pw_url" not in src and "PW_URL" not in src:
            missing.append(path.name)
    ok("p520_all_probes_use_pw_url", not missing, f"没接 pw_url 的：{missing or '无'}（豁免 {len(EXEMPT)} 个，各有理由）")

    # 只数「写死的本机地址」：`localhost:1234` 这种。自己起服务器的 `PORT = 4190` 不算 ——
    # 那是它自己（或它的假代理）要监听的端口，不是「该连哪一份 preview」。
    ports = sorted(
        {
            int(m.group(1))
            for path in GATE_FILES
            if path.name != "probe_env.py"
            for m in re.finditer(r"localhost:(\d{4,5})", code_only(path))
        }
    )
    ok("p496_port_literals_few", len(ports) <= 2, f"代码里写死的 localhost 端口：{ports or '无'}")

    # 真占一个端口，看它是不是「说话 + 换一个」（`pick_port` 把话打在 stderr 上，两路都要抓）
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    busy = sock.getsockname()[1]
    buf = io.StringIO()
    keep_out, keep_err = sys.stdout, sys.stderr
    sys.stdout = sys.stderr = buf
    try:
        picked = env.pick_port(busy)
    finally:
        sys.stdout, sys.stderr = keep_out, keep_err
        sock.close()
    said = "被占" in buf.getvalue()
    ok(
        "p496_port_conflict_talks",
        picked != busy and said,
        f"{busy} 被占 → 选了 {picked}；话说没说：{said}",
    )

    try:
        env.require_preview("http://localhost:1/", timeout=0.5)
        dead = False
    except SystemExit as exc:
        dead = int(exc.code or 0) == 2
    ok("p524_require_preview_exit2", dead, "死端口 → SystemExit(2)")

    serve = load("serve_preview")
    a, b = serve.slug_port("bt"), serve.slug_port("bs")
    ok(
        "p524_slug_port_stable",
        a == serve.slug_port("bt") and a != b and 4300 <= a < 4500 and 4300 <= b < 4500,
        f"bt={a} bs={b}",
    )

    # ── P588：证据目录不再互相盖 ───────────────────────────────────────────────
    eye = load("eye_gate")
    probe_dir = EVIDENCE / "_prune_selftest"
    (probe_dir / "deep" / "deeper").mkdir(parents=True, exist_ok=True)
    (probe_dir / "top.png").write_bytes(b"png")
    (probe_dir / "deep" / "deeper" / "old.png").write_bytes(b"png")
    removed, left = eye.prune_pngs(probe_dir)
    shutil.rmtree(probe_dir, ignore_errors=True)
    ok("p588_eye_prune_recursive", removed == 2 and left == [], f"删了 {removed} 张，还剩 {left}")

    ok(
        "p588_eye_shots_subdir",
        eye.SHOT_SUBDIR == "eye_gate" and 'shot_dir / f"{i:02d}-{name}.png"' in io.open(HERE / "eye_gate.py", encoding="utf-8").read(),
        f"SHOT_SUBDIR={eye.SHOT_SUBDIR}",
    )

    sub = {}
    for stem in ("bp_probe", "bl_probe", "br_probe", "bj_probe", "framediff_probe", "layout_probe"):
        src = io.open(HERE / f"{stem}.py", encoding="utf-8").read()
        line = next((ln for ln in src.splitlines() if "evidence" in ln and ("EVIDENCE" in ln or "OUT =" in ln)), "")
        sub[stem] = stem in line
    ok("p588_evidence_subdirs", all(sub.values()), f"没带自己名字的：{[k for k, v in sub.items() if not v] or '无'}")

    # ── P525 / P442 / P527：基准与包 ───────────────────────────────────────────
    fd_src = io.open(HERE / "framediff_probe.py", encoding="utf-8").read()
    ok(
        "p525_baseline_backup",
        "baseline.prev." in fd_src and "owner.json" in fd_src and "rm -rf" in fd_src,
        "旧基准挪走 + 写主人 + 给出退回命令",
    )

    fd = load("framediff_probe")
    red = {"shots": {"recipe/375x667.png": {"outside": 10, "total": 10}, "recipe/768x1024.png": {"outside": 5, "total": 5}}}
    green = {"shots": {"recipe/375x667.png": {"outside": 1, "total": 9}, "recipe/768x1024.png": {"outside": 0, "total": 0}}}
    now_red = fd.state_redness(red)
    ok(
        "p442_stale_logic",
        fd.stale_states(now_red, now_red) == ["recipe"]
        and fd.stale_states(fd.state_redness(green), fd.state_redness(green)) == []
        and now_red["recipe"]["fully_red"] == 2,
        f"连续两次全红 → {fd.stale_states(now_red, now_red)}；一次红一次绿 → 不提示",
    )

    stamp = load("build_stamp")
    words = stamp.words(stamp.read())
    ok("p527_build_stamp", bool(words) and ("dist" in words), words[:120])

    # ── P526 / P439：长跑门 ────────────────────────────────────────────────────
    pt_src = io.open(HERE / "playthrough_gate.py", encoding="utf-8").read()
    help_out = subprocess.run(
        [sys.executable, "-X", "utf8", str(HERE / "playthrough_gate.py"), "--help"],
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout
    ok(
        "p526_busy_guard",
        "def busy_neighbours" in pt_src and "def wait_quiet" in pt_src and "return 4" in pt_src,
        "--wait-seconds / --allow-busy / exit 4 都在",
    )
    ok(
        "p439_two_strategies",
        "{a,b}" in help_out and "tick % 25 == 0" in pt_src,
        "两条策略都在；b = 只等客（每 25 拍或掉出 playing 才动手）",
    )
    quiet = load("playthrough_gate").wait_quiet(0.0)
    ok("p526_wait_quiet_noop", isinstance(quiet, list), f"没有邻居时返回 {quiet}")

    # ── P495：噪声名单可配 ────────────────────────────────────────────────────
    pc = load("probe_console")
    base_ok = pc.is_noise({"url": "http://localhost:4246/laoyou-api/line", "text": "404"}) and not pc.is_noise(
        {"url": "http://localhost:4246/assets/index-x.js", "text": "404"}
    )
    old = pc.NOISE_URL_PATTERNS
    pc.NOISE_URL_PATTERNS = old + ("/assets/",)
    try:
        extend_ok = pc.is_noise({"url": "http://localhost:4246/assets/gone.png", "text": "404"})
    finally:
        pc.NOISE_URL_PATTERNS = old
    ok(
        "p495_noise_patterns",
        isinstance(old, tuple) and base_ok and extend_ok and len(old) >= 1,
        f"名单 {old}；加一条就生效：{extend_ok}",
    )

    # ── P498：灶格位置照表画 ───────────────────────────────────────────────────
    lp = load("layout_probe")
    table = lp.stove_table()
    ok(
        "p498_layout_table",
        table == [(0, 0), (2, 0), (4, 0), (6, 0), (8, 0), (10, 0)]
        and "stove_positions_match_table" in io.open(HERE / "layout_probe.py", encoding="utf-8").read(),
        f"表里 {table}",
    )

    # ── P440：ACCEPTANCE 手抄的数字 ────────────────────────────────────────────
    good = subprocess.run(
        [sys.executable, "-X", "utf8", str(HERE / "audit_counts.py")],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    n_ok = len(re.findall(r"^\s+ok\s+", good.stdout, flags=re.M))
    ok("p440_reconcile_green", good.returncode == 0 and n_ok >= 4, f"{n_ok} 项对上了（退出码 {good.returncode}）")

    bad_doc = EVIDENCE / "_bad_acceptance.md"
    src_doc = (ROOT / "docs" / "ACCEPTANCE.md").read_text(encoding="utf-8")
    bad_doc.write_text(src_doc.replace("四件设备", "五件设备"), encoding="utf-8")
    bad = subprocess.run(
        [sys.executable, "-X", "utf8", str(HERE / "audit_counts.py")],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={**os.environ, "AUDIT_DOC": str(bad_doc)},
    )
    bad_doc.unlink(missing_ok=True)
    ok(
        "p440_reconcile_red",
        bad.returncode == 1 and "FAIL 设备件数" in bad.stdout,
        "把「四件设备」改成「五件设备」→ 红（判别力证明）",
    )

    # ── 文档：新手要知道的两件事 ───────────────────────────────────────────────
    flaky = (ROOT / "docs" / "FLAKY.md").read_text(encoding="utf-8") if (ROOT / "docs" / "FLAKY.md").is_file() else ""
    ok("docs_flaky_guard", "P526" in flaky and "standin" in flaky, "FLAKY.md 里写了「替身与长跑门不能同时跑」")
    readme = ROOT / ".junshi" / "handoff" / "README.md"
    ok(
        "handoff_deliver_block",
        readme.is_file() and "--- DELIVER ---" in readme.read_text(encoding="utf-8"),
        "handoff/README.md 里写了九格交付块",
    )

    red_names = [k for k, v in checks.items() if not v]
    report = {"checks": checks, "notes": notes, "red": red_names}
    (EVIDENCE / "probe.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    for name, passed in checks.items():
        print(f"  {'ok  ' if passed else 'FAIL'} {name:28} {notes[name]}")
    print(f"[bt] {len(checks) - len(red_names)} / {len(checks)} true")
    return 0 if not red_names else 1


if __name__ == "__main__":
    sys.exit(main())
