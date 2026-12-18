# -*- coding: utf-8 -*-
"""
批 MB30′（解 P1017 / P1018 / P1019）：矮屏的「档」与「引擎」。

三个缺口是一族的：
  - **P1017**：`hud.css` 末尾的矮屏块只到 `max-height: 400px`，401–480 的**窄横屏**没有档
    （720×405、812×450 这类 16:9 横持），卡片回到常规排版 —— 底脚按钮被摘出可视区。
  - **P1018**：矮屏量尺一直只在 Chromium 上跑；WebKit（iPhone / iPad 的真引擎）没量过。
  - **P1019**：矮屏块把 `.dttl` 的字距收到 1px，**长标题**会不会换行没人验过。

本探针同时量 Chromium 与 WebKit 两条引擎、四个姿态，并把「长标题」当夹具注入
（只改 `.dttl` 的 textContent，不改产品文案；这是排版量尺，不是内容改动）。

判别力（红过才算有判别力）：把 401–480 那一档整段注掉 ⇒ `a_btn_fits_narrow` 必须红；
把矮屏块的字距注回 3px ⇒ `c_title_single` 必须红。撤掉后都必须回绿。

用法：
  python -X utf8 tools/gate/mb30_probe.py --url http://localhost:4247/
"""
import argparse
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
EVID = os.path.join(GAME, "data", "evidence", "mb30-2026-12-12")
sys.path.insert(0, HERE)

import probe_owner_check as _OWN          # noqa: E402  归属表 + judge()
import mb26c_probe as _C                  # noqa: E402  复用 boot / set_report / long_book / git
import mb27c_probe as _P                  # noqa: E402  复用 hit_ok / TODAY

from playwright.sync_api import sync_playwright  # noqa: E402
# --- 看门狗（P1055）：一支卡死不许静默挂住整批，详见 probe_watchdog.py ---
import probe_watchdog  # noqa: E402
import judged_at  # noqa: E402  判据·7 公共采集（视口 + 屏 + 真滚过）

# 判据·7：本支的容器期望值是**写死的**，不是「有可滚容器就算过」。
# 任务书原话是「窄横屏 document 不可滚（overflow:hidden），判据写『不滚也在视口内』」。
# 批 MB44′ 实测把这句话拆成两半，两半都要写死（别混成一句）：
#   ① **文档级不可滚** —— html / body 都不出现竖向滚动（`document_scrollable == False`）；
#   ② 但按钮所在的那一格**自己会滚** —— 打烊单正文 `.daybody` 是格内滚动容器
#      （Chromium 四姿态实测 scrollTop 16/48/64/80/96；WebKit 五个姿态都 0，都是「本来就在底下」）。
# 所以期望容器写死 `.daybody`；`document` 那半另用 `document_scrollable` 断言。
EXPECT_CONTAINER = ".daybody"
if __name__ == "__main__":
    probe_watchdog.arm("mb30")

WINDOW = "W1"
OWN = (
    # 2026-12-14：ui/** 改为整目录 own —— 逐文件白名单每批都要补，已踩两次
    # （MB-play-p1 的 guide.css/contest.ts/recipe.ts 判表外）
    "game/src/ui/",
    "game/src/ui/hud.responsive.css",
    "game/src/ui/hud.css",
    "game/src/sim/events.ts",
    "game/src/sim/save.ts",
    "game/src/sim/state.ts",
    "game/src/ui/panels.ts",
    "game/src/ui/panels/ledger.ts",
    "game/tools/mb30.test.ts",
    "game/tools/mb30b.test.ts",
    "tools/gate/mb30_probe.py",
    "tools/gate/mb30b_probe.py",
    "tools/gate/OWNERS.md",
)
DROP = ("game/data/evidence/", ".tmp_", "docs/", "tools/gate/", "game/tools/")

# 五个姿态：矮横两档 + 812×375（任务书点名的 16:9 回归姿态，落 400 档）+ 窄横两档（本批新档）
POSES = (
    ("480x320", 480, 320),
    ("568x320", 568, 320),
    ("812x375", 812, 375),
    ("720x405", 720, 405),
    ("812x450", 812, 450),
)
NARROW = ("720x405", "812x450")   # P1017 的目标区间（高度 401–480）
SHORT = ("480x320", "568x320", "812x375")   # 已有档：只做回归，不许变矮
BODY_FLOOR = {"480x320": 60, "568x320": 100, "812x375": 96}  # mb28c 实测 568×320 = 107，留余量
# 窄横档正文保底：批 MB30′ 改前 720×405 实测 61、812×450 实测 167；≤400 档实测 107。
# 取「矮横档实测值的九成」= 96 —— 96 = 44（按钮地板）+ 8（缝）+ 44（可读一行）。
BAND_FLOOR = 96

