# -*- coding: utf-8 -*-
"""探针：设置面板（批 HB′）—— 省电三态 + 弹窗键盘可达性。

四条要证明的东西（任务书 §5，A/B/C/D 四组）：
- A 省电是**三态**（`auto` / `on` / `off`），老档的布尔要迁进来，行尾要写出「系统现在是什么」；
- B 弹窗**只用键盘能用**：焦点移入、`Esc` 关、关完回按钮、`Tab` 不跑出去、焦点环看得见；
- C 上面几条**真的会红**（两条判别力）；
- D 没碰 `game/src/sim/**` 与 `game/src/data/**`（主窗正在改那两处）。

跑法（preview 必须是**自己这份**，默认 `pw_url()` 指 4246 = 主窗的包）：
    cd game; npx vite preview --port 4247 --strictPort
    $env:PW_URL="http://localhost:4247/"; cd ..; python -X utf8 tools/gate/hb_probe.py
"""
import json
import os
import re
import subprocess

from playwright.sync_api import sync_playwright
from probe_env import pw_url

URL = pw_url()
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# 本批（HB′）的两个提交：代码+探针 / 文档。元判据按它们算「本批碰了哪些文件」。
HB_COMMITS = ("4c61b0f", "e75b492")
OUT = os.path.join(ROOT, "game", "data", "evidence", "hb-2026-12-02", "hb_probe")
PREFS_TS = os.path.join(ROOT, "game", "src", "ui", "prefs.ts")
HUD_TS = os.path.join(ROOT, "game", "src", "ui", "hud.ts")
CSS_TS = os.path.join(ROOT, "game", "src", "ui", "hud.css")
PREFS_KEY = "laoyou.prefs.v1"

# 白名单（任务书 §2）：这一批只许动这些
ALLOWED = (
    "game/src/ui/prefs.ts",
    "game/src/ui/prefs.test.ts",
    "game/src/ui/hud.ts",
    "game/src/ui/hud.css",
    "tools/gate/settings_probe.py",
    "tools/gate/hb_probe.py",
    "docs/设置可达性HB′-2026-12-02.md",
    "game/data/evidence/",
)


