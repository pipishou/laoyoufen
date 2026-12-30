/**
 * MB104′（P1432 · S1）· classic 工作台只读视图模型。
 *
 * 本文件只做一件事：吃一份 `GameState`，吐出一份「不碰 DOM / canvas / window」的
 * 结构化数据，供后面的 S2（DOM 先吃适配器）与 S3（单屏画布试点）绑定。
 *
 * 边界（与 `ui/classicCards.ts` 同一套纪律，别在调用方放宽）：
 * - 纯函数：不改 `state`、不落存档、不碰 rng、不读系统时间；同一份 state 两次调用深度相等。
 * - 不新增 state 字段；数字全部取自现有 `GameState` 或已有 sim 只读函数，口径与
 *   `ui/hud.ts` 现有渲染同源（现金/评价/客流/日期、候餐行、灶前步骤、热卖按钮、浇头）。
 * - 对残缺状态（`{} as GameState` / 老档缺可选字段）不抛错：缺字段退化为 0 / 空串 / 空数组，
 *   不用 V6 样张里的假数字补位。
 * - 本批（S1）不接 `hud.ts`、不改 `classic-v5.css` / `index.html`、不动 `sim/`。
 * - 「热卖」取真实 `state.frenzy`（热卖槽与手动开热卖），不是编出来的热卖菜品榜；
 *   V6 样张里的「照常营业 / 先爆香 / 捞粉」等只是视觉壳，不在本模型里伪造。
 *
 * 注意一个已踩过的坑：`sim/topping-xp.ts` 的 `toppingXpOf()` 内部会先
 * `state.ingredientXp = {}` 再读（见 `xpMap`）。所以这里**不调** `toppingXpOf`，
 * 直接读 `state.ingredientXp?.[id] ?? 0` 再交给纯函数 `levelOf` —— 否则「纯函数不改 state」
 * 在缺字段的老档上会被打破。
 */

import { ARCHETYPE_BY_ID } from "../data/customers";
import { STATION_NAMES } from "../data/equipment";
import { tierById } from "../data/guest-tier";
import { TOPPINGS } from "../data/ingredients";
import { LIKES_TOTAL } from "../sim/collection";
import { QUEUE_MAX, SERVE_MINUTES, priceTolerance } from "../sim/customer";
import { demandCapOf } from "../sim/district";
import { dishNameOf, scoreOf } from "../sim/dish";
import { equipServeMultiplier, slowestStation, stageMinutes } from "../sim/equipment";
import { favorOf } from "../sim/favor";
import { FRENZY_MANUAL_MIN, absDayOf, frenzyActive, frenzyLeftMinutes, frenzyManualCheck, shiftUsedToday } from "../sim/frenzy";
import type { FrenzyManualCheck } from "../sim/frenzy";
import { alignMarks } from "../sim/align";
import { isContestMonth, monthsToContest } from "../sim/calendar";
import { MAX_GRADE, checkGrade } from "../sim/grade";
import { tierBudgetPct } from "../sim/guest-tier";
import { favoriteArchetypes } from "../sim/regulars";
import { SHOP_CLOSE_LABEL, SHOP_OPEN_LABEL, clockOf, minutesLeft } from "../sim/shop-hours";
import type { RecipeScore } from "../sim/score";
import { bowlMinutes, serveMultiplier } from "../sim/staff";
import type { GameState, Phase, QueueCustomer } from "../sim/state";
import { levelOf, nextStep, xpWords } from "../sim/topping-xp";
import { nextTrophies } from "../sim/trophies";
import { queueMaxOf } from "../sim/unlocks";
import { openPillText } from "./pillText";

/* ============================ 输出类型（全部只读） ============================ */

export type ClassicTrendKey = "sourBamboo" | "douchi" | "porkOffal" | "broth";
/** 热潮档位：≥60 hot、≥40 warm、其余 calm（与 hud.ts 的 trendClass 同阈值，空档给 "calm" 而不是 ""）。 */
export type ClassicTrendTone = "hot" | "warm" | "calm";

export interface ClassicTrendRow {
  readonly key: ClassicTrendKey;
  readonly label: string;
  readonly hint: string;
  /** 本月热潮 0..100（`state.trend[key]`） */
  readonly value: number;
  readonly pctText: string;
  readonly tone: ClassicTrendTone;
  /** 旧 HUD 的 trendClass(v)：≥60 "hot"、≥40 "warm"、其余 ""（tone 仍是 "calm"） */
  readonly className: string;
}

export interface ClassicTopbarDate {
  readonly year: number;
  readonly month: number;
  readonly day: number;
  /** prep → 06:00；closing → 打烊钟；其余 → clockOf(minuteOfDay) */
  readonly clock: string;
  /** 「第3年3月17日 09:08」式的完整句子（手机竖屏 pdate 同款） */
  readonly label: string;
}

export interface ClassicTopbarStats {
  readonly cash: number;
  readonly cashText: string;
  readonly reputation: number;
  readonly reputationStars: string;
  /** 一位小数，与 HUD `data-rep` 一致 */
  readonly reputationText: string;
  readonly gradeLevel: number;
  readonly gradeMax: number;
  readonly todayCustomers: number;
  readonly capacity: number;
  /** 今日客流占理论产能的百分比，已钳 0..100（= HUD flowbar 宽度） */
  readonly customerLoadPct: number;
  /** 常客（已认出的常客原型数，= favoriteArchetypes(state).length） */
  readonly regulars: number;
  readonly likes: number;
  readonly likesTotal: number;
  readonly likesText: string;
  readonly staffCount: number;
}

