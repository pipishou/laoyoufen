# -*- coding: utf-8 -*-
"""批 MB10′ 探针：P787（dock 不再自己写 44px）+ P788（面板里的可点元素都有地板）。

判据分两段，**按指针类型分开算**：
- 粗指针（触屏，`has_touch=True`）：高 ≥ 44 屏幕像素 **且** 宽 ≥ 28（比 WCAG 2.5.8 的 24×24 严）；
- 细指针（鼠标）：≥ 24×24（WCAG 2.5.8 AA 的地板，不是 Apple HIG 的 44 —— 鼠标不需要胖手指）。

为什么不统一按 44 算：320×640 上配方的 `.mbtn` 是 `repeat(3,1fr)` 的格子，硬塞 44 会横向溢出；
高度仍是 44，宽度 39.3 > 28，靠相邻间距够分。这条例外写在这里，也写进文档。

用法：
    python -X utf8 tools/gate/mb10_probe.py --url http://localhost:4248/
    python -X utf8 tools/gate/mb10_probe.py --url http://localhost:4246/   # 构建产物
"""
import argparse
import io
import json
import os
import re
import subprocess
import sys

from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
GAME = os.path.join(ROOT, "game")
HUD_CSS = os.path.join(GAME, "src", "ui", "hud.css")
RESP = os.path.join(GAME, "src", "ui", "hud.responsive.css")
BALANCE = os.path.join(GAME, "src", "data", "balance.ts")
MARKET = os.path.join(GAME, "src", "sim", "market.ts")

OK, FAIL, DETAIL = [], [], {}
TOUCH_FLOOR = (44.0, 28.0)
FINE_FLOOR = (24.0, 24.0)


def check(name, fn):
    try:
        res = fn()
    except Exception as exc:  # noqa: BLE001 —— 探针里任何异常都算红，但要留名字
        FAIL.append(name)
        DETAIL[name] = f"EXC {type(exc).__name__}: {exc}"
        print(f"  ✗ {name} · EXC {type(exc).__name__}: {exc}")
        return False
    if isinstance(res, tuple):
        verdict, note = res
    else:
        verdict, note = res, ""
    (OK if verdict else FAIL).append(name)
    DETAIL[name] = note
    print(f"  {'✓' if verdict else '✗'} {name}" + (f" · {note}" if note else ""))
    return verdict


def read(path):
    return io.open(path, encoding="utf-8", newline="").read().replace("\r\n", "\n")


def strip_comments(src):
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    return re.sub(r"(?<!:)//[^\n]*", "", src)


def run_vitest(rel):
    p = subprocess.run(
        ["npx.cmd", "vitest", "run", "--no-file-parallelism", rel],
        cwd=GAME, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600,
    )
    out = (p.stdout or "") + (p.stderr or "")
    m = re.search(r"Tests\s+(\d+) passed", out)
    return (int(m.group(1)) if m else 0), p.returncode


# ---------- 页面侧脚本 ----------

COLLECT = r"""
() => {
  const TAGS = new Set(['button','a','input','select','textarea']);
  const sel = 'button, [role="button"], a[href], input[type="range"], input[type="checkbox"], [data-act], [data-tab], [data-pref], [data-mact]';
  const out = [];
  for (const el of document.querySelectorAll(sel)) {
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none' || cs.opacity === '0') continue;
    if (el.closest('[hidden]')) continue;
    if (!(r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth)) continue;
    const act = el.getAttribute('data-act') || el.getAttribute('data-tab') || el.getAttribute('data-pref') || el.getAttribute('data-mact') || '';
    if (!TAGS.has(el.tagName.toLowerCase()) && !act) continue;
    out.push({ cls: (el.className && el.className.toString ? el.className.toString() : '').split(/\s+/).slice(0,2).join('.'),
               act, w: Math.round(r.width*10)/10, h: Math.round(r.height*10)/10,
               text: (el.textContent||'').replace(/\s+/g,' ').trim().slice(0,16) });
  }
  return out;
}
"""

