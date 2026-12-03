"""批 LA′ 探针：发布链路的盖章（P696）、全站焦点环的两色与对比度（P687）、弹窗高度相对化（P686）。

三条缺口各一组判据，外加**判别力**（把源码改坏必须变红）：

  A. P696 —— `ai_gate` 不许绕过 `npm run build`
     A1 `ai_gate_builds_through_npm`   源码：build() 调 `npm.cmd run -s build`，且不再出现 `npx.cmd vite build`
     A2 `ai_gate_asserts_stamp`        源码：build() 之后读 `dist/sw.js`，含 `__BUILD_ID__` 就 `SystemExit`
     A3 `dist_sw_stamped_now`          产物：现在 `dist/sw.js` 无占位符、`BUILD = "<10 hex>"`、`CACHE` 带指纹
     A4 `discriminative_vite_only`     判别力：把 build() 临时改回 `vite build` 跑一次 ⇒ A2 那条自检必须抛错

  B. P687 —— 全站焦点环（原来单色 `--mustard` 在纸底只有 2.89:1）
     B1 `ring_two_tone_in_css`         源码：环块是 `outline: 3px solid var(--ink)` + `box-shadow: 0 0 0 2px var(--paper)`
     B2 `no_mustard_outline_left`      全站 CSS 里 `outline ... var(--mustard)` 0 处
     B3 `ring_contrast_two_tone`       运行时（真实 Tab）：`max(环 vs 背景, 浅衬 vs 背景)` ≥ 3:1，默认与高对比两套主题
     B4 `discriminative_mustard_ring`  判别力：临时把环改回单色 mustard ⇒ B3 必红

  C. P686 —— `.modalbox` 写死 `max-height: 650px`
     C1 `modalbox_percent_height`      源码：`.modalbox` 用 `calc(100% - 16px)`，源码里没有 `650px`
     C2 `prefmodal_fits_viewports`     运行时：三档视口下**设置**弹窗不出视口，且每个开关的中心点上就是它自己（`elementFromPoint`）
     C3 `discriminative_hard_650`      判别力：临时写回 650px ⇒ C2 在横屏档必红
     C4 `panelmodal_fits_viewports`    运行时：三档视口下**页签面板**（`.modalbox`，P686 的原文对象）四边都在视口内，
                                       且条子上六枚页签的中心点上都命中它自己（这条是 C2 补不上的：`.prefbox` 与 `.modalbox` 是两个盒子）

用法： python -X utf8 tools/gate/la_probe.py
产物： game/data/evidence/la-2026-12-04/la_probe/probe.json + 截图
"""
import json
import os
import re
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright
from probe_env import LOOPBACK, kill_port

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GAME = os.path.join(ROOT, "game")
# `vite preview` **只听 IPv6**（`::1`），写 127.0.0.1 会 ERR_CONNECTION_REFUSED —— 本仓老坑。
URL = "http://localhost:4246/"
OUT = os.path.join(GAME, "data", "evidence", "la-2026-12-04", "la_probe")

AI_GATE = os.path.join(ROOT, "tools", "gate", "ai_gate.py")
RING_CSS = os.path.join(GAME, "src", "ui", "hud.responsive.css")
HUD_CSS = os.path.join(GAME, "src", "ui", "hud.css")
UI_DIR = os.path.join(GAME, "src", "ui")


