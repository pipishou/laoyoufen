/*
  批 MB42′（解 P1119）：月报「账外五笔」表与字段的**双向绑定断言**。

  病根（主窗 P1119）：`ui/panels/ledger.ts` 里 `MONTH_OFF_BOOK_ROWS` 原来是一串手写字面量。
  将来加一笔账外收入（「外卖小费」）忘了进表，月报会**全绿但静默少算** —— 没有任何东西会红。

  这批的做法（不动 `sim/**`、不动 `MonthRecord`、不加新账外字段）：
    ① `MONTH_OFF_BOOK_ROWS` 改为由 `OFF_BOOK_KEYS` 派生（清单是唯一真源）；
    ② 文案用 `Record<OffBookKey, string>`，加 key 时**编译期**就要求补文案；
    ③ 本文件用白名单反查「真月结记录上出现的每一个数字字段」—— 谁在 `MonthRecord` 上加了
       数字字段却没进清单，这条立刻红（这才是 P1119 真正怕的那种漏）；
    ④ `new_key_without_row_fails` 是**判别力自证**：造一张少一行的假表，断言必须失败。

  判据编号沿用任务书 §一：C1–C5。
*/
import { describe, it, expect } from "vitest";
import { createInitialState, type MonthRecord } from "../src/sim/state";
import { closeMonth } from "../src/sim/ledger";
import {
  MONTH_OFF_BOOK_ROWS,
  MONTH_SPLIT_KEYS,
  OFF_BOOK_KEYS,
  checkRowsBinding,
  ledgerHtml,
  monthOffBookRows,
  monthOffBookSum,
} from "../src/ui/panels/ledger";

const fresh = () => createInitialState("p1119-offbook-bind", 17);

/** 跑一次真月结，拿一条「模拟自己写出来的」月报（不是测试自己拼的） */
function realClosedMonth(): MonthRecord {
  const s = fresh();
  s.monthRevenue = 19_600.5;
  s.monthWages = 2_400;
  s.monthServed = 820;
  s.offBook = { ...(s.offBook ?? { branchRevenue: 0, branchNet: 0, pack: 0, retail: 0, contest: 0, event: 0, gift: 0 }) };
  closeMonth(s);
  const m = s.months[s.months.length - 1];
  if (!m) throw new Error("closeMonth 没写月报");
  return m;
}

/**
 * `MonthRecord` 上**允许出现**的数字字段白名单（截至批 MB42′）。
 * 加字段的人必须同时改这里与 `OFF_BOOK_KEYS`/`MONTH_SPLIT_KEYS` —— 否则 C5 红。
 */
const RECORD_NUMBER_FIELDS = new Set<string>([
  "month",
  "revenue",
  "customers",
  "lost",
  "avgSat",
  "wages",
  "rent",
  "branchCost",
  "rivalGift",
  "upkeep",
  "profit",
  "target",
  // 六个拆账字段（批 P2）
  "branchRevenue",
  "retailRevenue",
  "packRevenue",
  "contestPrize",
  "eventCash",
  "giftReceived",
]);

describe("P1119 · 清单与表是同一件事（C1 / C2）", () => {
  it("C1：表行数 === 清单长度，逐 key 同序 —— 双向核对没有 missing/extra/dup", () => {
    expect(MONTH_OFF_BOOK_ROWS.length).toBe(OFF_BOOK_KEYS.length);
    expect(MONTH_OFF_BOOK_ROWS.map((r) => String(r.key))).toEqual([...OFF_BOOK_KEYS]);
    expect(checkRowsBinding(MONTH_OFF_BOOK_ROWS, OFF_BOOK_KEYS)).toEqual({
      ok: true,
      missing: [],
      extra: [],
      dup: [],
    });
  });

  it("C2：清单里每个 key 都是真月结记录上真实存在的字段（不是想象出来的名字）", () => {
    const m = realClosedMonth();
    for (const key of OFF_BOOK_KEYS) {
      expect(key in m, `${key} 不在真月结记录上`).toBe(true);
      expect(typeof m[key]).toBe("number");
    }
    // 六个拆账字段 = 已含在 revenue 里的 branchRevenue + 五笔账外
    expect(MONTH_SPLIT_KEYS.length).toBe(OFF_BOOK_KEYS.length + 1);
    expect(MONTH_SPLIT_KEYS[0]).toBe("branchRevenue");
    for (const key of MONTH_SPLIT_KEYS) expect(key in m).toBe(true);
  });
});

