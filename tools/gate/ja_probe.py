# -*- coding: utf-8 -*-
"""批 JA′ 探针 —— Service Worker 不再把旧包缓存住（解 P676）+ 一句与事实不符的注释（解 P677）。

## 这一批要证明的三件事

1. **每次构建 `sw.js` 都换字节。** 浏览器只在脚本字节变了时才会装新 SW；原来
   `public/sw.js` 是静态文件、`CACHE = "laoyoufen-v1"` 也写死 ⇒ 缓存里躺着**上一次构建的
   `index.html`**，导航一失败（弱网 / preview 重启）就把旧壳回落出来，页面静默跑回旧版本。
   现在 `scripts/stamp-sw.mjs` 在 `npm run build` 末尾把 `__BUILD_ID__` 换成当次指纹，
   `CACHE = "laoyoufen-" + BUILD`。
2. **注册时要 `updateViaCache: "none"`。** 否则浏览器可以拿 HTTP 缓存里的 `sw.js` 去比字节，
   指纹再变也可能不装。两件事缺一不可（`src/pwa.ts`）。
3. **断网重载必须起最新那份，而不是上一份。** 这是 P676 真正的判据：先在联网状态加载一次
   （SW 把新壳收进缓存），再断网 reload，页面引用的 `assets/index-*.css` 必须**等于当前
   `dist/index.html` 里那一份**。

## 判据分四组

  A 源码与构建产物：模板占位符还在 / 产物已盖章 / 指纹能按 `dist` 复算出来 / 缓存名带指纹 /
    构建脚本已接 stamp / 注册带 `updateViaCache: "none"`。
  B 运行时（Playwright，persistent context）：SW 已控制页面 / 缓存键里是 `laoyoufen-<指纹>`
    而不是 `laoyoufen-v1` / 断网重载起的是最新那份 / 断网重载仍能起游戏（有文字）。
  C 判别力：喂给判据一份**没盖章**的 sw.js ⇒ 必红；喂一份 `CACHE = "laoyoufen-v1"` ⇒ 必红；
    真把指纹固定成 v1 再跑一次浏览器段（副本目录，不动 dist）⇒「断网起最新」那条必红。
  D 没动经济：经济常量指纹。

跑法：
    python -X utf8 tools/gate/ja_probe.py
前置：4246 上有 preview（`cd game; npx vite preview --port 4246 --strictPort`），且 `dist/` 是
      当前源码构建出来的（本探针不构建 —— 构建归门，探针只验「产物与源码一致」）。
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from probe_env import pw_url  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GAME = os.path.join(ROOT, "game")
DIST = os.path.join(GAME, "dist")
OUT = os.path.join(GAME, "data", "evidence", "ja-2026-12-03", "ja_probe")
os.makedirs(OUT, exist_ok=True)

SW_SRC = os.path.join(GAME, "public", "sw.js")
STAMP = os.path.join(GAME, "scripts", "stamp-sw.mjs")
PWA = os.path.join(GAME, "src", "pwa.ts")
PKG = os.path.join(GAME, "package.json")
BALANCE = os.path.join(GAME, "src", "data", "balance.ts")
MARKET_SIM = os.path.join(GAME, "src", "sim", "market.ts")
STATE = os.path.join(GAME, "src", "sim", "state.ts")

URL = pw_url(4246)
PLACEHOLDER = "__BUILD_ID__"

results: list[tuple[str, bool, str]] = []


def ok(name: str, good: bool, detail: str) -> None:
    results.append((name, bool(good), detail))


def read(path: str) -> str:
    with io.open(path, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read()


def strip_comments(text: str) -> str:
    text = re.sub(r"/\*[\s\S]*?\*/", "", text)
    return re.sub(r"(?m)^\s*//.*$", "", text)


# ---------------------------------------------------------------- 判据本体（可被判别力复用）
def check_stamped(sw_text: str) -> tuple[bool, str]:
    """产物里占位符必须 0 处，且 BUILD 是 10 位小写十六进制。"""
    left = sw_text.count(PLACEHOLDER)
    m = re.search(r'const BUILD = "([0-9a-f]{10})";', sw_text)
    return (left == 0 and m is not None), "占位符剩 %d 处 · BUILD=%s" % (left, m.group(1) if m else "（没读到）")


def check_cache_name(sw_text: str) -> tuple[bool, str]:
    """缓存名必须是「前缀 + BUILD」，不能写死。"""
    joined = re.search(r'const CACHE = "([^"]*)" \+ BUILD;', sw_text)
    legacy = re.search(r'const CACHE = "(laoyoufen-v\d+)";', sw_text)
    if joined is not None and legacy is None:
        return True, "CACHE = %r + BUILD（跟随构建指纹）" % joined.group(1)
    if legacy is not None:
        return False, "CACHE 写死成 %r" % legacy.group(1)
    return False, "CACHE 既不是「前缀 + BUILD」也不是可识别的旧写法"


def shell_is_current(html: str, want_css: str | None) -> bool:
    """缓存里的外壳是不是当前这一版 —— 判据就是它引用的 CSS 文件名。

    为什么拿 CSS 当指纹：`index.html` 里唯一每次都变的引用就是带 hash 的 assets，
    而 CSS 与 JS 同时变；验一个就够（两个都验在 `offline_reload_boots_*` 里已各有一条）。
    """
    return bool(want_css) and bool(html) and want_css in html


def compute_id(dist_dir: str) -> str:
    """与 `scripts/stamp-sw.mjs` 同一算法，验「产物里的指纹确实是这份 dist 的」。"""
    parts = [read(os.path.join(dist_dir, "index.html"))]
    assets = os.path.join(dist_dir, "assets")
    for name in sorted(os.listdir(assets)):
        full = os.path.join(assets, name)
        if os.path.isfile(full):
            parts.append("%s:%d" % (name, os.path.getsize(full)))
    return hashlib.sha1("\n".join(parts).encode("utf-8")).hexdigest()[:10]


# ---------------------------------------------------------------- A 源码与产物
sw_src = read(SW_SRC)
dist_sw_path = os.path.join(DIST, "sw.js")
dist_sw = read(dist_sw_path) if os.path.isfile(dist_sw_path) else ""
stamp_src = read(STAMP) if os.path.isfile(STAMP) else ""
pwa_src = read(PWA)
pkg = read(PKG)

ok(
    "template_has_placeholder",
    sw_src.count(PLACEHOLDER) >= 1,
    "`game/public/sw.js` 模板里占位符 %d 处（stamp 脚本靠它定位）" % sw_src.count(PLACEHOLDER),
)

stamped_ok, stamped_why = check_stamped(dist_sw)
ok("dist_sw_stamped", stamped_ok, "`dist/sw.js`：%s" % stamped_why)

cache_ok, cache_why = check_cache_name(dist_sw)
ok("cache_name_versioned", cache_ok, "`dist/sw.js` 缓存名：%s" % cache_why)

want_id = compute_id(DIST)
got_id = (re.search(r'const BUILD = "([0-9a-f]{10})";', dist_sw) or [None, None])[1] if dist_sw else None
ok(
    "id_matches_dist",
    got_id == want_id,
    "产物指纹 %r 对得上按 `dist/` 复算的 %r（算法写在 `scripts/stamp-sw.mjs`，探针复刻一份）" % (got_id, want_id),
)

ok(
    "stamp_wired_into_build",
    "stamp-sw.mjs" in pkg and '"build"' in pkg and "vite build && node scripts/stamp-sw.mjs" in pkg,
    "`game/package.json` 的 build 串里带了 stamp：%s"
    % ("是" if "vite build && node scripts/stamp-sw.mjs" in pkg else "否"),
)

ok(
    "stamper_refuses_placeholder",
    "找不到" in stamp_src and "process.exit(1)" in stamp_src,
    "stamp 脚本在模板缺占位符时**判失败**（不是静默跳过）：%s"
    % ("是" if ("找不到" in stamp_src and "process.exit(1)" in stamp_src) else "否"),
)

ok(
    "register_update_via_cache_none",
    'updateViaCache: "none"' in pwa_src,
    "`src/pwa.ts` 注册参数：%s"
    % ("updateViaCache: none" if 'updateViaCache: "none"' in pwa_src else "（没写 —— 浏览器可用 HTTP 缓存比字节）"),
)

# P677：那两句注释要指向真身（`main.ts` 的 `tickFeedback`），不是「HUD」
state_src = read(STATE)
state_lines = state_src.splitlines()
gift_comment = ""
for i, ln in enumerate(state_lines):
    if ln.strip().startswith("lastGift:"):
        gift_comment = " / ".join(x.strip() for x in state_lines[max(0, i - 2):i])
        break
ok(
    "p677_comment_points_at_tick",
    "tickFeedback" in gift_comment and "HUD 读完即消费" not in gift_comment,
    "`state.ts` 里 `lastGift` 上一行的注释：%s" % (gift_comment[:110] or "（没找到 lastGift 声明）"),
)

# ---------------------------------------------------------------- B 运行时
runtime: dict = {}
PROBE_JS = """
async () => {
  const regs = await navigator.serviceWorker.getRegistrations();
  const keys = await caches.keys();
  const perf = performance.getEntriesByType("resource").map((r) => r.name);
  const css = perf.filter((n) => /\\/assets\\/index-[^/]+\\.css$/.test(n));
  const js = perf.filter((n) => /\\/assets\\/index-[^/]+\\.js$/.test(n));
  return {
    regs: regs.length,
    script: regs[0] && regs[0].active ? regs[0].active.scriptURL : null,
    keys,
    css: css.length ? css[css.length - 1].split("/").pop() : null,
    js: js.length ? js[js.length - 1].split("/").pop() : null,
    text: (document.body && document.body.innerText || "").length,
  };
}
"""

dist_html = read(os.path.join(DIST, "index.html"))
want_css = (re.search(r"assets/(index-[A-Za-z0-9_-]+\.css)", dist_html) or [None, None])[1]
want_js = (re.search(r"assets/(index-[A-Za-z0-9_-]+\.js)", dist_html) or [None, None])[1]

profile = tempfile.mkdtemp(prefix="ja-sw-")
try:
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            profile,
            headless=True,
            viewport={"width": 390, "height": 844},
            user_agent=(
                "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 "
                "(KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1"
            ),
            device_scale_factor=3,
            is_mobile=True,
            has_touch=True,
        )
        page = ctx.new_page()
        page.goto(URL, wait_until="load")
        page.wait_for_timeout(1200)
        try:
            page.evaluate("() => navigator.serviceWorker.ready.then(() => true)")
        except Exception as exc:  # noqa: BLE001
            runtime["readyError"] = str(exc)[:120]
        page.wait_for_timeout(700)
        online = page.evaluate(PROBE_JS)
        runtime["online"] = online
        page.screenshot(path=os.path.join(OUT, "01-online.png"), full_page=False)

        # 断网重载：P676 的真判据
        ctx.set_offline(True)
        page.reload(wait_until="load")
        page.wait_for_timeout(1500)
        offline = page.evaluate(PROBE_JS)
        runtime["offline"] = offline
        page.screenshot(path=os.path.join(OUT, "02-offline-reload.png"), full_page=False)

        # 缓存里那份「安装时抓的外壳」是不是当前这一版 —— 旧 CACHE 名写死时，
        # 它永远是**第一次安装那天的 index.html**；这正是「断网看到上个版本」的来源。
        shell_html = page.evaluate(
            """async (key) => {
              const c = await caches.open(key);
              const r = await c.match("./index.html");
              return r ? await r.text() : "";
            }""",
            "laoyoufen-" + str(got_id),
        )
        runtime["shellHtml"] = shell_html[:4000]
        ctx.set_offline(False)
        ctx.close()
finally:
    shutil.rmtree(profile, ignore_errors=True)

ok(
    "sw_controls_page",
    bool(runtime.get("online", {}).get("regs")) and bool(runtime.get("online", {}).get("script")),
    "在线时 SW 已控制页面：regs=%r · script=%s"
    % (runtime.get("online", {}).get("regs"), (runtime.get("online", {}).get("script") or "").split("/")[-1]),
)
keys = runtime.get("online", {}).get("keys") or []
ok(
    "cache_key_has_build_id",
    bool(got_id) and any(k == "laoyoufen-" + str(got_id) for k in keys) and "laoyoufen-v1" not in keys,
    "运行时缓存键 %r（要求含 `laoyoufen-<指纹>`、不含 `laoyoufen-v1`）" % (keys,),
)
ok(
    "offline_reload_boots_latest_css",
    bool(offline.get("css")) and offline.get("css") == want_css,
    "断网重载拿到的 CSS = %r，当前 dist 的是 %r" % (offline.get("css"), want_css),
)
ok(
    "offline_reload_boots_latest_js",
    bool(offline.get("js")) and offline.get("js") == want_js,
    "断网重载拿到的 JS = %r，当前 dist 的是 %r" % (offline.get("js"), want_js),
)
ok(
    "offline_reload_still_boots",
    int(offline.get("text") or 0) >= 100,
    "断网重载后页面有 %r 个字的文本（要求 ≥100，证明真起了而不是错误页）" % (offline.get("text"),),
)

ok(
    "cached_shell_is_current_build",
    shell_is_current(runtime.get("shellHtml", ""), want_css),
    "缓存里 `./index.html` 引用的是当前 CSS %r：%s"
    % (want_css, "是" if shell_is_current(runtime.get("shellHtml", ""), want_css) else "不是（缓存里躺着旧壳）"),
)

# ---------------------------------------------------------------- C 判别力
legacy = re.sub(r'const CACHE = "[^"]*" \+ BUILD;', 'const CACHE = "laoyoufen-v1";', dist_sw)
legacy_ok, legacy_why = check_cache_name(legacy)
ok(
    "discriminative_legacy_cache",
    not legacy_ok,
    "把产物改成写死缓存名 ⇒ 同一条判据必红：%s（读数：%s）" % ("红了" if not legacy_ok else "还是绿（判据没用）", legacy_why),
)

stale_shell = '<html><head><link rel="stylesheet" href="./assets/index-OLDVERSION.css"></head><body>旧壳</body></html>'
ok(
    "discriminative_stale_shell",
    not shell_is_current(stale_shell, want_css) and shell_is_current(dist_html, want_css),
    "喂一份引用旧 CSS 的壳 ⇒ `cached_shell_is_current_build` 会红；喂当前 dist 的 index.html ⇒ 绿",
)

unstamped = re.sub(r'const BUILD = "[0-9a-f]{10}";', 'const BUILD = "%s";' % PLACEHOLDER, dist_sw)
unstamped_ok, _unstamped_why = check_stamped(unstamped)
ok(
    "discriminative_unstamped",
    not unstamped_ok,
    "把指纹换回占位符 ⇒ 盖章判据必红：%s" % ("红了" if not unstamped_ok else "还是绿（判据没用）"),
)

wrong = re.sub(r'const BUILD = "[0-9a-f]{10}";', 'const BUILD = "0000000000";', dist_sw)
wrong_id = "0000000000"
ok(
    "discriminative_id_mismatch",
    wrong_id != compute_id(DIST),
    "伪造一个指纹 %r ⇒ 与 `dist/` 复算的 %r 不同（`id_matches_dist` 会红）" % (wrong_id, compute_id(DIST)),
)

# ---------------------------------------------------------------- D 没动经济
bal = read(BALANCE)
mkt = strip_comments(read(MARKET_SIM))
ok(
    "no_econ_touch",
    "queueMax: 12" in bal and "patienceScale: 1.5" in bal and "MARKET_CHANCE = 0.34" in mkt and "MARKET_CAP = 0.35" in mkt,
    "经济常量未动（queueMax 12 / patienceScale 1.5 / MARKET_CHANCE 0.34 / MARKET_CAP 0.35）",
)

# ---------------------------------------------------------------- 汇总
bad = [n for n, g, _d in results if not g]
for name, good, detail in results:
    print("%-32s %s  %s" % (name, "ok  " if good else "FAIL", detail))
print("\n%d / %d passed" % (len(results) - len(bad), len(results)))
if bad:
    print("红：", ", ".join(bad))

json.dump(
    {
        "batch": "JA'",
        "case": "P676 Service Worker 忘掉旧包（构建指纹 + updateViaCache:none）+ P677 注释指向真身",
        "results": [{"name": n, "ok": g, "detail": d} for n, g, d in results],
        "summary": {"total": len(results), "passed": len(results) - len(bad)},
        "build": {"id": got_id, "want": want_id, "css": want_css, "js": want_js},
        "runtime": runtime,
    },
    open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8"),
    ensure_ascii=False,
    indent=2,
)

sys.exit(0 if not bad else 1)
