# -*- coding: utf-8 -*-
"""P3 探索：打开 4251 dev，dump 可见文本/按钮/localStorage，截首屏。"""
import json
import os
import sys

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:4251/"
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
EVID = os.path.join(ROOT, "game", "data", "evidence", "play-p3-2026-12-14")
os.makedirs(EVID, exist_ok=True)

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 393, "height": 844}, device_scale_factor=3,
                        has_touch=True, is_mobile=True,
                        user_agent=("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                                    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"))
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append("console.%s: %s" % (m.type, m.text)) if m.type == "error" else None)
    pg.goto(URL, wait_until="load")
    pg.wait_for_timeout(2500)
    out = pg.evaluate("""() => {
      const btns = [...document.querySelectorAll('button, .btn, [role=button]')]
        .filter(e => e.offsetParent !== null)
        .map(e => ({t: (e.innerText||'').trim().slice(0,24), id: e.id, cls: e.className,
                    r: (()=>{const b=e.getBoundingClientRect();return [Math.round(b.x),Math.round(b.y),Math.round(b.width),Math.round(b.height)]})()}));
      const panes = [...document.querySelectorAll('[data-pane]')].map(e => ({p: e.dataset.pane, vis: e.offsetParent !== null}));
      return {text: document.body.innerText.slice(0, 4000), btns, panes,
              keys: Object.keys(localStorage), laoyou: !!window.__laoyou,
              laoyouKeys: window.__laoyou ? Object.keys(window.__laoyou) : null};
    }""")
    pg.screenshot(path=os.path.join(EVID, "00-boot-393x844.png"), full_page=False)
    print(json.dumps(out, ensure_ascii=False, indent=1)[:6000])
    print("ERRORS:", json.dumps(errs[:10], ensure_ascii=False))
    b.close()
