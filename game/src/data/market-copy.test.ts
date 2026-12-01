import { describe, expect, it } from "vitest";
import { MARKETS } from "./market";

/**
 * 文案里的月份必须跟 `months` 是同一件事（批 CA′，解 P619）。
 *
 * 为什么要把这条从探针搬进 vitest：`tools/gate/bz_probe.py` 里已经有一条同样的判据，
 * 但它只在**手工跑门**时才看到；而这条 bug（`schoolOpen` 写「九月」实则三月也来）
 * 是在 -2 窗做对照表时偶然发现的。文案与数据的一致性是最便宜的那种检查，
 * 应该每次 `npx vitest run` 都过一遍，而不是等人想起来跑探针。
 *
 * 解析规则只覆盖这张表里真的出现过的写法：
 *   二三月份 / 七到九月 / 六到八月 / 十二到二月（跨年）/ 三月和九月 / 四月初 / 五六月 / 七八月 / 九月
 * 出现解析不了的写法时，下面「9 条季节行情都能解析出月份」会先红 —— 那时补规则，别放宽断言。
 */

const NUM: Record<string, number> = { 一: 1, 二: 2, 两: 2, 三: 3, 四: 4, 五: 5, 六: 6, 七: 7, 八: 8, 九: 9, 十: 10 };
const RUN = "[一二两三四五六七八九十]+";

function runToMonths(run: string): number[] {
  if (run === "十") return [10];
  if (run.startsWith("十")) return [10 + (NUM[run[1]] ?? 0)];
  return [...run].map((c) => NUM[c]).filter((n): n is number => typeof n === "number");
}

export function parseMonths(copy: string): number[] {  const out = new Set<number>();
  const taken: Array<[number, number]> = [];
  const overlaps = (a: number, b: number): boolean => taken.some(([x, y]) => a < y && x < b);

  for (const m of copy.matchAll(new RegExp(`(${RUN})到(${RUN})月`, "g"))) {
    const a = runToMonths(m[1])[0];
    const b = runToMonths(m[2])[0];
    if (a <= b) {
      for (let i = a; i <= b; i++) out.add(i);
    } else {
      for (let i = a; i <= 12; i++) out.add(i);
      for (let i = 1; i <= b; i++) out.add(i);
    }
    taken.push([m.index ?? 0, (m.index ?? 0) + m[0].length]);
  }

  for (const m of copy.matchAll(new RegExp(`(${RUN})月和(${RUN})月`, "g"))) {
    for (const run of [m[1], m[2]]) for (const n of runToMonths(run)) out.add(n);
    taken.push([m.index ?? 0, (m.index ?? 0) + m[0].length]);
  }

  for (const m of copy.matchAll(new RegExp(`(${RUN})月`, "g"))) {
    const start = m.index ?? 0;
    if (overlaps(start, start + m[0].length)) continue;
    for (const n of runToMonths(m[1])) out.add(n);
  }

  return [...out].sort((a, b) => a - b);
}

/**
 * 文案里的「几号到几号」（批 DB′，解 P615）。
 *
 * 与 `parseMonths` 同一套路子：只认这张表里真的出现过的写法 ——
 * 「九号到十一号」「一号到八号」「一号到十号」。出现解析不了的写法时，
 * 下面「三条日子行情都能解析出日子」会先红，那时补规则，别放宽断言。
 */
export function parseDays(copy: string): number[] {
  const out = new Set<number>();
  for (const m of copy.matchAll(new RegExp(`(${RUN})号到(${RUN})号`, "g"))) {
    const a = runToMonths(m[1])[0];
    const b = runToMonths(m[2])[0];
    const lo = Math.min(a, b);
    const hi = Math.max(a, b);
    for (let i = lo; i <= hi; i++) out.add(i);
  }
  return [...out].sort((a, b) => a - b);
}

/** 闭区间展开成日子数组（[9, 11] → [9, 10, 11]） */
function expandWindow([from, to]: readonly [number, number]): number[] {
  const out: number[] = [];
  for (let d = from; d <= to; d++) out.push(d);
  return out;
}

describe("行情文案与 months（批 CA′，解 P619）", () => {
  it("9 条季节行情都能从文案里解析出月份", () => {
    const seasonal = MARKETS.filter((m) => m.months && m.months.length > 0);
    expect(seasonal.length).toBe(9);
    for (const m of seasonal) {
      expect({ id: m.id, parsed: parseMonths(m.when) }).toEqual({
        id: m.id,
        parsed: [...m.months!].sort((a, b) => a - b),
      });
    }
  });

  it("7 条全年行情，文案里不提具体月份", () => {
    const allYear = MARKETS.filter((m) => !m.months || m.months.length === 0);
    expect(allYear.length).toBe(7);
    for (const m of allYear) {
      expect({ id: m.id, parsed: parseMonths(m.when) }).toEqual({ id: m.id, parsed: [] });
    }
  });

  it("跨年写法（十二到二月）解析成 12、1、2，不是 1 到 12", () => {
    expect(parseMonths("十二到二月，北方下来的那几股冷空气")).toEqual([1, 2, 12]);
    expect(parseMonths("七到九月，气象台挂黄色预警")).toEqual([7, 8, 9]);
  });

  it("「每月十号」不会被当成十月", () => {
    expect(parseMonths("每月十号前后，厂里和公司都在这几天发钱")).toEqual([]);
    expect(parseMonths("说不准，猪价一动就是半个月")).toEqual([]);
  });
});

/**
 * 文案里的「几号」必须跟 `dayWindow` 是同一件事（批 DB′，解 P615）。
 *
 * 这条和上面那组是同一件事的两半：月份闸漂过一次（`schoolOpen` 写九月实则三月也来），
 * 日子闸这一批刚加，同样的漂法只会更隐蔽 —— 玩家不会去翻 `data/market.ts`，
 * 他只会按文案去规划备料。所以文案与窗口两边都机器盯住。
 */
describe("行情文案与 dayWindow（批 DB′，解 P615）", () => {
  it("三条日子行情：文案里写出的日子集合 === 数据里的窗口", () => {
    const windowed = MARKETS.filter((m) => m.dayWindow);
    expect(windowed.map((m) => m.id).sort()).toEqual(["dragonBoat", "payday", "qingming"]);
    for (const m of windowed) {
      expect({ id: m.id, days: parseDays(m.when) }).toEqual({
        id: m.id,
        days: expandWindow(m.dayWindow!),
      });
    }
  });

  it("另外十三条不许在文案里许诺「几号到几号」（数据没有窗口）", () => {
    const plain = MARKETS.filter((m) => !m.dayWindow);
    expect(plain).toHaveLength(13);
    for (const m of plain) expect({ id: m.id, days: parseDays(m.when) }).toEqual({ id: m.id, days: [] });
  });

  it("「每月九号到十一号」只出日子、不出月份（十号不是十月）", () => {
    const pay = MARKETS.find((m) => m.id === "payday")!;
    expect(parseDays(pay.when)).toEqual([9, 10, 11]);
    expect(parseMonths(pay.when)).toEqual([]);
  });

  it("日子写法与月份写法能同时解析（端午：五月和六月的一号到十号）", () => {
    const db = MARKETS.find((m) => m.id === "dragonBoat")!;
    expect(parseMonths(db.when)).toEqual([5, 6]);
    expect(parseDays(db.when)).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9, 10]);
  });
});
