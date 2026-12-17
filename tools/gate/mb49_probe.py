# -*- coding: utf-8 -*-
"""批 MB49′（P1154 设置里「上传试玩记录」+ 状态实况 / P1153 试玩须知首屏可见 / P1151 坏档导出旁注 / P1152 坏档备份清单）
· 副窗1 / fork51 的探针。

判据（任务书 fork51-mb49.md）：
  a_upload_button_44      375×667 与 1440×900 打开设置：「上传试玩记录」一枚，rect h≥44（宽也 ≥44），
                          落在 [data-prefs-body] 里；文案 == 上传试玩记录
  b_upload_state_text     状态实况句非空、与事实一致（读 uploadEnabled()/uploadPending()/summary().minutes）：
                          开着且未到 10 分钟 → 含「自动上传开着」+「玩够 10 分钟」+ 当前分钟数
  c_notice_or_hint        375×667 首屏：试玩须知 4 行齐全；且（须知在某个滚动容器的可见框里
                          OR 页脚那行「试玩须知在下面…」指引可见）—— 按裁剪祖先算，不看 window 视口骗人
  d_upload_success        mock 200 {id}：点「上传试玩记录」→ 状态栏「试玩记录已上传（编号 …）」and data-save-ok=1
  e_upload_failure        mock 500：点上传 → 「没传上去（http_500（服务器回 500）），之后联网会自动补」；
                          状态实况刷新为「上次没传成功：http_500…」
  f_badsave_list          注入两份坏档备份（.bad / .bad.2）→ 设置里列出两条：名字「坏档备份」「坏档备份 2」、
                          键名、字节数；下载按钮 h≥44；逐份下载内容 == 原文；第二份文件名带 -2
  g_badsave_hint          坏档首屏提示里那行旁注（「不是能『导入存档』的档」）可见；导出文件名 .txt
  h_no_pageerror          pageerror 0 条
  s_sim_untouched         `git diff <基线ref> -- game/src/sim` 为空（基线：env LAOYOU_SIM_BASELINE →
                          本地 main → origin/main；批 MB61′ P1233 起不再依赖 origin/main 是否推送）
  z_tree_assert           建树断言（env > cwd git > SKIP；由 probe_tree 给）
  --mutate upload|hint|state  消融自证（只在 dev 上跑）：
                          upload → 拆掉上传行 ⇒ a 必红
                          hint   → 拆掉页脚指引 ⇒ c 必红（须知本身仍被滚出）
                          state  → 拆掉状态实况行 ⇒ b 必红

用法：
    cd game; $env:VITE_API_BASE='/laoyou-api'; npx vite --port 4253 --strictPort
    python -X utf8 tools/gate/mb49_probe.py --url http://localhost:4253/
    python -X utf8 tools/gate/mb49_probe.py --url http://localhost:4253/ --mutate upload

dev 没设 VITE_API_BASE 时 uploadEnabled() false ⇒ d/e 两项记 SKIP（不算红，也不假装验过）。
证据落 game/data/evidence/mb49-2026-12-15/。
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
EVID = GAME / "data" / "evidence" / "mb49-2026-12-15"
EVID.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(HERE))

from playwright.sync_api import sync_playwright  # noqa: E402
import dev_guard  # noqa: E402
import probe_watchdog  # noqa: E402
import probe_tree  # noqa: E402
import probe_scope as _S  # noqa: E402

URL = os.environ.get("PW_URL", "http://localhost:4253/")
HUD_TS = GAME / "src" / "ui" / "hud.ts"
SAVE_KEY = "laoyou.save.v4"
BAD_KEY = "laoyou.save.v4.bad"
BAD_RAW = '{"saveVersion":38,"cash":123,'
API_GLOB = "**/laoyou-api/playtest"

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
    # 批 MB50′ 后 sw.js 会 skipWaiting + clients.claim 抢走页面；被 SW 接管的 fetch 不走
    # Playwright 的 ctx.route ⇒ mock 200/500 失效（实测 http_404）。这里把 SW 挡掉，路由才生效。
    kw = dict(viewport={"width": w, "height": h}, accept_downloads=True, service_workers="block")
    if mobile:
        kw.update(is_mobile=True, has_touch=True, device_scale_factor=3)
    ctx = b.new_context(**kw)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: PAGE_ERRORS.append("%dx%d %s" % (w, h, e)))
    return ctx, pg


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
    pg.wait_for_timeout(500)


def open_settings(pg):
    pg.evaluate("() => document.querySelector('[data-prefs]')?.click()")
    pg.wait_for_selector(".prefmodal:not([hidden])", timeout=8000)
    pg.wait_for_timeout(250)


def close_settings(pg):
    pg.evaluate("() => document.querySelector('[data-prefs-dismiss]')?.click()")
    pg.wait_for_timeout(200)


# 「在这块裁剪容器里看不看得见」—— 不能只看 window 视口：prefbody/prefhelp 自己是滚动盒，
# 里面的东西 rect 落在 window 内也可能早被祖先 overflow 裁掉了（P1153 的坑）。
VIS_JS = """
  window.__mb49vis = function (sel) {
    const el = document.querySelector(sel);
    if (!el) return null;
    const r = el.getBoundingClientRect();
    const cs = getComputedStyle(el);
    let clippedBy = null;
    let node = el.parentElement;
    while (node && node !== document.body) {
      const s = getComputedStyle(node);
      if (/(hidden|auto|scroll)/.test(s.overflowY)) {
        const pr = node.getBoundingClientRect();
        if (r.top < pr.top - 0.5 || r.bottom > pr.bottom + 0.5) {
          clippedBy = (node.getAttribute('class') || node.tagName || '') + '[' + Math.round(pr.top) + ',' + Math.round(pr.bottom) + ']';
          break;
        }
      }
      node = node.parentElement;
    }
    const inViewport = r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth;
    return {
      x: +r.left.toFixed(1), y: +r.top.toFixed(1), w: +r.width.toFixed(1), h: +r.height.toFixed(1),
      bottom: +r.bottom.toFixed(1), inViewport: inViewport, clippedBy: clippedBy,
      display: cs.display,
      visible: cs.display !== 'none' && cs.visibility !== 'hidden' && r.height > 0 && inViewport && !clippedBy,
      text: (el.textContent || '').replace(/\\s+/g, ' ').trim().slice(0, 200)
    };
  };
