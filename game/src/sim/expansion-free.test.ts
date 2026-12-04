import { describe, expect, it } from "vitest";
import { EXPANSIONS } from "../data/expansion";
import { createInitialState } from "./state";
import { gradeFreeExpansions, nextExpansion, nextGradeFreeExpansion } from "./expansion";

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
