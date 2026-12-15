# -*- coding: utf-8 -*-
"""批 MB36′（像素收尾 + P1060 夹顶）· 副窗1 / fork51 的探针。

七项判据（任务书 §二 的落地）：
  a_press_shift      P1058：可点（`.pill.prep`，enabled）按下位移 1px；纯展示（`.pill.live`，disabled）按下**不动**
  b_icon48           P1059：48 图标真的用起来了（`.pane[data-pane='shop'] .shopmark .ic` 实测 48×48）
  c_taste_clamp      P1060：三个出口夹顶（门店分 / 容忍价 / 来访系数 / 菜单聚合）—— 由 `score-cap.test.ts` 机检
  d_total_still_108  P1060④：总分 `total` 仍能到 108（夹的是出口不是总分）
  e_seeds_unchanged  四种子逐位不变（对基线 69 889 / 81 324 / 85 613 / 83 044）
  f_tree_assert      建树断言（P1069②/P1076：不写死分支名，env > cwd git > SKIP）
  g_discriminative   判别力自证：把「喂进去的味道」那道夹子拆掉，c 必须红；还原后必须绿

用法：
    python -X utf8 tools/gate/mb36_probe.py --url http://localhost:4247/ --run-seeds
    python -X utf8 tools/gate/mb36_probe.py --url http://localhost:4247/          # 读替身缓存
    python -X utf8 tools/gate/mb36_probe.py --only a_press_shift                  # 单跑一项

替身缓存：`--run-seeds` 会现跑 `npm run -s probe:standin`（约 8–10 分钟）并把四个
「月均营收」写进 `game/data/standin-mb36.txt`；默认读缓存，并校验缓存比被改过的源文件新
（缓存比代码旧 = 不算数，宁可跑一次）。
"""
import argparse
import hashlib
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
EVID = os.path.join(GAME, "data", "evidence", "mb36-2026-12-13")
SEED_CACHE = os.path.join(GAME, "data", "standin-mb36.txt")
# 批 MB47′（解 P1128）：替身读数改成替身自己写的 **UTF-8 JSON**（不再靠 PowerShell Tee-Object = UTF-16LE）
SEED_JSON = os.path.join(GAME, "data", "standin-latest.json")
CAP_TEST = os.path.join(GAME, "src", "sim", "score-cap.test.ts")
sys.path.insert(0, HERE)

from playwright.sync_api import sync_playwright  # noqa: E402
import probe_watchdog  # noqa: E402
import probe_tree as _T  # noqa: E402  建树断言（不写死分支名）
import probe_scope as _S  # noqa: E402  批 MB47′ 收口：seed_fresh（读数是否代表现在的模拟）

if __name__ == "__main__":
    probe_watchdog.arm("mb36")

checks = {}
detail = {}


def ok(name, cond, note=""):
    checks[name] = bool(cond)
    detail[name] = note
    print("%s %s%s" % ("PASS" if cond else "FAIL", name, ("  · " + note) if note else ""), flush=True)


def read(rel):
    with io.open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


# 本批起点提交（用来取「批前的界面变量」；不取 HEAD —— 拿改完的 HEAD 跟自己比永远 0 变化）
BASELINE_COMMIT = "1b151e97"

# 四种子基线：本批是「只夹出口、不动经济」的批，这四个数必须逐位不变
# 四种子基线：**批 MB35c 起换了主子**（种子4 118 831 → 112 108，因为替身开始按边际净和
# 决定做不做三拍 ⇒ 种子4 的味道路径变了）。权威值写在 `docs/ACCEPTANCE.md` 当期与账本行，
# 这里只是让本探针自己能判红；改基线必须两条一起改（`mb37_probe.py` 里同一条常量）。
SEEDS_BASELINE = [69_889, 81_324, 85_613, 83_044]  # 批 MB51'（P1150 拆钱包地板）重立；基线权威值见 ACCEPTANCE 当期
SEED_LINE = re.compile(r"\[替身 (\d)\].*月均营收 ¥([\d,]+)")