SCROLLER = r"""
() => {
  const cands = Array.from(document.querySelectorAll('.modalbody, .pane:not([hidden]), .prefbody, .body, .rgrid'));
  const box = cands.map(el => ({ el, r: el.getBoundingClientRect() }))
    .filter(o => o.r.height > 40 && o.el.scrollHeight > o.el.clientHeight + 4)
    .sort((a, b) => b.r.height - a.r.height)[0];
  if (!box) return null;
  box.el.scrollTop += Math.max(140, (box.el.scrollHeight - box.el.clientHeight) / 5);
  return box.el.scrollTop;
}
"""

DOCK = r"""
() => {
  const dock = document.getElementById('phone-dock');
  if (!dock) return { present: false };
  const cs = getComputedStyle(dock);
  const btns = Array.from(dock.querySelectorAll('button, [role="button"]')).map(b => {
    const r = b.getBoundingClientRect();
    return { cls: b.className.toString().slice(0, 20), w: Math.round(r.width*10)/10, h: Math.round(r.height*10)/10,
             minH: getComputedStyle(b).minHeight, minW: getComputedStyle(b).minWidth };
  });
  return { present: true, mode: dock.getAttribute('data-mode'), display: cs.display, btns };
}
"""


def open_app(pg):
    """开张流程全部走 DOM 点击。

    strip 形态下 `#phone-dock` 是 `position: fixed; bottom: 0`，正好压住开张对话框的
    「开张营业」按钮 —— Playwright 的命中测试会一直 retry 到超时。这里量的不是
    「开张按钮点不点得中」，所以直接用 `el.click()`。
    """
    pg.goto(URL, wait_until="load")
    pg.wait_for_timeout(700)
    pg.evaluate("() => document.querySelector('[data-site=\\\"alley\\\"]').click()")
    pg.wait_for_timeout(250)
    pg.evaluate("""() => { const c = document.querySelector('[data-chips] .chip'); if (c) c.click(); }""")
    pg.wait_for_timeout(250)
    pg.evaluate("() => document.querySelector('[data-open]').click()")
    pg.wait_for_timeout(800)
    pg.evaluate("""() => { const s = document.querySelector('[data-guide-skip]'); if (s) s.click(); }""")
    pg.wait_for_timeout(300)


def collect_views(pg):
    rows = []
    rows += pg.evaluate(COLLECT)
    pg.evaluate("() => document.querySelector('[data-prefs]').click()")
    pg.wait_for_timeout(450)
    rows += pg.evaluate(COLLECT)
    pg.evaluate("() => document.querySelector('[data-prefs-close]').click()")
    pg.wait_for_timeout(250)
    pg.evaluate("() => document.querySelector('[data-tab=\"shop\"]').click()")
    pg.wait_for_timeout(600)
    for _ in range(8):
        rows += pg.evaluate(COLLECT)
        if pg.evaluate(SCROLLER) is None:
            break
        pg.wait_for_timeout(200)
    pg.evaluate("() => document.querySelector('[data-tab=\"recipe\"]').click()")
    pg.wait_for_timeout(600)
    for _ in range(6):
        rows += pg.evaluate(COLLECT)
        if pg.evaluate(SCROLLER) is None:
            break
        pg.wait_for_timeout(200)
    pg.keyboard.press("Escape")
    pg.wait_for_timeout(250)
    return rows


def violations(rows, floor):
    hmin, wmin = floor
    bad = [r for r in rows if r["h"] < hmin - 0.01 or r["w"] < wmin - 0.01]
    uniq, seen = [], set()
    for r in bad:
        k = (r["cls"], r["act"], r["text"], r["w"], r["h"])
        if k in seen:
            continue
        seen.add(k)
        uniq.append(r)
    return uniq


def survey(browser, w, h, touch, inject=None):
    ctx = browser.new_context(viewport={"width": w, "height": h}, has_touch=touch, is_mobile=touch,
                              device_scale_factor=1, reduced_motion="reduce")
    pg = ctx.new_page()
    errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" and "/laoyou-api/" not in (
        (m.location or {}).get("url", "") if isinstance(m.location, dict) else "") else None)
    open_app(pg)
    if inject:
        pg.add_style_tag(content=inject)
        pg.wait_for_timeout(250)
    rows = collect_views(pg)
    ctx.close()
    return rows, [e for e in errs if "Failed to load resource" not in e]


