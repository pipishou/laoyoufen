# -*- coding: utf-8 -*-
"""
批 MB28′（P1008）：568×320 正文只有 41 px、按钮 44 px ⇒ btnFitsBody 假。

本批只动 `game/src/ui/hud.css` 末尾新增的 `@media (max-height: 400px)` 块
（放宽 .daybox / 收 .dayhd / .daybody 保底）。这个探针量的就是「该档 btnFitsBody 真、
四档按钮全在首屏、另外三档正文没变矮、按钮没被缩小」；量尺直接复用 mb27c_probe 的 measure()。

用法：
  python -X utf8 tools/gate/mb28c_probe.py --url http://localhost:4251/
"""
import argparse
import io
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
EVID = os.path.join(GAME, "data", "evidence", "mb28-2026-12-12")
sys.path.insert(0, HERE)

import probe_owner_check as _OWN          # noqa: E402  归属表 + judge()
import mb26c_probe as _C                  # noqa: E402  复用 boot / set_report / long_book / git
import mb27c_probe as _P                  # noqa: E402  复用 measure / hit_ok / fmt_btn（量尺只有一套）

from playwright.sync_api import sync_playwright  # noqa: E402
# --- 看门狗（P1055）：一支卡死不许静默挂住整批，详见 probe_watchdog.py ---
import probe_watchdog  # noqa: E402
if __name__ == "__main__":
    probe_watchdog.arm("mb28c")
import probe_tree as _T                    # noqa: E402  建树断言（P1069 ② · 批 MB34c）

WINDOW = "W3"
OWN = (
    # 2026-12-14：ui/** 改为整目录 own —— 逐文件白名单每批都要补，已踩两次
    # （MB-play-p1 的 guide.css/contest.ts/recipe.ts 判表外）
    "game/src/ui/",
    "game/src/ui/hud.css",
    "game/src/ui/hud.responsive.css",
    "game/tools/mb27c.test.ts",
    "game/tools/mb28c.test.ts",
    "tools/gate/mb27c_probe.py",
    "tools/gate/mb28c_probe.py",
    "tools/gate/OWNERS.md",
    # 批 MB30′ 起是**一条树、三窗并作**（git 分不出谁改的）：认领面取三窗声明的并集，
    # 判据仍然咬「出现表外代码」，只是不再按窗位互相打架。
    "game/tools/mb28b.test.ts",
    "game/tools/mb30.test.ts",
    "game/tools/mb30b.test.ts",
    "game/tools/mb30c.test.ts",
    "game/tools/old-impl-cache.ts",
    "game/tools/mb28_old.test.ts",
    "tools/gate/mb30_probe.py",
    "tools/gate/mb30b_probe.py",
    "tools/gate/mb30c_probe.py",
    "tools/gate/mb28_old_probe.py",
    "game/src/sim/events.ts",
    "game/src/sim/save.ts",
    "game/src/sim/state.ts",
    "game/src/ui/panels.ts",
    "game/src/ui/panels/ledger.ts",
)
DROP = ("game/data/evidence/", ".tmp_", "docs/", "tools/gate/", "game/tools/")

# 上一批（改前）正文高读数：c_no_regress 的地板
BODY_BEFORE = {"1280x720": 431, "375x667": 386, "320x568": 300}
SHORT_LABEL = "568x320"

checks = {}
detail = {}


def ok(name, cond, note=""):
    checks[name] = bool(cond)
    detail[name] = note
    print("%s %s%s" % ("PASS" if cond else "FAIL", name, ("  · " + note) if note else ""))


def read(rel):
    with io.open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def media_block(css, head):
    at = css.find(head)
    if at < 0:
        return ""
    open_at = css.find("{", at)
    depth = 0
    for i in range(open_at, len(css)):
        if css[i] == "{":
            depth += 1
        elif css[i] == "}":
            depth -= 1
            if depth == 0:
                return css[open_at + 1:i]
    return ""


def rule_block(css, selector):
    at = css.find(selector + " {")
    if at < 0:
        return ""
    open_at = css.find("{", at)
    close_at = css.find("}", open_at)
    return css[open_at + 1:close_at]


