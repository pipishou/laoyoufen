# -*- coding: utf-8 -*-
"""批 IA′ 探针 —— 打烊单底行不再是「竖排单字」（解 P667），日结夹具补上 `cash`（解 P668）。

## 这一批量出来的事

原来 `.dayfoot` 是 `display:flex; justify-content:space-between`，四件（现金 / 门路 / 提示句 / 明天继续）
**不许换行**。在窄舞台上它们各自被压到 20–90 舞台像素：375×667 实测

| 件 | 改前宽 × 高（舞台 px） | 改后 |
| --- | --- | --- |
| 现金 ¥30,000 | 53.2 × 33.9（两行） | 89.2 × 18.2（一行） |
| 门路 0 / 2 位 | **22.2 × 85.9**（竖排单字） | 94.2 × 18.2 |
| 明天继续 › | 43.0 × 102.9（两行） | 102.5 × 44.0 |
| 提示句 | 77.5 × 94.4（四行） | 202.5 × 37.8（整行独占） |

改法是「允许换行 + 提示句独占一行 + 三件 nowrap」，判据就是下面这些数字。

## 判据分四组

  A 源码层：`.dayfoot` 允许换行、三件 `nowrap`、`.dhint` 独占一行；帧差夹具的日结单有 `cash`。
  B 运行时：四档视口（390×844 / 375×667 / 768×1024 / 1440×900）逐档量 —— 四件互不相交、
     三件各占一行、提示句吃到整行、现金不是 `¥NaN`、全部在框内。
  C 落盘：帧差门的 `pin.json` 里 `closing` 那三档要读到 `cash = 30000`（夹具不完整就会印 NaN）。
  D 判别力：把 CSS 的修法注入回去（`flex-wrap: nowrap` + 提示句回到 190 上限）⇒ 同一套判据必须红。

跑法：
    python -X utf8 tools/gate/ia_probe.py
前置：4246 上有 preview（`cd game; npx vite preview --port 4246 --strictPort`）。
"""
from __future__ import annotations

import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from probe_env import pw_url  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GAME = os.path.join(ROOT, "game")
UI = os.path.join(GAME, "src", "ui")
OUT = os.path.join(GAME, "data", "evidence", "ia-2026-12-03", "ia_probe")
os.makedirs(OUT, exist_ok=True)

HUD_CSS = os.path.join(UI, "hud.css")
FRAMEDIFF = os.path.join(ROOT, "tools", "gate", "framediff_probe.py")
PIN_JSON = os.path.join(GAME, "data", "evidence", "framediff", "pin.json")
BALANCE = os.path.join(GAME, "src", "data", "balance.ts")
MARKET_SIM = os.path.join(GAME, "src", "sim", "market.ts")

URL = pw_url(4246)

results: list[tuple[str, bool, str]] = []


def ok(name: str, good: bool, detail: str) -> None:
    results.append((name, bool(good), detail))


def read(path: str) -> str:
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read()


def strip_comments(css: str) -> str:
    return re.sub(r"/\*[\s\S]*?\*/", "", css)


def block_of(css: str, selector: str) -> str:
    """取某个选择器的第一条规则体（`selector { … }`），找不到返回空串。"""
    m = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", css)
    return m.group(1) if m else ""


# ---------------------------------------------------------------- A 源码层
css = strip_comments(read(HUD_CSS))
foot = block_of(css, ".dayfoot")
ok(
    "dayfoot_wraps",
    "flex-wrap: wrap" in foot,
    "`.dayfoot` 允许换行（窄舞台上四件不该互相挤）",
)

nowrap = [sel for sel in (".dcash", ".dslots", ".daybtn") if "white-space: nowrap" in block_of(css, sel)]
ok(
    "foot_items_nowrap",
    len(nowrap) == 3,
    "现金 / 门路 / 明天继续 三件都 `white-space: nowrap` —— 有了换行之后，字内再换行就会出现「一个字一行」：%s" % ("、".join(nowrap) or "一件都没有"),
)

