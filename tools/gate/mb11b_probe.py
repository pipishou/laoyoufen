# -*- coding: utf-8 -*-
"""批 MB11′ 探针：P805 —— WebKit 探针补 `shop` 与 `recipe` 两屏。

我管什么：
- `tools/gate/ios_probe.py` 有没有真的把店铺与配方两屏纳入（源码判据）；
- 这两屏在 **WebKit / iPhone 16 393×852** 上**整页滚到底**之后，可点元素是不是都 ≥44×28 屏幕像素；
- 扫页是不是可复现（步数有上限、每屏从顶部开始、面板内点击走 DOM 点击）；
- 判据有没有在看那个东西（两条注入判别力）。

我不管什么：
- 四种子 / 经济（本批一行产品代码都没改，这里只做 `git status` 自查）；
- 真机（滚动惯性、地址栏收缩、VoiceOver 节奏，探针量不到 —— 见文档）；
- 其它视口与 Chromium 那套普查（`mb10_probe.py` 管，**别在这里重复实现**）。

用法：
    python -X utf8 tools/gate/mb11b_probe.py --url http://localhost:4247/
    python -X utf8 tools/gate/mb11b_probe.py --url http://localhost:4247/ --skip-ios   # 复用已有 ios_probe.json
"""
import argparse
import io
import json
import os
import re
import subprocess
import sys

from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
GATE = os.path.join(ROOT, "tools", "gate")
GAME = os.path.join(ROOT, "game")
IOS = os.path.join(GATE, "ios_probe.py")
EVID = os.path.join(GAME, "data", "evidence", "mb11b-2026-12-07")
OUT = os.path.join(EVID, "mb11b_probe")
IOS_OUT = os.path.join(EVID, "ios_probe")

sys.path.insert(0, GATE)
import ios_probe as base  # noqa: E402  —— 复用同一套 COLLECT/SCROLL/open_app/scan_panel，避免两处口径

OK, FAIL, DETAIL, READ = [], [], {}, {}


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


def strip_comments(src):
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    return re.sub(r"(?<!:)//[^\n]*", "", src)


def violations(rows, floor=None):
    hmin, wmin = floor or base.FLOOR_TOUCH
    return [r for r in rows if r["h"] < hmin - base.TOL or r["w"] < wmin - base.TOL]


def write_json(url):
    p = os.path.join(OUT, "probe.json")
    io.open(p, "w", encoding="utf-8").write(
        json.dumps({"url": url, "ok": OK, "fail": FAIL, "detail": DETAIL, "readings": READ},
                   ensure_ascii=False, indent=1))
    return p