"""

SETTINGS_JS = VIS_JS + """
  () => {
    const vis = window.__mb49vis;
    const rows = [...document.querySelectorAll('[data-prefs-body] .prefrow')];
    const names = rows.map(r => ((r.querySelector('.prefname') || {}).textContent || '').trim());
    const notice = document.querySelector('[data-playtest-notice]');
    return {
      dialog: !!document.querySelector('.prefmodal:not([hidden])'),
      upload: vis('[data-playtest-upload]'),
      state: vis('[data-upload-state]'),
      hint: vis('[data-playtest-hint]'),
      notice: vis('[data-playtest-notice]'),
      noticeLines: notice ? notice.children.length : 0,
      exportBtn: vis('[data-playtest-export]'),
      inPrefBody: (() => {
        const b = document.querySelector('[data-playtest-upload]');
        const body = document.querySelector('[data-prefs-body]');
        return !!(b && body && body.contains(b));
      })(),
      rowNames: names,
      minutes: (window.__laoyou && window.__laoyou.summary) ? window.__laoyou.summary().minutes : -1,
      online: !!(window.__laoyou && window.__laoyou.online && window.__laoyou.online()),
      pending: (window.__laoyou && window.__laoyou.pending) ? window.__laoyou.pending() : null,
    };
  }
