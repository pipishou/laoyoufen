/**
 * 价格弹性量尺（批 MB51′ · P1150）。
 *
 * 为什么要这把尺：MB51′ 之前 `walletFloor` 把钱包抬到「至少买得起最便宜那款」，
 * `pickDish` 恒成功、`lostPrice` 是死代码 —— 涨价不掉客（+¥1 营收 +9.6%）。
 * 拆掉地板之后要有一条**同店同状态、只变价签**的对照读数，证明涨价有代价。
 *
 * 口径：`alley` 铺位、同一个种子、同一批菜单款、30 天（一个完整月）、
 *   - 开局把每款在架菜的价与 `state.price` 都设成同一个价；
 *   - 每天：开门 → 分钟推进（事件弹窗当玩家划过、直接清掉）→ 打烊单记账；
 *   - 碗数 = 30 天 `dayReport.served` 之和；流失 = `dayReport.lost` 之和；
 *   - 月营收 = 30 天 `dayReport.revenue` 之和（含零售/袋装线的净额，五档同口径）。
 *
 * 这个文件只读模拟、不碰 rng 之外的任何东西；`priceTable()` 是确定性函数。
 */
import { DAYS_PER_MONTH } from "./calendar";
import { DAY_MINUTES } from "./customer";
import { openForBusiness } from "./setup";
import {
  ackDayReport,
  createInitialState,
  openShop,
  tickMinute,
  type GameState,
} from "./state";

export const PRICE_TABLE_POINTS = [9, 10, 11, 12, 15] as const;
export const PRICE_TABLE_SEED = 515051;
export const PRICE_TABLE_DAYS = DAYS_PER_MONTH;

export interface PriceRow {
  price: number;
  bowls: number;
  customers: number;
  lost: number;
  lostPrice: number;
  lostRatePct: number;
  revenue: number;
  days: number;
}

function setMenuPrice(s: GameState, price: number): void {
  s.price = price;
  for (const item of s.menu) {
    if (item.on) item.price = price;
  }
}

/** 同一个价、同店同种子，跑满 `days` 天（默认一个完整月）。 */
export function measurePrice(
  price: number,
  days: number = PRICE_TABLE_DAYS,
  seed: number = PRICE_TABLE_SEED,
): PriceRow {
  const s = createInitialState("mb51-price", seed);
  const opened = openForBusiness(s, "alley", "价签量尺");
  if (!opened.ok) throw new Error("openForBusiness 失败：" + opened.reason);
  setMenuPrice(s, price);

  let bowls = 0;
  let lost = 0;
  let lostPrice = 0;
  let revenue = 0;
  let done = 0;
  let guard = 0;
  const guardMax = days * (DAY_MINUTES + 20) + 1000;
  while (done < days && guard < guardMax) {
    guard += 1;
    if (s.finished) break;
    const rep = s.dayReport;
    if (rep) {
      bowls += rep.served;
      lost += rep.lost;
      lostPrice += rep.lostPrice ?? 0;
      revenue += rep.revenue;
      done += 1;
      ackDayReport(s);
      continue;
    }
    if (s.events.pending) {
      // 事件弹窗：量尺不参与决策，和 dayflow.test.ts 一样当玩家划过
      s.events.pending = null;
      continue;
    }
    if (s.phase !== "open") {
      openShop(s);
      continue;
    }
    tickMinute(s);
  }

  const customers = bowls + lost;
  const lostRatePct = customers > 0 ? Math.round((lost / customers) * 1000) / 10 : 0;
  return {
    price,
    bowls,
    customers,
    lost,
    lostPrice,
    lostRatePct,
    revenue: Math.round(revenue),
    days: done,
  };
}

/** 五档价签表（9 / 10 / 11 / 12 / 15）。 */
export function priceTable(days: number = PRICE_TABLE_DAYS): PriceRow[] {
  return PRICE_TABLE_POINTS.map((p) => measurePrice(p, days));
}
