# -*- coding: utf-8 -*-
"""批 MB8′ 探针：热区地板（P766）、320 宽设置一屏（P713）、读屏念档位（P711/P712）。

跑法（必须先起 dev server：`cd game; npx vite --port 4247 --strictPort`）：
    cd .agents/worktrees/fork29
    python -X utf8 tools/gate/mb8b_probe.py --url http://localhost:4247/

我会量什么、不会量什么（分工）：
- 我管：`.prefmodal` 里七个开关 + 关闭按钮 + 标题栏 × 的**屏幕像素**尺寸与命中、
  320/375/393 三档「一屏放得下不用滚」、读屏 `aria-label` 里的「第几档 / 共几档」、
  全站可点元素热区普查清单（落盘）、以及这三条各自的判别力（注入真值跑红再还原）。
- 我不管：`.evtbtn` 的运行时判据（P769，留给主窗）、帧差基准（P767）、
  `--tap-min` 在 Shadow DOM 下的退化（P775）。那些在本批文档的「新缺口」里。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GAME = ROOT / "game"
UI = GAME / "src" / "ui"
OUT = GAME / "data" / "evidence" / "mb8b-2026-12-06" / "mb8b_probe"

VIEWS = [("320x640", 320, 640), ("375x667", 375, 667), ("393x852", 393, 852)]
TAP_MIN = 44.0
# min-width:44px 在设计 px 上给出 44 屏幕 px，但 transform: scale() 会带 0.01–0.02 的亚像素误差
TOL = 0.6

results: list[dict] = []


def add(name: str, ok: bool, detail: str = "") -> None:
    results.append({"name": name, "ok": bool(ok), "detail": detail})


# ---------------------------------------------------------------- 源码（A 组）


def strip_comments(src: str) -> str:
    src = re.sub(r"/\*[\s\S]*?\*/", "", src)
    return re.sub(r"(^|[^:])//[^\n]*", r"\1", src)


def function_body(src: str, name: str) -> str:
    at = src.find(f"function {name}(")
    if at < 0:
        return ""
    open_at = src.find("{", at)
    if open_at < 0:
        return ""
    depth = 0
    for i in range(open_at, len(src)):
        if src[i] == "{":
            depth += 1
        elif src[i] == "}":
            depth -= 1
            if depth == 0:
                return src[open_at : i + 1]
    return ""


def source_checks() -> None:
    prefs_ts = (UI / "prefs.ts").read_text(encoding="utf-8")
    hud_css = (UI / "hud.css").read_text(encoding="utf-8").replace("\r\n", "\n")

    floor_val = ".prefmodal .prefval {\n  min-width: max(44px, calc(44px * var(--stage-inv, 1)));\n  min-height: max(44px, calc(44px * var(--stage-inv, 1)));"
    floor_close = ".prefmodal .mclose {"
    ok_floor = floor_val in hud_css and floor_close in hud_css
    add(
        "source_tap_floor",
        ok_floor,
        "hud.css 里 .prefval/.mclose 用 max(44px, calc(44px * var(--stage-inv, 1)))（设计 px 换成屏幕 px）"
        if ok_floor
        else "热区写法不在：少写 --stage-inv 就等于只给了设计 px",
    )

    plain = strip_comments(prefs_ts)
    n_phrase = len(re.findall(r"档，共 ", plain))
    body = function_body(prefs_ts, "prefAriaText")
    ok_single = n_phrase == 1 and "档，共 " in body
    add(
        "source_steps_single_source",
        ok_single,
        f'剥注释后「档，共 」出现 {n_phrase} 次（只许 1 次），且在 prefAriaText 体内' if ok_single
        else f"「档，共 」出现 {n_phrase} 次；位置上在 prefAriaText 内={('档，共 ' in body)}",
    )

    # 批 MB9′（解 P780）：属性已经搬进 `hud.ts` 的模板，两边都要认
hud_ts = (ROOT / "game" / "src" / "ui" / "hud.ts").read_text(encoding="utf-8")
hud_plain = strip_comments(hud_ts) if "strip_comments" in globals() else hud_ts
ok_attr = (
    ('aria-label="${aria}"' in hud_ts and "prefAriaText(prefs, r.key, r.name)" in hud_ts)
    or ('setAttribute("aria-label"' in plain and "prefAriaText(" in plain)
)
    add(
        "source_aria_attr",
        ok_attr,
        "装饰器把 prefAriaText 的结果写进 aria-label（aria-valuetext 对 button 角色无效，不算等价）"
        if ok_attr
        else "没找到 setAttribute(\"aria-label\") 或没有调用 prefAriaText",
    )

    tail_at = hud_css.find("批 MB8′（P766）")
    tail = strip_comments(hud_css[tail_at:]) if tail_at >= 0 else ""
    bad = [w for w in (":has(", "position: fixed", "!important") if w in tail]
    add(
        "source_no_forbidden",
        bool(tail) and not bad,
        "新块里没有 :has( / position:fixed / !important" if not bad else f"命中禁用写法：{bad}",
    )


# ---------------------------------------------------------------- 行为（B 组）


def behaviour_check() -> None:
    files = ["src/ui/prefs.test.ts", "tools/gap-a11y.test.ts"]
    proc = subprocess.run(
        ["npx", "vitest", "run", *files],
        cwd=str(GAME),
        capture_output=True,
        text=True,
        shell=True,
        encoding="utf-8",
        errors="replace",
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    m = re.search(r"Tests\s+(\d+)\s+passed", out)
    passed = int(m.group(1)) if m else 0
    fails = re.search(r"(\d+)\s+failed", out)
    ok = passed >= 24 and not fails and proc.returncode == 0
    add(
        "struct_tests_green",
        ok,
        f"vitest {' '.join(files)} ⇒ {passed} passed（基线 24：prefs 16 + gap-a11y 8）"
        if ok
        else f"vitest 退出 {proc.returncode}，passed={passed}，输出尾部：{out.strip()[-300:]}",
    )


# ---------------------------------------------------------------- 运行时（C 组）

MEASURE = """
() => {
  const q = (s) => document.querySelector(s);
  const items = [...document.querySelectorAll('.prefmodal [data-pref], .prefmodal .prefclose, .prefmodal .mclose')];
  const rows = items.map((el) => {
    const b = el.getBoundingClientRect();
    const cx = b.x + b.width / 2, cy = b.y + b.height / 2;
    const inside = cx >= 0 && cy >= 0 && cx <= innerWidth && cy <= innerHeight;
    const node = inside ? document.elementFromPoint(cx, cy) : null;
    return {
      key: el.dataset.pref || (el.classList.contains('prefclose') ? 'prefclose' : 'mclose'),
      w: +b.width.toFixed(2), h: +b.height.toFixed(2), y: +b.y.toFixed(2),
      inView: b.y >= -0.5 && b.bottom <= innerHeight + 0.5,
      hit: !!(node && (node === el || el.contains(node))),
      aria: el.getAttribute('aria-label'),
      text: (el.textContent || '').trim().slice(0, 12),
    };
  });
  const box = q('.prefmodal .prefbox');
  const body = q('[data-prefs-body]');
  const sr = q('[data-pref-live]');
  return {
    box: box ? {sh: box.scrollHeight, ch: box.clientHeight, h: +box.getBoundingClientRect().height.toFixed(1)} : null,
    body: body ? {sh: body.scrollHeight, ch: body.clientHeight} : null,
    stageInv: getComputedStyle(document.documentElement).getPropertyValue('--stage-inv').trim(),
    live: sr ? sr.textContent : null,
    items: rows,
  };
}
"""

SURVEY = """
() => {
  const sel = ['button','[role="button"]','[data-tab]','[data-speed]','[data-day-next]','[data-open]',
    '[data-chips] .chip','input[type=range]','[data-prefs-close]','[data-prefs-dismiss]','[data-how]',
    '[data-pref]','[data-mclose]','[tabindex="0"]'].join(',');
  const seen = new Set(); const out = [];
  for (const el of document.querySelectorAll(sel)) {
    const b = el.getBoundingClientRect();
    if (b.width < 1 || b.height < 1) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none' || +cs.opacity === 0) continue;
    if (b.bottom <= 0 || b.top >= innerHeight) continue;
    const where = el.closest('.prefmodal') ? 'prefmodal' : el.closest('.modal') ? 'modal'
      : el.closest('.guide') ? 'guide' : 'hud';
    const key = where + '|' + el.tagName + '|' + (el.dataset.pref || el.dataset.tab || el.className || '') + '|' + Math.round(b.x) + ',' + Math.round(b.y);
    if (seen.has(key)) continue; seen.add(key);
    out.push({where, tag: el.tagName.toLowerCase(), cls: String(el.className || '').slice(0, 36),
      attr: el.dataset.pref || el.dataset.tab || el.getAttribute('data-speed') || '',
      text: (el.textContent || '').trim().slice(0, 12),
      w: +b.width.toFixed(1), h: +b.height.toFixed(1),
      ok: b.width >= 44 - 0.6 && b.height >= 44 - 0.6});
  }
  return out;
}
"""


def enter(pg) -> None:
    pg.wait_for_selector(".sitecard", timeout=20000)
    pg.click('.sitecard[data-site="alley"]')
    pg.wait_for_selector("[data-chips] .chip", timeout=10000)
    pg.click("[data-chips] .chip")
    pg.click("[data-open]")
    pg.wait_for_timeout(400)


def open_prefs(pg) -> None:
    pg.evaluate("() => document.querySelector('[data-prefs]').click()")
    pg.wait_for_timeout(350)


def runtime_checks(browser, url: str) -> None:
    survey: dict[str, list] = {}
    per_view: dict[str, dict] = {}
    errors: list[str] = []
    for tag, w, h in VIEWS:
        ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errors.append(f"{tag}: {e}"))
        def _on_console(m, _tag=tag):
            if m.type != "error":
                return
            loc = (m.location or {}).get("url", "") if isinstance(m.location, dict) else ""
            if "laoyou-api" in m.text or "laoyou-api" in loc:
                return
            errors.append(f"{_tag}: console.{m.type} {m.text}")

        pg.on("console", _on_console)
        pg.goto(url, wait_until="load")
        pg.evaluate("() => { try { navigator.serviceWorker.getRegistrations().then(rs => rs.forEach(r => r.unregister())); caches.keys().then(ks => ks.forEach(k => caches.delete(k))); } catch (e) {} localStorage.removeItem('laoyou.save.v4'); localStorage.removeItem('laoyou.prefs.v1'); }")
        pg.reload(wait_until="load")
        enter(pg)
        survey[tag] = pg.evaluate(SURVEY)
        open_prefs(pg)
        data = pg.evaluate(MEASURE)
        data["survey_open"] = pg.evaluate(SURVEY)
        per_view[tag] = data
        pg.screenshot(path=str(OUT / f"prefs-{tag}.png"))
        # 普查要「全站」：设置弹窗量完关掉，再开一次配方面板量第三批
        pg.evaluate("() => document.querySelector('[data-prefs-close]')?.click()")
        pg.wait_for_timeout(250)
        pg.evaluate("() => document.querySelector('[data-tab=\"recipe\"]')?.click()")
        pg.wait_for_timeout(400)
        survey[tag + "|panel"] = pg.evaluate(SURVEY)
        pg.screenshot(path=str(OUT / f"panel-{tag}.png"))
        ctx.close()

    def bad_items(tag: str) -> list[str]:
        return [f"{i['key']} {i['w']}×{i['h']}" for i in per_view[tag]["items"] if i["h"] < TAP_MIN - TOL or i["w"] < TAP_MIN - TOL]

    short = {tag: bad_items(tag) for tag, _, _ in VIEWS}
    ok_floor = all(not v for v in short.values())
    add(
        "tap_floor_three_viewports",
        ok_floor,
        "; ".join(f"{tag}: " + ("全部 ≥44" if not short[tag] else "不足 " + ", ".join(short[tag])) for tag, _, _ in VIEWS),
    )

    # 三档「一屏放得下」：卡片与正文都不需要滚，且九个落点全部命中
    nos = []
    for tag, _, _ in VIEWS:
        d = per_view[tag]
        box_ok = d["box"] and d["box"]["sh"] <= d["box"]["ch"] + 1
        body_ok = d["body"] and d["body"]["sh"] <= d["body"]["ch"] + 1
        miss = [i["key"] for i in d["items"] if not (i["inView"] and i["hit"])]
        nos.append((tag, box_ok, body_ok, miss))
    ok_320 = nos[0][1] and nos[0][2] and not nos[0][3]
    add(
        "prefs_no_scroll_320",
        bool(ok_320),
        f"320×640 卡片 {per_view['320x640']['box']['sh']}/{per_view['320x640']['box']['ch']}、正文 "
        f"{per_view['320x640']['body']['sh']}/{per_view['320x640']['body']['ch']}；点不到：{nos[0][3] or '无'}",
    )
    ok_all = all(a and b and not c for _, a, b, c in nos)
    add(
        "prefs_no_scroll_three_viewports",
        ok_all,
        "; ".join(f"{t}: box={'ok' if a else '滚'} body={'ok' if b else '滚'} miss={c or '无'}" for t, a, b, c in nos),
    )

    hit320 = [i["key"] for i in per_view["320x640"]["items"] if i["inView"] and i["hit"]]
    add(
        "prefs_all_hit_320",
        len(hit320) == 9,
        f"320×640 命中 {len(hit320)}/9：{hit320}",
    )

    # 读屏：聚焦前属性就在（不是「聚焦时才补」），且首尾两行含「共 N 档」
    SWITCH_KEYS = ("music", "sfx", "volume", "contrast", "bigText", "lean")
    switches = [i for i in per_view["375x667"]["items"] if i["key"] in SWITCH_KEYS]
    before_focus = len(switches) == 6 and all(i["aria"] for i in switches)
    aria_all = [i["aria"] for i in switches]
    step2 = [a for a in aria_all if a and "共 2 档" in a]
    step3 = [a for a in aria_all if a and "共 3 档" in a]
    ok_aria = before_focus and len(step2) == 4 and len(step3) == 2
    add(
        "aria_steps_present_before_focus",
        ok_aria,
        f"六个开关未聚焦前 aria-label 齐={before_focus}；「共 2 档」{len(step2)} 条、「共 3 档」{len(step3)} 条；例：{step3[0] if step3 else '（无）'}",
    )

    # 焦点落在最后一个开关上时，读屏文本仍含档位（真实 Tab 走到 lean）
    ctx = browser.new_context(viewport={"width": 375, "height": 667}, device_scale_factor=1)
    pg = ctx.new_page()
    pg.goto(url, wait_until="load")
    pg.evaluate("() => { localStorage.removeItem('laoyou.save.v4'); localStorage.removeItem('laoyou.prefs.v1'); }")
    pg.reload(wait_until="load")
    enter(pg)
    open_prefs(pg)
    focused = pg.evaluate(
        """() => {
          const lean = document.querySelector('.prefmodal [data-pref="lean"]');
          lean.focus();
          const a = document.activeElement;
          return {key: a.dataset ? a.dataset.pref || '' : '', aria: a.getAttribute('aria-label') || '', text: (a.textContent||'').trim()};
        }"""
    )
    ok_focus = focused["key"] == "lean" and "共 3 档" in focused["aria"]
    add(
        "aria_steps_when_focused",
        ok_focus,
        f"聚焦到 {focused['key']}，aria-label=「{focused['aria']}」，按钮字「{focused['text']}」",
    )
    ctx.close()

    # 全站普查：清单不许为空（证明真扫了），白名单（.prefmodal 内）0 条不达标
    all_items = []
    for tag, items in survey.items():
        for i in items:
            i["view"] = tag
            all_items.append(i)
    # 设置弹窗打开时的第三批（不并进去，「全站」就漏了本批修的那 13 个）
    for tag, data in per_view.items():
        for i in data.get("survey_open", []):
            i["view"] = tag + "|prefs"
            all_items.append(i)
    prefs_bad = [i for i in all_items if i["where"] == "prefmodal" and not i["ok"]]
    rest_bad = [i for i in all_items if i["where"] != "prefmodal" and not i["ok"]]
    by_area: dict[str, list] = {}
    for i in all_items:
        by_area.setdefault(i["where"], []).append(i)
    (OUT / "tap-survey.json").write_text(json.dumps(all_items, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# 全站可点元素热区普查（mb8b_probe 自动生成）", "",
             f"三档：{', '.join(t for t, _, _ in VIEWS)}；判据：宽与高都 ≥44 屏幕像素（容差 0.6）。", "",
             "量的是**开局后可交互状态**：HUD → 设置弹窗 → 配方面板，三段各扫一次（同一把尺 `getBoundingClientRect()`，已是屏幕 px）。", "",
             f"- 白名单（`.prefmodal` 内，本批修的）：{len(by_area.get('prefmodal', []))} 条，不达标 **{len(prefs_bad)}** 条",
             f"- 其余（留给下一批）：不达标 {len(rest_bad)} 条 / 共 {len(all_items) - len(by_area.get('prefmodal', []))} 条", "",
             "| 区域 | 条数 | 不达标 |", "| --- | --- | --- |"]
    for area, items in sorted(by_area.items()):
        lines.append(f"| {area} | {len(items)} | {len([i for i in items if not i['ok']])} |")
    lines += ["", "| 位置 | 元素 | 文案 | 宽 | 高 | 档位 | 达标 |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for i in all_items:
        lines.append(f"| {i['where']} | {i['tag']} `{i['attr'] or i['cls']}` | {i['text']} | {i['w']} | {i['h']} | {i['view']} | {'✅' if i['ok'] else '❌'} |")
    (OUT / "tap-survey.md").write_text("\n".join(lines), encoding="utf-8")
    area_note = "、".join(f"{a} {len(v)} 条/{len([i for i in v if not i['ok']])} 不达标" for a, v in sorted(by_area.items()))
    add(
        "tap_survey_written",
        len(all_items) >= 30 and not prefs_bad,
        f"普查 {len(all_items)} 条（{area_note}）；白名单不达标 {len(prefs_bad)} 条 ⇒ tap-survey.md",
    )

    add("no_pageerror", not errors, "控制台/页面无错误" if not errors else "；".join(errors[:4]))
    (OUT / "probe-runtime.json").write_text(json.dumps(per_view, ensure_ascii=False, indent=2), encoding="utf-8")


# ---------------------------------------------------------------- 判别力（D 组）


def discriminative(browser, url: str) -> None:
    # D1 去掉热区地板 ⇒ 320 档必有 <44
    ctx = browser.new_context(viewport={"width": 320, "height": 640}, device_scale_factor=1)
    pg = ctx.new_page()
    pg.goto(url, wait_until="load")
    pg.evaluate("() => { localStorage.removeItem('laoyou.save.v4'); localStorage.removeItem('laoyou.prefs.v1'); }")
    pg.reload(wait_until="load")
    enter(pg)
    open_prefs(pg)
    before = pg.evaluate(MEASURE)
    pg.add_style_tag(content=".prefmodal .prefval{min-height:auto !important;min-width:auto !important}.prefmodal .mclose{min-width:auto !important;min-height:auto !important}")
    pg.wait_for_timeout(200)
    after = pg.evaluate(MEASURE)
    pg.screenshot(path=str(OUT / "red-no-tap-floor.png"))
    b = [f"{i['key']} {i['h']}" for i in before["items"] if i["h"] < TAP_MIN - TOL]
    a = [f"{i['key']} {i['h']}" for i in after["items"] if i["h"] < TAP_MIN - TOL]
    add(
        "discriminative_tap_floor",
        not b and bool(a),
        f"改前不足：{b or '无'} ⇒ 注入 min-height:auto 后不足：{a}（同一页面两次量，判据从绿变红）",
    )

    # D2 把窄屏「收掉说明」那条注回去（真值：说明句显示时七行放不下）⇒ 320 必滚、必有落点点不到
    pg2 = ctx.new_page()
    pg2.goto(url, wait_until="load")
    pg2.evaluate("() => { localStorage.removeItem('laoyou.save.v4'); localStorage.removeItem('laoyou.prefs.v1'); }")
    pg2.reload(wait_until="load")
    enter(pg2)
    open_prefs(pg2)
    before2 = pg2.evaluate(MEASURE)
    pg2.add_style_tag(content=".prefmodal .prefbody .prefhint{display:block !important}.prefmodal .prefnotewrap{max-height:34vh !important}.prefmodal .prefhelp{max-height:none !important}")
    pg2.wait_for_timeout(250)
    after2 = pg2.evaluate(MEASURE)
    pg2.screenshot(path=str(OUT / "red-hints-shown.png"))
    miss2 = [i["key"] for i in after2["items"] if not (i["inView"] and i["hit"])]
    scrolls = after2["body"]["sh"] > after2["body"]["ch"] + 1
    add(
        "discriminative_narrow_fold",
        before2["body"]["sh"] <= before2["body"]["ch"] + 1 and not [i["key"] for i in before2["items"] if not (i["inView"] and i["hit"])] and (scrolls or bool(miss2)),
        f"改前正文 {before2['body']['sh']}/{before2['body']['ch']} 不用滚、9/9 命中 ⇒ 把说明句放回来之后正文 {after2['body']['sh']}/{after2['body']['ch']}（滚={scrolls}）、点不到：{miss2}",
    )
    ctx.close()

    # D3 档位文案注掉（真改源码）⇒ aria-label 不含「共」
    probe_ctx = browser.new_context(viewport={"width": 375, "height": 667}, device_scale_factor=1)
    probe_pg = probe_ctx.new_page()
    probe_pg.goto(url, wait_until="load")
    res_urls = probe_pg.evaluate("() => performance.getEntriesByType('resource').map(e => e.name)")
    probe_ctx.close()
    is_build = not any("/src/ui/prefs.ts" in u for u in res_urls)

    if is_build:
        # 构建产物里源码注入不可达（bundle 已打包）⇒ 用同一条判据对 DOM 做注入自检：
        # 先把 aria-label 的「第 X 档，共 Y 档」摘掉，判据必须翻红；再 reload 确认复原。
        ctx = browser.new_context(viewport={"width": 375, "height": 667}, device_scale_factor=1)
        pg = ctx.new_page()
        pg.goto(url, wait_until="load")
        pg.evaluate("() => { localStorage.removeItem('laoyou.save.v4'); localStorage.removeItem('laoyou.prefs.v1'); }")
        pg.reload(wait_until="load")
        enter(pg)
        open_prefs(pg)
        ok_before = pg.evaluate(MEASURE)
        ok_aria = [i["aria"] for i in ok_before["items"] if i["key"] in ("music", "volume", "lean")]
        pg.evaluate(
            """() => {
              document.querySelectorAll('[data-prefs-body] .prefval').forEach((el) => {
                const a = el.getAttribute('aria-label') || '';
                el.setAttribute('aria-label', a.replace(/，第 \d+ 档，共 \d+ 档$/, ''));
              });
            }"""
        )
        pg.wait_for_timeout(120)
        red_build = pg.evaluate(MEASURE)
        pg.screenshot(path=str(OUT / "red-no-steps-build.png"))
        red_aria = [i["aria"] for i in red_build["items"] if i["key"] in ("music", "volume", "lean")]
        pg.reload(wait_until="load")
        pg.wait_for_selector("[data-prefs]", timeout=20000)
        open_prefs(pg)
        back_aria = [i["aria"] for i in pg.evaluate(MEASURE)["items"] if i["key"] in ("music", "volume", "lean")]
        ctx.close()
        add(
            "discriminative_aria_steps",
            any(a and "共 " in a for a in ok_aria)
            and not any(a and "共 " in a for a in red_aria)
            and any(a and "共 " in a for a in back_aria),
            f"构建产物：源码注入不可达 ⇒ 改对 DOM 注入自检。改前 {ok_aria} ⇒ 摘掉档位半句 {red_aria} ⇒ reload 复原 {back_aria}",
        )
        return

    src = UI / "prefs.ts"
    original = src.read_text(encoding="utf-8")
    broken = original.replace(
        'return `${n}，现在是「${info.word}」，第 ${info.index} 档，共 ${info.total} 档`;',
        'return `${n}，现在是「${info.word}」`; // TMP-MB8-RED',
    )
    if broken == original:
        add("discriminative_aria_steps", False, "注入口没找到（prefAriaText 的返回行改了形状）——判据本身失效，报红")
        return
    try:
        src.write_text(broken, encoding="utf-8")
        ctx = browser.new_context(viewport={"width": 375, "height": 667}, device_scale_factor=1)
        pg = ctx.new_page()
        pg.goto(url, wait_until="load")
        pg.evaluate("() => { localStorage.removeItem('laoyou.save.v4'); localStorage.removeItem('laoyou.prefs.v1'); }")
        pg.reload(wait_until="load")
        enter(pg)
        open_prefs(pg)
        red = pg.evaluate(MEASURE)
        pg.screenshot(path=str(OUT / "red-no-steps.png"))
        ctx.close()
        red_aria = [i["aria"] for i in red["items"] if i["key"] in ("music", "volume", "lean")]
        has_steps = any(a and "共 " in a for a in red_aria)
        add(
            "discriminative_aria_steps",
            not has_steps,
            f"把 prefAriaText 的档位那半句删掉后，aria-label = {red_aria}（不含「共」即判红）",
        )
    finally:
        src.write_text(original, encoding="utf-8")


# ---------------------------------------------------------------- 收尾


def e_checks(browser, url: str) -> None:
    ctx = browser.new_context(viewport={"width": 375, "height": 667}, device_scale_factor=1)
    pg = ctx.new_page()
    pg.goto(url, wait_until="load")
    info = pg.evaluate(
        """async () => {
          try {
            const rs = await navigator.serviceWorker.getRegistrations();
            for (const r of rs) await r.unregister();
            const ks = await caches.keys();
            for (const k of ks) await caches.delete(k);
            const after = await navigator.serviceWorker.getRegistrations();
            return {regs: after.length, caches: (await caches.keys()).length};
          } catch (e) { return {error: String(e)}; }
        }"""
    )
    add("sw_cleared", info.get("regs") == 0 and info.get("caches") == 0, f"Service Worker 注册 {info.get('regs')} 个、缓存 {info.get('caches')} 个")
    ctx.close()


def recheck_after_restore(browser, url: str) -> None:
    """判别力改过源码之后，确认三条主判据回到绿（否则「还原」这件事本身没被验过）。"""
    seen: dict[str, dict] = {}
    for tag, w, h in (VIEWS[0], VIEWS[1]):
        ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
        pg = ctx.new_page()
        pg.goto(url, wait_until="load")
        pg.evaluate("() => { localStorage.removeItem('laoyou.save.v4'); localStorage.removeItem('laoyou.prefs.v1'); }")
        pg.reload(wait_until="load")
        enter(pg)
        open_prefs(pg)
        seen[tag] = pg.evaluate(MEASURE)
        ctx.close()
    short = [f"{tag}:{i['key']}" for tag, d in seen.items() for i in d["items"] if i["h"] < TAP_MIN - TOL or i["w"] < TAP_MIN - TOL]
    d320 = seen[VIEWS[0][0]]
    aria = [i["aria"] for i in seen[VIEWS[1][0]]["items"] if i["key"] in ("music", "volume", "lean")]
    adds = [
        ("after_restore_tap_floor", not short, f"还原后仍全部 ≥44（不足：{short or '无'}）"),
        (
            "after_restore_no_scroll_320",
            d320["body"]["sh"] <= d320["body"]["ch"] + 1 and not [i["key"] for i in d320["items"] if not (i["inView"] and i["hit"])],
            f"还原后 320 正文 {d320['body']['sh']}/{d320['body']['ch']}，点不到：{[i['key'] for i in d320['items'] if not (i['inView'] and i['hit'])] or '无'}",
        ),
        (
            "after_restore_aria_steps",
            all(a and "共 " in a for a in aria),
            f"还原后 aria-label 又含档位：{aria}",
        ),
    ]
    for name, ok, detail in adds:
        add(name, ok, detail)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=os.environ.get("PW_URL", "http://localhost:4247/"))
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    source_checks()
    behaviour_check()

    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        runtime_checks(browser, args.url)
        discriminative(browser, args.url)
        # 判别力把源码改回去之后，抽三条主判据复量一次确认回到绿
        recheck_after_restore(browser, args.url)
        e_checks(browser, args.url)
        browser.close()

    ok = sum(1 for r in results if r["ok"])
    (OUT / "probe.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    for r in results:
        mark = "PASS" if r["ok"] else "FAIL"
        print(f"[{mark}] {r['name']}: {r['detail'][:220]}")
    print(f"\n{ok}/{len(results)} true")
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
