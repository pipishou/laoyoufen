# -*- coding: utf-8 -*-
"""批 MB37′ · P1078 探针：把「钱包购买力」与「比价护盾」最后两条通道也夹住。

六条「把味道当 0–100 读」的通道，MB36′ 夹了四条（门店分 / 菜单聚合 / 来访系数 / 容忍价），
本批收最后两条：

  ① 钱包购买力 `walletAffordable(budget, taste)` —— 正餐与加购两处都走它；
  ② 比价护盾 `shieldedBy(myTaste, rivalBestTaste)` —— 「领先 10 分不看价牌」。

判据（缺一条不算过）：
  w_wallet_cap            味道 108 / 130 与 100 的购买力**逐位相同**，78 必须更低
  s_shield_cap            味道 108 与 100 的护盾判定与整街比价乘数**逐位相同**，78 必须不同
  p_standin_reach         替身摸到的最高味道（读数；≤100 ⇒ 本批的夹子替身摸不到）
  e_seeds_provably_unchanged  四种子 == 基线 **且** 替身最高味道 ≤ 100（⇒ 夹子结构上不可能触发）
  f_tree_assert           建树断言（env > cwd git > SKIP，不写死分支名）
  g_discriminative        拆掉护盾那道夹子 ⇒ ② 必红；还原 ⇒ 全绿
  h_no_pageerror          页面 0 条 JS 报错

用法：
    python -X utf8 tools/gate/mb37_probe.py --url http://localhost:4247/
"""
import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
EVID = os.path.join(GAME, "data", "evidence", "mb37-2026-12-14")
sys.path.insert(0, HERE)

from playwright.sync_api import sync_playwright  # noqa: E402
import probe_watchdog  # noqa: E402
import probe_tree as _T  # noqa: E402

if __name__ == "__main__":
    probe_watchdog.arm("mb37")

checks = {}
detail = {}


def ok(name, cond, note=""):
    checks[name] = bool(cond)
    detail[name] = note
    print("%s %s%s" % ("PASS" if cond else "FAIL", name, ("  · " + note) if note else ""), flush=True)


# 四种子基线（MB36′ 合并后主窗复核过的四个数）
SEEDS_BASELINE = [124_013, 153_095, 152_470, 118_831]
SEED_LINE = re.compile(r"\[替身 \d+\].*月均营收 ¥([\d,]+)")
TASTE_MONTH = re.compile(r"·\s*味\s*(\d+)")
TASTE_SEED = re.compile(r"=== 种子 \d+ · 味道 (\d+)")
SEED_CACHES = ["game/data/standin-mb37.txt", "game/data/standin-mb36.txt"]
TEST_FILE = "src/sim/wallet-shield-cap.test.ts"


# ───────────────────── ①② 由单测机检 ─────────────────────


def run_tests():
    out = os.path.join(GAME, ".tmp_mb37_cap.json")
    if os.path.exists(out):
        os.remove(out)
    p = subprocess.run(
        ["npx", "vitest", "run", TEST_FILE, "--no-file-parallelism",
         "--reporter=json", "--outputFile", out],
        cwd=GAME, capture_output=True, text=True, encoding="utf-8", errors="replace",
        shell=True,
    )
    if not os.path.exists(out):
        return None, (p.stdout or "")[-800:]
    with io.open(out, encoding="utf-8") as f:
        raw = json.load(f)
    os.remove(out)
    rows = {}
    for file_row in raw.get("testResults", []):
        for a in file_row.get("assertionResults", []):
            rows[(a.get("title") or "").strip()] = a.get("status")
    return rows, ""


def pick(rows, mark):
    for title, status in rows.items():
        if title.startswith(mark):
            return status
    return "missing"


WALLET_MARKS = ["味道 108 / 130 与 100 的购买力逐位相同", "夹的是「味道输入」"]
SHIELD_MARKS = ["味道 108 不再多压住一条街", "整条街的比价乘数"]


def cap_checks():
    rows, err = run_tests()
    if not rows:
        note = "单测没跑起来：%s" % ((err.strip().splitlines() or ["无输出"])[-1])
        ok("w_wallet_cap", False, note)
        ok("s_shield_cap", False, note)
        return
    w = {m: pick(rows, m) for m in WALLET_MARKS}
    s = {m: pick(rows, m) for m in SHIELD_MARKS}
    ok("w_wallet_cap", all(v == "passed" for v in w.values()),
       "钱包两条：" + " / ".join("%s=%s" % (m[:12], v) for m, v in w.items()))
    ok("s_shield_cap", all(v == "passed" for v in s.values()),
       "护盾两条：" + " / ".join("%s=%s" % (m[:12], v) for m, v in s.items()))


# ───────────────────── 替身读到哪 ─────────────────────


