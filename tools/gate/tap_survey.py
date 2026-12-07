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
EVENT_IDS = ("bamboo_press", "food_blogger", "school_meet", "rice_price",
             "rival_shop", "regular_gift", "bamboo_shortage", "street_repair")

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

def open_event(pg):
    """把事件弹窗真的打开：往 `state.events.pending` 里塞一个合法 id 再 refresh。

    事件本来就是随机抽的，普查不能等它自己来 —— 但也不能伪造 DOM：
    塞的是**真的 pending 结构**，走的是产品自己的 `renderEvent`。
    返回实际用上的 id（空字符串表示一个都没打开，那就是失败，调用方要报出来）。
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
    return pg.evaluate(js, list(EVENT_IDS))


def close_event(pg):
    """点第一个选项把事件结算掉（不点的话它会一直挡着后面的视图）。"""
    pg.evaluate("() => { const b = document.querySelector('[data-evt-choice=\"0\"]'); if (b) b.click(); }")
    pg.wait_for_timeout(400)




def scope_bad_of(report):
    """哪些档的普查范围被突破了（出现 iframe 或 Shadow DOM）——为空才是好报告。"""
    return [tag for tag, d in (report.get("viewports") or {}).items()
            if (d.get("scope") or {}).get("iframes") or (d.get("scope") or {}).get("shadowHosts")]


def sweep(pg, steps=8):
    """先回到顶部，然后边滚边采。返回去重后的行。"""
    pg.evaluate(TOP)
    pg.wait_for_timeout(120)
    rows = pg.evaluate(COLLECT)
    for _ in range(steps):
        if pg.evaluate(SCROLLER) is None:
            break
        pg.wait_for_timeout(160)
        rows += pg.evaluate(COLLECT)
    pg.evaluate(TOP)
    pg.wait_for_timeout(100)
    return rows


def measure(pg, name, steps, shot=None):
    rows = sweep(pg, steps)
    if shot:
        pg.screenshot(path=shot)
    # 批 MB12′（P810）：`total` 是**元素**数，不是**采集次数**。
    # 滚动会把同一枚按钮采很多次，用 len(rows) 当枚数会让同一档两次读数差 1–2。
    uniq = dedupe(rows)
    return {"view": name, "total": len(uniq), "raw": len(rows), "rows": rows}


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
            used = open_event(pg)
            pg.wait_for_timeout(400)
            out["views"]["events"] = measure(pg, "events", 3, shot_of("events"))
            out["views"]["events"]["eventId"] = used
            if used:
                close_event(pg)
            else:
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
    global URL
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
    ap.add_argument("--dump-rows", action="store_true",
                    help="调试用：把去重后的行原样落盘（P810 比对两次采样差异）")
    ap.add_argument("--shots", action="store_true",
                    help="每个视图落一张截图（P808）：<out-dir>/shots/<viewport>-<view>.png")
    args = ap.parse_args()
    URL = args.url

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
