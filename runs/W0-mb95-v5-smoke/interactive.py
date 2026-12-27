# -*- coding: utf-8 -*-
"""V5 真实可见热区冒烟：不用 force，只点用户会点到的 V5 热区。"""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "http://localhost:4251/"
OUT = Path(r"D:\项目\REA\REA\重构\老友粉店\runs\W0-mb95-v5-smoke")


def snap(pg):
    return pg.evaluate("""() => {
      const sh=document.querySelector('.daily-shell');
      const c=(s)=>{const e=document.querySelector(s);return e?{ready:e.dataset.v5Ready,issues:e.dataset.v5Issues||''}:null;};
      return {act:sh?.dataset.act, art:sh?.dataset.art,
        select:c('[data-v5-select-canvas]'), live:c('[data-v5-live-canvas]'), evening:c('[data-v5-evening-canvas]'),
        deckRows:document.querySelectorAll('[data-deck-card]').length,
        pace:document.querySelector('[data-live-pace]')?.dataset.pace||null,
        nextExists:!!document.querySelector('[data-live-next]')};
    }""")


def enter(pg, seed=11):
    pg.goto(f"{BASE}?mode=daily&daily=live&seed={seed}&arm=C&livepace=slow", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_selector('[data-act="flow-to-cards"]', timeout=20000)
    pg.locator('[data-act="flow-to-cards"]').click()
    pg.wait_for_selector('.v5-card-hot', timeout=10000)
    pg.wait_for_function("()=>document.querySelector('[data-v5-select-canvas]')?.dataset.v5Ready==='1'", timeout=15000)


with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    pg = b.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
    errors = []
    pg.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
    pg.on("console", lambda m: errors.append("console." + m.type + ": " + m.text) if m.type == "error" else None)
    checks = []
    enter(pg)
    checks.append(("选牌屏为 V5", (snap(pg)["art"] == "v5" and snap(pg)["act"] == "cards")))

    # 牌库一览：真实点击可见的 V5 热区，回来再选第二张牌。
    pg.locator(".v5-deck-hit").click()
    pg.wait_for_selector("[data-deck-card]", timeout=10000)
    checks.append(("牌库一览可打开", snap(pg)["deckRows"] == 12))
    pg.locator(".daily-deck-back").click()
    pg.wait_for_selector(".v5-card-hot", timeout=10000)
    pg.wait_for_function("()=>document.querySelector('[data-v5-select-canvas]')?.dataset.v5Ready==='1'", timeout=15000)

    # 真实点击第二张牌（不是 force 的隐藏旧 DOM）。
    pg.locator(".v5-card-hot.v5-card-1").click()
    pg.wait_for_selector("[data-v5-live-canvas]", timeout=15000)
    pg.wait_for_function("()=>document.querySelector('[data-v5-live-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
    checks.append(("点第二张牌进入营业 V5", (snap(pg)["act"] == "running" and snap(pg)["art"] == "v5" and snap(pg)["live"]["ready"] == "1")))

    # 节奏热区：真实点击可见的透明按钮，画布应重画；文本仅作状态。
    before = snap(pg)["pace"]
    pg.locator("[data-live-pace]").click()
    pg.wait_for_timeout(350)
    pg.wait_for_function("()=>document.querySelector('[data-v5-live-canvas]')?.dataset.v5Ready==='1'", timeout=10000)
    after = snap(pg)["pace"]
    checks.append(("节奏热区切换并重画", before != after and snap(pg)["live"]["ready"] == "1"))

    pg.locator("[data-live-close]").click()
    pg.wait_for_selector("[data-v5-evening-canvas]", timeout=20000)
    pg.wait_for_function("()=>document.querySelector('[data-v5-evening-canvas]')?.dataset.v5Ready==='1'", timeout=15000)
    s = snap(pg)
    checks.append(("收市热区进入晚报 V5", s["act"] == "evening" and s["art"] == "v5" and s["evening"]["ready"] == "1"))
    pg.screenshot(path=str(OUT / "07-evening-real-click.png"))
    print(json.dumps({"checks": checks, "final": s, "errors": errors}, ensure_ascii=False, indent=2))
    b.close()
