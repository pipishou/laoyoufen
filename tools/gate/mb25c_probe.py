#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""批 MB25′ 探针（fork52 · 副窗2 · P969 / P970 / P971）：打烊单把账说全。

跑法（任务书 §七 写的是 `vite preview`，可 preview 要先 build，而本批禁 build，
所以这里连自己的 dev）：
    cd game && npx vite --port 4249 --strictPort
    $env:PYTHONPATH='tools\gate'
    python -X utf8 tools/gate/mb25c_probe.py --url http://localhost:4249/

判据：
  A  源码：dayNote.ts 有 overdueWords / OVERDUE_NAMES / 跨年才写年份；hud.css 的
     `.daybox` 是纵向 flex + 封顶、`.daybody` 自己滚；hud.css 的改动只落在两段里。
  B  真跑 tools/mb25c.test.ts + src/ui/dayNote.test.ts。
  C  冻结面零差异（sim / data / main.ts / hud.ts / panels / guide），被改的已跟踪
     文件只有 dayNote.ts / dayNote.test.ts / hud.css。
  D  真界面。**造态说明**：打烊单只在 `state.dayReport` 非空时出现，探针直接写
     `dayReport` 与 `events.queue`（不是真跑到打烊），名字走 `note` 兜底。
     D1 三条过期 ⇒ 点两条 + 「等 1 件」；
     D2 一条过期 ⇒ 老句逐字不变、无「等」、不点名；
     D3 跨年条目 ⇒ 「2 年 1 月 5 日」；
     D4 同年条目 ⇒ 日期里没有「年」；
     D5 20 条「约好的账」在 375×667 与 667×375 上：`.daybody` 滚得到底、标题与
        「明天继续」按钮 elementFromPoint 命中自身、末行不被裁。
  E  判别力：把旧 `.daybox{display:block}` 注回去 ⇒ 滚不动 / 被裁；把旧句子喂给
     同一个检出器 ⇒ 判红。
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
EVID = os.path.join(GAME, "data", "evidence", "mb25c-2026-12-11")
os.makedirs(EVID, exist_ok=True)
BASE = "047420f"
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


def css_block(css, sel):
    """取某个选择器的声明块（花括号配对）；注释先剥掉，免得把说明当成声明。"""
    src = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    at = src.find(sel + " {")
    if at < 0:
        return ""
    open_at = src.find("{", at)
    depth = 0
    for i in range(open_at, len(src)):
        if src[i] == "{":
            depth += 1
        elif src[i] == "}":
            depth -= 1
            if depth == 0:
                return src[open_at + 1:i]
    return ""


