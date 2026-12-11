#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""批 MB27′（P995）· 只读扫描：探针的 `--commit` 越界判据有没有按归属表过滤。

跑法（只读，不改任何文件）：
    python -X utf8 tools/gate/probe_owner_check.py

它做三件事：
  1. 解析 tools/gate/OWNERS.md 的「窗位↔文件」表（OWNERS:BEGIN / OWNERS:END 之间）；
  2. 扫 tools/gate/*_probe.py：谁带 --commit、越界判据有没有引用 OWNERS.md；
  3. 报「哪些探针拿别人的提交号会误红」，并给出可用过滤（按 OWNERS.md 的写入面）。

退出码：
  0  归属表解析成功，且 [gate-probes] 里的门都引用了 OWNERS.md；
  1  归属表解析不了，或某个应按归属表过滤的门没引用 OWNERS.md。
历史门（mb24b / mb24c / mb24d / mb25c …）只报不改 —— 它们不在本窗写入面里。
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OWNERS = os.path.join(HERE, "OWNERS.md")

BEGIN = "<!-- OWNERS:BEGIN -->"
END = "<!-- OWNERS:END -->"


def read_text(path):
    with io.open(path, encoding="utf-8") as f:
        return f.read()


def parse_owners(text):
    """→ ({"window": {W0: [...]}, "single-writer": [...], "shared": [...], "gate-probes": [...]}, 错误串或 None)"""
    if BEGIN not in text or END not in text:
        return None, "OWNERS.md 里找不到 %s / %s 段" % (BEGIN, END)
    block = text.split(BEGIN, 1)[1].split(END, 1)[0]
    out = {}
    cur = None
    for raw in block.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"^\[([a-z\-]+)(?:\s+(\S+))?\]$", line)
        if m:
            kind, name = m.group(1), m.group(2)
            cur = (kind, name or kind)
            out.setdefault(cur, [])
            continue
        if cur is None:
            return None, "归属表里第一行不是 [window Wx] 之类的段头：%r" % line
        out[cur].append(line.replace(os.sep, "/"))
    for need in (("window", "W0"), ("single-writer", "single-writer"),
                 ("shared", "shared"), ("gate-probes", "gate-probes")):
        if need not in out:
            return None, "归属表缺 [%s %s] 段" % need
    return out, None


def load_table():
    """给别的探针用：读 OWNERS.md → (table, 错误串或 None)。只读，不写任何文件。"""
    if not os.path.exists(OWNERS):
        return None, "OWNERS.md 不存在：%s" % OWNERS
    return parse_owners(read_text(OWNERS))


def _hit(p, a):
    a = a.replace(os.sep, "/")
    return p == a or (a.endswith("/") and p.startswith(a))


def path_kind(path, table):
    """一个改动路径的归属 → (kind, owner)。

    kind ∈ single-writer / gate / window / shared / unowned（按这个顺序判，单写口优先）。
    """
    p = (path or "").strip().replace(os.sep, "/")
    for a in table.get(("single-writer", "single-writer"), []):
        if _hit(p, a):
            return "single-writer", a
    for a in table.get(("gate-probes", "gate-probes"), []):
        if _hit(p, a):
            return "gate", a
    for (kind, name), items in table.items():
        if kind != "window":
            continue
        for a in items:
            if _hit(p, a):
                return "window", name
    for a in table.get(("shared", "shared"), []):
        if _hit(p, a):
            return "shared", a
    return "unowned", ""


def judge(paths, own=(), drop=(), window=None):
    """越界判据的唯一口径（批 MB27′ · P995）。

    → (越界路径列表, 越界说明列表, kinds 计数)

    口径：
      · 单写口（账本 / ACCEPTANCE / deploy）一律越界，且先于噪声剔除（`.junshi/`、`docs/` 也在噪声里）；
      · 命中 [gate-probes] / [shared] ⇒ 不算越界；window 给了值时，别的窗的写入面算越界；
      · own 里的路径算本窗（优先于窗位判）；表外一律越界 —— 判据强度不降。
    """
    table, err = load_table()
    if table is None:
        return [p for p in paths], ["OWNERS.md 读不到：%s" % err], {}
    own = [a.replace(os.sep, "/") for a in own]
    drop = tuple(d.replace(os.sep, "/") for d in drop)
    bad, notes, kinds = [], [], {}
    for raw in paths:
        p = (raw or "").strip().replace(os.sep, "/")
        if not p:
            continue
        kind, owner = path_kind(p, table)
        if kind == "single-writer":
            bad.append(p)
            notes.append("%s＝单写口（%s）" % (p, owner))
            kinds["single-writer"] = kinds.get("single-writer", 0) + 1
            continue
        if any(p.startswith(d) for d in drop):
            kinds["noise"] = kinds.get("noise", 0) + 1
            continue
        if own and any(_hit(p, a) for a in own):
            kinds["own"] = kinds.get("own", 0) + 1
            continue
        if kind == "window" and window is not None and owner != window:
            bad.append(p)
            notes.append("%s＝别的窗（%s）" % (p, owner))
            kinds["other-window"] = kinds.get("other-window", 0) + 1
            continue
        if kind == "unowned":
            bad.append(p)
            notes.append("%s＝表外" % p)
            kinds["unowned"] = kinds.get("unowned", 0) + 1
            continue
        kinds[kind] = kinds.get(kind, 0) + 1
    return bad, notes, kinds


def kinds_text(kinds):
    """kinds 计数 → 一行说明（给探针的 note 用）。"""
    if not kinds:
        return "无路径"
    return " / ".join("%s %d" % (k, kinds[k]) for k in sorted(kinds))


def scan_probe(path):
    """→ dict(path, has_commit, uses_owners, boundary_hint)"""
    rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
    try:
        src = read_text(path)
    except Exception as e:  # noqa: BLE001
        return {"path": rel, "has_commit": False, "uses_owners": False, "error": str(e)}
    has_commit = bool(re.search(r"add_argument\(\s*[\"']--commit", src))
    uses_owners = ("OWNERS.md" in src) or ("owner_paths" in src) or ("_owners(" in src)
    hint = ""
    for ln in src.splitlines():
        if "越界" in ln or "boundary" in ln:
            hint = ln.strip()
            break
    return {"path": rel, "has_commit": has_commit, "uses_owners": uses_owners, "hint": hint}


def main():
    print("探针归属自检 · %s" % OWNERS)
    if not os.path.exists(OWNERS):
        print("FAIL  OWNERS.md 不存在 —— 越界判据没有口径可依")
        return 1
    table, err = parse_owners(read_text(OWNERS))
    if table is None:
        print("FAIL  %s" % err)
        return 1

    windows = sorted(k[1] for k in table if k[0] == "window")
    single = table[("single-writer", "single-writer")]
    shared = table[("shared", "shared")]
    gates = table[("gate-probes", "gate-probes")]
    owned = sum(len(v) for k, v in table.items() if k[0] == "window")
    print("OK    归属表：%d 个窗位（%s）· %d 条写入面 · %d 条单写口 · %d 条共享 · %d 个门"
          % (len(windows), " / ".join(windows), owned, len(single), len(shared), len(gates)))

    missing = [p for k, v in table.items() if k[0] in ("window", "single-writer")
               for p in v if not os.path.exists(os.path.join(ROOT, p.rstrip("/")))]
    if missing:
        print("WARN  表里列的路径在仓库里找不到（表该更新了）：%s" % " | ".join(missing[:8]))

    gate_dir = HERE
    probes = sorted(f for f in os.listdir(gate_dir) if f.endswith("_probe.py"))
    rows = [scan_probe(os.path.join(gate_dir, f)) for f in probes]

    print("")
    print("| 探针 | --commit | 按归属表过滤 | 拿别人的提交号 | 建议 |")
    print("| --- | --- | --- | --- | --- |")
    bad_gates = []
    for r in rows:
        is_gate = r["path"] in gates
        if r.get("error"):
            print("| %s | ? | ? | 读不到（%s） | 修文件权限 |" % (r["path"], r["error"]))
            continue
        if not r["has_commit"]:
            verdict, advice = "不涉及（没有 --commit）", "—"
        elif r["uses_owners"]:
            verdict, advice = "不会误红", "已是归属表口径"
        else:
            verdict = "会误红（把别人的文件数成越界）"
            advice = "按 OWNERS.md 过滤（各窗自改）"
        if is_gate and not r["uses_owners"]:
            bad_gates.append(r["path"])
            advice = "本批必须改（门）"
        print("| %s | %s | %s | %s | %s |"
              % (r["path"], "有" if r["has_commit"] else "无",
                 "是" if r["uses_owners"] else "否", verdict, advice))

    print("")
    if bad_gates:
        print("FAIL  这些门没按归属表过滤：%s" % " | ".join(bad_gates))
        return 1
    print("OK    [gate-probes] 里的 %d 个门都引用了 OWNERS.md；历史门只报不改。" % len(gates))
    return 0


if __name__ == "__main__":
    sys.exit(main())
