# -*- coding: utf-8 -*-
"""批 MB13′ 探针（P820 帧差可重复）—— 我管什么 / 不管什么。

**我管**：`framediff_probe.py` 这把尺子「为什么不再偶发红」这件事有没有守住 ——
  · 名字种子钉在开页之前（`SEED_PIN`）、`settle()` 三条纪律齐全且在截图前；
  · 改前那 20 次里确实红过（读落盘证据，不重跑）、改后 20 次与全量 3×24 张全 0；
  · 两条**现场**判别力：长店名把 chips 撑成三行 ⇒ `.sitegrid` 矮 32 px ⇒ 门必判红；
    每帧变高的元素 ⇒ `settle()` 必须报 `stable=False`（静定纪律不是摆设）；
  · 红线：`game/src/**` 一个文件都没动。

**我不管**：像素本身好不好看（`eye_gate`）、跑长了的帧率与堆（`playthrough_gate`）、
构建产物是不是最新（`build_stamp`）。也不重跑 20 次 —— 那是 `.tmp` 驱动干的活，
证据在 `flake/before-runs.json` / `after-runs.json` / `full/full-runs.json`，这里只核读数。

用法：
    python -X utf8 tools/gate/mb13b_probe.py --url http://localhost:4246/
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GAME = ROOT / "game"
GATE = ROOT / "tools" / "gate"
PROBE = GATE / "framediff_probe.py"
EVID = GAME / "data" / "evidence" / "mb13b-2026-12-07"
FLAKE = EVID / "flake"
FULL = EVID / "full"
OUT = EVID / "mb13b_probe"
BASELINE_PNG = GAME / "data" / "evidence" / "framediff" / "framediff_probe" / "baseline" / "setup" / "375x667.png"

sys.path.insert(0, str(GATE))
import framediff_probe as fd  # noqa: E402  —— 复用同一份 settle()/SEED_PIN，避免「探针量的是另一套规矩」


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8").replace("\r\n", "\n")


def strip_hash(src: str) -> str:
    """剥 `#` 注释（保留字符串内容）—— 与 `game/tools/mb13b.test.ts` 同一套口径。"""
    out = []
    i = 0
    quote = None
    while i < len(src):
        ch = src[i]
        if quote is not None:
            if quote in ('"""', "'''"):
                if src.startswith(quote, i):
                    out.append(quote)
                    i += 3
                    quote = None
                else:
                    out.append(ch)
                    i += 1
                continue
            if ch == "\\":
                out.append(src[i : i + 2])
                i += 2
                continue
            out.append(ch)
            i += 1
            if ch == quote:
                quote = None
            continue
        if ch == "#":
            while i < len(src) and src[i] != "\n":
                i += 1
            continue
        tri = src[i : i + 3]
        if tri in ('"""', "'''"):
            out.append(tri)
            i += 3
            quote = tri
            continue
        if ch in ('"', "'"):
            out.append(ch)
            i += 1
            quote = ch
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def png_size(p: Path) -> tuple:
    from PIL import Image

    with Image.open(p) as im:
        return im.size


def png_height(p: Path) -> int:
    return png_size(p)[1]


