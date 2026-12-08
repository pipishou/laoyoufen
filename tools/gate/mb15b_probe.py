# -*- coding: utf-8 -*-
"""批 MB15′ 探针（P843 + P844）：事件弹窗的关闭叉与正文可滚。

两条缺口的历史：
  P843 —— 事件弹窗只有「选一项」一条路（批 MB14′ 普查实测 `.eventbox` 内 `closeX = 0`），
          玩家不想管这件事就只能随便点一个、白掏钱。
  P844 —— `.eventbox` 没有 max-height / overflow，正文一变长就顶出视口、无处可滚。

关闭语义（主窗拍板，本探针把它钉住）：**关闭 = 不理会** —— 不结算、不扣钱、不给好处，
但必须清 `pending`。因为 `tickMinute` 与 `main.ts` 的 `onMinute` 都因 `pending` 停表，
只把弹窗 `hidden = true` 会把时钟冻死 —— 这正是 `d_hidden_only_freezes` 要演示的错法。

用法：
    python -X utf8 tools/gate/mb15b_probe.py --url http://localhost:4247/
    python -X utf8 tools/gate/mb15b_probe.py --skip-runs      # 只跑源码/结构判据（快）
"""
import argparse
import io
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
GAME = os.path.join(ROOT, "game")
HUD_TS = os.path.join(GAME, "src", "ui", "hud.ts")
HUD_CSS = os.path.join(GAME, "src", "ui", "hud.css")
EVENTS_TS = os.path.join(GAME, "src", "sim", "events.ts")
MAIN_TS = os.path.join(GAME, "src", "main.ts")

OUT = os.path.join(GAME, "data", "evidence", "mb15b-2026-12-08", "probe")
URL = os.environ.get("PW_URL", "http://localhost:4247/")

EVENT_ID = "rival_shop"     # 数据源里真实存在的一件（别手写死 id，MB14′ 踩过）
TAP_MIN = 43.5              # 44 屏幕像素，留 0.5 的亚像素余量
LONG_TEXT = 900             # 注入的长正文（字）

CHECKS = []


def check(name, ok, detail=""):
    CHECKS.append({"name": name, "ok": bool(ok), "detail": detail})
    return bool(ok)


def read(path):
    with io.open(path, encoding="utf-8") as f:
        return f.read().replace("\r\n", "\n")


def code_only(text, comment="#"):
    """剥掉整行注释与块注释：病史注释里故意留着反例说明，断言要看代码。"""
    text = re.sub(r"/\*[\s\S]*?\*/", "", text)
    keep = []
    for ln in text.split("\n"):
        s = ln.lstrip()
        if s.startswith(comment) or s.startswith("//"):
            continue
        keep.append(ln)
    return "\n".join(keep)


def rule_body(css, selector):
    at = css.find(selector + " {")
    if at < 0:
        return ""
    open_at = css.find("{", at)
    close_at = css.find("}", open_at)
    return css[open_at + 1:close_at]


def function_body(src, name):
    at = src.find("export function " + name)
    if at < 0:
        return ""
    end = src.find("\n}", at)
    return src[at:end + 2] if end > 0 else ""


# ---------------- A 组：源码契约 ----------------

