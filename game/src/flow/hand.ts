import type { GameState } from "../sim/state";
import { frenzyManualCheck, frenzyManualStart, shiftCheck, shiftStart } from "../sim/frenzy";
import { resolveEvent } from "../sim/events";
import { EVENTS_BY_ID } from "../data/events";

/**
 * 批 MB87′：给手（日循环 2.0 第二刀）。
 *
 * 纯逻辑、不碰 DOM / Phaser：三件事（开热卖 / 我去端碗 / 招呼一声）在 sim 里本就有
 * （`frenzyManualStart` / `shiftStart`），MB86′ 的 live 里玩家没有可点的东西。
 * 这里只做「当刻谁 ok → 冒谁 → 点了当刻重查再调 sim 现成口」和墙钟状态机
 * （气泡 8 秒收回手边、手边先到先得、事件纸条 6 秒自动选 0）。
 * **不新增效果、不改任何数值**：`useHand` 只在 check().ok 时调 sim 函数本身。
 */
export type HandKind = "frenzy" | "serve" | "pull";
export const HAND_ORDER: readonly HandKind[] = ["frenzy", "serve", "pull"];
/** 头顶气泡停留墙钟毫秒；到点没点 → 收回「手边」1 枚。 */
export const BUBBLE_MS = 8000;
/** 事件纸条倒计时（到点自动选 0 号）。 */
export const EVENT_PAPER_MS = 6000;
/** 气泡 / 手边上的短标签（不是话术；客人说话 / 飘字是 MB88′）。 */
export const HAND_LABEL: Record<HandKind, string> = {
  frenzy: "开热卖",
  serve: "我去端碗",
  pull: "招呼一声",
};

/** 当刻三件事各自 ok —— 只读 sim 的三把 check，不自己拼近似判定。 */
export function handChecks(state: GameState): Record<HandKind, boolean> {
  return {
    frenzy: frenzyManualCheck(state).ok,
    serve: shiftCheck(state, "serve").ok,
    pull: shiftCheck(state, "pull").ok,
  };
}

/** 当刻能冒的，按 HAND_ORDER 排（frenzy > serve > pull）；空数组 = 这一刻没有可冒的。 */
export function handChoices(state: GameState): HandKind[] {
  const c = handChecks(state);
  return HAND_ORDER.filter((k) => c[k]);
}

/** 当刻该冒的头顶气泡：第一枚 ok 的；没有就 null。 */
export function topHand(state: GameState): HandKind | null {
  return handChoices(state)[0] ?? null;
}

/**
 * 点一枚（气泡或手边同一入口）：当刻重查 check；ok 才调 sim 现成口。
 * 不 ok 时 state 一字不动；扣钱 / 加 gauge / 写 until 全由 sim 函数自己写。
 * fireUsed +1 不在这里做（调用方 shell 只在 ok 后加）。
 */
export function useHand(state: GameState, kind: HandKind): { ok: boolean; kind: HandKind } {
  if (kind === "frenzy") {
    if (!frenzyManualCheck(state).ok) return { ok: false, kind };
    const r = frenzyManualStart(state);
    return { ok: r.started, kind };
  }
  if (!shiftCheck(state, kind).ok) return { ok: false, kind };
  const r = shiftStart(state, kind);
  return { ok: r.started, kind };
}

/** 事件纸条要显示的东西：真标题 + 两枚选项文案（取自 data/events 既有定义）；没有 pending 返回 null。 */
export function eventPaper(state: GameState): { id: string; title: string; choices: [string, string] } | null {
  const pending = state.events.pending;
  if (!pending) return null;
  const def = EVENTS_BY_ID.get(pending.id);
  if (!def) return { id: pending.id, title: "今日一件事", choices: ["知道了", "先这样"] };
  const a = def.choices[0]?.label ?? "知道了";
  const b = def.choices[1]?.label ?? "";
  return { id: def.id, title: def.title, choices: [a, b] };
}

/* ---------------- 墙钟状态机（纯状态；shell 只管调、画画、落盘） ---------------- */

export interface LiveLogEntry {
  /** 记在 live.minutes 的哪一分钟（tick 完之后的分钟数） */
  at: number;
  t: "hand" | "evt";
  kind?: HandKind;
  idx?: 0 | 1;
}

export interface HandRuntime {
  /** 这个运行期属于哪一天（sim 的 state.day）；跨天/新局应重建 */
  day: number;
  fireUsed: number;
  bubble: { kind: HandKind; shownAt: number } | null;
  slot: HandKind | null;
  /** 今天已经冒过 / 被撤掉 / 点过的（收回后同一 kind 当天不再重冒） */
  spent: HandKind[];
  /** 事件纸条开始计时的墙钟毫秒；null = 现在没有纸条 */
  pendingSince: number | null;
}

export function createHandRuntime(day: number, fireUsed = 0): HandRuntime {
  return { day, fireUsed: Math.max(0, Math.floor(fireUsed)), bubble: null, slot: null, spent: [], pendingSince: null };
}

