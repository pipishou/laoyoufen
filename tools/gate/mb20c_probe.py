# -*- coding: utf-8 -*-
"""批 MB20′ 探针：新闻接上数值乘数（解 P892）+ 事件留下后续（解 P893）。

跑法（本批只用 4249，dev 服务器）：
    npx vite --port 4249 --strictPort
    python -X utf8 tools/gate/mb20c_probe.py --url http://localhost:4249/

两条**判别力**判据（任务书五·2）：
  * 乘数注 0（把 state.newsEffect 清掉）⇒ news_effect_applied 会红；
  * 队列注空（不排后续）⇒ followup_fires 会红。
两条都把「注入前 / 注入后」的读数打印出来，绿了也能看出差多少。
"""
import argparse
import json
import os
import re
import sys
import urllib.request

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GAME = os.path.join(ROOT, "game")
EVID = os.path.join(GAME, "data", "evidence", "mb20c-2026-12-09")
os.makedirs(EVID, exist_ok=True)

try:
    from probe_env import pw_url  # type: ignore
except Exception:  # 探针自己要能单跑
    def pw_url() -> str:  # type: ignore
        return "http://localhost:4249/"

URL = "http://localhost:4249/"
checks = {}
detail = {}
errors = []


def ok(name: str, cond: bool, note: str = "") -> None:
    checks[name] = bool(cond)
    detail[name] = note
    print(("PASS " if cond else "FAIL ") + name + (("  · " + note) if note else ""))


def read(rel: str) -> str:
    with open(os.path.join(GAME, rel), encoding="utf-8") as f:
        return f.read()


# ───────────────────────── 源码段 ─────────────────────────
def source_checks() -> None:
    news_data = read(os.path.join("src", "data", "news.ts"))
    news_sim = read(os.path.join("src", "sim", "news.ts"))
    cust = read(os.path.join("src", "sim", "customer.ts"))
    ev_sim = read(os.path.join("src", "sim", "events.ts"))
    ev_base = read(os.path.join("src", "data", "events.ts"))
    ev_more = read(os.path.join("src", "data", "events-more.ts"))
    save = read(os.path.join("src", "sim", "save.ts"))
    coll = read(os.path.join("src", "ui", "panels", "collection.ts"))
    shop_a = read(os.path.join("src", "ui", "panels", "shop-sections-a.ts"))
    panels = read(os.path.join("src", "ui", "panels.ts"))

    # P892 · 三类乘数都在数据里
    tags = [t for t in ("行情", "政策", "同行") if ('tag: "%s"' % t) in news_data]
    ok("news_tags_three", len(tags) == 3, ("tag 覆盖 " + "/".join(tags)) if tags else "一个都没找到")

    # P892 · 幅度在 6%–12%
    pcts = [float(x) for x in re.findall(r"pct:\s*(-?0\.\d+)", news_data)]
    in_range = len(pcts) >= 12 and all(0.06 <= abs(p) <= 0.12 for p in pcts)
    ok("news_pct_range", in_range, "带乘数的报 %d 条，幅度 %s" % (len(pcts), sorted(set(abs(p) for p in pcts))))

    # P892 · 接在已有入口上（客流 / 料钱），没有新开一层全局乘数
    wired = ("newsDemandMult(state)" in cust) and ("newsCostFactor(state)" in cust)
    ok("news_wired_existing_entries", wired, "customer.ts 里接了 newsDemandMult / newsCostFactor")

    # P892 · 句子由数据拼，界面不许写死百分比
    built = ("newsEffectWords" in news_sim) and ("因为报上写了" in news_sim)
    hard = ("客流 +8%" in coll) or ("客流 +8%" in shop_a) or ("今天料钱 +8%" in coll)
    ok("news_sentence_from_data", built and not hard, "newsEffectWords 在 sim；界面里没有写死的 +8%")

    # P892 · 新状态字段进了渲染缓存键（踩过 13 次那个坑）
    key_hits = panels.count("s.newsEffect")
    ok("news_in_render_keys", key_hits >= 2, "panels.ts 里 s.newsEffect 出现 %d 次（需要 >=2：shop + collection）" % key_hits)

    # P893 · 字段与数据
    field = "followUp?: { id: string; days: number; note?: string }" in ev_base
    ok("followup_field", field, "GameEventDef 上有 followUp?: {id, days, note?}")

    fu_ids = re.findall(r"followUp:\s*\{\s*id:\s*\"([a-z_]+)\"", ev_base + ev_more)
    ok("followup_count", len(set(fu_ids)) >= 10, "%d 条事件带 followUp：%s" % (len(set(fu_ids)), ", ".join(sorted(set(fu_ids))[:12])))

    only = ("followUpOnly" in ev_base) and ("if (def.followUpOnly) return false" in ev_sim)
    ok("followup_only_not_in_pool", only, "后续事件不进随机池（池子 filter 里挡掉）")

    # P893 · 队列在 ev.pending 早退之前处理
    q_at = ev_sim.find("fireQueuedEvent(state, today)")
    pend_at = ev_sim.find("if (ev.pending) return;")
    ok("followup_before_pending_guard", 0 < q_at < pend_at, "队列在早退之前（%d < %d）" % (q_at, pend_at))

    ok("queue_limit_12", "EVENT_QUEUE_LIMIT = 12" in ev_sim, "队列上限 12")

    # P893 · 存档兼容（不开新版本号，只做形状兜底）
    shape = ("eventQueueOf" in save) and ("activeNewsEffectOf" in save)
    ok("save_shape_fallback", shape, "save.ts 里两条形状兜底都在（旧档缺字段不炸）")

    # E 段：本批不许动的那四个数
    bal = read(os.path.join("src", "data", "balance.ts"))
    e_ok = ("queueMax: 12" in bal) and ("patienceScale: 1.5" in bal)
    mk = read(os.path.join("src", "sim", "market.ts"))
    e_ok = e_ok and ("0.34" in mk) and ("0.35" in mk)
    ok("econ_constants_untouched", e_ok, "queueMax 12 / patienceScale 1.5 / MARKET_CHANCE 0.34 / MARKET_CAP 0.35")


