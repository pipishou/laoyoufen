#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
批 MB27′ 探针（fork53 · batch/mb27-probe-own）

先写判据，再动手。三条活各自的判据：

  P995 探针 --commit 的归属口径（按 tools/gate/OWNERS.md 过滤）
    a_owners_parses             OWNERS.md 能解析出 4 个窗位 / 3 条单写口 / 4 个门
    a_gates_reference_owners    probe_owner_check 扫完 rc=0（四个门都按归属表过滤）
    a_same_window_commit_green  本窗自己后一批的提交（bfedd13）不判越界
    a_single_writer_commit_red  动了单写口的提交（ecf8c84）必须红
    a_unowned_commit_red        改了表外产品代码的提交（b58c3b0）必须红
    a_other_window_red          别的窗的写入面（game/src/data/people.ts）按 W3 口径必须红
    a_legacy_gates_reported     历史门（mb24b / mb25c）只报不改，但必须被点出来

  P992 「展开全部」收起态首屏可见（只动 hud.css 的 .daybody 段）
    b_button_first_screen       20 条收起态、不滚动：正文区放得下按钮的各档视口里，
                                按钮完整落在滚动区可视范围内且点得到
    b_button_hittable_everywhere 四档视口（含正文区只有 41px 的 568×320）按钮都点得到
    b_button_keeps_after_scroll 滚到底后按钮仍在可视范围内（不消失、不出界）
    b_sticky_broken_goes_red    把 sticky 改回 static ⇒ 必须红（判别力）
    b_sticky_restored           还原后复量回到绿

  P993 极矮档滚动暗示（568×320 / 320×568）
    c_hint_568x320 / c_hint_320x568              暗示可见、在视口内、且此刻正文确实可滚
    c_hint_clear_568x320 / c_hint_clear_320x568  暗示不压正文与底脚任何文字块
                                                （正文块先按滚动区裁掉看不见的部分再比）
    c_body_usable_568x320 / c_body_usable_320x568 正文区高度 > 0 且底脚没被挤出视口

用法：
  python -X utf8 tools/gate/mb27c_probe.py --url http://localhost:4251/
  python -X utf8 tools/gate/mb27c_probe.py --url http://localhost:4251/ --baseline
      （--baseline 只量不判：打印并落 readings.json，用来取「改前读数」）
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
EVID = os.path.join(GAME, "data", "evidence", "mb27c-2026-12-12")
sys.path.insert(0, HERE)

import probe_owner_check as _OWN          # noqa: E402  归属表 + judge()
import mb26c_probe as _C                  # noqa: E402  复用 boot / set_report / long_book / git

from playwright.sync_api import sync_playwright  # noqa: E402
# --- 看门狗（P1055）：一支卡死不许静默挂住整批，详见 probe_watchdog.py ---
import probe_watchdog  # noqa: E402
if __name__ == "__main__":
    probe_watchdog.arm("mb27c")

# ── 与 mb25d 探针同一套口径（own=本窗写入面，drop=噪声，window=本窗窗位）──
ALLOWED = (
    "game/src/sim/calendar.ts",
    "game/src/sim/calendar.test.ts",
    "game/src/ui/panels/ledger.ts",
    "game/src/ui/panels/ledger.test.ts",
    "game/tools/mb25d.test.ts",
    "tools/gate/mb25d_probe.py",
    "docs/日历反算与账本历史MB25′-2026-12-11.md",
    "game/data/evidence/mb25d-2026-12-11/",
)
NOISE = ("game/data/evidence/", ".tmp_", ".junshi/", "docs/", "tools/gate/")
WINDOW = "W3"

SAME_WINDOW_COMMIT = "bfedd13"    # 本窗 MB26′ 的提交：应全绿
SINGLE_WRITER_COMMIT = "ecf8c84"  # 动了 .junshi/ledger.md + docs/ACCEPTANCE.md：应红
UNOWNED_COMMIT = "b58c3b0"        # 改了 game/src/sim/customer.ts 等表外产品代码：应红
OTHER_WINDOW_PATH = "game/src/data/people.ts"  # 副窗1 的写入面

TODAY = 159  # dayIndex(5, 10)
VIEWPORTS = (
    ("1280x720", 1280, 720),
    ("375x667", 375, 667),
    ("568x320", 568, 320),
    ("320x568", 320, 568),
)
SHORT = ("568x320", "320x568")

checks = {}
detail = {}


def ok(name, cond, note=""):
    checks[name] = bool(cond)
    detail[name] = note
    print("%s %s%s" % ("PASS" if cond else "FAIL", name, ("  · " + note) if note else ""))


