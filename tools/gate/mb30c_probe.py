# -*- coding: utf-8 -*-
"""批 MB30′ · W3 探针（P1011 真界面塞 id / P1012 夹具 sha 进单测 / P1013 旧实现编译缓存）。

一、P1011「真界面点出事件，正文里不出现 id」：
    把 `window.__laoyou.state.events.queue` 造出四种条目，逼出打烊单的「约好的账」那一行，
    读 `[data-day-note]` 的**真实文案**：
      · 已知 id（npc_chen）        ⇒ 「隔壁陈姨」，且正文里一个下划线 id 都没有；
      · 未知 id（fu_night_crowd）  ⇒ 「一位熟客」；
      · 句中夹 id（note 里写句子）⇒ 「明天 隔壁陈姨 来」（旧实现只在整串 id 上翻，这一条会漏）；
      · 驼峰 id（npcChen）        ⇒ 今天会原样漏出来 —— 这一条**记成读数**（P1027），
        同时用它当**检测器灵敏度对照**：探针必须能看见漏，否则「没漏」就可能是瞎的。

二、P1012「夹具 sha 进单测」：单测里的 `FIXTURE_SHA256` 必须等于**从测试文件里抠出来的**
    夹具（还原模板转义后）的 sha256 —— 常量与文件对不上就红。

三、P1013「旧实现编译缓存」：清掉 `game/.tmp_oldimpl` 跑一遍（冷），再跑一遍（热），
    第二次不许重写产物文件（mtime 不变）—— 这就是「不重复编译」的机器读数。

四、越界：`probe_owner_check.judge` 过一遍代码面改动；本窗不许碰 `game/src/**`。

跑法：
    python -X utf8 tools/gate/mb30c_probe.py --url http://localhost:4251/
退出码：全绿 0，有红 1。证据落 game/data/evidence/mb30-2026-12-12/w3-*。
"""
import argparse
import hashlib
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
EVID = os.path.join(GAME, "data", "evidence", "mb30-2026-12-12")
sys.path.insert(0, HERE)

import probe_owner_check as _OWN          # noqa: E402  归属表 + judge()
import mb26c_probe as _C                  # noqa: E402  复用 boot / set_report / rep / qid / READ_NOTE
import mb27c_probe as _P                  # noqa: E402  复用 TODAY

from playwright.sync_api import sync_playwright  # noqa: E402
# --- 看门狗（P1055）：一支卡死不许静默挂住整批，详见 probe_watchdog.py ---
import probe_watchdog  # noqa: E402
if __name__ == "__main__":
    probe_watchdog.arm("mb30c")

WINDOW = "W3"
OWN = (
    "game/tools/mb28_old.test.ts",
    "game/tools/mb30c.test.ts",
    "game/tools/old-impl-cache.ts",
    "tools/gate/mb30c_probe.py",
    "tools/gate/OWNERS.md",
)
DROP = ("game/data/evidence/", ".tmp_", "docs/", "tools/gate/", "game/tools/")

OLD_TEST = os.path.join(GAME, "tools", "mb28_old.test.ts")
CACHE_TS = os.path.join(GAME, "tools", "mb30c.test.ts")
IMPL_TS = os.path.join(GAME, "tools", "old-impl-cache.ts")
CACHE_ROOT = os.path.join(GAME, ".tmp_oldimpl")
TODAY = _P.TODAY                       # 159 = 5 月 10 日

# 本批三窗对 `game/src/**` 的归属（W1 界面量尺 / W2 老档迁移 / W3 一条都不许动）。
# 单树作业，git 分不出「谁改的」，所以判据是「src 改动必须落在前两窗的声明里，W3 一条没有」。
PRODUCT_OWNERSHIP = {
    "game/src/ui/hud.responsive.css": "W1",
    "game/src/ui/hud.css": "W1",
    "game/src/sim/events.ts": "W2",
    "game/src/sim/save.ts": "W2",
    "game/src/sim/state.ts": "W2",
    "game/src/ui/panels.ts": "W2",
    "game/src/ui/panels/ledger.ts": "W2",
}

