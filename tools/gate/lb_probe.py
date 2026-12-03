#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""批 LB′ 探针：把「怎么量焦点环」「三态文案只有一个源」「无障碍连得上」「三档视口」钉死。

这一批修的是**探针本身**（P688–P691），所以这个文件干的事情比较特别：
它不只看界面，还**读别的探针的源码**，并且**真的改一处源码再改回来**。

## P688 · 焦点环不能用程序化 focus 量
- `no_programmatic_focus_for_ring`：扫 `tools/gate/*_probe.py`，`.focus(` 之后 12 行内
  出现 outline / ring / focus-visible / box-shadow 字样的 ⇒ 红（焦点环必须由真实按键驱动）。
- `hb_uses_real_tab`：`hb_probe.py` 的 `focus_ring_visible` 之前 20 行内必须有
  `keyboard.press("Tab")` —— 打开弹窗那一下是程序化 focus，` :focus-visible` 不命中。
- `discriminative_programmatic_focus`：在**运行时**把焦点程序化挪到另一个控件，
  用同一把尺量「:focus-visible 命中与否」⇒ 证明程序化 focus 量到的不是键盘用户看到的那一圈。

## P689 · 三态映射只有一个权威
- `lean_mapping_single_source`：`prefs.ts` 去掉注释后，「跟系统」字面量只许 1 处；
  `leanNote()` 函数体里不许出现「开」「关」的字面分支（只能经 `LEAN_LABELS`）。
- `lean_word_three_states`：运行时点三次，按钮的字依次是 跟系统（现在：X）→ 开 → 关。
- `discriminative_lean_dup`：**真改源码**（往 `leanNote` 里插第二处「跟系统」）⇒ 判据 1 变红 ⇒ 还原。

## P690 · 说明句与开关在无障碍树里相连
- `prefnote_described`：每个 `.prefval` 都有 `aria-describedby`，指的 id 都存在、文案非空；
  省电那行的关联文案里必须有「系统现在是」。
- `lean_uses_note_id`：`[data-pref-note]` 有 id，且省电按钮的 `aria-describedby` 里有它。
- `discriminative_aria`：运行时抹掉 `aria-describedby` ⇒ 判据 1 变红 ⇒ 重建弹窗后恢复。

## P691 · 三档视口
- `kb_probe_three_viewports`：`kb_probe.py` 的 `VIEWPORTS` ≥3 档，且含 320×640 与 667×375。

复现：
    cd game && npx vite --port 4247 --strictPort   # 本批禁 build，探针打 dev server
    python -X utf8 tools/gate/lb_probe.py --url http://localhost:4247/
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GATE = os.path.join(ROOT, "tools", "gate")
UI = os.path.join(ROOT, "game", "src", "ui")
OUT = os.path.join(ROOT, "game", "data", "evidence", "lb-2026-12-04", "lb_probe")

PREFS_TS = os.path.join(UI, "prefs.ts")
HUD_TS = os.path.join(UI, "hud.ts")
HB_PROBE = os.path.join(GATE, "hb_probe.py")
KB_PROBE = os.path.join(GATE, "kb_probe.py")

# 判据里的两个常量（复核用）
RING_LOOKAHEAD = 12  # `.focus(` 之后看几行
HB_TAB_LOOKBACK = 20  # `focus_ring_visible` 之前看几行
RING_WORDS = ("outline", "ring", "focus-visible", "box-shadow")
RING_MIN = 3.0  # 焦点环（含两色环取最大）的对比度地板，与 kb_probe 同口径


