# -*- coding: utf-8 -*-
"""MB109′ · P1436 多引擎手机矩阵探针（Chromium / Firefox / WebKit 本机模拟）。

复用 `mb107_mobilematrix_probe.py` 的六档视口、九项判据、阈值与页面操作，
仅把浏览器启动/上下文创建改为 `--engine chromium|firefox|webkit`。

硬边界：
  · Firefox 的 `new_context(is_mobile=True)` 不被 Playwright 支持，按
    `iphone_flow_probe.py` 既有口径只去掉 is_mobile；has_touch 若被运行时拒绝，
    也明确记入 `context_dropped`，**不伪造**为已启用。
  · WebKit / Firefox 都是本机 Playwright 引擎模拟，**不是真机、真实 Safari、
    真实移动版 Firefox、微信内置浏览器**；真机项一律 not_run，归 P1436。
  · 判据不修改、不放宽：任一引擎失败就保留原始红项与异常。
  · 每档一个隔离的子进程（防止 WebKit 收尾挂死拖垮整轮），父进程带超时杀树、
    逐档合并；子进程把读数逐条原子落盘。

用法：
    python -X utf8 tools/gate/mb109_matrix_engines_probe.py --engine firefox
    python -X utf8 tools/gate/mb109_matrix_engines_probe.py --engine webkit --url http://localhost:4277/?mode=classic&seed=11
    python -X utf8 tools/gate/mb109_matrix_engines_probe.py --engine chromium --only portrait-360x740
"""
from __future__ import annotations

import argparse
import faulthandler
import json
import os
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from playwright.sync_api import sync_playwright

import probe_watchdog
from mb107_mobilematrix_probe import (
    BASE_JS,
    COLL_JS,
    MODAL_JS,
    SUMMARY_MIN,
    TAB_EPS,
    TAB_MIN,
    TABS,
    TIERS,
    TOUCH_FLOOR,
    UA_ANDROID,
    enter_classic,
    open_modal_recipe,
    tab_boxes_ok,
)

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE_DIR = ROOT / "game" / "data" / "evidence" / "mb109-engines-2026-12-30"
DEFAULT_URL = "http://localhost:4277/?mode=classic&seed=11"
RUNS_DIR = ROOT / "runs" / "W0-mb109"

ENGINES = ("chromium", "firefox", "webkit")
ENGINE_LABELS = {"chromium": "Chromium", "firefox": "Firefox", "webkit": "WebKit"}
ENGINE_NOTES = {
    "chromium": (
        "Playwright Chromium headless（本机模拟视口：is_mobile + has_touch，UA Android 14 Pixel 7，DPR2）；"
        "不是真机/真实 Android Chrome。"
    ),
    "firefox": (
        "Playwright Firefox headless（本机模拟视口：has_touch=True；is_mobile 被 Playwright Firefox 拒绝，"
        "已如实丢弃，UA Android 14 Pixel 7，DPR2）；不是真机/移动版 Firefox。"
    ),
    "webkit": (
        "Playwright WebKit headless（本机模拟视口：is_mobile + has_touch，UA Android 14 Pixel 7，DPR2）；"
        "不是真机 iOS/Safari，也不覆盖微信内置浏览器。"
    ),
}

CHECK_IDS = (
    "doc_no_h_overflow",
    "stage_in_viewport",
    "recipe_modal_no_h_overflow",
    "seven_tabs_open_own_pane",
    "seven_tabs_44_screen",
    "collection_modal_no_h_overflow",
    "collection_summary_44",
    "pageerror_0",
    "console_nonapi_error_0",
)

NOT_RUN = [
    "真机 iOS Safari",
    "真机 Android Chrome",
    "微信内置浏览器（X5 / WKWebView）",
    "输入法弹起与软键盘顶起",
    "锁屏 / 切后台 / 杀后台恢复",
    "云真机",
    "真实触屏手势（捏合缩放、长按、滑动惯性）",
]

DEFAULT_TIER_SECONDS = 120.0
TEARDOWN_GUARD_SECONDS = 8.0

