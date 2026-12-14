import type { GameState, MonthOffBook } from "./state";

/**
 * 月内「账外」流水（批 P2 拆账 · 缺口 P1097 / P1098 / P1099）。
 *
 * 为什么要有这个文件：`monthRevenue` 是**堂食+分店的营业额**，它同时被
 * 「月目标 / 评级 / 四种子」三处读 —— 把打包、零售、奖金、红包并进去，
 * 四种子必变、评级必变，那就不是补账，是改经济。
 * 所以这里只做**记账**：谁改了现金，就在同一行旁边记一笔月内流水，
 * 月结时抄进 `MonthRecord`（`branchRevenue` / `packRevenue` / `retailRevenue` /
 * `contestPrize` / `eventCash` / `giftReceived`），月报因此能与现金对平，
 * 而 `monthRevenue` 的写入点一个都不用动。
 *
 * 结构上杜绝「改了现金但没记账」：模拟里所有改现金的地方都在
 * `pack.ts:87` / `retail.ts:172` / `contest.ts:205` / `events.ts:330` /
 * `branches.ts:223` / `customer.ts:810`（`customer.ts:729` 那笔是堂食，
 * 同时写 `monthRevenue`，本来就记账），`ledger-recon.test.ts` 的 ⑦⑧ 就是
 * 拿现金流水去反查这几笔有没有漏记。
 */

export const EMPTY_OFF_BOOK: MonthOffBook = {
  branchRevenue: 0,
  branchNet: 0,
  pack: 0,
  retail: 0,
  contest: 0,
  event: 0,
  gift: 0,
};

/** 月内记一笔账外流水（`kind` 见 `MonthOffBook`）。金额为 0 时不建对象。 */
export function noteOffBook(state: GameState, kind: keyof MonthOffBook, amount: number): void {
  if (!Number.isFinite(amount) || amount === 0) return;
  const ob = (state.offBook ??= { ...EMPTY_OFF_BOOK });
  ob[kind] = Math.round((ob[kind] + amount) * 100) / 100;
}
