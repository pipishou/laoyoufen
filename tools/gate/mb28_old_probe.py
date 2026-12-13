# -*- coding: utf-8 -*-
"""批 MB28′ 探针：P1001 —— 把旧实现真的跑一遍，让同一套断言在它身上变红。

用法：
    python -X utf8 tools/gate/mb28_old_probe.py --url http://localhost:4247/

判据分六段（全部 true 才算过）：
  A 夹具是真的旧版：与 git show ef2f2f5~1:game/src/data/people.ts 逐行一致；夹具里没有 INLINE_ID
  B 旧实现真的跑起来了：两文件 vitest rc=0、24 passed、旧实现读数里 4 条 RED + 4 条 same
  C 判别力：把 INLINE_ID 临时换成 /(?!)/g（等于退回「句中 id 原样返回」）⇒ 同一套断言必须红 ⇒ 还原
  D 没加依赖：package.json 里没有 esbuild；package.json / package-lock.json 没被改
  E 改动面：git status 里只有本批认领的文件
  F 真界面：dev server 上 /src/data/people.ts 的转换产物里有 INLINE_ID（新实现真的在跑）

只读源码与跑测试；不写存档字段、不动经济。
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mb25b_probe as M  # noqa: E402  复用 ROOT/GAME
import probe_owner_check as _OWN  # noqa: E402  归属表 + judge()（P995 唯一口径）
# --- 看门狗（P1055）：一支卡死不许静默挂住整批，详见 probe_watchdog.py ---
import probe_watchdog  # noqa: E402
if __name__ == "__main__":
    probe_watchdog.arm("mb28_old")

ROOT = M.ROOT
GAME = M.GAME
PEOPLE_TS = os.path.join(GAME, "src", "data", "people.ts")
TEST_TS = os.path.join(GAME, "tools", "mb28_old.test.ts")
EVID = os.path.join(GAME, "data", "evidence", "mb28-2026-12-12")
RESULTS = []
BASE_REV = "ef2f2f5~1"


def add(name, ok, note=""):
    RESULTS.append({"name": name, "ok": bool(ok), "note": str(note)})
    print("%-34s %s %s" % (name, "PASS" if ok else "FAIL", note))
    return ok


def sha(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def fixture_src():
    # 模板字符串的反引号在源文件里就是普通字符；这里用 chr(96) 拼，读起来不扎眼
    bt = chr(96)
    text = M.read(TEST_TS)
    m = re.search("const OLD_PEOPLE_SRC = String\\.raw" + bt + "(.*?)" + bt + ";", text, re.S)
    return m.group(1) if m else ""


def git_show_old():
    r = subprocess.run(["git", "show", BASE_REV + ":game/src/data/people.ts"],
                       cwd=ROOT, capture_output=True)
    return r.stdout.decode("utf-8", "replace")


def run_tests(paths):
    cmd = [os.path.join(GAME, "node_modules", ".bin", "vitest.cmd"), "run",
           "--no-file-parallelism"] + paths
    r = subprocess.run(cmd, cwd=GAME, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", shell=True, timeout=900)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


# ---------------------------------------------------------------- A 夹具
def part_a():
    old = git_show_old()
    fix = fixture_src()
    def norm(s):
        # String.raw 里反引号必须写成 \` 才不会截断模板 —— 读出夹具后把这层转义去掉再比，
        # 比的仍是「注释里那几个反引号之外，一个字都没动」。
        s = s.replace("\\" + chr(96), chr(96))
        return [ln.rstrip() for ln in s.replace("\r\n", "\n").split("\n") if ln.strip() != ""]
    same = bool(fix) and norm(old) == norm(fix)
    add("a_fixture_is_old", same,
        "夹具 %d 行 vs git show %d 行，逐行%s一致（模板转义已归一）" % (len(norm(fix)), len(norm(old)), "" if same else "不"))
    add("a_fixture_has_no_inline_id", "INLINE_ID" not in fix and "PERSON_FALLBACK" in fix,
        "旧版没有句中 id 那一段（整串查表 + 兜底）")


# ---------------------------------------------------------------- B 真跑
def part_b():
    rc, out = run_tests(["tools/mb28_old.test.ts", "tools/mb27.test.ts"])
    passed = re.search(r"Tests\s+(\d+) passed", out)
    n = int(passed.group(1)) if passed else 0
    add("a_old_runs", rc == 0 and n >= 24, "rc=%d，%d passed" % (rc, n))
    new_ok = re.search(r"tools/mb28_old\.test\.ts \((\d+) tests?\)", out)
    add("b_new_passes", bool(new_ok) and "failed" not in out.split("Duration")[0],
        "新实现在同一套断言下全过（mb28_old %s 例）" % (new_ok.group(1) if new_ok else "?"))
    red = len(re.findall(r"^RED ", out, re.M))
    same = len(re.findall(r"^same ", out, re.M))
    add("b_four_red", red == 4, "旧实现在句中 id 那 4 条上真红")
    add("c_same_four", same == 4, "P980 已做对的老口径 4 条逐字相同（没把老行为改坏）")
    return out


# ---------------------------------------------------------------- C 判别力
def part_c():
    original = open(PEOPLE_TS, "rb").read()
    before = hashlib.sha256(original).hexdigest()
    text = original.decode("utf-8")
    mutated = re.sub(r"const INLINE_ID = /.*?/g;", "const INLINE_ID = /(?!)/g;", text, count=1)
    if mutated == text:
        add("d_discriminative", False, "没找到 INLINE_ID 那一行，无法注入")
        return
    ok = False
    note = ""
    try:
        with open(PEOPLE_TS, "wb") as fh:
            fh.write(mutated.encode("utf-8"))
        rc, out = run_tests(["tools/mb28_old.test.ts"])
        ok = rc != 0 and "failed" in out
        note = "注入后 rc=%d，%s" % (rc, "断言变红" if ok else "仍然绿（判别力为假）")
    finally:
        with open(PEOPLE_TS, "wb") as fh:
            fh.write(original)
    add("d_discriminative", ok, note)
    add("e_restored", sha(PEOPLE_TS) == before, "people.ts 逐字节还原（sha 一致）")


# ---------------------------------------------------------------- D 依赖
def part_d():
    pkg = M.read(os.path.join(GAME, "package.json"))
    add("d_no_esbuild_dep", '"esbuild"' not in pkg, "package.json 里没有新增 esbuild")
    r = subprocess.run(["git", "status", "--porcelain", "game/package.json", "game/package-lock.json"],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    add("d_lock_untouched", (r.stdout or "").strip() == "", "package.json / 锁文件没被改")


# ---------------------------------------------------------------- E 改动面
CLAIMED = ["game/tools/mb28_old.test.ts", "tools/gate/mb28_old_probe.py",
           "tools/gate/mb28_old_build.mjs", "game/src/data/people.ts",
           "game/data/evidence/mb28-2026-12-12", "docs/", ".junshi/handoff/fork51-DELIVER.md"]

# 批 MB30′ 起是**一条树、三窗并作**（W1 量尺 / W2 老档 / W3 本窗），git 分不出谁改的，
# 所以认领面取三窗声明的并集；判据仍然咬「代码面里出现表外路径」。
# 归属的口径不在本文件里另立一套 —— 走 OWNERS.md 的 `judge()`（P995 立的唯一口径）。
BATCH_OWN = tuple(CLAIMED) + (
    "game/tools/mb30.test.ts", "game/tools/mb30b.test.ts", "game/tools/mb30c.test.ts",
    "game/tools/old-impl-cache.ts",
    "tools/gate/mb30_probe.py", "tools/gate/mb30b_probe.py", "tools/gate/mb30c_probe.py",
    "game/src/ui/hud.responsive.css", "game/src/ui/hud.css",
    "game/src/sim/events.ts", "game/src/sim/save.ts", "game/src/sim/state.ts",
    "game/src/ui/panels.ts", "game/src/ui/panels/ledger.ts",
)
CODE_PREFIXES = ("game/src/", "game/tools/", "tools/gate/")


def part_e():
    r = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT,
                       capture_output=True, text=True, encoding="utf-8")
    rows = [ln[3:].strip().strip('"') for ln in (r.stdout or "").splitlines() if ln.strip()]
    code = [p.replace("\\", "/") for p in rows if p.replace("\\", "/").startswith(CODE_PREFIXES)]
    bad, notes, kinds = _OWN.judge(code, own=BATCH_OWN, drop=(), window=None)
    add("e_scope", not bad, "改动 %d 项（代码面 %d 项：%s），认领外 %d 项%s"
        % (len(rows), len(code), _OWN.kinds_text(kinds), len(bad),
           ("：" + " | ".join(notes[:5])) if bad else ""))


# ---------------------------------------------------------------- F 真界面
def part_f(url):
    if not url:
        add("f_dev_serves_new_impl", False, "没给 --url，无法验 dev server 上的转换产物")
        return
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/src/data/people.ts", timeout=20) as fh:
            body = fh.read().decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001
        add("f_dev_serves_new_impl", False, "取 %s 失败：%s" % (url, exc))
        return
    add("f_dev_serves_new_impl", "INLINE_ID" in body and "PERSON_FALLBACK" in body,
        "dev server 转换产物 %d 字，含 INLINE_ID（新实现真的在跑）" % len(body))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="")
    args = ap.parse_args()
    part_a()
    part_b()
    part_c()
    part_d()
    part_e()
    part_f(args.url)
    out_dir = os.path.join(EVID, "mb28_old_probe")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "probe.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"url": args.url, "results": RESULTS}, fh, ensure_ascii=False, indent=2)
    bad = [r["name"] for r in RESULTS if not r["ok"]]
    print("\n%d/%d true" % (len(RESULTS) - len(bad), len(RESULTS)))
    if bad:
        print("FAILED: " + ", ".join(bad))
    print("证据：" + path)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
