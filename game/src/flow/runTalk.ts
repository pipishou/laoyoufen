/**
 * 批 MB88′ 阶段 1 · 营业幕「给话」纯函数（不依赖 Phaser / DOM / 时钟 / 远程）。
 *
 * 输入：真实经营快照 `state`（只读 `state.playerId / month / day` 与 `state.flow` 的
 *       `customers / satCountToday / lastSatisfaction / revenueToday`）
 *     + 当前方言（mandarin 普通话 / dialect 南宁话）
 *     + 上一分钟采到的读数 `prev`（首分钟传 null）
 *     + 当前分钟号 minute。
 * 输出：这一分钟该弹的客人气泡、阿莫一句、飘出来的真钱增量。
 *
 * 硬约束（阶段 1 契约）：
 * - 无随机、无副作用、不读时钟 / 系统随机；同输入必同输出。
 * - 句子只从 data/run-talk.ts 的本地池取；阿莫也只从本地池取，不调远程 `/daily`。
 * - 不改 state；气泡与飘钱都只是「这一分钟读真实快照后的展示取舍」。
 *
 * 合规规则：
 * - wait：status==="waiting" 且 5·waited < 3·patience（即 waited < patience*0.6）。
 * - urge：status==="waiting" 且 5·waited ≥ 3·patience 且 waited < patience（还没走）。
 * - eat ：status==="eating" 且 elapsed ≥ 1 且 elapsed < 吃满分钟。
 * - praise：satCountToday 比上一分钟涨了，且 lastSatisfaction ≥ 60（新结算且满意）。
 * - 同分钟每种 kind 至多 1 枚、合计 ≤ GUEST_MAX_PER_MINUTE=3；同分钟同 kind 多人符合时
 *   按确定性 hash 取一位（并列取 id 小者）。
 * - 同一客人同一天同一 kind 不重复同一句：等/催/吃的句子下标 = 该客人的基准 hash +
 *   状态推进量（waited / waited-start / elapsed-1），状态每分钟只 +1，所以同一客人
 *   这一 kind 每次开口都换下一句；推进量到池子长度（12）就用完为止、不再开口，绝不绕回重句。
 * - 夸：每次有人满意结算就换一个新归属 `praise:<satCountToday>`（餐盘位，uid 不可得时
 *   的合法替代），所以同一位不会重复；satCountToday 不同 → 句子下标不同。
 * - 阿莫（amo）：开锅（第 1 分钟）/ 当天首次有人被夸（prev.praised 之前没夸过）/
 *   排队第一次 ≥ BUSY_WAITING 人（prev.waiting 跨线）/ 最后时刻（第 119 分钟且当天没夸过）。
 *   一天至多 3 句；开锅句必出，正常一天 ≥2 句。
 */

import { FLOW } from "../data/balance";
import { ARCHETYPE_BY_ID } from "../data/customers";
import { RUN_TALK_POOLS } from "../data/run-talk";
import type { GameState, QueueCustomer } from "../sim/state";
import type { DailyDialect } from "./template";

export type GuestTalkKind = "wait" | "urge" | "eat" | "praise";
export type RunTalkKind = GuestTalkKind | "amo";

export interface RunTalkLine {
  kind: RunTalkKind;
  text: string;
}

export interface GuestBubble {
  /** 客人 id（数字转字符串）或夸时的餐盘位 `praise:<satCountToday>`。 */
  uid: string;
  kind: GuestTalkKind;
  text: string;
}

export interface MinuteTalk {
  guests: GuestBubble[];
  amo: string | null;
  /** 这一分钟新结算的真钱（元，非负整数）；逐分钟相加（首分钟相对 0）= 当天报告营收。 */
  money: number;
  /** 这一分钟阿莫为什么开口（open / first-praise / busy / close）；没开口为 null。
   *  只给壳层记账（防同一天重复触发「忙」），不参与展示。 */
  amoTrigger: AmoTrigger | null;
}

