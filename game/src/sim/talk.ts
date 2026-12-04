/**
 * 客人说话（A12）的取句：按**处境**选场面，再按哈希选句。
 *
 * 不消耗 `state.rng` —— 同一局读档回来，同一个人说的还是同一句。
 */

import { TALKS, talkById, VOICE_LINES, type TalkDef, type TalkKind } from "../data/talk";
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

/**
 * 专属口吻的取句规则 —— **只有这一份**（批 MA′ 解 P694）。
 *
 * 原来 `talkFor()` 里写了一遍「有没有自己的句子 + 1/3 机会 + 两层盐」，
 * `giftTalkOf()` 却完全不管专属桶，于是同一个客人同一分钟里，点开他听到的与回礼那句
 * 可能一个是「工地大哥自己的」、一个是整池通用的 —— 两处各写一次，迟早漂。
 * 现在两个出口都调这里，`key` 由调用方给（`talkFor` 不带后缀、`giftTalkOf` 带 `:gift`），
 * 于是同一个人的两场话各按自己的哈希取，仍然是确定性、仍然不碰 `state.rng`。
 *
 * 返回 `null` 表示「这次说通用句」：占 2/3 —— 每次都优先会把人设变成单句复读。
 */
function voicePickOf(archetypeId: string, def: TalkDef, key: string): string | null {
  const voice = (VOICE_LINES[archetypeId] ?? []).filter((ln) => def.lines.includes(ln));
  if (voice.length === 0) return null;
  if (hash(`${key}:voice`) % 3 !== 0) return null;
  return voice[hash(`${key}:voice:pick`) % voice.length] ?? voice[0]!;
}

/**
 * 取一句：按处境选场面，再按哈希选句。
 *
 * 批 KA′（解 P679）：先看这位客人有没有**自己的那句**（`VOICE_LINES`，登记在 `data/talk.ts`）。
 * 有的话，1/3 的机会优先说它 —— 键里多一段 `:voice`，仍然是同一个确定性哈希，不碰 `state.rng`。
 * 为什么不是「每次都优先」：工地大哥三句话不离搬砖，会把人设变成单句复读；
 * 1/3 让身份听得出来，又留 2/3 说整池通用的（这也是开罗那种「同一个人有多种口气」的做法）。
 */
export function talkFor(state: GameState, c: QueueCustomer): { def: TalkDef; text: string } {
  const kind = talkKindOf(state, c);
  const def = talkById(kind) ?? TALKS[0]!;
  const key = `${state.playerId}:${c.archetypeId}:${c.id}:${state.month}:${state.day}`;
  const voice = voicePickOf(c.archetypeId, def, key);
  if (voice !== null) return { def, text: voice };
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
 *
 * 批 MA′（解 P694）：专属口吻也走同一条规则（`voicePickOf`）—— 于是「这位客人有没有自己的
 * 回礼句」和「点开他听不听得到」是同一套判断，1/3 的机会他说的是自己那句。
 */
export function giftTalkOf(state: GameState, c: QueueCustomer): string {
  const def = talkById("gift");
  if (!def || def.lines.length === 0) return "";
  const key = `${state.playerId}:${c.archetypeId}:${c.id}:${state.month}:${state.day}:gift`;
  const voice = voicePickOf(c.archetypeId, def, key);
  if (voice !== null) return voice;
  return def.lines[hash(key) % def.lines.length] ?? def.lines[0]!;
}

/** AI 语境：只放名词，够模型知道「谁在什么处境下说话」 */
export function talkVoiceContext(state: GameState, c: QueueCustomer, archetypeName: string): Record<string, string> {
  const kind = talkKindOf(state, c);
  const def = talkById(kind);
  return { 人: archetypeName, 场面: def?.label ?? "吃完了" };
}
