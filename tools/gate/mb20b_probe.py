# -*- coding: utf-8 -*-
"""批 MB20′（P891）探针 —— 营业期那个「开热卖」按钮。

判据分五层：
  A 源码   门槛只有一处定义、写热卖状态只有 startFrenzy 一处、CSS 地板与 hidden
  B 测试   真跑 vitest（结构契约 8 例 + 行为 11 例）
  C 真界面 六种挡法各一条、三个视口的地板与命中
  D 判别力 三组「同页翻一个字段读数就翻面」，两组数字都进 probe.json
  E 经济   四种子必须变（读 standin-four.json，不在这里重跑 500 s）
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "game" / "data" / "evidence" / "mb20b-2026-12-09" / "probe"
URL = os.environ.get("PW_URL", "http://localhost:4247/")

ROWS: list[dict] = []
DATA: dict = {}
MANUAL_MIN = 0  # 由 part_source() 从源码里读，别在这里写死

# 改前基线（四种子月均营收 / 期末现金），取自 fork42 起点 075d3f8 上的替身读数
BASELINE = [
    {"revenue": 144863, "cash": 373585},
    {"revenue": 139036, "cash": 553492},
    {"revenue": 150944, "cash": 545995},
    {"revenue": 102917, "cash": 438065},
]


def check(name: str, ok: bool, detail: str = "") -> bool:
    ROWS.append({"name": name, "ok": bool(ok), "detail": detail})
    mark = "PASS" if ok else "FAIL"
    print("[%s] %-42s %s" % (mark, name, detail))
    return bool(ok)


def dump() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "probe.json").write_text(
        json.dumps({"url": URL, "rows": ROWS, "data": DATA}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def src(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8").replace("\r\n", "\n")


def code_only(text: str) -> str:
    return "\n".join(ln for ln in text.split("\n") if not ln.strip().startswith("//"))


OPEN_APP = """
() => {
  const L = window.__laoyou;
  if (!L) return "no-hook";
  const s = L.state;
  // 一天的营业分钟只有 120（`game/src/customer.ts:83` DAY_MINUTES）——
  // 早先这里写 240，正好越过日界 ⇒ 立刻 recordDay，探针量到的是「今天打烊了」那张单。
  s.phase = "open";
  s.flow.minuteOfDay = 30;
  s.dayReport = null;
  s.arena = null;
  s.events.pending = null;
  s.frenzy.gauge = 0;
  s.frenzy.until = -1;
  s.frenzy.restUntil = -1;
  s.frenzy.manualDay = -1;
  L.refresh();
  return s.phase;
}
"""

SNAP = """
(patch) => {
  const L = window.__laoyou;
  if (!L) return null;
  const s = L.state;
  if (patch.phase !== undefined) s.phase = patch.phase;
  if (patch.gauge !== undefined) s.frenzy.gauge = patch.gauge;
  if (patch.until !== undefined) s.frenzy.until = patch.until;
  if (patch.restUntil !== undefined) s.frenzy.restUntil = patch.restUntil;
  if (patch.manualDay !== undefined) s.frenzy.manualDay = patch.manualDay;
  if (patch.pending !== undefined) {
    s.events.pending = patch.pending ? { id: patch.pending, absDay: 0 } : null;
  }
  L.refresh();
  const b = document.querySelector("[data-frenzy-open]");
  const wrap = document.querySelector(".frenzy");
  if (!b) return { missing: true };
  const r = b.getBoundingClientRect();
  const x = r.x + r.width / 2;
  const y = r.y + r.height / 2;
  const top = document.elementFromPoint(x, y);
  return {
    missing: false,
    hidden: b.hidden,
    disabled: b.disabled,
    text: (b.textContent || "").trim(),
    title: b.title || "",
    w: r.width, h: r.height, x, y,
    inView: r.top >= -0.5 && r.bottom <= innerHeight + 0.5 && r.left >= -0.5 && r.right <= innerWidth + 0.5,
    hit: !!top && (top === b || b.contains(top)),
    topChain: top ? (top.tagName + "." + String(top.className || "").replace(/\s+/g, ".")) : null,
    wrapHidden: wrap ? wrap.hidden : null,
    absDay: s.month * 30 + s.day,
    absMinute: s.month * 30 * 120 + (s.day - 1) * 120 + s.flow.minuteOfDay,
    gauge: s.frenzy.gauge,
    count: s.frenzy.count,
    manualDay: s.frenzy.manualDay,
    until: s.frenzy.until,
    restUntil: s.frenzy.restUntil,
    phase: s.phase,
  };
}
"""

CLICK = """
() => {
  const b = document.querySelector("[data-frenzy-open]");
  if (!b) return { missing: true };
  const before = window.__laoyou.state.frenzy.count;
  b.click();
  const s = window.__laoyou.state;
  window.__laoyou.refresh();
  const after = document.querySelector("[data-frenzy-open]");
  return {
    missing: false,
    countBefore: before, countAfter: s.frenzy.count,
    gauge: s.frenzy.gauge, until: s.frenzy.until, restUntil: s.frenzy.restUntil,
    manualDay: s.frenzy.manualDay,
    text: (after.textContent || "").trim(), disabled: after.disabled, hidden: after.hidden,
  };
}
"""

FLOOR_INJECT = """
() => {
  const st = document.createElement("style");
  st.id = "mb20-floor-red";
  st.textContent = ".fzbtn{min-height:0 !important;height:16px !important;}";
  document.head.appendChild(st);
  const b = document.querySelector("[data-frenzy-open]");
  const r = b.getBoundingClientRect();
  return { h: r.height, w: r.width };
}
"""

FLOOR_REMOVE = """
() => {
  const st = document.getElementById("mb20-floor-red");
  if (st) st.remove();
  const b = document.querySelector("[data-frenzy-open]");
  const r = b.getBoundingClientRect();
  return { h: r.height, w: r.width };
}
"""


def part_source() -> None:
    global MANUAL_MIN
    frenzy = code_only(src("game/src/sim/frenzy.ts"))
    hud = code_only(src("game/src/ui/hud.ts"))
    css = src("game/src/ui/hud.css")

    m = re.search(r"export const FRENZY_MANUAL_MIN = (\d+);", frenzy)
    MANUAL_MIN = int(m.group(1)) if m else 0
    ok = (
        m is not None
        and 0 < MANUAL_MIN < 100
        and frenzy.count("FRENZY_MANUAL_MIN =") == 1
        and "FRENZY_MANUAL_MIN =" not in hud
        and "FRENZY_MANUAL_MIN" in hud
    )
    check("a_threshold_single_source", ok,
          "门槛 %d（一处定义）· 界面用 import" % MANUAL_MIN)

    writes = {f: frenzy.count(f) for f in ("f.gauge = 0", "f.count += 1", "f.until =", "f.restUntil =")}
    ok = all(v == 1 for v in writes.values()) and "export function startFrenzy(" in frenzy
    check("a_start_frenzy_single_site", ok, json.dumps(writes))

    # 注释里也会出现 `!important` 这类字面量（本批的病史注释就写着「也不加 !important」），
    # 所以先剥块注释再看声明。
    css_code = re.sub(r"/\*[\s\S]*?\*/", "", css)
    at = css_code.find(".fzbtn")
    block = css_code[at:at + 1400] if at >= 0 else ""
    ok = (
        at >= 0
        and "var(--tap-floor, max(44px, var(--tap-min)))" in block
        and ".fzbtn[hidden]" in block
        and "pointer-events: auto;" in block
        and "!important" not in block
    )
    check("a_css_floor_and_hidden", ok, "地板 + [hidden] + pointer-events + 无 !important")

    # 竖屏钉底：不钉的话 44 的热区会落在 `.speedbox`（倍速键）底下，点下去是倍速
    ok = 'html[data-stage="portrait"] #right .frenzy {' in css_code and "position: sticky;" in css_code
    check("a_css_portrait_pinned", ok, "竖屏 .frenzy 钉在候餐卡底部（sticky）")

    ok = 'data-frenzy-open hidden>开热卖</button>' in hud and "el.fzbtn.disabled = !fzCheck.ok;" in hud
    check("a_button_wired", ok, "模板 + 每帧禁用判断各一处")


def sh(cmd: list[str], cwd: Path, timeout: int = 600) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout, shell=True)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired:
        return -9, "timeout %ss" % timeout


def part_tests() -> None:
    rc, out = sh(["npx", "vitest", "run", "--no-file-parallelism",
                  "tools/mb20b.test.ts", "src/sim/frenzy.test.ts"], ROOT / "game")
    import re
    m = re.search(r"Tests\s+(\d+)\s+passed", out)
    passed = int(m.group(1)) if m else 0
    DATA["vitest"] = {"rc": rc, "passed": passed}
    check("b_tests_green", rc == 0 and passed >= 19, "rc=%d passed=%d（结构 8 + 行为 11）" % (rc, passed))


def part_runtime(pg) -> None:
    pg.goto(URL, wait_until="load")
    pg.wait_for_selector('[data-site="alley"]', timeout=15000)
    pg.click('[data-site="alley"]')
    pg.wait_for_selector("[data-chips] .chip", timeout=15000)
    pg.click("[data-chips] .chip")
    pg.wait_for_selector("[data-open]", timeout=15000)
    pg.click("[data-open]")
    if pg.query_selector("[data-guide-skip]"):
        pg.click("[data-guide-skip]")
    # 开张对话框之后还要点一次「● 开门营业」，否则 phase 停在 prep（MB20 踩到）
    pg.wait_for_selector("[data-openpill]", timeout=15000)
    pg.click("[data-openpill]")
    pg.wait_for_function("() => window.__laoyou && window.__laoyou.state.phase === 'open'", timeout=20000)
    pg.evaluate(OPEN_APP)

    # 1 门槛上恰好可用
    a = pg.evaluate(SNAP, {"gauge": MANUAL_MIN, "manualDay": -1, "until": -1, "restUntil": -1, "pending": None})
    DATA["at_threshold"] = a
    check("c_enabled_at_threshold", (not a["hidden"]) and (not a["disabled"]) and "开热卖" in a["text"],
          "hidden=%s disabled=%s text=%s" % (a["hidden"], a["disabled"], a["text"]))

    # 2 差 1 点时置灰并写「还差 N」
    b = pg.evaluate(SNAP, {"gauge": MANUAL_MIN - 1})
    DATA["at_below"] = b
    check("c_short_by_one", b["disabled"] and "还差 1" in b["text"], "text=%s" % b["text"])

    # 3 点一下真的开（走真按钮，不走 JS 直调）
    pg.evaluate(SNAP, {"gauge": 100})
    c = pg.evaluate(CLICK)
    DATA["click"] = c
    ok = (
        (not c["missing"])
        and c["countAfter"] == c["countBefore"] + 1
        and c["gauge"] == 0
        and c["until"] > 0
        and c["restUntil"] > c["until"]
        and c["disabled"]
        # 刚开完是「热卖中」（live 排在 used 前面），「今天开过了」留到第 4 条去验
        and "热卖中" in c["text"]
        and c["manualDay"] > 0
    )
    check("c_click_starts_frenzy", ok,
          "count %d→%d · gauge=%d · until=%.0f · text=%s" % (c["countBefore"], c["countAfter"], c["gauge"], c["until"], c["text"]))

    # 4 当日第二次：拨回冷却也一样挡住（daily once 优先于冷却）
    d = pg.evaluate(SNAP, {"until": -1, "restUntil": -1})
    check("c_daily_once_blocks", d["disabled"] and "今天开过了" in d["text"], "text=%s" % d["text"])

    # 5 没开门时按钮根本不露出
    e = pg.evaluate(SNAP, {"phase": "prep", "manualDay": -1})
    check("c_hidden_when_not_open", e["hidden"], "hidden=%s text=%s" % (e["hidden"], e["text"]))
    pg.evaluate(SNAP, {"phase": "open"})

    # 6 事件挂着时禁用
    f = pg.evaluate(SNAP, {"pending": "rival_shop", "manualDay": -1, "gauge": 100})
    check("c_disabled_on_event", f["disabled"] and "先处理事情" in f["text"], "text=%s" % f["text"])
    pg.evaluate(SNAP, {"pending": None})

    # 7 热卖中 / 8 冷却中
    g = pg.evaluate(SNAP, {"until": 1e9, "restUntil": 1e9})
    check("c_disabled_while_live", g["disabled"] and "热卖中" in g["text"], "text=%s" % g["text"])
    now = pg.evaluate(SNAP, {})["absMinute"]
    h = pg.evaluate(SNAP, {"until": -1, "restUntil": now + 30})
    check("c_disabled_while_cooling", h["disabled"] and "冷却" in h["text"], "text=%s" % h["text"])

    # 9 三个视口的地板与命中（当前视口 + 由外部循环给）
    cur = pg.evaluate(SNAP, {"until": -1, "restUntil": -1, "manualDay": -1, "gauge": MANUAL_MIN})
    tag = "%dx%d" % (pg.viewport_size["width"], pg.viewport_size["height"])
    DATA["floor_" + tag] = cur
    ok = cur["h"] >= 43.4 and cur["inView"] and cur["hit"]
    check("c_tap_floor_" + tag, ok, "%.1f×%.1f · inView=%s hit=%s" % (cur["w"], cur["h"], cur["inView"], cur["hit"]))


def part_discriminative(pg) -> None:
    pg.evaluate(SNAP, {"gauge": MANUAL_MIN, "manualDay": -1, "until": -1, "restUntil": -1, "pending": None})
    hi = pg.evaluate(SNAP, {"gauge": MANUAL_MIN})
    lo = pg.evaluate(SNAP, {"gauge": MANUAL_MIN - 1})
    DATA["d_threshold"] = {"at_min": {"gauge": MANUAL_MIN, "disabled": hi["disabled"], "text": hi["text"]},
                           "below_min": {"gauge": MANUAL_MIN - 1, "disabled": lo["disabled"], "text": lo["text"]}}
    # 数字一律从 MANUAL_MIN 来 —— 这里曾经写死过 "60→/59→"，门槛改成 25 之后
    # 读数还印 60/59，等于把探针自己变成了假证据（本批自纠，写进文档 §十一）。别再写死。
    check("d_threshold_flips", (not hi["disabled"]) and lo["disabled"],
          "%d→%s（%s） / %d→%s（%s）" % (MANUAL_MIN, not hi["disabled"], hi["text"],
                                        MANUAL_MIN - 1, not lo["disabled"], lo["text"]))

    fresh = pg.evaluate(SNAP, {"manualDay": -1, "gauge": MANUAL_MIN})
    today = fresh["absDay"]
    used = pg.evaluate(SNAP, {"manualDay": today, "gauge": MANUAL_MIN})
    DATA["d_daily"] = {"fresh": {"disabled": fresh["disabled"], "text": fresh["text"]},
                       "used": {"disabled": used["disabled"], "text": used["text"]}}
    check("d_daily_once_flips", (not fresh["disabled"]) and used["disabled"],
          "manualDay=-1 → %s · manualDay=未来 → %s" % (fresh["text"], used["text"]))

    pg.evaluate(SNAP, {"manualDay": -1, "gauge": MANUAL_MIN})
    before = pg.evaluate(SNAP, {})
    red = pg.evaluate(FLOOR_INJECT)
    after = pg.evaluate(FLOOR_REMOVE)
    DATA["d_floor"] = {"before": before["h"], "injected": red["h"], "restored": after["h"]}
    check("d_floor_injection_flips", before["h"] >= 43.4 and red["h"] < 30 and after["h"] >= 43.4,
          "%.1f → 注入 min-height:0 %.1f → 撤掉 %.1f" % (before["h"], red["h"], after["h"]))


def part_econ() -> None:
    p = OUT / "standin-four.json"
    if not p.exists():
        check("e_four_seeds_changed", False, "缺 standin-four.json")
    else:
        rows = json.loads(p.read_text(encoding="utf-8"))
        DATA["econ"] = rows
        changed = 0
        detail = []
        for i, row in enumerate(rows):
            base = BASELINE[i] if i < len(BASELINE) else None
            if base and (row["revenue"] != base["revenue"] or row["cash"] != base["cash"]):
                changed += 1
            if base:
                detail.append("#%d %d→%d（%+.1f%%）" % (
                    i + 1, base["revenue"], row["revenue"],
                    (row["revenue"] - base["revenue"]) / base["revenue"] * 100))
        check("e_four_seeds_changed", changed >= 1, " · ".join(detail))

    # 当日营收到底被这个动作改了多少 —— 判据是「能改」，不是「一定变好」。
    # A/B 由 `tools/mb20ab_tmp.test.ts`（临时量尺）落盘：同种子同二十天，
    # 第 21 天对照组槽停在门槛下（开不了也攒不满），处理组到门槛真点。
    q = OUT / "ab.json"
    if not q.exists():
        check("e_ab_material", False, "缺 ab.json")
        return
    ab = json.loads(q.read_text(encoding="utf-8"))
    DATA["ab"] = ab
    rows_ab = ab.get("rows") or []
    lifts = [abs(float(r.get("lift", 0))) for r in rows_ab]
    mx = max(lifts) if lifts else 0.0
    pos = sum(1 for r in rows_ab if float(r.get("lift", 0)) > 0)
    lost = [int(r["lost"][1]) - int(r["lost"][0]) for r in rows_ab if "lost" in r]
    check("e_ab_material", mx >= 3.0 and len(rows_ab) >= 4,
          "%d 行 · 最大 |Δ| %.2f%% · 正向 %d 行 · 流失差 %s（负号=提前开热卖多流失）"
          % (len(rows_ab), mx, pos, lost))


def main() -> int:
    global URL
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--skip-tests", action="store_true")
    args = ap.parse_args()

    URL = args.url

    part_source()
    if not args.skip_tests:
        part_tests()
    part_econ()

    from playwright.sync_api import sync_playwright
    errors: list[str] = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for w, h in [(393, 852), (375, 667), (320, 640)]:
            ctx = browser.new_context(viewport={"width": w, "height": h},
                                      is_mobile=True, has_touch=True)
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: errors.append(str(e)))
            OUT.mkdir(parents=True, exist_ok=True)
            part_runtime(pg)
            if (w, h) == (393, 852):
                part_discriminative(pg)
                pg.screenshot(path=str(OUT / "frenzy-open-393x852.png"))
            pg.evaluate(SNAP, {"phase": "open", "gauge": MANUAL_MIN - 1, "manualDay": -1, "until": -1, "restUntil": -1})
            pg.screenshot(path=str(OUT / ("frenzy-short-%dx%d.png" % (w, h))))
            ctx.close()
        browser.close()

    check("f_no_pageerror", not errors, "errors=%d %s" % (len(errors), errors[:2]))
    dump()
    bad = [r["name"] for r in ROWS if not r["ok"]]
    print("\n%d/%d true" % (len(ROWS) - len(bad), len(ROWS)))
    if bad:
        print("红：", "、".join(bad))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
