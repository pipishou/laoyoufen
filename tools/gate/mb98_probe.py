# -*- coding: utf-8 -*-
"""MB98′ 探针：classic 宽屏 V6 工作台式布局（左今日招牌/工序，右候餐，月度热潮抽屉）。"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "game" / "data" / "evidence" / "mb98-2026-12-28"


def enter_classic(pg, base, seed=11):
    pg.goto(f"{base.rstrip('/')}/?mode=classic&seed={seed}", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(700)


SNAP = """() => {
  const d=document.documentElement;
  const R=(s)=>{const e=document.querySelector(s); if(!e) return null; const r=e.getBoundingClientRect(), cs=getComputedStyle(e); return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),right:+r.right.toFixed(1),bottom:+r.bottom.toFixed(1),disp:cs.display,vis:cs.visibility,fs:cs.fontSize,pe:cs.pointerEvents};};
  const cv=document.querySelector('.classic-v5-bg');
  return {vw:innerWidth,vh:innerHeight,sw:d.scrollWidth,skin:d.dataset.classicSkin||'',stage:R('#stage'),bg:R('.classic-v5-bg'),bgReady:cv?.dataset.v5Ready||'',bgIssues:cv?.dataset.v5Issues||'',
    more:R('.morebtn'),left:R('#left'),float:R('#float'),cook:R('#cook'),right:R('#right'),tray:R('#tray'),bottom:R('#bottombar'),
    pd:document.body.classList.contains('pd-more'),leftText:document.querySelector('#left')?.innerText||'',floatText:document.querySelector('#float')?.innerText||'',
    tabs:Array.from(document.querySelectorAll('#bottombar [data-tab]')).map(e=>({t:e.textContent.trim(),r:(()=>{const r=e.getBoundingClientRect();return {w:+r.width.toFixed(1),h:+r.height.toFixed(1),x:+r.x.toFixed(1),y:+r.y.toFixed(1)}})()})),
    visibleModals:Array.from(document.querySelectorAll('.modal')).filter(e=>!e.hidden && getComputedStyle(e).display!=='none').map(e=>e.className)};
}"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4261/")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    checks = []
    errors = []

    def add(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})
        print(("PASS " if ok else "FAIL ") + cid, json.dumps(detail, ensure_ascii=False))

    def hook(page, tag):
        page.on("pageerror", lambda e, t=tag: errors.append(f"{t} pageerror: {e}"))
        page.on(
            "console",
            lambda m, t=tag: errors.append(f"{t} console.error: {m.text}")
            if m.type == "error" and "/laoyou-api/" not in ((m.location or {}).get("url") or "")
            else None,
        )

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        pg = ctx.new_page()
        hook(pg, "classic-1440")
        enter_classic(pg, args.url)
        # 真实开张一次，确保布局在营业态也成立；不改任何数值。
        btn = pg.locator("[data-openpill]")
        if btn.count() and not btn.is_disabled():
            btn.click()
            pg.wait_for_timeout(900)
        s = pg.evaluate(SNAP)
        sc = s["stage"]["w"] / 1024.0
        s["scale"] = round(sc, 4)
        print("SNAP", json.dumps(s, ensure_ascii=False))

        add(
            "w01_v5_backdrop_and_real_tabs",
            s["skin"] == "v5" and s["bgReady"] == "1" and not s["bgIssues"] and len(s["tabs"]) == 6
            and all(t["r"]["h"] >= 44 and t["r"]["w"] >= 44 for t in s["tabs"]),
            {"skin": s["skin"], "bgReady": s["bgReady"], "tabs": s["tabs"]},
        )
        add(
            "w02_workbench_card_and_more_button",
            s["more"] and s["more"]["disp"] == "block" and s["more"]["h"] >= 44
            and s["float"] and s["float"]["disp"] == "block"
            and abs(s["float"]["x"] - (s["stage"]["x"] + 8 * sc)) <= 2
            and abs(s["float"]["y"] - (s["stage"]["y"] + 96 * sc)) <= 2
            and abs(s["float"]["w"] - 190 * sc) <= 2
            and "味道" in s["floatText"] and "售价" in s["floatText"] and "成本" in s["floatText"],
            {"more": s["more"], "float": s["float"], "scale": s["scale"], "floatText": s["floatText"][:80]},
        )
        add(
            "w03_cook_below_card_no_overlap_tray",
            s["cook"] and abs(s["cook"]["x"] - (s["stage"]["x"] + 8 * sc)) <= 2
            and abs(s["cook"]["y"] - (s["stage"]["y"] + 331 * sc)) <= 2
            and s["cook"]["y"] >= s["float"]["bottom"] - 1
            # MB108′：灶台卡多了四料手操入口，卡片向下延伸到就在旁边的浇头盘高度；
            # 「不重叠」按真正的二维矩形判定：横向分开（cook.right <= tray.x）或纵向分开即可。
            and (
                s["cook"]["bottom"] <= s["tray"]["y"] + 1
                or s["cook"]["right"] <= s["tray"]["x"] + 1
            ),
            {"floatBottom": s["float"]["bottom"], "cook": s["cook"], "tray": s["tray"]},
        )
        add(
            "w04_right_column_and_monthly_hidden",
            s["right"] and s["right"]["x"] > s["stage"]["x"] + s["stage"]["w"] * 0.8
            and s["bottom"] and s["bottom"]["disp"] == "flex"
            and s["left"] and s["left"]["disp"] == "none" and not s["pd"],
            {"right": s["right"], "bottom": s["bottom"], "left": s["left"], "pd": s["pd"]},
        )
        pg.screenshot(path=str(out / "mb98-classic-workbench-1440.png"))

        pg.locator(".morebtn").click()
        pg.wait_for_timeout(250)
        d = pg.evaluate(SNAP)
        add(
            "w05_monthly_drawer_opens_real_click",
            d["pd"] and d["left"] and d["left"]["disp"] == "block"
            and abs(d["left"]["x"] - (d["stage"]["x"] + 8 * sc)) <= 2
            and abs(d["left"]["y"] - (d["stage"]["y"] + 96 * sc)) <= 2
            and d["left"]["w"] <= 320 and d["left"]["bottom"] <= d["stage"]["y"] + d["stage"]["h"]
            and "本 月 热 潮" in d["leftText"] and "本 月 营 收" in d["leftText"],
            {"pd": d["pd"], "left": d["left"], "leftText": d["leftText"][:80]},
        )
        pg.screenshot(path=str(out / "mb98-classic-monthly-drawer-1440.png"))

        pg.locator(".morebtn").click()
        pg.wait_for_timeout(250)
        c = pg.evaluate(SNAP)
        add(
            "w06_monthly_drawer_closes_real_click",
            not c["pd"] and c["left"] and c["left"]["disp"] == "none",
            {"pd": c["pd"], "left": c["left"]},
        )

        # 原 bottom tab 真点，确认仍能打开真面板（不是只剩视觉底栏）。
        pg.locator('#bottombar [data-tab="staff"]').click()
        pg.wait_for_timeout(500)
        m = pg.evaluate(SNAP)
        add(
            "w07_bottom_tab_still_opens_real_panel",
            len(m["visibleModals"]) > 0,
            {"visibleModals": m["visibleModals"]},
        )
        ctx.close()
        browser.close()

    ok = all(c["ok"] for c in checks) and not errors
    result = {"ok": ok, "url": args.url, "checks": checks, "errors": errors}
    (out / "mb98-probe.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"RESULT ok={ok} checks={sum(1 for c in checks if c['ok'])}/{len(checks)} errors={len(errors)}")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
