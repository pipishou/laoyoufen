#!/usr/bin/python
# -*- coding: utf-8 -*-
"""批 MB12′ 探针（P807 / P808 / P809 / P810）。

跑法：
    python -X utf8 tools/gate/mb12_probe.py --url http://localhost:4246/

结构：
    A 源码 4 · B 行为 1 · C 运行时 5 · D 判别力 3 · E 经济 1 · F 页面 1

要点：C 与 D 都是真跑（Playwright + 真 `tap_survey.py`），不靠读源码猜；
      判别力按 P757 纪律 —— 注入前后读数没变化就是「注入的不是那个病」，判红。
"""
from __future__ import annotations

import io
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from playwright.sync_api import sync_playwright  # noqa: E402

import tap_floor  # noqa: E402  用于去重键 / key_of 的单测
import tap_survey  # noqa: E402  用于 scope_bad_of 的单测

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
SURVEY = os.path.join(HERE, "tap_survey.py")
FLOOR = os.path.join(HERE, "tap_floor.py")
HUD_CSS = os.path.join(GAME, "src", "ui", "hud.css")

DEFAULT_URL = "http://localhost:4246/"
SLUG = "mb12-2026-12-07"
OUT = os.path.join(GAME, "data", "evidence", SLUG, "mb12_probe")

OK, FAIL, DETAIL = [], [], {}


def check(name, fn):
    try:
        res = fn()
    except Exception as exc:  # noqa: BLE001 探针要报得出来，不要吞
        FAIL.append(name)
        DETAIL[name] = f"{type(exc).__name__}: {exc}"
        print(f"  X {name} · {type(exc).__name__}: {exc}")
        return
    if isinstance(res, tuple):
        verdict, note = res
    else:
        verdict, note = bool(res), ""
    (OK if verdict else FAIL).append(name)
    DETAIL[name] = note
    print(f"  {'OK' if verdict else 'X '} {name} · {note}")


def read(path):
    with io.open(path, encoding="utf-8") as f:
        return f.read()


def strip_comments(src):
    src = re.sub(r"/\*[\s\S]*?\*/", "", src)
    return re.sub(r"(?<!:)//[^\n]*", "", src)


def rule_of(css, selector, at=""):
    scopes = [css]
    if at:
        scopes = []
        i = 0
        while True:
            j = css.find(at, i)
            if j < 0:
                break
            scopes.append(css[j:])
            i = j + len(at)
    pat = re.compile(re.escape(selector) + r"\s*\{")
    for scope in scopes:
        m = pat.search(scope)
        if not m:
            continue
        start = scope.find("{", m.start())
        depth = 0
        for k in range(start, len(scope)):
            if scope[k] == "{":
                depth += 1
            elif scope[k] == "}":
                depth -= 1
                if depth == 0:
                    return scope[start + 1:k]
    raise AssertionError(f"找不到规则 {selector}" + (f"（在 {at} 里）" if at else ""))


# ── 运行时：开页 / 打烊 / 量脚底 ───────────────────────────────────────────

OPEN_APP_JS = """() => {
  const q = (s) => document.querySelector(s);
  const click = (el) => { if (el) el.click(); };
  click(q('.sitecard[data-site="alley"]'));
  return true;
}"""

CHIP_JS = """() => {
  const c = document.querySelector('[data-chips] .chip');
  if (c) c.click();
  else return 'no-chip';
  const o = document.querySelector('[data-open]');
  if (o) o.click();
  else return 'no-open';
  const g = document.querySelector('[data-guide-skip]');
  if (g) g.click();
  return 'ok';
}"""

OPEN_SHOP_JS = """() => {
  const p = document.querySelector('.pill');
  if (!p) return 'no-pill';
  p.click();
  return 'ok';
}"""