def part_source():
    hud = code_only(read(HUD_TS))
    css = read(HUD_CSS)
    ev = code_only(read(EVENTS_TS))
    main = code_only(read(MAIN_TS))

    box_at = hud.find('<div class="eventbox card">')
    inner = hud[box_at:hud.find("</div>`;", box_at)] if box_at >= 0 else ""
    close_at = inner.find("data-evt-close")
    check(
        "a_close_button",
        close_at > 0
        and close_at < inner.find('class="eventtag"')
        and inner.find("data-evt-choices") > close_at
        and 'aria-label="不理会这次的事，关闭弹窗"' in inner,
        "叉在 .eventbox 第一层（eventtag 之前、choices 容器之外）且带 aria-label",
    )

    body = function_body(ev, "dismissEvent")
    check(
        "a_dismiss_fn",
        bool(body)
        and "pending = null" in body
        and "lastFired" not in body
        and "count +=" not in body
        and "seen.push" not in body,
        "dismissEvent 清 pending；不写 lastFired / count / seen",
    )

    note = rule_body(css, ".evtnote")
    note_txt = ""
    m = re.search(r'class="evtnote">([^<]+)<', hud)
    if m:
        note_txt = m.group(1)
    check(
        "a_note_text",
        "不理会" in note_txt and "不结算" in note_txt and "flex: 0 0 auto" in note,
        "常驻说明：%s" % note_txt,
    )

    check(
        "a_pause_kept",
        "if (pending && EVENTS_BY_ID.has(pending.id)) return;" in main,
        "停表那行还在（关闭必须清 pending 才能恢复时钟）",
    )

    box = rule_body(css, ".eventbox")
    ebody = rule_body(css, ".eventbody")
    check(
        "a_css_scroll",
        # 批 MB16′（解 P853）：24 舞台 px 在 320 档只有 13.3 屏幕 px ⇒ 改成 30 * var(--stage-inv)。
        # 这里只守「以 100% 为基准的封顶还在」，具体表达式由 mb16b_probe / mb16b.test.ts 钉死。
        re.search(r"max-height: calc\(100% - \d+px \* var\(--stage-inv, 1\)\)", box) is not None
        and "calc(100% - 24px)" not in box
        and "overflow: hidden" in box
        and "flex-direction: column" in box
        and "overflow-y: auto" in ebody
        and "min-height: 0" in ebody,
        "盒子封顶 + 正文自己滚（min-height:0 在）",
    )


# ---------------- B 组：单测 ----------------