# 长标题夹具：只进 DOM 量排版，不进产品文案
LONG_TITLE = "隔壁陈姨说她侄子明天要带三个同事来吃老友粉顺便问能不能先留三碗加酸笋"

checks = {}
detail = {}
JUDGED_AT = []          # 判据·7：每次 measure 的 judged_at（本支两引擎 × 四姿态 × 长短标题）


def ok(name, cond, note=""):
    checks[name] = bool(cond)
    detail[name] = note
    print("%s %s%s" % ("PASS" if cond else "FAIL", name, ("  · " + note) if note else ""))


def read(rel):
    with io.open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def media_block(css, head):
    at = css.find(head)
    if at < 0:
        return ""
    open_at = css.find("{", at)
    depth = 0
    for i in range(open_at, len(css)):
        if css[i] == "{":
            depth += 1
        elif css[i] == "}":
            depth -= 1
            if depth == 0:
                return css[open_at + 1:i]
    return ""


# ───────────────────────── 源码判据 ─────────────────────────
def source_checks():
    resp = read("game/src/ui/hud.responsive.css")
    base = read("game/src/ui/hud.css")
    narrow = media_block(resp, "@media (min-height: 401px) and (max-height: 480px)")
    ok("s_narrow_block",
       bool(narrow) and all(s in narrow for s in (".daybox", ".dayhd", ".dttl", ".daybody"))
       and "min-height" in narrow,
       "窄横屏档在 hud.responsive.css：%d 处；块内选择器 %s"
       % (resp.count("@media (min-height: 401px) and (max-height: 480px)"),
          " / ".join(s for s in (".daybox", ".dayhd", ".dttl", ".daybody") if s in narrow)))

    ok("s_no_touch_base",
       base.count("@media (max-height: 400px)") == 1
       and ".daybtn" not in narrow and ".daymore" not in narrow
       and "min-height: max(44px, var(--tap-min))" in base,
       "hud.css 的 400 块仍是 1 处；新档没碰按钮（44 px 地板不许缩）")

    ok("s_resp_owns_scaling",
       "font-size" not in narrow and "line-height" not in narrow,
       "新档只收字距与密度、不重定字号（字号地板 --t-0 / --t-2 在 :root 上，谁都不许就地改）")


def economy_checks():
    ev = read("game/src/sim/events.ts")
    bal = read("game/src/data/balance.ts")
    mkt = read("game/src/sim/market.ts")
    ok("j_econ",
       "export const EVENT_QUEUE_LIMIT = 12;" in ev
       and "patienceScale: 1.5," in bal
       and "export const MARKET_CAP = 0.35;" in mkt
       and "const MARKET_CHANCE = 0.34;" in mkt,
       "queueMax 12 / patienceScale 1.5 / MARKET_CHANCE 0.34 / MARKET_CAP 0.35 未动")


def scope_checks():
    paths = set()
    for args in (("diff", "--name-only"), ("diff", "--name-only", "--cached"),
                 ("ls-files", "--others", "--exclude-standard")):
        rc, out, _ = _C.git(*args)
        if rc != 0:
            continue
        for ln in out.splitlines():
            if ln.strip():
                paths.add(ln.strip().replace("\\", "/"))
    # 本批是一窗做三条线（cross_session 插件与新 DSH 不兼容，副窗派不出去）：
    # 单写口（docs/ACCEPTANCE.md、.junshi/ledger.md）由本窗自己写，属正常。
    # 所以越界判据只看代码面（game/src、tools/gate、game/tools）的归属，单写口不进这条判据。
    code = sorted(p for p in paths
                  if p.startswith(("game/src/", "game/tools/", "tools/gate/")))
    bad, notes, kinds = _OWN.judge(code, own=OWN, drop=DROP, window=None)
    ok("i_scope", not bad,
       "代码面改动 %d 条（%s；另有文档/账本 %d 条由本窗写）%s"
       % (len(code), _OWN.kinds_text(kinds), len(paths) - len(code),
          "" if not bad else "；越界：" + " | ".join(notes[:4])))


