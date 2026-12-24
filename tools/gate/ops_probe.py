# -*- coding: utf-8 -*-
"""批 MB81′ · 日循环三天操作计数（真实 pointerdown）。

MB86′ 后默认 daily 是 live，本旧盒回归探针自行钉住 `?mode=daily&daily=box`。
策略 default：晨报看牌 -> 选牌 -> running 内可点就添火（至多2）-> 等晚报 -> 收晚报；
策略 skip：全程不碰火；两者各走三天。真实鼠标/触摸坐标派发，document 捕获阶段
只记 e.target.closest('[data-act]')?.dataset.act。default 每天必做<=3、总<=5；
skip 每天必做==3、总==3（纯3下/天）。结果落 evidence/mb81-2026-12-21/ops-probe.json。
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
EVID = GAME / "data" / "evidence" / "mb81-2026-12-21"
sys.path.insert(0, str(HERE))
import probe_watchdog  # noqa: E402

DEFAULT_URL = "http://localhost:4250/"
RUN_MS = 9000
CORE = {"flow-to-cards", "flow-pick-card", "flow-next-day"}
LOG_INIT = "(()=>{ window.__mb81OpsLog = []; document.addEventListener('pointerdown', (e) => { const a = e.target && e.target.closest ? e.target.closest('[data-act]') : null; window.__mb81OpsLog.push(a ? a.dataset.act : null); }, true); return true; })()"


def url_with(base: str, **updates: str) -> str:
    u = urlsplit(base if base.endswith("/") else base + "/")
    q = dict(parse_qsl(u.query, keep_blank_values=True))
    q.update(updates)
    return urlunsplit((u.scheme, u.netloc, u.path, urlencode(q), u.fragment))


def js_click(pg, sel: str) -> None:
    ok = pg.evaluate("(s)=>{const e=document.querySelector(s); if(!e)return false; e.click(); return true;}", sel)
    if not ok:
        raise RuntimeError("js click missing " + sel)


def tap_xy(pg, sel: str) -> None:
    loc = pg.locator(sel).first
    loc.wait_for(state="visible", timeout=7000)
    box = loc.bounding_box(timeout=4000)
    if not box:
        raise RuntimeError("no box " + sel)
    pg.touchscreen.tap(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    pg.wait_for_timeout(100)


def wait_act(pg, act: str, timeout: int = 7000) -> None:
    pg.wait_for_function(
        "(a)=>{const r=document.querySelector('[data-flow=\"daily\"]');return !!r&&r.dataset.act===a&&!!document.querySelector('[data-flow-act=\"'+a+'\"]')}",
        arg=act, timeout=timeout,
    )


def enter(pg, base: str, speed: int) -> None:
    pg.goto(url_with(base, mode="daily", runspeed=str(speed), daily="box"), wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    js_click(pg, '[data-site="alley"]')
    pg.wait_for_timeout(220)
    js_click(pg, "[data-chips] .chip")
    pg.wait_for_timeout(220)
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=10000)
    tap_xy(pg, "[data-open]")
    pg.wait_for_selector('[data-flow="daily"]', timeout=15000)
    wait_act(pg, "morning")


def run_strategy(browser, base: str, strategy: str, speed: int) -> dict:
    ctx = browser.new_context(viewport={"width": 360, "height": 800}, is_mobile=True, has_touch=True, device_scale_factor=1, locale="zh-CN")
    pg = ctx.new_page()
    errors: list[str] = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    result: dict = {"strategy": strategy, "runspeed": speed, "days": [], "ok": False, "error": None, "pageerrors": errors}
    try:
        enter(pg, base, speed)
        pg.evaluate(LOG_INIT)
        day = int(pg.locator('[data-flow="daily"]').get_attribute("data-day") or "0")
        start_day = day
        for i in range(3):
            before_log = pg.evaluate("window.__mb81OpsLog.slice()")
            start_n = len(before_log)
            tap_xy(pg, '[data-act="flow-to-cards"]')
            wait_act(pg, "cards")
            tap_xy(pg, "button[data-card-id]")
            wait_act(pg, "running")
            fired = 0
            if strategy == "default":
                for _ in range(2):
                    fire = pg.locator("[data-flow-fire]").first
                    if fire.count() and fire.is_visible() and fire.is_enabled():
                        tap_xy(pg, "[data-flow-fire]")
                        fired += 1
                        pg.wait_for_timeout(80)
                    else:
                        break
                pg.wait_for_timeout(100)
            wait_act(pg, "evening", timeout=RUN_MS + 4000)
            stats = {k: (pg.locator(f'[data-flow-stat="{k}"]').inner_text() or "").strip() for k in ("revenue", "served", "cash", "score")}
            tap_xy(pg, '[data-act="flow-next-day"]')
            wait_act(pg, "morning")
            after = pg.evaluate("window.__mb81OpsLog.slice()")
            log = after[start_n:]
            day_after = int(pg.locator('[data-flow="daily"]').get_attribute("data-day") or "0")
            must = sum(1 for x in log if x in CORE)
            item = {"dayBefore": day, "dayAfter": day_after, "act": "morning", "log": log, "must": must, "total": len(log), "fireClicks": fired, "stats": stats}
            if strategy == "default":
                item["ok"] = must <= 3 and len(log) <= 5 and day_after == day + 1
            else:
                item["ok"] = must == 3 and len(log) == 3 and "flow-fire" not in log and day_after == day + 1
            result["days"].append(item)
            day = day_after
        result["start_day"] = start_day
        result["end_day"] = day
        result["ok"] = len(result["days"]) == 3 and all(x["ok"] for x in result["days"]) and day == start_day + 3 and not errors
    except Exception as exc:
        result["error"] = repr(exc)
        result["ok"] = False
        traceback.print_exc()
    finally:
        ctx.close()
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--strategy", choices=["both", "default", "skip"], default="both")
    ap.add_argument("--runspeed", type=int, default=900)
    ap.add_argument("--out", default=str(EVID / "ops-probe.json"))
    args = ap.parse_args()
    probe_watchdog.arm("mb81")
    base = args.url.rstrip("/") + "/"
    strategies = ["default", "skip"] if args.strategy == "both" else [args.strategy]
    data: dict[str, dict] = {}
    all_ok = True
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            for strategy in strategies:
                r = run_strategy(browser, base, strategy, args.runspeed)
                data[strategy] = r
                all_ok = all_ok and r["ok"]
                print(f"{'PASS' if r['ok'] else 'FAIL'} ops:{strategy} · " + "; ".join(
                    f"d{x['dayBefore']}->{x['dayAfter']} must={x['must']} total={x['total']} fire={x['fireClicks']} log={x['log']}" for x in r["days"]
                ) + (f" err={r['error']}" if r.get("error") else ""), flush=True)
        finally:
            browser.close()
    out = {"ok": all_ok, "url": base, "strategy_arg": args.strategy, "strategies": data, "rules": {"default_each_must_lte": 3, "default_each_total_lte": 5, "skip_each_must_eq": 3, "skip_each_total_eq": 3, "three_days": True}}
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"SUMMARY ok={all_ok} out={args.out}", flush=True)
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
