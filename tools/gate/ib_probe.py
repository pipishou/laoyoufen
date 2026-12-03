# -*- coding: utf-8 -*-
"""批 IB′ 探针：熟客回礼的「当场念一句」到底在哪、念完清不清（P657 + P658）。

**开工第一件事就是把这个探针当尺子用，尺子先把前提量出来了：**

任务书说「回礼只在打烊单出现（P657）」「`flow.lastGift` 是死字段，全仓无人读无人清（P658）」。
实测两条都不成立 —— `game/src/main.ts` 的 `tickFeedback()`（`:937-941`）从**第一个提交
`bd121a2`** 起就在做这件事：`if (s.flow.lastGift) { hud.showToast(...); s.flow.lastGift = null; }`。
`tickFeedback` 每游戏分钟跑一次，所以回礼当天就会以 `.toast` 出现（最多迟 1 游戏分钟），
并且当场清空。**再往 `hud.ts` 里塞一个读点，就是第二个消费者**（两个都念、都清，谁先跑谁说话）。

于是这一批真正落地的只有一处：`sim/customer.ts` 里**同一分钟两笔回礼只剩后一笔**（字段只有一个槽，
念它的人在 tick 上，中间那笔被覆盖）—— 改成「还没被念走时并成一条，60 字封顶」。

探针钉的是「现状 + 这一处改动」，并且钉住「不要再加第二个消费者」：
1. 源码：消费者在 `main.ts`（读 + 清都在同一段）、`hud.ts` 里没有 `lastGift`、`customer.ts` 有合并规则；
2. 运行时：开张后注入 → 下一分钟 `.toast` 里念到 → 字段变 `null` → 再等一分钟不重复念；
3. 不打断：不弹模态、不抢焦点、时钟照走；
4. 合并：一条 toast 里能同时装下两笔（+22 与 +18）；
5. 判别力：**打烊前（时钟不走）注入不会出现读点**（证明它由 tick 驱动，不是别处顺手画的）。

跑法：
    cd <repo>
    python -X utf8 tools/gate/ib_probe.py --url http://localhost:4247/
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path

from playwright.sync_api import sync_playwright

from probe_env import pw_url, require_preview

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
GAME = ROOT / "game"
OUT = GAME / "data" / "evidence" / "ib-2026-12-03" / "ib_probe"

HUD_TS = GAME / "src" / "ui" / "hud.ts"
MAIN_TS = GAME / "src" / "main.ts"
CUSTOMER_TS = GAME / "src" / "sim" / "customer.ts"
BALANCE_TS = GAME / "src" / "data" / "balance.ts"
MARKET_TS = GAME / "src" / "sim" / "market.ts"
SAVE_KEY = "laoyou.save.v4"

OWN_FILES = (
    "game/src/sim/customer.ts",
    "tools/gate/ib_probe.py",
    "docs/回礼当场IB′-2026-12-03.md",
    "game/data/evidence/ib-2026-12-03/",
)

GIFT_LINE = "老陈回礼：+22 元"
GIFT_MERGED = "老陈回礼：+22 元；阿珍回礼：+18 元"

checks: dict[str, dict] = {}
URL = ""


def ok(name: str, cond: bool, note: str = "") -> None:
    checks[name] = {"ok": bool(cond), "note": note}
    print(f"{'PASS' if cond else 'FAIL'} {name}" + (f" —— {note}" if note else ""))


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def strip_comments(src: str) -> str:
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    return re.sub(r"^\s*//.*$", "", src, flags=re.M)


IB_COMMITS = ("e67c262", "49bb98f")  # 批 IB' 的代码 + 文档两个 commit


def batch_commits_files(revs: tuple[str, ...]) -> list[str]:
    """本批 commit 改过哪些文件（合并后现场 status 混着别的窗，不能拿来判越界）。"""
    rows: list[str] = []
    for rev in revs:
        out = subprocess.run(
            ["git", "show", "--pretty=format:", "--name-only", rev],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        for line in (out.stdout or "").splitlines():
            name = line.strip().strip('"')
            if name and name not in rows:
                rows.append(name)
    return rows


def git_status() -> list[str]:
    out = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    rows = []
    for line in (out.stdout or "").splitlines():
        if not line.strip():
            continue
        rows.append(line[3:].strip().strip('"') if len(line) > 3 else line.strip())
    return rows


def check_sources() -> None:
    main_src = strip_comments(read_text(MAIN_TS))
    hud = strip_comments(read_text(HUD_TS))
    cust = strip_comments(read_text(CUSTOMER_TS))
    bal = read_text(BALANCE_TS)
    mkt = read_text(MARKET_TS)

    consumer = re.search(
        r"if\s*\(\s*s\.flow\.lastGift\s*\)\s*\{[^}]*hud\.showToast\(s\.flow\.lastGift[^}]*s\.flow\.lastGift\s*=\s*null",
        main_src,
        flags=re.S,
    )
    ok(
        "consumer_in_main",
        consumer is not None,
        "main.ts 的 tickFeedback 里「念一句 + 清空」在同一段（P657/P658 早就实现）"
        if consumer
        else "main.ts 里没找到 lastGift 的消费段",
    )
    line = main_src[: consumer.start()].count("\n") + 1 if consumer else 0
    ok("consumer_line_recorded", line > 0, f"消费段在 main.ts 第 {line} 行（源码去掉注释后的行号，供文档引用）")

    ok(
        "no_second_consumer",
        "lastGift" not in hud,
        "hud.ts 里没有 lastGift —— 本批没有加第二个消费者" if "lastGift" not in hud else "hud.ts 里又出现了 lastGift",
    )
    merge = re.search(r"prevGift\s*&&\s*prevGift\.length\s*<\s*60", cust)
    ok(
        "merge_rule_in_source",
        merge is not None,
        "customer.ts 里有「未念走就并成一条、60 字封顶」" if merge else "customer.ts 里没有合并规则",
    )
    ok("customer_writes_amount", "回礼：+" in cust, "customer.ts 拼的是「名字回礼：+N 元」")

    econ = []
    for name, pat in (
        ("queueMax: 12", r"queueMax:\s*12"),
        ("patienceScale: 1.5", r"patienceScale:\s*1\.5"),
        ("MARKET_CHANCE = 0.34", r"MARKET_CHANCE\s*=\s*0\.34"),
        ("MARKET_CAP = 0.35", r"MARKET_CAP\s*=\s*0\.35"),
    ):
        econ.append(f"{name}={'在' if re.search(pat, bal + mkt) else '丢了'}")
    ok("no_econ_touch", all("在" in e for e in econ), " · ".join(econ))

    # 批 IA′ 合并后改：现场 `git status` 里还有主窗的文件（两窗并行是常态），
    # 拿它判「本批越界」会恒红。判据本意是「IB′ 只碰白名单」，所以问本批 commit 改了哪些文件。
    rows = batch_commits_files(IB_COMMITS)
    bad = [r for r in rows if not any(r == own or r.startswith(own) for own in OWN_FILES)]
    ok(
        "only_own_files",
        bool(rows) and not bad,
        f"本批 commit {len(IB_COMMITS)} 个共改 {len(rows)} 个文件，全在白名单"
        if not bad
        else "越界：" + " / ".join(bad[:6]),
    )


# ---------------------------------------------------------------- 运行时


def reset_sw(page) -> int:
    """摘掉 service worker 与它的缓存。

    仓里有 `public/sw.js`，它把 `index.html` 与 assets 缓存进 `laoyoufen-v1`；不摘干净，
    「build 完了」也可能跑旧包（判别力实验里就撞到过），读数不可信。
    """
    return page.evaluate(
        """async () => {
            const regs = await navigator.serviceWorker.getRegistrations();
            for (const r of regs) await r.unregister();
            const keys = await caches.keys();
            for (const k of keys) await caches.delete(k);
            return (await navigator.serviceWorker.getRegistrations()).length;
        }"""
    )


def gift_toasts(page) -> list[str]:
    return page.evaluate(
        """() => Array.from(document.querySelectorAll('#toasts .toast'))
            .map(n => n.textContent || '').filter(t => t.includes('回礼'))"""
    )


def put_gift(page, text: str) -> None:
    page.evaluate("(text) => { window.__laoyou.state.flow.lastGift = text; }", text)


def last_gift(page):
    return page.evaluate("() => window.__laoyou.state.flow.lastGift")


def wait_gift_toast(page, timeout_ms: int = 3000) -> list[str]:
    """等下一次 tick（1 游戏分钟 ≈ 1 秒）把读点念出来。"""
    waited = 0
    while waited < timeout_ms:
        got = gift_toasts(page)
        if got:
            return got
        page.wait_for_timeout(120)
        waited += 120
    return gift_toasts(page)


def run_checks(browser) -> None:
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    try:
        page.goto(URL, wait_until="load")
        page.wait_for_timeout(800)
        left = reset_sw(page)
        ok("sw_cleared", left == 0, f"摘完 SW 还剩 {left} 个注册（不清会跑旧包，读数不可信）")
        page.reload(wait_until="load")
        page.wait_for_timeout(900)

        card = page.query_selector('.sitecard[data-site="alley"]')
        if card:
            card.click()
            page.wait_for_timeout(250)
            chips = page.query_selector_all("[data-chips] .chip")
            if chips:
                chips[0].click()
            page.wait_for_timeout(200)
            page.click("[data-open]")
            page.wait_for_timeout(700)

        # ① 判别力（反证）：打烊前时钟不走，注入不会出现读点
        phase = page.evaluate("() => window.__laoyou.state.phase")
        ok("phase_prep_before_open", phase == "prep", f"开张前 phase={phase}（时钟不走）")
        put_gift(page, GIFT_LINE)
        page.wait_for_timeout(2400)
        pre = gift_toasts(page)
        pre_field = last_gift(page)
        ok(
            "discriminative_no_tick_no_readout",
            not pre and pre_field == GIFT_LINE,
            f"打烊前注入 2.4 秒：toast {len(pre)} 条、字段仍是 {pre_field!r} ⇒ 读点由 tick 驱动，不是别处画的",
        )

        # ② 开张，让 tick 跑起来
        pill = page.query_selector("[data-openpill]")
        if pill:
            pill.click()
            page.wait_for_timeout(600)
        phase = page.evaluate("() => window.__laoyou.state.phase")
        ok("game_running", phase == "open", f"phase={phase}")

        # ③ 读点出现（白天就能看见，不必等打烊单）
        shown = wait_gift_toast(page)
        ok("readout_appears_during_day", GIFT_LINE in shown, f"#toasts 里念到「{shown[-1] if shown else '（无）'}」")
        page.screenshot(path=str(OUT / "01-gift-toast.png"))

        # ④ 念完清空
        gone = last_gift(page)
        ok("readout_clears", gone is None, f"念完 flow.lastGift = {gone!r}")

        # ⑤ 只念一次：再过两分钟，不重复念
        n1 = len(gift_toasts(page))
        page.wait_for_timeout(2400)
        n2 = len(gift_toasts(page))
        ok("readout_once", n2 <= n1, f"再过 2.4 秒：{n1} → {n2} 条（同一句不重复念）")

        # ⑥ 不打断：不弹模态、焦点不动、时钟照走
        modals = page.evaluate("() => document.querySelectorAll('.modal:not([hidden])').length")
        focus = page.evaluate("() => document.activeElement && document.activeElement.tagName")
        t0 = page.evaluate("() => window.__laoyou.state.flow.minuteOfDay")
        page.wait_for_timeout(1600)
        t1 = page.evaluate("() => window.__laoyou.state.flow.minuteOfDay")
        ok("no_modal", modals == 0, f"可见 .modal = {modals}")
        ok("focus_kept", focus in ("BODY", "CANVAS"), f"activeElement = {focus}")
        ok("clock_not_paused", t1 > t0, f"minuteOfDay {t0} → {t1}（回礼不暂停时钟）")

        # ⑦ 合并：一条 toast 装下两笔（同一分钟两位熟客都回礼）
        put_gift(page, GIFT_MERGED)
        merged = [t for t in wait_gift_toast(page) if "+22" in t and "+18" in t]
        ok(
            "merge_text_one_toast",
            len(merged) == 1,
            f"一条 toast 里同时有 +22 与 +18：{merged[-1] if merged else '（无）'}",
        )
        page.screenshot(path=str(OUT / "02-merge-two.png"))

        # ⑧ 老档兼容：存档里没有 lastGift 字段时 reload 不炸、字段被兜底成 null
        page.evaluate(
            """(key) => {
                const raw = localStorage.getItem(key);
                if (!raw) return;
                const data = JSON.parse(raw);
                if (data.flow) delete data.flow.lastGift;
                localStorage.setItem(key, JSON.stringify(data));
            }""",
            SAVE_KEY,
        )
        page.reload(wait_until="load")
        page.wait_for_timeout(1200)
        old = page.evaluate("() => (window.__laoyou && window.__laoyou.state.flow.lastGift) ?? null")
        ok("old_save_ok", old is None, f"老档 reload 后 flow.lastGift = {old!r}")
        page.screenshot(path=str(OUT / "03-old-save.png"))

        ok("no_pageerror", not errors, "全程 0 条 pageerror" if not errors else f"{len(errors)} 条：{errors[:2]}")
    finally:
        page.close()


def main() -> int:
    global URL
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=pw_url())
    args = ap.parse_args()
    URL = args.url
    require_preview(URL)

    OUT.mkdir(parents=True, exist_ok=True)
    print(f"[ib_probe] 目标 {URL}")
    check_sources()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            run_checks(browser)
        finally:
            browser.close()

    total = len(checks)
    good = sum(1 for c in checks.values() if c["ok"])
    (OUT / "probe.json").write_text(
        json.dumps({"url": URL, "checks": checks, "ok": good, "total": total}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"\n{good} / {total} true")
    return 0 if good == total else 3


if __name__ == "__main__":
    raise SystemExit(main())
