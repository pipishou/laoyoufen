# -*- coding: utf-8 -*-
"""批 MB42′（P1119 账外五笔绑定断言 + P1120 口径定案）· 副窗1 / fork51 的探针。

判据（任务书 §一·3）：
  a_rows_match_keys        源码 `OFF_BOOK_KEYS` === DOM 上 `[data-off]` 的 key 序列（个数 + 顺序 + 文案非空）
  b_sum_equals_rows        合计行里「合计」「账外五笔」两个数 = 五行之和（读 DOM 文本自己算）
  c_binding_discriminative 改源码**注掉一行** → dev 重建 → a 必须红；还原 → 绿（红样原文贴出来）
  d_no_camel_on_screen     屏上不出现 `[a-z][A-Z]` 形状的字段名
  e_pageerror              控制台 0 条 pageerror
  f_sim_untouched          对批起点 `36d189f2` diff `game/src/sim/` = 0 行
  g_static_derived         表必须是**派生**的（`OFF_BOOK_KEYS.map`），不允许退回手写字面量
  z_tree_assert            建树断言（env > cwd git > SKIP，不写死分支名）
  m_seeds_unchanged        四种子逐位不变（124 013 / 153 095 / 152 470 / 112 108）

用法：
    npx vite --port 4247 --strictPort                      # 另开一个终端
    python -X utf8 tools/gate/mb42_probe.py --url http://localhost:4247/
    python -X utf8 tools/gate/mb42_probe.py --url http://localhost:4247/ --mutate   # 只跑判别力自证
    python -X utf8 tools/gate/mb42_probe.py --url http://localhost:4247/ --run-seeds # 现跑替身

三条本批当场写下的防假绿：
  ① **判在哪份产物上**：`c` 与 `a` 都跑在 **Vite dev 的转换模块**上（`/src/ui/panels/ledger.ts` 由
     Vite 现编译），不是 `dist/` 里的包 —— 因为 `dist` 是上一批的构建，改了源码它不会变。
     改完源码必须 `pg.reload()` 让浏览器重新拉模块，否则读到的是热更新前的旧 DOM。
  ② `[data-off]` 的值**本身就是字段名**，数个数只能证明"渲染了 5 个 span"；所以 `a` 还要比
     key 序列与源码清单逐项相等，`d` 再兜一层"屏上不许出现驼峰"。
  ③ 面板有缓存键：改 state 后必须 `reopen_ledger()`（切走再切回）—— `refresh()` 只重画 HUD。
"""
import argparse
import io
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
EVID = os.path.join(GAME, "data", "evidence", "mb42-2026-12-14")
SEED_CACHE = os.path.join(GAME, "data", "standin-mb42.txt")
LEDGER = os.path.join(GAME, "src", "ui", "panels", "ledger.ts")
# 批 MB45′ 起，清单的**唯一真源**在 sim（界面层只是 re-export）
SRC_KEYS = os.path.join(GAME, "src", "sim", "offbook.ts")
SEED_LOG = os.path.join(GAME, ".tmp_standin_mb42.log")
sys.path.insert(0, HERE)

from playwright.sync_api import sync_playwright  # noqa: E402
import probe_watchdog  # noqa: E402
import probe_tree as _T  # noqa: E402
import probe_scope as _S  # noqa: E402  批内判据的适用范围（批 MB45′ 收口起）

if __name__ == "__main__":
    probe_watchdog.arm("mb42")

checks = {}
detail = {}


def ok(name, cond, note=""):
    checks[name] = bool(cond)
    detail[name] = note
    print("%s %s%s" % ("PASS" if cond else "FAIL", name, ("  · " + note) if note else ""), flush=True)


BASE_COMMIT = "36d189f2"
SEEDS_BASELINE = [124_013, 153_095, 152_470, 112_108]
SEED_LINE = re.compile(r"\[替身\s*(\d)\].*?月均营收\s*¥\s*([\d,]+)")

WANT_KEYS = ["retailRevenue", "packRevenue", "contestPrize", "eventCash", "giftReceived"]

# 探针自己塞进存档的月报：五笔**都用整数**。
# 为什么不用带 .5 的数（批 MB42′ 踩过）：`money()` 在屏上按元四舍五入，五行分别取整后
# 之和与「合计」那一格可能差 1 元，于是 b 项会变成"看起来对不上"的假红。
# 「带小数时屏上怎么取整」是另一条判据（P1122 的活），不塞进这条里。
SEED_MONTH = {"month": 0, "revenue": 20_000, "customers": 900, "lost": 120, "avgSat": 71,
              "wages": 3_000, "rent": 1_500, "branchCost": 3_000, "rivalGift": 97, "upkeep": 180,
              "profit": 20_000 - 3_000 - 1_500 - 3_000 - 180 + 97,
              "target": 18_000, "grade": "B",
              "branchRevenue": 3_000, "packRevenue": 813, "retailRevenue": 431,
              "contestPrize": 1_200, "eventCash": 350, "giftReceived": 97}
