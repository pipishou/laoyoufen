# -*- coding: utf-8 -*-
"""批 MB82′ · 阿莫文字供给探针（Playwright 路由拦截，真界面）。

判据源：`.junshi/handoff/fork52-mb82.md` §3.2 / §4。
必须走 dev（`/src/**` 源码模块）：`needs_dev_server = True`。默认 `--url http://127.0.0.1:4251/`。

十二项：
  remote_greet_ok / remote_brief_ok   正常远程 JSON → 远程文本、data-ai-local="0"、offline="0"
  guard_digit                         含数字的 greet 回落本地模板、其余句保留远程、local=1、offline=1
  guard_bad_json                      坏 JSON → 回落、不白屏
  guard_timeout                       >800ms 超时 → 回落（cache 记 timeout）
  guard_http_500                      HTTP 500 → 回落
  cache_hit                           重载后同 key 命中缓存，第二次不发请求
  quota_slot_same_day                 同日晨报第二次（清缓存后）不再请求 → 本地；晚报仍可 1 次远程
  quota_next_day_reset                次日晨报重新放行（请求再发）
  offline_abort                       连接失败 → 本地模板非空
  rename_2to4_ok                      改名 2–4 字生效并写 localStorage、模板跟随
  rename_invalid_fallback             1 字 / 5 字 / 空 → 回落阿莫并删键
输出 `game/data/evidence/mb82-2026-12-21/ai-eval.json`。
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
EVID = GAME / "data" / "evidence" / "mb82-2026-12-21"
sys.path.insert(0, str(HERE))
import probe_watchdog  # noqa: E402

needs_dev_server = True  # 声明式标记（mb21 探针会读）：本探针用 page.route 注入，dev 才拿得到 /src/**
DEFAULT_URL = "http://127.0.0.1:4251/"

M_GREET = "晨光刚照到门槛，灶台上的汤先滚起来了。"
M_BRIEF = ["今天平常天，先把料备齐再开门。", "先选一张今天的牌，再开门迎客。", "客人会照常来，掌勺和看账都交给我。"]
M_WHY = "这一手稳，阿莫替你把着灶。"
E_HEAD = "今天收了个稳稳的摊。"
E_BODY = "账上比昨天多了一点，客人笑着走了。"
E_BEST = "老友粉卖得最稳。"
E_HOOK = "明天先把汤再吊浓一点。"
E_HOT = ["老友粉", "酸笋鸭脚粉", "牛腩粉"]
LOCAL_GREET_DEFAULT = "阿莫一早就守在灶边了，老板，今天也稳稳当当。"


def guard_dev(url: str) -> str | None:
    probe = url.rstrip("/") + "/src/flow/narrative.ts"
    try:
        with urlopen(probe, timeout=8) as r:
            ctype = (r.headers.get("Content-Type") or "").lower()
            r.read(120)
    except Exception as exc:  # noqa: BLE001
        return "%s（%s: %s）" % (probe, type(exc).__name__, exc)
    if "javascript" not in ctype:
        return "%s（Content-Type=%s，不是源码模块）" % (probe, ctype)
    return None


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


def tap_xy(pg, sel: str) -> None:
    loc = pg.locator(sel).first
    loc.wait_for(state="visible", timeout=8000)
    box = loc.bounding_box(timeout=5000)
    if not box:
        raise RuntimeError("no box " + sel)
    pg.touchscreen.tap(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    pg.wait_for_timeout(80)


def wait_act(pg, act: str, timeout: int = 8000) -> None:
    pg.wait_for_function(
        "(a)=>{const r=document.querySelector('[data-flow=\"daily\"]');return !!r&&r.dataset.act===a&&!!document.querySelector('[data-flow-act=\"'+a+'\"]')}",
        arg=act, timeout=timeout,
    )


def enter_daily(pg, base: str, speed: int = 800) -> None:
    pg.goto(url_with(base, mode="daily", runspeed=str(speed)), wait_until="load", timeout=30000)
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
    pg.wait_for_timeout(350)


SNAP_JS = r"""
() => {
  const root = document.querySelector('[data-flow="daily"]');
  const q = (s) => { const e = document.querySelector(s); return e ? (e.textContent || '').trim() : null; };
  const attr = (s, k) => { const e = document.querySelector(s); return e ? (e.dataset[k] ?? e.getAttribute('data-' + k) ?? null) : null; };
  let cache = null, calls = null;
  try { cache = JSON.parse(localStorage.getItem('laoyou.amo.cache') || 'null'); } catch (_) {}
  try { calls = JSON.parse(localStorage.getItem('laoyou.ai.calls') || 'null'); } catch (_) {}
  const entries = cache && Array.isArray(cache.entries) ? cache.entries : (Array.isArray(cache) ? cache : []);
  return {
    act: root ? root.dataset.act : null,
    day: root ? Number(root.dataset.day || 0) : 0,
    offline: attr('[data-flow="daily"]', 'aiOffline'),
    local: attr('[data-flow="daily"]', 'aiLocal'),
    greet: q('[data-ai-voice="morning-greet"] [data-flow-greet]') || q('[data-ai-voice="morning-greet"]'),
    greetLocal: attr('[data-ai-voice="morning-greet"]', 'aiLocal'),
    brief: [...document.querySelectorAll('[data-flow-brief]')].map(e => (e.textContent || '').trim()),
    briefLocal: [...document.querySelectorAll('[data-flow-brief]')].map(e => e.dataset.aiLocal),
    who: q('.daily-who'),
    rename: q('[data-flow-rename]'),
    name: localStorage.getItem('laoyou.ai.name'),
    calls,
    cache,
    headline: q('[data-flow-headline]'),
    body: q('[data-flow-body]'),
    headlineLocal: attr('[data-ai-voice="evening-headline"]', 'aiLocal'),
    cacheCount: entries.length,
    lastReason: entries.length ? (entries[0].reasons || []) : [],
    lastLocal: entries.length ? !!entries[0].local : null,
  };
}
"""


def snap(pg) -> dict:
    return pg.evaluate(SNAP_JS)


class Probe:
    def __init__(self) -> None:
        self.rows: list[dict] = []
        self.page_errors: list[str] = []

    def rec(self, name: str, kind: str, ok: bool, detail: str, *, remote=None, s=None, reqs=None, ms=None) -> bool:
        s = s or {}
        row = {
            "name": name, "kind": kind, "ok": bool(ok), "detail": detail,
            "remote_text": remote,
            "fallback_text": {"greet": s.get("greet"), "brief": s.get("brief")},
            "rendered": {"greet": s.get("greet"), "brief": s.get("brief"), "headline": s.get("headline")},
            "local": s.get("local"), "offline": s.get("offline"),
            "greetLocal": s.get("greetLocal"), "briefLocal": s.get("briefLocal"),
            "calls": s.get("calls"), "name": s.get("name"),
            "requests": reqs, "ms": ms,
        }
        self.rows.append(row)
        print(("PASS " if ok else "FAIL ") + name + " · " + detail, flush=True)
        return bool(ok)


def morning_text(card_ids, greet=M_GREET, brief=None):
    return {"greet": greet, "brief": list(brief if brief is not None else M_BRIEF), "cardWhy": {cid: M_WHY for cid in card_ids}}


def evening_text():
    return {"headline": E_HEAD, "body": E_BODY, "best": E_BEST, "hook": E_HOOK, "hotlist": list(E_HOT)}


def ok_body(text):
    return json.dumps({"ok": True, "local": False, "reasons": [], "text": text}, ensure_ascii=False)


def new_ctx(browser, handler=None):
    ctx = browser.new_context(
        viewport={"width": 360, "height": 800}, is_mobile=True, has_touch=True, device_scale_factor=1, locale="zh-CN",
    )
    if handler is not None:
        ctx.route("**/daily", handler)
    pg = ctx.new_page()
    return ctx, pg


def run(probe: Probe, browser, base: str) -> None:
    # ---------- 1/2 远程正常 ----------
    seen: list[dict] = []

    def h_remote(route):
        body = json.loads(route.request.post_data or "{}")
        seen.append(body)
        text = morning_text(body.get("cardIds") or []) if body.get("kind") == "morning" else evening_text()
        route.fulfill(status=200, content_type="application/json", body=ok_body(text))

    ctx, pg = new_ctx(browser, h_remote)
    t0 = time.time()
    try:
        enter_daily(pg, base)
        pg.wait_for_function(
            "(t)=>((document.querySelector('[data-ai-voice=\"morning-greet\"] [data-flow-greet]')||{}).textContent||'').trim()===t",
            arg=M_GREET, timeout=5000,
        )
        pg.wait_for_timeout(150)
        s = snap(pg)
        ms = round((time.time() - t0) * 1000)
        ok1 = s["greet"] == M_GREET and s["greetLocal"] == "0" and s["offline"] == "0" and s["local"] == "0"
        probe.rec("remote_greet_ok", "remote", ok1,
                  f"greetLocal={s['greetLocal']} offline={s['offline']} reqs={len(seen)}", remote=M_GREET, s=s, reqs=len(seen), ms=ms)
        ok2 = s["brief"] == M_BRIEF and all(x == "0" for x in s["briefLocal"]) and len(seen) == 1 and seen[0].get("name") == "阿莫"
        probe.rec("remote_brief_ok", "remote", ok2,
                  f"brief={s['briefLocal']} cardIds={seen[0].get('cardIds') if seen else None} payloadName={seen[0].get('name') if seen else None}",
                  remote={"brief": M_BRIEF}, s=s, reqs=len(seen), ms=None)
    finally:
        ctx.close()

    # ---------- 3 数字回落 ----------
    bad_greet = "今天卖得正好，43 碗卖光了。"
    seen3: list[dict] = []

    def h_digit(route):
        body = json.loads(route.request.post_data or "{}")
        seen3.append(body)
        route.fulfill(status=200, content_type="application/json", body=ok_body(morning_text(body.get("cardIds") or [], greet=bad_greet)))

    ctx, pg = new_ctx(browser, h_digit)
    t0 = time.time()
    try:
        enter_daily(pg, base)
        pg.wait_for_timeout(900)
        s = snap(pg)
        ms = round((time.time() - t0) * 1000)
        ok = (s["greet"] == LOCAL_GREET_DEFAULT and s["greetLocal"] == "1" and s["offline"] == "1"
              and s["brief"] == M_BRIEF and all(x == "0" for x in s["briefLocal"]))
        probe.rec("guard_digit", "guard", ok,
                  f"greet=「{s['greet']}」 greetLocal={s['greetLocal']} briefLocal={s['briefLocal']} offline={s['offline']}",
                  remote={"greet": bad_greet, "brief": M_BRIEF}, s=s, reqs=len(seen3), ms=ms)
    finally:
        ctx.close()

    # ---------- 4 坏 JSON ----------
    def h_badjson(route):
        route.fulfill(status=200, content_type="application/json", body="{not-json")

    ctx, pg = new_ctx(browser, h_badjson)
    t0 = time.time()
    try:
        enter_daily(pg, base)
        pg.wait_for_timeout(900)
        s = snap(pg)
        ms = round((time.time() - t0) * 1000)
        ok = (s["greet"] == LOCAL_GREET_DEFAULT and s["greetLocal"] == "1" and s["offline"] == "1"
              and (s.get("calls") or {}).get("morning") == 1)
        probe.rec("guard_bad_json", "guard", ok,
                  f"greetLocal={s['greetLocal']} offline={s['offline']} calls={s.get('calls')}",
                  remote="{not-json", s=s, ms=ms)
    finally:
        ctx.close()

    # ---------- 5 超时 ----------
    def h_timeout(route):
        time.sleep(1.6)
        route.fulfill(status=200, content_type="application/json", body=ok_body(morning_text([])))

    ctx, pg = new_ctx(browser, h_timeout)
    t0 = time.time()
    try:
        enter_daily(pg, base)
        pg.wait_for_timeout(2600)
        s = snap(pg)
        ms = round((time.time() - t0) * 1000)
        ok = (s["greet"] == LOCAL_GREET_DEFAULT and s["greetLocal"] == "1" and s["offline"] == "1"
              and (s.get("calls") or {}).get("morning") == 1)
        probe.rec("guard_timeout", "guard", ok,
                  f"ms={ms} greetLocal={s['greetLocal']} offline={s['offline']} (server delayed 1600ms, late response must NOT replace local)",
                  remote="(delayed 1600ms)", s=s, ms=ms)
    finally:
        try:
            pg.wait_for_timeout(300)
        except Exception:
            pass
        ctx.close()

    # ---------- 6 HTTP 500 ----------
    def h_500(route):
        route.fulfill(status=500, content_type="text/plain", body="boom")

    ctx, pg = new_ctx(browser, h_500)
    t0 = time.time()
    try:
        enter_daily(pg, base)
        pg.wait_for_timeout(900)
        s = snap(pg)
        ms = round((time.time() - t0) * 1000)
        ok = (s["greet"] == LOCAL_GREET_DEFAULT and s["greetLocal"] == "1" and s["offline"] == "1"
              and (s.get("calls") or {}).get("morning") == 1)
        probe.rec("guard_http_500", "guard", ok,
                  f"greetLocal={s['greetLocal']} offline={s['offline']} calls={s.get('calls')}",
                  remote="HTTP 500", s=s, ms=ms)
    finally:
        ctx.close()

    # ---------- 7 缓存命中 ----------
    seen7: list[dict] = []

    def h_cache(route):
        body = json.loads(route.request.post_data or "{}")
        seen7.append(body)
        route.fulfill(status=200, content_type="application/json", body=ok_body(morning_text(body.get("cardIds") or [])))

    ctx, pg = new_ctx(browser, h_cache)
    t0 = time.time()
    try:
        enter_daily(pg, base)
        pg.wait_for_function(
            "(t)=>((document.querySelector('[data-ai-voice=\"morning-greet\"] [data-flow-greet]')||{}).textContent||'').trim()===t",
            arg=M_GREET, timeout=5000,
        )
        n1 = len(seen7)
        pg.reload(wait_until="load", timeout=30000)
        pg.wait_for_selector('[data-flow="daily"]', timeout=15000)
        wait_act(pg, "morning")
        pg.wait_for_timeout(700)
        s = snap(pg)
        ms = round((time.time() - t0) * 1000)
        ok = s["greet"] == M_GREET and s["greetLocal"] == "0" and len(seen7) == n1 == 1 and s["cacheCount"] >= 1
        probe.rec("cache_hit", "cache", ok,
                  f"reqs after reload={len(seen7)} (first={n1}) cacheCount={s['cacheCount']} greetLocal={s['greetLocal']}",
                  remote=M_GREET, s=s, reqs=len(seen7), ms=ms)
    finally:
        ctx.close()

    # ---------- 8/9 同日上限 + 次日重置 ----------
    seen8: list[dict] = []

    def h_quota(route):
        body = json.loads(route.request.post_data or "{}")
        seen8.append(body)
        text = morning_text(body.get("cardIds") or []) if body.get("kind") == "morning" else evening_text()
        route.fulfill(status=200, content_type="application/json", body=ok_body(text))

    ctx, pg = new_ctx(browser, h_quota)
    t0 = time.time()
    try:
        enter_daily(pg, base)
        pg.wait_for_function(
            "(t)=>((document.querySelector('[data-ai-voice=\"morning-greet\"] [data-flow-greet]')||{}).textContent||'').trim()===t",
            arg=M_GREET, timeout=5000,
        )
        pg.evaluate("()=>localStorage.removeItem('laoyou.amo.cache')")
        pg.reload(wait_until="load", timeout=30000)
        pg.wait_for_selector('[data-flow="daily"]', timeout=15000)
        wait_act(pg, "morning")
        pg.wait_for_timeout(700)
        s8a = snap(pg)
        ok8a = s8a["greet"] == LOCAL_GREET_DEFAULT and s8a["greetLocal"] == "1" and len(seen8) == 1 and (s8a["calls"] or {}).get("morning") == 1
        # 晚报仍可远程 1 次
        tap_xy(pg, '[data-act="flow-to-cards"]')
        wait_act(pg, "cards")
        tap_xy(pg, "button[data-card-id]")
        wait_act(pg, "running")
        wait_act(pg, "evening", timeout=8000)
        pg.wait_for_function(
            "(t)=>((document.querySelector('[data-flow-headline]')||{}).textContent||'').trim()===t",
            arg=E_HEAD, timeout=5000,
        )
        pg.wait_for_timeout(200)
        s8b = snap(pg)
        ok8b = s8b["headline"] == E_HEAD and s8b["headlineLocal"] == "0" and len(seen8) == 2 and (s8b["calls"] or {}).get("evening") == 1
        ms = round((time.time() - t0) * 1000)
        probe.rec("quota_slot_same_day", "quota", ok8a and ok8b,
                  f"after reload greetLocal={s8a['greetLocal']} calls={s8a['calls']} reqs={len(seen8)} eveningRemote={ok8b}",
                  remote=M_GREET, s=s8a, reqs=len(seen8), ms=ms)
        # 次日重置
        tap_xy(pg, '[data-act="flow-next-day"]')
        wait_act(pg, "morning")
        pg.wait_for_function(
            "(t)=>((document.querySelector('[data-ai-voice=\"morning-greet\"] [data-flow-greet]')||{}).textContent||'').trim()===t",
            arg=M_GREET, timeout=5000,
        )
        pg.wait_for_timeout(200)
        s9 = snap(pg)
        ok9 = (s9["day"] == 2 and s9["greet"] == M_GREET and s9["greetLocal"] == "0"
               and len(seen8) == 3 and (s9["calls"] or {}).get("day") == 2 and (s9["calls"] or {}).get("morning") == 1)
        probe.rec("quota_next_day_reset", "quota", ok9,
                  f"day={s9['day']} reqs={len(seen8)} calls={s9['calls']}",
                  remote=M_GREET, s=s9, reqs=len(seen8), ms=None)
    finally:
        ctx.close()

    # ---------- 10 断网 abort ----------
    def h_abort(route):
        route.abort("failed")

    ctx, pg = new_ctx(browser, h_abort)
    t0 = time.time()
    try:
        enter_daily(pg, base)
        pg.wait_for_timeout(900)
        s = snap(pg)
        ms = round((time.time() - t0) * 1000)
        ok = (s["greet"] == LOCAL_GREET_DEFAULT and s["greetLocal"] == "1" and s["offline"] == "1"
              and (s.get("calls") or {}).get("morning") == 1)
        probe.rec("offline_abort", "offline", ok,
                  f"greetLocal={s['greetLocal']} offline={s['offline']} calls={s.get('calls')}",
                  remote=None, s=s, ms=ms)
    finally:
        ctx.close()

    # ---------- 11/12 改名 ----------
    ctx, pg = new_ctx(browser, h_abort)
    t0 = time.time()
    try:
        enter_daily(pg, base)
        tap_xy(pg, "[data-flow-rename]")
        pg.wait_for_selector("[data-flow-ai-name]", timeout=4000)
        pg.fill("[data-flow-ai-name]", "李姐")
        tap_xy(pg, "[data-flow-ai-name-save]")
        pg.wait_for_timeout(600)
        s = snap(pg)
        ms = round((time.time() - t0) * 1000)
        ok = (s["name"] == "李姐" and (s["who"] or "").find("李姐") >= 0
              and (s["rename"] or "").find("李姐") >= 0 and (s["greet"] or "").find("李姐") >= 0
              and (s["greet"] or "").find("阿莫") < 0)
        probe.rec("rename_2to4_ok", "rename", ok,
                  f"name={s['name']} who={s['who']} rename={s['rename']} greet=「{s['greet']}」",
                  remote=None, s=s, ms=ms)

        # 12 非 2–4 字：1 字、5 字、空 → 回落阿莫并删键
        out = {}
        tap_xy(pg, "[data-flow-rename]")
        pg.wait_for_selector("[data-flow-ai-name]", timeout=4000)
        pg.fill("[data-flow-ai-name]", "李")
        tap_xy(pg, "[data-flow-ai-name-save]")
        pg.wait_for_timeout(500)
        out["one"] = snap(pg)
        tap_xy(pg, "[data-flow-rename]")
        pg.wait_for_selector("[data-flow-ai-name]", timeout=4000)
        # maxlength=4 会截断人工输入；5 字通过脚本注入值验证回落
        pg.evaluate("()=>{const e=document.querySelector('[data-flow-ai-name]'); e.value='阿莫加砖头';}")
        tap_xy(pg, "[data-flow-ai-name-save]")
        pg.wait_for_timeout(500)
        out["five"] = snap(pg)
        tap_xy(pg, "[data-flow-rename]")
        pg.wait_for_selector("[data-flow-ai-name]", timeout=4000)
        pg.fill("[data-flow-ai-name]", "")
        tap_xy(pg, "[data-flow-ai-name-save]")
        pg.wait_for_timeout(500)
        out["empty"] = snap(pg)
        ok12 = all(
            (x["name"] is None) and (x["who"] or "").find("阿莫") >= 0 and (x["greet"] or "").find("阿莫") >= 0
            for x in (out["one"], out["five"], out["empty"])
        )
        probe.rec("rename_invalid_fallback", "rename", ok12,
                  f"one={out['one']['name']}/{out['one']['who']} five={out['five']['name']}/{out['five']['who']} empty={out['empty']['name']}/{out['empty']['who']}",
                  remote=None, s=out["empty"], ms=None)
    finally:
        ctx.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--out", default=str(EVID / "ai-eval.json"))
    args = ap.parse_args()
    probe_watchdog.arm("mb82")
    miss = guard_dev(args.url)
    if miss:
        print("needs_dev_server：这个探针要 dev（vite --port 4251 --strictPort），当前 %s" % miss, flush=True)
        return 2
    probe = Probe()
    EVID.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                run(probe, browser, args.url)
            finally:
                browser.close()
    except Exception as exc:  # noqa: BLE001
        traceback.print_exc()
        probe.rec("probe_crashed", "error", False, repr(exc))
    all_ok = bool(probe.rows) and all(r["ok"] for r in probe.rows) and not probe.page_errors
    payload = {"url": args.url, "ok": all_ok, "elapsed_ms": round((time.time() - t0) * 1000), "rows": probe.rows}
    Path(args.out).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(("ALL OK " if all_ok else "SOME RED ") + f"{sum(1 for r in probe.rows if r['ok'])}/{len(probe.rows)} → {args.out}", flush=True)
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
