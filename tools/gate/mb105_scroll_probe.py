# -*- coding: utf-8 -*-
"""MB105′（P1448）确定性探针：账本展开后滚动，强制一次营业数据变化触发 body 重写，
新 [data-evlog-scroll] 仍保持原内部 scrollTop（替换节点也不弹回顶部）；初次进入仍从顶部。
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "game" / "data" / "evidence" / "mb105-2026-12-29"

SEED_LOG = """() => {
  const s = window.__laoyou && window.__laoyou.state;
  if (!s || !s.events) return 0;
  s.events.log = s.events.log || [];
  for (let i = 0; i < 7; i++) {
    s.events.log.unshift({ day: (s.month || 0) * 30 + (s.day || 1) + i,
      title: "街上听来的", result: "MB105 滚动探针 " + (i + 1) });
  }
  s.events.logDropped = 3;
  return s.events.log.length;
}"""

READ = """() => {
  const el = document.querySelector('[data-evlog-scroll]');
  const more = document.querySelector('[data-act="ledgermore"]');
  return {exists: !!el, rows: document.querySelectorAll('[data-evlog-row]').length,
    more: !!more, scrollTop: el ? el.scrollTop : null,
    maxScroll: el ? Math.max(0, el.scrollHeight - el.clientHeight) : null,
    scrollable: el ? el.scrollHeight > el.clientHeight + 1 : null};
}"""


def enter_classic(pg, base, seed=11):
    pg.goto(f"{base.rstrip('/')}/?mode=classic&seed={seed}", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_timeout(650)


def click_sel(pg, sel):
    return pg.evaluate("(s)=>{const e=document.querySelector(s); if(!e) return false; e.click(); return true;}", sel)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4269/")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    checks = []
    errors = []

    def add(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errors.append(str(e)))
        enter_classic(pg, args.url)
        # 进营业态，底栏可用
        pg.evaluate("()=>{const b=document.querySelector('[data-openpill]'); if(b) b.click();}")
        pg.wait_for_function("()=>window.__laoyou&&window.__laoyou.state&&window.__laoyou.state.phase==='open'", timeout=15000)
        pg.wait_for_timeout(600)
        pg.evaluate("()=>{const s=document.querySelector('[data-guide-skip]'); if(s) s.click();}")
        pg.wait_for_timeout(250)
        click_sel(pg, '[data-tab="ledger"]')
        pg.wait_for_timeout(600)
        seeded = pg.evaluate(SEED_LOG)
        # 切走再切回：用真页签重画把刚注入的日志显示出来
        click_sel(pg, '[data-tab="shop"]')
        pg.wait_for_timeout(300)
        click_sel(pg, '[data-tab="ledger"]')
        pg.wait_for_timeout(650)
        l1 = pg.evaluate(READ)
        # 收起态本来就没有 [data-evlog-scroll] 容器（展开后才包进滚动区），这里只验日志行与展开键
        add("a01_ledger_opens_and_seeds_log", seeded >= 7 and l1["rows"] >= 5 and l1["more"], {"seeded": seeded, "l1": l1})
        if l1["more"]:
            click_sel(pg, '[data-act="ledgermore"]')
            pg.wait_for_timeout(650)
        l2 = pg.evaluate(READ)
        add("a02_expand_shows_all_rows_scrollable", l2["rows"] == 7 and l2["scrollable"] and (l2["maxScroll"] or 0) > 20, l2)
        target = min(240, l2["maxScroll"] or 0)
        pg.evaluate("(t)=>{const e=document.querySelector('[data-evlog-scroll]'); if(e){e.setAttribute('data-mb105-old','1'); e.scrollTop=t;}}", target)
        pg.wait_for_timeout(120)
        l3 = pg.evaluate(READ)
        add("a03_scroll_reaches_target", abs((l3["scrollTop"] or 0) - target) <= 2, {"target": target, "l3": l3})
        # 强制一次营业刷新（monthLost 是账本 cache key 的一部分，body.innerHTML 会重写）
        forced = pg.evaluate("""()=>{
          const s=window.__laoyou&&window.__laoyou.state;
          if(!s) return {ok:false};
          s.monthLost=(s.monthLost||0)+1;
          if(typeof window.__laoyou.refresh==='function') window.__laoyou.refresh();
          const e=document.querySelector('[data-evlog-scroll]');
          return {ok:true, monthLost:s.monthLost, old:e?e.getAttribute('data-mb105-old')==='1':null, scrollTop:e?e.scrollTop:null};
        }""")
        pg.wait_for_timeout(150)
        l4 = pg.evaluate(READ)
        add("a04_forced_panel_rewrite_keeps_scroll", forced.get("ok") and l4["exists"] and l4["rows"] == 7 and abs((l4["scrollTop"] or 0) - target) <= 2,
            {"target": target, "forced": forced, "l4": l4, "replaced": forced.get("old") is False})
        # 回到顶部后再刷新，保持顶部（不反向乱跳）
        pg.evaluate("()=>{const e=document.querySelector('[data-evlog-scroll]'); if(e) e.scrollTop=0;}")
        pg.wait_for_timeout(80)
        pg.evaluate("""()=>{const s=window.__laoyou&&window.__laoyou.state; if(s){s.monthLost=(s.monthLost||0)+1; if(window.__laoyou&&typeof window.__laoyou.refresh==='function') window.__laoyou.refresh();}}""")
        pg.wait_for_timeout(150)
        l5 = pg.evaluate(READ)
        add("a05_top_stays_top_after_refresh", l5["exists"] and (l5["scrollTop"] or 0) == 0, l5)
        # 切走再切回：重新看这一页仍回顶部（show() 原有语义）
        pg.evaluate("()=>{const e=document.querySelector('[data-evlog-scroll]'); if(e) e.scrollTop=Math.min(120,e.scrollHeight-e.clientHeight);}")
        pg.wait_for_timeout(80)
        click_sel(pg, '[data-tab="shop"]')
        pg.wait_for_timeout(300)
        click_sel(pg, '[data-tab="ledger"]')
        pg.wait_for_timeout(550)
        l6 = pg.evaluate(READ)
        add("a06_tab_reentry_resets_to_top_as_before", l6["exists"] and (l6["scrollTop"] or 0) == 0, l6)
        pg.screenshot(path=str(out / "mb105-scroll-stick-390.png"))
        ctx.close(); browser.close()

    ok = all(c["ok"] for c in checks) and not errors
    rec = {"ok": ok, "url": args.url, "checks": checks, "errors": errors}
    (out / "mb105-scroll-probe.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    for c in checks:
        print(("PASS " if c["ok"] else "FAIL ") + c["id"], json.dumps(c["detail"], ensure_ascii=False)[:500])
    print(f"RESULT ok={ok} checks={sum(1 for c in checks if c['ok'])}/{len(checks)} errors={len(errors)}")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
