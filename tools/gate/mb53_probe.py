# -*- coding: utf-8 -*-
"""批 MB53′（解 P1204 · 弹窗期间 toast 计时：藏起来不算时间）· 副窗1 / fork51 的探针。

判据（任务书 fork51-mb53.md）：
  x_modal_toast_survives（1440×900）
      开店铺页签 → 点 [data-act="mealdeal"] 触发真 toast「套餐开了… / 套餐关了」。
      触发时 #toasts 被弹窗藏成 display:none（toast 不可见）。
      等 3.8s（超过旧 2.8s）→ toast 还在（暂停，没被删）；
      关弹窗 → toast 可见（checkVisibility() 真、文本含「套餐」）；
      关后再等 1.5s 仍在；关后累计 ≥3.6s 消失。
  x_premodal_toast_paused（1280×800）
      新档点 [data-guide-skip] 出 toast「引导完成…」→ 0.5s 后开账本页签（被藏）
      → 等 3.8s → 仍在；关 → 可见；1.2s 后仍在；再 ~2.2s 消失。
  x_visible_default_still_2s8（1440×900）
      无弹窗时 [data-guide-skip] 的 toast：1.2s 仍在且可见；3.6s 已消失（老行为不变）。
  x_cap_three（1440×900）
      店铺页签里连点 4 次 [data-act="mealdeal"]（弹窗开着 ⇒ toast 暂停不会先走完）
      ⇒ #toasts 里只有 3 条、最旧那条被顶掉（文本序列对得上）。
  s_sim_untouched / s_css_untouched
      sim：只许改 tools/gate/allow-sim.json 登记表里登记的文件（默认空 = 一个都不许改）；
      git diff main -- game/src/sim 为空；game/src/ui/hud.css 里 MB52′ 两条隐藏规则字面不变
      （批 MB54′ 改了 hud.css 的 toastout/标记样式，故 s_css_untouched 判「两条规则字面 intact」）。
  h_no_pageerror       pageerror 0 条
  z_tree_assert        建树断言（probe_tree：env > cwd git > SKIP）
  --mutate timer       消融自证（只在 dev 上跑）：把 pumpToasts 的 visible 改成恒 true
                       （= 藏起来也照走计时，等价旧的 setTimeout 2800）
                       ⇒ 关弹窗后 toast 已经没了，x_modal_toast_survives 必红。

用法：
    cd game; npx vite --port 4249 --strictPort                 # dev（消融要在这里跑）
    npx vite preview --port 4250 --strictPort                  # preview（主判据）
    python -X utf8 tools/gate/mb53_probe.py --url http://localhost:4250/
    python -X utf8 tools/gate/mb53_probe.py --url http://localhost:4249/ --mutate timer

证据落 game/data/evidence/mb53-2026-12-16/。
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
EVID = GAME / "data" / "evidence" / "mb53-2026-12-16"
EVID.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(HERE))

from playwright.sync_api import sync_playwright  # noqa: E402
import dev_guard  # noqa: E402
import probe_watchdog  # noqa: E402
import probe_tree  # noqa: E402
import probe_scope as _S  # noqa: E402

URL = os.environ.get("PW_URL", "http://localhost:4250/")
HUD_TS = GAME / "src" / "ui" / "hud.ts"
HUD_CSS = GAME / "src" / "ui" / "hud.css"

DEAL_ON = "套餐开了：饮料少收 ¥1，客人觉得划算"
DEAL_OFF = "套餐关了"

ROWS = []
PAGE_ERRORS = []
RUNTIME = {}


def check(name, cond, detail=""):
    ok = bool(cond)
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + (("  · " + detail) if detail else ""), flush=True)
    return ok


def skip(name, reason):
    ROWS.append({"name": name, "ok": True, "detail": "SKIP：" + reason, "skipped": True})
    print("SKIP " + name + "  · " + reason, flush=True)


def new_page(b, w=1440, h=900, mobile=False):
    kw = dict(viewport={"width": w, "height": h}, accept_downloads=True, service_workers="block")
    if mobile:
        kw.update(is_mobile=True, has_touch=True, device_scale_factor=3)
    ctx = b.new_context(**kw)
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
    pg.wait_for_selector("#game canvas", timeout=5000)
    pg.wait_for_timeout(800)


def enter_game(pg):
    """新档建店：选巷内小店 → 选店名 → 开张营业。"""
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


def open_tab(pg, tab):
    pg.evaluate(
        """(tab) => { const b = document.querySelector('[data-tab="' + tab + '"]'); if (b) b.click(); }""",
        tab,
    )
    pg.wait_for_function(
        """(tab) => { const p = document.querySelector('.pane[data-pane="' + tab + '"]'); const w = p && p.closest('.modal'); return !!p && !p.hidden && !!w && !w.hidden; }""",
        arg=tab, timeout=15000,
    )
    pg.wait_for_timeout(350)


def close_modal(pg):
    pg.evaluate(
        "() => { const b = document.querySelector('.modal:not([hidden]) [data-mclose], .modal:not([hidden]) [data-prefs-dismiss]'); if (b) b.click(); }"
    )
    pg.wait_for_timeout(300)


TOAST_STATE_JS = r"""
() => {
  const tw = document.querySelector('#toasts');
  const nodes = tw ? Array.from(tw.querySelectorAll('.toast')) : [];
  const cs = tw ? getComputedStyle(tw) : null;
  // MB77′：隐藏时未读仍可排队；容器可见时只有最新一条真正显示（旧节点可能留在 DOM 供未读语义）。
  // checkVisibility 以实际渲染为准，因此 firstCheckVis 表示“至少一条真正可见”，texts 仍保留节点原文。
  const visibleNodes = nodes.filter((n) => n.checkVisibility ? !!n.checkVisibility() : (getComputedStyle(n).display !== 'none'));
  const first = visibleNodes[0] || null;
  const displayed = nodes.filter((n) => { const s = getComputedStyle(n); return s.display !== 'none' && s.visibility !== 'hidden' && Number(s.opacity) > .05; });
  const modal = document.querySelector('.modal:not([hidden])');
  return {
    count: nodes.length,
    texts: nodes.map((n) => (n.textContent || '').trim()),
    visibleCount: visibleNodes.length,
    visibleTexts: visibleNodes.map((n) => (n.textContent || '').trim()),
    displayedTexts: displayed.map((n) => (n.textContent || '').trim()),
    firstCheckVis: first && first.checkVisibility ? !!first.checkVisibility() : null,
    display: cs ? cs.display : null,
    modalOpen: !!modal,
    modalName: modal ? (modal.className || '') : '',
  };
}
"""


def toast_state(pg):
    return pg.evaluate(TOAST_STATE_JS)


def wait_toast(pg, needle=None, timeout_ms=5000):
    deadline = time.time() + timeout_ms / 1000.0
    while time.time() < deadline:
        st = toast_state(pg)
        if st["count"] > 0 and (not needle or any(needle in t for t in st["texts"])):
            return st
        pg.wait_for_timeout(60)
    return toast_state(pg)


def _has_needle(st, needle):
    return any(needle in t for t in (st.get("texts") or []))


def _driven_visible(st):
    return st["count"] > 0 and st["display"] != "none" and st["firstCheckVis"] is True


def click_guide_skip(pg):
    return pg.evaluate(
        """() => { const b = document.querySelector('[data-guide-skip]'); if (!b) return false; b.click(); return true; }"""
    )


def click_meal_deal(pg):
    return pg.evaluate(
        """() => { const b = document.querySelector('.pane[data-pane="shop"] [data-act="mealdeal"]') || document.querySelector('[data-act="mealdeal"]'); if (!b) return false; b.click(); return true; }"""
    )


# --------------- 1) 弹窗内触发 → 藏 3.8s → 关掉还看得见 ---------------

def run_modal(b):
    ctx, pg = new_page(b, 1440, 900)
    boot(pg)
    tree_ok, tree_why = probe_tree.check_tree(pg)
    check("z_tree_assert", tree_ok, tree_why)
    enter_game(pg)
    open_tab(pg, "shop")

    clicked = click_meal_deal(pg)
    trig = wait_toast(pg, "套餐", 5000)
    check(
        "x_modal_trigger",
        clicked and _has_needle(trig, "套餐") and trig["display"] == "none",
        "clicked=%s texts=%s display=%s modal=%s" % (clicked, trig["texts"], trig["display"], trig["modalName"]),
    )
    check(
        "x_modal_toast_hidden_under_modal",
        trig["display"] == "none" or trig["firstCheckVis"] is False,
        "display=%s checkVis=%s" % (trig["display"], trig["firstCheckVis"]),
    )

    pg.wait_for_timeout(3800)
    mid = toast_state(pg)
    check(
        "x_modal_toast_paused_3s8",
        _has_needle(mid, "套餐") and mid["count"] >= 1,
        "隐藏 3.8s 后 count=%d texts=%s checkVis=%s" % (mid["count"], mid["texts"], mid["firstCheckVis"]),
    )
    pg.screenshot(path=str(EVID / "modal-toast-hidden-3s8.png"))

    close_modal(pg)
    pg.wait_for_timeout(200)
    after = toast_state(pg)
    vis = _driven_visible(after) and any("套餐" in t for t in (after.get("visibleTexts") or []))
    check(
        "x_modal_toast_visible_after_close",
        vis,
        "关弹窗 0.2s 后 count=%d display=%s checkVis=%s texts=%s" % (after["count"], after["display"], after["firstCheckVis"], after["texts"]),
    )
    pg.screenshot(path=str(EVID / "modal-toast-after-close.png"))

    pg.wait_for_timeout(1500)
    mid2 = toast_state(pg)
    check(
        "x_modal_toast_still_there_1s5",
        _driven_visible(mid2) and mid2["count"] >= 1,
        "关弹窗 1.5s 后 count=%d texts=%s" % (mid2["count"], mid2["texts"]),
    )

    pg.wait_for_timeout(2200)
    gone = toast_state(pg)
    check(
        "x_modal_toast_gone_by_3s8",
        gone["count"] == 0,
        "关弹窗 3.7s 后 count=%d texts=%s" % (gone["count"], gone["texts"]),
    )
    RUNTIME["modal"] = {"trigger": trig, "after_hidden_3s8": mid, "after_close": after, "after_close_1s5": mid2, "after_close_end": gone}
    ctx.close()


# --------------- 2) 先出 toast 再开弹窗 → 暂停 ---------------

def run_premodal(b):
    ctx, pg = new_page(b, 1280, 800)
    boot(pg)
    enter_game(pg)
    clicked = click_guide_skip(pg)
    trig = wait_toast(pg, "引导完成", 5000)
    check(
        "x_premodal_trigger",
        clicked and _has_needle(trig, "引导完成") and _driven_visible(trig),
        "clicked=%s texts=%s display=%s checkVis=%s" % (clicked, trig["texts"], trig["display"], trig["firstCheckVis"]),
    )
    pg.wait_for_timeout(500)
    open_tab(pg, "ledger")
    under = toast_state(pg)
    check(
        "x_premodal_hidden_under_modal",
        under["display"] == "none" or under["firstCheckVis"] is False,
        "display=%s checkVis=%s modal=%s" % (under["display"], under["firstCheckVis"], under["modalName"]),
    )

    pg.wait_for_timeout(3800)
    mid = toast_state(pg)
    check(
        "x_premodal_toast_paused_3s8",
        _has_needle(mid, "引导完成") and mid["count"] >= 1,
        "隐藏 3.8s 后 count=%d texts=%s" % (mid["count"], mid["texts"]),
    )

    close_modal(pg)
    pg.wait_for_timeout(200)
    after = toast_state(pg)
    check(
        "x_premodal_toast_visible_after_close",
        _driven_visible(after) and _has_needle(after, "引导完成"),
        "关弹窗 0.2s 后 count=%d display=%s checkVis=%s texts=%s" % (after["count"], after["display"], after["firstCheckVis"], after["texts"]),
    )
    pg.screenshot(path=str(EVID / "premodal-toast-after-close.png"))

    pg.wait_for_timeout(1200)
    mid2 = toast_state(pg)
    check(
        "x_premodal_toast_still_there_1s2",
        _driven_visible(mid2) and mid2["count"] >= 1,
        "关弹窗 1.4s 后 count=%d texts=%s" % (mid2["count"], mid2["texts"]),
    )

    pg.wait_for_timeout(2200)
    gone = toast_state(pg)
    check(
        "x_premodal_toast_gone_by_3s6",
        gone["count"] == 0,
        "关弹窗 3.6s 后 count=%d texts=%s" % (gone["count"], gone["texts"]),
    )
    RUNTIME["premodal"] = {"trigger": trig, "under_modal": under, "after_hidden_3s8": mid, "after_close": after, "after_close_1s4": mid2, "end": gone}
    ctx.close()


# --------------- 3) 常态仍是 2.8s 消失 ---------------

def run_default(b):
    ctx, pg = new_page(b, 1440, 900)
    boot(pg)
    enter_game(pg)
    clicked = click_guide_skip(pg)
    trig = wait_toast(pg, "引导完成", 5000)
    t0 = time.time()
    vis0 = clicked and _has_needle(trig, "引导完成") and _driven_visible(trig)

    pg.wait_for_timeout(1200)
    mid = toast_state(pg)
    at12 = _driven_visible(mid) and mid["count"] >= 1

    pg.wait_for_timeout(2400)
    gone = toast_state(pg)
    check(
        "x_visible_default_still_2s8",
        vis0 and at12 and gone["count"] == 0,
        "t=0 visible=%s · 1.2s count=%d · 3.6s count=%d (elapsed=%.2fs) · texts=%s"
        % (vis0, mid["count"], gone["count"], time.time() - t0, trig["texts"]),
    )
    RUNTIME["default"] = {"trigger": trig, "at_1s2": mid, "end": gone}
    ctx.close()


# --------------- 4) 4 条连发 → 上限 3 条、顶掉最旧 ---------------

def run_cap(b):
    ctx, pg = new_page(b, 1440, 900)
    boot(pg)
    enter_game(pg)
    was = pg.evaluate("() => !!window.__laoyou.state.sides.mealDeal")
    open_tab(pg, "shop")
    t1 = DEAL_OFF if was else DEAL_ON
    t2 = DEAL_ON if was else DEAL_OFF
    for _ in range(4):
        click_meal_deal(pg)
        pg.wait_for_timeout(160)
    queued = toast_state(pg)
    # MB77鈥欙細寮圭獥寮€鐫€鏃舵枃妗堝彧鎺掗槦锛堟湭璇绘渶澶?3 鏉★級锛涘叧闂悗鍙樉绀烘渶鏂颁竴鏉°€?
    close_modal(pg)
    pg.wait_for_timeout(140)
    st = toast_state(pg)
    expect = [t2]
    check(
        "x_cap_latest_only",
        st["count"] >= 1 and st["texts"][-1] == t2
        and st.get("visibleCount") == 1 and st.get("visibleTexts") == expect
        and st.get("displayedTexts") == expect,
        "was=%s queued=%d dom_count=%d visible=%s displayed=%s texts=%s expect_only=%s"
        % (was, queued["count"], st["count"], st.get("visibleTexts"), st.get("displayedTexts"), st["texts"], expect),
    )
    RUNTIME["cap"] = {"was": was, "queued": queued, "state": st, "expect": expect}
    ctx.close()


# --------------- 消融自证（只改源码文本，跑完必还原） ---------------

def _mut_timer():
    orig = HUD_TS.read_bytes()
    text = orig.decode("utf-8")
    needle = "const visible = toastWrapShown();"
    if needle not in text:
        return None
    mut = text.replace(needle, "const visible = true; // MB53 mutate: 藏起来也照走计时", 1)
    return orig, mut


def mutate(b, which):
    orig, mut = _mut_timer()
    try:
        HUD_TS.write_bytes(mut.encode("utf-8"))
        ctx, pg = new_page(b, 1440, 900)
        boot(pg)
        enter_game(pg)
        open_tab(pg, "shop")
        click_meal_deal(pg)
        wait_toast(pg, "套餐", 5000)
        pg.wait_for_timeout(3800)
        close_modal(pg)
        pg.wait_for_timeout(400)
        after = toast_state(pg)
        alive = _driven_visible(after) and _has_needle(after, "套餐")
        if alive:
            line = "PASS x_modal_toast_survives  · 消融后关弹窗仍看得见（count=%d texts=%s，红样没红！）" % (after["count"], after["texts"])
            ok_red = False
        else:
            line = "FAIL x_modal_toast_survives  · 关弹窗后 toast 已被删（count=%d，红，符合预期）" % after["count"]
            ok_red = True
        ctx.close()
        print(line, flush=True)
        (EVID / ("mutate-red-%s.txt" % which)).write_text(line + "\n", encoding="utf-8")
        print(("消融自证：%s 红样成立" if ok_red else "消融自证：%s 没红 —— 判据没有判别力！") % which, flush=True)
        return 0 if ok_red else 1
    finally:
        HUD_TS.write_bytes(orig)


def _changed(paths, base="main"):
    try:
        d = subprocess.run(["git", "diff", "--name-only", base, "--"] + paths, cwd=str(ROOT),
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        return [x for x in (d.stdout or "").splitlines() if x.strip()]
    except Exception as exc:  # noqa: BLE001
        return ["git 失败：%s" % exc]


def _sim_changed():
    """批 MB63′（P1251）：sim 的对比基线走 probe_scope.sim_baseline_ref()；None → (None, src, None)。"""
    base, base_src = _S.sim_baseline_ref()
    if base is None:
        return None, base_src, None
    return base, base_src, _changed(["game/src/sim"], base=base)


def main():
    global URL
    probe_watchdog.arm("mb53")
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--mutate", choices=["timer"], default=None)
    args = ap.parse_args()
    URL = args.url
    print("URL", URL, "mutate=%s" % args.mutate, flush=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        if args.mutate:
            # 消融必须跑在 dev（服务源码）上；preview 只是构建产物 ⇒ 显式 SKIP（SKIP ≠ 通过）
            if not dev_guard.serves_source(URL, "liveToasts", "/src/ui/hud.ts", 200000):
                print("SKIP：服务的是构建产物（preview），消融要在 dev 上跑", flush=True)
                b.close()
                return 0
            rc = mutate(b, args.mutate)
            b.close()
            return rc

        run_modal(b)
        run_premodal(b)
        run_default(b)
        run_cap(b)
        b.close()

    sim_base, sim_base_src, sim_changed = _sim_changed()
    css_changed = _changed(["game/src/ui/hud.css"])
    css_text = HUD_CSS.read_text(encoding="utf-8") if HUD_CSS.exists() else ""
    hide_ok = (
        ".dayreport:not([hidden]) ~ #toasts{display:none}" in css_text
        and "html:has(.modal:not([hidden])) #toasts{display:none}" in css_text
    )
    if sim_base is None:
        check("s_sim_untouched", True, "SKIP：" + sim_base_src)
    else:
        other_sim, allow_sim = _S.sim_outside_allowed(sim_changed)
        check("s_sim_untouched", len(other_sim) == 0,
              "基线 %s（%s）· sim 改动 %d 个 %s（登记表 allow-sim.json 允许 %d 个：%s）"
              % (sim_base, sim_base_src, len(sim_changed), sim_changed[:3],
                 len(allow_sim), allow_sim[:3]))
    check("s_css_untouched", hide_ok, "hud.css 改动 %d 个 %s · 两条隐藏规则字面 intact=%s"
          % (len(css_changed), css_changed[:3], hide_ok))
    check("h_no_pageerror", len(PAGE_ERRORS) == 0, "pageerror %d 条 %s" % (len(PAGE_ERRORS), PAGE_ERRORS[:3]))

    ok_all = all(r["ok"] for r in ROWS)
    payload = {"url": URL, "ok": ok_all, "rows": ROWS, "runtime": RUNTIME, "pageErrors": PAGE_ERRORS}
    (EVID / "mb53-probe.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n%d/%d PASS  %s" % (sum(1 for r in ROWS if r["ok"]), len(ROWS), "" if ok_all else "—— 有红"), flush=True)
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
