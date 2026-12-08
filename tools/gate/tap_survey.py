# -*- coding: utf-8 -*-
"""批 MB11′（P801 + P802）：**可重复**的「点得中」普查工具。

批 MB10′ 那次普查是一次性量尺（`game/.tmp_mb10_survey.py`，跑完就删），留下两个缺口：
- **P802**：它按 44×44 一刀切，与探针的两层口径（触屏 44×28 / 鼠标 24×24）不一致；
- **P801**：它的 `dayreport` 视图一直没跑出数据（`×16` 只等了 24 秒，而一天要 8–9 秒**且要先点「开门营业」**，
  那次连门都没开）。

这个工具把普查变成仓库的一部分：

1. **口径只有一处**：`from tap_floor import TOUCH_FLOOR, FINE_FLOOR, violations`（P802）；
2. **六个视图**：`guide` / `hud` / `prefs` / `shop` / `recipe` / `dayreport`；
3. **`dayreport` 是真跑出来的**：点 `.pill`（开门营业）→ 点 `[data-speed="16"]` → 等
   `window.__laoyou.state.dayReport` 出现（本机实测 8–9 秒），再量打烊单那一屏（P801）；
   等不到就退化成合成状态，但会打上 `synthetic: true`，**判据里不许把它当真的**；
4. **长页要扫**：店铺页约 17,000 CSS px、配方左列 4,000+，只看首屏等于没量；
   每个视图滚到底再退回顶部，步数有上限（默认 8）；
5. 读数落 JSON，退出码：`0` 全过 / `2` 有视图不达标 / `3` dayreport 缺数据 / `4` 有页面错。

用法：

    python -X utf8 tools/gate/tap_survey.py --url http://localhost:4246/ --tag build
    python -X utf8 tools/gate/tap_survey.py --views hud,shop                 # 只量两屏（快）
    python -X utf8 tools/gate/tap_survey.py --no-speed                       # 故意不开门（判别力用）
    python -X utf8 tools/gate/tap_survey.py --inject ".pane button{min-height:0!important}"

产物：`game/data/evidence/<slug>/<tag>/survey-<viewport>.json`（`--out-dir` 可改）。
"""
import argparse
import io
import json
import os
import re
import sys
import time

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from tap_floor import FINE_FLOOR, TOUCH_FLOOR, violations  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
GAME = os.path.join(ROOT, "game")

VIEWS = ("guide", "hud", "prefs", "shop", "recipe", "dayreport",
         "events", "ledger", "collection", "contest")

# 批 MB13′（P818）：账本 / 图鉴 / 赛事三屏都在**同一个面板容器**里，靠页签切；
# 事件弹窗是独立的一层（`.modal.eventmodal`），由 `state.events.pending` 驱动。
PANE_VIEWS = ("ledger", "collection", "contest")

# 批 MB14′（P828）：事件 id **从数据源读**，不再手写。
# 手写那份只有 8 个，其中 `bamboo_shortage` / `street_repair` 在仓库里根本不存在
# （`game/src/data/events.ts` 里没有这两个 id）——「事件屏只量了一个弹窗」这件事
# 被两个死 id 掩盖了。事件表现在有 32 条，任何手写清单都会继续烂掉。
EVENTS_SRC = os.path.join(ROOT, "game", "src", "data", "events.ts")


def event_ids(path=EVENTS_SRC):
    """从 `events.ts` 抠出全部事件 id（形如 `id: "bamboo_press",`）。"""
    with io.open(path, encoding="utf-8") as f:
        return tuple(re.findall(r'^\s*id:\s*"([a-z0-9_]+)"', f.read(), re.M))


# 事件屏的**范围**：弹窗自己的内容框，不含弹窗背后的 HUD。
# 旧版跟别的屏共用 document 全量采集 ⇒ 375 档「事件屏 24 枚」里有 21 枚是背后的 HUD，
# 真正属于事件弹窗的只有 2–3 枚选项按钮（`[data-evt-choice]`）。
EVENT_SCOPE = ".eventmodal:not([hidden]) .eventbox"
EVENT_CHOICES = "[data-evt-choice]"          # 选项按钮（事件屏唯一一类可点元素）
EVENT_STEPS = 24                             # 一步 0.85 个容器高，最多 24 步
# 事件弹窗里**没有**关闭控件（`hud.ts` 的 `.eventmodal` 模板里没有 `.mclose`）；
# 这里把它当成一条要报出来的事实，而不是假装置到了一条。
EVENT_CLOSE_SEL = '[data-close], [data-evt-close], [data-prefs-close], .mclose, [aria-label*="关闭"]'