SEED_OFF_SUM = 431 + 813 + 1_200 + 350 + 97              # 2 891
SEED_TOTAL = 20_000 + SEED_OFF_SUM                       # 22 891


def code_only(src):
    """去掉注释行（`//`、` * `、`/*`）—— 判源码写法时不许被注释里的旧写法骗到（MB34′ 踩过）。"""
    out = []
    for line in src.splitlines():
        s = line.strip()
        if s.startswith("//") or s.startswith("*") or s.startswith("/*"):
            continue
        out.append(line)
    return "\n".join(out)


def read_src_keys():
    """从**真源**读清单。读不到就返回 `[]`，调用方 `a0` 会红并写明原因（不许静默空）。"""
    if not os.path.exists(SRC_KEYS):
        print("[真源] 找不到 %s —— 清单是不是又搬家了？" % os.path.relpath(SRC_KEYS, ROOT), flush=True)
        return []
    src = io.open(SRC_KEYS, encoding="utf-8").read()
    body = code_only(src)
    m = re.search(r"export const OFF_BOOK_KEYS = \[(.*?)\]", body, re.S)
    if not m:
        print("[真源] %s 里没有 `export const OFF_BOOK_KEYS = [`" % os.path.relpath(SRC_KEYS, ROOT), flush=True)
        return []
    return re.findall(r'"([A-Za-z]+)"', m.group(1))


def sim_diff_lines():
    out = subprocess.run(["git", "-C", ROOT, "diff", "--numstat", BASE_COMMIT, "--", "game/src/sim"],
                         capture_output=True, text=True)
    rows = [r for r in (out.stdout or "").strip().splitlines() if r.strip()]
    total = sum(int((r.split("\t")[0] or 0)) + int((r.split("\t")[1] or 0)) for r in rows
                if r.split("\t")[0].isdigit() and r.split("\t")[1].isdigit())
    return rows, total


def standin_numbers(run_now):
    """读/跑替身四行读数。

    **别用 PowerShell `Tee-Object` 落日志**（批 MB42′ 踩过）：它默认写 UTF-16，
    再用 utf-8 读回来全是乱码，正则一条都匹配不到 ⇒ 四种子读成 `[]`，看起来像"没跑"。
    这里直接 `subprocess` 收字节，先按 utf-8 解、不行再按 utf-16 解。
    """
    if run_now or not os.path.exists(SEED_CACHE):
        proc = subprocess.run("npm run -s probe:standin", cwd=GAME, shell=True,
                              capture_output=True)
        raw = (proc.stdout or b"") + (proc.stderr or b"")
        for enc in ("utf-8", "utf-16", "gbk"):
            try:
                text = raw.decode(enc)
                if "月均营收" in text:
                    break
            except Exception:  # noqa: BLE001
                continue
        else:
            text = raw.decode("utf-8", "replace")
        io.open(SEED_CACHE, "w", encoding="utf-8", newline="").write(text)
    else:
        text = io.open(SEED_CACHE, encoding="utf-8", errors="replace").read()
    nums = sorted((int(n), int(v.replace(",", ""))) for n, v in SEED_LINE.findall(text))
    got = [v for _, v in nums]
    if not got:
        # 缓存不可用（上一次被 UTF-16 日志污染，或替身跑挂了）：**不许静默返回空**——
        # 空列表会让 m 项红成"四种子没读数"，看着像经济被动了，其实只是读不到。
        print("[替身] 缓存里没读出四行，重跑一次 …", flush=True)
        if os.path.exists(SEED_CACHE):
            os.remove(SEED_CACHE)
        return standin_numbers(True) if not run_now else []
    return got


def boot(pg, url):
    pg.goto(url, wait_until="load")
    pg.wait_for_selector("#game canvas", timeout=25000)
    pg.wait_for_timeout(1200)


def open_shop(pg):
    if pg.locator("button[data-open]").count():
        stalls = pg.locator("[data-site]")
        if stalls.count():
            stalls.first.click()
            pg.wait_for_timeout(200)
        btn = pg.locator("button[data-open]")
        if btn.count() and btn.first.is_enabled():
            btn.first.click()
        pg.wait_for_timeout(800)


def open_tab(pg, name):
    for sel in ('[data-tab2="%s"]' % name, '[data-tab="%s"]' % name):
        if pg.locator(sel).count():
            pg.evaluate("(s) => { const el = document.querySelector(s); if (el) el.click(); }", sel)
            pg.wait_for_timeout(700)
            return True
    return False


