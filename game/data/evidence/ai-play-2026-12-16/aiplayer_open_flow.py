# -*- coding: utf-8 -*-
"""AI 模拟玩家：真浏览器、真点击、按玩家读到的信息行动，并记录每一步。"""
import argparse, json, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(r"D:\项目\REA\REA\重构\老友粉店")
OUT = ROOT / "runs" / ".tmp_aiplay"
OUT.mkdir(parents=True, exist_ok=True)

SNAP = """() => {
  const s = window.__laoyou && window.__laoyou.state;
  const q = (sel) => { const e = document.querySelector(sel); return e ? e.textContent.replace(/\\s+/g,' ').trim() : null; };
  const vis = (sel) => { const e = document.querySelector(sel); if (!e) return false;
    const r = e.getBoundingClientRect(); const cs = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && cs.display !== 'none' && cs.visibility !== 'hidden'; };
  const out = {
    month: s ? s.month : null, day: s ? s.day : null, cash: s ? Math.round(s.cash) : null,
    phase: s ? s.phase : null, price: s ? s.price : null,
    served: s ? s.flow.servedToday : null, lost: s ? s.flow.lostToday : null,
    revToday: s ? s.flow.revenueToday : null,
    toppings: s ? s.recipe.toppings.length : null,
    guide: q('.guide .gtitle'), guideStep: q('.guide .gstep'), guideBody: q('.guide .gbody'),
    guideVisible: vis('.guide'),
    score: q('[data-scorebig]'), grade: q('.scorebig [data-grade]'),
    toasts: [...document.querySelectorAll('#toasts .toast')].map(n => n.textContent.trim()).slice(-3),
    dayReport: vis('.dayreport') ? {
      date: q('[data-day-date]'), settle: q('[data-day-settle]'), rev: q('[data-day-rev]'), served: q('[data-day-served]'),
      lost: q('[data-day-lost]'), sat: q('[data-day-sat]'), note: q('[data-day-note]'), cash: q('[data-day-cash]'),
      revSub: q('[data-day-rev-sub]'), hint: q('[data-day-hint]'), why: [...document.querySelectorAll('.daywhy span')].map(n => n.textContent.trim()).filter(Boolean).join(' | ')
    } : null,
    evt: vis('.eventmodal') ? {
      title: q('[data-evt-title]'), body: q('[data-evt-body]'), src: q('[data-evt-src]'),
      choices: [...document.querySelectorAll('[data-evt-choice]')].map(n => n.textContent.trim())
    } : null,
    openpill: q('[data-openpill]'),
    shiftServe: vis('[data-shift="serve"]') ? q('[data-shift="serve"]') : null,
    shiftPull: vis('[data-shift="pull"]') ? q('[data-shift="pull"]') : null,
    frenzyOpen: vis('[data-frenzy-open]') ? q('[data-frenzy-open]') : null,
    frenzyTxt: q('[data-frenzytxt]'),
    queue: q('#right .queue .pct'),
    clock: q('#hudbar'),
    panelOpen: vis('.modal:not([hidden]) .modalbox'),
    panelTitle: q('[data-mtitle]'),
    prefsOpen: vis('[data-prefs-body]'),
  };
  return out;
}"""


def snap(pg):
    return pg.evaluate(SNAP)


def log(step, *data):
    extra = "  " + " ".join(str(d) for d in data) if data else ""
    print(f"[{time.strftime('%H:%M:%S')}] {step}{extra}", flush=True)


def set_range(pg, sel, val):
    pg.evaluate(
        "(a) => { const el = document.querySelector(a[0]); if (!el) return false;"
        " el.value = String(a[1]); el.dispatchEvent(new Event('input', {bubbles:true})); return true; }",
        [sel, val],
    )


def try_click(pg, sel, timeout=800):
    """真点击；元素不可见或被挡就返回 False。"""
    try:
        loc = pg.locator(sel).first
        if loc.count() == 0:
            return False
        loc.click(timeout=timeout)
        return True
    except Exception as e:
        log(f"click-fail {sel}", str(e)[:120])
        return False