export interface ClassicTopbar {
  /** 未起名时回退「老友粉店」（与 HUD 占位一致）；shopNamed=false 时界面可加 unnamed 样式 */
  readonly shopName: string;
  readonly shopNamed: boolean;
  readonly phase: Phase;
  /**
   * MB109′（P1432）新增 sibling：营业中胶囊的文案（只读；旧字段一个不动）。
   * 与 hud.ts:2007-2011 `openPillText(clockOf(flow.minuteOfDay), minutesLeft(flow.minuteOfDay), isPortrait())` 同源；
   * 窄屏/宽屏由界面按 `isPortrait()` 选 compact / wide（VM 不读 DOM）。
   */
  readonly openPill: ClassicTopbarOpenPill;
  /** 状态本身当前月/日（旧口径，不读 dayReport） */
  readonly date: ClassicTopbarDate;
  /** 顶栏真正显示的日期：有 dayReport 时取 dayReport.month/day，否则同 date（hud.ts render 顶部的 shown 分支） */
  readonly shownDate: ClassicTopbarDate;
  /** 是否正在显示 dayReport（刚过完的那天）；dayReport 是对象即 true */
  readonly fromDayReport: boolean;
  readonly stats: ClassicTopbarStats;
  /** 今日已卖 / 流失 / 进账（`state.flow.*Today`，V6 顶栏「已卖 / 今日进账」的真实来源） */
  readonly today: {
    readonly served: number;
    readonly lost: number;
    readonly revenue: number;
    readonly revenueText: string;
  };
}

export interface ClassicTopbarOpenPill {
  /** clockOf(minuteOfDay) */
  readonly clock: string;
  /** minutesLeft(minuteOfDay) */
  readonly left: number;
  /** 横屏/桌面一句：`● 营业中 · 06:12（还剩 118 分）` */
  readonly wide: string;
  /** 竖屏两行：`● 营业中\n还剩 118 分` */
  readonly compact: string;
}

export type ClassicBarKey = "total" | "soup" | "noodle" | "charm";

export interface ClassicBar {
  readonly key: ClassicBarKey;
  readonly label: string;
  /** 0..100 分（scoreOf 原值） */
  readonly value: number;
  /** 画条用的 0..100（已钳） */
  readonly pct: number;
}

/** 今日牌：当前这碗的真实评分（`sim/dish.ts` 的 scoreOf / dishNameOf），不是样张里的 68/79/46。 */
export interface ClassicDish {
  /** state 里有 recipe 才算得出分；空 state 时 false，数字全 0 仅占位 */
  readonly ok: boolean;
  readonly name: string;
  /** 顶栏「连接口令」今日牌上的 code（`state.connectCode`） */
  readonly connectCode: string;
  readonly price: number;
  readonly priceText: string;
  readonly total: number;
  readonly grade: string;
  readonly soup: number;
  readonly noodle: number;
  readonly charm: number;
  readonly storeScore: number;
  readonly cost: number;
  readonly margin: number;
  readonly bars: readonly ClassicBar[];
  /**
   * MB109′ 新增 sibling：今日牌 econ 的 title 全文（三段时间 + 最慢一段），
   * 与 hud.ts:2424-2428 `stageMinutes(state)` / `slowestStation(state)` / `STATION_NAMES` 同式；
   * 算不出（残缺态 / 非有限数）时为空串。
   */
  readonly stationTitle: string;
}

export interface ClassicTrophyRow {
  readonly id: string;
  readonly name: string;
  readonly note: string;
  readonly earned: boolean;
  readonly cur: number;
  readonly target: number;
  /** 0..100 整数（= round(clamp01(pct)*100)） */
  readonly pct: number;
  readonly progressText: string;
  /** 「已达成」或 progressText（= HUD 左栏 achrow 的右列） */
  readonly display: string;
}

export interface ClassicGradeCheck {
  readonly current: number;
  readonly ready: boolean;
  readonly nextTitle: string;
  readonly shortCustomers: number;
  readonly shortCash: number;
}

/** hud.ts 的 gradeChip：够格且今天是评定时才喊「可评定」，否则退回比赛日历（文案/类名逐字同旧分支） */
export interface ClassicGradeChip {
  /** 旧 HUD 的 `contest` 串（不含旗子图标） */
  readonly contest: string;
  /** `grade.ready && alignMarks(state).hudGradeChip` */
  readonly canPromote: boolean;
  /** 显示文案（不含 icon）：canPromote ? `可评定「下一段」` : contest */
  readonly label: string;
  /** span 的 title 属性：canPromote 时固定提示，否则空串（旧 HUD 的日历分支无 title） */
  readonly title: string;
  /** span 的类名：canPromote ? "chip grade hot" : "chip grade" */
  readonly className: string;
}

/** 本月月报：营收/参考线/已卖/流失/工资/满意度均值/段位评定/下一目标两枚。 */
export interface ClassicMonthReport {
  readonly monthIndex: number;
  readonly revenue: number;
  readonly revenueText: string;
  readonly target: number;
  readonly targetText: string;
  /** 0..100（= min(100, revenue/max(1,target)*100)，画条用） */
  readonly progressPct: number;
  readonly progressText: string;
  readonly served: number;
  readonly lost: number;
  readonly wages: number;
  /** monthSatCount>0 时 = round(monthSatSum/monthSatCount)，否则 null（没有假数据） */
  readonly satisfactionAvg: number | null;
  readonly gradeLevel: number;
  readonly gradeMax: number;
  readonly grade: ClassicGradeCheck;
  readonly gradeChip: ClassicGradeChip;
  readonly trophies: readonly ClassicTrophyRow[];
}

