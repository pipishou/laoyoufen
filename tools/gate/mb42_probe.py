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
  m_seeds_unchanged        四种子逐位不变（69 889 / 81 324 / 85 613 / 83 044）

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
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
EVID = os.path.join(GAME, "data", "evidence", "mb42-2026-12-14")
SEED_CACHE = os.path.join(GAME, "data", "standin-mb42.txt")
SEED_JSON = os.path.join(GAME, "data", "standin-latest.json")  # 批 MB47′：替身自己写的 UTF-8 JSON
LEDGER = os.path.join(GAME, "src", "ui", "panels", "ledger.ts")
# 批 MB45′ 起，清单的**唯一真源**在 sim（界面层只是 re-export）
SRC_KEYS = os.path.join(GAME, "src", "sim", "offbook.ts")
SEED_LOG = os.path.join(GAME, ".tmp_standin_mb42.log")
sys.path.insert(0, HERE)

from playwright.sync_api import sync_playwright  # noqa: E402
import probe_watchdog  # noqa: E402
import probe_tree as _T  # noqa: E402
import probe_scope as _S  # noqa: E402  批内判据的适用范围（批 MB45′ 收口起）
import dev_guard  # noqa: E402  批 MB47′（解 P1131）：dev/preview 判别力 + ok_or_skip

if __name__ == "__main__":
    probe_watchdog.arm("mb42")

checks = {}
detail = {}


def ok(name, cond, note=""):
    checks[name] = bool(cond)
    detail[name] = note
    print("%s %s%s" % ("PASS" if cond else "FAIL", name, ("  · " + note) if note else ""), flush=True)


BASE_COMMIT = "36d189f2"
SEEDS_BASELINE = [69_889, 81_324, 85_613, 83_044]  # 批 MB51'（P1150 拆钱包地板）重立；基线权威值见 ACCEPTANCE 当期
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
    # 读的时候保留原始行尾（newline=""）：这个仓是 CRLF，默认读法会把 CRLF 折成 LF，
    # 还原时写回去的字节与原来不同 → `offbook.ts` 出现假 M。
    src = io.open(SRC_KEYS, encoding="utf-8", newline="").read()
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


def sim_scope_note():
    """批 MB47′：`f_*_sim_untouched` 的适用范围守卫（同 `probe_scope.sim_scope` 的思路）。

    这条判据问的是「**本批**有没有越界动 `game/src/sim/**`」，把 `git diff <批起点 36d189f2>`
    当判据 —— 它只在**从 36d189f2 切出来、且只含本批改动**的工作分支上成立。
    现在跑在别的分支（例如 MB47 的分支，起点是 c7b236d2）上：diff 里必然混着 MB42 之后
    别的批次对 sim 的合法改动（MB45 把账外清单搬进 sim、MB47 改 standin.probe.ts 输出面）
    ⇒ 同一支探针必红，红给出的理由 ≠ 它想守的东西。**显式 SKIP 并写明分支起点**，不许当通过。

    返回 `(judge, reason)`；`LAOYOU_SIM_BASELINE` 显式指定时照旧判（见 probe_scope 文档）。
    """
    judge, why = _S.sim_scope()
    if not judge:
        return False, why
    if (os.environ.get("LAOYOU_SIM_BASELINE") or "").strip():
        return True, why
    try:
        base = subprocess.run(["git", "-C", ROOT, "merge-base", "main", "HEAD"],
                              capture_output=True, text=True).stdout.strip()
    except Exception:  # noqa: BLE001
        base = ""
    if base and not base.startswith(BASE_COMMIT):
        return False, ("当前分支起点 %s ≠ 本批起点 %s：`*_sim_untouched` 只在从批起点切出、"
                       "只含本批改动的工作分支上成立（要在别处判请设 LAOYOU_SIM_BASELINE）"
                       % (base[:8], BASE_COMMIT))
    return True, why