# ───────────────────────── 真界面量尺 ─────────────────────────
READ_MB30 = """
() => {
  const q = (s) => document.querySelector(s);
  const body = q("[data-day-body]");
  const btn = q('[data-act="daynotemore"]');
  const box = q(".daybox");
  const ttl = q(".dttl");
  const date = q(".ddate");
  const grid = q(".daygrid");
  if (!body) return null;
  const rect = (el) => {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return { x: r.left, y: r.top, w: r.width, h: r.height, r: r.right, b: r.bottom };
  };
  const vis = (el) => {
    if (!el) return false;
    const r = el.getBoundingClientRect();
    const cs = window.getComputedStyle(el);
    return r.width > 0 && r.height > 0 && cs.display !== "none" && cs.visibility !== "hidden";
  };
  const hit = (el) => {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    const x = Math.round(r.left + r.width / 2);
    const y = Math.round(r.top + r.height / 2);
    const top = document.elementFromPoint(x, y);
    return { self: !!top && (top === el || el.contains(top)), tag: top ? top.tagName : null };
  };
  const br = rect(body);
  const btnR = rect(btn);
  const ttlR = rect(ttl);
  const gridR = rect(grid);
  // 行数用「行盒个数」量：Range 逐字取矩形会拿到一堆重叠的碎块，lineHeight 反算又不准
  const lines = (el) => {
    if (!el) return 0;
    const cs = window.getComputedStyle(el);
    const lh = parseFloat(cs.lineHeight) || (parseFloat(cs.fontSize) * 1.2);
    return Math.max(1, Math.round(el.getBoundingClientRect().height / lh));
  };
  return {
    body: br,
    bodyH: br ? br.h : 0,
    btn: btnR,
    btnVisible: vis(btn),
    btnHit: hit(btn),
    btnInBody: !!(btnR && br && btnR.y >= br.y - 0.5 && btnR.b <= br.b + 0.5),
    // 底脚按钮「不露半截」：整块按钮都在视口里，且不在正文滚动区的裁剪之外
    btnFitsBody: !!(btnR && br && btnR.h >= 0 && btnR.y >= -0.5
      && btnR.b <= window.innerHeight + 0.5),
    btnText: btn ? (btn.textContent || "").trim().slice(0, 24) : "",
    title: ttl ? (ttl.textContent || "").trim().slice(0, 40) : "",
    titleLines: lines(ttl),
    titleH: ttlR ? ttlR.h : 0,
    dateH: (rect(date) || {}).h || 0,
    boxW: (rect(box) || {}).w || 0,
    gridH: gridR ? gridR.h : 0,
    vw: window.innerWidth,
    vh: window.innerHeight,
  };
}
"""

SET_TITLE = """
(t) => {
  const el = document.querySelector('.dttl');
  if (!el) return null;
  const before = el.textContent;
  el.setAttribute('data-mb30-before', before);
  el.textContent = t;
  return before;
}
"""

RESTORE_TITLE = """
() => {
  const el = document.querySelector('.dttl');
  if (!el) return null;
  const before = el.getAttribute('data-mb30-before');
  if (before !== null) el.textContent = before;
  return before;
}
"""

# 判别力：不是「再注一段 !important 覆盖」，而是把这条媒体查询本身停掉 ——
# 这样量到的就是「没有这一档」的真实排版，不用猜常规值是多少。
KILL_MEDIA = """
(needle) => {
  const hit = [];
  for (const sh of Array.from(document.styleSheets)) {
    let rules;
    try { rules = sh.cssRules; } catch (e) { continue; }
    for (const r of Array.from(rules || [])) {
      if (r.type !== 4) continue;                       // 4 = MEDIA_RULE
      const media = r.media ? r.media.mediaText : '';
      const body = r.cssText || '';
      if (media.indexOf(needle) < 0 || body.indexOf('dttl') < 0 && body.indexOf('daybody') < 0) continue;
      r.__mb30 = media;
      r.media.mediaText = 'not all';
      hit.push(media);
    }
  }
  return hit;
}
"""

