# -*- coding: utf-8 -*-
"""批 MB50′ 探针：首屏拆包（P1163：弱网 150ms/1.6Mbps 下 t_action ≤ 3s，首屏 JS ≤ 改前 60%）。

用法：
    npx vite --port 4252 --strictPort                    # dev（d_lazy_panel_works 要 dev）
    npx vite preview --port 4250 --strictPort            # preview(dist，弱网读数在这上面量）
    python -X utf8 tools/gate/mb50_probe.py --url http://localhost:4250/ --dev-url http://localhost:4252/
    python -X utf8 tools/gate/mb50_probe.py --ablate     # 先跑消融（动态 import 改回静态、重 build 量一遍、还原再 build）

判据（7 项，全 true 才算过）：
  a_weaknet_t_action       CDP 150ms RTT / 1.6Mbps，preview 上 375×667 与 1440×900 各 3 次，中位 ≤ 3000 ms
  b_first_screen_js_bytes  首屏 Script encodedDataLength 中位 ≤ 改前 571,935 B 的 60%（= 343,161 B）
  c_chunks_loaded          第一屏请求的 /assets/*.js 里除入口 index-*.js 之外 ≥1 个懒加载 chunk（列出文件名）
  d_lazy_panel_works       dev 上：选铺面 → 开张 → 点 HUD 账本页签（第一次才去拉 panels.ts）→ 内容出来；
                           面板内切配方 → 内容出来；pageerror 0
  e_no_pageerror           上面所有页面 0 条 pageerror
  f_mutate_red             --ablate 跑过并把证据落 mutate-red.json：静态 import 版必红（a 或 b）
  g_tree                   probe_tree.check_tree（LAOYOU_EXPECT_BRANCH 可注入，不写死分支）

改前读数（mb48b 证据，game/data/evidence/mb48b-2026-12-15/weaknet-*.json）：
  Script 571,935 B；t_action 3844.5–4121 ms（6 次）；总字节 1,286,326 B。
"""
import argparse
import io
import json
import os
import shutil
import statistics
import subprocess
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
EVID = os.path.join(GAME, "data", "evidence", "mb50-2026-12-15")
BEFORE_JS = 571935
JS_BUDGET = int(BEFORE_JS * 0.60)          # 343,161 B
T_ACTION_LIMIT = 3000

sys.path.insert(0, HERE)
import probe_watchdog  # noqa: E402
import probe_tree  # noqa: E402

checks = {}
detail = {}


def ok(name, cond, note=""):
    checks[name] = bool(cond)
    detail[name] = note
    print("%s %-26s · %s" % ("PASS" if cond else "FAIL", name, note), flush=True)


def needs_dev_server(url):
    """不是 dev 就返回原因（同 mb48b 口径）；是 dev 返回 None。"""
    probe = url.rstrip("/") + "/src/main.ts"
    cands = [probe]
    if "//localhost" in probe:
        cands.append(probe.replace("//localhost", "//[::1]"))
    last = None
    for p in cands:
        try:
            with urllib.request.urlopen(p, timeout=8) as r:
                ctype = (r.headers.get("Content-Type") or "").lower()
                body = r.read().decode("utf-8", "replace")
            if "javascript" in ctype and "loadOrCreate" in body:
                return None
            last = "%s Content-Type=%s" % (p, ctype)
        except Exception as err:  # noqa: BLE001
            last = "%s (%s: %s)" % (p, type(err).__name__, err)
    return last or "unknown"


INIT_JS = r"""
(() => {
  window.__mb = {t_action: null, el: null};
  const tick = () => {
    if (window.__mb.t_action !== null) return;
    const els = [...document.querySelectorAll('button:not([disabled]), [data-openpill]:not([disabled])')];
    for (const el of els) {
      const r = el.getBoundingClientRect();
      const cs = getComputedStyle(el);
      const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
      const hit = (cx >= 0 && cy >= 0 && cx < innerWidth && cy < innerHeight) ? document.elementFromPoint(cx, cy) : null;
      const clickable = !!hit && (hit === el || el.contains(hit));
      if (r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none' && clickable) {
        window.__mb.t_action = performance.now();
        window.__mb.el = (el.textContent || '').trim().slice(0, 16);
        return;
      }
    }
    requestAnimationFrame(tick);
  };
  document.addEventListener('DOMContentLoaded', tick, {once: true});
  if (document.readyState !== 'loading') tick();
})();
"""


