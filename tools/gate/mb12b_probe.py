# -*- coding: utf-8 -*-
"""批 MB12′ 探针（P813 + P815 + P816）：量的是「尺子」，不是产品。

三条缺口全是**探针能力不足**：
  P813 视口只有一档 ⇒ 320×640 上店铺页 sh 37,059 滚不到底，报「到底 False」
  P815 console 白名单只认 `/laoyou-api/` ⇒ 别的 404 被静默吞掉
  P816 没有 trace ⇒ 出问题只能看静态截图

所以我管什么：
  · `ios_probe.py` 真的支持多档视口、真的能落 trace、console 白名单真的会判红
  · 320 档 shop / recipe 两屏量得出「不达标 0 且到底」
  · 两次同样调用读数一致（可复现）
  · 两条判别力：把地板摘掉 / 不把 scrollTop 归零 时，读数必须变坏

不管什么：
  · 产品界面本身的对错（那是 ios_probe 各屏判据与各批探针的事）
  · 四种子（替身只许主窗跑）

用法：
  python -X utf8 tools/gate/mb12b_probe.py --url http://localhost:4247/
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
# 次窗（batch/webkit-tight）的提交；a_scope_ok 按它的文件清单判定（合并到 main 后仍成立）
BATCH_COMMIT = "17b2e74"
GATE = ROOT / "tools" / "gate"
GAME = ROOT / "game"
IOS = GATE / "ios_probe.py"
SLUG = "mb12b-2026-12-07"
EV = GAME / "data" / "evidence" / SLUG
OUT = EV / "mb12b_probe"

sys.path.insert(0, str(GATE))
import ios_probe as base  # noqa: E402  （同一把尺：复用它的口径，不另写一份）

from playwright.sync_api import sync_playwright  # noqa: E402

URL = os.environ.get("PW_URL", "http://localhost:4247/")
NPM = "npx.cmd" if os.name == "nt" else "npx"
CHECKS = []


def add(name, ok, detail=""):
    CHECKS.append({"name": name, "ok": bool(ok), "detail": detail})
    print(("  OK " if ok else "  XX ") + name + " · " + detail)


def sh(args, cwd, timeout=1800):
    """跑一条外部命令，返回 (rc, stdout+stderr)。编码一律 utf-8，别让中文变问号。

    超时返回 rc=-9 而不是抛异常：探针要把「这条跑挂了」当成一条判据的红，而不是把整轮崩掉。
    """
    try:
        p = subprocess.run(args, cwd=str(cwd), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired as e:
        tail = ""
        if e.output:
            tail = e.output if isinstance(e.output, str) else e.output.decode("utf-8", "replace")
        return -9, (tail + "\n[超时 %ds]" % timeout)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


# ---------------------------------------------------------------- A 源码/接口

def part_a():
    src = IOS.read_text(encoding="utf-8").replace("\r\n", "\n")

    # A1 多档视口真的接上了（不看文档串，看解析器行为）
    ok_parse = base.parse_viewports("320x640") == [(320, 640)]
    ok_multi = base.parse_viewports("393x852,320x640") == [(393, 852), (320, 640)]
    bad_rejected = False
    try:
        base.parse_viewports("99999x640")
    except SystemExit:
        bad_rejected = True
    add("a_viewport_flag",
        ok_parse and ok_multi and bad_rejected and base.DEFAULT_VIEWPORTS == [(393, 852)],
        "parse('320x640')=%s · 双档=%s · 越界被拒=%s · 默认=%s"
        % (base.parse_viewports("320x640"), ok_multi, bad_rejected, base.DEFAULT_VIEWPORTS))

    # A2 trace 真的 start/stop，并且大小记进结果
    ok_trace = ('ap.add_argument("--trace"' in src and "ctx.tracing.start(" in src
                and "ctx.tracing.stop(" in src and 'trace-' in src and '"bytes"' in src)
    add("a_trace_flag", ok_trace,
        "arg=%s start=%s stop=%s bytes=%s"
        % ('--trace' in src, "ctx.tracing.start(" in src,
           "ctx.tracing.stop(" in src, '"bytes"' in src))

    # A3 白名单是具名的：每条有 match 与理由；未知串必须落到红
    allow = getattr(base, "CONSOLE_ALLOW", [])
    named = [a for a in allow if a.get("match") and str(a.get("reason", "")).strip()]
    unknown_is_red = base.console_allowed({"text": "GET /__not_exist__.png 404", "url": ""}) is None
    api_is_allowed = base.console_allowed(
        {"text": "Failed to load resource: 404", "url": "http://localhost:4247/laoyou-api/talk"}) is not None
    add("a_console_whitelist",
        len(allow) >= 1 and len(named) == len(allow) and unknown_is_red and api_is_allowed
        and "console_clean" in src,
        "白名单 %d 条（都写了原因=%s）· 未知判红=%s · 接口放行=%s · 判据存在=%s"
        % (len(allow), len(named) == len(allow), unknown_is_red, api_is_allowed,
           "console_clean" in src))

    # A4 本批只动尺子：确认次窗那个 commit 里 game/src 一个字没改
    # 合并到 main 之后不能再拿 `git diff origin/main...HEAD` 判 —— 那会把主窗自己的
    # 改动（game/src/ui/hud.css、tap_floor.py…）也算进来，判据恒红；改成只看次窗提交。
    rc, out = sh(["git", "show", "--name-only", "--format=", BATCH_COMMIT], ROOT)
    files = [ln.strip() for ln in out.splitlines() if ln.strip()]
    names = []
    for ln in files:
        parts = ln.split()
        names.append(parts[-1] if len(parts) > 1 else ln)
    touched_src = [n for n in names if n.startswith("game/src/")]
    touched_banned = [n for n in names if n.startswith(("deploy/", ".junshi/ledger.md"))
                      or n in ("docs/ACCEPTANCE.md", "game/src/sw.js")
                      or n.startswith("tools/gate/mb11") or n.startswith("tools/gate/mb12_probe.py")
                      or n in ("tools/gate/tap_floor.py", "tools/gate/tap_survey.py")]
    add("a_scope_ok", not touched_src and not touched_banned,
        "改动 %d 个文件 · game/src 改动 %d · 禁碰命中 %d%s"
        % (len(names), len(touched_src), len(touched_banned),
           (" · " + ", ".join(touched_banned[:4])) if touched_banned else ""))


# ---------------------------------------------------------------- B 行为

def part_b():
    rc, log = sh([NPM, "vitest", "run", "--no-file-parallelism", "tools/mb12b.test.ts"], GAME, 600)
    import re
    m = re.search(r"Tests\s+(\d+)\s+passed", log)
    passed = int(m.group(1)) if m else 0
    add("b_mb12b_tests", rc == 0 and passed >= 4,
        "vitest tools/mb12b.test.ts · passed=%d · rc=%d" % (passed, rc))

    rc2, log2 = sh([NPM, "tsc", "--noEmit"], GAME, 900)
    tail = [ln for ln in log2.splitlines() if ln.strip()][-1:] or [""]
    add("b_tsc", rc2 == 0, "tsc --noEmit rc=%d · %s" % (rc2, tail[0][:80]))


# ---------------------------------------------------------------- C 运行时（子进程跑真探针）

def run_ios(extra, out_name, timeout=600):
    """跑一次 ios_probe 子进程。
    超时给死 —— 本机有别的批在跑长跑门（playthrough_gate 会把 CPU 拉满），
    WebKit 抢不到时间时会**卡住而不是报错**（实测：一次 10 分钟没输出）。宁可判红也不要吊死。
    """
    out_dir = EV / out_name
    out_dir.mkdir(parents=True, exist_ok=True)
    args = [sys.executable, "-X", "utf8", str(IOS), "--url", URL, "--out-dir", str(out_dir)] + extra
    rc, log = sh(args, ROOT, timeout)
    path = out_dir / "ios_probe.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    return rc, log, data, out_dir


def part_c():
    # 320 档 + trace：一次覆盖 P813 与 P816
    trace_dir = EV / "trace"
    rc320, log320, d320, _ = run_ios(["--viewport", "320x640", "--trace", str(trace_dir)], "ios-320")
    ok_open = bool(d320 and d320["shop"]["opened"] and d320["recipe"]["opened"])
    shop, recipe = (d320["shop"], d320["recipe"]) if d320 else ({}, {})
    shop_bad = len(base.tap_fail(shop.get("taps", [])))
    rec_bad = len(base.tap_fail(recipe.get("taps", [])))
    add("c_shop_320",
        rc320 == 0 and ok_open and shop_bad == 0 and shop.get("atBottom") is True
        and len(shop.get("taps", [])) >= 40,
        "320 档 shop · 控件 %d · 不达标 %d · 滚 %d 步 · 到底 %s · rc=%d"
        % (len(shop.get("taps", [])), shop_bad, shop.get("steps", 0),
           shop.get("atBottom"), rc320))
    add("c_recipe_320",
        rc320 == 0 and rec_bad == 0 and recipe.get("atBottom") is True
        and len(recipe.get("taps", [])) >= 20,
        "320 档 recipe · 控件 %d · 不达标 %d · 滚 %d 步 · 到底 %s"
        % (len(recipe.get("taps", [])), rec_bad, recipe.get("steps", 0), recipe.get("atBottom")))

    # 两次同样调用必须读数一致（探针自己不许飘）
    rc1, _, d1, _ = run_ios([], "ios-393-a")
    rc2, _, d2, _ = run_ios([], "ios-393-b")
    same = bool(d1 and d2
                and len(d1["shop"]["taps"]) == len(d2["shop"]["taps"])
                and len(d1["recipe"]["taps"]) == len(d2["recipe"]["taps"])
                and d1["shop"]["steps"] == d2["shop"]["steps"])
    add("c_iphone_repeat", rc1 == 0 and rc2 == 0 and same,
        "393 跑两次 · rc=%d/%d · shop %s/%s · recipe %s/%s · steps %s/%s"
        % (rc1, rc2, len(d1["shop"]["taps"]) if d1 else "-", len(d2["shop"]["taps"]) if d2 else "-",
           len(d1["recipe"]["taps"]) if d1 else "-", len(d2["recipe"]["taps"]) if d2 else "-",
           d1["shop"]["steps"] if d1 else "-", d2["shop"]["steps"] if d2 else "-"))

    # P815 自证：注入一条不认识的 404 ⇒ 必须判红、进程非 0
    rc404, log404, d404, _ = run_ios(["--inject-404"], "ios-inject404")
    red = (d404 or {}).get("console_red", [])
    cc_raw = (d404 or {}).get("verdicts", {}).get("console_clean")
    # 判据值是 {"ok": bool, "note": str}，不是裸布尔（踩过：拿 `is False` 判红永远不成立）
    cc = cc_raw.get("ok") if isinstance(cc_raw, dict) else cc_raw
    add("c_unknown_404_red", rc404 != 0 and cc is False and len(red) >= 1,
        "inject-404 · rc=%d · console_clean=%s · 判红 %d 条 · 例 %s"
        % (rc404, cc, len(red), (red[0]["text"][:48] if red else "")))

    # P816 trace 落盘且记了大小
    zips = sorted(trace_dir.glob("trace-*.zip")) if trace_dir.exists() else []
    size = zips[0].stat().st_size if zips else 0
    recorded = ((d320 or {}).get("trace") or {}).get("bytes")
    add("c_trace_written", bool(zips) and size > 10 * 1024 and recorded == size,
        "trace %s · %d B（>10 KB）· 结果里记的位置=%s"
        % (zips[0].name if zips else "无", size, (d320 or {}).get("trace")))


# ---------------------------------------------------------------- D 判别力（真注入，必须变坏）

def part_d():
    with sync_playwright() as pw:
        browser = pw.webkit.launch()
        try:
            ctx = browser.new_context(**dict(base.IPHONE, viewport={"width": 320, "height": 640}))
            pg = ctx.new_page()
            base.open_app(pg)
            shot = str(OUT / "d-panel-320.png")

            # 基线：320 档店铺页
            rows0 = base.scan_panel(pg, "shop", shot)
            bad0 = len(base.tap_fail(rows0["taps"]))
            steps0 = rows0["steps"]

            # D1 摘掉地板：把按钮的 min-height 压成 0（这就是 P777/P805 那批分给产品的活）
            pg.add_style_tag(content=".pane button{min-height:0!important}")
            pg.wait_for_timeout(300)
            rows1 = base.scan_panel(pg, "shop", str(OUT / "d-floor-removed.png"))
            bad1 = len(base.tap_fail(rows1["taps"]))
            add("d_floor_removed", bad0 == 0 and bad1 >= 8,
                "320 档 shop 不达标 %d → %d（摘掉 .pane button 地板后必须 ≥8）"
                % (bad0, bad1))

            # D2 不把 scrollTop 归零：从上次停的位置起扫，读数必须变小（证明「归零」那条纪律在起作用）。
            # 复用同一个页面 —— 新开一页会共享 localStorage，直接进游戏，`[data-site]` 已经不在了
            # （踩过：open_app 里 `document.querySelector('[data-site="alley"]')` 拿到 null）。
            pg.evaluate("() => { document.querySelectorAll('style').forEach((s) => {"
                        " if (s.textContent && s.textContent.indexOf('min-height:0!important') >= 0) s.remove(); }); }")
            pg.wait_for_timeout(200)
            base.js_click(pg, '[data-tab="shop"]')
            pg.wait_for_timeout(700)
            pg.evaluate("() => { const b = document.querySelector('.modal:not([hidden]) .modalbody');"
                        " if (b) b.scrollTop = 3000; }")
            pg.wait_for_timeout(250)
            rows_noreset = base.scan_panel(pg, "shop", str(OUT / "d-no-reset.png"), reset_top=False)
            rows_reset = base.scan_panel(pg, "shop", str(OUT / "d-with-reset.png"))
            first_noreset = len(rows_noreset["taps"])
            first_reset = len(rows_reset["taps"])
            add("d_scroll_from_top",
                first_noreset != first_reset and first_reset >= first_noreset,
                "320 档 shop · 不归零从 3000 起扫 %d 类（%d 步）· 归零后 %d 类（%d 步）"
                % (first_noreset, rows_noreset["steps"], first_reset, rows_reset["steps"]))
        finally:
            browser.close()


# ---------------------------------------------------------------- E 产物

def part_e():
    # 读的是 main() 里刚落盘的那份（`dump()` 在 part_e 之前调过一次）：
    # 判据要能证明「这轮真把结果写进 json 了」，而不是自己数自己。
    path = OUT / "probe.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    rows = data.get("checks", [])
    add("e_probe_json",
        len(rows) >= 13 and len(rows) == len(CHECKS) and all(r["ok"] for r in rows)
        and data.get("url") == URL,
        "probe.json · 落盘 %d 条（本轮在此之前 %d 条）· 全 true=%s · url=%s"
        % (len(rows), len(CHECKS), all(r["ok"] for r in rows) if rows else False, data.get("url")))


def dump():
    """把目前的判据落盘（`e_probe_json` 要读本轮写出来的这份文件，所以中途也得写一次）。"""
    ok = sum(1 for c in CHECKS if c["ok"])
    (OUT / "probe.json").write_text(json.dumps(
        {"url": URL, "checks": CHECKS, "ok": ok, "total": len(CHECKS)},
        ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=None)
    args = ap.parse_args()
    global URL
    if args.url:
        URL = args.url
    base.URL = URL
    OUT.mkdir(parents=True, exist_ok=True)

    print("==" * 40)
    print("批 MB12′ 探针 · %s" % URL)
    part_a()
    part_b()
    part_c()
    part_d()
    dump()          # 先落盘：part_e 要读「本轮前面这些条」的结果，而不是空文件/上一轮的文件
    part_e()
    dump()

    ok = sum(1 for c in CHECKS if c["ok"])
    bad = [c["name"] for c in CHECKS if not c["ok"]]
    print("-" * 80)
    print("结果：%d / %d true%s" % (ok, len(CHECKS),
                                   (" · 红：" + ", ".join(bad)) if bad else ""))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