def commit_paths(sha):
    rc, out, _ = _C.git("show", "--name-only", "--format=", sha)
    if rc != 0:
        return None
    return [ln.strip().replace("\\", "/") for ln in out.splitlines() if ln.strip()]


# ───────────────────────── P995：归属口径 ─────────────────────────
def owner_checks():
    table, err = _OWN.load_table()
    if table is None:
        ok("a_owners_parses", False, "OWNERS.md 读不到：%s" % err)
        return
    windows = [k for k in table if k[0] == "window"]
    single = table.get(("single-writer", "single-writer")) or []
    gates = table.get(("gate-probes", "gate-probes")) or []
    ok("a_owners_parses",
       len(windows) == 4 and len(single) == 3 and len(gates) == 4,
       "%d 个窗位 / %d 条单写口 / %d 个门" % (len(windows), len(single), len(gates)))

    p = subprocess.run([sys.executable, "-X", "utf8", os.path.join(HERE, "probe_owner_check.py")],
                       cwd=ROOT, capture_output=True, text=True)
    tail = (p.stdout or "").strip().splitlines()
    ok("a_gates_reference_owners", p.returncode == 0,
       "rc=%d · %s" % (p.returncode, tail[-1] if tail else "（无输出）"))
    joined = p.stdout or ""
    ok("a_legacy_gates_reported",
       ("mb24b_probe.py" in joined) and ("mb25c_probe.py" in joined),
       "历史门被点名（只报不改）")

    for key, sha, want_red, word in (
        ("a_same_window_commit_green", SAME_WINDOW_COMMIT, False, ""),
        ("a_single_writer_commit_red", SINGLE_WRITER_COMMIT, True, "单写口"),
        ("a_unowned_commit_red", UNOWNED_COMMIT, True, "表外"),
    ):
        paths = commit_paths(sha)
        if paths is None:
            ok(key, False, "读不到提交 %s" % sha)
            continue
        bad, notes, kinds = _OWN.judge(paths, own=ALLOWED, drop=NOISE, window=WINDOW)
        if want_red:
            ok(key, bool(bad) and any(word in n for n in notes),
               "%s 越界：%s" % (sha, " | ".join(notes[:3])))
        else:
            ok(key, not bad,
               "%s 判 %d 个路径（%s），越界：%s"
               % (sha, len(paths), _OWN.kinds_text(kinds), " | ".join(notes[:3]) or "无"))

    bad, notes, kinds = _OWN.judge([OTHER_WINDOW_PATH], window=WINDOW)
    ok("a_other_window_red", bool(bad) and any("别的窗" in n for n in notes),
       "%s 按 %s 口径：%s" % (OTHER_WINDOW_PATH, WINDOW, " | ".join(notes) or "无"))