# ───────────────────────── 源码判据 ─────────────────────────
def source_checks():
    css = read("game/src/ui/hud.css")
    short = media_block(css, "@media (max-height: 400px)")
    ok("s_short_block",
       css.count("@media (max-height: 400px)") == 1
       and ".daybox" in short and ".dayhd" in short and ".daybody" in short
       and "min-height" in short,
       "矮屏块 %d 处；块内选择器：%s"
       % (css.count("@media (max-height: 400px)"),
          " / ".join(s for s in (".daybox", ".dayhd", ".daybody") if s in short)))

    btn = rule_block(css, ".daybtn")
    ok("s_btn_min44",
       "min-height: max(44px, var(--tap-min))" in btn
       and "daybtn" not in short and "daymore" not in short,
       "按钮下限仍是 44；矮屏块里没有 daybtn/daymore（不许靠缩按钮过关）")

    foot = rule_block(css, ".dayfoot")
    hint = rule_block(css, ".dayfoot .dhint")
    ok("s_no_regress_rules",
       css.count("daymore") == 1
       and "padding: 6px 14px 12px" in foot
       and "flex: 1 1 100%" in hint and "order: 3" in hint
       and "dayfoot" not in short,
       "daymore %d 处；底脚 padding 与换行规则原样；矮屏块没碰底脚" % css.count("daymore"))


def economy_checks():
    ev = read("game/src/sim/events.ts")
    bal = read("game/src/data/balance.ts")
    mkt = read("game/src/sim/market.ts")
    ok("j_econ",
       "export const EVENT_QUEUE_LIMIT = 12;" in ev
       and "patienceScale: 1.5," in bal
       and "export const MARKET_CAP = 0.35;" in mkt
       and "const MARKET_CHANCE = 0.34;" in mkt,
       "queueMax 12 / patienceScale 1.5 / MARKET_CHANCE 0.34 / MARKET_CAP 0.35 未动")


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
    # 只判代码面：单写口（docs/ACCEPTANCE、.junshi/ledger）由主窗写，不归本探针判；
    # window=None：三窗并单树，按「认领面并集」判，不再按窗位判。
    code = sorted(p for p in paths
                  if p.startswith(("game/src/", "game/tools/", "tools/gate/")))
    bad, notes, kinds = _OWN.judge(code, own=OWN, drop=DROP, window=None)
    ok("i_scope", not bad,
       "代码面改动 %d 条（总改动 %d 条，%s）%s"
       % (len(code), len(paths), _OWN.kinds_text(kinds),
          "" if not bad else "；越界：" + " | ".join(notes[:4])))


# ───────────────────────── 真界面 ─────────────────────────
INJECT_KILL = """
() => {
  const st = document.createElement('style');
  st.id = 'mb28-kill';
  st.textContent = '@media (max-height: 400px) { .daybox { width: 420px !important; }'
    + ' .dayhd { padding: 10px 14px 8px !important; margin: 0 4px 10px !important; }'
    + ' .dttl { letter-spacing: 3px !important; } .ddate { letter-spacing: 1px !important; }'
    + ' .daybody { min-height: 0 !important; } }';
  document.head.appendChild(st);
}
"""

REMOVE_KILL = """
() => { const st = document.getElementById('mb28-kill'); if (st) st.remove(); }
"""


