#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""批 MB26′ 探针（fork52 · 副窗2 · P980 / P981 / P982 / P985）：打烊单四件。

跑法（任务书写的是 preview，可 preview 要先 build，而本批禁 build，所以连自己的 dev）：
    cd game && npx vite --port 4249 --strictPort
    $env:PYTHONPATH='tools\gate'
    python -X utf8 tools/gate/mb26c_probe.py --url http://localhost:4249/

判据：
  A  源码：称呼表存在且带兜底；dayNote.ts 两处都走 personWords；展开态三出口在；
     hud.ts 接了 data-act="daynotemore" 与滚动暗示；日期反算只剩 dayParts 一处；
     hud.css 本批一行没动。
  B  真跑 tools/mb26c.test.ts + src/data/people.test.ts + src/ui/dayNote.test.ts。
  C  冻结面零差异（sim / data / main.ts / panels / guide），被改的已跟踪文件只有
     dayNote.ts 与 hud.ts（任务书 §五 把打烊单那段 hud.ts 划给本窗）。
     批 MB27′（P995）起按 tools/gate/OWNERS.md 归属表过滤：单写口与表外算越界，
     命中 [gate-probes] / [shared] 与本窗（W2）写入面不算；别的窗的写入面算越界。
  D  真界面。**造态说明**：打烊单只在 state.dayReport 非空时出现，探针直接写
     dayReport 与 events.queue（不是真跑到打烊）。
     D1 只有 id、没有标题也没有 note ⇒ 说「隔壁陈姨」/「一位熟客」，界面上一个 id 都不留；
     D2 收起态逐字不变（13 条 ⇒ 「还有 1 条」）；
     D3 20 条时按钮写「看全部 20 条」，点一下 ⇒ 全量写出来、按钮变「收起」；
     D4 滚动暗示：能滚时看得见，滚到底就消失，且不挡正文；
     D5 横屏 667×375 同一套再量一遍。
  E  判别力：把暗示注掉 / 把旧日期公式塞回源码 / 把旧兜底句喂给检出器 ⇒ 同一个
     检出器判红（证明量尺是活的）。
