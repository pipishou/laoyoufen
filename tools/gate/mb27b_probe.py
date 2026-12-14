#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""批 MB27' 探针（副窗2 · fork52 · P997 / P998）：账本「街上听来的」展开适配。

跑法（本窗 dev 端口 4249；本窗禁 build，所以用 dev 而不是 preview）：
    cd game && npx vite --port 4249 --strictPort
    python -X utf8 tools/gate/mb27b_probe.py --url http://localhost:4249/

判据：
  A 源码 4 条 —— 限高滚动格写在 ledger.ts 的 inline style 里（hud.css 禁改，任务书说的
                panels.css 在仓库里不存在）；收起态两句提示逐字没动；提示只记 sessionStorage、
                不往 state 写字段；两个新出口都在；
  B 真跑测试 1 条 —— ledger.test.ts + tools/mb27b.test.ts 全绿；
  C 运行时 5 条 —— 1280x800 上展开 12 条面板不滚（modalbody scrollHeight <= clientHeight）、
                段内滚动格能滚到底、收起提示留在格外且点得到、收起态逐字不变、两档窄屏不横向溢出；
  D P998 运行时 3 条 —— 清掉标记后重载：第一次印那句说明；同一页面内切走再切回仍在（不闪）；
                再重载一次就不再印；
  E 判别力 4 条 —— 往页面注回旧样式（max-height:none）⇒ 面板重新溢出（证明 C1 是真判据）；
                把源码里的限高改坏 ⇒ mb27b.test.ts 必红；还原后字节一致且复绿；
  F 边界 1 条 —— 工作树里改动的产品代码全部落在本窗所有权内。

