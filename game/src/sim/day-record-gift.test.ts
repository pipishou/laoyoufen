import { describe, expect, it } from "vitest";
import { resolveEvent } from "./events";
import { openForBusiness } from "./setup";
import { advanceMinute, createInitialState, type DayRecord, type GameState } from "./state";

/**
 * 日结单里那条回礼（批 HA′，解 P653 的接线判据）。
 *
 * 回礼发生在结账那一刻，钱直接进 `cash`，从前**不带任何可读的痕迹**：
 * 十句回礼台词从批 N′ 落地起一句都没被取到过（批 GC′ 的 GD′ 审计逮到）。
 * 这个文件钉两件事：
 *  1. `recordDay` 把「今天回礼多少钱、是谁、说了哪句」钉进日结单（打烊后才算的那套拿不到）；
 *  2. `endDay` 会把三格清零 —— 否则昨天的回礼会挂在今天的日结上，等于说了没发生的事。
 */

function runDay(s: GameState): void {
  let guard = 0;
  while (!s.dayReport && guard < 50_000) {
    if (s.events.pending) {
      resolveEvent(s, 0);
      continue;
    }
    advanceMinute(s);
    guard += 1;
  }
  if (!s.dayReport) throw new Error("这一天没跑完");
}

interface GiftDay {
  pid: string;
  yuan: number;
  who?: string;
  line?: string;
  day: number;
}

/**
 * 清掉今天那张日结单，好接着跑第二天。
 *
 * 不能直接写 `s.dayReport = null` —— TypeScript 会把属性的可见类型收窄成 `null`，
 * 后面再读 `s.dayReport` 就只剩 `never`（这一批第一版就是这么把自己写红的）。
 */
function clearReport(s: GameState): void {
  (s as unknown as { dayReport: DayRecord | null }).dayReport = null;
}

/**
 * 读今天那张日结单。
 *
 * 为什么要绕一层函数：TypeScript 会把 `s.dayReport` 在 `while (!s.dayReport)` 之后
 * **一直收窄成 `null`**（它不认为 `runDay(s)` 会改属性），于是 `s.dayReport` 的可见类型变成 `never`。
 * 走一次函数调用，收窄就断了（这一批第一版就是这么把自己写红的）。
 */
function reportOf(s: GameState): DayRecord | null {
  return s.dayReport;
}

/**
 * 往后找第一个「当天真的有人回礼」的玩家。
 *
 * 回礼要看常客、满意度与 `collectGift` 的档位 —— 它不会每天都有，
 * 所以这里像 `calmPid()` 一样扫一批 pid，而不是钉死某个号码（钉死就是把数值抄一遍）。
 */
function findGiftDay(): GiftDay {
  for (let k = 0; k < 60; k += 1) {
    const pid = `ha-gift-${k}`;
    const s = createInitialState(pid, 1);
    s.gradeLevel = 9; // 段 9：常客与口碑都起来了，回礼才可能出现
    expect(openForBusiness(s, "stall", "量尺老友粉").ok).toBe(true);
    for (let d = 0; d < 6 && !reportOf(s); d += 1) {
      runDay(s);
      const rep = reportOf(s);
      if (rep && (rep.giftYuan ?? 0) > 0) {
        return { pid, yuan: rep.giftYuan ?? 0, who: rep.giftWho, line: rep.giftLine, day: rep.day };
      }
      clearReport(s);
    }
  }
  throw new Error("六十个玩家六天里一次回礼都没有 —— 回礼这条路断了");
}

describe("日结单带着当天那笔回礼（P653）", () => {
  it("有人回礼的日子：日结单记下金额、是谁、说了哪句", () => {
    const g = findGiftDay();
    expect(g.yuan).toBeGreaterThan(0);
    expect(typeof g.who).toBe("string");
    // 台词必来自 gift 池，且不是空串
    expect(typeof g.line).toBe("string");
    expect((g.line ?? "").length).toBeGreaterThanOrEqual(12);
  });

  it("没有回礼的日子不留字段（老存档与平常日走同一条路）", () => {
    // 注意：回礼在段 0 的第一天就可能发生（这条测试第一版就栽在这个假设上），
    // 所以这里扫出一个**确实没人回礼**的日子来验，而不是假设「前期一定没有」。
    let found: { yuan?: number; who?: string; line?: string } | null = null;
    for (let k = 0; k < 40 && !found; k += 1) {
      const s = createInitialState(`ha-gift-plain-${k}`, 1);
      expect(openForBusiness(s, "stall", "量尺老友粉").ok).toBe(true);
      for (let d = 0; d < 6 && !reportOf(s); d += 1) {
        runDay(s);
        const rep = reportOf(s);
        if (rep && (rep.giftYuan ?? 0) === 0) {
          found = { yuan: rep.giftYuan, who: rep.giftWho, line: rep.giftLine };
          break;
        }
        clearReport(s);
      }
    }
    if (!found) throw new Error("四十个玩家六天里没有一天是「没人回礼」—— 数据不对劲");
    expect(found.yuan).toBeUndefined();
    expect(found.who).toBeUndefined();
    expect(found.line).toBeUndefined();
    // 批 MB45′ 收口（解 P1139，同 events.test.ts 那条）：这是「最多 40 个玩家 × 6 天」的扫日重单测，
    // 2026-12-15 实测 5632ms，超默认 5000ms 上限 ⇒ 负载下假红。它守的是「不留字段」不是「跑得快」。
  }, 60000);

  it("清零发生在「钉进日结单之后」—— 日结上有，flow 上已经没了", () => {
    const g = findGiftDay();
    const s = createInitialState(g.pid, 1);
    s.gradeLevel = 9;
    expect(openForBusiness(s, "stall", "量尺老友粉").ok).toBe(true);
    for (let d = 1; d < g.day; d += 1) {
      runDay(s);
      s.dayReport = null;
    }
    runDay(s);
    expect((s.dayReport?.giftYuan ?? 0)).toBeGreaterThan(0);
    // 打烊这一刻 `endDay` 已经清过账 ⇒ flow 上的三格必须是空的，
    // 否则昨天的回礼会跟着今天的日结再报一遍。
    expect(s.flow.giftTodayYuan ?? 0).toBe(0);
    expect(s.flow.giftTodayWho).toBeUndefined();
    expect(s.flow.giftTodayLine).toBeUndefined();
  });
});