def run(cmd: list, cwd: Path, timeout: int = 900) -> tuple:
    try:
        p = subprocess.run(
            cmd,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired:
        return -9, "超时"


# ── A 源码 4 条 ────────────────────────────────────────────────────────────
def part_a(rows: dict) -> None:
    src = read(PROBE)
    code = strip_hash(src)

    pin = code.find("ctx.add_init_script(SEED_PIN)")
    page = code.find("page = ctx.new_page()")
    rows["source_seed_pin_before_page"] = (
        pin > -1 and page > -1 and pin < page,
        "add_init_script 在第 %d 字符 · new_page 在第 %d 字符（必须前者更小）" % (pin, page),
    )

    need = {
        "def settle(": code.find("def settle(page") > -1,
        "fonts.ready": "document.fonts.ready" in code,
        "paused": "animation-play-state:paused" in code,
        "transition:none": "transition:none" in code,
        "same>=2": "same >= 2" in code,
        "scrollHeight": "document.documentElement.scrollHeight" in code,
    }
    rows["source_settle_three_parts"] = (
        all(need.values()),
        " · ".join("%s=%s" % (k, v) for k, v in need.items()),
    )

    settle_at = code.find("settle(page, st.selector)")
    shot_at = code.find("target.screenshot(")
    rows["source_settle_before_shot"] = (
        settle_at > -1 and shot_at > -1 and settle_at < shot_at,
        "settle 在第 %d 字符 · screenshot 在第 %d 字符" % (settle_at, shot_at),
    )

    wired = {
        "--no-seed-pin": '"--no-seed-pin"' in code,
        "--no-settle": '"--no-settle"' in code,
        "seed_pin=": "seed_pin=not args.no_seed_pin" in code,
        "use_settle=": "use_settle=not args.no_settle" in code,
        "settle.json": '"settle.json"' in code,
    }
    rows["source_flags_wired"] = (
        all(wired.values()),
        " · ".join("%s=%s" % (k, v) for k, v in wired.items()),
    )


# ── B 行为 1 条 ────────────────────────────────────────────────────────────
def part_b(rows: dict) -> None:
    rc, log = run(
        ["npx.cmd", "vitest", "run", "tools/mb13b.test.ts", "--no-file-parallelism"],
        GAME,
        timeout=300,
    )
    passed = 0
    for line in log.splitlines():
        line = line.strip()
        if line.startswith("Tests") and "passed" in line:
            try:
                passed = int(line.split()[1])
            except Exception:  # noqa: BLE001
                pass
    rows["struct_tests_green"] = (
        rc == 0 and passed >= 6,
        "vitest rc=%d · passed=%d（要求 ≥6）" % (rc, passed),
    )


# ── C 证据 3 条（读 20 次 / 3 次全量的原始读数） ─────────────────────────────
def part_c(rows: dict) -> None:
    def load(p: Path) -> dict:
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            return {"error": str(exc)}

    before = load(FLAKE / "before-runs.json")
    runs = before.get("runs") or []
    red = [r["run"] for r in runs if r.get("failed")]
    sizes = {}
    for r in runs:
        cell = (r.get("cells") or {}).get("setup/375x667.png") or {}
        sizes[cell.get("outside")] = sizes.get(cell.get("outside"), 0) + 1
    rows["flake_before_reproduced"] = (
        len(runs) == 20 and len(red) >= 1,
        "改前 %d 次 · 红 %d 次 %s · outside 分布 %s（-1 = 尺寸变了）" % (len(runs), len(red), red, sizes),
    )

    after = load(FLAKE / "after-runs.json")
    aruns = after.get("runs") or []
    aouts = [(r.get("cells") or {}).get("setup/375x667.png", {}).get("outside") for r in aruns]
    rows["flake_after_green"] = (
        len(aruns) == 20 and all(o == 0 for o in aouts) and not any(r.get("failed") for r in aruns),
        "改后 %d 次 · outside 取值范围 %s · 红 %d 次"
        % (len(aruns), sorted(set(aouts)), sum(1 for r in aruns if r.get("failed"))),
    )

    full = load(FULL / "full-runs.json")
    fruns = full.get("runs") or []
    cells = [c for r in fruns for c in (r.get("cells") or {}).values()]
    nonzero = [k for r in fruns for k in (r.get("nonzero") or [])]
    unstable = [u for r in fruns for u in (r.get("unstable") or [])]
    rows["full_after_green"] = (
        len(fruns) == 3 and len(cells) == 72 and not nonzero and not unstable,
        "全量 %d 次 · 共 %d 张 · 非零 %d · 不稳定格子 %d" % (len(fruns), len(cells), len(nonzero), len(unstable)),
    )


# ── D 判别力 2 条（现场跑） ─────────────────────────────────────────────────
def part_d(rows: dict, url: str) -> None:
    from playwright.sync_api import sync_playwright

    OUT.mkdir(parents=True, exist_ok=True)
    base_h = png_height(BASELINE_PNG)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            args=[
                "--force-device-scale-factor=1",
                "--disable-lcd-text",
                "--disable-font-subpixel-positioning",
                "--font-render-hinting=none",
            ]
        )
        # D1：长店名把 `.namechips` 撑成三行 ⇒ grid 矮 32 px ⇒ 截图比基准矮 ⇒ 门必红
        ctx = browser.new_context(viewport={"width": 375, "height": 667}, device_scale_factor=1)
        ctx.add_init_script(fd.SEED_PIN)
        page = ctx.new_page()
        page.goto(url, wait_until="load", timeout=30000)
        page.wait_for_selector("#game canvas", timeout=15000)
        page.wait_for_timeout(1200)
        fd.wait_fonts(page)
        page.wait_for_timeout(300)
        before = page.evaluate("() => document.querySelector('.sitegrid').getBoundingClientRect().height")
        chips_before = page.evaluate("() => document.querySelector('.namechips').getBoundingClientRect().height")
        page.evaluate(
            """() => {
              const chips = [...document.querySelectorAll('.namechips .chip, .namechips button')];
              const long = '中山路口老友粉旗舰店';
              chips.forEach((c) => { c.textContent = long; });
              return chips.length;
            }"""
        )
        page.wait_for_timeout(300)
        after = page.evaluate("() => document.querySelector('.sitegrid').getBoundingClientRect().height")
        chips_after = page.evaluate("() => document.querySelector('.namechips').getBoundingClientRect().height")
        shot = OUT / "d1-long-name-375x667.png"
        page.query_selector(".sitegrid").screenshot(path=str(shot))
        ctx.close()
        shot_h = png_height(shot)
        rows["d_long_name_shrinks_grid"] = (
            abs(before - 286.13) < 1.0 and after < before - 20 and shot_h != base_h,
            "grid %.2f → %.2f（矮 %.2f）· chips %.0f → %.0f · 截图高 %d vs 基准 %d"
            % (before, after, before - after, chips_before, chips_after, shot_h, base_h),
        )

        # D2：每帧变高的元素 ⇒ settle() 必须报 stable=False（撤掉后 True）
        # 注入的是一个**自己的绝对定位小方块**，不是 `.sitegrid`：后者是 `flex:1 1 auto` 的弹性项，
        # 写死 `style.height` 也会被 flex 算法拉回容器高度（实测 rect 恒定、settle 误判 stable）——
        # 这条坑记进文档，别拿弹性项当「会动的元素」。
        ctx = browser.new_context(viewport={"width": 375, "height": 667}, device_scale_factor=1)
        ctx.add_init_script(fd.SEED_PIN)
        page = ctx.new_page()
        page.goto(url, wait_until="load", timeout=30000)
        page.wait_for_selector("#game canvas", timeout=15000)
        page.wait_for_timeout(1200)
        fd.wait_fonts(page)
        page.evaluate(
            """() => {
              const host = document.querySelector('.setupbox') || document.body;
              const el = document.createElement('div');
              el.id = 'mb13-moving';
              el.style.cssText = 'position:absolute;left:0;top:0;width:10px;height:10px;background:transparent';
              host.appendChild(el);
              let h = 10;
              window.__mb13_timer = setInterval(() => { h += 3; el.style.height = h + 'px'; }, 30);
              return true;
            }"""
        )
        moving = fd.settle(page, "#mb13-moving")
        page.evaluate(
            """() => {
              clearInterval(window.__mb13_timer);
              const el = document.querySelector('#mb13-moving');
              el.style.height = '10px';
              return true;
            }"""
        )
        page.wait_for_timeout(200)
        still = fd.settle(page, "#mb13-moving")
        ctx.close()
        browser.close()
    rows["d_settle_catches_moving"] = (
        moving.get("stable") is False and still.get("stable") is True,
        "动的时候 stable=%s（rounds %s）· 撤掉后 stable=%s（rounds %s）"
        % (moving.get("stable"), moving.get("rounds"), still.get("stable"), still.get("rounds")),
    )


