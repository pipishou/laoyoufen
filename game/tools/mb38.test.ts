/*
  批 MB38′（解 P1098）：月报把「账外」那五笔摆出来。

  为什么要有这批：`MonthRecord.revenue` 只是**堂食 + 分店**，玩家这个月真收进现金的还有
  打包 / 零售 / 比赛奖金 / 事件红包 / 回礼五笔（`sim/offbook.ts` 记的），月结时已经抄进
  月报了，账本页却一个字都不念 —— 玩家拿计算器一按就差几万。

  判据（任务书 §二，M1–M5 里与测试有关的部分）：
    M1 五行 + 合计，标签是人话（不许出现 `retailRevenue` 这类字段名）
    M2 合计 == 营收 + 五行；等价地 == 堂食 + 分店 + 五行，逐月成立
    M3 打烊单旁注 `（含零售 ¥X）`，X 就是当天 `retailNet`；今天没零售就不出字
    M5 老档没有这些字段 ⇒ 画「—」，**一个字都不许出现 NaN / undefined**

  这批只读字段、只改界面：`game/src/sim/**` 一字节没动（四种子逐位不变由探针 e 项核）。
*/
import { describe, it, expect } from "vitest";
import { createInitialState, type MonthRecord } from "../src/sim/state";
import {
  ledgerHtml,
  monthBranchOf,
  monthGrandTotalOf,
  monthOffBookRows,
  monthOffBookSum,
  monthTangshiOf,
  yuanOrDash,
} from "../src/ui/panels/ledger";
import { dayRevenueNote } from "../src/ui/hud";

const fresh = () => createInitialState("p1098-offbook", 11);

/** 一条「什么都记了」的月报（数值故意取不好心算的数，抄错一位就红） */
function fullMonth(patch: Partial<MonthRecord> = {}): MonthRecord {
  return {
    month: 0,
    revenue: 20_000,
    customers: 900,
    lost: 120,
    avgSat: 71,
    wages: 0,
    rent: 1_500,
    profit: 4_321,
    target: 18_000,
    grade: "B",
    branchRevenue: 3_000,
    packRevenue: 812.5,
    retailRevenue: 431.25,
    contestPrize: 1_200,
    eventCash: 350,
    giftReceived: 96.5,
    ...patch,
  };
}

