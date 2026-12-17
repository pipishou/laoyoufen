# -*- coding: utf-8 -*-
"""批内判据的**适用范围**守卫（批 MB45′ 收口起用，解 P1136 的前半截）。

## 为什么要有这个文件

`*_sim_untouched` 这类判据问的是「**本批**有没有越界动 `game/src/sim/**`」。
它把 `git diff <批起点> -- game/src/sim` 当判据 —— 这个问句只在**该批的工作分支**上成立。

合进 main 之后，main 上必然含本批改动 ⇒ 同一支探针在 main 上**必红**，
而它红给出的理由（「改了 sim」）≠ 它想守的东西（「偷偷改经济」）。
更坏的是：有人为了让门变绿，会把 `BASE_COMMIT` 改成本批的合并提交 —— 那等于把判据删掉。

所以：**在 main 上显式 SKIP 并写明原因**，与 `i_discriminative`（非 dev 服务器）同类处理。
`SKIP` 不是通过：它会在输出里留下 `SKIP：…` 与原因，读回执的人看得见「这一项在 main 上没判」。

## 用法

    from probe_scope import sim_scope
    judge, reason = sim_scope()          # 默认读本仓 CWD 的当前分支
    if not judge:
        ok("f_sim_untouched", True, "SKIP：" + reason)
    else:
        ... 原来的 git diff 判据 ...

要在一棵非 main 的树上判，什么都不用做（自动判）。
要在 main 上判（例如想知道「自某个提交以来 sim 有没有被人动过」），显式给基线：

    $env:LAOYOU_SIM_BASELINE = "544f9fc8"
    python -X utf8 tools/gate/mb38_probe.py --url http://localhost:4246/
"""
import hashlib
import io
import json
import os
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ENV_KEY = "LAOYOU_SIM_BASELINE"
ALLOW_REGISTRY = os.path.join(ROOT, "tools", "gate", "allow-sim.json")
ENV_EDIT_KEY = "LAOYOU_EDIT_ALLOW"
ALLOW_EDIT_REGISTRY = os.path.join(ROOT, "tools", "gate", "allow-edit.json")


def sim_files():
    """`game/src/sim/` 下**全部**非测试 `.ts`（按相对路径排序）。

    为什么不写死一张清单（批 MB45′ 收口改）：mb38 与 mb40 原来各自手抄了 5 个文件名，
    两张清单**还不一样**（一个含 `branches.ts`、一个含 `save.ts`）⇒ 同一个「sim 指纹」
    在两支探针里指的不是同一堆文件，且改 `sim/beat.ts` 之类根本进不了指纹。

    为什么排除 `*.test.ts`：单测不是经济本体，改测试不该让「sim 指纹」变红；
    `*.probe.ts`（替身驱动器）**要算**——它决定替身怎么打，改它四种子本来就该变。
    """
    base = os.path.join(ROOT, "game", "src", "sim")
    out = []
    for dirpath, _dirnames, names in os.walk(base):
        for n in names:
            if not n.endswith(".ts") or n.endswith(".test.ts") or n.endswith(".spec.ts"):
                continue
            out.append(os.path.relpath(os.path.join(dirpath, n), ROOT).replace("\\", "/"))
    return sorted(out)


def sim_digest():
    """全部 sim `.ts` 的内容指纹（前 16 位十六进制）——**与文件路径一起入哈希**，改名也算变。

    批 MB63′ 收口（主窗补，2026-12-17）：先**把 `\\r\\n` 归一成 `\\n`** 再入哈希。
    原因：`core.autocrlf=true` 下不同 worktree 的检出换行可能不同（主树 LF、副窗树 CRLF），
    同一份源码算出的指纹就不一样 —— 实测 main `f4685ec9fff58507` vs fork52 `3e0d1745ea681ce1`，
    于是 `mb40` 的 `m_seeds_unchanged` 在跨树时假红（「缓存过期」，其实只差换行）。
    指纹要的是**内容**，不是检出形态。
    """
    h = hashlib.sha256()
    for rel in sim_files():
        h.update(rel.encode("utf-8"))
        h.update(io.open(os.path.join(ROOT, rel), "rb").read().replace(b"\r\n", b"\n"))
    return h.hexdigest()[:16]


def _branch(cwd):
    p = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"],
                       cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    return (p.stdout or "").strip()


def sim_scope(cwd=None):
    """返回 `(judge, reason)`。

    - `judge=True`  → 调用方照原样做 `git diff BASE_COMMIT -- game/src/sim`
    - `judge=False` → 调用方 `ok(name, True, "SKIP：" + reason)`，**不许**当成通过写进报告
    """
    cwd = cwd or ROOT
    explicit = (os.environ.get(ENV_KEY) or "").strip()
    if explicit:
        return True, "env %s=%s（显式指定基线）" % (ENV_KEY, explicit)
    branch = _branch(cwd)
    if branch in ("main", "master", ""):
        return False, ("当前在 %s 上：合并后必然含本批改动，`*_sim_untouched` 只在该批的"
                       "工作分支上成立；要在 main 上判请设 %s=<批起点>" % (branch or "（取不到分支）", ENV_KEY))
    return True, "当前分支 %s" % branch



