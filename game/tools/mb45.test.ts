/*
  批 MB45′（解 P1130 搬家守卫 + P1129 取整口径）。

  P1130：`OFF_BOOK_KEYS` / `MONTH_SPLIT_KEYS` / `checkRowsBinding` 的**真源**搬到
  `src/sim/offbook.ts`（界面层只 re-export）。本文件从 **sim 侧**再守一遍：
    ① 清单里每个 key 必须是**真月结记录**上的数字字段（不是类型上写着、实际没写）；
    ② `MONTH_SPLIT_KEYS` 的第一个必须是 `branchRevenue`，其余与 `OFF_BOOK_KEYS` 同序；
    ③ **判别力自证**：往清单里塞一个 `MonthRecord` 上不存在的字段名 ⇒ ① 必须失败（红），
       拿掉 ⇒ 通过（绿）。没有 ③ 的守卫只证明「现在是对的」，不证明「错了会红」。

  P1129：`money()` 按元四舍五入，而合计用未取整原值 ⇒ 五行带 `.5` 时玩家把屏上五个数一加
  会与「账外五笔」那一格差 1 元。本批只走 A 案：合计仍按未取整原值求和，只在真会差时
  追加一句人话（差值真算）。判据：整数局面 `null` 且屏上**一个字符都不多**；
  `.5` 局面有提示且差值对得上；判别力自证是「常驻一句」的实现必须在整数局面失败。
*/
import { describe, it, expect } from "vitest";
import { createInitialState, type GameState, type MonthRecord } from "../src/sim/state";
import { closeMonth } from "../src/sim/ledger";
import { MONTH_SPLIT_KEYS, OFF_BOOK_KEYS, checkRowsBinding } from "../src/sim/offbook";
import {
  MONTH_OFF_BOOK_ROWS,
  ledgerHtml,
  monthRoundNote,
  monthOffBookSum,
  monthGrandTotalOf,
  offBookCountWord,
} from "../src/ui/panels/ledger";

const fresh = () => createInitialState("p1130-offbook-sim", 45);

/** 跑一次真月结，拿一条「模拟自己写出来的」月报（不是测试自己拼的） */
function realClosedMonth(): MonthRecord {
  const s = fresh();
  s.monthRevenue = 19_600.5;
  s.monthWages = 2_400;
  s.monthServed = 820;
  closeMonth(s);
  const m = s.months[s.months.length - 1];
  if (!m) throw new Error("closeMonth 没写月报");
  return m;
}

/** 在真月报上改五笔金额（其余字段原样），用来造整数 / 带半元的两种局面 */
function withOffBook(
  off: Partial<Record<(typeof OFF_BOOK_KEYS)[number], number>>,
): MonthRecord {
  return { ...realClosedMonth(), ...off } as MonthRecord;
}

const INT_OFF = {
  retailRevenue: 431,
  packRevenue: 812,
  contestPrize: 1_200,
  eventCash: 350,
  giftReceived: 97,
} as const;

const HALF_OFF = {
  retailRevenue: 431.5,
  packRevenue: 813.5,
  contestPrize: 1_200.5,
  eventCash: 350.5,
  giftReceived: 97.5,
} as const;

