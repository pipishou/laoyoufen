import { EVENTS, EVENTS_BY_ID, type EventEffect, type EventView, type GameEventDef } from "../data/events";
import { calendarMonthOf, inMonthSet } from "../data/months";
import { scriptActById } from "../data/script-days";
import { dayIndex } from "./calendar";
import { favoriteArchetypes } from "./regulars";
import { nextFloat } from "./rng";
import type { GameState } from "./state";

/**
 * 事件脚本运行时：每个抽取日开店时抽一件，挂起 pending，等玩家在 HUD 里选完再结算。
 * 所有随机都走 state.rng，保证「同种子同结局」。
 *
 * 节奏取自开罗拉面店 Player.ProEconomy（GameAssembly.dll RVA 0x406090 静态反汇编）：
 * - 固定时点抽取，不是「按概率掷骰」；
 * - 池子先按月份窗口过滤（对应开罗 economy 表的 month_），再按权重抽（ratio_ 1–30）；
 * - 开罗在子窗体压栈时整个时钟不推进（GameForm.Update 的 IsTopForm 闸门），
 *   对应这里的「弹窗未处理时 advanceMinute 直接返回」。
 *
 * 偏离开罗的一处：开罗是「每天抽一次」，MVP 改成「每 7 天抽一次」。
 * 三年 1080 天 ≈ 154 个抽取点，32 条事件平均各出现 4.8 次、平均间隔 220 天，
 * 玩家记不住重复；同时每周空池概率极低（通用池平均 4.9 条可用）。这是内容量取舍，不是还原。
 */

/** 每天第几分钟抽事件。开罗在 01:00（开门前）结算，这里对应一天的起点。 */
export const EVENT_ROLL_MINUTE = 0;
/** 开档第一天不抽，避免开场教学被弹窗打断（对应开罗「开业后才解锁」的标记位）。 */
export const EVENT_START_ABS_DAY = 1;
/** 抽取间隔（天）。MVP 定为 7：每周一个叙事事件。 */
export const EVENT_ROLL_INTERVAL_DAYS = 7;
/**
 * 剧本那一幕要指的事，店里得先有余钱才来（批 Z′，解 P364）。
 *
 * 头一个月那五件「本来要等两三个月才遇到」的事（酸笋坊、老客带人、地滑、别家开张、
 * 夜市摊）放在十二幕里，是为了让新手第一天就知道「这些会发生」；但替身四种子实测
 * 营收因此掉了十一个点 —— 因为穷店被这五件提前收了一笔。所以加一道闸：
 * 现金不到这条线，这一幕指的事先不来，剧本本身照讲。
 */
export const SCRIPT_EVENT_MIN_CASH = 2000;

/** 事件日志保留条数 */
export const EVENT_LOG_LIMIT = 20;

function viewOf(state: GameState): EventView {
  return {
    cash: state.cash,
    reputation: state.reputation,
    month: state.month,
    absDay: dayIndex(state.month, state.day),
    // 只算真熟客（喂对味累计够的），不是「来过的原型数」——访客记录人手一条，旧口径恒等于 24
    regularCount: favoriteArchetypes(state).length,
    seats: state.venue.seats,
    stoves: state.venue.stoves,
  };
}

/** 压迫型事件最早第几天来（批 C″：头一个月先让人活下来） */
export const PRESSURE_MIN_DAY = 30;

/** 「最便宜那条也要这么多钱」的门槛（批 C″ 的判据，见 isPressureEvent） */
export const PRESSURE_COST = 100;

/** 两条压迫型之间至少隔多少天（同一类事不会连着砸下来） */
export const PRESSURE_GAP = 21;

/**
 * 是不是「压迫型」事件（批 C″，解 P325）。
 *
 * 判据是**算**出来的，不是手写标签（手写会漏标，见 P335）：
 * 每条选项都要掏钱、且最不亏的那条也要 ¥100 以上。这种事件落在头一个月，
 * 新手只能借钱、掉口碑，等于开局劝退。
 *
 * `def.kind` 可以手动覆盖：`plain` 摘出来，`pressure` 硬标进去。
 */
