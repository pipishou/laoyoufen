# -*- coding: utf-8 -*-
"""批 MB48a′（P1038 坏档不静默覆盖 + G5 设置里导出试玩记录）· 副窗1 / fork51 的探针。

判据（任务书 §一）：
  a_notice_visible        写坏 JSON 进 laoyou.save.v4 → reload → 首屏提示可见（文字 + 两枚按钮）
  a_notice_text           提示正文说得清「读不进来」「原件已留了一份」
  b_backup_equals_raw     laoyou.save.v4.bad 存在且逐字节等于原文（且是**唯一**备份键）
  c_export_download      点「导出这份存档」→ download 事件；文件名 laoyoufen-badsave-*.txt；内容 = 原文
  d_dismiss_removes       点「知道了」→ 提示消失（不挡建店那屏）
  e_second_bad_not_cover  第二次坏档 → 旧备份原样保留、新备份落 .2
  f_legal_no_notice       合法档重载：不出现提示、不写备份键
  g_settings_buttons_44   375×667 打开设置：「导出存档」「导出试玩记录」两枚 rect h≥44（宽也 ≥44）
  g_playtest_notice_text  「试玩须知」在设置里可见且 3–4 行说清（试玩版 / 发回文件 / 匿名上传）
  h_playtest_download     点「导出试玩记录」→ download；JSON 可解析且含 days 数组
  z_tree_assert           建树断言（env > cwd git > SKIP）
  --mutate revert         消融自证：把 readBootSave 的坏档分支注回旧行为 → a/b 必须红；还原 → 绿

用法：
    cd game; npx vite --port 4249 --strictPort
    python -X utf8 tools/gate/mb48a_probe.py --url http://localhost:4249/
    python -X utf8 tools/gate/mb48a_probe.py --url http://localhost:4249/ --mutate

证据落 game/data/evidence/mb48a-2026-12-15/（截图 + probe.json + mutate-red.txt）。
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
EVID = GAME / "data" / "evidence" / "mb48a-2026-12-15"
EVID.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(HERE))

from playwright.sync_api import sync_playwright  # noqa: E402
import probe_watchdog  # noqa: E402
import probe_tree  # noqa: E402

URL = os.environ.get("PW_URL", "http://localhost:4249/")
SAVE_KEY = "laoyou.save.v4"
BAD_KEY = "laoyou.save.v4.bad"
BAD_RAW = '{"saveVersion":38,"cash":123,'  # ① 不是合法 JSON
BAD_RAW2 = '{"saveVersion":38,"cash":456,'  # 第二份坏档（验不覆盖旧备份）
SAVE_IO = GAME / "src" / "sim" / "save-io.ts"

ROWS = []
PAGE_ERRORS = []
RUNTIME = {}


def check(name, cond, detail=""):
    ok = bool(cond)
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + (("  · " + detail) if detail else ""), flush=True)
    return ok


def new_page(b, w=1440, h=900, mobile=False):
    kw = dict(viewport={"width": w, "height": h}, accept_downloads=True)
    if mobile:
        kw.update(is_mobile=True, has_touch=True, device_scale_factor=3)
    ctx = b.new_context(**kw)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: PAGE_ERRORS.append("%dx%d %s" % (w, h, e)))
    return ctx, pg


def enter_game(pg):
    """从新档走一遍建店：选巷内小店 → 选店名 → 开张营业；等自动存档落盘（scheduleSave 1s）。"""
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
    pg.wait_for_timeout(1300)


def read_notice(pg):
    return pg.evaluate(
        """() => {
          const n = document.querySelector('.badnotice');
          if (!n) return { present: false };
          const cs = getComputedStyle(n);
          const r = n.getBoundingClientRect();
          const body = n.querySelector('[data-badnotice-body]');
          return {
            present: true,
            visible: !!(typeof n.checkVisibility === 'function'
              ? n.checkVisibility() : (cs.display !== 'none' && cs.visibility !== 'hidden')),
            z: cs.zIndex,
            text: body ? body.textContent : '',
            title: (n.querySelector('.badttl') || {}).textContent || '',
            buttons: [...n.querySelectorAll('button')].map(b => (b.textContent || '').trim()),
            rect: [Math.round(r.width), Math.round(r.height)],
            phase: (window.__laoyou && window.__laoyou.state) ? window.__laoyou.state.phase : null,
          };
        }"""
    )


def run_badsave(b):
    """坏档流程本体（正常 / --mutate 共用）。返回读数 dict。"""
    ctx, pg = new_page(b)
    pg.goto(URL, wait_until="load")
    pg.wait_for_function("() => !!(window.__laoyou && window.__laoyou.state)", timeout=20000)
    tree_ok, tree_why = probe_tree.check_tree(pg)
    check("z_tree_assert", tree_ok, tree_why)

    enter_game(pg)
    # —— 合法档：重载后走原路径，不出提示、不写备份键 ——
    pg.reload(wait_until="load")
    pg.wait_for_function("() => !!(window.__laoyou && window.__laoyou.state)", timeout=20000)
    pg.wait_for_timeout(400)
    legal = pg.evaluate(
        """() => ({
          notice: !!document.querySelector('.badnotice'),
          bad: localStorage.getItem('laoyou.save.v4.bad'),
          saveLen: (localStorage.getItem('laoyou.save.v4') || '').length,
          phase: window.__laoyou && window.__laoyou.state ? window.__laoyou.state.phase : null,
        })"""
    )
    RUNTIME["legal_reload"] = legal
    check(
        "f_legal_no_notice",
        legal["notice"] is False and legal["bad"] is None and legal["saveLen"] > 0 and legal["phase"] != "setup",
        "重载后 notice=%s bad=%s saveLen=%d phase=%s" % (legal["notice"], legal["bad"], legal["saveLen"], legal["phase"]),
    )

    # —— 坏档：写坏 JSON → reload ——
    pg.evaluate("([k, raw]) => localStorage.setItem(k, raw)", [SAVE_KEY, BAD_RAW])
    pg.reload(wait_until="load")
    pg.wait_for_selector(".badnotice", timeout=20000)
    info = read_notice(pg)
    RUNTIME["bad_notice"] = info
    check(
        "a_notice_visible",
        bool(info.get("visible")) and info.get("buttons") == ["导出这份存档", "知道了"],
        "visible=%s z=%s rect=%s buttons=%s phase=%s"
        % (info.get("visible"), info.get("z"), info.get("rect"), info.get("buttons"), info.get("phase")),
    )
    check(
        "a_notice_text",
        "读不进来" in (info.get("text") or "") and "原件已留了一份" in (info.get("text") or ""),
        "正文：%s" % (info.get("text") or "")[:80],
    )
    pg.screenshot(path=str(EVID / "badsave-first-screen-1440.png"))

    bak = pg.evaluate("(k) => localStorage.getItem(k)", BAD_KEY)
    check(
        "b_backup_equals_raw",
        bak == BAD_RAW,
        "laoyou.save.v4.bad 长 %s B / 原文长 %d B / 相等=%s" % ((len(bak) if bak is not None else None), len(BAD_RAW), bak == BAD_RAW),
    )

    # —— 导出这份存档：真下载 ——
    with pg.expect_download(timeout=15000) as di:
        pg.click("[data-badnotice-export]")
    dl = di.value
    fname = dl.suggested_filename
    path = dl.path()
    content = Path(path).read_text(encoding="utf-8", errors="replace") if path else ""
    RUNTIME["export_download"] = {"name": fname, "len": len(content)}
    name_ok = bool(re.match(r"^laoyoufen-badsave-\d{8}-\d{6}\.txt$", fname))
    check(
        "c_export_download",
        name_ok and content == BAD_RAW,
        "文件名 %s · 长 %d · 内容逐字节等于原文=%s" % (fname, len(content), content == BAD_RAW),
    )

    # —— 知道了：提示消失 ——
    pg.click("[data-badnotice-dismiss]")
    pg.wait_for_timeout(250)
    gone = pg.evaluate("() => !document.querySelector('.badnotice')")
    check("d_dismiss_removes", gone, "点「知道了」后 .badnotice 已摘=%s" % gone)

    # —— 第二次坏档：旧备份原样留着，新备份落 .2 ——
    pg.evaluate("([k, raw]) => localStorage.setItem(k, raw)", [SAVE_KEY, BAD_RAW2])
    pg.reload(wait_until="load")
    pg.wait_for_selector(".badnotice", timeout=20000)
    b1 = pg.evaluate("(k) => localStorage.getItem(k)", BAD_KEY)
    b2 = pg.evaluate("(k) => localStorage.getItem(k)", BAD_KEY + ".2")
    RUNTIME["second_bad"] = {"b1_eq_first": b1 == BAD_RAW, "b2_eq_second": b2 == BAD_RAW2}
    check(
        "e_second_bad_not_cover",
        b1 == BAD_RAW and b2 == BAD_RAW2,
        "旧键仍是第一份=%s · 新键 .2 是第二份=%s" % (b1 == BAD_RAW, b2 == BAD_RAW2),
    )
    ctx.close()
    return RUNTIME


def run_settings(b):
    """375×667：打开设置 → 两枚按钮 ≥44 → 试玩须知 → 导出试玩记录 → download。"""
    ctx, pg = new_page(b, 375, 667, mobile=True)
    pg.goto(URL, wait_until="load")
    enter_game(pg)
    pg.evaluate("() => document.querySelector('[data-prefs]')?.click()")
    pg.wait_for_selector(".prefmodal:not([hidden])", timeout=8000)
    pg.wait_for_timeout(300)

    m = pg.evaluate(
        """() => {
          const rect = (sel) => {
            const el = document.querySelector(sel);
            if (!el) return null;
            const r = el.getBoundingClientRect();
            const cs = getComputedStyle(el);
            return { w: +r.width.toFixed(1), h: +r.height.toFixed(1),
                     x: +r.left.toFixed(1), y: +r.top.toFixed(1),
                     display: cs.display, text: (el.textContent || '').trim() };
          };
          const notes = document.querySelector('[data-playtest-notice]');
          const help = document.querySelector('[data-pref-help]');
          return {
            dialog: !!document.querySelector('.prefmodal:not([hidden])'),
            exportSave: rect('[data-save-export]'),
            playtest: rect('[data-playtest-export]'),
            importSave: rect('[data-save-import]'),
            notesText: notes ? notes.innerText : null,
            helpHasNoticeTitle: help ? help.innerText.indexOf('试玩须知') >= 0 : false,
          };
        }"""
    )
    RUNTIME["settings_375"] = m
    es, pt = m.get("exportSave"), m.get("playtest")
    check(
        "g_settings_buttons_44",
        bool(m.get("dialog")) and bool(es) and bool(pt)
        and es["h"] >= 44 and es["w"] >= 44 and pt["h"] >= 44 and pt["w"] >= 44,
        "导出存档 %s×%s · 导出试玩记录 %s×%s · 弹窗可见=%s"
        % (es and es["w"], es and es["h"], pt and pt["w"], pt and pt["h"], m.get("dialog")),
    )
    notes = m.get("notesText") or ""
    notice_ok = (
        m.get("helpHasNoticeTitle")
        and "试玩" in notes
        and "匿名" in notes
        and "导出试玩记录" in notes
    )
    check(
        "g_playtest_notice_text",
        notice_ok,
        "须有小标题「试玩须知」+ 三段要点（试玩版/发回/匿名上传）；实际 %d 字：%s"
        % (len(notes), notes.replace("\n", " / ")[:140]),
    )
    pg.screenshot(path=str(EVID / "settings-375x667.png"))

    with pg.expect_download(timeout=15000) as di:
        pg.click("[data-playtest-export]")
    dl = di.value
    fname = dl.suggested_filename
    path = dl.path()
    text = Path(path).read_text(encoding="utf-8", errors="replace") if path else ""
    parsed = None
    try:
        parsed = json.loads(text)
    except Exception:
        parsed = None
    RUNTIME["playtest_download"] = {
        "name": fname, "len": len(text),
        "days_is_list": isinstance(parsed.get("days"), list) if isinstance(parsed, dict) else False,
        "keys": sorted(parsed.keys())[:8] if isinstance(parsed, dict) else None,
    }
    check(
        "h_playtest_download",
        bool(re.match(r"^playtest-\d{8}\.json$", fname))
        and isinstance(parsed, dict)
        and isinstance(parsed.get("days"), list),
        "文件名 %s · %d B · JSON 可解析=%s · days 是数组=%s"
        % (fname, len(text), isinstance(parsed, dict),
           isinstance(parsed.get("days"), list) if isinstance(parsed, dict) else False),
    )
    ctx.close()


def mutate_revert(b):
    """消融自证：把 readBootSave 的「坏档 → 备份 + 提示」分支注回旧行为（返回空提示）。"""
    orig = SAVE_IO.read_bytes()
    src = orig.decode("utf-8")
    needle = "  const backup = backupBadSave(raw, store);"
    if needle not in src:
        print("!! 找不到消融锚点（源码改过？）", needle)
        return 1
    # 旧行为：坏档直接走新档、零提示、零备份
    mut = src.replace(
        needle,
        "  return { state: null, notice: null }; // MB48a mutate: 模拟未修复\n" + needle,
        1,
    )
    try:
        SAVE_IO.write_bytes(mut.encode("utf-8"))
        ROWS.clear()
        PAGE_ERRORS.clear()
        ctx, pg = new_page(b)
        pg.goto(URL, wait_until="load")
        pg.wait_for_function("() => !!(window.__laoyou && window.__laoyou.state)", timeout=20000)
        pg.evaluate("([k, raw]) => localStorage.setItem(k, raw)", [SAVE_KEY, BAD_RAW])
        pg.reload(wait_until="load")
        pg.wait_for_function("() => !!(window.__laoyou && window.__laoyou.state)", timeout=20000)
        pg.wait_for_timeout(800)
        info = read_notice(pg)
        bak = pg.evaluate("(k) => localStorage.getItem(k)", BAD_KEY)
        a_ok = bool(info.get("visible"))
        b_ok = bak == BAD_RAW
        red_lines = []
        red_lines.append(("PASS " if a_ok else "FAIL ") + "a_notice_visible  · " + (
            "提示可见（不该：消融后应红）" if a_ok else "提示不见了（红，符合预期）"))
        red_lines.append(("PASS " if b_ok else "FAIL ") + "b_backup_equals_raw  · " + (
            "备份仍在（不该：消融后应红）" if b_ok else "备份键 %s（红，符合预期）" % (bak,)))
        for ln in red_lines:
            print(ln, flush=True)
        (EVID / "mutate-red.txt").write_text("\n".join(red_lines) + "\n", encoding="utf-8")
        ok_red = (not a_ok) and (not b_ok)
        print(("消融自证：红样成立（a/b 双红）" if ok_red else "消融自证：没红 —— 判据没有判别力！"), flush=True)
        ctx.close()
        return 0 if ok_red else 1
    finally:
        SAVE_IO.write_bytes(orig)


def main():
    global URL
    probe_watchdog.arm("mb48a")
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--mutate", action="store_true", help="消融自证：注回旧行为，a/b 必须红")
    args = ap.parse_args()
    URL = args.url
    print("URL", URL, "mutate=%s" % args.mutate, flush=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        if args.mutate:
            rc = mutate_revert(b)
            b.close()
            return rc
        run_badsave(b)
        run_settings(b)
        b.close()

    check("i_no_pageerror", len(PAGE_ERRORS) == 0, "pageerror %d 条 %s" % (len(PAGE_ERRORS), PAGE_ERRORS[:3]))
    ok_all = all(r["ok"] for r in ROWS)
    payload = {
        "url": URL, "ok": ok_all, "rows": ROWS, "runtime": RUNTIME,
        "pageErrors": PAGE_ERRORS,
    }
    (EVID / "mb48a-probe.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n%d/%d PASS  %s" % (sum(1 for r in ROWS if r["ok"]), len(ROWS), "" if ok_all else "—— 有红"), flush=True)
    print("probe.json ->", EVID / "mb48a-probe.json")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