# 批 MB12′（P809）：普查的**范围声明** + 一句能把它验掉的断言。
# 本作没有 Shadow DOM、没有 iframe、没有跨域子文档，`document.querySelectorAll` 采的就是全部；
# 哪天引入了（第三方控件、嵌入视频），这一步当场 exit 5 —— 而不是让普查安静漏掉它们、
# 再让人把「0 不达标」当成结论。
SURVEY_SCOPE_NOTE = ("普查范围：主文档（含打开中的 .modal / .pane / .prefbox / .daybox / .eventbox），"
                     "不含 Shadow DOM 与 iframe；两者必须为 0，否则 exit 5。")

SCOPE = r"""
() => {
  let shadow = 0;
  for (const el of document.querySelectorAll('*')) if (el.shadowRoot) shadow += 1;
  return { shadowHosts: shadow, iframes: document.querySelectorAll('iframe').length };
}
"""
VIEWPORT_TAGS = (  # (tag, w, h, touch)
    ("393x852", 393, 852, True),
    ("375x667", 375, 667, True),
    ("320x640", 320, 640, True),
    ("1440x900", 1440, 900, False),
)

# 与 tap_floor.COLLECT 同一批选择器（这里单独一份是为了「先滚到顶再采」这个包装，
# 选择器本体不复制：直接从 tap_floor 取）。
from tap_floor import COLLECT, SCROLLER, dedupe  # noqa: E402

TOP = r"""
() => {
  const cands = Array.from(document.querySelectorAll('.modalbody, .pane:not([hidden]), .prefbody, .body, .rgrid, .daybody'));
  for (const el of cands) el.scrollTop = 0;
  return cands.length;
}
"""

DAY_STATE = r"""
() => {
  const st = window.__laoyou && window.__laoyou.state;
  return st ? { phase: st.phase, rep: !!st.dayReport, day: st.day } : null;
}
"""

# —— 事件屏专用（批 MB14′ / P828）——————————————————————————————
# 1) 范围过滤：`COLLECT` 会给每个符合选择器的元素打 `data-tap-id`（DOM 序号），
#    这里把**范围内**的 id 取出来，Python 侧按 id 过滤 —— 选择器本体仍然只有
#    `tap_floor.COLLECT` 那一份，不复制第二份。
EVENT_SCOPE_IDS = r"""
(sel) => {
  const root = document.querySelector(sel);
  if (!root) return [];
  return Array.from(root.querySelectorAll('[data-tap-id]')).map(el => el.getAttribute('data-tap-id'));
}
"""

# 2) 弹窗自述：选项枚数、关闭控件枚数、同一时刻整篇文档的可点元素数（对照用）。
EVENT_META = r"""
([sel, closeSel]) => {
  const root = document.querySelector(sel);
  if (!root) return { choices: -1, closeX: -1, inScope: 0, docWide: -1 };
  return {
    choices: root.querySelectorAll('[data-evt-choice]').length,
    closeX: root.querySelectorAll(closeSel).length,
    inScope: root.querySelectorAll('[data-tap-id]').length,
    docWide: document.querySelectorAll('[data-tap-id]').length,
  };
}
"""

# 3) 事件屏的滚动器：只认弹窗自己的那几层（`.eventbox` 没有 max-height/overflow 时
#    它们都不滚，返回 null —— 那就说明「内容一屏放得下」，而不是「滚不动」）。
EVENT_SCROLLER_JS = r"""
(sel) => {
  const root = document.querySelector(sel);
  if (!root) return null;
  const cands = [root].concat(Array.from(root.querySelectorAll('.eventbody, .eventchoices, .eventmodal')));
  const box = cands.map(el => ({ el, r: el.getBoundingClientRect() }))
    .filter(o => o.r.height > 40 && o.el.scrollHeight > o.el.clientHeight + 4)
    .sort((a, b) => b.r.height - a.r.height)[0];
  return box ? box.el : null;
}
"""

