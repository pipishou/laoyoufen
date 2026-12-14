# -*- coding: utf-8 -*-
"""批 MB28′（解 P1005）探针：账本段尾「更早的 N 条没记」。

连真界面（vite dev，端口 4249）。**数字不注入**：探针在页面里动态 import 真的 sim 模块
（`/src/sim/events.ts`），预填日志后调 `dismissEvent(state)`，让 sim 自己裁断、自己记账，
账本再直读 —— 所以把三处裁断注回旧写法（不记账），c_word 这一条就会红（判别力）。

为什么必须走 dev 不能走 preview：preview 是打包后的产物，页面里 import 不到源码模块。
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
import judged_at  # noqa: E402  判据·7 公共采集（视口 + 屏 + 真滚过）
if __name__ == "__main__":
    probe_watchdog.arm("mb28b")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
EVID = os.path.join(GAME, "data", "evidence", "mb28-2026-12-12")

EV = "game/src/sim/events.ts"
LED = "game/src/ui/panels/ledger.ts"
EVT = "game/src/sim/events.test.ts"
LEDT = "game/src/ui/panels/ledger.test.ts"
MB28T = "game/tools/mb28b.test.ts"

# vitest 的路径按 game/ 算（run_vitest 的 cwd 是 GAME）
V_EVT = "src/sim/events.test.ts"
V_LEDT = "src/ui/panels/ledger.test.ts"
V_MB28T = "tools/mb28b.test.ts"

checks = {}
detail = {}
readings = {}
JUDGED_AT = []


def ok(name, cond, note=""):
    checks[name] = bool(cond)
    detail[name] = note
    print(("  OK  " if cond else "  RED ") + name + ((" · " + str(note)) if note else ""))
    return bool(cond)


def read(rel):
    with io.open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read().replace("\r\n", "\n")


def read_raw(rel):
    with io.open(os.path.join(ROOT, rel), "r", encoding="utf-8", newline="") as f:
        return f.read()


def write_raw(rel, text):
    with io.open(os.path.join(ROOT, rel), "w", encoding="utf-8", newline="") as f:
        f.write(text)


def sha(rel):
    with io.open(os.path.join(ROOT, rel), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def mutate(text, old, new):
    """按文件实际的换行（这几个文件是 CRLF）做字面替换；找不到就返回 None。"""
    o = old.replace("\n", "\r\n")
    n = new.replace("\n", "\r\n")
    if o not in text:
        return None
    return text.replace(o, n)


def git(*args):
    p = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or ""), (p.stderr or "")


def run_vitest(files):
    p = subprocess.run(["npx.cmd", "vitest", "run", "--no-file-parallelism", *files],
                       cwd=GAME, capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = (p.stdout or "") + (p.stderr or "")
    tail = [ln.strip() for ln in out.splitlines() if ln.strip().startswith("Tests")]
    return p.returncode, (tail[-1] if tail else "rc=%d" % p.returncode), out


def body_of(src, sig):
    at = src.find(sig)
    if at < 0:
        return ""
    end = src.find("\n}", at)
    return src[at:end + 2] if end >= 0 else src[at:]


# ───────────────────────── A. 源码层 ─────────────────────────
def source_checks():
    ev = read(EV)
    led = read(LED)
    sites = ["function logYield(", "export function resolveEvent(", "export function dismissEvent("]
    bodies = {s: body_of(ev, s) for s in sites}
    all_call = all("trimEventLog(" in b for b in bodies.values())
    no_bare = all("length = EVENT_LOG_LIMIT" not in b for b in bodies.values())
    acc = "ev.logDropped = eventLogDropped(state) + over;" in ev
    ok("a_sim_drops", all_call and no_bare and acc,
       "三处裁断都走 trimEventLog=%s · 无裸裁断=%s · 累加=%s" % (all_call, no_bare, acc))

    exp = "export function eventLogDropped(state: GameState): number" in ev
    used = "eventLogDropped(s)" in led and 'from "../../sim/events"' in led
    word = "data-evlog-dropped" in led and "更早的 ${dropped} 条没记" in led
    ok("b_export", exp and used and word,
       "出口=%s · 账本引用=%s · 段尾文案=%s" % (exp, used, word))


# ───────────────────────── B. 单测 ─────────────────────────
def test_checks():
    rc, tail, _ = run_vitest([V_EVT, V_LEDT, V_MB28T])
    ok("f_tests", rc == 0 and tail.startswith("Tests"), tail)


# ───────────────────────── C. 真界面 ─────────────────────────
INJECT = """
async (cfg) => {
  const L = window.__laoyou;
  if (!L) return { err: 'no-hook' };
  const sim = await import('/src/sim/events.ts');
  const data = await import('/src/data/events.ts');
  const id = Array.from(data.EVENTS_BY_ID.keys())[0];
  if (!id) return { err: 'no-event' };
  const st = L.state;
  if (typeof cfg.month === 'number') st.month = cfg.month;
  if (typeof cfg.day === 'number') st.day = cfg.day;
  delete st.events.logDropped;            // 老档：没有这个字段
  st.events.log = cfg.rows;
  st.events.pending = { id: id, absDay: cfg.absDay };
  const done = sim.dismissEvent(st);      // sim 自己裁断、自己记账
  L.refresh();
  return { done: done, rows: st.events.log.length,
           dropped: sim.eventLogDropped(st),
           raw: (typeof st.events.logDropped === 'number') ? st.events.logDropped : null };
}
"""

READ = """
() => {
  const sec = document.querySelector('[data-evlog]');
  const pane = document.querySelector('[data-pane="ledger"]');
  const drop = document.querySelector('[data-evlog-dropped]');
  const more = document.querySelector('[data-evlog-more]');
  const scroll = document.querySelector('[data-evlog-scroll]');
  const hit = (el) => {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    const at = document.elementFromPoint(r.left + Math.min(r.width / 2, 60), r.top + r.height / 2);
    return { self: !!at && (at === el || el.contains(at)), tag: at ? at.tagName : '' };
  };
  let dropAfterMore = null;
  if (sec && drop) {
    const kids = Array.from(sec.children);
    const iDrop = kids.indexOf(drop);
    const iMore = more ? kids.indexOf(more) : -1;
    dropAfterMore = iDrop >= 0 && (iMore < 0 || iDrop > iMore);
  }
  const de = document.documentElement;
  return {
    pane: !!pane,
    present: !!sec,
    rows: sec ? sec.querySelectorAll('[data-evlog-row]').length : 0,
    head: sec && sec.querySelector('.sechd') ? sec.querySelector('.sechd').textContent : '',
    moreText: more ? (more.textContent || '') : '',
    dropText: drop ? (drop.textContent || '') : '',
    dropTag: drop ? drop.outerHTML.slice(0, 160) : '',
    dropInScroll: !!(scroll && drop && scroll.contains(drop)),
    dropAfterMore: dropAfterMore,
    dropHit: hit(drop),
    expanded: !!scroll,
    vw: window.innerWidth,
    vh: window.innerHeight,
    overflowX: de.scrollWidth > de.clientWidth + 1,
  };
}
"""


def rows_of(n, tag=""):
    """每批注入带一个不同的前缀：面板缓存键按日志内容算，内容不变账本不会重画。"""
    return [{"day": i, "title": "%s事%d" % (tag, i), "result": "结果%d" % i} for i in range(n)]


def boot(pg):
    pg.wait_for_timeout(900)
    if pg.query_selector('.sitecard[data-site="alley"]'):
        pg.click('.sitecard[data-site="alley"]')
        pg.wait_for_timeout(220)
        pg.click("[data-chips] .chip")
        pg.wait_for_timeout(160)
        pg.click("[data-open]")
        pg.wait_for_timeout(700)
    # 引导卡「先关掉」：MB37′ 的 D01 修复让卡收起后按钮不可见（`[hidden]{display:none}`），
    # 老写法拿到元素就点 ⇒ 撞 30s 超时。改成「看得见才点」。
    for gb in pg.query_selector_all(".gbtn.ghost"):
        if gb.is_visible():
            gb.click()
            pg.wait_for_timeout(700)
            break


def open_ledger(pg):
    """面板没开就先开；再切到账本页签。

    一律用 JS click：窄屏上弹窗内容会盖住页签条（Playwright 的可点性检查会被
    `.sechint` 拦住），DOM click 不受影响。
    """
    for _ in range(3):
        if pg.query_selector('[data-tab="ledger"]'):
            pg.evaluate("() => { const el = document.querySelector('[data-tab=\"ledger\"]'); if (el) el.click(); }")
            pg.wait_for_timeout(420)
            if pg.query_selector('[data-pane="ledger"]'):
                return True
        if pg.query_selector("[data-open]"):
            pg.evaluate("() => { const el = document.querySelector('[data-open]'); if (el) el.click(); }")
            pg.wait_for_timeout(700)
        else:
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(350)
    return False


def inject(pg, n, tag="", month=0, day=10):
    res = pg.evaluate(INJECT, {"month": month, "day": day, "absDay": day, "rows": rows_of(n, tag)})
    pg.wait_for_timeout(420)
    return res


def click_more(pg):
    pg.evaluate("() => { const el = document.querySelector('[data-evlog-more]'); if (el) el.click(); return !!el; }")
    pg.wait_for_timeout(420)
    return pg.evaluate(READ)


def shot(pg, name):
    pg.screenshot(path=os.path.join(EVID, name))


def runtime_checks(pg):
    open_ledger(pg)

    # ── C1：收起态，sim 自己裁断 23 条 ⇒ 段尾「更早的 3 条没记」 ──
    inj = inject(pg, 22, "甲")
    rd = pg.evaluate(READ)
    readings["dropped3_collapsed"] = {"inject": inj, "read": rd}
    ok("c_word",
       inj.get("dropped") == 3 and inj.get("rows") == 20 and drop_ok(rd.get("dropText"), 3),
       "sim 记账 dropped=%s · 日志 %s 条 · 段尾「%s」"
       % (inj.get("dropped"), inj.get("rows"), rd.get("dropText")))
    shot(pg, "01-dropped3-collapsed-1280x800.png")

    # ── C2：展开态也有，且排在提示行下面、不在滚动格里 ──
    rd2 = click_more(pg)
    readings["dropped3_expanded"] = rd2
    ok("e_collapsed_also",
       drop_ok(rd2.get("dropText"), 3) and rd2.get("expanded") is True
       and rd2.get("dropInScroll") is False and rd2.get("dropAfterMore") is True,
       "展开态段尾「%s」· 不在滚动格=%s · 在提示行下面=%s"
       % (rd2.get("dropText"), not rd2.get("dropInScroll"), rd2.get("dropAfterMore")))
    shot(pg, "02-dropped3-expanded-1280x800.png")
    click_more(pg)  # 收回默认的收起态

    # ── C3：数字跟着 sim 走（24 条 ⇒ 丢 5 条），不是写死的 3 ──
    inj2 = inject(pg, 24, "乙")
    rd3 = pg.evaluate(READ)
    readings["dropped5"] = {"inject": inj2, "read": rd3}
    ok("c2_number_from_sim",
       inj2.get("dropped") == 5 and drop_ok(rd3.get("dropText"), 5),
       "sim 记账 dropped=%s · 段尾「%s」" % (inj2.get("dropped"), rd3.get("dropText")))
    shot(pg, "03-dropped5-1280x800.png")

    # ── C4：一条没丢（老档没有这个字段）⇒ 整行不出现 ──
    inj3 = inject(pg, 10, "丙")
    rd4 = pg.evaluate(READ)
    readings["zero_hidden"] = {"inject": inj3, "read": rd4}
    ok("d_zero_hidden",
       inj3.get("dropped") == 0 and inj3.get("raw") is None
       and rd4.get("dropTag") == "" and rd4.get("dropText") == "",
       "dropped=%s · 字段=%s · 该行标签「%s」"
       % (inj3.get("dropped"), inj3.get("raw"), rd4.get("dropTag")))
    shot(pg, "04-no-drop-line-1280x800.png")

    # ── C5：窄屏 375×667 上这一行也在、点得到、不横向溢出 ──
    pg.set_viewport_size({"width": 375, "height": 667})
    pg.wait_for_timeout(400)
    open_ledger(pg)
    inj4 = inject(pg, 22, "丁")
    # 账本页会随内容变长（MB40′ 之后更长）：先把真正的滚动容器 .modalbody 滚到目标，
    # 再判「这一行在视口内、命中自身」。不滚就判 = 把「内容变长」误判成「被盖住」。
    # 判据·7（MB44′）：滚动由公共件做，并**用前后 scrollTop 差值**证明真滚过，不许直接写 true。
    # 本支容器写死 .modalbody（375×667 实测 scrollHeight 1015 > clientHeight 716）。
    ja = judged_at.collect(pg, "[data-evlog-dropped]", label="mb28b/375x667", expect=".modalbody")
    pg.wait_for_timeout(300)
    readings["narrow_judged_at"] = ja
    JUDGED_AT.append(ja)
    ja_ok, ja_note = judged_at.check_container(ja, ".modalbody")
    rd5 = pg.evaluate(READ)
    readings["dropped3_375x667"] = {"inject": inj4, "read": rd5}
    hit = rd5.get("dropHit") or {}
    onscreen = pg.evaluate(
        """() => { const d = document.querySelector('[data-evlog-dropped]');
                   if (!d) return null; const r = d.getBoundingClientRect();
                   return {y: Math.round(r.y), h: Math.round(r.height), vh: innerHeight,
                           inView: r.y >= 0 && r.y + r.height <= innerHeight + 1}; }""")
    ok("c_narrow_375",
       drop_ok(rd5.get("dropText"), 3) and hit.get("self") is True
       and rd5.get("overflowX") is False
       and bool(onscreen and onscreen.get("inView")) and ja_ok,
       "段尾「%s」· 滚到目标后在视口内=%s（y=%s h=%s vh=%s）· elementFromPoint 命中自身=%s · 横向溢出=%s"
       "｜判据·7 %s · %s · %s"
       % (rd5.get("dropText"), onscreen and onscreen.get("inView"),
          onscreen and onscreen.get("y"), onscreen and onscreen.get("h"),
          onscreen and onscreen.get("vh"), hit.get("self"), rd5.get("overflowX"),
          judged_at.line(ja), ja_note, ja.get("scroll_note")))
    shot(pg, "06-dropped3-375x667.png")
    pg.set_viewport_size({"width": 1280, "height": 800})
    pg.wait_for_timeout(300)


# ───────────────────────── D. 判别力 ─────────────────────────
def reload_page(pg):
    pg.reload(wait_until="load")
    pg.wait_for_timeout(900)
    boot(pg)
    open_ledger(pg)


def mutation_checks(pg):
    ev_raw = read_raw(EV)
    led_raw = read_raw(LED)
    ev_sha, led_sha = sha(EV), sha(LED)
    try:
        m = mutate(ev_raw, "  trimEventLog(state, log);",
                   "  if (log.length > EVENT_LOG_LIMIT) {\n    log.length = EVENT_LOG_LIMIT;\n  }")
        m2 = mutate(m, "  trimEventLog(state, state.events.log);",
                    "  if (state.events.log.length > EVENT_LOG_LIMIT) {\n    state.events.log.length = EVENT_LOG_LIMIT;\n  }") if m else None
        if m2 is None:
            ok("g1_sim_revert_red", False, "注不进去（源码形状变了）")
        else:
            write_raw(EV, m2)
            rc, tail, _ = run_vitest([V_EVT, V_MB28T])
            reload_page(pg)
            inj = inject(pg, 22, "戊")
            rd = pg.evaluate(READ)
            readings["old_sim"] = {"inject": inj, "read": rd}
            ok("g1_sim_revert_red",
               rc != 0 and inj.get("dropped") == 0 and rd.get("dropText") == "",
               "注回旧写法：单测 rc=%d（%s）· sim dropped=%s · 段尾「%s」"
               % (rc, tail, inj.get("dropped"), rd.get("dropText")))
            shot(pg, "05-old-sim-reverted-1280x800.png")
    finally:
        write_raw(EV, ev_raw)

    try:
        m3 = mutate(led_raw, "    ${body}${more}${reloadHint}${droppedLine}",
                    "    ${body}${more}${reloadHint}")
        if m3 is None:
            ok("g2_ui_removed_red", False, "注不进去（源码形状变了）")
        else:
            write_raw(LED, m3)
            reload_page(pg)
            inj = inject(pg, 22, "己")
            rd = pg.evaluate(READ)
            readings["old_ui"] = {"inject": inj, "read": rd}
            ok("g2_ui_removed_red",
               inj.get("dropped") == 3 and rd.get("dropText") == "",
               "账本去掉那一行：sim dropped=%s · 段尾「%s」" % (inj.get("dropped"), rd.get("dropText")))
    finally:
        write_raw(LED, led_raw)

    rc, tail, _ = run_vitest([V_EVT, V_LEDT, V_MB28T])
    reload_page(pg)
    inj = inject(pg, 22, "庚")
    rd = pg.evaluate(READ)
    ok("g3_restore_green",
       rc == 0 and sha(EV) == ev_sha and sha(LED) == led_sha
       and inj.get("dropped") == 3 and drop_ok(rd.get("dropText"), 3),
       "还原后：sha 一致=%s · 单测 %s · 段尾「%s」"
       % (sha(EV) == ev_sha and sha(LED) == led_sha, tail, rd.get("dropText")))


# ───────────────────────── E. 经济与边界 ─────────────────────────
ALLOWED = [
    "game/src/sim/events.ts",
    "game/src/sim/events.test.ts",
    "game/src/ui/panels/ledger.ts",
    "game/src/ui/panels/ledger.test.ts",
    "game/tools/mb28b.test.ts",
    # 批 MB32′ 合并后，打烊单标题行多了结算句，基础样式要兜「标题行永远一行」，
    # 改的是 hud.css（不是本批经济面）——算在允许面里，别再报越界。
    "game/src/ui/hud.css",
    "tools/gate/mb28b_probe.py",
    "docs/账本丢了多少MB28′-2026-12-12.md",
    "game/data/evidence/mb28-2026-12-12/",
]
NOISE = (".tmp_", ".junshi/")


def econ_checks():
    bal = read("game/src/data/balance.ts")
    mkt = read("game/src/sim/market.ts")
    vals = {
        "patienceScale: 1.5": "patienceScale: 1.5," in bal,
        "queueMax: 12": "queueMax: 12," in bal,
        "MARKET_CAP = 0.35": "export const MARKET_CAP = 0.35;" in mkt,
        "MARKET_CHANCE = 0.34": "const MARKET_CHANCE = 0.34;" in mkt,
    }
    ok("h_econ", all(vals.values()),
       "四常量原值：%s" % "；".join("%s=%s" % (k, v) for k, v in vals.items()))


def changed_paths(commit=None):
    """工作树口径；给了 commit 就只数那一次提交（合并进 main 之后工作树是干净的，
    再拿「工作树 vs 起点」量归属会把自己判成「该动没动」）。"""
    if commit:
        _rc, out, _err = git("show", "--name-only", "--format=", commit)
        return [ln.strip().replace(os.sep, "/") for ln in out.splitlines() if ln.strip()]
    paths = []
    for args in (("diff", "--name-only"), ("diff", "--name-only", "--cached"),
                 ("ls-files", "--others", "--exclude-standard")):
        _rc, out, _err = git(*args)
        for ln in out.splitlines():
            if ln.strip():
                paths.append(ln.strip().replace(os.sep, "/"))
    return paths


def drop_ok(text, n):
    """段尾文案判据（批 MB32′ 起放宽，理由写在 docstring）：
    原来断言的是全等 `"更早的 N 条没记"`；MB30′（P1015）之后段尾会带日期，
    变成 `"更早的 N 条没记（1 月 10 日）"`。本探针要守的是「丢了几条说得清」，
    不是「后面不许有日期」——所以改成：前缀必须是 `更早的 N 条没记`，
    若带后缀，必须是一个括号里的东西（日期），不许是别的字。"""
    head = "更早的 %d 条没记" % n
    if not isinstance(text, str) or not text.startswith(head):
        return False
    tail = text[len(head):].strip()
    return tail == "" or (tail.startswith("（") and tail.endswith("）"))


def scope_checks(commit=None):
    paths = changed_paths(commit)
    scoped = [p for p in paths if not p.startswith(NOISE)]
    # 批 MB32′ 起：证据 / 探针 / 文档三个目录是各批的公共产物，跨批运行时它们必然出现在
    # 工作树里，不该算「越界」。这里只看**代码面**（game/src、game/tools）。
    # 批 MB35′ 收口补：`runs/`（各批验收三件套）与 `deploy/`（部署脚本）也是公共产物，
    # 跨批复跑时它们必然出现在工作树里（踩过：i_scope 把 runs/mb34 判成越界，记 P1067）。
    ARTIFACT = ("game/data/evidence/", "tools/gate/", "docs/", "game/tools/", "game/data/",
                "runs/", "deploy/")
    code = [p for p in scoped if not p.startswith(ARTIFACT)]
    extra = [p for p in code if not any(p == a or p.startswith(a) for a in ALLOWED)]
    must = [EV, EVT, LED, LEDT]
    missing = [] if not commit else [p for p in must if p not in paths]
    ok("i_scope", not extra and not missing,
       "%s代码面 %d 个路径（工作树共 %d）· 越界：%s · 该动没动：%s"
       % ("提交 %s · " % commit[:8] if commit else "", len(code), len(paths),
          ", ".join(extra) or "无", ", ".join(missing) or "无"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4249/")
    ap.add_argument("--commit", default="", help="合并进 main 之后用它数自己那一次提交的改动面")
    ap.add_argument("--no-scope", action="store_true", help="跨批复跑时跳过归属自检（工作树属于别的批次，i_scope 必然误报）")
    args = ap.parse_args()

    os.makedirs(EVID, exist_ok=True)
    source_checks()
    test_checks()
    econ_checks()
    if args.no_scope:
        # 批 MB35′ 收口：本探针被当作「老批回归」复跑时，工作树里是别的批次的改动，
        # 归属自检（i_scope）与它无关，会必然误报（MB35′ 收口时踩到，记 P1067）。
        print("SKIP i_scope · 跨批复跑（工作树不属于本批），归属自检见本批当次回执")
    else:
        scope_checks(args.commit or None)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1280, "height": 800})
        pg.goto(args.url, wait_until="load")
        boot(pg)
        runtime_checks(pg)
        mutation_checks(pg)
        b.close()

    bad = [k for k, v in checks.items() if not v]
    print("\n%d 项 · %d 过 · %d 红" % (len(checks), len(checks) - len(bad), len(bad)))
    if bad:
        print("红：" + ", ".join(bad))
    with io.open(os.path.join(EVID, "probe.json"), "w", encoding="utf-8") as f:
        json.dump({"checks": checks, "detail": detail,
                   "judged_at": JUDGED_AT,
                   "judged_at_rule": "判据·7（docs/23 §六）：视口 + 屏 + 判前**真滚过**（scrollIntoView 前后各读一次 "
                                     "scrollTop，差值 ≠ 0 才算）· 容器写死 .modalbody（375×667）· 采集件 tools/gate/judged_at.py"},
                  f, ensure_ascii=False, indent=2)
    with io.open(os.path.join(EVID, "readings.json"), "w", encoding="utf-8") as f:
        json.dump(readings, f, ensure_ascii=False, indent=2)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
