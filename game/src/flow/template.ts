import type { CardDef, DailyFacts } from "./types";
import { marketFromFacts, type MarketCopy } from "./market";

export const DEFAULT_AI_NAME = "阿莫";
export const AI_NAME_KEY = "laoyou.ai.name";
export const DIALECT_KEY = "laoyou.ai.dialect";
export type DailyDialect = "mandarin" | "dialect";

/** 模板的温层：不传 voice 时仍输出原来的普通话模板，老存档/老测试不乱。 */
export interface TemplateVoice {
  dialect?: DailyDialect;
  market?: MarketCopy;
}

export function dialectOf(storage?: Storage): DailyDialect {
  try {
    const st = storage ?? (typeof localStorage !== "undefined" ? localStorage : null);
    return st?.getItem(DIALECT_KEY) === "dialect" ? "dialect" : "mandarin";
  } catch {
    return "mandarin";
  }
}

export function setDialect(value: string, storage?: Storage): DailyDialect {
  const next: DailyDialect = value === "dialect" ? "dialect" : "mandarin";
  try {
    const st = storage ?? (typeof localStorage !== "undefined" ? localStorage : null);
    st?.setItem(DIALECT_KEY, next);
  } catch {
    /* 本地存储不可用也返回本次选择 */
  }
  return next;
}

/** 店长名存在本地；只认 2–4 个字符，不合格一律回「阿莫」。 */
export function aiNameOf(storage?: Storage): string {
  try {
    const st = storage ?? (typeof localStorage !== "undefined" ? localStorage : null);
    const raw = st?.getItem(AI_NAME_KEY);
    if (raw) {
      const n = raw.trim();
      if (n.length >= 2 && n.length <= 4 && !/[\u0000-\u001f\u007f]/.test(n)) return n;
    }
  } catch {
    /* 存档不可用就读默认名 */
  }
  return DEFAULT_AI_NAME;
}

/** 设置店长名：合格就存并返回；空白 / 1 字 / 5 字以上回落阿莫并删键。 */
export function setAiName(name: string, storage?: Storage): string {
  const st = storage ?? (typeof localStorage !== "undefined" ? localStorage : null);
  const n = String(name ?? "").trim();
  if (n.length >= 2 && n.length <= 4 && !/[\u0000-\u001f\u007f]/.test(n)) {
    try {
      st?.setItem(AI_NAME_KEY, n);
    } catch {
      /* 写不进去也返回新名（仅本次页面生效） */
    }
    return n;
  }
  try {
    st?.removeItem(AI_NAME_KEY);
  } catch {
    /* ignore */
  }
  return DEFAULT_AI_NAME;
}

const CN_DIGITS = ["零", "一", "二", "三", "四", "五", "六", "七", "八", "九"];

/** 把有限整数念成中文；模板里不能出现阿拉伯数字。 */
export function cnNumber(n: number): string {
  const rounded = Math.round(Number.isFinite(n) ? n : 0);
  if (rounded === 0) return "零";
  if (rounded < 0) return `负${cnNumber(-rounded)}`;
  const units = ["", "十", "百", "千"];
  const groups = ["", "万", "亿"];
  let left = rounded;
  let groupAt = 0;
  let text = "";
  while (left > 0) {
    const group = left % 10000;
    let part = "";
    let g = group;
    let zero = false;
    for (let i = 0; i < 4; i += 1) {
      const d = g % 10;
      if (d === 0) {
        if (part && !part.endsWith("零")) zero = true;
      } else {
        if (zero) part = `零${part}`;
        zero = false;
        part = `${CN_DIGITS[d]}${units[i]}${part}`;
      }
      g = Math.floor(g / 10);
    }
    if (part) {
      if (text && group < 1000) text = `零${text}`;
      text = `${part}${groups[groupAt]}${text}`;
    }
    left = Math.floor(left / 10000);
    groupAt += 1;
  }
  return text.replace(/^一十/, "十");
}

export interface MorningTemplate {
  greet: string;
  brief: string[];
}