# ── E 红线 1 条 ────────────────────────────────────────────────────────────
def part_e(rows: dict) -> None:
    rc, log = run(["git", "diff", "--name-only", "HEAD"], ROOT)
    changed = [ln.strip() for ln in log.splitlines() if ln.strip()]
    src = [p for p in changed if p.startswith("game/src/")]
    rows["no_product_code_touched"] = (
        rc == 0 and not src,
        "改动文件 %d 个 · game/src/ 下面 %d 个 %s" % (len(changed), len(src), src[:4]),
    )


# ── F 现场 1 条：带修法真跑一次 --only setup ────────────────────────────────
def part_f(rows: dict, url: str) -> None:
    rc, log = run(
        [sys.executable, "-X", "utf8", str(PROBE), "--url", url, "--only", "setup"],
        ROOT,
        timeout=600,
    )
    row = ""
    for line in log.splitlines():
        if "setup/375x667.png" in line:
            row = line.strip()
    settle_ok = "不稳的格子 0" in log
    rows["live_setup_green"] = (
        rc == 0 and "0 px" in row and settle_ok,
        "rc=%d · %s · 静定不稳 0 = %s" % (rc, row, settle_ok),
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4246/")
    args = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    rows: dict = {}
    part_a(rows)
    part_e(rows)
    part_c(rows)
    part_f(rows, args.url)
    part_b(rows)
    part_d(rows, args.url)

    ok = [k for k, v in rows.items() if v[0]]
    bad = [k for k, v in rows.items() if not v[0]]
    payload = {
        "url": args.url,
        "at": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
        "rows": {k: {"ok": v[0], "detail": v[1]} for k, v in rows.items()},
        "ok": len(ok),
        "total": len(rows),
        "failed": bad,
    }
    (OUT / "probe.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    for k, v in rows.items():
        print("  %s %s · %s" % ("✓" if v[0] else "✗", k, v[1]))
    print("%d/%d true · 证据 %s" % (len(ok), len(rows), OUT))
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