export interface ClassicHot {
  readonly live: boolean;
  /** 0..100 原值 */
  readonly gauge: number;
  readonly gaugePct: number;
  readonly gaugeText: string;
  readonly leftMinutes: number;
  /** live ? 「热卖中 N 分」 : 「热卖 N%」 */
  readonly statusLabel: string;
  /** 进度条宽 0..100：live 时 100，否则 round(gauge) 钳到 100 */
  readonly barPct: number;
  /** 旧 HUD 的 style.width 原式：live ? "100%" : `${round(gauge)}%`（不钳，保留超界/负值原样） */
  readonly barWidth: string;
  /** 「开热卖」按钮的状态，全部照 frenzyManualCheck + hud.ts 的文案分支 */
  readonly manual: {
    readonly ok: boolean;
    readonly block: string;
    readonly short: number;
    readonly cooldownLeft: number;
    readonly visible: boolean;
    readonly disabled: boolean;
    readonly label: string;
    readonly title: string;
  };
  /** MB109′ 新增 sibling：今日三个主动动作已用次数（手动热卖 + 亲自端碗 serve + 招呼熟客 pull），口径同 hud.ts:2298-2301 */
  readonly actionsUsed: number;
  /** phase==="open" ? ` · 今日动作 ${actionsUsed}/3` : ""（hud.ts:2302） */
  readonly actionsTag: string;
  /** 热卖条 title 全文（live / 非 live 两分支 + actionsTag，hud.ts:2303-2305） */
  readonly tooltip: string;
}

export interface ClassicLeft {
  readonly trends: readonly ClassicTrendRow[];
  readonly dish: ClassicDish;
  readonly monthReport: ClassicMonthReport;
  readonly hot: ClassicHot;
}

export interface ClassicCustomerRow {
  readonly id: number;
  readonly name: string;
  readonly status: "waiting" | "eating";
  readonly statusLabel: string;
  /** 常客显示「常」，其余同 statusLabel */
  readonly tag: string;
  readonly regular: boolean;
  readonly tierId: string;
  readonly tierWord: string;
  readonly tierName: string;
  /** 段位/客群的一句话（`tierById(tierId).note`，旧 HUD 候餐行 title 的首段） */
  readonly tierNote: string;
  /** 这一位这一碗愿意出到多少：arch.budget × priceTolerance(score.total) × tierBudgetPct(tier) */
  readonly wallet: number;
  readonly short: boolean;
  /** short ? 「嫌贵」 : arch.note（候餐行右半句） */
  readonly detail: string;
  readonly note: string;
  readonly waited: number;
  readonly patience: number;
  readonly elapsed: number;
}

export type ClassicSatisfactionTone = "unknown" | "low" | "mid" | "ok";

/** hud.ts 的满意度条：宽与告警类照旧式（不钳、未知 -1 也落 hot），与语义 tone 分开保留 */
export interface ClassicSatisfactionMeter {
  /** value < 0 ? "0%" : `${value}%`（旧 HUD 不钳 0..100） */
  readonly width: string;
  /** value < 40 ? "hot" : value < 60 ? "warm" : ""（旧 HUD 对未知 -1 也落 hot） */
  readonly className: string;
}

export interface ClassicRight {
  readonly queue: {
    readonly waiting: number;
    readonly eating: number;
    readonly max: number;
    readonly text: string;
    readonly pct: number;
  };
  /** 店里正坐着/排着的常客（c.regular === true） */
  readonly regularsInShop: number;
  /** 已认出的常客原型数（= favoriteArchetypes(state).length，顶栏「常客」同一口径） */
  readonly knownRegulars: number;
  readonly totalInShop: number;
  readonly satisfaction: {
    readonly value: number;
    readonly known: boolean;
    readonly display: string;
    readonly pct: number;
    /** sat<0 unknown；<40 low；<60 mid；其余 ok（hud.ts 的 hot/warm/空 语义是「低分告警」，故改名） */
    readonly tone: ClassicSatisfactionTone;
  };
  /** 旧的 DOM 宽度/告警类口径（与 satisfaction.tone 的语义分开） */
  readonly satisfactionMeter: ClassicSatisfactionMeter;
  /** 在吃的排前面、候餐的排后面，最多 6 行（与 hud 候餐区同序） */
  readonly customers: readonly ClassicCustomerRow[];
  /** 候餐区空态文案（有行时为空串） */
  readonly emptyText: string;
  /** 右卡底部的一排产能胶囊（真实值） */
  readonly capacity: {
    readonly seats: number;
    readonly serveMinutes: number;
    readonly serveMinutesText: string;
    readonly stoveCapacity: number;
    readonly demandCap: number;
    readonly favor: number;
  };
  /**
   * MB109′ 新增 sibling：HUD 候餐列表的重绘 key —— 原序**全量** flow.customers 的
   * `id + status 首字 + elapsed + regular?"R":"" + tier` 拼接（与 hud.ts:2384 旧式同值）；
   * 注意它基于原始列表（含非 waiting/eating 或被过滤掉的行），不是 customers 这 6 行。
   */
  readonly customerRowsKey: string;
  /** MB109′ 新增 sibling：`flow.customers.length > 0`（hud.ts:2385 的 data-has-cust 口径，同样是原始列表） */
  readonly hasCustomers: boolean;
}

export type ClassicCookStepState = "idle" | "on" | "done";