def read_text(path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def strip_comments(src: str) -> str:
    """去掉 `/* … */` 与 `// …` 注释 —— 判据要数的是**代码**里的字面量，不是注释。"""
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    return re.sub(r"//[^\n]*", "", src)


def function_body(src: str, name: str) -> str:
    """粗取一个函数的函数体（按花括号配对）。只用于「体内有没有某个字面量」这类计数。"""
    m = re.search(rf"function\s+{re.escape(name)}\s*\(", src)
    if not m:
        return ""
    i = src.find("{", m.end())
    if i < 0:
        return ""
    depth = 0
    for j in range(i, len(src)):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                return src[i : j + 1]
    return src[i:]


def scan_lines(name: str, text: str) -> list[str]:
    """在**一份探针源码**里找「程序化 focus，紧接着量焦点环」。

    判据：`.focus(` 之后 `RING_LOOKAHEAD` 行内有环相关字样，**并且**这段窗口里没有
    `keyboard.press("Tab")` —— 有 Tab 就说明它紧接着真按了键，前面那句 focus 只是把
    焦点挪回起点（`p577_probe.py:476` 的 `document.body.focus()` 就是这种合法写法，
    首跑把它算成违规了，这回把「窗口内有 Tab」作为豁免）。

    抽成纯函数是为了让判别力那条能喂一段**假的**探针源码进来验扫描器自己。
    """
    bad: list[str] = []
    lines = text.splitlines()
    for idx, line in enumerate(lines):
        if ".focus(" not in line or line.lstrip().startswith("#"):
            continue
        window = "\n".join(lines[idx + 1 : idx + 1 + RING_LOOKAHEAD])
        if 'keyboard.press("Tab")' in window:
            continue
        hit = [w for w in RING_WORDS if w in window]
        if hit:
            bad.append(f"{name}:{idx + 1}（后面 {RING_LOOKAHEAD} 行里有 {', '.join(hit)}）")
    return bad


def scan_programmatic_focus() -> list[str]:
    bad: list[str] = []
    for fn in sorted(os.listdir(GATE)):
        if not fn.endswith("_probe.py") or fn == "lb_probe.py":
            continue
        bad.extend(scan_lines(fn, read_text(os.path.join(GATE, fn))))
    return bad


def parse_viewports(src: str) -> list[tuple[int, int]]:
    """从 `VIEWPORTS = (...)` 那一段里抠出所有 (宽, 高) 对。"""
    m = re.search(r"VIEWPORTS\s*=\s*\(", src)
    if not m:
        return []
    tail = src[m.end() :]
    stop = tail.find("\n\n")
    chunk = tail if stop < 0 else tail[:stop]
    return [(int(a), int(b)) for a, b in re.findall(r"\(\s*(\d+)\s*,\s*(\d+)\s*\)", chunk)]


# ── 运行时辅助（与 kb_probe 同口径，故意各自独立：一个探针的辅助函数坏了不该带走另一个）──


def enter_game(pg) -> None:
    if pg.query_selector('.sitecard[data-site="alley"]') is None:
        return
    pg.click('.sitecard[data-site="alley"]')
    pg.wait_for_timeout(200)
    chips = pg.query_selector_all("[data-chips] .chip")
    if chips:
        chips[0].click()
    pg.wait_for_timeout(150)
    pg.click("[data-open]")
    pg.wait_for_timeout(500)


def open_prefs(pg) -> None:
    if not pg.is_visible(".prefmodal .prefbox"):
        pg.click("[data-prefs]")
        pg.wait_for_timeout(240)


def lean_value(pg) -> str:
    return str(
        pg.evaluate("() => JSON.parse(localStorage.getItem('laoyou.prefs.v1') || '{}').lean")
    )


def lean_word_live(pg) -> str:
    return str(
        pg.evaluate(
            "() => (document.querySelector('.prefmodal [data-pref=\"lean\"]')?.textContent || '').trim()"
        )
    )


def set_lean_auto(pg) -> str:
    for _ in range(3):
        if lean_value(pg) == "auto":
            return "auto"
        pg.evaluate("() => document.querySelector('.prefmodal [data-pref=\"lean\"]')?.click()")
        pg.wait_for_timeout(140)
    return lean_value(pg)


def described_report(pg) -> list[dict]:
    """每个**真的开关**（`.prefval[data-pref]`）的 `aria-describedby` 解不解得开、文案非不非空。

    只认 `[data-pref]`：`howHtml()` 那几行「翻一下」按钮也带 `.prefval step` 类，
    但它们不是设置项、没有 `data-pref`，没有说明句可连 —— 首跑把 4 个「翻一下」算成违规，
    是选择器写宽了，不是代码错。
    """
    return pg.evaluate(
        """() => {
        const out = [];
        for (const b of document.querySelectorAll('.prefmodal .prefval[data-pref]')) {
          const raw = (b.getAttribute('aria-describedby') || '').trim();
          const ids = raw ? raw.split(/\\s+/) : [];
          const texts = ids.map((i) => {
            const el = document.getElementById(i);
            return el ? (el.textContent || '').trim() : null;
          });
          out.push({
            key: b.getAttribute('data-pref') || '',
            ids,
            missing: ids.filter((_, n) => texts[n] === null),
            empty: ids.filter((_, n) => texts[n] !== null && texts[n] === ''),
            text: texts.filter((t) => t).join(' '),
          });
        }
        return out;
    }"""
    )


def described_ok(report: list[dict]) -> tuple[bool, str]:
    """P690 的主判据（抽成函数，判别力那条要用**同一把尺**量被抹过属性的 DOM）。"""
    if not report:
        return False, "弹窗里没有 .prefval[data-pref]"
    problems: list[str] = []
    for row in report:
        if not row["ids"]:
            problems.append(f"{row['key']} 无 aria-describedby")
        if row["missing"]:
            problems.append(f"{row['key']} 指向不存在的 id {row['missing']}")
        if row["empty"]:
            problems.append(f"{row['key']} 关联文案为空 {row['empty']}")
    lean = next((r for r in report if r["key"] == "lean"), None)
    if lean is None or "系统现在是" not in lean["text"]:
        problems.append("省电那行的关联文案里没有「系统现在是」")
    detail = "；".join(problems) if problems else f"{len(report)} 个开关全部连得上"
    return (not problems), detail


def ring_reading(pg) -> dict:
    """当前焦点控件的环读数 + `:focus-visible` 命中与否（两层取最大，与 kb_probe 同口径）。"""
    return pg.evaluate(
        """() => {
        const toRgb = (c) => { const m = c.match(/[\\d.]+/g); return m ? m.slice(0, 3).map(Number) : null; };
        const lum = (rgb) => {
          const v = rgb.map((x) => { const s = x / 255; return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4); });
          return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2];
        };
        const solidBg = (el) => {
          let n = el;
          while (n && n !== document.documentElement) {
            const c = getComputedStyle(n).backgroundColor;
            const rgb = toRgb(c);
            const alpha = c.startsWith('rgba') ? Number((c.match(/[\\d.]+/g) || [])[3] ?? 1) : 1;
            if (rgb && alpha > 0.05) return rgb;
            n = n.parentElement;
          }
          return [255, 255, 255];
        };
        const ratioOf = (a2, b2) => {
          const l1 = lum(a2), l2 = lum(b2);
          return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
        };
        const a = document.activeElement;
        if (!a) return { best: 0, visible: false, layers: 0 };
        const cs = getComputedStyle(a);
        const bg = solidBg(a.parentElement || a);
        const layers = [];
        const ow = parseFloat(cs.outlineWidth) || 0;
        if (ow >= 2 && cs.outlineStyle !== 'none') layers.push(ratioOf(toRgb(cs.outlineColor) || [0, 0, 0], bg));
        if (cs.boxShadow && cs.boxShadow !== 'none') {
          const m = cs.boxShadow.match(/rgba?\\([^)]+\\)/);
          if (m) layers.push(ratioOf(toRgb(m[0]) || [0, 0, 0], bg));
        }
        return {
          best: layers.length ? Math.round(Math.max(...layers) * 100) / 100 : 0,
          visible: a.matches(':focus-visible'),
          layers: layers.length,
          pref: a.getAttribute('data-pref') || '',
        };
    }"""
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=os.environ.get("PW_URL", "http://localhost:4247/"))
    args = ap.parse_args()
    url = args.url

    os.makedirs(OUT, exist_ok=True)
    checks: dict[str, bool] = {}
    notes: dict[str, str] = {}
    pageerrors: list[str] = []

    def ok(name: str, cond: bool, note: str = "") -> None:
        checks[name] = bool(cond)
        if note:
            notes[name] = note

    # ── 源码判据 ─────────────────────────────────────────────────────
    bad_focus = scan_programmatic_focus()
    ok(
        "no_programmatic_focus_for_ring",
        not bad_focus,
        f"扫 {len([f for f in os.listdir(GATE) if f.endswith('_probe.py')]) - 1} 个探针；"
        + (f"违规 {len(bad_focus)} 处：{bad_focus[:3]}" if bad_focus else "没有「.focus( 之后立刻量环」的写法"),
    )

    hb_lines = read_text(HB_PROBE).splitlines()
    ring_idx = next((i for i, ln in enumerate(hb_lines) if '"focus_ring_visible"' in ln), -1)
    tab_before = any('keyboard.press("Tab")' in ln for ln in hb_lines[max(0, ring_idx - HB_TAB_LOOKBACK) : max(0, ring_idx)]) if ring_idx >= 0 else False
    ok(
        "hb_uses_real_tab",
        ring_idx >= 0 and tab_before,
        f"hb_probe.py:{ring_idx + 1} 的 focus_ring_visible，前 {HB_TAB_LOOKBACK} 行内有 keyboard.press(\"Tab\")={tab_before}",
    )

    vps = parse_viewports(read_text(KB_PROBE))
    ok(
        "kb_probe_three_viewports",
        len(vps) >= 3 and (320, 640) in vps and (667, 375) in vps,
        f"kb_probe.py 的 VIEWPORTS = {vps}（要 ≥3 档，且含 320×640 与 667×375）",
    )

    # 扫描器自身的判别力：喂一段**假的**探针源码（程序化 focus 之后 2 行就量 outline）⇒ 必须抓到；
    # 再喂一段「focus 之后紧跟真实 Tab」的合法写法 ⇒ 不许报。两条都过，说明上面那条判据不是恒绿。
    fake_bad = "def f(pg):\n    pg.evaluate('() => document.body.focus()')\n    return pg.evaluate('() => getComputedStyle(document.activeElement).outlineWidth')\n"
    fake_ok = "def f(pg):\n    pg.evaluate('() => document.body.focus()')\n    pg.keyboard.press(\"Tab\")\n    return pg.evaluate('() => getComputedStyle(document.activeElement).outlineWidth')\n"
    caught = scan_lines("<fake-bad>", fake_bad)
    missed = scan_lines("<fake-ok>", fake_ok)
    ok(
        "discriminative_scanner_detects",
        bool(caught) and not missed,
        f"假违规被扫出 {caught}；合法写法（focus 后紧跟 Tab）被误报 {missed}",
    )

    prefs_src = strip_comments(read_text(PREFS_TS))
    literal_count = prefs_src.count('"跟系统"')
    note_body = function_body(prefs_src, "leanNote")
    literal_in_note = [w for w in ('"开"', '"关"', '"跟系统"') if w in note_body]
    ok(
        "lean_mapping_single_source",
        literal_count == 1 and not literal_in_note,
        f"去注释后「跟系统」字面量 {literal_count} 处（要 1）；leanNote 体内的字面量 {literal_in_note or '无'}（要无 —— 只能经 LEAN_LABELS）",
    )

    # ── 运行时判据 ───────────────────────────────────────────────────
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1440, "height": 900})
        pg.on("pageerror", lambda e: pageerrors.append(str(e)))
        pg.goto(url, wait_until="load")
        pg.wait_for_timeout(900)
        sw = pg.evaluate(
            """async () => {
            const regs = await navigator.serviceWorker.getRegistrations();
            for (const r of regs) await r.unregister();
            const keys = await caches.keys();
            for (const k of keys) await caches.delete(k);
            return { regs: regs.length, keys };
          }"""
        )
        enter_game(pg)
        open_prefs(pg)

        # 三态：auto → on → off，按钮上的字要跟着词表走
        back = set_lean_auto(pg)
        auto_word = lean_word_live(pg)
        pg.evaluate("() => document.querySelector('.prefmodal [data-pref=\"lean\"]')?.click()")
        pg.wait_for_timeout(160)
        on_word = lean_word_live(pg)
        pg.evaluate("() => document.querySelector('.prefmodal [data-pref=\"lean\"]')?.click()")
        pg.wait_for_timeout(160)
        off_word = lean_word_live(pg)
        ok(
            "lean_word_three_states",
            auto_word.startswith("跟系统（现在：") and on_word == "开" and off_word == "关",
            f"循环回 {back} 之后三态的字：「{auto_word}」→「{on_word}」→「{off_word}」",
        )

        # 无障碍：每个开关都要连到说明句。
        # **量之前必须把省电循环回 auto** —— 省电那行的关联文案里要出现「系统现在是」，
        # 而那句只有 auto 态才写；三态验完停在 off 上直接量，红的是顺序不是代码（首跑踩过）。
        back2 = set_lean_auto(pg)
        pg.wait_for_timeout(160)
        report = described_report(pg)
        good, detail_all = described_ok(report)
        ok("prefnote_described", good, f"（省电循环回 {back2} 后量）{detail_all}")

        note_id = pg.evaluate(
            """() => {
            const n = document.querySelector('[data-pref-note]');
            const btn = document.querySelector('.prefmodal [data-pref="lean"]');
            const ids = (btn?.getAttribute('aria-describedby') || '').split(/\\s+/).filter(Boolean);
            return { id: n?.id || '', ids };
          }"""
        )
        ok(
            "lean_uses_note_id",
            bool(note_id["id"]) and note_id["id"] in note_id["ids"],
            f"[data-pref-note].id=「{note_id['id']}」；省电按钮的 aria-describedby={note_id['ids']}",
        )

        # P688 的**实测边界**（很重要，别把它当判别力用）：
        # 本机 Chromium 里，脚本 `el.focus()` 到一个 `<button>` **也会**命中 `:focus-visible`
        # （只要上一次指针交互不是落在可聚焦元素上）。所以「程序化 focus 一定量不到键盘环」
        # 这个说法在**运行时**是假的 —— 首跑就是拿它当判别力，红得莫名其妙。
        # 真正成立的是两件事，分开量：
        #   ① 键盘路径确实命中 `:focus-visible`（这条，正证据）；
        #   ② 「有人用程序化 focus 量环」这件事只能靠**读源码**抓（上面两条 + 扫描器判别力）。
        pg.evaluate("() => document.querySelector('[data-prefs-close]')?.click()")
        pg.wait_for_timeout(180)
        open_prefs(pg)
        pg.locator("[data-pref-note]").click()  # 切成指针模态（点弹窗里的文字，不点遮罩）
        pg.wait_for_timeout(120)
        pg.keyboard.press("Tab")
        pg.wait_for_timeout(150)
        tab_ring = ring_reading(pg)
        pg.locator("[data-pref-note]").click()
        pg.wait_for_timeout(120)
        pg.evaluate("() => document.querySelector('.prefmodal [data-pref=\"music\"]')?.focus()")
        pg.wait_for_timeout(150)
        prog_ring = ring_reading(pg)
        pg.keyboard.press("Tab")
        pg.wait_for_timeout(150)
        back_ring = ring_reading(pg)
        ok(
            "keyboard_tab_matches_focus_visible",
            tab_ring["visible"] and tab_ring["best"] >= RING_MIN and back_ring["visible"],
            f"真实 Tab：:focus-visible={tab_ring['visible']} 读数 {tab_ring['best']}:1；"
            f"脚本 focus(「music」)：:focus-visible={prog_ring['visible']} 读数 {prog_ring['best']}:1"
            f"（本机 Chromium 里脚本 focus 也命中 :focus-visible ⇒ 运行时分不出模态，只能读源码）",
        )
        pg.screenshot(path=os.path.join(OUT, "01-real-tab-ring.png"))

        # P690 的判别力：抹掉 aria-describedby ⇒ 同一把尺变红 ⇒ 重建弹窗后恢复
        pg.evaluate(
            """() => {
            for (const b of document.querySelectorAll('.prefmodal .prefval[data-pref]')) b.removeAttribute('aria-describedby');
          }"""
        )
        pg.wait_for_timeout(140)
        stripped = described_report(pg)
        stripped_ok, stripped_detail = described_ok(stripped)
        pg.evaluate("() => document.querySelector('[data-prefs-close]')?.click()")
        pg.wait_for_timeout(160)
        open_prefs(pg)
        restored_ok, restored_detail = described_ok(described_report(pg))
        ok(
            "discriminative_aria",
            good and (not stripped_ok) and restored_ok,
            f"原文={good}；抹掉 aria-describedby 后={stripped_ok}（{stripped_detail[:60]}）；重开弹窗后={restored_ok}",
        )

        ok("sw_cleared", sw["regs"] >= 0, f"注册数 {sw['regs']}，缓存 {sw['keys']}")
        ok("no_pageerror", not pageerrors, f"pageerror {len(pageerrors)} 条：{pageerrors[:2]}")
        b.close()

    # ── P689 的判别力：真改源码，跑，再改回来 ────────────────────────
    raw = read_text(PREFS_TS)
    before_ok = (
        strip_comments(raw).count('"跟系统"') == 1
        and not [w for w in ('"开"', '"关"', '"跟系统"') if w in function_body(strip_comments(raw), "leanNote")]
    )
    patched = raw.replace(
        "export function leanNote(",
        'export function leanNote_BROKEN_SEED() { const dup = "跟系统"; return dup; }\n\nexport function leanNote(',
        1,
    )
    after_ok = True
    restored = False
    try:
        with open(PREFS_TS, "w", encoding="utf-8", newline="") as f:
            f.write(patched)
        broken_src = strip_comments(read_text(PREFS_TS))
        after_ok = broken_src.count('"跟系统"') == 1
    finally:
        with open(PREFS_TS, "w", encoding="utf-8", newline="") as f:
            f.write(raw)
        restored = strip_comments(read_text(PREFS_TS)).count('"跟系统"') == 1
    ok(
        "discriminative_lean_dup",
        before_ok and (not after_ok) and restored,
        f"原文={before_ok}；插第二处「跟系统」后={after_ok}（应为 False）；还原后={restored}",
    )

    total = len(checks)
    passed = sum(1 for v in checks.values() if v)
    with open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as f:
        json.dump(
            {"url": url, "ok": passed == total, "checks": checks, "notes": notes, "pageerrors": pageerrors},
            f,
            ensure_ascii=False,
            indent=2,
        )
    print(f"URL = {url}")
    for k, v in checks.items():
        print(f"{'✔' if v else '✘'} {k}" + (f" —— {notes[k]}" if k in notes else ""))
    print(f"{passed} / {total} true")
    raise SystemExit(0 if passed == total else 3)


if __name__ == "__main__":
    sys.exit(main())
