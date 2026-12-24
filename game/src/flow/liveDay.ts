import type { GameState } from "../sim/state";
import type { CardId, RunDayResult } from "./types";
import { CardUnavailableError, createDayEngine } from "./runDay";

/** 一局 120 个 sim 分钟；倍速只决定墙钟多久喂完，不进入任何经济公式。 */
export const LIVE_MINUTES = 120;
export const LIVE_PACE = {
  slow: { seconds: 60, speed: 2 },
  std: { seconds: 40, speed: 3 },
  fast: { seconds: 25, speed: 4.8 },
} as const;
export type LivePaceId = keyof typeof LIVE_PACE;

export function paceFromQuery(search: string): LivePaceId {
  const raw = new URLSearchParams(search).get("livepace");
  return raw === "slow" || raw === "std" || raw === "fast" ? raw : "std";
}

export interface LiveDay {
  readonly state: GameState;
  readonly minutes: number;
  readonly done: boolean;
  tick(): boolean;
  finish(): RunDayResult;
}

export { CardUnavailableError };

/** 从 prep 开档但不预跑分钟；WorldScene 的分钟回调是唯一推进入口。 */
export function startLiveDay(
  state: GameState,
  planId: CardId,
  opts?: { fireUsed?: number; fireMax?: number },
): LiveDay {
  return createDayEngine(state, planId, opts);
}
