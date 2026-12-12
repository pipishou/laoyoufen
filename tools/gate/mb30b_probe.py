# -*- coding: utf-8 -*-
"""批 MB30′ · W2 探针（P1015 丢条记日期 / P1016 老档迁移不自称没丢过）。

一、源码判据：三态文案、sim 的两个出口、迁移守卫、面板缓存键。
二、真界面（Chromium，dev 4247）：把 `window.__laoyou.state.events` 造出四种状态，
    打开账本页 → 展开卷宗 → 读 `[data-evlog-dropped]` 的真实文案。
三、老档迁移走真路径：往 localStorage 写一份「saveVersion 退一档、没有 logDropped 键、
    日志顶格 20 条」的存档 → reload → 让 save.ts 自己迁移 → 再看文案；随后把日志裁到
    19 条重跑，必须不出现（判别力：条件真的按「顶格」判，不是恒真）。
四、单测：tools/mb30b.test.ts 必须全绿。

跑法：
    python -X utf8 tools/gate/mb30b_probe.py --url http://localhost:4247/
退出码：全绿 0，有红 1。证据落 game/data/evidence/mb30-2026-12-12/w2-*。
"""
import argparse
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
EVID = os.path.join(GAME, "data", "evidence", "mb30-2026-12-12")
sys.path.insert(0, HERE)

import probe_owner_check as _OWN          # noqa: E402  归属表 + judge()
import mb26c_probe as _C                  # noqa: E402  复用 boot / set_report / long_book / git
import mb27c_probe as _P                  # noqa: E402  复用 hit_ok / TODAY

from playwright.sync_api import sync_playwright  # noqa: E402

WINDOW = "W2"
OWN = (
    "game/src/sim/events.ts",
    "game/src/sim/save.ts",
    "game/src/sim/state.ts",
    "game/src/ui/panels.ts",
    "game/src/ui/panels/ledger.ts",
    "game/src/ui/hud.responsive.css",
    "game/src/ui/hud.css",
    "game/tools/mb30.test.ts",
    "game/tools/mb30b.test.ts",
    "tools/gate/mb30_probe.py",
    "tools/gate/mb30b_probe.py",
    "tools/gate/OWNERS.md",
)
DROP = ("game/data/evidence/", ".tmp_", "docs/", "tools/gate/", "game/tools/")

LOG_LIMIT = 20          # sim/events.ts 的 EVENT_LOG_LIMIT
TODAY = _P.TODAY        # 159（5 月 10 日 → 第 160 天）

checks = {}
detail = {}


def ok(name, cond, note=""):
    checks[name] = bool(cond)
    detail[name] = note
    print("%s %s%s" % ("PASS" if cond else "FAIL", name, ("  · " + note) if note else ""))


def read(rel):
    with io.open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


# ───────────────────────── 源码判据 ─────────────────────────
def source_checks():
    ledger = read("game/src/ui/panels/ledger.ts")
    events = read("game/src/sim/events.ts")
    save = read("game/src/sim/save.ts")
    panels = read("game/src/ui/panels.ts")

    ok("s_three_states",
       "更早的 ${dropped} 条没记" in ledger and "（日期没记）" in ledger
       and "这份存档比记账功能更早" in ledger,
       "账本三态文案齐全：有数有日期 / 有数没日期 / 连数都没有")

    ok("s_no_invent_dates",
       "日期没记" in ledger and "dayParts(span.first)" in ledger,
       "日期只来自 span，缺日期就不印日期（不编）")

    ok("s_exports",
       "export function eventLogDroppedSpan" in events
       and "export function eventLogDroppedUnknown" in events
       and "logDroppedLegacy" in events,
       "sim/events.ts 两个出口 + legacy 标记都在")

    ok("s_migrate_guard",
       "wasOlderSave" in save and "hadDroppedKey" in save
       and "logLen >= EVENT_LOG_LIMIT" in save,
       "老档迁移守卫：只有「老版本 + 没有该键 + 日志顶格」才敢说不知道")

    ok("s_cache_key",
       "logDroppedFirstDay" in panels and "logDroppedLastDay" in panels
       and "logDroppedLegacy" in panels,
       "面板缓存键带上了三格（不然界面不重画）")

    ok("s_no_ai_numbers",
       "Math.random" not in ledger,
       "文案里没有随机数/估算：N 只来自 sim 记账")


