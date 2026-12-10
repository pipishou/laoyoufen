import { describe, expect, it } from "vitest";
import { createInitialState, type DayRecord } from "../src/sim/state";
import { bookHintOf, dayNoteOf, waitHintOf } from "../src/ui/dayNote";

/**
 * 批 MB24′（P953 / P954 / P955 / P960）四条判据的端到端钉子。
 *
 * 与 src/ui/dayNote.test.ts 的分工：那边钉措辞与分支，这边只钉「接上真 state 之后，
 * 四条判据各有一条能红能绿的读数」。
 */
function rec(over: Partial<DayRecord> = {}): DayRecord {
  return {
    month: 0,
    day: 1,
    revenue: 240,
    served: 40,
    lost: 10,
    lostQueue: 0,
    lostPrice: 0,
    lostWait: 0,
    avgSat: 60,
    price: 12,
    taste: 70,
    cash: 1200,
    ...over,
  };
}
const plain = "今天站住了：一碗毛利约 ¥6.3，明天试试多卖几碗。";

describe("P953：满队列也能读到第 4 条以后", () => {
  it("12 条队列：第 4 条与第 12 条都在单上，且不写「还有」", () => {
    const s = createInitialState("mb24c", 1);
    s.events.queue = Array.from({ length: 12 }, (_, i) => ({ day: i + 1, id: `不在表里的后续 ${i}`, note: `第 ${i + 1} 位` }));
    expect(bookHintOf(s)).toHaveLength(12);
    const line = dayNoteOf(rec(), 6.25, null, null, waitHintOf(s));
    expect(line).toContain("第 4 位");
    expect(line).toContain("第 12 位");
    expect(line).not.toContain("还有");
  });
});

describe("P954：绝对日期", () => {
  it("跨年：12 月 30 日 + 5 天 ⇒ 1 月 5 日（不是 13 月）", () => {
    const s = createInitialState("mb24c", 1);
    s.events.queue = [{ day: 364, id: "fu_night_crowd" }];
    // month 11 = 12 月：dayIndex(11,30) = 359；364 - 359 = 5
    // 批 MB25′（P970）：跨年日期要带年份，所以期望从「1 月 5 日」改成「2 年 1 月 5 日」。
    // 为什么是 2 而不是 1：`dayNote.ts` 的年份是 1-based（年序号 + 1，与抬头
    // `第 ${Math.floor(rep.month / 12) + 1} 年` 同源），month 11 属第 1 年，跨回去就是第 2 年。
    // 老断言守的是「不是 13 月」，新断言守的更多：月份翻回 1，年份也要跟着 +1。
    expect(dayNoteOf(rec({ month: 11, day: 30 }), 6.25, null, null, waitHintOf(s))).toContain("5 天后（2 年 1 月 5 日）");
  });
});

describe("P955：到期未处理", () => {
  it("day = 今天、没弹 ⇒ 单独一句且不列内容；pending 指着它就消失", () => {
    const s = createInitialState("mb24c", 1);
    s.events.queue = [{ day: 0, id: "fu_night_crowd" }];
    const line = dayNoteOf(rec(), 6.25, null, null, waitHintOf(s));
    expect(line).toContain("有 1 件约好的事已经到期，还没来。");
    expect(line).not.toContain("夜市开档");

    s.events.pending = { id: "fu_night_crowd", absDay: 0 };
    expect(dayNoteOf(rec(), 6.25, null, null, waitHintOf(s))).not.toContain("已经到期");
  });
});

describe("P960：让位当天才有", () => {
  it("当天让位 ⇒ 有；次日 ⇒ 没有；没记过 ⇒ 没有", () => {
    const s = createInitialState("mb24c", 1);
    expect(dayNoteOf(rec(), 6.25, null, null, waitHintOf(s))).not.toContain("让掉了一件事");
    s.events.log.unshift({ day: 0, title: "让位", result: "今天剧本幕《有人来》让位给后续《夜市开档》" });
    expect(dayNoteOf(rec(), 6.25, null, null, waitHintOf(s))).toContain("今天让掉了一件事");
    expect(dayNoteOf(rec({ day: 2 }), 6.25, null, null, waitHintOf(s))).toBe(plain);
  });
});
