# -*- coding: utf-8 -*-
"""MB104 取证截图：对 dev 4271 截 recipe / shop / collection 三个深层子页（1440x900）。
复用 tools/gate/mb104_deep_probe.py 的 enter_classic / open_tab，保证与探针同状态。
用法: python -X utf8 runs/W0-mb104/deep-shots.py [url]
"""
import importlib.util
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:4271/"
HERE = Path(__file__).resolve().parent

spec = importlib.util.spec_from_file_location("mb104_probe", ROOT / "tools" / "gate" / "mb104_deep_probe.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    mod.enter_classic(page, URL)
    for tab in ("recipe", "shop", "collection"):
        mod.open_tab(page, tab)
        page.wait_for_timeout(350)
        modal = page.query_selector("#hud .modal:not([hidden]) .modalbox")
        out = HERE / f"deep-shot-{tab}.png"
        (modal or page).screenshot(path=str(out))
        print(f"{tab}: -> {out.name} ({out.stat().st_size} bytes)")
    b.close()
