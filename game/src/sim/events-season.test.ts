import { describe, expect, it } from "vitest";
import { EVENTS, EVENTS_BY_ID } from "../data/events";
import { calendarMonthOf } from "../data/months";
import { eventEligible } from "./events";
import { createInitialState } from "./state";

/**
 * 赛季事件在第二三年还会不会来（批 CA′，解 P618 的真身）。
 *
 * 改之前：`sim/events.ts` 拿 `def.season`（0–11）跟 `state.month`（0–35 的绝对月）比，
 * 于是带月份窗口的事件**只在第一年来**。事件池空过一期不报错、不弹窗、不进日志，
 * 所以这条 bug 在四种子和长跑门里都看不出来 —— 只有把「二月的事」放到第 14 个月去问，
 * 才问得出来。
 */

const DAY = 400;

function fresh() {
  const s = createInitialState("season-probe", 1);
  s.month = 0;
  return s;
}

describe("月份窗口（批 CA′）", () => {
  it("同一个事件在第二三年同样的月份仍然进池", () => {
    const def = EVENTS_BY_ID.get("san_yue_san");
    expect(def).toBeDefined();
    expect(def!.months).toEqual([3, 4]);
    for (const month of [2, 14, 26]) {
      const s = fresh();
      s.month = month;
      expect(eventEligible(s, def!, DAY)).toBe(true);
    }
  });

  it("不在窗口里的月份照样不进池（不是「一律放行」）", () => {
    const def = EVENTS_BY_ID.get("san_yue_san")!;
    for (const month of [0, 12, 24]) {
      const s = fresh();
      s.month = month; // 自然月分别是 1 月、1 月、1 月
      expect(calendarMonthOf(month)).toBe(1);
      expect(eventEligible(s, def, DAY)).toBe(false);
    }
  });

  it("跨年窗口 cane_season（11、12、1 月）三年都在", () => {
    const def = EVENTS_BY_ID.get("cane_season")!;
    expect(def.months).toEqual([11, 12, 1]);
    for (const month of [10, 11, 22, 23, 34, 35]) {
      const s = fresh();
      s.month = month;
      expect(eventEligible(s, def, DAY)).toBe(true);
    }
    for (const month of [4, 16, 28]) {
      const s = fresh();
      s.month = month;
      expect(eventEligible(s, def, DAY)).toBe(false);
    }
  });

  it("每条带窗口的事件，在三年里的同一个自然月表现一致", () => {
    const withMonths = EVENTS.filter((e) => e.months && e.months.length > 0 && !e.require);
    expect(withMonths.length).toBeGreaterThanOrEqual(8);
    for (const def of withMonths) {
      const month1 = def.months![0];
      const base = month1 - 1; // 绝对月 0 起
      const answers = [base, base + 12, base + 24].map((month) => {
        const s = fresh();
        s.month = month;
        return eventEligible(s, def, DAY);
      });
      expect({ id: def.id, answers }).toEqual({ id: def.id, answers: [true, true, true] });
    }
  });
});
