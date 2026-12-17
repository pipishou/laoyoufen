# -*- coding: utf-8 -*-
"""批 MB18′ / P870 探针：事件弹窗压住首局引导卡，关叉点得到。

缺口原文（`docs/ACCEPTANCE.md` P870）：
  320×640 上引导卡 `z-index:72` 压在事件弹窗之上，关叉中心命中的是 `.guide`
  ⇒ 第一次玩的人碰上事件弹窗点不动 ×。
  判据：弹窗打开时把引导卡让位（降 z 或暂停），关叉 `elementFromPoint` 命中自身。

改前读数（dist = 471aaae 那一版，三档实测）：
  393×852 重叠 7,731 px²  · 关叉 hitSelf=True（这一档本来就没挡上）
  375×667 重叠 34,854 px² · 关叉 hitSelf=False，命中 `.guide .gbody`
  320×640 重叠 39,678 px² · 关叉 hitSelf=False，命中 `.guide .gbody`
改后：三档重叠 0 · 关叉命中自身 · 事件开着时引导卡 `display:none` · 关掉后自己回来。

跑法：
  python -X utf8 tools/gate/mb18_probe.py --url http://localhost:4346/
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
HUD_CSS = os.path.join(GAME, "src", "ui", "hud.css")
GUIDE_CSS = os.path.join(GAME, "src", "ui", "guide.css")
SIM = os.path.join(GAME, "src", "sim")

OK: list[str] = []
FAIL: list[str] = []
DETAIL: dict[str, object] = {}


def check(name: str, fn) -> bool:
    """fn 返回 True / False / (bool, 说明)。"""
    try:
        r = fn()
    except Exception as exc:  # noqa: BLE001
        r = (False, "异常：%r" % (exc,))
    if isinstance(r, tuple):
        good, note = r
    else:
        good, note = bool(r), ""
    if note:
        DETAIL[name] = note
    (OK if good else FAIL).append(name)
    print(("  ok   " if good else "  FAIL ") + name + (("  ← " + str(note)) if note and not good else ""))
    return good


def read(path: str) -> str:
    return io.open(path, encoding="utf-8").read()


def strip_comments(src: str) -> str:
    return re.sub(r"/\*[\s\S]*?\*/", "", src)


def rule_zindex(src: str, selector: str) -> int | None:
    clean = strip_comments(src)
    pat = re.escape(selector) + r"\s*\{([^{}]*)\}"
    m = re.search(pat, clean)
    if not m:
        return None
    # 批 MB58′（P1231）：层级改走 :root 的 --z-* token —— 解析 var(--z-x) 到数值
    z = re.search(r"z-index:\s*(?:var\((--[a-z0-9-]+)\)|(-?\d+))", m.group(1))
    if not z:
        return None
    if z.group(2) is not None:
        return int(z.group(2))
    return Z_TOKENS.get(z.group(1) or "")


Z_TOKENS: dict[str, int] = {}


def load_z_tokens(src: str) -> dict[str, int]:
    clean = strip_comments(src)
    return {name: int(v) for name, v in re.findall(r"(--z-[a-z0-9-]+):\s*(-?\d+)\s*;", clean)}


def run_vitest(rel: str) -> tuple[bool, str]:
    p = subprocess.run(
        ["npx.cmd" if os.name == "nt" else "npx", "vitest", "run", "--no-file-parallelism", rel],
        cwd=GAME, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    out = (p.stdout or "") + (p.stderr or "")
    m = re.search(r"Tests\s+(\d+) passed", out)
    n = int(m.group(1)) if m else 0
    return (p.returncode == 0 and n > 0, "vitest=%d rc=%d" % (n, p.returncode))


# ── 浏览器侧 ────────────────────────────────────────────────────────────────

ENTER = """
async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const q = (s) => document.querySelector(s);
  if (q('.sitecard[data-site="alley"]')) {
    q('.sitecard[data-site="alley"]').click(); await wait(60);
    const chip = document.querySelector("[data-chips] .chip");
    if (chip) { chip.click(); await wait(60); }
    if (q("[data-open]")) { q("[data-open]").click(); await wait(200); }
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
  const out = {};
  const g = document.querySelector(".guide");
  const m = document.querySelector(".eventmodal");
  const box = document.querySelector(".eventmodal .eventbox");
  const close = document.querySelector("[data-evt-close]");
  const choices = Array.from(document.querySelectorAll("[data-evt-choice]"));
  if (!m || !box || !close) return null;
  const rect = (el) => { const b = el.getBoundingClientRect(); return { x: b.x, y: b.y, w: b.width, h: b.height }; };
  const hitSelf = (el) => {
    const b = el.getBoundingClientRect();
    const e = document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2);
    return !!e && (e === el || el.contains(e));
  };
  const who = (el) => {
    const b = el.getBoundingClientRect();
    const e = document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2);
    if (!e) return "null";
    return ((e.className && typeof e.className === "string" ? e.className : e.tagName) || "").toString().slice(0, 40);
  };
  const gr = g ? rect(g) : null;
  const br = rect(box);
  let overlap = 0;
  if (gr) {
    const ox = Math.max(0, Math.min(gr.x + gr.w, br.x + br.w) - Math.max(gr.x, br.x));
    const oy = Math.max(0, Math.min(gr.y + gr.h, br.y + br.h) - Math.max(gr.y, br.y));
    overlap = Math.round(ox * oy);
  }
  out.modalZ = getComputedStyle(m).zIndex;
  out.guideZ = g ? getComputedStyle(g).zIndex : null;
  out.guideDisplay = g ? getComputedStyle(g).display : null;
  out.overlap = overlap;
  out.close = { hitSelf: hitSelf(close), who: who(close), w: rect(close).w, h: rect(close).h };
  out.choices = choices.map((el) => ({ text: (el.textContent || "").trim().slice(0, 10), hitSelf: hitSelf(el) }));
  return out;
}
"""

AFTER_CLOSE = """
() => {
  const g = document.querySelector(".guide");
  return {
    guideDisplay: g ? getComputedStyle(g).display : null,
    modalHidden: document.querySelector(".eventmodal").hidden,
  };
}
"""

CLOSE = """
() => {
  const b = document.querySelector("[data-evt-close]");
  if (!b) return false;
  b.click();
  return true;
}
"""


def run_viewport(pw, url: str, tag: str, w: int, h: int, inject: str = "") -> dict | None:
    b = pw.chromium.launch()
    ctx = b.new_context(
        viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=True, has_touch=True,
        user_agent=("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
                    "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"),
    )
    pg = ctx.new_page()
    errs: list[str] = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(url, wait_until="load")
    pg.wait_for_timeout(600)
    if inject:
        pg.add_style_tag(content=inject)
        pg.wait_for_timeout(120)
    if not pg.evaluate(ENTER):
        ctx.close(); b.close()
        return None
    pg.wait_for_timeout(400)
    pinned = pg.evaluate(PIN, "inspect")
    pg.wait_for_timeout(250)
    data = pg.evaluate(MEASURE)
    if data is None:
        ctx.close(); b.close()
        return None
    data["tag"] = tag
    data["pin"] = pinned
    data["pageerrors"] = errs
    if pg.evaluate(CLOSE):
        pg.wait_for_timeout(200)
        data["afterClose"] = pg.evaluate(AFTER_CLOSE)
    ctx.close()
    b.close()
    return data


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4346/")
    ap.add_argument("--out-dir", default=os.path.join(GAME, "data", "evidence", "mb18-2026-12-09", "mb18_probe"))
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)

    hud = read(HUD_CSS)
    guide_css = read(GUIDE_CSS)
    hud_clean = strip_comments(hud)
    Z_TOKENS.update(load_z_tokens(hud))

    # ── A 源码 ──────────────────────────────────────────────────────────────
    print("A 源码")

    def a_ladder():
        z_evt = rule_zindex(hud, ".eventmodal")
        z_guide = rule_zindex(guide_css, ".guide")
        z_toast = rule_zindex(hud, "#toasts")
        z_day = rule_zindex(hud, ".modal.dayreport")
        z_pref = rule_zindex(hud, ".modal.prefmodal")
        got = [z_guide, z_toast, z_evt, z_day, z_pref]
        return (got == [72, 80, 82, 90, 96], "梯子=%s（要 [72, 80, 82, 90, 96]）" % got)

    check("a_zindex_ladder", a_ladder)

    def a_has_rule():
        re_has = re.compile(r"html:has\(\.eventmodal:not\(\[hidden\]\)\)\s*([^{}]*)\{([^{}]*)\}")
        hits = re_has.findall(hud_clean)
        sel = " ".join(s for s, _ in hits)
        body = " ".join(b for _, b in hits)
        ok = (".guide" in sel and ".guiderestore" in sel and "display: none" in body and "visibility" not in body)
        return (ok, "命中=%d sel=%r" % (len(hits), sel[:60]))

    check("a_has_yield_rule", a_has_rule)

    def a_no_stale():
        raw = re.findall(r"\.eventmodal[^{}]*\{[^{}]*z-index:\s*(?:var\((--[a-z0-9-]+)\)|(-?\d+))", hud_clean)
        zs = [int(v) if v else int(Z_TOKENS.get(k, -1)) for k, v in raw]
        return (bool(zs) and all(z >= 80 for z in zs), "eventmodal z=%s（都要 ≥80）" % zs)

    check("a_no_stale_60", a_no_stale)

    def a_comment():
        return ("P870" in hud and "34,854" in hud and "39,678" in hud, "注释提到 P870 与两档实测重叠")

    check("a_comment_reason", a_comment)

    # ── B 行为（真跑测试）──────────────────────────────────────────────────
    print("B 行为")

    def b_tests():
        ok, note = run_vitest("tools/mb18.test.ts")
        n = int(re.search(r"\d+", note).group(0)) if re.search(r"\d+", note) else 0
        return (ok and n >= 4, note)

    check("b_mb18_tests", b_tests)

    # ── C 运行时 ────────────────────────────────────────────────────────────
    print("C 运行时")
    from playwright.sync_api import sync_playwright  # noqa: E402

    measured: dict[str, dict] = {}
    with sync_playwright() as pw:
        for tag, w, h in (("393x852", 393, 852), ("375x667", 375, 667), ("320x640", 320, 640)):
            d = run_viewport(pw, args.url, tag, w, h)
            if d is None:
                DETAIL["c_%s" % tag] = "量不到（事件弹窗没开）"
                FAIL.append("c_close_hittable_%s" % tag)
                print("  FAIL c_close_hittable_%s  ← 量不到" % tag)
                continue
            measured[tag] = d
            good = bool(d["close"]["hitSelf"]) and d["close"]["w"] >= 43.5 and d["close"]["h"] >= 43.5
            check("c_close_hittable_%s" % tag, lambda g=good, dd=d: (g, "z=%s who=%r w=%.1f h=%.1f" % (dd["modalZ"], dd["close"]["who"], dd["close"]["w"], dd["close"]["h"])))

        def c_yields():
            bad = [t for t, d in measured.items() if d["guideDisplay"] != "none"]
            return (not bad and measured, "开着时 display 不是 none 的档=%s" % bad)

        check("c_guide_yields", c_yields)

        def c_returns():
            bad = [t for t, d in measured.items() if (d.get("afterClose") or {}).get("guideDisplay") == "none" or not (d.get("afterClose") or {}).get("modalHidden")]
            return (not bad, "关掉后引导没回来/弹窗没关的档=%s" % bad)

        check("c_guide_returns", c_returns)

        def c_choices():
            d = measured.get("320x640") or {}
            ch = d.get("choices") or []
            return (len(ch) == 2 and all(c["hitSelf"] for c in ch), "320 档选项=%s" % [(c["text"], c["hitSelf"]) for c in ch])

        check("c_choices_hittable_320", c_choices)

        # ── D 判别力：把补丁注回去 ──────────────────────────────────────────
        print("D 判别力")
        # 批 MB63′（P1255）：按现几何重立判别力。
        # 旧注入只把 eventmodal 压到 60、把引导卡注回——但现行布局下引导卡在屏幕底部、
        # eventbox 在上半屏，两者不重叠，关叉仍可点 ⇒ 判别力失效（D 两条恒红）。
        # 现注入再让引导卡回到「盖在弹窗上面」的位置（顶到 top:0、加高、z-index 72 > 弹窗 60），
        # 复现「引导卡挡住事件弹窗关叉」的那个老事故形态；若 C 组守卫（弹窗期间隐藏引导卡）失效，
        # close.hitSelf 会变 False、overlap>10000，D 两条即红。
        INJECT_BACK = (".eventmodal{z-index:60 !important;}"
                       "html:has(.eventmodal:not([hidden])) .guide{display:flex !important;}"
                       "html:has(.eventmodal:not([hidden])) .guiderestore{display:block !important;}"
                       ".guide{position:fixed !important;left:0 !important;right:0 !important;"
                       "top:0 !important;bottom:auto !important;z-index:72 !important;}"
                       ".guide .gbody{min-height:320px !important;}")
        back = {}
        for tag, w, h in (("375x667", 375, 667), ("320x640", 320, 640)):
            d = run_viewport(pw, args.url, tag, w, h, inject=INJECT_BACK)
            if d:
                back[tag] = d

        def d_zback():
            if len(back) < 2:
                return (False, "注回后量不到：%s" % list(back))
            broke = [t for t, d in back.items() if not d["close"]["hitSelf"]]
            pairs = {t: (measured.get(t, {}).get("close", {}).get("hitSelf"), d["close"]["hitSelf"]) for t, d in back.items()}
            return (len(broke) == 2, "注回 60 后关叉命中：改后/注回 = %s（要都 False）" % pairs)

        check("d_zindex_back_breaks", d_zback)

        def d_overlap_back():
            ov = {t: d["overlap"] for t, d in back.items()}
            return (all(v > 10000 for v in ov.values()), "注回后重叠=%s（都要 >10000）" % ov)

        check("d_overlap_back", d_overlap_back)

    # ── E 经济未动 ──────────────────────────────────────────────────────────
    print("E 经济")

    def e_econ():
        # queueMax / patienceScale 在 data/balance.ts 的 FLOW_DEFAULTS 里，不在 sim/ 下（批 MB16′ 在 P838 的
        # 判别力脚本里踩过同一个找错地方）；MARKET_CHANCE / MARKET_CAP 在 sim/market.ts。
        want = {"queueMax": 12, "patienceScale": 1.5, "MARKET_CHANCE": 0.34, "MARKET_CAP": 0.35}
        found = {}
        for p in (os.path.join(GAME, "src", "data", "balance.ts"), os.path.join(SIM, "market.ts")):
            if not os.path.exists(p):
                continue
            src = read(p)
            for k in list(want):
                m = re.search(r"\b%s\b\s*[:=]\s*([0-9.]+)" % k, src)
                if m:
                    found[k] = float(m.group(1))
        bad = {k: (v, found.get(k)) for k, v in want.items() if found.get(k) != v}
        return (not bad, "读到 %s；不一致 %s" % (found, bad))

    check("e_econ_untouched", e_econ)

    # ── F 页面错 ────────────────────────────────────────────────────────────
    print("F 页面")

    def f_errors():
        errs = []
        for d in measured.values():
            errs.extend(d.get("pageerrors") or [])
        return (not errs, "pageerror=%d" % len(errs))

    check("f_no_pageerror", f_errors)

    report = {
        "ok": OK,
        "fail": FAIL,
        "detail": DETAIL,
        "url": args.url,
        "measured": measured,
        "injected_back": {"tags": list(back), "overlap": {t: d["overlap"] for t, d in back.items()}},
        "note": "C 段三档真跑：事件弹窗 pin=inspect，量关叉/选项 elementFromPoint；D 段把 z-index 60 与引导 display:flex 注回去",
    }
    path = os.path.join(args.out_dir, "probe.json")
    with io.open(path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print("\n%d/%d true → %s" % (len(OK), len(OK) + len(FAIL), os.path.relpath(path, ROOT)))
    if FAIL:
        print("红的：", FAIL)
    return 0 if not FAIL else 1


if __name__ == "__main__":
    sys.exit(main())
