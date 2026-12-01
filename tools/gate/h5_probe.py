# -*- coding: utf-8 -*-
"""批 BW′ 的探针：H5 手机浏览器适配（2026-12-01）。

## 这一批要回答三个问题
1. 手机上浏览器**认不认这个游戏是个「应用」**（能不能装、装上是什么样）；
2. 手机浏览器的**手势与长按**会不会和点单抢（长按弹菜单、双指捏放大、地址栏抖动）；
3. **断网 / 弱网**打开是个白屏还是能玩。

做法不是猜，是照成熟产品的公开口径抄（详见 `docs/H5手机适配BW′-2026-12-01.md` 的对照表）：
Phaser 官方 Scale Manager + v4 `scale-and-responsive` 技能文件、Cocos「多分辨率适配方案」、
Chrome 安装判据、dvh/svh 的浏览器支持表。

## 判据（四组，共 21 条）

**A. 安装入口（6 条）** —— manifest 的 `orientation` 必须是 `any`（原来写 `landscape`，
竖屏手机上会把安装后的应用锁成横屏，与 BS′ 竖版舞台直接矛盾）；`display` 必须是
Chrome 认的三个之一；`sw.js` 必须能取到、注册、激活、并**接管当前页面**；
且**预缓存了外壳**（`index.html` / manifest / 两张图标）—— 没有这一条，
「断网不白屏」就是空话。

**B. 手势与长按（5 条）** —— `-webkit-touch-callout: none` 必须真的落在
`@media (pointer: coarse)` 里（Chromium 不认识这条属性，`getComputedStyle` 读不到，
只能查样式表原文 —— 这一条是**给 iOS 写的，用 Chromium 验它的存在性**，报告里说明）；
`touch-action` 运行时必须是 `manipulation`；`#stage` 上的 `contextmenu` 必须被
`preventDefault`；**输入框上的必须放行**（老板长按粘贴店名是刚需）；
iOS 的 `gesturestart` 必须被拦。

**C. 视口与尺寸（5 条）** —— `viewport-fit=cover` 必须在 meta 里；四个 `--safe-*`
必须声明且 `body` 的 padding 在无刘海环境下解析成 0（不许多扣）；
390×844 必须是 `portrait` 舞台且**装进视口**（面积占比 ≥0.95、无横纵向溢出）；
canvas 必须是 `image-rendering: pixelated`。

**D. 真机形态（5 条）** —— 第二次访问必须**由 SW 供页面**，且 `assets/*`（带 hash）
进了缓存；**断网重载必须还能起**（这是本批最值钱的一条）；微信 UA 下不靠
Fullscreen API 也能玩；**微信 WebView 没有 Service Worker 时**（用 `add_init_script`
把 `navigator.serviceWorker` 抹掉来模拟）页面照样能起；桌面 1440×900 不被这批带偏。

## 跑法（仓库根，先 `npm run -s build`，再起 preview）
    npx vite preview --port 4246 --strictPort
    python -X utf8 tools/gate/h5_probe.py

产物落 `game/data/evidence/bw-2026-12-01/h5_probe/`（按 P588：一探针一个目录）。
"""
from __future__ import annotations

import json
import os
import re
import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from probe_env import pw_url, require_preview  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "game", "data", "evidence", "bw-2026-12-01", "h5_probe")
os.makedirs(OUT, exist_ok=True)

IPHONE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1"
)
WECHAT_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Mobile/15E148 MicroMessenger/8.0.49(0x18003128) NetType/WIFI Language/zh_CN"
)

results: list[tuple[str, bool, str]] = []


def ok(name: str, cond: bool, note: str = "") -> None:
    results.append((name, bool(cond), note))
    print(("  ok   " if cond else "  FAIL ") + name.ljust(40) + " " + note)


ENTER = """async () => {
  const q = (s) => document.querySelector(s);
  if (q('.sitecard[data-site="alley"]')) q('.sitecard[data-site="alley"]').click();
  await new Promise(r => setTimeout(r, 260));
  if (q('[data-chips] .chip')) q('[data-chips] .chip').click();
  await new Promise(r => setTimeout(r, 200));
  if (q('[data-open]')) q('[data-open]').click();
  await new Promise(r => setTimeout(r, 480));
  if (q('#topbar [data-openpill]')) q('#topbar [data-openpill]').click();
  await new Promise(r => setTimeout(r, 900));
}"""