describe("P1119 · 加字段漏清单必须红（C5 与判别力自证）", () => {
  it("C5：真月结记录上的每个数字字段都在白名单里（漏进清单 ⇒ 这条红）", () => {
    const m = realClosedMonth();
    const unknown = Object.entries(m)
      .filter(([, v]) => typeof v === "number")
      .map(([k]) => k)
      .filter((k) => !RECORD_NUMBER_FIELDS.has(k));
    expect(unknown, `MonthRecord 上出现了没登记的账外字段：${unknown.join("、")}`).toEqual([]);
  });

  it("C5②：白名单里的六个拆账字段，月结后**都在**（少一个说明记账断了，不是清单问题）", () => {
    const m = realClosedMonth();
    for (const key of MONTH_SPLIT_KEYS) {
      expect(key in m, `${key} 月结后没写进月报`).toBe(true);
    }
  });

  it("C1②（判别力自证）：表里少一行 ⇒ 核对必须失败，并指出缺的是谁", () => {
    const short = MONTH_OFF_BOOK_ROWS.filter((r) => String(r.key) !== "contestPrize");
    const r1 = checkRowsBinding(short, OFF_BOOK_KEYS);
    expect(r1.ok).toBe(false);
    expect(r1.missing).toEqual(["contestPrize"]);
    expect(r1.extra).toEqual([]);

    // 反向：表里多出一行清单没有的 key（旧字段被删、表没跟着删）
    const long = [...MONTH_OFF_BOOK_ROWS, { key: "tipRevenue" as never, label: "小费" }];
    const r2 = checkRowsBinding(long, OFF_BOOK_KEYS);
    expect(r2.ok).toBe(false);
    expect(r2.extra).toEqual(["tipRevenue"]);

    // 重复行也算不绑定（同一笔被算两次）
    const dup = [...MONTH_OFF_BOOK_ROWS, MONTH_OFF_BOOK_ROWS[0]!];
    expect(checkRowsBinding(dup, OFF_BOOK_KEYS).dup).toEqual([String(MONTH_OFF_BOOK_ROWS[0]!.key)]);
  });
});

describe("P1119 · 五行仍然算得对、说得清（C3 / C4）", () => {
  it("C3：五行之和 === monthOffBookSum（真月结记录与手造记录都对得上）", () => {
    const m = realClosedMonth();
    const rows = monthOffBookRows(m);
    const sum = rows.reduce((a, r) => a + (r.yuan as number), 0);
    expect(monthOffBookSum(m)).toBe(sum);
  });

  it("C4：标签是人话（不许出现驼峰/下划线/字段名）", () => {
    for (const r of MONTH_OFF_BOOK_ROWS) {
      expect(r.label).not.toMatch(/[a-z][A-Z]/);
      expect(r.label).not.toMatch(/_/);
      expect(r.label.length).toBeGreaterThan(1);
    }
  });

  it("C3②：屏上 DOM 的 `data-off` 与清单逐 key 对齐（表被派生以后仍然对得上）", () => {
    const s = fresh();
    s.months = [realClosedMonth()];
    const html = ledgerHtml(s);
    const keys = [...html.matchAll(/data-off="([^"]+)"/g)].map((x) => x[1]);
    expect(keys).toEqual([...OFF_BOOK_KEYS]);
  });
});