"""


def read_settings(pg):
    return pg.evaluate(SETTINGS_JS)


def wait_minutes(pg, need=12, max_s=120):
    """开门 + ×16 速，等累计分钟数到 need（uploadPlaytest 有 10 分钟门槛，force 也不跳过它）。"""
    pg.evaluate("() => document.querySelector('[data-speed=\"16\"]')?.click()")
    pg.evaluate("() => { const b = document.querySelector('[data-openpill]'); if (b && !b.disabled) b.click(); }")
    t0 = time.time()
    m = -1
    while time.time() - t0 < max_s:
        m = pg.evaluate("() => window.__laoyou && window.__laoyou.summary ? window.__laoyou.summary().minutes : -1")
        if m >= need:
            break
        pg.wait_for_timeout(600)
    return m


def run_settings(b):
    """375×667：上传行 / 状态实况 / 须知指引 / 成功与失败两条上传回执 / 坏档备份清单。"""
    ctx, pg = new_page(b, 375, 667, mobile=True)
    pg.goto(URL, wait_until="load")
    pg.wait_for_function("() => !!(window.__laoyou && window.__laoyou.state)", timeout=20000)
    tree_ok, tree_why = probe_tree.check_tree(pg)
    check("z_tree_assert", tree_ok, tree_why)

    # sim 一个字节也不许动（批 MB61′ P1233：按基线 ref 判，不看 origin/main 有没有 push）
    base, base_src = _S.sim_baseline_ref()
    if base is None:
        check("s_sim_untouched", True, "SKIP：%s" % base_src)
    else:
        try:
            diff = subprocess.run(
                ["git", "diff", "--name-only", base, "--", "game/src/sim"],
                cwd=str(ROOT), capture_output=True, text=True, timeout=30,
            ).stdout.strip()
        except Exception as exc:  # noqa: BLE001
            diff = "git 失败：%s" % exc
        check("s_sim_untouched", diff == "",
              "git diff %s -- game/src/sim = %r（基线来源：%s）" % (base, diff[:160], base_src))

    enter_game(pg)
    open_settings(pg)
    m = read_settings(pg)
    RUNTIME["settings_375_first"] = m

    up = m.get("upload") or {}
    check(
        "a_upload_button_44",
        bool(up.get("text") == "上传试玩记录")
        and up.get("h", 0) >= 44 and up.get("w", 0) >= 44 and bool(m.get("inPrefBody")),
        "「上传试玩记录」%s×%s · 在 prefbody 里=%s · 行名=%s"
        % (up.get("w"), up.get("h"), m.get("inPrefBody"), m.get("rowNames")),
    )
    st = m.get("state") or {}
    state_text = st.get("text") or ""
    if not m.get("online"):
        b_ok = "没配上报地址" in state_text
    elif m.get("pending"):
        b_ok = ("上次没传成功" in state_text) and (str(m.get("pending")) in state_text)
    elif 0 <= (m.get("minutes") or 0) < 10:
        b_ok = ("自动上传开着" in state_text) and ("玩够 10 分钟" in state_text) and (str(int(m.get("minutes"))) in state_text)
    else:
        b_ok = "自动上传开着" in state_text
    check(
        "b_upload_state_text",
        len(state_text) > 8 and b_ok,
        "online=%s pending=%s minutes=%s · 状态句：%s"
        % (m.get("online"), m.get("pending"), m.get("minutes"), state_text[:120]),
    )

    hint = m.get("hint") or {}
    notice = m.get("notice") or {}
    c_ok = (m.get("noticeLines") == 4) and (
        bool(notice.get("visible")) or (bool(hint.get("visible")) and "试玩须知" in (hint.get("text") or ""))
    )
    check(
        "c_notice_or_hint",
        c_ok,
        "须知 %d 行 · 须知可见=%s（被裁 %s）· 指引可见=%s y=%s h=%s（被裁 %s）· 指引：%s"
        % (
            m.get("noticeLines", 0), notice.get("visible"), notice.get("clippedBy"),
            hint.get("visible"), hint.get("y"), hint.get("h"), hint.get("clippedBy"),
            (hint.get("text") or "")[:60],
        ),
    )
    pg.screenshot(path=str(EVID / "settings-375x667.png"))

    # 1440×900 也量一次按钮高度
    close_settings(pg)
    pg.set_viewport_size({"width": 1440, "height": 900})
    pg.wait_for_timeout(400)
    open_settings(pg)
    m2 = read_settings(pg)
    RUNTIME["settings_1440"] = m2
    u2 = m2.get("upload") or {}
    check(
        "a2_upload_button_44_1440",
        bool(u2.get("text") == "上传试玩记录") and u2.get("h", 0) >= 44 and u2.get("w", 0) >= 44,
        "1440×900：%s×%s" % (u2.get("w"), u2.get("h")),
    )
    close_settings(pg)
    pg.set_viewport_size({"width": 375, "height": 667})
    pg.wait_for_timeout(300)

    # —— 上传：mock 200 / mock 500 ——
    if not m.get("online"):
        skip("d_upload_success", "dev 没设 VITE_API_BASE（uploadEnabled() false），上传分支留给带 API_BASE 的跑法")
        skip("e_upload_failure", "同上")
    else:
        mode = {"status": 200, "id": "mb49probe"}

        def handler(route):
            if mode["status"] == 200:
                route.fulfill(status=200, content_type="application/json", body=json.dumps({"id": mode["id"]}))
            else:
                route.fulfill(status=mode["status"], content_type="application/json", body='{"error":"boom"}')

        ctx.route(API_GLOB, handler)
        minutes = wait_minutes(pg, 12, 120)
        RUNTIME["minutes_before_upload"] = minutes
        open_settings(pg)
        pg.evaluate("() => document.querySelector('[data-playtest-upload]')?.click()")
        pg.wait_for_function(
            "() => { const s = document.querySelector('[data-save-status]'); return s && s.textContent.indexOf('已上传') >= 0; }",
            timeout=15000,
        )
        r1 = pg.evaluate(
            """() => ({
              status: (document.querySelector('[data-save-status]') || {}).textContent || '',
              saveOk: (document.querySelector('[data-save-status]') || {}).dataset ? document.querySelector('[data-save-status]').dataset.saveOk : null,
              state: (document.querySelector('[data-upload-state]') || {}).textContent || '',
            })"""
        )
        RUNTIME["upload_success"] = r1
        check(
            "d_upload_success",
            "试玩记录已上传" in r1["status"] and "mb49probe" in r1["status"] and r1["saveOk"] == "1",
            "状态栏：%s · saveOk=%s · 状态句：%s" % (r1["status"][:80], r1["saveOk"], r1["state"][:60]),
        )

        mode["status"] = 500
        pg.evaluate("() => document.querySelector('[data-playtest-upload]')?.click()")
        pg.wait_for_function(
            "() => { const s = document.querySelector('[data-save-status]'); return s && s.textContent.indexOf('没传上去') >= 0; }",
            timeout=15000,
        )
        pg.wait_for_timeout(300)
        r2 = pg.evaluate(
            """() => ({
              status: (document.querySelector('[data-save-status]') || {}).textContent || '',
              saveOk: document.querySelector('[data-save-status]') ? document.querySelector('[data-save-status]').dataset.saveOk : null,
              state: (document.querySelector('[data-upload-state]') || {}).textContent || '',
              pending: window.__laoyou && window.__laoyou.pending ? window.__laoyou.pending() : null,
            })"""
        )
        RUNTIME["upload_failure"] = r2
        check(
            "e_upload_failure",
            "没传上去" in r2["status"] and "http_500" in r2["status"] and "之后联网会自动补" in r2["status"]
            and r2.get("pending") == "http_500" and "上次没传成功" in r2["state"] and "http_500" in r2["state"],
            "状态栏：%s · pending=%s · 状态句：%s" % (r2["status"][:80], r2.get("pending"), r2["state"][:80]),
        )
        ctx.unroute(API_GLOB)

    # —— 坏档备份清单：注入两份 → 关开设置 → 列表 + 逐份下载 ——
    close_settings(pg)
    raw_a = '{"broken":"first"}'
    raw_b = "0123456789" * 3 + "tail"
    pg.evaluate(
        "([a, b]) => { localStorage.setItem('laoyou.save.v4.bad', a); localStorage.setItem('laoyou.save.v4.bad.2', b); }",
        [raw_a, raw_b],
    )
    open_settings(pg)
    lst = pg.evaluate(
        """() => {
          const rows = [...document.querySelectorAll('[data-badsave-key]')].map((el) => {
            const btn = el.querySelector('button');
            const r = btn ? btn.getBoundingClientRect() : null;
            return {
              key: el.getAttribute('data-badsave-key'),
              name: ((el.querySelector('.prefname') || {}).textContent || '').trim(),
              text: (el.textContent || '').replace(/\\s+/g, ' ').trim(),
              btn: r ? { h: +r.height.toFixed(1), w: +r.width.toFixed(1) } : null,
            };
          });
          return {
            rows,
            head: (() => { const r0 = document.querySelector('[data-badsave-key]'); const h = r0 ? r0.previousElementSibling : null; return h ? (h.textContent || '').replace(/\\s+/g, ' ').trim() : ''; })(),
          };
        }"""
    )
    RUNTIME["badsave_list"] = lst
    rows = lst.get("rows") or []
    keys_ok = [r["key"] for r in rows] == [BAD_KEY, BAD_KEY + ".2"]
    names_ok = [r["name"] for r in rows] == ["坏档备份", "坏档备份 2"]
    lens_ok = (
        len(rows) == 2
        and (str(len(raw_a)) in rows[0]["text"])
        and (str(len(raw_b)) in rows[1]["text"])
    )
    btns_ok = all(r.get("btn") and r["btn"]["h"] >= 44 and r["btn"]["w"] >= 44 for r in rows)
    check(
        "f_badsave_list",
        keys_ok and names_ok and lens_ok and btns_ok,
        "行数=%d 键=%s 名字=%s 长度在行里=%s 按钮≥44=%s 表头=%s"
        % (len(rows), [r["key"] for r in rows], [r["name"] for r in rows], lens_ok, btns_ok, lst.get("head")),
    )

    dl_info = []
    for idx, (want_key, want_raw) in enumerate([(BAD_KEY, raw_a), (BAD_KEY + ".2", raw_b)]):
        with pg.expect_download(timeout=15000) as di:
            pg.click('[data-badsave-download="%s"]' % want_key)
        dl = di.value
        p = dl.path()
        body = Path(p).read_text(encoding="utf-8", errors="replace") if p else ""
        dl_info.append({"key": want_key, "name": dl.suggested_filename, "len": len(body), "same": body == want_raw})
    RUNTIME["badsave_download"] = dl_info
    check(
        "f2_badsave_download",
        len(dl_info) == 2
        and dl_info[0]["same"] and dl_info[1]["same"]
        and re.match(r"^laoyoufen-badsave-\d{8}-\d{6}\.txt$", dl_info[0]["name"]) is not None
        and dl_info[1]["name"].endswith("-2.txt"),
        "第一份 %s（等原文=%s）· 第二份 %s（等原文=%s）"
        % (dl_info[0]["name"], dl_info[0]["same"], dl_info[1]["name"], dl_info[1]["same"]),
    )
    pg.screenshot(path=str(EVID / "settings-badsave-list-375x667.png"))
    ctx.close()


def run_badsave_hint(b):
    """P1151：坏档首屏提示里的旁注（不是能导入存档的档）+ 导出文件名仍是 .txt。"""
    ctx, pg = new_page(b)
    pg.goto(URL, wait_until="load")
    pg.wait_for_function("() => !!(window.__laoyou && window.__laoyou.state)", timeout=20000)
    pg.evaluate("([k, raw]) => localStorage.setItem(k, raw)", [SAVE_KEY, BAD_RAW])
    pg.reload(wait_until="load")
    pg.wait_for_selector(".badnotice", timeout=20000)
    info = pg.evaluate(
        """() => {
          const h = document.querySelector('[data-badnotice-hint]');
          const n = document.querySelector('.badnotice');
          return {
            hint: h ? (h.textContent || '').trim() : null,
            buttons: [...document.querySelectorAll('.badnotice button')].map(b => (b.textContent || '').trim()),
            visible: !!n && n.getBoundingClientRect().height > 0,
          };
        }"""
    )
    RUNTIME["badsave_hint"] = info
    hint = info.get("hint") or ""
    check(
        "g_badsave_hint",
        info.get("visible") and "不是能「导入存档」的档" in hint and "原文" in hint
        and info.get("buttons") == ["导出这份存档", "知道了"],
        "旁注：%s · 按钮=%s" % (hint[:90], info.get("buttons")),
    )
    with pg.expect_download(timeout=15000) as di:
        pg.click("[data-badnotice-export]")
    dl = di.value
    RUNTIME["badsave_export_name"] = dl.suggested_filename
    check(
        "g2_badsave_export_txt",
        bool(re.match(r"^laoyoufen-badsave-\d{8}-\d{6}\.txt$", dl.suggested_filename)),
        "文件名：%s" % dl.suggested_filename,
    )
    pg.screenshot(path=str(EVID / "badsave-hint-1440.png"))
    ctx.close()


# ---------------- 消融自证（只改源码文本，跑完必还原） ----------------

MUTATIONS = {
    "upload": {
        "needle": "${uploadRowHtml()}${badSaveRowsHtml()}",
        "check": "a_upload_button_44",
    },
    "hint": {
        "needle": '<div class="prefnote" data-playtest-hint>',
        "check": "c_notice_or_hint",
    },
    "state": {
        "needle": '<div class="prefnote" id="pref-upload-state" data-upload-state>',
        "check": "b_upload_state_text",
    },
}


def mutate(b, which):
    """把一处源码拆掉 → 对应判据必须红 → 还原。"""
    spec = MUTATIONS[which]
    orig = HUD_TS.read_bytes()
    src = orig.decode("utf-8")
    needle = spec["needle"]
    if needle not in src:
        print("!! 找不到消融锚点（源码改过？）：%s" % needle, flush=True)
        return 1
    if which == "upload":
        mut = src.replace(needle, "", 1)
    elif which == "hint":
        # 把整行指引 div 删掉（单行）
        mut = re.sub(r'[ \t]*<div class="prefnote" data-playtest-hint>[^<]*</div>\r?\n', "", src, count=1)
    else:
        # 把状态句整段 div 去掉（行内）
        mut = re.sub(r'<div class="prefnote" id="pref-upload-state" data-upload-state>\$\{[^}]*\}</div>', "", src, count=1)
    try:
        HUD_TS.write_bytes(mut.encode("utf-8"))
        ROWS.clear()
        PAGE_ERRORS.clear()
        ctx, pg = new_page(b, 375, 667, mobile=True)
        pg.goto(URL, wait_until="load")
        pg.wait_for_function("() => !!(window.__laoyou && window.__laoyou.state)", timeout=20000)
        enter_game(pg)
        open_settings(pg)
        pg.wait_for_timeout(400)
        m = read_settings(pg)
        up = m.get("upload") or {}
        hint = m.get("hint") or {}
        notice = m.get("notice") or {}
        st = m.get("state") or {}
        if which == "upload":
            good = bool(up.get("text") == "上传试玩记录") and up.get("h", 0) >= 44
            line = ("PASS " if good else "FAIL ") + "a_upload_button_44  · " + (
                "上传行还在（不该：消融后应红）" if good else "上传按钮 %s（红，符合预期）" % (up.get("text") or None))
        elif which == "hint":
            good = (m.get("noticeLines") == 4) and bool(notice.get("visible"))
            line = ("PASS " if good else "FAIL ") + "c_notice_or_hint  · " + (
                "须知直接可见（不该：消融后应红）" if good else "指引 %s，须知被裁 %s（红，符合预期）" % (hint.get("visible"), notice.get("clippedBy")))
        else:
            good = len(st.get("text") or "") > 8
            line = ("PASS " if good else "FAIL ") + "b_upload_state_text  · " + (
                "状态句还在（不该：消融后应红）" if good else "状态句 %r（红，符合预期）" % (st.get("text") or None))
        print(line, flush=True)
        (EVID / ("mutate-red-%s.txt" % which)).write_text(line + "\n", encoding="utf-8")
        ok_red = not good
        print(("消融自证：%s 红样成立" if ok_red else "消融自证：%s 没红 —— 判据没有判别力！") % which, flush=True)
        ctx.close()
        return 0 if ok_red else 1
    finally:
        HUD_TS.write_bytes(orig)


def main():
    global URL
    probe_watchdog.arm("mb49")
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--mutate", choices=["upload", "hint", "state"], default=None)
    args = ap.parse_args()
    URL = args.url
    print("URL", URL, "mutate=%s" % args.mutate, flush=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        if args.mutate:
            # 逐字节判「服务器发的是源码」：hud.ts 约 90 KB，`uploadRowHtml` 在 40 KB 之后，
            # dev_guard 默认只读 30 000 字节不够（踩过一次：明明是 dev 被判成 preview）。
            if not dev_guard.serves_source(URL, "uploadRowHtml", "/src/ui/hud.ts", 200000):
                print("SKIP：服务的是构建产物（preview），消融要 dev 上跑", flush=True)
                b.close()
                return 0
            rc = mutate(b, args.mutate)
            b.close()
            return rc
        run_settings(b)
        run_badsave_hint(b)
        b.close()

    check("h_no_pageerror", len(PAGE_ERRORS) == 0, "pageerror %d 条 %s" % (len(PAGE_ERRORS), PAGE_ERRORS[:3]))
    ok_all = all(r["ok"] for r in ROWS)
    payload = {"url": URL, "ok": ok_all, "rows": ROWS, "runtime": RUNTIME, "pageErrors": PAGE_ERRORS}
    (EVID / "mb49-probe.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n%d/%d PASS  %s" % (sum(1 for r in ROWS if r["ok"]), len(ROWS), "" if ok_all else "—— 有红"), flush=True)
    print("probe.json ->", EVID / "mb49-probe.json")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
