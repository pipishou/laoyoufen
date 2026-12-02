# -*- coding: utf-8 -*-
"""探针 GC′：设置面板的第六项「省电」—— 只关循环装饰，不关帧动画与一次性反馈。

为什么这一条要有探针：省电这类开关最容易「越做越省」——
一不留神把 `astep`（帧动画）或 `toastin/toastout` 也关了，人物会定在原地、
浮层会停在屏幕上不消失，而且**没有任何报错**。所以判据必须两头钉：
「该关的六处一定是 none」+「不该关的两处一定还在动」。

用法：
    npx vite preview --port 4246 --strictPort
    python -X utf8 tools/gate/gc_probe.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

from playwright.sync_api import sync_playwright

from probe_env import pw_url, require_preview

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
URL = pw_url()
OUT = os.path.join(ROOT, "game", "data", "evidence", "gc-2026-12-02", "gc_probe")
PREFS_SRC = os.path.join(ROOT, "game", "src", "ui", "prefs.ts")
HUD_SRC = os.path.join(ROOT, "game", "src", "ui", "hud.ts")
HUD_CSS = os.path.join(ROOT, "game", "src", "ui", "hud.css")

# 省电应该关掉的六处（选择器 → 正常的 keyframe 名）
DECOR: tuple[tuple[str, str], ...] = (
    (".guide-target", "guidetarget"),
    ("button.pill.prep", "pillbreathe"),
    (".cookstage span.on", "cookpulse"),
    (".frenzy.live .fzbar i", "fzbreathe"),
    (".shopmap .sm-cust", "smbob"),
    (".shopmap .sm-staff", "smbob"),
)
# 悬着但不能关的两处（关掉会坏功能）
KEEP: tuple[tuple[str, str], ...] = (
    (".arena .arunner .fig", "astep"),
    (".toast", "toastin"),
)
# 动画挂在 `::after` 上的选择器（元素本身 `animation-name` 是 none）
PSEUDO_SELECTORS = (".shopmap .sm-cust", ".shopmap .sm-staff")

HOST_JS = """
(spec) => {
  document.getElementById('gc-probe-host')?.remove();
  const host = document.createElement('div');
  host.id = 'gc-probe-host';
  host.style.cssText = 'position:fixed;left:-9999px;top:0;width:200px;height:200px;';
  // 量具只是拿来算 computed style 的：`pointer-events:none` 保证它永远不会挡住点击
  // （踩过：`.arena` 在页面里是 `position:fixed; inset:0`，量具一插进去就把设置面板盖住，
  // `page.click` 报 "subtree intercepts pointer events"、重试 51 次后超时）。
  host.innerHTML = `
    <div class="guide-target"></div>
    <button class="pill prep"></button>
    <div class="cookstage"><span class="on"></span></div>
    <div class="frenzy live"><div class="fzbar"><i></i></div></div>
    <div class="shopmap"><div class="sm-cust"></div><div class="sm-staff"></div></div>
    <div class="arena"><div class="arunner"><div class="fig"></div></div></div>
    <div class="toast"></div>`;
  document.body.appendChild(host);
  const guard = document.createElement('style');
  guard.id = 'gc-probe-guard';
  guard.textContent = '#gc-probe-host, #gc-probe-host * { pointer-events: none !important; }';
  if (!document.getElementById('gc-probe-guard')) document.head.appendChild(guard);
  const out = {};
  for (const [sel, want] of spec) {
    const el = host.querySelector(sel);
    if (!el) { out[sel] = null; continue; }
    out[sel] = { name: getComputedStyle(el).animationName, want };
  }
  return out;
}
"""

CLEAN_JS = """
() => { document.getElementById('gc-probe-host')?.remove(); }
"""

# 伪元素上的动画（sm-cust / sm-staff 的跳动画在 ::after 上），单独读一遍
DECOR_PSEUDO_JS = """
(spec) => {
  const host = document.getElementById('gc-probe-host');
  const out = {};
  for (const [sel, want] of spec) {
    const el = host.querySelector(sel);
    if (!el) { out[sel] = null; continue; }
    const cs = getComputedStyle(el, '::after');
    out[sel] = { name: cs.animationName, want };
  }
  return out;
}
"""


def read(path: str) -> str:
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def strip_comments(css: str) -> str:
    out = []
    i = 0
    while i < len(css):
        if css.startswith("/*", i):
            j = css.find("*/", i + 2)
            i = len(css) if j < 0 else j + 2
            continue
        out.append(css[i])
        i += 1
    return "".join(out)


def leaned_block(css: str) -> str:
    """只取 `html.prefs-lean` 那几条规则（判据要看的是「这一档关了什么」）。"""
    plain = strip_comments(css)
    lines = [ln for ln in plain.splitlines() if "prefs-lean" in ln]
    return "\n".join(lines)


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    results: list[tuple[str, bool, str]] = []

    def ok(name: str, cond: bool, note: str) -> None:
        results.append((name, bool(cond), note))

    prefs = read(PREFS_SRC)
    hud = read(HUD_SRC)
    css = read(HUD_CSS)
    lean_rules = leaned_block(css)

    # ── 源码层：这一档存在、开关接上、只关该关的 ──────────────────────────────
    # 批 HB′ 之后 lean 是三态（auto / on / off）：`auto` 跟系统，显式 on/off 压过系统。
    # 判据跟着改 —— 仍然是「有这一档、开关接上、只关该关的」，只是不再要求是布尔。
    ok(
        "lean_field",
        "lean:" in prefs and '"auto"' in prefs and "LeanPref" in prefs,
        "Prefs 里有 lean 字段，且是三态 LeanPref（auto / on / off）",
    )
    ok(
        "lean_class_toggled",
        'classList.toggle("prefs-lean"' in prefs and "effectiveLean" in prefs,
        "applyPrefs 把 effectiveLean 落到 html.prefs-lean（显式开关压过系统）",
    )
    ok(
        "default_follows_system",
        'matchMedia("(prefers-reduced-motion: reduce)")' in prefs and "systemPrefersLessMotion" in prefs,
        "默认值跟系统 prefers-reduced-motion",
    )
    ok(
        "six_decor_have_rule",
        all(sel.split(" ")[-1] in lean_rules or sel in lean_rules for sel, _ in DECOR),
        "六处装饰都在 html.prefs-lean 的规则里",
    )
    ok(
        "keep_alive_not_in_rule",
        "astep" not in lean_rules and "toastin" not in lean_rules and "toastout" not in lean_rules,
        "astep / toastin / toastout 没被这一档关掉",
    )
    ok(
        "row_words_by_key",
        "prefValueWord(" in hud and "words[i]" not in hud,
        "面板取词按 key（不再按行下标，插行不会错位）",
    )

    # ── 行为层：真的点开、真的关、重开还在、恢复默认回得去 ────────────────────
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1440, "height": 900})
        errors: list[str] = []
        pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        pg.goto(URL, wait_until="load")
        pg.wait_for_timeout(700)

        pg.click('.sitecard[data-site="alley"]')
        pg.wait_for_timeout(200)
        chips = pg.query_selector_all("[data-chips] .chip")
        if chips:
            chips[0].click()
            pg.wait_for_timeout(150)
        pg.click("[data-open]")
        pg.wait_for_timeout(500)

        # 面板行名（六项 + 恢复默认）
        pg.click("[data-prefs]")
        pg.wait_for_timeout(250)
        rows = pg.query_selector_all("[data-prefs-body] .prefrow")
        names = [r.query_selector(".prefname").inner_text().strip() for r in rows]
        ok(
            "panel_seven_rows",
            names == ["音乐", "音效", "音量", "高对比", "大字", "省电", "恢复默认"],
            "面板行名 = 音乐/音效/音量/高对比/大字/省电/恢复默认（实测 %s）" % "·".join(names),
        )
        lean_row = pg.query_selector('.prefmodal [data-pref="lean"]')
        lean_hint = ""
        if lean_row is not None:
            row = lean_row.evaluate_handle("el => el.closest('.prefrow')")
            hint_el = row.as_element().query_selector(".prefhint") if row.as_element() else None
            lean_hint = hint_el.inner_text() if hint_el else ""
        ok(
            "lean_hint_says_what_it_does",
            "一直在动" in lean_hint and "不删信息" in lean_hint,
            "省电那行的说明写清「关掉一直在动的效果、不删信息」（实测：%s）" % lean_hint,
        )
        before = pg.evaluate(
            """() => { const r = document.querySelector('.prefmodal [data-pref="lean"]'); return r ? r.textContent.trim() : null }"""
        )
        ok("lean_row_word", bool(before) and ("跟系统" in before or before in ("开", "关")), "省电当前字 = %s" % before)

        # 装上量具（离屏、不吃点击），先量「关之前」的动画名
        before_anim = pg.evaluate(HOST_JS, [[s, w] for s, w in DECOR])
        pseudo_before = pg.evaluate(DECOR_PSEUDO_JS, [[s, w] for s, w in DECOR])
        # `.shopmap .sm-cust/-staff` 的跳动画挂在 `::after` 上，元素本身是 none —— 所以基线要分两种取法
        baseline_ok = all(
            (
                (pseudo_before.get(sel) or {}).get("name") != "none"
                if sel in PSEUDO_SELECTORS
                else (before_anim.get(sel) or {}).get("name") != "none"
            )
            for sel, _ in DECOR
        )
        ok(
            "decor_animate_at_baseline",
            baseline_ok,
            "关之前六处都在动：" + "，".join(
                "%s=%s"
                % (
                    sel,
                    ((pseudo_before.get(sel) or {}).get("name") if sel in PSEUDO_SELECTORS else (before_anim.get(sel) or {}).get("name")),
                )
                for sel, _ in DECOR
            ),
        )
        keep_anim = pg.evaluate(HOST_JS, [[s, w] for s, w in KEEP])

        # 点省电
        cur = pg.inner_text('.prefmodal [data-pref="lean"]').strip()
        # 三态循环 auto → on → off → auto：点几次直到 class 真挂上（不假设「关」之后一次就「开」）
        for _ in range(3):
            cls_now = pg.evaluate("() => document.documentElement.className")
            if "prefs-lean" in cls_now:
                break
            pg.click('.prefmodal [data-pref="lean"]')
            pg.wait_for_timeout(200)
        cls = pg.evaluate("() => document.documentElement.className")
        stored = json.loads(pg.evaluate("() => localStorage.getItem('laoyou.prefs.v1')") or "{}")
        ok("lean_on_class", "prefs-lean" in cls, "html.class 含 prefs-lean（点到显式开）")
        ok("lean_on_stored", stored.get("lean") == "on", "localStorage 里 lean=\"on\"（当前=%s）" % stored.get("lean"))

        after_anim = pg.evaluate(HOST_JS, [[s, w] for s, w in DECOR])
        pseudo_after = pg.evaluate(DECOR_PSEUDO_JS, [[s, w] for s, w in DECOR])
        ok(
            "decor_all_stopped",
            all((after_anim.get(sel) or {}).get("name") == "none" for sel, _ in DECOR)
            and all((pseudo_after.get(sel) or {}).get("name") == "none" for sel in (".shopmap .sm-cust", ".shopmap .sm-staff")),
            "开省电后六处全 none（含两个 ::after）：" + "，".join(
                "%s=%s" % (sel, (after_anim.get(sel) or {}).get("name")) for sel, _ in DECOR
            ),
        )
        keep_after = pg.evaluate(HOST_JS, [[s, w] for s, w in KEEP])
        ok(
            "frame_anim_alive",
            (keep_after.get(".arena .arunner .fig") or {}).get("name") == "astep",
            "省电开着时 astep 仍在（%s）" % ((keep_after.get(".arena .arunner .fig") or {}).get("name")),
        )
        ok(
            "toast_anim_alive",
            "toastin" in str((keep_after.get(".toast") or {}).get("name")),
            "省电开着时 toast 进出场仍在（%s）" % ((keep_after.get(".toast") or {}).get("name")),
        )
        pg.screenshot(path=os.path.join(OUT, "01-settings-six-rows.png"))

        # 判别力：把 class 摘掉，六处必须马上回到 keyframe 名（证明是这条规则挣来的）
        back = pg.evaluate(
            """(spec) => {
              document.documentElement.classList.remove('prefs-lean');
              const host = document.getElementById('gc-probe-host');
              const out = {};
              for (const [sel] of spec) {
                const el = host.querySelector(sel);
                out[sel] = el ? getComputedStyle(el, '::after').animationName : null;
              }
              return out;
            }""",
            [[s, w] for s, w in DECOR],
        )
        ok(
            "discriminative_class_does_it",
            back.get(".shopmap .sm-cust") == "smbob" and back.get(".shopmap .sm-staff") == "smbob",
            "摘掉 class 后 ::after 回到 smbob（证明不是别的东西关的）",
        )
        pg.evaluate("() => document.documentElement.classList.add('prefs-lean')")

        # 重开还在
        pg.reload(wait_until="load")
        pg.wait_for_timeout(700)
        ok(
            "survives_reload",
            "prefs-lean" in pg.evaluate("() => document.documentElement.className"),
            "刷新后 prefs-lean 仍在（存本机）",
        )

        # 恢复默认：回到默认（不省电 + 高对比关）
        pg.click("[data-prefs]")
        pg.wait_for_timeout(250)
        pg.click('.prefmodal [data-pref="reset"]')
        pg.wait_for_timeout(200)
        cls2 = pg.evaluate("() => document.documentElement.className")
        stored2 = json.loads(pg.evaluate("() => localStorage.getItem('laoyou.prefs.v1')") or "{}")
        ok(
            "reset_returns_default",
            "prefs-lean" not in cls2 and stored2.get("lean") == "auto" and "prefs-contrast" not in cls2,
            "恢复默认后 lean=\"auto\" 且 class 已摘（lean=%s）" % stored2.get("lean"),
        )
        pg.evaluate(CLEAN_JS)
        pg.click("[data-prefs-close]")

        clean = [e for e in errors if "laoyou-api/line" not in e and "Failed to load resource" not in e]
        ok("console_clean", not clean, "控制台干净（%d 条噪声已排除）" % len(clean))
        b.close()

    # ── 经济自证：这一条曾经按「sim/ 与 data/ 一个文件都没改」判，批 HA′ 合并之后失效 ——
    # 那一批**合法地**改了 `sim/talk.ts`（回礼取句）、`sim/state.ts`（日结三格）与 `data/talk.ts`（台词池）。
    # 判据改成「经济常量指纹没变」：这才是「有没有动钱」的真判据，也不会被后批次的合法改动撞红。
    FINGERPRINT = [
        (os.path.join(ROOT, "game", "src", "data", "balance.ts"), ["queueMax: 12", "patienceScale: 1.5"]),
        (os.path.join(ROOT, "game", "src", "sim", "market.ts"), ["MARKET_CHANCE = 0.34", "MARKET_CAP = 0.35"]),
    ]
    missing: list[str] = []
    for path, wants in FINGERPRINT:
        try:
            text = read(path)
        except OSError as exc:  # pragma: no cover - 环境异常时如实记账
            missing.append("%s 读不到（%s）" % (os.path.basename(path), exc))
            continue
        for want in wants:
            if want not in text:
                missing.append("%s 里找不到 `%s`" % (os.path.basename(path), want))
    ok(
        "no_econ_change",
        not missing,
        "经济常量指纹没变（排队位 12 / 耐心 1.5 / 行情 0.34 / 上限 0.35）" if not missing else "；".join(missing),
    )

    passed = sum(1 for _, c, _ in results if c)
    for name, cond, note in results:
        print("%-28s %s  %s" % (name, "ok  " if cond else "FAIL", note))
    payload = {
        "ok": passed == len(results),
        "passed": passed,
        "total": len(results),
        "checks": [{"id": n, "ok": c, "note": t} for n, c, t in results],
        "measure": {
            "decor": [s for s, _ in DECOR],
            "keep": [s for s, _ in KEEP],
            "before": before_anim,
            "after": after_anim,
            "pseudo_before": pseudo_before,
            "pseudo_after": pseudo_after,
        },
    }
    with open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    print("\n%d / %d" % (passed, len(results)))
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    require_preview(URL)
    main()
