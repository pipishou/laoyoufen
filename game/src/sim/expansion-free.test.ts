import { describe, expect, it } from "vitest";
import { EXPANSIONS } from "../data/expansion";
import { createInitialState } from "./state";
import { expansionCostTo, gradeFreeExpansions, nextBuyableExpansion, nextExpansion, nextGradeFreeExpansion } from "./expansion";

/**
 * 「不用段位、只要钱」的那两档（批 NA′，解 P722）。
 *
 * 这一组钉的是批 P648 决策地图量出来的那条事实：**第二条产能通道是「买」，不是「等」**。
 * `hall`（¥12,000 / +2 座）与 `kitchen`（¥35,000 / +2 座 +1 灶）`minGrade` 都是 0，
 * 开局现金 ¥30,000 就够第一档（开罗取证 `storeequip.txt`：柜台位 6-Spot ¥700，只看钱）。
 *
 * 判据两条：
 * 1. 出口只认 `minGrade === 0` —— 后巷（第 3 段）与二楼（第 6 段）**不许**混进来，
 *    否则打烊单会在段位不够时点名一个买不了的东西；
 * 2. 买完两档之后返回 null —— 打烊单这时该闭嘴，而不是继续念「不用段位」。
 */
describe("gradeFreeExpansions：免段位的档只认 minGrade === 0", () => {
  it("只有 hall 与 kitchen 两档", () => {
    const ids = gradeFreeExpansions().map((d) => d.id);
    expect(ids).toEqual(["hall", "kitchen"]);
  });

  it("与数据表对得上：表里 minGrade === 0 的正好这两档", () => {
    const fromTable = EXPANSIONS.filter((d) => d.minGrade === 0).map((d) => d.id);
    expect(gradeFreeExpansions().map((d) => d.id)).toEqual(fromTable);
  });

  it("后巷与二楼确实要段位（不是出口漏了，是它们本来就有门槛）", () => {
    const gated = EXPANSIONS.filter((d) => d.minGrade > 0).map((d) => `${d.id}:${d.minGrade}`);
    expect(gated).toEqual(["backyard:3", "upstairs:6"]);
  });
});

describe("nextGradeFreeExpansion：跟着买到的第几档走", () => {
  function stateAt(expansion: number) {
    const s = createInitialState("na-free-test", 1);
    s.venue.expansion = expansion;
    return s;
  }

  it("新店：下一档是打通隔墙（¥12,000 / +2 座 / 不占灶位）", () => {
    const def = nextGradeFreeExpansion(stateAt(0));
    expect(def?.id).toBe("hall");
    expect(def?.costYuan).toBe(12_000);
    expect(def?.seats).toBe(2);
    expect(def?.stoves).toBe(0);
  });

  it("买过一次：下一档是后厨扩容（+2 座 +1 灶）", () => {
    const def = nextGradeFreeExpansion(stateAt(1));
    expect(def?.id).toBe("kitchen");
    expect(def?.stoves).toBe(1);
  });

  it("两档买完：null（后巷要第 3 段，不该在打烊单里点名）", () => {
    expect(nextGradeFreeExpansion(stateAt(2))).toBeNull();
    expect(nextExpansion(stateAt(2))?.id).toBe("backyard");
  });

  it("已到顶：null（不是崩，也不是回到第一档）", () => {
    expect(nextGradeFreeExpansion(stateAt(4))).toBeNull();
    expect(nextExpansion(stateAt(4))).toBeNull();
  });
});

/**
 * 批 OA′（解 P723）：段位够了就要点名 —— 门槛是可以查的，不是不能说的。
 *
 * 批 NA′ 的 `nextGradeFreeExpansion()` 只在 `minGrade === 0` 时给东西，
 * 于是玩家买完前两档之后打烊单就沉默了；可那时后巷（第 3 段）往往已经解锁，
 * 「不再提」在这个语境里等于「扩建到此为止」。
 */
describe("nextBuyableExpansion：段位够了就点名（批 OA′，解 P723）", () => {
  function stateAt(expansion: number, grade: number) {
    const s = createInitialState("oa-buyable-test", 1);
    s.venue.expansion = expansion;
    s.gradeLevel = grade;
    return s;
  }

  it("第 0 档、几段都一样：下一档是 hall（免段位）", () => {
    expect(nextBuyableExpansion(stateAt(0, 0))?.id).toBe("hall");
    expect(nextBuyableExpansion(stateAt(0, 8))?.id).toBe("hall");
  });

  it("两档买完、段位 0–2：后巷还没解锁 ⇒ 闭嘴（不说当下做不到的话）", () => {
    expect(nextExpansion(stateAt(2, 0))?.id).toBe("backyard");
    expect(nextBuyableExpansion(stateAt(2, 0))).toBeNull();
    expect(nextBuyableExpansion(stateAt(2, 2))).toBeNull();
  });

  it("两档买完、段位到 3：点名后巷", () => {
    expect(nextBuyableExpansion(stateAt(2, 3))?.id).toBe("backyard");
    expect(nextBuyableExpansion(stateAt(3, 6))?.id).toBe("upstairs");
  });

  it("二楼要第 6 段：第 5 段仍闭嘴，第 6 段才点名", () => {
    expect(nextBuyableExpansion(stateAt(3, 5))).toBeNull();
    expect(nextBuyableExpansion(stateAt(3, 6))?.id).toBe("upstairs");
  });

  it("已到顶：null", () => {
    expect(nextBuyableExpansion(stateAt(4, 11))).toBeNull();
  });
});

/**
 * 批 OA′（解 P726）：阶梯页第 3、4 步要回答「还得攒多久」。
 *
 * 单档价钱答不了这个问题：站在第 1 档时想买第 4 档，要攒的是
 * 后厨 ¥35,000 + 后巷 ¥60,000 + 二楼 ¥110,000 = ¥205,000，不是 ¥110,000。
 */
describe("expansionCostTo：累计到第 N 档（批 OA′，解 P726）", () => {
  function stateAt(expansion: number) {
    const s = createInitialState("oa-cost-test", 1);
    s.venue.expansion = expansion;
    return s;
  }

  it("站在第 0 档：到第 0/1/2/3 档分别是 12,000 / 47,000 / 107,000 / 217,000", () => {
    expect(expansionCostTo(stateAt(0), 0)).toBe(12_000);
    expect(expansionCostTo(stateAt(0), 1)).toBe(47_000);
    expect(expansionCostTo(stateAt(0), 2)).toBe(107_000);
    expect(expansionCostTo(stateAt(0), 3)).toBe(217_000);
  });

  it("站在第 2 档：到第 2 档就是后巷自己的价钱", () => {
    expect(expansionCostTo(stateAt(2), 2)).toBe(60_000);
    expect(expansionCostTo(stateAt(2), 3)).toBe(170_000);
  });

  it("已到顶 / 越界：0（不崩、也不把旧账算回来）", () => {
    expect(expansionCostTo(stateAt(4), 3)).toBe(0);
    expect(expansionCostTo(stateAt(0), 9)).toBe(217_000);
  });
});
