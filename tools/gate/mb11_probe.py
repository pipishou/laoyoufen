# -*- coding: utf-8 -*-
"""批 MB11′ 探针：P801（普查的 dayreport 真跑出来）+ P802（口径只剩一处）。

这一批**没有改产品代码**，改的是「量得准不准」，所以判据也分两半：
- A 段读源码：地板只在 `tap_floor.py` 定义一次、两个工具都从那里取、`dayreport` 有真跑路径；
- C 段跑真界面：`tap_survey.py` 在 375 / 320 / 1440 三档上**六屏全量**跑一遍，读数必须 0 不达标，
  且 `dayreport` 必须是**真的**（`dayreport_real: true`），不是合成状态。

判别力（D 段）两条，都要求「注入的真的是那个病」：
- D1 注入 `.pane button{min-height:0!important}` ⇒ 店铺屏不达标数必须 ≥8（证明采集抓得住小元素）；
- D2 用 `--no-speed` 故意不开门 ⇒ dayreport 必须退化成 `synthetic` 且退出码 3（证明「真跑」不是摆设）。

用法：
    python -X utf8 tools/gate/mb11_probe.py --url http://localhost:4246/
"""
import argparse
import io
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
GAME = os.path.join(ROOT, "game")
BALANCE = os.path.join(GAME, "src", "data", "balance.ts")
MARKET = os.path.join(GAME, "src", "sim", "market.ts")
sys.path.insert(0, HERE)
from tap_floor import strip_comments  # noqa: E402

OK, FAIL, DETAIL = [], [], {}


def check(name, fn):
    try:
        res = fn()
    except Exception as exc:  # noqa: BLE001 —— 探针里任何异常都算红，但要留名字
        FAIL.append(name)
        DETAIL[name] = f"EXC {type(exc).__name__}: {exc}"
        print(f"  ✗ {name} · EXC {type(exc).__name__}: {exc}")
        return False
    verdict, note = res if isinstance(res, tuple) else (res, "")
    (OK if verdict else FAIL).append(name)
    DETAIL[name] = note
    print(f"  {'✓' if verdict else '✗'} {name}" + (f" · {note}" if note else ""))
    return verdict


def read(path):
    return io.open(path, encoding="utf-8", newline="").read().replace("\r\n", "\n")


def run_vitest(rel):
    p = subprocess.run(["npx.cmd", "vitest", "run", "--no-file-parallelism", rel],
                       cwd=GAME, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    out = (p.stdout or "") + (p.stderr or "")
    m = re.search(r"Tests\s+(\d+) passed", out)
    return (int(m.group(1)) if m else 0), p.returncode


def run_survey(views, viewport, out_dir, extra=None):
    """跑一次 tap_survey，返回 (退出码, 汇总 JSON 或 None, stdout)。"""
    cmd = [sys.executable, "-X", "utf8", os.path.join(HERE, "tap_survey.py"),
           "--url", URL, "--tag", os.path.basename(out_dir), "--out-dir", out_dir,
           "--views", views, "--viewport", viewport]
    cmd += extra or []
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800)
    path = os.path.join(out_dir, "survey.json")
    data = None
    if os.path.exists(path):
        data = json.load(io.open(path, encoding="utf-8"))
    return p.returncode, data, (p.stdout or "") + (p.stderr or "")


def view_stats(data, viewport, view):
    v = ((data or {}).get("viewports", {}).get(viewport, {}).get("views", {}) or {}).get(view)
    return v or {}


