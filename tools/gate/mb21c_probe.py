# -*- coding: utf-8 -*-
"""批 MB21′ / P901–P904 探针：可选位从三件做到五件、加成随扩建缩放、一键回默认、手册多一页。

判据分五组（A 源码 / B 真跑测试 / C 运行时 / D 判别力 / E 经济与越界），全部 true 才算做完。

用法：
    python -X utf8 tools/gate/mb21c_probe.py --url http://localhost:4251/
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GAME = ROOT / "game"
EVIDENCE = GAME / "data/evidence/mb22-2026-12-09"
SLOTS_TS = GAME / "src/data/slots.ts"
SIM_TS = GAME / "src/sim/slots.ts"
PANEL_TS = GAME / "src/ui/panels/shop-sections-b.ts"
MANUAL_TS = GAME / "src/data/manual.ts"
ECON = {
    "balance.ts": GAME / "src/data/balance.ts",
    "market.ts": GAME / "src/sim/market.ts",
}
# 红线：这三个文件一个字都不许动（回默认必须复用已有的 setfixture 动作）
FROZEN = [
    GAME / "src/main.ts",
    GAME / "src/ui/panels.ts",
    GAME / "src/ui/panels/dispatch.ts",
]

URL = "http://localhost:4251/"
ROWS: list[dict] = []

DEFAULTS = {
    "sign": "main",
    "wok": "middle",
    "prep": "middle",
    "awning": "middle",
    "lantern": "middle",
}
DEFAULT_WORDS = "招牌在正门 · 老灶在居中那口 · 案台在摆在中间"


def check(name: str, ok: bool, detail: str = "") -> None:
    ROWS.append({"name": name, "ok": bool(ok), "detail": detail})
    print(("  OK   " if ok else "  FAIL ") + name + ("  " + detail if detail else ""))


def text(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def fixture_segments(src: str) -> tuple[list[str], dict[str, str]]:
    """把 FIXTURES 表按件切开：件 id 是 4 空格缩进，位 id 是 8 空格缩进。"""
    m = re.search(r"export const FIXTURES[^=]*=\s*\[(.*?)\n\](?:\s+as const)?;", src, re.S)
    body = m.group(1) if m else ""
    hits = [(mm.start(), mm.group(1)) for mm in re.finditer(r'(?m)^\s{4}id:\s*"([a-z_]+)",', body)]
    order = [fid for _, fid in hits]
    segs: dict[str, str] = {}
    for i, (pos, fid) in enumerate(hits):
        end = hits[i + 1][0] if i + 1 < len(hits) else len(body)
        segs[fid] = body[pos:end]
    return order, segs


# ---------------- A 组：源码 ----------------


def part_source() -> None:
    slots = text(SLOTS_TS)
    sim = text(SIM_TS)
    panel = text(PANEL_TS)
    manual = text(MANUAL_TS)

    order, segs = fixture_segments(slots)
    check(
        "a_fixtures_five",
        order[:5] == ["sign", "wok", "prep", "awning", "lantern"] and len(order) >= 5,
        "FIXTURES = %s" % (order,),
    )

    counts = {fid: len(re.findall(r'side:\s*"(?:front|middle|back)"', seg)) for fid, seg in segs.items()}
    check(
        "a_positions_three_each",
        all(v == 3 for v in counts.values()) and len(counts) >= 5,
        "每件位数 = %s" % (counts,),
    )

    bad_sum: list[str] = []
    bad_default: list[str] = []
    for fid, seg in segs.items():
        att = [float(x) for x in re.findall(r"attractPct:\s*(-?[\d.]+)", seg)]
        pat = [float(x) for x in re.findall(r"patiencePct:\s*(-?[\d.]+)", seg)]
        sides = re.findall(r'side:\s*"(front|middle|back)"', seg)
        if len(att) != 3 or len(pat) != 3:
            bad_sum.append("%s 位数不对 att=%d pat=%d" % (fid, len(att), len(pat)))
            continue
        for i, (a, p) in enumerate(zip(att, pat)):
            if abs(a + p) > 1e-9:
                bad_sum.append("%s#%d %s+%s" % (fid, i, a, p))
        if att[0] != 0 or pat[0] != 0 or sides[0] != "middle":
            bad_default.append("%s 默认位 %s/%s side=%s" % (fid, att[0], pat[0], sides[0]))
    check("a_sum_zero", not bad_sum, "三位总和恒 0（%s）" % ("坏：%s" % bad_sum if bad_sum else "全件通过"))
    check("a_default_zero", not bad_default, "默认位 0/0 且在中间（%s）" % ("坏：%s" % bad_default if bad_default else "全件通过"))

    gates = {}
    for fid in ("awning", "lantern"):
        seg = segs.get(fid, "")
        g = re.search(r"gate:\s*\{(.*?)\n\s{4}\}", seg, re.S)
        gates[fid] = g.group(1) if g else ""
    gate_ok = all(
        ("kind:" in v) and ("level:" in v) and ("why:" in v) and len(re.search(r'why:\s*"([^"]*)"', v).group(1)) > 8
        for v in gates.values()
        if v
    ) and all(gates.values())
    check("a_gate_two", gate_ok, "新两件各带一道门 = %s" % ({k: bool(v) for k, v in gates.items()},))

    check(
        "a_scale_const",
        "export const FIXTURE_SCALE_PER_LEVEL = 0.02;" in slots
        and "export function fixtureScale(" in sim
        and "1 + FIXTURE_SCALE_PER_LEVEL * level" in sim,
        "1 + 0.02 × 扩建档（系数与出口都在）",
    )
    check(
        "a_all_consts",
        'export const FIXTURE_ALL_ID = "all";' in slots and 'export const FIXTURE_ALL_POS = "middle";' in slots,
        "一键回默认的两个常量",
    )
    check(
        "a_batch_reuses_action",
        "if (id === FIXTURE_ALL_ID)" in sim
        and 'data-act="setfixture" data-id="${FIXTURE_ALL_ID}|${FIXTURE_ALL_POS}"' in panel
        and sim.count('case "setfixture"') == 0,
        "回默认走的是已有的 setfixture 动作",
    )
    check(
        "a_panel_scaled_words",
        "fixturePosPct" in panel and "data-fixture-scale" in panel,
        "按钮上显示的是当前店面大小下的数",
    )
    check(
        "a_manual_page",
        'id: "m.fixtures"' in manual
        and "body: FIXTURE_PAGE_BODY," in manual
        and "export const MANUAL_TOTAL = MANUAL_PAGES.length" in manual,
        "手册新页存在，页数仍由表自己数出来",
    )
    check(
        "a_manual_numbers_from_table",
        "FIXTURES.filter" in manual and "FX_DOOR" in manual and "FX_BACK" in manual,
        "占比与位子名从 FIXTURES 取，不是手写",
    )

    save_src = text(GAME / "src/sim/save.ts")
    check(
        "a_save_whitelist",
        'for (const id of ["sign", "wok", "prep"])' not in save_src,
        "sim/save.ts 读档清洗必须数据驱动（当前硬编码三件 ⇒ 新两件的选位活不过重载）",
    )

    frozen = subprocess.run(
        ["git", "diff", "--name-only", "--"] + [str(p) for p in FROZEN],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    touched = [l for l in frozen.stdout.splitlines() if l.strip()]
    check("a_frozen_untouched", not touched, "main.ts / panels.ts / dispatch.ts 改动 = %s" % (touched or "无",))


# ---------------- B 组：真跑测试 ----------------


def part_tests() -> None:
    # Windows 上 npx 是 .cmd，subprocess 直呼会 WinError 2 ⇒ 必须走 shell
    r = subprocess.run(
        "npx vitest run --no-file-parallelism tools/mb21c.test.ts",
        cwd=str(GAME),
        capture_output=True,
        text=True,
        shell=True,
    )
    tail = (r.stdout or "").strip().splitlines()[-3:]
    check("b_mb21c_tests", r.returncode == 0, "vitest tools/mb21c.test.ts → %s" % (" / ".join(tail),))


# ---------------- C/D/F 组：运行时 ----------------

READ = """
() => {
  const s = window.__laoyou.state;
  const rows = [...document.querySelectorAll('[data-fixture]')].map((r) => ({
    id: r.getAttribute('data-fixture'),
    locked: r.classList.contains('locked'),
    // 批 MB22′ / P928：判「不出现」要两处都查（tag2 与 lmeta），所以整行与两处都读出来
    text: (r.textContent || '').replace(/\s+/g, ' ').trim(),
    tags: [...r.querySelectorAll('.tag2')].map((t) => (t.textContent || '').trim()),
    metas: [...r.querySelectorAll('.lmeta')].map((t) => (t.textContent || '').trim()),
  }));
  const btns = [...document.querySelectorAll('[data-act="setfixture"]')].map((b) => ({
    id: b.getAttribute('data-id'),
    on: b.classList.contains('on'),
    text: (b.textContent || '').trim(),
  }));
  const head = document.querySelector('[data-fixture-summary]');
  const scale = document.querySelector('[data-fixture-scale]');
  const note = document.querySelector('[data-fixture-seats-note]');
  const sechds = [...document.querySelectorAll('.sechd')].map((d) => (d.textContent || '').trim());
  return {
    fixtures: JSON.parse(JSON.stringify(s.venue.fixtures || {})),
    expansion: s.venue.expansion,
    gradeLevel: s.gradeLevel,
    rows: rows,
    btns: btns,
    head: head ? head.textContent.trim() : '',
    scale: scale ? scale.textContent.trim() : '',
    seatsNote: note ? note.textContent.trim() : '',
    sechds: sechds,
    tableOn: document.querySelectorAll('.gc.on.table').length,
  };
}
"""

GRID = """
() => [...document.querySelectorAll('[data-slot-cell]')].map((c) => ({
  x: +c.getAttribute('data-x'),
  y: +c.getAttribute('data-y'),
  label: (c.textContent || '').trim(),
}))
"""


def open_page(browser, w: int, h: int):
    import mb15b_probe as M  # 同目录

    M.URL = URL
    ctx, pg = M.open_page(browser, w, h)
    pg.evaluate("() => document.querySelector('[data-tab=\"shop\"]')?.click()")
    pg.wait_for_timeout(400)
    return ctx, pg


def click(pg, data_id: str) -> None:
    js = '() => document.querySelector(\'[data-act="setfixture"][data-id="%s"]\')?.click()' % data_id
    pg.evaluate(js)


def shot(pg, name: str) -> None:
    try:
        pg.screenshot(path=str(EVIDENCE / name), full_page=False)
    except Exception as exc:  # 截图失败不该让判据假红
        print("  (截图 %s 失败：%s)" % (name, exc))


def reopen(pg) -> None:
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


def part_runtime(browser) -> None:
    ctx, pg = open_page(browser, 375, 667)
    errs: list[str] = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    try:
        snap = pg.evaluate(READ)
        ids = [r["id"] for r in snap["rows"]]
        check("c_rows_five", ids[:5] == ["sign", "wok", "prep", "awning", "lantern"], "面板行 = %s" % (ids,))

        btn_ids = [b["id"] for b in snap["btns"]]
        pos_ids = [i for i in btn_ids if not i.startswith("all|")]
        check("c_buttons_fifteen", len(pos_ids) == 15, "选位按钮 %d 枚" % len(pos_ids))
        check("c_reset_button", btn_ids.count("all|middle") == 1, "回默认按钮 = %d 枚" % btn_ids.count("all|middle"))
        check("c_default_words", DEFAULT_WORDS in snap["head"], "抬头：%s" % (snap["head"][:70],))
        check(
            "c_locked_gated",
            all(r["locked"] for r in snap["rows"] if r["id"] in ("awning", "lantern")),
            "门没开的两件在面板上标着「门没开」",
        )
        check("c_scale_l0", "×1.00" in snap["scale"], snap["scale"][:60])
        b0 = next(b for b in snap["btns"] if b["id"] == "sign|alley")
        check("c_words_l0", "进店+4%" in b0["text"], b0["text"])
        shot(pg, "01-default-l0.png")

        # 开门：第 3 档扩建 + 第 5 段
        pg.evaluate(
            """() => {
              const s = window.__laoyou.state;
              s.venue.expansion = 3;
              s.gradeLevel = 5;
              window.__laoyou.refresh();
            }"""
        )
        pg.wait_for_timeout(350)
        snap3 = pg.evaluate(READ)
        grid3 = pg.evaluate(GRID)
        labels = [c["label"] for c in grid3]
        check("c_grid_named", "雨棚" in labels and "灯笼" in labels, "96 格里出现：%s" % ([l for l in labels if l in ("雨棚", "灯笼")],))
        check(
            "c_unlocked",
            not any(r["locked"] for r in snap3["rows"] if r["id"] in ("awning", "lantern")),
            "门开了之后两件不再标「门没开」",
        )
        check("c_scale_l3", "×1.06" in snap3["scale"], snap3["scale"][:60])
        shot(pg, "02-gates-open-l3.png")

        # 第 4 档：同一个选位的数必须变大
        pg.evaluate(
            """() => {
              const s = window.__laoyou.state;
              s.venue.expansion = 4;
              window.__laoyou.refresh();
            }"""
        )
        pg.wait_for_timeout(350)
        snap4 = pg.evaluate(READ)
        b4 = next(b for b in snap4["btns"] if b["id"] == "sign|alley")
        check("c_scale_l4", "×1.08" in snap4["scale"], snap4["scale"][:60])
        check(
            "c_words_scale",
            b4["text"] != b0["text"] and "4.3" in b4["text"],
            "expansion 0 → 4：%s ⇒ %s" % (b0["text"], b4["text"]),
        )

        # 真点几个位子
        for target in ["sign|alley", "wok|door", "prep|door", "awning|door", "lantern|inner"]:
            click(pg, target)
            pg.wait_for_timeout(160)
        snap5 = pg.evaluate(READ)
        fx5 = snap5["fixtures"]
        check(
            "c_click_sets",
            fx5.get("sign") == "alley"
            and fx5.get("wok") == "door"
            and fx5.get("prep") == "door"
            and fx5.get("awning") == "door"
            and fx5.get("lantern") == "inner",
            "fixtures = %s" % (fx5,),
        )
        check("c_words_follow", "招牌在巷口" in snap5["head"], "抬头：%s" % (snap5["head"][:70],))
        shot(pg, "03-picked-l4.png")

        # 一键回默认
        click(pg, "all|middle")
        pg.wait_for_timeout(350)
        snap6 = pg.evaluate(READ)
        check(
            "c_reset_all",
            all(snap6["fixtures"].get(k) == v for k, v in DEFAULTS.items()),
            "回默认后 fixtures = %s" % (snap6["fixtures"],),
        )
        check("c_reset_words", DEFAULT_WORDS in snap6["head"], "抬头：%s" % (snap6["head"][:80],))
        on_ids = sorted(b["id"] for b in snap6["btns"] if b["on"])
        want_on = sorted("%s|%s" % (k, v) for k, v in DEFAULTS.items())
        check("c_reset_on", on_ids == want_on, "亮着的按钮 = %s" % (on_ids,))
        shot(pg, "04-after-reset.png")

        # 存档（老三件）：重载后仍是默认
        pg.evaluate("() => window.__laoyou.refresh()")
        pg.wait_for_timeout(1200)
        reopen(pg)
        snap7 = pg.evaluate(READ)
        base = {k: v for k, v in DEFAULTS.items() if k in ("sign", "wok", "prep")}
        check(
            "c_persist_base",
            all(snap7["fixtures"].get(k) == v for k, v in base.items()),
            "重载后老三件 = %s" % ({k: snap7["fixtures"].get(k) for k in base},),
        )

        # 存档（新两件）：选位必须活过重载 —— 读档清洗在 sim/save.ts:407，只认 sign/wok/prep
        pg.evaluate(
            """() => {
              const s = window.__laoyou.state;
              s.venue.expansion = 4;
              s.gradeLevel = 5;
              window.__laoyou.refresh();
            }"""
        )
        pg.wait_for_timeout(300)
        click(pg, "awning|door")
        pg.wait_for_timeout(160)
        click(pg, "lantern|inner")
        pg.wait_for_timeout(160)
        pg.evaluate("() => window.__laoyou.refresh()")
        pg.wait_for_timeout(1200)
        reopen(pg)
        snap8 = pg.evaluate(READ)
        check(
            "c_persist_new_two",
            snap8["fixtures"].get("awning") == "door" and snap8["fixtures"].get("lantern") == "inner",
            "重载后新两件 = awning:%s lantern:%s（save.ts 读档清洗只认三件时必红）"
            % (snap8["fixtures"].get("awning"), snap8["fixtures"].get("lantern")),
        )

        # D 判别力：把一件的选位从状态里抹掉 ⇒ 画面回到默认（说明读的是状态）
        pg.evaluate(
            """() => {
              const s = window.__laoyou.state;
              s.venue.fixtures.awning = 'door';
              window.__laoyou.refresh();
            }"""
        )
        pg.wait_for_timeout(250)
        moved = pg.evaluate(GRID)
        at54 = [c for c in moved if c["x"] == 2 and c["y"] == 4]
        pg.evaluate(
            """() => {
              const s = window.__laoyou.state;
              delete s.venue.fixtures.awning;
              window.__laoyou.refresh();
            }"""
        )
        pg.wait_for_timeout(250)
        back = pg.evaluate(GRID)
        at54b = [c for c in back if c["x"] == 2 and c["y"] == 4]
        check(
            "d_state_driven",
            bool(at54) and at54[0]["label"] == "雨棚" and bool(at54b) and at54b[0]["label"] != "雨棚",
            "选到门口 (2,4)=%s ⇒ 抹掉后 (2,4)=%s" % (at54[0]["label"] if at54 else "-", at54b[0]["label"] if at54b else "-"),
        )

        # D 判别力：把门关上（扩建退回 0）⇒ 两件立刻不占格
        pg.evaluate(
            """() => {
              const s = window.__laoyou.state;
              s.venue.expansion = 0;
              s.gradeLevel = 0;
              window.__laoyou.refresh();
            }"""
        )
        pg.wait_for_timeout(300)
        closed = pg.evaluate(GRID)
        labels2 = [c["label"] for c in closed]
        check(
            "d_gate_closes",
            "雨棚" not in labels2 and "灯笼" not in labels2,
            "门关上之后带「雨棚 / 灯笼」的格子 = %d" % len([l for l in labels2 if l in ("雨棚", "灯笼")]),
        )

        # ── 批 MB22′ / P928 + P927 ─────────────────────────────────────────
        # 判据 8：默认档（门没开）五件行里不许出现「桌位不够」
        dflt_quota = [r["id"] for r in snap["rows"] if "桌位不够" in r["text"]]
        # 判据 7：座位 1 张 + 两门全开 ⇒ 灯笼那行说「桌位不够」，tag2 与 lmeta 两处都不说「还没到手」
        pg.evaluate(
            """() => {
              const s = window.__laoyou.state;
              s.venue.expansion = 3;
              s.gradeLevel = 5;
              s.venue.seats = 1;
              window.__laoyou.refresh();
            }"""
        )
        pg.wait_for_timeout(350)
        snapq = pg.evaluate(READ)
        lantern = next(r for r in snapq["rows"] if r["id"] == "lantern")
        awning = next(r for r in snapq["rows"] if r["id"] == "awning")
        stale = [t for t in (lantern["tags"] + lantern["metas"]) if "还没到手" in t]
        quota_ok = (
            "桌位不够" in lantern["text"]
            and "桌位不够（现有 1 张）" in lantern["text"]
            and "还没到手" not in lantern["text"]
            and not stale
            and "桌位不够" not in awning["text"]
            and lantern["locked"]
        )
        panel_src = text(PANEL_TS)
        check(
            "c_quota_words",
            (not dflt_quota) and quota_ok and "slotWant(s)[fx.kind]" in panel_src and "名额" not in panel_src,
            "默认档「桌位不够」%d 处；座位 1 张时灯笼行：%s" % (len(dflt_quota), lantern["text"][:70]),
        )

        # 判据 9 + 10：说明句在场；96 格与 data-x/data-y 分布不变；抬头「桌 N/…」的数字没被动过
        gridq = pg.evaluate(GRID)
        pairs = {(c["x"], c["y"]) for c in gridq}
        xs = {c["x"] for c in gridq}
        ys = {c["y"] for c in gridq}
        note = snapq["seatsNote"]
        head_txt = " ".join(snapq["sechds"])
        m = re.search(r"桌 (\d+)/(\d+)", head_txt)
        diff = subprocess.run(
            ["git", "diff", "a19dab4", "--", "game/src/ui/panels/shop-sections-b.ts"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        ).stdout
        removed = [l for l in diff.splitlines() if l.startswith("-") and not l.startswith("---")]
        kept = not any(("layoutSummary(" in l) or ("filledCount(" in l) or ("stageCells(" in l) for l in removed)
        check(
            "c_seats_note",
            "占一张桌位" in note
            and len(gridq) == 96
            and len(pairs) == 96
            and len(xs) * len(ys) == 96
            and m is not None
            and int(m.group(1)) == snapq["tableOn"]
            and kept,
            "说明句：%s｜抬头 桌 %s/%s · 实心桌格 %d｜96 格 %d 个（唯一 %d）"
            % (note[:34], m.group(1) if m else "?", m.group(2) if m else "?", snapq["tableOn"], len(gridq), len(pairs)),
        )

        check("f_no_pageerror", len(errs) == 0, "pageerror %d 条" % len(errs))
    finally:
        ctx.close()


# ---------------- E 组：经济 ----------------


def pick(path: Path, key: str) -> str:
    if not path.exists():
        return "?"
    src = text(path)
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
    # 判据 12（静态对账）：本批只改说法 —— src 下只许动这两个文件，四种子才可能逐位不变
    # （基线 121 817 / 157 120 / 152 490 / 119 529；替身由主窗统一跑，本窗不跑）
    changed = subprocess.run(
        ["git", "diff", "--name-only", "a19dab4", "--", "game/src"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    ).stdout.split()
    allowed = {"game/src/sim/slots.ts", "game/src/ui/panels/shop-sections-b.ts"}
    scope_ok = set(changed) <= allowed
    check(
        "e_econ_untouched",
        got == want and scope_ok,
        " · ".join("%s %s" % kv for kv in got.items()) + "｜src 改动 = %s" % (changed or "无",),
    )

    sim = text(SIM_TS)
    check(
        "e_scale_only_in_bonus",
        "const k = fixtureScale(state);" in sim and sim.count("fixtureScale(state)") == 2,
        "缩放只在 fixtureBonus / fixturePosPct 里乘一次",
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4251/")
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

        with sync_playwright() as p:
            browser = p.chromium.launch()
            part_runtime(browser)
            browser.close()
    print("== E 经济 ==")
    part_econ()

    bad = [r for r in ROWS if not r["ok"]]
    (EVIDENCE / "probe.json").write_text(
        json.dumps({"url": URL, "checks": ROWS}, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("%d/%d true · %s" % (len(ROWS) - len(bad), len(ROWS), URL))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