# 手势：在 #stage 上派发 contextmenu 必须被拦；在 input 上必须放行
GESTURE = """() => {
  const stage = document.getElementById('stage');
  const onStage = stage.dispatchEvent(new MouseEvent('contextmenu', {bubbles: true, cancelable: true}));
  const inp = document.createElement('input');
  stage.appendChild(inp);
  const onInput = inp.dispatchEvent(new MouseEvent('contextmenu', {bubbles: true, cancelable: true}));
  inp.remove();
  const gesture = document.dispatchEvent(new Event('gesturestart', {bubbles: true, cancelable: true}));
  const cs = getComputedStyle(document.body);
  return {
    stagePrevented: onStage === false,
    inputPrevented: onInput === false,
    gesturePrevented: gesture === false,
    touchAction: cs.touchAction,
    userSelect: cs.userSelect || cs.webkitUserSelect,
  };
}"""

# 样式表原文：`-webkit-touch-callout` Chromium 不认（`getComputedStyle` 读不到，
# 连 CSSOM 的 `cssText` 都会把它丢掉），所以只能取**构建产物的文本**再正则。
CSS_SCAN = """() => {
  const vars = getComputedStyle(document.documentElement);
  return {
    safeVars: ['--safe-top', '--safe-right', '--safe-bottom', '--safe-left']
      .map(k => [k, vars.getPropertyValue(k).trim()]),
    bodyPad: ['padding-top', 'padding-right', 'padding-bottom', 'padding-left']
      .map(k => getComputedStyle(document.body).getPropertyValue(k)),
    viewportMeta: (document.querySelector('meta[name=viewport]') || {}).content || '',
    sheetHrefs: Array.from(document.querySelectorAll('link[rel=stylesheet]')).map(l => l.href),
  };
}"""

CSS_TEXT = """async (hrefs) => {
  const out = [];
  for (const h of hrefs) { try { out.push(await (await fetch(h)).text()); } catch (e) {} }
  return out.join('\\n');
}"""

# 竖屏布局：每块「自己装不装得下内容」+ 栏内兄弟不许压 + 页签点得中（批 BW′，解 P613）。
# 390x844 实测过的四个原样：顶栏 scrollHeight 230 > clientHeight 210（胶囊被切）、
# `.stat` 与 `.pill` 相交 2621 舞台像素²、六枚页签各只剩 13.8 舞台像素宽、
# 现炒/这一碗/候餐/浇头四块内容 177/175/217/113 全被 overflow:hidden 切掉。
LAYOUT = """() => {
  const stage = document.getElementById('stage');
  const sr = stage.getBoundingClientRect();
  const k = (parseFloat(getComputedStyle(stage).width) || 1) / (sr.width || 1);
  const box = (el) => {
    const r = el.getBoundingClientRect();
    return {x: (r.left - sr.left) * k, y: (r.top - sr.top) * k,
            w: r.width * k, h: r.height * k,
            x2: (r.right - sr.left) * k, y2: (r.bottom - sr.top) * k};
  };
  const vis = (el) => {
    const r = el.getBoundingClientRect();
    const s = getComputedStyle(el);
    return r.width > 1 && r.height > 1 && s.visibility !== 'hidden'
      && s.display !== 'none' && +s.opacity > 0.05;
  };
  const inter = (a, b) => {
    const w = Math.min(a.x2, b.x2) - Math.max(a.x, b.x);
    const h = Math.min(a.y2, b.y2) - Math.max(a.y, b.y);
    return w > 1 && h > 1 ? w * h : 0;
  };
  const clipOf = (sel) => {
    const el = document.querySelector(sel);
    if (!el) return null;
    const s = getComputedStyle(el);
    return {sel, ch: el.clientHeight, sh: el.scrollHeight,
            oy: s.overflowY,
            scrollable: s.overflowY === 'auto' || s.overflowY === 'scroll'};
  };
  const pairs = [];
  for (const sel of ['#topbar', '#bottombar']) {
    const el = document.querySelector(sel);
    if (!el) continue;
    const kids = [...el.children].filter(vis).map((c) => ({
      tag: c.tagName.toLowerCase() + (c.className ? '.' + String(c.className).split(' ')[0] : ''),
      r: box(c),
    }));
    for (let i = 0; i < kids.length; i++) {
      for (let j = i + 1; j < kids.length; j++) {
        const a = inter(kids[i].r, kids[j].r);
        if (a > 40) pairs.push({where: sel, a: kids[i].tag, b: kids[j].tag, area: Math.round(a)});
      }
    }
  }
  const tabs = [...document.querySelectorAll('#bottombar .btn')].filter(vis).map((b) => {
    const r = box(b);
    return {txt: (b.textContent || '').trim().slice(0, 6), w: +r.w.toFixed(1), h: +r.h.toFixed(1)};
  });
  const g = document.querySelector('.guide');
  const guide = g && vis(g) ? box(g) : null;
  const top = document.querySelector('#topbar');
  const bot = document.querySelector('#bottombar');
  return {
    k: +k.toFixed(3),
    clips: ['#topbar', '#cook', '#float', '#right', '#tray', '#bottombar']
      .map(clipOf).filter(Boolean),
    pairs,
    tabs,
    guide: guide ? {y: +guide.y.toFixed(1), h: +guide.h.toFixed(1)} : null,
    guideHitsBars: guide
      ? Math.round(inter(guide, box(top)) + inter(guide, box(bot)))
      : 0,
  };
}"""

