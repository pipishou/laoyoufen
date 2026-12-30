# -*- coding: utf-8 -*-
"""P1431 只读探针（MB107′）：证明「灶台四料手操」在真实日循环里没有可接的既有 sim 入口。

只读：不写产品代码、不写存档、不启浏览器。跑法：
    python -X utf8 runs/W0-mb107/p1431_probe.py
输出逐项 PASS/FAIL，并同时落 runs/W0-mb107/p1431_probe.log（UTF-8）。全 PASS 才 exit 0。
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GAME = ROOT / "game"
SRC = GAME / "src"
LOG = Path(__file__).resolve().parent / "p1431_probe.log"

LINES: list[str] = []
RESULTS: list[tuple[str, bool]] = []


def out(s: str = "") -> None:
    LINES.append(s)
    print(s)


def check(name: str, cond: bool, detail: str = "") -> None:
    RESULTS.append((name, bool(cond)))
    out(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f" :: {detail}" if detail else ""))


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8-sig")


def src_files() -> list[Path]:
    return sorted(
        p for p in SRC.rglob("*") if p.suffix in (".ts", ".tsx") and p.is_file()
    )


def non_test(files: list[Path]) -> list[Path]:
    return [p for p in files if ".test." not in p.name]


def rel(p: Path) -> str:
    return p.relative_to(ROOT).as_posix()


def hits(files: list[Path], pattern: str) -> list[str]:
    rx = re.compile(pattern)
    found: list[str] = []
    for p in files:
        for i, line in enumerate(read(p).splitlines(), 1):
            if rx.search(line):
                found.append(f"{rel(p)}:{i}: {line.strip()[:120]}")
    return found


def main() -> int:
    out("== MB107' P1431 只读探针（不改产品/不写存档） ==")
    try:
        head = subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        ).stdout.strip()
        status = subprocess.run(
            ["git", "-C", str(ROOT), "status", "--porcelain"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        ).stdout.strip().splitlines()
        out(f"info HEAD={head}  dirty_entries={len(status)}")
    except Exception as exc:  # pragma: no cover
        out(f"info git 不可用: {exc}")

    all_src = src_files()
    prod = non_test(all_src)

    # 01 原型文件与导出
    cm_path = SRC / "sim" / "cookManual.ts"
    cm = read(cm_path) if cm_path.exists() else ""
    exports = ["COOK_MATERIAL_ORDER", "beginCook", "addMaterial", "cookGradeOf", "cookVerdictText",
               "cleanCook", "settleCook", "cookOf"]
    missing = [e for e in exports if not re.search(rf"export\s+(function|const)\s+{e}\b", cm)]
    check("01 原型 sim/cookManual.ts 存在且 8 个导出齐全", cm_path.exists() and not missing,
          f"{len(cm.splitlines())} 行；缺={missing}")

    # 02 原型零依赖
    cm_imports = [l for l in cm.splitlines() if re.match(r"^\s*import\b", l)]
    check("02 原型文件零 import（不拖任何产品模块）", not cm_imports, f"import 行数={len(cm_imports)}")

    # 03 产品路径零引用（src 下除自身外无任何引用）
    refs = hits([p for p in all_src if p != cm_path],
                r"\b(cookManual|settleCook|beginCook|addMaterial|cleanCook|cookGradeOf|cookOf)\b")
    check("03 game/src 产品路径对原型零引用", not refs, f"命中={len(refs)}" + (f" 首条={refs[0]}" if refs else ""))
    # 03b 全 game（含 tools）只有 mb104-cook.test.ts 引用
    game_all = [p for p in GAME.rglob("*.ts") if "node_modules" not in p.parts and "dist" not in p.parts]
    cm_refs_all = sorted({rel(p) for p in game_all if p == cm_path or "cookManual" in read(p)})
    check("03b 全 game 只有 sim/cookManual.ts 自己 + tools/mb104-cook.test.ts 提到 cookManual",
          cm_refs_all == ["game/src/sim/cookManual.ts", "game/tools/mb104-cook.test.ts"], str(cm_refs_all))

    # 04 GameState 没有 cook 字段
    st = read(SRC / "sim" / "state.ts")
    cook_field = re.findall(r"\bcook\s*\??\s*:", st)
    cook_stats = re.findall(r"\bcookStats\b", st)
    check("04 sim/state.ts 的 GameState 无 cook / cookStats 字段（🚫无落账面）", not cook_field and not cook_stats,
          f"cook?: 命中={len(cook_field)} cookStats={len(cook_stats)}")

    # 05 Phase 只有四态，没有 cooking/下料阶段
    m = re.search(r'export type Phase\s*=\s*([^;]+);', st)
    phase_line = m.group(0).strip() if m else ""
    phase_vals = re.findall(r'"([^"]+)"', phase_line)
    ln = st[: m.start()].count("\n") + 1 if m else 0
    check("05 sim/state.ts:Phase 只有 setup/prep/open/closing 四态，无灶台/下料阶段",
          phase_vals == ["setup", "prep", "open", "closing"], f"L{ln}: {phase_line}")

    # 06 hud.ts 不引用原型、不调三拍、不引用 beat 模块
    hud = read(SRC / "ui" / "hud.ts")
    hud_rx = re.compile(r"\b(cookManual|settleCook|beginCook|addMaterial|settleBeat|beatOf|beatRunStep|beatRunStart)\b|sim/beat|panels/beat")
    hud_hits = [f"hud.ts:{i}: {l.strip()[:100]}" for i, l in enumerate(hud.splitlines(), 1) if hud_rx.search(l)]
    check("06 ui/hud.ts 不引用 cookManual/四料写口，也不调三拍（beat）", not hud_hits,
          f"命中={len(hud_hits)}" + (f" 首条={hud_hits[0]}" if hud_hits else ""))

    # 07 data-cook-step 点击只 showToast
    idx = hud.find("el.cookSteps.forEach((node) => {")
    block = ""
    if idx >= 0:
        seg = hud[idx:]
        end = seg.find("});")
        block = seg[: end + 3]
    click_ln = hud[:idx].count("\n") + 1 if idx >= 0 else 0
    block_ok = ("showToast(note, \"info\")" in block
                and not re.search(r"settle|state\b|Object\.assign|localStorage|\bactions\b", block))
    check("07 hud.ts:data-cook-step 点击只 showToast（不写 state/settle/存档）", block_ok,
          f"L{click_ln}-{click_ln + 5} 块内仅 toast")

    # 08 hud 四步亮灭只读：HEAD 直读 serveCooldown/serveInterval；同批 P1432·S2 第二刀（未提交）改经 classicWorkbench 只读 VM 的 stoveVm
    wb = read(SRC / "ui" / "classicWorkbench.ts")
    has_direct = ("const cool = s.flow.serveCooldown;" in hud
                  and "s.flow.serveInterval ?? SERVE_MINUTES * serveMultiplier(s)" in hud)
    has_vm = ("stoveVm" in hud and "classicWorkbench" in hud
              and "num(flow.serveCooldown, 0)" in wb and "stoveVm.steps" in hud)
    hud_writes_cool = re.findall(r"serveCooldown\s*(?:\+|-|\*|/)?=(?!=)", hud)
    mode = "HEAD直读serveCooldown" if has_direct else ("经classicWorkbench只读VM(stoveVm)" if has_vm else "未知")
    check("08 hud.ts 四步工序只读（亮灭派生自 serveCooldown 的进度，直读或经只读 VM），且 hud 不写 serveCooldown",
          (has_direct or has_vm) and not hud_writes_cool,
          f"方式={mode}; hud 内赋值={len(hud_writes_cool)}")

    # 09 ui/** 整体不写 serveCooldown
    ui_files = [p for p in prod if p.is_relative_to(SRC / "ui")]
    ui_writes = hits(ui_files, r"serveCooldown\s*(?:\+|-|\*|/)?=(?!=)")
    check("09 game/src/ui/** 不写 flow.serveCooldown（只读）", not ui_writes, f"命中={len(ui_writes)}")

    # 10 玩家手操唯一写口是 settleBeat（main.ts:581），ui/panels/beat.ts 只产出读数
    calls = hits(prod, r"settleBeat\s*\(")
    call_files = sorted({h.split(":")[0] for h in calls})
    main_ts = read(SRC / "main.ts")
    has_assign = "Object.assign(state, settleBeat(state, run));" in main_ts
    check("10 目前唯一玩家手操落账是 settleBeat：调用方仅 main.ts（就地合并）与替身 standin.probe.ts",
          has_assign and call_files == ["game/src/main.ts", "game/src/sim/beat.ts", "game/src/sim/standin.probe.ts"],
          f"调用文件={call_files}")

    # 11 beat 是三拍不是四料
    beat_src = read(SRC / "sim" / "beat.ts") + read(SRC / "data" / "beat.ts")
    beat_terms = all(t in beat_src for t in ("blanch", "stir", "boil"))
    beat_materials = [t for t in ("soup.sourbamboo", "soup.douchi", "soup.garlic", "soup.chili", "四料") if t in beat_src]
    check("11 sim/beat.ts + data/beat.ts 是三拍（blanch/stir/boil），不含四料/四味主料 id",
          beat_terms and not beat_materials, f"三拍词齐={beat_terms}; 四料命中={beat_materials}")

    # 12 四味主料 id 只出现在成本/数据表与原型
    mat_rx = r"soup\.(sourbamboo|douchi|garlic|chili)"
    mat_files = sorted({rel(p) for p in prod if re.search(mat_rx, read(p))})
    allowed = {"game/src/sim/cookManual.ts", "game/src/data/ingredients.ts", "game/src/data/ramen-calc.ts"}
    check("12 四味主料 id 在产品代码里只在 data/ingredients.ts（主料表）、data/ramen-calc.ts（成本表）与原型里",
          set(mat_files) <= allowed and "game/src/sim/cookManual.ts" in mat_files,
          f"文件={mat_files}")

    # 13 顺序与数据表一致
    order = re.findall(r'"(soup\.[a-z]+)"', cm[cm.find("COOK_MATERIAL_ORDER"): cm.find("COOK_MATERIAL_ORDER") + 320])
    ing = read(SRC / "data" / "ingredients.ts")
    ing_block = ing[ing.find("SOUP_MATERIALS"): ing.find("SOUP_MATERIALS") + 900]
    ing_ids = re.findall(r'id:\s*"(soup\.[a-z]+)"', ing_block)
    ing_four = [x for x in ing_ids if x in ("soup.sourbamboo", "soup.douchi", "soup.garlic", "soup.chili")]
    soup = read(SRC / "data" / "soupbase.ts")
    soup_line = next((l.strip() for l in soup.splitlines() if "热油先下酸笋" in l), "")
    check("13 原型四料顺序 = data/ingredients.ts 主料表内四味顺序 = data/soupbase.ts 原句（酸笋→豆豉→蒜米→辣椒酱）",
          order == ing_four == ["soup.sourbamboo", "soup.douchi", "soup.garlic", "soup.chili"] and "热油先下酸笋、豆豉、蒜末与辣椒" in soup_line,
          f"order={order} 主料表内四味={ing_four} soupbase={soup_line[:44]}")

    # 14 classicWorkbench 灶台 VM 也只读（wb 已在 08 读入）
    wb_bad = re.findall(r"\b(settleCook|beginCook|addMaterial|cookManual|cleanCook)\b", wb)
    wb_writes = re.findall(r"serveCooldown\s*(?:\+|-|\*|/)?=(?!=)", wb)
    wb_ok = ("num(flow.serveCooldown, 0)" in wb) and ("只是视觉壳" in wb or "不接游戏逻辑" in wb)
    check("14 ui/classicWorkbench.ts 灶前步骤只是只读 VM（读 serveCooldown，不写、不调四料原型）",
          wb_ok and not wb_bad and not wb_writes, f"读点存在={'num(flow.serveCooldown, 0)' in wb}; 写/调={len(wb_bad) + len(wb_writes)}")

    # 15 save.ts 没有 cook 清洗
    sv = read(SRC / "sim" / "save.ts")
    check("15 sim/save.ts 只清 beat/beatStats，没有 cleanCook / parsed.cook",
          "cleanBeat" in sv and "cleanCook" not in sv and "parsed.cook" not in sv,
          f"cleanBeat={'cleanBeat' in sv} cleanCook={'cleanCook' in sv}")

    # 16 V6 研究卡自述仅视觉
    card = read(ROOT / "docs" / "设计" / "统一视觉-2026-12-27" / "06-广西像素风-V6-研究卡.md")
    card_ok = ("所有按钮只是视觉，不接游戏逻辑" in card
               and all(k in card for k in ("捞粉", "加汤", "起锅"))
               and ("不改游戏代码" in card or "不是已完成批次" in card))
    cl = next((i for i, l in enumerate(card.splitlines(), 1) if "所有按钮只是视觉" in l), 0)
    check("16 V6 研究卡（06）明写「所有按钮只是视觉，不接游戏逻辑」，且自述不改游戏代码/不是已完成批次",
          card_ok, f"L{cl}")

    # 17 gap-map §6
    gap = read(ROOT / "runs" / "W0-mb103" / "gap-map.md")
    gap_ok = ("## 6. P1431" in gap) and ("玩法逻辑不存在" in gap or "不造假按钮" in gap)
    gl = gap[: gap.find("## 6. P1431")].count("\n") + 1 if "## 6. P1431" in gap else 0
    check("17 runs/W0-mb103/gap-map.md §6 结论：无既有入口、不造假按钮", gap_ok, f"§6 起于 L{gl}")

    # 18 ACCEPTANCE 记 P1431 仍开
    acc = read(ROOT / "docs" / "ACCEPTANCE.md")
    acc_hits = [l.strip() for l in acc.splitlines() if "P1431" in l and ("仍开" in l or "未接" in l or "无玩法入口" in l or "无真实日循环入口" in l)]
    check("18 docs/ACCEPTANCE.md 仍记 P1431 未接/仍开", bool(acc_hits), f"命中={len(acc_hits)} 行")

    # 19 账本仍记 P1431 仍开
    ledger = read(ROOT / ".junshi" / "ledger.md")
    tail = "\n".join(ledger.splitlines()[-40:])
    check("19 .junshi/ledger.md 末 40 行仍记 P1431 仍开/无玩法入口", ("P1431" in tail) and ("仍开" in tail or "无玩法入口" in tail))

    # 20 原型单测 6 例在
    tpath = GAME / "tools" / "mb104-cook.test.ts"
    tt = read(tpath) if tpath.exists() else ""
    cases = len(re.findall(r"^\s*(?:it|test)\(", tt, flags=re.M))
    check("20 原型单测 game/tools/mb104-cook.test.ts 存在且 6 例", tpath.exists() and cases == 6, f"用例数={cases}")

    passed = sum(1 for _, ok in RESULTS if ok)
    out("")
    out(f"SUMMARY PASS {passed}/{len(RESULTS)}" + (" ALL_GREEN" if passed == len(RESULTS) else " HAS_FAIL"))
    out("定性：以上只证明现状（四料原型无产品入口、无假按钮、P1431 仍开），不改变 P1431 状态。")

    LOG.write_text("\n".join(LINES) + "\n", encoding="utf-8")
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
