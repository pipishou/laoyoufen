# -*- coding: utf-8 -*-
"""AI 模拟玩家 · 多日实跑（真浏览器、真点击、按玩家看得见的按钮行动）。

- 开局走引导五步（调味道 → 加两样浇头 → 改价 → 开门 → 卖够 20 碗）
- 之后每天：看打烊单的数字 → 做一次小决策（每 7 天调一次价）→ 开门 → 营业中真点动作/事件 → 收工
- 记录：每天的日结单、state 读数、事件、动作次数、出错与卡住
"""
import argparse, json, re, sys, time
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
  const btn = (sel) => { const e = document.querySelector(sel); if (!e) return null;
    return {vis: vis(sel), dis: !!e.disabled, txt: e.textContent.replace(/\\s+/g,' ').trim().slice(0,40)}; };
  const out = {
    month: s ? s.month : null, day: s ? s.day : null, cash: s ? Math.round(s.cash) : null,
    phase: s ? s.phase : null, price: s ? s.price : null,
    served: s ? s.flow.servedToday : null, lost: s ? s.flow.lostToday : null,
    lostPrice: s ? s.flow.lostPrice : null, lostQueue: s ? s.flow.lostQueue : null, lostWait: s ? s.flow.lostWait : null,
    revToday: s ? s.flow.revenueToday : null,
    off: s && s.offBook ? {pack: s.offBook.pack, retail: s.offBook.retail, contest: s.offBook.contest, event: s.offBook.event, gift: s.offBook.gift} : null,
    guide: q('.guide .gtitle'), guideStep: q('.guide .gstep'), guideVisible: vis('.guide'),
    clock: q('[data-clock]'), cashText: q('[data-cash]'), todayText: q('[data-today]'),
    toasts: [...document.querySelectorAll('#toasts .toast')].map(n => n.textContent.trim()).slice(-3),
    dayReport: vis('.dayreport') ? {
      date: q('[data-day-date]'), settle: q('[data-day-settle]'), rev: q('[data-day-rev]'), served: q('[data-day-served]'),
      lost: q('[data-day-lost]'), sat: q('[data-day-sat]'), note: q('[data-day-note]'), cash: q('[data-day-cash]'),
      revSub: q('[data-day-rev-sub]'), hint: q('[data-day-hint]'),
      why: [...document.querySelectorAll('.daywhy span')].map(n => n.textContent.trim()).filter(Boolean).join(' | ')
    } : null,
    evt: vis('.eventmodal') ? {
      title: q('[data-evt-title]'), body: q('[data-evt-body]'),
      choices: [...document.querySelectorAll('.evtbtn[data-evt-choice]')].map(n => ({txt: n.textContent.trim().slice(0,40), dis: !!n.disabled}))
    } : null,
    panel: vis('.modal:not([hidden]) [data-mtitle]') ? q('[data-mtitle]') : null,
    serve: btn('[data-shift="serve"]'), pull: btn('[data-shift="pull"]'), frenzy: btn('[data-frenzy-open]'),
    openpill: btn('[data-openpill]'),
  };
  return out;
}"""


def snap(pg):
    return pg.evaluate(SNAP)


def log(step, *data):
    extra = "  " + " ".join(str(d) for d in data) if data else ""
    print(f"[{time.strftime('%H:%M:%S')}] {step}{extra}", flush=True)


def click_if(pg, sel, timeout=700):
    try:
        loc = pg.locator(sel).first
        if loc.count() == 0:
            return False
        loc.click(timeout=timeout)
        return True
    except Exception as e:
        log("  click-fail", sel, str(e)[:100])
        return False


def set_range(pg, sel, val):
    ok = pg.evaluate(
        "(a) => { const el = document.querySelector(a[0]); if (!el) return false;"
        " el.value = String(a[1]); el.dispatchEvent(new Event('input', {bubbles:true}));"
        " el.dispatchEvent(new Event('change', {bubbles:true})); return true; }",
        [sel, val],
    )
    return ok


def setup_day1(pg, rec):
    """走引导：调味道 → 加两样浇头 → 改价 → 开门。"""
    pg.wait_for_selector(".sitecard", timeout=30000)
    pg.wait_for_timeout(500)
    pg.locator('.sitecard[data-site="alley"]').click()
    pg.wait_for_timeout(300)
    pg.locator("[data-open]").first.click()
    pg.wait_for_timeout(700)

    click_if(pg, '[data-tab="recipe"]')
    pg.wait_for_timeout(500)
    for i, v in enumerate([60, 55, 70, 50, 70, 45, 50, 40]):
        set_range(pg, f'[data-param="soup:{i}"]', v)
    for i, v in enumerate([50, 40, 65, 60, 35]):
        set_range(pg, f'[data-param="noodle:{i}"]', v)
    pg.wait_for_timeout(500)
    s = snap(pg)
    log("setup-score", s["guide"], "| guideVis", s["guideVisible"])
    click_if(pg, "[data-mclose]")
    pg.wait_for_timeout(300)
    for top in ["top.sourbamboo", "top.douchi"]:
        click_if(pg, f'[data-top="{top}"]')
        pg.wait_for_timeout(250)
    click_if(pg, '[data-tab="recipe"]')
    pg.wait_for_timeout(400)
    set_range(pg, "[data-price]", 10)
    pg.wait_for_timeout(400)
    click_if(pg, "[data-mclose]")
    pg.wait_for_timeout(300)
    s = snap(pg)
    log("setup-done", f"price={s['price']} guide={s['guide']} cash={s['cash']}")
    return s


def choose_event(pg, s, rec):
    """AI 玩家选事件：优先 0 花费的选项（文本里没有 ¥ 数字），否则选最便宜的。"""
    choices = s["evt"]["choices"]
    idx = None
    costs = []
    for i, c in enumerate(choices):
        m = re.findall(r"¥\s*([\d,]+)", c["txt"])
        costs.append(int(m[0].replace(",", "")) if m else 0 if not c["dis"] else 10**9)
    for i, c in enumerate(choices):
        if not c["dis"]:
            idx = i if idx is None else (i if costs[i] < costs[idx] else idx)
    rec["events"].append({"title": s["evt"]["title"], "body": s["evt"]["body"][:120], "choices": choices, "pick": idx})
    log("event", s["evt"]["title"], "| choose", idx)
    sel = f'.evtbtn[data-evt-choice="{idx if idx is not None else 0}"]'
    click_if(pg, sel)
    pg.wait_for_timeout(400)


def run(args):
    rec = {"days": [], "events": [], "issues": [], "shots": [], "steps": 0}
    errs = []
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=["--force-device-scale-factor=1"])
        ctx = b.new_context(viewport={"width": args.width, "height": args.height}, service_workers="block", device_scale_factor=1)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)[:200]))
        pg.on("console", lambda m: errs.append("console:" + m.text[:200]) if m.type == "error" else None)
        try:
            pg.goto(args.url, wait_until="load", timeout=30000)
            setup_day1(pg, rec)

            def shot(tag):
                p = OUT / f"{args.slug}-{tag}.png"
                pg.screenshot(path=str(p))
                rec["shots"].append(p.name)

            t_start = time.time()
            last_month = -1
            while time.time() - t_start < args.minutes * 60:
                s = snap(pg)
                if s["month"] != last_month:
                    last_month = s["month"]
                    log("month-enter", f"month={s['month']} day={s['day']} cash={s['cash']}")
                if len(rec["days"]) >= args.days:
                    break

                # ---- 准备阶段：开门（每天先确认速度 ×16；再次日会保留速度） ----
                if s["phase"] == "prep":
                    # 每 7 天按「昨天看价牌走的人」调一次价
                    d = s["day"]
                    if d > 1 and (d - 1) % 7 == 0 and rec["days"]:
                        last = rec["days"][-1]
                        lp = last.get("lostPrice") or 0
                        sv = last.get("served") or 0
                        share = lp / max(1, lp + sv)
                        cur = s["price"]
                        newp = cur
                        if share > 0.15 and cur > 9:
                            newp = cur - 1
                        elif share < 0.05 and cur < 13:
                            newp = cur + 1
                        if newp != cur:
                            click_if(pg, '[data-tab="recipe"]')
                            pg.wait_for_timeout(400)
                            set_range(pg, "[data-price]", newp)
                            pg.wait_for_timeout(300)
                            click_if(pg, "[data-mclose]")
                            pg.wait_for_timeout(200)
                            log("ai-decision", f"price {cur} -> {newp} (lostPrice share {share:.2f})")
                    if not click_if(pg, "[data-openpill]"):
                        rec["issues"].append({"day": d, "kind": "无法开门", "snap": {k: s.get(k) for k in ("phase", "openpill", "dayReport", "evt")}})
                        pg.wait_for_timeout(500)
                        continue
                    pg.wait_for_timeout(400)
                    click_if(pg, '[data-speed="16"]')
                    continue

                # ---- 打烊单：记录 + 收工 ----
                if s["dayReport"]:
                    dr = s["dayReport"]
                    rec["days"].append({
                        "month": s["month"], "day": s["day"], "cash": s["cash"], "price": s["price"],
                        "served": s["served"], "lost": s["lost"], "lostPrice": s["lostPrice"],
                        "report": dr,
                    })
                    log("day", f"m{s['month']}d{s['day']}", "|", dr["rev"], dr["served"], dr["lost"], "| sat", dr["sat"], "| cash", dr["cash"], "| settle", dr["settle"][:40] if dr["settle"] else None)
                    if (s["day"] in (1, 7, 14, 21, 28, 30)) or (s["day"] % 10 == 0):
                        shot(f"day{s['day']}-report")
                    click_if(pg, "[data-day-next]")
                    pg.wait_for_timeout(600)
                    continue

                # ---- 营业中：先处理事件，再点动作 ----
                if s["evt"]:
                    choose_event(pg, s, rec)
                    continue

                if s["frenzy"] and s["frenzy"]["vis"] and not s["frenzy"]["dis"]:
                    if click_if(pg, '[data-frenzy-open]'):
                        rec["steps"] += 1
                        pg.wait_for_timeout(200)
                        continue
                if s["serve"] and s["serve"]["vis"] and not s["serve"]["dis"]:
                    if click_if(pg, '[data-shift="serve"]'):
                        rec["steps"] += 1
                        pg.wait_for_timeout(200)
                        continue
                if s["pull"] and s["pull"]["vis"] and not s["pull"]["dis"]:
                    if click_if(pg, '[data-shift="pull"]'):
                        rec["steps"] += 1
                        pg.wait_for_timeout(200)
                        continue

                if s["phase"] == "open":
                    # 卡住检测：每分钟看 clock 是否前进
                    if rec["steps"] % 50 == 0:
                        pass
                    pg.wait_for_timeout(350)
                    continue

                pg.wait_for_timeout(350)

            # 结束前把月报页签看一眼
            click_if(pg, '[data-tab="ledger"]')
            pg.wait_for_timeout(400)
            tip = pg.evaluate("() => { const e = document.querySelector('.modal:not([hidden]) .modalbox'); const b = e ? e.querySelector('.modalbody') : null;"
                              " return {title: (e && e.querySelector('[data-mtitle]')||{}).textContent,"
                              " bodyLen: b ? (b.innerText||'').length : 0,"
                              " months: b ? [...b.querySelectorAll('[data-month-total]')].map(n=>n.textContent.trim()).slice(0,3) : null}; }")
            rec["ledger"] = tip
            shot("ledger-end")
            rec["final"] = snap(pg)
        finally:
            rec["errors"] = errs
            (OUT / f"{args.slug}-record.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
            log("DONE", f"days={len(rec['days'])} steps={rec['steps']} events={len(rec['events'])} errors={len(errs)}")
            for e in errs[:5]:
                log("  ERR", e)
            b.close()
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4246/")
    ap.add_argument("--slug", default="long1")
    ap.add_argument("--days", type=int, default=10)
    ap.add_argument("--minutes", type=float, default=8.0)
    ap.add_argument("--width", type=int, default=1440)
    ap.add_argument("--height", type=int, default=900)
    args = ap.parse_args()
    run(args)


if __name__ == "__main__":
    main()
