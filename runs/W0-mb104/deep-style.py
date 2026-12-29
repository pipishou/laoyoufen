# -*- coding: utf-8 -*-
"""MB104：对拟改选择器做计算样式盘点（border sides / box-shadow / bg / color / opacity）。"""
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

SELS = {
    "recipe": [".lrow", ".flav", ".dcard.add", ".rcol.narrow", ".econ2", ".flavorbox", ".pairbox", ".beatbtn.off", ".grade.gB", ".mact", ".nline", ".nfit"],
    "staff": [".lrow", ".empty2", ".lbtns button:disabled"],
    "shop": [".lrow", ".lrow.locked", ".empty2", ".lrow.hotrow", ".tag2.hot2", ".gc.slot", ".tdemoted", ".lbtns button.soft", ".tag2.soft", ".tag2.on", ".pickbtn.on", ".lbtns button.on", ".lbtns button:disabled", ".pc.blk"],
    "perk": [".pc.blk", ".pc.rec"],
    "contest": [".lrow", ".empty2", ".lmeta[data-contest-closed]", ".lbtns button:disabled", ".widebtn"],
    "collection": [".tcard", ".tcard.on", ".mpage[data-read='1'] > summary", ".mpage", ".nrow2.locked", ".nbody", ".mcell.lock", ".mcell.here .mplace", ".mcell.here i", ".nrow2"],
    "ledger": [".lrow", ".lrow.compact", ".empty2"],
}

JS = r"""(sels) => {
  const vis = (e) => { const r=e.getBoundingClientRect(), c=getComputedStyle(e); return r.width>0 && r.height>0 && c.display!=='none'; };
  const pane = Array.from(document.querySelectorAll('#hud .modal .pane')).find(vis);
  if(!pane) return {pane: null};
  const out = {pane: pane.dataset.pane};
  for (const s of sels) {
    const e = pane.querySelector(s);
    if (!e) { out[s] = null; continue; }
    const c = getComputedStyle(e);
    out[s] = {bg:c.backgroundColor, color:c.color, opacity:c.opacity,
      bt:c.borderTopWidth+' '+c.borderTopStyle+' '+c.borderTopColor,
      bb:c.borderBottomWidth+' '+c.borderBottomStyle+' '+c.borderBottomColor,
      bl:c.borderLeftWidth+' '+c.borderLeftStyle+' '+c.borderLeftColor,
      br:c.borderRightWidth+' '+c.borderRightStyle+' '+c.borderRightColor,
      shadow:c.boxShadow, radius:c.borderRadius};
  }
  return out;
}"""


def main():
    url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:4268/"
    res = {}
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        pg = ctx.new_page()
        de.enter_classic(pg, url)
        for t in de.TABS:
            de.open_tab(pg, t)
            res[t] = pg.evaluate(JS, SELS[t])
        ctx.close()
        b.close()
    (HERE / "deep-style.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for t, v in res.items():
        print("==", t)
        for k, s in v.items():
            if k == "pane":
                continue
            print("  ", k, "->", "MISSING" if s is None else f"bg {s['bg']} | color {s['color']} | op {s['opacity']} | bt {s['bt']} | bb {s['bb']} | bl {s['bl']} | br {s['br']} | sh {s['shadow']} | rad {s['radius']}")


if __name__ == "__main__":
    main()
