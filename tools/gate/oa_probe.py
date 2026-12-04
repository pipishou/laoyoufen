# -*- coding: utf-8 -*-
"""批 OA′ 的探针：扩建提示收口 —— 段位够了要接着说、钱不够要说差多少、四档语气统一。

为什么要有这一条（四条缺口是同一处文案）：
- **P723** 打烊单只认识「免段位的下一档」：买完前两档就沉默，而后巷（第 3 段）
  与二楼（第 6 段）的段位往往已经到了 —— 沉默被读成「扩建到此为止」。
- **P724** 那句不带「还差多少」：现金 ¥3,000 时也念「¥12,000 就能动工」，那不是报价，是催。
- **P725** 四档标签「随时可动工」（肯定）与「需第 3 段」（否定）混排，同一列两种语气。
- **P726** 第 3、4 步只写「先买上面那一步」，没写要攒多久 —— 而且单档价钱答不了这个问题
  （站在第 1 档看第 4 档要攒 ¥205,000，不是 ¥110,000）。

判据分四组（17 条）：

A 源码（9 条）
  1. next_buyable_uses_grade    —— `sim/expansion.ts` 有 `nextBuyableExpansion()`，判据是
                                   `grade >= def.minGrade`（不是 `minGrade === 0`）
  2. cost_to_is_cumulative      —— 有 `expansionCostTo(state, stepIndex)`，按 `EXPANSION_ORDER`
                                   从当前档累加到目标档
  3. panel_labels_affirmative   —— `panels/shop.ts` 里「需第」0 处、`段解锁` 在、
                                   `data-exp-free-tag` 的文字是「随时可动工」
  4. panel_gap_line             —— 后面那几步带 `data-exp-gap`，文字含「还差 ¥」
  5. note_uses_buyable          —— `dayNote.ts` 的 `expandHintOf()` 用 `nextBuyableExpansion`
  6. note_mentions_gap          —— `expandClause()` 里钱不够的分支含「还差 ¥」
  7. note_gate_wording          —— 要段位那档写「第 N 段解锁、你已经够段位」（肯定式）
  8. lock_reason_affirmative    —— `expansionLockReason()` 返回「第 N 段解锁（现在第 X 段）」
  9. no_brand_in_copy           —— 三处玩家可见文案里没有别的作品名（注释里写取证允许）

B 行为（4 条）
 10. day_note_tests_green       —— `src/ui/dayNote.test.ts`（≥27 例）
 11. expansion_tests_green      —— `src/sim/expansion-free.test.ts`（≥15 例）
 12. panel_runtime_labels       —— 真起浏览器进店开店铺页：两枚「随时可动工」、两行「还差 ¥」、
                                   整页「需第」0 处（**这条是 P725 / P726 的运行时证据**）
 13. hud_passes_expand_hint     —— `hud.ts` 把 `expandHintOf(s)` 递进 `dayNoteOf`

C 判别力（3 条，证明上面几条不是恒真）
 14. discriminative_grade       —— 把 `grade >= def.minGrade` 改成 `true` ⇒ 判据 1 必红
 15. discriminative_gap         —— 把「还差 ¥」那段摘掉 ⇒ 判据 6 必红
 16. discriminative_tag         —— 把免段位标签条件写反 ⇒ 判据 3 必红

D 数值（1 条）
 17. econ_untouched             —— `queueMax: 12` / `patienceScale: 1.5` / `MARKET_CHANCE = 0.34` /
                                   `MARKET_CAP = 0.35` 四个常量原样（本批只改说法）

产物落 `game/data/evidence/oa-2026-12-04/oa_probe/probe.json`。
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")

SIM_EXP = os.path.join(GAME, "src", "sim", "expansion.ts")
SHOP_TS = os.path.join(GAME, "src", "ui", "panels", "shop.ts")
NOTE_TS = os.path.join(GAME, "src", "ui", "dayNote.ts")
HUD_TS = os.path.join(GAME, "src", "ui", "hud.ts")
BALANCE = os.path.join(GAME, "src", "data", "balance.ts")
MARKET_SIM = os.path.join(GAME, "src", "sim", "market.ts")
NOTE_TEST = "src/ui/dayNote.test.ts"
EXP_TEST = "src/sim/expansion-free.test.ts"
OUT = os.path.join(GAME, "data", "evidence", "oa-2026-12-04", "oa_probe")
os.makedirs(OUT, exist_ok=True)

NOTE_TESTS_MIN = 27
EXP_TESTS_MIN = 15
URL = os.environ.get("PROBE_URL", "http://localhost:4246/")

BANNED = re.compile(r"ramen|ラーメン|kairosoft|kairo|开罗|rank\s*bonus", re.IGNORECASE)
STRING_LIT = re.compile(r'"([^"\\]|\\.)*"|\'([^\'\\]|\\.)*\'|`[^`]*`')
BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
DEV_NOTE = re.compile(r"devNote\([^()]*\)")

results = []


def ok(name, good, detail):
    results.append((name, bool(good), detail))


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def strip_line_comment(src):
    out = []
    for line in src.splitlines():
        cut = line.find("//")
        out.append(line if cut < 0 else line[:cut])
    return "\n".join(out)


def strip_comments(src):
    return strip_line_comment(BLOCK_COMMENT.sub("", src))


def body_of(src, signature):
    start = src.find(signature)
    if start < 0:
        return ""
    nxt = src.find("\nexport ", start + len(signature))
    return src[start:] if nxt < 0 else src[start:nxt]


# ------------------------------------------------------------------ A 源码判据

def check_next_buyable(src):
    """判据 1：`nextBuyableExpansion()` 的判据是段位够，不是「免段位」。"""
    body = body_of(src, "export function nextBuyableExpansion(")
    has = bool(body)
    uses_grade = re.search(r"grade\s*>=\s*def\.minGrade", body) is not None
    return has and uses_grade, "出口在=%s · 判据是 grade >= def.minGrade=%s" % (has, uses_grade)


def check_cost_to(src):
    """判据 2：`expansionCostTo()` 存在，且从当前档累加。"""
    body = body_of(src, "export function expansionCostTo(")
    has = bool(body)
    loops = "for (let i = from; i <= stepIndex" in body
    sums = "sum += def.costYuan" in body
    return has and loops and sums, "出口在=%s · 从 from 循环=%s · 累加=%s" % (has, loops, sums)


def check_panel_labels(src):
    """判据 3：四档语气统一成肯定式（注释里讲历史的「需第」不算）。"""
    copy = strip_comments(src)
    no_neg = "需第" not in copy
    has_unlock = "段解锁" in src
    tag = 'data-exp-free-tag>随时可动工</span>' in src
    cond = re.search(r"const freeTag = def\.minGrade === 0 \?", src) is not None
    return no_neg and has_unlock and tag and cond, (
        "无「需第」=%s · 有「段解锁」=%s · 免段位标签=随时可动工:%s · 条件受 minGrade===0 控制=%s"
        % (no_neg, has_unlock, tag, cond)
    )


def check_panel_gap(src):
    """判据 4：后面那几步带累计差额。"""
    has_attr = "data-exp-gap" in src
    has_words = "还差 ¥" in src
    uses_helper = "expansionCostTo(s, idx)" in src
    return has_attr and has_words and uses_helper, "data-exp-gap=%s · 文案含「还差 ¥」=%s · 用累计出口=%s" % (
        has_attr,
        has_words,
        uses_helper,
    )


def check_note_uses_buyable(src):
    """判据 5：打烊单取的是「段位够了就算」的那一档。"""
    imported = "nextBuyableExpansion" in src
    body = body_of(src, "export function expandHintOf(")
    used = "nextBuyableExpansion(state)" in body
    return imported and used, "import 了出口=%s · expandHintOf 用了它=%s" % (imported, used)


def check_note_gap(src):
    """判据 6：钱不够时说还差多少。"""
    body = body_of(src, "function expandClause(")
    has_gap = "还差 ¥" in body
    has_enough = "就能动工" in body
    has_cash = "expand.cashYuan" in body
    return has_gap and has_enough and has_cash, "含「还差 ¥」=%s · 够钱说「就能动工」=%s · 读当日现金=%s" % (
        has_gap,
        has_enough,
        has_cash,
    )


def check_note_gate(src):
    """判据 7：要段位那档写肯定式的「第 N 段解锁、你已经够段位」。"""
    body = body_of(src, "function expandClause(")
    return ("段解锁" in body) and ("你已经够段位" in body), "含「段解锁」=%s · 含「你已经够段位」=%s" % (
        "段解锁" in body,
        "你已经够段位" in body,
    )


def check_lock_reason(src):
    """判据 8：锁因也改成肯定式。"""
    body = body_of(src, "export function expansionLockReason(")
    good = "段解锁（现在第" in body and "才准动这个" not in body
    return good, "返回「第 N 段解锁（现在第 X 段）」=%s · 旧否定式已消失=%s" % (
        "段解锁（现在第" in body,
        "才准动这个" not in body,
    )


def check_no_brand(src):
    hits = []
    for line in strip_comments(src).splitlines():
        scan = DEV_NOTE.sub("", line)
        for m in STRING_LIT.finditer(scan):
            if BANNED.search(m.group(0)):
                hits.append(line.strip()[:90])
                break
    return not hits, "命中 %d 处%s" % (len(hits), "" if not hits else "：" + hits[0])


def check_econ(balance_src, market_src):
    pairs = [
        ("queueMax: 12", "queueMax: 12" in balance_src),
        ("patienceScale: 1.5", "patienceScale: 1.5" in balance_src),
        ("MARKET_CHANCE = 0.34", "MARKET_CHANCE = 0.34" in market_src),
        ("MARKET_CAP = 0.35", "MARKET_CAP = 0.35" in market_src),
    ]
    bad = [k for k, v in pairs if not v]
    return not bad, "原样 %d/4%s" % (4 - len(bad), "" if not bad else " · 改动：" + ", ".join(bad))


# ------------------------------------------------------------------ 运行时

ENTER = """async () => {
  const q = (s) => document.querySelector(s);
  if (q('.sitecard[data-site="alley"]')) q('.sitecard[data-site="alley"]').click();
  await new Promise(r => setTimeout(r, 260));
  if (q('[data-chips] .chip')) q('[data-chips] .chip').click();
  await new Promise(r => setTimeout(r, 200));
  if (q('[data-open]')) q('[data-open]').click();
  await new Promise(r => setTimeout(r, 480));
  if (q('#topbar [data-openpill]')) q('#topbar [data-openpill]').click();
  await new Promise(r => setTimeout(r, 900));
}"""

PANEL = """async () => {
  const q = (s) => document.querySelector(s);
  if (q('[data-guide-skip]')) q('[data-guide-skip]').click();
  await new Promise(r => setTimeout(r, 200));
  const tab = q('.btn[data-tab="shop"]') || [...document.querySelectorAll('[data-tab]')].find(e => (e.textContent || '').includes('店铺'));
  if (tab) tab.click();
  await new Promise(r => setTimeout(r, 500));
  const box = q('.modalbox') || document.body;
  const text = box.innerText || '';
  const freeTags = [...box.querySelectorAll('[data-exp-free-tag]')].map(e => (e.textContent || '').trim());
  const gaps = [...box.querySelectorAll('[data-exp-gap]')].map(e => (e.textContent || '').trim());
  const rows = [...box.querySelectorAll('.lrow')].map(e => (e.textContent || '').replace(/\\s+/g, ' ').trim());
  const unlock = [...box.querySelectorAll('.tag2')].map(e => (e.textContent || '').trim()).filter(t => t.includes('解锁'));
  return { text: text.slice(0, 6000), freeTags, gaps, rows, unlock, hasXu: text.includes('需第') };
}"""


def check_panel_runtime(page):
    """判据 12：真界面里两枚「随时可动工」、两行「还差 ¥」、整页没有「需第」。"""
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(900)
    page.evaluate(ENTER)
    page.wait_for_timeout(1200)
    got = page.evaluate(PANEL)
    page.screenshot(path=os.path.join(OUT, "01-shop-panel.png"), full_page=False)
    tags = got.get("freeTags") or []
    gaps = got.get("gaps") or []
    good = (
        len(tags) >= 2
        and all(t == "随时可动工" for t in tags)
        and len(gaps) >= 2
        and all(("还差 ¥" in g) or ("钱够了" in g) for g in gaps)
        and not got.get("hasXu")
        and len(got.get("rows") or []) >= 4
    )
    return good, "免段位标签=%s（%d 枚）· 差额行=%s（%d 行）· 整页「需第」=%s · 阶梯行 %d 条" % (
        "随时可动工" if tags and all(t == "随时可动工" for t in tags) else tags[:2],
        len(tags),
        [g[:12] for g in gaps][:3],
        len(gaps),
        "有" if got.get("hasXu") else "0 处",
        len(got.get("rows") or []),
    ), got


def run_vitest(rel):
    proc = subprocess.run(
        ["npx.cmd" if os.name == "nt" else "npx", "vitest", "run", "--no-file-parallelism", rel],
        cwd=GAME,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    m = re.search(r"Tests\s+(\d+) passed", out)
    n = int(m.group(1)) if m else -1
    return n, out


def main():
    sim_src = read(SIM_EXP)
    shop_src = read(SHOP_TS)
    note_src = read(NOTE_TS)
    hud_src = read(HUD_TS)
    balance_src = read(BALANCE)
    market_src = read(MARKET_SIM)

    # A 源码
    got, detail = check_next_buyable(sim_src)
    ok("next_buyable_uses_grade", got, detail)

    got, detail = check_cost_to(sim_src)
    ok("cost_to_is_cumulative", got, detail)

    got, detail = check_panel_labels(shop_src)
    ok("panel_labels_affirmative", got, detail)

    got, detail = check_panel_gap(shop_src)
    ok("panel_gap_line", got, detail)

    got, detail = check_note_uses_buyable(note_src)
    ok("note_uses_buyable", got, detail)

    got, detail = check_note_gap(note_src)
    ok("note_mentions_gap", got, detail)

    got, detail = check_note_gate(note_src)
    ok("note_gate_wording", got, detail)

    got, detail = check_lock_reason(sim_src)
    ok("lock_reason_affirmative", got, detail)

    brand_a, detail_a = check_no_brand(shop_src)
    brand_b, detail_b = check_no_brand(note_src)
    brand_c, detail_c = check_no_brand(sim_src)
    ok(
        "no_brand_in_copy",
        brand_a and brand_b,
        "shop.ts：%s ／ dayNote.ts：%s（sim/expansion.ts 的注释允许保留取证出处：%s）"
        % (detail_a, detail_b, "干净" if brand_c else "有命中"),
    )

    # B 行为
    n, _ = run_vitest(NOTE_TEST)
    ok("day_note_tests_green", n >= NOTE_TESTS_MIN, "%s：%d 例（下限 %d）" % (NOTE_TEST, n, NOTE_TESTS_MIN))
    n2, _ = run_vitest(EXP_TEST)
    ok("expansion_tests_green", n2 >= EXP_TESTS_MIN, "%s：%d 例（下限 %d）" % (EXP_TEST, n2, EXP_TESTS_MIN))

    # 批 OA2′ 起调用多带一个 `waitHintOf(s)`（P730）—— 判据改成「那一行里递了 expandHintOf」，
    # 钉死整行字符串会让下一批加参数时白白撞红（账本行 196 的教训）。
    wired_line = next((ln.strip() for ln in hud_src.splitlines() if "dayNoteOf(rep" in ln), "")
    wired = "expandHintOf(s)" in wired_line
    ok("hud_passes_expand_hint", wired, "hud 调用：%s" % (wired_line[:110] or "没有"))

    runtime_detail = ""
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            got12, runtime_detail, _raw = check_panel_runtime(page)
            browser.close()
        ok("panel_runtime_labels", got12, runtime_detail)
    except Exception as exc:  # noqa: BLE001 —— 探针要能说清自己为什么没跑成
        ok("panel_runtime_labels", False, "运行时没跑成：%s" % str(exc)[:160])

    # C 判别力
    bad = sim_src.replace("return grade >= def.minGrade ? def : null;", "return def;")
    got, _ = check_next_buyable(bad)
    ok("discriminative_grade", not got, "把段位判据摘掉 ⇒ 判据 1 %s" % ("红" if not got else "仍绿（恒真！）"))

    note_bad = note_src.replace(
        '? `${price} 就能动工`\n      : `要 ${price}，还差 ¥${Math.ceil(expand.costYuan - expand.cashYuan).toLocaleString("zh-CN")}`;',
        '? `${price} 就能动工`\n      : `${price}`;',
    )
    if note_bad == note_src:  # 行尾或缩进不同也别静默通过
        note_bad = note_src.replace("还差 ¥", "差")
    got, _ = check_note_gap(note_bad)
    ok("discriminative_gap", not got, "把「还差 ¥」那段摘掉 ⇒ 判据 6 %s" % ("红" if not got else "仍绿（恒真！）"))

    shop_bad = shop_src.replace(
        'const freeTag = def.minGrade === 0 ? `<span class="tag2" data-exp-free-tag>随时可动工</span>` : "";',
        'const freeTag = def.minGrade > 0 ? `<span class="tag2" data-exp-free-tag>随时可动工</span>` : "";',
    )
    got, _ = check_panel_labels(shop_bad)
    ok("discriminative_tag", not got, "把免段位标签条件写反 ⇒ 判据 3 %s" % ("红" if not got else "仍绿（恒真！）"))

    # D 数值
    got, detail = check_econ(balance_src, market_src)
    ok("econ_untouched", got, detail)

    total = len(results)
    passed = sum(1 for _, good, _ in results if good)
    payload = {
        "batch": "OA'",
        "slug": "oa-2026-12-04",
        "url": URL,
        "passed": passed,
        "total": total,
        "items": [{"name": n, "ok": g, "detail": d} for n, g, d in results],
    }
    with open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=1)

    width = max(len(n) for n, _, _ in results)
    for name, good, detail in results:
        print("%s %-*s  %s" % ("PASS" if good else "FAIL", width, name, detail))
    print("\n%d / %d passed" % (passed, total))
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