export interface ClassicCookStep {
  readonly key: "stir" | "boil" | "simmer" | "serve";
  readonly label: string;
  readonly state: ClassicCookStepState;
}

export interface ClassicStove {
  readonly cooking: boolean;
  /** 0..1（= 1 - serveCooldown/serveInterval，clamp 后） */
  readonly progress: number;
  readonly progressPct: number;
  /** 等客落座 / 炒料·煮粉 / 合煮 / 出餐（V6 的「下一步」由它派生） */
  readonly stageLabel: string;
  /** 与 HUD cooknow 同一句（桌面/平板完整句） */
  readonly hint: string;
  /** 还要几分钟：cooking ? max(1, ceil(serveCooldown)) : 0 */
  readonly minutesLeft: number;
  /** 一碗约几分钟（= max(0.4, serveInterval ?? SERVE_MINUTES × serveMultiplier)） */
  readonly bowlMinutes: number;
  readonly bowlMinutesText: string;
  readonly stoves: number;
  readonly steps: readonly ClassicCookStep[];
}

export interface ClassicToppingRow {
  readonly id: string;
  readonly name: string;
  readonly selected: boolean;
  readonly cost: number;
  readonly price: number;
  readonly tags: readonly string[];
  readonly xp: number;
  readonly level: number;
  readonly levelText: string;
  /** 等级角标：level>0 ? String(level) : ""（= HUD chip 的 data-xp） */
  readonly badge: string;
  /** 浇头食材自己的说明（TOPPINGS[i].note ?? ""）；与顾客行的 note（原型话术）不是一回事 */
  readonly note: string;
  /** TOPPINGS[i].source?.[0] 的出处；没有出处时为 null */
  readonly source: { readonly label: string; readonly quote: string } | null;
  /** 距下一级还要几碗；满级 null（纯函数 nextStep(xp)） */
  readonly nextXp: number | null;
}

export interface ClassicToppings {
  readonly total: number;
  readonly selectedCount: number;
  readonly text: string;
  readonly items: readonly ClassicToppingRow[];
}

export interface ClassicWorkbenchVM {
  readonly topbar: ClassicTopbar;
  readonly left: ClassicLeft;
  readonly right: ClassicRight;
  readonly stove: ClassicStove;
  readonly toppings: ClassicToppings;
}

/* ============================ 小工具（全部无副作用） ============================ */

type Loose = Record<string, unknown>;

const PHASES: readonly Phase[] = ["setup", "prep", "open", "closing"];

const SHOP_FALLBACK_NAME = "老友粉店";

/** 与 hud.ts 的 TREND_ROWS 同源（键/标签/提示语逐字一致） */
const TREND_ROWS: readonly { readonly key: ClassicTrendKey; readonly label: string; readonly hint: string }[] = [
  { key: "sourBamboo", label: "酸笋", hint: "越热，爱吃酸的客人来得越勤" },
  { key: "douchi", label: "豆豉", hint: "越热，偏好咸香的客人来得越勤" },
  { key: "porkOffal", label: "猪杂", hint: "越热，要浓汤重口的客人来得越勤" },
  { key: "broth", label: "老友汤", hint: "越热，认汤底的客人来得越勤" },
];

/** 与 hud.ts 的 COOK_STAGES 同源（真实工序名，不是 V6 样张的 捞粉/加汤/下料/起锅） */
const COOK_STEPS: readonly { readonly key: ClassicCookStep["key"]; readonly label: string }[] = [
  { key: "stir", label: "炒料" },
  { key: "boil", label: "煮粉" },
  { key: "simmer", label: "合煮" },
  { key: "serve", label: "出餐" },
];

function isObj(v: unknown): v is Loose {
  return typeof v === "object" && v !== null;
}

function rec(v: unknown): Loose {
  return isObj(v) ? v : {};
}

function num(v: unknown, fallback = 0): number {
  return typeof v === "number" && Number.isFinite(v) ? v : fallback;
}

function str(v: unknown, fallback = ""): string {
  return typeof v === "string" ? v : fallback;
}

function list<T = unknown>(v: unknown): readonly T[] {
  return Array.isArray(v) ? (v as T[]) : [];
}

function clamp01(v: number): number {
  return Math.max(0, Math.min(1, v));
}

function clampPct(v: number): number {
  return Math.max(0, Math.min(100, v));
}

/** 与 hud.ts 的 formatMoney 同款（四舍五入元 + 千分位） */
function formatMoney(n: number): string {
  return `¥${Math.round(n).toLocaleString("zh-CN")}`;
}

/** 与 hud.ts 的 stars 同款 */
function stars(rep: number): string {
  const full = Math.max(0, Math.min(5, Math.round(rep)));
  return "★".repeat(full) + "☆".repeat(5 - full);
}

/** 残缺 state 上某些 sim helper 可能因缺字段抛错 —— 兜底只影响退化输入，正常存档不会用到 */
function safe<T>(fn: () => T, fallback: T): T {
  try {
    return fn();
  } catch {
    return fallback;
  }
}

function toneOfTrend(v: number): ClassicTrendTone {
  if (v >= 60) return "hot";
  if (v >= 40) return "warm";
  return "calm";
}

function makeTopbarDate(monthIndex: number, day: number, clock: string): ClassicTopbarDate {
  const year = Math.floor(monthIndex / 12) + 1;
  const month = (monthIndex % 12) + 1;
  return { year, month, day, clock, label: `第${year}年${month}月${day}日 ${clock}` };
}

/* ============================ 分区构建 ============================ */

