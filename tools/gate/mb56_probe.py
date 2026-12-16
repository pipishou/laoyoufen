# -*- coding: utf-8 -*-
"""批 MB56′（P1170 低帧率下游戏时钟匀速）· 副窗1 / fork51 的探针。

判据（任务书 fork53-mb56.md）：
  a_60fps_16x        不节流、60fps 左右、×16：游戏时钟 ≥ 15 分/秒（墙钟 16）
  b_lowfps_16x       把 rAF 压到 ~20fps（约 50ms 一帧）、×16：≥ 12 分/秒
                     （旧实现「先乘后封 250ms」在同帧率下只有 ~4 分/秒）
  c_source_clock     源码：MAX_FRAME_MS = 1000、push(deltaMs, speed = 1)、
                     「先 Math.min 再乘 speed」、world.ts 传 (delta, getSpeed())
                     且 syncActors 的 dt 仍是 Math.min(delta, 250)
  d_sim_scope_only   git diff main -- game/src/sim 只有 clock.ts（不改经济）
  z_tree_assert      建树断言（probe_tree：env > cwd git > SKIP）
  h_no_pageerror     pageerror 0 条
  --mutate clock     消融自证（只在 dev 跑）：把 clock.ts 的累加改回旧的
                     `Math.min(deltaMs * speed, 250)` ⇒ b 必红，红样落证据。

为什么低帧率要「先等 9 秒」再开门：
  Phaser TimeStep 有 `_coolDown = panicMax = 120` 帧：前 120 帧会把 delta 夹到
  target（16.67ms），20fps 下 120 帧 = 6 秒。不先等，量到的是被 Phaser 夹平的
  假墙钟（实测 4.5s 内只走 9 分钟/3s ≈ 3 分/秒）。9 秒稳过 120 帧；
  这段预热在「准备阶段」，门没开，游戏时钟不走，不污染读数。

为什么显示时钟要 ÷4：
  `[data-clock]` 把一天 120 个游戏分钟映射到 06:00–14:00（480 个显示分钟），
  所以「显示分钟差 ÷ 4」才是游戏分钟；读数同时核对 state.flow.minuteOfDay。

用法：
    cd game; npx vite --port 4253 --strictPort                 # dev（消融在 dev）
    npx vite preview --port 4254 --strictPort                  # preview（主判据）
    python -X utf8 tools/gate/mb56_probe.py --url http://localhost:4254/
    python -X utf8 tools/gate/mb56_probe.py --url http://localhost:4253/ --mutate clock

证据落 game/data/evidence/mb56-2026-12-16/。
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
EVID = GAME / "data" / "evidence" / "mb56-2026-12-16"
EVID.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(HERE))

from playwright.sync_api import sync_playwright  # noqa: E402
import dev_guard  # noqa: E402
import probe_watchdog  # noqa: E402
import probe_tree  # noqa: E402

URL = os.environ.get("PW_URL", "http://localhost:4254/")
CLOCK_TS = GAME / "src" / "sim" / "clock.ts"
WORLD_TS = GAME / "src" / "render" / "world.ts"

# rAF 节流：每帧至少隔 THROTTLE_MS 才允许下一次回调（实测 ≈20fps）
THROTTLE_MS = 50
WARM_MS = 9000
THROTTLE_INIT = r"""
(() => {
  const MIN = %d;
  const orig = window.requestAnimationFrame.bind(window);
  window.__mb56raf = { fired: 0, last: -1 };
  window.requestAnimationFrame = function (cb) {
    const now = performance.now();
    const wait = Math.max(0, MIN - (now - window.__mb56raf.last));
    window.__mb56raf.last = now + wait;
    return window.setTimeout(() => {
      window.__mb56raf.fired++;
      orig((ts) => cb(ts));
    }, wait);
  };
})();
"""

ROWS = []
PAGE_ERRORS = []
RUNTIME = {}


def check(name, cond, detail=""):
    ok = bool(cond)
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + (("  · " + detail) if detail else ""), flush=True)
    return ok


def new_page(b, w=1440, h=900, init_js=None, mobile=False):
    kw = dict(viewport={"width": w, "height": h}, accept_downloads=True, service_workers="block")
    if mobile:
        kw.update(is_mobile=True, has_touch=True, device_scale_factor=3)
    ctx = b.new_context(**kw)
    if init_js:
        ctx.add_init_script(init_js)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: PAGE_ERRORS.append("%dx%d %s" % (w, h, e)))
    return ctx, pg


def boot(pg):
    """新档首屏要等第一次点按才拉 Phaser（dev 下一次性事件会丢）⇒ 轮询重发 pointerdown。"""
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
        pg.wait_for_timeout(300)
    pg.wait_for_timeout(700)


def enter_game(pg):
    """新档建店：选巷内小店 → 选店名 → 开张。"""
    pg.wait_for_selector(".sitecard", timeout=30000)
    pg.evaluate("() => document.querySelector('.sitecard[data-site=\"alley\"]')?.click()")
    pg.wait_for_timeout(200)
    pg.evaluate("() => document.querySelector('[data-chips] .chip')?.click()")
    pg.wait_for_timeout(200)
    pg.wait_for_function(
        "() => { const b = document.querySelector('[data-open]'); return !!b && !b.disabled; }",
        timeout=10000,
    )
    pg.evaluate("() => document.querySelector('[data-open]')?.click()")
    pg.wait_for_function("() => !document.querySelector('.setup')", timeout=15000)
    pg.wait_for_timeout(400)


SAMPLE_JS = r"""
() => {
  const el = document.querySelector('[data-clock]');
  const s = window.__laoyou && window.__laoyou.state;
  return {
    clock: el ? (el.textContent || '').trim() : '',
    phase: s ? s.phase : null,
    minute: s && s.flow ? s.flow.minuteOfDay : null,
    speedOn: !!document.querySelector('[data-speed="16"].on'),
    raf: window.__mb56raf ? window.__mb56raf.fired : null,
    modal: !!document.querySelector('.modal:not([hidden])'),
  };
}
"""


def _clock_minutes(text):
    h, m = text.split(":")
    return int(h) * 60 + int(m)


def open_and_measure(pg, speed, secs):
    """点倍速 → 开门 → 等 0.4s 稳 → 在 secs 秒内量 [data-clock] 的推进。"""
    pg.evaluate("(v) => { const b = document.querySelector('[data-speed=\"' + v + '\"]'); if (b) b.click(); }", str(speed))
    pg.wait_for_timeout(250)
    on0 = pg.evaluate(SAMPLE_JS)
    pg.evaluate("() => { const b = document.querySelector('[data-openpill]'); if (b && !b.disabled) b.click(); }")
    pg.wait_for_timeout(400)
    a = pg.evaluate(SAMPLE_JS)
    t0 = time.perf_counter()
    pg.wait_for_timeout(int(secs * 1000))
    b = pg.evaluate(SAMPLE_JS)
    t1 = time.perf_counter()
    dt = t1 - t0
    disp = _clock_minutes(b["clock"]) - _clock_minutes(a["clock"])
    if disp < 0:
        disp += 480  # 06:00–14:00 一天 480 显示分钟；正常采样不回绕，回绕也按加一天算
    gmin = disp / 4.0
    state_dm = (b["minute"] - a["minute"]) if (a["minute"] is not None and b["minute"] is not None) else None
    rate = gmin / dt if dt > 0 else 0.0
    fps = None
    if a["raf"] is not None and b["raf"] is not None:
        fps = (b["raf"] - a["raf"]) / dt if dt > 0 else None
    out = {
        "speed": speed, "speed_on": on0["speedOn"], "phase_a": a["phase"], "phase_b": b["phase"],
        "clock_a": a["clock"], "clock_b": b["clock"], "display_minutes": disp,
        "game_minutes_by_clock": gmin, "state_minute_delta": state_dm,
        "seconds": round(dt, 3), "rate_game_min_per_s": round(rate, 2),
        "raf_fps": round(fps, 1) if fps is not None else None,
        "modal_a": a["modal"], "modal_b": b["modal"],
    }
    return out


def run_unthrottled(b):
    ctx, pg = new_page(b)
    boot(pg)
    tree_ok, tree_why = probe_tree.check_tree(pg)
    check("z_tree_assert", tree_ok, tree_why)
    enter_game(pg)
    r = open_and_measure(pg, 16, 3.0)
    pg.screenshot(path=str(EVID / "clock-16x-fast.png"))
    check(
        "a_60fps_16x",
        r["speed_on"] and r["phase_a"] == "open" and r["rate_game_min_per_s"] >= 15.0 and not r["modal_b"],
        "×16 · 墙钟 %.2fs · 游戏时钟 %s→%s（显示差 %d 分）· %.2f 分/秒（门槛 15）· modal=%s"
        % (r["seconds"], r["clock_a"], r["clock_b"], r["display_minutes"], r["rate_game_min_per_s"], r["modal_b"]),
    )
    RUNTIME["unthrottled"] = r
    ctx.close()


def run_throttled(b):
    ctx, pg = new_page(b, init_js=THROTTLE_INIT % THROTTLE_MS)
    boot(pg)
    enter_game(pg)
    # Phaser 前 120 帧把 delta 夹到 16.67ms：20fps 下 6 秒；9 秒稳过，且此时还是 prep，钟不走
    pg.wait_for_timeout(WARM_MS)
    r = open_and_measure(pg, 16, 2.6)
    pg.screenshot(path=str(EVID / "clock-16x-throttled.png"))
    fps = r.get("raf_fps") or 0
    check(
        "b_lowfps_16x",
        r["speed_on"] and r["phase_a"] == "open"
        and 12.0 <= fps <= 26.0
        and r["rate_game_min_per_s"] >= 12.0 and not r["modal_b"],
        "raf 节流到约 %.1ffps · ×16 · 墙钟 %.2fs · 游戏时钟 %s→%s（显示差 %d 分）· %.2f 分/秒（门槛 12）"
        % (fps, r["seconds"], r["clock_a"], r["clock_b"], r["display_minutes"], r["rate_game_min_per_s"]),
    )
    RUNTIME["throttled"] = r
    ctx.close()


def _strip_comments(src):
    src = src.replace("/*", "\x00").replace("*/", "\x01")
    out = []
    i = 0
    while i < len(src):
        if src[i] == "\x00":
            j = src.find("\x01", i + 1)
            i = len(src) if j < 0 else j + 1
        else:
            out.append(src[i])
            i += 1
    return "".join(out)


def run_source_checks():
    clock = _strip_comments(CLOCK_TS.read_text(encoding="utf-8")).replace("\r\n", "\n")
    world = _strip_comments(WORLD_TS.read_text(encoding="utf-8")).replace("\r\n", "\n")
    cap_ok = "export const MAX_FRAME_MS = 1000;" in clock
    sig_ok = "push(deltaMs: number, speed = 1): number" in clock
    mult_ok = (
        "Math.min(deltaMs, MAX_FRAME_MS)" in clock
        and "wall * speed" in clock
        and "Math.min(deltaMs * speed" not in clock
    )
    call_ok = (
        "this.clock.push(delta, this.getSpeed())" in world
        and "this.clock.push(delta * this.getSpeed())" not in world
        and "const dt = Math.min(delta, 250);" in world
    )
    check(
        "c_source_clock",
        cap_ok and sig_ok and mult_ok and call_ok,
        "MAX_FRAME_MS=1000:%s · push(deltaMs, speed=1):%s · 先封顶再乘:%s · world 传 (delta,getSpeed) 且 dt 仍 250:%s"
        % (cap_ok, sig_ok, mult_ok, call_ok),
    )


def run_sim_scope():
    how = "git diff main -- game/src/sim"
    try:
        d = subprocess.run(
            ["git", "diff", "--name-only", "main", "--", "game/src/sim"],
            cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace",
        ).stdout
        changed = sorted(x.strip() for x in d.splitlines() if x.strip())
        if not changed:
            # 收口合进 main 之后工作树 diff 为空：改判「最后改 clock.ts 的那个提交」
            # 在 game/src/sim 下只动了 clock.ts（主窗收口补，2026-12-17）。
            sha = subprocess.run(
                ["git", "log", "-1", "--format=%h", "--", "game/src/sim/clock.ts"],
                cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace",
            ).stdout.strip()
            if sha:
                dd = subprocess.run(
                    ["git", "show", "--name-only", "--format=", sha, "--", "game/src/sim"],
                    cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace",
                ).stdout
                changed = sorted(x.strip() for x in dd.splitlines() if x.strip())
            how = "main 上无工作树 diff → 看最后改 clock.ts 的提交 %s" % (sha or "?")
    except Exception as exc:  # noqa: BLE001
        changed = ["git 失败：%s" % exc]
    check(
        "d_sim_scope_only",
        changed == ["game/src/sim/clock.ts"],
        "%s ⇒ %s" % (how, changed),
    )


def _mut_plan():
    orig = CLOCK_TS.read_bytes()
    text = orig.decode("utf-8")
    needle1 = "const wall = Math.min(deltaMs, MAX_FRAME_MS);"
    needle2 = "this.acc += wall * speed;"
    if needle1 not in text or needle2 not in text:
        return None
    mut = text.replace(
        needle1,
        "const wall = Math.min(deltaMs * speed, 250); // MB56 mutate: 旧写法（先乘后封 250）",
        1,
    )
    mut = mut.replace(needle2, "this.acc += wall;", 1)
    return orig, mut


def mutate(b):
    plan = _mut_plan()
    if plan is None:
        print("SKIP：clock.ts 里找不到要消融的两行", flush=True)
        return 0
    orig, mut = plan
    try:
        CLOCK_TS.write_bytes(mut.encode("utf-8"))
        time.sleep(0.6)
        ctx, pg = new_page(b, init_js=THROTTLE_INIT % THROTTLE_MS)
        boot(pg)
        enter_game(pg)
        pg.wait_for_timeout(WARM_MS)
        r = open_and_measure(pg, 16, 2.6)
        ctx.close()
        rate = r["rate_game_min_per_s"]
        if rate < 12.0:
            line = (
                "FAIL b_lowfps_16x  · 消融后（先乘后封 250ms）约 %.1ffps ×16 只有 %.2f 分/秒（< 12；红，符合预期）"
                " · 时钟 %s→%s · 墙钟 %.2fs"
                % ((r.get("raf_fps") or 0), rate, r["clock_a"], r["clock_b"], r["seconds"])
            )
            ok_red = True
        else:
            line = (
                "PASS b_lowfps_16x  · 消融后仍有 %.2f 分/秒（≥ 12，红样没红！） · 时钟 %s→%s"
                % (rate, r["clock_a"], r["clock_b"])
            )
            ok_red = False
        print(line, flush=True)
        (EVID / "mutate-red-clock.txt").write_text(line + "\n", encoding="utf-8")
        print(("消融自证：clock 红样成立" if ok_red else "消融自证：clock 没红 —— 判据没有判别力！"), flush=True)
        return 0 if ok_red else 1
    finally:
        CLOCK_TS.write_bytes(orig)


def main():
    global URL
    probe_watchdog.arm("mb56")
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--mutate", choices=["clock"], default=None)
    args = ap.parse_args()
    URL = args.url
    print("URL", URL, "mutate=%s" % args.mutate, flush=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        if args.mutate:
            if not dev_guard.serves_source(URL, "Math.min(deltaMs, MAX_FRAME_MS)", "/src/sim/clock.ts", 30000):
                print("SKIP：服务的是构建产物（preview），消融要在 dev 上跑", flush=True)
                b.close()
                return 0
            rc = mutate(b)
            b.close()
            return rc

        run_unthrottled(b)
        run_throttled(b)
        b.close()

    run_source_checks()
    run_sim_scope()
    check("h_no_pageerror", len(PAGE_ERRORS) == 0, "pageerror %d 条 %s" % (len(PAGE_ERRORS), PAGE_ERRORS[:3]))

    ok_all = all(r["ok"] for r in ROWS)
    payload = {"url": URL, "ok": ok_all, "rows": ROWS, "runtime": RUNTIME, "pageErrors": PAGE_ERRORS}
    (EVID / "mb56-probe.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n%d/%d PASS  %s" % (sum(1 for r in ROWS if r["ok"]), len(ROWS), "" if ok_all else "—— 有红"), flush=True)
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
