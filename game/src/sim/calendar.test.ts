import { describe, expect, it } from "vitest";
import { DAYS_PER_MONTH, MONTHS_PER_YEAR, dayIndex, dayParts } from "./calendar";

/**
 * 批 MB25′（解 P973）：`sim/calendar.ts` 原来只有正算 `dayIndex()`，没有反算 ——
 * 打烊单与账本上的「第 N 天」读不出月份。
 *
 * 这一页钉三件事：
 *   ① `dayIndex` 一个字节都没动（仍是 month * 30 + (day - 1)）；
 *   ② `dayParts(dayIndex(m, d))` 对 0 ≤ m ≤ 35、1 ≤ d ≤ 30 全域互逆（1080 组）；
 *   ③ 脏存档不抛异常：负数折回、非有限数按 0、小数向下取整。
 */
describe("P973 · dayParts 与 dayIndex 互逆", () => {
  it("dayIndex 没被动过：仍是 month * 30 + (day - 1)", () => {
    expect(dayIndex(0, 1)).toBe(0);
    expect(dayIndex(0, 30)).toBe(29);
    expect(dayIndex(1, 1)).toBe(30);
    expect(dayIndex(35, 30)).toBe(35 * DAYS_PER_MONTH + 29);
    expect(dayIndex(12, 1)).toBe(12 * DAYS_PER_MONTH);
  });

  it("全域互逆：0 ≤ month ≤ 35、1 ≤ day ≤ 30 共 1080 组", () => {
    let n = 0;
    for (let m = 0; m <= 35; m++) {
      for (let d = 1; d <= 30; d++) {
        const abs = dayIndex(m, d);
        const p = dayParts(abs);
        expect(p.index).toBe(abs);
        expect(p.year).toBe(Math.floor(m / MONTHS_PER_YEAR) + 1);
        expect(p.month).toBe((m % MONTHS_PER_YEAR) + 1);
        expect(p.day).toBe(d);
        // 反过来再正算一遍也对（反算出来的年 / 月 / 日能还原成同一个绝对日）
        expect(dayIndex((p.year - 1) * MONTHS_PER_YEAR + (p.month - 1), p.day)).toBe(abs);
        n += 1;
      }
    }
    expect(n).toBe(1080);
  });

  it("跨年与月末抽样", () => {
    expect(dayParts(dayIndex(0, 1))).toEqual({ index: 0, year: 1, month: 1, day: 1 });
    expect(dayParts(dayIndex(0, 30))).toEqual({ index: 29, year: 1, month: 1, day: 30 });
    expect(dayParts(dayIndex(11, 30))).toEqual({ index: 359, year: 1, month: 12, day: 30 });
    expect(dayParts(dayIndex(12, 1))).toEqual({ index: 360, year: 2, month: 1, day: 1 });
    expect(dayParts(dayIndex(23, 30))).toEqual({ index: 719, year: 2, month: 12, day: 30 });
    expect(dayParts(dayIndex(35, 30))).toEqual({ index: 1079, year: 3, month: 12, day: 30 });
  });

  it("脏输入不抛异常：负数折回、非有限数按 0、小数向下取整、超界正数自然延伸", () => {
    expect(() => dayParts(-1)).not.toThrow();
    expect(dayParts(-1)).toEqual({ index: 359, year: 1, month: 12, day: 30 });
    expect(dayParts(-360)).toEqual({ index: 0, year: 1, month: 1, day: 1 });
    expect(dayParts(Number.NaN)).toEqual({ index: 0, year: 1, month: 1, day: 1 });
    expect(dayParts(Number.POSITIVE_INFINITY)).toEqual({ index: 0, year: 1, month: 1, day: 1 });
    expect(dayParts(2.9)).toEqual({ index: 2, year: 1, month: 1, day: 3 });
    expect(dayParts(1080)).toEqual({ index: 1080, year: 4, month: 1, day: 1 });
  });
});
