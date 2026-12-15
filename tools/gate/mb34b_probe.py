# -*- coding: utf-8 -*-
"""批 MB34b（P1069 ①）· 建树指纹探针 —— 把「验空」变成「验对」。

八项判据（任务书 §二·4 + 验收追加）：
  a_dev_reports_branch      dev（4247）读到的 build.branch == 本批分支名
  b_dev_reports_sha         dev 的 build.sha == 本树 `git rev-parse --short=8 HEAD`
  c_preview_matches_dev     build 后 preview（4246）读到的 sha 与 dev 一致（同一次构建）
  c_curl_recognizes_tree    不经浏览器、两条 curl 就认得出这棵树：
                              dev `/src/main.ts` 含 `"branch":"<本批分支>"`；
                              preview `/assets/index-*.js` 含同一个 branch
  d_wrong_branch_red        判别力自证：期望故意写错，assert_tree 必须返回 False（红样落证据）
  e_no_abs_path_in_bundle   game/dist 下**全部文本文件**扫机器路径零命中（指纹里只许四个字段）
  f_gate_still_green        debug_exit_gate / copy_gate 仍 ok（新字段没把它们弄红）
  g_no_unreplaced_token     dev 侧 `__BUILD_INFO__` 残留 0 次（P1074：Vite 8 dev 不替换 define）

关于不加第五字段 `slug`（验收裁定）：slug 是「批次名」，只在这一批有效、下一批就得改；
branch + sha 是 git 自己维护的长期事实，探针与门都能长期复用。所以判据只认 branch/sha。

前置：`npm run -s build` 已跑过、`npx vite preview --port 4246 --strictPort` 已起。
用法：
    python -X utf8 tools/gate/mb34b_probe.py --url http://localhost:4247/ --preview http://localhost:4246/
"""
import argparse
import io
import json
import os
import re
import subprocess
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
DIST = os.path.join(GAME, "dist")
EVID = os.path.join(GAME, "data", "evidence", "mb34b-2026-12-13")
sys.path.insert(0, HERE)

from playwright.sync_api import sync_playwright  # noqa: E402
import probe_tree  # noqa: E402
import probe_watchdog  # noqa: E402

if __name__ == "__main__":
    probe_watchdog.arm("mb34b")

# P1076：探针里「本批分支名」不能写死 —— 合进 main 后分支就叫 main，
# 写死会让收口首跑必红（2026-12-14 实测，同族问题已第三次）。
# 期望值来源优先级：环境变量 LAOYOU_EXPECT_BRANCH > 本树 `git rev-parse --abbrev-ref HEAD`。
def _expect_branch():
    env = os.environ.get("LAOYOU_EXPECT_BRANCH", "").strip()
    if env:
        return env
    try:
        p = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"],
                           cwd=ROOT, capture_output=True, text=True)
        name = (p.stdout or "").strip()
        if p.returncode == 0 and name and name != "HEAD":
            return name
    except Exception:
        pass
    return "batch/mb34b-buildtree"  # 兜底：本批开工时的分支名（无 git 时才用）


BRANCH = _expect_branch()
# 机器路径的三种写法：盘符、本仓库目录名、类 unix 家目录
ABS = ("D:\\", "项目\\REA", "/home/", "D:/", "C:\\Users")

checks = {}
detail = {}


def ok(name, cond, note=""):
    checks[name] = bool(cond)
    detail[name] = note
    print("%s %s%s" % ("PASS" if cond else "FAIL", name, ("  · " + note) if note else ""), flush=True)


def boot(pg, url):
    pg.goto(url, wait_until="load")
    # 批 MB50' 起：新档首屏要等玩家第一次点按才拉 Phaser（canvas 随之出现）；探针模拟这次交互信号。
    pg.evaluate("window.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))")
    pg.wait_for_selector("#game canvas", timeout=20000)
    pg.wait_for_function("() => !!(window.__laoyou && window.__laoyou.build)", timeout=15000)
    pg.wait_for_timeout(300)


def scan_dist():
    """返回 (命中列表, 扫了几个文件)。**dist 下全部文件**都扫（png/woff2 也扫）。

    为什么不按扩展名挑：验收指出「0 命中比命中更可疑」—— 路径若藏进 PNG 的 tEXt 块、
    woff2 的元数据或 sw.js 的缓存清单，按扩展名过滤就漏了。这里一律按文本读
    （`errors="ignore"`），代价是几十毫秒，收益是 N 不再只有 5 个。
    """
    hits, n = [], 0
    if not os.path.isdir(DIST):
        return None, 0
    for base, _, names in os.walk(DIST):
        for fn in names:
            p = os.path.join(base, fn)
            n += 1
            try:
                with io.open(p, encoding="utf-8", errors="ignore") as f:
                    src = f.read()
            except Exception:
                continue
            for pat in ABS:
                i = src.find(pat)
                if i >= 0:
                    hits.append("%s ← %r" % (os.path.relpath(p, ROOT).replace("\\", "/"), src[max(0, i - 24):i + 40]))
    return hits, n


