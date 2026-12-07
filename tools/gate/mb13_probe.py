#!/usr/bin/python
# -*- coding: utf-8 -*-
"""批 MB13′ 探针（P818 十屏普查 / P819 自检入库）。

跑法：
    python -X utf8 tools/gate/mb13_probe.py --url http://localhost:4248/

结构：
    A 源码 5 · B 行为 2 · C 运行时 4 · D 判别力 2 · E 经济 1 · F 页面 1 = 15 条

要点：C/D 都是真跑（真 `tap_survey.py` 子进程 + 真 `selfcheck_kuailuo.py`），不靠读源码猜；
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

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
SURVEY = os.path.join(HERE, "tap_survey.py")
SELFCHECK = os.path.join(HERE, "selfcheck_kuailuo.py")
MAP_PATH = os.path.join(HERE, "kuailuo_map.json")

DEFAULT_URL = "http://localhost:4248/"
SLUG = "mb13-2026-12-07"
OUT = os.path.join(GAME, "data", "evidence", SLUG, "mb13_probe")

OK, FAIL, DETAIL = [], [], {}


def check(name, fn):
    try:
        res = fn()
    except Exception as exc:  # noqa: BLE001 探针要报得出来，不要吞
        FAIL.append(name)
        DETAIL[name] = f"{type(exc).__name__}: {exc}"
        print(f"  X {name} · {type(exc).__name__}: {exc}")
        return
    verdict, note = res if isinstance(res, tuple) else (bool(res), "")
    (OK if verdict else FAIL).append(name)
    DETAIL[name] = note
    print(f"  {'OK' if verdict else 'X '} {name} · {note}")


def read(path):
    with io.open(path, encoding="utf-8") as f:
        return f.read()


def strip_comments(src):
    src = re.sub(r"/\*[\s\S]*?\*/", "", src)
    return re.sub(r"(?<!:)//[^\n]*", "", src)


# ── 真跑普查 / 自检 ─────────────────────────────────────────────────────


def run_survey(tag, viewport="375x667", views="all", inject="", shots=False):
    out_dir = os.path.join(OUT, tag)
    cmd = [sys.executable, "-X", "utf8", SURVEY, "--url", URL, "--tag", tag,
           "--viewport", viewport, "--views", views, "--out-dir", out_dir, "--slug", SLUG]
    if shots:
        cmd.append("--shots")
    if inject:
        cmd += ["--inject", inject]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    path = os.path.join(out_dir, "survey.json")
    if not os.path.exists(path):
        raise AssertionError(f"普查没落盘：{proc.stdout[-400:]} {proc.stderr[-300:]}")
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

    survey = strip_comments(read(SURVEY))
    selfcheck_src = strip_comments(read(SELFCHECK))
    mapping = json.loads(read(MAP_PATH))

    # ── A 源码 ────────────────────────────────────────────────────────
    def a_views_ten():
        m = re.search(r"^VIEWS = \((.*?)\)", survey, re.S | re.M)
        if not m:
            return False, "找不到 VIEWS"
        items = re.findall(r'"([a-z]+)"', m.group(1))
        need = {"guide", "hud", "prefs", "shop", "recipe", "dayreport",
                "events", "ledger", "collection", "contest"}
        return (set(items) == need and len(items) == 10), f"{len(items)} 屏：{items}"

    def a_pane_views():
        m = re.search(r"PANE_VIEWS = \((.*?)\)", survey, re.S | re.M)
        items = re.findall(r'"([a-z]+)"', m.group(1)) if m else []
        return (items == ["ledger", "collection", "contest"] and "shot_of(pane)" in survey), f"{items}"

    def a_event_real():
        has = ("s.events.pending = { id, absDay: s.day }" in survey
               and ".eventmodal" in survey and "[data-evt-choice=" in survey)
        return has, "塞真 pending + 走 renderEvent + 点第一个选项收掉"

    def a_scope_eventbox():
        m = re.search(r'SURVEY_SCOPE_NOTE = \("([^"]*)"', survey)
        note = m.group(1) if m else ""
        return (".eventbox" in note), note[:60]

    def a_selfcheck_map():
        counts = {k: 0 for k in ("full", "part", "skip", "none")}
        for r in mapping["rows"]:
            counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1
        ok = (len(mapping["rows"]) == 47 and counts == {"full": 25, "part": 16, "skip": 6, "none": 0}
              and '"lines"' not in read(MAP_PATH))
        return ok, f"{len(mapping['rows'])} 行 · {counts}"

    def a_selfcheck_live():
        has = ("def module_stats" in selfcheck_src and "EXPORT_RE" in selfcheck_src
               and "EXPECTED_COUNTS" in selfcheck_src and "os.path.isfile" in selfcheck_src)
        return has, "行数/导出数现算 + 分布基线 + 存在性检查"

    check("a_views_ten", a_views_ten)
    check("a_pane_views", a_pane_views)
    check("a_event_real", a_event_real)
    check("a_scope_eventbox", a_scope_eventbox)
    check("a_selfcheck_map", a_selfcheck_map)
    check("a_selfcheck_live", a_selfcheck_live)

    # ── B 行为 ────────────────────────────────────────────────────────
    def b_tests():
        proc = subprocess.run(["npx.cmd", "vitest", "run", "tools/mb13.test.ts"],
                              cwd=GAME, capture_output=True, text=True)
        m = re.search(r"Tests\s+(\d+) passed", proc.stdout)
        n = int(m.group(1)) if m else 0
        return (proc.returncode == 0 and n >= 6), f"passed {n}"

    def b_selfcheck_check():
        proc = subprocess.run([sys.executable, "-X", "utf8", SELFCHECK, "--check", "--quiet"],
                              cwd=ROOT, capture_output=True, text=True)
        tail = [ln for ln in proc.stdout.splitlines() if ln.strip()][-1:]
        return (proc.returncode == 0), f"rc={proc.returncode} · {tail[0][:80] if tail else ''}"

    check("b_mb13_tests", b_tests)
    check("b_selfcheck_check", b_selfcheck_check)

    # ── C 运行时 ──────────────────────────────────────────────────────
    full = {}

    def c_survey_ten_375():
        rc, rep, out_dir = run_survey("ten-375", "375x667", "all", shots=True)
        vp = rep["viewports"]["375x667"]
        views = vp["views"]
        bad = {k: v["bad"] for k, v in views.items()}
        empty = [k for k, v in views.items() if v["total"] <= 0]
        full["375"] = {"bad": bad, "empty": empty, "dayreport_real": vp.get("dayreport_real"),
                       "eventId": views.get("events", {}).get("eventId")}
        shots = os.listdir(os.path.join(out_dir, "shots")) if os.path.isdir(os.path.join(out_dir, "shots")) else []
        ok = (rc == 0 and len(views) == 10 and not any(bad.values()) and not empty
              and vp.get("dayreport_real") is True and len(shots) == 10)
        return ok, f"10 屏 bad={sum(bad.values())} · 空屏 {empty or '无'} · 图 {len(shots)} 张 · 打烊单真跑"

    check("c_survey_ten_375", c_survey_ten_375)

    def c_survey_ten_320():
        rc, rep, _ = run_survey("ten-320", "320x640", "events,ledger,collection,contest")
        vp = rep["viewports"]["320x640"]
        bad = {k: v["bad"] for k, v in vp["views"].items()}
        totals = {k: v["total"] for k, v in vp["views"].items()}
        return (rc == 0 and not any(bad.values())), f"320 四屏 bad={bad} · 枚数 {totals}"

    check("c_survey_ten_320", c_survey_ten_320)

    def c_event_opened():
        info = full.get("375", {})
        return bool(info.get("eventId")), f"实际打开的 eventId={info.get('eventId')}"

    check("c_event_opened", c_event_opened)

    def c_selfcheck_md():
        out_md = os.path.join(OUT, "selfcheck-md", "alignment.md")
        out_json = os.path.join(OUT, "selfcheck-md", "alignment.json")
        for p in (out_md, out_json):
            if os.path.exists(p):
                os.remove(p)
        proc = subprocess.run([sys.executable, "-X", "utf8", SELFCHECK, "--quiet",
                               "--md", out_md, "--json", out_json],
                              cwd=ROOT, capture_output=True, text=True)
        if not (os.path.exists(out_md) and os.path.exists(out_json)):
            raise AssertionError(f"没写出：{proc.stdout[-300:]}")
        md = read(out_md)
        rows = len([ln for ln in md.splitlines() if ln.startswith("| `")])
        js = json.loads(read(out_json))
        return (proc.returncode == 0 and rows == 47 and js["ok"] is True), f"md 47 行={rows} · json ok={js['ok']}"

    check("c_selfcheck_md", c_selfcheck_md)

    # ── D 判别力 ──────────────────────────────────────────────────────
    def d_floor_inject():
        rc, rep, _ = run_survey("inject-floor", "375x667", "ledger,collection,contest",
                                inject=".pane button, .pane .qb {min-height:0 !important; padding:0 !important}")
        vp = rep["viewports"]["375x667"]
        bad = sum(v["bad"] for v in vp["views"].values())
        return (bad >= 3 and rc in (0, 2)), f"注掉地板 ⇒ 三屏不达标合计 {bad} 条（rc={rc}）"

    check("d_floor_inject", d_floor_inject)

    def d_broken_map():
        broken = dict(mapping)
        rows = [dict(r) for r in mapping["rows"]]
        rows[0] = dict(rows[0], modules=["src/data/__not_exist__.ts"])
        broken["rows"] = rows
        path = os.path.join(OUT, "broken-map.json")
        with io.open(path, "w", encoding="utf-8") as f:
            json.dump(broken, f, ensure_ascii=False)
        proc = subprocess.run([sys.executable, "-X", "utf8", SELFCHECK, "--check", "--quiet",
                               "--map", path], cwd=ROOT, capture_output=True, text=True)
        hit = "模块不存在" in proc.stdout
        return (proc.returncode == 1 and hit), f"坏表 ⇒ rc={proc.returncode} · 报出「模块不存在」={hit}"

    check("d_broken_map", d_broken_map)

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
        # 普查自己会记 errs；这里再直接开一次页面兜底（不依赖某个视图）
        from playwright.sync_api import sync_playwright
        errs = []
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            ctx = b.new_context(viewport={"width": 375, "height": 667}, has_touch=True, is_mobile=True)
            pg = ctx.new_page()
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error"
                  and "/laoyou-api/" not in (m.location or {}).get("url", "") else None)
            pg.goto(URL, wait_until="domcontentloaded")
            pg.wait_for_timeout(1500)
            b.close()
        return (not errs), f"{len(errs)} 条" if errs else "0 条"

    check("f_no_pageerror", f_page)

    total = len(OK) + len(FAIL)
    print(f"\n{len(OK)}/{total} true · {'全绿' if not FAIL else '有红：' + ', '.join(FAIL)}")
    with io.open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as f:
        json.dump({"url": URL, "ok": OK, "fail": FAIL, "detail": DETAIL, "readings": full},
                  f, ensure_ascii=False, indent=1)
    print(f"→ {os.path.join(OUT, 'probe.json')}")
    return 0 if not FAIL else 1


if __name__ == "__main__":
    raise SystemExit(main())