def part_tests():
    proc = subprocess.run(
        ["npx", "vitest", "run", "tools/mb15b.test.ts"],
        cwd=GAME, capture_output=True, text=True, encoding="utf-8",
        errors="replace", shell=True,
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    m = re.search(r"Tests\s+(\d+)\s+passed", out)
    n = int(m.group(1)) if m else 0
    check("b_tests", n >= 8 and "failed" not in out, "mb15b.test.ts %d passed（要求 ≥8）" % n)


# ---------------- 运行时助手 ----------------

ENTER = """
() => {
  const card = document.querySelector('.sitecard[data-site="alley"]');
  if (card) card.click();
  const chip = document.querySelector('[data-chips] .chip');
  if (chip) chip.click();
  const go = document.querySelector('[data-open]');
  if (go) go.click();
  return document.querySelector('.setup') ? 'setup-still' : 'ok';
}
"""

PIN = """
(eid) => {
  const L = window.__laoyou;
  if (!L) return 'no-hook';
  L.state.events.pending = { id: eid, absDay: 0 };
  L.refresh();
  return 'pinned';
}
"""

CLOSE_INFO = """
() => {
  const btn = document.querySelector('[data-evt-close]');
  const modal = document.querySelector('.eventmodal');
  const box = document.querySelector('.eventmodal .eventbox');
  if (!btn || !modal || !box) return null;
  const r = btn.getBoundingClientRect();
  const b = box.getBoundingClientRect();
  return {
    w: r.width, h: r.height,
    x: r.x, y: r.y, right: r.right, bottom: r.bottom,
    visible: !modal.hidden && r.width > 0 && r.height > 0,
    vw: window.innerWidth, vh: window.innerHeight,
    boxH: b.height, boxBottom: b.bottom,
    note: (document.querySelector('.eventmodal .evtnote') || {}).textContent || '',
    pending: window.__laoyou.state.events.pending,
  };
}
"""

SNAP = """
() => {
  const s = window.__laoyou.state;
  return {
    cash: s.cash, rep: s.reputation, count: s.events.count,
    minute: s.flow.minuteOfDay,
    log: s.events.log.slice(0, 2).map((e) => e.result),
    logLen: s.events.log.length,
    pending: s.events.pending ? s.events.pending.id : null,
    hidden: document.querySelector('.eventmodal').hidden,
  };
}
"""

LONG = """
(n) => {
  const body = document.querySelector('[data-evt-body]');
  body.textContent = '今天街上人多，队伍一直排到巷口。'.repeat(n);
  const box = document.querySelector('.eventmodal .eventbox');
  const choices = document.querySelector('[data-evt-choices]');
  const br = box.getBoundingClientRect();
  const cr = choices.getBoundingClientRect();
  const sh = body.scrollHeight, ch = body.clientHeight;
  body.scrollTop = 1e6;
  const top = body.scrollTop;
  body.scrollTop = 0;
  return {
    sh, ch, scrolled: top, ratio: ch ? +(sh / ch).toFixed(2) : 0,
    boxBottom: br.bottom, choicesBottom: cr.bottom,
    vh: window.innerHeight, vw: window.innerWidth,
    boxH: br.height,
  };
}
"""

MINUTE = "() => window.__laoyou.state.flow.minuteOfDay"


def open_page(browser, w, h):
    ctx = browser.new_context(viewport={"width": w, "height": h})
    pg = ctx.new_page()
    pg.goto(URL, wait_until="domcontentloaded")
    pg.wait_for_selector(".sitecard", timeout=20000)
    pg.evaluate(ENTER)
    pg.wait_for_timeout(400)
    pg.evaluate("() => document.querySelector('[data-openpill]')?.click()")
    pg.wait_for_function("() => window.__laoyou && window.__laoyou.state.phase === 'open'", timeout=15000)
    return ctx, pg


def pin(pg):
    res = pg.evaluate(PIN, EVENT_ID)
    pg.wait_for_selector("[data-evt-close]", timeout=8000)
    pg.wait_for_timeout(150)
    return res


def js_click(pg, sel):
    pg.evaluate("(s) => document.querySelector(s).click()", sel)
    pg.wait_for_timeout(120)


# ---------------- C 组：运行时 ----------------

def part_runtime(browser):
    # ① 320 / 375 两档：叉可见、两边 ≥44 屏幕 px、常驻说明在
    for w, h in ((320, 640), (375, 667)):
        ctx, pg = open_page(browser, w, h)
        pin(pg)
        info = pg.evaluate(CLOSE_INFO)
        tag = "%dx%d" % (w, h)
        ok = bool(info) and info["visible"] and info["w"] >= TAP_MIN and info["h"] >= TAP_MIN
        ok = ok and info["right"] <= info["vw"] + 0.5 and info["bottom"] <= info["vh"] + 0.5
        check("c_close_visible[%s]" % tag, ok,
              "%.1f×%.1f 屏幕 px · 右下 (%.1f,%.1f) · 视口 %d×%d"
              % (info["w"], info["h"], info["right"], info["bottom"], info["vw"], info["vh"]) if info else "没量到")

        # ② 关闭前后：现金/声望/count 不变、日志多一条含「没理会」
        before = pg.evaluate(SNAP)
        js_click(pg, "[data-evt-close]")
        pg.wait_for_timeout(200)
        after = pg.evaluate(SNAP)
        check(
            "c_close_works[%s]" % tag,
            after["pending"] is None and after["hidden"] is True,
            "pending %s → %s · 弹窗 hidden=%s" % (before["pending"], after["pending"], after["hidden"]),
        )
        check(
            "c_no_side_effect[%s]" % tag,
            after["cash"] == before["cash"] and after["rep"] == before["rep"] and after["count"] == before["count"],
            "现金 %s→%s · 声望 %s→%s · 结算次数 %s→%s"
            % (before["cash"], after["cash"], before["rep"], after["rep"], before["count"], after["count"]),
        )
        check(
            "c_log_written[%s]" % tag,
            after["logLen"] == before["logLen"] + 1 and "没理会" in (after["log"][0] or ""),
            "日志 %d→%d 条 · 首条「%s」" % (before["logLen"], after["logLen"], (after["log"][0] or "")[:18]),
        )
        ctx.close()

    # ③ 320：长正文能滚，滚到底后选项与盒子都还在视口里
    ctx, pg = open_page(browser, 320, 640)
    pin(pg)
    m = pg.evaluate(LONG, LONG_TEXT)
    scrolled = pg.evaluate("() => { const b = document.querySelector('[data-evt-body]'); b.scrollTop = 1e6; return b.scrollTop; }")
    ok = m["sh"] > m["ch"] and scrolled > 0 and m["choicesBottom"] <= m["boxBottom"] + 0.5 and m["boxBottom"] <= m["vh"] + 0.5
    check("c_body_scrolls", m["sh"] > m["ch"] and scrolled > 0,
          "正文 sh/ch = %d/%d（%.2f 倍）· 滚到底 scrollTop=%.1f" % (m["sh"], m["ch"], m["ratio"], scrolled))
    check("c_choices_visible", ok,
          "选项底 %.1f ≤ 盒子底 %.1f ≤ 视口 %d（盒子高 %.1f）" % (m["choicesBottom"], m["boxBottom"], m["vh"], m["boxH"]))
    ctx.close()

    # ④ 停表回归 + Esc 关闭
    ctx, pg = open_page(browser, 375, 667)
    # 先让时钟走一分钟：不然「0 → 0」分不清「停表」与「表本来就没动」
    pg.wait_for_timeout(1300)
    pin(pg)
    a = pg.evaluate(MINUTE)
    pg.wait_for_timeout(1500)
    b = pg.evaluate(MINUTE)
    check("c_pause_regression", a >= 1 and a == b, "弹窗挂着 1.5 s：分钟 %d → %d（不动才对）" % (a, b))
    pg.keyboard.press("Escape")
    pg.wait_for_timeout(250)
    st = pg.evaluate(SNAP)
    check("c_esc_closes", st["pending"] is None and st["hidden"] is True,
          "Esc 后 pending=%s · hidden=%s" % (st["pending"], st["hidden"]))
    ctx.close()

    # ⑤ 判别力：只 hidden 不改 state ⇒ 时钟冻死（错误做法的现象）
    ctx, pg = open_page(browser, 375, 667)
    pin(pg)
    pg.evaluate("() => { document.querySelector('.eventmodal').hidden = true; }")
    t0 = pg.evaluate(MINUTE)
    pg.wait_for_timeout(1500)
    t1 = pg.evaluate(MINUTE)
    st = pg.evaluate(SNAP)
    frozen = t0 == t1 and st["pending"] == EVENT_ID
    # 再用真路径收尾，确认时钟恢复
    pg.evaluate("() => { document.querySelector('.eventmodal').hidden = false; }")
    js_click(pg, "[data-evt-close]")
    pg.wait_for_timeout(1300)
    t2 = pg.evaluate(MINUTE)
    check("d_hidden_only_freezes", frozen and t2 > t1,
          "只 hidden：分钟 %d→%d（停住）、pending 仍是 %s；改走 dismissEvent 后 %d→%d"
          % (t0, t1, st["pending"], t1, t2))
    ctx.close()


def part_selfcheck(path):
    ok = all(c["ok"] for c in CHECKS) and os.path.exists(path)
    check("e_probe_json", ok, "本轮 %d 条全 true 且 probe.json 已落盘" % len(CHECKS))


def main():
    global URL, OUT
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--out-dir", default=OUT)
    ap.add_argument("--skip-runs", action="store_true", help="只跑源码/结构判据")
    args = ap.parse_args()
    URL = args.url
    OUT = args.out_dir
    os.makedirs(OUT, exist_ok=True)
    json_path = os.path.join(OUT, "probe.json")

    part_source()
    part_tests()
    if not args.skip_runs:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                part_runtime(browser)
            finally:
                browser.close()
    part_selfcheck(json_path)

    with io.open(json_path, "w", encoding="utf-8") as f:
        json.dump({"url": URL, "checks": CHECKS}, f, ensure_ascii=False, indent=2)

    bad = [c for c in CHECKS if not c["ok"]]
    for c in CHECKS:
        print("%s %s · %s" % ("✓" if c["ok"] else "✗", c["name"], c["detail"]))
    print("%d/%d true · %s" % (len(CHECKS) - len(bad), len(CHECKS), URL))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
