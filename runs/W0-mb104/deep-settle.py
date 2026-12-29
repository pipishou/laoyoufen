# -*- coding: utf-8 -*-
"""MB104：检查 #hud .modal .pane 是否常驻 DOM，并实测 settlebar / settleack 当前计算样式。"""
from __future__ import annotations

import json
import sys
import importlib.util
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("de", str(HERE / "deep-explore.py"))
de = importlib.util.module_from_spec(spec)
spec.loader.exec_module(de)

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
    pg = ctx.new_page()
    de.enter_classic(pg, sys.argv[1] if len(sys.argv) > 1 else "http://localhost:4268/")
    pre = pg.evaluate(r"""() => ({
      panes: document.querySelectorAll('#hud .modal .pane').length,
      panesAll: Array.from(document.querySelectorAll('.pane')).map(e=>e.dataset.pane+':'+getComputedStyle(e).display+':'+e.getClientRects().length),
      modal: !!document.querySelector('#hud .modal'),
      modalHidden: document.querySelector('#hud .modal')?.hidden ?? null,
      modalCls: (document.querySelector('#hud .modal')?.className||''),
      parentOfSettle: document.querySelector('.settlebar')?.parentElement?.id || document.querySelector('.settlebar')?.parentElement?.className,
    })""")
    print("PRE", json.dumps(pre, ensure_ascii=False))
    post = pg.evaluate(r"""() => {
      const l = window.__laoyou; if(!l) return {err:'no __laoyou'};
      l.state.settleNotice = {throughDay: 30, net: 1234, month: 1};
      l.refresh();
      const bar = document.querySelector('.settlebar'), ack = document.querySelector('.settleack');
      const cs = (e) => { if(!e) return null; const c = getComputedStyle(e); const r = e.getBoundingClientRect();
        return {hidden:e.hidden, display:c.display, bg:c.backgroundColor, color:c.color, border:c.borderTopWidth+' '+c.borderTopStyle+' '+c.borderTopColor, shadow:c.boxShadow, w:+r.width.toFixed(1), h:+r.height.toFixed(1), text:(e.innerText||'').slice(0,30)}; };
      return {bar:cs(bar), ack:cs(ack), panes: document.querySelectorAll('#hud .modal .pane').length};
    }""")
    print("POST", json.dumps(post, ensure_ascii=False))
    pg.screenshot(path=str(HERE / "deep-settle-before.png"))
    ctx.close()
    b.close()
