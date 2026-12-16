/*
  批 MB40′（解 P1105 / P1107）：账本页把「利润怎么算的」与「本月至今」摆出来。

  这批的实情（不是任务书原来的假设）：
    · `MonthRecord` 里 `rent` / `wages` 是**必填**、`branchCost?` / `rivalGift?` / `upkeep?` **已可选**；
    · `closeMonth` **当场就写**这五个数，`profit` 用的就是同一批变量 ⇒ 缺的只是界面。
  所以本批 **不加字段、不升 `SAVE_VERSION`、不动 `sim/**`**（动了就是改经济，四种子会变）。

  判据（任务书 §三 定稿版）：
    A1 `closeMonth` 写完，五格都是有限数
    A2 五格与月结那一刻 `state` 上的同名量逐位相等
    A3 老档（缺三个可选字段）画「—」**3** 格，且这几格不出现 `¥0`
    A4 导出→导入后那三格仍是 `undefined`（不变成 0）
    B1 屏上「合计 = 营收 + 账外五笔」
    B2 算式能按计算器；`profit` 与「营收 − 四项 + 回礼」最多差 ¥1，且差额写在屏上
    B4 「本月至今」只显示已发生的数，**不许出现 `monthlyRentOf` / `monthlyUpkeepOf` 这类预估**

  放在 `tools/` 而不是 `src/`：要 `import "node:fs"` 读源码做静态检查，
  而 `tsconfig` 的 `include` 只有 `src`（`src` 里 import node:fs 会 TS2591，MB5′ 踩过）。
*/
import { describe, it, expect } from "vitest";
import { readFileSync } from "node:fs";
import { createInitialState, type MonthRecord } from "../src/sim/state";
import { closeMonth, monthlyUpkeepOf } from "../src/sim/ledger";
import { monthlyRentOf } from "../src/sim/setup";
import { branchMonthlyCost } from "../src/sim/branches";
import { deserialize, serialize } from "../src/sim/save";
import {
  ledgerHtml,
  monthCalc,
  monthCostRows,
  monthCostSum,
  monthGiftOf,
  monthOffBookSum,
  monthSoFarRows,
  monthSoFarTotal,
} from "../src/ui/panels/ledger";

const fresh = () => createInitialState("p1105-costrows", 13);

/** 一条「五格都记了」的月报；`profit` 按真算式算，免得测试自己造一个对不上的数 */
function fullMonth(patch: Partial<MonthRecord> = {}): MonthRecord {
  const base: MonthRecord = {
    month: 0,
    revenue: 20_000,
    customers: 900,
    lost: 120,
    avgSat: 71,
    wages: 3_000,
    rent: 1_500,
    branchCost: 3_000,
    rivalGift: 97,
    upkeep: 180,
    profit: Math.round(20_000 - 3_000 - 1_500 - 3_000 - 180) + 97,
    target: 18_000,
    grade: "B",
    branchRevenue: 3_000,
    packRevenue: 812.5,
    retailRevenue: 431.25,
    contestPrize: 1_200,
    eventCash: 350,
    giftReceived: 96.5,
  };
  return { ...base, ...patch };
}

describe("P1105 · 月结那五格本来就有数（A1 / A2）", () => {
  it("A1：closeMonth 写完，房租/工资/分店/维护/回礼都是有限数", () => {
    const s = fresh();
    s.monthRevenue = 19_600.5;
    s.monthWages = 2_400;
    s.monthServed = 820;
    closeMonth(s);
    const m = s.months[s.months.length - 1]!;
    for (const v of [m.rent, m.wages, m.branchCost, m.upkeep, m.rivalGift]) {
      expect(typeof v).toBe("number");
      expect(Number.isFinite(v as number)).toBe(true);
    }
  });

  it("A2：五格与月结那一刻 state 上的同名量逐位相等", () => {
    const s = fresh();
    s.monthRevenue = 21_337.75;
    s.monthWages = 2_400;
    // 月结前先把三个「按当时状态算」的量取下来 —— 月结后再算就是另一回事了（P1105 的病根）
    const expectRent = monthlyRentOf(s);
    const expectBranch = branchMonthlyCost(s);
    const expectUpkeep = monthlyUpkeepOf(s);
    closeMonth(s);
    const m = s.months[s.months.length - 1]!;
    expect(m.rent).toBe(expectRent);
    expect(m.branchCost).toBe(expectBranch);
    expect(m.upkeep).toBe(expectUpkeep);
    expect(m.wages).toBe(2_400);
  });
});

