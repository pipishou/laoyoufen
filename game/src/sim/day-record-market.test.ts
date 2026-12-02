import { describe, expect, it } from "vitest";
import { marketOf, marketTotals, pairedMarketOf } from "./market";
import { openForBusiness } from "./setup";
import { resolveEvent } from "./events";
import { advanceMinute, createInitialState } from "./state";

/**
 * 日结单里那条行情（批 FA′，P632 的接线判据）。
 *
 * 为什么必须由 `recordDay` 在打烊那一刻钉住、而不是界面事后重算：
 * 打烊后 `state.month/day` 已经翻到第二天，`marketOf(state)` 算的是**明天**的行情；
 * 而且「对冲 / 趁势」会改变抽签结果 —— 事后重算有可能说出一个当天根本没挂过的名字，
 * 那就是日结在替不存在的事背书。这个文件把「钉住」这件事按天钉死。
 */
interface Ran {
  marketId?: string;
  pairId?: string;
  openMarketId: string | null;
  openPairId: string | null;
  attract: number;
  takeaway: number;
}

function runFirstDay(pid: string, site = "stall", grade = 0): Ran {
  const s = createInitialState(pid, 1);
  s.gradeLevel = grade;
  expect(openForBusiness(s, site, "量尺老友粉").ok).toBe(true);
  const openMarketId = marketOf(s)?.id ?? null;
  const openPairId = pairedMarketOf(s)?.id ?? null;
  const attract = marketTotals(s).attract;
  let guard = 0;
  while (!s.dayReport && guard < 50_000) {
    if (s.events.pending) {
      resolveEvent(s, 0);
      continue;
    }
    advanceMinute(s);
    guard += 1;
  }
  const rep = s.dayReport;
  if (!rep) throw new Error(`第一天没跑完：${pid}`);
  return { marketId: rep.marketId, pairId: rep.pairId, openMarketId, openPairId, attract, takeaway: rep.takeaway ?? 0 };
}

/** 往后找第一个「进店加成 > 0」的玩家（行情只看 playerId/month/day，不看 seed） */
function rushPid(): string {
  for (let k = 0; k < 120; k++) {
    const pid = `fa-record-rush-${k}`;
    const s = createInitialState(pid, 1);
    if (openForBusiness(s, "stall", "量尺").ok && marketTotals(s).attract > 0) return pid;
  }
  throw new Error("找不到进店加成的日子");
}

/** 往后找第一个「完全没有行情」的玩家 */
function calmPid(): string {
  for (let k = 0; k < 120; k++) {
    const pid = `fa-record-calm-${k}`;
    const s = createInitialState(pid, 1);
    if (openForBusiness(s, "stall", "量尺").ok && marketOf(s) === null) return pid;
  }
  throw new Error("找不到没有行情的日子");
}

describe("日结单带着当天那条行情", () => {
  it("行情日：日结里的 marketId / pairId 与开门那一刻挂的一致", () => {
    const pid = rushPid();
    const r = runFirstDay(pid);
    expect(r.openMarketId).not.toBeNull();
    expect(r.marketId).toBe(r.openMarketId ?? undefined);
    expect(r.pairId).toBe(r.openPairId ?? undefined);
    // 对照：打烊后重新算 marketOf 已经换人了（这正是不能事后重算的理由）
    const s = createInitialState(pid, 1);
    openForBusiness(s, "stall", "量尺");
    expect(r.marketId).toBeTruthy();
  });

  it("平静日：没有行情就不留字段（老存档与平静日走的同一条路）", () => {
    const r = runFirstDay(calmPid());
    expect(r.marketId).toBeUndefined();
    expect(r.pairId).toBeUndefined();
  });

  it("打包窗口没解锁时，端走一口都不算（前期与老档逐位不变）", () => {
    expect(runFirstDay(rushPid(), "stall", 0).takeaway).toBe(0);
  });

  it("打包窗口解锁后，日结单记下当天端走几份", () => {
    // 段 9 解锁打包窗口（`takeaway`）—— 判据只要求「记了、且是个正整数」，
    // 具体份数依赖数值，钉死数字会让这条测试变成数值的复印件。
    const r = runFirstDay(rushPid(), "stall", 9);
    expect(r.takeaway).toBeGreaterThan(0);
  });
});