EVENT_PUSH = r"""
(sel) => {
  const root = document.querySelector(sel);
  if (!root) return null;
  const cands = [root].concat(Array.from(root.querySelectorAll('.eventbody, .eventchoices, .eventmodal')));
  const box = cands.map(el => ({ el, r: el.getBoundingClientRect() }))
    .filter(o => o.r.height > 40 && o.el.scrollHeight > o.el.clientHeight + 4)
    .sort((a, b) => b.r.height - a.r.height)[0];
  if (!box) return null;
  const el = box.el;
  const step = Math.max(120, Math.round(0.85 * el.clientHeight));
  el.scrollTop = Math.min(el.scrollHeight - el.clientHeight, el.scrollTop + step);
  return el.scrollTop;
}
"""

EVENT_STATUS = r"""
(sel) => {
  const root = document.querySelector(sel);
  if (!root) return null;
  const cands = [root].concat(Array.from(root.querySelectorAll('.eventbody, .eventchoices, .eventmodal')));
  const box = cands.map(el => ({ el, r: el.getBoundingClientRect() }))
    .filter(o => o.r.height > 40 && o.el.scrollHeight > o.el.clientHeight + 4)
    .sort((a, b) => b.r.height - a.r.height)[0];
  if (!box) return { scroller: null, overflow: 0, top: 0, atBottom: true };
  const el = box.el;
  const overflow = el.scrollHeight - el.clientHeight;
  return { scroller: (el.className || '').toString().trim().split(/\s+/)[0] || el.tagName.toLowerCase(),
           overflow: overflow,
           top: Math.round(el.scrollTop),
           atBottom: el.scrollTop + el.clientHeight >= el.scrollHeight - 2 };
}
"""


def open_app(pg, skip_guide=True):
    """开张流程全部走 DOM 点击（WebKit / 固定层下 Playwright 的命中测试会超时）。"""
    pg.goto(URL, wait_until="load")
    pg.wait_for_timeout(800)
    pg.evaluate("() => document.querySelector('[data-site=\"alley\"]').click()")
    pg.wait_for_timeout(250)
    pg.evaluate("() => { const c = document.querySelector('[data-chips] .chip'); if (c) c.click(); }")
    pg.wait_for_timeout(250)
    pg.evaluate("() => document.querySelector('[data-open]').click()")
    pg.wait_for_timeout(700)
    if skip_guide:
        pg.evaluate("() => { const s = document.querySelector('[data-guide-skip]'); if (s) s.click(); }")
        pg.wait_for_timeout(300)


def open_shop(pg):
    pg.evaluate("() => document.querySelector('.pill').click()")   # 开门营业（phase: prep → open）
    pg.wait_for_timeout(400)

def open_event(pg, ids=None):
    """把事件弹窗真的打开：往 `state.events.pending` 里塞一个合法 id 再 refresh。

    事件本来就是随机抽的，普查不能等它自己来 —— 但也不能伪造 DOM：
    塞的是**真的 pending 结构**，走的是产品自己的 `renderEvent`。
    返回实际用上的 id（空字符串表示一个都没打开，那就是失败，调用方要报出来）。
    批 MB14′（P828）：id 清单默认从 `events.ts` 读全量（32 条），不再手写八个。
    """
    js = """
    (ids) => {
      const s = window.__laoyou.state;
      for (const id of ids) {
        s.events.pending = { id, absDay: s.day };
        window.__laoyou.refresh();
        const wrap = document.querySelector('.eventmodal');
        if (wrap && !wrap.hidden) return id;
      }
      return "";
    }
    """
    return pg.evaluate(js, list(ids or event_ids()))


def open_event_one(pg, eid):
    """只开指定那一个事件；打不开返回 False（不静默跳过，调用方要记下来）。"""
    js = """
    (id) => {
      const s = window.__laoyou.state;
      s.events.pending = { id, absDay: s.day };
      window.__laoyou.refresh();
      const wrap = document.querySelector('.eventmodal');
      return !!(wrap && !wrap.hidden);
    }
    """
    return bool(pg.evaluate(js, eid))


def close_event(pg):
    """点第一个选项把事件结算掉（不点的话它会一直挡着后面的视图）。"""
    pg.evaluate("() => { const b = document.querySelector('[data-evt-choice=\"0\"]'); if (b) b.click(); }")
    pg.wait_for_timeout(400)