def standin_reach():
    """替身 36 个月里摸到的最高味道（月读数与每种子收尾两处取大）。"""
    path = None
    for rel in SEED_CACHES:
        if os.path.exists(os.path.join(ROOT, rel)):
            path = os.path.join(ROOT, rel)
            break
    if path is None:
        return None, None, "缺替身输出（%s）" % " / ".join(SEED_CACHES)
    text = io.open(path, encoding="utf-8").read()
    months = [int(x) for x in TASTE_MONTH.findall(text)]
    seeds = [int(x) for x in TASTE_SEED.findall(text)]
    best = max(months + seeds) if (months or seeds) else None
    got = [int(x.replace(",", "")) for x in SEED_LINE.findall(text)]
    seeds4 = sorted(got)  # 行里带种子号，取出来按出现顺序
    return best, seeds4, os.path.relpath(path, ROOT)


def standin_checks():
    best, seeds4, note = standin_reach()
    if best is None:
        ok("p_standin_reach", False, note)
        ok("e_seeds_provably_unchanged", False, note)
        return
    ok("p_standin_reach", best <= 100,
       "替身摸到的最高味道 %d（夹顶在 100，距顶 %d 分）· 读自 %s" % (best, 100 - best, note))

    # 四种子：标准输出里是按种子顺序打印的，这里保持原顺序（不去重、不排序）
    path = os.path.join(ROOT, note)
    order = [int(x) for x in SEED_LINE.findall(io.open(path, encoding="utf-8").read())]
    same = order == SEEDS_BASELINE
    ok("e_seeds_provably_unchanged", same and best <= 100,
       "四种子 %s vs 基线 %s；替身最高味道 %d ≤ 100 ⇒ 两条夹子结构上摸不到（本批与 MB36′ 同型：弱证据）"
       % (order, SEEDS_BASELINE, best))


# ───────────────────── 判别力 ─────────────────────


def discriminative():
    """拆掉护盾那道夹子（`Math.min(CHANNEL_TASTE_CEIL, myTaste)` → `myTaste`），② 必须红。"""
    target = os.path.join(GAME, "src", "sim", "price-war.ts")
    bak = target + ".mb37mut"
    shutil.copyfile(target, bak)
    flipped = False
    flipped_note = ""
    try:
        src = io.open(target, encoding="utf-8").read()
        broken = src.replace(
            "const mine = Math.min(CHANNEL_TASTE_CEIL, myTaste);",
            "const mine = myTaste;",
        )
        if broken == src:
            ok("g_discriminative", False, "没找到要拆的那行（price-war.ts 是否被改过？）")
            return
        io.open(target, "w", encoding="utf-8", newline="\n").write(broken)
        rows, _ = run_tests()
        flipped = bool(rows) and any(pick(rows, m) != "passed" for m in SHIELD_MARKS)
        flipped_note = ("拆夹子后 " + " / ".join("%s=%s" % (m[:10], pick(rows, m)) for m in SHIELD_MARKS)) if rows \
            else "拆夹子后单测没跑起来"
    finally:
        shutil.copyfile(bak, target)
        os.remove(bak)
    rows2, _ = run_tests()
    back = bool(rows2) and all(pick(rows2, m) == "passed" for m in WALLET_MARKS + SHIELD_MARKS)
    ok("g_discriminative", flipped and back, "%s（应为红）；还原后全绿=%s" % (flipped_note, back))


# ───────────────────── 页面 ─────────────────────


def page_check(url):
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            pg = browser.new_page(viewport={"width": 1440, "height": 900})
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            pg.goto(url, wait_until="load")
            pg.wait_for_timeout(1500)
            os.makedirs(EVID, exist_ok=True)
            pg.screenshot(path=os.path.join(EVID, "w1-boot.png"))
            v, why = _T.check_tree(pg)
            ok("f_tree_assert", v, why)
        finally:
            browser.close()
    ok("h_no_pageerror", not errors,
       "pageerror %d 条%s" % (len(errors), ("：" + errors[0][:120]) if errors else ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4247/")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    only = a.only.strip()

    os.makedirs(EVID, exist_ok=True)
    if not only or only == "caps":
        cap_checks()
    if not only or only == "standin":
        standin_checks()
    if not only or only == "disc":
        discriminative()
    if not only or only == "page":
        page_check(a.url)

    out = os.path.join(EVID, "mb37-probe.json")
    with io.open(out, "w", encoding="utf-8") as f:
        json.dump({"checks": checks, "detail": detail}, f, ensure_ascii=False, indent=2)
    red = [k for k, v in checks.items() if not v]
    print("\n%d 项 · %d 过 · %d 红" % (len(checks), sum(1 for v in checks.values() if v), len(red)), flush=True)
    if red:
        print("红：" + ", ".join(red), flush=True)
    print("mb37_probe %d/%d" % (sum(1 for v in checks.values() if v), len(checks)), flush=True)
    return 0 if not red else 1


if __name__ == "__main__":
    sys.exit(main())
