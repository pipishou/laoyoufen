# -*- coding: utf-8 -*-
"""批 MB26′ 探针（fork53 · P983 / P984）：账本缓存键 + 「展开全部」开关 —— 先量后判。

结论先行（读数见 docs/账本两件MB26′-2026-12-11.md）：
  P983 原前提「键没含日志内容总量」是旧的 —— 键里自 MB23′ 起就有整份日志指纹，内容一变面板必换字；
  P984 原判断「展开态切个页签就丢」不成立 —— moreShown 是模块级变量，切页签只强制重画、变量不变；
  重载后收回 5 条 ⇒ 展开态不进存档（符合判据第二条）。
本批不改产品代码；探针钉「已经成立的东西不许被改坏」，并用两条「改坏 ⇒ 变红」证明有判别力。
越界判据（批 MB27′ · P995）：按 tools/gate/OWNERS.md 归属表过滤 —— 本窗＝W3；
单写口、表外、别的窗的写入面算越界；命中 [gate-probes] / [shared] 不算。

跑法：python -X utf8 tools/gate/mb26d_probe.py --url http://localhost:4251/

两个坑（踩过，写在这里）：
  ① L.refresh() 之后面板不是同一 JS 任务里换字 —— 必须等一帧再读 DOM，否则读到的是上一版。
  ② 时钟在跑（hud.ts 的 SPEEDS 没有 0 档）：等帧期间 tick 改了 month/day，键会变，
     判别力出现假绿。所以先把 rAF 的时间戳钉死（delta 恒为 0 ⇒ 不推进分钟），帧照常回调。
"""
import argparse
import hashlib
import io
import json
import os
import subprocess
import urllib.request
import sys

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
EVID = os.path.join(GAME, "data", "evidence", "mb26d-2026-12-11")
sys.path.insert(0, HERE)
import probe_owner_check as _OWN  # 批 MB27′ · P995：越界判据按 tools/gate/OWNERS.md 过滤
COMMIT = ""
os.makedirs(EVID, exist_ok=True)

PANELS = os.path.join(GAME, "src", "ui", "panels.ts")
LEDGER = os.path.join(GAME, "src", "ui", "panels", "ledger.ts")
DISPATCH = os.path.join(GAME, "src", "ui", "panels", "dispatch.ts")

# 判别力 A：把键里的整份日志指纹整段摘掉
KEY_SEG = b'|${(s.events.log ?? []).map((r) => `${r.day}:${r.title}:${r.result}`).join("~")}'
# 判别力 B：在 ledgerHtml 入口把展开态按死
LEDGER_ANCHOR = b"export function ledgerHtml(s: GameState): string {"
LEDGER_INJECT = b"\r\n  moreShown = false; // mb26d probe"

ALLOWED = (
    "game/src/ui/panels/ledger.ts",
    "game/src/ui/panels/ledger.test.ts",
    "game/src/ui/panels.ts",
    "game/tools/mb26d.test.ts",
    "tools/gate/mb26d_probe.py",
    "docs/账本两件MB26′-2026-12-11.md",
    "game/data/evidence/mb26d-2026-12-11/",
)
NOISE = ("game/data/evidence/", ".tmp_", ".junshi/", "docs/", "tools/gate/")

CHECKS = []
DETAIL = {}


def ok(name, cond, note=""):
    CHECKS.append({"name": name, "ok": bool(cond)})
    DETAIL[name] = note
    print(("  PASS  " if cond else "  FAIL  ") + name + (("  · " + str(note)) if note else ""))
    return bool(cond)


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def read_text(path):
    with io.open(path, "r", encoding="utf-8") as f:
        return f.read()