def one_run(br, url, w, h):
    ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=1,
                         service_workers="block")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.add_init_script(INIT_JS)
    client = ctx.new_cdp_session(page)
    client.send("Network.enable")
    client.send("Network.setCacheDisabled", {"cacheDisabled": True})
    client.send("Network.emulateNetworkConditions", {
        "offline": False, "latency": 150,
        "downloadThroughput": 200000, "uploadThroughput": 200000})
    reqs = {}
    client.on("Network.requestWillBeSent", lambda e: reqs.setdefault(
        e["requestId"], {"url": e["request"]["url"], "type": e.get("type", "?")}))
    client.on("Network.loadingFinished", lambda e: reqs.setdefault(
        e.get("requestId"), {"url": "", "type": "?"}).update({"bytes": e.get("encodedDataLength", 0)}))

    page.goto(url, wait_until="load", timeout=120000)
    page.wait_for_function("window.__mb && window.__mb.t_action !== null", timeout=120000)
    data = page.evaluate("""() => {
      const paint = performance.getEntriesByType('paint').find(p => p.name === 'first-contentful-paint');
      const res = performance.getEntriesByType('resource').map(r => r.name);
      return {fcp: paint ? paint.startTime : null, t_action: window.__mb.t_action,
              el: window.__mb.el, resources: res};
    }""")
    by_type = {}
    total = 0
    assets_js = []
    for r in reqs.values():
        b = r.get("bytes", 0)
        total += b
        by_type[r.get("type", "?")] = by_type.get(r.get("type", "?"), 0) + b
        u = r.get("url", "")
        if "/assets/" in u and u.split("?")[0].endswith(".js"):
            assets_js.append(u.split("/")[-1])
    data.update({"by_type": by_type, "total_bytes": total,
                 "js_assets": sorted(set(assets_js)), "errs": errs})
    ctx.close()
    return data


def measure_url(url, viewports=(("375x667", 375, 667), ("1440x900", 1440, 900)), runs=3):
    from playwright.sync_api import sync_playwright
    out = []
    all_errs = []
    with sync_playwright() as p:
        br = p.chromium.launch()
        for name, w, h in viewports:
            rr = []
            for _ in range(runs):
                d = one_run(br, url, w, h)
                rr.append(d)
                all_errs.extend(d.get("errs", []))
                print("  %s t_action=%.0f script=%d total=%d js=%s" % (
                    name, d["t_action"], d["by_type"].get("Script", 0), d["total_bytes"], d["js_assets"]),
                    flush=True)
            out.append({"viewport": name, "runs": rr})
        br.close()
    return out, all_errs


def check_preview(url):
    res, errs = measure_url(url)
    io.open(os.path.join(EVID, "weaknet-after.json"), "w", encoding="utf-8").write(
        json.dumps(res, ensure_ascii=False, indent=1))

    ta = [r["t_action"] for vp in res for r in vp["runs"]]
    med = statistics.median(ta)
    ok("a_weaknet_t_action", med <= T_ACTION_LIMIT,
       "中位 %.0f ms（全 %s）· 门槛 ≤%d ms · 改前 3845–4121 ms" % (
           med, "/".join("%.0f" % x for x in ta), T_ACTION_LIMIT))

    js = [r["by_type"].get("Script", 0) for vp in res for r in vp["runs"]]
    jmed = statistics.median(js)
    ok("b_first_screen_js_bytes", jmed <= JS_BUDGET,
       "中位 %d B（全 %s）· 预算 ≤%d B（改前 %d B 的 60%%）" % (
           jmed, "/".join(str(x) for x in js), JS_BUDGET, BEFORE_JS))

    chunks = sorted({j for vp in res for r in vp["runs"] for j in r["js_assets"]
                     if not j.startswith("index-")})
    ok("c_chunks_loaded", len(chunks) >= 1, "懒加载 chunk：%s" % (", ".join(chunks) or "（无）"))

    ok("e_no_pageerror", not errs, "pageerror %d 条%s" % (
        len(errs), ("：" + errs[0][:120]) if errs else ""))