hint = block_of(css, ".dayfoot .dhint")
ok(
    "hint_owns_a_row",
    "flex: 1 1 100%" in hint and "order: 3" in hint and "max-width: none" in hint,
    "提示句整行独占（`flex: 1 1 100%` + `order: 3` + 取消 190 上限）",
)

fd = read(FRAMEDIFF)
closing_block = re.search(r'name="closing"[\s\S]{0,1600}?s\.dayReport = \{([\s\S]{0,900}?)\};', fd)
ok(
    "fixture_closing_has_cash",
    bool(closing_block) and "cash: 30000" in closing_block.group(1),
    "帧差门的 `closing` 夹具在 `dayReport` 里补了 `cash: 30000`（缺它 `.dayfoot` 就印 `¥NaN`）",
)

# ---------------------------------------------------------------- 运行时量尺
PIN = r"""
(() => {
  const s = window.__laoyou && window.__laoyou.state;
  if (!s) return false;
  s.phase = "prep";
  s.month = 3; s.day = 12;
  s.reputation = 62; s.price = 10;
  s.totalCustomers = 420; s.todayCustomers = 12;
  s.flow.minuteOfDay = 8 * 60;
  s.flow.servedToday = 7; s.flow.lostToday = 3;
  s.flow.revenueToday = 70;
  s.flow.customers = [];
  s.dayReport = null;
  s.venue.seats = 6; s.venue.stoves = 2;
  s.staff.candidates = [];
  s.shopName = "老友粉店";
  s.gradeLevel = 1;
  s.cash = 30000;
  return true;
})()
"""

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

CLOSING = r"""
(() => {
  const s = window.__laoyou && window.__laoyou.state;
  if (!s) return false;
  const q = 6, p = 3, w = 2;
  s.phase = "closing";
  s.dayReport = {
    month: 3, day: 12, served: 41, lost: q + p + w, revenue: 410,
    satSum: 41 * 78, satCount: 41, avgSat: 78,
    lostQueue: q, lostPrice: p, lostWait: w,
    cash: 30000,
  };
  s.flow.lostQueue = q; s.flow.lostPrice = p; s.flow.lostWait = w;
  s.gradeLevel = 1;
  s.cash = 30000;
  return true;
})()
"""

# 把修法原地撤回（模拟改前）：不许换行、提示句回到 190 上限、三件也不 nowrap
BREAK = """() => {
  const st = document.createElement('style');
  st.id = 'ia-break';
  st.textContent = `
    .dayfoot { flex-wrap: nowrap !important; gap: 0 !important; }
    .dayfoot .dhint { flex: 0 1 190px !important; order: 0 !important; max-width: 190px !important; margin-top: 0 !important; }
    .dayfoot .dcash, .dayfoot .dslots, .dayfoot .daybtn { white-space: normal !important; flex: 0 1 auto !important; }
    .dayfoot .daybtn { margin-left: 0 !important; }
  `;
  document.head.appendChild(st);
  return true;
}"""