# ─────────────────────────── 页面里的量 ───────────────────────────
READ_BODY = """  const st = window.__laoyou ? window.__laoyou.state : null;
  const sec = document.querySelector('[data-evlog]');
  const pane = document.querySelector('[data-pane="ledger"]');
  const rows = sec ? [...sec.querySelectorAll('[data-evlog-row]')].map((r) => {
    const n = r.querySelector('.lname');
    const m = r.querySelector('.lmeta');
    return (n ? n.textContent : '') + ' || ' + (m ? m.textContent : '');
  }) : [];
  const hintEl = sec ? sec.querySelector('[data-evlog-more]') : null;
  const head = sec ? (sec.querySelector('.sechd') || { textContent: '' }).textContent : '';
  return {
    tabOn: [...document.querySelectorAll('[data-tab2]')].filter((b) => b.classList.contains('on')).map((b) => b.dataset.tab2),
    paneHidden: pane ? pane.hidden : null,
    rows: rows,
    head: head,
    hint: hintEl ? (hintEl.textContent || '') : '',
    hintAct: hintEl ? (hintEl.getAttribute('data-act') || '') : '',
    today: st ? (st.month * 30 + (st.day - 1)) : -1,
    logLen: st && st.events ? (st.events.log || []).length : -1,
  };"""

SET = """(cfg) => {
  const L = window.__laoyou;
  if (!L) return 'no-hook';
  if (typeof cfg.month === 'number') L.state.month = cfg.month;
  if (typeof cfg.day === 'number') L.state.day = cfg.day;
  if (cfg.rows) L.state.events.log = cfg.rows;
  L.refresh();
  return 'set';
}"""

READ = "() => {\n" + READ_BODY + "\n}"

# 把 rAF 的时间戳钉死：帧照常回调，但 delta 恒为 0 ⇒ 分钟不推进、键不会因为时钟而变
FREEZE = """() => {
  if (window.__mb26Frozen) return 'already';
  const real = window.requestAnimationFrame.bind(window);
  let t = 0;
  window.requestAnimationFrame = (cb) => real((ts) => { if (!t) t = ts; cb(t); });
  window.__mb26Frozen = true;
  return 'frozen';
}"""


def rows_of(n):
    return [{"day": i, "title": "事%d" % i, "result": "结果%d" % i} for i in range(n)]


def try_click(pg, sel, wait=300, timeout=4000):
    try:
        pg.click(sel, timeout=timeout)
        pg.wait_for_timeout(wait)
        return True
    except Exception as e:  # noqa: BLE001
        print("    (skip %s: %s)" % (sel, str(e).splitlines()[0][:90]))
        return False


def goto(pg, url, tries=4):
    for i in range(tries):
        try:
            pg.goto(url)
            return True
        except Exception as e:  # noqa: BLE001  改源文件后 vite HMR 会整页重载，goto 可能被中断
            print("    (goto retry %d: %s)" % (i + 1, str(e).splitlines()[0][:90]))
            pg.wait_for_timeout(1500)
    return False


def boot(pg):
    pg.wait_for_timeout(900)
    try_click(pg, '.sitecard[data-site="alley"]', 220)
    try_click(pg, "[data-chips] .chip", 160)
    try_click(pg, "[data-open]", 700)
    try:
        if pg.query_selector(".gbtn.ghost"):
            try_click(pg, ".gbtn.ghost", 700)
    except Exception as e:  # noqa: BLE001  HMR 重载时执行上下文会被销毁
        print("    (boot 查询 .gbtn.ghost 撞上重载：%s)" % str(e).splitlines()[0][:90])


def open_ledger(pg):
    try_click(pg, '[data-tab="ledger"]', 400)


def must_click(pg, sel, wait=450, tries=3):
    """点得动才返回；撞上 HMR 整页重载就重试（否则一条「context was destroyed」把整轮判别力打崩）。"""
    last = ""
    for i in range(tries):
        try:
            pg.click(sel, timeout=5000)
            pg.wait_for_timeout(wait)
            return True
        except Exception as e:  # noqa: BLE001
            last = str(e).splitlines()[0][:120]
            print("    (click retry %d %s: %s)" % (i + 1, sel, last))
            pg.wait_for_timeout(1200)
    raise RuntimeError("点不到 %s：%s" % (sel, last))


def fresh_page(pg, url, settle=0, tries=3):
    """改源文件后 vite HMR 会整页重载：goto / boot / 量都可能撞上「context was destroyed」，整段重试。"""
    last = ""
    for i in range(tries):
        try:
            if settle:
                pg.wait_for_timeout(settle)
            goto(pg, url)
            boot(pg)
            open_ledger(pg)
            print("    clock:", pg.evaluate(FREEZE))
            return True
        except Exception as e:  # noqa: BLE001
            last = str(e).splitlines()[0][:120]
            print("    (fresh_page retry %d: %s)" % (i + 1, last))
            pg.wait_for_timeout(1500)
    raise RuntimeError("fresh_page 连 %d 次都失败：%s" % (tries, last))