def main():
    global URL
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4246/")
    ap.add_argument("--out-dir", default=os.path.join(GAME, "data", "evidence", "mb11-2026-12-07", "mb11_probe"))
    args = ap.parse_args()
    URL = args.url
    os.makedirs(args.out_dir, exist_ok=True)
    print(f"批 MB11′ 探针 · {URL}")

    floor_src = read(os.path.join(HERE, "tap_floor.py"))
    mb10_src = read(os.path.join(HERE, "mb10_probe.py"))
    survey_src = read(os.path.join(HERE, "tap_survey.py"))
    readings = {}

    # ---------------- A 源码 ----------------
    def a_floor_single_def():
        has = "TOUCH_FLOOR = (43.5, 27.5)" in floor_src and "FINE_FLOOR = (23.5, 23.5)" in floor_src
        others = []
        for f in ("mb10_probe.py", "tap_survey.py", "mb9_probe.py", "mb10b_probe.py"):
            src = strip_comments(read(os.path.join(HERE, f)))
            if re.search(r"^TOUCH_FLOOR\s*=", src, flags=re.M) or re.search(r"^FINE_FLOOR\s*=", src, flags=re.M):
                others.append(f)
        return has and not others, f"tap_floor 定义了 · 别处另定义 {others or '0 个'}"

    def a_mb10_imports():
        ok = re.search(r"from tap_floor import [^\n]*TOUCH_FLOOR", mb10_src) and "def violations(rows, floor):" in mb10_src
        bare = re.search(r"^TOUCH_FLOOR\s*=", strip_comments(mb10_src), flags=re.M)
        return bool(ok) and not bare, "mb10_probe 走 tap_floor（无本地常量）" if ok and not bare else "还在自己定义"

    def a_survey_imports():
        ok = bool(re.search(r"from tap_floor import [^\n]*TOUCH_FLOOR", survey_src)) and \
            bool(re.search(r"from tap_floor import [^\n]*COLLECT", survey_src))
        bare = re.search(r"^TOUCH_FLOOR\s*=", strip_comments(survey_src), flags=re.M)
        return ok and not bare, "tap_survey 走 tap_floor" if ok and not bare else "口径没走 tap_floor"

    def a_dayreport_real():
        need = ["'.pill'", '[data-speed="16"]', 'st.get("rep")', "synthetic"]
        miss = [n for n in need if n not in survey_src]
        return not miss, f"命中 {len(need) - len(miss)}/{len(need)}" + (f" · 缺 {miss}" if miss else "")

    def a_views_six():
        m = re.search(r'VIEWS = \(([^)]*)\)', survey_src)
        names = re.findall(r'"([a-z]+)"', m.group(1)) if m else []
        return names == ["guide", "hud", "prefs", "shop", "recipe", "dayreport"], f"{names}"

    check("a_floor_single_def", a_floor_single_def)
    check("a_mb10_imports", a_mb10_imports)
    check("a_survey_imports", a_survey_imports)
    check("a_dayreport_real", a_dayreport_real)
    check("a_views_six", a_views_six)

    # ---------------- B 行为 ----------------
    def b_mb11_tests():
        n, code = run_vitest("tools/mb11.test.ts")
        return (code == 0 and n >= 8), f"{n} passed"

    check("b_mb11_tests", b_mb11_tests)

    # ---------------- C 运行时（三档六屏全量） ----------------
    for tag, vp, note in (("375", "375x667", "触屏最常用档"), ("320", "320x640", "最窄档"), ("1440", "1440x900", "鼠标档")):
        out_dir = os.path.join(args.out_dir, f"survey-{tag}")
        code, data, log = run_survey("all", vp, out_dir)
        readings[f"survey-{tag}"] = {"exit": code, "viewports": (data or {}).get("viewports", {})}
        if data is None:
            check(f"c_survey_{tag}", lambda: (False, f"没产出 survey.json · exit {code} · {log[-300:]}"))
            continue

        def c_floor(tag=tag, vp=vp, data=data, note=note):
            views = data["viewports"][vp]["views"]
            bad = {k: v["bad"] for k, v in views.items()}
            total = sum(v["total"] for v in views.values())
            return all(v == 0 for v in bad.values()), f"{note} · {len(views)} 屏 {total} 枚 · 不达标 {sum(bad.values())}"

        def c_dayreport(tag=tag, vp=vp, data=data):
            v = view_stats(data, vp, "dayreport")
            real = data["viewports"][vp].get("dayreport_real")
            return (bool(v) and v.get("total", 0) >= 40 and real is True,
                    f"{v.get('total')} 行 · real={real} · synthetic={v.get('synthetic')}")

        check(f"c_survey_{tag}", c_floor)
        check(f"c_dayreport_{tag}", c_dayreport)

    # ---------------- D 判别力 ----------------
    def d_floor_injected():
        out_dir = os.path.join(args.out_dir, "inject-shop")
        code, data, log = run_survey("shop", "375x667", out_dir, ["--inject", ".pane button{min-height:0!important}"])
        bad = view_stats(data, "375x667", "shop").get("bad", 0)
        readings["inject-shop"] = {"exit": code, "bad": bad}
        return (code == 2 and bad >= 8), f"注入后店铺屏不达标 {bad} 条（exit {code}，应 ≥8 / 2）"

    def d_dayreport_missing():
        out_dir = os.path.join(args.out_dir, "no-speed")
        code, data, log = run_survey("dayreport", "375x667", out_dir, ["--no-speed"])
        v = view_stats(data, "375x667", "dayreport")
        readings["no-speed"] = {"exit": code, "synthetic": v.get("synthetic"), "total": v.get("total")}
        return (code == 3 and v.get("synthetic") is True), \
            f"不开门 ⇒ synthetic={v.get('synthetic')} · exit {code}（应 True / 3）"

    check("d_floor_injected", d_floor_injected)
    check("d_dayreport_missing", d_dayreport_missing)

    # ---------------- E 经济没动 ----------------
    def e_econ():
        bal = strip_comments(read(BALANCE))
        mkt = strip_comments(read(MARKET))
        want = {"queueMax": "12", "patienceScale": "1.5"}
        miss = [k for k, v in want.items() if not re.search(rf"{k}\s*:\s*{re.escape(v)}\b", bal)]
        miss += [k for k, v in {"MARKET_CHANCE": "0.34", "MARKET_CAP": "0.35"}.items()
                 if not re.search(rf"{k}\s*=\s*{re.escape(v)}\b", mkt)]
        return not miss, f"缺 {miss}" if miss else "queueMax 12 · patienceScale 1.5 · MARKET_CHANCE 0.34 · MARKET_CAP 0.35"

    check("e_econ_untouched", e_econ)

    # ---------------- F 页面无真错 ----------------
    def f_no_pageerror():
        errs = []
        for k, v in readings.items():
            for vp in (v.get("viewports") or {}).values():
                errs += vp.get("consoleErrors", []) or []
        return not errs, f"{len(errs)} 条" if errs else "0 条"

    check("f_no_pageerror", f_no_pageerror)

    total = len(OK) + len(FAIL)
    print(f"\n{len(OK)}/{total} true")
    io.open(os.path.join(args.out_dir, "probe.json"), "w", encoding="utf-8").write(
        json.dumps({"url": URL, "ok": OK, "fail": FAIL, "detail": DETAIL, "readings": readings},
                   ensure_ascii=False, indent=1))
    print("→", os.path.join(args.out_dir, "probe.json"))
    return 0 if not FAIL else 1


if __name__ == "__main__":
    sys.exit(main())
