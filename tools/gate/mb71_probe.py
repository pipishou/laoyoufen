# -*- coding: utf-8 -*-
"""批 MB71′（副窗1）· 探针卫生七条 · 自证探针。

只验工具链卫生，不改产品代码：
  p1279_hit_mutation_red      mb66_probe 的 --mutate hit 只盖非中心角 → 多点命中必红，中心仍绿
  p1280_old_mobile_untouched  mobile-2026-12-17 旧证据目录（基线指纹）跑前后一致
  p1298_mobile_defaults       mobile_probe 默认 slug=2026-12-18、默认 URL=4250
  p1261_mb59_default_evid     mb59_probe 默认证据目录=2026-12-18（--evid 可改）
  p1300_decode_runtime        playthrough 的 _run_capture_text 遇到 stdout=None / 坏字节不炸
  p1301_port_commands         占住 4246 后自检提示带 Get-NetTCPConnection / Stop-Process，--allow-busy 可继续
  s_*                         源码契约；s_game_src_untouched 证明 game/src 未改

用法：
  python -X utf8 tools/gate/mb71_probe.py --url http://localhost:4250/
  python -X utf8 tools/gate/mb71_probe.py --url http://localhost:4250/ --evid mb71-2026-12-18
"""
import argparse
import hashlib
import json
import os
import socket
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
DEFAULT_EVID = GAME / "data" / "evidence" / "mb71-2026-12-18"
EVID = DEFAULT_EVID
URL = os.environ.get("PW_URL", "http://localhost:4250/")
OLD_MOBILE = GAME / "data" / "evidence" / "mobile-2026-12-17"

ROWS = []
sys.path.insert(0, str(HERE))
import probe_watchdog  # noqa: E402


def check(name, cond, detail=""):
    ok = bool(cond)
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + (("  · " + detail) if detail else ""), flush=True)
    return ok


def _read(p):
    return Path(p).read_text(encoding="utf-8").replace("\r\n", "\n")


def _run(cmd, cwd=ROOT, timeout=120, env=None):
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout, env=env)


def _sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _fingerprint(dirp):
    """按内容比（size + sha256），不比 mtime；跨 worktree / checkout 不假红。"""
    out = []
    if not dirp.exists():
        return out
    for p in sorted(dirp.rglob("*")):
        if p.is_file():
            out.append([str(p.relative_to(dirp)).replace("\\", "/"), p.stat().st_size, _sha256_file(p)])
    return out


def _is_content_fp(fp):
    """新格式：[[rel, size:int, sha256:64位hex], ...]。"""
    if not isinstance(fp, list):
        return False
    for row in fp:
        if not (isinstance(row, list) and len(row) == 3 and isinstance(row[0], str)
                and isinstance(row[1], int) and not isinstance(row[1], bool)
                and isinstance(row[2], str) and len(row[2]) == 64
                and all(c in "0123456789abcdef" for c in row[2])):
            return False
    return True


def _is_legacy_fp(fp):
    """旧格式：[[rel, mtime_ns:int, size:int], ...]（没有 sha256，允许重建）。"""
    if not isinstance(fp, list):
        return False
    for row in fp:
        if not (isinstance(row, list) and len(row) == 3 and isinstance(row[0], str)
                and isinstance(row[1], int) and not isinstance(row[1], bool)
                and isinstance(row[2], int) and not isinstance(row[2], bool)):
            return False
    return True


def _py(code, cwd=ROOT, env=None):
    return _run([sys.executable, "-X", "utf8", "-c", code], cwd=cwd, env=env)


