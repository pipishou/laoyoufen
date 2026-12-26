/*
  批 MB94′ 晚报小报 · 模型（纯函数，无 DOM / 时间 / 随机 / 网络）。

  只做三件事：
  1. 从真实晚报 facts + 存档 state 派生 8 个字段（头牌碗数只认当日 menuSold 最大项；
     阿莫一句只认调用方从 MB93′ 公共结构化出口拿来的一句话，本文件不读 facts.memory、不解析正文）；
  2. 失败一律 { ok:false, reason }，绝不抛、不猜、不拿 0 碗 / 约数冒充；
  3. 主题唯一真源 "paper"，颜色只能引用共享 PALETTE。
*/
import type { DailyFacts } from "../flow/types";
import type { GameState } from "../sim/state";
import { PALETTE } from "./palette";

export const POSTER_THEME = "paper" as const;
export type PosterTheme = typeof POSTER_THEME;

/** 小报只允许用共享色板里的颜色；后续 Canvas 版式也只能从这里取色。 */
export const POSTER_COLORS = {
  paper: PALETTE.paper,
  paperDark: PALETTE.paperDark,
  ink: PALETTE.ink,
  brick: PALETTE.brick,
  chili: PALETTE.chili,
  mustard: PALETTE.mustard,
  wood: PALETTE.wood,
  shadow: PALETTE.shadow,
  riceWhite: PALETTE.riceWhite,
  bamboo: PALETTE.bamboo,
  warmOrange: PALETTE.warmOrange,
  porkOffal: PALETTE.porkOffal,
  douchi: PALETTE.douchi,
  concrete: PALETTE.concrete,
} as const;

export interface PosterModel {
  readonly shopName: string;
  readonly day: number;
  readonly topDish: string;
  /** 当日 menuSold 中最大销量（整数 ≥0）；取不到就不出模型。 */
  readonly topDishCount: number;
  /** 模型里的营收是展示用的最简十进制串，保留 facts.revenue 的有效数字。 */
  readonly revenue: string;
  /** 只来自 MB93′ 公共出口的本地固定句。 */
  readonly amoLine: string;
  readonly theme: PosterTheme;
  /** 「第{day}天」，由 day 确定性派生；不读系统时钟、不造公历。 */
  readonly dateLabel: string;
}

export type PosterFailReason =
  | "bad-input"
  | "theme"
  | "facts"
  | "state"
  | "day"
  | "shopName"
  | "topDish"
  | "topDishCount"
  | "revenue"
  | "amoLine";

export type PosterModelResult =
  | { ok: true; model: PosterModel }
  | { ok: false; reason: PosterFailReason };

export interface PosterModelInput {
  /** 当前晚报真实事实。 */
  facts: DailyFacts;
  /** 当前存档（state.days 里有每日本地记录）。 */
  state: GameState;
  /** MB93′ 公共出口给当日的本地固定句；没有就是 null（本函数会拒绝出报）。 */
  amoLine: string | null;
  /** 唯一真源 paper。 */
  theme: string;
}

function fail(reason: PosterFailReason): PosterModelResult {
  return { ok: false, reason };
}

function isRecord(v: unknown): v is Record<string, unknown> {
  return typeof v === "object" && v !== null && !Array.isArray(v);
}

function codePoints(s: string): number {
  return [...s].length;
}

/** 去掉首尾空白；拒绝内部残余控制字符（换行/制表/空字符等）。 */
function cleanText(v: unknown, min: number, max: number): string | null {
  if (typeof v !== "string") return null;
  const s = v.trim();
  if (controlChar.test(s)) return null;
  const n = codePoints(s);
  if (n < min || n > max) return null;
  return s;
}

const controlChar = /[\u0000-\u001f\u007f]/;

/**
 * 从存档里反查「这一份晚报」对应的当日 menuSold 最大销量。
 *
 * 关键：endDay() 已把 state.day 推到次日、月底已把 state.month 推到下月，
 * 所以不能拿 state.month 直接当 rec.month。这里从尾部找 rec.day === report.day、
 * 且账实（served / revenue）与晚报一致的那条记录（尾部第一条命中的就是本日记录）；
 * 找不到、menuSold 缺/坏、或该日有卖出却无任何销量 → null（隐藏入口，绝不冒充）。
 */
function topDishCountOf(facts: Record<string, unknown>, state: Record<string, unknown>): number | null {
  const days = state.days;
  if (!Array.isArray(days)) return null;
  for (let i = days.length - 1; i >= 0; i -= 1) {
    const rec = days[i];
    if (!isRecord(rec)) continue;
    if (rec.day !== facts.day) continue;
    // served / revenue 在 DayRecord 里是同一份 endDay 账；两项都要对上，防旧日同号异账。
    if (typeof facts.served !== "number" || !Number.isInteger(facts.served) || facts.served < 0) return null;
    if (rec.served !== facts.served) continue;
    if (typeof facts.revenue !== "number" || !Number.isFinite(facts.revenue) || facts.revenue < 0) return null;
    if (rec.revenue !== facts.revenue) continue;
    const sold = rec.menuSold;
    if (!isRecord(sold)) return null;
    let max = 0;
    for (const v of Object.values(sold)) {
      if (typeof v !== "number" || !Number.isInteger(v) || v < 0) return null;
      if (v > max) max = v;
    }
    if (facts.served > 0 && max === 0) return null;
    return max;
  }
  return null;
}

export function posterDateLabel(day: number): string {
  return `第${day}天`;
}

function revenueText(n: number): string {
  // String(number) 是最短可往返的十进制表示；不四舍五入、不加 ¥ 或千分位。
  return String(n);
}

export function buildPosterModel(input: PosterModelInput | null | undefined): PosterModelResult {
  try {
    if (!isRecord(input)) return fail("bad-input");
    const raw = input as unknown as Record<string, unknown>;
    if (raw.theme !== POSTER_THEME) return fail("theme");

    const facts = raw.facts;
    if (!isRecord(facts)) return fail("facts");
    const state = raw.state;
    if (!isRecord(state)) return fail("state");

    const day = facts.day;
    if (typeof day !== "number" || !Number.isInteger(day) || day < 1) return fail("day");

    const shopName = cleanText(state.shopName, 2, 12);
    if (shopName === null) return fail("shopName");

    const topDish = cleanText(facts.topDish, 1, 32);
    if (topDish === null) return fail("topDish");

    const revenueRaw = facts.revenue;
    if (typeof revenueRaw !== "number" || !Number.isFinite(revenueRaw) || revenueRaw < 0) return fail("revenue");
    const revenue = revenueText(revenueRaw);

    const topDishCount = topDishCountOf(facts, state);
    if (topDishCount === null) return fail("topDishCount");

    const amoLine = cleanText(raw.amoLine, 1, 64);
    if (amoLine === null) return fail("amoLine");

    const model: PosterModel = {
      shopName,
      day,
      topDish,
      topDishCount,
      revenue,
      amoLine,
      theme: POSTER_THEME,
      dateLabel: posterDateLabel(day),
    };
    return { ok: true, model };
  } catch {
    return fail("bad-input");
  }
}

/**
 * 批 MB94′：环境是否有可能画 2D 小报。
 * 只在晚报渲染时调用一次（浏览器）；拿不到 Canvas2D 就隐藏入口，绝不抛给营业主循环。
 */
export function supportsPosterCanvas(): boolean {
  try {
    if (typeof document === "undefined" || !document || typeof document.createElement !== "function") return false;
    const canvas = document.createElement("canvas");
    if (!canvas || typeof canvas.getContext !== "function") return false;
    return !!canvas.getContext("2d");
  } catch {
    return false;
  }
}
