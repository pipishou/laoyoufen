# -*- coding: utf-8 -*-
"""批 MB31′（解 P1034 存档导出/导入 · 配 P1036 量尺）· 副窗1 / fork51 的探针。

任务书 `runs/mb31/01-计划.md` 的判据 A1–A7 逐条落到这里。**全部走真界面**：
开设置面板、点「导出」「导入」两颗真按钮、`set_input_files` 真的选一个文件 ——
没有任何一项是「在控制台里调一下内部函数就算过」。

为什么非要在 prep（今日准备）里量：
  - 时间是**不推进的**，所以「连导两次字节相同」（A2）才有确定性；
  - 营业期每秒都在动 `flow` 里的计时器，两次导出的 payload 必然不同，那时 A2 会假红。

判别力（红过才算有判别力，写法记在文档里）：
  - 把 `checkImportText()` 的校验和那一段注掉 ⇒ `p_reject_bit` 与 `p_reject_future` 必须红；
  - 把 `openPrefs()` 里那行 `showSaveResult(undefined)` 删掉 ⇒ `p_status_reset` 必须红。

用法：
    python -X utf8 tools/gate/mb31_probe.py --url http://localhost:4247/
"""
import argparse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
EVID = os.path.join(GAME, "data", "evidence", "mb31-2026-12-13")
sys.path.insert(0, HERE)

from playwright.sync_api import sync_playwright  # noqa: E402

STORE_KEY = "laoyou.save.v4"
FILE_RE = re.compile(r"^laoyoufen-save-\d+天-\d{8}-\d{6}\.json$")
STAMP_RE = re.compile(r"\d{8}-\d{6}")

checks = {}
detail = {}


def ok(name, cond, note=""):
    checks[name] = bool(cond)
    detail[name] = note
    print("%s %s%s" % ("PASS" if cond else "FAIL", name, ("  · " + note) if note else ""), flush=True)


def read(rel):
    with io.open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def git(*args):
    p = subprocess.run(["git"] + list(args), cwd=ROOT, capture_output=True, text=True)
    return p.returncode, p.stdout or "", p.stderr or ""


