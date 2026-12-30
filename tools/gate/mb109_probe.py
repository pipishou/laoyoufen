# -*- coding: utf-8 -*-
"""MB109′ 真界面探针：P1432 剩余取数接线 + P1433 竖屏像素适配开关 + P1431 四料入口回归。

* 桌面 1440×900：开门前/营业后顶栏营业键、热卖 tooltip「今日动作」、今日牌
  stationTitle、顾客列表 data-has-cust 与真实顾客数一致、四料手操入口在
  #cook 卡内（不挤顶栏）且 4 料弹层可开可 Esc 关。
* 竖屏 390×844（?pixelFit=half）：默认路径属性不写；half 只锁背景 0.5×，
  画布保持默认 cover；#cook 内主入口隐藏，数据面板里的备用入口 ≥44px；
  弹层仍在视口内米纸墨框、4 枚料钮。
* daily 守卫：非 classic 不挂 skin/入口。
* 控制台：过滤本地 preview 的 /laoyou-api/ 404，其余报错为 0。
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_URL = "http://localhost:4277/"
DEFAULT_OUT = ROOT / "game" / "data" / "evidence" / "mb109-2026-12-30" / "mb109-probe.json"


def open_classic(pg, base: str, seed: int = 11, open_shop: bool = False, query: str = "") -> None:
    pg.goto(f"{base.rstrip('/')}/?mode=classic&seed={seed}{query}", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(650)
    if open_shop:
        b = pg.locator("[data-openpill]")
        if b.count() and not b.is_disabled():
            b.click()
            pg.wait_for_timeout(800)


SNAP = """() => {
  const q = (s) => document.querySelector(s);
  const pill = q('[data-openpill]');
  const fz = q('[data-frenzytxt]');
  const econ = q('[data-econ]');
  const cust = q('[data-custlist]');
  const trig = q('#cookmanual [data-cookmanual-open]');
  const tr = trig ? trig.getBoundingClientRect() : null;
  const host = q('#cookmanual');
  const hr = host ? host.getBoundingClientRect() : null;
  const cook = q('#cook');
  return {
    pill: { text: pill?.textContent ?? '', cls: pill?.className ?? '' },
    fz: { title: fz?.getAttribute('title') ?? '', text: fz?.textContent ?? '' },
    econ: { title: econ?.getAttribute('title') ?? '', text: econ?.textContent ?? '' },
    cust: { has: cust?.hasAttribute('data-has-cust') ?? false, rows: document.querySelectorAll('[data-custlist] .cust').length },
    trigger: {
      host: host ? (host.parentElement?.id ?? '') : null,
      inCook: !!(host && cook && cook.contains(host)),
      rect: tr ? { x: +tr.x.toFixed(1), y: +tr.y.toFixed(1), w: +tr.width.toFixed(1), h: +tr.height.toFixed(1) } : null,
      hostRect: hr ? { w: +hr.width.toFixed(1), h: +hr.height.toFixed(1) } : null,
      display: host ? getComputedStyle(host).display : null,
    },
    stage: q('#stage')?.getBoundingClientRect().toJSON() ?? null,
    topbar: (() => { const t = q('#topbar'); return t ? { sw: t.scrollWidth, cw: t.clientWidth, h: +t.getBoundingClientRect().height.toFixed(1) } : null; })(),
    skin: document.documentElement.dataset.classicSkin ?? null,
    pixelFit: document.documentElement.dataset.pixelFit ?? null,
  };
}"""

DIALOG = """() => {
  const o = document.querySelector('#cookmanual-dialog');
  if (!o) return { found: false };
  const r = o.getBoundingClientRect(); const c = getComputedStyle(o);
  return {
    found: true, visible: !o.hidden && r.width > 0 && r.height > 0,
    role: o.getAttribute('role'), ariaModal: o.getAttribute('aria-modal'),
    w: +r.width.toFixed(1), h: +r.height.toFixed(1), x: +r.x.toFixed(1), y: +r.y.toFixed(1),
    bg: c.backgroundColor, border: `${c.borderTopWidth} ${c.borderTopColor}`,
    title: o.querySelector('#cookmanual-title')?.textContent ?? '',
    notice: o.querySelector('#cookmanual-notice')?.textContent ?? '',
    text: o.innerText.slice(0, 400),
    mats: [...o.querySelectorAll('[data-cook-manual]')].map((b) => ({ id: b.getAttribute('data-cook-manual'), text: b.textContent.trim(), disabled: b.disabled })),
  };
}"""

MOBILE_HALF = """() => {
  const q = (s) => document.querySelector(s);
  const bg = q('#hud > .classic-v5-bg');
  const cv = q('#game canvas');
  const bgc = bg ? getComputedStyle(bg) : null;
  const cvc = cv ? getComputedStyle(cv) : null;
  const slot = q('#cookmanual');
  const fb = q('#datahud [data-cookmanual-open]');
  const fbr = fb ? fb.getBoundingClientRect() : null;
  const fbc = fb ? getComputedStyle(fb) : null;
  return {
    pixelFit: document.documentElement.dataset.pixelFit ?? null,
    bg: bgc ? { objectFit: bgc.objectFit, position: bgc.objectPosition, rendering: bgc.imageRendering || bgc.getPropertyValue('image-rendering') } : null,
    canvas: cvc ? { objectFit: cvc.objectFit, position: cvc.objectPosition } : null,
    slotDisplay: slot ? getComputedStyle(slot).display : null,
    fallback: fb ? { text: fb.textContent.trim(), w: +fbr.width.toFixed(1), h: +fbr.height.toFixed(1), display: fbc.display } : null,
    docSW: document.documentElement.scrollWidth, innerW: window.innerWidth,
    stage: q('#stage')?.getBoundingClientRect().toJSON() ?? null,
  };
}"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--shots", default="")
    args = ap.parse_args()
    base = args.url.rstrip("/")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    shots = Path(args.shots) if args.shots else out.parent
    shots.mkdir(parents=True, exist_ok=True)

    checks: list[dict] = []
    errors: list[dict] = []
    detail: dict = {}

    def add(cid: str, ok: bool, d: dict | None = None) -> None:
        checks.append({"id": cid, "ok": bool(ok), "detail": d or {}})

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)

        # ───── 桌面 1440×900 ─────
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errors.append({"kind": "pageerror", "text": str(e)}))
        def on_console(m):
            if m.type == "error":
                loc = (m.location or {}).get("url", "")
                if "/laoyou-api/" not in loc:
                    errors.append({"kind": "console", "text": m.text, "url": loc})
        pg.on("console", on_console)
        pg.on("response", lambda r: errors.append({"kind": "http", "status": r.status, "url": r.url}) if r.status >= 400 and "/laoyou-api/" not in r.url else None)
        open_classic(pg, base, open_shop=False)
        pre = pg.evaluate(SNAP)
        pg.screenshot(path=str(shots / "mb109-desktop-prep.png"))

        # d01 开门前：营业键 prep、热卖无「今日动作」、今日牌 stationTitle 有值、无顾客
        ok_pre = (
            pre["pill"]["text"].strip() == "● 开门营业"
            and "prep" in pre["pill"]["cls"]
            and "今日动作" not in pre["fz"]["title"]
            and "热卖槽" in pre["fz"]["title"]
            and "一碗 " in pre["econ"]["title"] and "最慢" in pre["econ"]["title"]
            and pre["cust"]["has"] is False and pre["cust"]["rows"] == 0
        )
        add("d01_prep_wiring", ok_pre, pre)

        # d02 开市后：营业键 live、热卖 tooltip 带「今日动作 0/3」、顾客 has-cust 与真实行一致
        pg.locator("[data-openpill]").click()
        pg.wait_for_timeout(900)
        opened = pg.evaluate(SNAP)
        pg.screenshot(path=str(shots / "mb109-desktop-open.png"))
        ok_open = (
            opened["pill"]["text"].startswith("● 营业中 · ")
            and "还剩" in opened["pill"]["text"]
            and "live" in opened["pill"]["cls"]
            and "今日动作 0/3" in opened["fz"]["title"]
            and opened["fz"]["title"] == opened["fz"]["text"]
            and opened["econ"]["title"] == pre["econ"]["title"]
            and opened["cust"]["has"] == (opened["cust"]["rows"] > 0)
            and opened["cust"]["rows"] >= 1
        )
        add("d02_open_wiring", ok_open, opened)

        # d03 四料手操入口在 #cook 卡内、宽度在列内、不挤顶栏
        tr = opened["trigger"]
        ok_trig = (
            tr["host"] == "cook" and tr["inCook"] is True
            and tr["rect"] is not None and tr["rect"]["w"] > 100 and tr["rect"]["h"] > 20
            and opened["topbar"]["sw"] <= opened["topbar"]["cw"] + 1
        )
        add("d03_cook_entry_in_card", ok_trig, {"trigger": tr, "topbar": opened["topbar"]})

        # d04 点开四料手操：弹层可见、4 枚料、文案诚实
        pg.locator("#cookmanual [data-cookmanual-open]").click()
        pg.wait_for_timeout(450)
        dlg = pg.evaluate(DIALOG)
        pg.screenshot(path=str(shots / "mb109-desktop-cook-dialog.png"))
        ok_dlg = (
            dlg.get("found") and dlg.get("visible") and dlg.get("role") == "dialog"
            and dlg.get("title") == "今日四料手操"
            and dlg.get("notice") == "一天一锅 · 只练手，不改营收与评分"
            and len(dlg.get("mats", [])) == 4
            and [m["id"] for m in dlg["mats"]] == ["soup.sourbamboo", "soup.douchi", "soup.garlic", "soup.chili"]
            and "不改营收" in dlg.get("text", "")
        )
        add("d04_cook_dialog_honest", ok_dlg, dlg)

        # d05 Esc 关闭并回焦到入口
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(300)
        after_esc = pg.evaluate("""() => {
          const overlay=document.querySelector('.cookmanual-overlay'); const t=document.querySelector('#cookmanual [data-cookmanual-open]');
          return {hidden: overlay ? overlay.hidden : null, activeIsTrigger: !!(t && document.activeElement === t), activeTag: document.activeElement?.tagName, activeData: document.activeElement?.getAttribute('data-cookmanual-open')};
        }""")
        add("d05_esc_closes_refocus", after_esc.get("hidden") is True and after_esc.get("activeIsTrigger") is True, after_esc)
        ctx.close()

        # ───── 竖屏 390×844 · ?pixelFit=half ─────
        mctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2)
        mp = mctx.new_page()
        mp.on("pageerror", lambda e: errors.append({"kind": "pageerror-mobile", "text": str(e)}))
        mp.on("console", on_console)
        open_classic(mp, base, open_shop=True, query="&pixelFit=half")
        mhalf = mp.evaluate(MOBILE_HALF)
        mp.screenshot(path=str(shots / "mb109-portrait-half.png"))
        ok_half = (
            mhalf["pixelFit"] == "half"
            and mhalf["bg"] and mhalf["bg"]["objectFit"] == "contain"
            and mhalf["bg"]["rendering"] in ("pixelated", "crisp-edges")
            and mhalf["canvas"]["objectFit"] == "cover"
            and mhalf["slotDisplay"] == "none"
        )
        add("m01_half_locks_backdrop_only", ok_half, mhalf)

        # 打开数据面板：备用入口 ≥44px 可见
        mp.locator("[data-hud-data]").click()
        mp.wait_for_timeout(450)
        mfb = mp.evaluate(MOBILE_HALF)
        fb = mfb["fallback"]
        ok_fb = fb is not None and fb["text"] == "四料手操" and fb["w"] >= 43.5 and fb["h"] >= 43.5 and fb["display"] != "none"
        add("m02_datahud_fallback_44", ok_fb, mfb)
        mp.locator("#datahud [data-cookmanual-open]").click()
        mp.wait_for_timeout(450)
        mdlg = mp.evaluate(DIALOG)
        mp.screenshot(path=str(shots / "mb109-portrait-cook-dialog.png"))
        ok_mdlg = (
            mdlg.get("visible") and mdlg.get("bg") == "rgb(251, 240, 205)"
            and mdlg.get("border") == "3px rgb(23, 24, 32)"
            and len(mdlg.get("mats", [])) == 4
            and mdlg.get("x", -1) >= -0.5 and mdlg.get("x", 9999) + mdlg.get("w", 0) <= 390.5
            and mdlg.get("y", -1) >= -0.5 and mdlg.get("y", 9999) + mdlg.get("h", 0) <= 844.5
        )
        add("m03_portrait_dialog_fit", ok_mdlg, mdlg)
        mctx.close()

        # ───── daily 守卫 ─────
        dctx = browser.new_context(viewport={"width": 1440, "height": 900})
        dp = dctx.new_page()
        dp.on("pageerror", lambda e: errors.append({"kind": "pageerror-daily", "text": str(e)}))
        dp.goto(f"{base}/?mode=daily", wait_until="load", timeout=30000)
        dp.wait_for_selector(".sitecard", timeout=25000)
        guard = dp.evaluate("""() => ({
          skin: document.documentElement.dataset.classicSkin ?? null,
          cook: document.querySelectorAll('#cookmanual [data-cookmanual-open]').length,
          dialog: document.querySelectorAll('#cookmanual-dialog').length,
          overlays: document.querySelectorAll('.cookmanual-overlay').length,
          site: document.querySelectorAll('.sitecard').length,
        })""")
        add("g01_daily_not_hit", guard["skin"] is None and guard["cook"] == 0 and guard["dialog"] == 0 and guard["site"] >= 1, guard)
        dctx.close()
        browser.close()

    result = {
        "batch": "MB109'",
        "url": base,
        "checks": checks,
        "errors": errors,
        "ok": all(c["ok"] for c in checks) and not errors,
    }
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    for c in checks:
        print(("PASS " if c["ok"] else "FAIL ") + c["id"] + " " + json.dumps(c["detail"], ensure_ascii=False)[:420])
    print(f"RESULT ok={result['ok']} checks={sum(1 for c in checks if c['ok'])}/{len(checks)} errors={len(errors)}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
