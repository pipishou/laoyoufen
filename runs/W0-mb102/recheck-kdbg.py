# -*- coding: utf-8 -*-
import sys, io, json
sys.path.insert(0, r"D:\项目\REA\REA\重构\老友粉店\runs\W0-mb102")
import importlib.util
spec = importlib.util.spec_from_file_location("ra", r"D:\项目\REA\REA\重构\老友粉店\runs\W0-mb102\recheck-after.py")
ra = importlib.util.module_from_spec(spec)
# don't exec main; just read source strings via regex is messy -> exec with __name__ != main
spec.loader.exec_module(ra)
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=2, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    ra.enter(pg)
    for label, js in [
        ("skin", "() => document.documentElement.dataset.classicSkin || null"),
        ("body", "() => document.body.className"),
        ("dock", """() => { const d = document.querySelector('#phone-dock'); if (!d) return null; const r = d.getBoundingClientRect(); return {cls: d.className, mode: d.dataset.mode || '', w: +r.width.toFixed(1)}; }"""),
        ("tabs", """() => [...document.querySelectorAll('#phone-dock [data-tab]')].filter(e => e.getClientRects().length).map(e => { const r = e.getBoundingClientRect(); return {tab: e.dataset.tab}; })"""),
    ]:
        try:
            print(label, "->", pg.evaluate(js))
        except Exception as e:
            print(label, "ERR", str(e)[:200])
    print("dockhtml", pg.evaluate("() => { const d = document.querySelector('#phone-dock'); return d ? d.outerHTML.slice(0, 400) : 'none'; }"))
    import re
    src = open(r"D:\项目\REA\REA\重构\老友粉店\runs\W0-mb102\recheck-after.py", encoding="utf-8").read()
    m = re.search(r'MODAL_JS = r"""(.*?)"""', src, re.S)
    modal_js = m.group(1)
    pg.locator('#phone-dock [data-dock-toggle]').first.click()
    pg.wait_for_timeout(450)
    tabs = pg.evaluate("""() => [...document.querySelectorAll('#phone-dock [data-tab]')].filter(e => e.getClientRects().length).map(e => e.dataset.tab)""")
    print("tabs after toggle", tabs)
    if tabs:
        pg.locator(f'#phone-dock [data-tab="{tabs[0]}"]').first.click()
        pg.wait_for_timeout(600)
        try:
            mm = pg.evaluate(modal_js)
            print("MODAL ok", json.dumps(mm, ensure_ascii=False)[:500])
            for t in ("shop", "contest", "perk"):
                try:
                    pg.locator(f'.modalhd [data-tab2="{t}"]').first.click()
                    pg.wait_for_timeout(400)
                    mm = pg.evaluate(modal_js)
                    print("tab", t, mm.get("visiblePane"), mm.get("fits"), mm.get("box"), "tabsOverflow", (mm.get("tabs") or {}).get("overflow"))
                except Exception as e:
                    print("tab", t, "ERR", str(e)[:300])
            try:
                pg.locator('.modalhd [data-tab2="perk"]').first.click()
                pg.wait_for_timeout(400)
                pm = pg.evaluate(r"""() => { const p = document.querySelector('#hud .modal .pane[data-pane="perk"]'); if (!p) return null; const tree = p.querySelector('.ptree'); if (!tree) return null; const tc = getComputedStyle(tree), tr = tree.getBoundingClientRect(); return {sw: tree.scrollWidth, cw: tree.clientWidth, w: tr.width, cols: tc.gridTemplateColumns}; }""")
                print("perk", json.dumps(pm, ensure_ascii=False)[:400])
            except Exception as e:
                print("perk ERR", str(e)[:400])
        except Exception as e:
            print("MODAL ERR", str(e)[:600])
    b.close()
