import { EVENTS_BY_ID } from "../data/events";
import { resolveEvent } from "../sim/events";
import { frenzyManualCheck, frenzyManualStart, shiftCheck, shiftStart } from "../sim/frenzy";
import { marketById } from "../sim/market";
import { dishNameOfItem, scoreOf } from "../sim/dish";
import { buyInvest } from "../sim/invest";
import { selectDish, syncEditing } from "../sim/menu";
import { openSignature } from "../sim/signature";
import { ackDayReport, openShop, settleMonthOnce, tickMinute, type GameState } from "../sim/state";
import { cardAvailable, cardById, type PlanAction } from "./cards";
import { cnNumber } from "./template";
import type { Beat, CardId, DailyFacts, RunDayResult } from "./types";

export class CardUnavailableError extends Error {
  constructor(id: CardId) {
    super(`今天的牌不能打：${id}`);
    this.name = "CardUnavailableError";
  }
}

/**
 * 把牌吐出来的动作逐个落到 sim 既有导出上。
 * 不改任何数值规则：invest / 滑杆 / 浇头 / 价格 / shift / 招牌 / 热卖 全是 sim 现成的口。
 * 有一动没落成（sim 拒了）就整张牌按「不能打」报，不吞掉半张牌。
 */
function applyActions(state: GameState, actions: PlanAction[], planId: CardId): void {
  for (const action of actions) {
    if (action.kind === "invest") {
      const r = buyInvest(state, action.investId);
      if (!r.ok) throw new CardUnavailableError(planId);
    } else if (action.kind === "soup") {
      state.recipe.soup[action.index] = action.value;
      syncEditing(state);
    } else if (action.kind === "topping") {
      if (!state.recipe.toppings.includes(action.toppingId)) state.recipe.toppings.push(action.toppingId);
      syncEditing(state);
    } else if (action.kind === "price") {
      const r = selectDish(state, action.menuIndex);
      if (!r.ok) throw new CardUnavailableError(planId);
      state.price = action.price;
      syncEditing(state);
    } else if (action.kind === "shift") {
      const r = shiftStart(state, action.shift);
      if (!r.started) throw new CardUnavailableError(planId);
    } else if (action.kind === "signature") {
      const r = openSignature(state, action.signatureId);
      if (!r.ok) throw new CardUnavailableError(planId);
    } else if (action.kind === "frenzy") {
      const r = frenzyManualStart(state);
      if (!r.started) throw new CardUnavailableError(planId);
    }
  }
}

function topDishOf(state: GameState, sold: Record<string, number> | undefined): string {
  let bestId = "";
  let bestCount = 0;
  for (const [id, count] of Object.entries(sold ?? {})) {
    if (count > bestCount) {
      bestId = id;
      bestCount = count;
    }
  }
  const item = state.menu.find((m) => String(m.id) === bestId) ?? state.menu.find((m) => m.on) ?? state.menu[0];
  return item ? dishNameOfItem(state, item) : "老友粉";
}

function lossLine(lostQueue: number, lostPrice: number, lostWait: number, lost: number): string {
  const rows: Array<[number, string]> = [
    [lostQueue, "今天排队的人多，有几位没等到"],
    [lostPrice, "今天有客人嫌价高走了"],
    [lostWait, "今天有客人等不及走了"],
  ];
  rows.sort((a, b) => b[0] - a[0]);
  if (rows[0] && rows[0][0] > 0) return rows[0][1];
  return lost > 0 ? "今天也走失了一些客人" : "";
}

function buildMemory(state: GameState): string[] {
  return state.days.slice(-7).map((r) => {
    const who = r.served > 0 ? `卖出${cnNumber(r.served)}碗` : "没卖出碗";
    return `第${cnNumber(r.day)}天${who}，进账${cnNumber(r.revenue)}元`;
  });
}

function buildBeats(report: DailyFacts): Beat[] {
  const beats: Beat[] = [];
  const n = Math.min(5, Math.max(0, report.served));
  for (let i = 0; i < n; i += 1) {
    beats.push({
      atMin: 8 + i * 19,
      kind: "serve",
      text: `一碗${report.topDish}端出去了`,
    });
  }
  if (report.score >= 70) beats.push({ atMin: 42, kind: "praise", text: "客人夸今天的味道够劲" });
  if (report.newRegulars > 0) beats.push({ atMin: 64, kind: "combo", text: "有张新面孔记住了这家店" });
  if (report.served >= 10) beats.push({ atMin: 78, kind: "milestone", text: `今天已经卖出${cnNumber(report.served)}碗` });
  for (const title of report.events.slice(0, 1)) {
    beats.push({ atMin: 54, kind: "combo", text: `今天遇上一桩事：${title}` });
  }
  beats.push({ atMin: 116, kind: "bills", text: `收市点账：进账${cnNumber(report.revenue)}元` });
  return beats.sort((a, b) => a.atMin - b.atMin);
}

/**
 * 自动把一天从 prep 推到日结，再确认日结回到次日 prep。
 * 不改传入的 state；牌只在副本上生效。事件停表时选第一项继续，记录其真实标题。
 */
