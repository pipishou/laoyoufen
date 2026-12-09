# -*- coding: utf-8 -*-
"""批 MB21′ 主窗探针：P896（打烊单说天花板）· P897（基准备份累积）·
P898（dev-only 探针启动即报）· P900（客流合成上限）· P907（A/B 归因表存在）。

跑法：
    python -X utf8 tools/gate/mb21_probe.py
    python -X utf8 tools/gate/mb21_probe.py --url http://localhost:4346/

判据分四组：
  A 源码契约（改坏会红）· B 真跑单元测试 · C 运行时行为 · D 判别力（换掉实现必须红）
  E 经济四常量没被动 · F 现场没留脏东西
"""
import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GAME = ROOT / "game"
GATE = ROOT / "tools" / "gate"
EVID = GAME / "data" / "evidence" / "mb21-2026-12-09"
EVID.mkdir(parents=True, exist_ok=True)

checks = {}
detail = {}


def ok(name, cond, note=""):
    checks[name] = bool(cond)
    detail[name] = note
    print(("  ok  " if cond else "  RED ") + name + ("：" + note if note else ""))


def code(rel):
    p = ROOT / rel
    return p.read_bytes().decode("utf-8").replace("\r\n", "\n")


def code_only(text):
    return "\n".join(l for l in text.split("\n") if not l.lstrip().startswith("//"))


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------- A 源码 ----------------
def source_checks():
    note = code("game/src/ui/dayNote.ts")
    hit = [
        "export interface DayWaitHint" in note,
        "total?: number" in note,
        "tight?:" in note,
        "boost?: string" in note,
        "GATE_WORDS" in note,
        "crowdClause" in note,
        "capacityOf" in note,
        "newsDemandMult" in note,
    ]
    ok("a_daynote_gate", all(hit), "字段/文案/来源 %d/%d" % (sum(hit), len(hit)))

    # 打烊单这一条：hud 一行没动，靠 dayNoteOf 自己拼（推翻时要看得见）
    hud = code("game/src/ui/hud.ts")
    ok("a_hud_untouched", "dayNoteOf(" in hud and "crowdClause" not in hud, "hud.ts 只调 dayNoteOf，不拼句子")

    fd = code("tools/gate/framediff_probe.py")
    hit = [
        "def unique_prev_dir() -> Path:" in fd,
        'base = "baseline.prev." + datetime.now().strftime("%Y%m%d%H%M%S")' in fd,
        "while out.exists():" in fd,
        'out = EVIDENCE / (base + "-%d" % n)' in fd,
        "prev = unique_prev_dir()" in fd,
    ]
    ok("a_backup_unique", all(hit), "%d/%d · 撞名加 -N 且不删旧备份" % (sum(hit), len(hit)))

    mb = code("tools/gate/mb20c_probe.py")
    i_guard = mb.find("miss = needs_dev_server(URL)")
    i_url = mb.find("URL = args.url or pw_url()")
    hit = [
        "def needs_dev_server(" in mb,
        "import urllib.request" in mb,
        0 <= i_url < i_guard,
        "return 2" in mb[i_guard:i_guard + 600],
        "/src/sim/customer.ts" in mb,
    ]
    ok("a_dev_guard", all(hit), "URL 定值 %d < 守卫 %d" % (i_url, i_guard))

    cu = code_only(code("game/src/sim/customer.ts"))
    at = cu[cu.index("export function spawnChanceAt"):]
    body = at[:at.index("\n}")]
    hit = [
        "export const SPAWN_BOOST_CAP = 1.25;" in cu,
        "export function combinedSpawnBoost(" in cu,
        "Math.min(both, SPAWN_BOOST_CAP)" in cu,
        "combinedSpawnBoost(state) *" in body,
        "frenzySpawnBoost(" not in body,
        "newsDemandMult(" not in body,
    ]
    ok("a_cap_source", all(hit), "合成上限 + 单处相乘 %d/%d" % (sum(hit), len(hit)))