def scope_bad_of(report):
    """哪些档的普查范围被突破了（出现 iframe 或 Shadow DOM）——为空才是好报告。"""
    return [tag for tag, d in (report.get("viewports") or {}).items()
            if (d.get("scope") or {}).get("iframes") or (d.get("scope") or {}).get("shadowHosts")]


def sweep(pg, steps=8, scope=None, pusher=None):
    """先回到顶部，然后边滚边采。返回去重前的行。

    `scope` 给了就只留**范围内**的行（批 MB14′ / P828）：
    选择器仍是 `tap_floor.COLLECT` 那一份，范围靠 `data-tap-id` 过滤，
    所以「地板的采集口径」和「这一屏量什么」是两件事，互不复制。
    `pusher` 是滚动用的 JS（默认 `tap_floor.SCROLLER`；事件屏传 `EVENT_PUSH`）。
    """
    pg.evaluate(TOP)
    pg.wait_for_timeout(120)
    rows = pg.evaluate(COLLECT)
    push = pusher or SCROLLER
    for _ in range(steps):
        moved = pg.evaluate(push, scope) if pusher else pg.evaluate(push)
        if moved is None:
            break
        pg.wait_for_timeout(160)
        rows += pg.evaluate(COLLECT)
    pg.evaluate(TOP)
    pg.wait_for_timeout(100)
    if scope:
        keep = set(pg.evaluate(EVENT_SCOPE_IDS, scope) or [])
        rows = [r for r in rows if r.get("id") in keep]
    return rows


def measure(pg, name, steps, shot=None, scope=None, pusher=None, extra=None):
    rows = sweep(pg, steps, scope=scope, pusher=pusher)
    if shot:
        pg.screenshot(path=shot)
    # 批 MB12′（P810）：`total` 是**元素**数，不是**采集次数**。
    # 滚动会把同一枚按钮采很多次，用 len(rows) 当枚数会让同一档两次读数差 1–2。
    uniq = dedupe(rows)
    rep = {"view": name, "total": len(uniq), "raw": len(rows), "rows": rows}
    if scope:
        rep["scope"] = scope
    if extra:
        rep.update(extra)
    return rep


def event_scope():
    """当前生效的事件屏范围选择器。

    `none` / `document` / 空串表示**不设范围**（回到旧口径，整篇文档都算）——
    只给判别力用：范围一放开，`total` 应该立刻涨到 `docWide` 那个量级。
    """
    return None if EVENT_SCOPE in ("", "none", "document") else EVENT_SCOPE


