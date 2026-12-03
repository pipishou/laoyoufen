# -*- coding: utf-8 -*-
"""探针：设置面板的**源码契约 + 键盘与焦点 + 判别力**（批 HB′ 建，批 KB′ 划清职责）。

## 我管什么（批 KB′，解 P666）
- 源码契约：`lean` 是三态类型、坏值/老档怎么归一、循环顺序写在哪；
- 键盘与焦点：打开后焦点进弹窗、`Tab`/`Shift+Tab` 不跑出去、翻面后焦点不丢、`Esc` 关、关完回按钮；
- 判别力：上面几条**真的会红**（强制加 class / 把 Esc 打到 body 上）。

## 我不管什么
- **存下来的值对不对**（点了开关 localStorage 变没变、重开还在不在、恢复默认、大字真的变大、
  高对比色板真的换了、存档版本没被带跑）—— 那些归 `settings_probe.py`（运行时交互契约）。
- **画出来的东西够不够大、够不够看得见**（关闭按钮 ≥44 屏幕像素、焦点环对比度、解释句在不在）
  —— 归 `kb_probe.py`。
三条线不重叠：这里只回答「代码写对没有」与「键盘走不走得通」。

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
OUT = os.path.join(ROOT, "game", "data", "evidence", "hb-2026-12-02", "hb_probe")
PREFS_TS = os.path.join(ROOT, "game", "src", "ui", "prefs.ts")
HUD_TS = os.path.join(ROOT, "game", "src", "ui", "hud.ts")
CSS_TS = os.path.join(ROOT, "game", "src", "ui", "hud.css")
PREFS_KEY = "laoyou.prefs.v1"

# 「这一批碰过哪些文件」的白名单 —— 按**目录**划，不按某一批的 commit 清单划（解 P665）。
#
# 老写法是 `HB_COMMITS = ("4c61b0f", "e75b492")` + `git show --name-only`：它把「本批」
# 钉死在批 HB′ 那两个提交上。下一批（KB′）只要动同一个文件，这两条元判据立刻变红 ——
# 红的是「本批」这个词的射程，不是代码。批 HA′ 那次也踩过同一个坑（并行批次合法改
# `sim/talk.ts`，让「只动白名单」永远红），当时的修法是把判据从「扫工作树」换成「读本批 commit」，
# 只是把病推后了一批。
#
# 现在问的是**结构性问题**：这一批的改动只落在界面 / 探针 / 文档 / 证据里，没掉进经济与模拟核。
# 这种问法不会随批次过期；能不能过，取决于真的改了什么。
ALLOWED_PREFIX = (
    "game/src/ui/",
    "tools/gate/",
    "docs/",
    "game/data/evidence/",
    ".junshi/",
)
FORBIDDEN_PREFIX = ("game/src/sim/", "game/src/data/")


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


def git_out(args: list[str]) -> str:
    """跑一条 git 并回 stdout；失败回空串（探针不许因为 git 抽风就炸）。"""
    try:
        return subprocess.check_output(
            ["git"] + args, cwd=ROOT, text=True, encoding="utf-8", errors="replace"
        )
    except Exception:
        return ""


def touched_files() -> tuple[list[str], str]:
    """这一批改过哪些文件 —— 不依赖任何一批的 commit 号（解 P665）。

    两路证据取并集，返回的 `basis` 会被原样写进判据 detail，便于复核：
    - `git diff --name-only <merge-base(main)>..HEAD`：分支上已经落盘的部分；
    - `git status --porcelain`：还没提交的部分（本仓一个窗口一个 worktree，
      所以这里的脏文件就是自己的，不会混进并行批次）。

    `merge-base` 拿不到（浅克隆 / 没有 main 分支）时退回 `HEAD~1`，`basis` 里标明降级 ——
    宁可判据射程变小并说出来，也不要它悄悄变成恒真。
    """
    parts: list[str] = []
    base = git_out(["merge-base", "HEAD", "main"]).strip()
    how = "merge-base(HEAD,main)"
    if not base:
        base = git_out(["rev-parse", "HEAD~1"]).strip()
        how = "HEAD~1（降级：找不到 main）"
    if base:
        parts += git_out(["diff", "--name-only", f"{base}..HEAD"]).splitlines()
    parts += [ln[3:] for ln in git_out(["status", "--porcelain", "--untracked-files=all"]).splitlines() if ln.strip()]

    files: list[str] = []
    for raw in parts:
        path = raw.strip().strip('"').replace("\\", "/")
        if " -> " in path:  # 重命名行取新名
            path = path.split(" -> ", 1)[1]
        if path and path not in files:
            files.append(path)
    basis = f"依据 {how}（{base[:8] or '无'}）+ git status，共 {len(files)} 个文件"
    return files, basis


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


def js_click(pg, sel: str) -> bool:
    """用 JS 点弹窗里的元素（不用 Playwright 的鼠标）。

    舞台是 `transform: scale()` 过的：窄屏（390×844）下 Playwright 的 hit-test 会把 `.mclose`
    判成「element is outside of the viewport」并重试 30 秒后超时 —— 对真人它是在的。
    **几何**（44×44 屏幕像素、是否出视口）由 `kb_probe.py` 的 B 组负责；
    这里只验「点了之后行为对不对」。

    先 `focus()` 再 `click()`：真鼠标点是「先聚焦、再派发 click」，而 JS 的 `el.click()`
    不聚焦 —— `openPrefs()` 记的是 `document.activeElement`（= 触发者），不先聚焦的话
    关闭后焦点回不到「设置」按钮，`focus_returns_to_button` 会假红（本批踩过）。
    """
    return bool(
        pg.evaluate(
            """(sel) => {
            const el = document.querySelector(sel);
            if (!el) return false;
            if (typeof el.focus === 'function') el.focus();
            el.click();
            return true;
          }""",
            sel,
        )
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
        js_click(pg, "[data-prefs-close]")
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

        # 批 KB′（P666 分工）：原来这里还有一条 `row_shows_system_state`，量的是省电那行
        # 按钮上的字（「跟系统（现在：开）」）。**删掉了** —— 那属于「面板内容」，归
        # `settings_probe.py` 的 `lean_row_tristate`（运行时读同一个 DOM）；本探针只管
        # 源码契约、`html` 上的 class 开关、以及「修法注入回去必红」的判别力。
        # `kb_probe.py` 的 A 组量的是**下面那行解释句**（P661），不是按钮上的字，不重复。
        pg.emulate_media(reduced_motion="no-preference")
        put_prefs(pg, {"lean": "auto"})
        enter_game(pg)
        open_prefs(pg)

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
            js_click(pg, '.prefmodal [data-pref="lean"]')
            pg.wait_for_timeout(140)
            cycle.append(lean_raw(pg))
        ok(
            "cycle_order",
            cycle == ["auto", "on", "off", "auto"],
            "连点三次的存储值：" + " → ".join(cycle),
        )

        # ── B. 焦点与键盘 ─────────────────────────────────────────────
        # 从干净档重开一次，保证焦点从「设置」按钮开始
        js_click(pg, "[data-prefs-close]")
        pg.wait_for_timeout(150)
        pg.click("body", position={"x": 5, "y": 5})
        pg.wait_for_timeout(120)
        js_click(pg, "[data-prefs]")
        pg.wait_for_timeout(250)
        a1 = active_info(pg)
        ok(
            "focus_enters_modal",
            a1["inBody"],
            f"打开后 activeElement = <{a1['tag']}>「{a1['text']}」inBody={a1['inBody']}",
        )
        pg.screenshot(path=os.path.join(OUT, "01-open-focus.png"))

        # 焦点环：**必须先按一次真实 Tab 再量**（批 LB′，解 P688）。
        # 打开弹窗时焦点是 `openPrefs()` 程序化 `focus()` 给的 —— Chromium 里那不命中
        # `:focus-visible`，只会吃 `.prefmodal ...:focus` 那条兜底。以前就在这儿直接读属性，
        # 等于只验了兜底：键盘用户真按 Tab 过去看到的那一圈从没被量过（实测差 5 倍：
        # 兜底是 `--ink` 15.27:1，真 Tab 命中的是 `#hud button:focus-visible` 那圈的 `--mustard` 2.89:1）。
        # 现在按一次 Tab 让 `:focus-visible` 命中，再读；同时把命中与否写进 detail。
        pg.keyboard.press("Tab")
        pg.wait_for_timeout(150)
        ring = pg.evaluate(
            """() => {
            const a = document.activeElement;
            if (!a) return { w: 0, shadow: 'none', style: '', visible: false, pref: '' };
            const cs = getComputedStyle(a);
            return {
              w: parseFloat(cs.outlineWidth) || 0,
              shadow: cs.boxShadow,
              style: cs.outlineStyle,
              visible: a.matches(':focus-visible'),
              pref: a.getAttribute('data-pref') || '',
            };
          }"""
        )
        ok(
            "focus_ring_visible",
            ring["visible"] and (ring["w"] >= 2 or ring["shadow"] not in ("none", "")),
            f"真实 Tab 后 data-pref=「{ring['pref']}」:focus-visible={ring['visible']}；outline {ring['w']}px {ring['style']}；box-shadow={ring['shadow'][:44]}",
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
            js_click(pg, "[data-prefs-close]")
            pg.wait_for_timeout(220)

        # 鼠标点 × 也走同一条收尾路径
        open_prefs(pg)
        js_click(pg, "[data-prefs-close]")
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
        # 批 KB′（解 P665）：判据换成「结构」而不是「某一批的 commit 清单」。
        # detail 里必须写出**判定依据**（哪条 git 命令、基准 commit、几个文件），
        # 否则「本批只动了白名单」这句话没法复核，等于恒真。
        touched, basis = touched_files()
        outside = [f for f in touched if not f.startswith(ALLOWED_PREFIX)]
        blocked = [f for f in touched if f.startswith(FORBIDDEN_PREFIX)]
        ok(
            "only_ui_files_touched",
            bool(touched) and not outside,
            f"{basis}；允许前缀外 {len(outside)} 个：{outside[:5]}",
        )
        ok("no_econ_touch", not blocked, f"{basis}；sim/data 改动 {len(blocked)} 个：{blocked[:5]}")

        ok("no_pageerror", not pageerrors, f"pageerror {len(pageerrors)} 条：{pageerrors[:2]}")

        # 竖屏也看一眼（弹窗在手机上要能开、能 Esc 关）
        pg.set_viewport_size({"width": 390, "height": 844})
        pg.wait_for_timeout(300)
        if pg.is_visible(".prefmodal .prefbox"):  # 上一步 Esc 没关（红）时先收尾
            js_click(pg, "[data-prefs-close]")
            pg.wait_for_timeout(200)
        js_click(pg, "[data-prefs]")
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