export function restoreHandRuntime(
  day: number,
  fireUsed: number,
  spent: readonly string[],
  slot: string | null,
): HandRuntime {
  const rt = createHandRuntime(day, fireUsed);
  for (const k of spent) if ((HAND_ORDER as readonly string[]).includes(k) && !rt.spent.includes(k as HandKind)) rt.spent.push(k as HandKind);
  if (slot && (HAND_ORDER as readonly string[]).includes(slot)) {
    rt.slot = slot as HandKind;
    if (!rt.spent.includes(slot as HandKind)) rt.spent.push(slot as HandKind);
  }
  return rt;
}

function copyRuntime(rt: HandRuntime): HandRuntime {
  return {
    day: rt.day,
    fireUsed: rt.fireUsed,
    bubble: rt.bubble ? { kind: rt.bubble.kind, shownAt: rt.bubble.shownAt } : null,
    slot: rt.slot,
    spent: [...rt.spent],
    pendingSince: rt.pendingSince,
  };
}

/**
 * 推进 / 重算一次（每分钟、点击后、事件解决后、恢复后都调；纯函数，返回新对象）。
 * - 事件 pending：撤气泡与手边（不入手边、不进 spent —— 事件结束后可重新冒当时 ok 的），纸条开始计时。
 * - 气泡：check 变不 ok → 立刻撤、进 spent、不重冒；满 BUBBLE_MS 未点 → 收进手边（手边已有一枚则不覆盖，这枚丢弃），进 spent。
 * - 手边：check 变不 ok → 撤。到上限（fireUsed >= fireMax）→ 气泡与手边都撤、不再冒。
 * - 没有气泡且未到上限 → 按 HAND_ORDER 取第一枚 ok 的（排除手边那枚与已 spent 的）冒出来。
 */
export function handStep(rt: HandRuntime, state: GameState, now: number, fireMax: number): HandRuntime {
  const next = copyRuntime(rt);
  const checks = handChecks(state);
  if (state.events.pending) {
    next.bubble = null;
    next.slot = null;
    if (next.pendingSince == null) next.pendingSince = now;
    return next;
  }
  next.pendingSince = null;
  if (next.fireUsed >= fireMax) {
    next.bubble = null;
    next.slot = null;
    return next;
  }
  if (next.slot && !checks[next.slot]) next.slot = null;
  if (next.bubble) {
    const k = next.bubble.kind;
    if (!checks[k]) {
      next.bubble = null;
      if (!next.spent.includes(k)) next.spent.push(k);
    } else if (now - next.bubble.shownAt >= BUBBLE_MS) {
      next.bubble = null;
      if (!next.spent.includes(k)) next.spent.push(k);
      if (!next.slot) next.slot = k;
    }
  }
  if (!next.bubble) {
    const choices = handChoices(state);
    const k = choices.find((x) => x !== next.slot && !next.spent.includes(x)) ?? null;
    if (k) next.bubble = { kind: k, shownAt: now };
  }
  return next;
}

/**
 * 点一枚（气泡或手边）：到上限 → 不调 sim；否则 `useHand`：
 * ok → fireUsed+1、清气泡/手边、记 spent；不 ok → 清掉该枚、记 spent、fireUsed 不动。
 */
export function handClick(
  rt: HandRuntime,
  state: GameState,
  kind: HandKind,
  fireMax: number,
): { rt: HandRuntime; ok: boolean; kind: HandKind } {
  const next = copyRuntime(rt);
  if (next.fireUsed >= fireMax) return { rt: next, ok: false, kind };
  const r = useHand(state, kind);
  if (next.bubble && next.bubble.kind === kind) next.bubble = null;
  if (next.slot === kind) next.slot = null;
  if (r.ok) {
    next.fireUsed += 1;
    if (!next.spent.includes(kind)) next.spent.push(kind);
  } else {
    if (!next.spent.includes(kind)) next.spent.push(kind);
  }
  return { rt: next, ok: r.ok, kind };
}

/**
 * 结算事件纸条：`resolveEvent(state, idx)`（idx 只许 0 或 1）。
 * 清掉 pending → 倒计时清零；若异常时 pending 仍在 → 倒计时清零（下一轮 handStep 会从 now 重新给 6 秒）。
 */
export function handResolve(rt: HandRuntime, state: GameState, idx: 0 | 1): { rt: HandRuntime; resolved: boolean } {
  const next = copyRuntime(rt);
  if (!state.events.pending) {
    next.pendingSince = null;
    return { rt: next, resolved: false };
  }
  resolveEvent(state, idx);
  const resolved = state.events.pending == null;
  next.pendingSince = null;
  if (!resolved) next.pendingSince = null;
  return { rt: next, resolved };
}

/** 事件纸条剩余秒（整数 6→0）；没有纸条返回 0。 */
export function paperSecondsLeft(rt: HandRuntime, now: number): number {
  if (rt.pendingSince == null) return 0;
  const left = EVENT_PAPER_MS - (now - rt.pendingSince);
  return Math.max(0, Math.ceil(left / 1000));
}