# ───────────────────────── 真界面量尺 ─────────────────────────
READ_MORE2 = """
() => {
  const q = (s) => document.querySelector(s);
  const body = q("[data-day-body]");
  const btn = q('[data-act="daynotemore"]');
  const hint = q("[data-day-morehint]");
  const foot = q(".dayfoot");
  const box = q(".daybox");
  const wrap = q(".modal.dayreport");
  if (!body) return null;
  const rect = (el) => {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return { x: r.left, y: r.top, w: r.width, h: r.height, r: r.right, b: r.bottom };
  };
  const vis = (el) => {
    if (!el) return false;
    const r = el.getBoundingClientRect();
    const cs = window.getComputedStyle(el);
    return r.width > 0 && r.height > 0 && cs.display !== "none" && cs.visibility !== "hidden"
      && parseFloat(cs.opacity || "1") > 0.01;
  };
  const hit = (el) => {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    const x = Math.round(r.left + r.width / 2);
    const y = Math.round(r.top + r.height / 2);
    const top = document.elementFromPoint(x, y);
    return { x: x, y: y, self: !!top && (top === el || el.contains(top)), tag: top ? top.tagName : null };
  };
  const overlap = (a, b) => !!(a && b && a.x < b.r - 0.5 && b.x < a.r - 0.5 && a.y < b.b - 0.5 && b.y < a.b - 0.5);
  const inView = (r) => !!r && r.x >= -0.5 && r.y >= -0.5 && r.r <= window.innerWidth + 0.5 && r.b <= window.innerHeight + 0.5;
  const clipRect = (r, c) => {
    if (!r || !c) return null;
    const x = Math.max(r.x, c.x), y = Math.max(r.y, c.y);
    const rr = Math.min(r.r, c.r), bb = Math.min(r.b, c.b);
    return (rr > x && bb > y) ? { x: x, y: y, r: rr, b: bb } : null;
  };
  const br = rect(body);
  const btnR = rect(btn);
  const hintR = rect(hint);
  // 正文里的文字块会被滚动区裁掉看不见的部分 —— 先裁再比，否则永远误报「压住」
  const inBody = { ".daynote": 1, ".dayhook": 1, ".daywhy": 1 };
  const sels = [".daynote", ".dayhook", ".daywhy", ".dcash", ".dslots", "[data-day-next]"];
  const texts = sels.map((s) => {
    const el = q(s);
    if (!el || !vis(el)) return null;
    const r = rect(el);
    return { sel: s, r: inBody[s] ? clipRect(r, br) : r };
  }).filter((t) => t && t.r);
  const hintOver = texts.filter((t) => overlap(hintR, t.r)).map((t) => t.sel);
  const cs = btn ? window.getComputedStyle(btn) : null;
  return {
    vw: window.innerWidth, vh: window.innerHeight,
    open: !!(wrap && !wrap.hidden),
    sh: body.scrollHeight, ch: body.clientHeight, st: body.scrollTop,
    scrollable: body.scrollHeight > body.clientHeight + 1,
    body: br, box: rect(box), foot: rect(foot),
    btnVisible: vis(btn), btnHidden: btn ? !!btn.hidden : null,
    btnText: btn ? (btn.textContent || "").trim() : null,
    btn: btnR, btnPos: cs ? cs.position : null, btnHit: hit(btn),
    btnInBody: !!(btnR && br && btnR.y >= br.y - 0.5 && btnR.b <= br.b + 0.5
                  && btnR.x >= br.x - 0.5 && btnR.r <= br.r + 0.5),
    btnFitsBody: !!(br && btnR && br.h >= btnR.h + 8),
    hintVisible: vis(hint), hintText: hint ? (hint.textContent || "").trim() : null,
    hint: hintR, hintHit: hit(hint), hintInView: inView(hintR), hintOver: hintOver,
    footInView: inView(rect(foot)),
    bodyH: br ? br.h : 0,
  };
}
"""

INJECT_STATIC = """
() => {
  const id = "probe-daymore-static";
  let st = document.getElementById(id);
  if (!st) {
    st = document.createElement("style");
    st.id = id;
    st.textContent = '.daybody .daymore { position: static !important; }';
    document.head.appendChild(st);
  }
  return "injected";
}
"""

REMOVE_STATIC = """
() => {
  const st = document.getElementById("probe-daymore-static");
  if (st) st.remove();
  return "removed";
}
"""


def measure(pg, label, w, h, queue, scroll_to=None):
    pg.set_viewport_size({"width": w, "height": h})
    pg.wait_for_timeout(260)
    _C.set_report(pg, 5, 10, queue)
    pg.wait_for_timeout(160)
    if scroll_to is not None:
        pg.evaluate(_C.SCROLL_TOP, scroll_to)
        pg.wait_for_timeout(220)
    m = pg.evaluate(READ_MORE2)
    if m:
        m["label"] = label
    return m


def fmt_btn(m):
    if not m:
        return "量不到"
    b = m.get("btn") or {}
    br = m.get("body") or {}
    return ("%s：按钮 y=%s..%s（可视区 %s..%s）· pos=%s · 命中=%s · 完整=%s · 放得下=%s · 文案「%s」· 可滚=%s"
            % (m.get("label"), round(b.get("y", -1)), round(b.get("b", -1)),
               round(br.get("y", -1)), round(br.get("b", -1)), m.get("btnPos"),
               (m.get("btnHit") or {}).get("self"), m.get("btnInBody"), m.get("btnFitsBody"),
               m.get("btnText"), m.get("scrollable")))


def fmt_hint(m):
    if not m:
        return "量不到"
    return ("%s：暗示「%s」· 可见=%s · 视口内=%s · 压住=%s · 正文高=%s · 可滚=%s"
            % (m.get("label"), m.get("hintText"), m.get("hintVisible"), m.get("hintInView"),
               m.get("hintOver") or "无", round(m.get("bodyH", 0)), m.get("scrollable")))


def hit_ok(m):
    return bool(m) and m.get("btnVisible") and (m.get("btnHit") or {}).get("self")