describe("P1130 · 清单住在 sim 层，且每个 key 都是真记录上的数字字段", () => {
  it("off_book_keys_are_real_monthrecord_fields", () => {
    const m = realClosedMonth();
    for (const key of OFF_BOOK_KEYS) {
      expect(typeof m[key], `清单里的 ${key} 在真月结记录上不是数字`).toBe("number");
    }
  });

  it("month_split_keys_starts_with_branch_and_follows_off_book", () => {
    expect(MONTH_SPLIT_KEYS[0]).toBe("branchRevenue");
    expect(MONTH_SPLIT_KEYS.slice(1)).toEqual([...OFF_BOOK_KEYS]);
  });

  it("rows_are_derived_from_the_sim_list", () => {
    expect(MONTH_OFF_BOOK_ROWS.map((r) => r.key)).toEqual([...OFF_BOOK_KEYS]);
    expect(checkRowsBinding(MONTH_OFF_BOOK_ROWS, OFF_BOOK_KEYS).ok).toBe(true);
  });

  it("bogus_key_in_the_list_fails_then_green_after_removal（判别力自证）", () => {
    const m = realClosedMonth();
    // 假设将来有人在 `MonthRecord` 上加了「外卖小费」，却忘了改 `noteOffBook` —— 那这个字段
    // 在真月结记录上**根本不会出现**。守卫必须在**这一层**就红，而不是等玩家发现少算。
    const bogus = [...OFF_BOOK_KEYS, "offBookTailFee"] as unknown as readonly (typeof OFF_BOOK_KEYS)[number][];
    const red = checkRowsBinding(MONTH_OFF_BOOK_ROWS, bogus);
    expect(red.ok, "塞了不存在的字段名却判绿 —— 这条守卫是假的").toBe(false);
    expect(red.missing).toContain("offBookTailFee");
    const missingOnRecord = bogus.filter((k) => typeof m[k as keyof MonthRecord] !== "number");
    expect(missingOnRecord, "真记录上确实没有这个字段").toContain("offBookTailFee");
    // 拿掉 ⇒ 绿（证明红是那条假字段造成的，不是别的）
    expect(checkRowsBinding(MONTH_OFF_BOOK_ROWS, OFF_BOOK_KEYS).ok).toBe(true);
  });

  it("off_book_count_word_follows_the_list_length", () => {
    expect(offBookCountWord(OFF_BOOK_KEYS.length)).toBe("五");
    expect(offBookCountWord(6)).toBe("六");
  });
});

describe("P1129 · 取整口径（A 案：合计按原值，只在会差时补一句）", () => {
  it("integer_month_has_no_note_and_screen_has_no_extra_character", () => {
    const m = withOffBook(INT_OFF);
    expect(monthOffBookSum(m)).toBe(2_890);
    expect(monthRoundNote(m)).toBeNull();

    const s: GameState = fresh();
    s.months = [m];
    const html = ledgerHtml(s);
    expect(html, "整数局面屏上多出了取整提示 —— 帧差基准会因此变").not.toContain("data-month-round");
    expect(html).toContain("账外五笔");
    // 合计那一格是「营收（这条真月报自己的）+ 账外五笔」，不假设营收是多少
    const total = monthGrandTotalOf(m) as number;
    expect(html).toContain(`¥${Math.round(total).toLocaleString("zh-CN")}`);
  });

  it("half_yuan_month_shows_a_note_with_the_real_difference", () => {
    const m = withOffBook(HALF_OFF);
    const off = monthOffBookSum(m) as number;
    expect(off).toBe(2_893.5);
    // 屏上逐行取整相加：432 + 814 + 1201 + 351 + 98 = 2 896；合计那一格取整 = 2 894 ⇒ 差 2
    const byRow = [431.5, 813.5, 1_200.5, 350.5, 97.5].reduce((a, v) => a + Math.round(v), 0);
    expect(byRow).toBe(2_896);
    const note = monthRoundNote(m);
    expect(note).toBe(`合计按未取整累加，与逐行相加差 ¥${byRow - Math.round(off)}`);

    const s: GameState = fresh();
    s.months = [m];
    expect(ledgerHtml(s)).toContain("data-month-round");
  });

  it("grand_total_still_uses_unrounded_values（A 案的核心：合计不许改成取整后相加）", () => {
    const m = withOffBook(HALF_OFF);
    // 合计 = 营收原值 + 五笔原值（不是「营收取整 + 五行取整」）
    expect(monthGrandTotalOf(m)).toBeCloseTo((m.revenue as number) + 2_893.5, 6);
    expect(Math.round((m.revenue as number) + 2_893.5)).not.toBe(Math.round(m.revenue as number) + 2_896);
  });

  it("always_on_note_would_fail_the_integer_case（判别力自证）", () => {
    // 「不管差不差都补一句」是最容易写出来的错误实现；它必须在这条上失败。
    const alwaysOn = "合计按未取整累加，与逐行相加差 ¥1";
    expect(monthRoundNote(withOffBook(INT_OFF))).not.toBe(alwaysOn);
    expect(monthRoundNote(withOffBook(INT_OFF))).toBeNull();
  });
});
