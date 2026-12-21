import { MARKETS, type MarketId } from "../data/market";
import {
  marketAttractMult,
  marketCostFactor,
  marketPatienceMult,
  marketWalletMult,
  todayMarket as simTodayMarket,
} from "../sim/market";
import type { GameState } from "../sim/state";
import type { DailyFacts } from "./types";

/** 只给日循环用的行情快照：名字与老板话术全部来自 sim 的真行情表。 */
export interface MarketCopy {
  id: MarketId | "ordinary";
  name: string;
  line: string;
/** 仅当日快照带有：与 sim 的四个出口倍率同源，晚报从日结还原时不再假装能重算。 */
  trafficMult?: number;
  ticketMult?: number;
  patienceMult?: number;
  costMult?: number;
}

export const ORDINARY_MARKET: MarketCopy = {
  id: "ordinary",
  name: "平常天",
  line: "今天街上风平浪静，照常开门迎街坊。",
};

/**
 * 只读包装：不掷骰、不推进日期、不改存档；同样状态永远得到同样的街面。
 * 真行情与乘数全在 sim/market.ts，本文件不复制任何表，也不重写经济。
 */
export function marketToday(state: GameState): MarketCopy {
  const m = simTodayMarket(state);
  if (!m) return { ...ORDINARY_MARKET };
  return {
    id: m.id,
    name: m.name,
    line: m.line,
    trafficMult: marketAttractMult(state),
    ticketMult: marketWalletMult(state),
    patienceMult: marketPatienceMult(state),
    costMult: marketCostFactor(state),
  };
}

/** 日结单只留下天气名；晚报用它还原「今天街上发生了什么」的同一条 line。 */
export function marketFromFacts(facts: DailyFacts): MarketCopy {
  const hit = MARKETS.find((m) => m.name === facts.weather);
  if (!hit) return { ...ORDINARY_MARKET };
  return { id: hit.id, name: hit.name, line: hit.line };
}

/** 给探针和单测的纯快照小工具；常规日返回 ordinary，不给普通日凭空加乘数。 */
export function isMarketDay(copy: MarketCopy): boolean {
  return copy.id !== "ordinary";
}
