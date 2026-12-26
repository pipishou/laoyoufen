# -*- coding: utf-8 -*-
"""批 MB93′ · 阿莫记得你 —— 真浏览器探针（Playwright，preview 4261）。

用法（先 build，再起 `npx vite preview --port 4261 --strictPort`，只听 localhost）：
  python -X utf8 tools/gate/mb93_probe.py --url "http://localhost:4261/?mode=daily&daily=box&runspeed=800&seed=164&arm=C"
  python -X utf8 tools/gate/mb93_probe.py --mutate no-extract    # 应红（extractFacts 恒返回空）
  python -X utf8 tools/gate/mb93_probe.py --mutate no-clear      # 应红（clearMemoryStorage 假成功不删键）
消融＝临时改源码 → npm run -s build → 重跑同一套检查（期望有红）→ 无论成败还原源码再 build。
证据落 game/data/evidence/mb93-2026-12-25/；raw 读数落 runs/mb93/probe-last.json。
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
sys.path.insert(0, str(HERE))
import probe_watchdog  # noqa: E402

SLUG = "mb93-2026-12-25"
EVID = GAME / "data" / "evidence" / SLUG
RUNS = ROOT / "runs" / "mb93"
MEM_KEY = "laoyou.amo.memory.v1"
DEFAULT_URL = "http://localhost:4261/?mode=daily&daily=box&runspeed=800&seed=164&arm=C"
AMO_SRC = GAME / "src" / "memory" / "amoMemory.ts"

RESULTS: list[dict] = []
PAGE_ERRORS: list[str] = []
API_REQS: list[str] = []
TMPDIR = ""


def ok(cid: str, cond: bool, detail: str = "", extra: dict | None = None) -> bool:
    RESULTS.append({"id": cid, "ok": bool(cond), "detail": str(detail)[:400], **(extra or {})})
    print(("PASS " if cond else "FAIL ") + cid + " · " + str(detail)[:220])
    return bool(cond)


def shot(pg, name: str) -> str:
    p = EVID / name
    try:
        pg.screenshot(path=str(p))
    except Exception as ex:  # noqa: BLE001
        print("shot fail", name, ex)
    return str(p.relative_to(ROOT)) if p.exists() else ""


def page_ctx(browser, url: str, w: int = 390, h: int = 844, route_abort: bool = False, init_js: str = ""):
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=True, has_touch=True, device_scale_factor=1, locale="zh-CN")
    if init_js:
        ctx.add_init_script(init_js)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: PAGE_ERRORS.append(f"{url}: {e}"))
    if route_abort:
        pg.route("**/laoyou-api/**", lambda route: route.abort())
    pg.on("request", lambda r: API_REQS.append(r.url) if "/laoyou-api/" in r.url else None)
    return ctx, pg


def tap(pg, sel: str) -> bool:
    loc = pg.locator(sel).first
    try:
        loc.wait_for(state="visible", timeout=5000)
        loc.tap(timeout=3000)
        return True
    except Exception:  # noqa: BLE001
        try:
            pg.evaluate("(s)=>{const e=document.querySelector(s); if(e) e.click();}", sel)
            return True
        except Exception:  # noqa: BLE001
            return False


def wait_act(pg, act: str, timeout: int = 15000) -> None:
    pg.wait_for_function(
        "(a)=>{const d=document.querySelector('[data-flow=\"daily\"]'); return !!d && d.dataset.act===a;}",
        arg=act, timeout=timeout,
    )


def enter(pg, url: str) -> dict:
    pg.goto(url, wait_until="load", timeout=30000)
    pg.wait_for_function(
        "()=>!!document.querySelector('.sitecard')||!!document.querySelector('[data-flow=\"daily\"]')||!!document.querySelector('#hud')",
        timeout=20000,
    )
    pg.wait_for_timeout(500)
    site = pg.locator(".sitecard").count()
    if site > 0:
        tap(pg, '[data-site="alley"]')
        pg.wait_for_timeout(250)
        if pg.locator("[data-chips] .chip").count() > 0:
            tap(pg, "[data-chips] .chip")
            pg.wait_for_timeout(250)
        pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=10000)
        tap(pg, "[data-open]")
    pg.wait_for_function("()=>!!document.querySelector('[data-flow=\"daily\"]')", timeout=15000)
    wait_act(pg, "morning")
    pg.wait_for_timeout(400)
    return {"site": site}


SNAP_JS = r"""() => {
  const root = document.querySelector('[data-flow="daily"]');
  const r = document.querySelector('[data-amo-remember]');
  const memo = localStorage.getItem('laoyou.amo.memory.v1');
  let doc = null; try { doc = memo ? JSON.parse(memo) : null; } catch {}
  let calls = null; try { calls = JSON.parse(localStorage.getItem('laoyou.ai.calls') || 'null'); } catch {}
  return {
    act: root ? root.dataset.act : '', day: root ? Number(root.dataset.day || 0) : 0,
    memoCount: document.querySelectorAll('[data-amo-remember]').length,
    memoText: r ? r.innerText.trim() : '', memoFact: r ? (r.dataset.amoFact || '') : '', memoTpl: r ? (r.dataset.amoTemplate || '') : '',
    memoMention: r ? (r.dataset.amoMention || '') : '',
    morningHasMemo: !!document.querySelector('.daily-morning [data-amo-remember]'),
    hasOpen: !!document.querySelector('[data-amo-open]'),
    body: (document.querySelector('[data-flow-body]') || {}).innerText || '',
    aiOffline: root ? root.getAttribute('data-ai-offline') : null,
    doc, calls, memoRaw: memo,
  };
}"""


def snap(pg) -> dict:
    return pg.evaluate(SNAP_JS)


def play_one_day(pg) -> dict:
    """早上点「看今天的牌」→ tap 第一张牌（open_regular）→ 等晚报；返回晚报快照。"""
    wait_act(pg, "morning")
    tap(pg, '[data-act="flow-to-cards"]')
    wait_act(pg, "cards")
    if pg.locator('[data-card-id="open_regular"]').count() > 0:
        tap(pg, '[data-card-id="open_regular"]')
    else:
        tap(pg, '[data-act="flow-pick-card"]')
    pg.wait_for_timeout(200)
    pg.wait_for_selector('[data-flow-cta="next-day"]', timeout=15000)
    pg.wait_for_timeout(250)
    return snap(pg)


def facts_of(s: dict) -> dict:
    doc = s.get("doc") or {}
    return {f["id"]: f for f in doc.get("facts", [])}


def check_main(browser, url: str) -> None:
    ctx, pg = page_ctx(browser, url)
    try:
        enter(pg, url)
        s1 = snap(pg)
        ok("a_boot_morning_fresh", s1["act"] == "morning" and s1["day"] == 1 and s1["hasOpen"] and s1["memoCount"] == 0,
           f"act={s1['act']} day={s1['day']} openLink={s1['hasOpen']} day1memo={s1['memoCount']}")
        ok("j_01_entry_link_is_link_role",
           pg.evaluate("()=>{const e=document.querySelector('[data-amo-open]'); return !!e && e.getAttribute('role')==='link' && e.tabIndex===0}"),
           "阿莫记得的小事 is role=link tabindex=0 (not a primary step)")

        days: dict[int, dict] = {}
        for d in range(1, 9):
            morning = snap(pg)
            ok(f"x_morning_no_memo_d{d}", morning["memoCount"] == 0 and not morning["morningHasMemo"],
               f"morning day{d} memo nodes={morning['memoCount']}")
            ev = play_one_day(pg)
            days[d] = ev
            if d in (3, 4, 5, 7, 8):
                shot(pg, f"evening-day{d}-remember.png")
            if d < 8:
                tap(pg, '[data-flow-cta="next-day"]')
                pg.wait_for_function("()=>document.querySelector('[data-flow=\"daily\"]')?.dataset.act==='morning'", timeout=8000)
                pg.wait_for_timeout(200)

        d1, d2, d3, d4, d5, d6, d7, d8 = (days[i] for i in range(1, 9))
        ok("b_silent_first_two_days",
           d1["memoCount"] == 0 and d2["memoCount"] == 0 and not d1["memoText"] and not d2["memoText"],
           f"day1 memo={d1['memoText']!r} day2 memo={d2['memoText']!r}")
        f3 = facts_of(d3)
        ok("c_qualify_exact_day3_open_streak",
           d3["memoCount"] == 1 and d3["memoFact"] == "open-streak" and d3["memoTpl"] == "open-streak-a"
           and "3 天" in d3["memoText"] and "开门营业" in d3["memoText"]
           and f3.get("open-streak", {}).get("evidenceCount") == 3
           and f3.get("open-streak", {}).get("firstDay") == 1 and f3.get("open-streak", {}).get("lastDay") == 3
           and f3.get("open-streak", {}).get("lastMentionedDay") == 3
           and [h["day"] for h in (d3["doc"] or {}).get("history", [])] == [1, 2, 3]
           and all(h.get("operated") is True for h in d3["doc"]["history"]),
           f"day3 memo={d3['memoText'][:60]!r} fact={d3['memoFact']} facts={list(f3)}")
        ok("c2_all_three_facts_qualified_from_real_history",
           f3.get("play-habit:steady", {}).get("evidenceCount") == 3
           and f3.get("signature-dish:老友粉", {}).get("params") == {"dish": "老友粉", "streak": 3}
           and all(h.get("cardKind") == "steady" and h.get("topDish") == "老友粉" for h in d3["doc"]["history"]),
           f"ids={sorted(f3)}")
        f4 = facts_of(d4)
        ok("d_params_follow_real_history_day4_day5",
           d4["memoFact"] == "signature-dish:老友粉" and "4 天" in d4["memoText"] and "老友粉" in d4["memoText"]
           and f4.get("signature-dish:老友粉", {}).get("params") == {"dish": "老友粉", "streak": 4}
           and d5["memoFact"] == "play-habit:steady" and "5 回" in d5["memoText"] and "稳牌" in d5["memoText"]
           and facts_of(d5).get("play-habit:steady", {}).get("params", {}).get("count") == 5,
           f"d4={d4['memoText'][:48]!r} d5={d5['memoText'][:48]!r}")
        ok("e_at_most_one_per_day_and_quiet_day6",
           all(days[i]["memoCount"] <= 1 for i in range(1, 9)) and d6["memoCount"] == 0 and not d6["memoText"]
           and len(facts_of(d6)) >= 2,
           f"counts={[days[i]['memoCount'] for i in range(1, 9)]} d6facts={sorted(facts_of(d6))}")
        ok("f_cooldown_4_and_return_day7",
           "open-streak" not in (d4["memoFact"], d5["memoFact"], d6["memoFact"])
           and d7["memoFact"] == "open-streak" and "7 天" in d7["memoText"]
           and facts_of(d7).get("open-streak", {}).get("lastMentionedDay") == 7
           and facts_of(d8).get("open-streak", {}).get("lastMentionedDay") == 7,
           f"d7={d7['memoText'][:50]!r} mentionDays d3=3 d7=7")
        ok("g_two_facts_rotate_kinds",
           [days[i]["memoFact"].split(":")[0] for i in (3, 4, 5)] == ["open-streak", "signature-dish", "play-habit"]
           and days[8]["memoFact"] == "signature-dish:老友粉" and "8 天" in days[8]["memoText"],
           f"seq={[days[i]['memoFact'] for i in range(3, 9)]}")
        calls_ok = True
        cdetail = []
        for i in range(1, 9):
            c = days[i].get("calls") or {}
            good = isinstance(c, dict) and c.get("day") == i and c.get("morning", 0) <= 1 and c.get("evening", 0) <= 1 and (c.get("morning", 0) + c.get("evening", 0)) <= 2
            calls_ok = calls_ok and good
            cdetail.append(f"d{i}:{c.get('morning', '?')}+{c.get('evening', '?')}")
        ok("h_ai_calls_budget_not_increased", calls_ok, "ai替身计数 " + " ".join(cdetail))
        ok("h2_narrative_api_requests_le_2_per_day", len(API_REQS) <= 16, f"/laoyou-api/ requests={len(API_REQS)} over 8 days (≤16)")
        ok("h3_no_render_bypass_memory_in_body",
           all(("阿莫记得" not in days[i]["body"]) for i in range(1, 9)),
           "memory text 不进远程 AI 文案（data-flow-body 从未出现记忆句）")

        # ── 面板：打开 / 焦点 / Esc / 返回焦点 ──
        pg.wait_for_selector('[data-flow-cta="next-day"]', timeout=5000)
        tap(pg, '[data-flow-cta="next-day"]')
        wait_act(pg, "morning")
        pg.wait_for_timeout(200)
        tap(pg, "[data-amo-open]")
        pg.wait_for_timeout(250)
        p0 = pg.evaluate(r"""()=>{const b=document.querySelector('[data-amo-panel]'); if(!b) return null;
          const p=b.querySelector('.amo-memo'); const r=p.getBoundingClientRect();
          const items=[...b.querySelectorAll('[data-amo-item]')];
          const btns=[...b.querySelectorAll('button')].filter(x=>x.getClientRects().length);
          return {title:(b.querySelector('.amo-memo-title')||{}).innerText||'', note:(b.querySelector('.amo-memo-note')||{}).innerText||'',
            items:items.length, labels:items.map(x=>(x.querySelector('[data-amo-text]')||{}).innerText||''),
            btnMinH:Math.min(...btns.map(x=>x.getBoundingClientRect().height)), btnMinW:Math.min(...btns.map(x=>x.getBoundingClientRect().width)),
            rect:{l:r.left,t:r.top,r:r.right,b:r.bottom}, iw:innerWidth, ih:innerHeight,
            activeInside: !!document.activeElement && b.contains(document.activeElement),
            activeDesc: document.activeElement ? document.activeElement.tagName+'.'+document.activeElement.className : '',
            docSW: document.documentElement.scrollWidth, docCW: document.documentElement.clientWidth};}""")
        docNow = snap(pg)["doc"] or {}
        ok("j_panel_open_list_focus",
           bool(p0) and p0["title"] == "阿莫记得的小事" and "只记在这台设备" in p0["note"]
           and p0["items"] == len(docNow.get("facts", [])) and p0["items"] > 0
           and all(not any(ch.isdigit() for ch in s) for s in p0["labels"])
           and all((":" not in s) and s.strip() for s in p0["labels"])
           and p0["btnMinH"] >= 44 and p0["btnMinW"] >= 44
           and p0["activeInside"] and p0["rect"]["l"] >= -1 and p0["rect"]["r"] <= p0["iw"] + 1
           and p0["docSW"] <= p0["docCW"] + 1,
           f"items={p0 and p0['items']} active={p0 and p0['activeDesc']} btnMin={p0 and round(p0['btnMinH'],1)} labels={p0 and p0['labels'][:2]}")
        shot(pg, "panel-mobile-390.png")
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(200)
        esc = pg.evaluate(r"""()=>({panel:!!document.querySelector('[data-amo-panel]'),
          active: document.activeElement ? (document.activeElement.getAttribute('data-amo-open')!==null) : false})""")
        ok("j2_esc_closes_and_focus_returns", (not esc["panel"]) and esc["active"], f"{esc}")

        # ── 单条忘掉 → storage 立即变；刷新不复活 ──
        tap(pg, "[data-amo-open]")
        pg.wait_for_timeout(200)
        before_ids = sorted(facts_of(snap(pg)))
        first_id = pg.evaluate("()=>document.querySelector('[data-amo-forget]')?.dataset.amoForget||''")
        tap(pg, "[data-amo-forget]")
        pg.wait_for_timeout(250)
        after_snap = snap(pg)
        after_ids = sorted(facts_of(after_snap))
        dom_items = pg.evaluate("()=>document.querySelectorAll('[data-amo-item]').length")
        ok("k_forget_single_updates_dom_and_storage",
           first_id != "" and first_id not in after_ids and len(after_ids) == len(before_ids) - 1 and dom_items == len(after_ids)
           and (after_snap["doc"] or {}).get("forgotten", []) and first_id in after_snap["doc"]["forgotten"],
           f"forgot={first_id} before={len(before_ids)} after={after_ids} dom={dom_items}")
        tap(pg, "[data-amo-close]")
        pg.wait_for_timeout(150)
        pg.reload(wait_until="load")
        pg.wait_for_selector('[data-flow="daily"]', timeout=15000)
        wait_act(pg, "morning")
        pg.wait_for_timeout(300)
        tap(pg, "[data-amo-open]")
        pg.wait_for_timeout(250)
        after_reload = snap(pg)
        r_items = pg.evaluate("()=>document.querySelectorAll('[data-amo-item]').length")
        ok("k2_forget_survives_reload_not_rederived",
           first_id not in facts_of(after_reload) and r_items == len(facts_of(after_reload)),
           f"forgot={first_id} reload ids={sorted(facts_of(after_reload))} items={r_items}")

        # ── 清除失败（Storage.removeItem 抛错）→ 保留原样 + 重试提示 ──
        keep_ids = sorted(facts_of(after_reload))
        k_items = pg.evaluate("()=>document.querySelectorAll('[data-amo-item]').length")
        pg.evaluate("()=>{const o=Storage.prototype.removeItem; window.__mb93_origRemove=o; Storage.prototype.removeItem=function(k){ if(k==='laoyou.amo.memory.v1') throw new Error('mb93 quota denied'); return o.call(this,k); };}")
        tap(pg, "[data-amo-clear-all]")
        pg.wait_for_timeout(150)
        confirm_shown = pg.evaluate("()=>!!document.querySelector('[data-amo-clear-confirm]')")
        items_after_ask = pg.evaluate("()=>document.querySelectorAll('[data-amo-item]').length")
        tap(pg, "[data-amo-clear-confirm]")
        pg.wait_for_timeout(250)
        fail_state = pg.evaluate(r"""()=>({items:document.querySelectorAll('[data-amo-item]').length,
          msg: (document.querySelector('[data-amo-msg]')||{}).innerText||'',
          msgHidden: (document.querySelector('[data-amo-msg]')||{}).hidden===true,
          empty: !!document.querySelector('[data-amo-empty]'),
          confirm: !!document.querySelector('[data-amo-clear-confirm]')})""")
        still_raw = pg.evaluate("()=>{ const o=window.__mb93_origRemove; return localStorage.getItem('laoyou.amo.memory.v1'); }")
        shot(pg, "panel-clear-failed-retry.png")
        ok("m_clear_failure_keeps_facts_and_prompts_retry",
           confirm_shown and items_after_ask == k_items
           and fail_state["items"] == k_items and not fail_state["empty"]
           and (not fail_state["msgHidden"]) and "没清掉" in fail_state["msg"]
           and still_raw is not None and sorted(facts_of(snap(pg))) == keep_ids,
           f"confirm={confirm_shown} items={fail_state['items']}/{k_items} msg={fail_state['msg'][:30]!r}")

        # ── 取消二次确认：不变；恢复 removeItem 后真清 ──
        tap(pg, "[data-amo-cancel]")
        pg.wait_for_timeout(150)
        cancel_state = pg.evaluate("()=>({confirm:!!document.querySelector('[data-amo-clear-confirm]'), items:document.querySelectorAll('[data-amo-item]').length, clearBtn:!!document.querySelector('[data-amo-clear-all]')})")
        ok("l0_cancel_confirm_keeps_everything", (not cancel_state["confirm"]) and cancel_state["clearBtn"] and cancel_state["items"] == k_items, f"{cancel_state}")
        pg.evaluate("()=>{ if(window.__mb93_origRemove) Storage.prototype.removeItem=window.__mb93_origRemove; }")
        tap(pg, "[data-amo-clear-all]")
        pg.wait_for_timeout(150)
        tap(pg, "[data-amo-clear-confirm]")
        pg.wait_for_timeout(300)
        cleared = pg.evaluate(r"""()=>({empty: (document.querySelector('[data-amo-empty]')||{}).innerText||'',
          items: document.querySelectorAll('[data-amo-item]').length,
          raw: localStorage.getItem('laoyou.amo.memory.v1'),
          clearDisabled: !!document.querySelector('[data-amo-clear-all]') && document.querySelector('[data-amo-clear-all]').disabled})""")
        shot(pg, "panel-cleared-empty.png")
        ok("l_clear_all_empties_ui_and_key",
           cleared["items"] == 0 and cleared["empty"] == "阿莫还没记下什么。" and cleared["raw"] is None and cleared["clearDisabled"],
           f"{cleared}")
        tap(pg, "[data-amo-close]")
        pg.wait_for_timeout(150)
        pg.reload(wait_until="load")
        pg.wait_for_selector('[data-flow="daily"]', timeout=15000)
        wait_act(pg, "morning")
        pg.wait_for_timeout(300)
        tap(pg, "[data-amo-open]")
        pg.wait_for_timeout(200)
        q = pg.evaluate("()=>({empty:(document.querySelector('[data-amo-empty]')||{}).innerText||'', items:document.querySelectorAll('[data-amo-item]').length, raw:localStorage.getItem('laoyou.amo.memory.v1')})")
        tap(pg, "[data-amo-close]")
        pg.wait_for_timeout(150)
        ev_after = play_one_day(pg)
        ok("q_cleared_survives_reload_and_no_old_line_same_evening",
           q["empty"] == "阿莫还没记下什么。" and q["items"] == 0 and q["raw"] is None and ev_after["memoCount"] == 0 and not facts_of(ev_after),
           f"after reload {q}; evening memo={ev_after['memoText']!r} facts={list(facts_of(ev_after))}")

        # ── 桌面视口：同面板不溢出 ──
        pg.set_viewport_size({"width": 1280, "height": 800})
        pg.wait_for_selector('[data-flow-cta="next-day"]', timeout=5000)
        tap(pg, "[data-flow-cta=\"next-day\"]")
        wait_act(pg, "morning")
        pg.wait_for_timeout(200)
        tap(pg, "[data-amo-open]")
        pg.wait_for_timeout(200)
        desk = pg.evaluate(r"""()=>{const b=document.querySelector('[data-amo-panel]'); const r=b.querySelector('.amo-memo').getBoundingClientRect();
          return {l:r.left,r:r.right,t:r.top,bo:r.bottom,iw:innerWidth,ih:innerHeight,sw:document.documentElement.scrollWidth,cw:document.documentElement.clientWidth,
            items:document.querySelectorAll('[data-amo-item]').length, title:document.querySelector('.amo-memo-title')?.innerText, focusIn: b.contains(document.activeElement)}}""")
        shot(pg, "panel-desktop-1280.png")
        ok("p_desktop_panel_no_overflow", desk["l"] >= 0 and desk["r"] <= desk["iw"] and desk["t"] >= 0 and desk["bo"] <= desk["ih"] and desk["sw"] <= desk["cw"] + 1 and desk["focusIn"],
           f"rect=({desk['l']:.0f},{desk['t']:.0f})-({desk['r']:.0f},{desk['bo']:.0f}) of {desk['iw']}x{desk['ih']} items={desk['items']}")
        tap(pg, "[data-amo-close]")
    finally:
        ctx.close()


def check_offline(browser, url: str) -> None:
    req0 = len(API_REQS)
    ctx, pg = page_ctx(browser, url, route_abort=True)
    try:
        enter(pg, url)
        play_one_day(pg)
        tap(pg, '[data-flow-cta="next-day"]')
        wait_act(pg, "morning"); pg.wait_for_timeout(200)
        play_one_day(pg)
        tap(pg, '[data-flow-cta="next-day"]')
        wait_act(pg, "morning"); pg.wait_for_timeout(200)
        ev = play_one_day(pg)
        shot(pg, "offline-day3-remember.png")
        f = facts_of(ev)
        calls = ev.get("calls") or {}
        ok("i_offline_route_abort_still_shows_local_memory",
           ev["memoCount"] == 1 and ev["memoFact"] == "open-streak" and "3 天" in ev["memoText"] and ev["aiOffline"] == "1"
           and f.get("open-streak", {}).get("evidenceCount") == 3 and len(API_REQS) - req0 <= 9,
           f"memo={ev['memoText'][:46]!r} aiOffline={ev['aiOffline']} calls={calls} apiReq={len(API_REQS)-req0} (≤9 for 3 days)")
    finally:
        ctx.close()


def check_bad_env(browser, url: str) -> None:
    # 1) 坏 JSON 的记忆键 → 正常启动，不白屏；当天晚报复写成有效文档
    ctx, pg = page_ctx(browser, url, init_js="try{localStorage.setItem('laoyou.amo.memory.v1','{broken json!!');}catch(e){}")
    try:
        enter(pg, url)
        ok("n_bad_json_memory_boot_ok",
           pg.evaluate("()=>document.querySelector('[data-flow=\"daily\"]')?.dataset.act==='morning' && !!document.querySelector('[data-amo-open]') && document.querySelectorAll('[data-amo-remember]').length===0"),
           "bad JSON key: morning rendered, no memory node, no pageerror")
        ev = play_one_day(pg)
        raw = ev.get("memoRaw")
        valid = False
        try:
            d = json.loads(raw)
            valid = d.get("v") == 1 and isinstance(d.get("facts"), list) and d.get("history", [{}])[0].get("day") == 1
        except Exception:  # noqa: BLE001
            valid = False
        ok("n2_bad_json_recovers_to_valid_doc_after_evening", valid and ev["memoCount"] == 0, f"rewritten valid={valid} day1memo={ev['memoCount']}")
    finally:
        ctx.close()

    # 2) 旧档：没有记忆键（清掉 save 键但保留其他）→ 正常开新档；面板空态
    ctx, pg = page_ctx(browser, url, init_js="try{localStorage.removeItem('laoyou.amo.memory.v1');}catch(e){}")
    try:
        enter(pg, url)
        tap(pg, "[data-amo-open]")
        pg.wait_for_timeout(200)
        e = pg.evaluate("()=>({empty:(document.querySelector('[data-amo-empty]')||{}).innerText||'', items:document.querySelectorAll('[data-amo-item]').length, raw:localStorage.getItem('laoyou.amo.memory.v1')})")
        shot(pg, "panel-empty-fresh.png")
        ok("o_old_save_without_memory_key_shows_empty_panel", e["empty"] == "阿莫还没记下什么。" and e["items"] == 0 and e["raw"] is None, str(e))
    finally:
        ctx.close()


def check_export_import(browser, base_url: str) -> None:
    """经典设置里的真「导出存档 / 导入存档」按钮：新包带 memory 块、导入恢复；旧包无块→空记忆。"""
    url = base_url
    ctx, pg = page_ctx(browser, url)
    try:
        enter(pg, url)
        for i in range(3):
            play_one_day(pg)
            if i < 2:
                tap(pg, '[data-flow-cta="next-day"]')
                wait_act(pg, "morning"); pg.wait_for_timeout(150)
        mem_before = pg.evaluate("()=>JSON.parse(localStorage.getItem('laoyou.amo.memory.v1')||'null')")
        ok("r1_three_days_fact_ready_for_export", bool(mem_before and mem_before.get("facts")), f"facts={len((mem_before or {}).get('facts', []))}")
        # 去 classic（同一 origin / 同一 storage）
        classic = url.split("?")[0] + "?mode=classic"
        pg.set_viewport_size({"width": 1280, "height": 800})
        pg.goto(classic, wait_until="load")
        pg.wait_for_function("()=>!!document.querySelector('#hud')", timeout=20000)
        pg.wait_for_timeout(500)
        if pg.locator(".sitecard").count() > 0:
            tap(pg, '[data-site="alley"]'); pg.wait_for_timeout(200)
            if pg.locator("[data-chips] .chip").count() > 0:
                tap(pg, "[data-chips] .chip"); pg.wait_for_timeout(200)
            tap(pg, "[data-open]"); pg.wait_for_timeout(600)
        pg.wait_for_selector(".prefsbtn", timeout=15000)
        tap(pg, ".prefsbtn")
        pg.wait_for_timeout(350)
        with pg.expect_download(timeout=15000) as di:
            tap(pg, "[data-save-export]")
        dl = di.value
        path_a = os.path.join(TMPDIR, "mb93-export.json")
        dl.save_as(path_a)
        text_a = Path(path_a).read_text(encoding="utf-8")
        env = json.loads(text_a)
        mem_exp = env.get("memory") or {}
        ok("r2_export_envelope_has_optional_memory_block",
           env.get("format") == "laoyoufen-save-io-v1" and isinstance(env.get("payload"), str) and len(env.get("sum", "")) > 0
           and mem_exp.get("schema") == "amo-memory-v1" and mem_exp.get("facts") == mem_before.get("facts")
           and mem_exp.get("history") == mem_before.get("history"),
           f"keys={sorted(env)} facts={len(mem_exp.get('facts', []))} file={dl.suggested_filename}")

        def import_file(path: str) -> None:
            try:
                with pg.expect_filechooser(timeout=5000) as fc:
                    tap(pg, "[data-save-import]")
                fc.value.set_files(path)
            except Exception:  # noqa: BLE001
                pg.set_input_files("[data-save-file]", path)
            pg.wait_for_timeout(900)

        # 抹掉本机记忆，再导入新包 → 恢复
        pg.evaluate("()=>{localStorage.removeItem('laoyou.amo.memory.v1');}")
        import_file(path_a)
        restored = pg.evaluate("()=>{const r=localStorage.getItem('laoyou.amo.memory.v1'); return r?JSON.parse(r):null;}")
        status = pg.evaluate("()=>(document.querySelector('[data-save-status]')||{}).innerText||''")
        ok("r3_import_restores_memory_from_optional_block",
           bool(restored and restored.get("facts") == mem_before.get("facts") and restored.get("history") == mem_before.get("history")),
           f"restored facts={len((restored or {}).get('facts', []))} status={status[:60]!r}")

        # 旧导出包（去掉 memory 键）：导入成功 → 记忆清空（不补猜）
        env_old = {k: v for k, v in env.items() if k != "memory"}
        path_old = os.path.join(TMPDIR, "mb93-legacy.json")
        Path(path_old).write_text(json.dumps(env_old, ensure_ascii=False), encoding="utf-8")
        pg.evaluate("()=>{localStorage.setItem('laoyou.amo.memory.v1', JSON.stringify({v:1,schema:'amo-memory-v1',history:[],facts:[],lastShownDay:0,lastShownFactId:null,lastShownTemplateId:null,forgotten:[]}));}")
        import_file(path_old)
        after_old = pg.evaluate("()=>localStorage.getItem('laoyou.amo.memory.v1')")
        status2 = pg.evaluate("()=>(document.querySelector('[data-save-status]')||{}).innerText||''")
        ok("r4_legacy_export_without_memory_readable_memory_empty",
           after_old is None, f"legacy import status={status2[:60]!r} memoryKey={after_old!r}")

        # 坏 memory 块：整份拒收，局面与记忆不动
        mem_guard = {"v": 1, "schema": "amo-memory-v1", "history": [], "facts": [], "lastShownDay": 0, "lastShownFactId": None, "lastShownTemplateId": None, "forgotten": []}
        pg.evaluate("(d)=>localStorage.setItem('laoyou.amo.memory.v1', JSON.stringify(d))", mem_guard)
        env_bad = dict(env)
        env_bad["memory"] = {"v": 1, "schema": "amo-memory-v1", "facts": "not-an-array", "history": []}
        path_bad = os.path.join(TMPDIR, "mb93-badmem.json")
        Path(path_bad).write_text(json.dumps(env_bad, ensure_ascii=False), encoding="utf-8")
        import_file(path_bad)
        after_bad = pg.evaluate("()=>JSON.parse(localStorage.getItem('laoyou.amo.memory.v1')||'null')")
        ok("r5_bad_memory_block_rejected_state_untouched",
           after_bad == mem_guard, f"memory key unchanged={after_bad == mem_guard}")
    finally:
        ctx.close()


def check_structure() -> None:
    def git(*args: str) -> str:
        r = subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace")
        return r.stdout.strip()

    names = [n for n in git("diff", "--name-only", "main").splitlines() if n]
    allowed = (
        "game/src/memory/amoMemory.ts", "game/src/flow/shell.ts", "game/src/flow/shell.css", "game/src/main.ts",
        "game/tools/mb93.test.ts", "tools/gate/mb93_probe.py", "runs/mb93/", "docs/批MB93", "game/data/evidence/mb93-2026-12-25/",
    )
    bad_names = [n for n in names if not any(n == a or n.startswith(a) for a in allowed)]
    sim_diff = git("diff", "--name-only", "main", "--", "game/src/sim")
    ok("s_scope_only_allowed_files", not bad_names, f"changed={len(names)} unexpected={bad_names}")
    ok("s_sim_untouched", sim_diff == "", f"git diff main -- game/src/sim = {sim_diff!r}")
    src = AMO_SRC.read_text(encoding="utf-8")
    ok("s_memory_key_and_schema_pinned", 'AMO_MEMORY_KEY = "laoyou.amo.memory.v1"' in src and 'AMO_MEMORY_SCHEMA = "amo-memory-v1"' in src and "MEMORY_MAX_FACTS = 12" in src and "MEMORY_EXPIRE_DAYS = 14" in src and "MEMORY_COOLDOWN_GAP = 4" in src and "MEMORY_SILENT_DAYS = 2" in src,
       "key/schema/12/14/4/2 常量在源码里")


def run_all(url: str) -> None:
    base = url.split("?")[0]
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            check_main(browser, url)
            check_offline(browser, url)
            check_bad_env(browser, url)
            check_export_import(browser, base + url[url.index("?") if "?" in url else len(url):] if "?" in url else DEFAULT_URL)
        finally:
            browser.close()
    ok("z_no_pageerror", len(PAGE_ERRORS) == 0, f"pageerrors={PAGE_ERRORS[:3]}")
    check_structure()


def mutate_source(which: str, apply: bool) -> str | None:
    """apply=True 改源码（返回原文本备份）；apply=False 写回备份。"""
    src = AMO_SRC.read_text(encoding="utf-8")
    if not apply:
        return None
    if which == "no-extract":
        needle = "  const facts: MemoryFact[] = [];\n  if (!isFiniteNum(day) || day < 1) return facts;"
        rep = needle + "\n  return facts; // MB93_MUTATE no-extract"
    elif which == "no-clear":
        needle = "    storage.removeItem(AMO_MEMORY_KEY);\n    return true;"
        rep = "    /* MB93_MUTATE no-clear */\n    return true;"
    else:
        raise SystemExit(f"unknown mutate {which}")
    if src.count(needle) != 1:
        raise SystemExit(f"mutate needle count={src.count(needle)} for {which}")
    AMO_SRC.write_text(src.replace(needle, rep), encoding="utf-8")
    return src


def build() -> None:
    import shutil
    exe = (shutil.which("npm.cmd") or shutil.which("npm") or "npm") if os.name == "nt" else "npm"
    r = subprocess.run([exe, "run", "-s", "build"], cwd=str(GAME), shell=False, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240)
    print("BUILD rc=", r.returncode, (r.stdout or "").strip().splitlines()[-1:], flush=True)
    if r.returncode != 0:
        print((r.stdout or "")[-800:], (r.stderr or "")[-800:])
        raise SystemExit("build failed")


def main() -> int:
    global TMPDIR
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--mutate", default="", choices=["", "no-extract", "no-clear"])
    args = ap.parse_args()
    EVID.mkdir(parents=True, exist_ok=True)
    RUNS.mkdir(parents=True, exist_ok=True)
    TMPDIR = tempfile.mkdtemp(prefix="mb93_")
    try:
        probe_watchdog.arm("mb93")
    except Exception as ex:  # noqa: BLE001
        print("watchdog arm skipped:", ex)

    if args.mutate:
        original = mutate_source(args.mutate, True)
        try:
            build()
            run_all(args.url)
        finally:
            if original is not None:
                AMO_SRC.write_text(original, encoding="utf-8")
            build()
        red = [r for r in RESULTS if not r["ok"]]
        print(f"\n== MUTATE {args.mutate}: {len(red)} RED / {len(RESULTS)} total ==")
        for r in red:
            print("  RED", r["id"])
        (RUNS / f"mutate-{args.mutate}.json").write_text(json.dumps(RESULTS, ensure_ascii=False, indent=1), encoding="utf-8")
        return 0 if red else 1

    run_all(args.url)
    red = [r for r in RESULTS if not r["ok"]]
    (RUNS / "probe-last.json").write_text(json.dumps(RESULTS, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n== MB93 PROBE: {len(RESULTS) - len(red)}/{len(RESULTS)} PASS ==")
    for r in red:
        print("  RED", r["id"], r["detail"][:160])
    return 0 if not red else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        sys.exit(2)
