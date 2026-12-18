# -*- coding: utf-8 -*-
"""批 MB55′ 探针 · 「去店铺」直达扩店（P1205）+ 极端值下常客/喜好入口（P1202）。

判据（任务书 fork52-mb55.md §一）：
  a_goto_opens_shop
      1440×900：打烊单点 `[data-day-goto-shop]` → 打烊单关掉、店铺 pane 可见。
  b_anchor_in_view_375 / c_anchor_in_view_390
      375×667 / 390×844：点「去店铺 ↳」后滚动容器 `.modalbody` 的 scrollTop > 0，
      扩店段抬头（`[data-anchor="shop-expand"] .sechd`）的 rect.top 落在滚动容器顶 40% 内、
      rect.bottom 在容器内。
  d_tab_switch_resets_top
      手动切到别的页签再切回店铺 → `.modalbody` scrollTop == 0（原行为）。
  e_no_scroll_into_view
  源码断言：剥掉注释后的 panels.ts 里 `.scrollIntoView(` 0 处（P1205 锚点只改 scrollTop；
  最后那处 `fold.scrollIntoView` 已在 MB70′ P1278 改成只设 `.modalbody` 的 scrollTop）。
  f_tight_entry_visible
      极端数据 1440×900：有一枚 checkVisibility() 的元素含「常客 15」和「喜好 72/72」，
      且 elementFromPoint（它的中心）命中它自己或它的后代。
  g_tight_entry_clickable
      点它 → 图鉴页打开；页面文本含「常客」与 15、含「喜好」与 72/72。
  h_no_topbar_overflow
      极端数据下 1440×900 与 1280×720 顶栏 `scrollWidth <= clientWidth + 2`；
      375×667 竖屏不破（也是 sw <= cw + 2）。
  i_normal_unchanged
      常态（不 tight）时 `[data-regs-stat]` 可见、紧凑入口不显示（mb52_probe 18/18 另跑）。
  s_sim_untouched           git diff main -- game/src/sim 为空（本批不动 sim）。
  h_no_pageerror            pageerror 0 条。
  --mutate anchor|regs
      anchor → 让 anchorScrollTop 恒返回 0 ⇒ b 必红
      regs   → 把 tight 下紧凑入口改 display:none ⇒ f 必红
      （只在 dev 上跑：preview 是构建产物，改了源码看不见）

用法：
    cd game; npx vite --port 4251 --strictPort        # dev
    python -X utf8 tools/gate/mb55_probe.py --url http://localhost:4251/
    python -X utf8 tools/gate/mb55_probe.py --url http://localhost:4251/ --mutate anchor
    python -X utf8 tools/gate/mb55_probe.py --url http://localhost:4251/ --mutate regs

证据落 game/data/evidence/mb55-2026-12-16/。
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
EVID = GAME / "data" / "evidence" / "mb55-2026-12-16"
EVID.mkdir(parents=True, exist_ok=True)
FIXTURE = GAME / "tools" / "fixtures" / "extreme-topbar.json"  # 批 MB63′（P1243）：与 mb59 读同一份
sys.path.insert(0, str(HERE))

from playwright.sync_api import sync_playwright  # noqa: E402
import dev_guard  # noqa: E402
import probe_watchdog  # noqa: E402

URL = os.environ.get("PW_URL", "http://localhost:4251/")
PANELS_TS = GAME / "src" / "ui" / "panels.ts"
RESP_CSS = GAME / "src" / "ui" / "hud.responsive.css"

ROWS = []
PAGE_ERRORS = []
RUNTIME = {}


def check(name, cond, detail=""):
    ROWS.append({"name": name, "ok": bool(cond), "detail": detail})
    print("%s %s · %s" % ("PASS" if cond else "FAIL", name, detail), flush=True)
    return bool(cond)


def new_page(b, w=1440, h=900):
    ctx = b.new_context(viewport={"width": w, "height": h}, service_workers="block")
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: PAGE_ERRORS.append("%dx%d %s" % (w, h, e)))
    return ctx, pg


def boot(pg):
    """批 MB50′ 起首屏要等第一次点按才拉 Phaser：轮询重发 pointerdown 直到 canvas 出现。"""
    pg.goto(URL, wait_until="load")
    deadline = time.time() + 25
    while time.time() < deadline:
        try:
            pg.evaluate("window.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))")
            c = pg.locator("#game canvas")
            if c.count() and c.first.is_visible():
                break
        except Exception:
            pass
        pg.wait_for_timeout(300)
    pg.wait_for_selector("#game canvas", timeout=5000)
    pg.wait_for_timeout(800)


def enter_game(pg):
    """新档建店：选巷内小店 → 选店名 → 开张营业。"""
    pg.wait_for_selector(".sitecard", timeout=30000)
    pg.evaluate("() => document.querySelector('.sitecard[data-site=\"alley\"]')?.click()")
    pg.wait_for_timeout(200)
    pg.evaluate("() => document.querySelector('[data-chips] .chip')?.click()")
    pg.wait_for_timeout(200)
    pg.wait_for_function(
        "() => { const b = document.querySelector('[data-open]'); return !!b && !b.disabled; }",
        timeout=10000,
    )
    pg.evaluate("() => document.querySelector('[data-open]')?.click()")
    pg.wait_for_function("() => !document.querySelector('.setup')", timeout=15000)
    pg.wait_for_timeout(400)


def to_dayreport(pg):
    pg.evaluate("""() => {
      const s = window.__laoyou.state;
      s.phase = 'open';
      s.flow.minuteOfDay = 119;
      const sp = document.querySelector('[data-speed="16"]');
      if (sp) sp.click();
      window.__laoyou.refresh();
    }""")
    pg.wait_for_selector(".dayreport:not([hidden])", timeout=25000)
    pg.wait_for_timeout(300)


# --------------- 锚点：点打烊单「去店铺 ↳」后的几何 ---------------

ANCHOR_MEASURE_JS = r"""
() => {
  const body = document.querySelector('.modal .modalbody');
  const pane = document.querySelector('.pane[data-pane="shop"]');
  const d = document.querySelector('.dayreport');
  const wrap = body ? body.closest('.modal') : null;
  const sec = pane && pane.querySelector('[data-anchor="shop-expand"]');
  const hd = sec && sec.querySelector('.sechd');
  const out = {
    hasBody: !!body,
    paneHidden: pane ? pane.hidden : null,
    modalHidden: wrap ? wrap.hidden : null,
    reportHidden: d ? d.hidden : null,
  };
  if (body) {
    const b = body.getBoundingClientRect();
    out.scrollTop = body.scrollTop;
    out.scrollH = body.scrollHeight;
    out.clientH = body.clientHeight;
    out.bodyRect = [b.left, b.top, b.width, b.height].map((v) => +v.toFixed(1));
  }
  if (hd && body) {
    const r = hd.getBoundingClientRect();
    const b = body.getBoundingClientRect();
    out.hdRect = [r.left, r.top, r.width, r.height].map((v) => +v.toFixed(1));
    out.hdText = (hd.textContent || '').trim().slice(0, 48);
    // 抬头在容器顶 40% 内、底边在容器内
    const topBand = b.top + b.height * 0.40;
    out.inTopBand = r.top >= b.top - 0.5 && r.top <= topBand;
    out.inView = r.bottom <= b.bottom + 0.5 && r.top >= b.top - 0.5;
  }
  return out;
}"""


def _goto_shop(pg):
    pg.evaluate("() => document.querySelector('[data-day-goto-shop]')?.click()")
    pg.wait_for_function(
        """() => { const p = document.querySelector('.pane[data-pane="shop"]');
                   const w = p && p.closest('.modal');
                   return !!p && !p.hidden && !!w && !w.hidden; }""",
        timeout=15000,
    )
    pg.wait_for_timeout(500)
    return pg.evaluate(ANCHOR_MEASURE_JS)


def run_goto(b):
    # --- a + 375 锚点 + d 切页签回顶 ---
    ctx, pg = new_page(b, 375, 667)
    boot(pg)
    enter_game(pg)
    to_dayreport(pg)
    m375 = _goto_shop(pg)
    pg.screenshot(path=str(EVID / "goto-anchor-375.png"))
    RUNTIME["goto_375"] = m375
    ok_b = bool(
        m375.get("hasBody")
        and m375.get("paneHidden") is False
        and m375.get("modalHidden") is False
        and m375.get("scrollTop", 0) > 0
        and m375.get("inTopBand") is True
        and m375.get("inView") is True
    )
    check(
        "b_anchor_in_view_375",
        ok_b,
        "scrollTop=%s inTopBand=%s inView=%s hd=%s body=%s"
        % (m375.get("scrollTop"), m375.get("inTopBand"), m375.get("inView"), m375.get("hdRect"), m375.get("bodyRect")),
    )
    # d：切到账本再切回店铺 → 回顶
    pg.evaluate("() => document.querySelector('[data-tab2=\"ledger\"]')?.click()")
    pg.wait_for_timeout(250)
    pg.evaluate("() => document.querySelector('[data-tab2=\"shop\"]')?.click()")
    pg.wait_for_timeout(350)
    d375 = pg.evaluate(ANCHOR_MEASURE_JS)
    RUNTIME["tab_switch_375"] = {"scrollTop": d375.get("scrollTop")}
    check("d_tab_switch_resets_top", d375.get("scrollTop") == 0, "切回店铺后 scrollTop=%s" % d375.get("scrollTop"))
    ctx.close()

    # --- 390×844 锚点 ---
    ctx, pg = new_page(b, 390, 844)
    boot(pg)
    enter_game(pg)
    to_dayreport(pg)
    m390 = _goto_shop(pg)
    pg.screenshot(path=str(EVID / "goto-anchor-390.png"))
    RUNTIME["goto_390"] = m390
    ok_c = bool(
        m390.get("hasBody")
        and m390.get("paneHidden") is False
        and m390.get("modalHidden") is False
        and m390.get("scrollTop", 0) > 0
        and m390.get("inTopBand") is True
        and m390.get("inView") is True
    )
    check(
        "c_anchor_in_view_390",
        ok_c,
        "scrollTop=%s inTopBand=%s inView=%s hd=%s body=%s"
        % (m390.get("scrollTop"), m390.get("inTopBand"), m390.get("inView"), m390.get("hdRect"), m390.get("bodyRect")),
    )
    ctx.close()

    # --- a 1440：去店铺打开店铺页 + 打烊单关掉 ---
    ctx, pg = new_page(b, 1440, 900)
    boot(pg)
    enter_game(pg)
    to_dayreport(pg)
    m1440 = _goto_shop(pg)
    pg.screenshot(path=str(EVID / "goto-anchor-1440.png"))
    RUNTIME["goto_1440"] = m1440
    ok_a = bool(
        m1440.get("paneHidden") is False
        and m1440.get("modalHidden") is False
        and m1440.get("reportHidden") is True
    )
    check(
        "a_goto_opens_shop",
        ok_a,
        "paneHidden=%s modalHidden=%s reportHidden=%s scrollTop=%s"
        % (m1440.get("paneHidden"), m1440.get("modalHidden"), m1440.get("reportHidden"), m1440.get("scrollTop")),
    )
    ctx.close()


def source_check_no_scroll_into_view():
    """e：剥注释后 panels.ts 里 0 处 scrollIntoView（MB70′ P1278 把最后那处 data-beat-open 也拿掉了）。"""
    src = PANELS_TS.read_text(encoding="utf-8")
    code = re.sub(r"/\*[\s\S]*?\*/", "", src)
    code = re.sub(r"(^|[^:])//[^\n]*", r"\1", code, flags=re.M)
    hits = re.findall(r"\.scrollIntoView\(", code)
    has_old = 'fold.scrollIntoView({ block: "start" })' in code
    ok = len(hits) == 0 and not has_old
    check(
        "e_no_scroll_into_view",
        ok,
        "剥注释后 .scrollIntoView( 出现 %d 处（判据 0）；老 fold.scrollIntoView 在=%s（判据 False）" % (len(hits), has_old),
    )


# --------------- 极端值：常客/喜好紧凑入口 ---------------

def load_fixture():
    """批 MB63′（P1243）：极端顶栏数值只来自 game/tools/fixtures/extreme-topbar.json，不再内联。"""
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


SET_EXTREME_JS = r"""
(fx) => {
  const s = window.__laoyou.state;
  s.shopName = fx.shopName;
  s.cash = fx.cash;
  s.reputation = fx.reputation;
  s.todayCustomers = fx.todayCustomers;
  s.capacity = fx.capacity;
  s.collection.likes = Array.from({ length: fx.likes }, (_, i) => 'mb55like' + i);
  s.regulars = Object.fromEntries(
    Array.from({ length: fx.regulars }, (_, i) => ['mb55reg' + i, Object.assign({}, fx.regular)]));
  const base = (s.staff.candidates && s.staff.candidates[0]) ||
    { uid: 'x', templateId: 't', name: '帮工', role: 'server', skill: 20, wage: 100, fatigue: 0, resting: false };
  s.staff.roster = [];
  for (let i = 0; i < fx.roster; i++) {
    const mm = Object.assign({}, base);
    mm.uid = 'mb55-' + i;
    s.staff.roster.push(mm);
  }
  window.__laoyou.refresh();
  // 刷两次：第一次换字、第二次按新字长量 tight（同 mb52_probe）
  window.__laoyou.refresh();
  return { N: fx.likes };
}"""

MEASURE_TIGHT_JS = r"""
() => {
  const tb = document.querySelector('#topbar');
  const btn = document.querySelector('[data-regs-jump]');
  const stat = document.querySelector('[data-regs-stat]');
  const r = btn ? btn.getBoundingClientRect() : null;
  let hit = null;
  let hitInside = false;
  if (btn && r && r.width > 0) {
    const x = r.left + r.width / 2;
    const y = r.top + r.height / 2;
    const el = document.elementFromPoint(x, y);
    hit = el ? (el.tagName + (el.className ? '.' + String(el.className).replace(/\s+/g, '.') : '')) : null;
    hitInside = !!el && (el === btn || btn.contains(el));
  }
  const txt = btn ? (btn.textContent || '').replace(/\s+/g, ' ').trim() : '';
  return {
    tight: tb.hasAttribute('data-tight'),
    sw: tb.scrollWidth,
    cw: tb.clientWidth,
    btnDisplay: btn ? getComputedStyle(btn).display : null,
    btnVis: !!(btn && btn.checkVisibility && btn.checkVisibility()),
    btnRect: r ? [r.left, r.top, r.width, r.height].map((v) => +v.toFixed(1)) : null,
    btnText: txt,
    hit: hit,
    hitInside: hitInside,
    statDisplay: stat ? getComputedStyle(stat).display : null,
    statVis: !!(stat && stat.checkVisibility && stat.checkVisibility()),
    regs: (document.querySelector('[data-regs]') || {}).textContent,
    likes: (document.querySelector('[data-likes]') || {}).textContent,
  };
}"""

COLLECTION_READ_JS = r"""
() => {
  const p = document.querySelector('.pane[data-pane="collection"]');
  const w = p && p.closest('.modal');
  const txt = p ? (p.textContent || '').replace(/\s+/g, ' ').trim() : '';
  return {
    paneVisible: !!p && !p.hidden,
    modalVisible: !!w && !w.hidden,
    text: txt.slice(0, 4000),
  };
}"""


def _is_entry(m):
    txt = m.get("btnText") or ""
    return bool(
        m.get("btnVis")
        and re.search(r"常客\s*15", txt)
        and re.search(r"喜好\s*72/72", txt)
        and m.get("hitInside")
    )


def run_tight(b):
    # f + g @1440×900
    ctx, pg = new_page(b, 1440, 900)
    boot(pg)
    enter_game(pg)
    pg.evaluate(SET_EXTREME_JS, load_fixture())
    pg.wait_for_timeout(250)
    m = pg.evaluate(MEASURE_TIGHT_JS)
    pg.screenshot(path=str(EVID / "tight-entry-1440.png"))
    RUNTIME["extreme_1440"] = m
    ok_f = _is_entry(m)
    check(
        "f_tight_entry_visible",
        ok_f,
        "tight=%s vis=%s text=%r hit=%s inside=%s display=%s"
        % (m.get("tight"), m.get("btnVis"), m.get("btnText"), m.get("hit"), m.get("hitInside"), m.get("btnDisplay")),
    )
    # g：点它 → 图鉴
    pg.evaluate("() => document.querySelector('[data-regs-jump]')?.click()")
    pg.wait_for_timeout(900)
    col = pg.evaluate(COLLECTION_READ_JS)
    pg.screenshot(path=str(EVID / "tight-entry-opens-collection.png"))
    RUNTIME["collection"] = {"paneVisible": col.get("paneVisible"), "modalVisible": col.get("modalVisible"),
                             "sample": (col.get("text") or "")[:600]}
    txt = col.get("text") or ""
    ok_g = bool(
        col.get("paneVisible")
        and col.get("modalVisible")
        and re.search(r"常客\s*15", txt)
        and re.search(r"喜好\s*72/72", txt)
    )
    check(
        "g_tight_entry_clickable",
        ok_g,
        "paneVisible=%s modalVisible=%s 常客15=%s 喜好72/72=%s"
        % (col.get("paneVisible"), col.get("modalVisible"),
           bool(re.search(r"常客\s*15", txt)), bool(re.search(r"喜好\s*72/72", txt))),
    )
    ctx.close()

    # h：1280×720 极端溢出 + 375×667 竖屏不破
    ctx, pg = new_page(b, 1280, 720)
    boot(pg)
    enter_game(pg)
    pg.evaluate(SET_EXTREME_JS, load_fixture())
    pg.wait_for_timeout(250)
    m1280 = pg.evaluate(MEASURE_TIGHT_JS)
    RUNTIME["extreme_1280"] = m1280
    ok_1280 = m1280.get("sw", 10 ** 9) <= m1280.get("cw", 0) + 2
    ctx.close()

    ctx, pg = new_page(b, 375, 667)
    boot(pg)
    enter_game(pg)
    pg.evaluate(SET_EXTREME_JS, load_fixture())
    pg.wait_for_timeout(250)
    m375 = pg.evaluate(MEASURE_TIGHT_JS)
    RUNTIME["extreme_375"] = m375
    ok_375 = m375.get("sw", 10 ** 9) <= m375.get("cw", 0) + 2
    ctx.close()

    ok_1440 = m.get("sw", 10 ** 9) <= m.get("cw", 0) + 2
    check(
        "h_no_topbar_overflow",
        ok_1440 and ok_1280 and ok_375,
        "1440 sw=%s/%s · 1280 sw=%s/%s · 375 sw=%s/%s"
        % (m.get("sw"), m.get("cw"), m1280.get("sw"), m1280.get("cw"), m375.get("sw"), m375.get("cw")),
    )

    # i：常态（不设极端值）→ 那格仍在、紧凑入口不显示
    ctx, pg = new_page(b, 1440, 900)
    boot(pg)
    enter_game(pg)
    pg.wait_for_timeout(200)
    mi = pg.evaluate(MEASURE_TIGHT_JS)
    RUNTIME["normal_1440"] = mi
    ok_i = bool(mi.get("tight") is False and mi.get("statVis") and mi.get("statDisplay") != "none" and not mi.get("btnVis"))
    check(
        "i_normal_unchanged",
        ok_i,
        "tight=%s statDisplay=%s statVis=%s btnVis=%s"
        % (mi.get("tight"), mi.get("statDisplay"), mi.get("statVis"), mi.get("btnVis")),
    )
    ctx.close()


# --------------- 消融自证 ---------------

def _mut_anchor():
    orig = PANELS_TS.read_bytes()
    text = orig.decode("utf-8")
    needle = "return Math.max(0, Math.min(Math.max(0, max), Math.round(want)));"
    if needle not in text:
        return None
    return orig, text.replace(needle, "return 0; // mb55 mutate", 1)


def _mut_regs():
    orig = RESP_CSS.read_bytes()
    text = orig.decode("utf-8")
    # 行尾可能是 LF 或 CRLF（Windows 检出）⇒ 按位置找，不靠换行字面
    head = text.find("#topbar[data-tight] .regsjump {")
    if head < 0:
        return None
    disp = text.find("display: inline-flex;", head)
    if disp < 0 or disp - head > 120:
        return None
    return orig, text[:disp] + "display: none;" + text[disp + len("display: inline-flex;"):]


def mutate(b, which):
    path, fn = {"anchor": (PANELS_TS, _mut_anchor), "regs": (RESP_CSS, _mut_regs)}[which]
    pair = fn()
    if pair is None:
        print("!! 找不到消融锚点（源码改过？）：%s" % which, flush=True)
        return 1
    orig, mut = pair
    try:
        path.write_bytes(mut.encode("utf-8"))
        time.sleep(1.5)  # 让 dev 的 HMR 收一下
        if which == "anchor":
            ctx, pg = new_page(b, 375, 667)
            boot(pg)
            enter_game(pg)
            to_dayreport(pg)
            m = _goto_shop(pg)
            ok = bool(
                m.get("hasBody") and m.get("scrollTop", 0) > 0 and m.get("inTopBand") and m.get("inView")
            )
            line = ("PASS " if ok else "FAIL ") + "b_anchor_in_view_375 · " + (
                "锚点仍滚到位（消融后应红，没红！）" if ok
                else "scrollTop=%s inTopBand=%s inView=%s（红，符合预期）"
                % (m.get("scrollTop"), m.get("inTopBand"), m.get("inView")))
            ok_red = not ok
            ctx.close()
        else:  # regs
            ctx, pg = new_page(b, 1440, 900)
            boot(pg)
            enter_game(pg)
            pg.evaluate(SET_EXTREME_JS, load_fixture())
            pg.wait_for_timeout(250)
            m = pg.evaluate(MEASURE_TIGHT_JS)
            ok = _is_entry(m)
            line = ("PASS " if ok else "FAIL ") + "f_tight_entry_visible · " + (
                "紧凑入口仍可见可点（消融后应红，没红！）" if ok
                else "vis=%s display=%s text=%r（红，符合预期）"
                % (m.get("btnVis"), m.get("btnDisplay"), m.get("btnText")))
            ok_red = not ok
            ctx.close()
        print(line, flush=True)
        (EVID / ("mutate-red-%s.txt" % which)).write_text(line + "\n", encoding="utf-8")
        print(("消融自证：%s 红样成立" if ok_red else "消融自证：%s 没红 —— 判据没有判别力！") % which, flush=True)
        return 0 if ok_red else 1
    finally:
        path.write_bytes(orig)


def main():
    global URL
    probe_watchdog.arm("mb55")
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--mutate", choices=["anchor", "regs"], default=None)
    args = ap.parse_args()
    URL = args.url
    print("URL", URL, "mutate=%s" % args.mutate, flush=True)
    is_dev = dev_guard.serves_source(URL, "anchorScrollTop", "/src/ui/panels.ts", 60000)
    print("serves_source(dev)=%s" % is_dev, flush=True)

    with sync_playwright() as p:
        b = p.chromium.launch()
        if args.mutate:
            if not is_dev:
                print("SKIP：服务的是构建产物（preview），消融要在 dev 上跑", flush=True)
                b.close()
                return 0
            rc = mutate(b, args.mutate)
            b.close()
            return rc

        run_goto(b)
        source_check_no_scroll_into_view()
        run_tight(b)
        b.close()

    try:
        d = subprocess.run(
            ["git", "diff", "--name-only", "main", "--", "game/src/sim"],
            cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        changed = [x for x in (d.stdout or "").splitlines() if x.strip()]
    except Exception as exc:  # noqa: BLE001
        changed = ["git 失败：%s" % exc]
    check("s_sim_untouched", len(changed) == 0, "sim 改动 %d 个 %s" % (len(changed), changed[:3]))
    check("h_no_pageerror", len(PAGE_ERRORS) == 0, "pageerror %d 条 %s" % (len(PAGE_ERRORS), PAGE_ERRORS[:3]))

    ok_all = all(r["ok"] for r in ROWS)
    payload = {"url": URL, "dev": is_dev, "ok": ok_all, "rows": ROWS, "runtime": RUNTIME,
               "pageErrors": PAGE_ERRORS}
    (EVID / "mb55-probe.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n%d/%d PASS  %s" % (sum(1 for r in ROWS if r["ok"]), len(ROWS), "" if ok_all else "—— 有红"), flush=True)
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
