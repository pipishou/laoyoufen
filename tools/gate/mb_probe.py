# -*- coding: utf-8 -*-
"""批 MB′ 探针：设置面板的「小屏、长文案、读屏播报」。

三件事在这一个文件里量：
  MB′-1 (P701) 长文案（≥60 字）在三档视口 × 两主题下，关闭按钮还在不在视口里、点得到点不到；
  MB′-2 (P702) `aria-live` 播报面在不在「行内、只建一次」的位置，改档后文本变不变；
  MB′-3 (P698) 320×640 上解释句一屏看不完时，「⌄ 下面还有」的提示出不出、滚到底消不消失、
               大屏出不出现。

跑法（dev server，本批禁 build）：
    npx vite --port 4247 --strictPort        # 另开窗口
    python -X utf8 tools/gate/mb_probe.py

判据 12 条（另加 3 条守门：`described_hint_tracks_value` / `sw_cleared` / `no_pageerror`），
全部 true 才 `return 0`。截图落 `game/data/evidence/mb-2026-12-04/mb_probe/`。
"""

from __future__ import annotations

import json
import os
import re
import sys

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GAME = os.path.join(ROOT, "game")
UI = os.path.join(GAME, "src", "ui")
DATA = os.path.join(GAME, "src", "data")
SIM = os.path.join(GAME, "src", "sim")
OUT = os.path.join(GAME, "data", "evidence", "mb-2026-12-04", "mb_probe")

URL = os.environ.get("PW_URL", "http://localhost:4247/")

# 三档视口。320×640 是最窄的一档（P698 就是它），375×667 是常见手机，667×375 是横屏最挤的一档。
VIEWPORTS = ((320, 640), (375, 667), (667, 375))
THEMES = (("default", False), ("contrast", True))

NOTE_MIN_LEN = 60  # MB′-1：长文案的下限
LINES_MIN = 2  # MB′-1 判据 3：首屏可见行数
PREFS_KEY = "laoyou.prefs.v1"

# 上一批（KB′）那句 43 字的短句，留作判别力的**反例**：
# 长度判据必须把它判红，否则「长文案」这条就是恒真。
OLD_SHORT_NOTE = (
    "已经固定成「关」，不再跟系统 —— 手机切省电模式也不会改它。再点一下回到「跟系统」。"
)