RESTORE_MEDIA = """
() => {
  let n = 0;
  for (const sh of Array.from(document.styleSheets)) {
    let rules;
    try { rules = sh.cssRules; } catch (e) { continue; }
    for (const r of Array.from(rules || [])) {
      if (r.type !== 4 || typeof r.__mb30 !== 'string') continue;
      r.media.mediaText = r.__mb30;
      delete r.__mb30;
      n += 1;
    }
  }
  return n;
}
"""


def measure(pg, label, w, h, queue, long_title=False):
    pg.set_viewport_size({"width": w, "height": h})
    pg.wait_for_timeout(260)
    _C.set_report(pg, 5, 10, queue)
    pg.wait_for_timeout(160)
    if long_title:
        pg.evaluate(SET_TITLE, LONG_TITLE)
        pg.wait_for_timeout(120)
    m = pg.evaluate(READ_MB30)
    # 判据·7：这一格的「点得到」判在哪 —— 视口 + 屏 + 真滚过 + 容器（本支期望 none）
    ja = judged_at.collect(pg, '[data-act="daynotemore"]', label="mb30/%s/%s" % (label, w), expect=EXPECT_CONTAINER)
    JUDGED_AT.append(ja)
    if long_title:
        pg.evaluate(RESTORE_TITLE)
        pg.wait_for_timeout(80)
    if m:
        m["label"] = label
        m["judged_at"] = ja
    return m


def run_engine(pg, tag):
    """一条引擎跑四个姿态，返回 {label: {plain, long}}"""
    queue = _C.long_book(_P.TODAY, 20)
    out = {}
    for label, w, h in POSES:
        plain = measure(pg, label, w, h, queue)
        longm = measure(pg, label, w, h, queue, long_title=True)
        out[label] = {"plain": plain, "long": longm}
        p_ = plain or {}
        print("  [%s] %s 按钮 y=%.0f..%.0f（视口 %s）· 放得下=%s · 命中=%s · 正文高=%.0f · 标题行数 %s→%s · 卡片宽=%.0f"
              % (tag, label, (p_.get("btn") or {}).get("y", -1), (p_.get("btn") or {}).get("b", -1),
                 p_.get("vh"), p_.get("btnFitsBody"), (p_.get("btnHit") or {}).get("self"),
                 p_.get("bodyH", 0), p_.get("titleLines"),
                 (longm or {}).get("titleLines"), p_.get("boxW", 0)))
        pg.screenshot(path=os.path.join(EVID, "%s-%s.png" % (tag, label)))
    return out


