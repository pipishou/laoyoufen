# -*- coding: utf-8 -*-
"""批 MB48b′ 探针：像素字体子集化（首屏）+ 缺字断言 + 弱网首屏（before/after 证据）。

用法：
    npx vite --port 4248 --strictPort                                  # dev（本探针要 dev）
    python -X utf8 tools/gate/mb48b_probe.py --url http://localhost:4248/
    （可选）--skip-browser  只跑源码/证据面（不用起 dev）

为什么必须 dev：本探针要看的是「源码里的子集 + @font-face + preload」是否真的生效，
`vite preview` 服务的 dist 是打包产物，改了源码它不会变；开跑前 needs_dev_server 先探
`/src/main.ts` 的 Content-Type（preview 下会 404 / 回落 index.html），不是 dev 就直说并退出 2。

判据（全 true 才算过）：
  coverage_check           `subset-font.py --check`：子集 cmap 覆盖全量有条形的全部源码字符，缺 0
  coverage_ablation_red    `--check --inject 龘`：必红（exit 1、缺 1 个、点名「龘」）——判据有判别力
  subset_size_le_150k      子集 woff2 文件 ≤150 KB，原全量留档仍在
  font_gz_bytes            运行时字体一次传输的 encodedDataLength ≤150 KB（dev 上实测 68 348 B）
  first_actionable_ms      dev 首屏「第一个真可点按钮」出现（performance.now，ms）≤5 000
  preload_font_present     DOM 有 <link rel=preload as=font> 指向子集 woff2，且 document.fonts.check 为真
  pixel_diff_zero          375×667 与 1440×900 两张固定状态截图 before/after 逐像素 0 差
  weaknet_bytes_saved      preview 弱网（150ms / 1.6Mbps）before→after 传输字节至少省 40%，且字体 ≤150 KB
  no_pageerror             控制台 0 条 pageerror
  z_tree_assert            建树断言（env > cwd git > SKIP，不写死分支名）

怎么量的（防假绿）：
  · 弱网首屏在 preview(dist) 上量：dev 是 200+ 个未打包模块，150ms RTT 下 120s 都 load 不完 —
    这不是玩家会遇到的形态；弱网读数落 `game/data/evidence/mb48b-2026-12-15/weaknet-*.json`，
    探针只核对证据里的字节数（before/after 都是同一个测量脚本、同一组参数量的）。
  · dev 首屏时间**不挂弱网**，只量「本地 dev 首屏首个可点按钮出现」（读数的意义是没被字体卡住）。
  · 逐像素比对用固定 Date.now / crypto.randomUUID 的截图（setup.ts:50 店名种子取 Date.now，
    main.ts:131 playerId 取 crypto.randomUUID —— 不钉住这两样，两次加载画面本来就不同）。
"""
import argparse
import gzip
import io
import json
import os
import subprocess
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
EVID = os.path.join(GAME, "data", "evidence", "mb48b-2026-12-15")
SCRIPT = os.path.join(GAME, "scripts", "subset-font.py")
SUBSET = os.path.join(GAME, "src", "ui", "fonts", "fusion-pixel-12px-proportional-sc.woff2")
FULL = os.path.join(GAME, "src", "ui", "fonts", "fusion-pixel-12px-proportional-sc.full.woff2")
FONT_LIMIT = 150 * 1024

sys.path.insert(0, HERE)
import probe_watchdog  # noqa: E402
import probe_tree as _T  # noqa: E402
try:
    import dev_guard  # noqa: E402
except Exception:  # noqa: BLE001
    dev_guard = None

checks = {}
detail = {}


def ok(name, cond, note=""):
    checks[name] = bool(cond)
    detail[name] = note
    print("%s %-26s · %s" % ("PASS" if cond else "FAIL", name, note), flush=True)


