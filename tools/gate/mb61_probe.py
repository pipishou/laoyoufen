# -*- coding: utf-8 -*-
"""批 MB61′（探针门治：P1225 / P1226 / P1233 / P1234）· 自测探针。

判据：
  a_registry_no_hardcode  mb52/53/54 的 s_sim_untouched 走 probe_scope.sim_outside_allowed；
                          三支源码里不再出现 `clock.ts` 字面（登记表才是唯一出口）
  b_registry_default       tools/gate/allow-sim.json 可读、含 clock.ts、每条带 path/batch/why
  c_registry_empty_red    登记表清空（allowed: []）→ clock.ts 也算越界（默认仍不许改 sim）
  d_registry_bad_red      登记表坏 JSON → 按空表处理（clock.ts 越界）
  e_baseline_ref           sim_baseline_ref() 给出可用基线（本分支 = 本地 main）；env 可覆盖
  f_mb49_no_origin          mb49_probe 的 s_sim_untouched 走 sim_baseline_ref，不再依赖 origin/main
  g_mb40_stale_hint        mb40 面对过期缓存 → m_seeds_unchanged 红，文案含「缓存过期」与 `--run-seeds`；
                           源码含 `--auto-reseed`
  h_standin_warn           standin_wrapper --check-load 在低阈值下告警并（--fail-on-load）退出 3；
                           高阈值下退出 0
  i_standin_runjson        standin_wrapper 真跑时写 standin-run.json（耗时/起止时间/负载/竞争）
  j_src_untouched          `git diff main -- game/src` 为 0（本批硬边界）

用法：python -X utf8 tools/gate/mb61_probe.py
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GATE = os.path.join(ROOT, "tools", "gate")
EVID = os.path.join(ROOT, "game", "data", "evidence", "mb61-2026-12-17")
sys.path.insert(0, GATE)
import probe_scope as S  # noqa: E402

CHECKS = []
DETAIL = {}


def ok(name, cond, note=""):
    CHECKS.append({"name": name, "ok": bool(cond), "note": note})
    print(("PASS " if cond else "FAIL ") + name + ("  · " + note if note else ""), flush=True)


def run(cmd, **kw):
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", **kw)


def main():
    os.makedirs(EVID, exist_ok=True)

    # a：三支探针不再写死 clock.ts
    for pr in ("mb52", "mb53", "mb54"):
        src = io.open(os.path.join(GATE, pr + "_probe.py"), encoding="utf-8").read()
        has_fn = "sim_outside_allowed" in src and "import probe_scope" in src
        hard = "clock.ts" in src
        ok("a_%s_registry" % pr, has_fn and not hard,
           "走 sim_outside_allowed=%s · 仍写死 clock.ts=%s" % (has_fn, hard))

    # b：登记表
    reg_path = os.path.join(GATE, "allow-sim.json")
    try:
        reg = json.load(io.open(reg_path, encoding="utf-8"))
        items = reg.get("allowed", []) if isinstance(reg, dict) else []
        paths = {it.get("path") for it in items if isinstance(it, dict)}
        shaped = all(isinstance(it, dict) and it.get("path") and it.get("batch") and it.get("why")
                     for it in items)
        ok("b_registry_default", paths == {"game/src/sim/clock.ts"} and shaped,
           "登记表 %s · 字段齐=%s" % (sorted(paths), shaped))
    except Exception as exc:  # noqa: BLE001
        ok("b_registry_default", False, "读 allow-sim.json 失败：%s" % exc)

    # c/d：空表 / 坏表 → clock.ts 越界
    tmpd = tempfile.mkdtemp(prefix="mb61_")
    try:
        empty_p = os.path.join(tmpd, "empty.json")
        io.open(empty_p, "w", encoding="utf-8").write('{"allowed": []}')
        others, allow = S.sim_outside_allowed(["game/src/sim/clock.ts", "game/src/sim/beat.ts"],
                                              empty_p)
        ok("c_registry_empty_red", set(others) == {"game/src/sim/clock.ts", "game/src/sim/beat.ts"}
           and allow == [], "空表 → 越界 %s" % others)
        bad_p = os.path.join(tmpd, "bad.json")
        io.open(bad_p, "w", encoding="utf-8").write("not json")
        others2, allow2 = S.sim_outside_allowed(["game/src/sim/clock.ts"], bad_p)
        ok("d_registry_bad_red", others2 == ["game/src/sim/clock.ts"] and allow2 == [],
           "坏表 → 越界 %s" % others2)
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)

    # e：基线 ref
    ref, src_ref = S.sim_baseline_ref()
    ok("e_baseline_ref", bool(ref), "ref=%s（来源：%s）" % (ref, src_ref))
    env_old = os.environ.get(S.ENV_KEY)
    try:
        os.environ[S.ENV_KEY] = "deadbeef"
        ref2, src2 = S.sim_baseline_ref()
        # 批 MB63′（P1251）：env 基线要先能解析成提交；解析不了 → None + 原因（不许拿空 diff 假绿）
        ok("e2_baseline_env", ref2 is None and "env" in src2 and "不是" in src2,
           "env 覆盖 → %s（%s）" % (ref2, src2))
    finally:
        if env_old is None:
            os.environ.pop(S.ENV_KEY, None)
        else:
            os.environ[S.ENV_KEY] = env_old

    # f：mb49 不再依赖 origin/main（判断代码里不许有 "origin/main" / 'origin/main' 字面）
    src49 = io.open(os.path.join(GATE, "mb49_probe.py"), encoding="utf-8").read()
    hard_origin = ('"origin/main"' in src49) or ("'origin/main'" in src49)
    ok("f_mb49_no_origin",
       "sim_baseline_ref" in src49 and not hard_origin,
       "用 sim_baseline_ref=%s · 代码里写死 origin/main=%s"
       % ("sim_baseline_ref" in src49, hard_origin))

    # g：mb40 过期文案（用临时过期缓存在子进程里调 seeds_check）
    src40 = io.open(os.path.join(GATE, "mb40_probe.py"), encoding="utf-8").read()
    code = r'''
import sys, io, os, json
sys.path.insert(0, %r)
import mb40_probe as M
tmp = %r
lines = io.open(M.SEED_CACHE, encoding="utf-8").read().splitlines()
out = []
for ln in lines:
    if ln.startswith("# src-sha256 "):
        ln = "# src-sha256 0000000000000000"
    out.append(ln)
io.open(tmp, "w", encoding="utf-8").write("\n".join(out) + "\n")
M.SEED_CACHE = tmp
M.checks.clear(); M.detail.clear()
M.seeds_check(False, False)
print(json.dumps({"checks": M.checks, "detail": M.detail}, ensure_ascii=False))
''' % (GATE, os.path.join(EVID, "_stale_cache_tmp.txt").replace("\\", "/"))
    p = run([sys.executable, "-X", "utf8", "-c", code])
    got = {}
    try:
        got = json.loads((p.stdout or "").strip().splitlines()[-1])
    except Exception:  # noqa: BLE001
        pass
    ch = got.get("checks", {})
    dt = json.dumps(got.get("detail", {}), ensure_ascii=False)
    ok("g_mb40_stale_hint",
       ch.get("m_seeds_unchanged") is False and "缓存过期" in dt and "--run-seeds" in dt
       and "--auto-reseed" in src40,
       "过期场景 m_seeds_unchanged=%s · 文案含提示=%s · 源码含 --auto-reseed=%s"
       % (ch.get("m_seeds_unchanged"), "缓存过期" in dt, "--auto-reseed" in src40))
    try:
        os.remove(os.path.join(EVID, "_stale_cache_tmp.txt"))
    except Exception:  # noqa: BLE001
        pass

    # h：standin_wrapper 负载告警
    w = os.path.join(GATE, "standin_wrapper.py")
    ph = run([sys.executable, "-X", "utf8", w, "--check-load", "--cpu-warn", "0.001",
              "--fail-on-load"])
    msg = (ph.stdout or "") + (ph.stderr or "")
    ok("h_standin_warn", ph.returncode == 3 and "有别的进程在抢 CPU" in msg,
       "低阈值 → exit %d · 告警=%s" % (ph.returncode, "有别的进程在抢 CPU" in msg))
    ph2 = run([sys.executable, "-X", "utf8", w, "--check-load", "--cpu-warn", "100"])
    ok("h2_standin_checkload", ph2.returncode == 0
       and "负载体检" in ((ph2.stdout or "") + (ph2.stderr or "")),
       "--check-load 高阈值（不带 --fail-on-load）→ exit %d" % ph2.returncode)

    # i：standin-run.json 字段（用短命令自测，不跑真替身）
    out_json = os.path.join(EVID, "standin-run-selftest.json")
    pi = run([sys.executable, "-X", "utf8", w, "--cmd", "python -c pass", "--tag", "selftest",
              "--cpu-warn", "100", "--out", out_json])
    payload = {}
    try:
        payload = json.load(io.open(out_json, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        pass
    need = ("wall_seconds", "started_at", "ended_at", "before", "after")
    ok("i_standin_runjson", pi.returncode == 0 and all(k in payload for k in need)
       and "cpu_percent" in (payload.get("before") or {}),
       "文件字段 %s · 耗时 %s" % ([k for k in need if k in payload], payload.get("wall_seconds")))

    # j：产品源码零改动
    pj = run(["git", "diff", "--stat", "main", "--", "game/src"])
    ok("j_src_untouched", (pj.stdout or "").strip() == "",
       "git diff main -- game/src 行数 %d" % len((pj.stdout or "").strip().splitlines()))

    passed = sum(1 for c in CHECKS if c["ok"])
    payload = {"checks": CHECKS, "passed": passed, "total": len(CHECKS)}
    io.open(os.path.join(EVID, "mb61-probe.json"), "w", encoding="utf-8").write(
        json.dumps(payload, ensure_ascii=False, indent=1))
    print("\n%d/%d PASS" % (passed, len(CHECKS)), flush=True)
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    sys.exit(main())
