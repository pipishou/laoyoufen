/**
 * 月份集合（1–12，闭区间）——全仓唯一的月份口径。
 *
 * 为什么要有这个文件（批 CA′，2026-12-01）：
 * 在这之前，「这件事只在某几个月发生」这个同一个概念有两套写法、两套基数：
 *   - `data/market.ts` 的 `months`：**1–12**（写给玩家看的自然月份）
 *   - `data/events.ts` 的 `season`：**0–11**（JS 的 Date 风格），而且读取处
 *     `sim/events.ts` 直接拿它跟 `state.month`（**0–35 的绝对月**）比。
 * 两个错叠在一起，结果是：**第二三年（month ≥ 12）所有带季节的事件永远不进池**，
 * 第一年还能来，之后就再也不来，谁也看不出来（事件池空过一期不报错）。
 * 同一条链路上还有一个更轻的毛病：数相同、名字不同，搜 `season` 搜不出 `months`。
 *
 * 现在的规矩：
 *   1. 所有「某几个月」的数据字段一律叫 `months`，一律 1–12，类型 `MonthSet`；
 *   2. 把游戏内的绝对月（0–35）换成自然月**只能**走 `calendarMonthOf()`；
 *   3. `undefined` 表示全年（不是空数组）。
 */

/** 月份集合，1–12 闭区间；不写 = 全年 */
export type MonthSet = readonly number[];

/** 十二个月，给「全年」显式表达用 */
export const ALL_MONTHS: MonthSet = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12] as const;

/**
 * 绝对月（0 起，0–35）→ 自然月（1–12）。
 * 写成双取模是为了让负数也落到 1–12（`((m % 12) + 12) % 12 + 1`），
 * 与 `data/noodles.ts` 的 `seasonOf()`、`sim/calendar.ts` 的 `isContestMonth()` 同款。
 */
export function calendarMonthOf(month: number): number {
  return (((Math.trunc(month) % 12) + 12) % 12) + 1;
}

/** 这个自然月在不在集合里（不写集合 = 全年，恒真） */
export function inMonthSet(set: MonthSet | undefined, month1: number): boolean {
  if (!set || set.length === 0) return true;
  return set.includes(month1);
}

/** 给日志/探针读的短句：「3、9 月」/「全年」 */
export function monthSetWords(set: MonthSet | undefined): string {
  if (!set || set.length === 0) return "全年";
  const sorted = [...set].sort((a, b) => a - b);
  return `${sorted.join("、")} 月`;
}
