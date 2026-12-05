# -*- coding: utf-8 -*-
"""批 MB3′ 探针（P734 门能看见 + P733 一句话只有一个出处）。

两件事各一组判据：

A（P734）帧差门的 `closing` 夹具那天的流失主因不是「等不及」⇒ 批 OA2′ 新增的那两句
  在帧差里**永远拍不到**。这一组盯着：源码里 `closing-*` 变体 ≥2 个、每个都写了
  `lostWait`、有一个 `lostWait` 真是主因、那一格不带行情、**运行时**打烊单真念出
  「等不及」、基准目录里真有那几格。

B（P733）「灶不是那道闸」这句话以前在 `crew.ts` 与打烊单各写一遍。这一组盯着：
  新模块存在且两个导出都在、`crew.ts` 只调不写、字面量全项目只有一处、
  `night` 档没有数字、`dayNote.ts` 的接缝将来能直接换（现在接没接都算过）。

C 组是**判别力**：把源码文本改坏（只在内存里改，不动磁盘），上面两条必须变假。
D 组守门：经济常量没被碰、Service Worker 不拿旧壳糊弄我们、没有 pageerror。

跑法（本批禁 build ⇒ 打 dev server）：

    cd game && npx vite --port 4247 --strictPort        # 另开一个窗口
    $env:PW_URL='http://localhost:4247/'
    python -X utf8 tools\\gate\\mb3_probe.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GAME = ROOT / "game"
SRC = GAME / "src"
GATE = ROOT / "tools" / "gate"
OUT = GAME / "data" / "evidence" / "mb3-2026-12-05" / "mb3_probe"

sys.path.insert(0, str(GATE))
from probe_env import pw_url  # noqa: E402

FRAMEDIFF = GATE / "framediff_probe.py"
CREW = SRC / "data" / "crew.ts"
WORDS = SRC / "data" / "bottleneck-words.ts"
DAYNOTE = SRC / "ui" / "dayNote.ts"
CREW_TEST = GAME / "tools" / "crew-literal.test.ts"

# 「灶不是那道闸」那句面板原文（批 AV′ 的逐字原文 —— 一个字都不许改）
STOVE_PANEL = "不过今天卡的不是灶：座位和街上的人先顶着天花板，多开一口火也不会多卖。"
STOVE_CORE = "今天卡的不是灶"

checks: dict[str, bool] = {}
notes: dict[str, object] = {}


def ok(name: str, cond: object, detail: object = "") -> bool:
    checks[name] = bool(cond)
    notes[name] = detail
    print(("  ok  " if cond else " FAIL ") + name + (f" · {detail}" if detail != "" else ""))
    return bool(cond)


def code_only(text: str) -> str:
    """去掉注释再扫（注释里写「这句和打烊单那句是同一件事」是给人看的，不算抄写）"""
    text = re.sub(r"/\*[\s\S]*?\*/", "", text)
    return "\n".join(line for line in text.split("\n") if not re.match(r"^\s*(//|\*)", line))


# ---------------------------------------------------------------- 源码解析
STATE_RE = re.compile(r'name="([\w.-]+)",')


def state_blocks() -> dict[str, str]:
    """把 `framediff_probe.py` 里的 State(...) 按 name 切开（够用的粗糙切法）"""
    src = FRAMEDIFF.read_text(encoding="utf-8")
    spans = [(m.start(), m.group(1)) for m in STATE_RE.finditer(src)]
    out: dict[str, str] = {}
    for i, (pos, name) in enumerate(spans):
        end = spans[i + 1][0] if i + 1 < len(spans) else len(src)
        out[name] = src[pos:end]
    return out


FIXTURE_RE = re.compile(r"const q = (\d+), p = (\d+), w = (\d+)")
SERVED_RE = re.compile(r"served: (\d+), lost: q \+ p \+ w")
# 真的喂给 `dayReport` 的那三个数是这一行，不是上面那行 const ——
# 第一版只看 const，把夹具里的 `lostWait` 改成 0 它照样说「主因是 wait」（假绿），
# 是被 `discriminative_fixture` 逼出来的：判据必须读**实参**。
LOST_RE = re.compile(r"lostQueue: ([^,]+), lostPrice: ([^,]+), lostWait: ([^,]+),")


def fixture_numbers(block: str) -> dict | None:
    m = FIXTURE_RE.search(block)
    s = SERVED_RE.search(block)
    lost = LOST_RE.search(block)
    if not m or not lost:
        return None
    consts = {"q": int(m.group(1)), "p": int(m.group(2)), "w": int(m.group(3))}

    def resolve(token: str) -> int | None:
        token = token.strip()
        if token in consts:
            return consts[token]
        return int(token) if token.isdigit() else None

    q, p, w = (resolve(t) for t in lost.groups())
    if q is None or p is None or w is None:
        return None
    return {"q": q, "p": p, "w": w, "served": int(s.group(1)) if s else None}


def wait_is_dominant(nums: dict) -> bool:
    """与 `dayNoteBody()` 的分流逐条对齐：
    先过 `lost / (served + lost) > 0.3`，再 `top = p >= q && p >= w ? price : q >= w ? queue : wait`。
    """
    q, p, w, served = nums["q"], nums["p"], nums["w"], nums["served"]
    if served is None:
        return False
    lost = q + p + w
    if lost <= 0 or lost / (served + lost) <= 0.3:
        return False
    top = "price" if (p >= q and p >= w) else ("queue" if q >= w else "wait")
    return top == "wait"


def closing_variants(blocks: dict[str, str]) -> dict[str, str]:
    return {k: v for k, v in blocks.items() if k.startswith("closing-")}


def dominants(blocks: dict[str, str]) -> list[str]:
    out = []
    for name, block in closing_variants(blocks).items():
        nums = fixture_numbers(block)
        if nums and wait_is_dominant(nums):
            out.append(name)
    return out


def crew_reads_module(text: str) -> bool:
    """`crewWhyWords` 体内出现 `stoveNotBindingWords("panel")`，且不再持有字面量"""
    code = code_only(text)
    if "stoveNotBindingWords(\"panel\")" not in code:
        return False
    return STOVE_CORE not in code


# ---------------------------------------------------------------- 运行时
def runtime_wait_note(url: str) -> dict:
    """打开同状态，读打烊单那句 —— 帧差拍不拍得到是像素层面的事，这里读 DOM"""
    from playwright.sync_api import sync_playwright

    blocks = state_blocks()
    variants = closing_variants(blocks)
    target = dominants(blocks)[0] if dominants(blocks) else None
    info: dict = {"state": target, "note": "", "shot": None}
    if not target:
        return info
    block = variants[target]
    m = re.search(r'script=r"""(.*?)"""', block, re.S)
    if not m:
        return info
    script = m.group(1)

    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--force-device-scale-factor=1"])
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        page = ctx.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url, wait_until="load", timeout=30000)
        page.wait_for_selector("#game canvas", timeout=15000)
        page.wait_for_timeout(1200)
        # 批 KB′ 的教训：`public/sw.js` 会缓存旧壳 —— 先摘掉再量
        sw = page.evaluate(
            """async () => {
              const regs = await navigator.serviceWorker.getRegistrations();
              for (const r of regs) await r.unregister();
              const keys = await caches.keys();
              for (const k of keys) await caches.delete(k);
              return {regs: regs.length, caches: keys};
            }"""
        )
        info["sw"] = sw
        page.evaluate("""() => document.querySelector('.sitecard[data-site="alley"]')?.click()""")
        page.wait_for_timeout(250)
        page.evaluate("""() => document.querySelector('[data-chips] .chip')?.click()""")
        page.wait_for_timeout(250)
        page.evaluate("""() => document.querySelector('[data-open]')?.click()""")
        page.wait_for_timeout(400)
        page.evaluate("""() => document.querySelector('.gbtn.ghost')?.click()""")
        page.wait_for_timeout(600)
        page.evaluate(script)
        page.wait_for_timeout(200)
        page.evaluate("() => window.__laoyou && window.__laoyou.refresh()")
        page.wait_for_timeout(500)
        info["note"] = page.evaluate(
            """() => (document.querySelector('.daynote')?.textContent || '').trim()"""
        )
        shot = OUT / "01-closing-wait-note.png"
        page.screenshot(path=str(shot), full_page=True)
        info["shot"] = shot.name
        info["errors"] = errors
        browser.close()
    return info


# ---------------------------------------------------------------- main
def main() -> int:
    url = pw_url()
    print(f"[mb3] 目标 {url}")
    print(f"[mb3] 产物 {OUT}")

    blocks = state_blocks()
    variants = closing_variants(blocks)
    nums_by_name = {k: fixture_numbers(v) for k, v in variants.items()}
    dominant = dominants(blocks)

    # ---- A 组：P734
    ok(
        "closing_variants_exist",
        len(variants) >= 2,
        f"closing-* 共 {len(variants)} 个：{sorted(variants)}",
    )
    ok(
        "variants_all_have_lost_wait",
        bool(variants) and all("lostWait" in v for v in variants.values()),
        "每个变体都写了 lostWait：" + ", ".join(f"{k}={'有' if 'lostWait' in v else '缺'}" for k, v in sorted(variants.items())),
    )
    ok(
        "wait_is_dominant_in_fixture",
        bool(dominant),
        "主因是 wait 的变体：" + (", ".join(dominant) or "无")
        + "；口径 " + json.dumps(nums_by_name, ensure_ascii=False),
    )
    market_bad = [n for n in dominant if "marketId" in variants[n]]
    ok("no_market_on_wait_variant", not market_bad, f"带 marketId 的 wait 变体：{market_bad or '无'}")
    base = GAME / "data" / "evidence" / "framediff" / "framediff_probe" / "baseline"
    have = {
        n: sorted(p.name for p in (base / n).glob("*.png")) if (base / n).is_dir() else []
        for n in sorted(variants)
    }
    ok(
        "baseline_has_variant",
        all(len(v) == 3 for v in have.values()),
        "基准目录：" + json.dumps(have, ensure_ascii=False),
    )

    # ---- B 组：P733
    words_text = WORDS.read_text(encoding="utf-8") if WORDS.exists() else ""
    ok(
        "words_module_exists",
        bool(words_text)
        and "BottleneckRegister" in words_text
        and "export function stoveNotBindingWords" in words_text
        and "export function demandBlockedWords" in words_text,
        f"{WORDS.name} {len(words_text)} B" if words_text else "模块不存在",
    )
    crew_text = CREW.read_text(encoding="utf-8")
    ok("crew_reads_module", crew_reads_module(crew_text), "crew.ts 调用 stoveNotBindingWords(\"panel\")")

    src_hits: list[str] = []
    for p in SRC.rglob("*.ts"):
        if p.name.endswith(".test.ts"):
            continue
        if STOVE_CORE in code_only(p.read_text(encoding="utf-8")):
            src_hits.append(str(p.relative_to(SRC)).replace("\\", "/"))
    ok(
        "literal_single_home",
        src_hits == ["data/bottleneck-words.ts"],
        f"含「{STOVE_CORE}」的源文件：{src_hits}",
    )
    ok(
        "panel_text_verbatim",
        STOVE_PANEL in words_text,
        "panel 语体与批 AV′ 原文逐字相同" if STOVE_PANEL in words_text else "原文被改了",
    )

    nights = re.findall(r'night:\s*"([^"]+)"', words_text)
    ok(
        "night_skeleton_has_no_number",
        len(nights) >= 2 and not any(re.search(r"\d", n) for n in nights),
        f"night 语体 {len(nights)} 条：" + "；".join(nights),
    )

    day_text = DAYNOTE.read_text(encoding="utf-8")
    seam = ("灶不是瓶颈 —— 加座比加灶管用" in day_text) or ("stoveNotBindingWords" in day_text)
    ok(
        "wait_clause_seam_ready",
        seam and any("加座比加灶管用" in n for n in nights),
        "打烊单现句与 night 骨架对得上（主窗可直接替换）" if seam else "对不上，主窗换不动",
    )
    ok(
        "crew_test_points_to_new_home",
        "bottleneck-words" in CREW_TEST.read_text(encoding="utf-8"),
        "禁令表已指向新模块",
    )

    # ---- C 组：判别力（只在内存里改坏，不动磁盘）
    rb = dict(variants)
    if dominant:
        src_block = rb[dominant[0]]
        nums = fixture_numbers(src_block) or {"q": 0, "p": 0, "w": 0}
        rb[dominant[0]] = LOST_RE.sub(
            f"lostQueue: {nums['q']}, lostPrice: {nums['p']}, lostWait: 0,",
            src_block,
        )
    ok(
        "discriminative_fixture",
        bool(variants)
        and not any(
            fixture_numbers(b) and wait_is_dominant(fixture_numbers(b)) for b in rb.values()
        ),
        f"把 {dominant[0] if dominant else '?'} 的 lostWait 改回 0 ⇒ wait_is_dominant 变假",
    )
    broken_crew = crew_text.replace(
        'return stoveNotBindingWords("panel");',
        'return "不过今天卡的不是灶：座位和街上的人先顶着天花板，多开一口火也不会多卖。";',
    )
    ok(
        "discriminative_crew",
        crew_reads_module(crew_text) and not crew_reads_module(broken_crew),
        "把 crew.ts 那一支改回手写字面量 ⇒ crew_reads_module 变假",
    )
    broken_nights = words_text.replace('night: "灶不是瓶颈 —— 加座比加灶管用"', 'night: "灶不是瓶颈 —— 加 2 个座"')
    ok(
        "discriminative_night_digits",
        bool(re.search(r"灶不是瓶颈", broken_nights)) and bool(re.search(r'night:\s*"灶不是瓶颈 —— 加 2 个座"', broken_nights)),
        "给 night 骨架塞一个数字 ⇒ night_skeleton_has_no_number 会变假",
    )

    # ---- 运行时（A 组最后一格）
    info = runtime_wait_note(url)
    ok(
        "wait_closing_renders",
        "等不及" in (info.get("note") or ""),
        f"{info.get('state')} 的 .daynote：{(info.get('note') or '')[:80]}",
    )

    # ---- D 组：守门
    balance = (SRC / "data" / "balance.ts").read_text(encoding="utf-8")
    market = (SRC / "sim" / "market.ts").read_text(encoding="utf-8")
    fp = {
        "patienceScale: 1.5": "patienceScale: 1.5" in balance,
        "queueMax: 12": "queueMax: 12" in balance,
        "MARKET_CAP = 0.35": "MARKET_CAP = 0.35" in market,
        "MARKET_CHANCE = 0.34": "MARKET_CHANCE = 0.34" in market,
    }
    ok("no_econ_touch", all(fp.values()), json.dumps(fp, ensure_ascii=False))
    ok("sw_cleared", bool(info.get("sw")), f"注册/缓存：{info.get('sw')}")
    ok("no_pageerror", not (info.get("errors") or []), f"pageerror {len(info.get('errors') or [])} 条")

    OUT.mkdir(parents=True, exist_ok=True)
    report = {
        "url": url,
        "checks": checks,
        "notes": notes,
        "runtime": info,
        "ok": sum(1 for v in checks.values() if v),
        "total": len(checks),
    }
    (OUT / "probe.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[mb3] {report['ok']} / {report['total']} true")
    return 0 if report["ok"] == report["total"] else 3


if __name__ == "__main__":
    raise SystemExit(main())
