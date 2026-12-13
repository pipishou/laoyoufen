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
