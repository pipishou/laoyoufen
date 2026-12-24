# -*- coding: utf-8 -*-
"""批 MB82′ · 阿莫上线探针（真 build / vite preview 4252，`?mode=daily` 走 3 天）。

判据源：`.junshi/handoff/fork52-mb82.md` §4 第二步。
① 无代理时 `data-ai-offline==="1"`，晨报/选牌/晚报 `[data-ai-voice]` 本地模板均非空；
② 主 CTA 中心命中、尺寸 ≥44px；改名入口同验；
③ 改名 2–4 字后晨报/晚报/卡片 why 都跟新名，localStorage 记 laoyou.ai.name；
④ 3 天操作计数：必做 ==3（flow-to-cards/flow-pick-card/flow-next-day）、总 ≤5；
⑤ 手机 360×800 无横溢、无裁字、字号 ≥12；
⑥ pageerror 0。
输出 `game/data/evidence/mb82-2026-12-21/mb82-probe.json` + 截图。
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
EVID = GAME / "data" / "evidence" / "mb82-2026-12-21"
sys.path.insert(0, str(HERE))
import probe_watchdog  # noqa: E402

DEFAULT_URL = "http://localhost:4252/"
RUN_SPEED = 800
CORE = {"flow-to-cards", "flow-pick-card", "flow-next-day"}
NEW_NAME = "李姐"
LOG_INIT = (
    "(()=>{ window.__mb82Ops = []; document.addEventListener('pointerdown', (e) => {"
    " const a = e.target && e.target.closest ? e.target.closest('[data-act]') : null;"
    " window.__mb82Ops.push(a ? a.dataset.act : null); }, true); return true; })()"
)


def url_with(base: str, **updates: str) -> str:
    u = urlsplit(base if base.endswith("/") else base + "/")
    q = dict(parse_qsl(u.query, keep_blank_values=True))
    for k, v in updates.items():
        if v == "":
            q.pop(k, None)
        else:
            q[k] = v
    return urlunsplit((u.scheme, u.netloc, u.path, urlencode(q), u.fragment))


def js_click(pg, sel: str) -> bool:
    return bool(pg.evaluate("(s)=>{const e=document.querySelector(s); if(!e)return false; e.click(); return true;}", sel))


def tap_xy(pg, sel: str) -> tuple[float, float]:
    loc = pg.locator(sel).first
    loc.wait_for(state="visible", timeout=8000)
    box = loc.bounding_box(timeout=5000)
    if not box:
        raise RuntimeError("no box " + sel)
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    pg.touchscreen.tap(x, y)
    pg.wait_for_timeout(120)
    return x, y


def wait_act(pg, act: str, timeout: int = 9000) -> None:
    pg.wait_for_function(
        "(a)=>{const r=document.querySelector('[data-flow=\"daily\"]');return !!r&&r.dataset.act===a&&!!document.querySelector('[data-flow-act=\"'+a+'\"]')}",
        arg=act, timeout=timeout,
    )


def enter_daily(pg, base: str) -> None:
    pg.goto(url_with(base, mode="daily", daily="box", runspeed=str(RUN_SPEED)), wait_until="load", timeout=30000)
    pg.wait_for_function(
        "()=>!!document.querySelector('.sitecard')||!!document.querySelector('[data-flow=\"daily\"]')", timeout=25000
    )
    if pg.locator(".sitecard").count() > 0:
        js_click(pg, '[data-site="alley"]')
        pg.wait_for_timeout(220)
        js_click(pg, "[data-chips] .chip")
        pg.wait_for_timeout(220)
        pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=10000)
        tap_xy(pg, "[data-open]")
    pg.wait_for_selector('[data-flow="daily"]', timeout=15000)
    wait_act(pg, "morning")
    pg.wait_for_timeout(400)


SNAP_JS = r"""
() => {
  const root = document.querySelector('[data-flow="daily"]');
  if (!root) return { missing: true };
  const vis = (e) => {
    const c = getComputedStyle(e), r = e.getBoundingClientRect();
    return c.display !== 'none' && c.visibility !== 'hidden' && +c.opacity > 0.05 && r.width > 0 && r.height > 0;
  };
  const T = (e) => (e ? (e.innerText || e.textContent || '').trim() : '');
  const voices = [...root.querySelectorAll('[data-ai-voice]')].filter(vis).map(e => ({
    v: e.getAttribute('data-ai-voice'), local: e.getAttribute('data-ai-local'),
    text: T(e).slice(0, 80), empty: !T(e),
  }));
  const cards = [...root.querySelectorAll('[data-card-id]')].filter(vis).map(e => ({
    id: e.dataset.cardId, why: T(e.querySelector('[data-card-why]')),
    whyLocal: (e.querySelector('[data-card-why]') || { getAttribute: () => null }).getAttribute('data-ai-local'),
  }));
  const ctrls = [...root.querySelectorAll('[data-act]')].filter(vis).map(e => {
    const r = e.getBoundingClientRect();
    const cx = r.x + r.width / 2, cy = r.y + r.height / 2;
    const hit = document.elementFromPoint(cx, cy);
    return {
      act: e.dataset.act, text: T(e).slice(0, 20), w: +r.width.toFixed(1), h: +r.height.toFixed(1),
      hit: !!hit && (hit === e || e.contains(hit)),
    };
  });
  const renameEl = root.querySelector('[data-flow-rename]');
  const rename = renameEl ? (() => { const r = renameEl.getBoundingClientRect();
    const hit = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
    return { text: T(renameEl), w: +r.width.toFixed(1), h: +r.height.toFixed(1), hit: !!hit && (hit === renameEl || renameEl.contains(hit)) }; })() : null;
  const clipped = [];
  let minFont = 999;
  for (const e of [...root.querySelectorAll('[data-ai-voice], button, p, li, h1, .daily-who, .daily-stat, .daily-stats span')].filter(vis)) {
    const r = e.getBoundingClientRect();
    if (e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1) clipped.push('clip:' + T(e).slice(0, 14));
    if (r.left < -1 || r.right > innerWidth + 1 || r.bottom > innerHeight + 1) clipped.push('outside:' + T(e).slice(0, 14));
    if (T(e)) minFont = Math.min(minFont, parseFloat(getComputedStyle(e).fontSize));
  }
  return {
    act: root.dataset.act || '', day: Number(root.dataset.day || 0),
    offline: root.getAttribute('data-ai-offline'), local: root.getAttribute('data-ai-local'),
    greet: T(root.querySelector('[data-ai-voice="morning-greet"]')),
    greetLocal: (root.querySelector('[data-ai-voice="morning-greet"]') || { getAttribute: () => null }).getAttribute('data-ai-local'),
    who: T(root.querySelector('.daily-who')),
    renameText: rename ? rename.text : '',
    voices, cards, ctrls, rename,
    name: localStorage.getItem('laoyou.ai.name'),
    headline: T(root.querySelector('[data-flow-headline]')),
    eveningLocal: (root.querySelector('[data-ai-voice="evening-headline"]') || { getAttribute: () => null }).getAttribute('data-ai-local'),
    rootSW: root.scrollWidth, rootCW: root.clientWidth, docSW: document.documentElement.scrollWidth, iw: innerWidth,
    clipped, minFont,
  };
}
"""


def snap(pg) -> dict:
    return pg.evaluate(SNAP_JS)


def png(pg, name: str) -> None:
    pg.screenshot(path=str(EVID / f"{name}.png"), full_page=False)


class Checks:
    def __init__(self) -> None:
        self.rows: list[dict] = []

    def add(self, name: str, ok: bool, detail: str) -> bool:
        self.rows.append({"name": name, "ok": bool(ok), "detail": detail})
        print(("PASS " if ok else "FAIL ") + name + " · " + detail, flush=True)
        return bool(ok)


def layout_ok(s: dict) -> list[str]:
    bad: list[str] = []
    if s.get("docSW", 0) > s.get("iw", 0) + 1:
        bad.append(f"docSW {s.get('docSW')}>{s.get('iw')}")
    if s.get("rootSW", 0) > s.get("rootCW", 0) + 1:
        bad.append(f"root overflow {s.get('rootSW')}/{s.get('rootCW')}")
    if s.get("clipped"):
        bad.append("clipped " + ",".join(s["clipped"][:5]))
    if s.get("minFont", 99) < 11.95:
        bad.append(f"minFont {s.get('minFont')}")
    return bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--out", default=str(EVID / "mb82-probe.json"))
    args = ap.parse_args()
    probe_watchdog.arm("mb82")
    EVID.mkdir(parents=True, exist_ok=True)
    C = Checks()
    page_errors: list[str] = []
    console_errors: list[str] = []
    snaps: dict[str, dict] = {}
    days_log: list[dict] = []
    t0 = time.time()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            ctx = browser.new_context(
                viewport={"width": 360, "height": 800}, is_mobile=True, has_touch=True, device_scale_factor=1, locale="zh-CN",
            )
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: page_errors.append(str(e)))
            pg.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
            try:
                enter_daily(pg, args.url)
                pg.wait_for_function(
                    "()=>{const r=document.querySelector('[data-flow=\"daily\"]');return !!r&&r.getAttribute('data-ai-offline')==='1'}",
                    timeout=6000,
                )
                pg.wait_for_timeout(500)
                s = snap(pg)
                snaps["day1-morning"] = s
                png(pg, "360x800-morning")

                # b 断网离线标 + 晨报本地模板
                b_bad = layout_ok(s)
                if s["offline"] != "1":
                    b_bad.append("offline!=1")
                if s["greetLocal"] != "1":
                    b_bad.append("greetLocal!=1")
                if not s["greet"]:
                    b_bad.append("greet empty")
                morning_voices = [v for v in s["voices"] if v["v"] in ("morning-greet", "morning-brief")]
                if not morning_voices or any(v["empty"] for v in morning_voices):
                    b_bad.append("morning voice empty")
                C.add("b_offline_flag", not b_bad, f"offline={s['offline']} greetLocal={s['greetLocal']} greet=「{s['greet'][:24]}」 bad={b_bad}")

                # c 三处 [data-ai-voice] 之一：晨报（greet + 三条 brief 拆开数）
                brief_n = len([v for v in s["voices"] if v["v"] == "morning-brief"])
                C.add("c_morning_voice", brief_n >= 1 and not any(v["empty"] for v in s["voices"]),
                      f"voices={[(v['v'], v['local'], len(v['text'])) for v in s['voices']]} briefSlot={brief_n}")

                # 改名（真指针 tap + 输入 + 保存）
                ok_rename_click = bool(s.get("rename") and s["rename"]["hit"] and s["rename"]["w"] >= 43.95 and s["rename"]["h"] >= 43.95)
                tap_xy(pg, "[data-flow-rename]")
                pg.wait_for_selector("[data-flow-ai-name]", timeout=4000)
                pg.fill("[data-flow-ai-name]", NEW_NAME)
                png(pg, "360x800-rename-input")
                tap_xy(pg, "[data-flow-ai-name-save]")
                pg.wait_for_timeout(600)
                sr = snap(pg)
                snaps["renamed-morning"] = sr
                png(pg, "360x800-renamed-morning")
                g_bad: list[str] = []
                if not ok_rename_click:
                    g_bad.append("rename btn hit/size")
                if sr.get("name") != NEW_NAME:
                    g_bad.append(f"name={sr.get('name')}")
                if NEW_NAME not in sr.get("who", ""):
                    g_bad.append("who")
                if NEW_NAME not in sr.get("greet", "") or "阿莫" in sr.get("greet", ""):
                    g_bad.append("greet")
                g_bad.extend(layout_ok(sr))
                C.add("g_rename_morning", not g_bad, f"name={sr.get('name')} who={sr.get('who')} greet=「{sr.get('greet')}」 bad={g_bad}")

                # 操作计数开始
                pg.evaluate(LOG_INIT)
                ev_bad: list[str] = []
                for day_i in range(3):
                    d0 = snap(pg)
                    before_n = pg.evaluate("window.__mb82Ops.length")
                    # 主 CTA 中心命中
                    tap_xy(pg, '[data-act="flow-to-cards"]')
                    wait_act(pg, "cards")
                    pg.wait_for_timeout(200)
                    sc = snap(pg)
                    snaps[f"day{day_i+1}-cards"] = sc
                    if day_i == 0:
                        png(pg, "360x800-cards")
                    card_voices = [v for v in sc["voices"] if v["v"] == "card-why"]
                    c_bad = layout_ok(sc)
                    if len(card_voices) != 3 or any(v["empty"] for v in card_voices):
                        c_bad.append(f"card-why {[(v['empty'], len(v['text'])) for v in card_voices]}")
                    if NEW_NAME not in "".join(v["text"] for v in card_voices):
                        c_bad.append("card-why 不含新名")
                    if c_bad:
                        ev_bad.append(f"day{day_i+1} cards {c_bad}")
                    # 选牌
                    cta_pick = [c for c in sc["ctrls"] if c["act"] == "flow-pick-card"]
                    pick_ok = bool(cta_pick) and all(c["hit"] and c["w"] >= 43.95 and c["h"] >= 43.95 for c in cta_pick)
                    if not pick_ok:
                        ev_bad.append(f"day{day_i+1} pick ctrl {cta_pick[:2]}")
                    tap_xy(pg, "button[data-card-id]")
                    wait_act(pg, "running")
                    wait_act(pg, "evening", timeout=9000)
                    pg.wait_for_function(
                        "(n)=>((document.querySelector('[data-flow-headline]')||{}).textContent||'').includes(n)",
                        arg=NEW_NAME, timeout=5000,
                    )
                    pg.wait_for_timeout(250)
                    se = snap(pg)
                    snaps[f"day{day_i+1}-evening"] = se
                    if day_i == 0:
                        png(pg, "360x800-evening")
                    e_bad = layout_ok(se)
                    eve_voices = [v for v in se["voices"] if v["v"].startswith("evening")]
                    if not eve_voices or any(v["empty"] for v in eve_voices):
                        e_bad.append(f"evening voices {[(v['v'], v['empty']) for v in eve_voices]}")
                    if not eve_voices:
                        e_bad.append("no evening voice")
                    if NEW_NAME not in se.get("headline", ""):
                        e_bad.append("headline 不含新名")
                    if se.get("eveningLocal") != "1":
                        e_bad.append(f"eveningLocal={se.get('eveningLocal')}")
                    if e_bad:
                        ev_bad.append(f"day{day_i+1} evening {e_bad}")
                    # CTA 下一日中心命中
                    cta_next = [c for c in se["ctrls"] if c["act"] == "flow-next-day"]
                    next_ok = bool(cta_next) and all(c["hit"] and c["w"] >= 43.95 and c["h"] >= 43.95 for c in cta_next)
                    if not next_ok:
                        ev_bad.append(f"day{day_i+1} next ctrl {cta_next[:1]}")
                    tap_xy(pg, '[data-act="flow-next-day"]')
                    wait_act(pg, "morning")
                    pg.wait_for_timeout(400)
                    after_n = pg.evaluate("window.__mb82Ops.length")
                    full = pg.evaluate("window.__mb82Ops.slice()")
                    log = full[before_n:after_n]
                    must = sum(1 for x in log if x in CORE)
                    s_after = snap(pg)
                    snaps[f"day{day_i+1}-next-morning"] = s_after
                    ok_d = (must == 3 and len(log) <= 5 and s_after["day"] == d0["day"] + 1
                            and NEW_NAME in s_after.get("greet", ""))
                    days_log.append({"dayBefore": d0["day"], "dayAfter": s_after["day"], "log": log, "must": must, "total": len(log), "ok": ok_d})
                    if not ok_d:
                        ev_bad.append(f"day{day_i+1} ops must={must} total={len(log)} day={s_after['day']} log={log}")
                    if layout_ok(s_after):
                        ev_bad.append(f"day{day_i+1} morning layout {layout_ok(s_after)}")
                png(pg, "360x800-day4-morning")
                C.add("e_evening_voice", not [x for x in ev_bad if "evening" in x or "cards" in x],
                      f"bad={[x for x in ev_bad if 'evening' in x or 'cards' in x]}")
                C.add("f_cta_hit", not [x for x in ev_bad if "ctrl" in x], f"bad={[x for x in ev_bad if 'ctrl' in x]}")
                C.add("h_ops_3days", all(d["ok"] for d in days_log) and len(days_log) == 3,
                      json.dumps(days_log, ensure_ascii=False))
                C.add("i_overflow", not [x for x in ev_bad if "layout" in x], f"bad={[x for x in ev_bad if 'layout' in x]}")
            finally:
                ctx.close()
                browser.close()
    except Exception as exc:  # noqa: BLE001
        traceback.print_exc()
        C.add("probe_crashed", False, repr(exc))

    C.add("j_pageerrors", not page_errors, f"pageerrors={page_errors[:3]}")
    all_ok = bool(C.rows) and all(r["ok"] for r in C.rows)
    payload = {
        "url": args.url, "ok": all_ok, "elapsed_ms": round((time.time() - t0) * 1000),
        "rows": C.rows, "pageerrors": page_errors, "console_errors": console_errors[:5],
        "days": days_log, "snaps": {k: {kk: v[kk] for kk in ("act", "day", "offline", "local", "greetLocal", "name", "headline", "clipped", "minFont") if kk in v} for k, v in snaps.items()},
    }
    Path(args.out).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for r in C.rows:
        print(("PASS " if r["ok"] else "FAIL ") + r["name"] + " · " + r["detail"][:400], flush=True)
    print(("ALL OK " if all_ok else "SOME RED ") + f"{sum(1 for r in C.rows if r['ok'])}/{len(C.rows)} → {args.out}", flush=True)
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
