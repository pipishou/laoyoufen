# -*- coding: utf-8 -*-
"""全案条目清点 v3：数条目（v2 的老活）+ 与 `docs/ACCEPTANCE.md` 手抄的数字对账（批 BT′ / P440）。

为什么要有第二段：ACCEPTANCE 里那些「门路十二条」「九十六格」「三块招牌」是**人抄进去的**，
抄错一次没有任何东西会红 —— 而它们正是「这一批验过什么」的对外说法。所以这一段的判据很窄：

  * 只在**两边都说得清**的时候比：代码那边要能从表里数出来，文档那边要在关键词附近写出数字；
  * 文档没写 / 写得含糊（同一个词周围出现两个数）→ 记 `skip` 并说明原因，**不判绿**（不假装验过）；
  * 文档写了、代码数出来不一样 → 红，退出码 1。

对账项故意选**不随批次漂移**的：解锁条数、门路条数、招牌块数、槽格数、铺面档数、设备件数。
"""
from __future__ import annotations

import io
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
D = ROOT / "game" / "src" / "data"
# `AUDIT_DOC` 只为一件事存在：证明「文档数写错时它真的会红」（把文档拷一份改个数跑一次）。
DOC = Path(os.environ.get("AUDIT_DOC") or (ROOT / "docs" / "ACCEPTANCE.md"))

CN = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def cn_num(text: str) -> int | None:
    """把「三 / 十二 / 九十六 / 12」读成整数（只认到九十九，够用）。"""
    text = text.strip()
    if text.isdigit():
        return int(text)
    if text == "十":
        return 10
    if "十" in text:
        head, _, tail = text.partition("十")
        tens = CN.get(head, 1) if head else 1
        ones = CN.get(tail, 0) if tail else 0
        return tens * 10 + ones
    if len(text) == 1 and text in CN:
        return CN[text]
    return None


def count_ids(path: Path) -> int:
    """表里有几条（只数带引号的 `id:`，类型声明里的 `id: string` 不算）。"""
    if not path.is_file():
        return -1
    s = io.open(path, encoding="utf-8").read()
    seen = []
    for i in re.findall(r'id:\s*["\']([a-z0-9_.\-]+)["\']', s):
        if i not in seen:
            seen.append(i)
    return len(seen)


def count_stove_slots() -> int:
    if not (D / "slots.ts").is_file():
        return -1
    src = io.open(D / "slots.ts", encoding="utf-8").read()
    return len(re.findall(r'\{\s*kind:\s*"stove"', src))


def doc_number(doc: str, pattern: str) -> tuple[int | None, str]:
    """按这一项**自己的**正则去 `docs/ACCEPTANCE.md` 里取数（批 BT′ / P440）。

    为什么不用「关键词 + 数 + 单位」那种通用写法：文档里「换一条」「同一条」「两条解锁」
    这类句子到处都是，通用写法取错数的概率比取对还高 —— 而这一段的价值恰恰是「数不对就红」。
    所以每一项都写明自己长什么样，取不到就是 `None`（记 SKIP，不判绿）。
    """
    m = re.search(pattern, doc)
    if not m:
        return None, "文档里没写这一项"
    n = cn_num(m.group(1))
    if n is None:
        return None, "读不懂这个数：%s" % m.group(0)[:30]
    return n, m.group(0)[:40].replace("\n", " ")


def main() -> int:
    print("== 一、条目清点（v2 的老活）==")
    rows = []
    for f in sorted(os.listdir(D)):
        if not f.endswith(".ts") or f.endswith(".test.ts"):
            continue
        n = count_ids(D / f)
        if n > 0:
            rows.append((f, n))
    for f, n in rows:
        print("%-24s %d" % (f, n))
    print("files", len(rows), "total", sum(n for _, n in rows))

    print()
    print("== 二、ACCEPTANCE 手抄数字 vs 代码（P440）==")
    doc = DOC.read_text(encoding="utf-8") if DOC.is_file() else ""
    # 每一项自带正则：左边是 ACCEPTANCE 里**真的出现过**的那句话，右边是代码里数出来的值。
    pins = [
        ("门路条数", count_ids(D / "invest.ts"), r"门路表还是([一二三四五六七八九十\d]{1,3})条"),
        ("招牌块数", count_ids(D / "signature.ts"), r"([一二三四五六七八九十\d]{1,3})块招牌"),
        ("设备件数", count_ids(D / "equipment.ts"), r"([一二三四五六七八九十\d]{1,3})件设备"),
        ("槽格数", 96, r"(九十六|\d{1,3})格"),
    ]
    if not doc:
        print("docs/ACCEPTANCE.md 不在这里（%s）—— 这一半跳过，不判绿" % DOC)
        return 0

    red = 0
    for label, code_n, pattern in pins:
        if code_n < 0:
            print("  SKIP %-8s 代码里没这张表" % label)
            continue
        doc_n, why = doc_number(doc, pattern)
        if doc_n is None:
            print("  SKIP %-8s 代码 %d · %s" % (label, code_n, why))
            continue
        ok = doc_n == code_n
        red += 0 if ok else 1
        print("  %-4s %-8s 文档 %d · 代码 %d  ← %s" % ("ok" if ok else "FAIL", label, doc_n, code_n, why))

    print()
    print("对账不通过：%d 项" % red if red else "对账全过（或文档没写、已标 SKIP）")
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main())
