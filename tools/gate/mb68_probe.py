# -*- coding: utf-8 -*-
"""批 MB68′（P1283）· 打烊单脚 `.dayfoot` 13 个宽度全量读数探针（WebKit 真界面）。

现象（MB67′ 自报）：两行网格只在 `@media (max-width: 420px)` 生效，430×932 / 768×1024 走旧 flex，
四件（现金 / 门路 / quiet「去店铺 ↳」/「收工 ›」）排不下 —— quiet 与 next 不同行、next 掉到块下面。

本探针逐宽度量 `.dayfoot` 的四件 + `.dhint` 的 rect、`display`、`grid-template-columns/rows`、`flex-wrap`，
按与 `ios_probe.py` 同构的几何口径算 `noWrap`，输出「改前 / 改后」两张对照表。

用法：
  python -X utf8 tools/gate/mb68_probe.py --url http://127.0.0.1:4254/ --tag before \
      --out game/data/evidence/mb68-2026-12-18/widths_before.json --shots game/data/evidence/mb68-2026-12-18/before
  python -X utf8 tools/gate/mb68_probe.py --url http://127.0.0.1:4254/ --tag after \
      --out game/data/evidence/mb68-2026-12-18/widths_after.json --shots game/data/evidence/mb68-2026-12-18/after
  # 消融红样（把 grid 打回 flex → 必红，exit 1）
  python -X utf8 tools/gate/mb68_probe.py --url http://127.0.0.1:4254/ --mutate flex --tag after \
      --out game/data/evidence/mb68-2026-12-18/widths_mutate_flex.json

退出码：0 = 全部宽度 noWrap 且 oneLine；1 = 有宽度掉行；2 = 页面取景失败。
"""
import argparse
import io
import json
import os
import sys
from datetime import datetime

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
GAME = os.path.join(ROOT, "game")
sys.path.insert(0, HERE)
import probe_watchdog  # noqa: E402