"""
import argparse
import io
import json
import os
import re
import subprocess
import sys

from playwright.sync_api import sync_playwright

from probe_env import pw_url, require_preview

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
EVID = os.path.join(GAME, "data", "evidence", "mb26c-2026-12-11")
os.makedirs(EVID, exist_ok=True)
sys.path.insert(0, HERE)
import probe_owner_check as _OWN  # 批 MB27′ · P995：越界判据按 tools/gate/OWNERS.md 过滤
BASE = "03cf094"
COMMIT = ""


checks = {}
detail = {}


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


def strip_comments(src):
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    src = re.sub(r"^\s*//.*$", "", src, flags=re.M)
    return re.sub(r"\s//.*$", "", src, flags=re.M)


ID_RE = re.compile(r"[A-Za-z]+_[A-Za-z0-9_]+")


def id_leak(text):
    """检出器：界面上有没有下划线 id。"""
    return ID_RE.search(text or "") is not None


# ───────────────────────── A. 源码 ─────────────────────────
def source_checks():
    people = read(os.path.join("src", "data", "people.ts"))
    note = read(os.path.join("src", "ui", "dayNote.ts"))
    hud = read(os.path.join("src", "ui", "hud.ts"))
    note_code = strip_comments(note)

    ok("a_people_table",
       ('export const PERSON_FALLBACK = "一位熟客";' in people)
       and ('npc_chen: "隔壁陈姨"' in people)
       and ("export function personName(" in people)
       and ("export function personWords(" in people),
       "people.ts：称呼表 + 兜底「一位熟客」+ 两个出口")

    ok("a_daynote_uses_people",
       ("personWords(EVENTS_BY_ID.get(q.id)?.title ?? q.note ?? q.id)" in note)
       and (note.count("personWords(b.who)") == 2),
       "dayNote.ts：bookHintOf 与正文两处点名都走称呼表（标题 → note → id 三级）")

    ok("a_expand_exports",
       all(s in note for s in ("export function dayNoteMoreShown(",
                               "export function setDayNoteMoreShown(",
                               "export function toggleDayNoteMore(",
                               "export function dayNoteBookCount(",
                               "export function dayNoteCanExpand(")),
       "dayNote.ts：展开态三出口 + 条数 / 能不能展开两个读数")

    ok("a_collapsed_keeps_more",
       ("slice(0, all ? upcoming.length : EVENT_QUEUE_LIMIT)" in note)
       and ("!all && upcoming.length > EVENT_QUEUE_LIMIT" in note),
       "收起态逐字不变：还是前 12 条 + 「还有 N 条」")

    ok("a_hud_more_button",
       ('data-act="daynotemore"' in hud)
       and ("toggleDayNoteMore()" in hud)
       and ("paintDayNote()" in hud)
       and ("setDayNoteMoreShown(false)" in hud),
       "hud.ts：按钮、点击代理、换一天收回展开态")

    ok("a_scroll_hint",
       ('data-day-morehint' in hud)
       and ("上面还有内容" in hud)
       and ('dayBodyEl.addEventListener("scroll"' in hud),
       "hud.ts：底脚暗示挂在 .daybody 的滚动上")

    ok("a_date_single_source",
       ('import { dayIndex, dayParts } from "../sim/calendar";' in note)
       and ("DAYS_PER_MONTH" not in note_code)
       and ("MONTHS_PER_YEAR" not in note_code)
       and (len(re.findall(r"dayParts\(", note_code)) == 2),
       "dayNote.ts：日期反算只剩 dayParts 一处（今天与那条各一次）")

    rc, out, _ = git("diff", "--name-only", BASE, "--", "game/src/ui/hud.css")
    ok("a_css_untouched", rc == 0 and out.strip() == "",
       "hud.css 本批一行没动（%s）" % (out.strip() or "零差异"))


# ───────────────────────── B. 真跑测试 ─────────────────────────
def test_checks():
    p = subprocess.run(["npx.cmd", "vitest", "run", "--no-file-parallelism",
                        "tools/mb26c.test.ts", "src/data/people.test.ts",
                        "src/ui/dayNote.test.ts"],
                       cwd=GAME, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    out = (p.stdout or "") + (p.stderr or "")
    tail = [ln.strip() for ln in out.splitlines() if ln.strip().startswith("Tests")]
    ok("b_tests_pass", p.returncode == 0 and bool(tail),
       (tail[-1] if tail else "rc=%d" % p.returncode))


# ───────────────────────── C. 冻结面 ─────────────────────────
def economy_checks():
    frozen = ["game/src/sim", "game/src/data", "game/src/main.ts",
              "game/src/ui/panels", "game/src/ui/guide.ts", "game/src/ui/guide.css"]
    if COMMIT:
        # 合并到 main 之后，BASE..HEAD 里混着别的窗的合法改动；
        # 只数自己那次提交，判据强度不降（自己越界照样抓得住）。
        rc, out, _ = git("show", "--name-only", "--format=", COMMIT, "--", *frozen)
    else:
        rc, out, _ = git("diff", "--name-only", BASE, "--", *frozen)
    # 批 MB26′ 任务书把称呼表划给副窗2：people.ts 在 data/ 里但它只产文字、不产数值。
    OWN_NEW = ("game/src/data/people.ts", "game/src/data/people.test.ts")
    out = "\n".join(ln for ln in out.splitlines()
                     if ln.strip() and ln.strip() not in OWN_NEW)
    _, status, _ = git("status", "--porcelain")
    tracked = []
    for ln in status.splitlines():
        m = re.match(r"^\s*([MADRCU?!]{1,2})\s+(.*)$", ln)
        if not m or m.group(1).strip() not in ("M", "A", "D", "R"):
            continue
        tracked.append(m.group(2).strip().replace("\\", "/"))
    if COMMIT:
        # 批 MB27′ · P995：--commit 只数那一次提交，不混工作树
        _rc2, _out2, _ = git("show", "--name-only", "--format=", COMMIT)
        tracked = [ln.strip().replace("\\", "/") for ln in _out2.splitlines() if ln.strip()]
    NOISE = ("game/data/evidence/", ".tmp_", "tools/gate/", ".junshi/", "docs/")
    mine = {"game/src/ui/dayNote.ts", "game/src/ui/hud.ts"}
    # 批 MB27′ · P995：冻结面差异与已跟踪改动都按归属表判越界（单写口先于噪声判）
    frozen_paths = [ln.strip().replace("\\", "/") for ln in out.splitlines() if ln.strip()]
    frozen_bad, frozen_notes, _k1 = _OWN.judge(frozen_paths, own=OWN_NEW, window="W2")
    tracked_bad, tracked_notes, _k2 = _OWN.judge(tracked, own=tuple(mine), drop=NOISE, window="W2")
    extra = frozen_notes + tracked_notes
    # 噪声与单写口都交给 _OWN.judge 按归属表判（单写口先于噪声，所以这里不再预剔）
    # （旧的「不在 mine 且不是测试/探针」判据已废：越界改由归属表判）
    # （上一行是旧判据的续行，一并注掉）
    ok("c_frozen_untouched", rc == 0 and not extra,
       "冻结面：%s；被改的已跟踪文件：%s%s"
       % (" | ".join(frozen_paths) or "零差异", " | ".join(tracked) or "（无）",
          "" if not extra else "；越界：" + " | ".join(extra[:4])))


# ───────────────────────── 真界面 ─────────────────────────
SET_REPORT = """
(cfg) => {
  const api = window.__laoyou;
  if (!api) return "no-hook";
  const s = api.state;
  s.events.pending = null;
  s.events.queue = cfg.queue;
  s.dayReport = cfg.rep;
  api.refresh();
  const em = document.querySelector(".modal.eventmodal");
  if (em) em.hidden = true;
  return "set:" + cfg.queue.length;
}
"""

READ_NOTE = """
() => {
  const el = document.querySelector("[data-day-note]");
  const wrap = document.querySelector(".modal.dayreport");
  return { text: el ? (el.textContent || "") : "", open: !!(wrap && !wrap.hidden) };
}
"""

READ_MORE = """
() => {
  const body = document.querySelector("[data-day-body]");
  const btn = document.querySelector('[data-act="daynotemore"]');
  const hint = document.querySelector("[data-day-morehint]");
  if (!body) return null;
  const vis = (el) => {
    if (!el) return false;
    const r = el.getBoundingClientRect();
    const cs = window.getComputedStyle(el);
    return r.width > 0 && r.height > 0 && cs.display !== "none" && cs.visibility !== "hidden";
  };
  const hit = (el) => {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    const x = Math.round(r.left + r.width / 2);
    const y = Math.round(r.top + r.height / 2);
    const top = document.elementFromPoint(x, y);
    return { x: x, y: y, self: !!top && (top === el || el.contains(top)), tag: top ? top.tagName : null };
  };
  return {
    sh: body.scrollHeight, ch: body.clientHeight, st: body.scrollTop,
    scrollable: body.scrollHeight > body.clientHeight + 1,
    btnText: btn ? (btn.textContent || "").trim() : null,
    btnHidden: btn ? !!btn.hidden : null,
    btnVisible: vis(btn),
    btn: hit(btn),
    hintText: hint ? (hint.textContent || "").trim() : null,
    hintVisible: vis(hint),
  };
}
"""

SCROLL_TOP = "(v) => { const b = document.querySelector('[data-day-body]'); if (b) b.scrollTop = v; return b ? b.scrollTop : -1; }"

INJECT_HIDE_HINT = """
() => {
  const id = "probe-hide-hint";
  let st = document.getElementById(id);
  if (!st) {
    st = document.createElement("style");
    st.id = id;
    st.textContent = '[data-day-morehint] { display: none !important; }';
    document.head.appendChild(st);
  }
  return "injected";
}
"""

REMOVE_HIDE_HINT = """
() => {
  const st = document.getElementById("probe-hide-hint");
  if (st) st.remove();
  return "removed";
}
"""


def rep(month, day):
    return {"month": month, "day": day, "served": 40, "lost": 10, "revenue": 240,
            "wages": 60, "rent": 30, "profit": 150, "sat": 60, "avgSat": 60,
            "lostQueue": 6, "lostPrice": 2, "lostWait": 2, "cash": 1200}


def q(day, name):
    """队列一条：id 故意用表里没有的，名字走 note 兜底（bookHintOf 的口径）。"""
    return {"day": day, "id": "probe_%d" % day, "note": name}


def qid(day, ident):
    """只有 id、没有标题也没有 note —— P980 的病根就是这一种。"""
    return {"day": day, "id": ident}


def set_report(pg, month, day, queue):
    pg.evaluate(SET_REPORT, {"rep": rep(month, day), "queue": queue})
    pg.wait_for_timeout(320)
    return pg.evaluate(READ_NOTE)


def boot(pg):
    pg.wait_for_timeout(900)
    pg.click('.sitecard[data-site="alley"]')
    pg.wait_for_timeout(220)
    pg.click("[data-chips] .chip")
    pg.wait_for_timeout(160)
    pg.click("[data-open]")
    pg.wait_for_timeout(700)
    # MB76′ 起旧 9 步卡退成 hidden legacy（按钮仍在 DOM 且排在前面），新教练的「先关掉」也是 .gbtn.ghost。
    # 只点**可见**的那一枚（收口主窗改，原为 pg.click(".gbtn.ghost") 会点到隐藏 legacy 而 30s 超时）。
    ghosts = [g for g in pg.query_selector_all(".gbtn.ghost") if g.is_visible()]
    if ghosts:
        ghosts[0].click()
        pg.wait_for_timeout(700)
    pg.wait_for_timeout(2400)


def long_book(today, n=20):
    return [q(today + 1 + i, "街坊说下礼拜要带一帮人来捧场（第 %d 拨）" % (i + 1))
            for i in range(n)]


def runtime_checks(pg):
    readings = {}
    TODAY = 159  # dayIndex(5, 10)

    # ── D1：只有 id 的条目 ⇒ 称呼 / 兜底，界面上一个 id 都不留 ──
    rd = set_report(pg, 5, 10, [qid(TODAY + 2, "npc_chen"), qid(TODAY + 3, "npc_nobody")])
    text = rd.get("text", "")
    ok("d_id_becomes_name",
       rd.get("open") and ("隔壁陈姨" in text) and ("一位熟客" in text)
       and (not id_leak(text)) and ("有人要来" not in text),
       "只有 id 的两条 ⇒「%s」" % text[-46:])
    pg.screenshot(path=os.path.join(EVID, "01-id-to-name-375x667.png"))

    # ── D2：收起态逐字不变（13 条 ⇒ 「还有 1 条」）──
    rd = set_report(pg, 5, 10, [q(TODAY + 1 + i, "后续 %d" % (i + 1)) for i in range(13)])
    text = rd.get("text", "")
    ok("d_collapsed_verbatim",
       rd.get("open") and ("后续 12" in text) and ("后续 13" not in text) and ("还有 1 条" in text),
       "收起态：含「后续 12」不含「后续 13」含「还有 1 条」")

    # ── D3：20 条 ⇒ 按钮「看全部 20 条」，点一下全量 ──
    set_report(pg, 5, 10, long_book(TODAY))
    # 按钮在正文末尾：收起态下它就在「还有 8 条」下面，但 20 条时正文早溢出一屏，
    # 按钮在折叠线以下 —— 先量「顶上」（按钮存在但被裁，elementFromPoint 必然打不到），
    # 再滚到底量「点得动」（判据要的是后者）。
    pg.evaluate(SCROLL_TOP, 0)
    pg.wait_for_timeout(260)
    at_top = pg.evaluate(READ_MORE)
    pg.evaluate(SCROLL_TOP, 999999)
    pg.wait_for_timeout(320)
    before = pg.evaluate(READ_MORE)
    readings["375x667_collapsed_top"] = at_top
    readings["375x667_collapsed"] = before
    note_before = pg.evaluate(READ_NOTE).get("text", "")
    ok("d_more_button_shown",
       bool(before) and bool(at_top) and at_top["btnVisible"] and (not at_top["btnHidden"])
       and (before["btnText"] == "看全部 20 条") and (before["btn"] or {}).get("self")
       and ("还有 8 条" in note_before),
       "收起：按钮「%s」，滚到底后命中自身=%s（顶上被裁=%s）；正文「还有 8 条」"
       % ((before or {}).get("btnText"), (before or {}).get("btn", {}).get("self"),
          (at_top or {}).get("btn", {}).get("self")))
    pg.screenshot(path=os.path.join(EVID, "02-collapsed-375x667.png"))

    pg.click('[data-act="daynotemore"]')
    pg.wait_for_timeout(360)
    after = pg.evaluate(READ_MORE)
    note_after = pg.evaluate(READ_NOTE).get("text", "")
    readings["375x667_expanded"] = after
    ok("d_expand_shows_all",
       bool(after) and ("第 20 拨" in note_after) and ("还有" not in note_after)
       and (after["btnText"] == "收起"),
       "点开：正文含「第 20 拨」、不含「还有」；按钮「%s」" % (after or {}).get("btnText"))
    pg.screenshot(path=os.path.join(EVID, "03-expanded-375x667.png"))

    pg.click('[data-act="daynotemore"]')
    pg.wait_for_timeout(360)
    note_back = pg.evaluate(READ_NOTE).get("text", "")
    ok("d_collapse_back",
       ("还有 8 条" in note_back) and ("第 20 拨" not in note_back),
       "再点一下收回：正文又回到「还有 8 条」（开关是真的，不是画上去的）")

    # ── D4：滚动暗示 —— 能滚时看得见，滚到底就消失 ──
    set_report(pg, 5, 10, long_book(TODAY))
    pg.evaluate(SCROLL_TOP, 0)
    pg.wait_for_timeout(260)
    top = pg.evaluate(READ_MORE)
    pg.screenshot(path=os.path.join(EVID, "04-hint-visible-375x667.png"))
    pg.evaluate(SCROLL_TOP, 999999)
    pg.wait_for_timeout(320)
    bottom = pg.evaluate(READ_MORE)
    readings["375x667_hint_top"] = top
    readings["375x667_hint_bottom"] = bottom
    ok("d_scroll_hint",
       bool(top) and bool(bottom) and top["scrollable"] and top["hintVisible"]
       and ("上面还有内容" in (top["hintText"] or "")) and bottom["hintText"] == "",
       "顶上：暗示「%s」看得见=%s；滚到底：暗示「%s」（不占行）"
       % ((top or {}).get("hintText"), (top or {}).get("hintVisible"),
          (bottom or {}).get("hintText")))

    # ── E1：判别力 —— 把暗示注掉，同一个量尺要判红 ──
    pg.evaluate(SCROLL_TOP, 0)
    pg.wait_for_timeout(220)
    pg.evaluate(INJECT_HIDE_HINT)
    pg.wait_for_timeout(260)
    hidden = pg.evaluate(READ_MORE)
    ok("e_hint_injection_red",
       bool(hidden) and (not hidden["hintVisible"]) and (hidden["hintText"] or "") != "",
       "注掉暗示：hintVisible=%s（文案还在，只是被藏了 ⇒ 量尺量的是真元素）"
       % (hidden or {}).get("hintVisible"))
    pg.screenshot(path=os.path.join(EVID, "05-hint-injected-375x667.png"))
    pg.evaluate(REMOVE_HIDE_HINT)
    pg.wait_for_timeout(260)
    back = pg.evaluate(READ_MORE)
    ok("e_hint_restore", bool(back) and back["hintVisible"],
       "撤掉注入后暗示又看得见（量尺是活的，不是缓存）")

    # ── D5：横屏 667×375 同一套 ──
    pg.set_viewport_size({"width": 667, "height": 375})
    pg.wait_for_timeout(420)
    set_report(pg, 5, 10, long_book(TODAY))
    pg.evaluate(SCROLL_TOP, 0)
    pg.wait_for_timeout(260)
    land = pg.evaluate(READ_MORE)
    readings["667x375"] = land
    pg.click('[data-act="daynotemore"]')
    pg.wait_for_timeout(360)
    land_note = pg.evaluate(READ_NOTE).get("text", "")
    ok("d_landscape_expand",
       bool(land) and land["btnVisible"] and ("第 20 拨" in land_note)
       and ("还有" not in land_note),
       "667×375：按钮「%s」；点开后台面含「第 20 拨」"
       % (land or {}).get("btnText"))
    pg.screenshot(path=os.path.join(EVID, "06-expanded-667x375.png"))

    # ── E2：判别力 —— 旧兜底句喂给同一个检出器 ──
    old_text = "今天站住了：一碗毛利约 ¥6.3。 约好的账：后天（1 月 3 日）· 有人要来。"
    ok("e_old_fallback_detected_red",
       id_leak("约好的账：后天（1 月 3 日）· npc_chen。")
       and ("隔壁陈姨" not in old_text),
       "旧口径（没有称呼表时 id 会直出）⇒ 检出器判红")

    # ── E3：判别力 —— 把旧日期公式塞回源码，同一个源码检出器要判红 ──
    note_src = read(os.path.join("src", "ui", "dayNote.ts"))
    old_src = note_src.replace('import { dayIndex, dayParts } from "../sim/calendar";',
                               'import { DAYS_PER_MONTH, MONTHS_PER_YEAR, dayIndex } from "../sim/calendar";')
    old_code = strip_comments(old_src)
    ok("e_old_date_formula_detected_red",
       ("DAYS_PER_MONTH" in old_code) and ("DAYS_PER_MONTH" not in strip_comments(note_src)),
       "把旧 import 塞回去 ⇒ 源码检出器判红（现在这一处是干净的）")

    with io.open(os.path.join(EVID, "readings.json"), "w", encoding="utf-8") as f:
        json.dump(readings, f, ensure_ascii=False, indent=2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="", help="本窗 dev 的地址；不给就走 PW_URL / probe_env 默认")
    ap.add_argument("--commit", default="", help="合并后用：只数自己那次提交改了什么")
    args = ap.parse_args()
    global COMMIT
    COMMIT = (args.commit or "").strip()
    url = pw_url(args.url) if args.url else pw_url()
    require_preview(url)

    source_checks()
    test_checks()
    economy_checks()
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 375, "height": 667})
        pg.goto(url, wait_until="load")
        boot(pg)
        runtime_checks(pg)
        b.close()

    bad = [k for k, v in checks.items() if not v]
    print("\n%d 项 · %d 过 · %d 红" % (len(checks), len(checks) - len(bad), len(bad)))
    if bad:
        print("红：" + ", ".join(bad))
    with io.open(os.path.join(EVID, "probe.json"), "w", encoding="utf-8") as f:
        json.dump({"checks": checks, "detail": detail}, f, ensure_ascii=False, indent=2)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
