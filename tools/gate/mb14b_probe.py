# -*- coding: utf-8 -*-
"""批 MB14′ 探针（P828）：事件弹窗的普查到底量了什么。

这条缺口的历史（四个批次都没人去数）：
`tap_survey.py` 的 `events` 屏一直跟别的屏共用「整篇文档」的采集 ——
375 档报「事件屏 24 枚」，可那 24 枚里 21 枚是弹窗**背后**的 HUD；
而它真的只开了一个事件、滚 3 步就收工（事件表 32 条）。

这个探针不重复实现普查：它就是**跑 `tap_survey.py`**，然后把该看的数看住：
范围是不是弹窗自己的框、逐事件是不是都量了、两个数（范围 vs 全量）都在不在、
没有关闭叉这件事有没有被报出来、范围一放开枚数会不会涨。
地板口径一律来自 `tap_floor.py`，这里不另写一份。

用法：
    python -X utf8 tools/gate/mb14b_probe.py --url http://localhost:4247/
    python -X utf8 tools/gate/mb14b_probe.py --skip-runs      # 只跑源码/结构判据（快）
"""
import argparse
import glob
import io
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
GAME = os.path.join(ROOT, "game")
SURVEY = os.path.join(HERE, "tap_survey.py")
sys.path.insert(0, HERE)

import tap_survey as ts  # noqa: E402  同一个工具，不复制它的采集逻辑
from tap_floor import strip_comments  # noqa: E402

OUT = os.path.join(GAME, "data", "evidence", "mb14b-2026-12-08", "probe")
MIN_TOTAL = 8          # 任务书 §八 的门槛：事件屏的枚数不许退回「三条」
EVENT_COUNT_MIN = 20   # 事件表 32 条，至少要被打开这么多个

CHECKS = []


def check(name, ok, detail=""):
    CHECKS.append({"name": name, "ok": bool(ok), "detail": detail})
    return bool(ok)


def survey_source():
    with io.open(SURVEY, encoding="utf-8") as f:
        return f.read().replace("\r\n", "\n")


def code_only(text):
    """剥掉整行 `#` 注释（病史里留着旧 id 与旧行为，断言要看代码）。"""
    return "\n".join("" if ln.lstrip().startswith("#") else ln for ln in text.split("\n"))


def run_survey(viewport, sub, extra=None):
    """跑一遍普查（只量 events 屏），返回它的 JSON。"""
    out_dir = os.path.join(OUT, sub)
    os.makedirs(out_dir, exist_ok=True)
    cmd = [sys.executable, "-X", "utf8", SURVEY, "--url", URL,
           "--views", "events", "--viewport", viewport, "--out-dir", out_dir]
    cmd += list(extra or [])
    path = os.path.join(out_dir, "survey-%s.json" % viewport)
    if os.path.exists(path):
        # 先删掉上一轮的产物：普查跑挂（连不上页）时不许把旧结果当这一轮的读数。
        # 批 MB14′ 踩过：4247 的 dev 已关，rc=1，但读到了次窗留下的 71 枚，判据看着绿。
        os.remove(path)
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    d = {}
    if os.path.exists(path):
        with io.open(path, encoding="utf-8") as f:
            d = json.load(f)
    ev = (d.get("views") or {}).get("events") or {}
    return {"rc": proc.returncode, "path": path, "viewport": d, "events": ev,
            "errs": d.get("errs") or [], "tail": (proc.stdout or "")[-400:]}


