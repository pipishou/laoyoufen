import { describe, expect, it } from "vitest";
import { createInitialState } from "./state";
import { expansionPayback, nextExpansion } from "./expansion";
import { capacityGain } from "./bottleneck";

/**
 * P2 试玩（2026-12-14）：店铺页的扩建行缺「多卖几碗 / 几天回本」，
 * 这里钉住出口的口径 —— 碗数必须与 `capacityGain().seat()` 同源，
 * 而且不能在「抬了也卖不动」时说一个假回本数。
 */
describe("扩建的回本数（P2-03 的出口）", () => {
  it("默认局面：第一档扩建给得出碗数与回本句", () => {
    const s = createInitialState("payback-test", 7);
    const def = nextExpansion(s);
    expect(def).not.toBeNull();
    const r = expansionPayback(s, def!);
    // 与闸门链同源：不许另算一套
    expect(r.bowls).toBe(capacityGain(s).seat(def!.seats));
    expect(r.cost).toBe(def!.costYuan);
    expect(typeof r.words).toBe("string");
    expect(r.words.length).toBeGreaterThan(0);
  });

  it("抬了也卖不动时不许给回本天数（来客天花板压死的情形）", () => {
    const s = createInitialState("payback-test", 7);
    const def = nextExpansion(s)!;
    // 不靠改状态模拟「天花板压死」，直接把座位增量取 0：`seat(0)` 的闸门增益必然是 0，
    // 于是走的就是来客天花板顶死的同一条分支（`capacityGain().seat()` 增量口径）。
    const dead = expansionPayback(s, { ...def, seats: 0 });
    expect(dead.bowls).toBe(0);
    expect(dead.words).toBe("抬了也卖不动（卡的不在店里）");
    expect(dead.words).not.toMatch(/天回本/);
  });
});
