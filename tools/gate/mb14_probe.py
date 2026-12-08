#!/usr/bin/python
# -*- coding: utf-8 -*-
"""批 MB14′ 探针（P838 长跑门开跑前自检 / P832 + P839 静不下来就判红）。

跑法（先起 preview）：
    python -X utf8 tools/gate/mb14_probe.py --url http://localhost:4246/

结构：
    A 源码 5 · B 行为 1 · C 运行时 5 · D 判别力 1 · E 经济 1 = 13 条

要点：
  · C 段全部**真跑子进程**（`framediff_probe.py` 真截图真比像素），不靠读源码猜；
  · 判别力按 P757 纪律：要把「静定预算」真降到 0 让门红一次，再证明逃生门能放行 ——
    注入前后读数没变化就是「注入的不是那个病」，判红；
  · 本批一行产品代码没改，所以 E 段必须原样（queueMax 12 / patienceScale 1.5 /
    MARKET_CHANCE 0.34 / MARKET_CAP 0.35）。
"""
from __future__ import annotations

import io
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
PLAYTHROUGH = os.path.join(HERE, "playthrough_gate.py")
FRAMEDIFF = os.path.join(HERE, "framediff_probe.py")
MARKET = os.path.join(GAME, "src", "sim", "market.ts")
BALANCE = os.path.join(GAME, "src", "data", "balance.ts")
FRAMEDIFF_REPORT = os.path.join(GAME, "data", "evidence", "framediff", "framediff_probe",
                                "framediff-report.json")

DEFAULT_URL = "http://localhost:4246/"
SLUG = "mb14-2026-12-08"
OUT = os.path.join(GAME, "data", "evidence", SLUG, "mb14_probe")

OK, FAIL, DETAIL, READ = [], [], {}, {}


def check(name, fn):
    try:
        res = fn()
    except Exception as exc:  # noqa: BLE001 探针要报得出来，不要吞
        FAIL.append(name)
        DETAIL[name] = f"{type(exc).__name__}: {exc}"
        print(f"  X {name} · {type(exc).__name__}: {exc}")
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


def run(cmd, env_extra=None, timeout=420):
    env = os.environ.copy()
    env.pop("FRAMEDIFF_SETTLE_ROUNDS", None)
    if env_extra:
        env.update(env_extra)
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)
    return proc.returncode, (proc.stdout or ""), (proc.stderr or "")


def run_framediff(extra, env_extra=None):
    cmd = [sys.executable, "-X", "utf8", FRAMEDIFF, "--url", URL] + list(extra)
    rc, out, err = run(cmd, env_extra)
    rep = None
    if os.path.exists(FRAMEDIFF_REPORT):
        with io.open(FRAMEDIFF_REPORT, encoding="utf-8") as f:
            rep = json.load(f)
    return rc, out, err, rep


def latest_unstable(rep):
    if not rep:
        return None
    return rep.get("settle", {}).get("unstable")


