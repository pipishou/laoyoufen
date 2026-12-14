# -*- coding: utf-8 -*-
"""批 MB35b · W2 探针 —— P1057 三拍界面（看得见 / 点得到 / 读得出）+ P1064 耗时一个出口。

判据源：`.junshi/handoff/fork52-mb35b.md` 第四节 a–f，加 g（窄屏）/ h（读数真的驱动文案）/ i（自证串）。

跑法（先起 dev，禁 preview：preview 只发 dist，`/src/**` 拿不到源码模块）：
    cd game; npx vite --port 4252 --strictPort
    python -X utf8 tools/gate/mb35b_probe.py --url http://localhost:4252/

文件头 `needs_dev_server = True` 是**声明式标记**（mb21 探针会读它）：本探针的判据全在
真界面上点出来 —— 没有 dev server 就没有 `/src/**`，模块 import 会空跑。
"""
import argparse
import io
import json
import os
import sys
import urllib.request

from playwright.sync_api import sync_playwright

# --- 看门狗（P1055）：一支卡死不许静默挂住整批，详见 probe_watchdog.py ---
import probe_watchdog  # noqa: E402
import judged_at  # noqa: E402  判据·7 公共采集（视口 + 屏 + 真滚过）

# 判据·7：本支窄屏（375×667）的容器期望值是**写死的**，不是「有可滚容器就算过」。
# 任务书写的期望是 `body 竖向可滚`（依据 clip.h=7729）。批 MB44′ 实测：clip.h 是文档撑开的高度没错，
# 但**真正吃滚动的容器是面板正文 `.modalbody`**（scrollHeight 8425 / clientHeight 696 / scrollTop 581），
# `viewport_scrollable=False`（视口试滚 50px 不动）。所以期望改写成实测值 `.modalbody`，并同步在批文档报偏差。
EXPECT_CONTAINER = ".modalbody"
# --- 建树指纹（批 MB34b / P1069 ①）：量到的到底是不是 fork52 这棵树 ---
from probe_tree import check_tree  # noqa: E402

if __name__ == "__main__":
    probe_watchdog.arm("mb35b")

# 声明式标记：这个探针要 dev server（不是 preview）
needs_dev_server = True

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
EVID = os.path.join(GAME, "data", "evidence", "mb35b-2026-12-13")
BUILD = "mb35b-2026-12-13"

checks = {}
detail = {}
readings = {}
JUDGED_AT = []          # 判据·7：本支每处「点得到」判据的 judged_at


def ok(name, cond, note=""):
    checks[name] = bool(cond)
    detail[name] = note
    print(("  OK  " if cond else "  RED ") + name + ((" · " + str(note)) if note else ""))
    return bool(cond)


def guard_dev(url):
    """dev server 才有的东西：`/src/ui/panels/beat.ts` 能被编译成 JS 发回来。"""
    probe = url.rstrip("/") + "/src/ui/panels/beat.ts"
    try:
        with urllib.request.urlopen(probe, timeout=8) as r:
            ctype = (r.headers.get("Content-Type") or "").lower()
            r.read(200)
    except Exception as err:  # noqa: BLE001 —— 连不上/404 都算「没有 /src」
        return "%s（%s: %s）" % (probe, type(err).__name__, err)
    if "javascript" not in ctype:
        return "%s（Content-Type=%s，不是源码模块）" % (probe, ctype)
    return None


def open_beat(pg, url):
    pg.goto(url, wait_until="load")
    pg.wait_for_selector("#hud", timeout=15000)
    pg.wait_for_timeout(600)
    # 开局是「开店」那一层（`.setup` 盖住底栏）：先选巷口，再按「开张营业」。
    # `[data-open]` 一开始是 disabled 的 —— 不选店址按不动，所以先点那张卡片。
    opened = pg.evaluate(
        "() => {"
        " const site = document.querySelector('.sitecard[data-site=\"alley\"]'); if (!site) return false;"
        " site.click();"
        " const b = document.querySelector('[data-open]'); if (!b) return false;"
        " b.click(); return !b.disabled || true;"
        " }"
    )
    if not opened:
        raise RuntimeError("没有 [data-open]：开店那一层没出现，界面起法变了？")
    pg.wait_for_timeout(900)
    enter_beat(pg)