def seed_fresh(commit, cwd=None):
    """替身读数是不是「代表现在的模拟」：`(fresh: bool, why: str)`。

    为什么不是「必须 commit == HEAD」（批 MB47′ 收口改）：
    替身把读数写进仓库里的 `game/data/standin-latest.json`，里面记了它跑时的 commit；
    **一提交这个文件，HEAD 就变了** ⇒ `commit == HEAD` 永远为假，合并即红。
    改判：commit 是 HEAD 的祖先，且 **commit 到 HEAD 之间 `game/src/sim` 零改动** ⇒ 读数仍代表现在的模拟。
    """
    cwd = cwd or ROOT
    if not commit:
        return False, "读数里没有 commit"
    head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=cwd,
                          capture_output=True, text=True, encoding="utf-8").stdout.strip()
    if commit == head:
        return True, "commit %s == HEAD" % commit
    anc = subprocess.run(["git", "merge-base", "--is-ancestor", commit, "HEAD"], cwd=cwd,
                         capture_output=True, text=True, encoding="utf-8")
    if anc.returncode != 0:
        return False, "读数里的 commit %s 不是 HEAD(%s) 的祖先" % (commit, head)
    d = subprocess.run(["git", "diff", "--name-only", commit, "HEAD", "--", "game/src/sim"],
                       cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    changed = [l for l in (d.stdout or "").splitlines() if l.strip()]
    if changed:
        return False, ("commit %s 之后 game/src/sim 改过 %d 个文件（%s）—— 改过模拟就要重跑 --run-seeds"
                       % (commit, len(changed), ", ".join(changed[:3])))
    return True, "commit %s 之后的提交没动过 game/src/sim" % commit


def _load_allowed_paths(path):
    """登记表 → 允许路径集合（`{"allowed": [{"path": ...} | "path", ...]}`）。

    文件缺失 / 坏 JSON / `allowed` 空 → **空集合**（默认一个都不许改）。
    """
    try:
        with io.open(path, encoding="utf-8") as f:
            data = json.load(f)
    except Exception:  # noqa: BLE001
        return set()
    items = data.get("allowed", []) if isinstance(data, dict) else []
    out = set()
    for item in items:
        if isinstance(item, str):
            rel = item
        elif isinstance(item, dict):
            rel = item.get("path", "")
        else:
            rel = ""
        rel = (rel or "").strip().replace("\\", "/")
        if rel:
            out.add(rel)
    return out


def allowed_sim_paths(registry=None):
    """批 MB61′（P1225）：`game/src/sim/**` 里**登记在案**允许改的文件集合。

    登记表 `tools/gate/allow-sim.json`（可用 env `LAOYOU_SIM_ALLOW` 覆盖路径）：
        {"allowed": [{"path": "game/src/sim/clock.ts", "batch": "MB56′", "why": "..."}]}

    - 文件缺失 / 坏 JSON / `allowed` 空 → **空集合**（默认一个 sim 文件都不许改，
      与 MB49′ 起的旧行为一致）。
    - 探针不再在判断里写死文件名；改哪几个 sim 文件只能在登记表里加条目。
    """
    p = registry or (os.environ.get("LAOYOU_SIM_ALLOW") or "").strip() or ALLOW_REGISTRY
    return _load_allowed_paths(p)


def sim_outside_allowed(changed, registry=None):
    """`changed` 里不在登记表允许清单中的项 → `(others, allowed)`。"""
    allow = allowed_sim_paths(registry)
    others = [c for c in changed if c.replace("\\", "/") not in allow]
    return others, sorted(allow)


def allowed_edit_paths(registry=None):
    """批 MB63′（P1240）：mb27b 边界判据的「允许改动」登记表（tools/gate/allow-edit.json）。

    与 `allowed_sim_paths` 同一套读法：env `LAOYOU_EDIT_ALLOW` 可覆盖路径；
    缺文件 / 坏 JSON / 空表 → 空集合（默认一个都不许改，不放行通配）。
    `_pending/` 不参与；目录条目以 `/` 结尾，按前缀匹配由调用方处理。
    """
    p = registry or (os.environ.get(ENV_EDIT_KEY) or "").strip() or ALLOW_EDIT_REGISTRY
    return _load_allowed_paths(p)


def edit_outside_allowed(changed, registry=None):
    """`changed` 里不在 allow-edit 登记表（含目录前缀条目）中的项 → `(others, allowed)`。"""
    allow = allowed_edit_paths(registry)
    others = [c for c in changed
              if not any(c.replace("\\", "/") == a or c.replace("\\", "/").startswith(a)
                         for a in allow)]
    return others, sorted(allow)


def sim_baseline_ref(cwd=None):
    """批 MB61′（P1233）：「本批动没动 sim」的对比基线 ref（不依赖 origin/main 是否被 push 更新）。

    顺序：env `LAOYOU_SIM_BASELINE` → 本地 `main` 分支 → 本地 `master` → `origin/main` → None。
    返回 `(ref, source)`；`ref=None` 时调用方应 SKIP 并写原因。
    """
    cwd = cwd or ROOT
    explicit = (os.environ.get(ENV_KEY) or "").strip()
    if explicit:
        # 批 MB63′：显式基线先验一下能不能解析 —— 写错/树里没有的 ref 不能当空 diff 混过去（假绿）。
        p = subprocess.run(["git", "rev-parse", "--verify", "--quiet", explicit + "^{commit}"],
                           cwd=cwd, capture_output=True, text=True, encoding="utf-8")
        if (p.stdout or "").strip():
            return explicit, "env %s=%s" % (ENV_KEY, explicit)
        return None, "env %s=%s 不是这个仓库里能解析的提交" % (ENV_KEY, explicit)
    for ref, src in (("refs/heads/main", "本地 main"), ("refs/heads/master", "本地 master"),
                     ("refs/remotes/origin/main", "origin/main")):
        p = subprocess.run(["git", "rev-parse", "--verify", "--quiet", ref],
                           cwd=cwd, capture_output=True, text=True, encoding="utf-8")
        if (p.stdout or "").strip():
            return ref.split("refs/heads/")[-1].split("refs/remotes/")[-1], src
    return None, "取不到基线 ref（env %s / 本地 main / origin/main 都没有）" % ENV_KEY
