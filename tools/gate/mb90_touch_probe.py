# -*- coding: utf-8 -*-
"""MB90′ P1422：真实移动端 Chromium 的触控重复事件负样本。

只发真 tap / pointer+touch+click 组合，不改源码、不改 sim、不注 state。
输出每例的 planId、fireUsed、分钟、日志与截图；现状已绿就如实记已绿。
"""
from __future__ import annotations

import argparse
import datetime
import json
import sys
import time
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs" / "mb90" / "evidence" / "p1422"
UA = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36"


def qurl(base: str, **kw: str) -> str:
    u = urlsplit(base)
    q = dict(parse_qsl(u.query, keep_blank_values=True))
    q.update({k: str(v) for k, v in kw.items()})
    return urlunsplit((u.scheme, u.netloc, u.path or "/", urlencode(q), ""))


def mobile_context(browser):
    return browser.new_context(
        viewport={"width": 390, "height": 844},
        screen={"width": 390, "height": 844},
        device_scale_factor=3,
        is_mobile=True,
        has_touch=True,
        locale="zh-CN",
        user_agent=UA,
    )


def tap_sel(pg, selector: str) -> tuple[float, float]:
    loc = pg.locator(selector).first
    loc.wait_for(state="visible", timeout=8000)
    box = loc.bounding_box()
    if not box:
        raise RuntimeError(f"no box for {selector}")
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    pg.touchscreen.tap(x, y)
    return x, y