GAP_JS = """() => {
  const box = document.querySelector('.daybox');
  const foot = document.querySelector('.dayfoot');
  if (!box || !foot) return null;
  // 关键：`.daybox` 在打烊单藏起来时**仍然在 DOM 里**（rect 全 0），
  // 只判断「元素存在」会量到一个假的 −3（三档都一样就是征兆）。必须要求它真在屏上。
  const b = box.getBoundingClientRect();
  if (b.height < 20 || b.width < 40) return null;
  if (getComputedStyle(box).display === 'none' || box.closest('[hidden]')) return null;
  const f = foot.getBoundingClientRect();
  if (f.height < 8) return null;
  const br = parseFloat(getComputedStyle(box).borderBottomWidth) || 0;
  const innerBottom = b.bottom - br;
  // 玩家看到的是「脚注里最后一件东西」离边框还有多远，不是脚注那个盒子的肚皮。
  let lowest = null;
  for (const el of foot.querySelectorAll('*')) {
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || cs.opacity === '0') continue;
    const r = el.getBoundingClientRect();
    if (r.height < 4 || r.width < 4) continue;
    if (lowest === null || r.bottom > lowest) lowest = r.bottom;
  }
  if (lowest === null) lowest = f.bottom;
  return {
    gap: Math.round((innerBottom - lowest) * 10) / 10,
    gapFootBox: Math.round((innerBottom - f.bottom) * 10) / 10,
    innerBottom: Math.round(innerBottom * 10) / 10,
    lowest: Math.round(lowest * 10) / 10,
    padBottom: getComputedStyle(foot).paddingBottom,
    boxOverflow: Math.round((b.height - box.clientHeight) * 10) / 10,
    day: (window.__laoyou && window.__laoyou.state) ? window.__laoyou.state.day : null,
  };
}"""


def dayreport_at(pw, w, h, inject=None):
    """开一天到打烊，量脚底余量。返回 dict（含 gap）。"""
    browser = pw.chromium.launch()
    ctx = browser.new_context(viewport={"width": w, "height": h}, has_touch=True, is_mobile=True,
                              device_scale_factor=2)
    pg = ctx.new_page()
    pg.goto(URL, wait_until="domcontentloaded")
    pg.wait_for_timeout(600)
    pg.evaluate(OPEN_APP_JS)
    pg.wait_for_timeout(300)
    chip = pg.evaluate(CHIP_JS)
    if chip != "ok":
        raise AssertionError(f"开张流程没走通：{chip}")
    pg.wait_for_timeout(600)
    pg.evaluate(OPEN_SHOP_JS)
    pg.wait_for_timeout(400)
    if inject:
        pg.add_style_tag(content=inject)
    pg.evaluate("""() => { const s = document.querySelector('[data-speed="16"]'); if (s) s.click(); }""")
    got = None
    for _ in range(80):
        pg.wait_for_timeout(300)
        got = pg.evaluate(GAP_JS)
        if got:
            break
    if got:
        # 打烊单有入场动画：刚出现时量到的是缩放中的矩形（三档都读到同一个值就是征兆）。
        # 等它落定再量一次。
        pg.wait_for_timeout(900)
        got = pg.evaluate(GAP_JS) or got
    browser.close()
    if not got:
        raise AssertionError("等不到打烊单（state.dayReport 没出现）")
    return got


# ── 普查：跑两次比枚数 ────────────────────────────────────────────────────


def run_survey(tag, viewport="320x640", views="shop,recipe", shots=False):
    out_dir = os.path.join(OUT, tag)
    cmd = [sys.executable, "-X", "utf8", SURVEY, "--url", URL, "--tag", tag,
           "--viewport", viewport, "--views", views, "--out-dir", out_dir]
    if shots:
        cmd.append("--shots")
    proc = subprocess.run(cmd, capture_output=True, text=True)
    path = os.path.join(out_dir, "survey.json")
    if not os.path.exists(path):
        raise AssertionError(f"普查没落盘：{proc.stdout[-300:]} {proc.stderr[-300:]}")
    with io.open(path, encoding="utf-8") as f:
        rep = json.load(f)
    return proc.returncode, rep, out_dir


