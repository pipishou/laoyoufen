import type { GameState } from "./state";
import { NEWS, NEWS_KEEP, newsById, type NewsDef, type NewsEffect, type NewsKind } from "../data/news";
import { dayIndex } from "./calendar";
import { streetById } from "../data/streets";
import { gradeOf } from "./grade";
import { RIVAL_BY_ID } from "../data/rivals";
import { hashString } from "./rng";

/**
 * 街坊报（A11）：每天打烊时写一条，只写「这条街今天真发生过的事」。
 *
 * 怎么挑：按当天的状态决定「今天值得写什么」，再在同一类里用哈希选一句。
 * 同一局同一档读回来是同一条 —— 不消耗 state.rng，不影响确定性测试。
 *
 * 优先级：同行（关门/服气）> 赛事 > 段位 > 袋装 > 街面 > 开张 > 日常。
 * 越靠前越像「今天真的变了」的事；日常兜底保证天天有报。
 */

export interface NewsItem {
  /** 模板 id（批 MB20′ 起要认得出是哪条报带来的乘数；老档没这一格） */
  id?: string;
  month: number;
  day: number;
  /** 报上那一行（已替换店名、街名、段位、同行名） */
  text: string;
  kind: NewsKind;
  kairo: string;
  /** 这条报今天就顶用的乘数（没有 = 只读不改账） */
  effect?: NewsEffect;
}

/**
 * 正在生效的那条乘数：报上写的再带上「哪一天算数」。
 *
 * 只存一个绝对日，不存剩余天数 —— 天数一过，`activeNewsEffect` 自己就认不出它了，
 * 不需要任何清理代码，也不会出现「两天叠着」的中间态。
 */
export interface ActiveNewsEffect extends NewsEffect {
  /** 生效的那一个绝对日（= 报上那天的次日） */
  day: number;
  /** 这条乘数取自哪条报 */
  newsId: string;
}

function hash(s: string): number {
  return hashString(s);
}

function ofKind(kind: NewsKind): NewsDef[] {
  const pool = NEWS.filter((n) => n.kind === kind);
  return pool.length > 0 ? pool : NEWS.filter((n) => n.kind === "plain");
}

/** 今天该写哪一类 —— 条件全部来自已有状态，不新增任何计数 */
export function newsKindOf(state: GameState): NewsKind {
  const rivals = state.rivals ?? [];
  if (rivals.some((r) => r.closed)) return "rival";
  if (rivals.some((r) => r.pacified) && state.day % 2 === 0) return "rival";
  if (state.contest && state.contest.lastMonth === state.month) return "contest";
  if (state.gradeLevel >= 2) return "grade";
  if (state.pack) return "pack";
  if ((state.streets ?? []).length >= 1) return "street";
  if (state.tally.bowls < 40) return "open";
  return "plain";
}

function fill(line: string, state: GameState): string {
  const lastStreet = (state.streets ?? [])
    .map((id) => streetById(id)?.name ?? "")
    .filter((x) => x)
    .slice(-1)[0];
  const rival = (state.rivals ?? []).find((r) => !r.closed) ?? (state.rivals ?? [])[0];
  const grade = gradeOf(state.gradeLevel);
  return line
    .replaceAll("{街}", lastStreet ?? "这条巷")
    .replaceAll("{店}", state.shopName && state.shopName.length > 0 ? state.shopName : "这间粉店")
    .replaceAll("{段}", grade?.title ?? "摆摊仔")
    .replaceAll("{同行}", (rival ? RIVAL_BY_ID.get(rival.id)?.name : undefined) ?? "隔壁那家");
}

/** 生成今天这一条（纯函数，不改状态） */
export function todayNews(state: GameState): NewsItem {
  const kind = newsKindOf(state);
  const pool = ofKind(kind);
  const def = pool[hash(`${state.playerId}:${state.month}:${state.day}:${kind}`) % pool.length]!;
  return {
    id: def.id,
    month: state.month,
    day: state.day,
    text: fill(def.line, state),
    kind: def.kind,
    kairo: def.kairo,
    ...(def.effect ? { effect: def.effect } : {}),
  };
}

/**
 * 打烊时调用：写进 state.news，只留最近几条。
 *
 * 批 MB20′（解 P892）：报上那条要是带乘数，就顺手把「生效日 = 报上那天的次日」
 * 记进 `state.newsEffect`。为什么是次日：报是打烊时写的，头一个读到它的人是明天
 * 开门那会儿的老板 —— 乘数落在明天，句子也落在明天。
 */
export function pushNews(state: GameState): NewsItem {
  const item = todayNews(state);
  const list = [...(state.news ?? []), item];
  state.news = list.slice(-NEWS_KEEP);
  state.newsEffect = item.effect
    ? { day: dayIndex(item.month, item.day) + 1, newsId: item.id ?? "", ...item.effect }
    : null;
  return item;
}