MEASURE = r"""
(() => {
  const box = document.querySelector(".daybox");
  const foot = document.querySelector(".dayfoot");
  if (!box || !foot) return { err: "no box/foot" };
  const fsOf = (el) => parseFloat(getComputedStyle(el).fontSize) || 14;
  // 真实行数：按文本节点的 Range 矩形数「不同 top」，比 h / line-height 可靠 ——
  // 按钮有 padding + border，用高度反推行数会把它算成两行（第一版就栽在这）。
  const textLines = (el) => {
    const r = document.createRange();
    r.selectNodeContents(el);
    const rects = Array.from(r.getClientRects()).filter((q) => q.width >= 0.5 && q.height >= 0.5);
    const tops = [];
    for (const q of rects) {
      if (!tops.some((t) => Math.abs(t - q.top) < 2)) tops.push(q.top);
    }
    return tops.length || (el.textContent || "").trim().length ? Math.max(1, tops.length) : 0;
  };
  const kids = Array.from(foot.children).map((el) => {
    const r = el.getBoundingClientRect();
    const fs = fsOf(el);
    return {
      cls: el.className, text: (el.textContent || "").trim().slice(0, 28),
      x: +r.x.toFixed(1), y: +r.y.toFixed(1), w: +r.width.toFixed(1), h: +r.height.toFixed(1),
      fs: +fs.toFixed(2), lines: textLines(el),
    };
  });
  const bx = box.getBoundingClientRect();
  const footBox = foot.getBoundingClientRect();
  const pad = parseFloat(getComputedStyle(foot).paddingLeft) + parseFloat(getComputedStyle(foot).paddingRight);
  const contentW = +(footBox.width - pad).toFixed(1);
  const hit = [];
  for (let i = 0; i < kids.length; i++) {
    for (let j = i + 1; j < kids.length; j++) {
      const a = kids[i], b = kids[j];
      const ix = Math.max(0, Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x));
      const iy = Math.max(0, Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y));
      if (ix * iy > 0.5) hit.push({ a: a.cls, b: b.cls, area: +(ix * iy).toFixed(1) });
    }
  }
  const outside = kids.filter((k) => k.x < bx.x - 0.6 || k.x + k.w > bx.x + bx.width + 0.6).map((k) => k.cls);
  return {
    stage: document.documentElement.dataset.stage,
    scale: getComputedStyle(document.documentElement).getPropertyValue("--stage-scale").trim(),
    box: { w: +bx.width.toFixed(1), h: +bx.height.toFixed(1) },
    contentW, kids, hit, outside,
    cash: (document.querySelector("[data-day-cash]") || {}).textContent || "",
  };
})()
"""

CASES = [
    (390, 844, "phone-390x844"),
    (375, 667, "phone-375x667"),
    (768, 1024, "tablet-768x1024"),
    (1440, 900, "desktop-1440x900"),
]


def no_squeeze(m: dict) -> tuple[bool, str]:
    """三件各占一行、提示句 ≤ 4 行、四件不相交、都在框内、现金不是 NaN"""
    kids = m.get("kids") or []
    by = {k["cls"].split()[0]: k for k in kids}
    want = ("dcash", "dslots", "daybtn")
    bad = []
    for cls in want:
        k = by.get(cls)
        if not k:
            bad.append("%s 不见了" % cls)
        elif k["lines"] > 1:
            bad.append("%s 折成 %d 行" % (cls, k["lines"]))
    hint = by.get("dhint")
    if hint and hint["lines"] > 4:
        bad.append("dhint 折成 %d 行" % hint["lines"])
    if m.get("hit"):
        bad.append("相交 %s" % (m["hit"][:2],))
    if m.get("outside"):
        bad.append("出框 %s" % (m["outside"],))
    if "NaN" in (m.get("cash") or ""):
        bad.append("现金印成了 %r" % m.get("cash"))
    return (not bad, "；".join(bad) if bad else "四件各就各位")


def measure_all() -> dict:
    out: dict[str, dict] = {}
    with sync_playwright() as p:
        br = p.chromium.launch()
        for w, h, tag in CASES:
            ctx = br.new_context(
                viewport={"width": w, "height": h},
                device_scale_factor=2 if w < 800 else 1,
                has_touch=w < 800,
            )
            pg = ctx.new_page()
            pg.goto(URL, wait_until="domcontentloaded")
            pg.wait_for_function("() => !!(window.__laoyou && window.__laoyou.state)", timeout=20000)
            pg.evaluate("(src) => eval(src)", PIN)
            pg.evaluate("() => window.__laoyou.refresh && window.__laoyou.refresh()")
            pg.evaluate(ENTER)
            pg.wait_for_timeout(500)
            pg.evaluate("(src) => eval(src)", CLOSING)
            pg.evaluate("() => window.__laoyou.refresh && window.__laoyou.refresh()")
            pg.wait_for_timeout(400)
            out[tag] = pg.evaluate(MEASURE)
            pg.screenshot(path=os.path.join(OUT, tag + ".png"), full_page=False)
            if tag == "phone-375x667":
                # 判据自证：把修法撤回，同一套量法必须看见「竖排单字」
                pg.evaluate(BREAK)
                pg.wait_for_timeout(320)
                broken = pg.evaluate(MEASURE)
                out["phone-375x667@broken"] = broken
                pg.screenshot(path=os.path.join(OUT, "phone-375x667-broken.png"), full_page=False)
            ctx.close()
        br.close()
    return out