# ───────────────────────── 真界面段 ─────────────────────────
def boot(pg) -> None:
    pg.goto(URL, wait_until="load")
    pg.wait_for_timeout(900)
    pg.click('.sitecard[data-site="alley"]')
    pg.wait_for_timeout(220)
    pg.click("[data-chips] .chip")
    pg.wait_for_timeout(160)
    pg.click("[data-open]")
    pg.wait_for_timeout(700)
    if pg.query_selector(".gbtn.ghost"):
        pg.click(".gbtn.ghost")
        pg.wait_for_timeout(700)


def runtime_checks(pg) -> None:
    # 1) 乘数：注入前 / 注入后两读数
    r = pg.evaluate(
        """async () => {
          const api = window.__laoyou, s = api.state;
          const M = await import('/src/sim/customer.ts');
          const N = await import('/src/sim/news.ts');
          s.newsEffect = null;
          const base = M.demandPerDay(s);
          const p0 = M.spawnChanceAt(s, 0);
          const today = s.month * 30 + (s.day - 1);
          s.newsEffect = { day: today, newsId: 'n_probe', topic: '天转凉', tag: '行情', line: 'demand', pct: 0.08 };
          const words = N.newsEffectWords(s);
          const mult = N.newsDemandMult(s);
          api.refresh();
          const after = M.demandPerDay(s);
          const p1 = M.spawnChanceAt(s, 0);
          return { base, after, p0, p1, words, mult };
        }"""
    )
    d0, d1 = r["base"], r["after"]
    p0, p1 = r["p0"], r["p1"]
    ratio = (p1 / p0) if p0 else 0.0
    print("  [注入前] demandPerDay=%.2f spawnChance0=%.6f" % (d0, p0))
    print("  [注入后] demandPerDay=%.2f spawnChance0=%.6f（x%.4f）" % (d1, p1, ratio))
    ok("news_effect_applied", ratio >= 1.06 and d1 > d0,
       "日需求 %.1f -> %.1f，到店率 x%.3f；句子＝%s" % (d0, d1, ratio, r["words"]))
    ok("news_words_from_data", ("天转凉" in r["words"]) and ("8%" in r["words"]),
       "句子带报纸标题与幅度：%s" % r["words"])

    # 2) 面板上那句：打开收藏页读真文本
    pg.click('[data-tab="collection"]')
    pg.wait_for_timeout(500)
    pane = pg.evaluate(
        """() => {
          const el = document.querySelector('.pane[data-pane="collection"]');
          return el ? el.textContent : '';
        }"""
    )
    ok("news_sentence_on_panel", bool(r["words"]) and (r["words"] in (pane or "")), "收藏页里能读到这句（%d 字）" % len(pane or ""))

    # 3) 过期：过一天就归零、句子消失
    e = pg.evaluate(
        """async () => {
          const api = window.__laoyou, s = api.state;
          const M = await import('/src/sim/customer.ts');
          const N = await import('/src/sim/news.ts');
          s.day = s.day + 1;
          api.refresh();
          const demand = M.demandPerDay(s);
          const savedEffect = s.newsEffect;
          s.newsEffect = null;
          const ctrl = M.demandPerDay(s);
          s.newsEffect = savedEffect;
          return { mult: N.newsDemandMult(s), words: N.newsEffectWords(s), demand, ctrl };
        }"""
    )
    ok("news_effect_expires", abs(e["mult"] - 1.0) < 1e-9 and e["words"] == "" and abs(e["demand"] - e["ctrl"]) < 1e-9,
       "次日乘数 %.3f，句子「%s」，日需求 %.2f ＝ 同日无乘数对照 %.2f" % (e["mult"], e["words"], e["demand"], e["ctrl"]))

    # 4) 队列：到日子先弹（判别力：注入前队列为空 ⇒ 这条会红）
    before = pg.evaluate("() => ({ queue: (window.__laoyou.state.events.queue || []).length, pending: window.__laoyou.state.events.pending ? window.__laoyou.state.events.pending.id : null })")
    print("  [注入前] queue=%d pending=%s" % (before["queue"], before["pending"]))
    f = pg.evaluate(
        """async () => {
          const api = window.__laoyou, s = api.state;
          const E = await import('/src/sim/events.ts');
          s.day = Math.max(2, s.day);
          const today = s.month * 30 + (s.day - 1);
          s.events.pending = null;
          s.events.queue = [{ day: today, id: 'fu_water_back', note: '两天后还水' }];
          s.flow.minuteOfDay = 0;
          E.tickEvents(s);
          api.refresh();
          return { pending: s.events.pending ? s.events.pending.id : null, queue: s.events.queue.length, minute: s.flow.minuteOfDay };
        }"""
    )
    print("  [注入后] pending=%s queue=%d" % (f["pending"], f["queue"]))
    ok("followup_fires", f["pending"] == "fu_water_back", "排到今天的那条先弹：pending=%s" % f["pending"])

    # 5) 弹窗真的开着，且时钟停着（红线）
    pg.wait_for_timeout(200)
    shown = pg.evaluate(
        """() => {
          const w = document.querySelector('.modal.eventmodal');
          if (!w) return null;
          const t = w.querySelector('[data-evt-title]');
          return { hidden: w.hidden, title: t ? t.textContent : '' };
        }"""
    )
    m0 = pg.evaluate("() => window.__laoyou.state.flow.minuteOfDay")
    pg.wait_for_timeout(1300)
    m1 = pg.evaluate("() => window.__laoyou.state.flow.minuteOfDay")
    title = (shown or {}).get("title", "?")
    ok("event_popup_pauses_clock", bool(shown) and (not shown["hidden"]) and m0 == m1,
       "弹窗开着（标题「%s」），1.3 秒里分钟数 %s -> %s" % (title, m0, m1))

    # 6) 关闭 = 出队（不复活）
    pg.click("[data-evt-close]")
    pg.wait_for_timeout(300)
    d = pg.evaluate("() => { const s = window.__laoyou.state; return { pending: s.events.pending ? s.events.pending.id : null, queue: (s.events.queue || []).map((q) => q.id) }; }")
    ok("followup_dismiss_clears", d["pending"] is None and "fu_water_back" not in d["queue"],
       "关闭后 pending=%s，队列里还有 %s" % (d["pending"], d["queue"]))

    # 7) 队里没有旧条目以后，不再一直弹同一件
    g = pg.evaluate(
        """async () => {
          const api = window.__laoyou, s = api.state;
          const E = await import('/src/sim/events.ts');
          s.events.pending = null;
          s.flow.minuteOfDay = 0;
          E.tickEvents(s);
          api.refresh();
          return { pending: s.events.pending ? s.events.pending.id : null };
        }"""
    )
    ok("followup_queue_drained", g["pending"] != "fu_water_back", "队里没有旧条目后不再弹它（pending=%s）" % g["pending"])