# 正文里的「id 形状」：和下划线 id 的识别口径一致（mb26c 的 ID_RE）
ID_RE = re.compile(r"[A-Za-z]+_[A-Za-z0-9_]+")
# 驼峰 id：今天 implementation 会原样漏出来（P1027），这里只当「探针能看见漏」的对照
CAMEL_RE = re.compile(r"\bnpc[A-Z][A-Za-z0-9]*")

checks = {}
detail = {}


def ok(name, cond, note=""):
    checks[name] = bool(cond)
    print(("  PASS  " if cond else "  FAIL  ") + name + ("  | " + note if note else ""))


def read(path):
    with io.open(path, encoding="utf-8") as fh:
        return fh.read()


def sha256_text(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def fixture_raw():
    """从 mb28_old.test.ts 里抠夹具原文（与单测/老探针同一条正则）"""
    m = re.search(r"const OLD_PEOPLE_SRC = String\.raw`([\s\S]*?)`;", read(OLD_TEST))
    return m.group(1) if m else None


def fixture_norm():
    raw = fixture_raw()
    return None if raw is None else raw.replace("\\`", "`")


def sha_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


# ───────────────────────── 静态判据 ─────────────────────────
def source_checks():
    impl = read(IMPL_TS) if os.path.exists(IMPL_TS) else ""
    test = read(OLD_TEST) if os.path.exists(OLD_TEST) else ""

    ok("s_cache_module",
       bool(impl) and "sha256" in impl and ".tmp_oldimpl" in impl
       and "compileTsWithCache" in impl and "existsSync(outFile)" in impl,
       "old-impl-cache.ts 在，且按 sha256 落 .tmp_oldimpl、命中先看产物文件")

    ok("s_test_delegates",
       "./old-impl-cache" in test and "compileTsWithCache(OLD_PEOPLE_SRC" in test
       and "execFileSync" not in test and "TSC_BIN" not in test,
       "mb28_old.test.ts 已改为调缓存模块，自己不再起 tsc")

    # 夹具 + 参数都进键：源码变了键就变（判据没降）
    keyf = impl.split("export function oldImplCacheKey", 1)[-1].split("}", 1)[0] if impl else ""
    ok("s_key_tracks_source",
       "createHash" in keyf and "update(src" in keyf and "args.join" in keyf,
       "缓存键 = sha256(源码 + tsc 参数)，两头都在键里")

    # P1012：单测里的常量必须等于夹具真的 sha256
    norm = fixture_norm()
    const = None
    if os.path.exists(CACHE_TS):
        m = re.search(r'FIXTURE_SHA256\s*=\s*"([0-9a-f]{64})"', read(CACHE_TS))
        const = m.group(1) if m else None
    actual = sha256_text(norm) if norm is not None else None
    ok("s_fixture_sha_pinned",
       bool(const and actual and const == actual),
       "夹具 sha256=%s｜单测常量=%s" % ((actual or "?")[:12], (const or "?")[:12]))

    ok("s_fixture_still_68_lines",
       norm is not None and len(norm.rstrip("\n").split("\n")) == 68,
       "夹具仍是 68 行旧版原文")

    # 本窗禁改产品代码：src 改动必须落在 W1/W2 的声明里，W3 名下一律为空
    rc, out, _ = _C.git("diff", "--name-only", "HEAD")
    rc2, out2, _ = _C.git("ls-files", "--others", "--exclude-standard")
    changed = [ln.strip().replace("\\", "/") for ln in (out + "\n" + out2).splitlines() if ln.strip()]
    src_touched = sorted(p for p in changed if p.startswith("game/src/"))
    unclaimed = [p for p in src_touched if p not in PRODUCT_OWNERSHIP]
    mine = sorted(p for p in src_touched if PRODUCT_OWNERSHIP.get(p) == "W3")
    ok("s_no_product_code", not unclaimed and not mine,
       "src 改动 %d 条全在 W1/W2 声明内（%s），W3 名下 0 条"
       % (len(src_touched),
          ", ".join(sorted({PRODUCT_OWNERSHIP[p] for p in src_touched if p in PRODUCT_OWNERSHIP})) or "无")
       if (not unclaimed and not mine)
       else "越界：" + ", ".join((unclaimed + mine)[:5]))


def scope_checks():
    paths = set()
    for args in (("diff", "--name-only"), ("diff", "--name-only", "--cached"),
                 ("ls-files", "--others", "--exclude-standard")):
        rc, out, _ = _C.git(*args)
        if rc != 0:
            continue
        for ln in out.splitlines():
            if ln.strip():
                paths.add(ln.strip().replace("\\", "/"))
    code = sorted(p for p in paths
                  if p.startswith(("game/src/", "game/tools/", "tools/gate/")))
    bad, notes, kinds = _OWN.judge(code, own=OWN, drop=DROP, window=None)
    ok("i_scope", not bad,
       "代码面改动 %d 条（%s）%s"
       % (len(code), _OWN.kinds_text(kinds),
          "" if not bad else "；越界：" + " | ".join(notes[:4])))


# ───────────────────────── 单测 + 缓存冷热 ─────────────────────────
def run_vitest(paths, timeout=600):
    """跑指定测试文件，返回 (rc, 输出, 秒)。"""
    t0 = time.time()
    cmd = [os.path.join(GAME, "node_modules", ".bin", "vitest.cmd"), "run",
           "--no-file-parallelism"] + paths
    proc = subprocess.run(cmd, cwd=GAME, capture_output=True, timeout=timeout)
    out = (proc.stdout or b"").decode("utf-8", "replace") + (proc.stderr or b"").decode("utf-8", "replace")
    return proc.returncode, out, round(time.time() - t0, 2)


def cache_files():
    out = []
    for base, _dirs, files in os.walk(CACHE_ROOT):
        for f in files:
            if f.endswith(".js"):
                out.append(os.path.join(base, f))
    return sorted(out)


def cache_checks():
    # 冷跑：清掉产物目录，本次必须重建
    if os.path.isdir(CACHE_ROOT):
        for p in cache_files():
            os.remove(p)
    rc, out, secs = run_vitest(["tools/mb28_old.test.ts"])
    passed = re.search(r"Tests\s+(\d+) passed", out)
    cold_files = cache_files()
    detail["cold"] = {"rc": rc, "secs": secs, "files": len(cold_files),
                      "passed": int(passed.group(1)) if passed else None}
    ok("s_test_cold_pass", rc == 0 and passed is not None and int(passed.group(1)) >= 8,
       "冷跑 rc=%d，%s passed，%.2fs" % (rc, passed.group(1) if passed else "?", secs))
    ok("s_cold_writes_cache", len(cold_files) >= 1,
       "冷跑后产物 %d 份：%s" % (len(cold_files), ", ".join(os.path.basename(p) for p in cold_files[:3])))

    # 热跑：产物文件不许被重写（mtime 不变 = 没重编）
    before = {p: os.path.getmtime(p) for p in cold_files}
    rc2, out2, secs2 = run_vitest(["tools/mb28_old.test.ts"])
    after = {p: os.path.getmtime(p) for p in cache_files()}
    rewrote = [os.path.basename(p) for p in before if after.get(p) != before[p]]
    detail["warm"] = {"rc": rc2, "secs": secs2, "rewrote": rewrote}
    ok("s_warm_reuses_cache", rc2 == 0 and not rewrote,
       "热跑 rc=%d，%.2fs，产物被重写的 %d 份" % (rc2, secs2, len(rewrote)))

    # 三条单测一起过
    rc3, out3, secs3 = run_vitest([
        "tools/mb30c.test.ts", "tools/mb28_old.test.ts", "tools/mb27.test.ts"])
    passed3 = re.search(r"Tests\s+(\d+) passed", out3)
    files3 = re.search(r"Test Files\s+(\d+) passed", out3)
    detail["suite"] = {"rc": rc3, "secs": secs3,
                       "tests": int(passed3.group(1)) if passed3 else None,
                       "files": int(files3.group(1)) if files3 else None}
    ok("g_tests", rc3 == 0 and passed3 is not None and int(passed3.group(1)) >= 8,
       "rc=%d，%s files / %s tests passed，%.2fs"
       % (rc3, files3.group(1) if files3 else "?", passed3.group(1) if passed3 else "?", secs3))
    if rc3 != 0:
        print(out3[-2500:])


# ───────────────────────── 真界面（P1011） ─────────────────────────
def queue_case():
    """四种队列条目：已知 id / 未知 id / 句中夹 id / 驼峰 id"""
    return [
        _C.qid(TODAY + 1, "npc_chen"),
        _C.qid(TODAY + 1, "vendor_ghost_42"),     # 事件表里没有：只能退兜底
        {"day": TODAY + 2, "id": "probe_inline", "note": "明天 npc_chen 来"},
        _C.qid(TODAY + 3, "npcChen"),
    ]


def runtime_checks(pg):
    _C.boot(pg)
    note = _C.set_report(pg, 5, 10, queue_case()) or {}
    txt = (note.get("text") or "")
    detail["note"] = txt
    pg.screenshot(path=os.path.join(EVID, "w3-daynote-person-ids.png"))

    ok("r_a_known_id_speaks",
       "隔壁陈姨" in txt and "npc_chen" not in txt,
       "已知 id 翻成人话")
    ok("r_b_unknown_id_fallback",
       "一位熟客" in txt and "vendor_ghost_42" not in txt,
       "未知 id 退兜底，不把变量名印上屏")
    ok("r_c_inline_id_translated",
       "明天 隔壁陈姨 来" in txt,
       "句中夹 id 也翻（旧实现只认整串，这一条会漏）")
    leaks = ID_RE.findall(txt)
    ok("r_d_no_underscore_id_on_screen", not leaks,
       "正文无下划线 id" if not leaks else "漏出：" + ", ".join(sorted(set(leaks))[:5]))

    # 灵敏度对照：驼峰 id 今天确实会漏（P1027），但探针必须看得见它
    camel = CAMEL_RE.findall(txt)
    detail["camel_leak"] = sorted(set(camel))
    ok("r_e_detector_sensitivity",
       bool(camel),
       "驼峰 id 今天原样漏出（记为 P1027），检测器能看见：%s" % ", ".join(sorted(set(camel))[:3]))

    # 打烊单不是空白卡：确认它真的开着、且带「约好的账」
    ok("r_f_report_really_open",
       note.get("open") is True and "约好的账" in txt,
       "打烊单开着，读到的就是『约好的账』那一行")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4251/")
    ap.add_argument("--no-scope", action="store_true", help="跨批复跑时跳过归属自检（工作树属于别的批次，s_no_product_code 必然误报）")
    args = ap.parse_args()
    os.makedirs(EVID, exist_ok=True)

    print("== 静态判据")
    source_checks()
    if args.no_scope:
        # 批 MB35′ 收口：本探针被当作「老批回归」复跑时，工作树里是别的批次的 src 改动，
        # s_no_product_code 与它无关，会必然误报（MB35′ 收口踩到，记 P1067）。
        print("SKIP scope_checks · 跨批复跑（工作树不属于本批），归属自检见本批当次回执")
    else:
        scope_checks()
    print("== 单测 + 编译缓存")
    cache_checks()

    print("== 真界面：" + args.url)
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(args.url, wait_until="networkidle")
        page.evaluate("() => { localStorage.clear(); location.reload(); }")
        page.wait_for_timeout(1200)
        runtime_checks(page)
        browser.close()
    ok("no_pageerror", not errors, "无 pageerror" if not errors else str(errors[:2]))

    total = len(checks)
    passed = sum(1 for v in checks.values() if v)
    summary = {"passed": passed, "total": total,
               "failed": [k for k, v in checks.items() if not v],
               "detail": detail}
    with io.open(os.path.join(EVID, "probe-mb30c.json"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps(summary, ensure_ascii=False, indent=2))
    print("\n%d/%d 项通过%s" % (passed, total,
                            "" if passed == total else "；红：" + ", ".join(summary["failed"])))
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