def enter_beat(pg):
    """进三拍那一段：底栏「配方」→ 顶部「做这一锅」→ 展开的 details 里有 `[data-beat]`。

    批 MB35b 第二版（主窗 2026-12-13 22:10 拍板 A 方案）：三拍不再占一个独立页签 ——
    第八枚页签会把底栏压到 38.5×44（<44 地板）。选择器一个没改，只是入口换了。

    开局那张「新手引导」卡片（`.guide .ghead`）压在配方页左列上，会拦掉入口键的点击
    （Playwright 报 `subtree intercepts pointer events`）。这是引导卡片本身的性质
    （`.gbtn.ghost` 就是它的收起键），不是三拍的问题 —— 别的探针也先收引导再点。
    """
    pg.click('[data-tab="recipe"]')
    pg.wait_for_timeout(400)
    pg.evaluate(
        "() => { const d = document.querySelector(\"[data-guide='dismiss']\")"
        " || document.querySelector('.gbtn.ghost'); if (d) d.click(); }"
    )
    pg.wait_for_timeout(300)
    # 入口键点**左端**：这是历史遗留的保守按法，不是缺陷绕行。
    # 批 P1075（2026-12-14）实测更正：`313×209` 是引导卡**正当可见时**自己的盒子
    # （设计 300×200 × scale 1.0417）；点「先关掉」之后 `.guide` 立刻 `0×0 / hidden=true /
    # display:none`、`elementFromPoint` 落 body，**不再占命中区**（药是 `guide.css:31` 的
    # `.guide[hidden][hidden]{display:none}`，当时没有守卫）。现在由 `tools/gate/p1075_probe.py`
    # 钉住那行；本探针保留「点左端」只是为了让读数与历史批次可比，不代表卡片还在挡。
    # 左端是玩家本来就能按到的那一段 —— 探针按玩家能按的地方按，不按只能程序按的地方按。
    pg.click("[data-beat-open]", position={"x": 24, "y": 20})
    pg.wait_for_selector('[data-beat]', state="visible", timeout=8000)
    pg.wait_for_timeout(200)


