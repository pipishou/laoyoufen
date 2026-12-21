import type { GameState } from "../sim/state";

/** 日循环里的一张牌：三行解释 + 当天的真实去向。 */
export interface CardDef {
  id: string;
  name: string;
  do: string;
  stake: string;
  why: string;
}

export type CardId = string;

/** 一天收口后的账目事实。界面和模板只读这里，不自己编数字。 */
export interface DailyFacts {
  day: number;
  weather: string;
  phase: GameState["phase"];
  served: number;
  revenue: number;
  /** sim 日结目前不单独导出料钱；这里保留字段为后续日成本账预留。 */
  cost: number;
  cash: number;
  cashDelta: number;
  score: number;
  topDish: string;
  newRegulars: number;
  lostMain: string;
  events: string[];
  memory: string[];
  settledMonth: boolean;
  notices: string[];
}

export interface Beat {
  atMin: number;
  kind:
    | "serve"
    | "praise"
    | "combo"
    | "milestone"
    | "bills"
    | "revenue"
    | "regular"
    | "frenzy"
    | "event"
    | "fire";
  text: string;
}

export interface RunDayResult {
  state: GameState;
  beats: Beat[];
  report: DailyFacts;
  /** 本次自动营业实际执行的添火次数与文案（用于中断续跑时原样重放）。 */
  firesApplied?: number;
  fireLabels?: string[];
}

export type DailyAct = "morning" | "cards" | "running" | "evening";

export interface DailySave {
  v: 1;
  day: number;
  act: DailyAct;
  planId: CardId | null;
  startedAt: number | null;
  report: DailyFacts | null;
  fireUsed: number;
  aiName?: string;
}
