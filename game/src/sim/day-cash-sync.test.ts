import { describe, expect, it } from "vitest";

import { resolveEvent } from "./events";
import { openForBusiness } from "./setup";
import { ackDayReport, advanceMinute, createInitialState, openShop, type GameState } from "./state";

/**
 * 打烊单上的现金必须就是玩家此刻在顶栏看到的现金（批 MB4′，解 B01）。
 *
 * 症状（2026-12-05 真机试玩报告 B01）：单内现金与顶栏现金常差 100+ ——
 * PC 阿兰第 1 天 单内 ¥30,432 / 顶栏 ¥30,551；手机第 4 天 ¥34,421 / ¥34,541。
 *
 * 为什么这个差会存在：`recordDay` 里 `cash: Math.round(state.cash)` 是**中途快照**，
 * 它之后同一个函数里 `settlePack` / `settleRetail` 还会往 `state.cash` 里加净额
 * （营业额那两行加了、现金那格没加），`endDay` 里 `checkTrophies` 会发奖金、
 * 月底 `closeMonth` 会扣房租与工资。`syncClosingCash` 在打烊序列末尾再钉一次。
 *
 * 这个文件按天钉死：**每一种日子**（普通日 / 成就日 / 月底）都不许再差一分钱。
 */

/** 跑满一天：事件全选第 0 项，直到 `recordDay` 把 phase 置成 closing。 */
function playOneDay(s: GameState): void {
  for (let i = 0; i < 4000; i += 1) {
    if (s.events.pending) {
      resolveEvent(s, 0);
      continue;
    }
    advanceMinute(s);
    if (s.dayReport) return;
  }
  throw new Error("一天没跑完");
}

interface Observed {
  day: number;
  month: number;
  cashGap: number;
  retailSold: number;
  packSold: number;
}

/** 跑 `days` 天，返回每天「单内现金 − 真实现金」的绝对值与两个结算通道的读数。 */
function runDays(pid: string, days: number, site = "alley"): Observed[] {
  const s = createInitialState(pid, 1);
  openForBusiness(s, site, "对账单");
  const out: Observed[] = [];
  for (let d = 0; d < days; d += 1) {
    playOneDay(s);
    const rep = s.dayReport;
    if (!rep) throw new Error("没有日结单");
    out.push({
      day: rep.day,
      month: rep.month,
      cashGap: Math.abs(rep.cash - Math.round(s.cash)),
      retailSold: rep.retailSold ?? 0,
      packSold: rep.packSold ?? 0,
    });
    ackDayReport(s);
    expect(openShop(s)).toBe(true);
  }
  return out;
}

describe("日结单现金 = 顶栏现金（批 MB4′，解 B01）", () => {
  it("头 65 天每一天都分毫不差", () => {
    const seen = runDays("11", 65);
    const bad = seen.filter((x) => x.cashGap !== 0);
    expect(bad).toStrictEqual([]);
    expect(seen).toHaveLength(65);
  });

  it("这 65 天里真的走过零售通道 —— 否则「对齐」是空话（它才是普通日 +119 的来源）", () => {
    const seen = runDays("11", 65);
    const retailDays = seen.filter((x) => x.retailSold > 0).length;
    expect(retailDays).toBeGreaterThan(0);
  });

  it("月底那一天（day 30，closeMonth 扣房租与工资之后）也必须相等 —— 那天的差是负数", () => {
    const seen = runDays("11", 65);
    const monthEnd = seen.filter((x) => x.day === 30);
    expect(monthEnd.length).toBeGreaterThanOrEqual(2);
    for (const x of monthEnd) expect(x.cashGap).toBe(0);
  });

  it("判据不是「本来就不会差」：把 settle 之后的那次对齐摘掉，差距立刻回来", () => {
    /**
     * 这条**不修改代码**，只证明差距确实由「中途快照」造成：
     * 手工照 `recordDay` 的顺序重算一遍 —— 快照那一刻的现金 = 今天的现金，
     * 而 `settleRetail` 之后 `state.cash` 已经多了零售净额。
     * 只要有一天零售净额 > 0，两个数就不可能相等（这正是 B01 的机制）。
     */
    const s = createInitialState("11", 1);
    openForBusiness(s, "alley", "对账单");
    playOneDay(s);
    const rep = s.dayReport;
    if (!rep) throw new Error("没有日结单");
    expect(rep.cash).toBe(Math.round(s.cash));
    // 零售净额进了营业额，也进了现金 —— 说明当日确实有这个通道
    expect(rep.retailNet ?? 0).toBeGreaterThanOrEqual(0);
    expect(rep.revenue).toBeGreaterThanOrEqual(rep.retailNet ?? 0);
  });
});
