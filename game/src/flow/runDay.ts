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

/** 一分钟真实采样：由 tickMinute 后的 state 读数，绝不由最终事实倒推时间。 */
export interface BeatSample {
  atMin: number;
  served: number;
  revenue: number;
  lost: number;
  satCount: number;
  lastSat: number;
  newRegulars: number;
  frenzyCount: number;
}

/** 只把最后一刻前能看满一阵子的节拍交给 running；太靠后的只留在日账，不放飘字。 */
const LIVE_BEAT_MAX = 102;
const SERVE_STEPS = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 120, 150, 200];
const REVENUE_STEPS = [10, 50, 100, 200, 300, 400, 500, 700, 1000, 1500, 2000, 3000];
const PRAISE_STEPS = [1, 5, 15, 30, 50, 100];
const REGULAR_STEPS = [1, 5, 10, 20, 30, 50];
const KIND_PRIORITY: Record<Beat["kind"], number> = {
  fire: 11,
  frenzy: 10,
  combo: 9,
  praise: 8,
  milestone: 7,
  event: 7,
  revenue: 6,
  regular: 5,
  serve: 4,
  bills: 3,
};

/**
 * 按逐分钟真实发生的事铺爽点：只读采样、不改 state、顺序稳定。
 * 外层再用四个真实采样时刻补骨架，保证差点少的日子也有≥3个、空档不超60营业分钟。
 */
export function buildBeats(
  report: DailyFacts,
  samples: BeatSample[] = [],
  eventMarks: Array<{ atMin: number; title: string }> = [],
  fireLabels: string[] = [],
): Beat[] {
  const all: Beat[] = [
    { atMin: 1, kind: "serve", text: `${report.topDish}下锅了，灶火正旺。` },
  ];
  fireLabels.forEach((label, i) => {
    all.push({ atMin: 3 + i * 5, kind: "fire", text: label });
  });
  let prevServed = 0;
  let prevRevenue = 0;
  let prevLost = 0;
  let prevSatCount = 0;
  let prevRegulars = 0;
  let prevFrenzy = 0;
  let streak = 0;
  for (const s of samples) {
    if (s.atMin < 1 || s.atMin > LIVE_BEAT_MAX) continue;
    const deltaServed = s.served - prevServed;
    if (s.lost > prevLost) streak = 0;
    if (deltaServed > 0) {
      streak += 1;
      if (prevServed === 0) {
        all.push({ atMin: s.atMin, kind: "serve", text: `第一碗${report.topDish}端出去了。` });
      }
      for (const step of SERVE_STEPS) {
        if (prevServed < step && s.served >= step) {
          all.push({ atMin: s.atMin, kind: "milestone", text: `第${cnNumber(step)}碗端出去了。` });
        }
      }
      if (streak === 3) all.push({ atMin: s.atMin, kind: "combo", text: "出餐三连，手都没停过！" });
      if (streak === 5) all.push({ atMin: s.atMin, kind: "combo", text: "出餐五连，镬气追上来了！" });
    } else if (deltaServed <= 0) streak = 0;
    for (const step of REVENUE_STEPS) {
      if (prevRevenue < step && s.revenue >= step) {
        all.push({ atMin: s.atMin, kind: "revenue", text: `进账跨过${cnNumber(step)}元，锅气没白费。` });
      }
    }
    if (s.lastSat >= 60) {
      for (const step of PRAISE_STEPS) {
        if (prevSatCount < step && s.satCount >= step) {
          all.push({ atMin: s.atMin, kind: "praise", text: "客人夸今天的味道够劲。" });
        }
      }
    }
    for (const step of REGULAR_STEPS) {
      if (prevRegulars < step && s.newRegulars >= step) {
        all.push({ atMin: s.atMin, kind: "regular", text: "有新面孔记住这家店了。" });
      }
    }
    if (s.frenzyCount > prevFrenzy) {
      all.push({ atMin: s.atMin, kind: "frenzy", text: `热卖开锅了，${report.topDish}香到巷口！` });
    }
    prevServed = Math.max(prevServed, s.served);
    prevRevenue = Math.max(prevRevenue, s.revenue);
    prevLost = Math.max(prevLost, s.lost);
    prevSatCount = Math.max(prevSatCount, s.satCount);
    prevRegulars = Math.max(prevRegulars, s.newRegulars);
    prevFrenzy = Math.max(prevFrenzy, s.frenzyCount);
  }
  for (const mark of eventMarks) {
    if (mark.atMin >= 1 && mark.atMin <= LIVE_BEAT_MAX) {
      all.push({ atMin: mark.atMin, kind: "event", text: `遇上${mark.title}，阿莫按老规矩办妥了。` });
    }
  }
  // 同分钟只留最想让人看见的一条；同优先级保持生成顺序。
  const byMinute = new Map<number, { beat: Beat; weight: number }>();
  for (const beat of all) {
    const weight = KIND_PRIORITY[beat.kind] ?? 0;
    const old = byMinute.get(beat.atMin);
    if (!old || weight > old.weight) byMinute.set(beat.atMin, { beat, weight });
  }
  // 四个骨架时刻取自某分钟真实已卖碗数，空格由真实运行态兜底。
  const skeletonMinutes = [1, 35, 70, 100];
  for (const at of skeletonMinutes) {
    if ([...byMinute.keys()].some((m) => Math.abs(m - at) <= 12)) continue;
    const sample = samples.filter((s) => s.atMin <= at && s.atMin >= 1).slice(-1)[0];
    const served = sample?.served ?? 0;
    const text = served > 0 ? `已卖出${cnNumber(served)}碗，灶火正旺。` : "灶上汤滚着，守好这一锅老汤。";
    byMinute.set(at, { beat: { atMin: at, kind: "serve", text }, weight: KIND_PRIORITY.serve });
  }
  return [...byMinute.values()].map((x) => x.beat).sort((a, b) => a.atMin - b.atMin || a.kind.localeCompare(b.kind));
}