def scope_checks():
    paths = set()
    for args in (("diff", "--name-only"), ("diff", "--name-only", "--cached"),
                 ("ls-files", "--others", "--exclude-standard")):
        rc, out, _ = _C.git(*args)
        if rc != 0:
            continue
        for ln in out.splitlines():
            if ln.strip():
                paths.add(ln.strip().replace("\\", "/"))
    # 本批一窗做三条线，单写口（docs/ACCEPTANCE、.junshi/ledger）由本窗自己写。
    code = sorted(p for p in paths
                  if p.startswith(("game/src/", "game/tools/", "tools/gate/")))
    bad, notes, kinds = _OWN.judge(code, own=OWN, drop=DROP, window=None)
    ok("i_scope", not bad,
       "代码面改动 %d 条（%s；另有文档/账本 %d 条由本窗写）%s"
       % (len(code), _OWN.kinds_text(kinds), len(paths) - len(code),
          "" if not bad else "；越界：" + " | ".join(notes[:4])))


# ───────────────────────── 真界面 ─────────────────────────
SET_EVLOG = """
(cfg) => {
  const api = window.__laoyou;
  if (!api) return "no-hook";
  const ev = api.state.events;
  if (!ev) return "no-events";
  if (cfg.len !== undefined) {
    ev.log = [];
    for (let i = 0; i < cfg.len; i++) {
      ev.log.push({
        day: Math.max(0, cfg.today - (cfg.len - 1 - i)),
        title: "第 " + (i + 1) + " 条街上的事",
        result: "留下了 " + (i + 1) + " 句。",
      });
    }
  }
  if (cfg.dropped === undefined) delete ev.logDropped; else ev.logDropped = cfg.dropped;
  if (cfg.first === undefined) delete ev.logDroppedFirstDay; else ev.logDroppedFirstDay = cfg.first;
  if (cfg.last === undefined) delete ev.logDroppedLastDay; else ev.logDroppedLastDay = cfg.last;
  if (cfg.legacy === true) ev.logDroppedLegacy = true; else delete ev.logDroppedLegacy;
  api.refresh();
  return "ok";
}
"""

OPEN_LEDGER = """
() => {
  const tab = document.querySelector('[data-tab="ledger"]');
  if (tab) tab.click();
  return !!tab;
}
"""

EXPAND_LOG = """
() => {
  let n = 0;
  for (let i = 0; i < 4; i++) {
    const b = document.querySelector('[data-act="ledgermore"]');
    if (!b) break;
    b.click();
    n += 1;
  }
  return n;
}
"""

READ_DROPPED = """
() => {
  const el = document.querySelector('[data-evlog-dropped]');
  const sec = document.querySelector('[data-evlog]');
  return {
    found: !!el,
    text: el ? (el.textContent || "").trim() : "",
    legacy: !!(el && el.hasAttribute('data-evlog-dropped-legacy')),
    section: !!sec,
    rows: document.querySelectorAll('[data-evlog-row]').length,
  };
}
"""

# 老档迁移：真正的 load 路径（save.ts 的 deserialize），不是手改 state
WRITE_OLD_SAVE = """
(cfg) => {
  const KEY = "laoyou.save.v4";
  const raw = localStorage.getItem(KEY);
  if (!raw) return "no-save";
  let s;
  try { s = JSON.parse(raw); } catch (e) { return "bad-json"; }
  if (!s || !s.events) return "bad-shape";
  s.events.log = [];
  for (let i = 0; i < cfg.len; i++) {
    s.events.log.push({
      day: Math.max(0, cfg.today - (cfg.len - 1 - i)),
      title: "旧档里的第 " + (i + 1) + " 条",
      result: "旧档留下的结果。",
    });
  }
  delete s.events.logDropped;
  delete s.events.logDroppedFirstDay;
  delete s.events.logDroppedLastDay;
  delete s.events.logDroppedLegacy;
  if (typeof s.saveVersion === "number") s.saveVersion = s.saveVersion - 1;
  localStorage.setItem(KEY, JSON.stringify(s));
  return "written:" + s.saveVersion;
}
"""


