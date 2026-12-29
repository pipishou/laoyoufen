import { CARDS, cardAvailable, cardLockText, pickCards } from "../flow/cards";
import type { CardKind } from "../flow/cards";
import type { CardId } from "../flow/types";
import type { GameState } from "../sim/state";

/**
 * MB104′（P1445）· classic 的「今日牌」只读视图。
 *
 * 本文件只做一件事：把 V5 流水线里已经存在的纯函数（`flow/cards.ts` 的
 * `pickCards / cardAvailable / cardLockText`）原样接到 classic 的 `GameState` 上，
 * 让上层先看见「今天到底发了哪三张、每张能不能打、打不了是为什么」。
 *
 * 边界（写死在这里，别在调用方放宽）：
 * - 不改状态、不发牌、不落存档、不碰经济 —— 只读 `state`，返回新对象。
 * - 不在 classic 的日循环里造「打牌」环节：classic 的 phase 只有
 *   `setup | prep | open | closing`，没有 V5 的 act 三段；牌的 effects 只能被 V5 的
 *   `runDay` 执行，classic 没有对应入口。这里**不**承诺可点、可打。
 * - 只在营业中（`phase === "open"`）出数：这就是 classic 的「今日营业牌」窗口。
 *   其余相位（setup / prep / closing / 已收摊 / 日结单未收）一律返回空 + 一句原因，
 *   不拿 `pickCards` 的兜底牌（例如「照常开门」）冒充今天有牌可看。
 */

/** 一张「今日牌」的只读快照：牌面 + 今天是否可执行 + 不可执行时的玩家话。 */
export interface ClassicTodayCard {
  readonly id: CardId;
  readonly name: string;
  readonly stake: string;
  /** 与 `flow/cards.ts` 的 `cardAvailable(state, id)` 同源（= effects(state) !== null）。 */
  readonly available: boolean;
  /** 与 `flow/cards.ts` 的 `cardLockText(state, id)` 同源；可执行时为空串。 */
  readonly lockText: string;
}

/** classic 今日牌的只读结果。`ok=false` 时 `cards` 为空、`reason` 说明为什么不出数。 */
export interface ClassicTodayCards {
  readonly source: "pickCards";
  readonly ok: boolean;
  readonly reason: string;
  readonly cards: readonly ClassicTodayCard[];
}

/**
 * 牌库一览的一行：12 张牌各自今天能不能打、打不了是为什么。
 * 这是 `pixelV5DeckRows`（`ui/pixelV5.ts:187`）的轻量等价物 —— 不 import 画布美术，
 * 给「牌库一览 / 为什么打不了」这类只读展示用。
 */
export interface ClassicDeckRow {
  readonly id: CardId;
  readonly name: string;
  readonly kind: CardKind;
  readonly stake: string;
  readonly available: boolean;
  readonly lockText: string;
}

/** 只读：classic `GameState` → 12 张牌的可用性 + 锁定原因（与源函数逐项同源）。 */
export function classicDeckRows(state: GameState): readonly ClassicDeckRow[] {
  return CARDS.map((card) => ({
    id: card.id,
    name: card.name,
    kind: card.kind,
    stake: card.stake,
    available: cardAvailable(state, card.id),
    lockText: cardLockText(state, card.id),
  }));
}

/** 只在这一个相位出数：营业中。 */
const SHOW_PHASE: GameState["phase"] = "open";

/** 为什么今天看不到牌（不猜，只按 state 的既有字段说人话）。 */
function whyNoCards(state: GameState): string {
  if (state.finished) return "这局已经收摊了";
  if (state.dayReport) return "先把今天的日结单收下";
  if (state.phase === "setup") return "还没开张，开档以后才有今日牌";
  if (state.phase === "prep") return "还没开门营业，今日牌只在营业中（open）可见";
  if (state.phase === "closing") return "今天已经收摊，今日牌只在营业中（open）可见";
  return "眼下看不到今日牌";
}

const EMPTY = (reason: string): ClassicTodayCards => ({
  source: "pickCards",
  ok: false,
  reason,
  cards: [],
});

/**
 * 只读：classic `GameState` → 今日牌快照。
 *
 * 纯函数：不写 `state`、不耗 rng（`pickCards` 按 `state.day` 与当日局面确定性排序，
 * 无 `Math.random`）。同 state 同结果。
 *
 * classic 下 `baseOk`（`flow/cards.ts:40-43`）的构成：
 *   `!state.finished && !state.dayReport && state.phase !== "setup"`
 * `phase === "open"` 时通常成立；若 `finished` / `dayReport` 把门关上，这里先挡掉并给原因。
 */
export function classicTodayCards(state: GameState): ClassicTodayCards {
  if (state.phase !== SHOW_PHASE) return EMPTY(whyNoCards(state));
  if (state.finished || state.dayReport) return EMPTY(whyNoCards(state));

  const picked = pickCards(state);
  const cards: ClassicTodayCard[] = picked.map((card) => ({
    id: card.id,
    name: card.name,
    stake: card.stake,
    available: cardAvailable(state, card.id),
    lockText: cardLockText(state, card.id),
  }));
  if (cards.length === 0) return EMPTY("今天一张牌也发不出来");
  return { source: "pickCards", ok: true, reason: "", cards };
}