function buildTopbar(s: Partial<GameState>): ClassicTopbar {
  const rawPhase = str(s.phase, "setup");
  const phase: Phase = (PHASES as readonly string[]).includes(rawPhase) ? (rawPhase as Phase) : "setup";

  const monthIndex = Math.max(0, Math.floor(num(s.month, 0)));
  const day = Math.max(1, Math.floor(num(s.day, 1)));
  const minuteOfDay = num(s.flow?.minuteOfDay, 0);
  const clock =
    phase === "prep" ? SHOP_OPEN_LABEL : phase === "closing" ? SHOP_CLOSE_LABEL : clockOf(minuteOfDay);
  const date = makeTopbarDate(monthIndex, day, clock);

  // 旧 HUD 的 shown 分支：打烊后 endDay 已经换日，顶栏要显示 dayReport 刚过完的那天。
  // 旧 date 口径不动（mb106 旁证它不读 dayReport），这里另给 shownDate 给 W0 接线。
  const shownRaw = isObj(s.dayReport) ? s.dayReport : null;
  const shownMonthIndex =
    shownRaw && typeof shownRaw.month === "number" && Number.isFinite(shownRaw.month)
      ? Math.max(0, Math.floor(shownRaw.month))
      : monthIndex;
  const shownDay =
    shownRaw && typeof shownRaw.day === "number" && Number.isFinite(shownRaw.day)
      ? Math.max(1, Math.floor(shownRaw.day))
      : day;
  const shownDate = shownRaw ? makeTopbarDate(shownMonthIndex, shownDay, clock) : date;

  const cash = num(s.cash, 0);
  const reputation = num(s.reputation, 0);
  const todayCustomers = num(s.todayCustomers, 0);
  const capacity = num(s.capacity, 0);
  const customerLoadPct = clampPct((todayCustomers / Math.max(1, capacity)) * 100);
  const likes = list(s.collection?.likes).length;
  const likesTotal = LIKES_TOTAL;
  const regulars = safe(() => favoriteArchetypes(s as GameState).length, 0);
  const staffCount = list(s.staff?.roster).length;
  const gradeLevel = num(s.gradeLevel, 0);
  const shopNamed = str(s.shopName).length > 0;
  const shopName = shopNamed ? (s.shopName as string) : SHOP_FALLBACK_NAME;

  const flow = rec(s.flow);
  const served = num(flow.servedToday, 0);
  const lost = num(flow.lostToday, 0);
  const revenue = num(flow.revenueToday, 0);
  // MB109′ 新增 sibling：营业中胶囊（hud.ts:2007-2011 的 openPillText 两档都给，界面按 isPortrait() 选）
  const pillClock = safe(() => clockOf(minuteOfDay), clock);
  const pillLeft = safe(() => minutesLeft(minuteOfDay), 0);
  const openPill: ClassicTopbarOpenPill = {
    clock: pillClock,
    left: pillLeft,
    wide: safe(() => openPillText(pillClock, pillLeft, false), ""),
    compact: safe(() => openPillText(pillClock, pillLeft, true), ""),
  };

  return {
    shopName,
    shopNamed,
    phase,
    openPill,
    date,
    shownDate,
    fromDayReport: shownRaw !== null,
    stats: {
      cash,
      cashText: formatMoney(cash),
      reputation,
      reputationStars: stars(reputation),
      reputationText: reputation.toFixed(1),
      gradeLevel,
      gradeMax: MAX_GRADE,
      todayCustomers,
      capacity,
      customerLoadPct,
      regulars,
      likes,
      likesTotal,
      likesText: `${likes}/${likesTotal}`,
      staffCount,
    },
    today: { served, lost, revenue, revenueText: formatMoney(revenue) },
  };
}

function buildTrends(s: Partial<GameState>): readonly ClassicTrendRow[] {
  const trend = rec(s.trend);
  return TREND_ROWS.map((row) => {
    const value = num(trend[row.key], 0);
    const tone = toneOfTrend(value);
    return {
      ...row,
      value,
      pctText: `${Math.round(value)}%`,
      tone,
      // 旧 trendClass 没有 "calm"：空档给空串（tone 仍保留 calm 给新界面用）
      className: tone === "calm" ? "" : tone,
    };
  });
}

function buildDish(s: Partial<GameState>, score: RecipeScore | null): ClassicDish {
  const price = num(s.price, score?.price ?? 0);
  const total = score?.total ?? 0;
  const soup = score?.soup ?? 0;
  const noodle = score?.noodle ?? 0;
  const charm = score?.charm ?? 0;
  // MB109′ 新增 sibling：今日牌 econ 的 title（hud.ts:2424-2428 原式；算不出给空串）
  const stationTitle = safe(() => {
    const sm = stageMinutes(s as GameState);
    const slow = slowestStation(s as GameState);
    const nums = [sm.total, sm.wok, sm.pot, sm.basket, slow.minutes];
    if (!nums.every((n) => typeof n === "number" && Number.isFinite(n))) return "";
    const slowName = STATION_NAMES[slow.station];
    if (!slowName) return "";
    return `一碗 ${sm.total.toFixed(1)} 分：炒锅 ${sm.wok.toFixed(1)} · 汤锅 ${sm.pot.toFixed(1)} · 粉篓 ${sm.basket.toFixed(1)}｜最慢是${slowName}（${slow.minutes.toFixed(1)} 分）`;
  }, "");
  const bars: readonly ClassicBar[] = [
    { key: "total", label: "味道", value: total, pct: clampPct(total) },
    { key: "soup", label: "汤", value: soup, pct: clampPct(soup) },
    { key: "noodle", label: "粉", value: noodle, pct: clampPct(noodle) },
    { key: "charm", label: "魅力", value: charm, pct: clampPct(charm) },
  ];
  return {
    ok: score !== null,
    name: score ? safe(() => dishNameOf(s as GameState), "") : "",
    connectCode: str(s.connectCode),
    price,
    priceText: formatMoney(price),
    total,
    grade: score?.grade ?? "",
    soup,
    noodle,
    charm,
    storeScore: score?.storeScore ?? 0,
    cost: score?.cost ?? 0,
    margin: score?.margin ?? 0,
    bars,
    stationTitle,
  };
}