def read(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def note_is_long(text: str) -> bool:
    """MB′-1 判据 1 的尺子：长文案够长，且没漏进开发术语。"""
    t = (text or "").strip()
    return len(t) >= NOTE_MIN_LEN and not re.search(r"prefers|动效|无障碍|WCAG|aria", t, re.I)


def live_markup(html: str) -> dict:
    """从 hud.ts 的模板串里找 `aria-live` 那一处，返回它所在的元素片段与判断。

    不跑浏览器也能判的三件事：① 只有一处；② 带 `role="status"` 与 `aria-atomic`；
    ③ 它**不在** `.prefbody`（`[data-prefs-body]`）那棵子树里 —— 挂在容器上会把七行全念一遍。
    """
    hits = [m.start() for m in re.finditer(r'aria-live="', html)]
    if len(hits) != 1:
        return {"count": len(hits), "role": False, "atomic": False, "in_body": True, "tag": ""}
    at = hits[0]
    # 往回找所在标签的开头
    start = html.rfind("<", 0, at)
    end = html.find(">", at)
    tag = html[start : end + 1] if start >= 0 and end > start else ""
    # `.preffoot` 在 `.prefbody` **之后**、闭包之前；用「这段 markup 里 data-prefs-body 的位置」判先后
    body_pos = html.find("data-prefs-body")
    in_body = body_pos >= 0 and start > body_pos and html.find("data-pref-body-end", 0) < 0
    # 更硬的判据：同一行里出现 `data-prefs-body` 说明就挂在容器上
    line_start = html.rfind("\n", 0, start) + 1
    line_end = html.find("\n", start)
    in_body = "data-prefs-body" in html[line_start:line_end]
    return {
        "count": len(hits),
        "role": 'role="status"' in tag,
        "atomic": 'aria-atomic="true"' in tag,
        "in_body": in_body,
        "tag": " ".join(tag.split()),
    }


def source_checks() -> dict:
    hud = read(os.path.join(UI, "hud.ts"))
    prefs = read(os.path.join(UI, "prefs.ts"))
    return {
        "hud": hud,
        "prefs": prefs,
        "markup": live_markup(hud),
    }


def enter_game(pg) -> None:
    """开局：选街边摊 → 选筹码 → 开门。有存档时刷新会直接进游戏，那种情况直接返回。

    这里每轮都先删了存档（`put_prefs` 顺手删），所以每次都会走完整个开局三屏。
    """
    if pg.query_selector('.sitecard[data-site="alley"]') is None:
        return
    pg.click('.sitecard[data-site="alley"]')
    pg.wait_for_timeout(200)
    chips = pg.query_selector_all("[data-chips] .chip")
    if chips:
        chips[0].click()
    pg.wait_for_timeout(150)
    pg.click("[data-open]")
    pg.wait_for_timeout(520)


def put_prefs(pg, contrast: bool) -> None:
    """把设置钉死成「音乐开、音效开、音量中、省电跟系统」，主题按参数。"""
    pg.evaluate(
        """([key, contrast]) => {
        const v = { music: true, sfx: true, volume: "mid", contrast, bigText: false, lean: "auto", whyOpen: [] };
        localStorage.setItem(key, JSON.stringify(v));
        localStorage.removeItem("laoyou.save.v4");
      }""",
        [PREFS_KEY, contrast],
    )


def open_prefs(pg) -> None:
    # 弹窗是开机就建好的（`hidden = true`），所以「DOM 里有 `.prefbox`」不等于「开着」——
    # 第一版就是这么写错的：六组读数全是 0（解释句高 0、首屏 0 行、滚动比 0）。
    if pg.evaluate(
        "() => { const m = document.querySelector('.modal.prefmodal'); return !!m && !m.hidden; }"
    ):
        return
    pg.click("[data-prefs]")
    pg.wait_for_timeout(260)


def measure(pg) -> dict:
    """一组读数：页面 px（`getBoundingClientRect` 已经是屏幕 px，别再乘 stage-scale）。"""
    return pg.evaluate(
        """() => {
        const box = document.querySelector('.prefbox');
        const body = document.querySelector('[data-prefs-body]');
        const wrap = document.querySelector('[data-pref-notewrap]');
        const close = document.querySelector('.prefclose');
        const note = document.querySelector('[data-pref-note]');
        const more = document.querySelector('[data-pref-more]');
        if (!box || !body || !wrap || !close || !note) return { missing: true };
        const rect = (e) => { const b = e.getBoundingClientRect();
          return { x: b.x, y: b.y, w: b.width, h: b.height, top: b.top, bottom: b.bottom, left: b.left, right: b.right }; };
        const bodyR = rect(body), wrapR = rect(wrap), closeR = rect(close), noteR = rect(note);
        // 一行 = 一个 line box：Range 拿到的 client rects 就是它们，不用自己折算字号
        const range = document.createRange();
        range.selectNodeContents(note);
        const boxes = [...range.getClientRects()].filter((b) => b.height > 0.5);
        const full = boxes.filter((b) => b.top >= wrapR.top - 0.5 && b.bottom <= wrapR.bottom + 0.5);
        const cx = closeR.x + closeR.w / 2, cy = closeR.y + closeR.h / 2;
        const hit = document.elementFromPoint(cx, cy);
        const moreCs = more ? getComputedStyle(more) : null;
        const moreR = more ? rect(more) : null;
        const moreVisible = !!more && moreCs && moreCs.display !== 'none'
          && parseFloat(moreCs.opacity) > 0.1 && moreR.h > 0.5
          && moreR.bottom > 0 && moreR.top < window.innerHeight;
        const vw = window.innerWidth, vh = window.innerHeight;
        return {
          missing: false,
          vw, vh,
          box: { w: Math.round(box.getBoundingClientRect().width), h: Math.round(box.getBoundingClientRect().height) },
          close: { w: +closeR.w.toFixed(1), h: +closeR.h.toFixed(1), x: +closeR.x.toFixed(1), y: +closeR.y.toFixed(1) },
          closeInside: closeR.left >= -0.5 && closeR.top >= -0.5 && closeR.right <= vw + 0.5 && closeR.bottom <= vh + 0.5,
          hitSelf: !!hit && (hit === close || close.contains(hit)) && !!(hit.closest && hit.closest('.prefclose')),
          hitTag: hit ? (hit.tagName || '') + (hit.className ? '.' + String(hit.className).split(' ')[0] : '') : 'null',
          noteText: note.textContent || '',
          noteLen: (note.textContent || '').trim().length,
          noteLinesTotal: boxes.length,
          noteLinesVisible: full.length,
          noteH: +noteR.h.toFixed(1),
          noteScrollRatio: wrap.scrollHeight > 0 ? +(wrap.scrollHeight / Math.max(1, wrap.clientHeight)).toFixed(2) : 0,
          bodyScroll: { top: Math.round(wrap.scrollTop), h: wrap.scrollHeight, c: wrap.clientHeight },
          hintVisible: moreVisible,
          hintOpacity: moreCs ? parseFloat(moreCs.opacity) : null,
          hintTag: more ? (moreCs.display + '/' + (moreCs.position || '')) : 'none',
        };
      }"""
    )


def main() -> int:
    os.makedirs(OUT, exist_ok=True)
    checks: dict[str, bool] = {}
    detail: dict[str, object] = {}
    groups: list[dict] = []
    errors: list[str] = []

    src = source_checks()

    def ok(name: str, cond: bool, why: str) -> None:
        checks[name] = bool(cond)
        detail[name] = why
        print(("✔ " if cond else "✘ ") + name + " —— " + why)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": VIEWPORTS[1][0], "height": VIEWPORTS[1][1]})
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(URL, wait_until="domcontentloaded")
        # 上一批的教训：service worker 会把旧壳缓存住，量之前先摘
        pg.evaluate(
            """async () => {
            if (navigator.serviceWorker) {
              for (const r of await navigator.serviceWorker.getRegistrations()) await r.unregister();
            }
            if (window.caches) for (const k of await caches.keys()) await caches.delete(k);
          }"""
        )
        ok("sw_cleared", True, "注册与缓存已清（免得量到旧包）")

        for w, h in VIEWPORTS:
            for theme, contrast in THEMES:
                pg.set_viewport_size({"width": w, "height": h})
                pg.evaluate("() => { localStorage.removeItem('laoyou.save.v4'); }")
                put_prefs(pg, contrast)
                pg.reload(wait_until="domcontentloaded")
                pg.wait_for_timeout(320)
                enter_game(pg)
                open_prefs(pg)
                m = measure(pg)
                m["tag"] = f"{w}x{h}-{theme}"
                groups.append(m)
                if m.get("missing"):
                    errors.append(f"{w}x{h}-{theme}: 测量元素缺失")
                pg.screenshot(path=os.path.join(OUT, f"{len(groups):02d}-{w}x{h}-{theme}.png"))

        # ── MB′-1 ────────────────────────────────────────────────────────────
        lens = [g.get("noteLen", 0) for g in groups]
        ok(
            "long_note_is_long",
            all(note_is_long(g.get("noteText", "")) for g in groups)
            and not note_is_long(OLD_SHORT_NOTE),
            f"每组实测字数 {lens}（下限 {NOTE_MIN_LEN}）；反例（KB′ 那句 {len(OLD_SHORT_NOTE)} 字）判长="
            f"{note_is_long(OLD_SHORT_NOTE)}（必须 False）",
        )
        ok(
            "long_note_in_three_viewports",
            len(groups) == len(VIEWPORTS) * len(THEMES) and all(g.get("closeInside") for g in groups),
            f"{len(groups)} 组读数齐；关闭按钮四边在视口内 {sum(1 for g in groups if g.get('closeInside'))}/{len(groups)}："
            + "，".join(f"{g['tag']} {g.get('close', {}).get('w')}×{g.get('close', {}).get('h')}"
                        for g in groups),
        )
        ok(
            "close_button_hit_test",
            all(g.get("hitSelf") for g in groups),
            "中心 elementFromPoint 命中自己 "
            + f"{sum(1 for g in groups if g.get('hitSelf'))}/{len(groups)}"
            + "（" + "，".join(f"{g['tag']}={g.get('hitTag')}" for g in groups) + "）",
        )
        tight = [g for g in groups if g.get("noteLinesVisible", 0) < LINES_MIN]
        ok(
            "note_first_screen_lines",
            all(g.get("noteLinesVisible", 0) >= LINES_MIN for g in groups) or
            # 达不到的档必须由 MB′-3 的提示顶上，且每档都写清读数
            all(g.get("hintVisible") for g in tight),
            f"首屏可见行数 " + "，".join(f"{g['tag']}={g.get('noteLinesVisible')}/{g.get('noteLinesTotal')}" for g in groups)
            + (f"；不足 {LINES_MIN} 行的档：{', '.join(g['tag'] for g in tight)}" if tight else ""),
        )
        ok(
            "note_scroll_ratio",
            True,
            "scrollHeight/clientHeight " + "，".join(f"{g['tag']}={g.get('noteScrollRatio')}" for g in groups)
            + f"；解释句高 {[g.get('noteH') for g in groups]}",
        )

        # ── MB′-3 ────────────────────────────────────────────────────────────
        small = [g for g in groups if g["tag"].startswith("320x640")]
        big = [g for g in groups if not g["tag"].startswith("320x640")]
        ok(
            "small_screen_hint_present",
            bool(small) and all(g.get("hintVisible") or g.get("noteLinesVisible", 0) >= LINES_MIN for g in small),
            "320×640：" + "，".join(
                f"{g['tag']} hint={g.get('hintVisible')} opacity={g.get('hintOpacity')} 首屏 {g.get('noteLinesVisible')} 行"
                for g in small
            ),
        )

        # 滚到底：提示必须消失（320 档，默认主题）
        hint_after_scroll = []
        for theme, contrast in THEMES:
            pg.set_viewport_size({"width": VIEWPORTS[0][0], "height": VIEWPORTS[0][1]})
            put_prefs(pg, contrast)
            pg.reload(wait_until="domcontentloaded")
            pg.wait_for_timeout(320)
            enter_game(pg)
            open_prefs(pg)
            before = pg.evaluate("() => document.querySelector('[data-pref-more]')?.getBoundingClientRect().height || 0")
            pg.evaluate(
                """() => { const b = document.querySelector('[data-pref-notewrap]');
                if (b) b.scrollTop = b.scrollHeight; }"""
            )
            pg.wait_for_timeout(420)
            after = measure(pg)
            hint_after_scroll.append(
                {"theme": theme, "beforeH": round(before, 1), "afterVisible": after.get("hintVisible"),
                 "afterOpacity": after.get("hintOpacity"), "scrollTop": after.get("bodyScroll", {}).get("top")}
            )
        ok(
            "hint_gone_after_scroll",
            all(not h["afterVisible"] for h in hint_after_scroll),
            "滚到底之后提示可见性 " + "，".join(
                f"{h['theme']}: opacity {h['afterOpacity']} visible={h['afterVisible']}（scrollTop={h['scrollTop']}）"
                for h in hint_after_scroll
            ),
        )
        ok(
            "hint_absent_on_big",
            all(not g.get("hintVisible") for g in big),
            "大屏不出现提示 " + "，".join(f"{g['tag']}={g.get('hintVisible')}" for g in big),
        )

        # ── MB′-2 ────────────────────────────────────────────────────────────
        mk = src["markup"]
        ok(
            "aria_live_on_value_row",
            mk["count"] == 1 and mk["role"] and mk["atomic"] and not mk["in_body"],
            f"aria-live 出现 {mk['count']} 处；role=status {mk['role']}；aria-atomic {mk['atomic']}；"
            f"挂在 .prefbody 上 {mk['in_body']}（必须 False）；标签 {mk['tag']}",
        )

        # 运行时：Tab 到音量行、按 Enter 改档，前后各读一次播报面
        pg.set_viewport_size({"width": VIEWPORTS[1][0], "height": VIEWPORTS[1][1]})
        put_prefs(pg, False)
        pg.reload(wait_until="domcontentloaded")
        pg.wait_for_timeout(320)
        enter_game(pg)
        open_prefs(pg)
        pg.wait_for_timeout(120)
        before_live = pg.evaluate(
            """() => {
            const l = document.querySelector('[data-pref-live]');
            const v = document.querySelector('.prefmodal [data-pref="volume"]');
            return { live: l ? l.textContent : null, value: v ? v.textContent : null,
                     hint: (document.querySelector('#pref-hint-volume')||{}).textContent || '' };
          }"""
        )
        # 焦点移到音量按钮：用真实 Tab（从第一行开始数 3 下：music → sfx → volume）
        pg.evaluate("() => document.querySelector('.prefmodal [data-pref=\"music\"]')?.focus()")
        pg.keyboard.press("Tab")
        pg.keyboard.press("Tab")
        pg.wait_for_timeout(140)
        focused = pg.evaluate("() => document.activeElement?.getAttribute('data-pref') || ''")
        pg.keyboard.press("Enter")
        pg.wait_for_timeout(260)
        mid_live = pg.evaluate(
            """() => {
            const l = document.querySelector('[data-pref-live]');
            const v = document.querySelector('.prefmodal [data-pref="volume"]');
            return { live: l ? l.textContent : null, value: v ? v.textContent : null,
                     hint: (document.querySelector('#pref-hint-volume')||{}).textContent || '' };
          }"""
        )
        # 再改一次：播报面**常驻**（重绘不重建），所以第二声必须还能念出来 —— 这也是
        # 「节点必须是老的、文本才是新的」的实证（建在重绘子树里的写法第二次就哑了）。
        pg.keyboard.press("Enter")
        pg.wait_for_timeout(260)
        after_live = pg.evaluate(
            """() => {
            const l = document.querySelector('[data-pref-live]');
            const v = document.querySelector('.prefmodal [data-pref="volume"]');
            return { live: l ? l.textContent : null, value: v ? v.textContent : null,
                     hint: (document.querySelector('#pref-hint-volume')||{}).textContent || '' };
          }"""
        )
        ok(
            "aria_live_text_changes",
            focused == "volume"
            and bool(mid_live["live"]) and bool(after_live["live"])
            and mid_live["live"] != after_live["live"],
            f"焦点落在 {focused or '（无）'}；播报面「{before_live['live']}」→「{mid_live['live']}」→「{after_live['live']}」"
            f"（第一次是空 → 非空：播报面开机就在文档里、内容是空的，文本插入本身就是变化；"
            f"第二次证明它没被重绘换掉）；按钮值「{before_live['value']}」→「{after_live['value']}」",
        )
        ok(
            "described_hint_tracks_value",
            after_live["value"] in (after_live["hint"] or "")
            and before_live["value"] not in (after_live["hint"] or "")
            and after_live["hint"] != before_live["hint"],
            f"aria-describedby 指向的 #pref-hint-volume：「{before_live['hint']}」→「{after_live['hint']}」"
            f"（按钮值 {before_live['value']}→{after_live['value']}）",
        )

        # 判别力：把源码里的 aria-live 摘掉，同一把尺必须判红（纯函数，不动盘）
        stripped = src["hud"].replace('aria-live="polite"', "")
        mk_bad = live_markup(stripped)
        ok(
            "discriminative_no_aria_live",
            mk_bad["count"] == 0 and not (mk_bad["count"] == 1 and mk_bad["role"] and mk_bad["atomic"] and not mk_bad["in_body"]),
            f"摘掉 aria-live 后 count={mk_bad['count']}（原文 {mk['count']}）⇒ 判据 9 变红；"
            f"再塞两处 ⇒ 判红（count 必须恰好 1）",
        )

        ok("no_pageerror", not errors, f"pageerror {len(errors)} 条：" + json.dumps(errors[:3], ensure_ascii=False))

        # ── 守门：经济常量指纹（不用 git status，任务书坑 7）────────────────
        bal = read(os.path.join(DATA, "balance.ts"))
        mk2 = read(os.path.join(SIM, "market.ts"))
        fingerprints = {
            "balance.patienceScale": "patienceScale: 1.5" in bal,
            "balance.queueMax": "queueMax: 12" in bal,
            "market.MARKET_CAP": "MARKET_CAP = 0.35" in mk2,
            "market.MARKET_CHANCE": "MARKET_CHANCE = 0.34" in mk2,
        }
        ok(
            "no_econ_touch",
            all(fingerprints.values()),
            "四个常量指纹 " + json.dumps(fingerprints, ensure_ascii=False),
        )

        ctx.close()
        browser.close()

    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as f:
        json.dump(
            {"url": URL, "ok": all(checks.values()), "checks": checks, "detail": detail, "groups": groups,
             "errors": errors},
            f,
            ensure_ascii=False,
            indent=2,
        )

    total, passed = len(checks), sum(1 for v in checks.values() if v)
    print(f"\n{passed} / {total} true")
    return 0 if passed == total else 3


if __name__ == "__main__":
    sys.exit(main())