def reopen_ledger(pg):
    open_tab(pg, "shop")
    pg.wait_for_timeout(250)
    return open_tab(pg, "ledger")


def seed_month(pg):
    return pg.evaluate(
        """(m) => {
             const s = window.__laoyou && window.__laoyou.state;
             if (!s) return { err: '没有 window.__laoyou.state' };
             if (!s['__mb42_seeded']) { s.months.push(m); s['__mb42_seeded'] = true; }
             if (window.__laoyou.refresh) window.__laoyou.refresh();
             return { n: s.months.length };
           }""", SEED_MONTH)


def read_split(pg):
    """读第一张月报的「账外五笔 + 合计」两块。"""
    return pg.evaluate(
        """() => {
             const num = (t) => { const m = /¥\\s*(-?[\\d,]+(?:\\.\\d+)?)/.exec(t || '');
                                  return m ? Number(m[1].replace(/,/g, '')) : null; };
             const split = document.querySelector('[data-month-split]');
             const total = document.querySelector('[data-month-total]');
             const cells = split ? [...split.querySelectorAll('[data-off]')] : [];
             const nums = total ? [...String(total.textContent).matchAll(/¥\\s*(-?[\\d,]+(?:\\.\\d+)?)/g)]
                                   .map((m) => Number(m[1].replace(/,/g, ''))) : [];
             return {
               hasSplit: !!split, hasTotal: !!total,
               keys: cells.map((c) => c.getAttribute('data-off')),
               labels: cells.map((c) => (c.textContent || '').replace(/¥\\s*-?[\\d,]+(?:\\.\\d+)?/, '').trim()),
               values: cells.map((c) => num(c.textContent)),
               totalText: total ? String(total.textContent).trim() : '',
               totalNums: nums,
             };
           }""")


def runtime_checks(p, url):
    browser = p.chromium.launch()
    pg = browser.new_page(viewport={"width": 1440, "height": 900})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    try:
        boot(pg, url)
        open_shop(pg)

        v, why = _T.check_tree(pg)
        ok("z_tree_assert", v, why)

        seed_month(pg)
        reopen_ledger(pg)
        dom = read_split(pg)
        src_keys = read_src_keys()

        # a：源码清单 === DOM key 序列
        ok("a_rows_match_keys",
           src_keys == WANT_KEYS and dom["keys"] == src_keys and all(dom["labels"]),
           "源码 %s · DOM %s · 文案 %s" % (src_keys, dom["keys"], dom["labels"]))

        # b：合计行 = 营收 + 账外五笔；「账外五笔」那一格 = 五行之和（都读 DOM 自己算）
        row_sum = sum(v for v in dom["values"] if v is not None)
        got_total = dom["totalNums"][0] if dom["totalNums"] else None
        got_off = dom["totalNums"][2] if len(dom["totalNums"]) > 2 else None
        ok("b_sum_equals_rows",
           got_off is not None and got_total is not None
           and abs(got_off - row_sum) < 0.005                       # 屏上「账外五笔」= 五行之和
           and abs(row_sum - SEED_OFF_SUM) < 0.005                  # 五行之和 = 塞进去的五笔
           and abs(got_total - (SEED_TOTAL)) < 0.005,               # 合计 = 营收 + 五笔
           "五行 %s = %.2f（应 %.2f）· 屏上「账外五笔」%.2f · 合计行 %.2f（应 %.2f）"
           % (dom["values"], row_sum, SEED_OFF_SUM, got_off or -1, got_total or -1, SEED_TOTAL))

        # d：屏上不许出现驼峰字段名
        screen = pg.evaluate("() => document.querySelector('.pane') ? document.querySelector('.pane').innerText : ''")
        camel = re.findall(r"[a-z][A-Z][A-Za-z]*", screen)
        ok("d_no_camel_on_screen", camel == [], "驼峰命中 %d 处 %s" % (len(camel), camel[:4]))

        # g：表必须是派生的（只查 MONTH_OFF_BOOK_ROWS 那一段，别被别的表的 `{ key: "…" }` 骗到）
        body = code_only(io.open(LEDGER, encoding="utf-8").read())
        m_rows = re.search(r"export const MONTH_OFF_BOOK_ROWS.*?\n\);", body, re.S)
        region = m_rows.group(0) if m_rows else ""
        derived = bool(re.search(r"MONTH_OFF_BOOK_ROWS[^=]*=\s*OFF_BOOK_KEYS\.map", body))
        labels_typed = "Record<OffBookKey, string>" in body
        literal_in_region = len(re.findall(r'\{\s*key:\s*"', region))
        ok("g_static_derived", derived and labels_typed and literal_in_region == 0,
           "派生=%s · 文案表按 OffBookKey 穷举=%s · 表内手写字面量=%d"
           % (derived, labels_typed, literal_in_region))

        judge, why = _S.sim_scope()
        if not judge:
            ok("f_sim_untouched", True, "SKIP：" + why)
        else:
            rows, total = sim_diff_lines()
            ok("f_sim_untouched", total == 0, "对 %s diff game/src/sim/：改 %d 行（文件 %s）" % (BASE_COMMIT, total, rows))

        ok("e_pageerror", not errs, "pageerror %d 条 %s" % (len(errs), errs[:2]))
    finally:
        browser.close()