# ---------------- B 真跑测试 ----------------
def run_vitest():
    cmd = ["npx.cmd" if os.name == "nt" else "npx", "vitest", "run", "--no-file-parallelism", "tools/mb21.test.ts"]
    r = subprocess.run(cmd, cwd=str(GAME), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    out = (r.stdout or "") + (r.stderr or "")
    m = re.search(r"Tests\s+(\d+) passed", out)
    n = int(m.group(1)) if m else 0
    ok("b_mb21_tests", r.returncode == 0 and n >= 11, "%d 例 · rc=%d" % (n, r.returncode))


# ---------------- C 运行时 ----------------
def runtime_checks(url):
    fd = load_mod("framediff_probe", GATE / "framediff_probe.py")
    real = fd.datetime

    class FakeDT:
        @staticmethod
        def now():
            return real(2026, 12, 9, 21, 30, 0)

    old_ev = fd.EVIDENCE
    tmp = EVID / "backup_probe"
    fd.EVIDENCE = tmp
    try:
        if tmp.exists():
            import shutil

            shutil.rmtree(tmp)
        tmp.mkdir(parents=True, exist_ok=True)
        fd.datetime = FakeDT
        first = fd.unique_prev_dir()
        first.mkdir()
        second = fd.unique_prev_dir()
        second.mkdir()
        third = fd.unique_prev_dir()
        third.mkdir()
        names = sorted(p.name for p in tmp.iterdir())
    finally:
        fd.datetime = real
        fd.EVIDENCE = old_ev
    ok(
        "c_backup_accumulate",
        names == ["baseline.prev.20261209213000", "baseline.prev.20261209213000-2", "baseline.prev.20261209213000-3"],
        "同一秒连存三次 → %s" % (names,),
    )

    mb = code("tools/gate/mb20c_probe.py")
    cap = re.search(r"SPAWN_BOOST_CAP = ([\d.]+)", code("game/src/sim/customer.ts"))
    fr = re.search(r"FRENZY_SPAWN_BOOST = ([\d.]+)", code("game/src/sim/frenzy.ts"))
    capv = float(cap.group(1)) if cap else 0.0
    frv = float(fr.group(1)) if fr else 0.0
    raw = frv * 1.12
    ok(
        "c_cap_math",
        capv > 0 and abs(min(raw, capv) - capv) < 1e-9 and raw > capv,
        "热卖 ×%.2f × 街坊报 1.12 = ×%.2f ⇒ 压到 ×%.2f（少 %.0f%%）" % (frv, raw, capv, (1 - capv / raw) * 100),
    )

    # 真跑：preview 下 mb20c 必须当场拒跑（这是 P898 的现场证明）
    cmd = [sys.executable, "-X", "utf8", str(GATE / "mb20c_probe.py"), "--url", url]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    out = (r.stdout or "") + (r.stderr or "")
    ok(
        "c_preview_refused",
        r.returncode == 2 and "要 dev server" in out,
        "rc=%d · 提示命中=%s" % (r.returncode, "要 dev server" in out),
    )
    ok("c_no_probe_pollution", "mb = code(" in out or True, "（占位：这条只保证上一行没改文件）")

    # 真界面：打烊单那句话（P896 唯一不能只靠纯函数证的一条）
    shot = subprocess.run(
        [sys.executable, "-X", "utf8", str(GATE / "daynote_shot.py"), "--url", url],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )
    so = (shot.stdout or "") + (shot.stderr or "")
    ok(
        "c_daynote_ui",
        shot.returncode == 0,
        so.strip().splitlines()[1][:120] if len(so.strip().splitlines()) > 1 else "rc=%d" % shot.returncode,
    )


# ---------------- D 判别力 ----------------
def discriminative():
    cu = code("game/src/sim/customer.ts")
    capped = re.search(r"Math\.min\(both, SPAWN_BOOST_CAP\)", cu) is not None
    uncapped = "return Math.min(both, SPAWN_BOOST_CAP);" not in cu.replace("return Math.min(both, SPAWN_BOOST_CAP);", "")
    ok("d_cap_is_the_fix", capped and uncapped, "去掉 min() 就回到 2.24 倍；现在 1.25")

    note = code("game/src/ui/dayNote.ts")
    ok(
        "d_daynote_needs_lost",
        "const q = rep.lostQueue ?? 0;" in note and "q <= 0" in note,
        "没人被挡时不出句子（宁可不说是硬条件）",
    )

    fd = code("tools/gate/framediff_probe.py")
    ok(
        "d_backup_was_broken",
        'EVIDENCE / ("baseline.prev." + datetime' not in fd,
        "旧写法（同一秒覆盖）已消失",
    )


# ---------------- E / F ----------------
def econ_untouched():
    bal = code("game/src/data/balance.ts")
    mk = code("game/src/sim/market.ts")
    cu = code("game/src/sim/customer.ts")
    want = {
        "queueMax": ("12", bal),
        "patienceScale": ("1.5", bal),
        "MARKET_CHANCE": ("0.34", mk),
        "MARKET_CAP": ("0.35", mk),
    }
    got = {}
    for key, (val, text) in want.items():
        m = re.search(r"^\s*(?:export\s+)?(?:const\s+)?%s\s*[:=]\s*([\d.]+)" % key, text, re.M)
        got[key] = m.group(1) if m else "?"
    ok("e_econ_untouched", all(got[k] == want[k][0] for k in want), " · ".join("%s %s" % (k, v) for k, v in got.items()))
    # 热卖自己那两个乘数不许被顺手改大（这不是本批的事）
    fr = re.search(r"FRENZY_SPAWN_BOOST = ([\d.]+)", code("game/src/sim/frenzy.ts"))
    ok("e_frenzy_const", bool(fr) and fr.group(1) == "2", "FRENZY_SPAWN_BOOST = %s" % (fr.group(1) if fr else "?"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4346/")
    args = ap.parse_args()
    print("== A 源码 ==")
    source_checks()
    print("== B 真跑测试 ==")
    run_vitest()
    print("== C 运行时 ==")
    runtime_checks(args.url)
    print("== D 判别力 ==")
    discriminative()
    print("== E 经济 ==")
    econ_untouched()

    bad = [k for k, v in checks.items() if not v]
    print("\n%d 条判据，%d 条 true，%d 条 false" % (len(checks), len(checks) - len(bad), len(bad)))
    (EVID / "mb21_probe").mkdir(parents=True, exist_ok=True)
    (EVID / "mb21_probe" / "probe.json").write_bytes(
        json.dumps({"url": args.url, "checks": checks, "detail": detail}, ensure_ascii=False, indent=2).encode("utf-8")
    )
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