export function runDay(
  state: GameState,
  planId: CardId,
  opts?: { maxMinutes?: number; fireUsed?: number; fireMax?: number },
): RunDayResult {
  const plan = cardById(planId);
  if (!plan || !cardAvailable(state, planId)) throw new CardUnavailableError(planId);
  const maxMinutes = opts?.maxMinutes ?? 24 * 60;
  if (!Number.isFinite(maxMinutes) || maxMinutes <= 0) throw new Error("maxMinutes 必须是正数");

  const before = structuredClone(state);
  const beforeKeys = new Set(Object.keys(before.regulars));
  let work = structuredClone(state);
  const actions = plan.effects(work);
  if (!actions) throw new CardUnavailableError(planId);
  applyActions(work, actions, planId);
  if (work.phase === "prep") {
    if (!openShop(work)) throw new Error("今天没能开门");
  }
  // 批 MB85′：可选次数按三臂给（A=0 / B=2 / C=3）；不传 fireMax 时保持旧的 2 次上限。
  const fireMaxRaw = opts?.fireMax;
  const fireMax = Number.isFinite(fireMaxRaw) ? Math.max(0, Math.min(3, Math.floor(fireMaxRaw as number))) : 2;
  const wantFire = Math.min(fireMax, Math.max(0, Math.floor(Number.isFinite(opts?.fireUsed) ? opts!.fireUsed! : 0)));
  let firesApplied = 0;
  const fireLabels: string[] = [];
  let firing = work;
  for (let i = 0; i < wantFire; i += 1) {
    const fired = fireOnce(firing, firesApplied, fireMax);
    if (!fired.used) break;
    firing = fired.state;
    firesApplied += 1;
    fireLabels.push(fired.label);
  }
  work = firing;

  let minutes = 0;
  const eventTitles: string[] = [];
  while (!work.dayReport) {
    if (minutes >= maxMinutes) throw new Error(`runDay 超过 ${maxMinutes} 分钟上限`);
    const pending = work.events.pending;
    if (pending) {
      const title = EVENTS_BY_ID.get(pending.id)?.title ?? pending.id;
      const result = resolveEvent(work, 0);
      if (result === null) throw new Error(`事件无法自动处理：${pending.id}`);
      eventTitles.push(title);
      continue;
    }
    if (!tickMinute(work)) {
      if (work.dayReport) break;
      if (work.events.pending) continue;
      throw new Error(`时间没有向前走：phase=${work.phase}`);
    }
    minutes += 1;
  }

  const report = work.dayReport;
  if (!report) throw new Error("没有日结单");
  let newRegulars = 0;
  for (const key of Object.keys(work.regulars)) if (!beforeKeys.has(key)) newRegulars += 1;
  const facts: DailyFacts = {
    day: before.day,
    weather: report.marketId ? marketById(report.marketId)?.name ?? "平常天" : "平常天",
    phase: work.phase,
    served: report.served,
    revenue: report.revenue,
    cost: 0,
    cash: report.cash,
    cashDelta: Math.round(report.cash - before.cash),
    score: Math.round(scoreOf(work).total),
    topDish: topDishOf(work, report.menuSold),
    newRegulars,
    lostMain: lossLine(report.lostQueue ?? 0, report.lostPrice ?? 0, report.lostWait ?? 0, report.lost),
    events: eventTitles,
    memory: [],
    settledMonth: false,
    notices: [],
  };

  if (!ackDayReport(work)) throw new Error("日结单没有收掉");
  const crossedMonth = before.month !== work.month || (!before.finished && work.finished);
  const lateSettle = crossedMonth ? settleMonthOnce(work) : null;
  facts.settledMonth = crossedMonth || lateSettle !== null;
  if (lateSettle) facts.notices.push(`补记月结：净额${cnNumber(lateSettle.net)}元`);
  if (facts.settledMonth && typeof report.settleNet === "number") {
    facts.notices.push(`月结落库：净额${cnNumber(report.settleNet)}元`);
  }
  facts.memory = buildMemory(work);
  facts.phase = work.phase;
  facts.cash = work.cash;
  return { state: work, beats: buildBeats(facts), report: facts, firesApplied, fireLabels };
}

export interface FireResult {
  state: GameState;
  used: boolean;
  label: string;
}

/** 一天可选次数由三臂定（默认 2 次）；没有可做的动作时不消耗次数。 */
export function fireOnce(state: GameState, fireUsed: number, fireMax = 2): FireResult {
  const cap = Number.isFinite(fireMax) ? Math.max(0, Math.min(3, Math.floor(fireMax))) : 2;
  if (!Number.isFinite(fireUsed) || fireUsed < 0 || fireUsed >= cap) {
    const word = cap >= 3 ? `${cnNumber(cap)}次` : "两次";
    return { state, used: false, label: `今天的火已经添够${word}` };
  }
  const work = structuredClone(state);
  if (frenzyManualCheck(work).ok) {
    const r = frenzyManualStart(work);
    if (r.started) return { state: work, used: true, label: "手动热卖，招呼门口客人" };
  }
  if (shiftCheck(work, "serve").ok) {
    const r = shiftStart(work, "serve");
    if (r.started) return { state: work, used: true, label: "亲自站到灶前端碗" };
  }
  if (shiftCheck(work, "pull").ok) {
    const r = shiftStart(work, "pull");
    if (r.started) return { state: work, used: true, label: `招呼熟客，先花${cnNumber(r.paidYuan)}元` };
  }
  return { state, used: false, label: "眼下没有能添的那把火" };
}