def runtime_checks(pg, baseline=False):
    queue = _C.long_book(TODAY, 20)
    readings = {}

    for label, w, h in VIEWPORTS:
        m = measure(pg, label, w, h, queue)
        readings[label] = m
        print("  " + fmt_btn(m))
        print("  " + fmt_hint(m))
        if baseline:
            pg.screenshot(path=os.path.join(EVID, "00-baseline-%s.png" % label))

    if baseline:
        return readings

    # ── P992：收起态首屏可见 ──
    first = [(l, readings.get(l)) for l, _, _ in VIEWPORTS]
    fits = [(l, m) for l, m in first if m and m.get("btnFitsBody")]
    unfit = [l for l, m in first if not (m and m.get("btnFitsBody"))]
    good = [l for l, m in fits if m.get("btnVisible") and m.get("btnInBody") and hit_ok(m)]
    ok("b_button_first_screen", len(good) == len(fits) and len(fits) > 0,
       "首屏完整可点 %d/%d 档（%s）；正文区放不下按钮、只记读数：%s"
       % (len(good), len(fits), "、".join(good) or "无", "、".join(unfit) or "无"))

    hit_all = [l for l, m in first if hit_ok(m)]
    ok("b_button_hittable_everywhere", len(hit_all) == len(first),
       "点得到 %d/%d 档：%s；点不到：%s"
       % (len(hit_all), len(first), "、".join(hit_all) or "无",
          "、".join(l for l, _ in first if l not in hit_all) or "无"))

    m = measure(pg, "375x667", 375, 667, queue, scroll_to=99999)
    readings["375x667-bottom"] = m
    ok("b_button_keeps_after_scroll",
       bool(m) and m.get("btnVisible") and m.get("btnInBody") and hit_ok(m),
       fmt_btn(m))

    # 判别力：把 sticky 改回 static ⇒ 必须红
    pg.set_viewport_size({"width": 375, "height": 667})
    pg.wait_for_timeout(200)
    pg.evaluate(INJECT_STATIC)
    pg.wait_for_timeout(240)
    broken = measure(pg, "375x667-static", 375, 667, queue, scroll_to=0)
    if broken:
        broken["label"] = "375x667-static"
    ok("b_sticky_broken_goes_red", not hit_ok(broken),
       "改回 static 后点得到=%s（应为 false）· %s" % (hit_ok(broken), fmt_btn(broken)))
    pg.evaluate(REMOVE_STATIC)
    pg.wait_for_timeout(240)
    back = measure(pg, "375x667-还原", 375, 667, queue, scroll_to=0)
    if back:
        back["label"] = "375x667-还原"
    ok("b_sticky_restored", hit_ok(back) and bool(back) and back.get("btnInBody"), fmt_btn(back))

    # ── P993：极矮档 ──
    for label in SHORT:
        m = readings.get(label)
        ok("c_hint_%s" % label,
           bool(m) and m.get("hintVisible") and m.get("hintInView") and bool(m.get("hintText")) and m.get("scrollable"),
           fmt_hint(m))
        ok("c_hint_clear_%s" % label,
           bool(m) and not m.get("hintOver"),
           "%s 压住：%s" % (label, (m.get("hintOver") if m else None) or "无"))
        ok("c_body_usable_%s" % label,
           bool(m) and m.get("bodyH", 0) > 0 and m.get("footInView"),
           "%s 正文高=%s · 底脚在视口内=%s" % (label, round(m.get("bodyH", 0)) if m else "?",
                                        m.get("footInView") if m else "?"))
        if m:
            pg.set_viewport_size({"width": m["vw"], "height": m["vh"]})
            pg.wait_for_timeout(220)
            pg.screenshot(path=os.path.join(EVID, "02-short-%s.png" % label))

    return readings


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4251/", help="本窗 dev 地址")
    ap.add_argument("--baseline", action="store_true", help="只量不判（取改前读数）")
    args = ap.parse_args()
    os.makedirs(EVID, exist_ok=True)

    if not args.baseline:
        owner_checks()

    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 375, "height": 667})
        pg.goto(args.url, wait_until="load")
        _C.boot(pg)
        readings = runtime_checks(pg, baseline=args.baseline)
        pg.set_viewport_size({"width": 375, "height": 667})
        pg.wait_for_timeout(240)
        pg.screenshot(path=os.path.join(EVID, "01-daymore-375x667.png"))
        b.close()

    with io.open(os.path.join(EVID, "readings.json"), "w", encoding="utf-8") as f:
        json.dump(readings, f, ensure_ascii=False, indent=2)

    if args.baseline:
        print("\n（--baseline：只量不判，读数落 readings.json）")
        return 0

    bad = [k for k, v in checks.items() if not v]
    print("\n%d 项 · %d 过 · %d 红" % (len(checks), len(checks) - len(bad), len(bad)))
    if bad:
        print("红：" + ", ".join(bad))
    with io.open(os.path.join(EVID, "probe.json"), "w", encoding="utf-8") as f:
        json.dump({"checks": checks, "detail": detail}, f, ensure_ascii=False, indent=2)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