def main():
    global URL
    URL = DEFAULT_URL
    for i, arg in enumerate(sys.argv):
        if arg == "--url" and i + 1 < len(sys.argv):
            URL = sys.argv[i + 1]
    os.makedirs(OUT, exist_ok=True)

    pt = strip_comments(read(PLAYTHROUGH))
    fd = strip_comments(read(FRAMEDIFF))

    # ── A 源码 ────────────────────────────────────────────────────────
    def a_ports_range():
        m = re.search(r"^GATE_PORTS = \(([^)]*)\)", pt, re.M)
        if not m:
            return False, "找不到 GATE_PORTS"
        nums = [int(x) for x in re.findall(r"\d+", m.group(1))]
        return (nums == [4245, 4246, 4247, 4248]), f"{nums}"

    def a_preflight_fns():
        need = ["port_owners", "stray_browsers", "url_port_of", "preflight_issues"]
        miss = [n for n in need if f"def {n}" not in pt]
        return (not miss), "四件都在" if not miss else f"缺 {miss}"

    def a_preflight_rule():
        has = ('same = [o for o in owners if port is not None and f"port={port} " in o]' in pt
               and "if len(same) > 1:" in pt
               and "不是 --url 那个端口" in pt
               and "remote-debugging-pipe" in pt and "*playwright*" in pt)
        return has, "url 端口豁免 / 同端口多监听算问题 / 别的端口算问题 / 残留浏览器只认 Playwright"

    def a_preflight_order():
        i = pt.find("issues = preflight_issues(args.url)")
        j = pt.find("EVIDENCE.mkdir")
        k = pt.find("browser, name = launch(pw)")
        after = pt[i:i + 1400] if i >= 0 else ""
        ok = i > 0 and 0 < i < j < k and "return 4" in after and "--allow-busy" in after
        return ok, f"i={i} < evidence={j} < launch={k}"

    def a_unstable_fails():
        has = ('report["allow_unstable"] = args.allow_unstable' in fd
               and "if len(unstable_rows) > args.allow_unstable:" in fd
               and 'failed.append("unstable×%d" % len(unstable_rows))' in fd
               and 'SETTLE_ROUNDS = int(os.environ.get("FRAMEDIFF_SETTLE_ROUNDS", "40"))' in fd)
        decl = fd.find("failed: list[str] = []")
        use = fd.find('failed.append("unstable×%d"')
        return (has and 0 <= decl < use), f"decl={decl} use={use}"

    check("a_ports_range", a_ports_range)
    check("a_preflight_fns", a_preflight_fns)
    check("a_preflight_rule", a_preflight_rule)
    check("a_preflight_order", a_preflight_order)
    check("a_unstable_fails", a_unstable_fails)

    # ── B 行为：真跑 vitest ───────────────────────────────────────────
    def b_mb14_tests():
        rc, out, err = run(["npx.cmd" if os.name == "nt" else "npx", "vitest", "run",
                            "tools/mb14.test.ts", "--no-file-parallelism"], timeout=180)
        m = re.search(r"Tests\s+(\d+) passed", out + err)
        n = int(m.group(1)) if m else 0
        return (rc == 0 and n >= 9), f"{n} 例 · rc={rc}"

    check("b_mb14_tests", b_mb14_tests)

    # ── C 运行时 ─────────────────────────────────────────────────────
    def c_preflight_clean():
        sys.path.insert(0, HERE)
        import playthrough_gate as g  # noqa: PLC0415 只在运行时导
        port = g.url_port_of(URL)
        own = [f"port={port} pid=1 name=node"]
        issues = g.preflight_issues(URL, own, [])
        live = g.preflight_issues(URL)  # 本机现场：同批另一个窗口可能占着 4247，只要求「不冤枉 url 端口」
        url_flagged = [x for x in live if f"port={port} " in x]
        return (issues == [] and not url_flagged), f"port={port} · 注入干净={issues} · 现场 {len(live)} 条，url 端口被冤枉 {len(url_flagged)} 次"

    def c_preflight_detects():
        sys.path.insert(0, HERE)
        import playthrough_gate as g  # noqa: PLC0415
        port = g.url_port_of(URL)
        own = [f"port={port} pid=1 name=node"]
        other = g.preflight_issues(URL, own + ["port=4247 pid=2 name=node"], [])
        dup = g.preflight_issues(URL, own * 2, [])
        stray = g.preflight_issues(URL, own, ["pid=9 name=msedge"])
        ok = (len(other) == 1 and "4247" in other[0]
              and len(dup) == 1 and "2 个监听" in dup[0]
              and len(stray) == 1 and "残留浏览器" in stray[0])
        return ok, f"别的端口 {len(other)} 条 · 同端口重复 {len(dup)} 条 · 残留浏览器 {len(stray)} 条"

    def c_framediff_clean():
        rc, out, err, rep = run_framediff([], None)
        unstable = latest_unstable(rep) or []
        shots = (rep or {}).get("shots", {})
        bad = [k for k, v in shots.items() if v.get("outside") or v.get("size_mismatch")]
        ok = (rc == 0 and len(shots) == 24 and not bad and not unstable)
        return ok, f"rc={rc} · {len(shots)} 张 · 红 {len(bad)} · unstable {len(unstable)}"

    def c_unstable_fails():
        rc, out, err, rep = run_framediff(["--only", "shop"], {"FRAMEDIFF_SETTLE_ROUNDS": "0"})
        unstable = latest_unstable(rep) or []
        shots = (rep or {}).get("shots", {})
        zero_px = all((v.get("outside") or 0) == 0 for v in shots.values()) and bool(shots)
        said = "unstable×" in out
        ok = (rc == 1 and said and len(unstable) == 3 and zero_px)
        return ok, (f"rc={rc} · unstable={len(unstable)} · 像素相同={zero_px} · 报出={said}"
                    f" · allow={ (rep or {}).get('allow_unstable') }")

    def c_allow_unstable_escape():
        rc, out, err, rep = run_framediff(["--only", "shop", "--allow-unstable", "3"],
                                          {"FRAMEDIFF_SETTLE_ROUNDS": "0"})
        unstable = latest_unstable(rep) or []
        return (rc == 0 and len(unstable) == 3), f"rc={rc} · unstable={len(unstable)} 张被显式放行"

    check("c_preflight_clean", c_preflight_clean)
    check("c_preflight_detects", c_preflight_detects)
    check("c_framediff_clean", c_framediff_clean)
    check("c_unstable_fails", c_unstable_fails)
    check("c_allow_unstable_escape", c_allow_unstable_escape)

    # ── D 判别力：跳过静定不许假红 ────────────────────────────────────
    def d_no_false_red():
        rc, out, err, rep = run_framediff(["--only", "shop", "--no-settle"], None)
        uncertain = latest_unstable(rep)
        shots = (rep or {}).get("shots", {})
        bad = [k for k, v in shots.items() if v.get("outside")]
        return (rc == 0 and uncertain == [] and not bad), f"rc={rc} · unstable={uncertain} · 红 {len(bad)}"

    check("d_no_false_red", d_no_false_red)

    # ── E 经济没被动 ─────────────────────────────────────────────────
    def e_econ():
        market = read(MARKET)
        balance = read(BALANCE)
        # 四个数分散在两个文件里：进店队列与耐心在 balance.ts，行情开关与幅度在 market.ts
        want = {
            "queueMax": ("12", balance),
            "patienceScale": ("1.5", balance),
            "MARKET_CHANCE": ("0.34", market),
            "MARKET_CAP": ("0.35", market),
        }
        bad = []
        for key, (val, src) in want.items():
            # 两种写法都要认：`queueMax: 12,`（对象字面量）与 `export const MARKET_CAP = 0.35;`
            m = re.search(rf"^\s*(?:export\s+)?(?:const\s+)?{key}\s*[:=]\s*([\d.]+)", src, re.M)
            if not m or m.group(1) != val:
                bad.append(f"{key}={m.group(1) if m else '?'}")
        return (not bad), "4 项一致" if not bad else "；".join(bad)

    check("e_econ_untouched", e_econ)

    total = len(OK) + len(FAIL)
    print(f"\n{len(OK)}/{total} true · {'全绿' if not FAIL else '有红：' + ', '.join(FAIL)}")
    READ["framediff_report"] = FRAMEDIFF_REPORT
    with io.open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as f:
        json.dump({"url": URL, "ok": OK, "fail": FAIL, "detail": DETAIL, "readings": READ},
                  f, ensure_ascii=False, indent=1)
    print(f"→ {os.path.join(OUT, 'probe.json')}")
    return 0 if not FAIL else 1


if __name__ == "__main__":
    raise SystemExit(main())