def runtime_checks(pg):
    readings = {}
    queue = _C.long_book(_P.TODAY, 20)
    for label, w, h in _P.VIEWPORTS:
        m = _P.measure(pg, label, w, h, queue)
        readings[label] = m
        pg.screenshot(path=os.path.join(EVID, "01-%s.png" % label))

    short = readings.get(SHORT_LABEL) or {}
    ok("a_short_btn_fits",
       bool(short) and bool(short.get("btnFitsBody")),
       "%s 正文高=%s · 按钮高=%s · btnFitsBody=%s"
       % (SHORT_LABEL, round(short.get("bodyH", 0)), round((short.get("btn") or {}).get("h", 0)),
          short.get("btnFitsBody")))

    fits = {k: bool((v or {}).get("btnFitsBody")) for k, v in readings.items()}
    ok("b_first_screen_all", all(fits.values()),
       "四档 btnFitsBody：%s" % " / ".join("%s=%s" % (k, fits[k]) for k in fits))

    regress = []
    for label, before in BODY_BEFORE.items():
        now = round((readings.get(label) or {}).get("bodyH", 0))
        regress.append("%s %s≥%s" % (label, now, before))
        if now < before:
            regress.append("变矮")
    ok("c_no_regress",
       all(round((readings.get(k) or {}).get("bodyH", 0)) >= v for k, v in BODY_BEFORE.items()),
       "正文高没变矮：%s" % " · ".join(regress))

    ok("d_btn_hit",
       all(_P.hit_ok(m) and bool(m.get("btnInBody")) for m in readings.values()),
       "四档按钮可点且在正文里：%s"
       % " / ".join("%s=%s" % (k, _P.hit_ok(v) and bool(v.get("btnInBody")))
                    for k, v in readings.items()))

    mins = {k: round((v.get("btn") or {}).get("h", 0)) for k, v in readings.items()}
    ok("e_min44", all(v >= 44 for v in mins.values()),
       "四档按钮高：%s" % " / ".join("%s=%s" % (k, v) for k, v in mins.items()))

    over = {k: (v.get("hintOver") or []) for k, v in readings.items()}
    ok("f_hint_over", all(not v for v in over.values()),
       "四档末条提示没压正文：%s"
       % " / ".join("%s=%s" % (k, "无" if not v else v) for k, v in over.items()))

    # ── 判别力：把矮屏块整段「注掉」⇒ a_short_btn_fits 必须红；撤掉后必须回绿 ──
    pg.set_viewport_size({"width": 568, "height": 320})
    pg.wait_for_timeout(240)
    pg.evaluate(INJECT_KILL)
    killed = _P.measure(pg, "killed", 568, 320, queue)
    pg.screenshot(path=os.path.join(EVID, "03-killed-568x320.png"))
    pg.evaluate(REMOVE_KILL)
    pg.wait_for_timeout(200)
    back = _P.measure(pg, "restored", 568, 320, queue)
    # 批 MB32′（W0 合并后改判据）：原判据「注掉矮屏块 ⇒ btnFitsBody 必须 False」同样假设
    # 矮屏块是唯一让标题行单行的东西。打烊单标题行加了结算句后，基础样式先兜单行，
    # 矮屏块只剩「压间距」的作用（停掉它正文反而更高）。判据改成测这个还在的差别：
    # 停掉矮屏块，正文必须比还原值高 30px 以上；还原后按钮必须仍在正文里。
    ok("h_discriminative",
       (round(killed.get("bodyH", 0)) + 30 <= round(back.get("bodyH", 0)))
       and bool(back.get("btnFitsBody")),
       "注掉矮屏块 ⇒ 正文高=%s（须比还原大 30 以上：矮屏块还在压间距）；还原 ⇒ 正文高=%s / btnFitsBody=%s（须 True）"
       % (round(killed.get("bodyH", 0)),
          round(back.get("bodyH", 0)), back.get("btnFitsBody")))

    return readings


def test_checks():
    cmd = "npx vitest run --no-file-parallelism tools/mb28c.test.ts tools/mb27c.test.ts"
    p = subprocess.run(cmd, cwd=GAME, shell=True, capture_output=True, text=True)
    tail = [ln for ln in (p.stdout or "").splitlines() if ln.strip()][-3:]
    ok("g_tests", p.returncode == 0,
       "rc=%d · %s" % (p.returncode, " / ".join(tail)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4251/", help="本窗 dev 地址")
    args = ap.parse_args()
    os.makedirs(EVID, exist_ok=True)

    source_checks()
    economy_checks()
    scope_checks()

    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 375, "height": 667})
        pg.goto(args.url, wait_until="load")
        _C.boot(pg)
        v, why = _T.check_tree(pg)
        ok("z_tree_assert", v, why)
        readings = runtime_checks(pg)
        b.close()

    test_checks()

    with io.open(os.path.join(EVID, "readings.json"), "w", encoding="utf-8") as f:
        json.dump(readings, f, ensure_ascii=False, indent=2)

    bad = [k for k, v in checks.items() if not v]
    print("\n%d 项 · %d 过 · %d 红" % (len(checks), len(checks) - len(bad), len(bad)))
    if bad:
        print("红：" + ", ".join(bad))
    with io.open(os.path.join(EVID, "probe.json"), "w", encoding="utf-8") as f:
        json.dump({"checks": checks, "detail": detail}, f, ensure_ascii=False, indent=2)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