def open_ledger(pg):
    pg.evaluate(OPEN_LEDGER)
    pg.wait_for_timeout(160)
    pg.evaluate(EXPAND_LOG)
    pg.wait_for_timeout(160)


def case_dropped_dated(pg):
    open_ledger(pg)
    cfg = {"len": LOG_LIMIT, "today": TODAY, "dropped": 7,
           "first": TODAY - 30, "last": TODAY - 24}
    pg.evaluate(SET_EVLOG, cfg)
    pg.wait_for_timeout(220)
    pg.evaluate(EXPAND_LOG)
    pg.wait_for_timeout(160)
    r = pg.evaluate(READ_DROPPED) or {}
    pg.screenshot(path=os.path.join(EVID, "w2-dropped-dated.png"))
    txt = r.get("text") or ""
    ok("r_a_dropped_dated",
       r.get("found") is True and "更早的 7 条没记" in txt and "月" in txt and "日" in txt
       and "日期没记" not in txt and r.get("legacy") is False,
       "有数有日期：%r（卷宗行 %s 条）" % (txt, r.get("rows")))
    return r


def case_dropped_nodate(pg):
    cfg = {"len": LOG_LIMIT, "today": TODAY, "dropped": 3}
    pg.evaluate(SET_EVLOG, cfg)
    pg.wait_for_timeout(200)
    pg.evaluate(EXPAND_LOG)
    pg.wait_for_timeout(140)
    r = pg.evaluate(READ_DROPPED) or {}
    pg.screenshot(path=os.path.join(EVID, "w2-dropped-nodate.png"))
    txt = r.get("text") or ""
    ok("r_b_dropped_nodate",
       r.get("found") is True and "更早的 3 条没记" in txt and "日期没记" in txt
       and " 月 " not in txt,
       "有数没日期：%r（不编日期）" % txt)
    return r


def case_legacy(pg):
    cfg = {"len": LOG_LIMIT, "today": TODAY, "dropped": 0, "legacy": True}
    pg.evaluate(SET_EVLOG, cfg)
    pg.wait_for_timeout(200)
    pg.evaluate(EXPAND_LOG)
    pg.wait_for_timeout(140)
    r = pg.evaluate(READ_DROPPED) or {}
    pg.screenshot(path=os.path.join(EVID, "w2-legacy.png"))
    txt = r.get("text") or ""
    ok("r_c_legacy_unknown",
       r.get("found") is True and r.get("legacy") is True
       and "比记账功能更早" in txt and "丢了多少条没记" in txt
       and "0 条" not in txt,
       "老档：%r（不自称 0 条）" % txt)
    return r


def case_clean(pg):
    cfg = {"len": LOG_LIMIT, "today": TODAY}
    pg.evaluate(SET_EVLOG, cfg)
    pg.wait_for_timeout(200)
    pg.evaluate(EXPAND_LOG)
    pg.wait_for_timeout(140)
    r = pg.evaluate(READ_DROPPED) or {}
    pg.screenshot(path=os.path.join(EVID, "w2-clean.png"))
    ok("r_d_clean_no_line",
       r.get("found") is False and r.get("section") is True,
       "一条没丢 ⇒ 整行不出现（卷宗区在=%s，行 %s 条）" % (r.get("section"), r.get("rows")))
    return r


def case_counterfactual(pg):
    """判别力：同一份老档，把 legacy 标记拿掉 ⇒ 那一行必须消失。"""
    pg.evaluate(SET_EVLOG, {"len": LOG_LIMIT, "today": TODAY, "dropped": 0, "legacy": True})
    pg.wait_for_timeout(180)
    on = pg.evaluate(READ_DROPPED) or {}
    pg.evaluate(SET_EVLOG, {"len": LOG_LIMIT, "today": TODAY, "dropped": 0})
    pg.wait_for_timeout(180)
    off = pg.evaluate(READ_DROPPED) or {}
    pg.screenshot(path=os.path.join(EVID, "w2-counterfactual-off.png"))
    ok("r_e_counterfactual",
       on.get("found") is True and off.get("found") is False,
       "有 legacy 标记=有行（%r）· 拿掉=没行 → 这一行确实由标记决定"
       % (on.get("text"),))