export function isPressureEvent(def: GameEventDef): boolean {
  if (def.kind === "pressure") return true;
  if (def.kind === "plain") return false;
  const cash = def.choices.flatMap((c) =>
    c.effects.filter((e) => e.kind === "cash").map((e) => e.amount ?? 0),
  );
  if (cash.length === 0) return false;
  if (cash.some((a) => a >= 0)) return false;
  const cheapest = Math.max(...cash);
  return Math.abs(cheapest) >= PRESSURE_COST;
}

/** 月份窗口、冷却、一次性、门槛、自定义判据，五道都得过 */
export function eventEligible(state: GameState, def: GameEventDef, today: number): boolean {
  const seen = state.events.seen;
  if (def.once && seen.includes(def.id)) return false;
  // 开罗 economy 表的 month_ 是硬窗口：不在当月就不进池，不是「优先」。
  // 批 CA′：这里原来写 `def.season.includes(state.month)` —— 数据是 0–11、state.month 是
  // 0–35 的绝对月，两个错叠在一起，第二三年所有季节事件都进不了池。现在一律走
  // calendarMonthOf() 换成自然月（1–12）再比。
  if (!inMonthSet(def.months, calendarMonthOf(state.month))) return false;
  // 压迫型的两条线是「与」的关系：既不能早于它自己的门槛，也不能早于三十天
  if (isPressureEvent(def) && today < PRESSURE_MIN_DAY) return false;
  if (def.minDay !== undefined && today < def.minDay) return false;
  const last = state.events.lastFired[def.id];
  if (last !== undefined && today - last < def.cooldownDays) return false;
  if (def.require && !def.require(viewOf(state))) return false;
  return true;
}

/**
 * 每个游戏分钟调一次。每 EVENT_ROLL_INTERVAL_DAYS 天才掷一次，掷完当期的额度就用掉；
 * 池子为空（全在冷却/门槛没过/月份窗口不对）就空过这一期，不开概率后门。
 * 已有 pending 时不再掷，避免事件叠事件。
 */
export function tickEvents(state: GameState): void {
  const ev = state.events;
  if (ev.pending) return;
  if (state.flow.minuteOfDay !== EVENT_ROLL_MINUTE) return;

  const today = dayIndex(state.month, state.day);
  if (today < EVENT_START_ABS_DAY) return;
  /**
   * 剧本那一幕指到的事，今天就让它来（批 U′）。
   *
   * 读的是 `state.flow.actToday`（今天零点 `tickScriptAct` 记下的那一幕），
   * 不是 `scriptActOn` —— 那一幕在记下来的同时就已经标记「讲过了」，
   * 再问一次必然是 null。门槛仍照 `eventEligible` 走：权利没到、月份不对就不强塞。
   */
  const act = scriptActById(state.flow.actToday ?? "");
  if (act?.eventId) {
    const def = EVENTS_BY_ID.get(act.eventId);
    if (def && state.cash >= SCRIPT_EVENT_MIN_CASH && eventEligible(state, def, today)) {
      ev.pending = { id: def.id, absDay: today };
      const pressure = isPressureEvent(def);
      ev.lastKind = pressure ? "pressure" : "plain";
      ev.lastKindDay = today;
      if (pressure) ev.lastPressureDay = today;
      ev.rolledDay = today;
      return;
    }
  }
  if ((today - EVENT_START_ABS_DAY) % EVENT_ROLL_INTERVAL_DAYS !== 0) return;
  if (ev.rolledDay === today) return;
  ev.rolledDay = today;

  const lastPressureDay = ev.lastPressureDay ?? -9999;
  const pool = EVENTS.filter((def) => {
    if (!eventEligible(state, def, today)) return false;
    // 两条压迫型之间隔三周：按「上一次压迫型」算，不看中间插了几件普通事
    if (isPressureEvent(def) && today - lastPressureDay < PRESSURE_GAP) return false;
    return true;
  });
  if (pool.length === 0) return;

  let total = 0;
  for (const def of pool) total += def.weight;
  let roll = nextFloat(state.rng) * total;
  let picked = pool[pool.length - 1] as GameEventDef;
  for (const def of pool) {
    roll -= def.weight;
    if (roll <= 0) {
      picked = def;
      break;
    }
  }
  ev.pending = { id: picked.id, absDay: today };
  const pressure = isPressureEvent(picked);
  ev.lastKind = pressure ? "pressure" : "plain";
  ev.lastKindDay = today;
  if (pressure) ev.lastPressureDay = today;
}

