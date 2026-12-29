# -*- coding: utf-8 -*-
import json, sys, io
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
OUT = Path(r"D:\项目\REA\REA\重构\老友粉店\runs\W0-mb102")
name = sys.argv[1] if len(sys.argv) > 1 else "desktop"
d = json.loads((OUT / f"recheck-part-{name}.json").read_text(encoding="utf-8"))
LINES = []
def p(*a):
    LINES.append(" ".join(str(x) for x in a))
def flush():
    (OUT / f"recheck-{name}-dump.txt").write_text("\n".join(LINES), encoding="utf-8")

def fmt_item(it):
    return f"path={it['path']} text={it['text']!r} color={it['color']} effBg={it['effBg']} rgbContrast={it['contrast']} fs={it['fontSize']} op={it['opacity']} | borderB={it['borderBottom']} | borderT={it['borderTop']} | shadow={it['boxShadow']} | rect={it['rect']}"

if name == "desktop":
    for k in ("skin", "guide_dismissed", "recipe_has_sub", "inject", "after_inject_has_report", "ledger_after_inject_has_report", "has_laoyou", "recipe_heat_scrolled", "pageerrors"):
        p(k, "=", json.dumps(d.get(k), ensure_ascii=False)[:500])
    p("tabs=", [(t['tab'], t['text'], t['vis']) for t in d.get("tabs", [])])
    p("recipe_beat_disabled=", json.dumps(d.get("recipe_beat_disabled"), ensure_ascii=False)[:900])
    p("ledger_buttons_before=", json.dumps(d.get("ledger_buttons_before"), ensure_ascii=False)[:900])
    p("shop_quote_count=", d.get("shop_quote_count"), "inline=", json.dumps(d.get("shop_quote_inline_styles"), ensure_ascii=False)[:600])
    p("staff_resting_info=", json.dumps(d.get("staff_resting_info"), ensure_ascii=False))
    p("perk_pc=", json.dumps(d.get("perk_pc"), ensure_ascii=False)[:1600])
    for pn in ("recipe", "staff_before", "shop", "perk", "contest", "collection", "ledger_before", "ledger", "staff"):
        pn_d = d["panes"].get(pn)
        if not pn_d: continue
        p("\n=== PANE", pn, "scroll=", pn_d.get("scroll"), "vw/vh=", pn_d.get("vw"), pn_d.get("vh"))
        p(" counts=", json.dumps(pn_d.get("counts"), ensure_ascii=False))
        for sel, items in pn_d.get("items", {}).items():
            if items:
                p("  SEL", sel, f"({pn_d['counts'].get(sel)})")
                for it in items[:3]:
                    p("    -", fmt_item(it))
        p("  oldSandBorders:", json.dumps(pn_d.get("oldSandBorders", [])[:10], ensure_ascii=False)[:1500])
        p("  oldAmberBg:", json.dumps(pn_d.get("oldAmberBg", [])[:6], ensure_ascii=False)[:600])
        p("  bbDist:", json.dumps(pn_d.get("bbDist", {}), ensure_ascii=False)[:900])
        p("  shadows:", json.dumps(pn_d.get("shadows", {}), ensure_ascii=False)[:600])
        p("  sandText:", json.dumps([(s['path'], s['color'], s['text'][:20]) for s in pn_d.get("sandText", [])][:14], ensure_ascii=False)[:1400])
else:
    p(json.dumps(d, ensure_ascii=False, indent=1)[:12000])
flush()
