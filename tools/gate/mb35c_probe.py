# -*- coding: utf-8 -*-
"""
批 MB35c 探针 —— 三态计数（P1068）+ `beatOf` 跨天 gating（P1077）+ 替身决策口（P1063 的机制面）。

用法（在仓库根 `老友粉店` 下）：
    python -X utf8 tools/gate/mb35c_probe.py
    python -X utf8 tools/gate/mb35c_probe.py --json

它不连浏览器：本批 §二 明确「不动界面」，所以这支探针只量 sim/data 层。
量真界面的那半边仍在 `tools/gate/mb35_probe.py`（那是 MB35′/MB35b 的地盘）。

每一项都打 `OK/FAIL + 读数`，最后一行 `MB35C_PROBE <n>/<m> pass`；有 FAIL 就 exit 1。
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GAME = ROOT / "game"
FACTS_TS = GAME / ".tmp_mb35c_facts.ts"
BAD_TS = GAME / ".tmp_mb35c_bad.ts"

FACTS_JS = r"""
import { BEAT_VERDICTS, beatDeltas, beatVerdict, beatWorthDoing, emptyBeatStats } from "./src/data/beat";
import { beatOf, judgeBeat, standinBeatPlan } from "./src/sim/beat";
import { stageMinutes } from "./src/sim/equipment";
import { createInitialState } from "./src/sim/state";
import { openForBusiness } from "./src/sim/setup";

const fresh = () => {
  const s = createInitialState("p-mb35c", 20261214);
  openForBusiness(s, "alley", "探针老友粉");
  return s;
};

// A：30 天四种手的三态分布（与探针循环同一口径）
const stats = emptyBeatStats();
const hands = [];
for (let d = 1; d <= 30; d++) {
  const beat = judgeBeat(standinBeatPlan(d), d);
  const v = beatVerdict(beat);
  stats[v] += 1;
  hands.push({ day: d, k: d % 4, verdict: v, gift: beatDeltas(beat) });
}

// B：三态名字与语义（好=全 2 / 及格=无 0 / 失败=有 0）
const semantics = [];
for (let d = 1; d <= 30; d++) {
  const b = judgeBeat(standinBeatPlan(d), d);
  const g = [b.blanch, b.stir, b.boil];
  semantics.push({
    day: d,
    verdict: beatVerdict(b),
    allGood: g.every((x) => x === 2),
    hasZero: g.some((x) => x === 0),
  });
}

// D：替身决策口的翻转（机制面：灶不紧 vs 灶紧 × 净和正/负）
const flip = [];
for (let k = 0; k < 4; k++) {
  const day = 4 + k;
  const gift = beatDeltas(judgeBeat(standinBeatPlan(day), day));
  flip.push({
    k,
    net: gift.soup + gift.charm,
    looseDo: beatWorthDoing(false, gift),
    tightDo: beatWorthDoing(true, gift),
  });
}

// F：跨天 gating（昨天做过、今天没做）
const freshA = fresh();
const yDay = { ...freshA, day: 3 };
const y = (await import("./src/sim/beat")).settleBeat(yDay, standinBeatPlan(2));
const today = { ...y, day: 4 };
const mToday = stageMinutes(today);
const mYesterday = stageMinutes(y);
const gating = {
  beatAtDay: today.beat ? today.beat.atDay : null,
  beatOfToday: beatOf(today),
  beatTotal: mToday.total,
  beatSlot: mToday.beat,
  yesterdayTotal: mYesterday.total,
  yesterdaySlot: mYesterday.beat,
};

