# -*- coding: utf-8 -*-
"""MB113′ 真界面探针：V5 全链路可读性打磨（纯视觉层）。

真 Chromium、真构建产物、真状态；不 mock、不改 state。
  d01 桌面 · 味道卡 4 列 / 3 列小表：单行、无溢出、卡高收紧且不与灶台卡重叠
  d02 桌面 · 四维九档条吃满余宽、选中档高亮、词牌右对齐不溢出
  d03 桌面 · 教练卡在场时目标条不再重复第二个「先关掉」，教练自己的关闭键与主按钮仍在
  p01 竖屏 · 引导目标条单行、单个关闭键；教练文字 2 行且尾行不是孤零零的数字
  p02 竖屏 · 教练 / 目标条按钮触控尺寸 ≥44、上下不重叠、页宽无横溢
  p03 竖屏 · 账本中文短语不断开（「比赛奖金」等不拆行），页宽无横溢
  n01 daily 不命中：非 V5，无 fm-grid，味道卡仍是完整句子
  z   页面 / 非 API 控制台 / 非 API HTTP 无错
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_URL = "http://localhost:4281/"
DEFAULT_OUT = ROOT / "game" / "data" / "evidence" / "mb113-2027-01-01" / "mb113-probe.json"

DESKTOP_SNAP = r"""() => {
  const r = (el) => { if (!el) return null; const b = el.getBoundingClientRect(); return {x:+b.x.toFixed(1), y:+b.y.toFixed(1), w:+b.width.toFixed(1), h:+b.height.toFixed(1), right:+b.right.toFixed(1), bottom:+b.bottom.toFixed(1)}; };
  const cs = (el) => el ? getComputedStyle(el) : null;
  const float = document.querySelector('#hud > #float');
  const cook = document.querySelector('#hud > #cook');
  const subs = document.querySelector('#hud > #float [data-subs]');
  const econ = document.querySelector('#hud > #float [data-econ]');
  const t2 = (el) => el ? {cls:el.className, rect:r(el), sw:el.scrollWidth, cw:el.clientWidth, sh:el.scrollHeight, ch:el.clientHeight, display:cs(el).display, cols:cs(el).gridTemplateColumns, fontSize:cs(el).fontSize, lineHeight:cs(el).lineHeight, text:el.innerText.trim()} : null;
  const fms = [...document.querySelectorAll('#hud > #float .fm')].map(e => ({k:e.querySelector('.fm-k')?.innerText, v:e.querySelector('b')?.innerText, rect:r(e), sw:e.scrollWidth, cw:e.clientWidth, overflow:e.scrollWidth > e.clientWidth + 1}));
  const rows = [...document.querySelectorAll('#hud > #float .trow')].map(e => {
    const cells = [...e.querySelectorAll('.tcells i')];
    const word = e.querySelector('.tword');
    const cr = cells.map(c => r(c));
    const wr = r(word);
    return {text:e.innerText.trim(), rect:r(e), sw:e.scrollWidth, cw:e.clientWidth, n:cells.length, firstW:cr[0]?.w, lastW:cr[cr.length-1]?.w, cellW:cr[0]?.w, span:cr.length ? +(cr[cr.length-1].right - cr[0].x).toFixed(1) : null, on:cells.filter(c => c.classList.contains('on')).length, top:cells.filter(c => c.classList.contains('top')).length, word:wr, wordOverflow:!!word && word.scrollWidth > word.clientWidth + 1, gapWord:wr ? +(wr.x - cr[cr.length-1].right).toFixed(1) : null};
  });
  const goal = document.querySelector('#hud .guide-goal');
  const gx = goal?.querySelector('.gg-x[data-guide-hide]');
  const gc = document.querySelector('#hud .guide-coach:not([hidden])');
  return {
    v5: document.documentElement.dataset.classicSkin || null, stage: document.documentElement.dataset.stage || null,
    float: r(float), cook: r(cook), floatHeight:+((float?.getBoundingClientRect().height)||0).toFixed(1),
    subs:t2(subs), econ:t2(econ), fms, rows,
    goal: goal ? {hidden:goal.hidden, rect:r(goal), hideDisplay:gx ? cs(gx).display : null, hideHidden:gx ? gx.hidden : null, cta:r(goal.querySelector('.gg-cta'))} : null,
    coach: gc ? {rect:r(gc), hide:r(gc.querySelector('[data-guide-hide]')), skip:r(gc.querySelector('[data-guide-skip]'))} : null,
    docSW:document.documentElement.scrollWidth, vw:innerWidth
  };
}"""

GUIDE_LINES_JS = r"""(sel) => {
  const el = document.querySelector(sel);
  if (!el) return null;
  const lines = new Map();
  const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = walker.nextNode())) {
    for (let i = 0; i < n.nodeValue.length; i++) {
      const r = document.createRange(); r.setStart(n, i); r.setEnd(n, i + 1);
      const b = r.getBoundingClientRect();
      if (b.width <= 0) continue;
      const key = Math.round(b.top / 4);
      if (!lines.has(key)) lines.set(key, {top:b.top, text:""});
      lines.get(key).text += n.nodeValue[i];
    }
  }
  const ls = [...lines.values()].sort((a,b) => a.top - b.top).map(x => x.text.trim());
  return {count:ls.length, lines:ls, lastLen:ls[ls.length-1]?.length || 0, firstLen:ls[0]?.length || 0, rect:(() => { const b=el.getBoundingClientRect(); return {w:+b.width.toFixed(1),h:+b.height.toFixed(1)}; })(), fontSize:getComputedStyle(el).fontSize, lineHeight:getComputedStyle(el).lineHeight};
}"""

PORTRAIT_GUIDE = r"""() => {
  const r = (el) => { if (!el) return null; const b = el.getBoundingClientRect(); return {x:+b.x.toFixed(1), y:+b.y.toFixed(1), w:+b.width.toFixed(1), h:+b.height.toFixed(1), right:+b.right.toFixed(1), bottom:+b.bottom.toFixed(1)}; };
  const cs = (el) => el ? getComputedStyle(el) : null;
  const goal = document.querySelector('#hud .guide-goal');
  const gx = goal?.querySelector('.gg-x[data-guide-hide]');
  const gc = document.querySelector('#hud .guide-coach:not([hidden])');
  const rectBtn = (el) => { const b = r(el); return b ? {...b, display:el?cs(el).display:null} : null; };
  return {
    v5: document.documentElement.dataset.classicSkin || null, stage: document.documentElement.dataset.stage || null,
    goal: goal ? {hidden:goal.hidden, rect:r(goal), hide:rectBtn(gx), cta:rectBtn(goal.querySelector('.gg-cta')), skip:rectBtn(goal.querySelector('.gg-skip')), pad:cs(goal).padding} : null,
    coach: gc ? {rect:r(gc), hide:rectBtn(gc.querySelector('[data-guide-hide]')), skip:rectBtn(gc.querySelector('[data-guide-skip]')), pad:cs(gc).padding} : null,
    docSW:document.documentElement.scrollWidth, vw:innerWidth
  };
}"""

LEDGER_SNAP = r"""() => {
  const r = (el) => { if (!el) return null; const b = el.getBoundingClientRect(); return {x:+b.x.toFixed(1), y:+b.y.toFixed(1), w:+b.width.toFixed(1), h:+b.height.toFixed(1), right:+b.right.toFixed(1), bottom:+b.bottom.toFixed(1)}; };
  const pane = document.querySelector('#hud .modal:not([hidden]) .pane[data-pane="ledger"]');
  if (!pane) return {found:false};
  const cs = getComputedStyle(pane);
  const terms = ['比赛奖金', '堂食', '分店营收', '打包净', '零售净', '事件红包', '顾客回礼', '房租', '工资', '月底打烊'];
  const split = [], hits = {};
  const walker = document.createTreeWalker(pane, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = walker.nextNode())) {
    const text = n.nodeValue || '';
    for (const term of terms) {
      let from = 0, at;
      while ((at = text.indexOf(term, from)) >= 0) {
        hits[term] = (hits[term] || 0) + 1;
        const a = document.createRange(); a.setStart(n, at); a.setEnd(n, at + 1);
        const b = document.createRange(); b.setStart(n, at + term.length - 1); b.setEnd(n, at + term.length);
        const ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect();
        if (ra.width > 0 && rb.width > 0 && Math.abs(ra.top - rb.top) > 3) split.push({term, top1:+ra.top.toFixed(1), top2:+rb.top.toFixed(1)});
        from = at + term.length;
      }
    }
  }
  // 真实越出 pane 右边界的文字行
  const pr = pane.getBoundingClientRect(); const bad = [];
  const w2 = document.createTreeWalker(pane, NodeFilter.SHOW_TEXT);
  while ((n = w2.nextNode())) {
    if (!n.nodeValue.trim()) continue;
    const rg = document.createRange(); rg.selectNodeContents(n);
    for (const b of rg.getClientRects()) if (b.width > 0 && b.right > pr.right + 1) { bad.push({right:+b.right.toFixed(1), paneRight:+pr.right.toFixed(1), text:n.nodeValue.trim().slice(0,36)}); break; }
  }
  return {found:true, rect:r(pane), sw:pane.scrollWidth, cw:pane.clientWidth, wordBreak:cs.wordBreak, overflowWrap:cs.overflowWrap, split, hits, bad:bad.slice(0,6), text:(pane.innerText||'').slice(0,900), docSW:document.documentElement.scrollWidth, vw:innerWidth};
}"""

DAILY_SNAP = r"""() => {
  const sub = document.querySelector('[data-subs]'); const ec = document.querySelector('[data-econ]');
  return {skin:document.documentElement.dataset.classicSkin || null, hasHud:!!document.querySelector('#hud'), subFound:!!sub, econFound:!!ec, fmGrid:document.querySelectorAll('#hud > #float .fm-grid').length, fmCount:document.querySelectorAll('#hud .fm').length, subClass:sub?sub.className:null, subText:sub?sub.innerText.trim():null, econText:ec?ec.innerText.trim():null, app:!!document.querySelector('.sitecard, [data-site], #game')};
}"""


def enter_classic(pg, base: str, seed: int = 11) -> None:
    pg.goto(f"{base.rstrip('/')}/?mode=classic&seed={seed}", wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    pg.locator('[data-site="alley"]').click()
    pg.wait_for_selector("[data-chips] .chip", timeout=8000)
    pg.locator("[data-chips] .chip").first.click()
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)


def open_shop(pg) -> None:
    pg.locator("[data-open]").click()
    pg.wait_for_function("()=>!document.querySelector('.sitecard')", timeout=15000)
    pg.wait_for_selector("#game canvas", state="attached", timeout=20000)
    pg.wait_for_timeout(900)


def open_ledger(pg) -> None:
    pg.locator('#bottombar [data-tab="recipe"]').click()
    pg.wait_for_selector("#hud .modal .modalbox", state="visible", timeout=12000)
    pg.wait_for_timeout(600)
    pg.locator('#hud .modal:not([hidden]) [data-tab2="ledger"]').click()
    pg.wait_for_timeout(550)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--shots", default="")
    ap.add_argument("--seed", type=int, default=11)
    args = ap.parse_args()
    base = args.url.rstrip("/")
    out_path = Path(args.out); out_path.parent.mkdir(parents=True, exist_ok=True)
    shots = Path(args.shots) if args.shots else out_path.parent / "mb113-shots"
    shots.mkdir(parents=True, exist_ok=True)
    checks = []
    errors = []
    detail = {}

    def add(cid: str, ok: bool, d) -> None:
        checks.append({"id": cid, "ok": bool(ok), "detail": d})

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)

        # ───────── 桌面 ─────────
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errors.append({"kind": "pageerror", "text": str(e)[:300]}))
        pg.on("console", lambda m: errors.append({"kind": "console", "text": m.text[:300]}) if m.type == "error" and "/laoyou-api/" not in (m.location or {}).get("url", "") else None)
        pg.on("response", lambda r: errors.append({"kind": "http", "status": r.status, "url": r.url}) if r.status >= 400 and "/laoyou-api/" not in r.url else None)
        enter_classic(pg, base, args.seed); open_shop(pg)
        pg.screenshot(path=str(shots / "mb113-desktop-guide.png"))
        # 引导在场时的桌面目标条：重复关闭键应隐藏（教练键仍在）
        dg = pg.evaluate(DESKTOP_SNAP); detail["desktop_open"] = dg
        goal_dup_hidden = (dg.get("goal") or {}).get("hideDisplay") == "none" and (dg.get("coach") or {}).get("hide") and dg["coach"]["hide"]["w"] >= 44 and dg["coach"]["hide"]["h"] >= 44
        # 关掉教练卡，进入干净主界面
        pg.locator(".guide-coach [data-guide-hide]").click(); pg.wait_for_timeout(350)
        pg.screenshot(path=str(shots / "mb113-desktop-float.png"))
        d = pg.evaluate(DESKTOP_SNAP); detail["desktop"] = d
        subs, econ, float_r, cook_r = d.get("subs") or {}, d.get("econ") or {}, d.get("float") or {}, d.get("cook") or {}
        fms = d.get("fms") or []
        labels = [x.get("k") for x in fms]
        vals_ok = all(isinstance(x.get("v"), str) and any(ch.isdigit() for ch in x["v"]) for x in fms)
        cols_s = str(subs.get("cols") or "").split(); cols_e = str(econ.get("cols") or "").split()
        ok_d1 = (
            d.get("v5") == "v5" and subs.get("cls", "").find("fm-grid") >= 0 and econ.get("cls", "").find("fm-grid") >= 0
            and labels == ["汤", "粉", "魅", "门店", "售价", "成本", "毛利"] and vals_ok
            and len(cols_s) == 4 and len(cols_e) == 3
            and (subs.get("rect") or {}).get("h", 99) <= 20 and (econ.get("rect") or {}).get("h", 99) <= 20
            and subs.get("sw", 999) <= subs.get("cw", 0) + 1 and econ.get("sw", 999) <= econ.get("cw", 0) + 1
            and all(not x.get("overflow") for x in fms)
            and float_r.get("h", 999) <= 240 and float_r.get("bottom", 999) <= cook_r.get("y", 0) - 10
            and (d.get("docSW", 9999) <= d.get("vw", 0) + 1)
        )
        add("d01_taste_card_single_row_grid_fits", ok_d1, {"float": float_r, "cookTop": cook_r.get("y"), "floatH": round(float_r.get("h", 0), 1), "subs": [subs.get("rect"), subs.get("sw"), subs.get("cw"), subs.get("cols")], "econ": [econ.get("rect"), econ.get("sw"), econ.get("cw"), econ.get("cols")], "labels": labels, "fmOverflow": [x for x in fms if x.get("overflow")]})
        rows = d.get("rows") or []
        ok_d2 = (
            len(rows) == 4 and all(x.get("n") == 9 and x.get("span", 0) >= 85 and x.get("cellW", 0) >= 9 for x in rows)
            and all(x.get("sw", 999) <= x.get("cw", 0) + 1 and not x.get("wordOverflow") and x.get("gapWord", -99) >= 0 for x in rows)
            and all(x.get("on", 0) >= 1 and x.get("top", 0) == 1 for x in rows)
            and any(x.get("text", "").startswith("味") for x in rows)
        )
        add("d02_tier_bars_fill_width_and_words_right_aligned", ok_d2, [{"text": x.get("text"), "n": x.get("n"), "cellW": x.get("cellW"), "span": x.get("span"), "on": x.get("on"), "top": x.get("top"), "word": x.get("word"), "gapWord": x.get("gapWord"), "sw": x.get("sw"), "cw": x.get("cw")} for x in rows])
        # 只做视觉去重：DOM 上按钮仍存在、hidden=false，但 computed display 为 none（不在 Tab 序/无障碍树）。
        ok_d3 = bool(goal_dup_hidden)
        add("d03_guide_duplicate_hide_removed_while_coach_present", ok_d3, {"goalHideDisplay": (dg.get("goal") or {}).get("hideDisplay"), "goalHideHidden": (dg.get("goal") or {}).get("hideHidden"), "coachHide": (dg.get("coach") or {}).get("hide")})
        ctx.close()

        # ───────── 竖屏 390×844 ─────────
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2)
        mp = ctx.new_page()
        mp.on("pageerror", lambda e: errors.append({"kind": "pageerror-mobile", "text": str(e)[:300]}))
        mp.on("console", lambda m: errors.append({"kind": "console-mobile", "text": m.text[:300]}) if m.type == "error" and "/laoyou-api/" not in (m.location or {}).get("url", "") else None)
        mp.on("response", lambda r: errors.append({"kind": "http-mobile", "status": r.status, "url": r.url}) if r.status >= 400 and "/laoyou-api/" not in r.url else None)
        enter_classic(mp, base, args.seed); open_shop(mp)
        mp.wait_for_selector(".guide-coach:not([hidden])", timeout=8000)
        mp.screenshot(path=str(shots / "mb113-portrait-guide.png"))
        p = mp.evaluate(PORTRAIT_GUIDE); lines_gc = mp.evaluate(GUIDE_LINES_JS, ".guide-coach:not([hidden]) .gc-text"); lines_gg = mp.evaluate(GUIDE_LINES_JS, ".guide-goal:not([hidden]) .gg-text")
        detail["portrait_guide"] = {"geom": p, "goalLines": lines_gg, "coachLines": lines_gc}
        goal, coach = p.get("goal") or {}, p.get("coach") or {}
        gr, cr = goal.get("rect") or {}, coach.get("rect") or {}
        ok_p1 = (
            p.get("v5") == "v5" and p.get("stage") == "portrait" and goal.get("hidden") is False
            and (goal.get("hide") or {}).get("display") == "none"
            and lines_gg is not None and lines_gg.get("count") == 1
            and lines_gc is not None and lines_gc.get("count") == 2 and lines_gc.get("lastLen", 0) >= 8
            and lines_gc.get("firstLen", 0) >= 8
        )
        add("p01_guide_goal_single_line_coach_no_orphan", ok_p1, {"goalLines": lines_gg, "coachLines": lines_gc, "goalHide": goal.get("hide"), "goalText": lines_gg and "".join(lines_gg.get("lines", []))[:80]})
        btn = lambda b: bool(b) and b.get("display") != "none" and b.get("w", 0) >= 43.5 and b.get("h", 0) >= 43.5
        ok_p2 = (
            btn(goal.get("cta")) and btn(coach.get("hide")) and btn(coach.get("skip"))
            and gr.get("h", 999) <= 68 and cr.get("h", 999) <= 104
            and gr.get("bottom", 9999) <= cr.get("y", 0) + 1
            and cr.get("bottom", 9999) <= 844 and gr.get("y", 0) >= 0
            and p.get("docSW", 9999) <= p.get("vw", 0) + 1
        )
        add("p02_guide_touch_buttons_44_no_overlap_no_overflow", ok_p2, {"goal": {"rect": gr, "cta": goal.get("cta")}, "coach": {"rect": cr, "hide": coach.get("hide"), "skip": coach.get("skip")}, "docSW": p.get("docSW"), "vw": p.get("vw")})
        # 关掉引导，打开账本
        mp.locator(".guide-coach [data-guide-hide]").click(); mp.wait_for_timeout(300)
        open_ledger(mp)
        mp.screenshot(path=str(shots / "mb113-portrait-ledger.png"))
        lg = mp.evaluate(LEDGER_SNAP); detail["portrait_ledger"] = lg
        hits = lg.get("hits") or {}
        ok_p3 = (
            lg.get("found") is True and lg.get("wordBreak") == "keep-all"
            and hits.get("比赛奖金", 0) >= 1 and hits.get("堂食", 0) >= 1
            and len(lg.get("split") or []) == 0 and len(lg.get("bad") or []) == 0
            and lg.get("sw", 9999) <= lg.get("cw", 0) + 1
            and lg.get("docSW", 9999) <= lg.get("vw", 0) + 1
        )
        add("p03_ledger_cjk_phrases_not_split_mid_word", ok_p3, {"wordBreak": lg.get("wordBreak"), "hits": hits, "split": lg.get("split"), "bad": lg.get("bad"), "sw": lg.get("sw"), "cw": lg.get("cw"), "docSW": lg.get("docSW"), "vw": lg.get("vw")})
        ctx.close()

        # ───────── 平板 768×1024：窄版左栏也不溢出 ─────────
        ctx = browser.new_context(viewport={"width": 768, "height": 1024}, is_mobile=True, has_touch=True, device_scale_factor=2)
        tp = ctx.new_page()
        tp.on("pageerror", lambda e: errors.append({"kind": "pageerror-tablet", "text": str(e)[:300]}))
        enter_classic(tp, base, args.seed); open_shop(tp)
        if tp.locator(".guide-coach [data-guide-hide]").count() > 0 and tp.locator(".guide-coach [data-guide-hide]").is_visible():
            tp.locator(".guide-coach [data-guide-hide]").click(); tp.wait_for_timeout(300)
        tp.screenshot(path=str(shots / "mb113-tablet-float.png"))
        tt = tp.evaluate(DESKTOP_SNAP); detail["tablet"] = tt
        tf = tt.get("fms") or []
        tr = tt.get("rows") or []
        ok_t1 = (
            tt.get("v5") == "v5" and (tt.get("subs") or {}).get("cls", "").find("fm-grid") >= 0
            and len(tf) == 7 and all(not x.get("overflow") for x in tf)
            and len(tr) == 4 and all(x.get("sw", 999) <= x.get("cw", 0) + 1 and not x.get("wordOverflow") for x in tr)
            and (tt.get("subs") or {}).get("sw", 999) <= (tt.get("subs") or {}).get("cw", 0) + 1
            and (tt.get("econ") or {}).get("sw", 999) <= (tt.get("econ") or {}).get("cw", 0) + 1
            and tt.get("docSW", 9999) <= tt.get("vw", 0) + 1
        )
        add("t01_tablet_768_grid_fits_no_overflow", ok_t1, {"subs": [tt.get("subs", {}).get("sw"), tt.get("subs", {}).get("cw")], "econ": [tt.get("econ", {}).get("sw"), tt.get("econ", {}).get("cw")], "fm": [{"t": x.get("k"), "sw": x.get("sw"), "cw": x.get("cw"), "overflow": x.get("overflow")} for x in tf], "rows": [{"sw": x.get("sw"), "cw": x.get("cw")} for x in tr], "docSW": tt.get("docSW"), "vw": tt.get("vw")})
        ctx.close()

        # ───────── daily 守卫 ─────────
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        dp = ctx.new_page()
        dp.on("pageerror", lambda e: errors.append({"kind": "pageerror-daily", "text": str(e)[:300]}))
        dp.goto(f"{base}/?mode=daily&seed={args.seed}", wait_until="load", timeout=30000)
        dp.wait_for_timeout(1800)
        dl = dp.evaluate(DAILY_SNAP); detail["daily"] = dl
        # daily 在开张/选铺阶段尚未建 classic 的 #hud 味道卡：此时 [data-subs] 不存在是正常的；
        # 只要非 V5、没有任何 fm-grid/.fm 节点即可证明打磨层未命中。若 daily 后续建出 HUD，也必须仍是纯文本。
        daily_plain = True
        if dl.get("subFound"):
            daily_plain = "fm-grid" not in (dl.get("subClass") or "") and "汤" in (dl.get("subText") or "") and "售价" in (dl.get("econText") or "")
        ok_n1 = (
            dl.get("skin") != "v5" and dl.get("fmGrid", 1) == 0 and dl.get("fmCount", 1) == 0 and daily_plain
        )
        add("n01_daily_not_affected_stays_plain_sentence", ok_n1, dl)
        ctx.close()
        browser.close()

    add("z_no_page_or_nonapi_errors", len(errors) == 0, errors)
    ok = all(c["ok"] for c in checks)
    payload = {"probe": "mb113", "at": __import__("datetime").datetime.now().isoformat(timespec="seconds"), "url": base + "/", "ok": ok, "checks": checks, "errors": errors, "detail": detail}
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[MB113] wrote {out_path}")
    for c in checks:
        print(("PASS " if c["ok"] else "FAIL ") + c["id"] + " " + json.dumps(c["detail"], ensure_ascii=False)[:600])
    print(f"RESULT ok={ok} checks={sum(1 for c in checks if c['ok'])}/{len(checks)} errors={len(errors)}")
    if errors:
        print("ERRORS " + json.dumps(errors, ensure_ascii=False)[:1200])
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
