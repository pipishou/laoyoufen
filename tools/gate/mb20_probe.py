# -*- coding: utf-8 -*-
"""批 MB20′ / P890 探针：三件关键摆设能不能选位，选了之后布局与两个出口真的动。

判据分六组（A 源码 / B 真跑测试 / C 运行时 / D 判别力 / E 经济 / F 页面错），
全部 true 才算这一批做完。默认位是 0/0，所以「没动过手的玩家经济一格不变」
这条要用 `e_econ_untouched` + 四种子一起证。

用法：
    python -X utf8 tools/gate/mb20_probe.py --url http://localhost:4346/
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GAME = ROOT / "game"
EVIDENCE = GAME / "data/evidence/mb20-2026-12-09"
SLOTS_TS = GAME / "src/data/slots.ts"
SIM_TS = GAME / "src/sim/slots.ts"
SAVE_TS = GAME / "src/sim/save.ts"
PANEL_TS = GAME / "src/ui/panels/shop-sections-b.ts"
STATE_TS = GAME / "src/sim/state.ts"
ECON = {
    "balance.ts": GAME / "src/data/balance.ts",
    "market.ts": GAME / "src/sim/market.ts",
}

URL = "http://localhost:4246/"
ROWS: list[dict] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    ROWS.append({"name": name, "ok": bool(ok), "detail": detail})
    print(("  OK   " if ok else "  FAIL ") + name + ("  " + detail if detail else ""))


def text(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def code_only(src: str, comment: str = "//") -> str:
    out = []
    for line in src.splitlines():
        i = line.find(comment)
        out.append(line[:i] if i >= 0 else line)
    return "\n".join(out)


# ---------------- A 组：源码 ----------------

def part_source() -> None:
    slots = text(SLOTS_TS)
    sim = text(SIM_TS)
    save = text(SAVE_TS)
    panel = text(PANEL_TS)
    state = text(STATE_TS)

    ids = re.search(r"export const FIXTURES[^=]*=\s*\[(.*?)\n\](?:\s+as const)?;", slots, re.S)
    body = ids.group(1) if ids else ""
    # 件与位的 id 缩进不同（件 4 空格、位 8 空格），用缩进区分，别靠字段顺序
    order = re.findall(r'(?m)^\s{4}id:\s*"([a-z_]+)",', body)
    check(
        "a_fixtures_three",
        order == ["sign", "wok", "prep", "awning", "lantern"],
        "FIXTURES %d 件 = %s（批 MB20′ 三件 + 批 MB21′ 副窗 P901 两件）" % (len(order), order),
    )

    # 每件三个位子、总和 0、默认位 0
    blocks = re.findall(r"positions:\s*\[(.*?)\n\s{4}\],", body, re.S)
    sums_ok, dflt_ok, counts = True, True, []
    for blk in blocks:
        # 进店与耐心是两行写的，分别取再配对
        atk = re.findall(r"attractPct:\s*(-?[\d.]+)", blk)
        pat = re.findall(r"patiencePct:\s*(-?[\d.]+)", blk)
        pairs = list(zip(atk, pat))
        counts.append(len(pairs))
        if not pairs or len(atk) != len(pat):
            sums_ok = False
            continue
        total = round(sum(float(a) + float(b) for a, b in pairs), 6)
        if total != 0:
            sums_ok = False
        a0, b0 = float(pairs[0][0]), float(pairs[0][1])
        if abs(a0) > 1e-9 or abs(b0) > 1e-9:
            dflt_ok = False
    check("a_positions_three_each", counts == [3] * len(counts) and len(counts) >= 3, "每件候选位 = %s" % (counts,))
    check("a_sum_zero", sums_ok, "每件三位的 进店+耐心 总和恒 0")
    check("a_default_zero", dflt_ok, "默认位（第一条）进店 0 / 耐心 0")
    check(
        "a_line_pct",
        "FIXTURE_LINE_PCT = 0.02" in slots and "FIXTURE_LINE_PCT" in sim,
        "同边加成 2% 一处定义、两处用",
    )

    # 只算真摆上的那件（否则没买也能拿加成 / used 会超 cap）
    gate = all(
        s in sim
        for s in (
            "export function slotWant(",
            "export function fixturePlaced(",
            "fixturePlaced(state, fx.id) ? fixturePos(state, fx.id) : null",
            "if (want[fx.kind] <= 0) continue;",
        )
    )
    check("a_placed_gate", gate, "slotWant / fixturePlaced / 未买不占格 三处都在")

    # 存档白名单 + 面板出口 + 状态字段
    wiring = [
        "FIXTURES" in save and "FIXTURE_POS_IDS" in save,
        'data-act="setfixture"' in panel,
        "fixtures?" in state,
        "setFixture" in text(GAME / "src/ui/panels/types.ts"),
        'case "setfixture"' in text(GAME / "src/ui/panels/dispatch.ts"),
    ]
    check("a_wiring", all(wiring), "存档清洗 / 面板出口 / 状态字段 / 动作 四件齐 = %s" % (wiring,))


# ---------------- B 组：真跑测试 ----------------

def part_tests() -> None:
    proc = subprocess.run(
        ["npx", "vitest", "run", "tools/mb20.test.ts"],
        cwd=GAME, capture_output=True, text=True, encoding="utf-8",
        errors="replace", shell=True,
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    m = re.search(r"Tests\s+(\d+)\s+passed", out)
    n = int(m.group(1)) if m else 0
    check("b_mb20_tests", n >= 15 and "failed" not in out, "mb20.test.ts %d passed（要求 ≥15）" % n)


# ---------------- C 组：运行时 ----------------

READ = """
() => {
  const s = window.__laoyou.state;
  const rows = [...document.querySelectorAll('[data-act="setfixture"]')];
  const head = document.querySelector('[data-fixture-summary]');
  return {
    fixtures: JSON.parse(JSON.stringify(s.venue.fixtures || {})),
    gear: (s.gear || []).slice(),
    rows: rows.map((b) => ({ id: b.getAttribute('data-id'), on: b.classList.contains('on') })),
    head: head ? head.textContent.trim() : '',
  };
}
"""

GRID = """
() => {
  const cells = [...document.querySelectorAll('[data-slot-cell]')].map((c) => ({
    x: +c.getAttribute('data-x'), y: +c.getAttribute('data-y'),
    label: (c.textContent || '').trim(),
  }));
  return cells;
}
"""


def open_page(browser, w: int, h: int):
    """复用 mb15b_probe 的进店流程（选店面 → 选口味 → 开门 → 等 phase=open）。"""
    import mb15b_probe as M  # 同目录

    M.URL = URL
    ctx, pg = M.open_page(browser, w, h)
    # 店面页（96 格与选位按钮都在这）
    pg.evaluate("() => document.querySelector('[data-tab=\"shop\"]')?.click()")
    pg.wait_for_timeout(400)
    return ctx, pg


def part_runtime(browser) -> None:
    ctx, pg = open_page(browser, 375, 667)
    errs: list[str] = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    try:
        snap = pg.evaluate(READ)
        ids = [r["id"] for r in snap["rows"]]
        # 批 MB21′（副窗 fork45 / P901）：件从三件长到五件，选位按钮 9 → 15；
        # 另有 1 枚「都按中间摆」（data-id="all|middle"）不属某一件，所以按前缀分开数。
        per_item = [i for i in ids if i != "all|middle"]
        check(
            "c_panel_rows",
            len(per_item) == 15 and len(set(i.split("|")[0] for i in per_item)) == 5,
            "选位按钮 %d 枚（五件×三位，另有 all|middle 回默认）= %s" % (len(per_item), sorted(per_item)[:3]),
        )
        check(
            "c_default_words",
            "招牌在正门 · 老灶在居中那口 · 案台在摆在中间" in snap["head"],
            "抬头：%s" % (snap["head"][:60],),
        )
        # 买一件门面件，招牌才会真上场
        pg.evaluate(
            """() => {
              const s = window.__laoyou.state;
              if (!(s.gear || []).includes('banner')) s.gear = [...(s.gear || []), 'banner'];
              if (s.equipment) s.equipment.bench = Math.max(2, s.equipment.bench || 0);
              window.__laoyou.refresh();
            }"""
        )
        pg.wait_for_timeout(200)
        before = pg.evaluate(GRID)
        at47 = [c for c in before if c["x"] == 4 and c["y"] == 7]
        check("c_grid_sign_main", bool(at47) and at47[0]["label"] == "招牌", "默认 (4,7) = 招牌")

        pg.evaluate("() => document.querySelector('[data-act=\"setfixture\"][data-id=\"sign|alley\"]').click()")
        pg.wait_for_timeout(250)
        after = pg.evaluate(READ)
        grid = pg.evaluate(GRID)
        at17 = [c for c in grid if c["x"] == 1 and c["y"] == 7]
        at47b = [c for c in grid if c["x"] == 4 and c["y"] == 7]
        check("c_click_sets", after["fixtures"].get("sign") == "alley", "点了巷口 ⇒ fixtures=%s" % (after["fixtures"],))
        check("c_words_follow", "招牌在巷口" in after["head"], "抬头：%s" % (after["head"][:60],))
        check("c_grid_moves", bool(at17) and at17[0]["label"] == "招牌" and (not at47b or at47b[0]["label"] != "招牌"),
              "(1,7)=%s · (4,7)=%s" % (at17[0]["label"] if at17 else "-", at47b[0]["label"] if at47b else "-"))

        # 存档：重新加载后还在巷口
        pg.evaluate("() => window.__laoyou.refresh()")
        pg.wait_for_timeout(1400)
        pg.reload(wait_until="domcontentloaded")
        pg.wait_for_function("() => !!window.__laoyou", timeout=20000)
        pg.wait_for_timeout(600)
        pg.evaluate(
            """() => {
              const L = window.__laoyou;
              if (L.state.phase !== 'open') {
                const c = document.querySelector('.sitecard[data-site="alley"]'); if (c) c.click();
                const go = document.querySelector('[data-open]'); if (go) go.click();
              }
            }"""
        )
        pg.wait_for_function("() => window.__laoyou.state.phase === 'open'", timeout=20000)
        pg.evaluate("() => document.querySelector('[data-tab=\"shop\"]')?.click()")
        pg.wait_for_timeout(400)
        back = pg.evaluate(READ)
        check("c_persist", back["fixtures"].get("sign") == "alley", "重载后 fixtures=%s" % (back["fixtures"],))

        # D1 判别力：清掉选位 ⇒ 回正门（说明画面读的是状态，不是写死的字）
        pg.evaluate(
            """() => {
              const s = window.__laoyou.state;
              delete s.venue.fixtures.sign;
              window.__laoyou.refresh();
            }"""
        )
        pg.wait_for_timeout(250)
        g2 = pg.evaluate(GRID)
        s2 = pg.evaluate(READ)
        at47c = [c for c in g2 if c["x"] == 4 and c["y"] == 7]
        check("d_clear_back", at47c and at47c[0]["label"] == "招牌" and "招牌在正门" in s2["head"],
              "(4,7)=%s · 抬头含正门 = %s" % (at47c[0]["label"] if at47c else "-", "招牌在正门" in s2["head"]))

        # D2 判别力：没有门面件时，招牌不占格（这就是 fixturePlaced 那道门）
        pg.evaluate(
            """() => {
              const s = window.__laoyou.state;
              s.gear = [];
              s.venue.fixtures = { sign: 'alley' };
              window.__laoyou.refresh();
            }"""
        )
        pg.wait_for_timeout(250)
        g3 = pg.evaluate(GRID)
        labeled = [c for c in g3 if c["label"] == "招牌"]
        check("d_gate_no_gear", len(labeled) == 0, "无门面件时带「招牌」的格子 = %d（要求 0）" % len(labeled))

        check("f_no_pageerror", len(errs) == 0, "pageerror %d 条" % len(errs))
    finally:
        ctx.close()


# ---------------- E 组：经济 ----------------

def pick(path: Path, key: str) -> str:
    if not path.exists():
        return "?"
    src = text(path)
    # 两种写法都要认：对象字面量里的 `key: 12,` 与 `export const KEY = 0.34;`
    m = re.search(r"^\s*%s\s*:\s*([\d.]+)" % key, src, re.M)
    if not m:
        m = re.search(r"^\s*(?:export\s+)?const\s+%s\s*=\s*([\d.]+)" % key, src, re.M)
    return m.group(1) if m else "?"


def part_econ() -> None:
    got = {
        "queueMax": pick(ECON["balance.ts"], "queueMax"),
        "patienceScale": pick(ECON["balance.ts"], "patienceScale"),
        "MARKET_CHANCE": pick(ECON["market.ts"], "MARKET_CHANCE"),
        "MARKET_CAP": pick(ECON["market.ts"], "MARKET_CAP"),
    }
    want = {"queueMax": "12", "patienceScale": "1.5", "MARKET_CHANCE": "0.34", "MARKET_CAP": "0.35"}
    check("e_econ_untouched", got == want, " · ".join("%s %s" % kv for kv in got.items()))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4346/")
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()
    global URL
    URL = args.url

    EVIDENCE.mkdir(parents=True, exist_ok=True)
    print("== A 源码 ==")
    part_source()
    print("== B 真跑测试 ==")
    part_tests()
    if not args.no_browser:
        print("== C/D/F 运行时（%s） ==" % URL)
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                part_runtime(browser)
            finally:
                browser.close()
    print("== E 经济 ==")
    part_econ()

    bad = [r for r in ROWS if not r["ok"]]
    print("\n%d 条 · 不通过 %d" % (len(ROWS), len(bad)))
    (EVIDENCE / "mb20_probe").mkdir(parents=True, exist_ok=True)
    (EVIDENCE / "mb20_probe" / "probe.json").write_text(
        json.dumps({"url": URL, "rows": ROWS}, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return 0 if not bad else 2


if __name__ == "__main__":
    sys.exit(main())
