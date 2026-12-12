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

/**
 * 批 MB28′（解 P1005）：日志裁断时把「更早的丢了多少条」记下来。
 *
 * 账本段尾要写「更早的 N 条没记」，这个 N 只能由 sim 记 —— 界面看不到被裁掉的东西，
 * 估算就是假数字。字段是**可选**的：老档没有就按 0 算（`eventLogDropped` 里兜住），
 * 所以不升存档版本号，也不在 `state.ts` 的 `EventRuntime` 上加必填字段
 * （那是别的窗的地盘），这里用交叉类型读写。
 */
type EventRuntimeWithDropped = GameState["events"] & {
  logDropped?: number;
  logDroppedFirstDay?: number;
  logDroppedLastDay?: number;
  logDroppedLegacy?: boolean;
};

/** 累计被裁掉的日志条数（界面只认这个出口；老档 / 脏值一律 0） */
export function eventLogDropped(state: GameState): number {
  const raw = (state.events as EventRuntimeWithDropped | undefined)?.logDropped;
  if (typeof raw !== "number" || !Number.isFinite(raw) || raw <= 0) return 0;
  return Math.floor(raw);
}

/**
 * 丢条发生在哪一段时间（绝对日，批 MB30′ 解 P1015）。
 *
 * 返回 `null` 表示「条数有、日期没记」：老档、或手改档里日期坏了。界面据此
 * 只说条数，不编日期——编一个出来比不说更糟（玩家会拿它对照自己的记忆）。
 */
export function eventLogDroppedSpan(state: GameState): { first: number; last: number } | null {
  const ev = state.events as EventRuntimeWithDropped | undefined;
  const first = ev?.logDroppedFirstDay;
  const last = ev?.logDroppedLastDay;
  if (typeof first !== "number" || !Number.isFinite(first) || first < 0) return null;
  if (typeof last !== "number" || !Number.isFinite(last) || last < first) return null;
  if (eventLogDropped(state) <= 0) return null;
  return { first: Math.floor(first), last: Math.floor(last) };
}

/**
 * 这份档「丢没丢过根本不知道」（批 MB30′ 解 P1016）。
 *
 * 只在一种情形为真：存档比记账功能更早（没有 `logDropped` 那一格），而日志又已经顶格。
 * 这时无论裁断有没有发生，界面都不许说「没丢过」——只能说「丢了多少条没记」。
 */
export function eventLogDroppedUnknown(state: GameState): boolean {
  const ev = state.events as EventRuntimeWithDropped | undefined;
  if (!ev || ev.logDroppedLegacy !== true) return false;
  // 一旦 sim 重新记账（哪怕只丢了一条），就不该再走这句：有数就报数。
  return eventLogDropped(state) <= 0;
}

/**
 * 日志超上限就裁到上限，并把这一批丢掉的条数**累加**进 `logDropped`。
 *
 * 为什么累加而不是记「最后一批」：账本那句「更早的 N 条没记」说的是**总共**丢了多少，
 * 玩家看的是历史总量；只记最后一批的话，第二次裁断会把第一次的数盖掉。
 *
 * 批 MB30′（解 P1015）另记**首末两天**：条数说得清、时间说不清，玩家没法判断
 * 「更早」指的是开局那阵子还是昨天。今天是 sim 自己知道的，顺手写下；只记第一次
 * （`first` 有了就不再动）与最近一次（每次覆盖）。
 */
function trimEventLog(state: GameState, log: GameState["events"]["log"]): void {
  if (!Array.isArray(log) || log.length <= EVENT_LOG_LIMIT) return;
  const over = log.length - EVENT_LOG_LIMIT;
  const ev = state.events as EventRuntimeWithDropped;
  ev.logDropped = eventLogDropped(state) + over;
  const today = dayIndex(state.month, state.day);
  if (typeof ev.logDroppedFirstDay !== "number" || !Number.isFinite(ev.logDroppedFirstDay)) {
    ev.logDroppedFirstDay = today;
  }
  ev.logDroppedLastDay = today;
  // 自己开始记账了，「丢没丢过不知道」这句就不成立了
  delete ev.logDroppedLegacy;
  log.length = EVENT_LOG_LIMIT;
}

/**
 * 后续事件队列最多挂几件（批 MB20′，解 P893）。
 *
 * 上限不是技术限制，是节奏：攒成一串就成了待办清单，玩家会开始「刷」它。
 * 十二件够走一个季度，再多说明数据里挂得太密了。
 */
export const EVENT_QUEUE_LIMIT = 12;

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
/**
 * 把排到今天（或更早）的那条后续事件弹出来（批 MB20′，解 P893）。弹了就 true。
 *
 * 只看「排期到了没有」，不看冷却、不看七日周期、不看权重 —— 那些是随机掷的规矩，
 * 后续事件是上一件结算时约好的账，到日子就该出现。
 */