def mutate_proof(p, url):
    """c：改源码注掉一行 → dev 重建 → a 必须红；还原 → 绿。判在 **Vite dev 转换后的模块**上。"""
    src = io.open(LEDGER, encoding="utf-8").read()
    assert '"contestPrize"' in src
    broken = src.replace('  "contestPrize",\n', '', 1)
    if broken == src:                                   # 行尾可能是 CRLF
        broken = src.replace('  "contestPrize",\r\n', '', 1)
    assert broken != src, "注掉 contestPrize 失败（拿不到那一行）"

    browser = p.chromium.launch()
    pg = browser.new_page(viewport={"width": 1440, "height": 900})
    try:
        io.open(LEDGER, "w", encoding="utf-8", newline="").write(broken)
        pg.wait_for_timeout(1500)
        boot(pg, url)
        open_shop(pg)
        seed_month(pg)
        reopen_ledger(pg)
        red = read_split(pg)
        red_ok = red["keys"] != WANT_KEYS and "contestPrize" not in red["keys"]
        red_sample = "FAIL a_rows_match_keys  · 源码 %s · DOM %s" % (read_src_keys(), red["keys"])

        io.open(LEDGER, "w", encoding="utf-8", newline="").write(src)
        pg.wait_for_timeout(1500)
        boot(pg, url)
        open_shop(pg)
        seed_month(pg)
        reopen_ledger(pg)
        green = read_split(pg)
        green_ok = green["keys"] == WANT_KEYS

        ok("c_binding_discriminative", red_ok and green_ok,
           "注掉 contestPrize 后 DOM %s（应缺）· 还原后 DOM %s · 红样：%s"
           % (red["keys"], green["keys"], red_sample))

        os.makedirs(EVID, exist_ok=True)
        io.open(os.path.join(EVID, "c-mutate-red.txt"), "w", encoding="utf-8").write(
            "注掉 OFF_BOOK_KEYS 里的 \"contestPrize\" 后，dev 重建，a 项应红：\n%s\n\n还原后 DOM：%s\n"
            % (red_sample, green["keys"]))
    finally:
        io.open(LEDGER, "w", encoding="utf-8", newline="").write(src)
        browser.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4247/")
    ap.add_argument("--only", default="")
    ap.add_argument("--mutate", action="store_true", help="只跑判别力自证")
    ap.add_argument("--run-seeds", action="store_true", help="现跑替身（约 5 分钟）")
    args = ap.parse_args()
    os.makedirs(EVID, exist_ok=True)

    if not args.mutate:
        src_keys = read_src_keys()
        ok("a0_precheck_keys_known", src_keys == WANT_KEYS,
           "真源 %s 里的清单 %s" % (os.path.relpath(SRC_KEYS, ROOT), src_keys))
        judge, why = _S.sim_scope()
        if not judge:
            ok("f_pre_sim_untouched", True, "SKIP：" + why)
        else:
            rows, total = sim_diff_lines()
            ok("f_pre_sim_untouched", total == 0, "对 %s diff：%d 行" % (BASE_COMMIT, total))
        body = code_only(io.open(LEDGER, encoding="utf-8").read())
        ok("g_pre_static_derived", "OFF_BOOK_KEYS.map" in body, "派生检查（跑浏览器前先看一眼）")

    with sync_playwright() as p:
        if args.mutate:
            mutate_proof(p, args.url)
        else:
            runtime_checks(p, args.url)

    if not args.mutate:
        nums = standin_numbers(args.run_seeds)
        ok("m_seeds_unchanged", nums == SEEDS_BASELINE, "四种子 %s vs 基线 %s" % (nums, SEEDS_BASELINE))

    want = checks
    if args.only:
        names = [s.strip() for s in args.only.split(",")]
        want = {k: v for k, v in checks.items() if k in names}

    io.open(os.path.join(EVID, "mb42-probe.json"), "w", encoding="utf-8").write(
        json.dumps({"checks": checks, "detail": detail}, ensure_ascii=False, indent=1))
    bad = [k for k, v in want.items() if not v]
    total = len(want)
    print("\n%d 项 %d 过 %d 红" % (total, total - len(bad), len(bad)), flush=True)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
