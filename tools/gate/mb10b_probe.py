# -*- coding: utf-8 -*-
"""mb10b_probe —— 打烊单脚注收尾（批 MB10′，解 P670 / P671）。

我管什么：
  · `.dayfoot` 里「现金 / 门路 / 明天继续」是否同处一行、各一行、按钮地板还在；
  · 提示句「现金变化含熟客回礼与事件…」是否只在真出现差额那天念（十天 ≤2 次）；
  · 上面两件事各有两条判别力注入（注回旧 CSS / 注回「天天念」），必须从过变红。

我不管什么：
  · 406 折行七行（`foldWhyLines`）、打烊单中段排版 → `mb4b_probe.py`；
  · 其它按钮的 44 地板 → `mb9b_probe.py` / `tap-survey`；
  · 经济数字（本批四种子必须逐位不变，由主窗跑替身）。

跑法：
  cd .agents/worktrees/fork31/game && npx vite --port 4247 --strictPort   # 本批禁 build，没有 dist
  python -X utf8 tools/gate/mb10b_probe.py --url http://localhost:4247/
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
GAME = ROOT / "game"
UI = GAME / "src" / "ui"
OUT = GAME / "data" / "evidence" / "mb10b-2026-12-07" / "mb10b_probe"

TAP_MIN = 44.0
TOL = 0.6          # `max(44px…)` 经 transform: scale() 会有 0.01–0.02 的亚像素
BTN_W_MIN = 96.0   # 判据：按钮不许被压窄（改前 97.8 / 102.5 / 104.1）

# 改前实测（`.tmp_mb10_measure.py --save before`，读数落在 evidence 的 measure-before.json）
BEFORE_FOOT_H = {"375x667": 111.1, "320x640": 109.6, "393x852": 111.8, "1440x900": 88.1}

HINT_TEXT = "现金变化含熟客回礼与事件，不总等于营业额减料钱"

results: list[dict] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append({"name": name, "ok": bool(ok), "detail": detail})
    print(f"[{'OK ' if ok else 'RED'}] {name}{(' — ' + detail) if detail else ''}")


def strip_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"^\s*//.*$", "", text, flags=re.M)


def rule_of(css: str, selector: str) -> str:
    at = css.find(selector + " {")
    if at < 0:
        return ""
    start = css.find("{", at)
    depth = 0
    for i in range(start, len(css)):
        if css[i] == "{":
            depth += 1
        elif css[i] == "}":
            depth -= 1
            if depth == 0:
                return css[start + 1 : i]
    return ""


def media_block(css: str, query: str) -> str:
    at = css.find(query)
    if at < 0:
        return ""
    start = css.find("{", at)
    depth = 0
    for i in range(start, len(css)):
        if css[i] == "{":
            depth += 1
        elif css[i] == "}":
            depth -= 1
            if depth == 0:
                return css[start + 1 : i]
    return ""


# ── A 源码 4 条 ─────────────────────────────────────────────────────────────
def part_a() -> None:
    css = strip_comments((UI / "hud.css").read_text(encoding="utf-8")).replace("\r\n", "\n")
    ts = strip_comments((UI / "hud.ts").read_text(encoding="utf-8")).replace("\r\n", "\n")

    btn = rule_of(css, ".daybtn")
    coarse = media_block(css, "@media (pointer: coarse)")
    check(
        "source_floor_kept",
        "min-height: max(44px, var(--tap-min))" in btn and "min-height: max(44px, var(--tap-min))" not in coarse,
        f"`.daybtn` 地板在={'min-height: max(44px, var(--tap-min))' in btn}；coarse 块里没被搬走={'min-height: max(44px, var(--tap-min))' not in coarse}",
    )

    occurrences = ts.count(HINT_TEXT)
    cond = re.search(
        r"dayFootHint\.textContent = [^;]+\?[^;]*" + re.escape(HINT_TEXT) + r"[^;]*: \"\"", ts
    )
    hook = '<span class="dhint" data-day-hint></span>'
    has_hook = hook in ts
    has_window = "s.days.slice(-5, -1)" in ts
    check(
        "source_hint_conditional",
        has_hook and occurrences == 1 and cond is not None and has_window,
        "模板空钩子=%s；文案出现 %d 次（应为 1）；三元=%s；前四天窗口=%s" % (has_hook, occurrences, cond is not None, has_window),
    )

    narrow = media_block(css, "@media (max-width: 420px)")
    has_label = ".dayfoot .dcashlab" in narrow and "clip-path: inset(50%)" in narrow
    has_slots = "margin-left: 4px" in rule_of(narrow, ".dayfoot .dslots")
    has_foot = "padding: 6px 10px 0" in rule_of(narrow, ".dayfoot") and "gap: 4px 6px" in rule_of(narrow, ".dayfoot")
    check(
        "source_narrow_block",
        bool(narrow) and has_label and has_slots and has_foot,
        f"420 块在={bool(narrow)}；现金标签 clip={has_label}；门路间距 4={has_slots}；脚注收缝={has_foot}",
    )

    compact = 'investSlotsFoot.textContent = `门路 ${investSlotsWords(s).replace(/\\s*\\/\\s*/g, "/").replace(/\\s*位$/, "")}`'
    old_form = "`门路 ${investSlotsWords(s)}`"
    check(
        "source_slots_compact",
        compact in ts and old_form not in ts,
        "压成 `门路 0/2` 的 replace 链在=%s；旧直出写法已消失=%s" % (compact in ts, old_form not in ts),
    )


# ── B 行为 2 条 ─────────────────────────────────────────────────────────────
def vitest_passed(args: list[str]) -> tuple[int, int]:
    proc = subprocess.run(
        ["npx", "vitest", "run", *args], cwd=str(GAME), capture_output=True, text=True, shell=True, encoding="utf-8", errors="replace"
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    m = re.search(r"Tests\s+(\d+)\s+passed", out)
    failed = re.search(r"Tests\s+\d+\s+failed", out)
    return (int(m.group(1)) if m else 0), (1 if failed else 0)


def part_b() -> None:
    n, failed = vitest_passed(["tools/mb10b.test.ts"])
    check("struct_tests_green", n >= 5 and failed == 0, f"tools/mb10b.test.ts passed={n} failed={failed}（基线 5）")
    n2, failed2 = vitest_passed(["src/ui"])
    check("ui_tests_green", n2 >= 90 and failed2 == 0, f"src/ui passed={n2} failed={failed2}（基线 90）")


# ── C 运行时 6 条 + D 降噪 1 条 ─────────────────────────────────────────────
ENTER = """
() => {
  document.querySelector('.sitecard[data-site="alley"]').click();
  return true;
}
"""

PIN = """
(extra) => {
  const s = window.__laoyou.state;
  s.phase = "closing";
  s.dayReport = {month: 5, day: 8, revenue: 3218, served: 41, lost: 6, avgSat: 62,
    price: 9, taste: 7, cash: 30000, retailSold: extra ? 3 : 0, retailNet: extra ? 45 : 0};
  window.__laoyou.refresh();
  return true;
}
"""

ROW = """
() => {
  const foot = document.querySelector(".daybox .dayfoot");
  const cash = foot.querySelector(".dcash");
  const slots = foot.querySelector(".dslots");
  const btn = foot.querySelector(".daybtn");
  const hint = foot.querySelector(".dhint");
  const r = (el) => { const b = el.getBoundingClientRect(); return {x:+b.x.toFixed(1), y:+b.y.toFixed(1), w:+b.width.toFixed(1), h:+b.height.toFixed(1), right:+b.right.toFixed(1), bottom:+b.bottom.toFixed(1)}; };
  const cb = r(cash), sb = r(slots), bb = r(btn), fb = r(foot);
  const ov = (a, b) => Math.min(a.bottom, b.bottom) - Math.max(a.y, b.y) > 0;
  const oneLine = (el) => el.scrollHeight <= el.clientHeight + 1;
  const hit = document.elementFromPoint(bb.x + bb.w / 2, bb.y + bb.h / 2);
  const scale = fb.w / foot.offsetWidth;
  const cs = getComputedStyle(foot);
  return {
    sameRow: ov(cb, bb) && ov(sb, bb) && ov(cb, sb),
    rows: {cash: oneLine(cash), slots: oneLine(slots), btn: oneLine(btn)},
    btn: bb,
    hitSelf: !!hit && (hit === btn || btn.contains(hit)),
    foot: fb,
    leftGap: +(cb.x - (fb.x + parseFloat(cs.paddingLeft) * scale)).toFixed(1),
    rightGap: +((fb.x + fb.w - parseFloat(cs.paddingRight) * scale) - bb.right).toFixed(1),
    texts: {cash: cash.textContent.trim(), slots: slots.textContent.trim(), btn: btn.textContent.trim()},
    hintVisible: getComputedStyle(hint).display !== "none" && hint.textContent.trim() !== "",
  };
}
"""

TEN = """
(flags) => {
  const s = window.__laoyou.state;
  s.phase = "closing";
  const mk = (i, extra) => ({month: 5, day: i + 1, revenue: 3000, served: 40, lost: 4, avgSat: 60,
    price: 9, taste: 7, cash: 30000, retailSold: extra ? 2 : 0, retailNet: extra ? 30 : 0});
  const out = [];
  for (let i = 1; i <= 10; i++) {
    s.days = flags.map((f, k) => mk(k + 1, f));
    s.dayReport = mk(i, flags[i - 1]);
    window.__laoyou.refresh();
    const h = document.querySelector(".daybox .dayfoot .dhint");
    out.push({day: i, extra: !!flags[i - 1], shown: getComputedStyle(h).display !== "none" && h.textContent.trim() !== ""});
  }
  return out;
}
"""


def enter(pg) -> None:
    pg.goto(URL, wait_until="load")
    pg.evaluate("() => localStorage.clear()")
    pg.reload(wait_until="load")
    pg.wait_for_selector(".sitecard", timeout=20000)
    pg.evaluate(ENTER)
    pg.wait_for_selector("[data-chips] .chip")
    pg.click("[data-chips] .chip")
    pg.click("[data-open]")
    pg.wait_for_timeout(250)
    # 引导卡会浮在打烊单上面，量之前先收掉（MB9′ 踩过：dhead 命中链落在 .gfoot 上）
    pg.evaluate("() => { const x = document.querySelector('[data-guide-skip]'); if (x) x.click(); }")
    pg.wait_for_timeout(120)


def part_cd(pg) -> None:
    errors: list[str] = []
    pg.on("pageerror", lambda e: errors.append(str(e)))

    data = {}
    for tag, vw, vh in (("375x667", 375, 667), ("320x640", 320, 640), ("393x852", 393, 852)):
        pg.set_viewport_size({"width": vw, "height": vh})
        pg.evaluate(PIN, True)
        pg.wait_for_timeout(150)
        data[tag] = pg.evaluate(ROW)

    d375 = data["375x667"]
    check(
        "three_same_row_375",
        d375["sameRow"],
        f"同一行={d375['sameRow']}；cash y={d375['foot']['y']} btn y={d375['btn']['y']}；文字「{d375['texts']['cash']}」「{d375['texts']['slots']}」",
    )
    check(
        "each_one_line_375",
        all(d375["rows"].values()),
        f"各一行={d375['rows']}",
    )
    check(
        "btn_floor_and_hit_375",
        d375["btn"]["h"] >= TAP_MIN - TOL and d375["btn"]["w"] >= BTN_W_MIN and d375["hitSelf"],
        f"按钮 {d375['btn']['w']}×{d375['btn']['h']}（≥{BTN_W_MIN}×{TAP_MIN}）中心命中={d375['hitSelf']}",
    )
    check(
        "foot_not_taller_375",
        d375["foot"]["h"] <= BEFORE_FOOT_H["375x667"] + 0.5,
        f"脚注高 {d375['foot']['h']} ≤ 改前 {BEFORE_FOOT_H['375x667']}",
    )

    d320 = data["320x640"]
    check(
        "three_same_row_320",
        d320["sameRow"] and all(d320["rows"].values()),
        f"同一行={d320['sameRow']} 各一行={d320['rows']}；左右余量 ({d320['leftGap']}, {d320['rightGap']})",
    )
    check(
        "btn_floor_and_hit_320",
        d320["btn"]["h"] >= TAP_MIN - TOL and d320["btn"]["w"] >= BTN_W_MIN and d320["hitSelf"],
        f"按钮 {d320['btn']['w']}×{d320['btn']['h']}；中心命中={d320['hitSelf']}",
    )

    d393 = data["393x852"]
    check(
        "three_same_row_393",
        d393["sameRow"] and d393["foot"]["h"] <= BEFORE_FOOT_H["393x852"] + 0.5,
        f"同一行={d393['sameRow']}；脚注高 {d393['foot']['h']} ≤ 改前 {BEFORE_FOOT_H['393x852']}（改前也是两行，所以这条只许变好）",
    )

    # 桌面档：一行本来就成立，这条守的是「别为了手机把桌面弄坏」
    pg.set_viewport_size({"width": 1440, "height": 900})
    pg.evaluate(PIN, True)
    pg.wait_for_timeout(150)
    d1440 = pg.evaluate(ROW)
    check(
        "three_same_row_1440",
        d1440["sameRow"] and d1440["foot"]["h"] <= BEFORE_FOOT_H["1440x900"] + 0.5,
        f"同一行={d1440['sameRow']}；脚注高 {d1440['foot']['h']} ≤ 改前 {BEFORE_FOOT_H['1440x900']}；文字「{d1440['texts']['cash']}」「{d1440['texts']['slots']}」",
    )
    pg.set_viewport_size({"width": 375, "height": 667})

    # D：十天降噪（三种排布：只有第 1 天有额外进账 / 只有第 10 天有 / 十天都没有）
    pg.set_viewport_size({"width": 375, "height": 667})
    patterns = {"day1": [1] + [0] * 9, "day10": [0] * 9 + [1], "none": [0] * 10}
    days = {k: pg.evaluate(TEN, v) for k, v in patterns.items()}
    counts = {k: [d["day"] for d in v if d["shown"]] for k, v in days.items()}
    ok = (
        len(counts["day1"]) <= 2
        and len(counts["day10"]) <= 2
        and len(counts["none"]) == 0
        and len(counts["day1"]) >= 1
        and len(counts["day10"]) >= 1
    )
    check(
        "dhint_ten_days",
        ok,
        f"十天里念的天：只有第1天有额外进账→{counts['day1']}；只有第10天→{counts['day10']}；十天都没有→{counts['none']}",
    )

    # 空的提示句必须整段消失（不留 37.8 屏幕像素的空行）
    pg.evaluate(PIN, False)
    pg.wait_for_timeout(120)
    quiet = pg.evaluate(ROW)
    check(
        "dhint_gone_when_quiet",
        quiet["hintVisible"] is False and quiet["foot"]["h"] < BEFORE_FOOT_H["375x667"],
        f"无差额那天提示句可见={quiet['hintVisible']}；脚注高 {quiet['foot']['h']} < 改前 {BEFORE_FOOT_H['375x667']}",
    )

    # ── E 判别力 2 条 ────────────────────────────────────────────────────────
    # E1：把窄屏那三条收缝注回旧值（内边距 14 / 门路间距 10 / 「现金」标签露出）
    pg.evaluate(PIN, True)
    pg.wait_for_timeout(120)
    base = pg.evaluate(ROW)
    old_tag = pg.add_style_tag(
        content="""
        @media (max-width: 420px) {
          .dayfoot { padding: 6px 14px 0 !important; gap: 4px 10px !important; }
          .dayfoot .dslots { margin-left: 10px !important; }
          .dayfoot .dcashlab { position: static !important; width: auto !important; height: auto !important;
            margin: 0 !important; overflow: visible !important; clip: auto !important; clip-path: none !important;
            white-space: nowrap !important; }
        }
        """
    )
    pg.wait_for_timeout(80)
    inj1 = pg.evaluate(ROW)
    pg.evaluate("(el) => el.remove()", old_tag)
    pg.wait_for_timeout(80)
    check(
        "discriminative_old_foot",
        base["sameRow"] and not inj1["sameRow"],
        "原文同一行=%s（脚注高 %s）；注回旧缝后同一行=%s（按钮 y %s vs 现金 y %s，脚注高 %s）"
        % (base["sameRow"], base["foot"]["h"], inj1["sameRow"], inj1["btn"]["y"], inj1["foot"]["y"], inj1["foot"]["h"]),
    )

    # E2：把「空提示句不占位」注回「占位」（`display:block` + 最小高度）
    pg.evaluate(PIN, False)
    pg.wait_for_timeout(120)
    quiet_now = pg.evaluate(ROW)
    hint_now = pg.evaluate(
        "() => { const h = document.querySelector('.daybox .dayfoot .dhint'); return {display: getComputedStyle(h).display, h: +h.getBoundingClientRect().height.toFixed(1)}; }"
    )
    inj_tag = pg.add_style_tag(content=".dayfoot .dhint:empty { display: block !important; min-height: 1.2em !important; }")
    pg.wait_for_timeout(80)
    hint_inj = pg.evaluate(
        "() => { const h = document.querySelector('.daybox .dayfoot .dhint'); return {display: getComputedStyle(h).display, h: +h.getBoundingClientRect().height.toFixed(1)}; }"
    )
    quiet_inj = pg.evaluate(ROW)
    pg.evaluate("(el) => el.remove()", inj_tag)
    pg.wait_for_timeout(80)
    check(
        "discriminative_hint_always",
        hint_now["display"] == "none"
        and hint_now["h"] == 0
        and hint_inj["display"] != "none"
        and hint_inj["h"] > 10
        and quiet_inj["foot"]["h"] > quiet_now["foot"]["h"],
        "无差额那天：原文 display=%s 高=%s 脚注 %s → 注回「天天占位」后 display=%s 高=%s 脚注 %s"
        % (hint_now["display"], hint_now["h"], quiet_now["foot"]["h"], hint_inj["display"], hint_inj["h"], quiet_inj["foot"]["h"]),
    )

    # ── F 经济未动 ───────────────────────────────────────────────────────────
    econ = {}
    for name, pat in (
        ("queueMax", r"queueMax:\s*([0-9.]+)"),
        ("patienceScale", r"patienceScale:\s*([0-9.]+)"),
        ("MARKET_CHANCE", r"MARKET_CHANCE\s*=\s*([0-9.]+)"),
        ("MARKET_CAP", r"MARKET_CAP\s*=\s*([0-9.]+)"),
    ):
        hit = None
        for f in (GAME / "src").rglob("*.ts"):
            m = re.search(pat, f.read_text(encoding="utf-8", errors="replace"))
            if m:
                hit = m.group(1)
                break
        econ[name] = hit
    check(
        "econ_untouched",
        econ == {"queueMax": "12", "patienceScale": "1.5", "MARKET_CHANCE": "0.34", "MARKET_CAP": "0.35"},
        f"读数 {econ}",
    )

    real = [e for e in errors if "laoyou-api" not in e]
    check("no_pageerror", not real, f"pageerror {len(real)} 条：{real[:2]}")

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "probe-runtime.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "dhint-ten-days.json").write_text(json.dumps({k: v for k, v in days.items()}, ensure_ascii=False, indent=1), encoding="utf-8")


def shoot(pg) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for tag, vw, vh in (("375x667", 375, 667), ("320x640", 320, 640)):
        pg.set_viewport_size({"width": vw, "height": vh})
        pg.evaluate(PIN, True)
        pg.wait_for_timeout(150)
        pg.screenshot(path=str(OUT / f"foot-{tag}.png"))


def main() -> int:
    global URL
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=os.environ.get("PW_URL", "http://localhost:4247/"))
    args = ap.parse_args()
    URL = args.url
    OUT.mkdir(parents=True, exist_ok=True)

    part_a()
    part_b()

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 375, "height": 667}, device_scale_factor=1)
        pg = ctx.new_page()
        enter(pg)
        part_cd(pg)
        shoot(pg)
        ctx.close()
        browser.close()

    ok = sum(1 for r in results if r["ok"])
    total = len(results)
    (OUT / "probe.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n== mb10b_probe {ok}/{total} true")
    return 0 if ok == total else 1


if __name__ == "__main__":
    sys.exit(main())