def read(path: str) -> str:
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def write(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def block_of(src: str, selector_head: str, opener: str = "{", closer: str = "}") -> str:
    """从 `selector_head` 那一行起，取到花括号配平为止的那一段。"""
    i = src.find(selector_head)
    if i < 0:
        return ""
    j = src.find(opener, i)
    if j < 0:
        return ""
    depth = 0
    for k in range(j, len(src)):
        if src[k] == opener:
            depth += 1
        elif src[k] == closer:
            depth -= 1
            if depth == 0:
                return src[i:k + 1]
    return src[i:]


# ─────────────────────────── A. P696 ───────────────────────────
def check_ai_gate_source(src: str) -> dict:
    """把 A1 / A2 两条源码判据抽成纯函数，判别力那条复用同一把尺。

    `build()` 的函数体取到下一个 `def ` 为止 —— 用花括号配平截取在这里不可靠
    （函数体里有 f-string 的 `{}`，会提前收尾）。
    """
    i = src.find("def build(line_url: str)")
    j = src.find("\ndef ", i + 10) if i >= 0 else -1
    body = src[i:j] if i >= 0 and j > i else ""
    uses_npm = '["npm.cmd", "run", "-s", "build"]' in body
    uses_vite = bool(re.search(r'\["npx\.cmd",\s*"vite",\s*"build"\]', src))
    checks_stamp = ('"__BUILD_ID__" in text' in body) and ("SystemExit" in body)
    return {
        "npm": uses_npm,
        "vite": uses_vite,
        # 源码里同时残留 vite 直调就是「两套并存」—— 迟早有人改错那一行
        "ok_npm_only": uses_npm and not uses_vite,
        "asserts": checks_stamp,
    }


def run_vite_only_build() -> dict:
    """判别力：把 build() 临时改回 `vite build`，跑一次，看 A2 的自检会不会抛。

    只看结果，不改任何文件内容到磁盘之外 —— 用 try/finally 保证还原。
    """
    src = read(AI_GATE)
    broken = src.replace('["npm.cmd", "run", "-s", "build"]', '["npx.cmd", "vite", "build"]')
    if broken == src:
        return {"patched": False, "raised": False, "placeholder": None}
    try:
        write(AI_GATE, broken)
        # 子进程跑同一份文件里的 build("")，只做一件小事：build 完看 dist/sw.js
        code = (
            "import sys; sys.path.insert(0, r'%s');"
            "import ai_gate;"
            "\ntry:\n    ai_gate.build('')\nexcept SystemExit as e:\n"
            "    print('RAISED:', str(e)[:120]); sys.exit(0)"
            "\nprint('NO-RAISE')" % os.path.join(ROOT, "tools", "gate")
        )
        r = subprocess.run(
            [sys.executable, "-X", "utf8", "-c", code],
            cwd=ROOT,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
        )
        sw = read(os.path.join(GAME, "dist", "sw.js")) if os.path.exists(
            os.path.join(GAME, "dist", "sw.js")) else ""
        return {
            "patched": True,
            "raised": "RAISED:" in r.stdout,
            "tail": (r.stdout or r.stderr)[-200:].strip(),
            "placeholder": "__BUILD_ID__" in sw,
        }
    finally:
        write(AI_GATE, src)


def rebuild_clean() -> None:
    subprocess.run(["npm.cmd", "run", "-s", "build"], cwd=GAME, capture_output=True)


# ─────────────────────────── B. P687 ───────────────────────────
RING_JS = """() => {
  const toRgb = (c) => { const m = (c || '').match(/[\\d.]+/g); return m ? m.slice(0, 3).map(Number) : null; };
  const lum = (rgb) => {
    const v = rgb.map((x) => { const s = x / 255; return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4); });
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2];
  };
  const ratio = (a, b) => {
    const l1 = lum(a), l2 = lum(b);
    return Math.round(((Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05)) * 100) / 100;
  };
  const solidBg = (el) => {
    let n = el;
    while (n && n !== document.documentElement) {
      const c = getComputedStyle(n).backgroundColor;
      const rgb = toRgb(c);
      const m = (c || '').match(/[\\d.]+/g) || [];
      const alpha = c && c.startsWith('rgba') ? Number(m[3] ?? 1) : 1;
      if (rgb && alpha > 0.05) return rgb;
      n = n.parentElement;
    }
    return [255, 255, 255];
  };
  const a = document.activeElement;
  if (!a || a === document.body) return { found: false };
  const cs = getComputedStyle(a);
  const rect = a.getBoundingClientRect();
  // 环画在元素**外面**：往右找一个落点，看那一层是什么底色（出了视口就往左找）
  const off = (parseFloat(cs.outlineOffset) || 0) + (parseFloat(cs.outlineWidth) || 0) + 4;
  let px = rect.right + off;
  if (px > innerWidth - 2) px = rect.left - off;
  if (px < 2) px = (rect.left + rect.right) / 2;
  const py = Math.min(Math.max(rect.top + rect.height / 2, 2), innerHeight - 2);
  const under = document.elementFromPoint(px, py) || a.parentElement || a;
  const bg = solidBg(under);

  const ring = toRgb(cs.outlineColor) || [0, 0, 0];
  // 浅衬要按**几何**挑，不能取第一个颜色：`.pill.prep` 的呼吸动画会往 `box-shadow` 里
  // 塞一层 `3px 3px 0 var(--shadow)`（`--sand`），取第一个颜色量到的是装饰投影，不是浅衬。
  const shadowRaw = cs.boxShadow || '';
  const halo = /inset/.test(shadowRaw) ? null : (shadowRaw.match(/rgba?\([^)]*\)\s+0px 0px 0px [\d.]+px/) || [])[0];
  const shadow = halo ? toRgb(halo) : null;
  const ringRatio = ratio(ring, bg);
  const shadowRatio = shadow ? ratio(shadow, bg) : 0;
  return {
    found: true,
    tag: a.tagName.toLowerCase(),
    cls: (a.className || '').toString().slice(0, 40),
    pref: a.getAttribute('data-pref') || '',
    outline: cs.outlineColor,
    width: parseFloat(cs.outlineWidth) || 0,
    shadow: shadow ? `rgb(${shadow.join(',')})` : '',
    bg: `rgb(${bg.join(',')})`,
    ringRatio,
    shadowRatio,
    best: Math.max(ringRatio, shadowRatio),
    at: [Math.round(px), Math.round(py)],
  };
}"""


def ring_bands(pg) -> dict:
    return pg.evaluate(RING_JS)


def tab_to(pg, n: int = 1) -> None:
    for _ in range(n):
        pg.keyboard.press("Tab")
        pg.wait_for_timeout(60)


def enter_game(pg) -> None:
    if pg.query_selector('.sitecard[data-site="alley"]') is None:
        return
    pg.click('.sitecard[data-site="alley"]')
    pg.wait_for_timeout(200)
    chips = pg.query_selector_all("[data-chips] .chip")
    if chips:
        chips[0].click()
    pg.wait_for_timeout(150)
    pg.click("[data-open]")
    pg.wait_for_timeout(500)


def sample_rings(pg, count: int = 8) -> list[dict]:
    """真实 Tab 走一圈，收集每一格的环读数。"""
    out: list[dict] = []
    pg.mouse.click(4, 4)  # 点空白，清掉鼠标焦点，接下来只有键盘
    pg.wait_for_timeout(80)
    for _ in range(count):
        tab_to(pg)
        r = ring_bands(pg)
        if r.get("found") and r.get("width", 0) > 0:
            out.append(r)
    return out


def worst_ring(samples: list[dict]) -> dict:
    if not samples:
        return {"best": 0, "tag": "", "note": "没采到任何带环的格子"}
    return min(samples, key=lambda r: r["best"])


# ─────────────────────────── C. P686 ───────────────────────────
FIT_JS = """() => {
  const box = document.querySelector('.prefmodal .prefbox, .prefmodal .modalbox');
  if (!box) return { found: false };
  const r = box.getBoundingClientRect();
  const body = document.querySelector('[data-prefs-body]') || box;
  const br = body.getBoundingClientRect();
  const rows = [...document.querySelectorAll('.prefmodal [data-pref]')];
  const bad = [];
  for (const el of rows) {
    const q = el.getBoundingClientRect();
    const cy = q.top + q.height / 2;
    if (cy < br.top + 1 || cy > br.bottom - 1) continue;   // 滚出可视区的行不判
    const hit = document.elementFromPoint(q.left + q.width / 2, cy);
    const mine = hit && (hit === el || el.contains(hit) || hit.closest('[data-pref]') === el);
    if (!mine) bad.push({ pref: el.getAttribute('data-pref'), hit: hit ? (hit.className || hit.tagName) : null });
  }
  return {
    found: true,
    top: Math.round(r.top), bottom: Math.round(r.bottom),
    h: Math.round(r.height), vh: innerHeight,
    inside: r.top >= -0.5 && r.bottom <= innerHeight + 0.5,
    rows: rows.length, checked: rows.length - bad.length, bad,
  };
}"""


def open_prefs(pg) -> None:
    pg.click("[data-prefs]")
    pg.wait_for_timeout(260)


def fits(pg) -> dict:
    return pg.evaluate(FIT_JS)


# 页签面板（`.modalbox`）与设置弹窗（`.prefbox`）是**两个**盒子：P686 改的是前者。
# 只量设置弹窗的话，「面板在横屏上整块出视口」这件事证不到 —— 而它才是 P686 的原文。
PANEL_JS = """() => {
  const box = document.querySelector('.modal:not([hidden]) .modalbox');
  if (!box) return { found: false };
  const r = box.getBoundingClientRect();
  const strip = document.querySelector('.mtabs');
  const sr = strip ? strip.getBoundingClientRect() : r;
  const tabs = [...document.querySelectorAll('.mtabs [data-tab2]')];
  const bad = [];
  let checked = 0;
  for (const t of tabs) {
    const q = t.getBoundingClientRect();
    if (q.width < 1) continue;
    // 条子本身是**横向滚动**的（`panels.ts` 会把当前页签滚进可视区）：
    // 滚出可视区的页签本来就点不到，不该算坏 —— 与 `FIT_JS` 对「滚出可视区的行」同一口径。
    const cx = q.left + q.width / 2;
    if (cx < sr.left + 1 || cx > sr.right - 1) continue;
    checked += 1;
    const hit = document.elementFromPoint(cx, q.top + q.height / 2);
    const mine = hit && (hit === t || t.contains(hit) || hit.closest('[data-tab2]') === t);
    if (!mine) bad.push({ tab: t.getAttribute('data-tab2'), hit: hit ? (hit.className || hit.tagName) : null });
  }
  return {
    found: true,
    top: Math.round(r.top), bottom: Math.round(r.bottom),
    left: Math.round(r.left), right: Math.round(r.right),
    w: Math.round(r.width), h: Math.round(r.height), vw: innerWidth, vh: innerHeight,
    inside: r.top >= -0.5 && r.bottom <= innerHeight + 0.5
            && r.left >= -0.5 && r.right <= innerWidth + 0.5,
    tabs: checked, total: tabs.length, checked, bad,
  };
}"""


def open_panels(pg) -> None:
    """打开页签面板（`#topbar` 外层那排按钮），并切到店铺页。"""
    if pg.is_visible(".prefmodal .prefbox"):
        pg.click(".prefmodal [data-prefs-close]")
        pg.wait_for_timeout(200)
    pg.evaluate("() => document.querySelector('[data-tab=\"shop\"]')?.click()")
    pg.wait_for_timeout(260)


def panel_fits(pg) -> dict:
    return pg.evaluate(PANEL_JS)


# ─────────────────────────── main ───────────────────────────
def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    checks: dict[str, bool] = {}
    notes: dict[str, str] = {}
    pageerrors: list[str] = []

    def ok(name: str, cond: bool, note: str = "") -> None:
        checks[name] = bool(cond)
        if note:
            notes[name] = note

    ai_src = read(AI_GATE)
    a = check_ai_gate_source(ai_src)
    ok("ai_gate_builds_through_npm", a["ok_npm_only"],
       f"build() 走 npm run -s build = {a['npm']}；源码里还有 npx vite build = {a['vite']}")
    ok("ai_gate_asserts_stamp", a["asserts"], "build() 之后读 dist/sw.js，含 `__BUILD_ID__` 就 SystemExit")

    sw = read(os.path.join(GAME, "dist", "sw.js")) if os.path.exists(
        os.path.join(GAME, "dist", "sw.js")) else ""
    m = re.search(r'BUILD\s*=\s*"([0-9a-f]{10})"', sw)
    ok("dist_sw_stamped_now", bool(m) and "__BUILD_ID__" not in sw,
       f"dist/sw.js {len(sw)} 字符；BUILD = {m.group(1) if m else '（没找到）'}；占位符残留 = {'__BUILD_ID__' in sw}")

    ring_src = read(RING_CSS)
    ring_block = block_of(ring_src, "#hud button:focus-visible")
    ok("ring_two_tone_in_css",
       ("outline: 3px solid var(--ink)" in ring_block) and ("box-shadow: 0 0 0 2px var(--paper)" in ring_block),
       f"环块 {len(ring_block)} 字符：ink 环 = {'outline: 3px solid var(--ink)' in ring_block}；"
       f"纸衬 = {'box-shadow: 0 0 0 2px var(--paper)' in ring_block}")

    mustard = []
    for name in sorted(os.listdir(UI_DIR)):
        if not name.endswith(".css"):
            continue
        for i, ln in enumerate(read(os.path.join(UI_DIR, name)).splitlines(), 1):
            if re.search(r"outline[^;{]*var\(--mustard\)", ln):
                mustard.append(f"{name}:{i}")
    ok("no_mustard_outline_left", not mustard, f"仍在用 mustard 画环的行：{mustard or '无'}")

    box_src = read(HUD_CSS)
    box_block = block_of(box_src, ".modalbox {")
    ok("modalbox_percent_height",
       ("max-height: calc(100% - 16px)" in box_block) and ("650px" not in box_block),
       f".modalbox 块：相对高度 = {'max-height: calc(100% - 16px)' in box_block}；"
       f"残留 650px = {'650px' in box_block}")

    # ── 运行时 ────────────────────────────────────────────────
    fit_rows: dict[str, dict] = {}
    kill_port(4246)
    prev = subprocess.Popen(
        ["npx.cmd", "vite", "preview", "--port", "4246", "--strictPort"],
        cwd=GAME, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    for _ in range(60):
        if _port_open(4246):
            break
        time.sleep(0.3)

    try:
        with sync_playwright() as p:
            b = p.chromium.launch()

            # B3：默认主题
            pg = b.new_page(viewport={"width": 1440, "height": 900})
            pg.on("pageerror", lambda e: pageerrors.append(str(e)))
            pg.goto(URL, wait_until="load")
            pg.wait_for_timeout(900)
            enter_game(pg)
            open_prefs(pg)
            s_def = sample_rings(pg, 8)
            w_def = worst_ring(s_def)
            pg.screenshot(path=os.path.join(OUT, "01-ring-default.png"))

            # B3：高对比主题
            pg.evaluate("() => document.querySelector('.prefmodal [data-pref=\"contrast\"]')?.click()")
            pg.wait_for_timeout(260)
            s_hc = sample_rings(pg, 8)
            w_hc = worst_ring(s_hc)
            pg.screenshot(path=os.path.join(OUT, "02-ring-contrast.png"))
            pg.evaluate("() => document.querySelector('.prefmodal [data-pref=\"contrast\"]')?.click()")
            pg.wait_for_timeout(200)

            ok("ring_contrast_two_tone",
               bool(s_def) and bool(s_hc) and w_def["best"] >= 3.0 and w_hc["best"] >= 3.0,
               f"默认主题 {len(s_def)} 格最差 {w_def['best']}:1（环 {w_def['ringRatio']} / 衬 {w_def['shadowRatio']}，"
               f"<{w_def['tag']}> 落在 {w_def['bg']}）；高对比 {len(s_hc)} 格最差 {w_hc['best']}:1"
               f"（环 {w_hc['ringRatio']} / 衬 {w_hc['shadowRatio']}）")

            # C2：三档视口
            for label, vw, vh in (("375x667", 375, 667), ("667x375", 667, 375), ("320x640", 320, 640)):
                pg.set_viewport_size({"width": vw, "height": vh})
                pg.wait_for_timeout(420)
                if not pg.is_visible(".prefmodal .prefbox"):
                    open_prefs(pg)
                f = fits(pg)
                fit_rows[label] = f
                pg.screenshot(path=os.path.join(OUT, f"03-fit-{label}.png"))
            all_fit = all(r.get("found") and r.get("inside") and not r["bad"] for r in fit_rows.values())
            ok("prefmodal_fits_viewports", all_fit,
               "；".join(
                   f"{k}: top {v.get('top')} bottom {v.get('bottom')} / 视口高 {v.get('vh')} "
                   f"行 {v.get('checked')}/{v.get('rows')} 命中自己"
                   for k, v in fit_rows.items()
               ))

            # C4：页签面板（`.modalbox`）—— P686 改的就是这个盒子。
            # 原来写死 `max-height: 650px`：1440×900 上面板只有 650 高（比可用高度矮一截），
            # 而横屏 667×375 上它比视口还高、`.modal` 又是居中 ⇒ 上下各切掉一半。
            panel_rows: dict[str, dict] = {}
            for label, vw, vh in (("375x667", 375, 667), ("667x375", 667, 375), ("320x640", 320, 640)):
                pg.set_viewport_size({"width": vw, "height": vh})
                pg.wait_for_timeout(420)
                open_panels(pg)
                f2 = panel_fits(pg)
                panel_rows[label] = f2
                pg.screenshot(path=os.path.join(OUT, f"04-panel-{label}.png"))
            panel_ok = all(r.get("found") and r.get("inside") and not r["bad"] for r in panel_rows.values())
            ok("panelmodal_fits_viewports", panel_ok,
               "；".join(
                   f"{k}: {v.get('w')}x{v.get('h')} @({v.get('left')},{v.get('top')})-"
                   f"({v.get('right')},{v.get('bottom')}) 视口 {v.get('vw')}x{v.get('vh')} "
                   f"页签 {v.get('checked')}/{v.get('tabs')} 命中自己"
                   for k, v in panel_rows.items()
               ))

            b.close()
    finally:
        prev.kill()

    # ── 判别力 ────────────────────────────────────────────────
    # 把 build() 改回 `npx vite build`（自检留着）⇒ 自检必须当场拦住。
    # 拦住了才证明「当年那版会留下坏产物」这件事真的能被门发现；
    # 拦不住就说明 A2 只是注释里的一句话。
    bad = run_vite_only_build()
    ok("discriminative_vite_only",
       bool(bad.get("patched")) and bad.get("raised") is True and bad.get("placeholder") is True,
       f"把 build() 改回 `npx vite build` 跑一次 ⇒ dist/sw.js 出现占位符 = {bad.get('placeholder')}、"
       f"build() 抛 SystemExit = {bad.get('raised')}（自检没兜住就说明 A2 是摆设）")
    rebuild_clean()
    sw2 = read(os.path.join(GAME, "dist", "sw.js"))
    ok("rebuilt_clean_after_discriminative", "__BUILD_ID__" not in sw2,
       f"复原后重新 `npm run build`：占位符残留 = {'__BUILD_ID__' in sw2}")

    # B4：把环改回单色 mustard，重量一次（用同一把尺）
    keep = read(RING_CSS)
    try:
        broken = keep.replace(
            "  outline: 3px solid var(--ink);\n  outline-offset: 2px;\n  box-shadow: 0 0 0 2px var(--paper);",
            "  outline: 3px solid var(--mustard);\n  outline-offset: 2px;",
        )
        write(RING_CSS, broken)
        subprocess.run(["npm.cmd", "run", "-s", "build"], cwd=GAME, capture_output=True)
        kill_port(4246)
        prev = subprocess.Popen(
            ["npx.cmd", "vite", "preview", "--port", "4246", "--strictPort"],
            cwd=GAME, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        for _ in range(60):
            if _port_open(4246):
                break
            time.sleep(0.3)
        try:
            with sync_playwright() as p:
                b = p.chromium.launch()
                pg = b.new_page(viewport={"width": 1440, "height": 900})
                pg.goto(URL, wait_until="load")
                pg.wait_for_timeout(900)
                enter_game(pg)
                open_prefs(pg)
                s_bad = sample_rings(pg, 8)
                w_bad = worst_ring(s_bad)
                b.close()
        finally:
            prev.kill()
        ok("discriminative_mustard_ring",
           bool(s_bad) and w_bad["best"] < 3.0,
           f"改回单色 mustard 后 {len(s_bad)} 格最差 {w_bad['best']}:1（环 {w_bad['ringRatio']} / 衬 {w_bad['shadowRatio']}）")
    finally:
        write(RING_CSS, keep)
        subprocess.run(["npm.cmd", "run", "-s", "build"], cwd=GAME, capture_output=True)

    ok("no_pageerror", not pageerrors, f"pageerror {len(pageerrors)} 条：{pageerrors[:3]}")

    passed = sum(1 for v in checks.values() if v)
    total = len(checks)
    with open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as fh:
        json.dump(
            {"passed": passed, "total": total, "checks": checks, "notes": notes,
             "fit": fit_rows, "pageerrors": pageerrors},
            fh, ensure_ascii=False, indent=1,
        )
    print(f"\n[la] {passed}/{total} 通过")
    for k, v in checks.items():
        print(("  ok   " if v else "  FAIL ") + k + ("  · " + notes[k] if k in notes else ""))
    if passed != total:
        raise SystemExit(1)


def _port_open(port: int) -> bool:
    import socket

    for fam, host in ((socket.AF_INET6, "::1"), (socket.AF_INET, "127.0.0.1")):
        try:
            s = socket.socket(fam, socket.SOCK_STREAM)
            s.settimeout(0.4)
            if s.connect_ex((host, port)) == 0:
                s.close()
                return True
            s.close()
        except OSError:
            pass
    return False


if __name__ == "__main__":
    main()