function buildMonthReport(s: Partial<GameState>): ClassicMonthReport {
  const monthIndex = Math.max(0, Math.floor(num(s.month, 0)));
  const revenue = num(s.monthRevenue, 0);
  const target = num(s.monthTarget, 0);
  const progressPct = clampPct((revenue / Math.max(1, target)) * 100);

  const satCount = num(s.monthSatCount, 0);
  const satSum = num(s.monthSatSum, 0);

  const gc = safe(() => checkGrade(s as GameState), null);
  const grade: ClassicGradeCheck = {
    current: num(gc?.current, num(s.gradeLevel, 0)),
    ready: gc?.ready === true,
    nextTitle: str(gc?.next?.title),
    shortCustomers: num(gc?.shortCustomers, 0),
    shortCash: num(gc?.shortCash, 0),
  };

  // 旧 HUD：contest 用 s.month 的日历函数；gradeChip 只在「够格 且 今天焦点就是评定」时喊可评定。
  // 这里与旧式同口径（月份按 VM 已规整的 monthIndex；异常 month 不再产生 NaN 串）。
  const contest = isContestMonth(monthIndex) ? "本月比赛" : `比赛 ${monthsToContest(monthIndex)} 个月后`;
  const canPromote = grade.ready && safe(() => alignMarks(s as GameState).hudGradeChip === true, false);
  const gradeChip: ClassicGradeChip = {
    contest,
    canPromote,
    label: canPromote ? `可评定「${grade.nextTitle}」` : contest,
    title: canPromote ? "够格了：去「店铺」页最上面交费评定" : "",
    className: canPromote ? "chip grade hot" : "chip grade",
  };

  const trophies = safe<readonly ClassicTrophyRow[]>(
    () =>
      nextTrophies(s as GameState, 2).map((v) => ({
        id: v.def.id,
        name: v.def.name,
        note: v.def.note,
        earned: v.earned === true,
        cur: num(v.cur, 0),
        target: num(v.target, 0),
        pct: Math.round(clamp01(num(v.pct, 0)) * 100),
        progressText: str(v.progressText),
        display: v.earned === true ? "已达成" : str(v.progressText),
      })),
    [],
  );

  return {
    monthIndex,
    revenue,
    revenueText: formatMoney(revenue),
    target,
    targetText: formatMoney(target),
    progressPct,
    progressText: `${Math.round(progressPct)}%`,
    served: num(s.monthServed, 0),
    lost: num(s.monthLost, 0),
    wages: num(s.monthWages, 0),
    satisfactionAvg: satCount > 0 ? Math.round(satSum / satCount) : null,
    gradeLevel: num(s.gradeLevel, 0),
    gradeMax: MAX_GRADE,
    grade,
    gradeChip,
    trophies,
  };
}

function buildHot(s: Partial<GameState>): ClassicHot {
  const g = s as GameState;
  const gauge = num(s.frenzy?.gauge, 0);
  const gaugePct = Math.round(gauge);
  const live = safe(() => frenzyActive(g), false);
  const leftMinutes = live ? safe(() => frenzyLeftMinutes(g), 0) : 0;
  const check: FrenzyManualCheck = safe<FrenzyManualCheck>(() => frenzyManualCheck(g), {
    ok: false,
    block: "no-state",
    short: 0,
    cooldownLeft: 0,
  });
  const block = str(check.block, "no-state");
  const short = num(check.short, 0);
  const cooldownLeft = num(check.cooldownLeft, 0);
  const ok = check.ok === true;

  // 文案分支照抄 hud.ts 手动开热卖那一段（界面只翻译，判据只在 sim/frenzy.ts）
  const label = ok
    ? "开热卖"
    : block === "short"
      ? `还差 ${short}`
      : block === "used"
        ? "今天开过"
        : block === "cooling"
          ? `冷却 ${cooldownLeft} 分`
          : block === "live"
            ? "热卖中"
            : block === "report"
              ? "结完账再开"
              : "先处理事情";

  const title = ok
    ? `槽 ${gaugePct}%：现在兑现，来客翻倍半小时（今天只能手动开一次）`
    : block === "short"
      ? `槽还差 ${short} 点到 ${FRENZY_MANUAL_MIN}%：门口有人排、客人吃得满意才涨`
      : block === "used"
        ? "今天已经手动开过一次了 —— 明天再说；攒满会自动触发，那条路照旧"
        : block === "cooling"
          ? `刚热卖完，还要 ${cooldownLeft} 分钟才重新攒`
          : block === "live"
            ? "正在热卖，槽先不涨"
            : block === "report"
              ? "打烊单上点「明天继续」之后才能开"
              : block === "away"
                ? "落场结束之后才能开"
                : block === "event"
                  ? "事件弹窗关掉之后才能开"
                  : "";

  const visible = str(s.phase) === "open" && block !== "no-state";

  // MB109′ 新增 sibling：今日三个主动动作（hud.ts:2298-2305 原式；残缺 state 走 safe 退化 0/false）
  const actsUsed = safe(
    () =>
      (s.frenzy && s.frenzy.manualDay === absDayOf(g) ? 1 : 0) +
      (shiftUsedToday(g, "serve") ? 1 : 0) +
      (shiftUsedToday(g, "pull") ? 1 : 0),
    0,
  );
  const actsTag = str(s.phase) === "open" ? ` · 今日动作 ${actsUsed}/3` : "";
  const tooltip = live
    ? `🔥 热卖中 · 还剩 ${leftMinutes} 分（人比平时多一倍）${actsTag}`
    : `热卖槽 ${gaugePct}%（有人排队且满意才涨）${actsTag}`;

  return {
    live,
    gauge,
    gaugePct,
    gaugeText: `${gaugePct}%`,
    leftMinutes,
    statusLabel: live ? `热卖中 ${leftMinutes} 分` : `热卖 ${gaugePct}%`,
    barPct: live ? 100 : clampPct(gaugePct),
    barWidth: live ? "100%" : `${gaugePct}%`,
    manual: {
      ok,
      block,
      short,
      cooldownLeft,
      visible,
      disabled: !ok,
      label,
      title,
    },
    actionsUsed: actsUsed,
    actionsTag: actsTag,
    tooltip,
  };
}

