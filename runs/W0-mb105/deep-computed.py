# -*- coding: utf-8 -*-
"""MB105′ 实测：读取残留类 computed style，并保存 recipe/shop 截图。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "gate"))

from playwright.sync_api import sync_playwright  # noqa: E402
from mb104_deep_probe import enter_classic, open_tab  # noqa: E402

OUT = Path(__file__).resolve().parent
URL = "http://localhost:4272/"

STYLE_JS = r"""(sels) => {
  const vis = (e) => { const r = e.getBoundingClientRect(), c = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && c.display !== 'none' && c.visibility !== 'hidden'; };
  const pane = Array.from(document.querySelectorAll('#hud .modal .pane')).find(vis);
  const out = { pane: pane?.dataset.pane || null, items: {} };
  if (!pane) return out;
  for (const s of sels) {
    const els = Array.from(pane.querySelectorAll(s)).filter(vis);
    const e = els[0];
    if (!e) { out.items[s] = { n: 0 }; continue; }
    const c = getComputedStyle(e);
    out.items[s] = {
      n: els.length,
      borderTop: `${c.borderTopStyle} ${c.borderTopWidth} ${c.borderTopColor}`,
      borderRight: `${c.borderRightStyle} ${c.borderRightWidth} ${c.borderRightColor}`,
      borderBottom: `${c.borderBottomStyle} ${c.borderBottomWidth} ${c.borderBottomColor}`,
      borderLeft: `${c.borderLeftStyle} ${c.borderLeftWidth} ${c.borderLeftColor}`,
      boxShadow: c.boxShadow,
      opacity: c.opacity,
      color: c.color,
      background: c.backgroundColor,
      outline: `${c.outlineStyle} ${c.outlineWidth} ${c.outlineColor}`,
      inlineStyle: e.getAttribute('style'),
      className: e.className,
    };
  }
  return out;
}"""

SELS = {
    "recipe": [".dcard.add", ".rcol.narrow", ".econ2", ".flavorbox", ".pairbox", ".flav:not(.on)", ".flav.on"],
    "shop": [".tdemoted", ".tag2.hot2", ".gc.slot", ".gc.bare", ".lbtns button.soft", ".tag2.soft", ".ptree .pc.rec", ".ptree .pc.blk"],
    "collection": [".tcard:not(.on)", ".mmap .mcell.lock"],
    "perk": [".pc.rec", ".pc.blk"],
    "contest": [".lmeta[data-contest-closed]"],
}

out = {}
with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
    pg = ctx.new_page()
    enter_classic(pg, URL)
    for tab, sels in SELS.items():
        open_tab(pg, tab)
        out[tab] = pg.evaluate(STYLE_JS, sels)
        if tab in ("recipe", "shop"):
            pg.screenshot(path=str(OUT / f"deep-{tab}.png"), full_page=False)
    ctx.close()
    b.close()

(OUT / "deep-computed.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
