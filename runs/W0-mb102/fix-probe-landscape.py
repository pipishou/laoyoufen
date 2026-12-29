# -*- coding: utf-8 -*-
import json, importlib.util
from pathlib import Path
p=Path("runs/W0-mb102/fix-measure.py").resolve()
spec=importlib.util.spec_from_file_location("fix_measure", str(p)); fm=importlib.util.module_from_spec(spec); spec.loader.exec_module(fm)
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b=pw.chromium.launch(headless=True)
    ctx=b.new_context(viewport={"width":844,"height":390}, device_scale_factor=1, is_mobile=True, has_touch=True)
    pg=ctx.new_page(); fm.enter_classic(pg,844,390)
    info=pg.evaluate("""() => {
      const grab = id => { const e=document.querySelector(id); if(!e) return null; return {text:(e.innerText||'').slice(0,300), btns:[...e.querySelectorAll('button')].map(b=>({t:(b.innerText||'').trim().slice(0,12), act:b.getAttribute('data-act'), tab:b.getAttribute('data-tab'), cls:b.className}))}; };
      const sel = s => { const e=document.querySelector(s); return e?{n:document.querySelectorAll(s).length, hidden:e.hasAttribute('hidden'), disp:getComputedStyle(e).display, html:e.outerHTML.slice(0,220)}:null; };
      return {left:grab('#left'), right:grab('#right'), topbar:grab('#topbar'), panes:document.querySelectorAll('.pane').length, paneInfo:[...document.querySelectorAll('.pane')].map(p=>({pane:p.getAttribute('data-pane'), hidden:p.hasAttribute('hidden'), parent:p.parentElement.id||p.parentElement.className, disp:getComputedStyle(p).display})), datahud:sel('#datahud'), rightFold:sel('#right .rfolds')};
    }""")
    print(json.dumps(info, ensure_ascii=False, indent=1))
    ctx.close(); b.close()