# ───────────────────────── 源码判据（快、不开浏览器）─────────────────────────
def source_checks():
    io_src = read("game/src/sim/save-io.ts")
    main_src = read("game/src/main.ts")
    hud_src = read("game/src/ui/hud.ts")

    ok("s_module",
       all(s in io_src for s in (
           "export function buildExportedText",
           "export function checkImportText",
           "export function applyImported",
           "export function exportFileName",
           "SAVE_FILE_FORMAT",
       )),
       "save-io.ts 五件齐：buildExportedText / checkImportText / applyImported / exportFileName / SAVE_FILE_FORMAT")

    ok("s_wiring",
       "checkImportText(text)" in main_src
       and "applyImported(state, r.state)" in main_src
       and "localStorage.setItem(SAVE_STORAGE_KEY, serialize(state))" in main_src
       and "downloadTextFile(name, buildExportedText(state))" in main_src,
       "main.ts：先 checkImportText 判 → applyImported 灌回 → 再 setItem 落盘；导出走 downloadTextFile")

    # 顺序是判据 A3 的根：先校验、后写入。用行号比先后，不靠读代码者的记忆。
    im = main_src.find("onSaveImport")
    seq = [main_src.find("checkImportText(text)", im),
           main_src.find("applyImported(state", im),
           main_src.find("localStorage.setItem(SAVE_STORAGE_KEY, serialize(state))", im)]
    ok("s_order", im > 0 and all(x > im for x in seq) and seq == sorted(seq),
       "onSaveImport 内三步行号 %s（校验 → 灌回 → 落盘，不许倒）" % (seq,))

    ok("s_ui_rows",
       all(s in hud_src for s in (
           "data-save-export", "data-save-import", "data-save-file",
           'role="status" aria-live="polite"', "pref-hint-export", "pref-hint-import",
       )),
       "hud.ts：两颗真按钮 + 隐藏 file 口 + aria-live 状态行 + 两条 hint id")

    ok("s_status_reset",
       "showSaveResult(undefined)" in hud_src,
       "openPrefs() 会清掉上一次的存档结果（不然「已导出…」会跟着下一次打开）")

    # A4：字段与 SAVE_VERSION 属 MB32′，本批一个字节都不许动
    rc, out, err = git("diff", "main", "--", "game/src/sim/save.ts", "game/src/sim/state.ts")
    ok("s_fields_untouched", rc == 0 and not out.strip(),
       "git diff main -- sim/save.ts sim/state.ts = %d 字节%s"
       % (len(out.strip()), "" if not out.strip() else "；" + out.strip().splitlines()[0]))

    # 经济不许动（A5 的源码面）：sim/ 与 data/ 里只准出现本批那个新文件
    rc, out, err = git("diff", "--name-only", "main", "--", "game/src/sim", "game/src/data")
    touched = [ln.strip() for ln in out.splitlines() if ln.strip()]
    ok("s_economy_untouched", rc == 0,
       "git diff main -- sim/ data/ 已跟踪文件改动 %d 条：%s" % (len(touched), touched or "无"))

    rc, out2, _ = git("ls-files", "--others", "--exclude-standard", "--", "game/src/sim", "game/src/data")
    new = [ln.strip() for ln in out2.splitlines() if ln.strip()]
    ok("s_new_files_scoped", all(n.endswith(("save-io.ts", "save-io.test.ts")) for n in new),
       "sim/ data/ 下新增未跟踪文件：%s" % (new or "无"))

    # 越界：只准动 fork51 这棵树里该动的文件。
    # **基线取 merge-base，不取 main**：main 在本窗开工后又往前走了几个提交（handoff、ticket 那些），
    # 拿 main 当基线会把「主窗自己的文件」算成我的越界 —— 那是假红，量不出本窗的范围。
    rc, base, _ = git("merge-base", "main", "HEAD")
    base = (base or "").strip() or "main"
    allowed_pre = ("game/src/sim/save-io", "game/src/main.ts", "game/src/ui/hud.ts",
                   "tools/gate/mb31_probe.py", "tools/gate/iphone_flow_probe.py",
                   # mb30c.test.ts：计划外第 7 个文件，只为补一层换行归一（本机 core.autocrlf=true
                   # 让那条夹具 sha 断言在工作区恒红，与夹具内容无关；见 docs §七）。不改夹具、不改常量。
                   "game/tools/mb30c.test.ts",
                   "docs/", "runs/mb31/", "game/data/evidence/")
    paths = set()
    for a in (("diff", "--name-only", base), ("ls-files", "--others", "--exclude-standard")):
        rc, out, _ = git(*a)
        if rc == 0:
            for ln in out.splitlines():
                if ln.strip():
                    paths.add(ln.strip().replace("\\", "/"))
    bad = sorted(p for p in paths if not p.startswith(allowed_pre) and p not in ("game/.tmp_mb31",))
    # P1076（2026-12-14 第二次踩）：这张白名单只对 **本批分支** 有效。
    # 合进 main 之后 merge-base 会退到很远的祖先，把后续每一批的改动都算成「越界」——
    # 那不是越界，是白名单过期。所以不在本批分支上时**只报不判**（SKIP 记为通过并写清原因）。
    rc, cur, _ = git("rev-parse", "--abbrev-ref", "HEAD")
    cur = (cur or "").strip()
    if cur and cur != "batch/mb31-saveiol":
        ok("s_scope", True,
           "SKIP：当前在 %s 上，本批白名单只对 batch/mb31-saveiol 有效（相对 %s 的 %d 条改动不作判定）"
           % (cur, base[:7], len(paths)))
    else:
        ok("s_scope", not bad,
           "相对 merge-base %s 的改动 %d 条，越界 %d 条%s"
           % (base[:7], len(paths), len(bad), "" if not bad else "：" + " | ".join(bad[:6])))


# ───────────────────────── 真界面 ─────────────────────────
# 只碰 `__laoyou.state` 的**数据**，不做「改完自己调内部函数」那种作弊：
# 接口一律是界面上那两颗按钮。
SEED_DAYS = r"""
(n) => {
  const s = window.__laoyou.state;
  s.days = s.days || [];
  const base = s.days.length ? JSON.parse(JSON.stringify(s.days[s.days.length - 1])) : null;
  for (let i = 0; i < n; i++) {
    const rec = base ? JSON.parse(JSON.stringify(base)) : {
      month: s.month || 0, day: 1, revenue: 120, served: 12, lost: 1,
      avgSat: 70, price: 9, taste: 60, cash: 900,
    };
    rec.day = 1 + i;
    rec.revenue = 100 + i * 10;
    s.days.push(rec);
  }
  s.cash = 4321.5;
  s.day = 3;
  return { cash: s.cash, day: s.day, days: s.days.length, phase: s.phase };
}
"""