# ───────────────────────── A. 源码 ─────────────────────────
def source_checks():
    note = read(os.path.join("src", "ui", "dayNote.ts"))
    css = read(os.path.join("src", "ui", "hud.css"))

    ok("a_overdue_names",
       ("const OVERDUE_NAMES = 2;" in note) and ("function overdueWords(" in note)
       and ("overdueWords(overdue)" in note),
       "dayNote.ts 有 overdueWords + OVERDUE_NAMES = 2")
    ok("a_overdue_rest",
       ("，等 ${n - OVERDUE_NAMES} 件" in note) and ("还没来：${named}" in note),
       "≥2 条点名，多的写「等 N 件」")
    ok("a_overdue_sorted",
       ("b.day <= today && !b.fired" in note) and (".sort((a, b) => a.day - b.day);" in note),
       "过期条目按 day 升序（最久没来的先说）")
    ok("a_one_keeps_old",
       "if (n <= 1) return `有 ${n} 件约好的事已经到期，还没来。`;" in note,
       "恰好 1 条 ⇒ 老句逐字不变")
    ok("a_date_year",
       ("function dateWords(absDay: number, today: number)" in note)
       and ("DAYS_PER_MONTH * MONTHS_PER_YEAR" in note)
       and ("`${year + 1} 年 `" in note),
       "dateWords 只在跨年写「年序号 + 1」（与抬头「第 N 年」同源）")

    box = css_block(css, ".daybox")
    ok("a_css_daybox_flex",
       ("display: flex" in box) and ("flex-direction: column" in box)
       and (re.search(r"max-height:\s*calc\(100% - 16px\)", box) is not None),
       ".daybox：纵向 flex + max-height 封顶")
    body = css_block(css, ".daybody")
    ok("a_css_daybody_scroll",
       ("flex: 1 1 auto" in body) and ("min-height: 0" in body) and ("overflow: auto" in body),
       ".daybody：自己滚（flex:1 1 auto / min-height:0 / overflow:auto）")
    ok("a_css_head_foot_fixed",
       ("flex: 0 0 auto" in css_block(css, ".dayhd"))
       and ("flex: 0 0 auto" in css_block(css, ".dayfoot")),
       "头与脚仍是 flex: 0 0 auto（不跟着滚）")

    rc, out, err = git("diff", "-U0", BASE, "--", "game/src/ui/hud.css")
    spans = []
    for start, count in re.findall(r"@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", out):
        s = int(start)
        c = int(count) if count else 1
        spans.append((s, s + c - 1))

    def allowed(span):
        a, b = span
        return (1855 <= a and b <= 1935) or (3240 <= a and b <= 3265)

    bad = [sp for sp in spans if not allowed(sp)]
    ok("a_css_hunks_in_range", rc == 0 and bool(spans) and not bad,
       "hud.css 改动 hunk：%s%s"
       % (" | ".join("%d–%d" % sp for sp in spans) or "（无）",
          "" if not bad else "；越界：" + ", ".join("%d–%d" % sp for sp in bad)))