# 与 ios_probe.py 同构：iPhone UA + is_mobile + has_touch；视口逐档替换。
IPHONE = dict(device_scale_factor=3, is_mobile=True, has_touch=True,
              user_agent=("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                          "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"))

# 任务书点名的 13 个宽度（宽 × 高；667×375 是横屏 iPhone SE）。
WIDTHS = [
    (320, 640), (375, 667), (390, 844), (393, 852), (430, 932), (480, 800),
    (540, 800), (600, 800), (667, 375), (768, 1024), (820, 1180), (1024, 768), (1440, 900),
]

# 消融：把两行 grid 打回旧 flex（`wrap` 保留基样式 → 正是 MB67′ 记的「掉行」样子）。
MUTATE_CSS = {
    "flex": ".dayfoot{display:flex!important;}",
    "column": ".dayfoot{display:flex!important;flex-direction:column!important;align-items:flex-start!important;}",
}

# 合成打烊单（与 ios_probe.py 同一条状态：内容固定，版面才可逐宽度比）。
SYNTH = """() => {
  const s = window.__laoyou.state;
  s.dayReport = Object.assign({}, s.dayReport || {}, {
    day: s.day, revenue: 30432, bowls: 120, lost: 18, cash: 30551,
    items: [], notes: [], extras: [], hookLine: '', mainSlot: '',
    why: [], money: { change: 120 }, hint: '现金变化含熟客回礼与事件，不总等于营业额减料钱',
  });
  window.__laoyou.refresh();
}"""

MEASURE = r"""() => {
  const foot = document.querySelector('.dayfoot');
  if (!foot) return {error: 'no .dayfoot'};
  const R = (el) => {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return {
      x: Math.round(r.left * 10) / 10, y: Math.round(r.top * 10) / 10,
      w: Math.round(r.width * 10) / 10, h: Math.round(r.height * 10) / 10,
      right: Math.round(r.right * 10) / 10, bottom: Math.round(r.bottom * 10) / 10,
      sh: el.scrollHeight, ch: el.clientHeight,
    };
  };
  const q = (sel) => foot.querySelector(sel);
  const cs = getComputedStyle(foot);
  const cash = q('.dcash'), slots = q('.dslots'), next = q('[data-day-next]'),
        quiet = q('.daybtn.quiet'), hint = q('.dhint'), morehint = qAll('.dhint')[1] || null;
  function qAll(sel) { return Array.from(foot.querySelectorAll(sel)); }
  return {
    vw: window.innerWidth, vh: window.innerHeight,
    display: cs.display, gtc: cs.gridTemplateColumns, gtr: cs.gridTemplateRows,
    flexWrap: cs.flexWrap, alignItems: cs.alignItems, gap: cs.gap, padding: cs.padding,
    foot: R(foot), cash: R(cash), slots: R(slots), quiet: R(quiet), next: R(next),
    hint: R(hint), hint2: R(morehint),
    texts: { cash: cash ? cash.textContent.trim() : null, slots: slots ? slots.textContent.trim() : null,
             quiet: quiet ? quiet.textContent.trim() : null, next: next ? next.textContent.trim() : null },
    mq: { w420: matchMedia('(max-width: 420px)').matches },
  };
}"""


def open_app(pg, url):
    pg.goto(url, wait_until="load")
    pg.wait_for_timeout(900)
    pg.evaluate("() => document.querySelector('[data-site=\"alley\"]').click()")
    pg.wait_for_timeout(300)
    pg.evaluate("() => { const c = document.querySelector('[data-chips] .chip'); if (c) c.click(); }")
    pg.wait_for_timeout(300)
    pg.evaluate("() => document.querySelector('[data-open]').click()")
    pg.wait_for_timeout(900)
    pg.evaluate("() => { const s = document.querySelector('[data-guide-skip]'); if (s) s.click(); }")
    pg.wait_for_timeout(400)


def _ed(r):
    return dict(left=r["x"], right=r["right"], top=r["y"], bottom=r["bottom"])


def metrics(d):
    """与 ios_probe.py MEASURE 同构的几何判据（输入是 rect 字典）。"""
    if not d or d.get("error"):
        return {"ok": False, "drop": True, "error": (d or {}).get("error", "no data")}
    c, s, q, b = d.get("cash"), d.get("slots"), d.get("quiet"), d.get("next")
    if not (c and s and b):
        return {"ok": False, "drop": True, "error": "三件没找齐"}
    ec, es, eq, eb = _ed(c), _ed(s), _ed(q) if q else None, _ed(b)
    btns = [eq, eb] if eq else [eb]

    def ovl(a, b2):
        return min(a["bottom"], b2["bottom"]) - max(a["top"], b2["top"])

    overlapCS = ovl(ec, es)
    overlapSB = ovl(es, eb)
    sameRowCS = overlapCS > 0 and abs(ec["top"] - es["top"]) <= 3
    stackedCols = es["top"] >= ec["bottom"] - 1 and abs(es["left"] - ec["left"]) <= 2
    blockRight = max(ec["right"], es["right"])
    blockTop = min(ec["top"], es["top"])
    blockBottom = max(ec["bottom"], es["bottom"])
    btnsSameRow = all(abs(x["top"] - btns[0]["top"]) <= 1 for x in btns) and (not eq or eq["right"] <= eb["left"] + 0.5)
    clearBtns = all(blockRight <= x["left"] + 0.5 for x in btns)
    btnsSpan = all(x["top"] <= blockTop + 6 and x["bottom"] >= blockBottom - 6 for x in btns)
    foot = _ed(d["foot"])
    inside = all(x["left"] >= foot["left"] - 0.5 and x["right"] <= foot["right"] + 0.5 and
                 x["top"] >= foot["top"] - 0.5 and x["bottom"] <= foot["bottom"] + 0.5 for x in btns)
    oneLine = all(el["sh"] <= el["ch"] + 1 for el in (c, s, b))
    noWrap = (stackedCols or sameRowCS) and btnsSameRow and clearBtns and btnsSpan and inside
    layout = "stacked-cols" if stackedCols else ("row" if sameRowCS else "other")
    # 掉行判定：noWrap 不成立（含按钮不同行 / 不在同一横带）
    return {
        "layout": layout, "overlapCS": round(overlapCS, 1), "overlapSB": round(overlapSB, 1),
        "sameRowCS": sameRowCS, "stackedCols": stackedCols, "btnsSameRow": btnsSameRow,
        "clearBtns": clearBtns, "btnsSpan": btnsSpan, "inside": inside,
        "noWrap": noWrap, "oneLine": oneLine, "ok": bool(noWrap and oneLine), "drop": not noWrap,
        "height": d["foot"]["h"],
    }


def run_width(browser, url, w, h, mutate, shots_dir):
    kw = dict(IPHONE)
    kw["viewport"] = {"width": w, "height": h}
    kw["screen"] = {"width": w, "height": h}
    ctx = browser.new_context(**kw)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    out = {"viewport": [w, h]}
    try:
        open_app(pg, url)
        if mutate in MUTATE_CSS:
            pg.add_style_tag(content=MUTATE_CSS[mutate])
        pg.evaluate(SYNTH)
        pg.wait_for_timeout(600)
        d = pg.evaluate(MEASURE)
        out["read"] = d
        out["metrics"] = metrics(d)
        if shots_dir:
            os.makedirs(shots_dir, exist_ok=True)
            pg.screenshot(path=os.path.join(shots_dir, f"dayreport-{w}x{h}.png"))
    except Exception as e:  # noqa: BLE001
        out["error"] = f"{type(e).__name__}: {e}"
        out["metrics"] = {"ok": False, "drop": True, "error": out["error"]}
    out["pageerrors"] = errs
    ctx.close()
    return out


def main():
    probe_watchdog.arm("mb68")
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4254/")
    ap.add_argument("--tag", default="after")
    ap.add_argument("--out", default=None)
    ap.add_argument("--shots", default=None, help="截图目录（每宽度一张 dayreport-<w>x<h>.png）")
    ap.add_argument("--mutate", default=None, choices=sorted(MUTATE_CSS),
                    help="消融：把两行 grid 打回旧 flex/column（必红，exit 1）")
    ap.add_argument("--only", default="", help="只跑某几个宽度（如 430,768）")
    args = ap.parse_args()

    widths = WIDTHS
    if args.only.strip():
        want = {int(x) for x in args.only.split(",") if x.strip()}
        widths = [wh for wh in WIDTHS if wh[0] in want]
    out_path = args.out or os.path.join(GAME, "data", "evidence", "mb68-2026-12-18",
                                        f"widths_{args.tag}{'_mutate-' + args.mutate if args.mutate else ''}.json")
    if not os.path.isabs(out_path):
        out_path = os.path.join(ROOT, out_path)
    shots_dir = args.shots
    if shots_dir and not os.path.isabs(shots_dir):
        shots_dir = os.path.join(ROOT, shots_dir)

    res = {"url": args.url, "tag": args.tag, "mutate": args.mutate, "engine": "webkit",
           "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "widths": {}}
    code = 0
    with sync_playwright() as pw:
        browser = pw.webkit.launch()
        for (w, h) in widths:
            row = run_width(browser, args.url, w, h, args.mutate, shots_dir)
            m = row["metrics"]
            res["widths"][f"{w}x{h}"] = row
            r0 = row.get("read") or {}
            print(f"{w}x{h}: display={r0.get('display')} layout={m.get('layout')} "
                  f"ok={m.get('ok')} drop={m.get('drop')} noWrap={m.get('noWrap')} "
                  f"overlapCS={m.get('overlapCS')} overlapSB={m.get('overlapSB')} "
                  f"btnsSameRow={m.get('btnsSameRow')} btnsSpan={m.get('btnsSpan')} "
                  f"height={m.get('height')} foot={r0.get('foot')} "
                  f"quiet={r0.get('quiet')} next={r0.get('next')} err={m.get('error') or row.get('error') or ''}")
            if row.get("pageerrors"):
                print(f"   pageerrors: {row['pageerrors']}")
                code = 2
            if not m.get("ok"):
                code = 1 if code == 0 else code
        browser.close()
    res["summary"] = {
        "total": len(widths),
        "ok": sum(1 for v in res["widths"].values() if v["metrics"].get("ok")),
        "drop": [k for k, v in res["widths"].items() if v["metrics"].get("drop")],
        "noWrapFalse": [k for k, v in res["widths"].items() if not v["metrics"].get("noWrap")],
    }
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    io.open(out_path, "w", encoding="utf-8").write(json.dumps(res, ensure_ascii=False, indent=1))
    print(f"\nSUM tag={args.tag} mutate={args.mutate} {res['summary']['ok']}/{res['summary']['total']} ok · "
          f"drop={res['summary']['drop']} → {out_path}")
    return code


if __name__ == "__main__":
    sys.exit(main())