def needs_dev_server(url):
    """不是 dev 就返回原因（同 mb20c_probe 口径）；是 dev 返回 None。"""
    probe = url.rstrip("/") + "/src/main.ts"
    cands = [probe]
    if "//localhost" in probe:
        cands.append(probe.replace("//localhost", "//[::1]"))
    last = None
    for p in cands:
        try:
            with urllib.request.urlopen(p, timeout=8) as r:
                ctype = (r.headers.get("Content-Type") or "").lower()
                # 标记在文件后段（vite 会把 import 转换后放前面），要读全再判
                body = r.read().decode("utf-8", "replace")
            if "javascript" in ctype and "loadOrCreate" in body:
                return None
            last = "%s Content-Type=%s" % (p, ctype)
        except Exception as err:  # noqa: BLE001
            last = "%s (%s: %s)" % (p, type(err).__name__, err)
    return last or "unknown"


def run_check(*extra):
    r = subprocess.run(["python", "-X", "utf8", SCRIPT, "--check", *extra],
                       cwd=GAME, capture_output=True, text=True, encoding="utf-8")
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def check_sources():
    rc, out = run_check()
    ok("coverage_check", rc == 0 and "缺 0 个" in out, "rc=%s · %s" % (rc, out.strip().splitlines()[0] if out.strip() else ""))
    rc2, out2 = run_check("--inject", "龘")
    ok("coverage_ablation_red", rc2 == 1 and "缺 1 个" in out2 and "龘" in out2,
       "rc=%s · %s" % (rc2, " | ".join(out2.strip().splitlines()[:2])[:120]))
    sub = os.path.getsize(SUBSET) if os.path.exists(SUBSET) else -1
    gz = len(gzip.compress(open(SUBSET, "rb").read(), 9)) if sub > 0 else -1
    ok("subset_size_le_150k", 0 < sub <= FONT_LIMIT and os.path.exists(FULL),
       "子集 %d B（gzip %d B），全量留档 %s B，门槛 ≤%d B" % (
           sub, gz, os.path.getsize(FULL) if os.path.exists(FULL) else -1, FONT_LIMIT))


def check_evidence_static():
    # 逐像素 0 差
    try:
        from PIL import Image, ImageChops
        res = {}
        for vp in ("375x667", "1440x900"):
            a = Image.open(os.path.join(EVID, "before-%s.png" % vp)).convert("RGB")
            b = Image.open(os.path.join(EVID, "after-%s.png" % vp)).convert("RGB")
            d = ImageChops.difference(a, b)
            n = sum(1 for px in d.getdata() if px != (0, 0, 0))
            res[vp] = n
        ok("pixel_diff_zero", all(v == 0 for v in res.values()),
           "diff_px %s（固定 Date.now + UUID 后的 before/after）" % res)
    except Exception as err:  # noqa: BLE001
        ok("pixel_diff_zero", False, "读证据图失败: %s: %s" % (type(err).__name__, err))

    # 弱网 before/after 字节
    try:
        bf = json.load(open(os.path.join(EVID, "weaknet-before.json"), encoding="utf-8"))
        af = json.load(open(os.path.join(EVID, "weaknet-after.json"), encoding="utf-8"))
        def agg(doc):
            runs = [r for v in doc for r in v["runs"]]
            tot = sum(r["total_bytes"] for r in runs) / max(1, len(runs))
            fb = [f["bytes"] for r in runs for f in r.get("font_reqs", [])]
            return tot, (max(fb) if fb else 0), len(runs)
        tb, fbb, nb = agg(bf)
        ta, fab, na = agg(af)
        saved = 1 - ta / tb if tb else 0
        ok("weaknet_bytes_saved",
           nb >= 3 and na >= 3 and saved >= 0.40 and 0 < fab <= FONT_LIMIT and fbb > 5 * fab,
           "before %.0f B（字体 %d）/ after %.0f B（字体 %d）· 省 %.1f%% · runs %d/%d" % (
               tb, fbb, ta, fab, saved * 100, nb, na))
    except Exception as err:  # noqa: BLE001
        ok("weaknet_bytes_saved", False, "读 weaknet 证据失败: %s: %s" % (type(err).__name__, err))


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