# 舞台/canvas 几何
GEOMETRY = """() => {
  const stage = document.getElementById('stage');
  const r = stage.getBoundingClientRect();
  const cv = document.querySelector('#game canvas');
  const cr = cv ? cv.getBoundingClientRect() : null;
  const ccs = cv ? getComputedStyle(cv) : null;
  return {
    stage: document.documentElement.dataset.stage || '',
    stageW: parseFloat(getComputedStyle(stage).width) || 0,
    stageH: parseFloat(getComputedStyle(stage).height) || 0,
    rect: {x: r.left, y: r.top, w: r.width, h: r.height, right: r.right, bottom: r.bottom},
    vw: window.innerWidth, vh: window.innerHeight,
    hscroll: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    vscroll: document.documentElement.scrollHeight - document.documentElement.clientHeight,
    canvas: cr ? {cssW: cr.width, cssH: cr.height, bufW: cv.width, bufH: cv.height,
                  imageRendering: ccs.imageRendering} : null,
    textCount: (document.body.innerText || '').trim().length,
  };
}"""

SW_STATE = """async () => {
  if (!('serviceWorker' in navigator)) return {supported: false};
  const reg = await navigator.serviceWorker.getRegistration().catch(() => null);
  return {
    supported: true,
    hasReg: !!reg,
    scope: reg ? reg.scope : '',
    active: reg && reg.active ? reg.active.state : '',
    controller: !!navigator.serviceWorker.controller,
  };
}"""

CACHE_STATE = """async () => {
  const keys = await caches.keys();
  const mine = keys.filter(k => k.startsWith('laoyoufen-'));
  const urls = [];
  for (const k of mine) {
    const c = await caches.open(k);
    for (const req of await c.keys()) urls.push(req.url);
  }
  return {keys, mine, urls, count: urls.length};
}"""


def open_phone(p, ua: str, tag: str, w: int = 390, h: int = 844, kill_sw: bool = False):
    browser = p.chromium.launch()
    ctx = browser.new_context(
        viewport={"width": w, "height": h},
        device_scale_factor=3,
        is_mobile=True,
        has_touch=True,
        user_agent=ua,
        locale="zh-CN",
    )
    if kill_sw:
        # 模拟微信 X5 内核：没有 Service Worker。页面必须照样能起。
        ctx.add_init_script(
            "try { Object.defineProperty(navigator, 'serviceWorker', {get: () => undefined, configurable: true}); } catch (e) {}"
        )
    page = ctx.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(pw_url(), wait_until="load")
    page.wait_for_timeout(1200)
    return browser, ctx, page, errors, tag