/**
 * 上一分钟读数（壳层逐分钟记下传给下一分钟）。
 * - satCount 必填：flow.satCountToday（判「刚有人夸」）。
 * - lastSat 必填：flow.lastSatisfaction（满意线 PRAISE_MIN_SAT）。
 * - revenue：上一分钟的 flow.revenueToday；缺省按当分钟算（不飘钱）；
 *   首分钟 prev 传 null 时按 0 算（所以逐分钟 money 之和 == 当天 report.revenue）。
 * - praised：今天此前是否已经出过 praise 气泡（壳层自记）。缺省 false。
 * - waiting：上一分钟的排队人数（壳层自记）。缺省不触发「忙起来」那句。
 * - amoCount：今天此前已经出过几句阿莫（壳层自记）；一天至多 3 句。缺省按 0。
 * - busy：今天此前是否已经因「排队变长」让阿莫开过口（壳层自记）；缺省 false。
 */
export interface RunTalkPrev {
  satCount: number;
  lastSat: number;
  revenue?: number;
  praised?: boolean;
  waiting?: number;
  amoCount?: number;
  busy?: boolean;
}

export const PRAISE_MIN_SAT = 60;
export const BUSY_WAITING = 4;
export const RUN_TALK_OPEN_MINUTE = 1;
export const RUN_TALK_DAY_MINUTES = 120;
export const RUN_TALK_CLOSE_MINUTE = 119;
export const GUEST_MAX_PER_MINUTE = 3;
/** 阿莫营业中一天最多说几句（开锅 / 首次夸 / 排队变长或快收市）。 */
export const AMO_MAX_PER_DAY = 3;
export const GUEST_KIND_ORDER: readonly GuestTalkKind[] = ["wait", "urge", "eat", "praise"];

export type AmoTrigger = "open" | "first-praise" | "busy" | "close";

/** 飘钱文本：只由真钱增量拼（非负整数元），永远不带写死的示例金额。 */
export function formatMoney(amount: number): string {
  const n = Number.isFinite(amount) ? Math.max(0, Math.round(amount)) : 0;
  return `+¥${n}`;
}

