# -*- coding: utf-8 -*-
"""MB83' 探针：决策牌库 12 张（选牌幕四行 / 牌库一览置灰 / 不可用牌不进三选 / 选牌跑完一天）。

用法：
  python -X utf8 tools/gate/mb83_probe.py --url http://localhost:4254/
  python -X utf8 tools/gate/mb83_probe.py --url http://localhost:4253/ --mutate pick
  python -X utf8 tools/gate/mb83_probe.py --url http://localhost:4253/ --mutate stake

--mutate 会临时改 game/src/flow/cards.ts（需要 dev server 热更），跑完立刻还原字节。
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import traceback
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
EVID = GAME / "data" / "evidence" / "mb83-2026-12-21"
CARDS_TS = GAME / "src" / "flow" / "cards.ts"
sys.path.insert(0, str(HERE))
import probe_watchdog  # noqa: E402

DEFAULT_URL = "http://localhost:4254/"
SPEED = 900
MOBILE = [(360, 800), (390, 844)]
DESKTOP = [(1440, 900)]
ROWS: list[dict] = []
CHECKS: dict[str, list[tuple[str, bool]]] = {}
PAGE_ERRORS: list[str] = []
CONSOLE_ERRORS: list[str] = []
CONSOLE_ALLOWED: list[str] = []
ORDER = [
    "a_deck", "b_cards", "c_lines", "d_layout", "e_hit", "f_locked",
    "g_back", "h_pick_run", "i_small", "j_desktop", "k_console", "m_tree",
]

CARDS_JS = r"""
() => {
  const root = document.querySelector('[data-flow="daily"]');
  if (!root) return {missing: true};
  const R = (e) => { const r = e.getBoundingClientRect(); return {x:+r.x.toFixed(1), y:+r.y.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1), top:+r.top.toFixed(1), bottom:+r.bottom.toFixed(1), right:+r.right.toFixed(1)}; };
  const vis = (e) => { if (!e) return false; const c = getComputedStyle(e), r = e.getBoundingClientRect(); return c.display !== 'none' && c.visibility !== 'hidden' && +c.opacity > 0.05 && r.width > 0 && r.height > 0; };
  const slots = ['data-card-name', 'data-card-do', 'data-card-stake', 'data-card-why'];
  const cards = Array.from(root.querySelectorAll('button[data-card-id]')).map((b) => {
    const r = b.getBoundingClientRect();
    const hit = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
    const texts = {}; const clipped = []; const fonts = {};
    for (const s of slots) {
      const e = b.querySelector('[' + s + ']');
      texts[s] = e ? (e.innerText || '').trim() : '';
      fonts[s] = e ? parseFloat(getComputedStyle(e).fontSize) : 0;
      if (e && (e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1)) clipped.push(s);
      if (!vis(e)) clipped.push('invisible:' + s);
    }
    return {id: b.dataset.cardId, act: b.dataset.act, rect: R(b), hit: !!hit && (hit === b || b.contains(hit)),
      texts, fonts, clipped, stakeColor: (() => { const e = b.querySelector('[data-card-stake]'); return e ? getComputedStyle(e).color : ''; })()};
  });
  let minFont = 999;
  for (const e of Array.from(root.querySelectorAll('*')).filter(vis)) {
    if (Array.from(e.childNodes).some((n) => n.nodeType === 3 && (n.textContent || '').trim())) {
      minFont = Math.min(minFont, parseFloat(getComputedStyle(e).fontSize));
    }
  }
  const back = root.querySelector('[data-flow-cta="back-morning"]');
  const backR = back ? R(back) : null;
  return {act: root.dataset.act, cards, minFont, back: backR,
    vw: innerWidth, vh: innerHeight, docSW: document.documentElement.scrollWidth,
    rootSW: root.scrollWidth, rootCW: root.clientWidth,
    deckEntry: !!root.querySelector('[data-flow-cta="deck"]')};
}
"""

DECK_JS = r"""
() => {
  const root = document.querySelector('[data-flow="daily"]');
  if (!root) return {missing: true};
  const R = (e) => { const r = e.getBoundingClientRect(); return {x:+r.x.toFixed(1), y:+r.y.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1)}; };
  const rows = Array.from(root.querySelectorAll('[data-deck-card]')).map((e) => {
    const txt = (s) => { const x = e.querySelector(s); return x ? (x.innerText || '').trim() : ''; };
    const clipped = [];
    for (const s of ['data-deck-name', 'data-deck-state', 'data-deck-do', 'data-deck-stake', 'data-deck-lock']) {
      const x = e.querySelector('[' + s + ']');
      if (x && (x.scrollWidth > x.clientWidth + 1 || x.scrollHeight > x.clientHeight + 1)) clipped.push(s);
    }
    return {id: e.dataset.deckCard, avail: e.dataset.deckAvail, kind: e.dataset.deckKind,
      locked: e.getAttribute('data-card-locked'), ariaDisabled: e.getAttribute('aria-disabled'),
      name: txt('[data-deck-name]'), state: txt('[data-deck-state]'), do: txt('[data-deck-do]'),
      stake: txt('[data-deck-stake]'), lock: txt('[data-deck-lock]'), clipped,
      hasAct: e.hasAttribute('data-act') || e.tagName === 'BUTTON' || !!e.querySelector('button, a[href]'), tag: e.tagName, rect: R(e)};
  });
  const back = root.querySelector('[data-flow-cta="deck-back"]');
  return {act: root.dataset.act, view: !!root.querySelector('[data-flow-act="deck"]'), rows,
    back: back ? R(back) : null, vw: innerWidth, vh: innerHeight, docSW: document.documentElement.scrollWidth};
}
"""


def add(name: str, ok: bool, detail: str) -> None:
    CHECKS.setdefault(name, []).append((detail, bool(ok)))


def flush_checks() -> bool:
    all_ok = True
    for name in ORDER:
        if name in ("k_console", "m_tree"):
            continue
        items = CHECKS.get(name, [])
        bad = [d for d, ok in items if not ok]
        ok = bool(items) and not bad
        detail = f"{len(items)}/{len(items)} ok" if ok else f"red {len(bad)}/{len(items)}: " + " | ".join(bad)[:900]
        ROWS.append({"name": name, "ok": ok, "detail": detail})
        print(("PASS " if ok else "FAIL ") + name + " · " + detail, flush=True)
        all_ok = all_ok and ok
    return all_ok


def url_with(base: str, **updates: str) -> str:
    u = urlsplit(base if base.endswith("/") else base + "/")
    q = dict(parse_qsl(u.query, keep_blank_values=True))
    for k, v in updates.items():
        if v == "":
            q.pop(k, None)
        else:
            q[k] = v
    return urlunsplit((u.scheme, u.netloc, u.path, urlencode(q), u.fragment))


def new_page(browser, w: int, h: int, mobile: bool):
    ctx = browser.new_context(
        viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile,
        device_scale_factor=1, locale="zh-CN",
    )
    pg = ctx.new_page()

    def on_err(err) -> None:
        PAGE_ERRORS.append(str(err))

    def on_console(msg) -> None:
        if msg.type != "error":
            return
        loc = ""
        try:
            loc = str(msg.location.get("url") or "")
        except Exception:
            pass
        text = msg.text
        if "/laoyou-api/" in loc or "/laoyou-api/" in text:
            CONSOLE_ALLOWED.append((loc + " " + text)[:300])
        else:
            CONSOLE_ERRORS.append((loc + " " + text)[:500])

    pg.on("pageerror", on_err)
    pg.on("console", on_console)
    return ctx, pg


def js_click(pg, sel: str) -> bool:
    return bool(pg.evaluate("(s)=>{const e=document.querySelector(s); if(!e)return false; e.click(); return true;}", sel))


def tap_sel(pg, sel: str, mobile: bool) -> None:
    el = pg.locator(sel).first
    el.wait_for(state="visible", timeout=8000)
    el.scroll_into_view_if_needed(timeout=4000)
    box = el.bounding_box(timeout=5000)
    if not box:
        raise RuntimeError("no box " + sel)
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    if mobile:
        pg.touchscreen.tap(x, y)
    else:
        pg.mouse.click(x, y)


def wait_act(pg, act: str, timeout: int = 8000) -> None:
    pg.wait_for_function(
        "(a)=>{const r=document.querySelector('[data-flow=\"daily\"]');return !!r&&r.dataset.act===a&&!!document.querySelector('[data-flow-act=\"'+a+'\"]')}",
        arg=act, timeout=timeout,
    )


def enter_daily(pg, url: str, mobile: bool) -> None:
    pg.goto(url, wait_until="load", timeout=30000)
    pg.wait_for_selector(".sitecard", timeout=25000)
    js_click(pg, '[data-site="alley"]')
    pg.wait_for_timeout(220)
    js_click(pg, "[data-chips] .chip")
    pg.wait_for_timeout(220)
    pg.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=10000)
    tap_sel(pg, "[data-open]", mobile)
    pg.wait_for_selector('[data-flow="daily"]', timeout=15000)
    wait_act(pg, "morning")
    pg.wait_for_timeout(250)


def to_cards(pg, mobile: bool) -> None:
    tap_sel(pg, '[data-flow-cta="to-cards"]', mobile)
    wait_act(pg, "cards")
    pg.wait_for_timeout(250)


def check_cards(pg, label: str, shot: str | None = None) -> dict:
    d = pg.evaluate(CARDS_JS)
    cards = d.get("cards", [])
    ids = [c["id"] for c in cards]
    add("b_cards", len(cards) == 3 and len(set(ids)) == 3, f"{label} 三张牌 ids={ids}")
    add("b_cards", all(c.get("act") == "flow-pick-card" for c in cards), f"{label} 每张都是 flow-pick-card")
    for c in cards:
        t = c["texts"]
        four = all(t.get(k, "") for k in ("data-card-name", "data-card-do", "data-card-stake", "data-card-why"))
        add("c_lines", four, f"{label} {c['id']} 四行齐 name={len(t.get('data-card-name', ''))} do={len(t.get('data-card-do', ''))} stake={len(t.get('data-card-stake', ''))} why={len(t.get('data-card-why', ''))}")
        stake = t.get("data-card-stake", "")
        add("c_lines", ("赌" in stake) and len(stake) >= 3, f"{label} {c['id']} stake 有赌性/风险字样「{stake[:16]}」")
        add("c_lines", min(c["fonts"].values()) >= 12, f"{label} {c['id']} 牌面字号最小 {min(c['fonts'].values())}px")
    # 布局：卡高 ≥44、在视口内、裁字空、互不重叠、无横溢
    bad_layout = []
    rs = [c["rect"] for c in cards]
    for c in cards:
        r = c["rect"]
        if r["h"] < 44 or r["w"] < 44:
            bad_layout.append(f"{c['id']} 小 {r['w']}x{r['h']}")
        if r["x"] < -0.5 or r["right"] > d["vw"] + 0.5 or r["top"] < -0.5 or r["bottom"] > d["vh"] + 0.5:
            bad_layout.append(f"{c['id']} 出视口 {r}")
        if c["clipped"]:
            bad_layout.append(f"{c['id']} 裁/隐 {c['clipped']}")
    for i in range(len(rs)):
        for j in range(i + 1, len(rs)):
            a, b = rs[i], rs[j]
            if not (a["bottom"] <= b["top"] + 0.5 or b["bottom"] <= a["top"] + 0.5 or a["right"] <= b["x"] + 0.5 or b["right"] <= a["x"] + 0.5):
                bad_layout.append(f"卡片 {i}/{j} 重叠")
    add("d_layout", not bad_layout, f"{label} 布局 " + ("；".join(bad_layout) if bad_layout else "ok"))
    back = d.get("back")
    add("d_layout", back is not None and back["bottom"] <= d["vh"] + 0.5, f"{label} 回晨报按钮在视口内 {back}")
    add("d_layout", d["docSW"] <= d["vw"] + 1, f"{label} 横溢 docSW={d['docSW']} vw={d['vw']}")
    add("d_layout", d["minFont"] >= 12, f"{label} 最小字号 {d['minFont']}px")
    for c in cards:
        add("e_hit", c["hit"], f"{label} {c['id']} 中心命中自身")
    if shot:
        EVID.mkdir(parents=True, exist_ok=True)
        pg.screenshot(path=str(EVID / shot))
    return d


def open_deck(pg, mobile: bool) -> dict:
    add("a_deck", bool(pg.evaluate("!!document.querySelector('[data-flow-cta=\"deck\"]')")), f"{mobile and 'mobile' or 'desk'} 选牌幕有牌库入口")
    tap_sel(pg, '[data-flow-cta="deck"]', mobile)
    wait_act(pg, "deck")
    pg.wait_for_timeout(250)
    return pg.evaluate(DECK_JS)


def flow_one(browser, base: str, w: int, h: int, mobile: bool, shot_prefix: bool) -> None:
    label = f"{w}x{h}"
    url = url_with(base, mode="daily", runspeed=str(SPEED))
    ctx, pg = new_page(browser, w, h, mobile)
    try:
        enter_daily(pg, url, mobile)
        to_cards(pg, mobile)
        d0 = check_cards(pg, label, f"cards-{label}.png" if shot_prefix else None)
        ids_before = [c["id"] for c in d0["cards"]]
        dk = open_deck(pg, mobile)
        rows = dk.get("rows", [])
        add("a_deck", dk.get("view") and len(rows) == 12, f"{label} 牌库 12 行 got={len(rows)}")
        locked = [r for r in rows if r["avail"] == "0"]
        avail = [r for r in rows if r["avail"] == "1"]
        add("a_deck", len(locked) >= 1 and len(locked) + len(avail) == 12, f"{label} 能打 {len(avail)} 张 / 置灰 {len(locked)} 张")
        for r in rows:
            four = all(r[k] for k in ("name", "do", "stake"))
            add("a_deck", four, f"{label} 牌库行 {r['id']} 文案齐")
        for r in locked:
            okattr = r["locked"] == "1" and r["ariaDisabled"] == "true"
            add("f_locked", okattr, f"{label} 置灰行 {r['id']} data-card-locked={r['locked']} aria-disabled={r['ariaDisabled']}")
            add("f_locked", bool(r["lock"]) and not r["hasAct"], f"{label} 置灰行 {r['id']} 原因「{r['lock'][:18]}」无动作")
        for r in avail:
            add("f_locked", r["locked"] is None, f"{label} 可用行 {r['id']} 不带 locked 标记")
        add("f_locked", not (set(ids_before) & {r["id"] for r in locked}), f"{label} 三选没有不可用牌 cards={ids_before} locked={[r['id'] for r in locked]}")
        add("a_deck", dk["docSW"] <= dk["vw"] + 1, f"{label} 牌库横溢 docSW={dk['docSW']} vw={dk['vw']}")
        clipped_rows = [r["id"] for r in rows if r["clipped"]]
        add("a_deck", not clipped_rows, f"{label} 牌库行无裁字 {clipped_rows}")
        if shot_prefix:
            pg.screenshot(path=str(EVID / f"deck-{label}.png"))
            pg.evaluate("()=>{const b=document.querySelector('[data-flow-cta=\"deck-back\"]'); b&&b.scrollIntoView({block:'center'});}")
            pg.wait_for_timeout(200)
            pg.screenshot(path=str(EVID / f"deck-{label}-bottom.png"))
        # 点置灰行：不算数、不换幕、不改存档
        if locked:
            r0 = locked[0]
            box = pg.evaluate(
                "(id)=>{const e=document.querySelector('[data-deck-card=\"'+id+'\"]'); if(!e) return null; e.scrollIntoView({block:'center'}); const r=e.getBoundingClientRect(); return {x:r.x+r.width/2, y:r.y+r.height/2};}",
                r0["id"],
            )
            pg.wait_for_timeout(150)
            box = pg.evaluate(
                "(id)=>{const e=document.querySelector('[data-deck-card=\"'+id+'\"]'); if(!e) return null; const r=e.getBoundingClientRect(); return {x:r.x+r.width/2, y:r.y+r.height/2};}",
                r0["id"],
            )
            if box:
                if mobile:
                    pg.touchscreen.tap(box["x"], box["y"])
                else:
                    pg.mouse.click(box["x"], box["y"])
                pg.wait_for_timeout(300)
            saved = pg.evaluate("(()=>{try{return JSON.parse(localStorage.getItem('laoyou.daily.v1')||'{}').act||''}catch(e){return ''}})()")
            still = pg.evaluate("document.querySelector('[data-flow=\"daily\"]').dataset.act")
            add("f_locked", still == "deck" and saved in ("cards", "deck", ""), f"{label} 点置灰行 {r0['id']} 后 act={still} saved.act={saved}")
        # 回选牌
        tap_sel(pg, '[data-flow-cta="deck-back"]', mobile)
        wait_act(pg, "cards")
        pg.wait_for_timeout(200)
        ids_back = pg.evaluate("Array.from(document.querySelectorAll('button[data-card-id]')).map(b=>b.dataset.cardId)")
        add("g_back", ids_back == ids_before, f"{label} 回选牌后三张同前 {ids_back}")
        # 选一张 → 跑 → 晚报
        tap_sel(pg, "button[data-card-id]", mobile)
        wait_act(pg, "running", timeout=8000)
        served_txt = pg.evaluate("(document.querySelector('[data-flow-served]')?.innerText||'').trim()")
        wait_act(pg, "evening", timeout=12000)
        pg.wait_for_timeout(200)
        ev = pg.evaluate("({act:document.querySelector('[data-flow=\"daily\"]').dataset.act, hasEv:!!document.querySelector('[data-flow-act=\"evening\"]'), served:(document.querySelector('[data-flow-served]')?.innerText||'').trim()})")
        add("h_pick_run", ev["act"] == "evening" and ev["hasEv"], f"{label} 选牌跑完到晚报 act={ev['act']} served_now={served_txt!r}")
        if shot_prefix:
            pg.screenshot(path=str(EVID / f"evening-{label}.png"))
    except Exception as exc:
        traceback.print_exc()
        add("a_deck", False, f"{label} exception {exc!r}")
    finally:
        ctx.close()


def small_check(browser, base: str, w: int = 360, h: int = 800) -> None:
    """360×800 专测：选牌幕、牌库两幕都不横溢、不裁字。"""
    label = f"{w}x{h}"
    ctx, pg = new_page(browser, w, h, True)
    try:
        url = url_with(base, mode="daily", runspeed=str(SPEED))
        enter_daily(pg, url, True)
        to_cards(pg, True)
        d = check_cards(pg, label)
        add("i_small", d["docSW"] <= d["vw"] + 1, f"{label} 选牌幕 docSW={d['docSW']} vw={d['vw']}")
        add("i_small", all(c["rect"]["bottom"] <= d["vh"] + 0.5 for c in d["cards"]), f"{label} 三张卡都在首屏")
        dk = open_deck(pg, True)
        add("i_small", dk["docSW"] <= dk["vw"] + 1 and len(dk.get("rows", [])) == 12, f"{label} 牌库 docSW={dk['docSW']} rows={len(dk.get('rows', []))}")
    except Exception as exc:
        traceback.print_exc()
        add("i_small", False, f"{label} exception {exc!r}")
    finally:
        ctx.close()


def desktop_check(browser, base: str) -> None:
    w, h = DESKTOP[0]
    label = f"{w}x{h}"
    ctx, pg = new_page(browser, w, h, False)
    try:
        url = url_with(base, mode="daily", runspeed=str(SPEED))
        enter_daily(pg, url, False)
        to_cards(pg, False)
        d = check_cards(pg, label, "cards-1440x900.png")
        dk = open_deck(pg, False)
        rows = dk.get("rows", [])
        add("j_desktop", d["docSW"] <= d["vw"] + 1 and dk["docSW"] <= dk["vw"] + 1, f"{label} 无横溢 cards={d['docSW']} deck={dk['docSW']}")
        add("j_desktop", len(d["cards"]) == 3 and len(rows) == 12, f"{label} 三张牌/12 行牌库")
        add("j_desktop", not any(r["clipped"] for r in rows), f"{label} 牌库行不裁字")
        if any(r["avail"] == "0" for r in rows):
            pass
        pg.screenshot(path=str(EVID / f"deck-{label}.png"))
    except Exception as exc:
        traceback.print_exc()
        add("j_desktop", False, f"{label} exception {exc!r}")
    finally:
        ctx.close()


def tree_checks() -> None:
    def git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace")

    sim = git("diff", "main", "--name-only", "--", "game/src/sim").stdout.strip()
    tracked = git("diff", "--name-only", "main").stdout.splitlines()
    untracked = git("ls-files", "--others", "--exclude-standard").stdout.splitlines()
    paths = sorted(set(tracked + untracked))
    prefixes = (
        "game/src/flow/", "game/data/evidence/mb83-2026-12-21/", "game/tools/mb83.test.ts",
        "tools/gate/mb83_probe.py", "docs/批MB83-决策牌库12张-2026-12-21.md", "runs/mb83/",
    )
    bad = [p for p in paths if not any(p == x or p.startswith(x) for x in prefixes)]
    add("m_tree", sim == "" and not bad, f"sim_changed={sim or '[]'} bad_paths={bad} changed={len(paths)}")
    print("INFO m_tree sim_changed=" + (sim or "[]") + " bad=" + repr(bad), flush=True)


def finalize(all_ui_ok: bool, desc: str = "normal") -> int:
    ok = flush_checks() and all_ui_ok
    add("k_console", not PAGE_ERRORS and not CONSOLE_ERRORS, f"pageerrors={len(PAGE_ERRORS)} console_errors={len(CONSOLE_ERRORS)} allowed_api={len(CONSOLE_ALLOWED)}")
    ki = CHECKS["k_console"]
    kb = [d for d, o in ki if not o]
    ROWS.append({"name": "k_console", "ok": not kb, "detail": ki[0][0] if not kb else " | ".join(kb)[:900]})
    print(("PASS " if not kb else "FAIL ") + "k_console · " + ROWS[-1]["detail"], flush=True)
    ok = ok and not kb
    if "m_tree" in CHECKS:
        mi = CHECKS["m_tree"]
        mb = [d for d, o in mi if not o]
        ROWS.append({"name": "m_tree", "ok": not mb, "detail": mi[0][0] if not mb else " | ".join(mb)[:900]})
        print(("PASS " if not mb else "FAIL ") + "m_tree · " + ROWS[-1]["detail"], flush=True)
        ok = ok and not mb
    elif desc == "normal":
        tree_checks()
        mi = CHECKS["m_tree"]
        mb = [d for d, o in mi if not o]
        ROWS.append({"name": "m_tree", "ok": not mb, "detail": mi[0][0] if not mb else " | ".join(mb)[:900]})
        print(("PASS " if not mb else "FAIL ") + "m_tree · " + ROWS[-1]["detail"], flush=True)
        ok = ok and not mb
    EVID.mkdir(parents=True, exist_ok=True)
    out = {"desc": desc, "ok": bool(ok), "rows": ROWS, "pageerrors": PAGE_ERRORS, "console_errors": CONSOLE_ERRORS, "console_allowed_count": len(CONSOLE_ALLOWED)}
    (EVID / ("mb83-probe.json" if desc == "normal" else f"mb83-{desc}.json")).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"SUMMARY {sum(1 for r in ROWS if r['ok'])}/{len(ROWS)} ok={ok}", flush=True)
    return 0 if ok else 1


def normal(browser, base: str) -> int:
    flow_one(browser, base, 390, 844, True, True)
    flow_one(browser, base, 360, 800, True, False)
    small_check(browser, base)
    desktop_check(browser, base)
    flow_one(browser, base, 1440, 900, False, False)
    ui_names = [n for n in ORDER if n not in ("k_console", "m_tree")]
    all_ui_ok = all(CHECKS.get(n) and all(o for _, o in CHECKS[n]) for n in ui_names)
    return finalize(all_ui_ok, "normal")


def _light_cards(pg, base: str) -> dict:
    url = url_with(base, mode="daily", runspeed=str(SPEED))
    enter_daily(pg, url, True)
    to_cards(pg, True)
    return pg.evaluate(CARDS_JS)


def mutate_pick(browser, base: str) -> int:
    """红样①：pickCards 把不可用牌「挂招牌」塞进三选 → f_locked（三选没有不可用牌）应当红。"""
    orig = CARDS_TS.read_bytes()
    text = orig.decode("utf-8")
    old = "  if (steady) out.push(steady);"
    if text.count(old) != 1:
        print("ERROR mutate pick token count", text.count(old))
        return 2
    patched = text.replace(old, old + '\n  { const _bad = cardById("signature_yajiao"); if (_bad && !out.includes(_bad)) out.push(_bad); }')
    lines: list[str] = []
    red = False
    try:
        CARDS_TS.write_bytes(patched.encode("utf-8"))
        time.sleep(1.4)
        ctx, pg = new_page(browser, 390, 844, True)
        try:
            d = _light_cards(pg, base)
            ids = [c["id"] for c in d.get("cards", [])]
            # 打开牌库看哪些今天置灰
            tap_sel(pg, '[data-flow-cta="deck"]', True)
            wait_act(pg, "deck")
            pg.wait_for_timeout(200)
            locked = pg.evaluate("Array.from(document.querySelectorAll('[data-deck-avail=\"0\"]')).map(e=>e.dataset.deckCard)")
            hit = sorted(set(ids) & set(locked))
            red = bool(hit) or "signature_yajiao" in ids
            lines.append(f"{'RED-OK' if red else 'NOT-RED'} pick · 临时让 pickCards 硬塞 signature_yajiao；三选 ids={ids} 牌库置灰={locked} 交集={hit}")
        finally:
            ctx.close()
    finally:
        CARDS_TS.write_bytes(orig)
        time.sleep(0.6)
    restored = CARDS_TS.read_bytes() == orig
    lines.append(f"RESTORED {restored} bytes={len(orig)}")
    EVID.mkdir(parents=True, exist_ok=True)
    (EVID / "mutate-red-pick.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines), flush=True)
    return 1 if (red and restored) else 0


def mutate_stake(browser, base: str) -> int:
    """红样②：把「照常开门」这张牌的 stake 清空 → c_lines（每张牌写清赌什么）应当红。"""
    orig = CARDS_TS.read_bytes()
    text = orig.decode("utf-8")
    old = 'stake: "不赌什么，只图稳当",'
    if text.count(old) != 1:
        print("ERROR mutate stake token count", text.count(old))
        return 2
    patched = text.replace(old, 'stake: "",')
    lines: list[str] = []
    red = False
    try:
        CARDS_TS.write_bytes(patched.encode("utf-8"))
        time.sleep(1.4)
        ctx, pg = new_page(browser, 390, 844, True)
        try:
            d = _light_cards(pg, base)
            cards = d.get("cards", [])
            empty = [c["id"] for c in cards if not c["texts"].get("data-card-stake")]
            open_card = next((c for c in cards if c["id"] == "open_regular"), None)
            red = bool(empty) or (open_card is not None and not open_card["texts"].get("data-card-stake"))
            lines.append(f"{'RED-OK' if red else 'NOT-RED'} stake · 临时清空照常开门 stake；三选 ids={[c['id'] for c in cards]} 空 stake={empty} open_stake={open_card and repr(open_card['texts'].get('data-card-stake'))}")
        finally:
            ctx.close()
    finally:
        CARDS_TS.write_bytes(orig)
        time.sleep(0.6)
    restored = CARDS_TS.read_bytes() == orig
    lines.append(f"RESTORED {restored} bytes={len(orig)}")
    EVID.mkdir(parents=True, exist_ok=True)
    (EVID / "mutate-red-stake.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines), flush=True)
    return 1 if (red and restored) else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--mutate", choices=["pick", "stake"])
    args = ap.parse_args()
    probe_watchdog.arm("mb83")
    base = args.url.rstrip("/") + "/"
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            if args.mutate == "pick":
                return mutate_pick(browser, base)
            if args.mutate == "stake":
                return mutate_stake(browser, base)
            return normal(browser, base)
        finally:
            browser.close()


if __name__ == "__main__":
    raise SystemExit(main())