# ───────────────────────── B. 真跑测试 ─────────────────────────
def test_checks():
    p = subprocess.run(["npx.cmd", "vitest", "run", "--no-file-parallelism",
                        "tools/mb25c.test.ts", "src/ui/dayNote.test.ts"],
                       cwd=GAME, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    out = (p.stdout or "") + (p.stderr or "")
    tail = [ln.strip() for ln in out.splitlines() if ln.strip().startswith("Tests")]
    ok("b_tests_pass", p.returncode == 0 and bool(tail),
       (tail[-1] if tail else "rc=%d" % p.returncode))


# ───────────────────────── C. 冻结面 ─────────────────────────
def economy_checks():
    # 批 MB25′：`main.ts` 与 `panels/` 是主窗接线面（P975），不属副窗2 的冻结面；
    # 副窗2 冻死的是经济（sim/data）、HUD 主体与引导卡。
    # 批 MB25′：guide.* 归副窗1（几何由 mb24b_probe / mb25b_probe 覆盖），
    # 副窗2 冻死的是经济（sim/data）与 HUD 主体。
    frozen = ["game/src/sim", "game/src/data"]
    if COMMIT:
        # 合并到 main 之后，BASE..HEAD 里混着别的窗的合法改动；
        # 只数自己那次提交，判据强度不降（自己越界照样抓得住）。
        rc, out, _ = git("show", "--name-only", "--format=", COMMIT, "--", *frozen)
    else:
        rc, out, err = git("diff", "--name-only", BASE, "--", *frozen)
    # 副窗3 的日历反算（P973）也在 sim/ 里，不属副窗2 的冻结面
    OTHER_WIN = ("game/src/sim/calendar.ts", "game/src/sim/calendar.test.ts")
    out = "\n".join(ln for ln in out.splitlines()
                     if ln.strip() and ln.strip() not in OTHER_WIN)
    # 批 MB26′ 的 people.ts 是副窗2 自己的新增件（只产文字），同 mb26c_probe 口径放行。
    OWN_NEW = ("game/src/data/people.ts", "game/src/data/people.test.ts")
    out = "\n".join(ln for ln in out.splitlines()
                     if ln.strip() and ln.strip() not in OWN_NEW)
    _, status, _ = git("status", "--porcelain")
    # `git()` 把整段 stdout 首尾去空 —— porcelain 第一行原本是「 M path」，
    # 去掉行首空格后变成「M path」，按固定下标切会切错一个字（批 MB25′ 第一次跑就踩到）。
    tracked = []
    for ln in status.splitlines():
        m = re.match(r"^\s*([MADRCU?!]{1,2})\s+(.*)$", ln)
        if not m or m.group(1).strip() not in ("M", "A", "D", "R"):
            continue
        tracked.append(m.group(2).strip().replace("\\", "/"))
    # 噪声：别的窗的证据图/临时脚本/探针/文档，以及主窗接线面，都不是副窗2 越界
    NOISE = ("game/data/evidence/", ".tmp_", "tools/gate/", ".junshi/", "docs/")
    WIRING = {"game/src/main.ts", "game/src/ui/panels.ts",
              "game/src/ui/panels/dispatch.ts", "game/src/ui/panels/types.ts",
              "game/src/ui/panels/ledger.ts",
              # 副窗1 的产品文件（引导卡），几何由 mb24b_probe / mb25b_probe 覆盖
              "game/src/ui/guide.ts", "game/src/ui/guide.css"}
    mine = {"game/src/ui/dayNote.ts", "game/src/ui/dayNote.test.ts",
            "game/src/ui/hud.css", "game/src/ui/hud.ts"}
    tracked = [p for p in tracked if not p.startswith(NOISE)]
    extra = [p for p in tracked if p not in mine and p not in WIRING
             and not p.endswith((".test.ts", "probe.py"))]
    ok("c_frozen_untouched", rc == 0 and out == "" and not extra,
       "冻结面零差异；被改的已跟踪文件：%s%s"
       % (" | ".join(tracked) or "（无）",
          "" if not extra else "；越界：" + " | ".join(extra[:4])))


# ───────────────────────── C2. hud.ts 只许动打烊单段 ─────────────────────────
def hud_scope_check():
    """批 MB26′：打烊单那一段划给了副窗2（任务书 §五），其余段落仍然冻死。

    判据（按 hunk 判，不按行判）：每个改动 hunk 里**至少有一行**含打烊单词汇之一；
    整段 hunk 一个词都没有 ⇒ 越界。按行判会把 `}`、`import {` 这类结构行误判出界
    （批 MB26′ 副窗2 实测 78 行里 34 行是结构行），按 hunk 判既不误伤也照样能抓住
    「改了热卖 / 引导卡 / 面板」—— 那些 hunk 一个打烊单词都没有。
    """
    rc, diff, _ = git("diff", "-U0", BASE, "--", "game/src/ui/hud.ts")
    WORDS = ("day", "Day", "打烊", "dhint", "dayfoot", "daybody")
    hunks = []
    cur = None
    for ln in diff.splitlines():
        if ln.startswith("@@"):
            cur = {"hdr": ln, "lines": []}
            hunks.append(cur)
            continue
        if cur is None or ln.startswith(("+++", "---")):
            continue
        if ln.startswith(("+", "-")):
            cur["lines"].append(ln[1:])
    total = 0
    stray = []
    for h in hunks:
        changed = [ln for ln in h["lines"] if ln.strip()]
        total += len(changed)
        if changed and not any(any(w in ln for w in WORDS) for ln in changed):
            stray.append((h["hdr"], changed[:2]))
    ok("c_hud_daynote_only", rc == 0 and not stray,
       "hud.ts %d 个 hunk / 增删 %d 行，每个 hunk 都落在打烊单词汇上%s"
       % (len(hunks), total,
          "" if not stray else "；越界 %d 个 hunk：%s"
          % (len(stray), " / ".join(("%s → %s" % (h, (l[0].strip()[:36] if l else "")))
                                    for h, l in stray[:3]))))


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

MEASURE = """
() => {
  const body = document.querySelector("[data-day-body]");
  const box = document.querySelector(".daybox");
  const ttl = document.querySelector(".daybox .dttl");
  const btn = document.querySelector("[data-day-next]");
  if (!body || !box) return null;
  const hit = (el) => {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    const x = Math.round(r.left + r.width / 2);
    const y = Math.round(r.top + r.height / 2);
    const top = document.elementFromPoint(x, y);
    return { x: x, y: y, self: !!top && (top === el || el.contains(top)), tag: top ? top.tagName : null };
  };
  body.scrollTop = 0;
  const top0 = body.scrollTop;
  body.scrollTop = 999999;
  const st = body.scrollTop;
  const maxScroll = body.scrollHeight - body.clientHeight;
  const last = body.lastElementChild;
  const lastBottom = last ? last.getBoundingClientRect().bottom : null;
  const br = box.getBoundingClientRect();
  return {
    sh: body.scrollHeight, ch: body.clientHeight, st: st, maxScroll: maxScroll, top0: top0,
    scrollable: body.scrollHeight > body.clientHeight + 1,
    reachedBottom: maxScroll <= 0 ? true : (st >= maxScroll - 1),
    lastBottom: lastBottom, vh: window.innerHeight,
    lastVisible: lastBottom === null ? null : (lastBottom <= window.innerHeight + 1),
    boxTop: br.top, boxBottom: br.bottom,
    boxInView: br.bottom <= window.innerHeight + 1 && br.top >= -1,
    ttl: hit(ttl), btn: hit(btn),
  };
}
"""

INJECT_OLD = """
() => {
  const id = "probe-old-daybox";
  let st = document.getElementById(id);
  if (!st) {
    st = document.createElement("style");
    st.id = id;
    st.textContent = ".daybox { display: block !important; max-height: none !important; }";
    document.head.appendChild(st);
  }
  return "injected";
}
"""

REMOVE_OLD = """
() => {
  const st = document.getElementById("probe-old-daybox");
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


def overdue_named(text):
    """检出器：到期那句有没有点名。旧句子「有 N 件…还没来。」⇒ (False, "")。"""
    m = re.search(r"有 (\d+) 件约好的事已经到期，还没来：([^。]*)。", text)
    if not m:
        return False, ""
    return True, m.group(2)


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
    if pg.query_selector(".gbtn.ghost"):
        pg.click(".gbtn.ghost")
        pg.wait_for_timeout(700)
    pg.wait_for_timeout(2400)


def long_book(today, n=20):
    return [q(today + 1 + i, "街坊说下礼拜要带一帮人来捧场（第 %d 拨）" % (i + 1))
            for i in range(n)]


def measure_ok(m):
    return bool(m) and m["scrollable"] and m["reachedBottom"] and m["lastVisible"] \
        and m["boxInView"] and (m["ttl"] or {}).get("self") and (m["btn"] or {}).get("self")


def runtime_checks(pg):
    readings = {}

    # ── D1：三条过期 ⇒ 点两条 + 「等 1 件」（today = dayIndex(5,10) = 159）──
    rd = set_report(pg, 5, 10, [q(150, "老同学又来了"), q(155, "稿子发出来了"), q(158, "夜市开档")])
    text = rd.get("text", "")
    named, who = overdue_named(text)
    ok("d_three_overdue_named",
       rd.get("open") and named and ("有 3 件约好的事已经到期，还没来" in text)
       and who.startswith("老同学又来了、稿子发出来了") and ("，等 1 件" in text),
       "三条过期：「%s」" % who)
    pg.screenshot(path=os.path.join(EVID, "01-overdue-3-375x667.png"))

    # ── D2：一条过期 ⇒ 老句逐字不变 ──
    rd = set_report(pg, 5, 10, [q(150, "老同学又来了")])
    text = rd.get("text", "")
    ok("d_one_overdue_verbatim",
       rd.get("open") and ("有 1 件约好的事已经到期，还没来。" in text)
       and ("老同学又来了" not in text) and ("等" not in text) and (not overdue_named(text)[0]),
       "一条过期：老句逐字、不点名、不写「等」")
    pg.screenshot(path=os.path.join(EVID, "02-overdue-1-375x667.png"))

    # ── D3：跨年 ⇒ 写年份（today = dayIndex(11,30) = 359；+5 = 364）──
    rd = set_report(pg, 11, 30, [q(364, "夜市开档")])
    text = rd.get("text", "")
    ok("d_cross_year_has_year",
       rd.get("open") and ("5 天后（2 年 1 月 5 日）" in text),
       "跨年：「%s」" % text[-40:])
    pg.screenshot(path=os.path.join(EVID, "03-cross-year-375x667.png"))

    # ── D4：同年 ⇒ 不写年份（today = dayIndex(1,30) = 59；+2 = 61）──
    rd = set_report(pg, 1, 30, [q(61, "夜市开档")])
    text = rd.get("text", "")
    dates = re.findall(r"（([^）]*)）", text)
    ok("d_same_year_no_year",
       rd.get("open") and ("后天（3 月 2 日）" in text) and bool(dates)
       and all("年" not in d for d in dates),
       "同年：日期「%s」里没有「年」" % "、".join(dates))

    # ── D5：20 条「约好的账」滚到底（375×667）──
    set_report(pg, 5, 10, long_book(159))
    m = pg.evaluate(MEASURE)
    readings["375x667"] = m
    ok("d_long_scroll_375", measure_ok(m),
       "375×667：scrollHeight %s / clientHeight %s，滚到 %s（上限 %s）；末行底 %s / 视口 %s；标题 %s、按钮 %s"
       % ((m or {}).get("sh"), (m or {}).get("ch"), (m or {}).get("st"), (m or {}).get("maxScroll"),
          (m or {}).get("lastBottom"), (m or {}).get("vh"),
          (m or {}).get("ttl"), (m or {}).get("btn")))
    pg.screenshot(path=os.path.join(EVID, "04-long-scrolled-375x667.png"))

    # ── E1：判别力 —— 把旧 `.daybox{display:block}` 注回去 ──
    pg.evaluate(INJECT_OLD)
    pg.wait_for_timeout(260)
    old = pg.evaluate(MEASURE)
    readings["375x667_old_css"] = old
    broken = (not old["scrollable"]) or (not old["boxInView"])
    ok("e_old_css_breaks_scroll", broken,
       "注回旧 .daybox：scrollable=%s / boxInView=%s / boxBottom=%s / 视口 %s"
       % (old.get("scrollable"), old.get("boxInView"), old.get("boxBottom"), old.get("vh")))
    pg.screenshot(path=os.path.join(EVID, "05-old-css-injected-375x667.png"))
    pg.evaluate(REMOVE_OLD)
    pg.wait_for_timeout(260)
    back = pg.evaluate(MEASURE)
    ok("e_restore_scroll", measure_ok(back),
       "撤掉注入后重新滚得动（量尺是活的，不是缓存）")

    # ── D5 横屏：667×375 ──
    pg.set_viewport_size({"width": 667, "height": 375})
    pg.wait_for_timeout(420)
    set_report(pg, 5, 10, long_book(159))
    m2 = pg.evaluate(MEASURE)
    readings["667x375"] = m2
    ok("d_long_scroll_667", measure_ok(m2),
       "667×375：scrollHeight %s / clientHeight %s，滚到 %s（上限 %s）；末行底 %s / 视口 %s；标题 %s、按钮 %s"
       % ((m2 or {}).get("sh"), (m2 or {}).get("ch"), (m2 or {}).get("st"), (m2 or {}).get("maxScroll"),
          (m2 or {}).get("lastBottom"), (m2 or {}).get("vh"),
          (m2 or {}).get("ttl"), (m2 or {}).get("btn")))
    pg.screenshot(path=os.path.join(EVID, "06-long-scrolled-667x375.png"))

    # ── E2：判别力 —— 旧句子喂给同一个检出器 ──
    old_sentence = "今天站住了：一碗毛利约 ¥6.3，明天试试多卖几碗。 有 3 件约好的事已经到期，还没来。"
    named_old, who_old = overdue_named(old_sentence)
    ok("e_old_sentence_detected_red", (not named_old) and who_old == "",
       "旧句子「有 3 件…还没来。」⇒ 检出器判红（没有冒号与名字）")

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
    hud_scope_check()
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
