import type { GameState, MonthOffBook, MonthRecord } from "./state";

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

// ─────────────────── 批 MB45′（解 P1130）：账外清单的**唯一真源**住在 sim ───────────────────
/**
 * 为什么清单住在 `sim/` 而不是 `ui/panels/ledger.ts`：
 *
 * 这份清单一边连着**模拟层**（`noteOffBook` 记的七格、`closeMonth` 写进 `MonthRecord` 的六个字段），
 * 一边连着**界面层**（月报五行）。它原来住在界面文件里，于是「加一笔账外收入」这件事，
 * 改模拟的人根本不会想到去翻界面目录 —— 漏一行没人会红。
 *
 * 现在反过来：**模拟层是家的位置**，界面只 import（`ui/panels/ledger.ts` 是纯 re-export）。
 * 想加一笔账外收入，第一步就得改这里；`satisfies readonly (keyof MonthRecord)[]` 会在编译期
 * 挡住写错的字段名，`game/tools/mb45.test.ts` 会在运行时挡住「清单里有、真记录上没有」。
 *
 * ⚠️ 注意：这里只是**清单**，不是计算。`EMPTY_OFF_BOOK` 与 `noteOffBook()` 一个字节都没动 ——
 * 本批不动任何记账与取整逻辑（四种子必须逐位不变）。
 */
export const OFF_BOOK_KEYS = [
  "retailRevenue",
  "packRevenue",
  "contestPrize",
  "eventCash",
  "giftReceived",
] as const satisfies readonly (keyof MonthRecord)[];

export type OffBookKey = (typeof OFF_BOOK_KEYS)[number];

/** 月报的六个「拆账字段」：`branchRevenue` 已含在 `revenue` 里，其余五笔在 `revenue` 之外 */
export const MONTH_SPLIT_KEYS = [
  "branchRevenue",
  ...OFF_BOOK_KEYS,
] as const satisfies readonly (keyof MonthRecord)[];

/**
 * 表与清单的双向核对（纯函数）。返回 missing/extra/dup 三张单子，
 * 全空才算绑定成立 —— 单测的判别力自证（`new_key_without_row_fails`）也用它。
 */
export function checkRowsBinding(
  rows: readonly { key: string }[],
  keys: readonly string[],
): { ok: boolean; missing: string[]; extra: string[]; dup: string[] } {
  const inRows = rows.map((r) => r.key);
  const missing = keys.filter((k) => !inRows.includes(k));
  const extra = inRows.filter((k) => !keys.includes(k));
  const dup = inRows.filter((k, i) => inRows.indexOf(k) !== i);
  return { ok: missing.length === 0 && extra.length === 0 && dup.length === 0, missing, extra, dup };
}