function buildLeft(s: Partial<GameState>, score: RecipeScore | null): ClassicLeft {
  return {
    trends: buildTrends(s),
    dish: buildDish(s, score),
    monthReport: buildMonthReport(s),
    hot: buildHot(s),
  };
}

function buildRight(s: Partial<GameState>, score: RecipeScore | null): ClassicRight {
  const g = s as GameState;
  const flow = rec(s.flow);
  const customers = list<QueueCustomer>(flow.customers).filter((c) => isObj(c));

  // 与 hud.ts 一致：只认 "waiting" / "eating" 两种状态；在吃的排前面、候餐的排后面
  const eatingList = customers.filter((c) => c.status === "eating");
  const waitingList = customers.filter((c) => c.status === "waiting");
  const waiting = waitingList.length;
  const eating = eatingList.length;

  const max = safe(() => queueMaxOf(g), QUEUE_MAX);
  const queuePct = clampPct((waiting / Math.max(1, max)) * 100);

  const price = num(s.price, score?.price ?? 0);
  const tol = score ? safe(() => priceTolerance(score.total), 1) : 1;

  const rows: readonly ClassicCustomerRow[] = [...eatingList, ...waitingList]
    .slice(0, 6)
    .map((c) => {
      const arch = ARCHETYPE_BY_ID.get(str(c.archetypeId));
      const tierDef = tierById(typeof c.tier === "string" ? c.tier : undefined);
      const status: "waiting" | "eating" = c.status === "eating" ? "eating" : "waiting";
      const statusLabel = status === "eating" ? "吃" : "等";
      const regular = c.regular === true;
      const wallet = arch ? Math.round(arch.budget * tol * tierBudgetPct(tierDef)) : 0;
      const short = arch ? wallet < price : false;
      return {
        id: num(c.id, 0),
        name: arch?.name ?? "顾客",
        status,
        statusLabel,
        tag: regular ? "常" : statusLabel,
        regular,
        tierId: tierDef.id,
        tierWord: tierDef.word,
        tierName: tierDef.name,
        tierNote: str(tierDef.note),
        wallet,
        short,
        detail: short ? "嫌贵" : (arch?.note ?? ""),
        note: arch?.note ?? "",
        waited: num(c.waited, 0),
        patience: num(c.patience, 0),
        elapsed: num(c.elapsed, 0),
      };
    });

  const regularsInShop = customers.filter((c) => c.regular === true).length;
  const knownRegulars = safe(() => favoriteArchetypes(g).length, 0);

  const sat = num(flow.lastSatisfaction, -1);
  const satKnown = sat >= 0;
  const satTone: ClassicSatisfactionTone = !satKnown ? "unknown" : sat < 40 ? "low" : sat < 60 ? "mid" : "ok";
  const satisfactionMeter: ClassicSatisfactionMeter = {
    width: sat < 0 ? "0%" : `${sat}%`,
    // 旧 HUD 对未知 sat(-1) 也落 hot（旧分支 sat<40），为逐字不变保留，不改语义
    className: sat < 40 ? "hot" : sat < 60 ? "warm" : "",
  };

  const todayCustomers = num(s.todayCustomers, 0);
  const emptyText = rows.length > 0 ? "" : todayCustomers > 0 ? `今日已接待 ${todayCustomers} 位` : "开门后顾客会排到这里";

  // MB109′ 新增 sibling：候餐列表重绘 key 与 data-has-cust 口径（都基于**原始** flow.customers，不套 6 行上限/排序）
  const rawCustomers = list<unknown>(flow.customers);
  const customerRowsKey = rawCustomers
    .map((raw) => {
      const c = isObj(raw) ? raw : {};
      return `${String(c.id ?? "")}${str(c.status).slice(0, 1)}${String(c.elapsed ?? "")}${c.regular ? "R" : ""}${String(c.tier ?? "")}`;
    })
    .join("|");
  const hasCustomers = rawCustomers.length > 0;

  const seats = num(s.venue?.seats, 0);
  const serveMinutes = safe(() => bowlMinutes(g, SERVE_MINUTES, equipServeMultiplier(g)), 0);
  const stoveCapacity = num(s.capacity, 0);
  const demandCap = safe(() => demandCapOf(g), 0);
  const favor = safe(() => favorOf(g), 0);

  return {
    queue: {
      waiting,
      eating,
      max,
      text: `${waiting}/${max}`,
      pct: queuePct,
    },
    regularsInShop,
    knownRegulars,
    totalInShop: waiting + eating,
    satisfaction: {
      value: sat,
      known: satKnown,
      display: satKnown ? String(sat) : "--",
      pct: satKnown ? clampPct(sat) : 0,
      tone: satTone,
    },
    satisfactionMeter,
    customers: rows,
    emptyText,
    capacity: {
      seats,
      serveMinutes,
      serveMinutesText: serveMinutes.toFixed(1),
      stoveCapacity,
      demandCap,
      favor,
    },
    customerRowsKey,
    hasCustomers,
  };
}

