# -*- coding: utf-8 -*-
"""批 MB60′（fork53）· 极低帧率与切后台：P1223 / P1224 / P1227 的真界面探针。

判据（真 Chromium + rAF 节流，读 window.__laoyou.state 的绝对游戏分钟，显示时钟只作旁证）：
  a_500ms_16x          2fps（500ms/帧）节流 + ×16 → ≥12 游戏分/秒（旧 1fps 顶只能 8）
  b_2000ms_16x         0.5fps（2000ms/帧）节流 + ×16 → ≥12 游戏分/秒（旧 1000ms 顶只剩 8）
  c_10fps_cold_1x      10fps（100ms/帧）、不预热、开局前 10 秒 ×1 → 8..12 游戏分（期望 10±2）
  d_10fps_cold_16x     同上 ×16 → ≥120 游戏分（期望 ~160；旧 Phaser panic 冷却会明显偏低）；≤200
  e_hidden_pause_1x    隐藏 3 秒（×1）：期间 state 游戏分钟 +0；回来第一帧 ≤2；之后 1 秒 ≤2+容差
  f_hidden_16x_nocatch ×16：隐藏 3 秒 +0；回来首帧 ≤2；回来 1 秒内推进 ≤ 1 秒×16+容差（不是 3 秒×16 的补量）
  g_source_clock       源码契约：MAX_VISIBLE_FRAME_MS=4000、hidden 门、performance.now 墙钟、dt 仍 250
  z_tree_assert        建树断言（probe_tree）
  h_no_pageerror       pageerror 0 条
  --mutate lowfps      把 clock.ts 改回旧顶（Math.min(deltaMs, MAX_FRAME_MS)）⇒ a/b 必红
  --mutate hidden      把 world.ts 的 hidden 门摘掉 ⇒ e 隐藏期间必涨（必红）

跑法：
  cd game; npx vite --port 4253 --strictPort --host 127.0.0.1
  python -X utf8 tools/gate/mb60_probe.py --url http://127.0.0.1:4253/
  python -X utf8 tools/gate/mb60_probe.py --url http://127.0.0.1:4253/ --mutate lowfps
  python -X utf8 tools/gate/mb60_probe.py --url http://127.0.0.1:4253/ --mutate hidden
证据落 game/data/evidence/mb60-2026-12-17/。
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
EVID = GAME / "data" / "evidence" / "mb60-2026-12-17"
EVID.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(HERE))

from playwright.sync_api import sync_playwright  # noqa: E402
import dev_guard  # noqa: E402
import probe_watchdog  # noqa: E402
import probe_tree  # noqa: E402

URL = os.environ.get("PW_URL", "http://localhost:4253/")
CLOCK_TS = GAME / "src" / "sim" / "clock.ts"
WORLD_TS = GAME / "src" / "render" / "world.ts"

THROTTLE_INIT = r"""
((minMs) => {
  const MIN = minMs;
  const orig = window.requestAnimationFrame.bind(window);
  const origCancel = window.cancelAnimationFrame.bind(window);
  window.__mb60raf = { fired: 0, last: -1 };
  // 单个内部 rAF 循环 + 队列：每 MIN ms 只放行一帧（同一帧里的多个消费者一起放行）。
  // 之前「共享 last + 每次 rAF 都 setTimeout」的写法在页面有多个 rAF 消费者
  // （Phaser 主循环 + HUD toast 泵 + 顶栏）时会把等待叠成 N×MIN，2000ms 档直接卡死。
  let pending = [];
  let nextId = 1;
  const loop = (ts) => {
    const now = performance.now();
    if (pending.length && now - window.__mb60raf.last >= MIN) {
      window.__mb60raf.last = now;
      const batch = pending;
      pending = [];
      for (const it of batch) { if (!it.cancelled) { window.__mb60raf.fired++; it.cb(ts); } }
    }
    orig(loop);
  };
  orig(loop);
  window.requestAnimationFrame = function (cb) {
    const it = { id: nextId++, cb: cb, cancelled: false };
    pending.push(it);
    return it.id;
  };
  window.cancelAnimationFrame = function (id) {
    const it = pending.find((x) => x.id === id);
    if (it) it.cancelled = true;
    else { try { origCancel(id); } catch (e) {} }
  };
})(${MIN});
"""

ABS_MIN_JS = r"""
() => {
  const s = window.__laoyou && window.__laoyou.state;
  if (!s) return null;
  const absMin = ((s.month * 30 + (s.day - 1)) * 120) + (s.flow ? s.flow.minuteOfDay : 0);
  const el = document.querySelector('[data-clock]');
  return { absMin, day: s.day, month: s.month, phase: s.phase, min: s.flow ? s.flow.minuteOfDay : null,
           clock: el ? (el.textContent || '').trim() : '', raf: window.__mb60raf ? window.__mb60raf.fired : null,
           modal: !!document.querySelector('.modal.dayreport:not([hidden])') };
}
"""

ROWS = []
PAGE_ERRORS = []
RUNTIME = {}


def check(name, cond, detail=""):
    ok = bool(cond)
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + (("  · " + detail) if detail else ""), flush=True)
    return ok


def new_page(b, throttle_ms=None):
    ctx = b.new_context(viewport={"width": 1440, "height": 900}, service_workers="block")
    if throttle_ms:
        ctx.add_init_script(THROTTLE_INIT.replace("${MIN}", str(int(throttle_ms))))
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: PAGE_ERRORS.append(str(e)))
    return ctx, pg


def boot(pg):
    pg.goto(URL, wait_until="load")
    deadline = time.time() + 25
    while time.time() < deadline:
        try:
            pg.evaluate("window.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))")
            c = pg.locator("#game canvas")
            if c.count() and c.first.is_visible():
                break
        except Exception:
            pass
        pg.wait_for_timeout(250)
    pg.wait_for_timeout(600)


def enter_game(pg):
    pg.wait_for_selector(".sitecard", timeout=30000)
    pg.evaluate("() => document.querySelector('.sitecard[data-site=\"alley\"]')?.click()")
    pg.wait_for_timeout(150)
    pg.evaluate("() => document.querySelector('[data-chips] .chip')?.click()")
    pg.wait_for_timeout(150)
    pg.wait_for_function(
        "() => { const b = document.querySelector('[data-open]'); return !!b && !b.disabled; }", timeout=10000)
    pg.evaluate("() => document.querySelector('[data-open]')?.click()")
    pg.wait_for_function("() => !document.querySelector('.setup')", timeout=15000)
    pg.wait_for_timeout(400)


def auto_advance(pg):
    """把挡时钟的弹窗/日结单点掉：事件答话 → 收工单 → 重新开门。"""
    pg.evaluate("""() => {
      const ev = document.querySelector('.evtbtn[data-evt-choice="0"]');
      if (ev && ev.offsetParent !== null) { ev.click(); return 'event'; }
      const nx = document.querySelector('[data-day-next]');
      if (nx && nx.offsetParent !== null) { nx.click(); return 'next'; }
      const pill = document.querySelector('[data-openpill]');
      if (pill && !pill.disabled && pill.offsetParent !== null) { pill.click(); return 'open'; }
      return '';
    }""")


def sample(pg):
    return pg.evaluate(ABS_MIN_JS)


def set_speed(pg, speed):
    pg.evaluate("(v) => { const b = document.querySelector('[data-speed=\"' + v + '\"]'); if (b) b.click(); }", str(speed))


def open_and_measure(pg, speed, secs, auto=True, settle_ms=0):
    """点倍速 → 点开门 → 立刻采样 a → 量 secs 秒（auto 时每 100ms 顺手点名挡路弹窗）。"""
    set_speed(pg, speed)
    pg.wait_for_timeout(200)
    a = sample(pg)
    pg.evaluate("() => { const b = document.querySelector('[data-openpill]'); if (b && !b.disabled) b.click(); }")
    t0 = time.perf_counter()
    if settle_ms:
        pg.wait_for_timeout(settle_ms)
    deadline = t0 + secs
    while time.perf_counter() < deadline:
        if auto:
            auto_advance(pg)
        pg.wait_for_timeout(50)
    pg.wait_for_timeout(max(0, int((deadline - time.perf_counter()) * 1000)) if deadline > time.perf_counter() else 0)
    b2 = sample(pg)
    t1 = time.perf_counter()
    dt = t1 - t0
    dm = (b2["absMin"] - a["absMin"]) if (a and b2) else None
    rate = (dm / dt) if (dm is not None and dt > 0) else 0.0
    out = {"speed": speed, "secs": round(dt, 2), "before": a, "after": b2,
           "game_minutes": dm, "rate": round(rate, 2), "modal_b": b2 and b2.get("modal")}
    return out


def probe_lowfps(b, throttle_ms, speed, secs, label):
    ctx, pg = new_page(b, throttle_ms)
    boot(pg)
    if label == "500ms":
        tree_ok, tree_why = probe_tree.check_tree(pg)
        RUNTIME["tree_assert"] = {"ok": tree_ok, "why": tree_why}
    enter_game(pg)
    r = open_and_measure(pg, speed, secs, auto=True)
    pg.screenshot(path=str(EVID / ("lowfps-%s-%sx.png" % (label, speed))))
    RUNTIME["lowfps_%s_%sx" % (label, speed)] = r
    ctx.close()
    return r


def probe_cold_10fps(b):
    # 不预热：进店 → 直接点开门，量开局前 10 秒。10fps=100ms/帧，Phaser 前 120 帧 panic 冷却正好盖住。
    ctx, pg = new_page(b, 100)
    boot(pg)
    enter_game(pg)
    r1 = open_and_measure(pg, 1, 10.0, auto=False)
    RUNTIME["cold_10fps_1x"] = r1
    pg.screenshot(path=str(EVID / "cold-10fps-1x.png"))
    ctx.close()
    ctx, pg = new_page(b, 100)
    boot(pg)
    enter_game(pg)
    r16 = open_and_measure(pg, 16, 10.0, auto=True)
    RUNTIME["cold_10fps_16x"] = r16
    pg.screenshot(path=str(EVID / "cold-10fps-16x.png"))
    ctx.close()
    return r1, r16


SET_HIDDEN_JS = """() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => true });
  Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => 'hidden' });
  document.dispatchEvent(new Event('visibilitychange')); return document.hidden; }"""
SET_VISIBLE_JS = """() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => false });
  Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => 'visible' });
  document.dispatchEvent(new Event('visibilitychange')); return document.hidden; }"""


def probe_hidden(b, speed):
    # 1fps 节流（1000ms/帧）让「回来第一帧」在一段 600ms 采样里最多只走 1 帧
    ctx, pg = new_page(b, 1000)
    boot(pg)
    enter_game(pg)
    r = open_and_measure(pg, speed, 2.2, auto=True)
    RUNTIME["hidden_%sx_baseline" % speed] = r
    # 隐藏 3 秒
    h0 = sample(pg)
    pg.evaluate(SET_HIDDEN_JS)
    t_hide0 = time.perf_counter()
    pg.wait_for_timeout(3000)
    h1 = sample(pg)
    t_hide1 = time.perf_counter()
    hidden_dm = (h1["absMin"] - h0["absMin"]) if (h0 and h1) else None
    # 回前台：先取立刻值；再等 ~600ms 抓「回来第一帧」；再等 1 秒测推进
    pg.evaluate(SET_VISIBLE_JS)
    v0 = sample(pg)
    pg.wait_for_timeout(600)
    v1 = sample(pg)
    t_v1 = time.perf_counter()
    first_frame_dm = (v1["absMin"] - h1["absMin"]) if (h1 and v1) else None
    pg.wait_for_timeout(1000)
    v2 = sample(pg)
    t_v2 = time.perf_counter()
    after_1s_dm = (v2["absMin"] - v1["absMin"]) if (v1 and v2) else None
    visible_secs = t_v2 - t_v1
    after_rate = (after_1s_dm / visible_secs) if (after_1s_dm is not None and visible_secs > 0) else 0.0
    pg.screenshot(path=str(EVID / ("hidden-%sx.png" % speed)))
    ctx.close()
    return {
        "speed": speed, "hidden_secs": round(t_hide1 - t_hide0, 2), "hidden_dm": hidden_dm,
        "h0": h0, "h1": h1, "v0": v0, "v1": v1, "v2": v2,
        "first_frame_dm": first_frame_dm, "after_1s_dm": after_1s_dm,
        "after_1s_secs": round(visible_secs, 2), "after_rate": round(after_rate, 2),
        "first_frame_window_secs": round(t_v1 - t_hide1, 2),
        "v0_equals_h1": bool(v0 and h1 and v0["absMin"] == h1["absMin"]),
    }


def strip_comments(src):
    out, i = [], 0
    while i < len(src):
        if src.startswith("/*", i):
            j = src.find("*/", i + 2)
            i = len(src) if j < 0 else j + 2
        elif src.startswith("//", i):
            j = src.find("\n", i)
            i = len(src) if j < 0 else j
        else:
            out.append(src[i])
            i += 1
    return "".join(out)


def source_checks():
    clock = strip_comments(CLOCK_TS.read_text(encoding="utf-8")).replace("\r\n", "\n")
    world = strip_comments(WORLD_TS.read_text(encoding="utf-8")).replace("\r\n", "\n")
    a = "export const MAX_VISIBLE_FRAME_MS = 4000;" in clock
    b = "if (this.hidden) return 0;" in clock and "setHidden(hidden: boolean): void" in clock
    c = "deltaMs <= MAX_VISIBLE_FRAME_MS ? deltaMs : Math.min(deltaMs, MAX_FRAME_MS)" in clock
    d = "performance.now()" in world and "document.hidden" in world and 'addEventListener("visibilitychange"' in world
    e = "const dt = Math.min(delta, 250);" in world and "this.clock.push(delta, this.getSpeed())" in world
    check("g_source_clock", all([a, b, c, d, e]),
          "MAX_VISIBLE_FRAME_MS:%s hidden门:%s 分流:%s 墙钟+hidden:%s dt250与push:%s" % (a, b, c, d, e))


def _mutate_plan(kind):
    if kind == "lowfps":
        f, orig = CLOCK_TS, CLOCK_TS.read_bytes()
        text = orig.decode("utf-8")
        needle = "const wall = deltaMs <= MAX_VISIBLE_FRAME_MS ? deltaMs : Math.min(deltaMs, MAX_FRAME_MS);"
        if needle not in text:
            return None
        return f, orig, text.replace(needle, "const wall = Math.min(deltaMs, MAX_FRAME_MS); // MB60 mutate: 旧顶", 1)
    if kind == "hidden":
        f, orig = WORLD_TS, WORLD_TS.read_bytes()
        text = orig.decode("utf-8")
        needle = "const hidden = typeof document !== \"undefined\" && document.hidden;"
        if needle not in text:
            return None
        return f, orig, text.replace(needle, "const hidden = false; // MB60 mutate: 摘掉 hidden 门", 1)
    return None


def run_mutate(b, kind):
    plan = _mutate_plan(kind)
    if plan is None:
        print("SKIP：找不到消融目标行（%s）" % kind, flush=True)
        return 0
    f, orig, mut = plan
    try:
        f.write_bytes(mut.encode("utf-8"))
        time.sleep(0.8)
        if kind == "lowfps":
            r = probe_lowfps(b, 2000, 16, 4.0, "2000ms")
            dm = r["game_minutes"]
            ok_red = (dm is not None) and (r["rate"] < 12.0)
            line = ("%s b_2000ms_16x · 消融后（旧 1fps 顶）约 %.2f 分/秒（<12 红，符合预期） · %d 分 / %.2fs"
                    % ("FAIL" if ok_red else "PASS", r["rate"], dm or -1, r["secs"]))
            (EVID / "mutate-red-lowfps.txt").write_text(line + "\n", encoding="utf-8")
            print(line, flush=True)
            print(("消融自证：lowfps 红样成立" if ok_red else "消融自证：lowfps 没红！"), flush=True)
            return 0 if ok_red else 1
        # hidden
        r = probe_hidden(b, 16)
        ok_red = (r["hidden_dm"] or 0) > 0
        line = ("%s e_hidden_16x · 消融后（摘掉 hidden 门）隐藏 %.2fs 期间涨了 %s 分（应 >0 才算红样） · 首帧 %s · 回后1s %s"
                % ("FAIL" if ok_red else "PASS", r["hidden_secs"], r["hidden_dm"], r["first_frame_dm"], r["after_1s_dm"]))
        (EVID / "mutate-red-hidden.txt").write_text(line + "\n", encoding="utf-8")
        print(line, flush=True)
        print(("消融自证：hidden 红样成立" if ok_red else "消融自证：hidden 没红！"), flush=True)
        return 0 if ok_red else 1
    finally:
        f.write_bytes(orig)


def main():
    global URL
    probe_watchdog.arm("mb60")
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--mutate", choices=["lowfps", "hidden"], default=None)
    args = ap.parse_args()
    URL = args.url
    print("URL", URL, "mutate=%s" % args.mutate, flush=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        if args.mutate:
            if not dev_guard.serves_source(URL, "MAX_VISIBLE_FRAME_MS", "/src/sim/clock.ts", 30000):
                print("SKIP：服务的是构建产物（preview），消融要在 dev 上跑", flush=True)
                b.close()
                return 0
            rc = run_mutate(b, args.mutate)
            b.close()
            return rc

        ctx, pg = new_page(b)
        boot(pg)
        tree_ok, tree_why = probe_tree.check_tree(pg)
        check("z_tree_assert", tree_ok, tree_why)
        ctx.close()

        # P1223：极低帧率 + ×16
        r500 = probe_lowfps(b, 500, 16, 3.0, "500ms")
        check("a_500ms_16x",
              (r500["game_minutes"] is not None) and r500["rate"] >= 12.0,
              "500ms/帧（约2fps）· ×16 · 墙钟 %.2fs · +%s 分 → %.2f 分/秒（门槛 12；旧口径 8）"
              % (r500["secs"], r500["game_minutes"], r500["rate"]))
        r2000 = probe_lowfps(b, 2000, 16, 4.0, "2000ms")
        check("b_2000ms_16x",
              (r2000["game_minutes"] is not None) and r2000["rate"] >= 12.0,
              "2000ms/帧（0.5fps）· ×16 · 墙钟 %.2fs · +%s 分 → %.2f 分/秒（门槛 12；旧 1fps 顶只剩 8）"
              % (r2000["secs"], r2000["game_minutes"], r2000["rate"]))

        # P1224：10fps、不预热、开局前 10 秒
        r1, r16 = probe_cold_10fps(b)
        check("c_10fps_cold_1x",
              (r1["game_minutes"] is not None) and 8 <= r1["game_minutes"] <= 12,
              "10fps · 不预热 · ×1 · 墙钟 %.2fs · +%s 分（期望 10±2）· phase %s→%s"
              % (r1["secs"], r1["game_minutes"], (r1["before"] or {}).get("phase"), (r1["after"] or {}).get("phase")))
        check("d_10fps_cold_16x",
              (r16["game_minutes"] is not None) and 120 <= r16["game_minutes"] <= 200,
              "10fps · 不预热 · ×16 · 墙钟 %.2fs · +%s 分（期望 ~160；旧 panic 冷却明显偏低）· 门槛 ≥120"
              % (r16["secs"], r16["game_minutes"]))

        # P1227：隐藏 3 秒不推进、回来不补（×1 与 ×16 各一遍）
        h1 = probe_hidden(b, 1)
        RUNTIME["hidden_1x"] = h1
        check("e_hidden_pause_1x",
              h1["hidden_dm"] == 0 and (h1["first_frame_dm"] or 0) <= 2 and (h1["after_1s_dm"] or 0) <= 2,
              "×1 · 隐藏 %.2fs 期间 +%s 分（须 0）· 回前台立刻 %s · 首帧窗 %.2fs 内 +%s（须 ≤2）· 随后 1 秒 +%s 分"
              % (h1["hidden_secs"], h1["hidden_dm"], h1["v0_equals_h1"], h1["first_frame_window_secs"],
                 h1["first_frame_dm"], h1["after_1s_dm"]))
        h16 = probe_hidden(b, 16)
        RUNTIME["hidden_16x"] = h16
        # ×16 回来 1 秒的正常速度是 16 分/秒：判「不补」用「≤ 1 秒 × 速度 + 容差 2」，而非 ≤2（那与 16× 本身矛盾）
        cap16 = round(h16["after_1s_secs"] * 16 + 2)
        check("f_hidden_16x_nocatchup",
              h16["hidden_dm"] == 0 and (h16["first_frame_dm"] or 0) <= 2 and (h16["after_1s_dm"] or 0) <= cap16,
              "×16 · 隐藏 %.2fs 期间 +%s 分（须 0；若补 3 秒×16 会是 48）· 首帧窗 +%s（须 ≤2）· 随后 %.2fs 内 +%s ≤ %s（=1秒×16+2）"
              % (h16["hidden_secs"], h16["hidden_dm"], h16["first_frame_dm"], h16["after_1s_secs"],
                 h16["after_1s_dm"], cap16))
        b.close()

    source_checks()
    check("h_no_pageerror", len(PAGE_ERRORS) == 0, "pageerror %d 条 %s" % (len(PAGE_ERRORS), PAGE_ERRORS[:3]))

    ok_all = all(r["ok"] for r in ROWS)
    payload = {"url": URL, "ok": ok_all, "rows": ROWS, "runtime": RUNTIME, "pageErrors": PAGE_ERRORS}
    (EVID / "mb60-probe.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n%d/%d PASS  %s" % (sum(1 for r in ROWS if r["ok"]), len(ROWS), "" if ok_all else "—— 有红"), flush=True)
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