def a_source_checks(src):
    code = code_only(src)

    check("a_event_scope",
          'EVENT_SCOPE = ".eventmodal:not([hidden]) .eventbox"' in src
          and "scope=scope" in src and "def event_scope()" in src,
          "范围常量 + 生效路径都在（.eventmodal:not([hidden]) .eventbox）")

    check("a_choices_selector",
          'EVENT_CHOICES = "[data-evt-choice]"' in src
          and "root.querySelectorAll('[data-evt-choice]').length" in src,
          "选项按钮选择器在，且枚数按它数")

    fn = src[src.index("def measure_events"):]
    check("a_scroll_reset",
          "pg.evaluate(TOP)" in fn,
          "每个事件量之前都回到顶部（scrollTop = 0）")

    check("a_two_numbers",
          '"total": total' in fn and '"docWide": doc_wide' in fn
          and 'rep["maxPerEvent"] = max_per_event' in fn
          and '"scopeShrank"' in fn,
          "报告同时有 total / docWide / maxPerEvent 三个数，判别力字段 scopeShrank 在")

    dead = [x for x in ("bamboo_shortage", "street_repair") if x in code]
    check("a_events_from_source",
          "def event_ids(" in src and 'EVENTS_SRC = os.path.join(ROOT, "game", "src", "data", "events.ts")' in src
          and "for eid in event_ids():" in fn and not dead,
          "事件 id 从 events.ts 读（%d 条），死 id %s" % (len(ts.event_ids()), dead or "无"))


def b_struct_tests():
    proc = subprocess.run(["npx", "vitest", "run", "tools/mb14b.test.ts", "--no-file-parallelism"],
                          cwd=GAME, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          shell=True)
    m = re.search(r"Tests\s+(\d+)\s+passed", proc.stdout or "")
    n = int(m.group(1)) if m else 0
    check("b_mb14b_tests", n >= 6, "tools/mb14b.test.ts %d passed（门槛 6）" % n)


def c_runs(do_runs):
    if not do_runs:
        check("c_events_375", False, "跳过（--skip-runs）")
        check("c_events_320", False, "跳过（--skip-runs）")
        check("c_events_stable", False, "跳过（--skip-runs）")
        check("c_events_at_bottom", False, "跳过（--skip-runs）")
        check("c_no_close_x", False, "跳过（--skip-runs）")
        check("d_scope_breaks", False, "跳过（--skip-runs）")
        check("d_floor_injected", False, "跳过（--skip-runs）")
        check("f_no_pageerror", False, "跳过（--skip-runs）")
        return {}

    r375 = run_survey("375x667", "375-a")
    r375b = run_survey("375x667", "375-b")
    r320 = run_survey("320x640", "320")

    def ok_run(r, tag):
        e = r["events"]
        return (r["rc"] == 0 and e.get("bad") == 0 and e.get("total", 0) >= MIN_TOTAL
                and e.get("eventsOpened", 0) >= EVENT_COUNT_MIN
                and e.get("choicesMatch") is True)

    check("c_events_375", ok_run(r375, "375"),
          "375 · total %s 枚 · 不达标 %s · 打开 %s/%s 个事件 · rc=%s"
          % (r375["events"].get("total"), r375["events"].get("bad"),
             r375["events"].get("eventsOpened"), r375["events"].get("eventCount"),
             r375["rc"]))
    check("c_events_320", ok_run(r320, "320"),
          "320 · total %s 枚 · 不达标 %s · 打开 %s/%s 个事件 · rc=%s"
          % (r320["events"].get("total"), r320["events"].get("bad"),
             r320["events"].get("eventsOpened"), r320["events"].get("eventCount"),
             r320["rc"]))
    check("c_events_stable",
          r375["events"].get("total") == r375b["events"].get("total")
          and r375["events"].get("total", 0) > 0,
          "两次连跑 total：%s / %s" % (r375["events"].get("total"), r375b["events"].get("total")))
    check("c_events_at_bottom",
          all(r["events"].get("atBottom") is True for r in (r375, r375b, r320))
          and all(r["events"].get("overflowMax") == 0 for r in (r375, r375b, r320)),
          "三跑 atBottom 全 True、overflowMax 全 0（事件内容一屏放得下，不需要滚）")

    with io.open(os.path.join(ROOT, "game", "src", "ui", "hud.ts"), encoding="utf-8") as f:
        hud = f.read().replace("\r\n", "\n")
    tpl_at = hud.find('class = "modal eventmodal"')
    tpl = hud[tpl_at:tpl_at + 1800] if tpl_at >= 0 else ""
    check("c_no_close_x",
          all(r["events"].get("closeX") == 0 for r in (r375, r320))
          and bool(r375["events"].get("noCloseNote"))
          and ".mclose" not in tpl,
          "closeX 全 0 · 结论已写进报告：「%s」· hud.ts 模板里没有 .mclose"
          % (r375["events"].get("noCloseNote") or "")[:32])

    # 判别力 1：范围放开（回到旧口径）⇒ 枚数必须涨
    wide = run_survey("320x640", "320-wide", ["--event-scope", "none"])
    base = r320["events"].get("total", 0)
    bw = wide["events"].get("total", 0)
    check("d_scope_breaks", bw >= max(MIN_TOTAL, base * 5),
          "范围放开：total %s → %s（旧口径把背后 HUD 一起算进来）；单事件 %s → %s"
          % (base, bw, r320["events"].get("maxPerEvent"), wide["events"].get("maxPerEvent")))

    # 判别力 2：把选项按钮按扁 ⇒ 不达标必须 > 0
    flat = run_survey("320x640", "320-flat",
                      ["--inject", ".eventchoices .evtbtn{min-height:0!important;height:14px!important}"])
    check("d_floor_injected", flat["events"].get("bad", 0) > 0,
          "注入 min-height:0/height:14px ⇒ 不达标 %s 枚（原 %s）"
          % (flat["events"].get("bad"), r320["events"].get("bad")))

    errs = r375["errs"] + r375b["errs"] + r320["errs"]
    check("f_no_pageerror", not errs, "三跑页面错 %d 条 %s" % (len(errs), errs[:2]))
    return {"runs": {"375": r375, "375b": r375b, "320": r320, "wide": wide, "flat": flat}}