def case_real_migration(pg, url):
    """真路径：写一份老存档 → reload 让 save.ts 自己迁移 → 看文案。"""
    pg.evaluate(SET_EVLOG, {"len": LOG_LIMIT, "today": TODAY, "dropped": 5,
                            "first": TODAY - 9, "last": TODAY - 5})
    pg.wait_for_timeout(180)
    # 先造一份「当前版本」的存档落到 localStorage：只改 events，不动别的
    wrote = pg.evaluate(WRITE_OLD_SAVE, {"len": LOG_LIMIT, "today": TODAY})
    pg.reload(wait_until="load")
    pg.wait_for_timeout(1200)   # reload 后存档已存在，直接进 HUD（不再点选址卡）
    open_ledger(pg)
    r = pg.evaluate(READ_DROPPED) or {}
    pg.screenshot(path=os.path.join(EVID, "w2-old-save-migrated.png"))
    txt = r.get("text") or ""
    ok("r_f_old_save_legacy",
       str(wrote).startswith("written:") and r.get("found") is True
       and "比记账功能更早" in txt,
       "老存档（%s）reload 后：%r" % (wrote, txt))

    # 判别力：同样的老存档，但日志只有 19 条（没顶格）⇒ 不许说「丢了多少条没记」
    pg.evaluate(WRITE_OLD_SAVE, {"len": LOG_LIMIT - 1, "today": TODAY})
    pg.reload(wait_until="load")
    pg.wait_for_timeout(1200)
    open_ledger(pg)
    r2 = pg.evaluate(READ_DROPPED) or {}
    pg.screenshot(path=os.path.join(EVID, "w2-old-save-underlimit.png"))
    ok("r_g_under_limit_silent",
       r2.get("found") is False,
       "老存档但日志没顶格（%d 条）⇒ 不出现该行（不诬告）" % (LOG_LIMIT - 1))


def test_checks():
    cmd = "npx vitest run --no-file-parallelism tools/mb30b.test.ts tools/mb30.test.ts"
    p = subprocess.run(cmd, cwd=GAME, shell=True, capture_output=True, text=True)
    tail = [ln for ln in (p.stdout or "").splitlines() if ln.strip()][-3:]
    ok("g_tests", p.returncode == 0, "rc=%d · %s" % (p.returncode, " / ".join(tail)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4247/", help="本窗 dev 地址")
    args = ap.parse_args()
    os.makedirs(EVID, exist_ok=True)

    source_checks()
    scope_checks()

    readings = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1280, "height": 720})
        pg.goto(args.url, wait_until="load")
        _C.boot(pg)
        _C.set_report(pg, 5, 10, _C.long_book(TODAY, 6))
        pg.wait_for_timeout(200)
        pg.evaluate(OPEN_LEDGER)
        pg.wait_for_timeout(200)
        readings["a"] = case_dropped_dated(pg)
        readings["b"] = case_dropped_nodate(pg)
        readings["c"] = case_legacy(pg)
        readings["d"] = case_clean(pg)
        readings["e"] = None
        case_counterfactual(pg)
        case_real_migration(pg, args.url)
        b.close()

    test_checks()

    with io.open(os.path.join(EVID, "w2-readings.json"), "w", encoding="utf-8") as f:
        json.dump(readings, f, ensure_ascii=False, indent=2)

    bad = [k for k, v in checks.items() if not v]
    print("\n%d 项 · %d 过 · %d 红" % (len(checks), len(checks) - len(bad), len(bad)))
    if bad:
        print("红：" + ", ".join(bad))
    with io.open(os.path.join(EVID, "w2-probe.json"), "w", encoding="utf-8") as f:
        json.dump({"checks": checks, "detail": detail}, f, ensure_ascii=False, indent=2)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
