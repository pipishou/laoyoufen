import { describe, expect, it } from "vitest";
import { ALL_MONTHS, calendarMonthOf, inMonthSet, monthSetWords } from "./months";

/**
 * 全仓唯一月份口径的自测（批 CA′，解 P618）。
 * 这一层存在的意义：把「0 起 / 0–35 绝对月 / 1–12 自然月」三套说法钉死成一套。
 */
describe("月份口径（data/months.ts）", () => {
  it("calendarMonthOf 把绝对月换成自然月，且跨年取模", () => {
    expect(calendarMonthOf(0)).toBe(1);
    expect(calendarMonthOf(11)).toBe(12);
    expect(calendarMonthOf(12)).toBe(1);
    expect(calendarMonthOf(14)).toBe(3);
    expect(calendarMonthOf(23)).toBe(12);
    expect(calendarMonthOf(35)).toBe(12);
  });

  it("负数和离谱输入也落在 1–12（不让 NaN 溜进窗口判断）", () => {
    expect(calendarMonthOf(-1)).toBe(12);
    expect(calendarMonthOf(-12)).toBe(1);
    expect(calendarMonthOf(1e6)).toBeGreaterThanOrEqual(1);
    expect(calendarMonthOf(1e6)).toBeLessThanOrEqual(12);
  });

  it("inMonthSet：不写 = 全年，写了就只认那几个月", () => {
    expect(inMonthSet(undefined, 1)).toBe(true);
    expect(inMonthSet(undefined, 12)).toBe(true);
    expect(inMonthSet([], 7)).toBe(true);
    expect(inMonthSet([3, 9], 3)).toBe(true);
    expect(inMonthSet([3, 9], 9)).toBe(true);
    expect(inMonthSet([3, 9], 4)).toBe(false);
    expect(inMonthSet(ALL_MONTHS, 12)).toBe(true);
  });

  it("monthSetWords 给日志读得懂的一句话", () => {
    expect(monthSetWords(undefined)).toBe("全年");
    expect(monthSetWords([9, 3])).toBe("3、9 月");
    expect(monthSetWords(ALL_MONTHS)).toBe("1、2、3、4、5、6、7、8、9、10、11、12 月");
  });

  it("ALL_MONTHS 就是 1–12，不含 0", () => {
    expect(ALL_MONTHS).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]);
    expect(ALL_MONTHS).not.toContain(0);
  });
});