def main():
    global URL
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=os.environ.get("PW_URL", "http://localhost:4247/"))
    ap.add_argument("--skip-ios", action="store_true", help="复用已有 ios_probe.json，不重跑 WebKit")
    args = ap.parse_args()
    URL = args.url
    base.URL = URL
    os.makedirs(OUT, exist_ok=True)
    src = read(IOS)
    code = strip_comments(src)

    # ---------------- A 源码：两屏真的接上了 ----------------
    def a_has_shop():
        ok = ("[data-tab=\"{tab}\"]" in code and 'scan_panel(pg, "shop"' in code
              and 'for key in ("shop", "recipe")' in code)
        return ok, "开店铺面板 → 采集 → 判据循环" if ok else "缺 shop 屏的采集或判据"

    def a_has_recipe():
        ok = 'scan_panel(pg, "recipe"' in code and "06-webkit-recipe.png" in code
        return ok, "开配方面板 → 采集 → 判据 + 截图" if ok else "缺 recipe 屏的采集或截图"

    def a_scrolls_panels():
        m = re.search(r"SCROLL_MAX_STEPS\s*=\s*(\d+)", code)
        loop = "for i in range(SCROLL_MAX_STEPS)" in code
        guard = 'if info["atBottom"]' in code
        reset = "b.scrollTop = 0" in code
        ok = bool(m) and int(m.group(1)) <= 60 and loop and guard and reset
        return ok, (f"上限 {m.group(1) if m else '缺'} · 循环 {loop} · 到底即停 {guard} · 每屏归零 {reset}")

    def a_floor_untouched():
        # 批 MB11′ 合并后：口径统一到 `tap_floor.py`，这里不再找字面量，
        # 改为「ios_probe 走 import + 生效值仍是 43.5 / 27.5」两件事一起验。
        imported = re.search(r"from tap_floor import [^\n]*TOUCH_FLOOR", code)
        aliased = re.search(r"FLOOR_TOUCH\s*=\s*TOUCH_FLOOR", code)
        floor_py = os.path.join(GATE, "tap_floor.py")
        with io.open(floor_py, "r", encoding="utf-8", newline="") as f:
            fp = f.read()
        # 注意：`tap_floor.py` 的文档字符串里也写着 `TOUCH_FLOOR = (44.0, 28.0)`（讲历史），
        # 所以必须按行首锚定，否则 re.search 会抓到那句注释里的旧值。
        m = re.search(r"^TOUCH_FLOOR\s*=\s*\(\s*([\d.]+)\s*,\s*([\d.]+)\s*\)", fp, re.M)
        if not m:
            return False, "tap_floor.py 里找不到 TOUCH_FLOOR"
        eff = (float(m.group(1)), float(m.group(2)))
        try:
            sys.path.insert(0, GATE)
            from tap_floor import TOUCH_FLOOR as LIVE  # noqa: PLC0415
            live = (float(LIVE[0]), float(LIVE[1]))
        except Exception:  # noqa: BLE001
            live = eff
        ok = bool(imported) and bool(aliased) and eff == (43.5, 27.5) and live == eff
        return ok, (f"import={bool(imported)} · 别名={bool(aliased)} · 生效 {live}"
                    f"（应 43.5 / 27.5；没被改成一刀切 44 或鼠标 24）")

    check("ios_probe_has_shop", a_has_shop)
    check("ios_probe_has_recipe", a_has_recipe)
    check("ios_probe_scrolls_panels", a_scrolls_panels)
    check("ios_probe_floor_untouched", a_floor_untouched)

    # ---------------- B 行为：结构测试 ----------------
    def b_tests():
        p = subprocess.run(["npx.cmd", "vitest", "run", "--no-file-parallelism", "tools/mb11b.test.ts"],
                           cwd=GAME, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=600)
        out = (p.stdout or "") + (p.stderr or "")
        m = re.search(r"Tests\s+(\d+) passed", out)
        n = int(m.group(1)) if m else 0
        fail = re.search(r"Tests\s+\d+ failed", out)
        return (n >= 3 and not fail and p.returncode == 0), f"{n} passed · rc={p.returncode}"

    check("mb11b_tests_green", b_tests)

    # ---------------- C 运行时：先跑 ios_probe，再读它的 json ----------------
    def run_ios():
        if args.skip_ios and os.path.exists(os.path.join(IOS_OUT, "ios_probe.json")):
            return 0
        p = subprocess.run([sys.executable, "-X", "utf8", IOS, "--url", URL,
                            "--out-dir", os.path.relpath(IOS_OUT, ROOT)],
                           cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=1800)
        print("      ios_probe rc=%d" % p.returncode)
        return p.returncode

    rc = run_ios()
    jp = os.path.join(IOS_OUT, "ios_probe.json")
    data = json.load(io.open(jp, encoding="utf-8")) if os.path.exists(jp) else {}
    READ["ios_probe"] = {"rc": rc, "json": jp, "verdicts": data.get("verdicts", {})}

    def floor_of(key):
        v = (data.get("verdicts") or {}).get(f"tap_floor[{key}]") or {}
        taps = (data.get(key) or {}).get("taps") or []
        bad = violations(taps)
        return v, taps, bad

    def c_shop_floor():
        v, taps, bad = floor_of("shop")
        ok = bool(v.get("ok")) and not bad and len(taps) >= 1
        return ok, f"{len(taps)} 枚 · 不达标 {len(bad)}" + (f" · 例 {bad[0]}" if bad else "")

    def c_recipe_floor():
        v, taps, bad = floor_of("recipe")
        ok = bool(v.get("ok")) and not bad and len(taps) >= 1
        return ok, f"{len(taps)} 枚 · 不达标 {len(bad)}" + (f" · 例 {bad[0]}" if bad else "")

    def scrolled(key, ratio):
        d = data.get(key) or {}
        taps = d.get("taps") or []
        first = int(d.get("firstScreen") or 0)
        r = (len(taps) / first) if first else 0.0
        ok = bool(d.get("atBottom")) and first > 0 and r >= ratio
        return ok, f"首屏 {first} 枚 → 滚完 {len(taps)} 枚（{r:.2f}×，门槛 {ratio}）· 滚 {d.get('steps')} 步 · 到底 {d.get('atBottom')}"

    def c_shop_scrolled():
        return scrolled("shop", 1.6)

    def c_recipe_scrolled():
        return scrolled("recipe", 1.3)

    def c_no_new_pageerror():
        errs = [e for e in (data.get("console") or []) if "laoyou-api" not in (e.get("url") or "")]
        READ["console"] = data.get("console") or []
        return not errs, f"{len(errs)} 条" + (f" · 例 {errs[0]}" if errs else "（只有 /laoyou-api/ 那类可忽略）")

    def c_screens_shot():
        shots = {n: os.path.join(IOS_OUT, f"{n}-webkit-{k}.png")
                 for n, k in (("05", "shop"), ("06", "recipe"))}
        sizes = {n: (os.path.getsize(p) if os.path.exists(p) else 0) for n, p in shots.items()}
        ok = all(v > 10_000 for v in sizes.values())
        return ok, " · ".join(f"{n} {v} B" for n, v in sizes.items())

    check("webkit_shop_tap_floor", c_shop_floor)
    check("webkit_recipe_tap_floor", c_recipe_floor)
    check("webkit_shop_scrolled", c_shop_scrolled)
    check("webkit_recipe_scrolled", c_recipe_scrolled)
    check("webkit_no_new_pageerror", c_no_new_pageerror)
    check("webkit_screens_shot", c_screens_shot)

    # ---------------- D 判别力：注入那个病，读数必须变 ----------------
    with sync_playwright() as pw:
        browser = pw.webkit.launch()

        def inject_run(tab, css):
            """注 CSS → 用 ios_probe 的 scan_panel 重扫 → 返回扫描结果。"""
            ctx = browser.new_context(**base.IPHONE)
            pg = ctx.new_page()
            base.open_app(pg)
            pg.add_style_tag(content=css)
            pg.wait_for_timeout(200)
            d = base.scan_panel(pg, tab, os.path.join(OUT, f"red-{tab}.png"))
            ctx.close()
            return d

        def d_shop_floor():
            d = inject_run("shop", ".pane button, .pane .pickbtn{min-height:0 !important}")
            bad = violations(d["taps"])
            READ["inject-shop"] = {"bad": len(bad), "sample": bad[:4], "steps": d["steps"],
                                   "total": len(d["taps"])}
            return len(bad) >= 8, f"摘掉 `.pane button` 地板 ⇒ 不达标 {len(bad)} 条（应 ≥8）· 例 " + \
                (f"{bad[0]}" if bad else "无")

        def d_recipe_floor():
            d = inject_run("recipe", '.pane input[type="range"]{height:2px !important}')
            bad = violations(d["taps"])
            READ["inject-recipe"] = {"bad": len(bad), "sample": bad[:4], "steps": d["steps"],
                                     "total": len(d["taps"])}
            return len(bad) >= 1, f"滑杆压到 2px ⇒ 不达标 {len(bad)} 条（应 ≥1）· 例 " + \
                (f"{bad[0]}" if bad else "无")

        check("discriminative_shop_floor", d_shop_floor)
        check("discriminative_recipe_floor", d_recipe_floor)
        browser.close()

    # ---------------- E 自证：probe.json 真的落盘且含三键 ----------------
    pre = write_json(URL)

    def e_probe_json():
        j = json.load(io.open(pre, encoding="utf-8"))
        keys = all(k in j for k in ("ok", "fail", "detail"))
        rd = j.get("readings", {})
        ok = keys and "ios_probe" in rd and "inject-shop" in rd and "inject-recipe" in rd
        return ok, f"{os.path.basename(pre)} 三键 {keys} · readings {sorted(rd)}"

    check("probe_json_written", e_probe_json)

    total = len(OK) + len(FAIL)
    print(f"\n{len(OK)}/{total} true")
    p = write_json(URL)
    print("→", p)
    return 0 if not FAIL else 1


if __name__ == "__main__":
    sys.exit(main())
