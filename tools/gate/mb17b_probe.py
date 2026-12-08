# -*- coding: utf-8 -*-
"""批 MB17′ 探针 —— P852：事件正文普查 + 320×640 真实最长正文的量尺。

分工：
  我管「真实数据有多长」「最长那条在最小的手机上是不是一眼能读完」「选项与关叉还在不在」，
  以及两条判别力（注入 900 句必须变成要滚；摘掉 `.eventbox` 的 `max-height` 必须顶出视口）。
  我**不管**事件触发概率、结算数值、关叉的行为语义（那是 `mb15b_probe.py`）。

用法：
  python -X utf8 tools/gate/mb17b_probe.py
  python -X utf8 tools/gate/mb17b_probe.py --url http://localhost:4247/
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
ROOT = HERE.parents[2]
GATE = HERE.parent
CENSUS = GATE / "event_census.py"
OUT = ROOT / "game" / "data" / "evidence" / "mb17b-2026-12-08" / "probe"
URL = os.environ.get("PW_URL", "http://localhost:4247/")

CHECKS: list[dict] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    CHECKS.append({"name": name, "ok": bool(ok), "detail": detail})
    print(("  \u2713 " if ok else "  \u2717 ") + name + ((" · " + detail) if detail else ""))
    return bool(ok)


def census_quiet(files: list[str] | None = None) -> str:
    args = [sys.executable, "-X", "utf8", str(CENSUS), "--quiet"]
    for f in files or []:
        args += ["--file", f]
    p = subprocess.run(args, cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8")
    if p.returncode != 0:
        raise RuntimeError("census 失败：%s" % (p.stderr or p.stdout))
    return p.stdout.strip()


def parse_quiet(line: str) -> dict:
    """'83 条 · min 20 · 中位 31 · max 73 · 最长=standard(73)' → dict"""
    head, _, tail = line.partition("最长=")
    parts = [x.strip() for x in head.split("·")]
    out = {"count": int(parts[0].split()[0]), "min": int(parts[1].split()[1])}
    for p in parts:
        if p.startswith("中位"):
            out["median"] = p.split()[1]
        elif p.startswith("max"):
            out["max"] = int(p.split()[1])
    eid, _, n = tail.partition("(")
    out["longest"] = eid.strip()
    out["longestChars"] = int(n.rstrip(")"))
    return out


# ── 浏览器侧 ────────────────────────────────────────────────────────────────

ENTER = """
async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const q = (s) => document.querySelector(s);
  if (q('.sitecard[data-site="alley"]')) {
    q('.sitecard[data-site="alley"]').click(); await wait(60);
    const chip = document.querySelector("[data-chips] .chip");
    if (chip) { chip.click(); await wait(60); }
    if (q("[data-open]")) { q("[data-open]").click(); await wait(120); }
  }
  return !!(window.__laoyou && window.__laoyou.state);
}
"""

PIN = """
(eid) => {
  const L = window.__laoyou;
  if (!L) return "no-hook";
  L.state.events.pending = { id: eid, absDay: 0 };
  L.refresh();
  const m = document.querySelector(".eventmodal");
  return m && !m.hidden ? "pinned" : "hidden";
}
"""

MEASURE = """
() => {
  const modal = document.querySelector(".eventmodal");
  const box = document.querySelector(".eventmodal .eventbox");
  const body = document.querySelector("[data-evt-body]");
  const close = document.querySelector("[data-evt-close]");
  const choices = Array.from(document.querySelectorAll("[data-evt-choice]"));
  if (!modal || !box || !body || !close) return null;
  const vb = box.getBoundingClientRect();
  const rb = body.getBoundingClientRect();
  const rc = close.getBoundingClientRect();
  const hit = (el) => {
    const r = el.getBoundingClientRect();
    const e = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
    return !!e && (e === el || el.contains(e));
  };
  return {
    vw: innerWidth, vh: innerHeight,
    bodyText: body.textContent || "",
    bodyLen: (body.textContent || "").length,
    bodySh: body.scrollHeight, bodyCh: body.clientHeight,
    bodyTop: rb.top, bodyBottom: rb.bottom,
    boxTop: vb.top, boxBottom: vb.bottom, boxH: vb.height,
    boxScrollSh: box.scrollHeight, boxScrollCh: box.clientHeight,
    closeW: rc.width, closeH: rc.height, closeHit: hit(close),
    closeBottom: rc.bottom, closeRight: rc.right,
    choices: choices.map((el) => {
      const r = el.getBoundingClientRect();
      return { text: (el.textContent || "").trim().slice(0, 12), top: r.top, bottom: r.bottom, h: r.height, hit: hit(el) };
    }),
    noteVisible: (() => { const n = document.querySelector(".eventmodal .evtnote"); if (!n) return false; const r = n.getBoundingClientRect(); return r.bottom <= vb.bottom + 0.6 && r.top >= vb.top - 0.6; })(),
  };
}
"""

CLOSE_STACK = """
() => {
  const close = document.querySelector("[data-evt-close]");
  if (!close) return null;
  const r = close.getBoundingClientRect();
  const x = r.x + r.width / 2, y = r.y + r.height / 2;
  const stack = document.elementsFromPoint(x, y).map((e) => e.tagName + "." + String(e.className || "").replace(/\\s+/g, "."));
  const top = document.elementFromPoint(x, y);
  return {
    x, y, stack: stack.slice(0, 5),
    topCls: top ? String(top.className || "") : null,
    self: top === close || !!close.contains(top),
    guideCovers: !!top && !!top.closest(".guide"),
  };
}
"""

DISMISS_GUIDE = """
() => {
  const b = document.querySelector("[data-guide-hide]");
  if (b) { b.click(); return "hidden"; }
  return "no-guide";
}
"""

INJECT_TEXT = """
(n) => {
  const body = document.querySelector("[data-evt-body]");
  if (!body) return 0;
  const one = "市场监管所送来一本地方标准，说以后抽查就照这个来，一步都不能省。";
  body.textContent = Array.from({ length: n }, () => one).join("");
  return body.textContent.length;
}
"""

ADD_STYLE = """
(css) => {
  const s = document.createElement("style");
  s.setAttribute("data-probe", "1");
  s.textContent = css;
  document.head.appendChild(s);
  return s.textContent.length;
}
"""

DROP_STYLE = """
() => {
  document.querySelectorAll("style[data-probe]").forEach((s) => s.remove());
  return document.querySelectorAll("style[data-probe]").length;
}
"""

SCROLL_BODY = """
() => {
  const body = document.querySelector("[data-evt-body]");
  if (!body) return null;
  body.scrollTop = body.scrollHeight;
  return { scrollTop: body.scrollTop, max: body.scrollHeight - body.clientHeight };
}
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--headed", action="store_true")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    print("== A 普查（纯跑脚本，不经浏览器）==")
    line = census_quiet()
    res = parse_quiet(line)
    check("census_runs_quiet", res["count"] > 0, line)
    check("census_counts_both_files", res["count"] == 83 and res["max"] == 73,
          "%d 条 · min %d · 中位 %s · max %d" % (res["count"], res["min"], res["median"], res["max"]))
    only32 = parse_quiet(census_quiet(["game/src/data/events.ts"]))
    check("census_file_flag_works", only32["count"] == 32 and only32["max"] == 73,
          "--file events.ts → %d 条 · 中位 %s · max %d" % (only32["count"], only32["median"], only32["max"]))

    jpath = OUT.parent / "census.json"
    subprocess.run([sys.executable, "-X", "utf8", str(CENSUS), "--quiet", "--json", str(jpath)],
                   cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8")
    data = json.loads(jpath.read_text(encoding="utf-8"))
    shape_ok = len(data["events"]) == data["count"] and all(
        {"id", "bodyChars", "choices", "longestLabel"} <= set(e) for e in data["events"])
    check("census_json_shape", shape_ok, "%d 条带齐 id/bodyChars/choices/longestLabel" % len(data["events"]))
    check("census_histogram_sums", sum(h["count"] for h in data["histogram"]) == data["count"],
          "直方图合计 %d" % sum(h["count"] for h in data["histogram"]))

    longest = data["longest"]
    src = (ROOT / "game" / "src" / "data" / "events.ts").read_text(encoding="utf-8")
    # 独立复核：不信脚本的 bodyChars，自己在源码里把那条 body 字面量抠出来再数一遍。
    needle = 'body: "' + longest["body"][:10]
    line = next((l for l in src.splitlines() if needle in l), "")
    literal = line.split('body: "', 1)[1].rsplit('",', 1)[0] if 'body: "' in line else ""
    literal = literal.replace('\\"', '"').replace("\\\\", "\\")
    check("census_longest_matches_source", len(literal) == longest["bodyChars"] and len(literal) > 0,
          "源码里独立数到 %d 字符，脚本说 %d" % (len(literal), longest["bodyChars"]))
    print("    最长：%s · %s · %d 字" % (longest["id"], longest["title"], longest["bodyChars"]))

    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=not args.headed)
        ctx = browser.new_context(viewport={"width": 320, "height": 640}, is_mobile=True, has_touch=True,
                                  locale="zh-CN", timezone_id="Asia/Shanghai")
        pg = ctx.new_page()
        errors: list[str] = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(args.url, wait_until="load")
        pg.wait_for_timeout(260)

        print("\n== B 320×640 真实最长一条 ==")
        check("game_entered", pg.evaluate(ENTER), args.url)
        pinned = pg.evaluate(PIN, longest["id"])
        check("longest_event_pinned", pinned == "pinned", "%s → %s" % (longest["id"], pinned))
        pg.wait_for_timeout(80)

        # 引导卡的 z-index 是 72（guide.css，注释写明「压在面板之上」），事件弹窗只有 50。
        # 320 上引导卡正好落在弹窗右上角 ⇒ 关叉中心点命中的是 `.guide`。这是真缺陷（记 P870），
        # 本批不许改产品代码，所以：先把这次命中记下来当读数，再关掉引导卡量弹窗自己的几何。
        stack = pg.evaluate(CLOSE_STACK)
        if stack:
            # 判据只认「被谁挡住」：被 `.guide` 挡 = 已知布局缺陷（P870，引导卡 z-index 72 压在
            # z-index 50 的弹窗上），记读数不判红；被别的元素挡 = 新问题，直接红。
            known_ok = stack["self"] or stack["guideCovers"]
            check("close_not_covered_by_other", known_ok,
                  "命中 %s · self=%s · 被引导挡=%s · 栈 %s" %
                  (stack["topCls"], stack["self"], stack["guideCovers"], " > ".join(stack["stack"][:3])))
            known = {"blockedByGuide": bool(stack["guideCovers"]), "stack": stack["stack"],
                     "point": [round(stack["x"], 1), round(stack["y"], 1)]}
        else:
            known = {}
        guide = pg.evaluate(DISMISS_GUIDE)
        pg.wait_for_timeout(80)
        print("    引导卡 → %s（几何读数在关掉引导卡之后量）" % guide)

        m = pg.evaluate(MEASURE)
        if not m:
            check("modal_measurable", False, "拿不到 .eventbox/[data-evt-body]/[data-evt-close]")
            browser.close()
            return 1
        print("    正文 %d 字 · sh/ch %d/%d · 盒 %.1f–%.1f（视口 %d）" %
              (m["bodyLen"], m["bodySh"], m["bodyCh"], m["boxTop"], m["boxBottom"], m["vh"]))
        print("    关叉 %.1f×%.1f · 选项 %d · 说明可见 %s" %
              (m["closeW"], m["closeH"], len(m["choices"]), m["noteVisible"]))

        no_scroll_needed = m["bodySh"] <= m["bodyCh"] + 1
        check("real_body_is_short_enough", no_scroll_needed,
              "正文 %d 字 needScroll=%s（sh %d / ch %d）" % (m["bodyLen"], not no_scroll_needed, m["bodySh"], m["bodyCh"]))
        check("body_bottom_inside_box", m["bodyBottom"] <= m["boxBottom"] + 0.6,
              "正文底 %.1f ≤ 盒底 %.1f" % (m["bodyBottom"], m["boxBottom"]))
        check("box_inside_viewport", m["boxTop"] >= -0.6 and m["boxBottom"] <= m["vh"] + 0.6,
              "盒 %.1f–%.1f / 视口 %d" % (m["boxTop"], m["boxBottom"], m["vh"]))
        check("close_btn_tap_floor", m["closeW"] >= 43.4 and m["closeH"] >= 43.4 and m["closeHit"],
              "%.2f×%.2f · hit=%s（44 的亚像素判据，留 0.6 容差）" % (m["closeW"], m["closeH"], m["closeHit"]))
        choices_ok = bool(m["choices"]) and all(c["hit"] and c["bottom"] <= m["boxBottom"] + 0.6 for c in m["choices"])
        check("choices_visible_and_hit", choices_ok,
              "；".join("%s %.0f–%.0f hit=%s" % (c["text"], c["top"], c["bottom"], c["hit"]) for c in m["choices"]))
        pg.screenshot(path=str(OUT / "longest-320x640.png"))

        print("\n== C 判别力 1：注入 900 句必须变成要滚 ==")
        n = pg.evaluate(INJECT_TEXT, 900)
        pg.wait_for_timeout(60)
        inj = pg.evaluate(MEASURE)
        grew = inj["bodySh"] > inj["bodyCh"] * 3 and inj["bodyLen"] > 20000
        check("d_inject_900_needs_scroll", grew,
              "注入 %d 字 ⇒ sh %d / ch %d（真实 %d 字时 sh %d）" % (n, inj["bodySh"], inj["bodyCh"], m["bodyLen"], m["bodySh"]))
        scroll = pg.evaluate(SCROLL_BODY)
        touched = scroll and scroll["scrollTop"] > 0
        after = pg.evaluate(MEASURE)
        check("d_scroll_reaches_bottom", bool(touched) and after["bodyBottom"] <= after["boxBottom"] + 0.6,
              "scrollTop %s / max %s · 滚到底后正文底 %.1f ≤ 盒底 %.1f" %
              (scroll["scrollTop"] if scroll else None, scroll["max"] if scroll else None,
               after["bodyBottom"], after["boxBottom"]))
        check("d_choices_still_reachable", all(c["hit"] for c in after["choices"]) and after["closeHit"],
              "长正文下选项 %d 枚与关叉仍命中" % len(after["choices"]))
        pg.screenshot(path=str(OUT / "inject-900-scroll.png"))

        print("\n== D 判别力 2：摘掉 .eventbox 的 max-height 必须顶出视口 ==")
        pg.evaluate(DROP_STYLE)
        pg.evaluate(ADD_STYLE, ".eventmodal .eventbox{max-height:none !important;}")
        pg.wait_for_timeout(60)
        free = pg.evaluate(MEASURE)
        overflow = free["boxTop"] < -0.6 or free["boxBottom"] > free["vh"] + 0.6
        check("d_no_maxheight_overflows", overflow,
              "盒 %.1f–%.1f / 视口 %d ⇒ 越界 %s" % (free["boxTop"], free["boxBottom"], free["vh"], overflow))
        pg.screenshot(path=str(OUT / "no-maxheight-overflow.png"))
        pg.evaluate(DROP_STYLE)

        check("no_pageerror", not errors, "；".join(errors[:2]) if errors else "0")
        browser.close()

    ok = sum(1 for c in CHECKS if c["ok"])
    (OUT / "probe.json").write_text(json.dumps({"url": args.url, "longest": longest, "known": known, "checks": CHECKS},
                                               ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n%d/%d true · 证据 %s" % (ok, len(CHECKS), OUT))
    return 0 if ok == len(CHECKS) else 1


if __name__ == "__main__":
    sys.exit(main())