console.log(JSON.stringify({ stats, hands, semantics, flip, gating, verdicts: BEAT_VERDICTS }));
"""

BAD_JS = r"""
import type { BeatVerdict } from "./src/data/beat";
const bad: Record<BeatVerdict, number> = { good: 0, pass: 0 };
console.log(bad);
"""


def run(cmd, cwd=GAME, timeout=180):
    p = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout, shell=False)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def npx(*args, timeout=180):
    npx_cmd = "npx.cmd" if os.name == "nt" else "npx"
    return run([npx_cmd, *args], timeout=timeout)


def main() -> int:
    rows = []

    def check(name, ok, note):
        rows.append({"item": name, "ok": bool(ok), "note": note})

    try:
        FACTS_TS.write_text(FACTS_JS, encoding="utf-8")
        code, out = npx("tsx", FACTS_TS.name, timeout=240)
        if code != 0:
            print(out[-2000:])
            print("MB35C_PROBE 0/1 pass (tsx 跑不起来)")
            return 1
        facts = json.loads([ln for ln in out.splitlines() if ln.strip().startswith("{")][-1])

        # a：三数之和 == 30，且分别 7 / 8 / 15
        st = facts["stats"]
        total = st["good"] + st["pass"] + st["flunk"]
        check("a_three_sums_30", total == 30,
              f"good {st['good']} / pass {st['pass']} / flunk {st['flunk']} · 和 {total}（判据写死探针循环的 30）")
        check("a2_names_match_counts", (st["good"], st["pass"], st["flunk"]) == (7, 8, 15),
              f"7/8/15 逐个对：{st['good']}/{st['pass']}/{st['flunk']}（换了名字的同一组数）")

        # b：三态名字与语义一致
        bad_b = [x for x in facts["semantics"]
                 if (x["verdict"] == "good") != x["allGood"]
                 or (x["verdict"] == "flunk") != x["hasZero"]]
        check("b_names_match_semantics", not bad_b,
              f"30 锅逐锅核：good⇔全 2、flunk⇔有 0；不一致 {len(bad_b)} 锅")

        # b2：档位与边际收益的一致性（P1084 的反例检测）。
        #     正确的规格是「每一手 flunk 都必须 net < 0」——档位是给玩家的承诺。
        #     历史：批 MB35c 首跑时这里期望 [2]（k=2「煸欠」味 −3、面子 +5 = 净 +2，
        #     还净赚），那是**欠账清单**不是规格；批 MB35c2 把 `blanch.missLow.soup`
        #     从 −3 调到 −6 之后，「煸欠」净和 −1，欠账打空 ⇒ 现在期望 **[]**。
        #     这条从「带欠条的绿」变成真规格：**集合非空就红**（多出任何 k 都是
        #     又有一手 flunk 在净赚）。
        flunk_pos = sorted({x["k"] for x in facts["hands"]
                           if x["verdict"] == "flunk" and (x["gift"]["soup"] + x["gift"]["charm"]) > 0})
        check("b2_flunk_is_never_profitable", flunk_pos == [],
              f"flunk 且净和 > 0 的 k 集合 {flunk_pos}（规格：必须是 [] —— 任何一手「砸了」"
              f"都不许净赚；MB35c2 已把 k=2「煸欠」从 +2 打到 −1，P1084 结清）")

        # c：坏样本（少写一格）必须让 tsc 红
        BAD_TS.write_text(BAD_JS, encoding="utf-8")
        ccode, cout = npx("tsc", "--ignoreConfig", "--noEmit", "--strict", "--target", "es2020",
                          "--module", "esnext", "--moduleResolution", "bundler", BAD_TS.name, timeout=240)
        caught = ccode != 0 and "TS2741" in cout and "flunk" in cout
        check("c_tsc_catches_missing_branch", caught,
              f"坏样本 exit {ccode} · 命中 TS2741={('TS2741' in cout)}（少写 flunk 就红）")

        # d：替身决策口会翻转（机制面）
        #    坐标系（批 MB35c2 改表后更新）：负净和**有两手** —— k2「煸欠」−1（本批把它
        #    从 +2 打下来的）、k3 −18 —— 两手下锅都不划算，**灶不紧也跳**；
        #    零净和那手（k1 0）灶不紧做、灶紧跳 —— 翻转点只剩这里。
        #    ⚠ 这条期望**随表变**：改的是数据（P1084 权重），不是机制；翻转点仍是「零净和」。
        flip = facts["flip"]
        loose_n = [x["looseDo"] for x in flip]
        tight_n = [x["tightDo"] for x in flip]
        ok_d = loose_n == [True, True, False, False] and tight_n == [True, False, False, False]
        check("d_standin_varies", ok_d,
              "灶不紧 做/跳=" + str(loose_n) + " · 灶紧 做/跳=" + str(tight_n)
              + "（应为 [T,T,F,F] / [T,F,F,F]，翻转点 = 零净和那手 k1；负净和的 k2/k3 两种情况都跳）· "
              + " | ".join(f"k{x['k']} net{x['net']}" for x in flip))

        # e：跨天 gating（把 +58,355 的归因前提钉住：跳过的那天不能白扣灶位分钟）
        g = facts["gating"]
        slot_gap = round(g["yesterdayTotal"] - g["beatTotal"], 6)
        ok_e = (g["beatAtDay"] == 3 and g["beatOfToday"] is None and g["beatSlot"] == 0
                and abs(g["yesterdaySlot"] - 1.0) < 1e-9 and abs(slot_gap - 1.0) < 1e-9)
        check("e_gating_by_day", ok_e,
              f"昨天 atDay {g['beatAtDay']} · 今天 beatOf={'null' if g['beatOfToday'] is None else '非 null'}"
              f" · 今天三拍格 {g['beatSlot']} · 昨天 {g['yesterdaySlot']} · total 差 {slot_gap}")
    finally:
        for p in (FACTS_TS, BAD_TS):
            try:
                p.unlink()
            except FileNotFoundError:
                pass

    passed = sum(1 for r in rows if r["ok"])
    if "--json" in sys.argv:
        print(json.dumps({"rows": rows, "pass": passed, "total": len(rows)}, ensure_ascii=False, indent=2))
    else:
        for r in rows:
            print(f"{'OK  ' if r['ok'] else 'FAIL'} {r['item']} —— {r['note']}")
    print(f"\nMB35C_PROBE {passed}/{len(rows)} pass")
    return 0 if passed == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