def measure_events(pg, shot=None):
    """事件屏（批 MB14′ / P828）：**每一个**事件都打开量一遍，范围收在 `.eventbox`。

    旧版有两个毛病：
    1. 只开一个事件、滚 3 步 —— 事件表 32 条，等于没量；
    2. 跟别的屏共用 document 全量采集 —— 375 档「事件屏 24 枚」里 21 枚是弹窗背后的 HUD。

    现在每一档的量法：逐事件打开 → `scrollTop = 0` → 范围内采集（滚到 `atBottom`）
    → 点第一个选项关掉。`total` 是**各事件范围内可点元素之和**，
    同时把「范围 vs 整篇文档」两个数并排报出来，随时能看出范围有没有被放开。
    """
    events = []
    rows_all = []
    doc_wide = 0
    close_x = -1
    scope = event_scope()
    for eid in event_ids():
        if not open_event_one(pg, eid):
            events.append({"id": eid, "opened": False})
            continue
        pg.wait_for_timeout(320)
        pg.evaluate(TOP)
        pg.wait_for_timeout(80)
        meta = pg.evaluate(EVENT_META, [EVENT_SCOPE, EVENT_CLOSE_SEL]) or {}
        rep = measure(pg, "events", EVENT_STEPS, None, scope=scope, pusher=EVENT_PUSH)
        status = pg.evaluate(EVENT_STATUS, EVENT_SCOPE) or {}
        close_x = max(close_x, meta.get("closeX", -1))
        wide = pg.evaluate(COLLECT)
        doc_wide = max(doc_wide, len(dedupe(wide)))
        events.append({
            "id": eid,
            "opened": True,
            "choices": meta.get("choices", -1),
            "total": rep["total"],
            "raw": rep["raw"],
            "overflow": status.get("overflow", 0),
            "scroller": status.get("scroller"),
            "atBottom": bool(status.get("atBottom", True)),
        })
        rows_all += rep["rows"]
        close_event(pg)
        pg.wait_for_timeout(220)
    opened = [e for e in events if e.get("opened")]
    total = sum(e.get("total", 0) for e in opened)
    rep = {
        "view": "events",
        "total": total,
        "raw": sum(e.get("raw", 0) for e in opened),
        "rows": rows_all,
        "scope": scope or "(不设范围：整篇文档)",
        "events": events,
        "eventCount": len(events),
        "eventsOpened": len(opened),
        "choices": sum(e.get("choices", 0) for e in opened),
        "closeX": close_x,
        "noCloseButton": close_x == 0,
        "noCloseNote": ("事件弹窗里没有关闭叉：`.eventmodal` 模板里没有 `.mclose`，"
                        "只能选一项结算" if close_x == 0 else ""),
        "atBottom": all(e.get("atBottom", True) for e in opened) if opened else False,
        "overflowMax": max([e.get("overflow", 0) for e in opened] or [0]),
        "scroller": next((e.get("scroller") for e in opened if e.get("scroller")), None),
        "docWide": doc_wide,
        "docWideNote": "同一时刻把范围放开到整篇文档会采到这么多枚（含弹窗背后的 HUD）",
    }
    # 范围内每一枚可点元素都应该是选项按钮（`total == choices` 逐事件成立）；
    # 而且**单个事件**的枚数必须远小于「整篇文档」那一档 —— 后者是范围被放开的证据。
    max_per_event = max([e.get("total", 0) for e in opened] or [0])
    rep["maxPerEvent"] = max_per_event
    rep["choicesMatch"] = all(e.get("total") == e.get("choices") for e in opened)
    rep["scopeShrank"] = 0 < max_per_event < doc_wide
    if shot:
        pg.screenshot(path=shot)
    return rep


