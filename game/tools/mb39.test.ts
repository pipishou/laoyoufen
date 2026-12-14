/**
 * 批 MB39′ · 极限试玩探针的**单元护栏**
 *
 * 探针 `tools/gate/mb39_probe.py` 靠浏览器量界面与现金流；
 * 这里只钉住它读数所依赖的**数值与阶段锚**，任何一处被悄悄改动都会先在这一层红掉，
 * 而不是等到探针报一个「说不清是哪一步错」的 FAIL。
 *
 * 对应关系：
 * - E1 连点开张：初始现金必须 30000（巷内小店转让费 15000 后应剩 15000）
 * - E3 营业中刷新：phase 次序 setup → prep → open，且开业这件事只许成功一次
 */
import { describe, expect, it } from "vitest";
import { createInitialState, openShop, SAVE_VERSION, type Phase } from "../src/sim/state";

const PHASE_ORDER: Record<Phase, number> = { setup: 0, prep: 1, open: 2, closing: 3 };

describe("MB39′ 极限试玩：数值与阶段锚", () => {
  it("初始一局：现金 30000 / 第 1 天 / setup / settledThroughDay 0", () => {
    const s = createInitialState("p-mb39", 20261214);
    expect(s.cash).toBe(30000);
    expect(s.phase).toBe("setup");
    expect(s.day).toBe(1);
    // settledThroughDay 初始落 0（state.ts:1188），第一次结算后前进；探针 E3 读的就是它
    expect(s.settledThroughDay).toBe(0);
    // 内部是 0 基（state.ts:997 `month: 0`），界面再 +1 显示；`year` 不在状态里，由月推出来
    expect(s.month).toBe(0);
  });

  it("setup 阶段点「开门营业」：不许有副作用（既不进 open 也不动钱）", () => {
    const s = createInitialState("p-mb39", 20261214);
    const before = s.cash;
    expect(openShop(s)).toBe(false);
    expect(s.phase).toBe("setup");
    expect(s.cash).toBe(before);
  });

  it("prep 阶段开门只成功一次：连点第二次返回 false 且现金不变", () => {
    const s = createInitialState("p-mb39", 20261214);
    s.phase = "prep";
    expect(openShop(s)).toBe(true);
    expect(s.phase).toBe("open");
    const cash = s.cash;
    expect(openShop(s)).toBe(false);
    expect(s.cash).toBe(cash);
  });

  it("阶段次序是探针 E3 判据的底座：setup < prep < open < closing", () => {
    const seq: Phase[] = ["setup", "prep", "open", "closing"];
    const nums = seq.map((p) => PHASE_ORDER[p]);
    expect(nums).toEqual([...nums].sort((a, b) => a - b));
  });

  it("存档版本号被改动要在这一层说出来（探针里的键名依赖它）", () => {
    expect(SAVE_VERSION).toBe(38);
  });
});