/**
 * 自动把一天从 prep 推到日结，再确认日结回到次日 prep。
 * 不改传入的 state；牌只在副本上生效。事件停表时选第一项继续，记录其真实标题。
 */
export interface DayEngine {
  readonly state: GameState;
  readonly minutes: number;
  readonly done: boolean;
  tick(): boolean;
  finish(): RunDayResult;
}

/** runDay 与 liveDay 共用的唯一分钟推进/收尾实现。调用方只拿到副本。 */
export function createDayEngine(
  state: GameState,
  planId: CardId,
  opts?: { maxMinutes?: number; fireUsed?: number; fireMax?: number },
): DayEngine {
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
  let done = false;
  let result: RunDayResult | null = null;
  const eventTitles: string[] = [];
  const eventMarks: Array<{ atMin: number; title: string }> = [];
  const samples: BeatSample[] = [];
  const knownRegulars = new Set(beforeKeys);
  let newRegularCount = 0;
  const tick = (): boolean => {
    if (done || work.dayReport) {
      done = true;
      return false;
    }
    if (minutes >= maxMinutes) throw new Error(`runDay 超过 ${maxMinutes} 分钟上限`);
    const pending = work.events.pending;
    if (pending) {
      const title = EVENTS_BY_ID.get(pending.id)?.title ?? pending.id;
      const resolved = resolveEvent(work, 0);
      if (resolved === null) throw new Error(`事件无法自动处理：${pending.id}`);
      eventTitles.push(title);
      eventMarks.push({ atMin: Math.max(1, minutes), title });
      return !done;
    }
    if (!tickMinute(work)) {
      if (work.dayReport) {
        done = true;
        return false;
      }
      if (work.events.pending) return true;
      throw new Error(`时间没有向前走：phase=${work.phase}`);
    }
    minutes += 1;
    if (work.dayReport) {
      done = true;
      return false;
    }
    for (const key of Object.keys(work.regulars)) {
      if (!knownRegulars.has(key)) {
        knownRegulars.add(key);
        newRegularCount += 1;
      }
    }
    samples.push({
      atMin: minutes,
      served: work.flow.servedToday,
      revenue: work.flow.revenueToday,
      lost: work.flow.lostToday,
      satCount: work.flow.satCountToday,
      lastSat: work.flow.lastSatisfaction,
      newRegulars: newRegularCount,
      frenzyCount: work.frenzy.count,
    });
    return true;
  };

  const buildResult = (): RunDayResult => {
    if (result) return result;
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
    result = { state: work, beats: buildBeats(facts, samples, eventMarks, fireLabels), report: facts, firesApplied, fireLabels };
    return result;
  };

  return {
    get state() { return work; },
    get minutes() { return minutes; },
    get done() { return done; },
    tick,
    finish: () => {
      while (!done) tick();
      return buildResult();
    },
  };
}

export function runDay(
  state: GameState,
  planId: CardId,
  opts?: { maxMinutes?: number; fireUsed?: number; fireMax?: number },
): RunDayResult {
  const engine = createDayEngine(state, planId, opts);
  while (!engine.done) engine.tick();
  return engine.finish();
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