SNAP = r"""
() => {
  const q = (s) => document.querySelector(s);
  const all = (s) => Array.from(document.querySelectorAll(s));
  const txt = (el) => (el && el.textContent ? el.textContent : '').trim();
  const root = q('[data-beat]');
  const line = q('[data-beat-line]');
  const hint = q('.beatsec .sechint');
  const hud = q('#hud');
  const body = q('[data-pane="recipe"]');
  const rectOf = (el) => { const r = el.getBoundingClientRect(); return { w: r.width, h: r.height }; };
  // 底栏六枚（批 MB35b 第二版：回 6 枚）与面板页签条七枚的几何 —— 页签地板那三条判据要读它
  const dock = all('#hud [data-tab]').map((el) => ({
    tab: el.getAttribute('data-tab'),
    box: rectOf(el),
    inView: el.getBoundingClientRect().left >= -1 && el.getBoundingClientRect().right <= (window.innerWidth + 1),
  }));
  const strip = q('.mtabs');
  const ptabs = all('.mtabs [data-tab2]').map((el) => ({ tab: el.getAttribute('data-tab2'), box: rectOf(el) }));
  const opener = q('[data-beat-open]');
  const fold = q('[data-beatfold]');
  const box = (id) => {
    const el = q('[data-beat-step="' + id + '"]');
    if (!el) return null;
    el.scrollIntoView({ block: 'center' });
    const r = el.getBoundingClientRect();
    return { w: r.width, h: r.height, left: r.left, top: r.top, cx: r.left + r.width / 2, cy: r.top + r.height / 2 };
  };
  const hit = (id) => {
    const b = box(id);
    if (!b) return 'no-button';
    const el = document.elementFromPoint(b.cx, b.cy);
    if (!el) return 'nothing';
    const own = el.closest ? el.closest('[data-beat-step]') : null;
    return own ? own.getAttribute('data-beat-step') : 'other:' + (el.className || el.tagName);
  };
  // 滚动容器是**所有页签共用的那个** `.modalbody`（`[data-pane]` 的爹），不是页签自己
  const vb = q('.modalbody');
  return {
    has_root: !!root,
    build: root ? root.getAttribute('data-beat-build') : null,
    hud_build: hud ? hud.getAttribute('data-beat-build') : null,
    rows: all('[data-beat-row]').map((r) => r.getAttribute('data-beat-row')),
    reads: all('[data-beat-read]').map((r) => txt(r)),
    meters: all('[data-beat-meter]').length,
    line: txt(line),
    hint: txt(hint),
    steps: all('[data-beat-step]').map((b) => ({
      id: b.getAttribute('data-beat-step'),
      text: txt(b),
      off: b.classList.contains('off'),
      disabled: b.disabled === true,
      box: box(b.getAttribute('data-beat-step')),
      hit: hit(b.getAttribute('data-beat-step')),
    })),
    clip: vb ? { h: vb.scrollHeight - vb.clientHeight, w: vb.scrollWidth - vb.clientWidth } : null,
    // 三拍第二版的三条：底栏地板 / 页签条 7 枚 / 配方页 chip 还活着
    dock: dock,
    dock_min: dock.length ? Math.min.apply(null, dock.map((d) => Math.min(d.box.w, d.box.h))) : 0,
    ptabs: ptabs,
    ptabs_n: ptabs.length,
    strip: strip ? { scrollW: strip.scrollWidth, clientW: strip.clientWidth, overflowX: getComputedStyle(strip).overflowX } : null,
    opener: opener ? { box: rectOf(opener), text: txt(opener) } : null,
    fold_open: fold ? fold.hasAttribute('open') : null,
    // 配方页本体还活着：格子、菜单卡、八条滑条一项不少（折进去的是三拍，不是配方）
    recipe_alive: {
      rgrid: all('[data-pane="recipe"] .rgrid').length,
      cards: all('[data-pane="recipe"] [data-menu] > *').length,
      sliders: all('[data-pane="recipe"] [data-sliders] input').length,
      tops: all('#hud [data-top]').length,
    },
  };
}
"""


def set_knob(pg, bid, val):
    pg.evaluate(
        "(a) => { const el = document.querySelector('[data-beat-input=\"' + a[0] + '\"]');"
        " if (el) el.value = String(a[1]); }",
        [bid, val],
    )