def run_viewport(browser, w, h, touch, steps, views, no_speed, inject, shots_dir=None, tag=""):
    def shot_of(view):
        # 批 MB12′（P808）：每个视图落一张图。以前要看一眼「哪枚不达标」得另写临时脚本，
        # 这批把截图能力做进工具：`--shots` 打开，文件叫 `<viewport>-<view>.png`。
        if not shots_dir:
            return None
        return os.path.join(shots_dir, f"{tag}-{view}.png")

    ctx = browser.new_context(viewport={"width": w, "height": h}, has_touch=touch, is_mobile=touch,
                              device_scale_factor=1, reduced_motion="reduce")
    pg = ctx.new_page()
    errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" and "/laoyou-api/" not in (
        (m.location or {}).get("url", "") if isinstance(m.location, dict) else "") else None)
    out = {"viewport": f"{w}x{h}", "touch": touch, "views": {}}
    try:
        out["scope"] = pg.evaluate(SCOPE)
        open_app(pg, skip_guide=False)
        if inject:
            pg.add_style_tag(content=inject)
            pg.wait_for_timeout(250)

        if "guide" in views:
            out["views"]["guide"] = measure(pg, "guide", 1, shot_of("guide"))
            pg.evaluate("() => { const s = document.querySelector('[data-guide-skip]'); if (s) s.click(); }")
            pg.wait_for_timeout(300)

        open_shop(pg)

        if "hud" in views:
            out["views"]["hud"] = measure(pg, "hud", 2, shot_of("hud"))

        if "prefs" in views:
            pg.evaluate("() => document.querySelector('[data-prefs]').click()")
            pg.wait_for_timeout(450)
            out["views"]["prefs"] = measure(pg, "prefs", 4, shot_of("prefs"))
            pg.evaluate("() => document.querySelector('[data-prefs-close]').click()")
            pg.wait_for_timeout(250)

        if "shop" in views:
            pg.evaluate("() => document.querySelector('[data-tab=\"shop\"]').click()")
            pg.wait_for_timeout(600)
            out["views"]["shop"] = measure(pg, "shop", steps, shot_of("shop"))
            pg.evaluate("() => document.querySelector('[data-tab=\"recipe\"]').click()")
            pg.wait_for_timeout(400)

        if "recipe" in views:
            pg.evaluate("() => document.querySelector('[data-tab=\"recipe\"]').click()")
            pg.wait_for_timeout(600)
            out["views"]["recipe"] = measure(pg, "recipe", steps, shot_of("recipe"))

        for pane in PANE_VIEWS:
            if pane not in views:
                continue
            # 同一个容器里的页签：点一下就把面板切过去（面板已经开着）
            pg.evaluate("(v) => { const b = document.querySelector('[data-tab=\"' + v + '\"]'); if (b) b.click(); }", pane)
            pg.wait_for_timeout(600)
            out["views"][pane] = measure(pg, pane, steps, shot_of(pane))
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(300)

        if "events" in views:
            # 批 MB14′（P828）：事件屏改成**逐事件**打开、范围收在 `.eventbox`。
            # 旧写法只开一个事件、滚 3 步、用 document 全量采集 ⇒ 量到的是 HUD。
            out["views"]["events"] = measure_events(pg, shot_of("events"))
            if out["views"]["events"]["eventsOpened"] == 0:
                out["views"]["events"]["failed"] = "一个事件都没打开"

        if "dayreport" in views:
            started = False
            if not no_speed:
                pg.evaluate("() => document.querySelector('[data-speed=\"16\"]').click()")
                started = True
                t0 = time.time()
                while time.time() - t0 < 40:      # 本机实测 8–9 秒；给 40 秒余量（低端机会更慢）
                    st = pg.evaluate(DAY_STATE) or {}
                    if st.get("rep"):
                        break
                    pg.wait_for_timeout(400)
            st = pg.evaluate(DAY_STATE) or {}
            if st.get("rep"):
                out["views"]["dayreport"] = measure(pg, "dayreport", 4, shot_of("dayreport"))
                out["views"]["dayreport"]["synthetic"] = False
                out["dayreport_real"] = True
            else:
                # 退化成合成状态：量得到版面，但读数要打上 synthetic，判据不许当真的用
                pg.evaluate(
                    """() => {
                      const s = window.__laoyou.state;
                      s.dayReport = Object.assign({}, s.dayReport || {}, {
                        day: s.day, revenue: 30432, bowls: 120, lost: 18, cash: 30551,
                        items: [], notes: [], extras: [], hookLine: '', mainSlot: '',
                        why: [], money: { change: 120 },
                        hint: '现金变化含熟客回礼与事件，不总等于营业额减料钱',
                      });
                      window.__laoyou.refresh();
                    }"""
                )
                pg.wait_for_timeout(600)
                out["views"]["dayreport"] = measure(pg, "dayreport", 4, shot_of("dayreport"))
                out["views"]["dayreport"]["synthetic"] = True
                out["dayreport_real"] = False
                out["dayreport_note"] = ("没等到真打烊" if started else "关掉了开门（--no-speed）")
    finally:
        ctx.close()
    out["errs"] = [e for e in errs if "Failed to load resource" not in e]
    return out


