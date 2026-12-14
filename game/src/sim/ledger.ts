import type { GameState, MonthRecord, YearRecord } from "./state";
import { noteTick } from "./notebook";
import { monthlyRentOf } from "./setup";
import { branchMonthlyCost } from "./branches";
import { pacifyGiftOf, rivalMonthTick } from "./rivals";
import { BOWL } from "../data/anchors";
import { UPKEEP_GRADE_STEP, UPKEEP_PER_TIER_YUAN } from "../data/balance";
import { EMPTY_OFF_BOOK } from "./offbook";

/** 账外流水保留到分（打包/零售/回礼是带小数的） */
const round2 = (v: number): number => Math.round(v * 100) / 100;

/**
 * 设备维护：每台每档每月 ¥90 × (1 + 0.12 × 段位)。
 *
 * 为什么值得单列一笔：升级是「一次付钱、永久变好」，如果永远不再收钱，
 * 后期就没有什么能把钱花掉（P173/P200）。这笔钱按**已有的档位**收，
 * 不新开任何系统，也不拦人升级 —— 满配（四台各五档 = 20 档）段 11 约 ¥4,176/月，
 * 一天一百多碗就挣回来。（四档时代是 16 档 ¥3,341/月；批 AZ′ 的第五档已经算在里面，
 * 这里只改了注释 —— `monthlyUpkeepOf` 本来就是按档数求和，不认上限。）
 */
export function monthlyUpkeepOf(state: GameState): number {
  const tiers = Object.values(state.equipment ?? {}).reduce((n, lv) => n + Math.max(0, lv), 0);
  if (tiers === 0) return 0;
  const mult = 1 + UPKEEP_GRADE_STEP * Math.max(0, state.gradeLevel ?? 0);
  return Math.round(tiers * UPKEEP_PER_TIER_YUAN * mult);
}
const YEAR_BONUS: Record<YearRecord["rating"], number> = { S: 8000, A: 4000, B: 2000, C: 500, D: 0 };
const GRADES: YearRecord["rating"][] = ["D", "C", "B", "A", "S"];

function gradeByRatio(ratio: number): YearRecord["rating"] {
  if (ratio >= 1.2) return "S";
  if (ratio >= 1.0) return "A";
  if (ratio >= 0.85) return "B";
  if (ratio >= 0.65) return "C";
  return "D";
}

function shiftGrade(g: YearRecord["rating"], up: boolean): YearRecord["rating"] {
  const i = GRADES.indexOf(g);
  const next = up ? Math.min(GRADES.length - 1, i + 1) : Math.max(0, i - 1);
  return GRADES[next] ?? g;
}

/**
 * 月结：扣房租、算月报、评目标、进年度。
 * 由 state.endDay 在 day 越过 30 时调用，此时 state.month 还是「刚过完的那个月」。
 *
 * 批 MB32′（解 P1033）：**把这一笔的净变化回报出去**。
 * 以前它返回 void，界面只能自己把「回礼 + 房租 + 分店 + 维护 + 年奖金」重加一遍 ——
 * 加错一位，打烊单上的数与账上的数就差一笔，而玩家无从判断哪个是真的。
 * 现在 `return state.cash - before`：进项（街坊回礼、年界 `YEAR_BONUS`）与
 * 出项（房租、分店、设备维护）全在里面，界面只认这一个数。
 * 这一笔在月界通常是负的、在年界可能被奖金翻正 —— 正负都照实回报。
 */