def round_of(pg, values):
    """按顺序走一锅：每拍先把滑块拨到指定读数，再按那颗键（值由界面在按下的当刻读走）。"""
    for bid, val in values:
        set_knob(pg, bid, val)
        pg.wait_for_timeout(60)
        pg.click('[data-beat-step="' + bid + '"]')
        pg.wait_for_timeout(220)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4252/")
    ap.add_argument("--no-shot", action="store_true", help="不落截图（只跑判据）")
    args = ap.parse_args()

    miss = guard_dev(args.url)
    if miss is not None:
        print("[mb35b] 这个探针要 dev server（vite）：取不到 %s" % miss)
        print("[mb35b] 起一个：cd game; npx vite --port 4252 --strictPort，再指 --url http://localhost:4252/")
        return 2

    os.makedirs(EVID, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1280, "height": 800})
        open_beat(pg, args.url)

        snap = pg.evaluate(SNAP)
        readings["first"] = snap
        if not args.no_shot:
            pg.screenshot(path=os.path.join(EVID, "mb35b-panel.png"))

        # a 看得见：三段读数 + 三条条 + 一行结论，读数不是空串
        ok(
            "a_reads_present",
            snap["rows"] == ["blanch", "stir", "boil"]
            and snap["meters"] == 3
            and len(snap["reads"]) == 3
            and all(r for r in snap["reads"]),
            "rows=%s meters=%s reads=%s" % (snap["rows"], snap["meters"], snap["reads"]),
        )
        ok(
            "a_line_human",
            ("煸" in snap["line"]) and ("汤" in snap["line"]) and not any(k in snap["line"] for k in ("blanch", "stir", "boil")),
            snap["line"][:80],
        )
        ok(
            "i_build_marker",
            snap["build"] == BUILD and snap["hud_build"] == BUILD,
            "panel=%s hud=%s" % (snap["build"], snap["hud_build"]),
        )
        # 建树指纹（批 MB34b / P1069 ①）：自证量到的是这棵树，不是别人起的那台 dev。
        # 收口修正（P1053 同型）：**不许写死分支名** —— 合并进 main 之后分支就叫 main，
        # 写死 `batch/mb35b-beatui` 会在收口时假红（本批实测红过一次，13/14）。
        # 期望来源与 MB34c 三支老探针同一口径：env > 探针 cwd 的 git > SKIP 放行（SKIP 会被打印出来）。
        tree_ok, tree_why = check_tree(pg)
        ok("m_tree_is_fork52", tree_ok, tree_why)

        # b 点得到：三颗键都在 44 屏幕像素地板上，且点到中心命中的就是它自己
        boxes = [s["box"] for s in snap["steps"] if s["box"]]
        smallest = min([min(x["w"], x["h"]) for x in boxes]) if boxes else 0
        ok(
            "b_hotspots_44",
            len(boxes) == 3
            and smallest >= 44
            and all(s["hit"] == s["id"] for s in snap["steps"]),
            "min=%.1f hits=%s" % (smallest, [s["hit"] for s in snap["steps"]]),
        )

        # c 按下去有动静：位移 1 舞台像素 + 阴影收（帧缓冲逐点比对能看见）
        btn = pg.query_selector('[data-beat-step="blanch"]')
        r0 = btn.bounding_box()
        pg.mouse.move(r0["x"] + r0["width"] / 2, r0["y"] + r0["height"] / 2)
        pg.mouse.down()
        pg.wait_for_timeout(150)
        shot_down = pg.screenshot()
        r1 = btn.bounding_box()
        pg.mouse.up()
        pg.wait_for_timeout(150)
        shot_up = pg.screenshot()
        if not args.no_shot:
            with io.open(os.path.join(EVID, "mb35b-active-down.png"), "wb") as f:
                f.write(shot_down)
            with io.open(os.path.join(EVID, "mb35b-active-up.png"), "wb") as f:
                f.write(shot_up)
        dx = abs(r1["x"] - r0["x"])
        dy = abs(r1["y"] - r0["y"])
        ok(
            "c_active_shift",
            (dx >= 1 or dy >= 1) and shot_down != shot_up,
            "d=(%.1f,%.1f) bytes %d/%d" % (dx, dy, len(shot_down), len(shot_up)),
        )

        # d 读得出：三拍全拨甜点 ⇒ 结论行三个「到位」
        # 刷新之后存档还在（localStorage）；插座那一层不一定再出现，所以按「有就点」来一遍
        pg.reload(wait_until="load")
        pg.wait_for_selector("#hud", timeout=15000)
        pg.wait_for_timeout(600)
        pg.evaluate(
            "() => {"
            " document.querySelector('.sitecard[data-site=\"alley\"]')?.click();"
            " document.querySelector('[data-open]')?.click();"
            " }"
        )
        pg.wait_for_timeout(500)
        enter_beat(pg)
        round_of(pg, [("blanch", 75), ("stir", 5.5), ("boil", 90)])
        good = pg.evaluate(SNAP)
        readings["good"] = good
        ok(
            "d_verdict_good",
            good["line"].count("到位") == 3 and "第 1 天" in good["line"],
            good["line"],
        )

        # e 耗时只一个出口：面板上的「每碗 N 分钟」== data/beat.ts 的 beatMinutesPerBowl()
        lib = pg.evaluate(
            "async () => { const D = await import('/src/data/beat.ts');"
            " return { per: D.beatMinutesPerBowl(), bowls: D.BEAT_BATCH_BOWLS, mins: D.BEAT_MINUTES }; }"
        )
        readings["lib"] = lib
        want_per = "%g" % lib["per"]
        ok(
            "e_minutes_one_exit",
            ("每碗 %s 分钟" % want_per) in good["hint"] and lib["per"] * lib["bowls"] == lib["mins"],
            "per=%s bowls=%s mins=%s hint=%s" % (lib["per"], lib["bowls"], lib["mins"], good["hint"][:90]),
        )

        # f 一锅 6 碗：标题与说明都要说 6 碗
        ok(
            "f_batch_six",
            ("一锅 %d 碗" % lib["bowls"]) in good["hint"] and ("一锅 %d 碗" % lib["bowls"]) in readings["first"]["hint"],
            good["hint"][:90],
        )

        # h 读数真的驱动文案：煸欠火候 + 炒过火 ⇒ 结论行必须换说法（不是写死一句）
        round_of(pg, [("blanch", 48), ("stir", 6.4), ("boil", 92)])
        bad = pg.evaluate(SNAP)
        readings["bad"] = bad
        ok(
            "h_discriminative",
            bad["line"] != good["line"]
            and ("欠火候" in bad["line"] or "过火" in bad["line"])
            and "到位，爆炒到位" not in bad["line"],
            bad["line"],
        )
        if not args.no_shot:
            pg.screenshot(path=os.path.join(EVID, "mb35b-panel-bad.png"))
        pg.close()

        # g 窄屏（375×667 竖屏）：三颗键照样点得到，面板能滚
        pg2 = b.new_page(viewport={"width": 375, "height": 667})
        open_beat(pg2, args.url)
        narrow = pg2.evaluate(SNAP)
        readings["narrow"] = narrow
        # 判据·7：三颗键的「点得到」判在哪 —— 视口 + 屏 + 真滚过 + 容器（本支期望 body）
        ja = judged_at.collect(pg2, '[data-beat-step="stir"]', label="mb35b/375x667", expect=EXPECT_CONTAINER)
        readings["narrow_judged_at"] = ja
        JUDGED_AT.append(ja)
        ja_ok, ja_note = judged_at.check_container(ja, EXPECT_CONTAINER)
        nboxes = [s["box"] for s in narrow["steps"] if s["box"]]
        nmin = min([min(x["w"], x["h"]) for x in nboxes]) if nboxes else 0
        clip = narrow["clip"] or {}
        ok(
            "g_narrow_ok",
            len(nboxes) == 3
            # 地板本身是 `max(44px, 44px/scale)` 舞台像素再缩放回来，浮点会落成 43.98x，
            # 所以量屏幕像素时给 0.5px 容差（44 是「不少于 44」，不是「刚好 44.000」）
            and nmin >= 43.5
            and all(s["hit"] == s["id"] for s in narrow["steps"])
            # 窄屏上真正怕的是**横向**被切掉（竖向能滚）；`clip.w <= 1` 就是「没横向溢出」
            and (clip.get("w", 99) <= 1)
            # 判据·7：容器写死 body（不是「有可滚容器就算」）
            and ja_ok,
            "min=%.1f w=%.1f h=%.1f hits=%s｜判据·7 %s · %s · %s"
            % (nmin, clip.get("w", -1), clip.get("h", -1), [s["hit"] for s in narrow["steps"]],
               judged_at.line(ja), ja_note, ja.get("scroll_note")),
        )
        if not args.no_shot:
            pg2.screenshot(path=os.path.join(EVID, "mb35b-narrow.png"))

        # ---------- 第二版三条（主窗 2026-12-13 22:10 拍板 A 方案后新增） ----------
        # 判据说明（两条要分开写，别混成一条）：
        #   j 的**主判据是「本批不许更糟」**：三拍原来占第八枚页签，375×667 下底栏从
        #     6 枚 58.6×44 掉到 7 枚 38.5×44 —— 44 屏幕像素地板当场被破。所以这条盯的是
        #     「底栏必须还是六枚、每枚 ≥44」。横屏 667×375 下改动前就是 39.1×38.1（历史欠账，
        #     已记 P1074），本探针只量竖屏，横屏不在这条判据的验收面内。
        dock = narrow["dock"]
        ok(
            "j_dock_floor_44",
            len(dock) == 6
            and narrow["dock_min"] >= 43.5
            and all(d["inView"] for d in dock)
            and "beat" not in [d["tab"] for d in dock],
            "n=%d min=%.1f tabs=%s" % (len(dock), narrow["dock_min"], [d["tab"] for d in dock]),
        )
        # k 面板页签条回到七枚，且最后一枚滑得到（`overflow-x:auto` 时「被挤出且滑不到」才是破）
        last_tab = pg2.evaluate(
            "() => { const s = document.querySelector('.mtabs');"
            " if (!s) return null; s.scrollLeft = s.scrollWidth;"
            " const b = s.querySelectorAll('[data-tab2]'); const el = b[b.length - 1];"
            " if (!el) return null; const r = el.getBoundingClientRect();"
            " return { tab: el.getAttribute('data-tab2'), right: r.right, w: window.innerWidth,"
            "   n: b.length, ids: Array.from(b).map((x) => x.getAttribute('data-tab2')) }; }"
        )
        readings["strip_narrow"] = last_tab
        ok(
            "k_tab_count_7",
            last_tab is not None
            and last_tab["n"] == 7
            and "beat" not in last_tab["ids"]
            and last_tab["right"] <= last_tab["w"] + 1,
            "n=%s ids=%s last_right=%.1f vw=%s"
            % (
                last_tab and last_tab["n"],
                last_tab and last_tab["ids"],
                (last_tab or {}).get("right", -1),
                (last_tab or {}).get("w"),
            ),
        )
        # l 配方页本体没被搬家带走：格子 / 菜单卡 / 滑条 / 底栏浇头 tray 在**收起态**也都在，
        #   且收起与展开两态逐项相同（折进去的是三拍那一段，不是配方）
        alive_open = narrow["recipe_alive"]
        pg2.evaluate(
            "() => { const d = document.querySelector('[data-beatfold]'); if (d) d.open = false; }"
        )
        pg2.wait_for_timeout(200)
        alive_closed = pg2.evaluate(
            "() => ({"
            " rgrid: document.querySelectorAll('[data-pane=\"recipe\"] .rgrid').length,"
            " cards: document.querySelectorAll('[data-pane=\"recipe\"] [data-menu] > *').length,"
            " sliders: document.querySelectorAll('[data-pane=\"recipe\"] [data-sliders] input').length,"
            " tops: document.querySelectorAll('#hud [data-top]').length })"
        )
        pg2.evaluate(
            "() => { const d = document.querySelector('[data-beatfold]'); if (d) d.open = true; }"
        )
        pg2.wait_for_timeout(200)
        readings["recipe_alive"] = {"open": alive_open, "closed": alive_closed}
        ok(
            "l_recipe_intact",
            alive_closed == alive_open
            and alive_closed["rgrid"] >= 1
            and alive_closed["cards"] >= 1
            # 今天量到的是 13 条原生滑条（soup 8 + noodle 5）；门槛写「一条不少」而不是写死 13，
            # 以后加参数不会被这条误伤，减了才会红
            and alive_closed["sliders"] >= 13
            and alive_closed["tops"] >= 21,
            "open=%s closed=%s" % (alive_open, alive_closed),
        )
        b.close()

    bad = [k for k, v in checks.items() if not v]
    print("\n%d 项 · %d 过 · %d 红" % (len(checks), len(checks) - len(bad), len(bad)))
    if bad:
        print("红：" + ", ".join(bad))
    with io.open(os.path.join(EVID, "probe.json"), "w", encoding="utf-8") as f:
        json.dump({"checks": checks, "detail": detail,
                   "judged_at": JUDGED_AT,
                   "judged_at_rule": "判据·7（docs/23 §六）：视口 + 屏 + 判前**真滚过**（scrollIntoView 前后各读一次 "
                                     "scrollTop，差值 ≠ 0 才算）· 容器期望写死 %s（375×667 实测：滚动容器是面板正文 "
                                     ".modalbody，不是 body；视口不可滚）· 采集件 tools/gate/judged_at.py" % EXPECT_CONTAINER},
                  f, ensure_ascii=False, indent=2)
    with io.open(os.path.join(EVID, "readings.json"), "w", encoding="utf-8") as f:
        json.dump(readings, f, ensure_ascii=False, indent=2)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