# ───────────────────────── P1060：由单测机检 ─────────────────────────


def run_cap_tests():
    """跑 `score-cap.test.ts`，把每条用例的 title/status 拿回来（json reporter）。"""
    out = os.path.join(GAME, ".tmp_mb36_cap.json")
    if os.path.exists(out):
        os.remove(out)
    p = subprocess.run(
        ["npx", "vitest", "run", "src/sim/score-cap.test.ts", "--no-file-parallelism",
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


def clamp_checks():
    rows, err = run_cap_tests()
    if not rows:
        ok("c_taste_clamp", False, "单测没跑起来：%s" % err.strip().splitlines()[-1:] if err else "无输出")
        ok("d_total_still_108", False, "同上")
        return
    want = {"①": "门店分", "②": "容忍价", "③": "来访系数", "⑤": "菜单聚合"}
    got = {m: pick(rows, m) for m in want}
    ok("c_taste_clamp", all(v == "passed" for v in got.values()),
       "四个出口逐条：" + " / ".join("%s%s=%s" % (m, want[m], got[m]) for m in want))
    ok("d_total_still_108", pick(rows, "④") == "passed",
       "④「夹的是出口不是总分」=%s（total 仍 108）" % pick(rows, "④"))


def discriminative():
    """把 score.ts 里「喂进去的味道」那道夹子拆掉，c_taste_clamp 必须红；还原后必须绿。"""
    target = os.path.join(GAME, "src", "sim", "score.ts")
    bak = target + ".mb36mut"
    shutil.copyfile(target, bak)
    flipped = False
    try:
        src = io.open(target, encoding="utf-8").read()
        broken = src.replace(
            'const tasteForStore = Math.min(capOf("taste"), totalFinal);',
            "const tasteForStore = totalFinal;",
        )
        if broken == src:
            ok("g_discriminative", False, "没找到要拆的那行（score.ts 是否被改过？）")
            return
        io.open(target, "w", encoding="utf-8", newline="\n").write(broken)
        rows, _ = run_cap_tests()
        flipped = bool(rows) and (pick(rows, "①") != "passed" or pick(rows, "③") != "passed")
        flipped_note = ("拆夹子后 ①=%s ③=%s" % (pick(rows, "①"), pick(rows, "③"))) if rows else "拆夹子后单测没跑起来"
    finally:
        shutil.copyfile(bak, target)
        os.remove(bak)
    rows2, _ = run_cap_tests()
    back = bool(rows2) and all(pick(rows2, m) == "passed" for m in ("①", "②", "③", "④", "⑤"))
    ok("g_discriminative", flipped and back, "%s（应为红）；还原后全绿=%s" % (flipped_note, back))


# ───────────────────────── 四种子 ─────────────────────────


SRC_FILES = ["game/src/sim/score.ts", "game/src/data/score-table.ts",
             "game/src/sim/customer.ts", "game/src/sim/menu.ts"]
SRC_LINE = re.compile(r"#\s*src-sha256 ([0-9a-f]{16})")


def src_digest():
    """被改过的四个源文件的**内容**指纹。

    用内容不用 mtime：`g_discriminative` 会把 `score.ts` 备份-改坏-还原，
    还原后 mtime 变了但内容没变 —— 按 mtime 判会把「缓存不新鲜」这条判成假红。
    """
    h = hashlib.sha256()
    for rel_path in SRC_FILES:
        with io.open(os.path.join(ROOT, rel_path), "rb") as f:
            h.update(f.read())
    return h.hexdigest()[:16]


def head_short():
    try:
        p = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                           capture_output=True, text=True)
        return (p.stdout or "").strip()
    except Exception:  # noqa: BLE001
        return ""


def standin_numbers():
    """（批 MB47′）读 `game/data/standin-latest.json`（UTF-8 JSON，替身自己写）。

    返回 ((四个月均, commit 短哈希), "") 或 (None, 人话错误) —— 读不出时**显式给原因**，不静默当空。
    """
    rel = os.path.relpath(SEED_JSON, ROOT)
    if not os.path.exists(SEED_JSON):
        return None, "缺 %s（替身没产出读数）" % rel
    try:
        doc = json.loads(io.open(SEED_JSON, encoding="utf-8").read())
        rows = doc.get("seeds") or []
        nums = [int(round(float(r["avgRevenue"]))) for r in rows]
        commit = str(doc.get("commit") or "")
    except Exception as exc:  # noqa: BLE001
        return None, "读 %s 失败：%s" % (rel, exc)
    if not nums:
        return None, "%s 里 seeds 是空的" % rel
    return (nums, commit), ""


def run_standin():
    """现跑替身（8–10 分钟）。读数由替身自己写进 `data/standin-latest.json`，这里只负责起进程。"""
    subprocess.run(["npx", "vitest", "run", "--config", "vitest.probe.config.ts", "-t", "替身"],
                   cwd=GAME, shell=True)
    return True


def seeds_check(run_now):
    if run_now:
        run_standin()
        print("替身跑完，读数在 %s" % os.path.relpath(SEED_JSON, ROOT), flush=True)
    parsed, err = standin_numbers()
    nums, commit = parsed if parsed else ([], "")
    if not nums:
        ok("e_seeds_unchanged", False, err or "JSON 里没解析到四个数")
        return
    fresh, why_f = _S.seed_fresh(commit)
    why = "" if fresh else why_f
    ok("e_seeds_unchanged", nums == SEEDS_BASELINE and fresh,
       "四种子 %s vs 基线 %s%s（读自 %s · commit %s）" % (
           nums, SEEDS_BASELINE, "" if fresh else "；" + why,
           os.path.relpath(SEED_JSON, ROOT), commit or "?"))


# ───────────────────────── 界面 ─────────────────────────


def boot(pg, url):
    pg.goto(url, wait_until="load")
    # 批 MB50' 起：新档首屏要等玩家第一次点按才拉 Phaser（canvas 随之出现）；探针模拟这次交互信号。
    pg.evaluate("window.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))")
    pg.wait_for_selector("#game canvas", timeout=25000)
    pg.wait_for_timeout(1200)


def open_shop(pg):
    """开张：选第一个铺面 → 点「开张营业」；没有开张弹窗就直接走。"""
    if pg.locator("button[data-open]").count():
        stalls = pg.locator("[data-site]")       # 铺面卡片是 `button[data-site="alley"…]`
        if stalls.count():
            stalls.first.click()
            pg.wait_for_timeout(200)
        btn = pg.locator("button[data-open]")
        if btn.count() and btn.first.is_enabled():
            btn.first.click()
        pg.wait_for_timeout(800)


def pressed_transform(pg, sel, shot=None):
    """按住不放，读 computed transform（并可选截图 —— 截图必须在**按住的当口**拍），再松开。"""
    box = pg.locator(sel).bounding_box()
    if not box:
        return "no-box"
    cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    pg.mouse.move(cx, cy)
    pg.mouse.down()
    pg.wait_for_timeout(120)
    tf = pg.evaluate(
        "(s) => { const el = document.querySelector(s); return el ? getComputedStyle(el).transform : 'no-el'; }", sel)
    if shot:
        pg.screenshot(path=shot)
    pg.mouse.up()
    pg.wait_for_timeout(150)
    return tf


def dy_of(tf):
    m = re.match(r"matrix\(1, 0, 0, 1, 0, ([-0-9.]+)\)", (tf or "").strip())
    return float(m.group(1)) if m else None


def icon_check(b, url):
    """P1059：店铺名框前的招牌图标必须是 48×48。

    **坑（本批当场踩到）**：`getBoundingClientRect` 报的是**屏幕像素**，舞台有整体缩放
    （1440×900 客窗下 1024 宽舞台被缩到 1365 → 48 会报成 56）。所以这里开一个
    **1024×768 的客窗**（缩放正好 1），再看 48；同时报出 computed 与「rect ÷ 舞台缩放」，
    三者一致才算真的 48 —— 只报 rect 会在缩放视口下永远红，只报 computed 又看不见缩放假象。
    """
    ctx = b.new_context(viewport={"width": 1024, "height": 768})
    pg = ctx.new_page()
    boot(pg, url)
    open_shop(pg)
    tab = pg.locator('button[data-tab="shop"]')
    if tab.count():
        tab.first.click()
        pg.wait_for_timeout(900)
    got = pg.evaluate(
        """(s) => {
             const el = document.querySelector(s);
             if (!el) return null;
             const r = el.getBoundingClientRect();
             const st = getComputedStyle(el);
             const de = getComputedStyle(document.documentElement);
             const stageW = parseFloat(de.getPropertyValue('--stage-w')) || 1024;
             const stage = document.documentElement.getBoundingClientRect
               ? document.documentElement.getBoundingClientRect().width : 0;
             return { w: r.width, h: r.height, cw: st.width, ch: st.height,
                      scale: stage ? stage / stageW : 0,
                      paneHidden: !!el.closest('.pane').hasAttribute('hidden') }; }""",
        '.pane[data-pane="shop"] .shopmark .ic')
    pg.screenshot(path=os.path.join(EVID, "w1-icon48.png"))
    ctx.close()
    if not got:
        return {"ok": False, "note": "店铺页里没有 .shopmark .ic（`icon('shop','lg')` 没挂上？）"}
    scale = got["scale"] or 1.0
    eff = got["w"] / scale
    good = (abs(got["w"] - 48) < 1.5 and abs(eff - 48) < 1.5 and got["cw"] == "48px"
            and got["ch"] == "48px" and not got["paneHidden"])
    return {"ok": good,
            "note": "1024×768 客窗：rect %.1f×%.1f · computed %s/%s · 舞台缩放 %.3f · rect÷缩放 %.1f%s"
                    % (got["w"], got["h"], got["cw"], got["ch"], scale, eff,
                       "" if not got["paneHidden"] else "（页面是隐藏的！）")}


def runtime_checks(p, url, only):
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1440, "height": 900})
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    boot(pg, url)
    open_shop(pg)

    if not only or only == "f_tree_assert":
        v, why = _T.check_tree(pg)
        ok("f_tree_assert", v, why)

    if not only or only == "i_colors_unchanged":
        # 本批**只删了一个 0 引用的画布色**（sourSauce），12 个界面变量必须一个都不变。
        # 这条是「别让它静默变绿」的正面写法：before 钉在**本批起点提交**（BASELINE_COMMIT），
        # 不取 `HEAD`（那会拿"改完的 HEAD"跟自己比，永远 0 变化 —— mb34 的 `i_colors_recorded` 就是这样天然失效的）。
        keys = ["ink", "ink2", "wood", "sand", "cream", "paper2", "paper", "red", "orange", "green", "gold", "blue"]
        before_src = subprocess.run(["git", "show", "%s:game/src/ui/hud.css" % BASELINE_COMMIT],
                                    cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout
        before = {}
        block = re.search(r":root\s*\{([^{}]*)\}", before_src, re.S)
        for line in (block.group(1) if block else "").splitlines():
            m = re.match(r"\s*--([a-z0-9-]+)\s*:\s*([^;]+);", line)
            if m:
                before[m.group(1)] = m.group(2).strip()
        live = pg.evaluate(
            """(keys) => { const s = getComputedStyle(document.documentElement); const o = {};
                 for (const k of keys) o[k] = s.getPropertyValue('--' + k).trim(); return o; }""", keys)
        changed = [k for k in keys if (before.get(k, "").lower() != (live.get(k) or "").lower())]
        os.makedirs(EVID, exist_ok=True)
        with io.open(os.path.join(EVID, "w1-colors-batch.txt"), "w", encoding="utf-8") as f:
            f.write("# 12 个界面变量 · 本批起点 %s（before）vs 页面实测（after）\n" % BASELINE_COMMIT)
            for k in keys:
                f.write("--%-7s before=%s after=%s%s\n"
                        % (k, before.get(k, "(缺)"), live.get(k, "(缺)"),
                           "" if before.get(k, "").lower() == (live.get(k) or "").lower() else "   ← 变了"))
        ok("i_colors_unchanged", not changed,
           "12 个界面变量对 %s 逐值比对，变了 %d 个%s"
           % (BASELINE_COMMIT, len(changed), "" if not changed else "：" + ",".join(changed)))

    if not only or only == "a_press_shift":
        prep = "[data-openpill].pill.prep"
        live = "[data-openpill].pill.live"
        if not pg.locator(prep).count():
            # 已经开过门（有存档）——那就先打烊回到 prep 不可得，直接报红说明
            ok("a_press_shift", False, "拿不到 `.pill.prep`（页面可能已在营业中）")
        else:
            pg.screenshot(path=os.path.join(EVID, "w1-press-prep-idle.png"))
            tf_prep = pressed_transform(pg, prep, os.path.join(EVID, "w1-press-prep-down.png"))
            dy_prep = dy_of(tf_prep)
            # 注意：`mouse.down` + `mouse.up` 落在按钮上**本身就是一次点击** —— 上面那次按压
            # 已经把门开了（prep → live）。所以这里先等 live 出现，等不到才补一次点击。
            try:
                pg.wait_for_selector(live, timeout=5000)
            except Exception:
                pg.locator(prep).click()
                pg.wait_for_timeout(1200)
            tf_live = pressed_transform(pg, live, os.path.join(EVID, "w1-press-live-down.png"))
            dy_live = dy_of(tf_live)
            # 证据自证：两张「按下」截图必须不是同一张图（否则说明截图拍在了别的时刻，等于没证）
            shots_differ = True
            a = os.path.join(EVID, "w1-press-prep-down.png")
            b2 = os.path.join(EVID, "w1-press-live-down.png")
            if os.path.exists(a) and os.path.exists(b2):
                shots_differ = io.open(a, "rb").read() != io.open(b2, "rb").read()
            ok("a_press_shift",
               dy_prep is not None and abs(dy_prep - 1.0) < 0.01 and dy_live in (None, 0.0) and shots_differ,
               "可点 prep 按下 transform=%s（位移 %s px）· 纯展示 live 按下 transform=%s（位移 %s px）"
               % (tf_prep, dy_prep, tf_live, dy_live)
               + ("· 两张按下截图不同 ✓" if shots_differ else "· 两张按下截图**一模一样**（证据没拍住）"))

    if not only or only == "b_icon48":
        got = icon_check(b, url)
        ok("b_icon48", bool(got) and got.get("ok"), got.get("note", "拿不到 .shopmark .ic"))

    if not only:
        ok("h_no_pageerror", not errs, "pageerror %d 条%s" % (len(errs), "：" + errs[0][:100] if errs else ""))

    ctx.close()
    b.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4247/")
    ap.add_argument("--run-seeds", action="store_true", help="现跑替身（8–10 分钟）")
    ap.add_argument("--only", default="", help="只跑某一项（调试用）")
    args = ap.parse_args()

    os.makedirs(EVID, exist_ok=True)
    clamp_checks()
    seeds_check(args.run_seeds)
    with sync_playwright() as p:
        runtime_checks(p, args.url, args.only)
    if not args.only:
        discriminative()

    with io.open(os.path.join(EVID, "mb36-probe.json"), "w", encoding="utf-8") as f:
        json.dump({"checks": checks, "detail": detail}, f, ensure_ascii=False, indent=2)

    bad = [k for k, v in checks.items() if not v]
    n, good = len(checks), len(checks) - len(bad)
    print("\n%d 项 · %d 过 · %d 红" % (n, good, len(bad)))
    if bad:
        print("红：" + ", ".join(bad))
    print("mb36_probe %d/%d" % (good, n))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