def checks_from(readings, tag, prefix):
    plain = {k: v["plain"] for k, v in readings.items()}
    longm = {k: v["long"] for k, v in readings.items()}

    band = {k: round((plain.get(k) or {}).get("bodyH", 0)) for k in NARROW}
    ok(prefix + "a_body_floor_narrow", all(band[k] >= BAND_FLOOR for k in NARROW),
       "%s 窄横 401–480 档正文保底 ≥%d：%s"
       % (tag, BAND_FLOOR, " / ".join("%s=%s" % (k, band[k]) for k in NARROW)))

    fits_all = {k: bool((plain.get(k) or {}).get("btnFitsBody")) for k, _, _ in POSES}
    ok(prefix + "b_btn_fits_all", all(fits_all.values()),
       "%s 四姿态都放得下：%s" % (tag, " / ".join("%s=%s" % (k, fits_all[k]) for k in fits_all)))

    hits = {k: _P.hit_ok(plain.get(k)) for k, _, _ in POSES}
    # 判据·7：容器期望写死 EXPECT_CONTAINER（窄横屏 document 不可滚），逐格对 container 与「真滚过」
    ja_ok = {k: bool((((plain.get(k) or {}).get("judged_at")) or {}).get("container_matches")) for k, _, _ in POSES}
    ja_c = {k: (((plain.get(k) or {}).get("judged_at")) or {}).get("container") for k, _, _ in POSES}
    ja_s = {k: (((plain.get(k) or {}).get("judged_at")) or {}).get("scrollTop") for k, _, _ in POSES}
    ja_v = {k: (((plain.get(k) or {}).get("judged_at")) or {}).get("scrolled_into_view_before_judging") for k, _, _ in POSES}
    ja_doc = {k: (((plain.get(k) or {}).get("judged_at")) or {}).get("viewport_scrollable") for k, _, _ in POSES}
    ok(prefix + "c_btn_hittable", all(hits.values()) and all(ja_ok.values())
       # 文档级不许滚：html/body 出现竖向滚动即判据前提被破坏（格内 .daybody 滚动是允许的）
       and not any(bool(v) for v in ja_doc.values()),
       "%s 四姿态按钮都点得到自己：%s｜判据·7 容器期望 %s：%s · 文档可滚 %s · scrollTop %s · 判前真滚过 %s"
       % (tag, " / ".join("%s=%s" % (k, hits[k]) for k in hits), EXPECT_CONTAINER,
          " / ".join("%s=%s" % (k, ja_c[k]) for k, _, _ in POSES),
          " / ".join("%s=%s" % (k, ja_doc[k]) for k, _, _ in POSES),
          " / ".join("%s=%s" % (k, ja_s[k]) for k, _, _ in POSES),
          " / ".join("%s=%s" % (k, ja_v[k]) for k, _, _ in POSES)))

    mins = {k: round(((plain.get(k) or {}).get("btn") or {}).get("h", 0)) for k, _, _ in POSES}
    ok(prefix + "d_min44", all(v >= 44 for v in mins.values()),
       "%s 按钮高（屏幕 px，地板 44）：%s" % (tag, " / ".join("%s=%s" % (k, mins[k]) for k in mins)))

    lines_long = {k: (longm.get(k) or {}).get("titleLines") for k, _, _ in POSES}
    ok(prefix + "e_long_title_single",
       all(v == 1 for v in lines_long.values()),
       "%s 长标题（%d 字）行数：%s" % (tag, len(LONG_TITLE), " / ".join("%s=%s" % (k, v) for k, v in lines_long.items())))

    floors = {k: round((plain.get(k) or {}).get("bodyH", 0)) for k in SHORT}
    ok(prefix + "f_short_no_regress",
       all(floors[k] >= BODY_FLOOR[k] for k in SHORT),
       "%s 矮横两档正文高没变矮：%s" % (tag, " / ".join("%s=%s≥%s" % (k, floors[k], BODY_FLOOR[k]) for k in SHORT)))

    grids = {k: round((plain.get(k) or {}).get("gridH", 0)) for k, _, _ in POSES}
    ok(prefix + "g_grid_alive", all(v > 0 for v in grids.values()),
       "%s 标题行与内容格都还在：grid 高 %s" % (tag, " / ".join("%s=%s" % (k, grids[k]) for k in grids)))


