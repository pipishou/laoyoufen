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
  e_seeds_run             实测版：现跑替身（`--run-standin`）四种子 == 基线
  e_seeds_provable        推理版：替身最高味道 ≤ 100 ⇒ 两条夹子结构上不可能触发（每次都能跑，不用等 290 s）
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
# 四种子基线：**批 MB35c 起换了主子**（种子4 118 831 → 112 108）。与 `mb36_probe.py` 同一条，
# 两处必须一起改；权威值见 `docs/ACCEPTANCE.md` 当期与账本行。
SEEDS_BASELINE = [69_889, 81_324, 85_613, 83_044]  # 批 MB51'（P1150 拆钱包地板）重立；基线权威值见 ACCEPTANCE 当期
SEED_LINE = re.compile(r"\[替身 \d+\].*月均营收 ¥([\d,]+)")
TASTE_MONTH = re.compile(r"·\s*味\s*(\d+)")
TASTE_SEED = re.compile(r"=== 种子 \d+ · 味道 (\d+)")
SEED_CACHES = ["game/data/standin-mb37.txt", "game/data/standin-mb36.txt"]
# 批 MB47′（解 P1128）：替身读数改读替身自己写的 UTF-8 JSON（.txt 老缓存不再读）
SEED_JSON = os.path.join(ROOT, "game", "data", "standin-latest.json")
STANDIN_CFG = "vitest.probe.config.ts"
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
D_MARK = "构造 108 vs 100"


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
    ok("d_dims_identical", pick(rows, D_MARK) == "passed",
       "d 组（主窗点名）：108 vs 100 门店分与四维逐位相同，只有 total 变 = %s" % pick(rows, D_MARK))


# ───────────────────── 替身读到哪 ─────────────────────


def run_standin():
    """现跑替身（36 个月 × 4 种，约 290 s）。读数由替身自己写进 `data/standin-latest.json`。

    ⚠️ 替身是纯 CPU 单核拉满：跑之前确认没有别人（副窗2 / 长跑门）在跑，否则两边都慢。
    """
    subprocess.run(
        ["npx", "vitest", "run", "--config", STANDIN_CFG, "-t", "替身"],
        cwd=GAME, shell=True,
    )
    return SEED_JSON


def standin_reach():
    """（批 MB47′）读 `game/data/standin-latest.json`：四种子月均 + 替身摸到的最高味道。

    味道取每种子 `tasteMax`（替身自己记的「月读数与收尾两处取大」）—— 与旧 .txt 口径一致。
    """
    if not os.path.exists(SEED_JSON):
        return None, [], "缺 %s（替身没产出读数）" % os.path.relpath(SEED_JSON, ROOT)
    try:
        doc = json.loads(io.open(SEED_JSON, encoding="utf-8").read())
        rows = doc.get("seeds") or []
        got = [int(round(float(r["avgRevenue"]))) for r in rows]
        tastes = [int(r["tasteMax"]) for r in rows if r.get("tasteMax") is not None]
    except Exception as exc:  # noqa: BLE001
        return None, [], "读 %s 失败：%s" % (os.path.relpath(SEED_JSON, ROOT), exc)
    if not tastes or not got:
        return None, got, "%s 里缺 tasteMax/avgRevenue（替身没写全）" % os.path.relpath(SEED_JSON, ROOT)
    return max(tastes), got, os.path.relpath(SEED_JSON, ROOT)


def standin_checks(run_now):
    if run_now:
        run_standin()
    best, seeds4, note = standin_reach()
    if best is None:
        ok("p_standin_reach", False,
           "缓存里没有味道读数（%s 只存了四个数）；用 --run-standin 现跑一次" % note)
        ok("e_seeds_run", seeds4 == SEEDS_BASELINE,
           "四种子 %s vs 基线 %s（味道前提未验证：见上一条）" % (seeds4, SEEDS_BASELINE))
        ok("e_seeds_provable", False, "没有味道读数，推不了（先 --run-standin 一次）")
        return
    ok("p_standin_reach", best <= 100,
       "替身摸到的最高味道 %d（夹顶 100，距顶 %d 分）· 读自 %s" % (best, 100 - best, note))
    ok("e_seeds_run", seeds4 == SEEDS_BASELINE,
       "实测四种子 %s vs 基线 %s（%s）" % (seeds4, SEEDS_BASELINE, note))
    ok("e_seeds_provable", best <= 100,
       "推理版：替身最高味道 %d ≤ 100 ⇒ 两条夹子结构上摸不到；四种子 %s（与基线一致=%s）"
       % (best, seeds4, seeds4 == SEEDS_BASELINE))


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
    back = bool(rows2) and all(pick(rows2, m) == "passed" for m in WALLET_MARKS + SHIELD_MARKS + [D_MARK])
    ok("g_discriminative", flipped and back, "%s（应为红）；还原后全绿=%s" % (flipped_note, back))


# ───────────────────── 页面 ─────────────────────


def page_check(url):
    errors = []
    noise = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            pg = browser.new_page(viewport={"width": 1440, "height": 900})
            def _take(e):
                # preview 没有后端，`/laoyou-api/` 一律 404 —— 这是噪声，不是 JS 报错。
                # 收口时在 main 上首跑被它绊红（`h_no_pageerror`），与 eye_gate 的
                # 「噪声 10 条全在 /laoyou-api/」同一个来源；判据要区分「页面炸了」
                # 与「后端不在」，否则每支探针在 preview 上都恒红一次。
                s = str(e)
                (noise if ("/laoyou-api/" in s or ("Failed to load resource" in s and "404" in s))
                 else errors).append(s)
            pg.on("pageerror", _take)
            pg.on("console", lambda m: _take(m.text) if m.type == "error" else None)
            pg.goto(url, wait_until="load")
            pg.wait_for_timeout(1500)
            os.makedirs(EVID, exist_ok=True)
            pg.screenshot(path=os.path.join(EVID, "w1-boot.png"))
            v, why = _T.check_tree(pg)
            ok("f_tree_assert", v, why)
        finally:
            browser.close()
    ok("h_no_pageerror", not errors,
       "pageerror %d 条%s · 噪声 %d（/laoyou-api/ 404）"
       % (len(errors), ("：" + errors[0][:120]) if errors else "", len(noise)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4247/")
    ap.add_argument("--only", default="")
    ap.add_argument("--run-standin", action="store_true",
                    help="现跑替身 36 个月 × 4 种子（约 290 s，CPU 单核拉满；跑前确认没人同时在跑）")
    a = ap.parse_args()
    only = a.only.strip()

    os.makedirs(EVID, exist_ok=True)
    if not only or only == "caps":
        cap_checks()
    if not only or only == "standin":
        standin_checks(a.run_standin)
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