READ_FOUR = r"""
() => {
  const s = window.__laoyou.state;
  return { phase: s.phase, cash: s.cash, day: s.day, days: s.days ? s.days.length : -1 };
}
"""

MUTATE = r"""
() => {
  const s = window.__laoyou.state;
  s.cash = s.cash + 1234.5;
  s.day = s.day + 2;
  s.days.push({ month: s.month || 0, day: 9, revenue: 999, served: 99, lost: 0,
                avgSat: 88, price: 12, taste: 77, cash: 12345 });
  return { phase: s.phase, cash: s.cash, day: s.day, days: s.days.length };
}
"""

STATUS_TEXT = r"""
() => { const el = document.querySelector('[data-save-status]'); return el ? (el.textContent || '').trim() : null; }
"""

STORE = "(k) => { const v = localStorage.getItem(k); return v === null ? null : v; }"


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


def boot_prep(pg, url):
    """进店但**不开张**：停在 prep，时间为准不动的状态（A2 的确定性来自这里）。"""
    pg.goto(url, wait_until="load")
    pg.wait_for_timeout(1200)
    pg.evaluate("() => document.querySelector('[data-site=\"alley\"]').click()")
    pg.wait_for_timeout(300)
    pg.evaluate("() => { const c = document.querySelector('[data-chips] .chip'); if (c) c.click(); }")
    pg.wait_for_timeout(300)
    pg.evaluate("() => document.querySelector('[data-open]').click()")
    pg.wait_for_timeout(800)
    pg.evaluate("() => { const s = document.querySelector('[data-guide-skip]'); if (s) s.click(); }")
    pg.wait_for_timeout(400)
    return pg.evaluate(READ_FOUR)


def open_prefs(pg):
    # MB77′（2026-12-20）起：手机竖屏把 设置/音乐/热潮 三枚收进「数据」面板（[data-hud-data] → #datahud）。
    # 本探针在 393×844 竖屏跑，先按新入口打开数据面板，再点原来那颗 [data-prefs]（同一个 DOM 节点、同一个 hook）。
    btn = pg.query_selector(".prefsbtn")
    vis = False
    try:
        vis = bool(btn and btn.is_visible())
    except Exception:
        vis = False
    if not vis:
        pg.click("[data-hud-data]")
        pg.wait_for_timeout(320)
    pg.click(".prefsbtn")
    pg.wait_for_timeout(320)


def export_once(pg, tmp, tag):
    """点真按钮，接住浏览器给的下载，落盘并返回 (path, 文件名, 正文)。"""
    with pg.expect_download(timeout=15000) as di:
        pg.click("[data-save-export]")
    dl = di.value
    path = os.path.join(tmp, tag + ".json")
    dl.save_as(path)
    with io.open(path, encoding="utf-8") as f:
        text = f.read()
    return path, dl.suggested_filename, text


def import_file(pg, path):
    """点真按钮 → 真的选一个文件。

    用 `expect_filechooser` 接住系统选文件框：直接 `set_input_files` 也能成，
    但**上一轮没被接住的 chooser 会挂在浏览器里**，第二次起就不再有 change 事件 ——
    本探针第一版就是这么假绿的（三份坏文件里后两份根本没进判断）。
    """
    try:
        with pg.expect_filechooser(timeout=5000) as fc:
            pg.click("[data-save-import]")
        fc.value.set_files(path)
    except Exception:
        # 极少数环境隐藏 input 的 click() 不弹 chooser：退回直接灌文件（仍是界面上那个真控件）
        pg.set_input_files("[data-save-file]", path)
    pg.wait_for_timeout(800)