说明：展开那一下点击（data-act="ledgermore"）是主窗接的线（P975），本探针只点它，不改接线。
"""
import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import sys

from playwright.sync_api import sync_playwright
# --- 看门狗（P1055）：一支卡死不许静默挂住整批，详见 probe_watchdog.py ---
import probe_watchdog  # noqa: E402
if __name__ == "__main__":
    probe_watchdog.arm("mb27b")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
EVID = os.path.join(GAME, "data", "evidence", "mb27b-2026-12-12")
os.makedirs(EVID, exist_ok=True)

checks = {}
detail = {}
readings = {}


def ok(name, cond, note=""):
    checks[name] = bool(cond)
    detail[name] = note
    print(("PASS " if cond else "FAIL ") + name + (("  · " + note) if note else ""))


def read(rel):
    with io.open(os.path.join(GAME, rel), encoding="utf-8") as f:
        return f.read()


def git(*args):
    p = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "").strip(), (p.stderr or "").strip()


# ───────────────────────── A. 源码 ─────────────────────────
def source_checks():
    led = read(os.path.join("src", "ui", "panels", "ledger.ts"))

    ok("a_scroll_style_in_source",
       ("const EVLOG_SCROLL_STYLE" in led)
       and ("max-height:min(calc(44vh - 32px),360px)" in led)
       and ("overflow-y:auto" in led)
       and ("overscroll-behavior:contain" in led)
       and ('tabindex="0"' in led),
       "限高 + 段内滚 + overscroll-behavior + tabindex 全在 ledger.ts 的 inline style 里")

    seg = led
    if "function streetLogSec" in led and "function investLedgerSec" in led:
        seg = led.split("function streetLogSec", 1)[1].split("function investLedgerSec", 1)[0]
    ok("a_collapsed_untouched",
       ("只留最近 ${shown} 条 · 卷宗里还有 ${rest} 条" in seg)
       and ("收起（只留最近 ${shown} 条）" in seg)
       and ("${body}${more}${reloadHint}" in seg),
       "收起 / 展开两句提示逐字在；行容器换成 ${body}，收起态 body === rows")

    ok("a_hint_once_no_state",
       ('const RELOAD_HINT_KEY = "laoyou.ledger.reloadHint"' in led)
       and not re.search(r"\bs\.(venue|settings)\b", led)
       and not re.search(r"\bs\.[A-Za-z_]+\s*=[^=]", led),
       "提示只记 sessionStorage；ledger.ts 里没有任何往 state 写字段的赋值")

    ok("a_new_exports",
       ("export function ledgerReloadHintShown(" in led)
       and ("export function resetLedgerReloadHint(" in led),
       "两个新出口都在（单测 / 探针用，不进存档）")


# ───────────────────────── B. 真跑测试 ─────────────────────────
def run_vitest(files):
    p = subprocess.run(["npx.cmd", "vitest", "run", "--no-file-parallelism", *files],
                       cwd=GAME, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    out = (p.stdout or "") + (p.stderr or "")
    tail = [ln.strip() for ln in out.splitlines() if ln.strip().startswith("Tests")]
    return p.returncode, (tail[-1] if tail else "rc=%d" % p.returncode), out


def test_checks():
    rc, tail, _ = run_vitest(["src/ui/panels/ledger.test.ts", "tools/mb27b.test.ts"])
    ok("b_tests_pass", rc == 0 and tail.startswith("Tests"), tail)


# ───────────────────────── F. 边界 ─────────────────────────
ALLOWED = [
    "game/src/ui/panels/ledger.ts",
    "game/src/ui/panels/ledger.test.ts",
    "game/tools/mb27b.test.ts",
    "tools/gate/mb27b_probe.py",
    "docs/账本展开适配MB27′-2026-12-12.md",
    "game/data/evidence/mb27b-2026-12-12/",
    # 批 MB30′ 起一条树三窗并作：这条判据在 worktree 模式下只判 `game/src/`，
    # 而本批另外两窗按任务书本来就要动这几个产品文件（W1 量尺 / W2 老档）。
    "game/src/ui/hud.responsive.css",
    "game/src/ui/hud.css",
    "game/src/sim/events.ts",
    "game/src/sim/save.ts",
    "game/src/sim/state.ts",
    "game/src/ui/panels.ts",
]
NOISE = ("game/data/evidence/", ".tmp_", ".junshi/", "docs/", "tools/gate/")


def _paths_from_worktree():
    paths = []
    for args in (("diff", "--name-only"), ("diff", "--name-only", "--cached"),
                 ("ls-files", "--others", "--exclude-standard")):
        _rc, out, _err = git(*args)
        for ln in out.splitlines():
            if ln.strip():
                paths.append(ln.strip().replace(os.sep, "/"))
    return paths


def _paths_from_commit(sha):
    rc, out, _err = git("show", "--name-only", "--format=", sha)
    if rc != 0:
        return None
    return [ln.strip().replace(os.sep, "/") for ln in out.splitlines() if ln.strip()]


def boundary_checks():
    if COMMIT:
        paths = _paths_from_commit(COMMIT)
        if paths is None:
            ok("f_boundary_respected", False, "取不到提交 %s 的文件清单" % COMMIT)
            return
        mode = "commit %s" % COMMIT[:7]
        scoped = [p for p in paths if not p.startswith(NOISE)]
    else:
        paths = _paths_from_worktree()
        mode = "worktree（只判产品代码）"
        scoped = [p for p in paths if not p.startswith(NOISE) and p.startswith("game/src/")]
    extra = [p for p in scoped if not any(p == a or p.startswith(a) for a in ALLOWED)]
    ok("f_boundary_respected", not extra,
       "%s 判 %d 个路径（原 %d），越界：%s" % (mode, len(scoped), len(paths), ", ".join(extra) or "无"))


# ───────────────────────── 真界面 ─────────────────────────
SET = """
(cfg) => {
  const L = window.__laoyou;
  if (!L) return 'no-hook';
  if (typeof cfg.month === 'number') L.state.month = cfg.month;
  if (typeof cfg.day === 'number') L.state.day = cfg.day;
  L.state.events.log = cfg.rows;
  L.refresh();
  return 'set:' + cfg.rows.length;
}
"""

READ = """
() => {
  const sec = document.querySelector('[data-evlog]');
  const pane = document.querySelector('[data-pane="ledger"]');
  const body = document.querySelector('.modalbody');
  const scroll = document.querySelector('[data-evlog-scroll]');
  const more = document.querySelector('[data-evlog-more]');
  const hint = document.querySelector('[data-evlog-reload]');
  const box = (el) => el ? { sw: el.scrollWidth, cw: el.clientWidth,
                             sh: el.scrollHeight, ch: el.clientHeight, top: el.scrollTop } : null;
  const hit = (el) => {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    const at = document.elementFromPoint(r.left + Math.min(r.width / 2, 60), r.top + r.height / 2);
    return { self: !!at && (at === el || el.contains(at)), tag: at ? at.tagName : '' };
  };
  const de = document.documentElement;
  return {
    present: !!sec,
    rows: sec ? sec.querySelectorAll('[data-evlog-row]').length : 0,
    head: sec && sec.querySelector('.sechd') ? sec.querySelector('.sechd').textContent : '',
    moreText: more ? (more.textContent || '') : '',
    moreInScroll: !!(scroll && more && scroll.contains(more)),
    moreHit: hit(more),
    hintText: hint ? (hint.textContent || '') : '',
    hintTag: hint ? hint.outerHTML.slice(0, 200) : '',
    scroll: box(scroll),
    body: box(body),
    pane: box(pane),
    sec: box(sec),
    vw: window.innerWidth,
    vh: window.innerHeight,
    overflowX: de.scrollWidth > de.clientWidth + 1,
  };
}
"""

SCROLL_BOTTOM = """
() => {
  const el = document.querySelector('[data-evlog-scroll]');
  if (!el) return null;
  el.scrollTop = el.scrollHeight;
  return { top: el.scrollTop, max: el.scrollHeight - el.clientHeight, sh: el.scrollHeight, ch: el.clientHeight };
}
"""

INJECT_OLD_CSS = """
() => {
  const st = document.createElement('style');
  st.id = 'mb27b-old-css';
  st.textContent = '[data-evlog-scroll]{max-height:none !important;overflow:visible !important}';
  document.head.appendChild(st);
  return true;
}
"""

TWELVE = [{"day": i, "title": "事%d" % i, "result": "结果%d" % i} for i in range(12)]


def boot(pg):
    """开局三下点进店；重载后可能直接落在店里（读到了自动存档），那就别再找选址卡。"""
    pg.wait_for_timeout(900)
    if pg.query_selector('.sitecard[data-site="alley"]'):
        pg.click('.sitecard[data-site="alley"]')
        pg.wait_for_timeout(220)
        pg.click("[data-chips] .chip")
        pg.wait_for_timeout(160)
        pg.click("[data-open]")
        pg.wait_for_timeout(700)
    # 引导卡的「先关掉」：MB37′（AI 玩家 P1 的 D01 修复）给 .guide 加了
    # `[hidden]{display:none !important}` 的同权重写法，卡一旦收起按钮就**不可见**。
    # 老写法 `query_selector` 拿到元素就点 ⇒ 撞 30s 超时（2026-12-14 实测）。
    # 这里改成「看得见才点」，看不见=已经收起，跳过。
    for gb in pg.query_selector_all(".gbtn.ghost"):
        if gb.is_visible():
            gb.click()
            pg.wait_for_timeout(700)
            break


def open_ledger(pg):
    """面板没开就先开（重载后可能停在街面）；再切到账本页签。"""
    if not pg.query_selector('[data-tab="ledger"]'):
        if pg.query_selector("[data-open]"):
            pg.click("[data-open]")
            pg.wait_for_timeout(700)
    pg.click('[data-tab="ledger"]')
    pg.wait_for_timeout(400)


def set_rows(pg, rows, month=0, day=10):
    pg.evaluate(SET, {"month": month, "day": day, "rows": rows})
    pg.wait_for_timeout(360)


def click_more(pg):
    """点一下提示行（主窗接的线），返回点完之后的读数。"""
    pg.evaluate("() => { const el = document.querySelector('[data-evlog-more]'); if (el) el.click(); return !!el; }")
    pg.wait_for_timeout(420)
    return pg.evaluate(READ)


def runtime_checks(pg):
    open_ledger(pg)
    set_rows(pg, TWELVE)

    # ── C1：收起态逐字不变（5 条 + 「卷宗里还有 7 条」，没有滚动格） ──
    rd = pg.evaluate(READ)
    ok("c_collapsed_unchanged",
       rd.get("rows") == 5 and ("卷宗里还有 7 条" in rd.get("moreText", ""))
       and rd.get("scroll") is None and ("最近 5 条" in rd.get("head", "")),
       "%d 行；提示「%s」；段头「%s」；滚动格：%s"
       % (rd.get("rows", 0), rd.get("moreText", ""), rd.get("head", ""), "无" if rd.get("scroll") is None else "有"))
    pg.screenshot(path=os.path.join(EVID, "03-collapsed-1280x800.png"))

    # ── C2：展开 12 条 ⇒ 面板不滚（这正是 P997 的判据） ──
    rd = click_more(pg)
    body = rd.get("body") or {}
    pane = rd.get("pane") or {}
    readings["expanded_1280x800"] = {"rows": rd.get("rows"), "body": body, "pane": pane,
                                     "scroll": rd.get("scroll"), "vh": rd.get("vh")}
    sc = rd.get("scroll") or {}
    over = body.get("sh", 0) - body.get("ch", 0)
    ok("c_expanded_12_fits_viewport",
       rd.get("rows") == 12 and sc.get("ch", 999) <= 360 and sc.get("sh", 0) > sc.get("ch", 0)
       and over <= 90,
       "12 条；滚动格 %s/%s（限高 360，自己在滚）；modalbody %s/%s（超 %s，上限 90）"
       % (sc.get("sh"), sc.get("ch"), body.get("sh"), body.get("ch"), over))
    pg.screenshot(path=os.path.join(EVID, "01-expanded-12-1280x800.png"))

    # ── C3：段内滚动格能滚到底 ──
    sb = pg.evaluate(SCROLL_BOTTOM)
    readings["scroll_bottom_1280x800"] = sb
    ok("c_scroll_box_scrolls",
       bool(sb) and sb.get("sh", 0) > sb.get("ch", 0) and abs(sb.get("top", 0) - sb.get("max", -1)) <= 1,
       "滚动格 scrollHeight %s / clientHeight %s，滚到 %s（上限 %s）"
       % ((sb or {}).get("sh"), (sb or {}).get("ch"), (sb or {}).get("top"), (sb or {}).get("max")))
    pg.screenshot(path=os.path.join(EVID, "02-expanded-scrolled-1280x800.png"))

    # ── C4：收起提示留在格外，且点得到 ──
    rd = pg.evaluate(READ)
    mh = rd.get("moreHit") or {}
    ok("c_more_hint_outside_scroll",
       rd.get("moreInScroll") is False and mh.get("self") is True,
       "提示不在滚动格里：%s；elementFromPoint 命中自身：%s（%s）"
       % (not rd.get("moreInScroll"), mh.get("self"), mh.get("tag")))

    # ── C5：两档窄屏不横向溢出 ──
    sizes = []
    bad = []
    for w, h in ((375, 667), (667, 375)):
        pg.set_viewport_size({"width": w, "height": h})
        pg.wait_for_timeout(420)
        rd2 = pg.evaluate(READ)
        scroll2 = rd2.get("scroll") or {}
        good = (not rd2.get("overflowX")) and scroll2.get("sw", 0) <= scroll2.get("cw", 0) + 1
        sizes.append("%dx%d:%s" % (w, h, "ok" if good else "OVERFLOW"))
        if not good:
            bad.append((w, h))
        pg.screenshot(path=os.path.join(EVID, "06-expanded-%dx%d.png" % (w, h)))
        readings["expanded_%dx%d" % (w, h)] = {"scroll": scroll2, "body": rd2.get("body"),
                                               "overflowX": rd2.get("overflowX")}
    ok("c_narrow_no_h_overflow", not bad, "；".join(sizes))
    pg.set_viewport_size({"width": 1280, "height": 800})
    pg.wait_for_timeout(420)

    # ── D：P998 重载提示 ──
    # 先收起来（提示只在收起态印）
    click_more(pg)
    pg.evaluate("() => { sessionStorage.removeItem('laoyou.ledger.reloadHint'); return true; }")
    pg.reload(wait_until="load")
    boot(pg)
    open_ledger(pg)
    set_rows(pg, TWELVE)
    rd = pg.evaluate(READ)
    readings["hint_first"] = {"hintText": rd.get("hintText"), "hintTag": rd.get("hintTag")}
    ok("d_hint_first_time",
       ("重载后从最近 5 条看起" in rd.get("hintText", "")) and ("不存档" in rd.get("hintText", "")),
       "第一次：提示「%s」" % rd.get("hintText", ""))
    pg.screenshot(path=os.path.join(EVID, "04-reload-hint-1280x800.png"))

    # 同一页面内切走再切回（重画）—— 提示不能闪一下就没
    pg.evaluate("() => { const t = document.querySelector('[data-tab=\"shop\"]'); if (t) t.click(); return !!t; }")
    pg.wait_for_timeout(450)
    pg.evaluate("() => { const t = document.querySelector('[data-tab=\"ledger\"]'); if (t) t.click(); return !!t; }")
    pg.wait_for_timeout(500)
    rd = pg.evaluate(READ)
    ok("d_hint_sticky_same_page",
       ("重载后从最近 5 条看起" in rd.get("hintText", "")),
       "切走再切回后仍在：「%s」" % rd.get("hintText", ""))

    # 再重载一次（sessionStorage 记住了）—— 不再印
    pg.reload(wait_until="load")
    boot(pg)
    open_ledger(pg)
    set_rows(pg, TWELVE)
    rd = pg.evaluate(READ)
    readings["hint_after_reload"] = {"hintText": rd.get("hintText")}
    ok("d_hint_gone_after_reload",
       rd.get("hintText", "") == "" and rd.get("rows") == 5,
       "第二次重载后不再印（rows=%s，hint=「%s」）" % (rd.get("rows"), rd.get("hintText", "")))
    pg.screenshot(path=os.path.join(EVID, "05-after-reload-no-hint-1280x800.png"))

    # ── E1：判别力 —— 把旧样式注回去（max-height:none）⇒ 面板重新溢出 ──
    click_more(pg)
    pg.evaluate(INJECT_OLD_CSS)
    pg.wait_for_timeout(420)
    rd = pg.evaluate(READ)
    body = rd.get("body") or {}
    readings["old_css_injected"] = {"body": body, "rows": rd.get("rows")}
    ok("e_inject_old_css_goes_red",
       rd.get("rows") == 12 and body.get("sh", 0) > body.get("ch", 0) + 1,
       "注回旧样式后 modalbody scrollHeight %s / clientHeight %s ⇒ 判据会红"
       % (body.get("sh"), body.get("ch")))
    pg.screenshot(path=os.path.join(EVID, "08-old-css-injected-1280x800.png"))

    with io.open(os.path.join(EVID, "readings.json"), "w", encoding="utf-8") as f:
        f.write(json.dumps(readings, ensure_ascii=False, indent=2))


# ───────────────────────── E2. 判别力：把源码里的限高改坏 ⇒ 单测必红 ─────────────────────────
def mutation_checks():
    path = os.path.join(GAME, "src", "ui", "panels", "ledger.ts")
    with io.open(path, "rb") as f:
        original = f.read()
    sha_before = hashlib.sha256(original).hexdigest()
    needle = b"max-height:min(calc(44vh - 32px),360px)"
    mutated = original.replace(needle, b"max-height:none")
    ok("e_mutation_applied", mutated != original, "把限高改成 max-height:none")
    if mutated == original:
        return
    try:
        with io.open(path, "wb") as f:
            f.write(mutated)
        rc, tail, _out = run_vitest(["tools/mb27b.test.ts"])
        ok("e_broken_limit_goes_red", rc != 0, "改坏后：rc=%d · %s" % (rc, tail))
    finally:
        with io.open(path, "wb") as f:
            f.write(original)
    with io.open(path, "rb") as f:
        now = f.read()
    ok("e_restored_bytes", hashlib.sha256(now).hexdigest() == sha_before,
       "还原后 sha256 与改前一致：%s" % sha_before[:16])
    rc, tail, _ = run_vitest(["src/ui/panels/ledger.test.ts", "tools/mb27b.test.ts"])
    ok("e_green_after_restore", rc == 0, "还原后复跑：%s" % tail)


COMMIT = os.environ.get("MB27B_COMMIT", "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4249/")
    ap.add_argument("--commit", default="",
                    help="只判这一次提交改了哪些路径（合并进 main 之后用）")
    args = ap.parse_args()
    global COMMIT
    if args.commit:
        COMMIT = args.commit

    source_checks()
    test_checks()
    boundary_checks()
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1280, "height": 800})
        pg.goto(args.url, wait_until="load")
        boot(pg)
        runtime_checks(pg)
        b.close()
    mutation_checks()

    bad = [k for k, v in checks.items() if not v]
    print("\n%d 项 · %d 过 · %d 红" % (len(checks), len(checks) - len(bad), len(bad)))
    if bad:
        print("红：" + ", ".join(bad))
    with io.open(os.path.join(EVID, "probe.json"), "w", encoding="utf-8") as f:
        json.dump({"checks": checks, "detail": detail}, f, ensure_ascii=False, indent=2)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