def check_browser(url):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        br = p.chromium.launch()
        ctx = br.new_context(viewport={"width": 375, "height": 667}, device_scale_factor=1,
                             service_workers="block")
        page = ctx.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.add_init_script(INIT_JS)
        client = ctx.new_cdp_session(page)
        client.send("Network.enable")
        client.send("Network.setCacheDisabled", {"cacheDisabled": True})
        reqs = {}
        client.on("Network.requestWillBeSent", lambda e: reqs.setdefault(
            e["requestId"], {"url": e["request"]["url"], "type": e.get("type", "?")}))
        client.on("Network.loadingFinished", lambda e: reqs.get(e["requestId"], {}).update(
            {"bytes": e.get("encodedDataLength", 0)}))
        page.goto(url, wait_until="load", timeout=90000)
        page.wait_for_function("window.__mb && window.__mb.t_action !== null", timeout=60000)
        page.evaluate("document.fonts && document.fonts.ready ? document.fonts.ready : null")
        page.wait_for_load_state("networkidle", timeout=30000)
        page.wait_for_timeout(300)

        data = page.evaluate("""() => {
          const paint = performance.getEntriesByType('paint').find(p => p.name === 'first-contentful-paint');
          const pre = [...document.querySelectorAll('link[rel="preload"][as="font"]')].map(l => ({
            href: l.getAttribute('href') || '', type: l.getAttribute('type') || '',
            crossorigin: l.hasAttribute('crossorigin')}));
          let fontCheck = null;
          try { fontCheck = document.fonts.check('12px "Laoyou Pixel"', '老友粉店'); } catch (e) {}
          const loaded = [];
          try { document.fonts.forEach(f => loaded.push({family: f.family, status: f.status})); } catch (e) {}
          return {fcp: paint ? paint.startTime : null, t_action: window.__mb.t_action, el: window.__mb.el,
                  preloads: pre, fontCheck, loaded};
        }""")

        v, why = _T.check_tree(page)
        ok("z_tree_assert", v, why)
        ok("no_pageerror", not errs, "pageerror %d 条%s" % (len(errs), ("：" + errs[0][:120]) if errs else ""))

        font_bytes = 0
        font_urls = []
        for r in reqs.values():
            if "woff2" in r["url"] or r.get("type") == "Font":
                font_bytes += r.get("bytes", 0)
                font_urls.append(r["url"].split("/")[-1])
        ok("font_gz_bytes", 0 < font_bytes <= FONT_LIMIT,
           "字体传输 %d B（≤%d） · %s" % (font_bytes, FONT_LIMIT, ",".join(font_urls[:3])))

        pre = data.get("preloads") or []
        has_pre = any("fusion-pixel-12px-proportional-sc.woff2" in (x.get("href") or "")
                      and ".full." not in (x.get("href") or "") for x in pre)
        ok("preload_font_present", has_pre and bool(data.get("fontCheck")),
           "preload=%s · fonts.check=%s · loaded=%s" % (
               pre[:1], data.get("fontCheck"),
               [x["status"] for x in data.get("loaded", [])][:3]))

        ta = data.get("t_action")
        ok("first_actionable_ms", ta is not None and ta <= 5000,
           "t_action=%s ms · 元素=%r · FCP=%s ms（dev 本地不挂弱网）" % (
               ("%.0f" % ta) if ta is not None else None, data.get("el"),
               ("%.0f" % data["fcp"]) if data.get("fcp") else None))
        br.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4248/")
    ap.add_argument("--skip-browser", action="store_true")
    args = ap.parse_args()
    os.makedirs(EVID, exist_ok=True)
    probe_watchdog.arm("mb48b")

    check_sources()
    check_evidence_static()

    if not args.skip_browser:
        miss = needs_dev_server(args.url)
        if miss:
            print("needs_dev_server：这个探针要 dev（vite --port 4248），当前 %s" % miss, flush=True)
            return 2
        check_browser(args.url)

    io.open(os.path.join(EVID, "mb48b-probe.json"), "w", encoding="utf-8").write(
        json.dumps({"checks": checks, "detail": detail}, ensure_ascii=False, indent=1))
    bad = [k for k, v in checks.items() if not v]
    print("\n%d 项 %d 过 %d 红" % (len(checks), len(checks) - len(bad), len(bad)), flush=True)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