ENV_JS = r"""
() => {
  const mq = (q) => matchMedia(q).matches;
  return {
    ua: navigator.userAgent,
    platform: navigator.platform || "",
    maxTouchPoints: navigator.maxTouchPoints || 0,
    ontouchstart: ("ontouchstart" in window),
    pointerCoarse: mq("(pointer: coarse)"),
    pointerFine: mq("(pointer: fine)"),
    pointerNone: mq("(pointer: none)"),
    hoverHover: mq("(hover: hover)"),
    hoverNone: mq("(hover: none)"),
    anyPointerCoarse: mq("(any-pointer: coarse)"),
    anyHoverHover: mq("(any-hover: hover)"),
    vw: innerWidth, vh: innerHeight, dpr: devicePixelRatio,
    visualViewport: window.visualViewport ? {
      w: +visualViewport.width.toFixed(3),
      h: +visualViewport.height.toFixed(3),
      scale: +visualViewport.scale.toFixed(4)
    } : null,
    screen: {w: screen.width, h: screen.height, aw: screen.availWidth, ah: screen.availHeight}
  };
}
"""


# ────────────────────────── 子进程树清理（沿用 P1447 口径） ──────────────────────────

def _kill_descendants(pid):
    try:
        import psutil  # type: ignore
        parent = psutil.Process(pid)
        procs = parent.children(recursive=True)
        for proc in procs:
            try:
                proc.terminate()
            except Exception:
                pass
        try:
            psutil.wait_procs(procs, timeout=3)
        except Exception:
            pass
        for proc in procs:
            try:
                if proc.is_running():
                    proc.kill()
            except Exception:
                pass
    except Exception:
        pass


def _kill_tree(pid):
    try:
        import psutil  # type: ignore
        parent = psutil.Process(pid)
        procs = parent.children(recursive=True)
        for proc in procs:
            try:
                proc.terminate()
            except Exception:
                pass
        try:
            parent.terminate()
        except Exception:
            pass
        _, alive = psutil.wait_procs(procs + [parent], timeout=5)
        for proc in alive:
            try:
                proc.kill()
            except Exception:
                pass
    except Exception:
        pass
    if os.name == "nt":
        try:
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
        except Exception:
            pass
    else:
        try:
            import signal
            os.kill(pid, signal.SIGKILL)
        except Exception:
            pass


def _write_json_atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = str(path) + ".tmp"
    for _ in range(6):
        try:
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False, indent=2)
            os.replace(tmp, str(path))
            return True
        except (PermissionError, OSError):
            time.sleep(0.15)
    return False


def _tier_by_id(tier_id):
    for tier in TIERS:
        if tier["id"] == tier_id:
            return tier
    return None


def _tier_dir(out_path, engine):
    return Path(out_path).parent / ("%s-tiers" % engine)


def _tier_path(out_path, engine, tier_id):
    return _tier_dir(out_path, engine) / ("tier-%s.json" % tier_id)


def _classic_base(url):
    """mb107.enter_classic 自己会拼 `/?mode=classic&seed=11`。

    允许 --url 直接抄任务里的完整入口（带 ?mode=classic&seed=11），也允许只给
    origin/路径前缀；这里剥掉 query/fragment，交给 enter_classic 统一拼，避免拼出
    `...?mode=classic&seed=11/?mode=classic&seed=11` 这种重复 query。
    """
    text = (url or "").strip()
    parts = urlsplit(text)
    if not parts.scheme or not parts.netloc:
        return text.rstrip("/")
    return urlunsplit((parts.scheme, parts.netloc, parts.path.rstrip("/"), "", ""))


# ────────────────────────── 引擎上下文（如实记录限制） ──────────────────────────

def _create_context(browser, engine, w, h):
    """创建浏览器上下文；明确记录请求项、实际生效项与被引擎拒绝而丢弃的项。"""
    requested = {
        "viewport": {"width": w, "height": h},
        "device_scale_factor": 2,
        "is_mobile": True,
        "has_touch": True,
        "user_agent": UA_ANDROID,
    }
    applied = dict(requested)
    dropped = []
    if engine == "firefox":
        applied.pop("is_mobile", None)
        dropped.append({
            "option": "is_mobile",
            "reason": "Playwright Firefox 不支持 options.isMobile（沿用 iphone_flow_probe.py 的既有适配）",
        })
    while True:
        try:
            ctx = browser.new_context(**applied)
            return ctx, requested, applied, dropped
        except Exception as exc:  # noqa: BLE001
            low = str(exc).lower().replace("_", "")
            removed = None
            if "ismobile" in low and "is_mobile" in applied:
                removed = "is_mobile"
            elif "hastouch" in low and "has_touch" in applied:
                removed = "has_touch"
            if removed is None:
                raise
            applied.pop(removed, None)
            dropped.append({
                "option": removed,
                "reason": "Playwright 运行时拒绝该选项：%s" % str(exc)[:240],
            })