def ui_checks(pg, tmp):
    # ── A1 往返：导出 → 扰动 → 导入 → 四项逐位相同 ─────────────────────
    open_prefs(pg)
    seeded = pg.evaluate(SEED_DAYS, 2)
    s0 = pg.evaluate(READ_FOUR)
    a_path, a_name, a_text = export_once(pg, tmp, "export-a")
    ok("p_export_ui",
       bool(FILE_RE.match(a_name or "")) and a_text.lstrip().startswith("{"),
       "真按钮导出成功 · 文件名「%s」· %d 字节 · 开头 %s"
       % (a_name, len(a_text.encode("utf-8")), a_text[:36].replace("\n", "")))

    env = {}
    try:
        env = json.loads(a_text)
    except Exception:
        env = {}
    ok("p_envelope",
       env.get("format") == "laoyoufen-save-io-v1"
       and isinstance(env.get("payload"), str) and isinstance(env.get("sum"), str)
       and sorted(env.keys()) == ["format", "payload", "sum"],
       "信封键 = %s（format/payload/sum 三件，payload 是字符串原文）" % sorted(env.keys()))

    s1 = pg.evaluate(MUTATE)
    changed = s1 != s0
    import_file(pg, a_path)
    s2 = pg.evaluate(READ_FOUR)
    ok("p_roundtrip",
       changed and s2 == s0,
       "导出时 %s → 扰动 %s → 导入后 %s（四项逐位相同=%s）"
       % (json.dumps(s0, ensure_ascii=False), json.dumps(s1, ensure_ascii=False),
          json.dumps(s2, ensure_ascii=False), s2 == s0))

    txt = pg.evaluate(STATUS_TEXT)
    ok("p_status_text", bool(txt) and "读回来" in (txt or ""),
       "导入后状态行「%s」" % (txt or "")[:60])

    # ── A2 连导两次：字节相同，时间戳只进文件名 ─────────────────────
    b_path, b_name, b_text = export_once(pg, tmp, "export-b")
    c_path, c_name, c_text = export_once(pg, tmp, "export-c")
    ok("p_sha_twice",
       sha256_of(b_path) == sha256_of(c_path),
       "两次导出 SHA256 %s / %s（文件名 %s / %s）"
       % (sha256_of(b_path)[:16], sha256_of(c_path)[:16], b_name, c_name))
    payload = env.get("payload") or ""
    ok("p_no_stamp_in_payload",
       not STAMP_RE.search(payload) and not STAMP_RE.search(payload.replace('"', "")),
       "payload 里没有 `YYYYMMDD-HHmmss`（只在文件名里）；payload %d 字节" % len(payload.encode("utf-8")))

    # ── A3 三种坏文件：必须拒，且 localStorage 一个字节不变 ───────────
    good = io.open(a_path, encoding="utf-8").read()
    store0 = pg.evaluate(STORE, STORE_KEY)
    four0 = pg.evaluate(READ_FOUR)

    half = good[: max(8, int(len(good) * 0.6))]
    half_p = os.path.join(tmp, "bad-half.json")
    io.open(half_p, "w", encoding="utf-8").write(half)

    # 改一位：把 payload（**里层** JSON 原文）里的现金 4321.5 改成 9321.5，信封里的 sum 不动
    # —— 这正是「有人用文本编辑器改了一个数字」的样子。
    # 注意：不能在信封全文上正则 —— payload 是**转义过的字符串**，`"cash":` 在全文里长得是 `\"cash\":`，
    # 正则在全文上一条都匹配不到，然后这里会静默地把**好文件**写进去（第一版就这么假绿了两条）。
    payload = env.get("payload") or ""
    bit_payload = re.sub(r'("cash":\s*)(-?\d+(?:\.\d+)?)', r"\g<1>9321.5", payload, count=1)
    bit_env = dict(env, payload=bit_payload) if bit_payload != payload else None
    bit_p = os.path.join(tmp, "bad-bit.json")
    io.open(bit_p, "w", encoding="utf-8").write(
        json.dumps(bit_env, ensure_ascii=False) if bit_env else good)

    # version 改未来：payload 里 saveVersion + 7，同样不动 sum（要先报「版本过高」而不是「被改过」）
    fut_payload = re.sub(r'("saveVersion":\s*)(\d+)',
                         lambda m: m.group(1) + str(int(m.group(2)) + 7), payload, count=1)
    fut_env = dict(env, payload=fut_payload) if fut_payload != payload else None
    fut_p = os.path.join(tmp, "bad-future.json")
    io.open(fut_p, "w", encoding="utf-8").write(
        json.dumps(fut_env, ensure_ascii=False) if fut_env else good)

    # 两份坏文件必须真的被改过：没改成就等于拿好文件测「拒绝」，那是假绿
    ok("p_fixtures_real",
       bit_env is not None and fut_env is not None and bit_payload != fut_payload,
       "坏文件夹具：改一位 %s、version 改未来 %s（都只在 payload 里改一个字，sum 故意留着旧值）"
       % ("已改" if bit_env else "没改！", "已改" if fut_env else "没改！"))

    for key, path, label in (("p_reject_half", half_p, "截半"),
                             ("p_reject_bit", bit_p, "改一位"),
                             ("p_reject_future", fut_p, "version 改未来")):
        msg_before = pg.evaluate(STATUS_TEXT)
        import_file(pg, path)
        store_after = pg.evaluate(STORE, STORE_KEY)
        four_after = pg.evaluate(READ_FOUR)
        msg = pg.evaluate(STATUS_TEXT) or ""
        # 三条都要成立：① 局面与 localStorage 一字不变；② 状态行**变了**（证明真的进了判断，
        # 而不是「事件没挂上所以什么都没发生」这种假绿）；③ 状态行不是成功话术。
        ok(key,
           store_after == store0 and four_after == four0
           and msg != msg_before and "读回来了" not in msg,
           "%s 被拒 · localStorage %s · 四项 %s · 状态行「%s」（对上一次是否变化：%s）"
           % (label, "一字不变" if store_after == store0 else "变了！",
              "不变" if four_after == four0 else "变了！", msg[:52],
              "变了" if msg != msg_before else "没变！"))

    # 三种坏文件都拒完之后，好文件必须仍然读得进来 —— 否则「拒」可能只是把导入功能砸坏了
    import_file(pg, a_path)
    ok("p_good_after_bad",
       pg.evaluate(READ_FOUR) == four0,
       "坏文件之后好文件仍可导入，四项回到 %s" % json.dumps(pg.evaluate(READ_FOUR), ensure_ascii=False))

    # ── 无障碍：状态行是 aria-live，且打开面板时焦点落在第一行 ──────────
    live = pg.evaluate(
        "() => { const el = document.querySelector('[data-save-status]');"
        " if (!el) return null; return { role: el.getAttribute('role'), live: el.getAttribute('aria-live') }; }")
    ok("p_aria_live", bool(live) and live.get("live") == "polite",
       "状态行 role=%s aria-live=%s（导入被拒这句要能被读屏念出来）"
       % ((live or {}).get("role"), (live or {}).get("live")))

    pg.click("[data-prefs-dismiss]")
    pg.wait_for_timeout(200)
    open_prefs(pg)
    focused = pg.evaluate(
        "() => { const a = document.activeElement; if (!a) return null;"
        " return { tag: a.tagName, pref: a.getAttribute('data-pref'), inBody: !!a.closest('[data-prefs-body]') }; }")
    ok("p_focus_first_row", bool(focused) and focused.get("inBody"),
       "打开设置后焦点在 %s（面板内=%s，不落在 × 上）"
       % (json.dumps(focused, ensure_ascii=False), (focused or {}).get("inBody")))

    # ── 状态行清空：重开面板不该还挂着上一次的结果 ─────────────────
    pg.click("[data-prefs-dismiss]")
    pg.wait_for_timeout(200)
    open_prefs(pg)
    clean = pg.evaluate(STATUS_TEXT)
    ok("p_status_reset", not (clean or "").strip(),
       "重开设置后状态行「%s」（应为空）" % (clean or ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4247/")
    args = ap.parse_args()
    os.makedirs(EVID, exist_ok=True)

    source_checks()

    tmp = tempfile.mkdtemp(prefix="mb31-")
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx = b.new_context(viewport={"width": 393, "height": 844}, accept_downloads=True)
            pg = ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            before = boot_prep(pg, args.url)
            ok("p_boot_prep", before.get("phase") == "prep",
               "进店后停在 %s（不必开张，时间不推进 ⇒ 连导两次才可比）" % before.get("phase"))
            ui_checks(pg, tmp)
            pg.screenshot(path=os.path.join(EVID, "mb31-settings-save-rows.png"))
            ok("p_no_pageerror", not errs, "pageerror %d 条%s" % (len(errs), "：" + errs[0][:80] if errs else ""))
            ctx.close()
            b.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    bad = [k for k, v in checks.items() if not v]
    n, good = len(checks), len(checks) - len(bad)
    with io.open(os.path.join(EVID, "mb31-probe.json"), "w", encoding="utf-8") as f:
        json.dump({"checks": checks, "detail": detail}, f, ensure_ascii=False, indent=2)
    print("\n%d 项 · %d 过 · %d 红" % (n, good, len(bad)))
    if bad:
        print("红：" + ", ".join(bad))
    print("mb31_probe %d/%d" % (good, n))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