def e_econ_untouched():
    proc = subprocess.run(["git", "status", "--porcelain", "-uall", "--", "game/src", "game/data/events.ts"],
                          cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    dirty = [ln for ln in (proc.stdout or "").split("\n") if ln.strip()]
    check("e_econ_untouched", not dirty,
          "产品代码与事件表都没动（%d 个改动文件）%s" % (len(dirty), dirty[:2]))


def main():
    global URL, OUT
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=os.environ.get("PW_URL", "http://localhost:4247/"))
    ap.add_argument("--skip-runs", action="store_true", help="只跑源码/结构判据（不连浏览器）")
    ap.add_argument("--out-dir", default=OUT)
    args = ap.parse_args()
    URL = args.url
    OUT = args.out_dir
    os.makedirs(OUT, exist_ok=True)

    print("批 MB14′ 探针 · 事件弹窗普查 · %s" % URL)
    src = survey_source()
    a_source_checks(src)
    b_struct_tests()
    runs = c_runs(not args.skip_runs)
    e_econ_untouched()

    print("")
    for c in CHECKS:
        print("  %s %-24s %s" % ("✓" if c["ok"] else "✗", c["name"], c["detail"]))
    passed = sum(1 for c in CHECKS if c["ok"])
    payload = {"url": URL, "checks": CHECKS, "passed": passed, "total": len(CHECKS)}
    if runs.get("runs"):
        payload["runs"] = {k: {"rc": v["rc"], "total": v["events"].get("total"),
                               "bad": v["events"].get("bad"),
                               "docWide": v["events"].get("docWide"),
                               "maxPerEvent": v["events"].get("maxPerEvent"),
                               "closeX": v["events"].get("closeX"),
                               "atBottom": v["events"].get("atBottom")}
                           for k, v in runs["runs"].items()}
    with io.open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
    print("\n%d/%d true" % (passed, len(CHECKS)))
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    sys.exit(main())