def enter_cards(pg, base: str, seed: int) -> list[dict]:
    pg.goto(qurl(base, mode="daily", daily="live", seed=seed, arm="C", livepace="slow"), wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click(force=True)
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click(force=True)
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    tap_sel(pg, "[data-open]")
    pg.wait_for_selector('[data-act="flow-to-cards"]', timeout=20000)
    tap_sel(pg, '[data-act="flow-to-cards"]')
    pg.wait_for_selector('[data-act="flow-pick-card"]', timeout=8000)
    return pg.locator('[data-act="flow-pick-card"]').evaluate_all(
        "els=>els.map(e=>({id:e.dataset.cardId,text:e.textContent.trim(),x:e.getBoundingClientRect().x+e.getBoundingClientRect().width/2,y:e.getBoundingClientRect().y+e.getBoundingClientRect().height/2}))"
    )


def snap(pg) -> dict:
    return pg.evaluate(
        """() => {
          let d={}, l={};
          try { d=JSON.parse(localStorage.getItem('laoyou.daily.v1')||'{}'); } catch {}
          try { l=JSON.parse(localStorage.getItem('laoyou.daily.live.v1')||'{}'); } catch {}
          const b=document.querySelector('[data-live-bottom]');
          return {act:d.act??null,planId:d.planId??null,day:d.day??null,startedAt:d.startedAt??null,
            fireUsed:l.fireUsed??null,minute:l.minute??null,pace:l.pace??null,log:Array.isArray(l.log)?l.log:[],
            spent:Array.isArray(l.spent)?l.spent:[],slot:l.slot??null,
            bottomUsed:b?.dataset.handUsed??null,bottomMax:b?.dataset.handMax??null,
            bubble:document.querySelector('[data-live-bubble]')?.dataset.handKind??null,
            paper:!!document.querySelector('[data-live-event]'),view:document.documentElement.dataset.dailyView??null};
        }"""
    )


BURST_JS = """([selector,index,n]) => {
  const el=document.querySelectorAll(selector)[index];
  if(!el) return {sent:0,connected:false};
  const r=el.getBoundingClientRect(), x=r.x+r.width/2, y=r.y+r.height/2;
  const init={bubbles:true,cancelable:true,view:window,clientX:x,clientY:y,pointerType:'touch',isPrimary:true,pointerId:17};
  const mkTouch=(id)=>new Touch({identifier:id,target:el,clientX:x,clientY:y,pageX:x,pageY:y,screenX:x,screenY:y,radiusX:1,radiusY:1,rotationAngle:0,force:1});
  for(let i=0;i<n;i++){
    const touch=mkTouch(100+i);
    el.dispatchEvent(new PointerEvent('pointerdown',init));
    el.dispatchEvent(new TouchEvent('touchstart',{bubbles:true,cancelable:true,touches:[touch],targetTouches:[touch],changedTouches:[touch]}));
    el.dispatchEvent(new PointerEvent('pointerup',init));
    el.dispatchEvent(new TouchEvent('touchend',{bubbles:true,cancelable:true,touches:[],targetTouches:[],changedTouches:[touch]}));
    el.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true,view:window,clientX:x,clientY:y}));
  }
  return {sent:n,connected:el.isConnected};
}"""

TWO_CARDS_JS = """([a,b]) => {
  const els=[document.querySelectorAll('[data-act="flow-pick-card"]')[a],document.querySelectorAll('[data-act="flow-pick-card"]')[b]];
  const ids=els.map(e=>e?.dataset.cardId??null);
  for(let i=0;i<els.length;i++){
    const el=els[i];
    if(!el) continue;
    const r=el.getBoundingClientRect(), x=r.x+r.width/2, y=r.y+r.height/2;
    const init={bubbles:true,cancelable:true,view:window,clientX:x,clientY:y,pointerType:'touch',isPrimary:true,pointerId:19};
    const touch=new Touch({identifier:200+i,target:el,clientX:x,clientY:y,pageX:x,pageY:y,screenX:x,screenY:y,radiusX:1,radiusY:1,rotationAngle:0,force:1});
    el.dispatchEvent(new PointerEvent('pointerdown',init));
    el.dispatchEvent(new TouchEvent('touchstart',{bubbles:true,cancelable:true,touches:[touch],targetTouches:[touch],changedTouches:[touch]}));
    el.dispatchEvent(new PointerEvent('pointerup',init));
    el.dispatchEvent(new TouchEvent('touchend',{bubbles:true,cancelable:true,touches:[],targetTouches:[],changedTouches:[touch]}));
    el.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true,view:window,clientX:x,clientY:y}));
  }
  return ids;
}"""


def row(name: str, ok: bool, **facts) -> dict:
    return {"name": name, "ok": bool(ok), **facts}


def run(base: str) -> tuple[bool, dict]:
    from playwright.sync_api import sync_playwright

    OUT.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    errors: list[str] = []
    allowed: list[str] = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        version = browser.version

        phase = {"name": "init"}

        def open_pg(seed: int):
            ctx = mobile_context(browser)
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: errors.append(f"{phase['name']}: {e} :: {getattr(e, 'stack', '')[:1800]}"))
            pg.on("console", lambda m: allowed.append(m.text) if m.type == "error" and ("laoyou-api" in m.text or "Failed to load resource" in m.text) else (errors.append(m.text) if m.type == "error" else None))
            cards = enter_cards(pg, base, seed)
            return ctx, pg, cards

        # 真 tap 源：50ms 两下同点；第一次选中即换幕，第二下不能另选第二张。
        phase["name"] = "cards_real_double_tap_50ms"
        ctx, pg, cards = open_pg(141)
        try:
            x, y = cards[0]["x"], cards[0]["y"]
            pg.touchscreen.tap(x, y)
            t1 = time.monotonic()
            time.sleep(0.050)
            pg.touchscreen.tap(x, y)
            gap_ms = round((time.monotonic() - t1) * 1000, 1)
            time.sleep(0.45)
            s = snap(pg)
            pg.screenshot(path=str(OUT / "cards-double-50ms-running.png"))
            ok = s["act"] == "running" and s["planId"] == cards[0]["id"] and s["startedAt"] is not None
            rows.append(row("cards_real_double_tap_50ms", ok, picked=cards[0]["id"], candidate_ids=[c["id"] for c in cards], gap_ms=gap_ms, snap=s))
        finally:
            ctx.close()

        # 同一拍把 pointerdown/touchstart/click 发两遍；目标第二遍已 detach，必须仍只有第一张。
        for name, seed in [("cards_composite_double_same_task", 142), ("cards_two_cards_composite_same_task", 143)]:
            phase["name"] = name
            ctx, pg, cards = open_pg(seed)
            try:
                if name.endswith("two_cards_composite_same_task"):
                    sent = pg.evaluate(TWO_CARDS_JS, [0, 1])
                    expected = cards[0]["id"]
                else:
                    sent = pg.evaluate(BURST_JS, ['[data-act="flow-pick-card"]', 0, 2])
                    expected = cards[0]["id"]
                time.sleep(0.45)
                s = snap(pg)
                ok = s["act"] == "running" and s["planId"] == expected and s["startedAt"] is not None
                rows.append(row(name, ok, sent=sent, expected=expected, candidates=[c["id"] for c in cards], snap=s))
            finally:
                ctx.close()

        # 手边：气泡同点同拍双发，一次动作只扣一火。
        phase["name"] = "hand_composite_double_same_task"
        ctx, pg, cards = open_pg(144)
        try:
            pg.touchscreen.tap(cards[0]["x"], cards[0]["y"])
            pg.wait_for_selector('[data-live-bubble]', timeout=8000)
            before = snap(pg)
            kind = before["bubble"]
            sent = pg.evaluate(BURST_JS, ["[data-live-bubble]", 0, 2])
            time.sleep(0.35)
            after = snap(pg)
            pg.screenshot(path=str(OUT / "hand-after-double-burst.png"))
            hand_delta = len([e for e in after["log"] if e.get("t") == "hand"]) - len([e for e in before["log"] if e.get("t") == "hand"])
            fired = (after["fireUsed"] or 0) - (before["fireUsed"] or 0)
            maxn = int(after["bottomMax"] or 0)
            ok = hand_delta == 1 and fired == 1 and (after["fireUsed"] or 0) <= maxn and str(after["bottomUsed"]) == str(after["fireUsed"])
            rows.append(row("hand_composite_double_same_task", ok, kind=kind, sent=sent, hand_log_delta=hand_delta, fire_delta=fired, before=before, after=after))
        finally:
            ctx.close()

        # 真 tap 双发后 50ms 再点同坐标：仍只能扣一次火；若恰有下一枚也如实列出。
        phase["name"] = "hand_real_double_tap_50ms"
        ctx, pg, cards = open_pg(145)
        try:
            pg.touchscreen.tap(cards[0]["x"], cards[0]["y"])
            pg.wait_for_selector('[data-live-bubble]', timeout=8000)
            before = snap(pg)
            box = pg.locator('[data-live-bubble]').bounding_box()
            x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
            pg.touchscreen.tap(x, y)
            time.sleep(0.050)
            pg.touchscreen.tap(x, y)
            time.sleep(0.40)
            after = snap(pg)
            hand_delta = len([e for e in after["log"] if e.get("t") == "hand"]) - len([e for e in before["log"] if e.get("t") == "hand"])
            fired = (after["fireUsed"] or 0) - (before["fireUsed"] or 0)
            maxn = int(after["bottomMax"] or 0)
            ok = hand_delta == 1 and fired == 1 and (after["fireUsed"] or 0) <= maxn
            rows.append(row("hand_real_double_tap_50ms", ok, hand_log_delta=hand_delta, fire_delta=fired, before=before, after=after, next_bubble=after["bubble"]))
        finally:
            ctx.close()

        # 真实第 2 天事件：seed=1 的自然事件在 m1 到；同拍发两遍只许记一次 idx=1，6 秒超时不得再补 idx=0。
        phase["name"] = "event_composite_double_same_task"
        ctx, pg, cards = open_pg(1)
        try:
            pg.touchscreen.tap(cards[0]["x"], cards[0]["y"])
            pg.wait_for_selector('[data-live-close]', timeout=5000)
            tap_sel(pg, '[data-live-close]')
            pg.wait_for_selector('[data-act="flow-next-day"]', timeout=10000)
            tap_sel(pg, '[data-act="flow-next-day"]')
            pg.wait_for_selector('[data-act="flow-to-cards"]', timeout=8000)
            tap_sel(pg, '[data-act="flow-to-cards"]')
            pg.wait_for_selector('[data-act="flow-pick-card"]', timeout=5000)
            cards2 = pg.locator('[data-act="flow-pick-card"]').evaluate_all("els=>els.map(e=>({id:e.dataset.cardId,x:e.getBoundingClientRect().x+e.getBoundingClientRect().width/2,y:e.getBoundingClientRect().y+e.getBoundingClientRect().height/2}))")
            pg.touchscreen.tap(cards2[0]["x"], cards2[0]["y"])
            pg.wait_for_selector('[data-live-event]', timeout=12000)
            before = snap(pg)
            pg.screenshot(path=str(OUT / "event-paper-before.png"))
            title = pg.locator('[data-live-event-title]').inner_text()
            sent = pg.evaluate(BURST_JS, ['[data-live-event-choice="1"]', 0, 2])
            time.sleep(0.35)
            after = snap(pg)
            pg.screenshot(path=str(OUT / "event-after-double-burst.png"))
            time.sleep(6.25)
            late = snap(pg)
            ev = lambda s: [e for e in s["log"] if e.get("t") == "evt"]
            ok = len(ev(after)) == 1 and ev(after)[0].get("idx") == 1 and not after["paper"] and len(ev(late)) == 1 and ev(late)[0].get("idx") == 1 and 0 <= after["minute"] - before["minute"] <= 3 and late["minute"] >= after["minute"]
            rows.append(row("event_composite_double_same_task", ok, day=before["day"], title=title, sent=sent, before=before, after=after, late=late))
        except Exception as exc:  # noqa: BLE001
            rows.append(row("event_composite_double_same_task", False, error=repr(exc), cards=cards))
        finally:
            ctx.close()

        browser.close()

    # 页面错误独立计；语言/接口 404 属于离线环境白噪音，不混作产品断言。
    bad_err = [e for e in errors if "Failed to load resource" not in e]
    rows.append(row("no_page_or_console_errors", not bad_err, errors=bad_err, resource_noise=allowed[:12]))
    ok = all(r["ok"] for r in rows)
    data = {"generatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "url": base, "browser": version, "mobile": {"viewport": [390, 844], "dsf": 3, "is_mobile": True, "has_touch": True, "ua": UA}, "rows": rows, "ok": ok}
    (OUT / "mb90-touch-probe.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"TOUCH-PROBE {'ALL PASS' if ok else 'FAILED'} {sum(1 for r in rows if r['ok'])}/{len(rows)}", flush=True)
    for r in rows:
        print(("PASS " if r["ok"] else "FAIL ") + r["name"], flush=True)
    return ok, data


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:4249/")
    args = ap.parse_args()
    ok, _ = run(args.url)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