function buildStove(s: Partial<GameState>): ClassicStove {
  const g = s as GameState;
  const flow = rec(s.flow);
  const stoves = num(s.venue?.stoves, 0);

  const cool = num(flow.serveCooldown, 0);
  const cooking = cool > 0;

  // 与 hud.ts 同源：serveInterval 有值用值（??），否则 SERVE_MINUTES × serveMultiplier(state)
  const rawInterval = flow.serveInterval;
  const interval =
    typeof rawInterval === "number" && Number.isFinite(rawInterval)
      ? rawInterval
      : SERVE_MINUTES * safe(() => serveMultiplier(g), 1);
  const bowlSpan = Math.max(0.4, interval);

  const progress = cooking ? clamp01(1 - cool / bowlSpan) : 0;
  const half = progress >= 0.55;
  const done = progress >= 0.95;

  const stepStates: readonly ClassicCookStepState[] = cooking
    ? [
        half ? "done" : "on",
        half ? "done" : "on",
        done ? "done" : half ? "on" : "idle",
        done ? "on" : "idle",
      ]
    : ["idle", "idle", "idle", "idle"];

  const steps: readonly ClassicCookStep[] = COOK_STEPS.map((c, i) => ({
    key: c.key,
    label: c.label,
    state: stepStates[i] ?? "idle",
  }));

  const minutesLeft = cooking ? Math.max(1, Math.ceil(cool)) : 0;
  const span = `一碗约 ${bowlSpan.toFixed(1)} 分`;
  const stageLabel = !cooking ? "等客落座" : done ? "出餐" : half ? "合煮" : "炒料·煮粉";
  const hint = !cooking
    ? `等客落座 · ${span}钟`
    : done
      ? `盛装 · 撒葱花与酸料 · ${stoves} 口灶 · ${span}`
      : half
        ? `合煮 · 高汤下锅 · 还要 ${minutesLeft} 分钟 · ${span}`
        : `炒料 + 煮粉 双锅并行 · 还要 ${minutesLeft} 分钟 · ${span}`;

  return {
    cooking,
    progress,
    progressPct: Math.round(progress * 100),
    stageLabel,
    hint,
    minutesLeft,
    bowlMinutes: bowlSpan,
    bowlMinutesText: bowlSpan.toFixed(1),
    stoves,
    steps,
  };
}

function buildToppings(s: Partial<GameState>): ClassicToppings {
  const recipe = rec(s.recipe);
  const selectedSet = new Set(list<unknown>(recipe.toppings).filter((x): x is string => typeof x === "string"));
  const xpMapRaw = rec(s.ingredientXp);

  const items: readonly ClassicToppingRow[] = TOPPINGS.map((t) => {
    // 只读：不走 toppingXpOf（它内部 xpMap 会在缺字段时写 state.ingredientXp = {}）
    const xp = num(xpMapRaw[t.id], 0);
    const level = levelOf(xp);
    const source = t.source?.[0];
    return {
      id: t.id,
      name: t.name,
      selected: selectedSet.has(t.id),
      cost: t.cost,
      price: t.price,
      tags: [...t.tags],
      xp,
      level,
      levelText: xpWords(level),
      badge: level > 0 ? String(level) : "",
      note: t.note ?? "",
      source: source ? { label: source.label, quote: source.quote } : null,
      nextXp: nextStep(xp),
    };
  });

  const selectedCount = items.filter((i) => i.selected).length;
  return {
    total: TOPPINGS.length,
    selectedCount,
    text: `${selectedCount}/${TOPPINGS.length}`,
    items,
  };
}

/* ============================ 唯一出口 ============================ */

/**
 * 只读：classic `GameState` → 工作台五区（顶栏 / 左区 / 右区 / 灶前 / 浇头）。
 *
 * 纯函数：两次调用深度相等，state 深拷贝前后逐位不变。
 * 正常返回新对象；残缺 state（`{} as GameState`）返回全 0/空的结构，不抛错。
 */
export function classicWorkbench(state: GameState): ClassicWorkbenchVM {
  const s: Partial<GameState> = isObj(state) ? (state as Partial<GameState>) : {};
  const raw = s as Loose;

  // 今日牌实时评分只在真有 recipe 时算（空 state 不硬造分；scoreOf 本身不改 state）
  const hasRecipe = isObj(raw.recipe);
  const score: RecipeScore | null = hasRecipe ? safe<RecipeScore | null>(() => scoreOf(s as GameState), null) : null;

  return {
    topbar: buildTopbar(s),
    left: buildLeft(s, score),
    right: buildRight(s, score),
    stove: buildStove(s),
    toppings: buildToppings(s),
  };
}
