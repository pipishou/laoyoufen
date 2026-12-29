# -*- coding: utf-8 -*-
"""iPhone 流程体检（Playwright **WebKit**）· 批 MB28′ 起 · P949 的量尺。

批 MB31′ 扩成**五档机型矩阵**（解 P1036 的「自动量尺那一半」）：

    iphone393  393×844  老档 —— 口径一字不改（六条 key 原样保留，主窗的历史绿照样能对）
    iphone390  390×844  iPhone 14/15
    iphone430  430×932  iPhone 15 Pro Max
    android360 360×800  常见国产安卓小屏（dpr 3）
    android412 412×915  常见国产安卓大屏（dpr 2.625）

**为什么扩**：P949 起这条量尺只量 393 一档，而「393 是绿的」推不出「360 是绿的」——
安卓 360 的逻辑宽比 393 窄 33 px，恰好是最容易把三枚营业按钮挤出去的那一档。

**口径不变**（任务书原话）：每档仍然只量这四件事 + 一条有报错，判据与话术都不改：

1. `dock_no_cover`：营业期三个动作按钮（`.fzbtn`）与 `#phone-dock` 有没有交叠；
2. `dock_present_readout`：这一档挂不挂底栏（读数，不作判据）；
3. `vh_vs_visual`：`100vh` 与 `visualViewport.height` 的差（Safari 地址栏那条老坑）；
4. `reload_restores`：`page.reload()` 后自动存档能不能把局面接回来（`phase === "open"`）；
5. `ledger_expand_sticks`：账本点「展开」后行数变成全部，且滚动后 400 ms 不弹回；
6. `no_pageerror`：全程没有页面异常。

**老档的 key 不加后缀，新档一律 `key@<档位 id>`** —— 这样任何按老 key 取值的脚本
（含主窗的回执核对）都不会因为多出四档而失配；同时每条新读数都能追到是哪一档。

**批 MB104′（P1447）收尾挂起修复**：
  以前 5 档在**同一个进程**里连着起 5 套 WebKit，最后一档跑完在
  `ctx.close()/browser.close()/sync_playwright().stop()` 的收尾里卡死
  （Windows asyncio `_poll` 等不回驱动；看门狗 420s 打栈 exit 97，读数文件全丢）。
  现在改成 **一条命令（一个入口）跑完整轮**，每档一个隔离的子进程：
    · 子进程内部：每一条读数**逐条原子落盘**（`device-<id>.json`），收尾（page → context →
      browser → playwright.stop）加短计时器守卫；收尾卡住就清掉 WebKit 子进程树、按读数决定退出码；
      整档还有硬截止（`--tier-seconds`，默认 150s）——到点打栈、清子进程树、exit 97。
    · 父进程：`subprocess.Popen` 逐档起子进程并 `wait(timeout=tier+15)`，超时就杀**整棵**子进程树；
      每档结束合并成 `readings.json`（缺的 key 如实记红，不缩水）；后台线程持续写
      `readings.partial.json`，即使父进程被外层看门狗 97 杀掉，已出的读数也还在盘上。
    · 判据、档位数、key 名、话术一字未改：5 档 × 6 条 = 30 项。
  退出码：0 全绿 / 1 有红 / 97 外层看门狗超时自杀（每档子进程超时也记 97）。

**证据目录**：MB104′ 起 WebKit 默认落 `runs/W0-mb104/<tag>/`（`--out-dir` 可覆盖），
**不再写** `game/data/evidence/mb31-2026-12-13/`（旧证据只读，不许被探针改写）。

**批 MB105′（P1433/P1436）Firefox 覆盖**：
  `--engine webkit|firefox`，默认 webkit（既有五档、六判据、话术与落盘路径不变）。
  firefox 复用同一套逐档子进程 / 看门狗 / 超时清理，证据默认落 `runs/W0-mb105/<tag>/`。
  Playwright Firefox 的 `new_context(is_mobile=True)` 会直接抛
  `options.isMobile is not supported in Firefox`，因此仅 firefox 分支去掉 `is_mobile`，
  `viewport / device_scale_factor / has_touch / user_agent` 原样保留；这是本机模拟适配，
  **不是真机 / 真实 Safari / 真实移动版 Firefox**。

**诚实声明**：真机 iOS/安卓的 `visibilitychange` 挂起、内存回收、双指缩放、输入法顶起
都没法在这里复现；五档只覆盖「排版 / 视口 / 存档 / 滚动持久」四类，别的仍需真机。
本探针是 **Playwright WebKit 本机模拟，不是真机 / 真实 Safari**。

用法：
    python -X utf8 tools/gate/iphone_flow_probe.py --url http://localhost:4268/?mode=classic --tag mb104-webkit
    python -X utf8 tools/gate/iphone_flow_probe.py --url ... --tag mb31 --only iphone393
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

from playwright.sync_api import sync_playwright
# --- 看门狗（P1055）：一支卡死不许静默挂住整批，详见 probe_watchdog.py ---
import probe_watchdog  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ENGINES = ("webkit", "firefox")
ENGINE_LABELS = {"webkit": "WebKit", "firefox": "Firefox"}

# 五档每档 6 条判据的顺序（缺读数时按这个顺序补红，保证「30 项」不缩水）
CHECK_NAMES = (
    "dock_no_cover",
    "dock_present_readout",
    "vh_vs_visual",
    "reload_restores",
    "ledger_expand_sticks",
    "no_pageerror",
)

DEFAULT_TIER_SECONDS = 150.0
TEARDOWN_GUARD_SECONDS = 8.0


def _evid(tag: str) -> str:
    """MB104′（P1447）起：证据落 `runs/W0-mb104/<tag>/`，旧证据目录只读。"""
    d = os.path.join(ROOT, "runs", "W0-mb104", tag)
    os.makedirs(d, exist_ok=True)
    return d


def _evid_for(tag: str, engine: str) -> str:
    """默认路径：webkit 保持 MB104′ 旧址，firefox 落 MB105′ 自己的目录。"""
    if engine == "webkit":
        return _evid(tag)
    d = os.path.join(ROOT, "runs", "W0-mb105", tag)
    os.makedirs(d, exist_ok=True)
    return d


# 老档：一个字都不许动（P949 的基线，历史读数要能对照）
IPHONE = dict(
    viewport={"width": 393, "height": 844},
    device_scale_factor=3,
    is_mobile=True,
    has_touch=True,
    user_agent=(
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 "
        "(KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1"
    ),
)

UA_IPHONE = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1"
)
UA_ANDROID = (
    "Mozilla/5.0 (Linux; Android 14; {model}) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36"
)


def _dev(w, h, dpr, ua):
    return dict(
        viewport={"width": w, "height": h},
        device_scale_factor=dpr,
        is_mobile=True,
        has_touch=True,
        user_agent=ua,
    )


# (档位 id, 人读名字, context 参数)
# 老档排第一：万一新档挂了，先跑的那一档读数仍然可与历史对照。
DEVICES = (
    ("iphone393", "iPhone 393×844（老档）", IPHONE),
    ("iphone390", "iPhone 390×844", _dev(390, 844, 3, UA_IPHONE)),
    ("iphone430", "iPhone 430×932", _dev(430, 932, 3, UA_IPHONE)),
    ("android360", "Android 360×800", _dev(360, 800, 3, UA_ANDROID.format(model="PJD110"))),
    ("android412", "Android 412×915", _dev(412, 915, 2.625, UA_ANDROID.format(model="22081212C"))),
)

READ_DOCK = r"""
() => {
  const q = (s) => document.querySelector(s);
  const rect = (el) => { if (!el) return null; const r = el.getBoundingClientRect();
    return { x: r.x, y: r.y, r: r.right, b: r.bottom, w: r.width, h: r.height }; };
  const dock = q("#phone-dock");
  const btns = [];
  document.querySelectorAll(".fzbtn").forEach((el) => {
    const r = rect(el);
    if (!r || r.w <= 0 || r.h <= 0) return;
    const cx = Math.round(r.x + r.w / 2), cy = Math.round(r.y + r.h / 2);
    const hit = document.elementFromPoint(cx, cy);
    btns.push({ text: (el.textContent || "").trim().slice(0, 12), r,
                self: !!(hit && (hit === el || el.contains(hit))),
                who: hit ? (hit.tagName + "." + String(hit.className || "").split(" ")[0]) : null });
  });
  return { dock: rect(dock), dockOpen: !!(dock && dock.getBoundingClientRect().height > 0), btns,
           vh: window.innerHeight, vv: window.visualViewport ? window.visualViewport.height : null,
           docH: document.documentElement.clientHeight, phase: (window.__laoyou && window.__laoyou.state)
             ? window.__laoyou.state.phase : null };
}
"""

READ_LEDGER = r"""
() => {
  const el = document.querySelector('[data-evlog-scroll]') || document.querySelector('.modalbody') || document.querySelector('.modal');
  const rows = document.querySelectorAll('[data-evlog-row]').length;
  const more = document.querySelector('[data-act="ledgermore"]');
  const dropped = document.querySelector('[data-evlog-dropped]');
  return { rows, more: !!more,
           moreText: more ? (more.textContent || "").trim().slice(0, 40) : null,
           droppedText: dropped ? (dropped.textContent || "").trim().slice(0, 40) : null,
           scrollTop: el ? el.scrollTop : null,
           maxScroll: el ? Math.max(0, el.scrollHeight - el.clientHeight) : null,
           scrollable: el ? el.scrollHeight > el.clientHeight + 1 : null,
           stickMarker: el ? el.getAttribute("data-probe-scroll-stick") === "1" : false };
}
"""

SEED_LOG = r"""
() => {
  const s = window.__laoyou && window.__laoyou.state;
  if (!s || !s.events) return 0;
  s.events.log = s.events.log || [];
  for (let i = 0; i < 7; i++) {
    s.events.log.unshift({ day: (s.month || 0) * 30 + (s.day || 1) + i,
                           title: "街上听来的", result: "iPhone 量尺第 " + (i + 1) + " 条" });
  }
  s.events.logDropped = 3;
  return s.events.log.length;
}
"""


def overlap(a, b):
    if not a or not b:
        return 0.0
    w = min(a["r"], b["r"]) - max(a["x"], b["x"])
    h = min(a["b"], b["b"]) - max(a["y"], b["y"])
    return max(0.0, w) * max(0.0, h)


def enter(pg, url):
    pg.goto(url, wait_until="load")
    pg.wait_for_timeout(1000)
    pg.evaluate("() => document.querySelector('[data-site=\"alley\"]').click()")
    pg.wait_for_timeout(320)
    pg.evaluate("() => { const c = document.querySelector('[data-chips] .chip'); if (c) c.click(); }")
    pg.wait_for_timeout(320)
    pg.evaluate("() => document.querySelector('[data-open]').click()")
    pg.wait_for_timeout(900)
    # 开店后还要点一次「开张」（data-openpill），否则停在 prep：底栏与营业按钮都还没挂上
    pg.evaluate("() => { const b = document.querySelector('[data-openpill]'); if (b) b.click(); }")
    for _ in range(20):
        pg.wait_for_timeout(250)
        phase = pg.evaluate(
            "() => (window.__laoyou && window.__laoyou.state) ? window.__laoyou.state.phase : null")
        if phase == "open":
            break
    pg.evaluate("() => { const s = document.querySelector('[data-guide-skip]'); if (s) s.click(); }")
    pg.wait_for_timeout(500)


def click(pg, sel):
    return pg.evaluate("(s) => { const el = document.querySelector(s); if (!el) return false; el.click(); return true; }", sel)


def run_device(pg, url, dev_id, dev_name, out_dir, ok):
    """在一张已建好的 page 上跑一档的六条判据（判据/话术/阈值与 MB31′ 逐字一致）。"""
    suffix = "" if dev_id == "iphone393" else "@" + dev_id

    def k(name):
        return name + suffix

    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))

    enter(pg, url)
    pg.wait_for_timeout(600)
    shot = os.path.join(out_dir, "%s-portrait.png" % dev_id)
    pg.screenshot(path=shot)

    d = pg.evaluate(READ_DOCK)
    opened_overlay = False
    if not d["btns"]:
        # MB78′（2026-12-20）起：手机竖屏把 候餐/热卖/动作按钮 收进「一行摘要 → 叠层」，
        # 三枚 .fzbtn 默认不挂（旧探针直接找会读到 0 枚）。先点开摘要入口 [data-right-more]，
        # 再量「三枚都在、都点得到自己、不被底栏压」——判据原样保留，只换打开方式。
        more = pg.query_selector("[data-right-more]")
        if more is not None and more.is_visible():
            more.click()
            pg.wait_for_timeout(450)
            opened_overlay = True
            d = pg.evaluate(READ_DOCK)
    cover = 0.0
    for b in d["btns"]:
        cover += overlap(b["r"], d["dock"])
    btn_ok = all(b["self"] for b in d["btns"]) if d["btns"] else False
    # 窄屏这一档底栏会不会挂是另一回事，所以判据保持原口径：
    # 「三枚营业按钮都在、都点得到自己、并且与底栏不交叠」。
    ok(k("dock_no_cover"),
       bool(d["btns"]) and cover <= 1.0 and btn_ok,
       "%s · 底栏 %s · 三枚按钮 %d 枚 · 交叠 %.1f px² · 命中自身 %s"
       % (dev_name, "未挂（本档不启用）" if d["dock"] is None else "高 %s" % round(d["dock"].get("h", 0)),
          len(d["btns"]), cover, btn_ok))
    ok(k("dock_present_readout"), True,
       "%s · #phone-dock %s（P962 之后底栏只在 strip 档出现，竖屏大屏走页签栏）"
       % (dev_name, "不存在" if d["dock"] is None else "存在，高 %s" % round(d["dock"].get("h", 0))))
    if opened_overlay:
        # 量完把叠层收回去（Esc 是产品自己的出口），后面的档位流程仍走常显界面。
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(320)

    vh, vv = d["vh"], d["vv"]
    diff = abs((vh or 0) - (vv or vh or 0))
    ok(k("vh_vs_visual"), diff <= 1.0,
       "%s · innerHeight %s · visualViewport %s · 差 %.1f px（>1 就会被地址栏切）"
       % (dev_name, vh, vv, diff))

    before = pg.evaluate("() => window.__laoyou && window.__laoyou.state ? window.__laoyou.state.phase : null")
    pg.reload(wait_until="load")
    pg.wait_for_timeout(1600)
    after = pg.evaluate("() => window.__laoyou && window.__laoyou.state ? window.__laoyou.state.phase : null")
    ok(k("reload_restores"), after == before and after is not None,
       "%s · 重载前 %s → 重载后 %s（自动存档要把它接回来）" % (dev_name, before, after))

    click(pg, '[data-tab="ledger"]')
    pg.wait_for_timeout(600)
    seeded = pg.evaluate(SEED_LOG)
    # 状态变了要逼面板重画：切走页签再切回（面板按页签缓存 HTML）
    click(pg, '[data-tab="shop"]')
    pg.wait_for_timeout(300)
    click(pg, '[data-tab="ledger"]')
    pg.wait_for_timeout(650)
    l1 = pg.evaluate(READ_LEDGER)
    if l1["more"]:
        click(pg, '[data-act="ledgermore"]')
        pg.wait_for_timeout(650)
    l2 = pg.evaluate(READ_LEDGER)
    # 滚到「能滚到底就滚到底、否则滚 240」，再等 500 ms 看会不会被重画顶回顶部
    target = min(240, l2["maxScroll"] or 0)
    pg.evaluate(
        "(t) => { const el = document.querySelector('[data-evlog-scroll]')"
        " || document.querySelector('.modalbody'); if (el) {"
        " el.setAttribute('data-probe-scroll-stick', '1'); el.scrollTop = t; } }", target)
    pg.wait_for_timeout(500)
    l3 = pg.evaluate(READ_LEDGER)
    got = l3["scrollTop"] if l3["scrollTop"] is not None else 0
    stuck = abs(got - target) <= 2
    ok(k("ledger_expand_sticks"),
       seeded > 0 and l2["rows"] > l1["rows"] and stuck,
       "%s · 注入日志 %s 条 · 行数 %s → %s · 展开键「%s」· 段尾「%s」· 滚到 %s（可滚 %s）→ scrollTop %s（不弹回=%s，滚动节点仍是同一个=%s）"
       % (dev_name, seeded, l1["rows"], l2["rows"], l2["moreText"], l2["droppedText"],
          target, l2["maxScroll"], got, stuck, l3["stickMarker"]))

    ok(k("no_pageerror"), not errors,
       "%s · pageerror %d 条%s" % (dev_name, len(errors), "：" + errors[0][:80] if errors else ""))


# ────────────────────────── 子进程树清理（P1447） ──────────────────────────

def _kill_descendants(pid):
    """杀掉 pid 的**子进程**（node 驱动 + WebKit 浏览器），不杀 pid 自己。

    只杀孩子是刻意的：收尾守卫在正常路径上也要跑一次「扫尾」，若把本进程也 taskkill /T /F
    掉，子进程的退出码就不再受控（taskkill 杀出来的不是我们要的 0/1/97）。
    psutil 本机必装（5.9.0 已核实）；没有 psutil 时安静跳过（收尾守卫仍会 os._exit）。
    """
    try:
        import psutil  # type: ignore
        parent = psutil.Process(pid)
        procs = parent.children(recursive=True)
        for p in procs:
            try:
                p.terminate()
            except Exception:
                pass
        try:
            psutil.wait_procs(procs, timeout=3)
        except Exception:
            pass
        for p in procs:
            try:
                if p.is_running():
                    p.kill()
            except Exception:
                pass
    except Exception:
        pass


def _kill_tree(pid):
    """父进程侧：杀掉子进程整棵树（含它的 node 驱动与 WebKit 子进程），再确保子进程本身退出。"""
    try:
        import psutil  # type: ignore
        parent = psutil.Process(pid)
        procs = parent.children(recursive=True)
        for p in procs:
            try:
                p.terminate()
            except Exception:
                pass
        try:
            parent.terminate()
        except Exception:
            pass
        _, alive = psutil.wait_procs(procs + [parent], timeout=5)
        for p in alive:
            try:
                p.kill()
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


# ────────────────────────── 原子落盘 ──────────────────────────

def _write_json_atomic(path, data):
    tmp = path + ".tmp"
    for attempt in range(6):
        try:
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False, indent=2)
            os.replace(tmp, path)
            return True
        except (PermissionError, OSError):
            time.sleep(0.15)
    return False


def _key(dev_id, name):
    return name if dev_id == "iphone393" else name + "@" + dev_id


def _rows_with_missing(out_dir, dev_id, dev_name, why):
    """读某档的 device-<id>.json，缺的 key 补红（不改已出的读数）。"""
    path = os.path.join(out_dir, "device-%s.json" % dev_id)
    rows = []
    try:
        with open(path, "r", encoding="utf-8") as fh:
            rows = json.load(fh).get("rows", [])
    except Exception:
        rows = []
    have = {r.get("key") for r in rows}
    for name in CHECK_NAMES:
        key = _key(dev_id, name)
        if key not in have:
            rows.append({"key": key, "ok": False,
                         "detail": "%s · 未产出读数（%s）" % (dev_name, why), "tier": dev_id})
    return rows


# ────────────────────────── 子进程：跑一档 ──────────────────────────

def _add_engine_arg(ap):
    ap.add_argument(
        "--engine", choices=ENGINES, default="webkit",
        help="浏览器引擎（默认 webkit，保持 MB104′ 既有行为；firefox 为 Playwright Firefox 本机模拟）",
    )


def _build_child_parser():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--dev", required=True)
    ap.add_argument("--tier-seconds", type=float, default=DEFAULT_TIER_SECONDS)
    _add_engine_arg(ap)
    return ap


def _context_args(engine, ctx_args):
    """Firefox 拒绝 is_mobile=True；只去掉这一项，其余档位参数交给 Playwright。"""
    out = dict(ctx_args)
    if engine == "firefox":
        out.pop("is_mobile", None)
    return out


def _launch_browser(pw, engine):
    if engine == "firefox":
        return pw.firefox.launch(headless=True)
    return pw.webkit.launch(headless=True)


def _tier_child(argv):
    args = _build_child_parser().parse_args(argv)
    dev = next((d for d in DEVICES if d[0] == args.dev), None)
    if dev is None:
        print("[iphone_flow] 未知档位 %s" % args.dev, flush=True)
        return 2
    dev_id, dev_name, ctx_args = dev
    out_dir = args.out_dir
    os.makedirs(out_dir, exist_ok=True)
    rows_path = os.path.join(out_dir, "device-%s.json" % dev_id)
    try:
        os.remove(rows_path)
    except FileNotFoundError:
        pass

    rows = []
    state = {"final": False}

    def flush():
        _write_json_atomic(rows_path, {"device": dev_id, "name": dev_name,
                                       "final": state["final"], "rows": rows})

    def ok(key, cond, detail):
        rows.append({"key": key, "ok": bool(cond), "detail": detail,
                     "tier": key.split("@")[-1] if "@" in key else "iphone393"})
        print(("  OK  " if cond else "  RED ") + key + " · " + detail, flush=True)
        flush()

    def fill_missing(why):
        have = {r["key"] for r in rows}
        for name in CHECK_NAMES:
            key = _key(dev_id, name)
            if key not in have:
                rows.append({"key": key, "ok": False,
                             "detail": "%s · 未跑到（%s）" % (dev_name, why), "tier": dev_id})
        flush()

    def deadline_fire():
        sys.stderr.write("\n[iphone_flow] %s（%s）%s 子进程 %.0fs 未跑完 → 打栈、清理子进程树、exit 97\n"
                         % (dev_name, dev_id, ENGINE_LABELS[args.engine], args.tier_seconds))
        sys.stderr.flush()
        try:
            faulthandler.dump_traceback(file=sys.stderr)
        except Exception:
            pass
        _kill_descendants(os.getpid())
        os._exit(97)

    deadline = threading.Timer(args.tier_seconds, deadline_fire)
    deadline.daemon = True
    deadline.start()

    pw = None
    browser = ctx = pg = None
    print("\n── %s（%s）· %s" % (dev_name, dev_id, args.engine), flush=True)
    try:
        pw = sync_playwright().start()
        browser = _launch_browser(pw, args.engine)
        ctx = browser.new_context(**_context_args(args.engine, ctx_args))
        pg = ctx.new_page()
        run_device(pg, args.url, dev_id, dev_name, out_dir, ok)
        fill_missing("判据未全部执行")
    except Exception as exc:  # noqa: BLE001
        traceback.print_exc()
        fill_missing("运行异常 %s: %s" % (type(exc).__name__, str(exc)[:140]))

    # 读数已逐条落盘 + 这里补齐缺项：先标记 final，收尾无论是否卡住都不丢读数
    state["final"] = True
    flush()
    all_ok = all(r["ok"] for r in rows) and len(rows) >= len(CHECK_NAMES)
    rc = 0 if all_ok else 1

    def teardown_fire():
        sys.stderr.write("[iphone_flow] %s 收尾（page/context/browser/stop）超过 %.0fs → "
                         "清 %s 子进程树，按已落盘读数 exit %d\n"
                         % (dev_id, TEARDOWN_GUARD_SECONDS, ENGINE_LABELS[args.engine], rc))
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
                print("[iphone_flow] %s close %s 报错（忽略）：%r" % (dev_id, name, exc), flush=True)
        if pw is not None:
            try:
                pw.stop()
            except Exception as exc:  # noqa: BLE001
                print("[iphone_flow] %s stop 报错（忽略）：%r" % (dev_id, exc), flush=True)
    finally:
        if guard is not None:
            guard.cancel()
        deadline.cancel()
    # 正常收尾也再扫一遍：确保没有残留的浏览器/驱动子进程
    _kill_descendants(os.getpid())
    print("[iphone_flow] %s 收尾完成，exit %d" % (dev_id, rc), flush=True)
    return rc


# ────────────────────────── 父进程：一条命令跑整轮 ──────────────────────────

def _build_parent_parser():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4246/")
    ap.add_argument("--tag", default="p1036")
    ap.add_argument("--only", default="", help="只跑某一档（如 iphone393），排障用")
    ap.add_argument("--out-dir", default="", help="读数/截图落盘目录（webkit 默认 runs/W0-mb104/<tag>/；firefox 默认 runs/W0-mb105/<tag>/）")
    ap.add_argument("--tier-seconds", type=float,
                    default=float(os.environ.get("MB104_TIER_SECONDS") or DEFAULT_TIER_SECONDS),
                    help="单档硬截止秒数（默认 150；超时杀子进程树并记红）")
    ap.add_argument("--_tier-child", default="", help=argparse.SUPPRESS)
    ap.add_argument("--dev", default="", help=argparse.SUPPRESS)
    _add_engine_arg(ap)
    return ap


def main() -> int:
    args = _build_parent_parser().parse_args()

    if args._tier_child:
        # 子进程模式：只跑一档，其余参数由父进程传入
        return _tier_child([
            "--url", args.url, "--tag", args.tag, "--out-dir", args.out_dir,
            "--dev", args.dev or args._tier_child, "--tier-seconds", str(args.tier_seconds),
            "--engine", args.engine,
        ])

    out_dir = args.out_dir or _evid_for(args.tag, args.engine)
    os.makedirs(out_dir, exist_ok=True)
    readings_path = os.path.join(out_dir, "readings.json")
    partial_path = os.path.join(out_dir, "readings.partial.json")

    todo = [d for d in DEVICES if not args.only or d[0] == args.only]
    if not todo:
        print("没有匹配 --only=%s 的档位" % args.only, flush=True)
        return 2
    dev_names = {d[0]: d[1] for d in DEVICES}
    for dev_id, _name, _ctx in todo:
        try:
            os.remove(os.path.join(out_dir, "device-%s.json" % dev_id))
        except FileNotFoundError:
            pass

    def payload(rows, finished, extra=None):
        bad = [r for r in rows if not r["ok"]]
        tiers = sorted({r["tier"] for r in rows})
        data = {
            "url": args.url, "tag": args.tag, "at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "engine": args.engine,
            "engine_label": ENGINE_LABELS[args.engine],
            "device": (
                "Playwright Firefox（本机模拟，不是真机/真实 Safari/WebKit；真机/云真机/微信内置/输入法/锁屏 not_run）"
                if args.engine == "firefox" else
                "Playwright WebKit（本机模拟，不是真机/真实 Safari；真机/云真机/微信内置/输入法/锁屏 not_run）"
            ),
            "devices": [{"id": d[0], "name": d[1], "viewport": d[2]["viewport"],
                         "dpr": d[2]["device_scale_factor"]} for d in todo],
            "tiers_done": tiers, "tiers_all": [d[0] for d in DEVICES],
            "rows": rows, "total": len(rows), "passed": len(rows) - len(bad), "failed": len(bad),
            "finished": finished,
        }
        if extra:
            data.update(extra)
        return data

    # 后台看护线程：子进程每落一条我们就合并一次，外层看门狗 97 杀掉也不丢读数
    stop_watch = threading.Event()

    def merge_partial():
        rows = []
        for dev_id, nm, _ctx in todo:
            rows.extend(_rows_with_missing(out_dir, dev_id, nm, "进行中"))
        return rows

    def watcher():
        while not stop_watch.wait(0.7):
            rows = merge_partial()
            _write_json_atomic(partial_path, payload(rows, finished=False, extra={"partial": True}))

    wth = threading.Thread(target=watcher, daemon=True)
    wth.start()

    seats = []  # (dev_id, rc, seconds)
    for dev_id, dev_name, _ctx in todo:
        cmd = [sys.executable, "-u", "-X", "utf8", os.path.abspath(__file__),
               "--_tier-child", dev_id, "--url", args.url, "--tag", args.tag,
               "--out-dir", out_dir, "--tier-seconds", str(args.tier_seconds),
               "--engine", args.engine]
        t0 = time.time()
        print("\n==== 档位 %s（%s）· 子进程 ====" % (dev_id, dev_name), flush=True)
        proc = subprocess.Popen(cmd)
        try:
            rc = proc.wait(timeout=args.tier_seconds + 15)
        except subprocess.TimeoutExpired:
            print("[iphone_flow] %s 子进程 %.0fs 未退出 → 杀整棵子进程树"
                  % (dev_id, args.tier_seconds + 15), flush=True)
            _kill_tree(proc.pid)
            try:
                proc.wait(timeout=10)
            except Exception:
                pass
            rc = 97
        seats.append((dev_id, rc, time.time() - t0))
        print("[iphone_flow] %s 子进程退出码 %s（%.1fs）" % (dev_id, rc, round(time.time() - t0, 1)), flush=True)
        rows = merge_partial()
        _write_json_atomic(readings_path, payload(rows, finished=False))
        _write_json_atomic(partial_path, payload(rows, finished=False))

    stop_watch.set()
    wth.join(timeout=2)

    # 全部结束：缺读数按实际退出码补红，合并成最终 readings.json
    final_rows = []
    for dev_id, nm, _ctx in todo:
        rc_of = next((rc for d, rc, _s in seats if d == dev_id), None)
        why = "子进程超时/异常退出码 %s" % rc_of if rc_of not in (0,) else "判据未全部执行"
        rows = _rows_with_missing(out_dir, dev_id, nm, why)
        # 已有读数按 CHECK_NAMES 顺序排列（保持 6 条/档 的固定顺序，便于与历史对照）
        order = {_key(dev_id, n): i for i, n in enumerate(CHECK_NAMES)}
        rows.sort(key=lambda r: order.get(r["key"], 99))
        final_rows.extend(rows)

    _write_json_atomic(readings_path, payload(final_rows, finished=True, extra={"child_exits": seats}))
    _write_json_atomic(partial_path, payload(final_rows, finished=True, extra={"child_exits": seats}))

    bad = [r for r in final_rows if not r["ok"]]
    tiers = sorted({r["tier"] for r in final_rows})
    print("\n%d 项 · %d 过 · %d 红" % (len(final_rows), len(final_rows) - len(bad), len(bad)), flush=True)
    if bad:
        print("红：" + ", ".join(r["key"] for r in bad), flush=True)
    print("证据：%s" % out_dir, flush=True)
    # 末行固定报「档位 N/5」：主窗只看这一行也能判断是不是五档都真跑了（--only 时 N 会小于 5，是真话）
    print("档位 %d/%d" % (len(tiers), len(DEVICES)), flush=True)
    child_bad = any(rc != 0 for _d, rc, _s in seats)
    return 0 if (not bad and not child_bad) else 1


if __name__ == "__main__":
    if "--_tier-child" in sys.argv:
        sys.exit(main())
    probe_watchdog.arm("iphone_flow")
    sys.exit(main())