export function morningTemplate(
  facts: DailyFacts,
  name: string = aiNameOf(),
  voice?: TemplateVoice,
): MorningTemplate {
  const d = Math.max(1, Math.round(facts.day));
  const dialect = voice?.dialect === "dialect";
  const market = voice?.market ?? (dialect ? marketFromFacts(facts) : null);
  if (market) {
    const street = `第${cnNumber(d)}天，南宁${market.name}。`;
    if (dialect) {
      return {
        greet: `${name}一早就守到灶边咯，老板，今朝照旧稳稳当当，放心开档！`,
        brief: [
          street,
          market.id === "ordinary" ? "街面风平浪静，先拣今日嘅牌，再开档迎客。" : "街面有行情，先拣今日嘅牌，再开档迎客。",
          "客人照旧会上门，掌勺同看账都交给我。",
        ],
      };
    }
    return {
      greet: `${name}一早就守在灶边了，老板，今天也稳稳当当。`,
      brief: [
        street,
        market.id === "ordinary" ? "今天街上风平浪静，先选一张今天的牌，再开门迎客。" : "今天街上有行情，先选一张今天的牌，再开门迎客。",
        "客人会照常来，掌勺和看账都交给我。",
      ],
    };
  }
  if (dialect) {
    return {
      greet: `${name}一早就守到灶边咯，老板，今朝照旧稳稳当当，放心开档！`,
      brief: [
        `第${cnNumber(d)}天，${facts.weather}，开档先睇清楚街面。`,
        "先拣一张今日嘅牌，再开档迎客。",
        "客人照旧会上门，掌勺同看账都交给我。",
      ],
    };
  }
  return {
    greet: `${name}一早就守在灶边了，老板，今天也稳稳当当。`,
    brief: [
      `第${cnNumber(d)}天，${facts.weather}。`,
      "先选一张今天的牌，再开门迎客。",
      "客人会照常来，掌勺和看账都交给我。",
    ],
  };
}

export function cardWhyTemplate(card: CardDef, facts: DailyFacts, name: string = aiNameOf()): string {
  const day = Math.max(1, Math.round(facts.day));
  return `${name}看第${cnNumber(day)}天：${card.why}`;
}

export interface EveningTemplate {
  headline: string;
  body: string;
  best: string;
  hook: string;
  hotlist: string[];
}

/** 批 MB88′：晚报「今日之最」句的固定抬头；[data-flow-best] 必须含这四个字。 */
export const EVENING_BEST_PREFIX = "今日之最";

/**
 * 批 MB88′：晚报「今日之最」只认 DailyFacts 真事。
 * 本地模板句以「今日之最：」开头并点名 `facts.topDish`；远程/服务器回的话若没带这四个字
 * 或没点名今天卖得最多的那道，就整句回落本地模板（不让 AI 改写这一格）。
 */
export function eveningBestLine(
  shown: string | undefined,
  facts: DailyFacts,
  name: string = aiNameOf(),
  voice?: TemplateVoice,
): string {
  const s = typeof shown === "string" ? shown.trim() : "";
  if (s && s.includes(EVENING_BEST_PREFIX) && s.includes(facts.topDish)) return s;
  return eveningTemplate(facts, name, voice).best;
}

export function eveningTemplate(
  facts: DailyFacts,
  name: string = aiNameOf(),
  voice?: TemplateVoice,
): EveningTemplate {
  const served = cnNumber(facts.served);
  const revenue = cnNumber(facts.revenue);
  const score = cnNumber(facts.score);
  const delta = facts.cashDelta;
  const deltaWord = delta >= 0 ? `多了${cnNumber(delta)}元` : `少了${cnNumber(Math.abs(delta))}元`;
  const regulars = facts.newRegulars > 0 ? `熟客簿添了${cnNumber(facts.newRegulars)}位新面孔` : "熟客还是那几张熟面孔";
  if (voice?.dialect === "dialect") {
    const market = voice.market ?? marketFromFacts(facts);
    const dialectRegulars =
      facts.newRegulars > 0 ? `熟客簿添了${cnNumber(facts.newRegulars)}位新面孔` : "熟客都系嗰几张老面孔";
    return {
      headline: `${name}算好账咯：今日卖出${served}碗。`,
      body: `第${cnNumber(facts.day)}天，南宁${market.name}；进账${revenue}元，钱匣比出门时${deltaWord}，味道分${score}。`,
      best: `${EVENING_BEST_PREFIX}：最多人点嘅系${facts.topDish}，${dialectRegulars}。`,
      hook: facts.lostMain ? "今天没守住的那处，听朝先补返。" : "收好今日嘅账，听朝照旧逐碗端稳。",
      hotlist:
        facts.events.length > 0
          ? [...facts.events.slice(0, 2), `${facts.topDish}卖得最俏`]
          : [`${facts.topDish}卖得最俏`, `味道分${score}`, `进账${revenue}元`],
    };
  }
  const hook = facts.lostMain ? `${facts.lostMain}，明天先把这一处补齐。` : "收好今天的账，明天照常把每一碗端稳。";
  const events = facts.events.length > 0 ? facts.events.slice(0, 2) : [];
  return {
    headline: `${name}算完账了：今天卖出${served}碗。`,
    body: `第${cnNumber(facts.day)}天，进账${revenue}元，钱匣比出门时${deltaWord}，味道分${score}。`,
    best: `${EVENING_BEST_PREFIX}：${facts.topDish}最多人点，${regulars}。`,
    hook,
    hotlist: events.length > 0 ? [...events, `${facts.topDish}卖得最俏`] : [`${facts.topDish}卖得最俏`, `味道分${score}`, `进账${revenue}元`],
  };
}
