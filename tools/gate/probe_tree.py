# -*- coding: utf-8 -*-
"""读页面 `__laoyou.build`，回答「我连的是不是我以为的那棵树」（P1069 ① · 批 MB34b）。

口径：build 缺失、或字段仍是 `unknown`（打包机没 git 的降级）⇒ 记 **S2**（ok=True 且
detail 带 S2 前缀）——放过「不知道」，绝不把「不知道」当「对」。只有实到值明确且与期望
不符才红，红样必带三样：期望 / 实到 / 本树 HEAD。
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = "() => (window.__laoyou && window.__laoyou.build) || null"
UNK = (None, "", "unknown")


def head_of():
    """探针自己这棵树的 HEAD 短 sha（与页面那棵不一致时，它就是线索）。"""
    try:
        out = subprocess.check_output(
            ["git", "-C", ROOT, "rev-parse", "--short=8", "HEAD"], stderr=subprocess.DEVNULL
        )
        return out.decode("utf-8", "replace").strip() or "unknown"
    except Exception:
        return "unknown"


def read_build(pg):
    return pg.evaluate(JS)


def assert_tree(pg, expect_branch=None, expect_sha=None, allow=UNK):
    b, head = read_build(pg), head_of()
    want = expect_branch if expect_sha is None else "%s/%s" % (expect_branch, expect_sha)
    if not b or "branch" not in b:
        return False, "缺字段 · 期望 %s · 本树 HEAD %s" % (want, head)
    got, sha = b.get("branch"), b.get("sha")
    tail = "实到 %s/%s · 本树 HEAD %s" % (got, sha, head)
    if got in allow or sha in allow:
        return True, "S2 降级（不知道，不算对）· 期望 %s · %s" % (want, tail)
    for exp, act in ((expect_branch, got), (expect_sha, sha)):
        if exp is not None and act != exp:
            return False, "期望 %s · %s" % (want, tail)
    return True, "期望 %s · %s" % (want, tail)


def expected_branch(cwd=None):
    """期望分支从哪来（批 MB34c）：环境变量 > 探针 cwd 里的 git > None。

    返回 `(分支名或 None, 来源)`。来源三档写进 detail，出问题一眼看出「谁给的期望」：
    `env`（LAOYOU_EXPECT_BRANCH 显式指定）/ `git`（探针在自己 cwd 里问到的）/ `none`（都没有）。
    不给默认值、不猜 main —— 猜错了会把「连错树」判成绿。
    """
    env = (os.environ.get("LAOYOU_EXPECT_BRANCH") or "").strip()
    if env:
        return env, "env"
    try:
        out = subprocess.check_output(
            ["git", "-C", cwd or os.getcwd(), "rev-parse", "--abbrev-ref", "HEAD"],
            stderr=subprocess.DEVNULL,
        )
        v = out.decode("utf-8", "replace").strip()
        if v and v != "HEAD":  # detached HEAD 不算分支名
            return v, "git"
    except Exception:
        pass
    return None, "none"


def check_tree(pg, cwd=None):
    """三支老探针共用的 `z_tree_assert`：对上 ⇒ True；对不上 ⇒ False；取不到期望 ⇒ SKIP 但 True。

    「取不到期望」放行（老包没有 build 字段、或探针在没有 git 的机上跑）是为了**跨批复跑不因此红**；
    但**一定打一行 SKIP**，让读数里看得见「这项这次没判过」，不许静默当绿。
    """
    want, src = expected_branch(cwd)
    if want is None:
        print("SKIP z_tree_assert  · 取不到期望分支（LAOYOU_EXPECT_BRANCH 未设、cwd 非 git 仓库）⇒ 放行但不算判过")
        return True, "SKIP 无期望分支（env/ git 都没有）· 本树 HEAD %s" % head_of()
    ok, why = assert_tree(pg, expect_branch=want)
    return ok, "期望来源 %s · %s" % (src, why)


class _Fake:
    def __init__(self, b):
        self.b = b

    def evaluate(self, _js):
        return self.b


def _selftest():
    h = head_of()
    cases = [
        ("正例 branch+sha 都对", {"branch": "batch/x", "sha": h}, dict(expect_branch="batch/x", expect_sha=h), True),
        ("反例1 branch 不符", {"branch": "batch/other", "sha": h}, dict(expect_branch="batch/x"), False),
        ("反例2 unknown 不放行", {"branch": "unknown", "sha": "unknown"}, dict(expect_branch="batch/x", allow=()), False),
        ("反例3 缺字段", None, dict(expect_branch="batch/x"), False),
    ]
    bad = 0
    for name, b, kw, want in cases:
        got, why = assert_tree(_Fake(b), **kw)
        bad += got is not want
        print("%s %s · want=%s got=%s · %s" % ("PASS" if got is want else "FAIL", name, want, got, why))
    print("selftest 1 绿 3 红：%s" % ("ok" if not bad else "红 %d 条" % bad))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(_selftest() if "--selftest" in sys.argv else 0)
