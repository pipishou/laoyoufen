import type { Beat } from "./types";

/** 自动营业的分钟轴：与 runDay 采样的 120 个营业分钟一一对应。 */
export const BEAT_MINUTES = 120;
export const BEAT_DEFAULT_RUN_MS = 9000;

export interface BeatRunState {
  /** 本次 running 的起点（毫秒时间戳）。 */
  startedAt: number;
  /** 本次 running 的总时长；?runspeed= 可以把它放慢或加快。 */
  runMs: number;
  /** runDay 给出的真实营业节拍，atMin 升序。 */
  beats: readonly Beat[];
  /** 下一次要吐出的下标（可选；不传从 0 开始）。 */
  cursor?: number;
}

export interface BeatTickResult {
  /** 现在在营业分钟轴的哪一分钟（可以带小数）。 */
  atMin: number;
  /** 0..1；进度轴是唯一的时钟，不按 setTimeout 堆在开头。 */
  progress: number;
  /** 从上次 cursor 到 now 之间，值得此刻冒出的爽点。 */
  due: Beat[];
  /** 下一次调用应传入的 cursor。 */
  cursor: number;
  nextAtMin: number | null;
}

/**
 * 纯进度轴时钟：同一 now/runState 得同一结果，不改传入对象。
 * 进度由 RUN_MS 或 ?runspeed= 决定，因此慢放到 30 秒也不会把爽点挤在开头。
 */
export function beatTick(nowMs: number, runState: BeatRunState): BeatTickResult {
  const runMs = Number.isFinite(runState.runMs) && runState.runMs > 0 ? runState.runMs : BEAT_DEFAULT_RUN_MS;
  const elapsed = Number.isFinite(nowMs) ? nowMs - runState.startedAt : 0;
  const progress = Math.max(0, Math.min(1, elapsed / runMs));
  const atMin = progress * BEAT_MINUTES;
  const beats = runState.beats;
  const from = Math.max(0, Math.min(beats.length, Math.floor(runState.cursor ?? 0)));
  let to = from;
  const due: Beat[] = [];
  while (to < beats.length && beats[to].atMin <= atMin) {
    due.push(beats[to]);
    to += 1;
  }
  return {
    atMin,
    progress,
    due,
    cursor: to,
    nextAtMin: to < beats.length ? beats[to].atMin : null,
  };
}

/** 给 running 幕用的有状态小钟；只存起点、总时长、游标，不自己开 rAF。 */
export class BeatClock {
  startedAt = 0;
  runMs: number;
  cursor = 0;

  constructor(runMs: number = BEAT_DEFAULT_RUN_MS) {
    this.runMs = runMs;
  }

  reset(startedAt: number, runMs: number = this.runMs): void {
    this.startedAt = startedAt;
    this.runMs = runMs;
    this.cursor = 0;
  }

  tick(nowMs: number, runState: { beats: readonly Beat[] }): BeatTickResult {
    const res = beatTick(nowMs, {
      startedAt: this.startedAt,
      runMs: this.runMs,
      beats: runState.beats,
      cursor: this.cursor,
    });
    this.cursor = res.cursor;
    return res;
  }
}