describe("P1105 · 老档缺字段时说「没记」，不说 ¥0（A3 / A4）", () => {
  /** 老档月报：`branchCost` / `rivalGift` / `upkeep` 三个可选字段没有 */
  function legacyMonth(): MonthRecord {
    const m = fullMonth();
    delete m.branchCost;
    delete m.rivalGift;
    delete m.upkeep;
    return m;
  }

  it("A3：能画「—」的只有三个可选格；房租与工资是必填，永远有数", () => {
    const m = legacyMonth();
    const rows = monthCostRows(m);
    expect(rows.map((r) => r.yuan === null)).toEqual([false, false, true, true, true]);
    expect(monthCostSum(m)).toBeNull();
    expect(monthGiftOf(m)).toBeNull();
    expect(monthCalc(m).result).toBeNull();
    expect(monthCalc(m).residual).toBeNull();
  });

  it("A3②：这几个格画「—」、不画 ¥0，并说清缺的是哪几笔", () => {
    const s = fresh();
    s.months = [legacyMonth()];
    const html = ledgerHtml(s);
    expect(html).toContain('data-cost="branchCost">−分店 —');
    expect(html).toContain('data-cost="upkeep">−维护 —');
    expect(html).toContain('data-cost="rivalGift">+回礼 —');
    expect(html).not.toContain("−分店 ¥0");
    expect(html).not.toContain("−维护 ¥0");
    expect(html).toContain("老档没记分店、维护、回礼，这条算式算不准");
    expect(html).not.toContain("NaN");
  });

  it("A4：导出再导入，那三格仍是 undefined（不变成 0）", () => {
    const s = fresh();
    s.months = [legacyMonth()];
    const back = deserialize(serialize(s));
    expect(back).not.toBeNull();
    const m = (back as typeof s).months[0]!;
    expect(m.branchCost).toBeUndefined();
    expect(m.rivalGift).toBeUndefined();
    expect(m.upkeep).toBeUndefined();
    // 而且读回来之后界面还是画「—」，不是 ¥0
    expect(ledgerHtml(back as typeof s)).toContain('data-cost="branchCost">−分店 —');
  });
});

describe("P1105 · 算式能按计算器（B1 / B2）", () => {
  it("B1：屏上「合计 = 营收 + 账外五笔」逐月成立", () => {
    const m = fullMonth();
    expect(monthOffBookSum(m)).toBe(431.25 + 812.5 + 1_200 + 350 + 96.5);
    expect(ledgerHtml(Object.assign(fresh(), { months: [m] }))).toContain("账外五笔 ¥2,890");
  });

  it("B2：算式逐位相符时屏上写「逐位相符」", () => {
    const m = fullMonth();
    const c = monthCalc(m);
    expect(c.costSum).toBe(3_000 + 1_500 + 3_000 + 180);
    expect(c.result).toBe(m.profit);
    expect(c.residual).toBe(0);
    const html = ledgerHtml(Object.assign(fresh(), { months: [m] }));
    expect(html).toContain("逐位相符");
    expect(html).not.toContain("营收取整");
  });

  it("B2②：支出带小数、营收在 .5 上取整 ⇒ 差 ¥1，屏上必须写出来", () => {
    // 真账：revenue 原始 20 000.5（记成 20 001）、工资 3 000.5 ⇒ 支出合计 7 680.5
    const raw = 20_000.5;
    const wages = 3_000.5;
    const profit = Math.round(raw - wages - 1_500 - 3_000 - 180) + 97;
    const m = fullMonth({ revenue: Math.round(raw), wages, profit });
    const c = monthCalc(m);
    expect(c.costSum).toBe(7_680.5);
    expect(Math.round(c.result as number)).toBe(12_418);
    expect(m.profit).toBe(12_417);
    expect(c.residual).toBe(1);
    const html = ledgerHtml(Object.assign(fresh(), { months: [m] }));
    expect(html).toContain("营收取整 +¥1");
    expect(html).not.toContain("逐位相符");
  });
});

describe("P1107 · 本月至今（B4）", () => {
  it("B4：六笔已发生的进项照实读，合计是它们的和", () => {
    const s = fresh();
    s.monthRevenue = 1_234.5;
    s.offBook = { branchRevenue: 0, branchNet: 0, pack: 81.5, retail: 120, contest: 0, event: 50, gift: 12 };
    const rows = monthSoFarRows(s);
    expect(rows.map((r) => r.key)).toEqual(["monthRevenue", "pack", "retail", "contest", "event", "gift"]);
    expect(rows.map((r) => r.yuan)).toEqual([1_234.5, 81.5, 120, 0, 50, 12]);
    expect(monthSoFarTotal(s)).toBe(1_498);
  });

  it("B4②：老档没有 offBook ⇒ 按 0 显示，不画「—」（这个月真没这类流水）", () => {
    const s = fresh();
    expect(s.offBook).toBeUndefined();
    expect(monthSoFarRows(s).every((r) => r.yuan === 0)).toBe(true);
    expect(ledgerHtml(s)).toContain("data-month-sofar");
  });

  it("B4③：段里只念已发生的数，末尾那句说清「等月结才准」", () => {
    const s = fresh();
    const html = ledgerHtml(s);
    expect(html).toContain("月底打烊时才扣房租、分店成本与设备维护");
    expect(html).toContain("结余（未扣料钱）要等月结算出来才准");
    // 本月至今里不许出现任何「预估支出」的口径
    expect(html).not.toContain("预计要扣");
    expect(html).not.toContain("预估");
  });

  it("B4④：静态检查 —— 界面源码里不许调 monthlyRentOf / monthlyUpkeepOf（渲染时重算就是谎话）", () => {
    const src = readFileSync(new URL("../src/ui/panels/ledger.ts", import.meta.url), "utf8");
    // 注释里可以提这两个名字（解释为什么不许调），所以只看**调用形态**
    expect(src).not.toMatch(/monthlyRentOf\s*\(/);
    expect(src).not.toMatch(/monthlyUpkeepOf\s*\(/);
    expect(src).not.toMatch(/branchMonthlyCost\s*\(/);
  });
});