def run_gate(rel):
    p = subprocess.run([sys.executable, "-X", "utf8", os.path.join(ROOT, "tools", "gate", rel)],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    tail = [ln for ln in (p.stdout or "").strip().splitlines() if ln.strip()][-2:]
    return p.returncode == 0, "exit=%d · %s" % (p.returncode, " | ".join(tail))


def fetch(url):
    """取原始字节再解码：curl 能看到的，这里也要看到（不经 Vite 的任何变换）。"""
    with urllib.request.urlopen(url, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def count_src_token():
    """统计本树源码里 `__BUILD_INFO__` 的出现次数：声明 1 + 使用 1 = 2 是预期。"""
    p = os.path.join(GAME, "src", "main.ts")
    with io.open(p, encoding="utf-8") as f:
        return f.read().count("__BUILD_INFO__")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4247/")
    ap.add_argument("--preview", default="http://localhost:4246/")
    args = ap.parse_args()
    os.makedirs(EVID, exist_ok=True)
    head = probe_tree.head_of()
    print("本树 HEAD=%s · 期望 branch=%s" % (head, BRANCH), flush=True)

    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        boot(pg, args.url)
        dev = probe_tree.read_build(pg) or {}
        ok("a_dev_reports_branch", dev.get("branch") == BRANCH,
           "branch=%r sha=%r dirty=%r builtAt=%r" % (dev.get("branch"), dev.get("sha"), dev.get("dirty"), dev.get("builtAt")))
        ok("b_dev_reports_sha", dev.get("sha") == head, "dev.sha=%r · 本树 HEAD=%r" % (dev.get("sha"), head))

        # d：判别力自证 —— 期望故意写错，必须红（红样原文存证据）
        got, why = probe_tree.assert_tree(pg, expect_branch="batch/not-this-one")
        ok("d_wrong_branch_red", got is False, "故意写错期望 ⇒ ok=%s · %s" % (got, why))
        detail["d_red_sample"] = why

        # c：preview 与 dev 同一次构建
        pg2 = b.new_page()
        boot(pg2, args.preview)
        prev = probe_tree.read_build(pg2) or {}
        ok("c_preview_matches_dev",
           bool(dev.get("sha")) and dev.get("sha") == prev.get("sha") and dev.get("sha") != "unknown",
           "dev=%r preview=%r" % (dev.get("sha"), prev.get("sha")))
        b.close()

    # c2：不经浏览器 —— 两条 curl 就要认得出这棵树（dev 源码流 + preview 产物包）
    want = '"branch":"%s"' % BRANCH
    try:
        dev_src = fetch(args.url.rstrip("/") + "/src/main.ts")
        has_dev = want in dev_src
    except Exception as e:  # noqa: BLE001
        dev_src, has_dev = "", False
        detail["c_curl_dev_err"] = str(e)
    try:
        root_html = fetch(args.preview.rstrip("/") + "/")
        m = re.search(r'src="([^"]*assets/[^"]+\.js)"', root_html)
        bundle = fetch(args.preview.rstrip("/") + "/" + (m.group(1).lstrip("./") if m else "MISSING"))
        has_prev = BRANCH in bundle
    except Exception as e:  # noqa: BLE001
        bundle, has_prev = "", False
        detail["c_curl_preview_err"] = str(e)
    ok("c_curl_recognizes_tree", has_dev and has_prev,
       "dev /src/main.ts 含 %s ⇒ %s ‖ preview bundle 含 branch ⇒ %s" % (want, has_dev, has_prev))

    # g：P1074 —— dev 期文本替换必须彻底（源里 2 处：declare 1 + 使用 1；替换后 0 残留）
    try:
        left = fetch(args.url.rstrip("/") + "/src/main.ts").count("__BUILD_INFO__")
    except Exception:  # noqa: BLE001
        left = -1
    ok("g_no_unreplaced_token", left == 0, "dev 残留 %d 次 · 源码 %d 次（应 2：声明 1 + 使用 1）" % (left, count_src_token()))

    hits, n = scan_dist()
    ok("e_no_abs_path_in_bundle", hits == [], "扫 dist 全部 %d 个文件（含 png/woff2），命中 %d 处%s" % (n, len(hits or []), ("：" + " ; ".join((hits or [])[:3])) if hits else ""))

    g1, w1 = run_gate("debug_exit_gate.py")
    g2, w2 = run_gate("copy_gate.py")
    ok("f_gate_still_green", g1 and g2, "debug_exit: %s ‖ copy: %s" % (w1, w2))

    with io.open(os.path.join(EVID, "mb34b-probe.json"), "w", encoding="utf-8") as f:
        json.dump({"checks": checks, "detail": detail, "head": head, "branch": BRANCH}, f, ensure_ascii=False, indent=2)

    bad = [k for k, v in checks.items() if not v]
    print("\n%d 项 · %d 过 · %d 红" % (len(checks), len(checks) - len(bad), len(bad)))
    if bad:
        print("红：" + ", ".join(bad))
    print("mb34b_probe %d/%d" % (len(checks) - len(bad), len(checks)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