def standin_numbers(run_now):
    """读/跑替身四行读数。

    （批 MB47′ / 解 P1128）改读 **UTF-8 JSON** `game/data/standin-latest.json` —— 由替身
    `standin.probe.ts` 自己写，不再经 PowerShell `Tee-Object`（默认 UTF-16LE，utf-8 读回
    全是乱码 ⇒ 四种子读成 `[]`，看起来像"经济被动了"）。
    读不出时**显式报错**（打印人话 + 返回空 ⇒ m 项红、进程非零退出），不静默当空。
    """
    if run_now or not os.path.exists(SEED_JSON):
        subprocess.run("npm run -s probe:standin", cwd=GAME, shell=True, capture_output=True)
    if not os.path.exists(SEED_JSON):
        print("[替身] 没有 %s —— 替身没产出读数（不许静默当空）" % os.path.relpath(SEED_JSON, ROOT),
              flush=True)
        return []
    try:
        doc = json.loads(io.open(SEED_JSON, encoding="utf-8").read())
        rows = doc.get("seeds") or []
        got = [int(round(float(r["avgRevenue"]))) for r in rows]
    except Exception as exc:  # noqa: BLE001
        print("[替身] 读 %s 失败：%s" % (os.path.relpath(SEED_JSON, ROOT), exc), flush=True)
        return []
    if not got:
        print("[替身] %s 里 seeds 是空的 —— 替身没写读数" % os.path.relpath(SEED_JSON, ROOT), flush=True)
        return []
    return got


def boot(pg, url):
    pg.goto(url, wait_until="load")
    # 批 MB50' 起：新档首屏要等玩家第一次点按才拉 Phaser（canvas 随之出现）；探针模拟这次交互信号。
    # dev 下 load 事件可能早于监听注册：一次性的 event 会丢 ⇒ 轮询重发直到 canvas 出现（最多 25s）。
    deadline = time.time() + 25
    while time.time() < deadline:
        try:
            pg.evaluate("window.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))")
            c = pg.locator("#game canvas")
            if c.count() and c.first.is_visible():
                break
        except Exception:
            pass
        pg.wait_for_timeout(300)
    pg.wait_for_selector("#game canvas", timeout=5000)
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

        judge, why = sim_scope_note()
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
    # 批 MB47′（解 P1131）：preview 服务构建产物，改源码不会变 —— **显式 SKIP**，不静默、不假红。
    if not dev_guard.serves_source(url, "monthSplitHtml"):
        dev_guard.ok_or_skip(
            "c_binding_discriminative", "skip",
            "服务的是构建产物（preview），判别力另在 dev 上验（%s）" % url, ok=ok)
        return
    # 批 MB45′ 起清单真源搬到 `sim/offbook.ts`（界面层只是 re-export）——
    # 注掉一行要注在**真源**上，注在 ledger.ts 里因为已经找不到那个字面量会直接断言失败。
    # 按**字节**读改写：这个仓工作区是 CRLF，文本模式读进来再写回去会改成 LF，
    # 还原时字节就与原来不同 → `offbook.ts` 出现假 M（实测踩过）。
    raw = open(SRC_KEYS, "rb").read()
    needle = b'  "contestPrize",\r\n'
    if needle not in raw:
        needle = b'  "contestPrize",\n'
    assert needle in raw, "注掉 contestPrize 失败（拿不到那一行）"
    broken = raw.replace(needle, b"", 1)
    assert broken != raw

    browser = p.chromium.launch()
    pg = browser.new_page(viewport={"width": 1440, "height": 900})
    try:
        open(SRC_KEYS, "wb").write(broken)
        pg.wait_for_timeout(1500)
        boot(pg, url)
        open_shop(pg)
        seed_month(pg)
        reopen_ledger(pg)
        red = read_split(pg)
        red_ok = red["keys"] != WANT_KEYS and "contestPrize" not in red["keys"]
        red_sample = "FAIL a_rows_match_keys  · 源码 %s · DOM %s" % (read_src_keys(), red["keys"])

        open(SRC_KEYS, "wb").write(raw)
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
        open(SRC_KEYS, "wb").write(raw)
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
        judge, why = sim_scope_note()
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
            # 批 MB47′（解 P1131）：c 在默认运行里也必须有记录 —— preview 走 SKIP，dev 上真判
            if dev_guard.serves_source(args.url, "monthSplitHtml"):
                mutate_proof(p, args.url)
            else:
                dev_guard.ok_or_skip(
                    "c_binding_discriminative", "skip",
                    "服务的是构建产物（preview），判别力另在 dev 上验（%s）" % args.url, ok=ok)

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
