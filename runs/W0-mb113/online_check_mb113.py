# -*- coding: utf-8 -*-
"""MB113 online check: 上线字节与本地 dist 逐文件 sha256；fresh Chromium 真点击核对
daily V5 选牌未回归、classic 桌面味道卡 4/3 列小表 + 四维档位条 + 引导去重、
竖屏 390 引导平衡换行/无孤字/44px 按钮/账本中文词组不断词、daily 守卫。真页面，不 mock。"""
import datetime
import hashlib
import json
import os
import re
import sys
import traceback
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
BASE = os.environ.get("MB113_BASE", "http://8.134.86.249/laoyoufen/")
API_MARK = "/laoyou-api/"
DIST = ROOT / "game" / "dist"
sys.path.insert(0, str(ROOT / "tools" / "gate"))
from mb113_probe import (  # noqa: E402
    DAILY_SNAP,
    DESKTOP_SNAP,
    GUIDE_LINES_JS,
    LEDGER_SNAP,
    PORTRAIT_GUIDE,
    enter_classic,
    open_ledger,
    open_shop,
)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check_online_bytes() -> dict:
    rows = []
    stamp = str(int(datetime.datetime.now().timestamp()))
    for f in sorted(p for p in DIST.rglob("*") if p.is_file()):
        rel = f.relative_to(DIST).as_posix()
        local = f.read_bytes()
        req = urllib.request.Request(BASE + rel + "?mb113check=" + stamp, headers={"Cache-Control": "no-cache"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            online = resp.read()
            status = resp.status
        rows.append({"path": rel, "status": status, "bytes": len(local), "same": sha(local) == sha(online)})
    html = (DIST / "index.html").read_text(encoding="utf-8")
    names = re.findall(r"assets/index-[A-Za-z0-9_-]+\.(?:js|css)", html)
    js = [n for n in names if n.endswith(".js")]
    css = [n for n in names if n.endswith(".css")]
    return {
        "base": BASE,
        "rows": rows,
        "checked": len(rows),
        "same": sum(1 for r in rows if r["same"]),
        "index_names_deployed_js": bool(js) and all(any(r["path"] == n for r in rows) for n in js),
        "index_names_deployed_css": bool(css) and all(any(r["path"] == n for r in rows) for n in css),
        "local_index_assets": js + css,
    }


def hook(pg, bucket, name):
    pg.on("pageerror", lambda e: bucket["page_errors"].append({"where": name, "msg": str(e)}))

    def on_console(m):
        if m.type != "error":
            return
        loc = m.location or {}
        url = str(loc.get("url") or "")
        if API_MARK in url or API_MARK in m.text:
            return
        bucket["console_errors_non_api"].append({"where": name, "text": m.text, "url": url})

    def on_response(r):
        bucket["requests_total"] += 1
        if API_MARK in r.url:
            bucket["api_request_count"] += 1
            if not (200 <= r.status < 400):
                bucket["api_non_2xx"].append({"url": r.url, "status": r.status})
            return
        if r.status >= 400:
            bucket["bad_responses_non_api"].append({"url": r.url, "status": r.status})

    pg.on("console", on_console)
    pg.on("response", on_response)


SELECT_SNAP = """() => {
  const sh=document.querySelector('.daily-shell'), cv=document.querySelector('[data-v5-select-canvas]');
  return {act:sh?.dataset.act||null, art:sh?.dataset.art||null,
    select:cv?{ready:cv.dataset.v5Ready||'',issues:cv.dataset.v5Issues||''}:null,
    cards:document.querySelectorAll('button.daily-card[data-card-id]')?.length||0};
}"""


def btn(b):
    return bool(b) and b.get("display") != "none" and b.get("w", 0) >= 43.5 and b.get("h", 0) >= 43.5


def main() -> int:
    rec = {"probe": "mb113-online", "base": BASE, "started_at": datetime.datetime.now().isoformat(timespec="seconds")}
    print("[online] bytes check ...", flush=True)
    d = check_online_bytes()
    dist_check = d  # 后面 desktop 快照会复用变量名 d，这里先保存字节核对结果
    rec["deployed"] = {
        "checked": dist_check["checked"], "same": dist_check["same"],
        "index_names_deployed_js": dist_check["index_names_deployed_js"],
        "index_names_deployed_css": dist_check["index_names_deployed_css"],
        "local_index_assets": dist_check["local_index_assets"],
        "mismatch": [r["path"] for r in dist_check["rows"] if not r["same"]],
    }
    checks, details = {}, {}
    errs = {
        "page_errors": [], "console_errors_non_api": [], "bad_responses_non_api": [], "api_non_2xx": [],
        "api_request_count": 0, "requests_total": 0,
    }
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        rec["browser"] = f"Chromium {b.version}"

        # 1) daily V5 选牌未回归
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN")
        pg = ctx.new_page(); hook(pg, errs, "daily-select")
        pg.goto(BASE + "?mode=daily&seed=165", wait_until="load", timeout=45000)
        pg.wait_for_selector(".sitecard", timeout=35000); pg.locator('[data-site="alley"]').click()
        pg.wait_for_selector("[data-chips] .chip", timeout=10000); pg.locator("[data-chips] .chip").first.click()
        pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=20000)
        pg.locator("[data-open]").click(); pg.wait_for_selector('[data-act="flow-to-cards"]', timeout=25000)
        pg.locator('[data-act="flow-to-cards"]').click(); pg.wait_for_selector(".v5-card-hot", timeout=12000)
        pg.wait_for_function("()=>document.querySelector('[data-v5-select-canvas]')?.dataset.v5Ready==='1'", timeout=20000)
        pg.wait_for_timeout(400)
        sel = pg.evaluate(SELECT_SNAP); details["daily_select"] = sel
        pg.screenshot(path=str(OUT / "W0-online-mb113-daily-select.png"))
        checks["daily_v5_select_regression"] = (
            sel.get("act") == "cards" and sel.get("art") == "v5" and sel.get("cards", 0) >= 3
            and (sel.get("select") or {}).get("ready") == "1" and (sel.get("select") or {}).get("issues") == ""
        )
        ctx.close()

        # 2) desktop 1440x900 classic
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN")
        pg = ctx.new_page(); hook(pg, errs, "desktop-classic")
        enter_classic(pg, BASE, 11); open_shop(pg)
        pg.wait_for_selector(".guide-coach:not([hidden])", timeout=9000)
        dg = pg.evaluate(DESKTOP_SNAP); details["desktop_with_guide"] = dg
        goal, coach = dg.get("goal") or {}, dg.get("coach") or {}
        checks["desktop_guide_duplicate_hide_removed_while_coach_present"] = (
            goal.get("hideDisplay") == "none" and bool(coach.get("hide"))
            and coach["hide"].get("w", 0) >= 44 and coach["hide"].get("h", 0) >= 44
        )
        pg.screenshot(path=str(OUT / "W0-online-mb113-desktop-guide.png"))
        pg.locator(".guide-coach [data-guide-hide]").click(); pg.wait_for_timeout(350)
        d = pg.evaluate(DESKTOP_SNAP); details["desktop"] = d
        subs, econ, float_r, cook_r = d.get("subs") or {}, d.get("econ") or {}, d.get("float") or {}, d.get("cook") or {}
        fms = d.get("fms") or []
        cols_s = str(subs.get("cols") or "").split(); cols_e = str(econ.get("cols") or "").split()
        checks["desktop_taste_grid_fits_4_3_cols"] = (
            d.get("v5") == "v5" and "fm-grid" in (subs.get("cls") or "") and "fm-grid" in (econ.get("cls") or "")
            and [x.get("k") for x in fms] == ["汤", "粉", "魅", "门店", "售价", "成本", "毛利"]
            and len(cols_s) == 4 and len(cols_e) == 3
            and (subs.get("rect") or {}).get("h", 99) <= 20 and (econ.get("rect") or {}).get("h", 99) <= 20
            and subs.get("sw", 999) <= subs.get("cw", 0) + 1 and econ.get("sw", 999) <= econ.get("cw", 0) + 1
            and all(not x.get("overflow") for x in fms)
            and float_r.get("h", 999) <= 240 and float_r.get("bottom", 999) <= cook_r.get("y", 0) - 10
            and d.get("docSW", 9999) <= d.get("vw", 0) + 1
        )
        rows = d.get("rows") or []
        checks["desktop_four_tier_bars_fill_width_words_right"] = (
            len(rows) == 4 and all(
                x.get("n") == 9 and x.get("span", 0) >= 85 and x.get("cellW", 0) >= 9
                and x.get("sw", 999) <= x.get("cw", 0) + 1 and not x.get("wordOverflow")
                and x.get("gapWord", -99) >= 0 and x.get("on", 0) >= 1 and x.get("top", 0) == 1
                for x in rows
            ) and any((x.get("text") or "").startswith("味") for x in rows)
        )
        pg.screenshot(path=str(OUT / "W0-online-mb113-desktop-taste.png"))
        ctx.close()

        # 3) portrait 390x844 classic
        ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2, locale="zh-CN")
        mp = ctx.new_page(); hook(mp, errs, "portrait-classic")
        enter_classic(mp, BASE, 11); open_shop(mp)
        mp.wait_for_selector(".guide-coach:not([hidden])", timeout=9000)
        mp.screenshot(path=str(OUT / "W0-online-mb113-portrait-guide.png"))
        p = mp.evaluate(PORTRAIT_GUIDE)
        lg = mp.evaluate(GUIDE_LINES_JS, ".guide-goal:not([hidden]) .gg-text")
        lc = mp.evaluate(GUIDE_LINES_JS, ".guide-coach:not([hidden]) .gc-text")
        details["portrait_guide"] = {"geom": p, "goalLines": lg, "coachLines": lc}
        pg0, pc0 = p.get("goal") or {}, p.get("coach") or {}
        gr, cr = pg0.get("rect") or {}, pc0.get("rect") or {}
        checks["portrait_guide_single_line_balanced_no_orphan_touch44"] = (
            p.get("v5") == "v5" and p.get("stage") == "portrait" and pg0.get("hidden") is False
            and (pg0.get("hide") or {}).get("display") == "none"
            and lg and lg.get("count") == 1 and lc and lc.get("count") == 2
            and lc.get("lastLen", 0) >= 8 and lc.get("firstLen", 0) >= 8
            and btn(pg0.get("cta")) and btn(pc0.get("hide")) and btn(pc0.get("skip"))
            and gr.get("h", 999) <= 68 and cr.get("h", 999) <= 104
            and gr.get("bottom", 9999) <= cr.get("y", 0) + 1
            and cr.get("bottom", 9999) <= 844 and gr.get("y", 0) >= 0
            and p.get("docSW", 9999) <= p.get("vw", 0) + 1
        )
        mp.locator(".guide-coach [data-guide-hide]").click(); mp.wait_for_timeout(300)
        open_ledger(mp)
        mp.screenshot(path=str(OUT / "W0-online-mb113-portrait-ledger.png"))
        led = mp.evaluate(LEDGER_SNAP); details["portrait_ledger"] = led
        hits = led.get("hits") or {}
        checks["portrait_ledger_cjk_phrases_not_split"] = (
            led.get("found") is True and led.get("wordBreak") == "keep-all"
            and hits.get("比赛奖金", 0) >= 1 and hits.get("堂食", 0) >= 1
            and len(led.get("split") or []) == 0 and len(led.get("bad") or []) == 0
            and led.get("sw", 9999) <= led.get("cw", 0) + 1
            and led.get("docSW", 9999) <= led.get("vw", 0) + 1
        )
        ctx.close()

        # 4) daily guard
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN")
        dp = ctx.new_page(); hook(dp, errs, "daily-guard")
        dp.goto(BASE + "?mode=daily&seed=11", wait_until="load", timeout=45000)
        dp.wait_for_timeout(1800)
        dl = dp.evaluate(DAILY_SNAP); details["daily_guard"] = dl
        checks["daily_guard_polish_not_applied"] = (
            dl.get("skin") != "v5" and dl.get("fmGrid", 1) == 0 and dl.get("fmCount", 1) == 0
        )
        ctx.close()
        b.close()

    rec["checks"] = checks
    rec["details"] = details
    for k in ("page_errors", "console_errors_non_api", "bad_responses_non_api", "api_non_2xx", "api_request_count", "requests_total"):
        rec[k] = errs[k]
    rec["finished_at"] = datetime.datetime.now().isoformat(timespec="seconds")
    rec["ok"] = bool(
        dist_check["checked"] > 0 and dist_check["same"] == dist_check["checked"]
        and dist_check["index_names_deployed_js"] and dist_check["index_names_deployed_css"]
        and checks and all(checks.values()) and not rec["page_errors"] and not rec["console_errors_non_api"]
        and not rec["bad_responses_non_api"] and not rec["api_non_2xx"]
    )
    with open(OUT / "W0-online-mb113.json", "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=2)
    print(json.dumps({
        "ok": rec["ok"], "browser": rec["browser"], "started_at": rec["started_at"], "finished_at": rec["finished_at"],
        "deployed": rec["deployed"], "checks": checks, "page_errors": rec["page_errors"],
        "console_errors_non_api": rec["console_errors_non_api"], "bad_responses_non_api": rec["bad_responses_non_api"],
        "api_non_2xx": rec["api_non_2xx"], "api_request_count": rec["api_request_count"],
        "requests_total": rec["requests_total"],
    }, ensure_ascii=False, indent=1), flush=True)
    return 0 if rec["ok"] else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        traceback.print_exc()
        print("W0_ONLINE_FAIL:", repr(e))
        sys.exit(3)
