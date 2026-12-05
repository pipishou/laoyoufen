# -*- coding: utf-8 -*-
"""批 MB4′ 探针：打烊单现金对账（B01）与竖屏胶囊的倒计时（M04）。

两条缺口各一组判据，外加**判别力**（把源码改坏必须变红）：

  A. B01 —— 打烊单上的现金与顶栏现金差 100+
     A1 `sync_after_endday`          源码：`advanceMinute` 的打烊分支里 `endDay(state)` 之后调 `syncClosingCash(state)`
     A2 `sync_sets_display_cash`     源码：`syncClosingCash` 只改 `dayReport.cash`（`Math.round(state.cash)`），不碰经济
     A3 `record_snapshot_kept`       源码：`recordDay` 里那次中途快照仍在，且注释写明「中途快照」
     A4 `day_cash_tests_green`       行为：真跑 `src/sim/day-cash-sync.test.ts`，4 例全过（65 天逐日对账）

  B. M04 —— 竖屏只看得到钟面，看不到还剩几分
     B1 `pill_two_lines_source`      源码：compact 分支是「● 营业中 + 换行 + 还剩 N 分」，且导出 `PILL_LINE_BREAK`
     B2 `pill_no_clock_in_compact`   源码：compact 分支里没有 `${clock}`（钟面留在日期栏，不写两处）
     B3 `pill_preline_css`           CSS：竖屏 `.pill` 块 `white-space: pre-line`
     B4 `pill_tests_green`           行为：真跑 `src/ui/pillText.test.ts`，8 例全过

  C. 运行时（三档竖屏 393×852 / 375×667 / 320×640）
     C1 `pill_two_lines_runtime`     胶囊里出现「还剩 N 分」，且文本占**两行**
     C2 `pill_fits_runtime`          胶囊 `scrollWidth ≤ clientWidth`、顶栏 `scrollWidth ≤ clientWidth`（320 上原来就溢出 233）
     C3 `date_clock_still_shown`     日期栏的钟面仍显示（换行后没有把时间弄丢）

  D. 判别力（必须真跑一遍证明会红）
     D1 `discriminative_no_sync`     把 `syncClosingCash(state);` 注释掉 ⇒ A4 必红
     D2 `discriminative_clock_back`  把钟面塞回 compact 分支 ⇒ B4 必红

  E. `no_pageerror`                  运行时 console error / pageerror 为 0

用法：
    python -X utf8 tools/gate/mb4_probe.py                 # 端口在就复用，不在就自己起 preview
    python -X utf8 tools/gate/mb4_probe.py --url http://localhost:4246/
产物： game/data/evidence/mb4-2026-12-05/mb4_probe/probe.json + 截图
"""
import json
import os
import re
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright
from probe_env import LOOPBACK, kill_port

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GAME = os.path.join(ROOT, "game")
# `vite preview` **只听 IPv6**（`::1`），写 127.0.0.1 会 ERR_CONNECTION_REFUSED —— 本仓老坑。
URL = "http://localhost:4246/"
OUT = os.path.join(GAME, "data", "evidence", "mb4-2026-12-05", "mb4_probe")

STATE_TS = os.path.join(GAME, "src", "sim", "state.ts")
PILL_TS = os.path.join(GAME, "src", "ui", "pillText.ts")
RESP_CSS = os.path.join(GAME, "src", "ui", "hud.responsive.css")
CASH_TEST = os.path.join("src", "sim", "day-cash-sync.test.ts")
PILL_TEST = os.path.join("src", "ui", "pillText.test.ts")


def read(path: str) -> str:
    with open(path, "r", encoding="utf-8", newline="") as fh:
        return fh.read()


