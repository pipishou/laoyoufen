# -*- coding: utf-8 -*-
"""批 BX′ 的探针：手艺点树接进店铺页（解 P591 的一半）、并与开罗重新对一次账。

判据（这一批自己定的，写进 `docs/开罗对照BX′-2026-12-01.md`）：
  1. 店铺页里真的画出了手艺那一段：**十六条** 手艺各有自己的按钮（`data-act="buyperk"`），
     四条线（镬气/刀工/记性/人情）各一块 `.pblock`；
  2. 一点也没有的时候抬头写「还剩 0 点手艺」，并且每项写清为什么点不了；
  3. 段位抬到第 12 段（`gradeLevel = 12` ⇒ 64 点），四线的起手都能点（`pc can`）；
  4. 点掉一项：点数 **减 3**、那一格变 `pc on`、抬头数从 `0 / 16` 变 `1 / 16`
     —— 这一条同时钉住**缓存键**（`s.perks` 进了 shop 分支的 key，不然买完不重画）；
  5. 底栏仍然只有 **六枚**页签（`#bottombar` 里没有 `data-tab="perk"`）：
     批 BX′ 第一版加过第七枚，`bp_probe` 的 `landscape_dock_two_rows` 当场红
     （667×375 的 strip 形态 dockH 涨到三行）—— 这条把那次决定钉在门上；
  6. 而 `perk` 页签本身仍是空壳（< 200 B）—— **P591 只解了一半**，这条不许被说成解掉了；
  7. 双向证明：把读到的店铺页 HTML 里那一段整块删掉，同一个计数函数必须返回 0
     —— 证明前面那条「16 个按钮」不是把断言写成了恒真；
  8. 1440 与 375 两个视口都没有横向滚动，控制台除 `/laoyou-api/` 404 外干净、无 pageerror。

跑法（必须在仓库根，`OUT` 是相对路径；改面板文案后要先 `npm run -s build`）：
    PW_URL=http://localhost:4247/ python -X utf8 tools/gate/bx_probe.py
"""
import json
import os
import re

from playwright.sync_api import sync_playwright
from probe_env import pw_url

URL = pw_url()
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "game", "data", "evidence", "bx-2026-12-01", "bx_probe")
os.makedirs(OUT, exist_ok=True)

INIT = """
(async () => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  for (let i = 0; i < 60; i += 1) {
    if (window.__laoyou && window.__laoyou.state) break;
    await sleep(100);
  }
  const $ = (sel) => document.querySelector(sel);
  $('.sitecard[data-site="alley"]')?.click();
  await sleep(200);
  $('[data-chips] .chip')?.click();
  await sleep(200);
  $('[data-open]')?.click();
  await sleep(400);
  $('.gbtn.ghost')?.click();
  await sleep(600);
  $('[data-tab="recipe"]')?.click();
  await sleep(300);
  $('[data-tab2="shop"]')?.click();
  await sleep(400);
  return true;
})()
"""

# 店铺页里的手艺那一段：十六条按钮、四块线、抬头点数、买得起/已点的计数
READ_PERK = """
() => {
  const body = document.querySelector('[data-body="shop"]');
  if (!body) return { found: false };
  const btns = Array.from(body.querySelectorAll('[data-act="buyperk"]'));
  const txt = body.textContent || '';
  const m = txt.match(/还剩\\s*(\\d+)\\s*点手艺/);
  const got = txt.match(/点了\\s*(\\d+)\\s*\\/\\s*(\\d+)\\s*项/);
  return {
    found: true,
    buy: btns.length,
    can: btns.filter((b) => b.className.includes('can')).length,
    on: btns.filter((b) => b.className.includes('on')).length,
    blocks: body.querySelectorAll('.pblock').length,
    heads: Array.from(body.querySelectorAll('.phead')).map((e) => e.textContent.trim().replace(/\\s+/g, '')),
    pts: m ? Number(m[1]) : null,
    got: got ? Number(got[1]) : null,
    total: got ? Number(got[2]) : null,
    says_short: /还差\\s*\\d+\\s*点手艺/.test(txt),
    html: body.innerHTML,
    perkPane: (document.querySelector('[data-body="perk"]') || {}).innerHTML || '',
    docScroll: document.documentElement.scrollWidth,
    innerW: window.innerWidth,
    tabs: document.querySelectorAll('#bottombar [data-tab]').length,
    perkTab: document.querySelectorAll('#bottombar [data-tab="perk"]').length,
  };
}
"""

SET_GRADE = "() => { window.__laoyou.state.gradeLevel = 12; }"
BUY_FIRST = """
() => {
  const b = document.querySelector('[data-body="shop"] [data-act="buyperk"]');
  if (!b) return false;
  b.click();
  return true;
}
"""


def count_buy(html):
    """同一个计数方式，给「双向证明」用。"""
    return len(re.findall(r'data-act="buyperk"', html))