def open_shop_flow(pg, args):
    record = {"steps": [], "issues": [], "shots": []}

    def shot(tag):
        p = OUT / f"{args.slug}-{tag}.png"
        pg.screenshot(path=str(p))
        record["shots"].append(p.name)

    pg.goto(args.url, wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=30000)
    pg.wait_for_timeout(600)
    s = snap(pg)
    log("01-setup", f"cash={s['cash']} openpill={s['openpill']}")
    shot("01-setup")
    record["steps"].append({"step": "setup", "snap": s})

    # 未选铺面先点「开张营业」——应当点不了（disabled）或没反应
    disabled = pg.locator("[data-open]").first.is_disabled()
    log("open-disabled-before-pick", disabled)
    record["open_disabled_before_pick"] = disabled
    if disabled:
        record["steps"].append({"step": "open-disabled", "ok": True})

    # 选巷内小店
    pg.locator('.sitecard[data-site="alley"]').click()
    pg.wait_for_timeout(300)
    s = snap(pg)
    log("02-site-picked", f"cash={s['cash']} openpill={s['openpill']}")
    shot("02-site-picked")
    record["steps"].append({"step": "pick site", "snap": s})

    # 开张营业
    pg.locator("[data-open]").first.click()
    pg.wait_for_timeout(700)
    s = snap(pg)
    log("03-opened", f"phase={s['phase']} cash={s['cash']} guide={s['guide']} | {s['guideBody']}")
    shot("03-opened")
    record["steps"].append({"step": "opened", "snap": s})

    # ---- 引导 ① 调味道：点配方页签 ----
    try_click(pg, '[data-tab="recipe"]')
    pg.wait_for_timeout(600)
    s = snap(pg)
    log("04-recipe-open", f"panel={s['panelOpen']} title={s['panelTitle']} score={s['score']}")
    shot("04-recipe")
    record["steps"].append({"step": "recipe opened", "snap": s})

    # 滑杆：先设一组人类会设的值，再按分数补
    initial = None
    for trial, vals in enumerate([
        {"soup": [60, 55, 70, 50, 70, 45, 50, 40], "noodle": [50, 40, 65, 60, 35]},
        {"soup": [70, 60, 75, 55, 80, 50, 55, 45], "noodle": [55, 45, 70, 65, 38]},
    ]):
        for i, v in enumerate(vals["soup"]):
            set_range(pg, f'[data-param="soup:{i}"]', v)
        for i, v in enumerate(vals["noodle"]):
            set_range(pg, f'[data-param="noodle:{i}"]', v)
        pg.wait_for_timeout(500)
        s = snap(pg)
        log(f"05-sliders-{trial}", f"score={s['score']} grade={s['grade']} guide={s['guide']} {s['guideStep']}")
        if trial == 0:
            initial = s
    shot("05-recipe-adjusted")
    record["steps"].append({"step": "sliders", "snap": s})

    # 页面里读真实分数（state 里的 score 导出没有？用 DOM 已够），看引导有没有进到 ②
    s = snap(pg)
    if "②" not in (s["guide"] or ""):
        # 如果分数没到 70，继续加
        for i in range(8):
            set_range(pg, f'[data-param="soup:{i}"]', min(100, 80 + i * 2))
        pg.wait_for_timeout(500)
        s = snap(pg)
        log("05b-sliders-more", f"score={s['score']} guide={s['guide']}")
        shot("05b-recipe-adjusted2")

    # ---- 引导 ② 加两样浇头 ----
    # 关闭面板再去点托盘
    try_click(pg, "[data-mclose]")
    pg.wait_for_timeout(400)
    log("06-guide-step2", f"{snap(pg)['guide']} | vis={snap(pg)['guideVisible']}")
    for top in ["top.sourbamboo", "top.douchi"]:
        ok = try_click(pg, f'[data-top="{top}"]')
        log("06-top", top, ok)
        pg.wait_for_timeout(300)
    s = snap(pg)
    log("06-after-toppings", f"toppings={s['toppings']} guide={s['guide']} {s['guideStep']} toast={s['toasts']}")
    shot("06-toppings")
    record["steps"].append({"step": "toppings", "snap": s})

    # ---- 引导 ③ 改价 ----
    try_click(pg, '[data-tab="recipe"]')
    pg.wait_for_timeout(500)
    set_range(pg, "[data-price]", 10)
    pg.wait_for_timeout(500)
    s = snap(pg)
    log("07-price", f"price={s['price']} guide={s['guide']} {s['guideStep']}")
    shot("07-price10")
    record["steps"].append({"step": "price=10", "snap": s})

    # ---- 引导 ④ 开门营业 ----
    try_click(pg, "[data-mclose]")
    pg.wait_for_timeout(300)
    try_click(pg, "[data-openpill]")
    pg.wait_for_timeout(800)
    s = snap(pg)
    log("08-opened-day1", f"phase={s['phase']} guide={s['guide']} {s['guideStep']} openpill={s['openpill']}")
    shot("08-open-day1")
    record["steps"].append({"step": "open day1", "snap": s})

    # 加速
    try_click(pg, '[data-speed="16"]')
    pg.wait_for_timeout(200)

    # ---- 营业期间循环：事件 -> 动作 -> 打烊单 ----
    t0 = time.time()
    last_actions = 0
    seen_evt = 0
    day_reports = []
    while time.time() - t0 < 180:
        s = snap(pg)
        if s["evt"]:
            if seen_evt < 6:
                log("event", f"{s['evt']['title']} | {s['evt']['body'][:60]} | choices={s['evt']['choices']}")
                shot(f"09-event")
                record["steps"].append({"step": "event", "snap": s})
            for c in pg.locator("[data-evt-choice]").all():
                if c.is_visible() and c.is_enabled():
                    c.click()
                    break
            pg.wait_for_timeout(400)
            seen_evt += 1
            continue
        if s["dayReport"]:
            log("dayreport", s["dayReport"])
            shot("10-dayreport")
            record["steps"].append({"step": "dayreport d1", "snap": s})
            day_reports.append(s["dayReport"])
            break
        # 营业期动作
        acted = False
        for key, sel in [("shiftServe", '[data-shift="serve"]'), ("shiftPull", '[data-shift="pull"]'), ("frenzyOpen", '[data-frenzy-open]')]:
            if s[key] and not acted:
                try:
                    pg.locator(sel).first.click(timeout=600)
                    log("action", f"{key} {s[key]}")
                    last_actions += 1
                except Exception:
                    pass
                acted = True
        pg.wait_for_timeout(350)

    # 收工 -> 次日
    if snap(pg)["dayReport"]:
        try_click(pg, "[data-day-next]")
        pg.wait_for_timeout(600)
        s = snap(pg)
        log("11-next-day", f"month={s['month']} day={s['day']} phase={s['phase']} cash={s['cash']} guide={s['guide']}")

    # ---- 次日：逐个页签看一遍 ----
    for tab in ["recipe", "staff", "shop", "contest", "collection", "ledger"]:
        try_click(pg, f'[data-tab="{tab}"]')
        pg.wait_for_timeout(500)
        s = snap(pg)
        tip = pg.evaluate("() => { const e = document.querySelector('.modal .modalbox'); const b = e ? e.querySelector('.modalbody') : null;"
                          " return {title: (e && e.querySelector('[data-mtitle]')||{}).textContent, bodyLen: b ? (b.innerText||'').length : 0,"
                          " scrollH: b ? b.scrollHeight : 0, clientH: b ? b.clientHeight : 0}; }")
        log(f"12-tab-{tab}", tip)
        shot(f"12-tab-{tab}")
        record["steps"].append({"step": f"tab {tab}", "title": tip})
        try_click(pg, "[data-mclose]")
        pg.wait_for_timeout(200)

    # ---- 设置弹窗 ----
    try_click(pg, "[data-prefs]")
    pg.wait_for_timeout(500)
    s = snap(pg)
    log("13-prefs", f"open={s['prefsOpen']}")
    shot("13-prefs")
    up = pg.evaluate("() => { const b = document.querySelector('[data-playtest-upload]'); if (!b) return null; const r = b.getBoundingClientRect();"
                     " return {txt: b.textContent.trim(), w: Math.round(r.width), h: Math.round(r.height), state: (document.querySelector('#pref-upload-state')||{}).textContent}; }")
    log("13-upload-row", up)
    record["steps"].append({"step": "prefs", "up": up})
    if up:
        try:
            pg.locator("[data-playtest-upload]").click(timeout=1000)
            pg.wait_for_timeout(800)
            s = snap(pg)
            st = pg.evaluate("() => (document.querySelector('#pref-upload-state')||{}).textContent")
            log("13-upload-clicked", f"state={st} toasts={s['toasts']}")
            shot("13-prefs-after-upload")
        except Exception as e:
            log("13-upload-click-fail", str(e)[:120])
    try_click(pg, "[data-prefs-close]")
    pg.wait_for_timeout(300)

    # 刷新页面看存档是否保住
    pg.reload(wait_until="load")
    pg.wait_for_timeout(1200)
    s = snap(pg)
    log("14-reload", f"month={s['month']} day={s['day']} cash={s['cash']} phase={s['phase']}")
    shot("14-reload")

    # 控制台错误
    record["errors"] = list(pg._errs) if hasattr(pg, "_errs") else []
    return record


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4246/")
    ap.add_argument("--slug", default="d1")
    ap.add_argument("--width", type=int, default=1440)
    ap.add_argument("--height", type=int, default=900)
    args = ap.parse_args()

    errs = []
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=["--force-device-scale-factor=1"])
        ctx = b.new_context(viewport={"width": args.width, "height": args.height}, service_workers="block")
        pg = ctx.new_page()
        pg._errs = errs
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)[:200]))
        pg.on("console", lambda m: errs.append("console:" + m.text[:200]) if m.type == "error" else None)
        try:
            rec = open_shop_flow(pg, args)
            rec["errors"] = errs
            (OUT / f"{args.slug}-record.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
            log("DONE", f"steps={len(rec['steps'])} errors={len(errs)}")
            for e in errs[:8]:
                log("  ERR", e)
        finally:
            b.close()


if __name__ == "__main__":
    main()
