# -*- coding: utf-8 -*-
import json, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
root = "D:/项目/REA/REA/重构/老友粉店/runs/W0-mb107/"
B = json.load(open(root + "before.json", encoding="utf-8"))
A = json.load(open(root + "after.json", encoding="utf-8"))
print("injected:", A.get("css_injected"), "pageerrors:", A["desktop"]["pageerrors"], A["landscape"]["pageerrors"])

def short(x):
    if isinstance(x, dict):
        return {k: x[k] for k in ("cls", "text", "colorHex", "effBg", "contrast", "opacity", "borderTop", "borderBottom", "borderRight", "borderLeft", "borderAll", "boxShadow", "outline") if k in x}
    return x

# sechint across panes
print("\n== sechint min contrast ==")
for tag, D in (("before", B), ("after", A)):
    worst = None
    for pname, p in D["desktop"]["panes"].items():
        for s in p.get("sechint", []) or []:
            if worst is None or s["contrast"] < worst[0]:
                worst = (s["contrast"], pname, s.get("cls"), s.get("colorHex"), s.get("effBg"), s.get("opacity"))
    print(tag, "min:", worst)
    print(tag, "recipe sechint:", json.dumps(p.get("sechintSplit") if False else D["desktop"]["panes"]["recipe"].get("sechintSplit"), ensure_ascii=False)[:300])

print("\n== key after values ==")
for pname in ["recipe", "staff", "shop", "perk", "contest", "collection", "ledger"]:
    p = A["desktop"]["panes"][pname]
    print("\n--", pname, "--")
    for key in ("lrow", "empty2", "nrow2", "nrow2locked", "mpage", "tcard", "tcardOn", "mcellLock", "mcellLockB", "mcellLockMlock", "shopmap", "shopmapSm", "smk", "pc"):
        arr = p.get(key)
        if not arr:
            continue
        vals = set()
        for x in arr[:60]:
            vals.add((x.get("cls"), x.get("colorHex"), x.get("effBg"), x.get("contrast"), x.get("opacity"), x.get("borderBottom") or x.get("borderTop") or x.get("borderAll") or x.get("border"), x.get("boxShadow"), x.get("outline")))
        print(" ", key, "n=", len(arr))
        for v in list(vals)[:6]:
            print("    ", v)
    if p.get("pcByClass"):
        print("  pcByClass:")
        for k, v in p["pcByClass"].items():
            if v:
                x = v[0]
                print("    ", k, "n=", len(v), "| color", x.get("colorHex"), "on", x.get("effBg"), "cr", x.get("contrast"), "op", x.get("opacity"), "| border", x.get("borderAll") or x.get("border"), "| shadow", x.get("boxShadow"), "| outline", x.get("outline"))

print("\n== prefs after ==")
pr = A["desktop"]["prefs"]
for k in ("prefbox", "prefhd", "prefval", "prefvalOff", "prefvalStep", "prefhelp", "prefhd2", "prefhint", "preffoot", "prefnote", "prefresetVal", "prefclose"):
    x = pr.get(k)
    if isinstance(x, list):
        x = x[0] if x else None
    if x:
        print(k, "|", x.get("colorHex"), "on", x.get("effBg"), "cr", x.get("contrast"), "op", x.get("opacity"), "| border", x.get("borderAll") or x.get("border"), "| shadow", x.get("boxShadow"))
print("rowBorders:", json.dumps(pr.get("rowBorders"), ensure_ascii=False)[:600])
print("prefrow sample:", json.dumps(short((pr.get("prefrow") or [None])[0]), ensure_ascii=False))
print("prefhelpRow sample:", json.dumps(short((pr.get("prefhelpRow") or [None])[0]), ensure_ascii=False))

print("\n== chrome after ==")
print(json.dumps(A["desktop"]["chrome"], ensure_ascii=False)[:900])

print("\n== landscape after ==")
L = A["landscape"]
rf = L["recipeFirstOpen"]
print("recipe:", {k: rf.get(k) for k in ("vw", "vh", "pane", "offenderCount", "offenders")})
print("others:", {k: (v.get("overflowX"), v.get("pane", {}).get("sw"), v.get("pane", {}).get("cw")) if isinstance(v, dict) else v for k, v in L["others"].items()})
print("body:", {k: rf.get("body", {}).get(k) for k in ("sw", "cw", "overflowX")} if isinstance(rf.get("body"), dict) else rf.get("body"))
