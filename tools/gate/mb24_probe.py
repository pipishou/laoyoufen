# -*- coding: utf-8 -*-
"""批 MB24′ 主窗探针：横屏字号按落屏反算（P950）· `#right` 让位量从变量推导（P961）·
底栏折叠三态与收起后的入口（P962）。

跑法（先起 preview：`cd game; npx vite preview --port 4346 --strictPort`）：

    python -X utf8 tools/gate/mb24_probe.py --url http://localhost:4346/

判据分五组：A 源码 / B 真跑测试 / C 运行时 / D 判别力 / E 数值纪律 + F 页面错。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
GAME = ROOT / "game"
TYPE_CSS = GAME / "src/ui/type-scale.css"
RESP_CSS = GAME / "src/ui/hud.responsive.css"
DOCK_TS = GAME / "src/ui/phoneDock.ts"
EVIDENCE = GAME / "data/evidence/mb24-2026-12-10/mb24_probe"

ENTER_JS = """
() => {
  document.querySelector('.sitecard[data-site="alley"]')?.click();
  document.querySelector('[data-chips] .chip')?.click();
  document.querySelector('[data-open]')?.click();
  return true;
}
"""

MEASURE_JS = """
() => {
  const stage = document.getElementById('stage');
  const dock = document.getElementById('phone-dock');
  const right = document.getElementById('right');
  const note = document.querySelector('#phone-dock .pd-collapsed-note');
  const tabs = document.querySelectorAll('#phone-dock .pd-status > .btn');
  // 自定义属性直接读出来可能是 `calc(...)` 原文或空串 ⇒ 用临时元素量宽度（与 measure 脚本同法）
  const resolveIn = (host, name) => {
    const probe = document.createElement('div');
    probe.style.cssText = 'position:absolute;left:-9999px;visibility:hidden;width:var(' + name + ')';
    (host || document.body).appendChild(probe);
    const w = parseFloat(getComputedStyle(probe).width) || 0;
    probe.remove();
    return w;
  };
  const csRoot = getComputedStyle(document.documentElement);
  const scale = parseFloat(csRoot.getPropertyValue('--stage-scale')) || 1;
  const t0 = resolveIn(stage || document.body, '--t-0');
  const inv = parseFloat(csRoot.getPropertyValue('--stage-inv')) || 1;
  const st = window.__laoyou && window.__laoyou.state;
  return {
    t0stage: +t0.toFixed(2),
    t0screen: +(t0 * scale).toFixed(2),
    inv: +inv.toFixed(4),
    dock: dock ? +dock.getBoundingClientRect().height.toFixed(1) : null,
    dockVisible: !!dock && dock.getBoundingClientRect().height > 0,
    collapsed: document.body.classList.contains('dock-collapsed'),
    noteVisible: !!note && note.getBoundingClientRect().height > 0 && getComputedStyle(note).display !== 'none',
    tabsShown: [...tabs].filter((b) => b.getBoundingClientRect().height > 0).length,
    reserve: csRoot.getPropertyValue('--right-reserve').trim(),
    rightMaxH: right ? getComputedStyle(right).maxHeight : null,
    rightH: right ? +right.getBoundingClientRect().height.toFixed(1) : null,
    phase: st ? st.phase : null,
    vh: innerHeight,
  };
}
"""


def src(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def run_vitest() -> tuple[int, str]:
    p = subprocess.run(
        ["npx.cmd", "vitest", "run", "--no-file-parallelism", "tools/mb24.test.ts"],
        cwd=str(GAME), capture_output=True, text=True, timeout=600,
    )
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def open_open(page, url: str) -> None:
    page.goto(url, wait_until="domcontentloaded")
    page.wait_for_selector(".sitecard", timeout=30000)
    page.evaluate(ENTER_JS)
    page.wait_for_timeout(400)
    page.evaluate("() => document.querySelector('[data-openpill]')?.click()")
    page.wait_for_function("() => window.__laoyou && window.__laoyou.state.phase === 'open'", timeout=30000)
    page.wait_for_timeout(600)


def measure(page, inject: str | None = None) -> dict:
    if inject:
        page.add_style_tag(content=inject)
        page.wait_for_timeout(400)
    return page.evaluate(MEASURE_JS)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4346/")
    ap.add_argument("--json", default=str(EVIDENCE / "probe.json"))
    args = ap.parse_args()

    type_css, resp_css, dock_ts = src(TYPE_CSS), src(RESP_CSS), src(DOCK_TS)
    rows: list[dict] = []

    def add(group: str, name: str, ok: bool, note: str) -> None:
        rows.append({"group": group, "name": name, "ok": bool(ok), "note": note})

    # ── A 源码
    land = type_css[type_css.find('html[data-stage="landscape"]'):]
    caps = dict(re.findall(r"(--t-[0-4]): min\((\d+)px, max\(", land))
    add("A", "a_landscape_tokens",
        # 批 MB25′（P976）：t-5 不再是拍出来的 44px，改成跟 --t-4 按 34/22 的比导出；
        # 这里守两条：上限那五档还在，且横屏块里的 t-5 必须是比例式、不许再出现字面 px。
        len(caps) == 5 and all(int(v) >= 40 for v in caps.values())
        and "--t-5: calc(var(--t-4) * 1.5455);" in land
        and "--t-5: 44px" not in type_css,
        "横屏六档上限 %s；t-5 由 t-4 导出" % (caps,))
    add("A", "a_desktop_untouched",
        "--t-0: min(20px, max(13.5px, calc(13.5px * var(--stage-inv, 1))));" in type_css
        and "--t-0: calc(14px * var(--stage-inv, 1.5361));" in type_css,
        "基础档与桌面覆盖档都还在")
    add("A", "a_right_reserve",
        "--right-reserve: calc(56px + 14px);" in resp_css
        and "max-height: calc(100% - var(--right-reserve));" in resp_css
        and "calc(100% - 70px)" not in resp_css,
        "让位量由变量推导，字面量 0 处")
    add("A", "a_dock_three_state",
        "function readCollapsed(): boolean | null {" in dock_ts
        and 'setItem(COLLAPSED_KEY, on ? "1" : "0")' in dock_ts
        and 'return mode === "strip" && vh < 420;' in dock_ts
        and "if (stored === null) collapsed = autoCollapsedFor(mode, window.innerHeight);" in dock_ts,
        "三态存储 + 420 阈值 + 只在「没设过」时用默认值")
    add("A", "a_collapsed_rules",
        "body.dock-collapsed #phone-dock .pd-collapsed-note {\n  display: inline;" in resp_css
        and "body.dock-collapsed #phone-dock .pd-status > .btn {" in resp_css
        and "  applyCollapsed();\n  // Safari 14 之前只有 addListener" in dock_ts,
        "提示只在收起时出现 · 页签收进展开态 · 初次进入就画上")

    # ── B 真跑测试
    rc, out = run_vitest()
    m = re.search(r"Tests\s+(\d+) passed", out)
    add("B", "b_mb24_tests", rc == 0 and bool(m) and int(m.group(1)) >= 10,
        "%s passed · rc=%d" % (m.group(1) if m else "0", rc))

    # ── C / D 运行时与判别力
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        errs: list[str] = []

        def page_for(w: int, h: int, touch: bool):
            ctx = browser.new_context(viewport={"width": w, "height": h}, has_touch=touch,
                                      is_mobile=touch, device_scale_factor=1)
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: errs.append(str(e)))
            return ctx, pg

        # 667×375（strip + 触屏）
        ctx, pg = page_for(667, 375, True)
        open_open(pg, args.url)
        m667 = measure(pg)
        add("C", "c_t0_667", m667["t0screen"] >= 13.4,
            "t-0 落屏 %.2f（改前 6.69）· 舞台 inv %.4f" % (m667["t0screen"], m667["inv"]))
        add("C", "c_dock_collapsed", m667["collapsed"] and (m667["dock"] or 999) <= 60 and m667["noteVisible"],
            "底栏 %.0f · 收起=%s · 提示可见=%s（改前 118）" % (m667["dock"] or 0, m667["collapsed"], m667["noteVisible"]))
        add("C", "c_tabs_hidden", m667["tabsShown"] == 0,
            "收起态可见页签 %d 枚" % m667["tabsShown"])
        # 自定义属性的原值读出来还是 `calc(56px + 14px)`（浏览器不替你算），所以判**算完的 maxHeight**
        add("C", "c_reserve_computed",
            m667["rightMaxH"] in ("calc(100% - 70px)", "calc(100% - 70px)") and (m667["rightH"] or 0) > 0,
            "--right-reserve 原文 %s ⇒ #right maxH %s · 高 %.1f" % (m667["reserve"], m667["rightMaxH"], m667["rightH"] or 0))

        # 展开：页签回来、底栏变高（同一台机器上按 toggle）
        pg.evaluate("() => document.querySelector('#phone-dock .pd-toggle')?.click()")
        pg.wait_for_timeout(500)
        m667x = measure(pg)
        add("C", "c_expand_restores", (not m667x["collapsed"]) and m667x["tabsShown"] >= 5
            and (m667x["dock"] or 0) >= 100,
            "展开后底栏 %.0f · 页签 %d 枚 · collapsed=%s" % (m667x["dock"] or 0, m667x["tabsShown"], m667x["collapsed"]))

        # 判别力 1：把横屏上限注回 20px（原来那套）
        ctx2, pg2 = page_for(667, 375, True)
        open_open(pg2, args.url)
        mcap = measure(
            pg2,
            'html[data-stage="landscape"]{--t-0: min(20px, max(13.5px, calc(13.5px * var(--stage-inv, 1)))) !important;}',
        )
        add("D", "d_cap_back_breaks", mcap["t0screen"] < 10,
            "注回 `min(20px,…)` ⇒ t-0 落屏 %.2f（判据要的是 ≥13.4；改前实测 6.69）" % mcap["t0screen"])
        ctx2.close()

        # 判别力 2：展开态（底栏 118）上手动加 `dock-collapsed` 类 ⇒ 应当掉到收起态高度
        ctx3, pg3 = page_for(667, 375, True)
        open_open(pg3, args.url)
        pg3.evaluate("() => document.querySelector('#phone-dock .pd-toggle')?.click()")
        pg3.wait_for_timeout(500)
        m_open_now = measure(pg3)
        pg3.evaluate("() => document.body.classList.add('dock-collapsed')")
        pg3.wait_for_timeout(400)
        m_forced = measure(pg3)
        add("D", "d_dock_class_drives", (m_open_now["dock"] or 0) > 100
            and (m_forced["dock"] or 999) <= 60,
            "展开 %.0f → 手动加类后 %.0f（收起是 CSS 的事）"
            % (m_open_now["dock"] or 0, m_forced["dock"] or 0))

        # 判别力 3：把让位量注小 ⇒ #right 变高（判据里 `--right-reserve` 不是摆设）
        pg3.evaluate("() => document.body.classList.remove('dock-collapsed')")
        pg3.wait_for_timeout(300)
        base_right = measure(pg3)["rightH"] or 0
        mres = measure(
            pg3,
            'html[data-stage="landscape"]{--right-reserve: 120px !important;}',
        )
        add("D", "d_reserve_used", (mres["rightH"] or 0) < base_right - 10,
            "让位放大到 120px ⇒ #right 高 %.1f（70px 时 %.1f）" % (mres["rightH"] or 0, base_right))
        ctx3.close()

        ctx.close()

        # 桌面档：字号与改前逐位相同，没有底栏
        ctx, pg = page_for(1440, 900, False)
        open_open(pg, args.url)
        m1440 = measure(pg)
        add("C", "c_desktop_untouched",
            abs(m1440["t0screen"] - 15.82) < 0.05 and not m1440["dockVisible"],
            "1440×900 t-0 落屏 %.2f（改前 15.82）· 底栏 %s" % (m1440["t0screen"], m1440["dock"]))
        ctx.close()
        browser.close()

    add("F", "f_no_pageerror", len(errs) == 0, "页面错 %d 条%s" % (len(errs), ("：" + errs[0][:120]) if errs else ""))

    # ── E 数值纪律
    econ = {}
    for key in ("queueMax", "patienceScale"):
        mm = re.search(r"^\s*%s\s*:\s*([\d.]+)" % key, src(GAME / "src/data/balance.ts"), re.M)
        econ[key] = mm.group(1) if mm else "?"
    for key, path in (("MARKET_CHANCE", "src/sim/market.ts"), ("MARKET_CAP", "src/sim/market.ts")):
        mm = re.search(r"^\s*(?:export\s+)?(?:const\s+)?%s\s*[:=]\s*([\d.]+)" % key, src(GAME / path), re.M)
        econ[key] = mm.group(1) if mm else "?"
    add("E", "e_econ_untouched",
        econ == {"queueMax": "12", "patienceScale": "1.5", "MARKET_CHANCE": "0.34", "MARKET_CAP": "0.35"},
        "queueMax %s · patienceScale %s · MARKET_CHANCE %s · MARKET_CAP %s"
        % (econ["queueMax"], econ["patienceScale"], econ["MARKET_CHANCE"], econ["MARKET_CAP"]))

    ok = sum(1 for r in rows if r["ok"])
    out = {"url": args.url, "total": len(rows), "passed": ok,
           "checks": rows, "econ": econ, "pageerrors": errs}
    dest = Path(args.json)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    for r in rows:
        print("%s %-22s %s" % ("ok  " if r["ok"] else "FAIL", r["name"], r["note"]))
    print("== %d/%d ==  %s" % (ok, len(rows), dest))
    return 0 if ok == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