def dock_at(browser, w, h):
    ctx = browser.new_context(viewport={"width": w, "height": h}, has_touch=True, is_mobile=True,
                              device_scale_factor=1, reduced_motion="reduce")
    pg = ctx.new_page()
    open_app(pg)
    data = pg.evaluate(DOCK)
    ctx.close()
    return data


def main():
    global URL
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4248/")
    ap.add_argument("--out-dir", default=os.path.join(GAME, "data", "evidence", "mb10-2026-12-07", "mb10_probe"))
    args = ap.parse_args()
    URL = args.url
    os.makedirs(args.out_dir, exist_ok=True)
    print(f"批 MB10′ 探针 · {URL}")

    hud_css = read(HUD_CSS)
    resp = read(RESP)

    # ---------------- A 源码 ----------------
    def a_pickbtn_rule():
        i = hud_css.find(".pickbtn {")
        ok = i > -1 and "display: inline-flex" in hud_css[i:i + 400]
        return ok, "`.pickbtn` 原来一条规则都没有，现在有壳"

    def a_floor_list():
        i = hud_css.find(".pane .pickbtn,")
        tail = hud_css[i:i + 900] if i > -1 else ""
        need = [".pane button,", "min-height: var(--tap-floor", ".pane .qb"]
        return all(n in tail for n in need), f"地板名单命中 {sum(n in tail for n in need)}/3"

    def a_single_def():
        # 注释里也会写「--tap-floor: …」当说明文字，先剥注释再数（第一版就是这么假红的）
        defs = re.findall(r"--tap-floor:[ \t]*[^\n;]+;", strip_comments(hud_css) + "\n" + strip_comments(resp))
        return defs == ["--tap-floor: max(44px, var(--tap-min));"], f"定义 {len(defs)} 处"

    def a_dock_no_bare():
        i = resp.find("#phone-dock")
        seg = resp[i:i + 12000] if i > -1 else ""
        bare = re.findall(r"min-(?:height|width):\s*44px", seg)
        uses = seg.count("var(--tap-floor")
        return (not bare) and uses >= 6, f"裸 44px {len(bare)} 处 · 吃变量 {uses} 处"

    def a_dock_reachable_note():
        src = read(os.path.join(GAME, "src", "ui", "phoneDock.ts"))
        return 'if (!v.coarse) return "off";' in src, "细指针下 dock 按设计不出现（判据要按这个写）"

    check("a_pickbtn_rule", a_pickbtn_rule)
    check("a_floor_list", a_floor_list)
    check("a_single_def", a_single_def)
    check("a_dock_no_bare", a_dock_no_bare)
    check("a_dock_reachable_note", a_dock_reachable_note)

    # ---------------- B 行为 ----------------
    def b_mb10_tests():
        n, code = run_vitest("tools/mb10.test.ts")
        return (code == 0 and n >= 7), f"{n} passed"

    check("b_mb10_tests", b_mb10_tests)

    # ---------------- C 运行时普查 ----------------
    probe_json = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()

        def c_phone_floor():
            notes = []
            bad_total = 0
            for tag, w, h in [("393x852", 393, 852), ("375x667", 375, 667), ("320x640", 320, 640)]:
                rows, errs = survey(browser, w, h, True)
                bad = violations(rows, TOUCH_FLOOR)
                probe_json[tag] = {"total": len(rows), "bad": len(bad), "sample": bad[:6], "errs": errs}
                notes.append(f"{tag} {len(rows)}/{len(bad)}")
                bad_total += len(bad)
            return bad_total == 0, " · ".join(notes)

        def c_fine_floor():
            rows, errs = survey(browser, 1440, 900, False)
            bad = violations(rows, FINE_FLOOR)
            probe_json["1440x900"] = {"total": len(rows), "bad": len(bad), "sample": bad[:6], "errs": errs}
            return len(bad) == 0, f"{len(rows)}/{len(bad)}"

        def c_dock_docked():
            d = dock_at(browser, 768, 1024)
            probe_json["dock-768x1024"] = d
            if not d.get("present"):
                return False, "dock 不存在"
            bad = [b for b in d["btns"] if b["w"] < 43.5 or b["h"] < 43.5]
            return len(bad) == 0 and d["mode"] == "docked", f"mode={d['mode']} · {len(d['btns'])} 枚 · 不达标 {len(bad)}"

        def c_dock_strip():
            d = dock_at(browser, 667, 375)
            probe_json["dock-667x375"] = d
            if not d.get("present"):
                return False, "dock 不存在"
            bad = [b for b in d["btns"] if b["w"] < 43.5 or b["h"] < 43.5]
            return len(bad) == 0 and d["mode"] == "strip", f"mode={d['mode']} · {len(d['btns'])} 枚 · 不达标 {len(bad)}"

        check("c_phone_floor", c_phone_floor)
        check("c_fine_floor", c_fine_floor)
        check("c_dock_docked", c_dock_docked)
        check("c_dock_strip", c_dock_strip)

        # ---------------- D 判别力 ----------------
        def d_floor_collapse():
            rows, _ = survey(browser, 375, 667, True, inject=":root{--tap-floor:0px !important}")
            bad = violations(rows, TOUCH_FLOOR)
            probe_json["inject-floor-0"] = {"bad": len(bad), "sample": bad[:4]}
            return len(bad) >= 8, f"注入 --tap-floor:0 ⇒ 不达标 {len(bad)} 条（应 ≥8）"

        def d_net_removed():
            rows, _ = survey(browser, 393, 852, True,
                             inject=".pane button,.pane .pickbtn{min-height:0 !important}")
            bad = violations(rows, TOUCH_FLOOR)
            probe_json["inject-net-off"] = {"bad": len(bad), "sample": bad[:4]}
            return len(bad) >= 8, f"摘掉兜底规则 ⇒ 不达标 {len(bad)} 条（应 ≥8）"

        def d_dock_collapse():
            ctx = browser.new_context(viewport={"width": 768, "height": 1024}, has_touch=True, is_mobile=True,
                                       device_scale_factor=1, reduced_motion="reduce")
            pg = ctx.new_page()
            open_app(pg)
            pg.add_style_tag(content="#phone-dock button{min-height:0 !important;min-width:0 !important}")
            pg.wait_for_timeout(250)
            d = pg.evaluate(DOCK)
            ctx.close()
            bad = [b for b in d.get("btns", []) if b["w"] < 43.5 or b["h"] < 43.5]
            probe_json["inject-dock"] = {"bad": len(bad)}
            return len(bad) >= 3, f"摘掉 dock 地板 ⇒ 不达标 {len(bad)} 枚（应 ≥3）"

        check("d_floor_collapse", d_floor_collapse)
        check("d_net_removed", d_net_removed)
        check("d_dock_collapse", d_dock_collapse)
        browser.close()

    # ---------------- E 经济没动 ----------------
    def e_econ():
        bal = strip_comments(read(BALANCE))
        mkt = strip_comments(read(MARKET))
        want = {"queueMax": "12", "patienceScale": "1.5"}
        miss = [k for k, v in want.items() if not re.search(rf"{k}\s*:\s*{re.escape(v)}\b", bal)]
        miss += [k for k, v in {"MARKET_CHANCE": "0.34", "MARKET_CAP": "0.35"}.items()
                 if not re.search(rf"{k}\s*=\s*{re.escape(v)}\b", mkt)]
        return not miss, f"缺 {miss}" if miss else "queueMax 12 · patienceScale 1.5 · MARKET_CHANCE 0.34 · MARKET_CAP 0.35"

    check("e_econ_untouched", e_econ)

    # ---------------- F 页面无真错 ----------------
    def f_no_pageerror():
        errs = []
        for tag in probe_json:
            errs += [e for e in probe_json[tag].get("errs", []) if "laoyou-api" not in e]
        return not errs, f"{len(errs)} 条" if errs else "0 条"

    check("f_no_pageerror", f_no_pageerror)

    total = len(OK) + len(FAIL)
    print(f"\n{len(OK)}/{total} true")
    io.open(os.path.join(args.out_dir, "probe.json"), "w", encoding="utf-8").write(
        json.dumps({"url": URL, "ok": OK, "fail": FAIL, "detail": DETAIL, "readings": probe_json},
                   ensure_ascii=False, indent=1))
    print("→", os.path.join(args.out_dir, "probe.json"))
    return 0 if not FAIL else 1


if __name__ == "__main__":
    sys.exit(main())