def needs_dev_server(url: str):
    # 本机是 Python 3.9：str | None 这种写法会在 def 时炸，返回 None 表示「是 dev」。
    """这个探针要的是 dev server 还是 preview（批 MB21′，解 P898）。

    本文件 `import` 的是 `"/src/sim/customer.ts"` 这种**源码路径**：vite dev 会把它
    编译成模块，`vite preview` 只发 `dist/`，那边根本没有 `/src` —— 以前 preview 下
    是「空跑」（页面起来了、模块 404、判据全绿或全红都说不清）。

    现在开跑前先探一下：`/src/sim/customer.ts` 取不到就直说「这个探针要 dev」并退出。
    """
    probe = url.rstrip("/") + "/src/sim/customer.ts"
    try:
        with urllib.request.urlopen(probe, timeout=8) as r:
            ctype = (r.headers.get("Content-Type") or "").lower()
            body = r.read(200).decode("utf-8", "replace")
    except Exception as err:  # noqa: BLE001 —— 连不上/404 都算「没有 /src」
        # 批 MB21′：把「为什么取不到」也带出去 —— 以前只说「取不到」，机器上明明起着
        # dev 也查不出来（实测：Playwright 起来之后 urllib 那一路会被它改过的代理/超时影响）。
        return "%s（%s: %s）" % (probe, type(err).__name__, err)
    # 认 Content-Type，不认正文：dev 把 TS 编译成 JS，发的是 text/javascript；
    # preview 里 `/src/**` 要么 404，要么被 SPA 回落成 index.html（text/html）。
    # 第一版查正文里有没有 "export"/"function" —— index.html 里也有 module 字样，误判过一次。
    if "javascript" not in ctype:
        return probe
    # 批 MB21′（P898 收尾）：只认 Content-Type。原来还要求前 200 字里有 "export"，
    # 而 `customer.ts` 开头是 `import { … }`（前 200 字里没有 export）⇒ 真 dev 也被判成 preview。
    return None

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="")
    args = ap.parse_args()
    global URL
    URL = args.url or pw_url()
    print("URL =", URL)

    # 批 MB21′（解 P898）：本文件 import 的是源码路径 `/src/...`，只有 vite dev 会编译；
    # preview 下是「空跑」—— 页面起来了、模块 404，判据绿红都说不清。开跑先探一次。
    miss = needs_dev_server(URL)
    if miss is not None:
        print(f"[mb20c] 这个探针要 dev server（vite），preview 没有 /src：取不到 {miss}")
        print("[mb20c] 起一个：npx vite --port 4250 --strictPort（在 game/ 下），再指 --url http://localhost:4250/")
        return 2
    source_checks()

    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page(viewport={"width": 1440, "height": 900})
        pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errors.append(str(e)))
        boot(pg)
        runtime_checks(pg)
        pg.screenshot(path=os.path.join(EVID, "mb20c.png"))
        b.close()

    real = [e for e in errors if "laoyou-api" not in e and "Failed to load resource" not in e]
    ok("no_pageerror", len(real) == 0, "控制台错误 %d 条%s" % (len(real), ("：" + real[0][:120]) if real else ""))

    bad = [k for k, v in checks.items() if not v]
    print("\n%d 条判据，%d 条 true，%d 条 false" % (len(checks), len(checks) - len(bad), len(bad)))
    with open(os.path.join(EVID, "probe.json"), "w", encoding="utf-8") as f:
        json.dump({"url": URL, "checks": checks, "detail": detail, "errors": real}, f, ensure_ascii=False, indent=2)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