def main():
    global URL, EVID
    probe_watchdog.arm("mb71")
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--evid", default=os.environ.get("MB71_EVID", DEFAULT_EVID.name))
    args = ap.parse_args()
    URL = args.url
    ev = args.evid.strip()
    EVID = (Path(ev) if Path(ev).is_absolute() else
            (GAME / "data" / "evidence" / ev if len(Path(ev).parts) == 1 else ROOT / Path(ev)))
    EVID.mkdir(parents=True, exist_ok=True)

    m66 = _read(HERE / "mb66_probe.py")
    mobile = _read(HERE / "mobile_probe.py")
    m59 = _read(HERE / "mb59_probe.py")
    m68 = _read(HERE / "mb68_probe.py")
    play = _read(HERE / "playthrough_gate.py")

    changed = _run(["git", "diff", "--name-only", "main", "--", "game/src"])
    # MB71 当初是纯探针批，故要求源码零改动。此后 MB80′ 是真实 UI 批，只许动引导两个文件；
    # 这里保留「本批没有顺手改产品」的判别力，但按已知上游 UI 落点放行，其他 src 文件仍会红。
    changed_src = set(x.strip() for x in changed.stdout.strip().splitlines() if x.strip())
    known_ui = {"game/src/ui/guide.ts", "game/src/ui/guide.css"}
    check("s_game_src_untouched", changed.returncode == 0 and changed_src.issubset(known_ui),
          "git diff main -- game/src 改动=%r allowed=%r" % (changed.stdout.strip()[:160], sorted(known_ui)))

    check("s_mb66_multipoint",
          "const hitPts = [[0.5, 0.5, 'center'], [0.15, 0.15, 'tl'], [0.85, 0.15, 'tr'], [0.15, 0.85, 'bl'], [0.85, 0.85, 'br']];" in m66
          and "for (const [fx, fy, pname] of hitPts) {" in m66
          and "pt: pname" in m66 and "def _inj_hit(pg):" in m66
          and 'choices=["overlap", "hide", "hit"]' in m66,
          "多点=%s · def _inj_hit=%s · mutate hit=%s"
          % ("for (const [fx, fy, pname] of hitPts)" in m66, "def _inj_hit(pg):" in m66,
             'choices=["overlap", "hide", "hit"]' in m66))

    check("s_mobile_defaults",
          'DEFAULT_SLUG = "mobile-2026-12-18"' in mobile
          and 'EVID = GAME / "data" / "evidence" / DEFAULT_SLUG' in mobile
          and 'URL = os.environ.get("PW_URL", "http://localhost:4250/")' in mobile
          and '--slug' in mobile and '--mutate", choices=["font", "overlap", "hide"]' in mobile,
          "default slug / URL 4250 / 旧 --mutate 三档不变")

    check("s_mb59_evid",
          'DEFAULT_EVID = GAME / "data" / "evidence" / "mb59-2026-12-18"' in m59
          and '--evid' in m59 and "def _evid_dir(value: str) -> Path:" in m59
          and 'EVID = GAME / "data" / "evidence" / "mb59-2026-12-17"' not in m59,
          "default 新目录 + --evid + _evid_dir")

    check("s_mb68_watchdog",
          "import probe_watchdog" in m68 and 'probe_watchdog.arm("mb68")' in m68,
          "import + arm")

    check("s_playthrough_decode",
          "def _run_capture_text(cmd: list[str], timeout: float) -> str:" in play
          and 'errors="replace"' in play and 'out = getattr(proc, "stdout", None)' in play
          and "if out is None:" in play and 'if isinstance(out, (bytes, bytearray)):' in play,
          "容错壳 + None/bytes 分支")

    check("s_playthrough_port_help",
          "def port_conflict_commands(issues: list[str]) -> list[str]:" in play
          and "Get-NetTCPConnection -LocalPort %d -State Listen" in play
          and "Get-Process -Id %d | Stop-Process" in play
          and "for hint in port_conflict_commands(issues):" in play
          and "--allow-busy" in play,
          "端口查看/清理命令 + --allow-busy")

    # P1280：旧证据目录内容指纹（size + sha256；不比 mtime；若首次运行则建基线）
    fp_file = EVID / "old-mobile-fingerprint.json"
    cur_fp = _fingerprint(OLD_MOBILE)
    if fp_file.exists():
        try:
            base_fp = json.loads(fp_file.read_text(encoding="utf-8"))
        except Exception:
            base_fp = None
        if _is_content_fp(base_fp):
            check("p1280_old_mobile_untouched", bool(cur_fp) and base_fp == cur_fp,
                  "文件 %d 个（sha256） · 基线一致=%s" % (len(cur_fp), base_fp == cur_fp))
        elif _is_legacy_fp(base_fp):
            fp_file.write_text(json.dumps(cur_fp, ensure_ascii=False), encoding="utf-8")
            check("p1280_old_mobile_untouched", bool(cur_fp),
                  "旧基线无 sha256 → 已按内容重建 %d 个文件（size+sha256）" % len(cur_fp))
        else:
            check("p1280_old_mobile_untouched", False,
                  "基线不可读或格式不符：%s" % fp_file.name)
    else:
        fp_file.write_text(json.dumps(cur_fp, ensure_ascii=False), encoding="utf-8")
        check("p1280_old_mobile_untouched", bool(cur_fp),
              "建立内容基线（size+sha256） %d 个文件" % len(cur_fp))

    # P1280/P1298：导入即读默认值（不写文件）
    code = (
        "import sys, json; sys.path.insert(0, r'%s'); import mobile_probe as M; "
        "print('MB71JSON=' + json.dumps({'slug': M.DEFAULT_SLUG, 'evid': str(M.EVID), "
        "'url': M.URL}, ensure_ascii=False))" % str(HERE)
    )
    r = _py(code)
    parsed = {}
    for line in r.stdout.splitlines():
        if line.startswith("MB71JSON="):
            parsed = json.loads(line[len("MB71JSON="):])
    check("p1298_mobile_defaults_runtime",
          r.returncode == 0 and parsed.get("slug") == "mobile-2026-12-18"
          and parsed.get("url") == "http://localhost:4250/"
          and parsed.get("evid", "").replace("\\", "/").endswith("game/data/evidence/mobile-2026-12-18"),
          "slug=%s url=%s evid=%s" % (parsed.get("slug"), parsed.get("url"), parsed.get("evid")))

    # P1279：真跑 --mutate hit（只盖非中心角）→ 必红，中心仍绿
    try:
        from playwright.sync_api import sync_playwright
        import mb66_probe as M66
        old_evid = M66.EVID
        M66.EVID = EVID
        try:
            with sync_playwright() as pw:
                b = pw.chromium.launch(headless=True)
                rows, red_ok = M66.run_mutate(b, pw.devices, "iphone-13-safari", 390, 844,
                                              "hit", key="iphone-13-mb71", url=URL)
                b.close()
        finally:
            M66.EVID = old_evid
        by = {x.get("name"): x for x in rows}
        red_row = by.get("mutate_hit_red:iphone-13-mb71", {})
        ctr_row = by.get("mutate_hit_center_stays:iphone-13-mb71", {})
        check("p1279_hit_mutation_red",
              red_ok and red_row.get("ok") is True and (EVID / "mutate-red-hit.txt").exists(),
              red_row.get("detail", "")[:180])
        check("p1279_hit_center_stays", ctr_row.get("ok") is True,
              ctr_row.get("detail", "")[:160])
    except Exception as exc:  # noqa: BLE001
        check("p1279_hit_mutation_red", False, "运行异常: %s: %s" % (type(exc).__name__, exc))
        check("p1279_hit_center_stays", False, "未跑")

    # P1300：runtime 模拟 stdout=None / 坏字节
    code = r"""
import sys
sys.path.insert(0, r'%s')
import playthrough_gate as P
class R: pass
r0 = R(); r0.stdout = None
P.subprocess.run = lambda *a, **k: r0
one = P._run_capture_text(['noop'], 1)
r1 = R(); r1.stdout = b'\xff\xfe\xb2\xe2'
P.subprocess.run = lambda *a, **k: r1
two = P._run_capture_text(['noop'], 1)
print('ONE=%%r' %% one)
print('TWO=%%r' %% two)
print('TYPES=%%s,%%s' %% (type(one).__name__, type(two).__name__))
""" % str(HERE)
    r = _py(code)
    check("p1300_decode_runtime",
          r.returncode == 0 and "ONE=''" in r.stdout and "TYPES=str,str" in r.stdout
          and "Traceback" not in r.stdout + r.stderr,
          "rc=%d out=%r" % (r.returncode, (r.stdout or "").strip()[-180:]))

    # P1301：占住 4246，跑 preflight-only；提示带命令 + --allow-busy 可继续
    sock = None
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("127.0.0.1", 4246))
        sock.listen(1)
        base_code = (
            "import sys; sys.path.insert(0, r'%s'); import playthrough_gate as P; "
            "P.busy_neighbours = lambda: []; "
            "sys.argv = ['playthrough_gate.py', '--url', %r, '--preflight-only', "
            "'--gate-ports', '4245-4248']; sys.exit(P.main())" % (str(HERE), URL)
        )
        r1 = _py(base_code)
        out1 = (r1.stdout or "") + (r1.stderr or "")
        check("p1301_port_commands",
              r1.returncode == 4
              and "Get-NetTCPConnection -LocalPort 4246 -State Listen" in out1
              and "Stop-Process" in out1 and "--allow-busy" in out1,
              "rc=%d out=%r" % (r1.returncode, out1.strip()[-240:]))
        code2 = base_code.replace("'--gate-ports', '4245-4248']", "'--gate-ports', '4245-4248', '--allow-busy']")
        r2 = _py(code2)
        out2 = (r2.stdout or "") + (r2.stderr or "")
        check("p1301_allow_busy",
              r2.returncode == 0 and "--allow-busy" in out2 and "只做自检" in out2,
              "rc=%d out=%r" % (r2.returncode, out2.strip()[-220:]))
    except Exception as exc:  # noqa: BLE001
        check("p1301_port_commands", False, "异常: %s: %s" % (type(exc).__name__, exc))
        check("p1301_allow_busy", False, "未跑")
    finally:
        if sock is not None:
            try:
                sock.close()
            except Exception:
                pass

    check("s_mb71_test_present",
          (GAME / "tools" / "mb71.test.ts").exists()
          and (GAME / "tools" / "mb71.test.ts").read_text(encoding="utf-8").count("it(") >= 2,
          "mb71.test.ts 例数=%d" % (GAME / "tools" / "mb71.test.ts").read_text(encoding="utf-8").count("it("))

    ok_all = all(r["ok"] for r in ROWS)
    payload = {"url": URL, "ok": ok_all, "rows": ROWS}
    (EVID / "mb71-probe.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n%d/%d PASS  %s" % (sum(1 for r in ROWS if r["ok"]), len(ROWS), "" if ok_all else "—— 有红"), flush=True)
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