def main():
    global URL, EVENT_SCOPE
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4246/")
    ap.add_argument("--slug", default="mb11-2026-12-07", help="证据目录名（game/data/evidence/<slug>）")
    ap.add_argument("--tag", default="build", help="这一次的标签（落盘文件名）")
    ap.add_argument("--out-dir", default="")
    ap.add_argument("--views", default="all", help="逗号分隔；默认十屏全量")
    ap.add_argument("--steps", type=int, default=8, help="每个视图最多滚几步")
    ap.add_argument("--viewport", default="all", help="逗号分隔的 tag，或 all")
    ap.add_argument("--no-speed", action="store_true", help="故意不开门（dayreport 会退化成 synthetic）")
    ap.add_argument("--inject", default="", help="开页后注入一段 CSS（判别力用）")
    ap.add_argument("--event-scope", default=EVENT_SCOPE,
                    help="判别力用：换掉事件屏的范围（传 none 就回到整篇文档口径）；正常跑不要改")
    ap.add_argument("--dump-rows", action="store_true",
                    help="调试用：把去重后的行原样落盘（P810 比对两次采样差异）")
    ap.add_argument("--shots", action="store_true",
                    help="每个视图落一张截图（P808）：<out-dir>/shots/<viewport>-<view>.png")
    args = ap.parse_args()
    URL = args.url
    EVENT_SCOPE = args.event_scope

    views = list(VIEWS) if args.views == "all" else [v.strip() for v in args.views.split(",") if v.strip()]
    bad_views = [v for v in views if v not in VIEWS]
    if bad_views:
        print(f"未知视图：{bad_views}（可选 {VIEWS}）")
        return 2
    vps = [v for v in VIEWPORT_TAGS if args.viewport == "all" or v[0] in args.viewport.split(",")]
    out_dir = args.out_dir or os.path.join(GAME, "data", "evidence", args.slug, args.tag)
    os.makedirs(out_dir, exist_ok=True)
    shots_dir = os.path.join(out_dir, "shots") if args.shots else ""
    if shots_dir:
        os.makedirs(shots_dir, exist_ok=True)

    print(f"批 MB13′ 普查 · {URL} · 视图 {views} · 触屏地板 {TOUCH_FLOOR} · 鼠标地板 {FINE_FLOOR}")
    print(SURVEY_SCOPE_NOTE)
    report = {"url": URL, "tag": args.tag, "views": views, "floors": {"touch": TOUCH_FLOOR, "fine": FINE_FLOOR},
              "viewports": {}, "startedAt": time.strftime("%Y-%m-%dT%H:%M:%S")}
    fails, dayreport_missing, errs = [], [], []

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for tag, w, h, touch in vps:
            d = run_viewport(browser, w, h, touch, args.steps, views, args.no_speed, args.inject,
                             shots_dir=shots_dir, tag=tag)
            errs += d.pop("errs", [])
            real = d.pop("dayreport_real", None)
            if real is not None:
                d["dayreport_real"] = real
            floor = TOUCH_FLOOR if touch else FINE_FLOOR
            for name, v in d["views"].items():
                bad = violations(v["rows"], floor)
                v["bad"] = len(bad)
                v["sample"] = bad[:6]
                if args.dump_rows:
                    dump = os.path.join(out_dir, f"rows-{tag}-{name}.json")
                    with io.open(dump, "w", encoding="utf-8") as f:
                        json.dump(v["rows"], f, ensure_ascii=False, indent=1)
                v.pop("rows", None)
                mark = "✓" if not bad else "✗"
                syn = "（synthetic）" if v.get("synthetic") else ""
                print(f"  {mark} [{tag}] {name:<9} {v['total']:>4} 枚 · 不达标 {v['bad']}{syn}")
                if bad:
                    fails.append(f"{tag}/{name}")
                if name == "dayreport" and v.get("synthetic"):
                    dayreport_missing.append(tag)
            report["viewports"][tag] = d
            io.open(os.path.join(out_dir, f"survey-{tag}.json"), "w", encoding="utf-8").write(
                json.dumps(d, ensure_ascii=False, indent=1))
        browser.close()

    report["ok"] = not fails
    report["fails"] = fails
    report["dayreport_synthetic"] = dayreport_missing
    report["consoleErrors"] = errs
    # P809：普查只看得到主文档。如果哪天这句话不再成立，就大声说出来 ——
    # 而不是安安静静报一个更小的世界，再把「0 不达标」当成结论。
    scope_bad = scope_bad_of(report)
    report["scope_bad"] = scope_bad
    report["scope_note"] = SURVEY_SCOPE_NOTE
    io.open(os.path.join(out_dir, "survey.json"), "w", encoding="utf-8").write(
        json.dumps(report, ensure_ascii=False, indent=1))

    total_views = sum(len(v["views"]) for v in report["viewports"].values())
    print(f"\n{total_views - len(fails)}/{total_views} 视图通过 · 证据 {out_dir}")
    if dayreport_missing:
        print(f"[P801] dayreport 是合成状态，不算真跑：{dayreport_missing}")
    if fails:
        print("[P802] 不达标视图：" + ", ".join(fails))
        return 2
    if dayreport_missing:
        return 3
    if scope_bad:
        print(f"[P809] 普查范围被突破了（出现 iframe 或 Shadow DOM）：{scope_bad}")
        return 5
    if errs:
        print(f"[页面错] {errs[:2]}")
        return 4
    return 0


if __name__ == "__main__":
    sys.exit(main())
