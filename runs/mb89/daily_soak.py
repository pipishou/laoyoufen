# -*- coding: utf-8 -*-
"""MB89′ 补充取证：默认 daily 标准档真实墙钟 >=3 分钟。

playthrough_gate.py 的自动动作认的是 classic HUD；对默认 daily 它只 wait，
所以不能把它的 daily 红样当产品指标，也不能拿 classic 5 分钟冒充 daily。
本脚本不替代旧门、不改阈值，只按真实用户路径循环多天，记录 rAF 帧率、
堆、控制台/pageerror、每天晨报→选牌→营业→晚报是否走通。
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
OUT = HERE / "evidence" / "daily-soak-final.json"


def run(url: str, seconds: float) -> dict:
    errors: list[str] = []
    console: list[str] = []
    days: list[dict] = []
    result: dict = {"url": url, "target_s": seconds, "started": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 360, "height": 800}, is_mobile=True, has_touch=True)
        page = context.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: console.append(m.text) if m.type == "error" else None)
        page.goto(url, wait_until="load", timeout=30000)
        page.wait_for_selector(".sitecard", timeout=25000)
        page.click('[data-site="alley"]')
        page.wait_for_selector("[data-chips] .chip", timeout=8000)
        page.click("[data-chips] .chip")
        page.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
        page.click("[data-open]")
        page.wait_for_function("()=>document.querySelector('[data-flow=\"daily\"]')?.dataset.act==='morning'", timeout=15000)
        page.evaluate("""() => {
          const s = window.__mb89Soak = {start: performance.now(), last: 0, frames: 0, bins: [], gaps: []};
          function tick(t) {
            if (s.last) {
              const sec = Math.floor((t - s.start) / 1000);
              s.bins[sec] = (s.bins[sec] || 0) + 1;
              s.frames++;
              if (t - s.last > s.gaps[0]) { s.gaps[0] = t - s.last; s.gaps[1] = sec; }
            }
            s.last = t;
            requestAnimationFrame(tick);
          }
          s.gaps = [0, 0];
          requestAnimationFrame(tick);
        }""")
        t0 = time.monotonic()
        completed = 0
        while time.monotonic() - t0 < seconds + 4 and completed < 12:
            # 每日标准厅：真实按钮；字数/账目直接读 DOM，不注游戏状态。
            page.wait_for_function("()=>document.querySelector('[data-flow=\"daily\"]')?.dataset.act==='morning'", timeout=20000)
            seq0 = time.monotonic()
            page.click('[data-flow-cta="to-cards"]')
            page.wait_for_function("()=>document.querySelector('[data-flow=\"daily\"]')?.dataset.act==='cards'", timeout=5000)
            page.wait_for_selector("button[data-card-id]", timeout=5000)
            page.locator("button[data-card-id]").first.click()
            page.wait_for_function("()=>document.querySelector('[data-flow=\"daily\"]')?.dataset.flowLive==='1'", timeout=6000)
            page.wait_for_function("()=>document.querySelector('[data-flow=\"daily\"]')?.dataset.act==='evening'", timeout=70000)
            active = time.monotonic() - t0
            page.wait_for_timeout(250)
            st = page.evaluate("""() => ({
              day: document.querySelector('[data-flow="daily"]')?.dataset.day || '',
              stat: Object.fromEntries(['revenue','served','cash','score'].map(k => [k, document.querySelector('[data-flow-stat="'+k+'"]')?.textContent?.trim() || ''])),
              flowLive: document.querySelector('[data-flow="daily"]')?.dataset.flowLive || '',
              next: !!document.querySelector('[data-flow-cta="next-day"]'),
              heap: performance.memory ? performance.memory.usedJSHeapSize : null
            })""")
            st.update(cycle_s=round(time.monotonic() - seq0, 2), elapsed_s=round(active, 2))
            days.append(st)
            if completed == 0 and active < seconds:
                page.screenshot(path=str(HERE / "evidence" / "daily-soak-running-day1.png"))
            completed += 1
            if time.monotonic() - t0 >= seconds or completed >= 12:
                break
            page.click('[data-flow-cta="next-day"]')
            page.wait_for_function("()=>document.querySelector('[data-flow=\"daily\"]')?.dataset.act==='morning'", timeout=7000)
        elapsed = time.monotonic() - t0
        sample = page.evaluate("""() => {
          const s=window.__mb89Soak, b=s.bins.slice(1, -1);
          const heaps=[]; // Chromium may hide memory unless precise flag; day samples cover it.
          return {frames:s.frames, secs:(performance.now()-s.start)/1000, bins:b.length,
                  fps_min: b.length ? Math.min(...b) : 0, fps_avg: b.length ? b.reduce((a,x)=>a+x,0)/b.length : 0,
                  worst_gap_ms:s.gaps[0], worst_gap_sec:s.gaps[1]};
        }""")
        result.update(elapsed_s=round(elapsed, 2), completed_days=completed, days=days,
                      raf=sample, page_errors=errors, console_errors=console,
                      final_act=page.evaluate("()=>document.querySelector('[data-flow=\"daily\"]')?.dataset.act || ''"))
        browser.close()
    result["ok"] = (result["completed_days"] >= 4 and elapsed >= seconds
                    and result["raf"]["fps_min"] >= 30 and result["raf"]["fps_avg"] >= 50
                    and not errors and result["final_act"] == "evening")
    result["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4250/")
    ap.add_argument("--seconds", type=float, default=185.0)
    args = ap.parse_args()
    out = run(args.url, args.seconds)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"daily soak ok={out['ok']} elapsed={out['elapsed_s']}s completed_days={out['completed_days']} raf={out['raf']} page_errors={len(out['page_errors'])} console_errors={len(out['console_errors'])}")
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