describe("P1098 · 月报五行明细", () => {
  it("M1：五行按「零售 / 打包 / 奖金 / 事件 / 回礼」排，标签里没有字段名", () => {
    const rows = monthOffBookRows(fullMonth());
    expect(rows.map((r) => r.label)).toEqual(["零售净", "打包净", "比赛奖金", "事件红包", "回礼（含年礼）"]);
    expect(rows.map((r) => r.yuan)).toEqual([431.25, 812.5, 1_200, 350, 96.5]);
    // 人话判据：标签里不许出现驼峰字段名
    for (const r of rows) expect(r.label).not.toMatch(/[a-z][A-Z]/);
  });

  it("M2：合计 = 营收 + 五行，也 = 堂食 + 分店 + 五行（两种读法同一结果）", () => {
    const m = fullMonth();
    const off = monthOffBookSum(m);
    const total = monthGrandTotalOf(m);
    const tangshi = monthTangshiOf(m);
    const branch = monthBranchOf(m);
    expect(off).toBe(431.25 + 812.5 + 1_200 + 350 + 96.5);
    expect(total).toBe(m.revenue + (off as number));
    expect(total).toBe((tangshi as number) + (branch as number) + (off as number));
    // 老档没有分店字段时按 0 算（那时也真没有分店），合计照样成立
    const noBranch = fullMonth({ branchRevenue: undefined });
    expect(monthBranchOf(noBranch)).toBeNull();
    expect(monthTangshiOf(noBranch)).toBe(noBranch.revenue);
    expect(monthGrandTotalOf(noBranch)).toBe(noBranch.revenue + (monthOffBookSum(noBranch) as number));
  });

  it("M2②：连算三个月，逐月都成立（不是只在第一行碰巧对上）", () => {
    const s = fresh();
    s.months = [
      fullMonth({ month: 0, revenue: 12_345 }),
      fullMonth({ month: 1, revenue: 23_456, retailRevenue: 0, contestPrize: 0 }),
      fullMonth({ month: 2, revenue: 34_567, packRevenue: 1.5, eventCash: 2_000 }),
    ].map((m, i) => ({ ...m, month: i }));
    const html = ledgerHtml(s);
    expect((html.match(/data-month-split/g) ?? []).length).toBe(3);
    expect((html.match(/data-month-total/g) ?? []).length).toBe(3);
    for (const m of s.months) {
      const total = monthGrandTotalOf(m) as number;
      expect(total).toBe(m.revenue + (monthOffBookSum(m) as number));
    }
  });

  it("M5：老档没有这些字段 ⇒ 每行都是 null、合计 null，界面画「—」且不出现 NaN", () => {
    const legacy = fullMonth({
      branchRevenue: undefined,
      packRevenue: undefined,
      retailRevenue: undefined,
      contestPrize: undefined,
      eventCash: undefined,
      giftReceived: undefined,
    });
    expect(monthOffBookRows(legacy).every((r) => r.yuan === null)).toBe(true);
    expect(monthOffBookSum(legacy)).toBeNull();
    expect(monthGrandTotalOf(legacy)).toBeNull();
    expect(yuanOrDash(null)).toBe("—");
    expect(yuanOrDash(0)).toBe("¥0");

    const s = fresh();
    s.months = [legacy];
    const html = ledgerHtml(s);
    expect(html).toContain("合计 —");
    expect(html).not.toContain("NaN");
    expect(html).not.toContain("undefined");
    expect(html).not.toContain("null");
  });

  it("M5②：0 与「没记」在账本上是两件事 —— 真有 0 就写 ¥0", () => {
    const m = fullMonth({ packRevenue: 0, retailRevenue: 0, contestPrize: 0, eventCash: 0, giftReceived: 0 });
    const rows = monthOffBookRows(m);
    expect(rows.map((r) => yuanOrDash(r.yuan))).toEqual(["¥0", "¥0", "¥0", "¥0", "¥0"]);
    expect(monthGrandTotalOf(m)).toBe(m.revenue);
  });

  it("M1②：渲染出来的每一行都带 data 标记，且合计那行把「营收 + 账外五笔」写清", () => {
    const s = fresh();
    s.months = [fullMonth()];
    const html = ledgerHtml(s);
    for (const key of ["retailRevenue", "packRevenue", "contestPrize", "eventCash", "giftReceived"]) {
      expect(html).toContain(`data-off="${key}"`);
    }
    expect(html).toContain("合计 ¥22,890（营收 ¥20,000 + 账外五笔 ¥2,890）");
    // 表中文字不许把字段名漏给玩家：先剥掉标签（`data-off="retailRevenue"` 是给探针定位用的），
    // 只看玩家真能读到的那几个字。
    const body = html
      .slice(html.indexOf("data-month-split"), html.indexOf("data-month-total") + 60)
      .replace(/<[^>]*>/g, "");
    expect(body).not.toMatch(/retailRevenue|packRevenue|contestPrize|eventCash|giftReceived/);
    expect(body).toContain("零售净 ¥431");
    expect(body).toContain("回礼（含年礼） ¥97");
  });
});

describe("P1098 · 打烊单营业额旁注", () => {
  it("M3：今天有零售就写「（含零售 ¥X）」，X 就是当天零售净", () => {
    expect(dayRevenueNote({ retailNet: 431.25 } as never)).toBe("（含零售 ¥431）");
    expect(dayRevenueNote({ retailNet: 96.5 } as never)).toBe("（含零售 ¥97）");
  });

  it("M3②：没零售 / 字段缺失 / 值不老实 —— 一个字都不出（别天天挂个 ¥0）", () => {
    expect(dayRevenueNote({ retailNet: 0 } as never)).toBe("");
    expect(dayRevenueNote({} as never)).toBe("");
    expect(dayRevenueNote(null)).toBe("");
    expect(dayRevenueNote(undefined)).toBe("");
    expect(dayRevenueNote({ retailNet: Number.NaN } as never)).toBe("");
    expect(dayRevenueNote({ retailNet: -5 } as never)).toBe("");
  });
});