def _failed_tier_payload(engine, tier, error_text, browser_version=""):
    checks = [{
        "id": cid,
        "ok": False,
        "detail": {"stage": "child_error", "error": error_text[:400]},
    } for cid in CHECK_IDS]
    return {
        "id": tier["id"], "engine": engine, "w": tier["w"], "h": tier["h"],
        "orientation": tier["orientation"], "finished": True, "ok": False,
        "error": error_text[:600], "browser_version": browser_version,
        "checks": checks, "checks_total": len(checks), "checks_passed": 0,
    }


def _run_tier_on_page(pg, engine, tier, args, shots_dir, tier_path, result):
    """在已建好的 page 上执行 mb107 的九项判据；每出一条立即原子落盘。"""
    w, h = tier["w"], tier["h"]
    checks = []
    page_errors = []
    console_errors = []
    api_console_errors = []
    result.update({
        "checks": checks,
        "api_console_errors": api_console_errors,
        "started_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "w": w, "h": h, "orientation": tier["orientation"], "id": tier["id"],
        "engine": engine, "finished": False, "ok": False,
    })
    screenshot_errors = []
    result["screenshot_errors"] = screenshot_errors

    def persist():
        result["checks_total"] = len(checks)
        result["checks_passed"] = sum(1 for c in checks if c["ok"])
        result["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        _write_json_atomic(tier_path, result)

    def add(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})
        print(("  PASS " if ok else "  FAIL ") + cid + " · " +
              json.dumps(detail, ensure_ascii=False), flush=True)
        persist()

    def shot(name):
        if shots_dir is None:
            return
        try:
            pg.screenshot(path=str(Path(shots_dir) / ("%s-%s.png" % (tier["id"], name))))
        except Exception as exc:  # noqa: BLE001
            screenshot_errors.append({"name": name, "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])})
            print("  [shot-warn] %s-%s: %s" % (tier["id"], name, str(exc)[:160]), flush=True)

    def on_pageerror(err):
        page_errors.append(str(err)[:400])

    def on_console(msg):
        try:
            if msg.type != "error":
                return
            loc = msg.location or {}
            loc_url = loc.get("url") or ""
            text = msg.text or ""
            item = {"url": loc_url, "text": text[:300]}
            if "/laoyou-api/" in loc_url or "/laoyou-api/" in text:
                api_console_errors.append(item)
            else:
                console_errors.append(item)
        except Exception as exc:  # noqa: BLE001
            console_errors.append({"url": "", "text": "listener error: %r" % (exc,)})

    try:
        pg.on("pageerror", on_pageerror)
        pg.on("console", on_console)

        result["requested_url"] = args.url
        result["classic_base"] = _classic_base(args.url)
        enter_classic(pg, result["classic_base"], seed=11)
        result["landed_url"] = pg.url
        pg.wait_for_timeout(300)

        result["env"] = pg.evaluate(ENV_JS)
        base = pg.evaluate(BASE_JS)
        result["base"] = base
        shot("main")

        stage = base.get("stage") or {}
        sr = stage.get("rect") or {}
        inside = (bool(sr) and sr["x"] >= -1.5 and sr["y"] >= -1.5
                  and sr["r"] <= w + 1.5 and sr["b"] <= h + 1.5)
        fills = (bool(sr) and abs(sr["x"]) <= 1.5 and abs(sr["y"]) <= 1.5
                 and abs(sr["w"] - w) <= 1.5 and abs(sr["h"] - h) <= 1.5)
        add("doc_no_h_overflow", (base["docSW"] - base["vw"]) <= 1,
            {"docSW": base["docSW"], "innerWidth": base["vw"], "bodySW": base["bodySW"],
             "docCW": base["docCW"], "overflowX": base.get("htmlOverflowX")})
        add("stage_in_viewport", inside,
            {"stage": sr, "vw": w, "vh": h, "fillsViewport": fills,
             "transform": stage.get("transform"), "position": stage.get("position"),
             "stageKind": base.get("stageKind"), "stageScaleVar": base.get("stageScaleVar")})

        open_modal_recipe(pg)
        first = pg.evaluate(MODAL_JS)
        result["modal_first"] = first
        shot("recipe")

        fpane = first.get("pane") or {}
        fmb = first.get("mb") or {}
        r_ok = (bool(first.get("modal")) and fpane.get("pane") == "recipe"
                and fmb.get("delta", 99) <= 1 and fpane.get("delta", 99) <= 1
                and first.get("visPaneCount") == 1 and first.get("boxInViewportX") is True)
        add("recipe_modal_no_h_overflow", r_ok,
            {"pane": fpane.get("pane"), "mbSW": fmb.get("sw"), "mbCW": fmb.get("cw"),
             "mbDelta": fmb.get("delta"), "paneSW": fpane.get("sw"), "paneCW": fpane.get("cw"),
             "paneDelta": fpane.get("delta"), "box": first.get("box"),
             "boxInViewportX": first.get("boxInViewportX"),
             "boxInViewportY": first.get("boxInViewportY"),
             "visPaneCount": first.get("visPaneCount")})

        # 七个页签逐个真点开各自 pane
        sweep = {}
        coll = None
        open_problems = []
        last_tabs = []
        for tab in TABS:
            entry = {"clicked": False, "paneOk": False, "active": False, "openedOk": False}
            try:
                pg.locator('.modalhd [data-tab2="%s"]' % tab).click(timeout=5000)
                entry["clicked"] = True
                pg.wait_for_timeout(350)
                snap = pg.evaluate(MODAL_JS)
                p = snap.get("pane") or {}
                entry["pane"] = p.get("pane")
                entry["visPaneCount"] = snap.get("visPaneCount")
                entry["activeTabs"] = snap.get("activeTabs")
                entry["title"] = snap.get("title")
                entry["mbDelta"] = (snap.get("mb") or {}).get("delta")
                entry["paneDelta"] = p.get("delta")
                entry["paneOk"] = (bool(snap.get("modal")) and snap.get("visPaneCount") == 1
                                   and p.get("pane") == tab)
                entry["active"] = tab in (snap.get("activeTabs") or [])
                entry["openedOk"] = entry["paneOk"] and entry["active"]
                sweep[tab] = {
                    "pane": p.get("pane"), "visPaneCount": snap.get("visPaneCount"),
                    "activeTabs": snap.get("activeTabs"), "mbDelta": entry["mbDelta"],
                    "paneDelta": entry["paneDelta"], "paneSw": p.get("sw"), "paneCw": p.get("cw"),
                    "title": snap.get("title"), "box": snap.get("box"),
                }
                if snap.get("tabs"):
                    last_tabs = snap.get("tabs")
                if tab == "collection":
                    coll = pg.evaluate(COLL_JS)
                    shot("collection")
                else:
                    shot("tab-%s" % tab)
            except Exception as exc:  # noqa: BLE001
                entry["error"] = "%s: %s" % (type(exc).__name__, str(exc)[:200])
            if not entry["openedOk"]:
                open_problems.append({"tab": tab, "entry": entry})
            sweep.setdefault(tab, {}).update({"click": entry})

        result["tab_sweep"] = sweep
        result["collection"] = coll or {}
        add("seven_tabs_open_own_pane", len(open_problems) == 0 and len(sweep) == 7,
            {"problems": open_problems,
             "clicked": [t for t in TABS if sweep.get(t, {}).get("click", {}).get("clicked")],
             "openedOk": [t for t in TABS if sweep.get(t, {}).get("click", {}).get("openedOk")],
             "panes": {t: sweep.get(t, {}).get("pane") for t in TABS}})

        ok_boxes, box_info = tab_boxes_ok(last_tabs, w, h)
        add("seven_tabs_44_screen", ok_boxes, dict(box_info, minFloor=TAB_MIN, eps=TAB_EPS))

        coll = coll or {}
        coll_ok = (coll.get("pane") == "collection" and coll.get("mbDelta") is not None
                   and coll.get("mbDelta") <= 1 and coll.get("paneDelta") is not None
                   and coll.get("paneDelta") <= 1)
        add("collection_modal_no_h_overflow", coll_ok,
            {"pane": coll.get("pane"), "mbSW": coll.get("mbSW"), "mbCW": coll.get("mbCW"),
             "mbDelta": coll.get("mbDelta"), "paneSW": coll.get("paneSW"),
             "paneCW": coll.get("paneCW"), "paneDelta": coll.get("paneDelta"),
             "collectionBox": (sweep.get("collection") or {}).get("box")})

        add("collection_summary_44",
            (coll.get("sumCount", 0) >= 1) and (coll.get("minH", 0) >= SUMMARY_MIN),
            {"sumCount": coll.get("sumCount"), "allSummaryCount": coll.get("allSummaryCount"),
             "minH": coll.get("minH"), "maxH": coll.get("maxH"), "floor": SUMMARY_MIN,
             "heights": coll.get("heights")})

        add("pageerror_0", not page_errors,
            {"count": len(page_errors), "errors": page_errors[:5]})
        add("console_nonapi_error_0", not console_errors,
            {"count": len(console_errors), "errors": console_errors[:5],
             "apiErrorCount": len(api_console_errors), "apiErrors": api_console_errors[:5]})
    except Exception as exc:  # noqa: BLE001
        traceback.print_exc()
        err = "%s: %s" % (type(exc).__name__, str(exc)[:400])
        result["error"] = err
        have = {c["id"] for c in checks}
        for cid in CHECK_IDS:
            if cid not in have:
                add(cid, False, {"stage": "tier_error", "error": err,
                                 "note": "未跑到该判据（保留失败，不补绿）"})
    finally:
        # 无论成功失败都按 9 项补齐读数；缺项记红而不是缩水
        have = {c["id"] for c in checks}
        for cid in CHECK_IDS:
            if cid not in have:
                add(cid, False, {"stage": "missing_reading",
                                 "error": result.get("error") or "未产出读数"})
        order = {cid: i for i, cid in enumerate(CHECK_IDS)}
        checks.sort(key=lambda c: order.get(c["id"], 99))
        result["checks_total"] = len(checks)
        result["checks_passed"] = sum(1 for c in checks if c["ok"])
        result["ok"] = (len(checks) == len(CHECK_IDS) and all(c["ok"] for c in checks)
                        and not result.get("error"))
        result["finished"] = True
        result["finished_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        persist()


def _tier_child(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--_tier-child", required=True)
    ap.add_argument("--engine", choices=ENGINES, required=True)
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--out", required=True)
    ap.add_argument("--shots", default="")
    ap.add_argument("--tier-seconds", type=float, default=DEFAULT_TIER_SECONDS)
    args = ap.parse_args(argv)

    tier = _tier_by_id(args._tier_child)
    if tier is None:
        print("[mb109] 未知档位 %s" % args._tier_child, flush=True)
        return 2
    out_path = Path(args.out)
    shots_dir = Path(args.shots) if args.shots not in ("", "-", "none") else None
    if shots_dir is not None:
        shots_dir.mkdir(parents=True, exist_ok=True)
    tier_path = _tier_path(out_path, args.engine, tier["id"])
    tier_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.remove(str(tier_path))
    except FileNotFoundError:
        pass

    def deadline_fire():
        sys.stderr.write("\n[mb109] %s（%s）%s 子进程 %.0fs 未跑完 → 打栈、清理子进程树、exit 97\n"
                         % (engine_holder["engine"], tier["id"], ENGINE_LABELS[engine_holder["engine"]],
                            args.tier_seconds))
        sys.stderr.flush()
        try:
            faulthandler.dump_traceback(file=sys.stderr)
        except Exception:
            pass
        _kill_descendants(os.getpid())
        os._exit(97)

    engine_holder = {"engine": args.engine}
    deadline = threading.Timer(args.tier_seconds, deadline_fire)
    deadline.daemon = True
    deadline.start()

    pw = browser = ctx = pg = None
    result = {
        "id": tier["id"], "engine": args.engine, "w": tier["w"], "h": tier["h"],
        "orientation": tier["orientation"], "finished": False, "ok": False,
        "checks": [], "checks_total": 0, "checks_passed": 0,
    }
    print("\n── %s（%d×%d，%s）· engine=%s" % (
        tier["id"], tier["w"], tier["h"], tier["orientation"], args.engine), flush=True)
    try:
        pw = sync_playwright().start()
        browser = getattr(pw, args.engine).launch(headless=True)
        result["browser_version"] = browser.version
        ctx, requested, applied, dropped = _create_context(browser, args.engine, tier["w"], tier["h"])
        result["context_requested"] = requested
        result["context_applied"] = applied
        result["context_dropped"] = dropped
        print("  context requested=%s" % json.dumps(requested, ensure_ascii=False), flush=True)
        print("  context applied=%s dropped=%s" % (
            json.dumps(applied, ensure_ascii=False), json.dumps(dropped, ensure_ascii=False)), flush=True)
        pg = ctx.new_page()
        pg.set_default_timeout(15000)
        _run_tier_on_page(pg, args.engine, tier, args, shots_dir, tier_path, result)
    except Exception as exc:  # noqa: BLE001
        traceback.print_exc()
        err = "%s: %s" % (type(exc).__name__, str(exc)[:400])
        if not result.get("checks"):
            result.update(_failed_tier_payload(args.engine, tier, err, result.get("browser_version", "")))
        else:
            have = {c["id"] for c in result["checks"]}
            for cid in CHECK_IDS:
                if cid not in have:
                    result["checks"].append({"id": cid, "ok": False,
                                             "detail": {"stage": "child_exception", "error": err}})
            result["error"] = err
            result["checks_total"] = len(result["checks"])
            result["checks_passed"] = sum(1 for c in result["checks"] if c["ok"])
            result["ok"] = False
            result["finished"] = True
        _write_json_atomic(tier_path, result)

    all_ok = (bool(result.get("finished")) and len(result.get("checks", [])) == len(CHECK_IDS)
              and all(c.get("ok") for c in result["checks"]) and not result.get("error"))
    result["ok"] = all_ok
    result["finished"] = True
    result["checks_total"] = len(result.get("checks", []))
    result["checks_passed"] = sum(1 for c in result.get("checks", []) if c.get("ok"))
    _write_json_atomic(tier_path, result)
    rc = 0 if all_ok else 1
    print("档位 %s：%s（%d/%d）" % (
        tier["id"], "PASS" if result["ok"] else "FAIL",
        result["checks_passed"], result["checks_total"]), flush=True)

    def teardown_fire():
        sys.stderr.write("[mb109] %s 收尾（page/context/browser/stop）超过 %.0fs → 清 %s 子进程树，按已落盘读数 exit %d\n"
                         % (tier["id"], TEARDOWN_GUARD_SECONDS, ENGINE_LABELS[args.engine], rc))
        sys.stderr.flush()
        try:
            faulthandler.dump_traceback(file=sys.stderr)
        except Exception:
            pass
        _kill_descendants(os.getpid())
        os._exit(rc)

    guard = None
    if pw is not None:
        guard = threading.Timer(TEARDOWN_GUARD_SECONDS, teardown_fire)
        guard.daemon = True
        guard.start()
    try:
        for name, obj in (("page", pg), ("context", ctx), ("browser", browser)):
            if obj is None:
                continue
            try:
                obj.close()
            except Exception as exc:  # noqa: BLE001
                print("[mb109] %s close %s 报错（忽略）：%r" % (tier["id"], name, exc), flush=True)
        if pw is not None:
            try:
                pw.stop()
            except Exception as exc:  # noqa: BLE001
                print("[mb109] %s stop 报错（忽略）：%r" % (tier["id"], exc), flush=True)
    finally:
        if guard is not None:
            guard.cancel()
        deadline.cancel()
    _kill_descendants(os.getpid())
    print("[mb109] %s 收尾完成，exit %d" % (tier["id"], rc), flush=True)
    return rc


# ────────────────────────── 父进程：逐档子进程 + 合并 ──────────────────────────

def _read_tier(path, engine, tier, rc, seconds, err_text=""):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except Exception as exc:  # noqa: BLE001
        data = _failed_tier_payload(
            engine, tier,
            "未读到本档 JSON（child_rc=%s，%.1fs）：%s: %s" % (rc, seconds, type(exc).__name__, exc)
        )
    raw_checks = data.get("checks") or []
    by_id = {c.get("id"): c for c in raw_checks if isinstance(c, dict)}
    checks = []
    for cid in CHECK_IDS:
        if cid in by_id:
            c = dict(by_id[cid])
            c["ok"] = bool(c.get("ok"))
            checks.append(c)
        else:
            checks.append({
                "id": cid, "ok": False,
                "detail": {"stage": "not_reached",
                           "reason": "子进程未产出该判据（child_rc=%s，%.1fs）%s"
                                     % (rc, round(seconds, 1), ("；" + err_text) if err_text else "")}
            })
    data["checks"] = checks
    data["checks_total"] = len(checks)
    data["checks_passed"] = sum(1 for c in checks if c["ok"])
    # 子进程正常跑完但断言红 → rc=1；仍算「已跑完的失败」，不能记成超时/未完成
    data["finished"] = bool(data.get("finished")) and rc in (0, 1)
    data["ok"] = bool(data["finished"] and rc == 0 and len(checks) == len(CHECK_IDS)
                      and all(c["ok"] for c in checks) and not data.get("error"))
    data["child_rc"] = rc
    data["seconds"] = round(seconds, 2)
    data.setdefault("engine", engine)
    data.setdefault("id", tier["id"])
    data.setdefault("w", tier["w"])
    data.setdefault("h", tier["h"])
    data.setdefault("orientation", tier["orientation"])
    return data


def _payload(args, todo, tiers, seats, finished):
    checks = [c for t in tiers for c in t.get("checks", [])]
    bad = [c for c in checks if not c.get("ok")]
    tiers_done = [t["id"] for t in tiers]
    tiers_all = [t["id"] for t in TIERS]
    complete = all(tid in tiers_done for tid in tiers_all)
    child_bad = any(s["rc"] != 0 for s in seats)
    tier_ok = bool(tiers) and all(t.get("ok") for t in tiers)
    ok = bool(tier_ok and not child_bad and (complete or bool(args.only)))
    browser_versions = sorted({t.get("browser_version") for t in tiers if t.get("browser_version")})
    failed = []
    for t in tiers:
        for c in t.get("checks", []):
            if not c.get("ok"):
                failed.append({"tier": t["id"], "check": c.get("id"), "detail": c.get("detail")})
    return {
        "probe": "mb109_matrix_engines_probe.py",
        "batch": "MB109′",
        "gap": "P1436",
        "engine": args.engine,
        "engine_label": ENGINE_LABELS[args.engine],
        "browser_versions": browser_versions,
        "engine_note": ENGINE_NOTES[args.engine],
        "disclaimer": ENGINE_NOTES[args.engine] + " 本机模拟引擎通道，不替代真机；P1436 仍开。",
        "not_run": NOT_RUN,
        "limitations": (
            [
                "Playwright Firefox 不支持 options.isMobile，本探针未传入；has_touch 是否生效以每档 context_dropped/context_applied/env 为准。",
                "Firefox 去掉 is_mobile 后是桌面引擎 + 触摸模拟，hover:none/maxTouchPoints 等特征可能与真实移动浏览器不同。",
            ] if args.engine == "firefox" else (
                [
                    "Playwright WebKit 是 Windows 本机构建，与真机 iOS Safari / WKWebView 的字体、地址栏、视口缩放、触摸手势、后台回收不同。",
                ] if args.engine == "webkit" else [
                    "Playwright Chromium 是桌面 headless 的移动视口模拟，不是真机 Android Chrome。",
                ]
            )
        ),
        "url": args.url,
        "at": args.at,
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "finished_at": time.strftime("%Y-%m-%d %H:%M:%S") if finished else None,
        "finished": finished,
        "matrix_complete": complete,
        "ok": ok,
        "tabs": TABS,
        "check_ids": list(CHECK_IDS),
        "thresholds": {
            "tabMinW_H": TAB_MIN, "tabEps": TAB_EPS, "summaryMinH": SUMMARY_MIN,
            "tapFloor": list(TOUCH_FLOOR), "overflowMaxDelta": 1,
            "stageViewportTolerance": 1.5,
        },
        "tiers_all": tiers_all,
        "tiers_done": tiers_done,
        "tiers_passed": sum(1 for t in tiers if t.get("ok")),
        "tiers_finished": sum(1 for t in tiers if t.get("finished")),
        "tiers_failed": len(tiers) - sum(1 for t in tiers if t.get("ok")),
        "checks_total": len(checks),
        "checks_expected": len(todo) * len(CHECK_IDS),
        "checks_passed": len(checks) - len(bad),
        "checks_failed": len(bad),
        "failed": failed,
        "child_exits": seats,
        "tiers": tiers,
    }


def main():
    # 子进程模式由最外层入口分流，这里只处理父进程
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", choices=ENGINES, default="chromium")
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--out", default="", help="总 JSON 路径（默认 evidence/<engine>.json）")
    ap.add_argument("--mirror-dir", default="",
                    help="可选：总 JSON 镜像目录（如 runs/W0-mb109），写出 <engine>.json")
    ap.add_argument("--shots", default="", help="截图目录；默认 evidence/shots/<engine>；传 - 关闭")
    ap.add_argument("--only", default="", help="只跑某一档（排障用）")
    ap.add_argument("--tier-seconds", type=float, default=DEFAULT_TIER_SECONDS)
    args = ap.parse_args()
    args.at = time.strftime("%Y-%m-%d %H:%M:%S")

    out_path = Path(args.out) if args.out else (EVIDENCE_DIR / ("%s.json" % args.engine))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if args.shots == "-":
        shots_dir = None
    else:
        shots_dir = Path(args.shots) if args.shots else (EVIDENCE_DIR / "shots" / args.engine)
    if shots_dir is not None:
        shots_dir.mkdir(parents=True, exist_ok=True)
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

    todo = [t for t in TIERS if not args.only or t["id"] == args.only]
    if not todo:
        print("没有匹配 --only=%s 的档位" % args.only, flush=True)
        return 2
    for t in todo:
        p = _tier_path(out_path, args.engine, t["id"])
        try:
            os.remove(str(p))
        except FileNotFoundError:
            pass

    print("MB109′ P1436 多引擎六档手机矩阵 · engine=%s（%s）· URL %s" % (
        args.engine, ENGINE_LABELS[args.engine], args.url), flush=True)
    print("声明：%s" % ENGINE_NOTES[args.engine], flush=True)
    print("判据：mb107_mobilematrix_probe 的 9 项；六档 × 9 项 = 54 项。", flush=True)

    def write_payload(payload):
        _write_json_atomic(out_path, payload)
        if args.mirror_dir:
            mirror = Path(args.mirror_dir) / out_path.name
            _write_json_atomic(mirror, payload)

    tiers = []
    seats = []
    for tier in todo:
        cmd = [
            sys.executable, "-u", "-X", "utf8", os.path.abspath(__file__),
            "--_tier-child", tier["id"], "--engine", args.engine, "--url", args.url,
            "--out", str(out_path), "--shots", str(shots_dir) if shots_dir is not None else "",
            "--tier-seconds", str(args.tier_seconds),
        ]
        t0 = time.time()
        print("\n==== 档位 %s（%s）· %s 子进程 ====" % (tier["id"], tier["w"], tier["h"]), flush=True)
        proc = subprocess.Popen(cmd)
        err_text = ""
        try:
            rc = proc.wait(timeout=args.tier_seconds + 15)
        except subprocess.TimeoutExpired:
            err_text = "子进程 %.0fs 未退出，已杀整棵子进程树" % (args.tier_seconds + 15)
            print("[mb109] %s %s" % (tier["id"], err_text), flush=True)
            _kill_tree(proc.pid)
            try:
                proc.wait(timeout=10)
            except Exception:
                pass
            rc = 97
        secs = time.time() - t0
        seats.append({"tier": tier["id"], "rc": rc, "seconds": round(secs, 2)})
        data = _read_tier(_tier_path(out_path, args.engine, tier["id"]), args.engine, tier, rc, secs, err_text)
        tiers.append(data)
        print("[mb109] %s 子进程退出码 %s（%.1fs）→ 本档 %s（%d/%d）" % (
            tier["id"], rc, secs, "PASS" if data["ok"] else "FAIL",
            data["checks_passed"], data["checks_total"]), flush=True)
        write_payload(_payload(args, todo, tiers, seats, finished=False))

    payload = _payload(args, todo, tiers, seats, finished=True)
    write_payload(payload)
    print("\n合计（%s）：档位 %d/%d 过 · 检查 %d/%d 过 · 失败 %d 项 · %s" % (
        args.engine, payload["tiers_passed"], len(tiers), payload["checks_passed"],
        payload["checks_total"], payload["checks_failed"], "PASS" if payload["ok"] else "FAIL"), flush=True)
    if payload["failed"]:
        print("失败项：", flush=True)
        for f in payload["failed"]:
            print("  - %s / %s：%s" % (f["tier"], f["check"],
                                       json.dumps(f["detail"], ensure_ascii=False)[:500]), flush=True)
    print("JSON：%s" % out_path, flush=True)
    if args.mirror_dir:
        print("JSON 镜像：%s" % (Path(args.mirror_dir) / out_path.name), flush=True)
    if shots_dir is not None:
        print("截图：%s" % shots_dir, flush=True)
    print("未验证（not_run）：%s" % "；".join(NOT_RUN), flush=True)
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    if "--_tier-child" in sys.argv:
        sys.exit(_tier_child(sys.argv[1:]))
    # 外层看门狗：每档超时 + 15s，再加余量；环境变量 PROBE_WATCHDOG_SECONDS 仍可覆盖
    _pre = argparse.ArgumentParser(add_help=False)
    _pre.add_argument("--tier-seconds", type=float, default=DEFAULT_TIER_SECONDS)
    _pre.add_argument("--only", default="")
    _known, _ = _pre.parse_known_args()
    _count = 1 if _known.only else len(TIERS)
    probe_watchdog.arm("mb109_matrix_engines", _count * (_known.tier_seconds + 20) + 90)
    sys.exit(main())