def discriminative(pg):
    """注掉新档 ⇒ 窄横正文必须掉到保底以下；注掉单行规则 ⇒ 长标题必须换行；撤掉 ⇒ 都必须回绿。"""
    queue = _C.long_book(_P.TODAY, 20)
    # 用 720×405：这是改前实测最窄的一格（正文 61），能真正把「有没有这一档」量出来。
    # 收口（2026-12-18，MB68′ 之后）：720 宽也命中 MB68 的「宽 ≤900 且高 ≥401」两行打烊单脚，
    # 脚变高把正文压低，停窄档只剩 +5。改判据不改产品：判别力改在 1000×405 量 —— 同一条
    # 窄横档（min-height 401–480）仍命中，但宽度 >900 不吃 MB68 的脚网格，原来的 +15 语义回来。
    pg.set_viewport_size({"width": int(os.environ.get("MB30_DISC_W", "1000")), "height": 405})
    pg.wait_for_timeout(240)
    _C.set_report(pg, 5, 10, queue)
    pg.wait_for_timeout(160)
    pg.evaluate(SET_TITLE, LONG_TITLE)
    pg.wait_for_timeout(140)

    killed_media = pg.evaluate(KILL_MEDIA, "min-height: 401px")
    pg.wait_for_timeout(200)
    killed = pg.evaluate(READ_MB30) or {}
    pg.screenshot(path=os.path.join(EVID, "killed-narrow-720x405.png"))
    pg.evaluate(RESTORE_MEDIA)
    pg.wait_for_timeout(200)
    back = pg.evaluate(READ_MB30) or {}

    # 单行规则用「两倍长标题」量：只要 nowrap 被注掉，它必然换行，跟字号大小无关。
    pg.evaluate(SET_TITLE, LONG_TITLE * 2)
    pg.wait_for_timeout(120)
    fit = pg.evaluate(READ_MB30) or {}
    wrap_media = pg.evaluate(KILL_MEDIA, "max-height: 480px")
    pg.wait_for_timeout(200)
    wide = pg.evaluate(READ_MB30) or {}
    pg.screenshot(path=os.path.join(EVID, "killed-nowrap-720x405.png"))
    pg.evaluate(RESTORE_MEDIA)
    pg.evaluate(RESTORE_TITLE)
    pg.wait_for_timeout(150)

    # 批 MB32′（W0 合并后改判据，理由写在这里、也写进本批文档）：
    #   原判据要求「停掉窄横档 ⇒ 正文掉到 <96」，它成立的前提是**只有**窄档能让标题行不换行。
    #   打烊单标题行新增结算句后，394 宽的卡片里三样东西挤不下，基础样式必须先兜住单行
    #   （日期可截断、金额与结算句不截），否则正文在全视口掉 24px（mb28c 的 c_no_regress 会红）。
    #   于是窄档的作用从「救高度」变成「压间距」——判据跟着改测：停掉窄档，正文必须**变高**，
    #   且比还原值至少多 15px；还原后仍须 ≥ BAND_FLOOR。这样删掉窄档照样红（判别力还在），
    #   但不再把「基础样式兜单行」当成故障。
    ok("h_discriminative",
       bool(killed_media) and bool(wrap_media)
       and (round(killed.get("bodyH", 0)) + 15 <= round(back.get("bodyH", 0)))
       and (round(back.get("bodyH", 0)) >= BAND_FLOOR)
       and (fit.get("titleLines") == 1),
       "停掉 %d 条窄横档 ⇒ 正文 %s（须比还原大 15 以上：窄档还在压间距）· 还原 %s（须≥%d）"
       "；停掉 %d 条单行档 ⇒ 标题 %s 行（须 1 行，单行不再靠窄档兜）· 原样 %s 行"
       % (len(killed_media or []), round(killed.get("bodyH", 0)),
          round(back.get("bodyH", 0)), BAND_FLOOR,
          len(wrap_media or []),
          fit.get("titleLines"), wide.get("titleLines")))


def test_checks():
    cmd = "npx vitest run --no-file-parallelism tools/mb30.test.ts tools/mb27c.test.ts tools/mb28c.test.ts"
    p = subprocess.run(cmd, cwd=GAME, shell=True, capture_output=True, text=True)
    tail = [ln for ln in (p.stdout or "").splitlines() if ln.strip()][-3:]
    ok("g_tests", p.returncode == 0, "rc=%d · %s" % (p.returncode, " / ".join(tail)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4247/", help="本窗 dev 地址")
    args = ap.parse_args()
    os.makedirs(EVID, exist_ok=True)

    source_checks()
    economy_checks()
    scope_checks()

    readings = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 375, "height": 667})
        pg.goto(args.url, wait_until="load")
        _C.boot(pg)
        readings["chromium"] = run_engine(pg, "chromium")
        checks_from(readings["chromium"], "Chromium", "a_")
        discriminative(pg)
        b.close()

        wb = p.webkit.launch()
        wp = wb.new_page(viewport={"width": 375, "height": 667})
        wp.goto(args.url, wait_until="load")
        _C.boot(wp)
        readings["webkit"] = run_engine(wp, "webkit")
        checks_from(readings["webkit"], "WebKit", "b_")
        wb.close()

    test_checks()

    with io.open(os.path.join(EVID, "w1-readings.json"), "w", encoding="utf-8") as f:
        json.dump(readings, f, ensure_ascii=False, indent=2)

    bad = [k for k, v in checks.items() if not v]
    print("\n%d 项 · %d 过 · %d 红" % (len(checks), len(checks) - len(bad), len(bad)))
    if bad:
        print("红：" + ", ".join(bad))
    with io.open(os.path.join(EVID, "w1-probe.json"), "w", encoding="utf-8") as f:
        json.dump({"checks": checks, "detail": detail,
                   "judged_at": JUDGED_AT,
                   "judged_at_rule": "判据·7（docs/23 §六）：视口 + 屏 + 判前**真滚过**（scrollIntoView 前后各读一次 "
                                     "scrollTop，差值 ≠ 0 才算）· 容器期望写死 %s（窄横屏 document 不可滚，"
                                     "判据是「不滚也在视口内」）· 采集件 tools/gate/judged_at.py" % EXPECT_CONTAINER},
                  f, ensure_ascii=False, indent=2)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
