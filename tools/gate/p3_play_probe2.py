# -*- coding: utf-8 -*-
"""P3 第二轮：坏存档 / 连点「开门营业」/ 事件弹窗时钟。"""
import json
import os
import sys

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
EVID = os.path.join(ROOT, "game", "data", "evidence", "play-p3-2026-12-14")
RUNS = os.path.join(ROOT, "runs", "play-p3-2026-12-14")
os.makedirs(EVID, exist_ok=True)
os.makedirs(RUNS, exist_ok=True)
URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:4251/"
OUT = {}


def st(pg):
    return pg.evaluate("""() => { const s = window.__laoyou && window.__laoyou.state; if (!s) return null;
      return {phase: s.phase, day: s.day, cash: s.cash, minute: s.minute,
              queue: (s.events && s.events.queue || []).length,
              modal: !!document.querySelector('.modalbox, [data-event]'),
              save_len: (localStorage.getItem('laoyou.save.v4')||'').length}; }""")


with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 393, "height": 844}, device_scale_factor=2,
                        has_touch=True, is_mobile=True)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append("pageerror: %s" % e))
    pg.goto(URL, wait_until="load")
    pg.wait_for_timeout(2000)

    # 开一局（街边摊，免费）
    pg.click("[data-site] >> text=街边摊")
    pg.wait_for_timeout(100)
    pg.click("[data-open]")
    pg.wait_for_timeout(700)

    # ---- 坏存档：写进去一段坏 JSON，再刷新 ----
    good_len = pg.evaluate("() => (localStorage.getItem('laoyou.save.v4')||'').length")
    pg.evaluate("""() => localStorage.setItem('laoyou.save.v4', '{"v":4,"day":9,BROKEN:::')""")
    pg.reload(wait_until="load")
    pg.wait_for_timeout(2500)
    txt = pg.evaluate("() => document.body.innerText")
    OUT["corrupt_save"] = {
        "good_len": good_len,
        "state": st(pg),
        "toasts": pg.evaluate("() => [...document.querySelectorAll('.toast,[data-toast]')].filter(e=>e.offsetParent!==null).map(e=>(e.innerText||'').trim()).filter(Boolean)"),
        "text_head": txt[:400],
        "words": {w: (w in txt) for w in ["存档", "坏", "读取", "新开", "恢复", "抱歉", "失败"]},
        "save_after": pg.evaluate("() => (localStorage.getItem('laoyou.save.v4')||'').length"),
        "setup": pg.evaluate("() => !!document.querySelector('[data-open]')"),
        "errors": errs[-3:],
    }
    pg.screenshot(path=os.path.join(EVID, "06-corrupt-save-reload.png"))

    # ---- 连点「开门营业」3 次 ----
    OUT["open_double"] = {"setup": pg.evaluate("() => !!document.querySelector('[data-open]')")}
    if OUT["open_double"]["setup"]:
        pg.click("[data-site] >> text=街边摊")
        pg.wait_for_timeout(80)
        pg.click("[data-open]")
        pg.wait_for_timeout(700)
    pre = st(pg)
    btn = pg.evaluate("""() => { const t = document.body.innerText;
        const b = [...document.querySelectorAll('button')].find(e => /开门营业|开张/.test(e.innerText) && e.offsetParent !== null);
        return b ? b.innerText.trim() : null; }""")
    OUT["open_double"].update({"pre": pre, "btn": btn})
    if btn:
        pg.evaluate("""() => { const b = [...document.querySelectorAll('button')].find(e => /开门营业|开张/.test(e.innerText) && e.offsetParent !== null);
            for (let i = 0; i < 3; i++) b.click(); }""")
        pg.wait_for_timeout(1500)
        OUT["open_double"].update({
            "after": st(pg),
            "toasts": pg.evaluate("() => [...document.querySelectorAll('.toast,[data-toast]')].filter(e=>e.offsetParent!==null).map(e=>(e.innerText||'').trim()).filter(Boolean)"),
            "errors": errs[-3:],
        })
        pg.screenshot(path=os.path.join(EVID, "07-after-open-triple.png"))

    b.close()

with open(os.path.join(RUNS, "raw2.json"), "w", encoding="utf-8") as f:
    json.dump(OUT, f, ensure_ascii=False, indent=1)
print(json.dumps(OUT, ensure_ascii=False, indent=1)[:4000])
