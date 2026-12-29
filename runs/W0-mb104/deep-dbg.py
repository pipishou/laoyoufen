# -*- coding: utf-8 -*-
import importlib.util
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(r"D:\项目\REA\REA\重构\老友粉店")
spec = importlib.util.spec_from_file_location("mb104_probe", ROOT / "tools" / "gate" / "mb104_deep_probe.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width":1440,"height":900}, device_scale_factor=1)
    pg = ctx.new_page()
    mod.enter_classic(pg, "http://localhost:4271/")
    mod.open_tab(pg, "recipe")
    pg.wait_for_timeout(400)
    print(pg.evaluate("""()=>{const out=[]; for (const e of document.querySelectorAll('#hud .modal, #hud .modalbox, .modal')) { const r=e.getBoundingClientRect(); const c=getComputedStyle(e);
      out.push({tag:e.tagName, cls:e.className, id:e.id, w:Math.round(r.width), h:Math.round(r.height), disp:c.display, vis:c.visibility, hid:e.hasAttribute('hidden'), parent:e.parentElement? e.parentElement.className:''}); }
      const pane=document.querySelector('#hud .modal .pane[data-pane="recipe"]'); const pr=pane? pane.getBoundingClientRect():null;
      return {modals: out, pane: pr? {w:Math.round(pr.width),h:Math.round(pr.height),pclass:pane.parentElement.className, pdisp:getComputedStyle(pane).display}:null};}"""))
    b.close()