function fireQueuedEvent(state: GameState, today: number): boolean {
  const ev = state.events;
  const idx = ev.queue.findIndex((q) => q.day <= today);
  if (idx < 0) return false;
  const entry = ev.queue[idx]!;
  const def = EVENTS_BY_ID.get(entry.id);
  if (!def) {
    // 数据里查不到（改过名 / 删了）：这条排期作废，别把队头堵死
    ev.queue.splice(idx, 1);
    return false;
  }
  ev.pending = { id: def.id, absDay: today };
  const pressure = isPressureEvent(def);
  ev.lastKind = pressure ? "pressure" : "plain";
  ev.lastKindDay = today;
  if (pressure) ev.lastPressureDay = today;
  // 这一天的「抽事件」额度就算用掉了：同一天不再掷别的（队列优先于随机）
  ev.rolledDay = today;
  return true;
}

/**
 * 取当前弹窗那条的 id。包成函数是为了躲开 tickEvents 里 `!ev.pending` 造成的类型收窄
 * （弹队列之前它已经被收成 null 了，函数调用处会重新按声明类型读）。
 */
function pendingIdOf(state: GameState): string {
  return state.events.pending?.id ?? "";
}

/**
 * 让位记一笔（批 MB21′，解 P914）。
 *
 * 同一天既排了后续、又该轮到剧本那一幕时，队列优先（fireQueuedEvent 先弹），剧本幕就被挤掉了。
 * 不记一笔的话「谁让位给谁」查不出来。写的还是已有的 `state.events.log`，不新增存档字段；
 * 同一天只记一条，免得一条后续连挤两天把日志刷满。
 */
function logYield(state: GameState, today: number, actTitle: string, queuedTitle: string): void {
  const log = state.events.log;
  if (!Array.isArray(log)) return;
  if (log.some((row) => row.day === today && row.title === "让位")) return;
  log.unshift({
    day: today,
    title: "让位",
    result: `今天剧本幕《${actTitle}》让位给后续《${queuedTitle}》`,
  });
  trimEventLog(state, log);
}

export function tickEvents(state: GameState): void {
  const ev = state.events;
  const today = dayIndex(state.month, state.day);
  /**
   * 后续事件排在 `if (ev.pending) return` 之前（批 MB20′，解 P893）。
   *
   * 那条早退是给**掷骰**用的（弹窗没处理完不许再掷）；队列这一条不是掷出来的，
   * 是上一次结算时已经写进账的，所以先看它。当前弹窗仍然要处理完（pending 为空才弹），
   * 同一天也只弹一条 —— 剩下的排到明天，不叠窗。
   */
  if (!ev.pending && state.flow.minuteOfDay === EVENT_ROLL_MINUTE && today >= EVENT_START_ABS_DAY) {
    // 先问一句「剧本那一幕今天本来会来吗」——队列弹出去以后就问不出来了（批 MB21′，解 P914）。
    // eventEligible 只读不写，所以放在弹队列之前不影响任何随机结果。
    const actNow = scriptActById(state.flow.actToday ?? "");
    const actDefNow = actNow?.eventId ? EVENTS_BY_ID.get(actNow.eventId) : undefined;
    const actWouldCome =
      !!actNow && !!actDefNow && state.cash >= SCRIPT_EVENT_MIN_CASH && eventEligible(state, actDefNow, today);
    if (fireQueuedEvent(state, today)) {
      const firedId = pendingIdOf(state);
      if (actWouldCome && actNow && actDefNow && firedId && firedId !== actDefNow.id) {
        const queuedTitle = EVENTS_BY_ID.get(firedId)?.title ?? firedId;
        logYield(state, today, actNow.title, queuedTitle);
      }
      return;
    }
  }
  if (ev.pending) return;
  if (state.flow.minuteOfDay !== EVENT_ROLL_MINUTE) return;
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
    // 后续事件只从队列来（批 MB20′，解 P893）：不进随机池，否则等于多了一批没人约的事件
    if (def.followUpOnly) return false;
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
  trimEventLog(state, state.events.log);
  // 这一件要是从队列里来的，出队（没理会那条路在 dismissEvent 里同样出队）
  state.events.queue = state.events.queue.filter((q) => q.id !== def.id);
  /**
   * 留下后续（批 MB20′，解 P893）：约好「几天后再来那件事」。
   *
   * 为什么不新开存档版本号：队列只是 EventRuntime 上多一格数组，老档读进来补个空
   * 就跟新档一样。排期存的是**绝对日**，读档、翻月、换区都不会算错。
   */
  const fu = def.followUp;
  if (fu) {
    const at = today + Math.max(1, Math.floor(fu.days));
    state.events.queue.push(fu.note ? { day: at, id: fu.id, note: fu.note } : { day: at, id: fu.id });
    if (state.events.queue.length > EVENT_QUEUE_LIMIT) {
      state.events.queue.splice(0, state.events.queue.length - EVENT_QUEUE_LIMIT);
    }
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
  // 从队列来的那条：没理会也要从队里出掉，否则它明天又在队头等着（批 MB20′，解 P893）
  state.events.queue = state.events.queue.filter((q) => q.id !== pending.id);
  // 与 resolveEvent 的兜底一致：查不到 def 也要把 pending 清掉，否则时钟永远停着。
  if (!def) return true;
  const today = dayIndex(state.month, state.day);
  state.events.log.unshift({ day: today, title: def.title, result: "没理会，街上的人散了" });
  trimEventLog(state, state.events.log);
  return true;
}