def set_read(pg, cfg, wait=450, tries=3):
    """SET → 等一帧 → READ；读到的今明必须还是钉住的那天，否则重试"""
    want = cfg.get("month", 0) * 30 + (cfg.get("day", 10) - 1)
    rd = None
    for _ in range(tries):
        pg.evaluate(SET, cfg)
        pg.wait_for_timeout(wait)
        rd = pg.evaluate(READ)
        if rd.get("today") == want:
            return rd
    return rd


def ensure_expanded(pg, rows):
    rd = set_read(pg, {"month": 0, "day": 10, "rows": rows})
    if "只留最近" in rd.get("hint", ""):
        must_click(pg, '[data-act="ledgermore"]')
        rd = pg.evaluate(READ)
    return rd


# ─────────────────────────── A 组：源码钉 ───────────────────────────
def preflight():
    """开跑前先自证「源码是干净的」—— 上一轮探针若崩在判别力中途，注入会留在源码里，
    下一轮 B/C/D 会整片假红（这批踩过：ledger.ts 里留了一行 moreShown = false，
    结果 b_tests_pass / C 组 / D 组全红，看着像产品有 bug，其实是自己没还原）。"""
    with open(LEDGER, "rb") as f:
        led = f.read()
    with open(PANELS, "rb") as f:
        pan = f.read()
    dirty = []
    if b"mb26d probe" in led:
        dirty.append("ledger.ts 里还留着探针注入（git checkout -- game/src/ui/panels/ledger.ts 还原）")
    if KEY_SEG not in pan:
        dirty.append("panels.ts 的键里找不到日志指纹段（git checkout -- game/src/ui/panels.ts 还原）")
    src = [p for p in changed_paths() if p.startswith("game/src/")]
    if src:
        dirty.append("game/src 有未还原的改动：%s" % src)
    if dirty:
        print("  ABORT  开跑前源码不干净：")
        for d in dirty:
            print("    - " + d)
        sys.exit(2)
    print("  preflight  源码干净（无探针残留 · game/src 零改动）")


def group_a():
    panels = read_text(PANELS)
    ledger = read_text(LEDGER)
    dispatch = read_text(DISPATCH)
    at = panels.find("html = ledgerHtml(s);")
    key_win = panels[max(0, at - 1600): at + 40] if at > 0 else ""
    ok("a_key_has_log_fingerprint",
       "(s.events.log ?? []).map((r) =>" in key_win
       and "r.day}:${r.title}:${r.result}" in key_win
       and 'join("~")' in key_win,
       "键里含整份日志 day:title:result 指纹")
    ok("a_key_has_monthday_and_more",
       "${s.month}:${s.day}" in key_win
       and 'ledgerMoreShown() ? "all" : "some"' in key_win
       and "${s.gradeLevel}" in key_win
       and "${s.months.length}" in key_win,
       "键里含 今明 / 展开态 / 评级 / 月份")
    dat = panels.find("delete keys[tab]")
    show_win = panels[max(0, dat - 600): dat + 400] if dat > 0 else ""
    ok("a_show_forces_repaint",
       dat > 0 and "renderPane(lastState, lastScore)" in show_win,
       "show() 切页签删缓存后就地重画")
    t_at = ledger.find("export function toggleLedgerMore")
    t_body = ledger[t_at: ledger.find("}", t_at) + 1] if t_at > 0 else ""
    ok("a_more_is_module_level",
       "let moreShown = false;" in ledger and "moreShown = !moreShown" in t_body
       and "state" not in t_body,
       "展开态是模块级变量，toggle 不碰 state")
    ok("a_click_wired",
       'case "ledgermore"' in dispatch and "actions.toggleLedgerMore()" in dispatch,
       "dispatch 里 ledgermore 已接线")


