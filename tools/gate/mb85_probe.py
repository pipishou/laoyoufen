# -*- coding: utf-8 -*-
"""批 MB85′「制作简化 + 收口」（方案 A · 批 5/5）探针 —— 真界面、dev 4251。

判据源：`.junshi/handoff/fork52-mb85.md` §4；设计稿 `docs/设计/AI轻量化-2026-12-21/02-成稿.html` 表 3-1/3-2。
本探针**必须**跑在 Vite dev（`/src/**` 源码模块）：`needs_dev_server = True`，默认 `--url http://127.0.0.1:4251/`。

检查项：
  a_default_daily       清存档、360×800 不带参数打开 → `[data-flow="daily"]` 晨报（不再落旧 HUD）
  b_defaults_card       默认路径无 `input[type=range]`；`[data-flow-defaults]` 三行（味道/定价 ¥10/酸笋+豆豉）可见
  c_coach               点 `[data-flow-coach]` → `data-flow-score` 从 68 拨到 ≥70，行文案变「够 70 了」
  d_solo_walk           素人 3 步：按屏上文字点「看今天的牌」→ 点一张牌 → 等自动开完 → 点「收下晚报，等明天」→ 次日晨报；
                        必做 pointerdown=3、总 ≤5；solo-walk.json 记可见文案与命中元素
  e_no_overflow_360     360×800 各幕无横溢、无裁字、字 ≥12、主控 ≥44 且中心命中
  f_armA               `?arm=A`：`添一把火` disabled「这一组今天不添火」，一天只看不添 → 总=3
  g_armB               `?arm=B`：`添一把火（还剩 2 次）`，最多 2 下 → 总 ≤5；`laoyou.ai.arm` 持久化
  h_armC               `?arm=C`：`添一把火（还剩 3 次）`，最多 3 下 → 总 ≤6；`laoyou.ai.arm` 持久化
  i_classic_mode       `?mode=classic`：旧 HUD 出现 `[data-openpill]`、`[data-flow]` 计数 0；
                        设置里 `[data-hand-amo]` 点回 daily；daily 的 `[data-flow-effort="classic"]` 点回 classic
  j_rename             改名「阿明」后晨报/选牌 why/晚报模板出现阿明不出现阿莫；1 字 / 5 字回落阿莫
  k_viewports          360×800、375×667、390×844 无横溢、无裁字、字 ≥12、默认三件卡可见可点；
                       375×667 另强制最长合法晨报/晚报文案（route /daily）→ 页脚两枚链接与主 CTA 仍在视口内可点、
                       正文卡可纵向滚动且不横向溢出（批 MB84′ 合并后曾偶发把页脚顶出视口）
  l_pageerrors         pageerror 0

`--mutate default-classic`：把 `DEFAULT_MODE` 临时改成 classic（route 拦截）→ a_default_daily 应红；
`--mutate arm`：把 `ARM_FIRE_MAX.C` 临时改成 0 → h_armC 应红；
`--mutate layout`：把 daily 壳的「面板限高 + 正文卡可滚动」改回不限高（route 拦截 shell.css）→ 375×667 长文案页脚溢出应红。
红样写 `game/data/evidence/mb85-2026-12-21/mb85-mutate-<name>.txt`，探针本身返回 0 表示「按预期红了」。
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
EVID = GAME / "data" / "evidence" / "mb85-2026-12-21"
sys.path.insert(0, str(HERE))
import probe_watchdog  # noqa: E402
import dev_guard  # noqa: E402

needs_dev_server = True  # 声明式标记：page.route 改 /src/** 模块，必须 dev
DEFAULT_URL = "http://127.0.0.1:4251/"
RUN_SPEED = 800
SLOW_RUN = 5000  # 臂测试里点「添一把火」的窗口，留足时间
CORE = {"flow-to-cards", "flow-pick-card", "flow-next-day"}
KEY_ACTS = {"flow-to-cards", "flow-pick-card", "flow-next-day", "flow-coach", "flow-fire"}

# 批 MB85′ 收口（2026-12-22）：合法上限内的最长晨报/晚报文案（无数字、无 emoji，字段不超过 NARRATIVE_LIMITS）。
# 用来钉住「同一视口不同晨报文案都不裁」：375×667 下页脚两枚链接与主 CTA 必须留在视口内可点。
LONG_MORNING_GREET = "阿莫一早就守到灶边咯，老板，今朝照旧稳稳当当，放心开档，客人马上就来，慢慢煮就好"
LONG_MORNING_BRIEF = [
    "今朝天色阴沉，街面人来人往，先把灶火生好，再把酸笋和豆豉摆齐，慢慢来不用急",
    "今天街上风平浪静，先选一张今天的牌，再开门迎客，掌勺和看账都交给我，老板放心",
    "客人会照常来，掌勺和看账都交给我，老板只管招呼客人，收钱找零的活也都交给我做",
]
LONG_WHY = "阿莫看今天：这一手看准了再落，先把今天走顺，不急着加码，稳着来"
LONG_EVENING = {
    "headline": "阿莫算完账了：今天卖得不错，街坊都说味道稳，明天照旧开档迎客",
    "body": "今天蒸笼热气还没散，进账不少，钱匣比出门时多了不少，味道分也稳当，街坊吃得开心，明天继续把汤底熬好，把这碗粉端稳，早早开档迎客，把灶火烧旺，让熟客一进门就闻到香味，吃得舒坦再来",
    "best": "今天最多人点老友粉，熟客簿添了好些新面孔，大家吃得开心，都说汤头够味",
    "hook": "收好今天的账，明天照常把每一碗端稳，酸笋和豆豉都备齐，灶火生旺些，早点开档迎客",
    "hotlist": ["赶圩日人来人往热闹得很", "老友粉卖得最俏", "味道分稳当", "进账不少", "熟客来了", "汤底够味"],
}


def long_text_handler(route):
    """Playwright route：把 /daily 回包换成合法上限内的最长文案；其它请求放行。"""
    try:
        req = route.request
        if req.method != "POST":
            route.continue_()
            return
        try:
            body = json.loads(req.post_data or "{}")
        except Exception:  # noqa: BLE001
            body = {}
        kind = body.get("kind")
        if kind == "morning":
            cids = body.get("cardIds") or []
            text = {"greet": LONG_MORNING_GREET, "brief": LONG_MORNING_BRIEF,
                    "cardWhy": {c: LONG_WHY for c in cids}}
        elif kind == "evening":
            text = dict(LONG_EVENING)
        else:
            route.continue_()
            return
        route.fulfill(status=200, content_type="application/json",
                      body=json.dumps({"ok": True, "text": text}, ensure_ascii=False))
    except Exception:  # noqa: BLE001
        try:
            route.continue_()
        except Exception:  # noqa: BLE001
            pass

LOG_INIT = (
    "(()=>{ window.__mb85Ops = []; document.addEventListener('pointerdown', (e) => {"
    " const a = e.target && e.target.closest ? e.target.closest('[data-act]') : null;"
    " window.__mb85Ops.push(a ? a.dataset.act : null); }, true); return true; })()"
)

SNAP_JS = r"""
() => {
  const root = document.querySelector('[data-flow="daily"]');
  if (!root) return { missing: true };
  const vis = (e) => {
    const c = getComputedStyle(e), r = e.getBoundingClientRect();
    return c.display !== 'none' && c.visibility !== 'hidden' && +c.opacity > 0.05 && r.width > 0 && r.height > 0;
  };
  const T = (e) => (e ? ((e.innerText || e.textContent || '') + '').trim() : '');
  const R = (e) => { const r = e.getBoundingClientRect(); return {
    x: +r.x.toFixed(1), y: +r.y.toFixed(1), w: +r.width.toFixed(1), h: +r.height.toFixed(1) }; };
  const hitOf = (e) => {
    const r = e.getBoundingClientRect();
    const h = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
    return !!h && (h === e || e.contains(h));
  };
  const ctrls = [...root.querySelectorAll('[data-act]')].filter(vis).map((e) => ({
    act: e.dataset.act, tag: e.tagName, text: T(e).slice(0, 26),
    w: R(e).w, h: R(e).h, y: R(e).y, bottom: +(R(e).y + R(e).h).toFixed(1), hit: hitOf(e), disabled: !!e.disabled,
  }));
  const dd = root.querySelector('[data-flow-defaults]');
  const defaults = dd ? {
    visible: vis(dd), score: dd.getAttribute('data-flow-score'),
    text: T(dd).slice(0, 240),
    rows: [...dd.querySelectorAll('[data-flow-default]')].map((e) => ({
      k: e.getAttribute('data-flow-default'), text: T(e), visible: vis(e),
      w: R(e).w, h: R(e).h,
    })),
    links: [...dd.querySelectorAll('[data-act]')].filter(vis).map((e) => ({
      act: e.dataset.act, text: T(e), w: R(e).w, h: R(e).h, hit: hitOf(e), disabled: !!e.disabled,
    })),
  } : null;
  const renameEl = root.querySelector('[data-flow-rename]');
  const rename = renameEl ? {
    text: T(renameEl), w: R(renameEl).w, h: R(renameEl).h, hit: hitOf(renameEl),
  } : null;
  const clipped = [];
  let minFont = 999;
  const seen = new Set();
  const scrollAnc = (e) => {
    let p = e.parentElement;
    while (p && p !== root) {
      const cs = getComputedStyle(p);
      if (/(auto|scroll)/.test(cs.overflowY) && p.scrollHeight > p.clientHeight + 1) return p;
      p = p.parentElement;
    }
    return null;
  };
  const scan = [...root.querySelectorAll('[data-ai-voice], button, p, li, h1, h2, span, b, em, [data-flow-default], .daily-defaults-title, .daily-who, .daily-stat')].filter(vis);
  for (const e of scan) {
    if (seen.has(e)) continue;
    seen.add(e);
    const t = T(e);
    const r = e.getBoundingClientRect();
    if (e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1) clipped.push('clip:' + t.slice(0, 14));
    if (r.left < -1 || r.right > innerWidth + 1) clipped.push('outsideX:' + t.slice(0, 14));
    // 可滚动正文区（.daily-ai-card）里的元素滚出视口不算裁：它归 scroll 容器管，容器本身由 footer_bad 断言留在视口内。
    if (!scrollAnc(e) && r.bottom > innerHeight + 1 + 2) clipped.push('outside:' + t.slice(0, 14));
    if (t) minFont = Math.min(minFont, parseFloat(getComputedStyle(e).fontSize));
  }
  const panel = root.querySelector('[data-flow-act]');
  const moreEl = root.querySelector('.daily-more');
  const more = moreEl ? (() => {
    const r = moreEl.getBoundingClientRect();
    return { visible: vis(moreEl), y: +r.top.toFixed(1), bottom: +r.bottom.toFixed(1), h: +r.height.toFixed(1) };
  })() : null;
  const aiEl = root.querySelector('.daily-ai-card');
  const aiScroll = aiEl ? (() => {
    const r = aiEl.getBoundingClientRect();
    return {
      sh: aiEl.scrollHeight, ch: aiEl.clientHeight, sw: aiEl.scrollWidth, cw: aiEl.clientWidth,
      oy: getComputedStyle(aiEl).overflowY, y: +r.top.toFixed(1), bottom: +r.bottom.toFixed(1),
    };
  })() : null;
  return {
    act: root.dataset.act || '', day: Number(root.dataset.day || 0), arm: root.dataset.arm || '',
    offline: root.getAttribute('data-ai-offline'), local: root.getAttribute('data-ai-local'),
    innerH: innerHeight, innerW: innerWidth, more, aiScroll,
    greet: T(root.querySelector('[data-ai-voice="morning-greet"]')),
    who: T(root.querySelector('.daily-who')),
    headline: T(root.querySelector('[data-flow-headline]')),
    ranges: document.querySelectorAll('input[type=range]').length,
    defaults, ctrls, rename,
    voices: [...root.querySelectorAll('[data-ai-voice]')].filter(vis).map((e) => ({
      v: e.getAttribute('data-ai-voice'), local: e.getAttribute('data-ai-local'), text: T(e).slice(0, 120),
    })),
    panelText: panel ? panel.innerText.split('\n').map((x) => x.trim()).filter(Boolean).slice(0, 26) : [],
    rootSW: root.scrollWidth, rootCW: root.clientWidth,
    docSW: document.documentElement.scrollWidth, iw: innerWidth,
    rootSH: root.scrollHeight, rootCH: root.clientHeight,
    clipped: clipped.slice(0, 8), minFont,
    hud: { openpill: document.querySelectorAll('#hud [data-openpill], [data-openpill]').length },
    armLS: (() => { try { return localStorage.getItem('laoyou.ai.arm'); } catch { return null; } })(),
    nameLS: (() => { try { return localStorage.getItem('laoyou.ai.name'); } catch { return null; } })(),
  };
}
"""


def url_with(base: str, **updates: str) -> str:
    u = urlsplit(base if base.endswith("/") else base + "/")
    q = dict(parse_qsl(u.query, keep_blank_values=True))
    for k, v in updates.items():
        if v == "":
            q.pop(k, None)
        else:
            q[k] = v
    return urlunsplit((u.scheme, u.netloc, u.path, urlencode(q), u.fragment))


def snap(pg) -> dict:
    return pg.evaluate(SNAP_JS)


def png(pg, name: str) -> None:
    EVID.mkdir(parents=True, exist_ok=True)
    pg.screenshot(path=str(EVID / f"{name}.png"), full_page=False)


class Checks:
    def __init__(self) -> None:
        self.rows: list[dict] = []

    def add(self, name: str, ok: bool, detail: str) -> bool:
        self.rows.append({"name": name, "ok": bool(ok), "detail": detail})
        print(("PASS " if ok else "FAIL ") + name + " · " + detail[:900], flush=True)
        return bool(ok)


def wait_act(pg, act: str, timeout: int = 9000) -> None:
    pg.wait_for_function(
        "(a)=>{const r=document.querySelector('[data-flow=\"daily\"]');return !!r&&r.dataset.act===a&&!!document.querySelector('[data-flow-act=\"'+a+'\"]')}",
        arg=act, timeout=timeout,
    )


def js_click(pg, sel: str) -> bool:
    return bool(pg.evaluate("(s)=>{const e=document.querySelector(s); if(!e)return false; e.click(); return true;}", sel))


def tap_sel(pg, sel: str, label: str = "") -> dict:
    """按屏上文字/选择器找到可见元素，真实 pointer tap 中心，并记录命中元素。"""
    loc = pg.locator(sel).first
    loc.wait_for(state="visible", timeout=8000)
    box = loc.bounding_box(timeout=5000)
    if not box:
        raise RuntimeError("no box " + (label or sel))
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    hit = pg.evaluate(
        "([x,y])=>{const e=document.elementFromPoint(x,y); if(!e)return null; const a=e.closest('[data-act]'); return {tag:e.tagName, cls:String(e.className||'').slice(0,40), act:a?a.dataset.act:null, text:(e.innerText||e.textContent||'').trim().slice(0,40)};}",
        [x, y],
    )
    pg.touchscreen.tap(x, y)
    pg.wait_for_timeout(140)
    return {"at": [round(x, 1), round(y, 1)], "hit": hit}


def enter_setup(pg, url: str) -> None:
    pg.goto(url, wait_until="load", timeout=30000)
    pg.wait_for_function(
        "()=>!!document.querySelector('.sitecard')||!!document.querySelector('[data-flow=\"daily\"]')||!!document.querySelector('#hud')",
        timeout=25000,
    )
    if pg.locator(".sitecard").count() > 0:
        js_click(pg, '[data-site="alley"]')
        pg.wait_for_timeout(200)
        js_click(pg, "[data-chips] .chip")
        pg.wait_for_timeout(200)
        pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=10000)
        js_click(pg, "[data-open]")
    pg.wait_for_selector('[data-flow="daily"]', timeout=15000)
    wait_act(pg, "morning")
    pg.wait_for_timeout(350)


def fresh_ctx(browser, w: int = 360, h: int = 800):
    ctx = browser.new_context(
        viewport={"width": w, "height": h}, is_mobile=True, has_touch=True,
        device_scale_factor=1, locale="zh-CN",
    )
    pg = ctx.new_page()
    return ctx, pg


def layout_bad(s: dict) -> list[str]:
    bad: list[str] = []
    if s.get("missing"):
        return ["missing daily root"]
    if s.get("docSW", 0) > s.get("iw", 0) + 1:
        bad.append(f"docSW {s.get('docSW')}>{s.get('iw')}")
    if s.get("rootSW", 0) > s.get("rootCW", 0) + 1:
        bad.append(f"root overflow {s.get('rootSW')}/{s.get('rootCW')}")
    if s.get("clipped"):
        bad.append("clipped " + ",".join(s["clipped"][:5]))
    if s.get("minFont", 99) < 11.95:
        bad.append(f"minFont {s.get('minFont')}")
    if s.get("ranges", 0) != 0:
        bad.append(f"range inputs {s.get('ranges')}")
    if s.get("hud", {}).get("openpill", 0) != 0:
        bad.append("old hud openpill present in daily")
    return bad


def ctrl_bad(s: dict, acts: set[str]) -> list[str]:
    bad: list[str] = []
    for c in s.get("ctrls") or []:
        if c["act"] in acts:
            if c["disabled"]:
                continue
            if not c["hit"]:
                bad.append(f"{c['act']} not hit")
            if c["w"] < 43.95 or c["h"] < 43.95:
                bad.append(f"{c['act']} {c['w']}x{c['h']}")
    return bad


def footer_bad(s: dict) -> list[str]:
    """批 MB85′ 收口：矮屏上主 CTA、页脚两枚链接必须在视口内且可点；正文卡可纵向滚，但不许横向溢出。"""
    bad: list[str] = []
    ih = s.get("innerH", 0)
    ai = s.get("aiScroll")
    if ai and ai.get("sw", 0) > ai.get("cw", 0) + 1:
        bad.append(f"ai card h-overflow {ai.get('sw')}/{ai.get('cw')}")
    more = s.get("more")
    if s.get("act") == "morning":
        if not more or not more.get("visible"):
            bad.append("daily-more missing")
        else:
            if more.get("bottom", 0) > ih + 1:
                bad.append(f"more bottom {more.get('bottom')}>{ih}")
            if more.get("y", 0) < -0.5:
                bad.append(f"more top {more.get('y')}<0")
        for c in s.get("ctrls") or []:
            if c["act"] in ("flow-craft", "flow-effort-classic"):
                if not c.get("hit"):
                    bad.append(f"{c['act']} not hit")
                if c["w"] < 43.95 or c["h"] < 43.95:
                    bad.append(f"{c['act']} {c['w']}x{c['h']}")
    for c in s.get("ctrls") or []:
        if c["act"] in ("flow-to-cards", "flow-next-day") and not c.get("disabled"):
            top = c.get("y", 0)
            bottom = c.get("bottom", top + c.get("h", 0))
            if bottom > ih + 1 or top < 0:
                bad.append(f"{c['act']} outside viewport y={top} bottom={bottom} ih={ih}")
    return bad


def guide_visible(s: dict) -> list[str]:
    """素人 3 步走完后：必做 3 下、总 ≤5、次日晨报。"""
    return []


def walk_one_day(pg, run_speed: int, fire_taps: int = 0, stop_to_cards: bool = False) -> dict:
    """装好 LOG_INIT 的一天走法（用屏上文字点）。返回 ops / 点击记录。"""
    pg.evaluate(LOG_INIT)
    before_day = snap(pg).get("day", 0)
    steps: list[dict] = []
    s = snap(pg)
    r = tap_sel(pg, "button:has-text('看今天的牌')", "看今天的牌")
    steps.append({"step": "to-cards", "saw": s["panelText"], "tap": r})
    wait_act(pg, "cards")
    pg.wait_for_timeout(150)
    if stop_to_cards:
        return {"steps": steps, "ops": pg.evaluate("window.__mb85Ops.slice()"), "dayBefore": before_day}
    s = snap(pg)
    steps.append({"step": "cards-saw", "saw": s["panelText"], "ctrls": s["ctrls"]})
    cards = pg.locator("button.daily-card")
    card_n = cards.count()
    card_text = pg.evaluate("()=>{const c=[...document.querySelectorAll('button.daily-card')][0]; return c ? (c.querySelector('[data-card-name]')||c).innerText.trim() : ''}")
    r = tap_sel(pg, "button.daily-card", "第一张牌")
    steps.append({"step": f"pick:{card_text}", "saw": s["panelText"], "tap": r, "cardCount": card_n})
    wait_act(pg, "running")
    pg.wait_for_timeout(120)
    s = snap(pg)
    fire = {"present": False}
    for c in s.get("ctrls") or []:
        if c["act"] == "flow-fire":
            fire = c
    steps.append({"step": "running-saw", "saw": s["panelText"], "fire": fire})
    fired = 0
    for _ in range(fire_taps):
        # 每点一次都重新取（render 会换掉节点）
        st = snap(pg)
        fbtn = [c for c in (st.get("ctrls") or []) if c["act"] == "flow-fire"]
        if not fbtn or fbtn[0]["disabled"]:
            break
        r = tap_sel(pg, "[data-flow-fire]", "添一把火")
        fire_after = snap(pg)
        ftext = [c.get("text", "") for c in (fire_after.get("ctrls") or []) if c["act"] == "flow-fire"]
        steps.append({"step": f"fire:{fired+1}", "tap": r, "btnText": ftext[:1], "saw": fire_after["panelText"]})
        fired += 1
        pg.wait_for_timeout(80)
    # 等自动开完
    wait_act(pg, "evening", timeout=max(9000, run_speed + 4000))
    pg.wait_for_timeout(250)
    s = snap(pg)
    steps.append({"step": "evening-saw", "saw": s["panelText"], "voices": s["voices"], "headline": s["headline"]})
    r = tap_sel(pg, "button:has-text('收下晚报')", "收下晚报")
    wait_act(pg, "morning")
    pg.wait_for_timeout(250)
    s2 = snap(pg)
    steps.append({"step": "next-morning", "saw": s2["panelText"], "day": s2.get("day")})
    ops = pg.evaluate("window.__mb85Ops.slice()")
    return {
        "steps": steps, "ops": ops, "fired": fired, "dayBefore": before_day,
        "dayAfter": s2.get("day", 0), "arm": s2.get("arm", ""),
    }


def run_default(browser, base: str, C: Checks | None, evid: dict) -> bool:
    """默认（不带参数）→ 晨报 → 默认三件 + 教练 → 素人 3 步 → 无横溢。返回 a_default_daily 是否绿。"""
    ok_a = False
    ctx, pg = fresh_ctx(browser)
    page_errors: list[str] = []
    pg.on("pageerror", lambda e: page_errors.append(str(e)))
    try:
        url = url_with(base, runspeed=str(RUN_SPEED))
        pg.goto(url, wait_until="load", timeout=30000)
        pg.wait_for_function(
            "()=>!!document.querySelector('.sitecard')||!!document.querySelector('[data-flow=\"daily\"]')||!!document.querySelector('#hud')",
            timeout=25000,
        )
        had_site = pg.locator(".sitecard").count() > 0
        if had_site:
            js_click(pg, '[data-site="alley"]')
            pg.wait_for_timeout(200)
            js_click(pg, "[data-chips] .chip")
            pg.wait_for_timeout(200)
            pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=10000)
            js_click(pg, "[data-open]")
        try:
            pg.wait_for_selector('[data-flow="daily"]', timeout=12000)
            wait_act(pg, "morning", timeout=10000)
            ok_a = True
        except Exception:  # noqa: BLE001
            ok_a = False
        pg.wait_for_timeout(400)
        s = snap(pg)
        evid["default_url"] = url
        evid["default_morning"] = {k: s.get(k) for k in ("act", "day", "arm", "ranges", "defaults", "ctrls", "docSW", "iw", "clipped", "minFont")}
        if C is not None:
            C.add(
                "a_default_daily",
                ok_a and s.get("act") == "morning" and s.get("day") == 1 and not s.get("missing") and s.get("hud", {}).get("openpill", 0) == 0,
                f"url={url} site={had_site} act={s.get('act')} day={s.get('day')} arm={s.get('arm')} openpill={s.get('hud', {}).get('openpill')}",
            )
        if not ok_a:
            return False
        png(pg, "360x800-morning")
        # b: 默认三件卡
        dd = s.get("defaults") or {}
        rows = {r["k"]: r for r in dd.get("rows", [])}
        rows_ok = (
            dd.get("visible") and len(rows) == 3
            and all(r.get("visible") and r.get("text") for r in rows.values())
            and "10" in rows.get("price", {}).get("text", "")
            and "酸笋" in rows.get("toppings", {}).get("text", "")
            and "豆豉" in rows.get("toppings", {}).get("text", "")
        )
        ranges_ok = s.get("ranges", -1) == 0
        coach_link = (dd.get("links") or [{}])[0]
        coach_ok = bool(coach_link.get("act") == "flow-coach" and coach_link.get("hit") and coach_link.get("w", 0) >= 43.95 and coach_link.get("h", 0) >= 43.95)
        if C is not None:
            C.add(
                "b_defaults_card",
                bool(rows_ok and ranges_ok and coach_ok),
                f"ranges={s.get('ranges')} rows={[(r['k'], r['text'][:18]) for r in dd.get('rows', [])]} coach={coach_link}",
            )
        # c: 教练一键
        before_score = int(dd.get("score") or 0)
        r = tap_sel(pg, "[data-flow-coach]", "跟教练调")
        pg.wait_for_timeout(450)
        s2 = snap(pg)
        dd2 = s2.get("defaults") or {}
        after_score = int(dd2.get("score") or 0)
        taste = next((x for x in dd2.get("rows", []) if x["k"] == "taste"), {})
        coached = (before_score < 70 and after_score >= 70 and "70" in taste.get("text", "") and "够" in taste.get("text", ""))
        png(pg, "360x800-coached")
        evid["coach"] = {"before": before_score, "after": after_score, "tasteText": taste.get("text", ""), "tap": r}
        if C is not None:
            C.add("c_coach", coached, f"before={before_score} after={after_score} taste=「{taste.get('text', '')[:40]}」")
        # d: 素人 3 步
        walk = walk_one_day(pg, RUN_SPEED, fire_taps=0)
        solo = {
            "url": url, "viewport": "360x800", "hadSetup": had_site, "arm": walk.get("arm"),
            "dayBefore": walk.get("dayBefore"), "dayAfter": walk.get("dayAfter"),
            "ops": walk.get("ops"), "steps": walk.get("steps"),
        }
        EVID.mkdir(parents=True, exist_ok=True)
        (EVID / "solo-walk.json").write_text(json.dumps(solo, ensure_ascii=False, indent=2), encoding="utf-8")
        ops_flat = [x for x in walk.get("ops", [])]
        must = sum(1 for x in ops_flat if x in CORE)
        total = len(ops_flat)
        evid["solo"] = {"must": must, "total": total, "ops": ops_flat, "dayBefore": walk.get("dayBefore"), "dayAfter": walk.get("dayAfter")}
        if C is not None:
            C.add(
                "d_solo_walk",
                must == 3 and total <= 5 and walk.get("dayAfter") == walk.get("dayBefore", 0) + 1,
                f"must={must} total={total} ops={ops_flat} day {walk.get('dayBefore')}→{walk.get('dayAfter')}",
            )
        # e: 360×800 三幕布局（晨报、选牌、晚报）：无横溢/裁字/小字 + 主控 ≥44 命中
        s_morn = snap(pg)
        bad = layout_bad(s_morn) + ctrl_bad(s_morn, KEY_ACTS)
        # 走一遍选牌/晚报再看布局
        ranger_bad: list[str] = []
        r = tap_sel(pg, "button:has-text('看今天的牌')", "看今天的牌")
        wait_act(pg, "cards")
        pg.wait_for_timeout(150)
        sc = snap(pg)
        bad += layout_bad(sc)
        bad += ctrl_bad(sc, {"flow-pick-card"})
        png(pg, "360x800-cards")
        tap_sel(pg, "button.daily-card", "第一张牌")
        wait_act(pg, "running")
        pg.wait_for_timeout(120)
        sr = snap(pg)
        bad += layout_bad(sr)
        png(pg, "360x800-running")
        fire_txt = next((c.get("text", "") for c in (sr.get("ctrls") or []) if c["act"] == "flow-fire"), "")
        wait_act(pg, "evening", timeout=RUN_SPEED + 6000)
        pg.wait_for_timeout(250)
        se = snap(pg)
        bad += layout_bad(se)
        bad += ctrl_bad(se, {"flow-next-day"})
        png(pg, "360x800-evening")
        tap_sel(pg, "button:has-text('收下晚报')", "收下晚报")
        wait_act(pg, "morning")
        pg.wait_for_timeout(250)
        evid["layout_360"] = {"bad": bad, "minFont": min(s_morn.get("minFont", 99), sc.get("minFont", 99), se.get("minFont", 99))}
        if C is not None:
            C.add("e_no_overflow_360", not bad, f"bad={bad[:6]} minFont={evid['layout_360']['minFont']} fire=「{fire_txt}」")

        # i: classic 模式
        pg.goto(url_with(base, mode="classic", runspeed=str(RUN_SPEED)), wait_until="load", timeout=30000)
        pg.wait_for_selector("#hud [data-openpill]", timeout=15000)
        pg.wait_for_timeout(500)
        cl = pg.evaluate(
            "()=>({openpill: document.querySelectorAll('#hud [data-openpill]').length, flow: document.querySelectorAll('[data-flow]').length, prefs: !!document.querySelector('[data-prefs]'), hud: !!document.querySelector('#hud')})"
        )
        png(pg, "360x800-classic")
        i_bad: list[str] = []
        if cl["openpill"] < 1:
            i_bad.append("no openpill")
        if cl["flow"] != 0:
            i_bad.append(f"flow={cl['flow']}")
        if not cl["prefs"]:
            i_bad.append("no prefs button")
        # 设置里的「交给阿莫」
        js_click(pg, "[data-prefs]")
        pg.wait_for_selector(".prefmodal [data-hand-amo]", timeout=6000)
        pg.wait_for_timeout(250)
        amo = pg.evaluate(
            "()=>{const e=document.querySelector('.prefmodal [data-hand-amo]'); if(!e)return null; const r=e.getBoundingClientRect(); const h=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2); return {w:+r.width.toFixed(1), h:+r.height.toFixed(1), hit:!!h&&(h===e||e.contains(h)), text:(e.innerText||'').trim()};}"
        )
        png(pg, "360x800-classic-prefs")
        if not (amo and amo["hit"] and amo["w"] >= 43.95 and amo["h"] >= 43.95):
            i_bad.append(f"hand-amo {amo}")
        tap_sel(pg, ".prefmodal [data-hand-amo]", "交给阿莫")
        try:
            pg.wait_for_selector('[data-flow="daily"]', timeout=12000)
            wait_act(pg, "morning", timeout=10000)
        except Exception:  # noqa: BLE001
            i_bad.append("hand-amo did not return to daily")
        pg.wait_for_timeout(350)
        s_back = snap(pg)
        # daily 的「自己看店」
        if not s_back.get("missing") and s_back.get("act") == "morning":
            tap_sel(pg, '[data-flow-effort="classic"]', "自己看店")
            try:
                pg.wait_for_selector("#hud [data-openpill]", timeout=12000)
                pg.wait_for_timeout(400)
            except Exception:  # noqa: BLE001
                i_bad.append("effort-classic did not land classic")
            cl2 = pg.evaluate("()=>({mode: new URLSearchParams(location.search).get('mode'), flow: document.querySelectorAll('[data-flow]').length, openpill: document.querySelectorAll('#hud [data-openpill]').length})")
            if cl2["mode"] != "classic":
                i_bad.append(f"mode={cl2['mode']}")
            if cl2["flow"] != 0:
                i_bad.append(f"classic flow={cl2['flow']}")
        else:
            i_bad.append("not morning after hand-amo")
        evid["classic"] = {"classic": cl, "amo": amo, "back": {k: s_back.get(k) for k in ("act", "day", "arm")}, "bad": i_bad}
        if C is not None:
            C.add("i_classic_mode", not i_bad, f"classic={cl} amo={amo} bad={i_bad[:5]}")

        # j: 改名 + 模板跟随（回到 daily 晨报）
        pg.goto(url_with(base, runspeed=str(RUN_SPEED)), wait_until="load", timeout=30000)
        try:
            pg.wait_for_selector('[data-flow="daily"]', timeout=12000)
            wait_act(pg, "morning", timeout=10000)
            pg.wait_for_timeout(350)
        except Exception:  # noqa: BLE001
            pass
        j_bad: list[str] = []
        # 先设「阿明」（走真改名入口）
        if pg.locator("[data-flow-rename]").count() > 0:
            tap_sel(pg, "[data-flow-rename]", "改名")
            pg.wait_for_selector("[data-flow-ai-name]", timeout=4000)
            pg.fill("[data-flow-ai-name]", "阿明")
            tap_sel(pg, "[data-flow-ai-name-save]", "保存店长名")
            pg.wait_for_timeout(600)
        else:
            j_bad.append("no rename entry")
        s_n = snap(pg)
        if "阿明" not in s_n.get("greet", "") or "阿莫" in s_n.get("greet", ""):
            j_bad.append(f"morning greet 「{s_n.get('greet', '')[:30]}」")
        png(pg, "360x800-rename-morning")
        # 走一天到晚报
        tap_sel(pg, "button:has-text('看今天的牌')", "看今天的牌")
        wait_act(pg, "cards")
        pg.wait_for_timeout(150)
        sc2 = snap(pg)
        why = "".join(v["text"] for v in sc2.get("voices", []) if v.get("v") == "card-why")
        if "阿明" not in why:
            j_bad.append("card-why no name")
        tap_sel(pg, "button.daily-card", "第一张牌")
        wait_act(pg, "running")
        wait_act(pg, "evening", timeout=RUN_SPEED + 6000)
        pg.wait_for_timeout(300)
        se2 = snap(pg)
        eve_txt = json.dumps(se2.get("voices", []) + [{"v": "headline", "text": se2.get("headline", "")}], ensure_ascii=False)
        if "阿明" not in eve_txt or "阿莫" in eve_txt:
            j_bad.append("evening voice missing name or has 阿莫")
        png(pg, "360x800-rename-evening")
        tap_sel(pg, "button:has-text('收下晚报')", "收下晚报")
        wait_act(pg, "morning")
        pg.wait_for_timeout(300)
        # 1 字 / 5 字回落
        for bad_name in ("明", "阿明大厨子"):
            tap_sel(pg, "[data-flow-rename]", "改名")
            pg.wait_for_selector("[data-flow-ai-name]", timeout=4000)
            if len(bad_name) > 4:
                # 输入框有 maxlength=4；这里绕过长度限制，专门验 setAiName 的 5 字回落
                pg.evaluate("()=>{const i=document.querySelector('[data-flow-ai-name]'); if(i) i.removeAttribute('maxlength');}")
            pg.fill("[data-flow-ai-name]", bad_name)
            tap_sel(pg, "[data-flow-ai-name-save]", "保存店长名")
            pg.wait_for_timeout(500)
            s_b = snap(pg)
            if s_b.get("nameLS") is not None and s_b.get("nameLS") != "":
                j_bad.append(f"nameLS after {bad_name}={s_b.get('nameLS')}")
            if "阿莫" not in s_b.get("greet", ""):
                j_bad.append(f"fallback greet 「{s_b.get('greet', '')[:20]}」")
        evid["rename"] = {"bad": j_bad, "nameLS": snap(pg).get("nameLS")}
        if C is not None:
            C.add("j_rename", not j_bad, f"bad={j_bad[:6]}")

        evid["pageerrors_default"] = page_errors[:5]
        evid["__page_errors"] = page_errors
        return ok_a
    except Exception as exc:  # noqa: BLE001
        traceback.print_exc()
        if C is not None:
            C.add("run_default_crashed", False, repr(exc))
        return ok_a
    finally:
        ctx.close()


def run_arm(browser, base: str, arm: str, C: Checks | None, evid: dict) -> bool:
    ok = False
    ctx, pg = fresh_ctx(browser)
    page_errors: list[str] = []
    pg.on("pageerror", lambda e: page_errors.append(str(e)))
    try:
        url = url_with(base, arm=arm, runspeed=str(SLOW_RUN))
        enter_setup(pg, url)
        s = snap(pg)
        ls_arm = s.get("armLS")
        expected_txt = {"A": "不添火", "B": "还剩 2 次", "C": "还剩 3 次"}[arm]
        want_fire = {"A": 0, "B": 2, "C": 3}[arm]
        cap_total = 3 + want_fire
        # 走一步到 running 看 fire 按钮（不点）
        pg.evaluate(LOG_INIT)
        r1 = tap_sel(pg, "button:has-text('看今天的牌')", "看今天的牌")
        wait_act(pg, "cards")
        pg.wait_for_timeout(120)
        tap_sel(pg, "button.daily-card", "第一张牌")
        wait_act(pg, "running")
        pg.wait_for_timeout(120)
        sr = snap(pg)
        fire = next((c for c in (sr.get("ctrls") or []) if c["act"] == "flow-fire"), None)
        fire_txt = fire.get("text", "") if fire else ""
        if arm == "A":
            fire_ok = bool(fire and fire.get("disabled") and "不添火" in fire_txt)
        else:
            fire_ok = bool(fire and not fire.get("disabled") and expected_txt in fire_txt)
        if arm in ("B", "C"):
            # 点「添一把火」到 disabled 或 无火可添
            taps = 0
            while taps < want_fire:
                st = snap(pg)
                fb = next((c for c in (st.get("ctrls") or []) if c["act"] == "flow-fire"), None)
                if not fb or fb.get("disabled"):
                    break
                tap_sel(pg, "[data-flow-fire]", "添一把火")
                taps += 1
                pg.wait_for_timeout(60)
            # 到 evening 后收晚报
            wait_act(pg, "evening", timeout=SLOW_RUN + 6000)
            pg.wait_for_timeout(250)
            tap_sel(pg, "button:has-text('收下晚报')", "收下晚报")
            wait_act(pg, "morning")
            pg.wait_for_timeout(250)
            ops = pg.evaluate("window.__mb85Ops.slice()")
            must = sum(1 for x in ops if x in CORE)
            total = len(ops)
            fire_calls = sum(1 for x in ops if x == "flow-fire")
            ok = bool(fire_ok and ls_arm == arm and sr.get("arm") == arm and must == 3 and total <= cap_total and fire_calls <= want_fire)
            if C is not None:
                C.add(
                    f"{'g' if arm == 'B' else 'h'}_arm{arm}",
                    ok, f"arm={sr.get('arm')} ls={ls_arm} fire=「{fire_txt[:24]}」fireTaps={fire_calls} must={must} total={total} cap={cap_total}",
                )
            # 持久化：不带 arm 参数重开 → 仍是这一臂
            pg.goto(url_with(base, runspeed=str(RUN_SPEED)), wait_until="load", timeout=30000)
            pg.wait_for_selector('[data-flow="daily"]', timeout=12000)
            wait_act(pg, "morning", timeout=10000)
            pg.wait_for_timeout(300)
            s2 = snap(pg)
            persist_ok = s2.get("arm") == arm and s2.get("armLS") == arm
            if C is not None:
                C.add(f"{'g' if arm == 'B' else 'h'}_arm{arm}_persist", persist_ok, f"reload no arm → arm={s2.get('arm')} ls={s2.get('armLS')}")
            evid[f"arm{arm}"] = {"fire": fire, "fireTxt": fire_txt, "ops": ops, "total": total, "must": must, "persist": persist_ok}
            return ok
        else:
            # A 臂：一天只看三下，总=3
            wait_act(pg, "evening", timeout=SLOW_RUN + 6000)
            pg.wait_for_timeout(200)
            tap_sel(pg, "button:has-text('收下晚报')", "收下晚报")
            wait_act(pg, "morning")
            pg.wait_for_timeout(250)
            ops = pg.evaluate("window.__mb85Ops.slice()")
            total = len(ops)
            must = sum(1 for x in ops if x in CORE)
            ok = bool(fire_ok and ls_arm == "A" and sr.get("arm") == "A" and total == 3 and must == 3)
            if C is not None:
                C.add("f_armA", ok, f"arm={sr.get('arm')} ls={ls_arm} fire=「{fire_txt[:24]}」ops={ops} total={total}")
            pg.goto(url_with(base, runspeed=str(RUN_SPEED)), wait_until="load", timeout=30000)
            pg.wait_for_selector('[data-flow="daily"]', timeout=12000)
            wait_act(pg, "morning", timeout=10000)
            pg.wait_for_timeout(300)
            s2 = snap(pg)
            if C is not None:
                C.add("f_armA_persist", s2.get("arm") == "A" and s2.get("armLS") == "A", f"reload no arm → arm={s2.get('arm')} ls={s2.get('armLS')}")
            evid["armA"] = {"fire": fire, "fireTxt": fire_txt, "ops": ops, "total": total}
            return ok
    except Exception as exc:  # noqa: BLE001
        traceback.print_exc()
        if C is not None:
            C.add(f"arm{arm}_crashed", False, repr(exc))
        return False
    finally:
        evid.setdefault("__page_errors_arms", []).extend(page_errors)
        ctx.close()


def run_viewport_long(browser, base: str, w: int, h: int, evid: dict) -> list[str]:
    """375×667 强制最长合法晨报/晚报文案（route /daily）：
    页脚两枚链接与主 CTA 仍在视口内可点、三件卡可见、正文卡可纵向滚（滚到底能滚到头）且不横向溢出。"""
    bad: list[str] = []
    ctx, pg = fresh_ctx(browser, w, h)
    ctx.route("**/daily", long_text_handler)
    try:
        enter_setup(pg, url_with(base, runspeed=str(RUN_SPEED)))
        try:
            pg.wait_for_function(
                "()=>{const e=document.querySelector('[data-ai-voice=\"morning-greet\"]'); return !!e && (e.innerText||'').length >= 30}",
                timeout=6000,
            )
        except Exception:  # noqa: BLE001
            bad.append("long morning text not applied")
        pg.wait_for_timeout(250)
        s = snap(pg)
        bad += [f"long:{x}" for x in layout_bad(s) + footer_bad(s) + ctrl_bad(s, KEY_ACTS)]
        dd = s.get("defaults") or {}
        if not dd.get("visible") or len(dd.get("rows", [])) != 3:
            bad.append("long:defaults card not visible/3 rows")
        st = pg.evaluate(
            "()=>{const a=document.querySelector('.daily-ai-card'); if(!a) return null;"
            " const max=a.scrollHeight-a.clientHeight; a.scrollTop=a.scrollHeight;"
            " return {max, st:a.scrollTop};}"
        )
        if st and st.get("max", 0) > 1 and st.get("st", 0) < 1:
            bad.append(f"long:ai card cannot scroll max={st.get('max')} st={st.get('st')}")
        pg.evaluate("()=>{const a=document.querySelector('.daily-ai-card'); if(a) a.scrollTop=0;}")
        png(pg, f"{w}x{h}-morning-long")
        tap_sel(pg, "button:has-text('看今天的牌')", "看今天的牌")
        wait_act(pg, "cards")
        pg.wait_for_timeout(150)
        tap_sel(pg, "button.daily-card", "第一张牌")
        wait_act(pg, "running")
        wait_act(pg, "evening", timeout=14000)
        pg.wait_for_timeout(500)
        se = snap(pg)
        bad += [f"long-evening:{x}" for x in layout_bad(se) + footer_bad(se) + ctrl_bad(se, {"flow-next-day"})]
        if se.get("act") != "evening":
            bad.append(f"long-evening:act={se.get('act')}")
        png(pg, f"{w}x{h}-evening-long")
        evid[f"viewport_{w}x{h}_long"] = {
            "bad": bad, "greet": (s.get("greet") or "")[:60], "aiScroll": s.get("aiScroll"),
            "more": s.get("more"), "innerH": s.get("innerH"), "scrollTest": st,
        }
    except Exception as exc:  # noqa: BLE001
        traceback.print_exc()
        bad.append("long scenario crash " + repr(exc))
    finally:
        ctx.close()
    return bad


def run_viewport(browser, base: str, w: int, h: int, C: Checks, evid: dict) -> None:
    ctx, pg = fresh_ctx(browser, w, h)
    try:
        url = url_with(base, runspeed=str(RUN_SPEED))
        enter_setup(pg, url)
        pg.wait_for_timeout(400)
        s = snap(pg)
        bad = layout_bad(s)
        dd = s.get("defaults") or {}
        links = dd.get("links") or []
        coach_ok = bool(links and links[0].get("hit") and links[0].get("w", 0) >= 43.95 and links[0].get("h", 0) >= 43.95)
        if not dd.get("visible") or len(dd.get("rows", [])) != 3:
            bad.append("defaults card not visible/3 rows")
        if not coach_ok:
            bad.append(f"coach link {links[:1]}")
        bad += ctrl_bad(s, KEY_ACTS)
        bad += footer_bad(s)
        png(pg, f"{w}x{h}-morning")
        # 选牌幕也查一遍
        tap_sel(pg, "button:has-text('看今天的牌')", "看今天的牌")
        wait_act(pg, "cards")
        pg.wait_for_timeout(150)
        sc = snap(pg)
        bad += layout_bad(sc)
        bad += ctrl_bad(sc, {"flow-pick-card"})
        if w == 375:
            png(pg, f"{w}x{h}-cards")
        if (w, h) == (375, 667):
            bad += run_viewport_long(browser, base, w, h, evid)
        evid[f"viewport_{w}x{h}"] = {"bad": bad, "minFont": s.get("minFont"), "docSW": s.get("docSW"), "iw": s.get("iw"), "rootSW": s.get("rootSW"), "rootCW": s.get("rootCW")}
        C.add(f"k_viewport_{w}x{h}", not bad, f"bad={bad[:5]} docSW={s.get('docSW')} iw={s.get('iw')} minFont={s.get('minFont')}")
    except Exception as exc:  # noqa: BLE001
        traceback.print_exc()
        C.add(f"k_viewport_{w}x{h}", False, repr(exc))
    finally:
        ctx.close()


def normal(browser, base: str) -> int:
    C = Checks()
    evid: dict = {}
    t0 = time.time()
    evid["url"] = base
    try:
        ok_a = run_default(browser, base, C, evid)
        if ok_a:
            run_arm(browser, base, "A", C, evid)
            run_arm(browser, base, "B", C, evid)
            run_arm(browser, base, "C", C, evid)
        else:
            C.add("arms_skipped", False, "default daily 未落 → 臂测试跳过")
        for (w, h) in ((360, 800), (375, 667), (390, 844)):
            run_viewport(browser, base, w, h, C, evid)
    except Exception as exc:  # noqa: BLE001
        traceback.print_exc()
        C.add("probe_crashed", False, repr(exc))
    page_errors = evid.pop("__page_errors", []) + evid.pop("__page_errors_arms", [])
    C.add("l_pageerrors", not page_errors, f"pageerrors={page_errors[:3]}")
    all_ok = bool(C.rows) and all(r["ok"] for r in C.rows)
    payload = {
        "url": base, "ok": all_ok, "elapsed_ms": round((time.time() - t0) * 1000),
        "rows": C.rows, "pageerrors": page_errors[:5], "evidence": evid,
    }
    EVID.mkdir(parents=True, exist_ok=True)
    Path(EVID / "mb85-probe.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(("ALL OK " if all_ok else "SOME RED ") + f"{sum(1 for r in C.rows if r['ok'])}/{len(C.rows)} → {EVID / 'mb85-probe.json'}", flush=True)
    return 0 if all_ok else 1


def mutate(browser, base: str, kind: str) -> int:
    """红样：route 改 dev 模块 → 对应判据必须红。"""
    layout_reps: list[tuple[str, str]] = []
    if kind == "default-classic":
        pat, old, new = "**/src/flow/mode.ts*", 'export const DEFAULT_MODE = "daily";', 'export const DEFAULT_MODE = "classic";'
    elif kind == "layout":
        pat = "**/src/flow/shell.css*"
        old = new = ""
        layout_reps = [
            ("overflow-y: auto;\r\n  overscroll-behavior: contain;", "overflow-y: visible;\r\n  overscroll-behavior: contain;"),
            ("max-height: 100%;\r\n  min-height: 0;", "max-height: none;\r\n  min-height: 0;"),
        ]
    else:
        pat, old, new = "**/src/flow/experiment.ts*", "\tC: 3\n", "\tC: 0\n"

    def handler(route):
        try:
            resp = route.fetch()
            body = resp.text()
            if kind == "layout":
                changed = False
                for o, n in layout_reps:
                    if o in body:
                        body = body.replace(o, n, 1)
                        changed = True
                if not changed:
                    route.fulfill(response=resp)
                    return
                # shell.css 在 dev 里是 <link rel=stylesheet> 直接拉的 text/css，不是 JS 模块：保留原响应头
                route.fulfill(response=resp, body=body)
                return
            if old not in body:
                route.fulfill(response=resp)
                return
            route.fulfill(status=200, content_type="text/javascript; charset=utf-8", body=body.replace(old, new, 1))
        except Exception as exc:  # noqa: BLE001
            try:
                route.abort()
            except Exception:  # noqa: BLE001
                pass
            print("mutate handler error:", exc, flush=True)

    red = False
    detail = ""
    if kind == "default-classic":
        ctx = browser.new_context(viewport={"width": 360, "height": 800}, is_mobile=True, has_touch=True, device_scale_factor=1, locale="zh-CN")
        ctx.route(pat, handler)
        pg = ctx.new_page()
        try:
            pg.goto(url_with(base, runspeed=str(RUN_SPEED)), wait_until="load", timeout=30000)
            pg.wait_for_timeout(2500)
            has_daily = pg.evaluate("()=>!!document.querySelector('[data-flow=\"daily\"]')")
            has_hud = pg.evaluate("()=>!!document.querySelector('#hud')||!!document.querySelector('.sitecard')")
            red = (not has_daily) and has_hud
            detail = f"default(no params) under DEFAULT_MODE=classic → has_daily={has_daily} has_old_hud_or_site={has_hud}"
        finally:
            ctx.close()
    elif kind == "layout":
        ctx = browser.new_context(viewport={"width": 375, "height": 667}, is_mobile=True, has_touch=True, device_scale_factor=1, locale="zh-CN")
        ctx.route(pat, handler)
        ctx.route("**/daily", long_text_handler)
        pg = ctx.new_page()
        try:
            enter_setup(pg, url_with(base, runspeed=str(RUN_SPEED)))
            pg.wait_for_timeout(700)
            s = snap(pg)
            fb = footer_bad(s)
            red = bool(fb)
            detail = f"layout broken (max-height:none + overflow visible) at 375×667 long morning → footer_bad={fb[:4]} more={s.get('more')} ih={s.get('innerH')}"
        finally:
            ctx.close()
    else:
        ctx = browser.new_context(viewport={"width": 360, "height": 800}, is_mobile=True, has_touch=True, device_scale_factor=1, locale="zh-CN")
        ctx.route(pat, handler)
        pg = ctx.new_page()
        try:
            enter_setup(pg, url_with(base, arm="C", runspeed=str(SLOW_RUN)))
            pg.evaluate(LOG_INIT)
            tap_sel(pg, "button:has-text('看今天的牌')", "看今天的牌")
            wait_act(pg, "cards")
            pg.wait_for_timeout(120)
            tap_sel(pg, "button.daily-card", "第一张牌")
            wait_act(pg, "running")
            pg.wait_for_timeout(120)
            sr = snap(pg)
            fire = next((c for c in (sr.get("ctrls") or []) if c["act"] == "flow-fire"), None)
            ftxt = fire.get("text", "") if fire else ""
            ok_c = bool(fire and not fire.get("disabled") and "还剩 3 次" in ftxt)
            red = not ok_c
            detail = f"arm=C with ARM_FIRE_MAX.C=0 → fire=「{ftxt}」disabled={fire.get('disabled') if fire else None} ok_c={ok_c}"
        finally:
            ctx.close()
    EVID.mkdir(parents=True, exist_ok=True)
    out = EVID / f"mb85-mutate-{kind}.txt"
    out.write_text(("RED OK " if red else "NOT RED ") + detail + "\n", encoding="utf-8")
    print(("RED OK " if red else "NOT RED ") + kind + " · " + detail, flush=True)
    return 0 if red else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--mutate", choices=["default-classic", "arm", "layout"])
    args = ap.parse_args()
    probe_watchdog.arm("mb85")
    base = args.url.rstrip("/") + "/"
    if not dev_guard.serves_source(base, "resolveMode", "/src/flow/mode.ts", 20000):
        print("needs_dev_server：本探针要 Vite dev（npx vite --port 4251 --strictPort / --host 127.0.0.1），当前不是 dev：%s" % base, flush=True)
        return 2
    EVID.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            if args.mutate:
                return mutate(browser, base, args.mutate)
            return normal(browser, base)
        finally:
            browser.close()


if __name__ == "__main__":
    raise SystemExit(main())