def check_dev(dev_url):
    from playwright.sync_api import sync_playwright
    os.makedirs(EVID, exist_ok=True)
    with sync_playwright() as p:
        br = p.chromium.launch()
        ctx = br.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        page = ctx.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(dev_url, wait_until="load", timeout=90000)
        page.wait_for_selector(".sitecard", timeout=90000)
        page.click(".sitecard")
        page.wait_for_timeout(200)
        page.click("[data-open]")
        page.wait_for_timeout(2500)

        before_res = set(page.evaluate(
            "() => performance.getEntriesByType('resource').map(r => r.name)"))
        has_panels_before = any("/src/ui/panels.ts" in u for u in before_res)

        skip = page.query_selector("[data-guide-skip]")
        if skip and skip.is_visible():
            skip.click()
            page.wait_for_timeout(300)

        page.click('[data-tab="ledger"]')
        page.wait_for_timeout(2000)
        led = page.evaluate("""() => {
          const m = [...document.querySelectorAll('.modal')].find(x => x.querySelector('.modalbox'));
          if (!m) return null;
          return {hidden: m.hidden, title: (m.querySelector('[data-mtitle]') || {}).textContent || '',
                  body: (m.querySelector('[data-body="ledger"]') || {}).textContent || ''};
        }""")
        after_res = set(page.evaluate(
            "() => performance.getEntriesByType('resource').map(r => r.name)"))
        has_panels_after = any("/src/ui/panels.ts" in u for u in (after_res - before_res))
        page.screenshot(path=os.path.join(EVID, "panel-ledger.png"))

        page.click('[data-tab2="recipe"]')
        page.wait_for_timeout(800)
        rec = page.evaluate("""() => {
          const m = [...document.querySelectorAll('.modal')].find(x => x.querySelector('.modalbox'));
          if (!m) return null;
          return {title: (m.querySelector('[data-mtitle]') || {}).textContent || '',
                  price: (m.querySelector('[data-pricev]') || {}).textContent || ''};
        }""")
        page.screenshot(path=os.path.join(EVID, "panel-recipe.png"))
        ctx.close()
        br.close()

    led_ok = bool(led) and led.get("hidden") is False and len(led.get("body", "")) > 30 \
        and "账本" in led.get("title", "")
    rec_ok = bool(rec) and "配方" in rec.get("title", "") and "¥" in rec.get("price", "")
    ok("d_lazy_panel_works", led_ok and rec_ok and (not has_panels_before) and has_panels_after and not errs,
       "账本 title=%r bodyLen=%d · 配方 title=%r price=%r · 开面板前已拉 panels.ts=%s → 点页签后才拉=%s · pageerror %d" % (
           led.get("title", "") if led else None, len(led.get("body", "")) if led else -1,
           rec.get("title", "") if rec else None, rec.get("price", "") if rec else None,
           has_panels_before, has_panels_after, len(errs)))
    if errs:
        checks["e_no_pageerror"] = False
        detail["e_no_pageerror"] = (detail.get("e_no_pageerror", "") + " · dev: " + errs[0][:120]).strip(" ·")
        print("FAIL e_no_pageerror (dev) · %s" % errs[0][:120], flush=True)
    return page_ok(errs)


def page_ok(errs):
    return not errs