function clamp(v: number, lo: number, hi: number): number {
  return v < lo ? lo : v > hi ? hi : v;
}

function applyEffect(state: GameState, effect: EventEffect): void {
  if (effect.kind === "cash") {
    state.cash += effect.amount;
    return;
  }
  if (effect.kind === "reputation") {
    state.reputation = clamp(state.reputation + effect.amount, 0, 5);
    return;
  }
  const key = effect.key;
  state.trend[key] = clamp(state.trend[key] + effect.amount, 0, 100);
}

/**
 * 玩家在 HUD 里点选一个选项后结算。返回结果文案（给飘字用）；
 * 没有 pending 或下标越界返回 null，不抛异常——HUD 重复点击不能弄坏存档。
 */
export function resolveEvent(state: GameState, choiceIndex: number): string | null {
  const pending = state.events.pending;
  if (!pending) return null;
  const def = EVENTS_BY_ID.get(pending.id);
  if (!def) {
    state.events.pending = null;
    return null;
  }
  const choice = def.choices[choiceIndex];
  if (!choice) return null;

  for (const effect of choice.effects) applyEffect(state, effect);

  const today = dayIndex(state.month, state.day);
  state.events.pending = null;
  state.events.lastFired[def.id] = today;
  state.events.count += 1;
  if (!state.events.seen.includes(def.id)) state.events.seen.push(def.id);
  state.events.log.unshift({ day: today, title: def.title, result: choice.result });
  if (state.events.log.length > EVENT_LOG_LIMIT) {
    state.events.log.length = EVENT_LOG_LIMIT;
  }
  return choice.result;
}

/**
 * 玩家点关闭叉 / 按 Esc：这次事件**不理会**（批 MB15′，解 P843）。
 *
 * 语义（主窗已拍板，别自己改）：关闭 = 作废 —— 不结算、不扣钱、不给好处，
 * 只是这一件就这么过去了。所以：
 *   - **不写** `lastFired`（没结算就不算打过这一件，冷却语义不动）；
 *   - **不** `count += 1`（count 是「结算次数」）；
 *   - **不** `seen.push`（seen 是「见过」，见没见是另一套语义，本批不碰）。
 *
 * 但 `pending` 必须清掉：`main.ts` 的 `onMinute` 与 `clock.ts` 的 `tickMinute`
 * 都因为 `events.pending` 存在而停表（`dayflow.test.ts` 钉着这条），
 * 只把弹窗 `hidden = true` 会让弹窗消失、时间也不动 —— 玩家被冻死。
 *
 * 返回是否真的处理了一件：没有 pending 时返回 false 且一个字段都不改，
 * 与 `resolveEvent` 同一条规矩（重复点击 / 连按 Esc 不能弄坏存档）。
 */
export function dismissEvent(state: GameState): boolean {
  const pending = state.events.pending;
  if (!pending) return false;
  const def = EVENTS_BY_ID.get(pending.id);
  state.events.pending = null;
  // 与 resolveEvent 的兜底一致：查不到 def 也要把 pending 清掉，否则时钟永远停着。
  if (!def) return true;
  const today = dayIndex(state.month, state.day);
  state.events.log.unshift({ day: today, title: def.title, result: "没理会，街上的人散了" });
  if (state.events.log.length > EVENT_LOG_LIMIT) {
    state.events.log.length = EVENT_LOG_LIMIT;
  }
  return true;
}
