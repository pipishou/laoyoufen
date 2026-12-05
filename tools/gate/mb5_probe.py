# -*- coding: utf-8 -*-
"""批 MB5′（主窗）探针：P749（竖屏顶栏被切）+ P750（现炒卡抬头折行压工序）+ P01（红提示叠加过重）。

判据分四组：
  A 源码（5 条）—— 那一行声明必须还在，且注释里的同样字样不算数
  B 结构测试（1 条）—— `game/tools/hud-fold.test.ts` 真跑一遍
  C 运行时（4 条，Playwright，393×852 / 375×667 / 320×640 三档）
  D 判别力（3 条）—— 把每处的成因重新注入，必须当场变红（证明判据不是恒真）

跑法（先起 dev server，竖屏样板都在源码里）：
    npx vite --port 4247 --strictPort        # 另开一个窗
    python -X utf8 tools/gate/mb5_probe.py
产物：game/data/evidence/mb5-2026-12-05/mb5_probe/probe.json + 三张截图
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys

from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
GAME = os.path.join(ROOT, "game")
UI = os.path.join(GAME, "src", "ui")
OUT = os.path.join(GAME, "data", "evidence", "mb5-2026-12-05", "mb5_probe")
DEFAULT_URL = "http://localhost:4247/"

VIEWPORTS = [(393, 852), (375, 667), (320, 640)]


# --------------------------------------------------------------------------- util


def read(path: str) -> str:
    with open(path, "r", encoding="utf-8", newline="") as fh:
        return fh.read()


def strip_comments(src: str) -> str:
    return re.sub(r"/\*[\s\S]*?\*/", "", src)


def body_of(src: str, head: str) -> str:
    """取 `head { ... }` 这一段（花括号配平）。"""
    i = src.find(head)
    if i < 0:
        return ""
    j = src.find("{", i)
    if j < 0:
        return ""
    depth = 0
    for k in range(j, len(src)):
        if src[k] == "{":
            depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0:
                return src[j : k + 1]
    return ""


# --------------------------------------------------------------------------- 静态判据


def check_rows_max_content() -> tuple[bool, str]:
    css = strip_comments(read(os.path.join(UI, "hud.responsive.css")))
    ok_new = "grid-template-rows: max-content max-content 1fr" in css
    bad_old = re.search(r"grid-template-rows:\s*auto\s+auto\s+1fr", css) is not None
    return (ok_new and not bad_old), f"max-content={ok_new} 仍写着 auto={bad_old}"


def check_short_screen_share() -> tuple[bool, str]:
    css = strip_comments(read(os.path.join(UI, "hud.responsive.css")))
    block = re.search(r"@media\s*\(max-height:\s*720px\)\s*\{[\s\S]*?\n\}", css)
    if not block:
        return False, "缺少 @media (max-height: 720px)"
    body = block.group(0)
    top = re.search(r"--pd-top:\s*calc\(var\(--pd-hud-h\)\s*\*\s*([\d.]+)\)", body)
    right = re.search(r"--pd-right:\s*calc\(var\(--pd-hud-h\)\s*\*\s*([\d.]+)\)", body)
    if not top or not right:
        return False, "媒体段里没有 --pd-top / --pd-right"
    t, r = float(top.group(1)), float(right.group(1))
    total = t + 0.152 + r + 0.130 + 0.236
    return abs(t - 0.360) < 1e-6 and abs(r - 0.122) < 1e-6 and abs(total - 1.0) < 1e-3, (
        f"top={t} right={r} 合计={total:.3f}"
    )


def check_cook_title_single() -> tuple[bool, str]:
    css = strip_comments(read(os.path.join(UI, "hud.responsive.css")))
    ts = read(os.path.join(UI, "hud.ts"))
    nowrap = re.search(r"#cook\s+\.cookttl\s*\{[^}]*white-space:\s*nowrap", css) is not None
    hidden = re.search(r"#cook\s+\.cookttl\s+\.ct-brand\s*\{[^}]*display:\s*none", css) is not None
    wrapped = '<span class="ct-brand">老 友 粉 · </span>' in ts
    return (nowrap and hidden and wrapped), f"nowrap={nowrap} 藏前缀={hidden} DOM 分包={wrapped}"


def check_float_column() -> tuple[bool, str]:
    css = strip_comments(read(os.path.join(UI, "hud.responsive.css")))
    blocks = re.findall(r'html\[data-stage="portrait"\]\s*#float\s*\{[^}]*\}', css)
    joined = "\n".join(blocks)
    col = "flex-direction: column" in joined
    stretch = "align-items: stretch" in joined
    return (col and stretch), f"column={col} stretch={stretch} 共 {len(blocks)} 段"


def check_tag2_not_red() -> tuple[bool, str]:
    css = strip_comments(read(os.path.join(UI, "hud.css")))
    body = body_of(css, ".tag2.hot2")
    if not body:
        return False, "找不到 .tag2.hot2"
    uses_wood = "--wood" in body
    uses_red = re.search(r"var\(--red\)", body) is not None
    return (uses_wood and not uses_red), f"木色={uses_wood} 红色={uses_red}"


# --------------------------------------------------------------------------- 行为判据


def run_hud_fold_tests() -> tuple[bool, str]:
    proc = subprocess.run(
        ["npx.cmd", "vitest", "run", "tools/hud-fold.test.ts", "--no-file-parallelism"],
        cwd=GAME,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    m = re.search(r"Tests\s+(\d+)\s+passed", out)
    passed = int(m.group(1)) if m else 0
    return (proc.returncode == 0 and passed >= 5), f"exit={proc.returncode} passed={passed}"


# --------------------------------------------------------------------------- 运行时

OPEN_JS = """
() => {
  const st = window.__laoyou && window.__laoyou.state;
  return !!(st && st.phase);
}
"""

RUNTIME_JS = r"""
() => {
  const r2 = (v) => Math.round(v * 10) / 10;
  const box = (el) => {
    if (!el) return null;
    const b = el.getBoundingClientRect();
    return [r2(b.left), r2(b.top), r2(b.width), r2(b.height)];
  };
  const tb = document.querySelector("#topbar");
  const date = document.querySelector("#topbar .date");
  const logo = document.querySelector(".logo");
  const pill = document.querySelector("#topbar .pill");
  const cook = document.querySelector("#cook");
  const ttl = document.querySelector("#cook .cookttl");
  const brand = document.querySelector("#cook .cookttl .ct-brand");
  const fl = document.querySelector("#float");
  const t1 = document.querySelector("#float .t1");
  const red = getComputedStyle(document.documentElement).getPropertyValue("--red").trim();
  const probe = document.createElement("i");
  probe.style.color = red;
  document.body.appendChild(probe);
  const redRgb = getComputedStyle(probe).color;
  probe.remove();
  const same = (c) => c === redRgb;
  const SEL = [".sechd.hot", ".chip.hot", ".chip.grade.hot", ".track i.hot", ".mcell.hot",
               ".lrow.hotrow", ".frenzy.hot", ".sat.hot", ".tag2.hot2", ".hot"];
  const reds = [];
  for (const sel of SEL) {
    for (const el of document.querySelectorAll(sel)) {
      const b = el.getBoundingClientRect();
      if (b.width < 2 || b.height < 2) continue;
      if (b.bottom < 0 || b.top > innerHeight || b.right < 0 || b.left > innerWidth) continue;
      const cs = getComputedStyle(el);
      const isRed = same(cs.color) || same(cs.borderTopColor) || same(cs.backgroundColor)
                    || same(cs.borderLeftColor);
      if (!isRed) continue;
      reds.push({ sel, txt: (el.textContent || "").trim().slice(0, 24), box: box(el) });
    }
  }
  let lines = 0;
  if (ttl) {
    const cs = getComputedStyle(ttl);
    const lh = parseFloat(cs.lineHeight) || parseFloat(cs.fontSize) || 1;
    lines = Math.max(1, Math.round(ttl.scrollHeight / lh));
  }
  return {
    tbH: tb ? r2(tb.getBoundingClientRect().height) : null,
    date: box(date), logo: box(logo), pill: box(pill),
    cook: box(cook), ttl: box(ttl), ttlLines: lines,
    brandHidden: brand ? getComputedStyle(brand).display === "none" : null,
    float: box(fl), t1: box(t1),
    reds, redRgb,
  };
}
"""

SHOP_JS = r"""
() => {
  const r2 = (v) => Math.round(v * 10) / 10;
  const box = (el) => {
    const b = el.getBoundingClientRect();
    return [r2(b.left), r2(b.top), r2(b.width), r2(b.height)];
  };
  const red = getComputedStyle(document.documentElement).getPropertyValue("--red").trim();
  const probe = document.createElement("i");
  probe.style.color = red;
  document.body.appendChild(probe);
  const redRgb = getComputedStyle(probe).color;
  probe.remove();
  const same = (c) => c === redRgb;
  const pane = document.querySelector(".pane[data-pane='shop']");
  if (!pane) return { items: [], redRgb, pane: null, rows: 0, scrolled: false };
  const rows = pane.querySelectorAll(".lrow").length;
  /* 「家当」那段是报告里红提示最密的一屏：把它的段头滚到视口中间，
     这样三档数的是**同一屏**，而不是「整页有多少个红」（那会数到看不见的东西）。 */
  const hotHead = pane.querySelector(".sechd.hot");
  const scrolled = !!hotHead;
  if (hotHead) hotHead.scrollIntoView({ block: "center", inline: "nearest" });
  const SEL = [".sechd.hot", ".chip.hot", ".chip.grade.hot", ".track i.hot", ".mcell.hot",
               ".lrow.hotrow", ".tag2.hot2", ".hot"];
  const items = [];
  for (const sel of SEL) {
    for (const el of pane.querySelectorAll(sel)) {
      const b = el.getBoundingClientRect();
      if (b.width < 2 || b.height < 2) continue;
      if (b.bottom < 4 || b.top > innerHeight - 4) continue;
      const cs = getComputedStyle(el);
      if (!(same(cs.color) || same(cs.borderTopColor) || same(cs.backgroundColor)
            || same(cs.borderLeftColor))) continue;
      const dup = items.some((it) => it.el === el);
      if (dup) continue;
      items.push({ el, sel, txt: (el.textContent || "").trim().slice(0, 20), box: box(el) });
    }
  }
  return { items: items.map(({ sel, txt, box: bx }) => ({ sel, txt, box: bx })),
           redRgb, pane: box(pane), rows, scrolled };
}
"""


def open_game(pg, url: str, w: int) -> None:
    pg.goto(url, wait_until="networkidle")
    pg.wait_for_timeout(500)
    for sel in ('[data-site="alley"]', "[data-chips] .chip", "[data-open]"):
        try:
            pg.click(sel, timeout=4000)
        except Exception:
            pass
    try:
        pg.click("[data-guide-skip]", timeout=2500)
    except Exception:
        pass
    pg.wait_for_timeout(700)


def runtime_p749(browser, url: str) -> tuple[bool, str, dict]:
    detail = {}
    ok = True
    msgs = []
    for w, h in VIEWPORTS:
        pg = browser.new_page(viewport={"width": w, "height": h})
        open_game(pg, url, w)
        d = pg.evaluate(RUNTIME_JS)
        dt, dl, dp = d["date"], d["logo"], d["pill"]
        good = (
            dt is not None
            and dt[1] >= 2
            and dl is not None
            and dl[1] >= 0
            and dp is not None
            and d["tbH"] is not None
            and dp[1] + dp[3] <= d["tbH"] + 0.6
        )
        ok = ok and good
        detail[f"{w}x{h}"] = {
            "ok": good,
            "date": dt,
            "logo": dl,
            "pill": dp,
            "tbH": d["tbH"],
        }
        msgs.append(f"{w}x{h} date.t={dt[1] if dt else None} logo.t={dl[1] if dl else None} ok={good}")
        pg.screenshot(path=os.path.join(OUT, f"01-p749-{w}x{h}.png"))
        pg.close()
    return ok, " · ".join(msgs), detail


def runtime_p750(browser, url: str) -> tuple[bool, str, dict]:
    detail = {}
    ok = True
    msgs = []
    for w, h in VIEWPORTS:
        pg = browser.new_page(viewport={"width": w, "height": h})
        open_game(pg, url, w)
        d = pg.evaluate(RUNTIME_JS)
        one_line = d["ttlLines"] == 1
        brand_hidden = d["brandHidden"] is True
        starts_top = d["t1"] is not None and d["float"] is not None and d["t1"][1] >= d["float"][1] - 1
        good = one_line and brand_hidden and starts_top
        ok = ok and good
        detail[f"{w}x{h}"] = {
            "ok": good,
            "ttlLines": d["ttlLines"],
            "brandHidden": d["brandHidden"],
            "t1": d["t1"],
            "float": d["float"],
            "ttl": d["ttl"],
        }
        msgs.append(
            f"{w}x{h} 标题行数={d['ttlLines']} 前缀藏={brand_hidden} "
            f"首行顶={d['t1'][1] if d['t1'] else None} 卡顶={d['float'][1] if d['float'] else None}"
        )
        pg.screenshot(path=os.path.join(OUT, f"02-p750-{w}x{h}.png"))
        pg.close()
    return ok, " · ".join(msgs), detail


def runtime_p01(browser, url: str) -> tuple[bool, str, dict]:
    detail = {}
    ok = True
    msgs = []
    for w, h in VIEWPORTS:
        pg = browser.new_page(viewport={"width": w, "height": h})
        open_game(pg, url, w)
        hud = pg.evaluate(RUNTIME_JS)
        try:
            pg.click('[data-tab="shop"]', timeout=4000)
            pg.wait_for_timeout(600)
        except Exception as exc:  # noqa: BLE001
            print("   （店铺页没点开：%s）" % type(exc).__name__)
        shop = pg.evaluate(SHOP_JS)
        n_hud = len(hud["reds"])
        n_shop = len(shop["items"])
        pane_ok = bool(shop.get("pane")) and shop.get("rows", 0) > 50
        good = pane_ok and n_hud <= 2 and n_shop <= 2
        ok = ok and good
        detail[f"{w}x{h}"] = {
            "ok": good,
            "hud": hud["reds"],
            "shop": shop["items"],
            "shopPane": shop.get("pane"),
            "shopRows": shop.get("rows"),
            "redRgb": hud["redRgb"],
        }
        msgs.append(
            f"{w}x{h} HUD 红={n_hud} 家当那屏红={n_shop}（行数 {shop.get('rows')}，"
            f"滚到段头={shop.get('scrolled')}）"
        )
        pg.screenshot(path=os.path.join(OUT, f"03-p01-{w}x{h}.png"))
        pg.close()
    return ok, " · ".join(msgs), detail


# --------------------------------------------------------------------------- 判别力

# 判别力不能注「成因的同义写法」，要注**当年那个真值**：短屏顶栏的份额 0.275。
# （第一版注的是 `grid-template-rows: auto auto 1fr`，实测日期位置不动 —— 因为现在的病根
#   已经不是 auto 被压，而是份额不够；注入同义属性等于什么都没证明，记 P757。）
INJECT_ROWS = (
    "html[data-stage='portrait']{--pd-top: calc(var(--pd-hud-h) * 0.275) !important;}"
)


def discriminative_rows(browser, url: str) -> tuple[bool, str]:
    pg = browser.new_page(viewport={"width": 375, "height": 667})
    open_game(pg, url, 375)
    d = pg.evaluate(RUNTIME_JS)
    before = d["date"][1]
    pg.add_style_tag(content=INJECT_ROWS)
    pg.wait_for_timeout(200)
    d2 = pg.evaluate(RUNTIME_JS)
    after = d2["date"][1]
    pg.close()
    return (before >= 2 and after < 2), f"注入前 date.t={before} 注入后={after}"


INJECT_TITLE = (
    "html[data-stage='portrait'] #cook .cookttl{white-space:normal !important;}\n"
    "html[data-stage='portrait'] #cook .cookttl .ct-brand{display:inline !important;}"
)


def discriminative_title(browser, url: str) -> tuple[bool, str]:
    pg = browser.new_page(viewport={"width": 375, "height": 667})
    open_game(pg, url, 375)
    d = pg.evaluate(RUNTIME_JS)
    before = d["ttlLines"]
    pg.add_style_tag(content=INJECT_TITLE)
    pg.wait_for_timeout(200)
    d2 = pg.evaluate(RUNTIME_JS)
    after = d2["ttlLines"]
    pg.close()
    return (before == 1 and after >= 2), f"注入前行数={before} 注入后={after}"


# 同上：老布局是 `flex-direction: row` 加 `align-items: center`（那才会把内容竖向居中、
# 顶到卡外）。只注 align-items 在 column 布局里只影响横轴，测不出东西。
INJECT_CENTER = (
    "html[data-stage='portrait'] #float{flex-direction:row !important;align-items:center !important;}"
)


def discriminative_float(browser, url: str) -> tuple[bool, str]:
    pg = browser.new_page(viewport={"width": 375, "height": 667})
    open_game(pg, url, 375)
    d = pg.evaluate(RUNTIME_JS)
    before = d["t1"][1] - d["float"][1]
    pg.add_style_tag(content=INJECT_CENTER)
    pg.wait_for_timeout(200)
    d2 = pg.evaluate(RUNTIME_JS)
    after = d2["t1"][1] - d2["float"][1]
    pg.close()
    return (before >= -1 and after < -1), f"注入前首行相对卡顶={before} 注入后={after}"



INJECT_RED_BACK = (
    "html[data-stage='portrait'] .tag2.hot2{color:var(--red) !important;"
    "border-color:var(--red) !important;}"
)


def discriminative_red_back(browser, url: str) -> tuple[bool, str]:
    """把红色还给「省事」标签（改前那版就是这样），店铺页红提示必须立刻涨上去。"""
    pg = browser.new_page(viewport={"width": 393, "height": 852})
    open_game(pg, url, 393)
    pg.click('[data-tab="shop"]', timeout=4000)
    pg.wait_for_timeout(600)
    before = len(pg.evaluate(SHOP_JS)["items"])
    pg.add_style_tag(content=INJECT_RED_BACK)
    pg.wait_for_timeout(250)
    after = len(pg.evaluate(SHOP_JS)["items"])
    pg.close()
    # 只数视口里那几枚：把红还给属性标签后同屏从 1 变 3（露出来的三枚），
    # 其余滚下去才看得见 —— 判据只要求「明显涨上去」，不假装数到了全部六枚。
    return (before <= 2 and after >= before + 2), f"改前红={before} 把红还给属性标签后={after}"


# --------------------------------------------------------------------------- main


def main(argv: list[str]) -> int:
    url = DEFAULT_URL
    if "--url" in argv:
        url = argv[argv.index("--url") + 1]
    os.makedirs(OUT, exist_ok=True)

    results: list[dict] = []

    def add(group: str, cid: str, fn) -> None:
        try:
            ok, detail = fn()
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        results.append({"group": group, "id": cid, "ok": bool(ok), "detail": str(detail)})
        print(f"[{'ok ' if ok else 'RED'}] {cid}: {detail}")

    add("A", "source_rows_max_content", check_rows_max_content)
    add("A", "source_short_screen_share", check_short_screen_share)
    add("A", "source_cook_title_single", check_cook_title_single)
    add("A", "source_float_column", check_float_column)
    add("A", "source_tag2_not_red", check_tag2_not_red)
    add("B", "hud_fold_tests_green", run_hud_fold_tests)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        for cid, fn in (
            ("p749_date_visible", runtime_p749),
            ("p750_title_and_float", runtime_p750),
            ("p01_red_cues_le_two", runtime_p01),
        ):
            try:
                ok, detail, payload = fn(browser, url)
            except Exception as exc:  # noqa: BLE001
                ok, detail, payload = False, f"{type(exc).__name__}: {exc}", {}
            results.append({"group": "C", "id": cid, "ok": bool(ok), "detail": detail, **payload})
            print(f"[{'ok ' if ok else 'RED'}] {cid}: {detail}")
        for cid, fn in (
            ("discriminative_rows", discriminative_rows),
            ("discriminative_title", discriminative_title),
            ("discriminative_float", discriminative_float),
            ("discriminative_red_back", discriminative_red_back),
        ):
            try:
                ok, detail = fn(browser, url)
            except Exception as exc:  # noqa: BLE001
                ok, detail = False, f"{type(exc).__name__}: {exc}"
            results.append({"group": "D", "id": cid, "ok": bool(ok), "detail": str(detail)})
            print(f"[{'ok ' if ok else 'RED'}] {cid}: {detail}")
        browser.close()

    total = len(results)
    good = sum(1 for r in results if r["ok"])
    print(f"\n{good} / {total} passed")
    with open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"url": url, "ok": good == total, "passed": good, "total": total,
                   "results": results}, fh, ensure_ascii=False, indent=1)
    return 0 if good == total else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