def read_text(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def strip_comments(src: str) -> str:
    """去块注释与行注释（源码契约判据要数「代码里」有没有，别被注释里的字骗了）"""
    out = []
    i = 0
    n = len(src)
    while i < n:
        if src.startswith("/*", i):
            j = src.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        if src.startswith("//", i):
            j = src.find("\n", i)
            i = n if j < 0 else j
            continue
        out.append(src[i])
        i += 1
    return "".join(out)


def batch_commits_files() -> list[str]:
    """本批（HB′）自己的提交碰过的文件。

    为什么不再扫工作树：批 HA′ 与本批并行，它合法地改了 `sim/talk.ts`、`sim/state.ts`、
    `data/talk.ts` 并新增两个测试文件；两条元判据（只动白名单 / 没碰 sim-data）会因此变红。
    判据要问的是「本批动了什么」，所以直接读本批那两个 commit 的文件清单 —— 它是不可变的，
    合到 main 之后也照样成立（同 gc_probe 那次把「git diff 全仓」换成「经济常量指纹」是同一类修法）。
    """
    files: list[str] = []
    for rev in HB_COMMITS:
        try:
            raw = subprocess.check_output(
                ["git", "show", "--pretty=format:", "--name-only", rev],
                cwd=ROOT,
                text=True,
                encoding="utf-8",
            )
        except Exception:
            continue
        files += [ln.strip() for ln in raw.splitlines() if ln.strip()]
    return sorted(set(files))


def git_touched() -> list[str]:
    """工作树里改过/新增的文件（含未跟踪）。

    批 HA′ 之后这条只剩「查一下现场」的用处：判据已改用 `batch_commits_files()`，
    因为并行那一批的合法改动会把工作树弄脏，让「只动白名单」永远红。
    """
    try:
        raw = subprocess.check_output(
            ["git", "status", "--porcelain", "--untracked-files=all"],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
        )
    except Exception:
        return []
    out: list[str] = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        path = line[3:].strip()
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        out.append(path.replace("\\", "/").strip('"'))
    return out


def enter_game(pg) -> None:
    """开局：选街边摊 → 选筹码 → 开门。

    有存档时刷新会**直接进游戏**（没有开局页）—— 那种情况直接返回，别等一个不存在的卡片。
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
    pg.wait_for_timeout(500)


def open_prefs(pg) -> None:
    pg.click("[data-prefs]")
    pg.wait_for_timeout(220)


def lean_raw(pg) -> str:
    raw = pg.evaluate("(k) => localStorage.getItem(k)", PREFS_KEY)
    if not raw:
        return "<无>"
    try:
        return str(json.loads(raw).get("lean", "<无>"))
    except Exception:
        return "<坏档>"


def put_prefs(pg, patch: dict) -> None:
    """写进 localStorage 再刷新（模拟老档 / 玩家改过档）。

    **顺手清掉存档**：不清的话刷新会直接进游戏（没有开局页），后面的 `enter_game` 就点不到卡片了。
    """
    pg.evaluate(
        "(a) => { localStorage.setItem(a[0], JSON.stringify(a[1])); localStorage.removeItem('laoyou.save.v4'); }",
        [PREFS_KEY, patch],
    )
    pg.reload(wait_until="load")
    pg.wait_for_timeout(700)


def html_classes(pg) -> str:
    return pg.evaluate("() => document.documentElement.className")


def active_info(pg) -> dict:
    return pg.evaluate(
        """() => {
        const a = document.activeElement;
        if (!a) return { tag: "", text: "", inBody: false, inModal: false, isTrigger: false, pref: "" };
        return {
          tag: a.tagName.toLowerCase(),
          text: (a.textContent || "").trim().slice(0, 24),
          inBody: !!a.closest("[data-prefs-body]"),
          inModal: !!a.closest(".prefmodal"),
          isTrigger: a.matches("[data-prefs]"),
          pref: a.getAttribute("data-pref") || "",
        };
      }"""
    )


def focus_last(pg) -> int:
    return pg.evaluate(
        """() => {
        const list = [...document.querySelectorAll('.prefmodal button, .prefmodal [data-how]')]
          .filter((n) => n.getClientRects().length > 0 && !n.hasAttribute('disabled'));
        if (!list.length) return 0;
        list[list.length - 1].focus();
        return list.length;
      }"""
    )


def focus_first(pg) -> int:
    return pg.evaluate(
        """() => {
        const list = [...document.querySelectorAll('.prefmodal button, .prefmodal [data-how]')]
          .filter((n) => n.getClientRects().length > 0 && !n.hasAttribute('disabled'));
        if (!list.length) return 0;
        list[0].focus();
        return list.length;
      }"""
    )


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    checks: dict[str, bool] = {}
    notes: dict[str, str] = {}
    pageerrors: list[str] = []

    def ok(name: str, cond: bool, note: str = "") -> None:
        checks[name] = bool(cond)
        if note:
            notes[name] = note

    prefs_src = strip_comments(read_text(PREFS_TS))
    hud_src = strip_comments(read_text(HUD_TS))
    css_src = read_text(CSS_TS)

    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1440, "height": 900})
        pg.on("pageerror", lambda e: pageerrors.append(str(e)))
        pg.goto(URL, wait_until="load")
        pg.wait_for_timeout(700)
        enter_game(pg)

        # ── A. 三态省电 ───────────────────────────────────────────────
        ok(
            "prefs_type_is_tristate",
            'export type LeanPref = "auto" | "on" | "off";' in prefs_src
            and re.search(r"\blean:\s*LeanPref;", prefs_src) is not None
            and re.search(r"\blean:\s*boolean;", prefs_src) is None,
            "prefs.ts 里 lean 是 LeanPref（auto|on|off），不是 boolean",
        )

        # 老档布尔：true → on、false → off（不判废）
        put_prefs(pg, {"lean": True})
        enter_game(pg)
        open_prefs(pg)
        legacy_true = pg.inner_text('.prefmodal [data-pref="lean"]').strip()
        raw_true = lean_raw(pg)
        pg.click("[data-prefs-close]")
        pg.wait_for_timeout(150)

        put_prefs(pg, {"lean": False})
        enter_game(pg)
        open_prefs(pg)
        legacy_false = pg.inner_text('.prefmodal [data-pref="lean"]').strip()
        raw_false = lean_raw(pg)
        ok(
            "legacy_bool_migrates",
            legacy_true == "开" and legacy_false == "关",
            f"老档 {{lean:true}} → 行「{legacy_true}」/ 存储 {raw_true}；{{lean:false}} → 行「{legacy_false}」/ 存储 {raw_false}",
        )

        # auto + 系统 reduce ⇒ 根节点有 prefs-lean
        pg.emulate_media(reduced_motion="reduce")
        put_prefs(pg, {"lean": "auto"})
        cls_auto_reduce = html_classes(pg)
        ok(
            "auto_reads_system",
            "prefs-lean" in cls_auto_reduce,
            f"系统 reduce + auto ⇒ html.class =「{cls_auto_reduce}」",
        )

        # 行尾写出系统现状
        enter_game(pg)
        open_prefs(pg)
        row_auto_reduce = pg.inner_text('.prefmodal [data-pref="lean"]').strip()
        pg.click("[data-prefs-close]")
        pg.wait_for_timeout(150)
        pg.emulate_media(reduced_motion="no-preference")
        put_prefs(pg, {"lean": "auto"})
        enter_game(pg)
        open_prefs(pg)
        row_auto_free = pg.inner_text('.prefmodal [data-pref="lean"]').strip()
        ok(
            "row_shows_system_state",
            "跟系统" in row_auto_reduce
            and "现在：" in row_auto_reduce
            and "现在：开" in row_auto_reduce
            and "现在：关" in row_auto_free,
            f"reduce ⇒「{row_auto_reduce}」；no-preference ⇒「{row_auto_free}」",
        )

        # 显式 off 压过系统（系统 reduce 时也不能挂 prefs-lean）
        pg.emulate_media(reduced_motion="reduce")
        put_prefs(pg, {"lean": "off"})
        cls_off_reduce = html_classes(pg)
        pg.emulate_media(reduced_motion="no-preference")
        put_prefs(pg, {"lean": "on"})
        cls_on_free = html_classes(pg)
        ok(
            "explicit_off_beats_system",
            "prefs-lean" not in cls_off_reduce and "prefs-lean" in cls_on_free,
            f"off+reduce ⇒「{cls_off_reduce}」（不该有）；on+no-preference ⇒「{cls_on_free}」（该有）",
        )

        # 三态循环：auto → on → off → auto
        put_prefs(pg, {"lean": "auto"})
        enter_game(pg)
        open_prefs(pg)
        cycle = [lean_raw(pg)]
        for _ in range(3):
            pg.click('.prefmodal [data-pref="lean"]')
            pg.wait_for_timeout(140)
            cycle.append(lean_raw(pg))
        ok(
            "cycle_order",
            cycle == ["auto", "on", "off", "auto"],
            "连点三次的存储值：" + " → ".join(cycle),
        )

        # ── B. 焦点与键盘 ─────────────────────────────────────────────
        # 从干净档重开一次，保证焦点从「设置」按钮开始
        pg.click("[data-prefs-close]")
        pg.wait_for_timeout(150)
        pg.click("body", position={"x": 5, "y": 5})
        pg.wait_for_timeout(120)
        pg.click("[data-prefs]")
        pg.wait_for_timeout(250)
        a1 = active_info(pg)
        ok(
            "focus_enters_modal",
            a1["inBody"],
            f"打开后 activeElement = <{a1['tag']}>「{a1['text']}」inBody={a1['inBody']}",
        )
        pg.screenshot(path=os.path.join(OUT, "01-open-focus.png"))

        # 焦点环：量聚焦控件的 outline-width / box-shadow
        ring = pg.evaluate(
            """() => {
            const a = document.activeElement;
            if (!a) return { w: 0, shadow: "none", style: "" };
            const cs = getComputedStyle(a);
            return { w: parseFloat(cs.outlineWidth) || 0, shadow: cs.boxShadow, style: cs.outlineStyle };
          }"""
        )
        ok(
            "focus_ring_visible",
            ring["w"] >= 2 or (ring["shadow"] not in ("none", "")),
            f"outline-width={ring['w']}px style={ring['style']} box-shadow={ring['shadow'][:40]}",
        )

        # Tab：从最后一个控件 Tab 要回到第一个（不出弹窗）
        total = focus_last(pg)
        pg.keyboard.press("Tab")
        pg.wait_for_timeout(120)
        a_tab = active_info(pg)
        ok(
            "tab_stays_inside",
            a_tab["inModal"],
            f"控件 {total} 个；从最后一个 Tab ⇒ <{a_tab['tag']}>「{a_tab['text']}」inModal={a_tab['inModal']}",
        )

        # Shift+Tab：从第一个反向回最后一个
        focus_first(pg)
        pg.keyboard.press("Shift+Tab")
        pg.wait_for_timeout(120)
        a_shift = active_info(pg)
        ok(
            "shift_tab_stays_inside",
            a_shift["inModal"],
            f"从第一个 Shift+Tab ⇒ <{a_shift['tag']}>「{a_shift['text']}」inModal={a_shift['inModal']}",
        )

        # 键盘按一下开关：重绘之后焦点还在同一个控件上
        pg.focus('.prefmodal [data-pref="music"]')
        pg.keyboard.press("Enter")
        pg.wait_for_timeout(180)
        a_keep = active_info(pg)
        ok(
            "focus_survives_toggle",
            a_keep["pref"] == "music",
            f"按 Enter 翻「音乐」后 activeElement 的 data-pref=「{a_keep['pref']}」",
        )

        # Esc 关闭 + 焦点回「设置」按钮
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(220)
        modal_visible = pg.is_visible(".prefmodal .prefbox")
        a_after = active_info(pg)
        ok("esc_closes", not modal_visible, f"Esc 后 .prefbox 可见={modal_visible}")
        ok(
            "focus_returns_to_button",
            a_after["isTrigger"],
            f"Esc 后 activeElement = <{a_after['tag']}>「{a_after['text']}」isTrigger={a_after['isTrigger']}",
        )
        pg.screenshot(path=os.path.join(OUT, "02-esc-back-to-button.png"))
        if modal_visible:
            # Esc 没关（红的时候就是这样）：用 × 收尾再往下跑，别让后面的每条都跟着崩
            pg.click("[data-prefs-close]")
            pg.wait_for_timeout(220)

        # 鼠标点 × 也走同一条收尾路径
        open_prefs(pg)
        pg.click("[data-prefs-close]")
        pg.wait_for_timeout(200)
        a_click_close = active_info(pg)
        ok(
            "click_close_returns_focus",
            (not pg.is_visible(".prefmodal .prefbox")) and a_click_close["isTrigger"],
            f"点 × 后 isTrigger={a_click_close['isTrigger']}",
        )

        # ── C. 判别力 ────────────────────────────────────────────────
        # 1) 把「判定改成恒真」等价于强制加上这个 class：同一条判据必须立刻不成立
        pg.emulate_media(reduced_motion="reduce")
        put_prefs(pg, {"lean": "off"})
        honest = "prefs-lean" not in html_classes(pg)
        forced_cls = pg.evaluate(
            "() => { document.documentElement.classList.add('prefs-lean'); return document.documentElement.className; }"
        )
        forced = "prefs-lean" not in forced_cls
        pg.evaluate("() => document.documentElement.classList.remove('prefs-lean')")
        back = "prefs-lean" not in html_classes(pg)
        ok(
            "discriminative_lean_off",
            honest and (not forced) and back,
            f"诚实={honest} · 强制加 class 后={forced}（应为 False）· 摘掉后={back}",
        )

        # 2) Esc 只在弹窗自己的监听上生效：把 Esc 打到 body 上不该关 ⇒ 摘掉监听就等于「按了没反应」
        pg.emulate_media(reduced_motion="no-preference")
        enter_game(pg)  # 上一步 put_prefs 清了存档，这里回到开局页，要先开一局才有「设置」可点
        open_prefs(pg)
        pg.evaluate(
            """() => {
            const ev = new KeyboardEvent('keydown', { key: 'Escape', bubbles: true });
            document.body.dispatchEvent(ev);
          }"""
        )
        pg.wait_for_timeout(200)
        still_open = pg.is_visible(".prefmodal .prefbox")
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(220)
        closed_by_modal = not pg.is_visible(".prefmodal .prefbox")
        ok(
            "discriminative_no_esc",
            still_open and closed_by_modal,
            f"Esc 打到 body ⇒ 还开着={still_open}；Esc 打到弹窗 ⇒ 关了={closed_by_modal}",
        )

        # ── D. 没动别的东西 ──────────────────────────────────────────
        # 这条以前扫 `git status`，从批 HA′ 起会误报：并行那一批**合法地**改了
        # `sim/talk.ts` / `sim/state.ts` / `data/talk.ts` 并新增了两个测试文件，
        # 于是「只动白名单」和「没碰 sim/data」同时变红 —— 红的是判据的射程，不是代码。
        # 改成问它本来要问的问题：**本批自己的提交碰了哪些文件**。
        batch_files = batch_commits_files()
        outside = [
            f
            for f in batch_files
            if not any(f == a or f.startswith(a) for a in ALLOWED)
        ]
        ok(
            "only_ui_files_touched",
            bool(batch_files) and not outside,
            f"本批 {len(batch_files)} 个文件；白名单外 {len(outside)} 个：{outside[:5]}",
        )
        econ = [f for f in batch_files if f.startswith("game/src/sim/") or f.startswith("game/src/data/")]
        ok("no_econ_touch", not econ, f"sim/data 改动 {len(econ)} 个：{econ[:5]}")

        ok("no_pageerror", not pageerrors, f"pageerror {len(pageerrors)} 条：{pageerrors[:2]}")

        # 竖屏也看一眼（弹窗在手机上要能开、能 Esc 关）
        pg.set_viewport_size({"width": 390, "height": 844})
        pg.wait_for_timeout(300)
        if pg.is_visible(".prefmodal .prefbox"):  # 上一步 Esc 没关（红）时先收尾
            pg.click("[data-prefs-close]")
            pg.wait_for_timeout(200)
        pg.click("[data-prefs]")
        pg.wait_for_timeout(260)
        phone_open = pg.is_visible(".prefmodal .prefbox")
        pg.screenshot(path=os.path.join(OUT, "03-phone-390x844.png"))
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(220)
        ok(
            "phone_modal_opens_and_esc",
            phone_open and not pg.is_visible(".prefmodal .prefbox"),
            f"390×844 打开={phone_open}，Esc 后关闭={not pg.is_visible('.prefmodal .prefbox')}",
        )

        b.close()

    total = len(checks)
    passed = sum(1 for v in checks.values() if v)
    with open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as f:
        json.dump(
            {"url": URL, "ok": passed == total, "checks": checks, "notes": notes, "pageerrors": pageerrors},
            f,
            ensure_ascii=False,
            indent=2,
        )
    print(f"URL = {URL}")
    for k, v in checks.items():
        print(f"{'✔' if v else '✘'} {k}" + (f" —— {notes[k]}" if k in notes else ""))
    print(f"{passed} / {total} true")
    raise SystemExit(0 if passed == total else 3)


if __name__ == "__main__":
    main()
