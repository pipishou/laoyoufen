/**
 * 批 MB23′（解 P933）接线：hud 的调用点不改，约好的账也要能到打烊单。
 *
 * 为什么单独一条：`hud.ts` 本批是禁区，唯一的生产调用是
 *   dayNoteOf(rep, score.margin, undefined, expandHintOf(s), waitHintOf(s))
 * 所以队列必须搭在 waitHintOf 的读数上。这条测试用**同一形状**调用，
 * 谁把 book 从 waitHintOf 里拿掉，它就红。
 */
import { describe, expect, it } from "vitest";
import { dayIndex } from "../src/sim/calendar";
import { createInitialState, type DayRecord } from "../src/sim/state";
import { dayNoteOf, waitHintOf } from "../src/ui/dayNote";

function rec(month: number, day: number): DayRecord {
  return { month, day, revenue: 240, served: 20, lost: 0, avgSat: 60, price: 12, taste: 70, cash: 1200 };
}

describe("P933 · 打烊单上的约好的账（经 waitHintOf 接线）", () => {
  it("hud 的原参数形状：塞两条队列 ⇒ 打烊单那行出现，含日期与标题", () => {
    const s = createInitialState("mb23c", 1);
    const today = dayIndex(s.month, s.day);
    s.events.queue.push({ day: today + 2, id: "fu_night_crowd" }, { day: today + 5, id: "fu_classmate_back" });
    const line = dayNoteOf(rec(s.month, s.day), 6.25, undefined, null, waitHintOf(s));
    // 批 MB24′（P954）给相对天数配了绝对日期：后天（1 月 3 日）· …、5 天后（1 月 6 日）· …
    // 这里钉形状与两段都在，具体日期由状态决定，不写死
    expect(line).toMatch(
      /约好的账：后天（\d+ 月 \d+ 日）· 夜市开档、5 天后（\d+ 月 \d+ 日）· 老同学又来了。/,
    );
  });

  it("队列空 ⇒ 那行不出现（同一形状调用）", () => {
    const s = createInitialState("mb23c", 1);
    const line = dayNoteOf(rec(s.month, s.day), 6.25, undefined, null, waitHintOf(s));
    expect(line).not.toContain("约好的账");
  });

  it("waitHintOf 只读：算一遍队列一个字段都不动", () => {
    const s = createInitialState("mb23c", 1);
    s.events.queue.push({ day: 8, id: "fu_rival_counter", note: "过几天看看对面" });
    const before = JSON.stringify(s.events);
    waitHintOf(s);
    expect(JSON.stringify(s.events)).toBe(before);
  });
});