export function closeMonth(state: GameState): number {
  const before = state.cash;
  // 拆账（P1097/P1098/P1099）：本月的账外流水；抄进月报后清零。
  const ob = state.offBook ?? EMPTY_OFF_BOOK;
  const revenue = state.monthRevenue;
  const target = state.monthTarget;
  const avgSat = state.monthSatCount > 0 ? state.monthSatSum / state.monthSatCount : 0;
  const wages = state.monthWages;
  // 房租 = 铺位固定月租 × 每年 3% 续约涨幅（见 data/sites.ts 与 balance.ts 的 rentMonthlyOf）。
  // 2026-11-15 之前是「月营收目标 × 22% × 系数」：目标每月 +2% 涨到 ¥42,000，
  // 而实际营收被客流封顶在 ¥27,200，第 36 个月租金 = 营收 34%，账上必亏。现实里房租是固定数。
  const rent = monthlyRentOf(state);
  // 分店（S6）的月固定成本：每家店的房租 + 店长工资（料钱已在日结里按碗扣过）
  const branchCost = branchMonthlyCost(state);
  // 设备维护（批次十二后半）：四台设备各五档（批 AZ′ 补了黄金灶）、段 11 时约 ¥4,176/月
  const upkeep = monthlyUpkeepOf(state);
  // M1 同条街：月初同行也在过日子 —— 名气自己涨、被你压下去的会关门、台词轮着说。
  // 服了气的邻居每月送一次食材（每家抵一碗料钱 × 30 天），算成本抵扣。
  const street = rivalMonthTick(state);
  const giftYuan = Math.round(pacifyGiftOf(state) * 30 * BOWL.costYuan);
  state.cash += giftYuan;
  if (street.lines.length > 0) state.flow.lastStreet = street.lines.join("；");
  else if (giftYuan > 0) {
    state.flow.lastStreet = `街坊送来这个月的食材（服气 ${pacifyGiftOf(state)} 家，抵 ¥${giftYuan}）`;
  }

  // K1：日营收峰值在 endDay 里逐日更新（见 sim/state.ts），此处不再动 tally

  state.cash -= rent + branchCost + upkeep;
  const profit = Math.round(revenue - wages - rent - branchCost - upkeep) + giftYuan;

  const record: MonthRecord = {
    month: state.month,
    revenue: Math.round(revenue),
    customers: state.monthServed,
    lost: state.monthLost,
    avgSat: Math.round(avgSat),
    wages,
    rent,
    branchCost,
    rivalGift: giftYuan,
    upkeep,
    profit,
    target: Math.round(target),
    grade: gradeByRatio(revenue / Math.max(1, target)),
    // 拆账（P1097/P1098/P1099）：月内流水在这一刻抄进月报，然后清零。
    branchRevenue: Math.round(ob.branchRevenue),
    packRevenue: round2(ob.pack),
    retailRevenue: round2(ob.retail),
    contestPrize: Math.round(ob.contest),
    eventCash: round2(ob.event),
    // 回礼实收 = 顾客那笔（customer.ts:811）+ 街坊食材抵扣（本函数 :76 那笔现金）
    giftReceived: round2(ob.gift + giftYuan),
  };
  state.months.push(record);
  /**
   * 阿婆的笔记本（批次八）：这个月账上见了红，就翻到「成本在哪」那一页。
   */
  noteTick(state, { monthProfit: record.profit });


  // K1 目标换骨（账本行 19）：月营收不再判定成败。
  // 原实现「达标 +0.08 口碑 / 未达标 -0.05 口碑」是我们自己发明的月度 KPI：
  // 开罗拉面店没有这个机制，它靠 39 条累计 trophy 与 11 级段位推人往前走。
  // monthTarget 现在只是 HUD 上的一把量尺，口碑只由「顾客吃到嘴里的感受」决定
  // （见 sim/customer.ts 的 settle：按满意度漂移）。

  state.monthRevenue = 0;
  state.monthServed = 0;
  state.monthLost = 0;
  state.monthWages = 0;
  state.monthSatSum = 0;
  state.monthSatCount = 0;
  // 账外流水每月重开一本（不清的话会跨月累计，月报就串了）
  state.offBook = { ...EMPTY_OFF_BOOK };

  if ((state.month + 1) % 12 === 0) closeYear(state);
  return state.cash - before;
}

/** 年结：12 个月汇总 → 评级 + 奖金 + 结算单（HUD 强制弹出） */
export function closeYear(state: GameState): void {
  const months = state.months.slice(-12);
  const revenue = months.reduce((s, m) => s + m.revenue, 0);
  const customers = months.reduce((s, m) => s + m.customers, 0);
  const target = months.reduce((s, m) => s + m.target, 0);
  const satWeighted = months.reduce((s, m) => s + m.avgSat * m.customers, 0);
  const avgSat = customers > 0 ? satWeighted / customers : 0;

  let rating = gradeByRatio(revenue / Math.max(1, target));
  if (avgSat >= 75) rating = shiftGrade(rating, true);
  if (avgSat < 50) rating = shiftGrade(rating, false);

  const bonus = YEAR_BONUS[rating];
  state.cash += bonus;
  const repGain = rating === "S" ? 0.6 : rating === "A" ? 0.4 : rating === "B" ? 0.2 : 0;
  state.reputation = Math.min(5, state.reputation + repGain);

  const year: YearRecord = {
    year: Math.floor(state.month / 12) + 1,
    revenue: Math.round(revenue),
    customers,
    avgSat: Math.round(avgSat),
    target: Math.round(target),
    rating,
    bonus,
    final: state.month + 1 >= 36,
  };
  state.years.push(year);
  state.pendingReport = year;
}