def main():
    global URL
    URL = DEFAULT_URL
    for i, arg in enumerate(sys.argv):
        if arg == "--url" and i + 1 < len(sys.argv):
            URL = sys.argv[i + 1]
    os.makedirs(OUT, exist_ok=True)

    css = strip_comments(read(HUD_CSS))
    survey = strip_comments(read(SURVEY))
    floor = strip_comments(read(FLOOR))

    # ── A 源码 ────────────────────────────────────────────────────────
    def a_dayfoot_pad():
        base = rule_of(css, ".dayfoot")
        narrow = rule_of(css, ".dayfoot", "@media (max-width: 420px)")
        box = rule_of(css, ".daybox")
        good = ("6px 14px 12px" in base.replace("  ", " ") and "6px 10px 16px" in narrow.replace("  ", " ")
                and re.search(r"padding:\s*0\s+0\s+6px", box))
        return bool(good), f"base={base.strip()[:40]!r} narrow={narrow.strip()[:40]!r}"

    def a_shots_flag():
        n = survey.count('shot_of("')
        return ('"--shots"' in survey and "os.makedirs(shots_dir" in survey and n == 7), f"shot_of 调用 {n} 处"

    def a_scope_note():
        return ("SURVEY_SCOPE_NOTE" in survey and "scope_bad_of" in survey
                and "return 5" in survey), "范围声明 + scope_bad_of + exit 5"

    def a_key_no_dims():
        body = floor[floor.index("def key_of"):floor.index("def violations")]
        has_cls = 'row.get("cls"' in body
        has_id = 'row.get("id")' in body
        no_w = 'row.get("w"' not in body
        no_h = 'row.get("h"' not in body
        return (has_cls and has_id and no_w and no_h), "身份 = DOM 序号，键不含 w/h"

    check("a_dayfoot_pad", a_dayfoot_pad)
    check("a_shots_flag", a_shots_flag)
    check("a_scope_note", a_scope_note)
    check("a_key_no_dims", a_key_no_dims)

    # ── B 行为 ────────────────────────────────────────────────────────
    def b_tests():
        proc = subprocess.run(["npx.cmd", "vitest", "run", "tools/mb12.test.ts"],
                              cwd=GAME, capture_output=True, text=True)
        m = re.search(r"Tests\s+(\d+) passed", proc.stdout)
        n = int(m.group(1)) if m else 0
        return (proc.returncode == 0 and n >= 10), f"passed {n}"

    check("b_mb12_tests", b_tests)

    # ── C 运行时 ──────────────────────────────────────────────────────
    gaps = {}

    def c_p807_gap():
        bad = []
        for w, h in ((393, 852), (375, 667), (320, 640)):
            d = dayreport_at(PW, w, h)
            gaps[f"{w}x{h}"] = d
            if d["gap"] < 8:
                bad.append(f"{w}x{h} gap={d['gap']}")
        note = " · ".join(f"{k} gap={v['gap']} pad={v['padBottom']}" for k, v in gaps.items())
        return (not bad), (note if not bad else "；".join(bad))

    check("c_p807_gap", c_p807_gap)

    def c_survey_stable():
        rc1, r1, _ = run_survey("stab-1")
        rc2, r2, _ = run_survey("stab-2")
        v1 = r1["viewports"]["320x640"]["views"]
        v2 = r2["viewports"]["320x640"]["views"]
        totals = {k: (v1[k]["total"], v2[k]["total"]) for k in v1}
        raws = {k: (v1[k].get("raw"), v2[k].get("raw")) for k in v1}
        same = all(a == b for a, b in totals.values())
        raw_diff = any(a != b for a, b in raws.values())
        note = (f"total {totals} · raw {raws} · rc {rc1}/{rc2}")
        return (same and rc1 == 0 and rc2 == 0), note

    check("c_survey_stable", c_survey_stable)

    def c_shots_written():
        rc, rep, out_dir = run_survey("shots", viewport="375x667", views="guide,shop", shots=True)
        shots = os.path.join(out_dir, "shots")
        files = sorted(os.listdir(shots)) if os.path.isdir(shots) else []
        big = [f for f in files if os.path.getsize(os.path.join(shots, f)) > 5000]
        return (rc == 0 and len(files) >= 2 and len(big) == len(files)), f"{len(files)} 张，>5KB {len(big)}"

    check("c_shots_written", c_shots_written)

    def c_scope_zero():
        _, rep, _ = run_survey("scope", viewport="320x640", views="hud")
        sc = rep["viewports"]["320x640"].get("scope") or {}
        return (sc.get("iframes") == 0 and sc.get("shadowHosts") == 0
                and rep.get("scope_bad") == []), f"scope={sc} scope_bad={rep.get('scope_bad')}"

    check("c_scope_zero", c_scope_zero)

    def c_survey_all_green():
        # 一档两屏的完整跑：退出码 0 且 bad 全 0
        rc, rep, _ = run_survey("green", viewport="393x852", views="shop,recipe")
        v = rep["viewports"]["393x852"]["views"]
        bad = {k: x["bad"] for k, x in v.items()}
        return (rc == 0 and all(b == 0 for b in bad.values())), f"rc={rc} bad={bad}"

    check("c_survey_all_green", c_survey_all_green)

    # ── D 判别力 ──────────────────────────────────────────────────────
    def d_pad_back():
        d = dayreport_at(PW, 375, 667, inject=".dayfoot{padding-bottom:0 !important}")
        gap_before = gaps.get("375x667", {}).get("gap")
        drop = (gap_before - d["gap"]) if gap_before is not None else None
        ok = gap_before is not None and d["gap"] <= 4 and drop is not None and drop >= 8
        return ok, f"注回 padding-bottom:0 ⇒ gap {gap_before} → {d['gap']}（降 {drop}）"

    check("d_pad_back", d_pad_back)

    def d_identity_by_dom():
        # 单元级：同一枚元素两次读数里文字不同（「余 3 份」→「余 4 份」），身份必须不变
        rows = [{"id": "17", "cls": "btn.qb", "act": "qb", "text": "余 3 份", "w": 44, "h": 44},
                {"id": "17", "cls": "btn.qb", "act": "qb", "text": "余 4 份", "w": 43, "h": 44},
                {"id": "18", "cls": "btn.qb", "act": "qb", "text": "余 4 份", "w": 44, "h": 44}]
        deduped = tap_floor.dedupe(rows)
        keys = {deduped[0]["id"]}
        same_key = tap_floor.key_of(rows[0]) == tap_floor.key_of(rows[1])
        return (len(deduped) == 2 and keys == {"17"} and same_key), \
            f"3 行（同一枚两次 + 另一枚）→ {len(deduped)} 枚 · 键相同={same_key}"

    check("d_identity_by_dom", d_identity_by_dom)

    def d_scope_detects():
        # 单元级：伪造一份「越界」报告，scope_bad_of 必须点出来
        fake = {"viewports": {"320x640": {"scope": {"iframes": 1, "shadowHosts": 0}},
                              "375x667": {"scope": {"iframes": 0, "shadowHosts": 0}}}}
        bad = tap_survey.scope_bad_of(fake)
        # 真检测器：在真页面上塞一个 iframe，SCOPE 必须数到 1
        browser = PW.chromium.launch()
        pg = browser.new_page()
        pg.goto(URL, wait_until="domcontentloaded")
        pg.evaluate("""() => { const f = document.createElement('iframe');
                                f.src = 'about:blank'; document.body.appendChild(f); }""")
        seen = pg.evaluate(tap_survey.SCOPE)
        browser.close()
        return (bad == ["320x640"] and seen.get("iframes") == 1), f"scope_bad_of={bad} 真页面 iframe={seen.get('iframes')}"

    check("d_scope_detects", d_scope_detects)

    # ── E 经济未动 ────────────────────────────────────────────────────
    def e_econ():
        market = read(os.path.join(GAME, "src", "sim", "market.ts"))
        balance = read(os.path.join(GAME, "src", "data", "balance.ts"))
        want = {"queueMax": ("12", balance), "patienceScale": ("1.5", balance),
                "MARKET_CHANCE": ("0.34", market), "MARKET_CAP": ("0.35", market)}
        bad = []
        for key, (val, src) in want.items():
            m = re.search(rf"{key}\s*[:=]\s*([\d.]+)", src)
            if not m or m.group(1) != val:
                bad.append(f"{key}={m.group(1) if m else '?'}")
        return (not bad), "4 项一致" if not bad else "；".join(bad)

    check("e_econ_untouched", e_econ)

    # ── F 页面错 ──────────────────────────────────────────────────────
    def f_page():
        errs = []
        browser = PW.chromium.launch()
        ctx = browser.new_context(viewport={"width": 375, "height": 667}, has_touch=True, is_mobile=True)
        pg = ctx.new_page()
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error"
              and "/laoyou-api/" not in (m.location or {}).get("url", "") else None)
        pg.goto(URL, wait_until="domcontentloaded")
        pg.wait_for_timeout(1200)
        browser.close()
        return (not errs), f"{len(errs)} 条" if errs else "0 条"

    check("f_no_pageerror", f_page)

    total = len(OK) + len(FAIL)
    print(f"\n{len(OK)}/{total} true · {'全绿' if not FAIL else '有红：' + ', '.join(FAIL)}")
    with io.open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as f:
        json.dump({"url": URL, "ok": OK, "fail": FAIL, "detail": DETAIL, "gaps": gaps},
                  f, ensure_ascii=False, indent=1)
    print(f"→ {os.path.join(OUT, 'probe.json')}")
    return 0 if not FAIL else 1


if __name__ == "__main__":
    with sync_playwright() as PW:
        raise SystemExit(main())
