import { describe, expect, it } from "vitest";
import { MARKET_BY_ID, MARKETS } from "../data/market";
import { calendarMonthOf } from "../data/months";
import { isMarketInSeason, marketInSeasonAt, marketOnDayAt } from "./market";

/**
 * 行情在第二三年还会不会来（批 EA′，解 P627）。
 *
 * 改之前：`sim/market.ts` 拿 `state.month`（0–35 的绝对月）直接喂给
 * `isMarketInSeason(def, month)`（比的是 1–12）。第一年靠巧合还能中几条，
 * 从绝对月 12 起整张表都对不上 —— 一月的池子直接空掉，之后只剩含「12」的寒潮。
 *
 * 和批 CA′ 在 `sim/events.ts` 修的是同一个错（P621）。两次都栽在
 * 「数据写的是自然月、状态存的是绝对月」这条缝上，所以这次把换算收成
 * `marketInSeasonAt` / `marketOnDayAt` 两个带 `At` 后缀的函数，
 * 由 `tools/gate/ea_probe.py` 盯着 `sim/market.ts` 里不许再出现裸调用。
 */

const seasonal = MARKETS.filter((m) => m.months && m.months.length > 0);

describe("行情的月份口径（批 EA′，解 P627）", () => {
  it("清明的窗口是四月：绝对月 3 与第二年的 15 都算四月", () => {
    const qm = MARKET_BY_ID.get("qingming");
    expect(qm).toBeDefined();
    expect(qm!.months).toEqual([4]);
    expect(marketInSeasonAt(qm!, 3)).toBe(true); // 第一年四月
    expect(marketInSeasonAt(qm!, 15)).toBe(true); // 第二年四月
    expect(marketInSeasonAt(qm!, 27)).toBe(true); // 第三年四月
    expect(marketInSeasonAt(qm!, 2)).toBe(false); // 三月
    expect(marketInSeasonAt(qm!, 4)).toBe(false); // 五月
  });

  it("跨年的寒潮（12、1、2 月）在绝对月 0 与 11 两边都算", () => {
    const cs = MARKET_BY_ID.get("coldSnap")!;
    expect(cs.months).toEqual([12, 1, 2]);
    for (const abs of [0, 1, 11, 12, 13, 23, 24, 25, 35]) {
      expect({ abs, at: marketInSeasonAt(cs, abs) }).toEqual({ abs, at: true });
    }
    for (const abs of [2, 5, 8, 14, 26]) {
      expect({ abs, at: marketInSeasonAt(cs, abs) }).toEqual({ abs, at: false });
    }
  });

  it("全年行情（发薪日）三年里每个月都在", () => {
    const pay = MARKET_BY_ID.get("payday")!;
    expect(pay.months).toBeUndefined();
    for (let abs = 0; abs < 36; abs++) expect(marketInSeasonAt(pay, abs)).toBe(true);
  });

  it("At 版本就是「先换算再查表」，与自然月版本逐月一致", () => {
    for (const m of MARKETS) {
      for (let abs = 0; abs < 36; abs++) {
        expect({ id: m.id, abs, at: marketInSeasonAt(m, abs) }).toEqual({
          id: m.id,
          abs,
          at: isMarketInSeason(m, calendarMonthOf(abs)),
        });
      }
    }
  });

  it("同一个月跨年答案一致（这条就是 P627 的正面陈述）", () => {
    for (const m of seasonal) {
      for (let abs = 0; abs < 12; abs++) {
        const first = marketInSeasonAt(m, abs);
        expect({ id: m.id, abs, y2: marketInSeasonAt(m, abs + 12) }).toEqual({ id: m.id, abs, y2: first });
        expect({ id: m.id, abs, y3: marketInSeasonAt(m, abs + 24) }).toEqual({ id: m.id, abs, y3: first });
      }
    }
  });

  it("三年 × 每个月都有行情可抽（池子不许空）", () => {
    const empties: number[] = [];
    for (let abs = 0; abs < 36; abs++) {
      const pool = MARKETS.filter((m) => marketInSeasonAt(m, abs));
      if (pool.length === 0) empties.push(abs);
    }
    expect(empties).toEqual([]);
  });

  it("日子窗口也走绝对月：清明只在四月的 1–8 号", () => {
    const qm = MARKET_BY_ID.get("qingming")!;
    expect(marketOnDayAt(qm, 3, 5)).toBe(true);
    expect(marketOnDayAt(qm, 3, 20)).toBe(false);
    expect(marketOnDayAt(qm, 15, 5)).toBe(true); // 第二年四月 5 号，仍然算窗口里
    expect(marketOnDayAt(qm, 15, 20)).toBe(false);
    expect(marketOnDayAt(qm, 2, 5)).toBe(false); // 三月 5 号不是清明
  });

  it("不写 dayWindow 的行情整月都可能", () => {
    const pay = MARKET_BY_ID.get("payday")!;
    expect(pay.dayWindow).toEqual([9, 11]);
    for (const day of [9, 10, 11]) expect(marketOnDayAt(pay, 17, day)).toBe(true);
    for (const day of [1, 8, 12, 28]) expect(marketOnDayAt(pay, 17, day)).toBe(false);
    const rush = MARKET_BY_ID.get("marketRush")!;
    expect(rush.dayWindow).toBeUndefined();
    for (const day of [1, 15, 30]) expect(marketOnDayAt(rush, 17, day)).toBe(true);
  });
});