def write(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def block_of(src: str, head: str, brace: str = "{") -> str:
    i = src.find(head)
    if i < 0:
        return ""
    j = src.find(brace, i)
    if j < 0:
        return ""
    depth = 0
    for k in range(j, len(src)):
        if src[k] == "{":
            depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0:
                return src[j : k + 1]
    return src[j:]


def strip_comments(src: str) -> str:
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    src = re.sub(r"(?m)^\s*//.*$", "", src)
    return src


def run_vitest(rel: str) -> tuple[bool, str]:
    """跑一个测试文件，返回 (是否全过, 摘要)。用 `--reporter=basic` 少点噪声。"""
    p = subprocess.run(
        ["npx.cmd", "vitest", "run", rel],
        cwd=GAME, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    out = (p.stdout or "") + (p.stderr or "")
    out = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", out)
    m = re.search(r"Tests\s+(\d+)\s+passed", out)
    passed = int(m.group(1)) if m else 0
    return p.returncode == 0, f"exit={p.returncode} · {passed} passed"


# ─────────────────────────── A. B01 ───────────────────────────
def check_state_source(src: str) -> dict:
    adv = block_of(src, "export function advanceMinute")
    sync = block_of(src, "export function syncClosingCash")
    # 打烊分支里的顺序：recordDay → endDay → syncClosingCash
    order_ok = False
    i_rec = adv.find("recordDay(state, bestTaste(state))")
    i_end = adv.find("endDay(state)")
    i_sync = adv.find("syncClosingCash(state)")
    if 0 <= i_rec < i_end < i_sync:
        order_ok = True
    return {
        "order_ok": order_ok,
        "sync_body": sync,
        "record_has_snapshot": "cash: Math.round(state.cash)" in src,
        "record_comment": "中途快照" in src,
        "sync_touches_only_cash": ("state.dayReport.cash = Math.round(state.cash)" in sync)
        and ("state.cash +=" not in sync)
        and ("state.cash -=" not in sync),
    }


# ─────────────────────────── B. M04 ───────────────────────────
def check_pill_source(src: str) -> dict:
    body = block_of(src, "export function openPillText")
    # 取三元表达式的「真分支」：`?` 与它后面第一个 `:` 之间。
    # 踩过的坑：先写的是 `body.split(":")[-1]` —— 参数表里有 `clock: string`，
    # 结果拿到的是**假分支**（宽屏那串），`${clock}` 永远在里面，于是这条恒红。
    i = body.find("?")
    j = body.find(":", i + 1) if i >= 0 else -1
    compact = body[i + 1 : j] if i >= 0 and j > i else body
    return {
        "has_break_const": "export const PILL_LINE_BREAK" in src,
        "compact_two_lines": ("● 营业中${PILL_LINE_BREAK}还剩 ${left} 分" in src)
        or ("● 营业中" in compact and "PILL_LINE_BREAK" in compact and "还剩" in compact),
        "compact_no_clock": "${clock}" not in compact,
    }


# ─────────────────────── C. 运行时 ───────────────────────
PILL_JS = r"""() => {
  const a = window.__laoyou;
  if (!a) return { err: 'no __laoyou' };
  a.state.phase = 'open';
  a.state.flow.minuteOfDay = 42;
  a.refresh();
  const pill = document.querySelector('#topbar .pill');
  const clock = document.querySelector('#topbar .date .clock');
  const top = document.querySelector('#topbar');
  if (!pill) return { err: 'no pill' };
  const text = pill.textContent || '';
  // 数「不同的行」：对每个字符做 Range，收 top
  const rows = new Set();
  const node = pill.firstChild;
  if (node && node.nodeType === 3) {
    const r = document.createRange();
    for (let i = 0; i < node.length; i += 1) {
      r.setStart(node, i);
      r.setEnd(node, i + 1);
      const rect = r.getBoundingClientRect();
      if (rect.height > 0) rows.add(Math.round(rect.top));
    }
  }
  return {
    text: text,
    lines: rows.size,
    clientW: Math.round(pill.clientWidth),
    scrollW: Math.round(pill.scrollWidth),
    pillH: Math.round(pill.getBoundingClientRect().height),
    topbarScroll: top ? Math.round(top.scrollWidth) : -1,
    topbarClient: top ? Math.round(top.clientWidth) : -1,
    clockDisplay: clock ? getComputedStyle(clock).display : 'missing',
    whiteSpace: getComputedStyle(pill).whiteSpace,
    stage: document.documentElement.dataset.stage,
  };
}"""


def enter_game(pg) -> None:
    if pg.query_selector('.sitecard[data-site="alley"]') is None:
        return
    pg.click('.sitecard[data-site="alley"]')
    pg.wait_for_timeout(220)
    chips = pg.query_selector_all("[data-chips] .chip")
    if chips:
        chips[0].click()
    pg.wait_for_timeout(160)
    pg.click("[data-open]")
    pg.wait_for_timeout(600)
    try:
        pg.click("[data-guide-skip]", timeout=900)
    except Exception:
        pass
    pg.wait_for_timeout(200)


def _port_open(port: int) -> bool:
    import socket

    for fam, host in ((socket.AF_INET6, "::1"), (socket.AF_INET, "127.0.0.1")):
        try:
            s = socket.socket(fam, socket.SOCK_STREAM)
            s.settimeout(0.4)
            if s.connect_ex((host, port)) == 0:
                s.close()
                return True
            s.close()
        except OSError:
            pass
    return False


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    checks: dict[str, bool] = {}
    notes: dict[str, str] = {}
    pageerrors: list[str] = []

    def ok(name: str, cond: bool, note: str = "") -> None:
        checks[name] = bool(cond)
        if note:
            notes[name] = note

    # ── A / B：源码 ──────────────────────────────────────────
    state_src = read(STATE_TS)
    a = check_state_source(state_src)
    ok("sync_after_endday", a["order_ok"],
       "advanceMinute 打烊分支顺序 recordDay → endDay → syncClosingCash = " + str(a["order_ok"]))
    ok("sync_sets_display_cash", a["sync_touches_only_cash"],
       "syncClosingCash 只写 dayReport.cash，不加减 state.cash")
    ok("record_snapshot_kept", a["record_has_snapshot"] and a["record_comment"],
       f"recordDay 里仍有中途快照 = {a['record_has_snapshot']}；注释写明「中途快照」= {a['record_comment']}")

    pill_src = read(PILL_TS)
    b = check_pill_source(pill_src)
    ok("pill_two_lines_source", b["has_break_const"] and b["compact_two_lines"],
       f"PILL_LINE_BREAK 导出 = {b['has_break_const']}；compact 两行 = {b['compact_two_lines']}")
    ok("pill_no_clock_in_compact", b["compact_no_clock"], "compact 分支不再抄钟面")

    css_src = read(RESP_CSS)
    pill_block = block_of(css_src, 'html[data-stage="portrait"] #topbar .pill {')
    ok("pill_preline_css", "white-space: pre-line" in pill_block,
       f"竖屏 .pill 块 {len(pill_block)} 字符：pre-line = {'white-space: pre-line' in pill_block}；"
       f"仍写 nowrap = {'white-space: nowrap' in pill_block}")

    # ── A4 / B4：真跑测试 ───────────────────────────────────
    cash_ok, cash_note = run_vitest(CASH_TEST)
    ok("day_cash_tests_green", cash_ok, "day-cash-sync.test.ts " + cash_note)
    pill_ok, pill_note = run_vitest(PILL_TEST)
    ok("pill_tests_green", pill_ok, "pillText.test.ts " + pill_note)

    # ── C：运行时 ───────────────────────────────────────────
    started = False
    if not _port_open(4246):
        kill_port(4246)
        subprocess.Popen(
            ["npx.cmd", "vite", "preview", "--port", "4246", "--strictPort"],
            cwd=GAME, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        started = True
        for _ in range(60):
            if _port_open(4246):
                break
            time.sleep(0.3)

    rows: dict[str, dict] = {}
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for (w, h) in [(393, 852), (375, 667), (320, 640)]:
                pg = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=2)
                pg.on("pageerror", lambda e: pageerrors.append(str(e)))
                pg.goto(URL, wait_until="load")
                pg.wait_for_timeout(1000)
                enter_game(pg)
                r = pg.evaluate(PILL_JS)
                rows[f"{w}x{h}"] = r
                pg.screenshot(path=os.path.join(OUT, f"pill-{w}x{h}.png"))
                pg.close()
            browser.close()
    finally:
        if started:
            kill_port(4246)

    two_lines = all(r.get("lines", 0) == 2 for r in rows.values())
    has_count = all(re.search(r"还剩\s*\d+\s*分", r.get("text", "")) for r in rows.values())
    ok("pill_two_lines_runtime", two_lines and has_count,
       " · ".join(f"{k}: lines={v.get('lines')} text={v.get('text')!r}" for k, v in rows.items()))

    fits = all(
        r.get("scrollW", 10**6) <= r.get("clientW", 0) + 1
        and r.get("topbarScroll", 10**6) <= r.get("topbarClient", 0) + 1
        for r in rows.values()
    )
    ok("pill_fits_runtime", fits,
       " · ".join(
           f"{k}: pill {v.get('scrollW')}/{v.get('clientW')} topbar {v.get('topbarScroll')}/{v.get('topbarClient')}"
           for k, v in rows.items()
       ))

    clock_shown = all(r.get("clockDisplay") not in ("none", "missing") for r in rows.values())
    ok("date_clock_still_shown", clock_shown,
       " · ".join(f"{k}: clock display={v.get('clockDisplay')}" for k, v in rows.items()))

    # ── D：判别力 ───────────────────────────────────────────
    keep_state = read(STATE_TS)
    disc1 = False
    disc1_note = ""
    try:
        broken = keep_state.replace("    syncClosingCash(state);", "    // syncClosingCash(state);", 1)
        if broken != keep_state:
            write(STATE_TS, broken)
            passed, note = run_vitest(CASH_TEST)
            disc1 = not passed
            disc1_note = "注释掉 syncClosingCash 后 " + note
        else:
            disc1_note = "锚点没找到，没法做这条判别力"
    finally:
        write(STATE_TS, keep_state)
    ok("discriminative_no_sync", disc1, disc1_note)

    keep_pill = read(PILL_TS)
    disc2 = False
    disc2_note = ""
    try:
        broken = keep_pill.replace(
            "? `● 营业中${PILL_LINE_BREAK}还剩 ${left} 分`", "? `● 营业中 ${clock}`", 1
        )
        if broken != keep_pill:
            write(PILL_TS, broken)
            passed, note = run_vitest(PILL_TEST)
            disc2 = not passed
            disc2_note = "把钟面塞回 compact 后 " + note
        else:
            disc2_note = "锚点没找到，没法做这条判别力"
    finally:
        write(PILL_TS, keep_pill)
    ok("discriminative_clock_back", disc2, disc2_note)

    # 复原后再跑一次，证明「改回来就绿」（否则上一行的红可能是别的原因）
    cash_ok2, cash_note2 = run_vitest(CASH_TEST)
    pill_ok2, pill_note2 = run_vitest(PILL_TEST)

    ok("no_pageerror", not pageerrors, f"pageerror {len(pageerrors)} 条：{pageerrors[:3]}")

    passed = sum(1 for v in checks.values() if v)
    total = len(checks)
    with open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as fh:
        json.dump(
            {
                "passed": passed,
                "total": total,
                "checks": checks,
                "notes": notes,
                "pill": rows,
                "restored": {
                    "day_cash": {"ok": cash_ok2, "note": cash_note2},
                    "pill": {"ok": pill_ok2, "note": pill_note2},
                },
                "pageerrors": pageerrors,
            },
            fh, ensure_ascii=False, indent=1,
        )
    print(f"\n[mb4] {passed}/{total} 通过")
    for k, v in checks.items():
        print(("  ok   " if v else "  FAIL ") + k + ("  · " + notes[k] if k in notes else ""))
    if passed != total:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