measured = measure_all()

for _w, _h, tag in CASES:
    m = measured.get(tag) or {}
    good, why = no_squeeze(m)
    ok("foot_ok_" + tag, good, "舞台 %s×%s（scale %s）：%s" % (m.get("box", {}).get("w"), m.get("box", {}).get("h"), m.get("scale"), why))

hint_wide = []
for _w, _h, tag in CASES:
    m = measured.get(tag) or {}
    hk = next((k for k in (m.get("kids") or []) if k["cls"].startswith("dhint")), None)
    if hk and m.get("contentW"):
        ratio = hk["w"] / m["contentW"]
        hint_wide.append((tag, round(ratio, 3)))
ok(
    "hint_full_width",
    all(r >= 0.9 for _t, r in hint_wide),
    "提示句吃到整行（占比 %s）" % (hint_wide,),
)

cash_words = {t: (measured.get(t) or {}).get("cash") for _w, _h, t in CASES}
ok(
    "cash_printed",
    all(v == "¥30,000" for v in cash_words.values()),
    "四档现金都念得出来：%s" % (cash_words,),
)

# ---------------------------------------------------------------- C 落盘（pin.json）
# `pin.json` 的形状是 {url, states, declared, rows[], mismatches, ok}：
# `declared[state]` 是那一屏声明的值，`rows[]` 是逐状态 × 逐视口的实读值。
pin_rows: list[tuple[str, object]] = []
pin_declared: object = None
pin_ok = False
if os.path.exists(PIN_JSON):
    try:
        pin = json.loads(read(PIN_JSON))
    except Exception as exc:  # noqa: BLE001
        pin = {"__err": str(exc)}
    if isinstance(pin, dict):
        pin_ok = bool(pin.get("ok"))
        declared = pin.get("declared")
        if isinstance(declared, dict):
            pin_declared = (declared.get("closing") or {}).get("cash")
        for row in pin.get("rows") or []:
            if isinstance(row, dict) and row.get("state") == "closing" and not row.get("skipped"):
                actual = row.get("actual") or {}
                pin_rows.append((str(row.get("viewport")), actual.get("cash")))
ok(
    "pin_json_has_cash",
    pin_ok and pin_declared == 30000 and len(pin_rows) == 3 and all(v == 30000 for _t, v in pin_rows),
    "帧差 `pin.json`：declared closing.cash=%r · 三档实读=%s · pin 整体 ok=%s"
    % (pin_declared, [v for _t, v in pin_rows], pin_ok),
)

# ---------------------------------------------------------------- D 判别力
broke = measured.get("phone-375x667@broken") or {}
broke_good, broke_why = no_squeeze(broke)
ok(
    "discriminative_nowrap",
    not broke_good,
    "把 CSS 修法注入回去（nowrap + 提示句 190 上限）⇒ 同一套判据必红：%s" % broke_why,
)

# 经济常量指纹：只改样式，钱不该动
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
    print("%-28s %s  %s" % (name, "ok  " if good else "FAIL", detail))
print("\n%d / %d passed" % (len(results) - len(bad), len(results)))
if bad:
    print("红：", ", ".join(bad))

json.dump(
    {
        "batch": "IA'",
        "case": "P667 打烊单底行不再竖排单字 + P668 夹具补 cash",
        "results": [{"name": n, "ok": g, "detail": d} for n, g, d in results],
        "summary": {"total": len(results), "passed": len(results) - len(bad)},
        "measurement": {
            "before": {
                "phone-375x667": {
                    "dcash": "53.2 × 33.9（两行）",
                    "dslots": "22.2 × 85.9（竖排单字）",
                    "dhint": "77.5 × 94.4（四行）",
                    "daybtn": "43.0 × 102.9（两行）",
                }
            },
            "after": {t: measured.get(t) for _w, _h, t in CASES},
            "broken": broke,
        },
    },
    open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8"),
    ensure_ascii=False,
    indent=2,
)
sys.exit(0 if not bad else 1)