/** 倒序：最新的在最上面 */
/**
 * 练满一支时在报上留一行（批次十一：外部回声）。
 *
 * 只写「练成了」这一件事，不报数字、不给奖励 —— 报纸是读的。
 */
export function pushSkillNews(state: GameState, branchName: string): NewsItem {
  const pool = NEWS.filter((n) => n.kind === "skill");
  const tpl = pool[Math.abs(hash(`${state.playerId}:skill:${branchName}:${state.month}:${state.day}`)) % pool.length]!;
  const street = state.streets?.[0] ? (streetById(state.streets[0])?.name ?? state.district) : state.district;
  const item: NewsItem = {
    id: tpl.id,
    month: state.month,
    day: state.day,
    text: tpl.line.replace("{店}", state.shopName).replace("{街}", street),
    kind: "skill",
    kairo: tpl.kairo,
  };
  state.news = [...(state.news ?? []), item].slice(-NEWS_KEEP);
  return item;
}

export function newsList(state: GameState): NewsItem[] {
  return [...(state.news ?? [])].reverse();
}

export function latestNews(state: GameState): NewsItem | null {
  const list = state.news ?? [];
  return list.length === 0 ? null : list[list.length - 1]!;
}

export function newsSummary(state: GameState): string {
  const n = (state.news ?? []).length;
  return n === 0 ? "还没出过报" : `最近 ${n} 天`;
}

/**
 * 今天还在生效的那条乘数；没有就 null。
 *
 * 「生效」只有一条判据：乘数记的那个绝对日 == 今天。所以 ——
 *   - 报上那天不生效（还没到今天），
 *   - 明天也不生效（那个日子已经翻过去了），
 *   - 读档/换月/换区都不影响它，因为它只认日序号。
 */
export function activeNewsEffect(state: GameState): ActiveNewsEffect | null {
  const e = state.newsEffect;
  if (!e) return null;
  return e.day === dayIndex(state.month, state.day) ? e : null;
}

/**
 * 报上那件事额外招来/劝走的散客（批 MB21′，解 P913）。
 *
 * 老档读回来没有 attract 这一格（save.ts 的 activeNewsEffectOf 只认四格），
 * 所以按 newsId 回查数据表 —— 不新增存档字段，读档后这一层照样在。
 */
function attractOf(e: ActiveNewsEffect): number {
  if (typeof e.attract === "number") return e.attract;
  return newsById(e.newsId)?.effect?.attract ?? 0;
}

/** 客流倍率（挂进 spawnChanceAt 那条链，demandPerDay 跟着一起动） */
export function newsDemandMult(state: GameState): number {
  const e = activeNewsEffect(state);
  if (!e) return 1;
  const demand = e.line === "demand" ? e.pct : 0;
  return 1 + demand + attractOf(e);
}

/** 料钱倍率（挂进每碗成本，marketCostFactor 旁边那一项） */
export function newsCostFactor(state: GameState): number {
  const e = activeNewsEffect(state);
  return e && e.line === "cost" ? 1 + e.pct : 1;
}

/**
 * 面板上那一句：「因为报上写了《酸笋涨价》，今天料钱 +8%」。
 *
 * 一个字都不写死 —— 报上那件事的名字与幅度都从 `state.newsEffect` 来，
 * 改数据就改句子，界面不用跟着动。
 */
export function newsEffectWords(state: GameState): string {
  const e = activeNewsEffect(state);
  if (!e) return "";
  const pct = Math.round(e.pct * 100);
  const sign = pct > 0 ? "+" : "−";
  const what = e.line === "demand" ? "客流" : "料钱";
  const base = `因为报上写了《${e.topic}》，今天${what} ${sign}${Math.abs(pct)}%`;
  const attract = Math.round(attractOf(e) * 100);
  if (attract === 0) return base;
  const tail =
    attract > 0
      ? `；报上这一条还多招来 ${Math.abs(attract)}% 的客`
      : `；报上这一条还劝走了 ${Math.abs(attract)}% 的客`;
  return base + tail;
}

/** 报上的日期写法：一月三日 */
const CN_NUM = ["零", "一", "二", "三", "四", "五", "六", "七", "八", "九"];
function cnNum(n: number): string {
  if (n < 10) return CN_NUM[n]!;
  if (n === 10) return "十";
  if (n < 20) return `十${CN_NUM[n - 10]}`;
  const tens = Math.floor(n / 10);
  const ones = n % 10;
  return `${CN_NUM[tens]}十${ones === 0 ? "" : CN_NUM[ones]}`;
}

export function newsDate(item: NewsItem): string {
  return `${cnNum(item.month + 1)}月${cnNum(item.day)}日`;
}