def main() -> int:
    url = require_preview(pw_url())
    detail: dict = {"url": url}
    print("[h5] 目标", url)

    # ── A/B/C：iPhone Safari 形态 ──────────────────────────────────────────
    with sync_playwright() as p:
        browser, ctx, page, errors, _ = open_phone(p, IPHONE_UA, "iphone")

        # ① manifest 语义（浏览器安装入口的入口）
        man = page.evaluate("async () => (await fetch('./manifest.json')).json()")
        detail["manifest"] = {k: man.get(k) for k in ("display", "orientation", "start_url", "scope", "id")}
        ok("manifest_orientation_any", man.get("orientation") == "any",
           f"orientation={man.get('orientation') or '(空)'}"
           + ("" if man.get("orientation") == "any" else "（写 landscape 会把竖屏手机锁成横屏）"))
        disp = str(man.get("display") or "")
        ok("manifest_display_ok", disp in ("standalone", "fullscreen", "minimal-ui"),
           f"display={disp or '(空)'}")

        # ② SW 脚本可达 + 注册 + 激活 + 接管
        sw = page.evaluate("async () => { const r = await fetch('./sw.js'); return {status: r.status, ct: r.headers.get('content-type') || '', text: (await r.text()).slice(0, 4000)}; }")
        detail["sw_script"] = {"status": sw["status"], "ct": sw["ct"], "len": len(sw["text"])}
        ok("sw_script_reachable", sw["status"] == 200 and "javascript" in sw["ct"].lower(),
           f"{sw['status']} · {sw['ct'] or '(无 content-type)'}")
        ok("sw_guards_api", "/laoyou-api/" in sw["text"] and "caches.match" in sw["text"],
           "sw.js 里有 /laoyou-api/ 直通分支（接口不进缓存）")

        page.wait_for_timeout(1500)
        st = page.evaluate(SW_STATE)
        detail["sw"] = st
        ok("sw_supported", st.get("supported") is True, "navigator.serviceWorker 存在（安全上下文）")
        ok("sw_registered", st.get("hasReg") is True, f"scope={st.get('scope') or '(无)'}")
        ok("sw_activated", st.get("active") == "activated", f"state={st.get('active') or '(无)'}")

        if not st.get("controller"):
            page.reload(wait_until="load")
            page.wait_for_timeout(1200)
            st = page.evaluate(SW_STATE)
            detail["sw_after_reload"] = st
        ok("sw_controls_page", st.get("controller") is True,
           "已接管当前页面（clients.claim 或二次加载）")

        # ③ 预缓存外壳 + assets 进缓存（第二次加载后才有）
        page.reload(wait_until="load")
        page.wait_for_timeout(1500)
        page.evaluate(ENTER)
        page.wait_for_timeout(500)
        cache = page.evaluate(CACHE_STATE)
        urls = cache["urls"]
        shell = [u for u in urls if u.endswith("/index.html") or re.search(r"/(manifest\.json|icon-\d+\.png|favicon-32\.png)$", u)]
        assets = [u for u in urls if "/assets/" in u]
        detail["cache"] = {"keys": cache["keys"], "mine": cache["mine"], "count": cache["count"],
                           "shell": len(shell), "assets": len(assets), "sample": urls[:6]}
        ok("sw_precached_shell", len(shell) >= 3, f"外壳 {len(shell)} 个：{[u.rsplit('/', 1)[-1] for u in shell][:5]}")
        ok("sw_caches_assets", len(assets) >= 2, f"assets {len(assets)} 个（带 hash ⇒ 可永久缓存）")
        ok("sw_no_api_in_cache", not any("/laoyou-api/" in u for u in urls),
           f"缓存 {cache['count']} 条里没有接口请求")

        # ④ 断网重载必须还能起（本批最值钱的一条）
        page.screenshot(path=os.path.join(OUT, "phone-portrait-390x844.png"))
        ctx.set_offline(True)
        offline_ok = False
        offline_note = ""
        try:
            page.reload(wait_until="load", timeout=15000)
            page.wait_for_timeout(1200)
            g = page.evaluate(GEOMETRY)
            offline_ok = g["textCount"] > 40
            offline_note = f"断网重载后可见文字 {g['textCount']} 字、stage={g['stage']}"
        except Exception as exc:  # noqa: BLE001
            offline_note = f"断网重载失败：{type(exc).__name__}"
        page.screenshot(path=os.path.join(OUT, "offline-reload.png"))
        ctx.set_offline(False)
        ok("offline_shell_boots", offline_ok, offline_note)

        # ⑤ 手势与长按
        page.reload(wait_until="load")
        page.wait_for_timeout(1200)
        page.evaluate(ENTER)
        page.wait_for_timeout(400)
        gs = page.evaluate(GESTURE)
        css = page.evaluate(CSS_SCAN)
        css_text = page.evaluate(CSS_TEXT, css["sheetHrefs"])
        # 在构建产物的**原文**里找 `@media (pointer: coarse)` 块的头 800 字符
        coarse_blocks = len(re.findall(r"@media\s*\(pointer:\s*coarse\)\s*\{", css_text))
        head = ""
        m = re.search(r"@media\s*\(pointer:\s*coarse\)\s*\{", css_text)
        if m:
            head = css_text[m.end(): m.end() + 800].replace(" ", "")
        has_callout = "-webkit-touch-callout:none" in head
        has_touch = "touch-action:manipulation" in head
        css["coarseBlocks"] = coarse_blocks
        css["coarseHasCallout"] = has_callout
        css["coarseHasTouchAction"] = has_touch
        css["cssLen"] = len(css_text)
        detail["gesture"] = gs
        detail["css"] = css
        ok("coarse_callout_none", has_callout and coarse_blocks >= 1,
           f"@media(pointer:coarse) 块 {coarse_blocks} 个、含 -webkit-touch-callout:none={has_callout}"
           "（Chromium 的 CSSOM 会丢掉这条不认识的属性，所以查产物原文；iOS 靠它）")
        ok("coarse_touch_action", gs["touchAction"] == "manipulation" and has_touch,
           f"body touch-action={gs['touchAction'] or '(空)'}")
        ok("contextmenu_blocked_on_stage", gs["stagePrevented"], "#stage 上的 contextmenu 被 preventDefault")
        ok("contextmenu_allowed_in_input", gs["inputPrevented"] is False,
           "输入框上的 contextmenu 没被拦（长按粘贴店名是刚需）")
        ok("gesturestart_blocked", gs["gesturePrevented"], "iOS 双指缩放被拦")

        # ⑥ 视口与尺寸
        gm = page.evaluate(GEOMETRY)
        detail["geometry"] = gm
        ok("viewport_meta_cover", "viewport-fit=cover" in css["viewportMeta"] and "width=device-width" in css["viewportMeta"],
           css["viewportMeta"])
        safe_ok = all(v for _, v in css["safeVars"])
        pad0 = all(p in ("0px", "") for p in css["bodyPad"])
        ok("safe_area_declared", safe_ok and pad0,
           "四个 --safe-* 都有声明：" + " · ".join(f"{k}={v}" for k, v in css["safeVars"])
           + f"；无刘海时 body padding 解析 {css['bodyPad'][0]}")
        area = (gm["rect"]["w"] * gm["rect"]["h"]) / (gm["vw"] * gm["vh"]) if gm["vw"] and gm["vh"] else 0
        ok("stage_portrait_fits", gm["stage"] == "portrait" and area >= 0.95
           and gm["rect"]["bottom"] <= gm["vh"] + 1 and gm["rect"]["right"] <= gm["vw"] + 1,
           f"stage={gm['stage']} {gm['stageW']:.0f}×{gm['stageH']:.0f} 落屏 "
           f"{gm['rect']['w']:.1f}×{gm['rect']['h']:.1f} 占屏 {area * 100:.1f}%")
        ok("no_overflow", gm["hscroll"] <= 1 and gm["vscroll"] <= 1,
           f"横向溢出 {gm['hscroll']}px、纵向 {gm['vscroll']}px")
        lay = page.evaluate(LAYOUT)
        detail["layout"] = lay
        bar = {c["sel"]: c for c in lay["clips"]}
        top = bar["#topbar"]
        ok("topbar_fits_content", top["sh"] <= top["ch"] + 4,
           f"#topbar 内容 {top['sh']} / 可视 {top['ch']} 舞台像素"
           f"（差 {top['sh'] - top['ch']}）—— 溢出就是招牌行往上、胶囊往下被切")
        bad = [p for p in lay["pairs"] if p["where"] == "#topbar"]
        ok("topbar_no_overlap", not bad,
           "顶栏内兄弟无相交" if not bad else
           "相交：" + " · ".join(f"{p['a']}×{p['b']} {p['area']}px²" for p in bad[:3]))
        tabs = lay["tabs"]
        small = [t for t in tabs if t["w"] < 72 or t["h"] < 60]
        ok("bottombar_tabs_usable", len(tabs) >= 6 and not small,
           f"{len(tabs)} 枚页签，最窄 {min((t['w'] for t in tabs), default=0):.1f} 舞台像素"
           f"（要 ≥72，44 真实像素）、最矮 {min((t['h'] for t in tabs), default=0):.1f}（要 ≥60）"
           + ("" if not small else "；不合格：" + "、".join(f"{t['txt']} {t['w']}×{t['h']}" for t in small[:3])))
        cut = [c for c in lay["clips"]
               if c["sel"] in ("#cook", "#float", "#right", "#tray")
               and c["sh"] > c["ch"] + 4 and not c["scrollable"]]
        ok("lower_blocks_reachable", not cut,
           "四块内容都能看全或能滚" if not cut else
           "切掉且不可滚：" + "、".join(f"{c['sel']} {c['sh']}>{c['ch']} oy={c['oy']}" for c in cut))
        ok("guide_clear_of_bars", lay["guideHitsBars"] == 0,
           (f"引导卡 y={lay['guide']['y']} h={lay['guide']['h']}，与顶/底栏相交面积 "
            f"{lay['guideHitsBars']}px²" if lay["guide"] else "此刻没有引导卡（跳过重合判定）"))
        cv = gm["canvas"] or {}
        ok("canvas_pixelated", cv.get("imageRendering") == "pixelated",
           f"image-rendering={cv.get('imageRendering')} · 缓冲 {cv.get('bufW')}×{cv.get('bufH')}"
           f" → CSS {cv.get('cssW', 0):.1f}×{cv.get('cssH', 0):.1f}")
        ok("no_pageerror_iphone", not errors, f"pageerror {len(errors)} 条" + (f"：{errors[0]}" if errors else ""))
        browser.close()

    # ── D1：断网第二次能起 + 微信 WebView 没有 SW 时也能起 ────────────────
    with sync_playwright() as p:
        browser, ctx, page, errors, _ = open_phone(p, WECHAT_UA, "wechat-no-sw", kill_sw=True)
        page.evaluate(ENTER)
        page.wait_for_timeout(600)
        g = page.evaluate(GEOMETRY)
        sw = page.evaluate("() => 'serviceWorker' in navigator && !!navigator.serviceWorker")
        page.screenshot(path=os.path.join(OUT, "wechat-no-sw-390x844.png"))
        detail["wechat"] = {"sw": sw, "stage": g["stage"], "text": g["textCount"], "errors": errors[:2]}
        ok("wechat_without_sw_boots", g["textCount"] > 40 and not errors and sw is False,
           f"`navigator.serviceWorker` 抹掉后：stage={g['stage']}、可见文字 {g['textCount']} 字、"
           f"pageerror {len(errors)} 条")
        ok("wechat_portrait_stage", g["stage"] == "portrait", f"微信 UA 下 stage={g['stage']}")
        browser.close()

    # ── D2：桌面回归（这批不许把桌面带偏） ────────────────────────────────
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        page = ctx.new_page()
        errs: list[str] = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(pw_url(), wait_until="load")
        page.wait_for_timeout(1200)
        page.evaluate(ENTER)
        page.wait_for_timeout(500)
        g = page.evaluate(GEOMETRY)
        page.screenshot(path=os.path.join(OUT, "desktop-1440x900.png"))
        detail["desktop"] = {"stage": g["stage"], "stageW": g["stageW"], "errors": errs[:2]}
        ok("desktop_regression", g["stage"] == "landscape" and abs(g["stageW"] - 1024) < 1 and not errs,
           f"1440×900：stage={g['stage']} {g['stageW']:.0f} 宽、pageerror {len(errs)} 条")
        browser.close()

    # ── E：判别力 —— 把 sw.js 拦掉，断网重载必须起不来 ────────────────────
    # 这一条是「offline_shell_boots 不是恒真」的证明：同样的断网重载，
    # 没有 SW 时必须是白屏/错误页。没有它，上一条绿了也说明不了是 SW 起的作用。
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(
            viewport={"width": 390, "height": 844},
            device_scale_factor=3,
            is_mobile=True,
            has_touch=True,
            user_agent=IPHONE_UA,
        )
        ctx.route("**/sw.js", lambda route: route.abort())
        page = ctx.new_page()
        page.goto(pw_url(), wait_until="load")
        page.wait_for_timeout(1500)
        st = page.evaluate(SW_STATE)
        ctx.set_offline(True)
        text = 0
        try:
            page.reload(wait_until="load", timeout=15000)
            page.wait_for_timeout(1000)
            text = page.evaluate(GEOMETRY)["textCount"]
        except Exception:  # noqa: BLE001
            text = 0
        ok("discriminative_offline_needs_sw", (st.get("hasReg") is not True) and text < 40,
           f"拦掉 sw.js 后：注册={st.get('hasReg')}、断网重载可见文字 {text} 字"
           "（<40 ⇒ 证明 offline_shell_boots 是 SW 挣来的，不是恒真）")
        browser.close()

    with open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"url": url, "detail": detail,
                   "results": [{"name": n, "ok": o, "note": s} for n, o, s in results]},
                  fh, ensure_ascii=False, indent=1)

    bad = [r for r in results if not r[1]]
    print()
    print(f"{len(results)} 条 · " + ("ALL PASS" if not bad else "FAIL: " + ", ".join(r[0] for r in bad)))
    print("[h5] 证据 →", OUT)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
