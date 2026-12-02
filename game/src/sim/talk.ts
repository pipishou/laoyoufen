/**
 * 客人说话（A12）的取句：按**处境**选场面，再按哈希选句。
 *
 * 不消耗 `state.rng` —— 同一局读档回来，同一个人说的还是同一句。
 */

import { TALKS, talkById, type TalkDef, type TalkKind } from "../data/talk";
import type { GameState, QueueCustomer } from "./state";

function hash(s: string): number {
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i += 1) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 0x01000193) >>> 0;
  }
  return h >>> 0;
}

/** 这个客人此刻属于哪种场面 */
export function talkKindOf(state: GameState, c: QueueCustomer): TalkKind {
  if (c.status === "waiting") return "queue";
  if (c.regular) return "regular";
  // 吃完的人看不出满意度 —— 用他这一轮等的时长与当前口碑近似
  const late = c.waited > 4;
  if (state.reputation >= 3.8 && !late) return "praise";
  if (late) return "complain";
  return "plain";
}

export function talkFor(state: GameState, c: QueueCustomer): { def: TalkDef; text: string } {
  const kind = talkKindOf(state, c);
  const def = talkById(kind) ?? TALKS[0]!;
  const key = `${state.playerId}:${c.archetypeId}:${c.id}:${state.month}:${state.day}`;
  const text = def.lines[hash(key) % def.lines.length] ?? def.lines[0]!;
  return { def, text };
}

/**
 * 回礼那一句话（批 HA′，解 P653）。
 *
 * 为什么单独一个函数：`talkKindOf()` 只对**还在店里的人**判场面（等位 / 常客 / 吃完），
 * 而回礼发生在结账那一刻、人随即离店 —— 于是 `gift` 那十句话从批 N′ 落地起就**一句都没被取到过**
 * （批 GC′ 的 GD′ 审计：一局一个月，`gift` 触发 0 次）。
 *
 * 取句规则与 `talkFor()` 同一套哈希（不消耗 `state.rng`，读档回来还是同一句），
 * 只是把盐换成 `:gift` —— 否则同一天同一位常客的回礼句会跟他点开时那句一模一样。
 */
export function giftTalkOf(state: GameState, c: QueueCustomer): string {
  const def = talkById("gift");
  if (!def || def.lines.length === 0) return "";
  const key = `${state.playerId}:${c.archetypeId}:${c.id}:${state.month}:${state.day}:gift`;
  return def.lines[hash(key) % def.lines.length] ?? def.lines[0]!;
}

/** AI 语境：只放名词，够模型知道「谁在什么处境下说话」 */
export function talkVoiceContext(state: GameState, c: QueueCustomer, archetypeName: string): Record<string, string> {
  const kind = talkKindOf(state, c);
  const def = talkById(kind);
  return { 人: archetypeName, 场面: def?.label ?? "吃完了" };
}