def run_build():
    r = subprocess.run(["cmd", "/c", "npm run -s build"], cwd=GAME, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print((r.stdout or "")[-800:], flush=True)
        print((r.stderr or "")[-800:], flush=True)
    return r.returncode == 0


def ablate(preview_url):
    """消融：把 main.ts 换回 HEAD 的静态 import 版 → build → preview 量 → 还原 → build。"""
    main = os.path.join(GAME, "src", "main.ts")
    bak = main + ".mb50.bak"
    shutil.copyfile(main, bak)
    try:
        old = subprocess.check_output(["git", "-C", ROOT, "show", "HEAD:game/src/main.ts"])
        io.open(main, "w", encoding="utf-8", newline="\n").write(old.decode("utf-8"))
        if not run_build():
            print("ablate: build 失败", flush=True)
            return False
        res, errs = measure_url(preview_url, viewports=(("375x667", 375, 667),), runs=2)
        ta = [r["t_action"] for vp in res for r in vp["runs"]]
        js = [r["by_type"].get("Script", 0) for vp in res for r in vp["runs"]]
        chunks = sorted({j for vp in res for r in vp["runs"] for j in r["js_assets"]
                         if not j.startswith("index-")})
        red = []
        if statistics.median(ta) > T_ACTION_LIMIT:
            red.append("a_weaknet_t_action")
        if statistics.median(js) > JS_BUDGET:
            red.append("b_first_screen_js_bytes")
        doc = {"what": "main.ts 改回 HEAD 静态 import 版重新 build",
               "t_action": ta, "script_bytes": js, "chunks": chunks,
               "js_budget": JS_BUDGET, "t_action_limit": T_ACTION_LIMIT, "red": red}
        io.open(os.path.join(EVID, "mutate-red.json"), "w", encoding="utf-8").write(
            json.dumps(doc, ensure_ascii=False, indent=1))
        print("ablate: t_action=%s script=%s chunks=%s red=%s" % (
            "/".join("%.0f" % x for x in ta), js, chunks, red), flush=True)
        return len(red) >= 1
    finally:
        shutil.copyfile(bak, main)
        os.remove(bak)
        run_build()


def check_mutate():
    path = os.path.join(EVID, "mutate-red.json")
    try:
        doc = json.load(open(path, encoding="utf-8"))
        red = doc.get("red") or []
        good = bool(red) and (set(red) <= {"a_weaknet_t_action", "b_first_screen_js_bytes"})
        note = "静态 import 版必红：red=%s · t_action=%s ms · script=%s B" % (
            red, "/".join("%.0f" % x for x in doc.get("t_action", [])), doc.get("script_bytes"))
    except Exception as err:  # noqa: BLE001
        good = False
        note = "缺 mutate-red.json（先跑 --ablate）：%s: %s" % (type(err).__name__, err)
    ok("f_mutate_red", good, note)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4250/", help="preview(dist) 地址")
    ap.add_argument("--dev-url", default="http://localhost:4252/", help="dev 地址")
    ap.add_argument("--ablate", action="store_true", help="跑消融（改回静态 import → build → 量 → 还原）")
    ap.add_argument("--skip-browser", action="store_true")
    args = ap.parse_args()
    os.makedirs(EVID, exist_ok=True)
    probe_watchdog.arm("mb50")

    if args.ablate:
        if not ablate(args.url):
            print("ablate 结果：静态版未红（消融没判别力）", flush=True)

    if not args.skip_browser:
        check_preview(args.url)
        miss = needs_dev_server(args.dev_url)
        if miss:
            print("needs_dev_server：这个探针要 dev（vite --port 4252），当前 %s" % miss, flush=True)
            return 2
        check_dev(args.dev_url)

        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch()
            ctx = br.new_context(viewport={"width": 375, "height": 667}, device_scale_factor=1)
            pg = ctx.new_page()
            pg.goto(args.dev_url, wait_until="load", timeout=90000)
            pg.wait_for_timeout(800)
            v, why = probe_tree.check_tree(pg, cwd=GAME)
            ok("g_tree", v, why)
            br.close()

    check_mutate()

    io.open(os.path.join(EVID, "mb50-probe.json"), "w", encoding="utf-8").write(
        json.dumps({"checks": checks, "detail": detail}, ensure_ascii=False, indent=1))
    bad = [k for k, v in checks.items() if not v]
    print("\n%d 项 %d 过 %d 红" % (len(checks), len(checks) - len(bad), len(bad)), flush=True)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