/** FNV-1a 32 位；只用来做确定性排序/挑句，不参与经济。 */
function fnv1a(text: string): number {
  let h = 0x811c9dc5;
  for (let i = 0; i < text.length; i += 1) {
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return h >>> 0;
}

/**
 * 耐心六成线（整数运算）：仍算「等得住」当且仅当 5·waited < 3·patience；
 * 过线（5·waited ≥ 3·patience）且人还没走到「超耐心走人」之前，才算开催。
 * 例：patience=36 → 线为 21.6：waited 0..21 等得住，22..35 才催；21<21.6 绝不出催。
 */
export function urgeLine(patience: number): number {
  const p = Number.isFinite(patience) ? Math.max(0, patience) : 0;
  return Math.ceil((p * 3) / 5);
}

/** 等得住：.waiting 且还没到耐心的六成。 */
export function isWaitingQuiet(c: QueueCustomer): boolean {
  if (!c || c.status !== "waiting") return false;
  const p = Math.max(0, Number.isFinite(c.patience) ? c.patience : 0);
  return Number.isFinite(c.waited) && c.waited >= 0 && c.waited * 5 < p * 3;
}

/** 该催：.waiting、已到/过耐心六成、但还没超过耐心（超耐心会走人，不催）。 */
export function isWaitingUrgent(c: QueueCustomer): boolean {
  if (!c || c.status !== "waiting") return false;
  const p = Math.max(0, Number.isFinite(c.patience) ? c.patience : 0);
  return Number.isFinite(c.waited) && c.waited * 5 >= p * 3 && c.waited < p;
}

/** 这类客人吃满一碗要多少分钟（与 sim/customer.ts settle 的口径一致）；查不到原型返回 0。 */
export function eatMinutesOf(c: QueueCustomer): number {
  const arch = ARCHETYPE_BY_ID.get(c.archetypeId);
  if (!arch) return 0;
  const scale = Number.isFinite(FLOW.eatScale) ? FLOW.eatScale : 1;
  return Math.max(1, Math.round(arch.eatSpeed * scale));
}

/** 正吃得香：eating 且 elapsed ≥ 1、还没到结算那一分钟。 */
export function isEatingFresh(c: QueueCustomer, eatMinutes?: number): boolean {
  const total = eatMinutes ?? eatMinutesOf(c);
  if (total < 2) return false;
  return c.status === "eating" && c.elapsed >= 1 && c.elapsed < total;
}

function kindRank(kind: GuestTalkKind): number {
  return GUEST_KIND_ORDER.indexOf(kind);
}

interface Pick {
  c: QueueCustomer;
  score: number;
  /** 该客人这一 kind 的句子下标（0..pool.length-1）。 */
  lineIdx: number;
}

/** 同 kind 有多位符合时取 hash 分最小的一位；并列取 id 小者。 */
function beats(a: Pick, score: number, id: number): boolean {
  return a.score !== score ? a.score < score : a.c.id < id;
}

/**
 * 这一分钟客人 / 阿莫该说的话与该飘的钱。纯函数；不改 state，不读时钟，不调远程。
 * minute 非法（NaN/负数/小数）时按 0 / 向下取整处理，不抛错。
 */
export function runTalkAt(
  state: GameState,
  dialect: DailyDialect,
  prev: RunTalkPrev | null,
  minute: number,
): MinuteTalk {
  const mins = Number.isFinite(minute) ? Math.max(0, Math.floor(minute)) : 0;
  const flow = state.flow;
  const customers: QueueCustomer[] = flow && Array.isArray(flow.customers) ? flow.customers : [];
  const pools = RUN_TALK_POOLS[dialect] ?? RUN_TALK_POOLS.mandarin;
  const base = `${state.playerId}:${state.month}:${state.day}`;

  const span = (kind: GuestTalkKind): number => pools[kind]?.length ?? 0;

  // —— 等 / 催 / 吃：先按 kind 各挑至多一位 ————————————————————————
  let bestWait: Pick | null = null;
  let bestUrge: Pick | null = null;
  let bestEat: Pick | null = null;
  let waitingCount = 0;

  for (const c of customers) {
    if (!c || typeof c !== "object" || !Number.isFinite(c.id)) continue;
    if (c.status === "waiting") {
      waitingCount += 1;
      const p = Math.max(0, Number.isFinite(c.patience) ? c.patience : 0);
      const score = fnv1a(`${base}:${mins}:${c.status}:${c.id}`);

      if (isWaitingQuiet(c)) {
        const L = span("wait");
        // 推进量 = waited（0..L-1 才开口；到 L 用完即止，不绕回重句）
        if (L > 0 && c.waited < L) {
          const lineIdx = (fnv1a(`${base}:wait:${c.id}:line`) + c.waited) % L;
          const pick: Pick = { c, score, lineIdx };
          if (!bestWait || beats(bestWait, score, c.id)) bestWait = pick;
        }
      } else if (isWaitingUrgent(c)) {
        const L = span("urge");
        const start = urgeLine(p);
        const offset = c.waited - start;
        if (L > 0 && offset >= 0 && offset < L) {
          const lineIdx = (fnv1a(`${base}:urge:${c.id}:line`) + offset) % L;
          const pick: Pick = { c, score, lineIdx };
          if (!bestUrge || beats(bestUrge, score, c.id)) bestUrge = pick;
        }
      }
    } else if (c.status === "eating") {
      const total = eatMinutesOf(c);
      if (isEatingFresh(c, total)) {
        const L = span("eat");
        const offset = c.elapsed - 1;
        if (L > 0 && offset >= 0 && offset < L) {
          const score = fnv1a(`${base}:${mins}:eat:${c.id}`);
          const lineIdx = (fnv1a(`${base}:eat:${c.id}:line`) + offset) % L;
          const pick: Pick = { c, score, lineIdx };
          if (!bestEat || beats(bestEat, score, c.id)) bestEat = pick;
        }
      }
    }
  }

  interface Candidate {
    kind: GuestTalkKind;
    score: number;
    order: number;
    bubble: GuestBubble;
  }
  const candidates: Candidate[] = [];
  const pushBubble = (kind: GuestTalkKind, uid: string, lineIdx: number, score: number): void => {
    const pool = pools[kind];
    if (!pool || !pool.length) return;
    const text = pool[((lineIdx % pool.length) + pool.length) % pool.length];
    if (!text) return;
    candidates.push({ kind, score, order: candidates.length, bubble: { uid, kind, text } });
  };

  if (bestWait) pushBubble("wait", String(bestWait.c.id), bestWait.lineIdx, bestWait.score);
  if (bestUrge) pushBubble("urge", String(bestUrge.c.id), bestUrge.lineIdx, bestUrge.score);
  if (bestEat) pushBubble("eat", String(bestEat.c.id), bestEat.lineIdx, bestEat.score);

  // —— 夸（新结算且满意）———————————————————————————————————————
  const satNow = Number.isFinite(flow?.satCountToday) ? flow.satCountToday : 0;
  const lastSat = Number.isFinite(flow?.lastSatisfaction) ? flow.lastSatisfaction : -1;
  const praiseNow =
    prev !== null && prev !== undefined && satNow > prev.satCount && lastSat >= PRAISE_MIN_SAT;
  if (praiseNow) {
    const uid = `praise:${satNow}`;
    const pool = pools.praise ?? [];
    if (pool.length) {
      const lineIdx = fnv1a(`${base}:praise:line:${uid}`) % pool.length;
      const score = fnv1a(`${base}:${mins}:praise:${uid}`);
      pushBubble("praise", uid, lineIdx, score);
    }
  }

  // 同分钟最多 3 枚：按 hash 分留前 3，再按 kind 固定顺序输出。
  candidates.sort((a, b) => a.score - b.score || a.order - b.order);
  const guests = candidates
    .slice(0, GUEST_MAX_PER_MINUTE)
    .sort((a, b) => kindRank(a.kind) - kindRank(b.kind) || a.bubble.uid.localeCompare(b.bubble.uid))
    .map((x) => x.bubble);

  // —— 飘钱：只认 revenueToday 的真增量 ————————————————————————————
  const revNow = Number.isFinite(flow?.revenueToday) ? Math.round(flow.revenueToday) : 0;
  let revPrev = 0;
  if (prev !== null && prev !== undefined) {
    revPrev =
      typeof prev.revenue === "number" && Number.isFinite(prev.revenue)
        ? Math.round(prev.revenue)
        : revNow;
  }
  const money = Math.max(0, revNow - revPrev);

  // —— 阿莫：一天 1–3 句，只从本地池取 ————————————————————————————
  const prevPraised = prev?.praised === true;
  const prevWaiting =
    typeof prev?.waiting === "number" && Number.isFinite(prev.waiting) ? prev.waiting : undefined;
  const amoCount =
    typeof prev?.amoCount === "number" && Number.isFinite(prev.amoCount)
      ? Math.max(0, Math.floor(prev.amoCount))
      : 0;
  const prevBusy = prev?.busy === true;

  let trigger: AmoTrigger | null = null;
  if (amoCount < AMO_MAX_PER_DAY) {
    if (mins === RUN_TALK_OPEN_MINUTE) trigger = "open";
    else if (praiseNow && !prevPraised) trigger = "first-praise";
    else if (waitingCount >= BUSY_WAITING && prevWaiting !== undefined && prevWaiting < BUSY_WAITING && !prevBusy) {
      trigger = "busy";
    } else if (mins === RUN_TALK_CLOSE_MINUTE && !prevPraised) trigger = "close";
  }

  const amoPool = pools.amo ?? [];
  const amo =
    trigger && amoPool.length > 0
      ? amoPool[(fnv1a(`${base}:amo`) + amoCount) % amoPool.length] ?? null
      : null;

  return { guests, amo, money, amoTrigger: amo ? trigger : null };
}