def main():
    checks = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge")
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        page = ctx.new_page()
        errs = []

        def on_console(msg):
            if msg.type == "error":
                errs.append({"text": msg.text, "url": (msg.location or {}).get("url", "")})

        page.on("console", on_console)
        page.on("pageerror", lambda e: errs.append({"text": str(e), "url": "pageerror"}))
        page.goto(URL, wait_until="networkidle")
        page.evaluate(INIT)
        page.wait_for_timeout(600)

        # ── 一、判据①：十六条手艺都画在店铺页里，四条线各一块
        doc = page.evaluate(READ_PERK)
        checks["section_found"] = doc.get("found") is True
        checks["sixteen_perks"] = doc.get("buy") == 16
        checks["four_family_blocks"] = doc.get("blocks") == 4
        heads = " ".join(doc.get("heads") or [])
        checks["four_family_names"] = all(n in heads for n in ("镬气", "刀工", "记性", "人情"))
        page.screenshot(path=os.path.join(OUT, "01-shop-perk-1440x900.png"), full_page=False)

        # ── 二、判据②：零点时抬头与逐项原因
        checks["says_zero_points"] = doc.get("pts") == 0
        checks["says_why_locked"] = doc.get("says_short") is True
        checks["nothing_buyable_at_zero"] = doc.get("can") == 0

        # ── 三、判据③：第 12 段 64 点，四线起手可点
        page.evaluate(SET_GRADE)
        page.evaluate("() => document.querySelector('#bottombar [data-tab=\"shop\"]').click()")
        page.wait_for_timeout(500)
        mid = page.evaluate(READ_PERK)
        checks["points_follow_grade"] = mid.get("pts") == 64
        checks["four_starters_buyable"] = mid.get("can") == 4

        # ── 四、判据④：点掉一项（点数 −3、变已点、抬头数 +1 ⇒ 缓存键生效）
        page.evaluate(BUY_FIRST)
        page.wait_for_timeout(600)
        after = page.evaluate(READ_PERK)
        checks["points_after_buy"] = after.get("pts") == 61
        checks["one_marked_on"] = after.get("on") == 1
        checks["head_counts_one"] = after.get("got") == 1
        checks["head_counts_total"] = after.get("total") == 16
        state = page.evaluate(
            "() => ({ perks: window.__laoyou.state.perks, gl: window.__laoyou.state.gradeLevel })"
        )
        checks["state_has_perk"] = list((state.get("perks") or {}).keys()) == ["heat_taste_1"]
        page.screenshot(path=os.path.join(OUT, "02-bought-1440x900.png"), full_page=False)

        # ── 五、判据⑤⑥：底栏仍是六枚；perk 页签本身仍空（P591 只解一半）
        checks["bottombar_still_six"] = doc.get("tabs") == 6
        checks["no_perk_tab_in_bottombar"] = doc.get("perkTab") == 0
        checks["perk_tab_pane_still_empty"] = len(doc.get("perkPane") or "") < 200

        # ── 六、判据⑦：双向证明 —— 整段删掉，同一个计数器必须归零
        real = count_buy(doc.get("html") or "")
        stripped = re.sub(r'<div class="pblock">.*?</div>\s*</div>', "", doc.get("html") or "", flags=re.S)
        checks["proof_counts_real_sixteen"] = real == 16
        checks["proof_strip_to_zero"] = count_buy(stripped) < real
        checks["proof_counts_zero_when_removed"] = 'data-act="buyperk"' not in stripped

        # ── 七、判据⑧：两个视口都不横向滚动
        checks["no_hscroll_desktop"] = doc.get("docScroll") == doc.get("innerW")

        phone = browser.new_context(
            viewport={"width": 375, "height": 667},
            device_scale_factor=1,
            is_mobile=True,
            has_touch=True,
        )
        ph = phone.new_page()
        ph.on("pageerror", lambda e: errs.append({"text": str(e), "url": "pageerror"}))
        ph.goto(URL, wait_until="networkidle")
        ph.evaluate(INIT)
        ph.wait_for_timeout(600)
        pdoc = ph.evaluate(READ_PERK)
        checks["phone_sixteen_perks"] = pdoc.get("buy") == 16
        checks["no_hscroll_phone"] = pdoc.get("docScroll") == pdoc.get("innerW")
        ph.screenshot(path=os.path.join(OUT, "03-phone-375x667.png"), full_page=False)
        phone.close()

        noisy = [e for e in errs if e.get("url") != "pageerror" and "laoyou-api" not in (e.get("url") or "")]
        pageerrors = [e for e in errs if e.get("url") == "pageerror"]
        checks["console_clean"] = len(noisy) == 0
        checks["no_pageerror"] = len(pageerrors) == 0
        ctx.close()
        browser.close()

    total = len(checks)
    okn = sum(1 for v in checks.values() if v)
    print(json.dumps({k: v for k, v in checks.items()}, ensure_ascii=False, indent=1))
    print(f"{okn} / {total} true")
    if noisy:
        print("console:", json.dumps(noisy[:5], ensure_ascii=False))
    if pageerrors:
        print("pageerror:", json.dumps(pageerrors[:5], ensure_ascii=False))
    return 0 if okn == total else 3


if __name__ == "__main__":
    raise SystemExit(main())