# ─────────────────────────── B 组：单测 ───────────────────────────
def group_b():
    exe = "npx.cmd" if os.name == "nt" else "npx"  # Windows 上 npx 是个 .cmd
    r = subprocess.run(
        [exe, "vitest", "run", "--no-file-parallelism",
         "src/ui/panels/ledger.test.ts", "tools/mb26d.test.ts"],
        cwd=GAME, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    tail = (r.stdout or "")[-300:].replace("\n", " | ")
    ok("b_tests_pass", r.returncode == 0, tail)


# ─────────────────────────── C 组：P984 运行时（展开态到底丢不丢） ───────────────────────────
def c_measure(pg, url, shots=True):
    base = rows_of(12)
    out = {}
    fresh_page(pg, url)
    out["collapsed"] = set_read(pg, {"month": 0, "day": 10, "rows": base})
    if shots:
        pg.screenshot(path=os.path.join(EVID, "01-collapsed.png"))

    must_click(pg, '[data-act="ledgermore"]')
    out["expanded"] = pg.evaluate(READ)
    if shots:
        pg.screenshot(path=os.path.join(EVID, "02-expanded.png"))

    must_click(pg, '[data-tab2="shop"]', 350)
    out["on_shop_tab"] = pg.evaluate(READ)
    must_click(pg, '[data-tab2="ledger"]')
    out["after_tab_switch"] = pg.evaluate(READ)
    if shots:
        pg.screenshot(path=os.path.join(EVID, "03-after-tab-switch.png"))

    must_click(pg, "[data-mclose]", 250)
    open_ledger(pg)
    out["after_close_reopen"] = pg.evaluate(READ)
    if shots:
        pg.screenshot(path=os.path.join(EVID, "04-after-close-reopen.png"))

    fresh_page(pg, url)
    out["after_reload"] = set_read(pg, {"month": 0, "day": 10, "rows": base})
    if shots:
        pg.screenshot(path=os.path.join(EVID, "05-after-reload-collapsed.png"))
    return out


def group_c(m):
    ok("c_collapsed_5_rows",
       len(m["collapsed"]["rows"]) == 5 and "最近 5 条" in m["collapsed"]["head"]
       and any("事11" in x for x in m["collapsed"]["rows"])
       and m["collapsed"]["hintAct"] == "ledgermore",
       "收起态 5 行（最新那条在）· 段头「最近 5 条」· 提示行带 data-act")
    ok("c_expand_shows_all_12",
       len(m["expanded"]["rows"]) == 12 and "全部 12 条" in m["expanded"]["head"],
       "点提示行 ⇒ 12 行 · 段头「全部 12 条」")
    ok("c_expand_survives_tab_switch",
       len(m["after_tab_switch"]["rows"]) == 12
       and m["after_tab_switch"]["rows"] == m["expanded"]["rows"]
       and m["on_shop_tab"]["tabOn"] == ["shop"],
       "切到店务再切回账本仍是 12 行（切页签只强制重画）")
    ok("c_expand_survives_close_reopen",
       len(m["after_close_reopen"]["rows"]) == 12 and m["after_close_reopen"]["paneHidden"] is False,
       "关面板再开仍是 12 行")
    ok("c_collapsed_after_reload",
       len(m["after_reload"]["rows"]) == 5 and "最近 5 条" in m["after_reload"]["head"],
       "重载后收回 5 条 ⇒ 展开态不进存档")


# ─────────────────────────── D 组：P983 运行时（内容变 ⇒ 换字） ───────────────────────────
def d_measure(pg, shots=True):
    base = rows_of(12)
    out = {}
    out["before"] = ensure_expanded(pg, base)
    out["append"] = set_read(pg, {"month": 0, "day": 10,
                                  "rows": base + [{"day": 12, "title": "新事", "result": "新结果"}]})
    if shots:
        pg.screenshot(path=os.path.join(EVID, "06-p983-injected.png"))
    mut = rows_of(12)
    mut[0]["result"] = "结果0改过了"
    out["mutate"] = set_read(pg, {"month": 0, "day": 10, "rows": mut})
    out["delete"] = set_read(pg, {"month": 0, "day": 10, "rows": rows_of(11)})

    must_click(pg, '[data-tab2="shop"]', 250)
    set_read(pg, {"month": 0, "day": 10,
                  "rows": base + [{"day": 13, "title": "后台注入", "result": "后台结果"}]})
    must_click(pg, '[data-tab2="ledger"]')
    out["offtab"] = pg.evaluate(READ)
    return out


def group_d(m):
    ok("d_clock_pinned",
       all(m[k].get("today") == 9 for k in ("before", "append", "mutate", "delete")),
       "钉死 rAF 时间戳后，今明在四步之间没动（today 恒为 9）")
    ok("d_append_repaints",
       any("新事" in x for x in m["append"]["rows"]) and len(m["append"]["rows"]) == 13,
       "追加一条 ⇒ 不清缓存直接 refresh 也换字（%d 行）" % len(m["append"]["rows"]))
    ok("d_mutate_same_count_repaints",
       any("结果0改过了" in x for x in m["mutate"]["rows"]) and len(m["mutate"]["rows"]) == 12,
       "条数不变只改正文 ⇒ 换字")
    ok("d_delete_repaints",
       len(m["delete"]["rows"]) == 11,
       "删一条 ⇒ 行数跟着变（%d 行）" % len(m["delete"]["rows"]))
    ok("d_inject_offtab_shows_after_switch",
       any("后台注入" in x for x in m["offtab"]["rows"]),
       "别的页签上注入、切回账本 ⇒ 看得到")


# ─────────────────────────── E 组：判别力（改坏 ⇒ 变红 ⇒ 还原复绿） ───────────────────────────
def mutate(path, old, new):
    with open(path, "rb") as f:
        raw = f.read()
    if old not in raw:
        return None, raw
    return raw, raw.replace(old, new, 1)


def group_e(pg, url):
    before = sha(PANELS)
    raw, mutated = mutate(PANELS, KEY_SEG, b"")
    if raw is None:
        ok("e_log_fp_removed_goes_red", False, "键里找不到日志指纹段（锚点漂了）")
    else:
        try:
            with open(PANELS, "wb") as f:
                f.write(mutated)
            fresh_page(pg, url, settle=1800)
            m = d_measure(pg, shots=False)
            red = (not any("新事" in x for x in m["append"]["rows"])) \
                and (not any("结果0改过了" in x for x in m["mutate"]["rows"])) \
                and (len(m["delete"]["rows"]) == len(m["append"]["rows"]))
            ok("e_log_fp_removed_goes_red", red,
               "摘掉指纹后：追加 %d 行 / 改内容 %s / 删后 %d 行 —— 三条全红"
               % (len(m["append"]["rows"]), any("结果0改过了" in x for x in m["mutate"]["rows"]),
                  len(m["delete"]["rows"])))
        finally:
            with open(PANELS, "wb") as f:
                f.write(raw)
        ok("e_panels_restored_bytes", sha(PANELS) == before, "还原后 sha256 与改前一致")
        fresh_page(pg, url, settle=1800)
        m2 = d_measure(pg, shots=False)
        ok("e_green_after_restore",
           any("新事" in x for x in m2["append"]["rows"])
           and any("结果0改过了" in x for x in m2["mutate"]["rows"])
           and len(m2["delete"]["rows"]) == 11,
           "还原后追加 / 改内容 / 删条三条复绿")

    before_l = sha(LEDGER)
    raw_l, mutated_l = mutate(LEDGER, LEDGER_ANCHOR, LEDGER_ANCHOR + LEDGER_INJECT)
    if raw_l is None:
        ok("e_expand_reset_goes_red", False, "找不到 ledgerHtml 入口锚点")
    else:
        try:
            with open(LEDGER, "wb") as f:
                f.write(mutated_l)
            fresh_page(pg, url, settle=1800)
            m3 = c_measure(pg, url, shots=False)
            ok("e_expand_reset_goes_red",
               len(m3["collapsed"]["rows"]) == 5 and len(m3["expanded"]["rows"]) == 5,
               "按死展开态后：点展开仍 %d 行（应 12）" % len(m3["expanded"]["rows"]))
        finally:
            with open(LEDGER, "wb") as f:
                f.write(raw_l)
        ok("e_ledger_restored_bytes", sha(LEDGER) == before_l, "还原后 sha256 与改前一致")
        fresh_page(pg, url, settle=1800)
        m4 = c_measure(pg, url, shots=False)
        ok("e_expand_green_after_restore",
           len(m4["expanded"]["rows"]) == 12 and len(m4["after_tab_switch"]["rows"]) == 12,
           "还原后展开 12 行、切页签仍 12 行")


# ─────────────────────────── F 组：边界 ───────────────────────────
def changed_paths():
    """--commit：只数那一次提交（合并后的口径）；默认：工作树（未提交时自查）。"""
    if COMMIT:
        r = subprocess.run(["git", "-c", "core.quotepath=false", "show",
                            "--name-only", "--format=", COMMIT],
                           cwd=ROOT, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        if r.returncode != 0:
            print("    (git 读不到提交 %s：%s)" % (COMMIT, (r.stderr or "").strip()[:160]))
            return []
        return sorted({ln.strip().replace("\\", "/")
                       for ln in (r.stdout or "").splitlines() if ln.strip()})
    out = set()
    for args in (["diff", "--name-only"],
                 ["diff", "--name-only", "--cached"],
                 ["ls-files", "--others", "--exclude-standard"]):
        r = subprocess.run(["git", "-c", "core.quotepath=false"] + args,
                           cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            print("    (git 读不到路径 rc=%s：%s)" % (r.returncode, (r.stderr or "").strip()[:160]))
        for line in (r.stdout or "").splitlines():
            line = line.strip()
            if line:
                out.add(line.replace("\\", "/"))
    return sorted(out)


def group_f():
    paths = changed_paths()
    DETAIL["changed_paths"] = paths
    ok("f_probe_sees_own_new_files",
       "game/tools/mb26d.test.ts" in paths and "tools/gate/mb26d_probe.py" in paths,
       "探针自己看得见本窗新建的两个文件（防「git 读不到 ⇒ 边界判据空过」）")
    bad, notes, kinds = _OWN.judge(paths, own=ALLOWED, drop=NOISE, window="W3")  # 批 MB27′ · P995
    extra = bad
    # （旧的 NOISE/ALLOWED 双过滤已换成按 OWNERS.md 归属表判）
    ok("f_only_owned_paths_changed", not extra,
       ("越界：%s" % " | ".join(notes[:6])) if extra else ("改动全在归属表内（%s）" % _OWN.kinds_text(kinds)))
    src = [p for p in paths if p.startswith("game/src/")]
    ok("f_no_product_code_changed", not src,
       "game/src 零改动（本批只量不改）" if not src else str(src))


def needs_dev_server(url):
    """注入类判据要源码（dev server）；preview 供的是打包后的 dist。"""
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/src/ui/panels/ledger.ts", timeout=8) as r:
            ctype = r.headers.get("Content-Type") or ""
            r.read(200)
        if "javascript" in ctype.lower():
            return None
        return "Content-Type=%s（不是源码）" % ctype
    except Exception as e:  # noqa: BLE001
        return "取不到 /src/ui/panels/ledger.ts：%s" % e


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4251/")
    ap.add_argument("--commit", default="", help="只数这次提交的改动面（合并后口径）")
    ap.add_argument("--no-mutation", action="store_true", help="只跑 A/B/C/D/F，不做判别力改坏")
    args = ap.parse_args()
    global COMMIT
    COMMIT = args.commit

    print("MB26′ 探针 · %s" % args.url)
    preflight()
    group_a()
    group_b()

    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page(viewport={"width": 1280, "height": 800})
        try:
            m_c = c_measure(pg, args.url)
            group_c(m_c)
            m_d = d_measure(pg)
            group_d(m_d)
            if not args.no_mutation:
                miss = needs_dev_server(args.url)
                if miss:
                    print("    (跳过 e 组注入判据：%s)" % miss)
                    print("    要跑注入判据请起 dev：npx vite --port 4251 --strictPort")
                    return 2
                group_e(pg, args.url)
        finally:
            br.close()

    group_f()

    passed = sum(1 for c in CHECKS if c["ok"])
    total = len(CHECKS)
    print("\n%d 项 · %d 过 · %d 红" % (total, passed, total - passed))
    with io.open(os.path.join(EVID, "probe.json"), "w", encoding="utf-8") as f:
        f.write(json.dumps({"checks": CHECKS, "detail": DETAIL,
                            "passed": passed, "total": total}, ensure_ascii=False, indent=2))
    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
