import { MARKET_BY_ID, MARKETS, type MarketDef, type MarketId } from "../data/market";
import { calendarMonthOf } from "../data/months";
import { goodFixesApplied } from "./goods";
import { hedgedMarketIds, leanedMarketIds } from "./invest";
import { hashString } from "./rng";
import type { GameState } from "./state";

/** 行情乘数相加之后的硬上限：任何一天的效果都夹在 ±35% 内（账本 P154 的要求） */
export const MARKET_CAP = 0.35;

/** 一年十二个月，给「不写 months = 全年」用 */
const ALL_MONTHS: readonly number[] = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12];

/**
 * 这条行情能在哪几个月出现（不写 `months` 就是全年）。
 *
 * 批 BZ′ 之前这张表就在 `game/src/data/market.ts` 里那个 `when` 文案旁边，
 * 但它是**另一份**手写数组（`SEASON`），跟 `when` 各写一遍 ——
 * 两条真相会漂：`schoolOpen` 的闸是 `[3, 9]`，文案却只写「九月一号前后」，
 * 三月真会来，玩家看不到。现在月份只有一份（`data/market.ts` 的 `months`），
 * 这里只负责读。
 */
export function seasonMonthsOf(def: MarketDef): readonly number[] {
  return def.months && def.months.length > 0 ? def.months : ALL_MONTHS;
}

/** 这条行情这个**自然月**（1–12）会不会来 */
export function isMarketInSeason(def: MarketDef, month: number): boolean {
  return seasonMonthsOf(def).includes(month);
}

/**
 * 这条行情在这个**绝对月**会不会来（`state.month` 是 0–35，直接喂进来）。
 *
 * 批 EA′ 修的 P627：这一族函数原来只是 `isMarketInSeason(def, state.month)` ——
 * 拿 0–35 的绝对月去比 1–12 的月份表。第一年还能对上（0 比 1 之外的月份全 false，
 * 但 `months` 里总有…见下），从第二年起整张表都对不上：
 * 绝对月 12 起，`includes()` 只剩「12 月」那一条能中，一月的池子直接空掉 ——
 * 玩家第二年一月会遇到「街上什么都没发生」，之后只有寒潮这一条。
 *
 * 和批 CA′ 在 `sim/events.ts` 修的是同一个错（那边也漏过、也修过）。
 * 这次把「换算」收成 `At` 后缀的两个函数，`sim/market.ts` 里**不许**再直接调
 * `isMarketInSeason(` / `isMarketOnDay(` —— 由 `tools/gate/ea_probe.py` 盯着。
 */
export function marketInSeasonAt(def: MarketDef, month: number): boolean {
  return isMarketInSeason(def, calendarMonthOf(month));
}

/** 不写 `dayWindow` 就是整月都可能（1–30，与 `state.day` 同口径） */
const ALL_DAYS: readonly [number, number] = [1, 30];

/** 这条行情在这个月的那几号来（闭区间） */
export function marketDayWindow(def: MarketDef): readonly [number, number] {
  return def.dayWindow ?? ALL_DAYS;
}

/**
 * 这条行情今天会不会来 —— 月份闸与日子闸**两半都要过**（批 DB′，解 P615）。
 *
 * 为什么要有第二半：`payday` 的文案从批次三起就写「每月十号前后」，
 * 可代码里只有月份闸（全年），于是整月任何一天都可能抽到它 ——
 * 玩家记不住哪天是发薪日，也没法提前把料备好。`qingming`、`dragonBoat` 同理。
 *
 * 只判「这一号在不在窗口里」，**不动池子也不动抽签的盐**：池子一变，
 * 每一天的下标都会整体错位（连与日子无关的那些天也换行情），
 * 那样就说不清「四种子为什么变」了。窗口外抽到的那一天，结果是「今天没行情」。
 */
/** 这一号在不在它的日子窗口里（不看月份） */
function inDayWindow(def: MarketDef, day: number): boolean {
  const [from, to] = marketDayWindow(def);
  return day >= from && day <= to;
}

/** 这条行情这个**自然月**的这一天会不会来 */
export function isMarketOnDay(def: MarketDef, month: number, day: number): boolean {
  if (!isMarketInSeason(def, month)) return false;
  return inDayWindow(def, day);
}

/**
 * 这条行情在这**个绝对月的这一天**会不会来（`state.month` / `state.day` 直接喂进来）。
 *
 * 与 `marketInSeasonAt` 同一件事的日用版：月份先换算成自然月，日子与 `state.day` 同口径（1–30）。
 * 注意这里**只管「来不来」**，不碰池子也不碰抽签的盐（`hasMarketAt` / `roll` 里那句
 * `${month}:${day}` 一个字没改）—— 盐一变，每一天的下标整体错位，就说不清四种子为什么变了。
 */
export function marketOnDayAt(def: MarketDef, month: number, day: number): boolean {
  if (!marketInSeasonAt(def, month)) return false;
  return inDayWindow(def, day);
}

/**
 * 每条行情能在哪些月份出现（按 id 查）。
 *
 * 保留这个导出名，是因为它是批次三起的公开说法；现在它**派生自数据**，
 * 不再手写 —— 谁要按 id 问「这条几月来」，答案与 `MARKETS[i].months` 永远一致。
 */
export const SEASON: Record<MarketId, readonly number[]> = Object.fromEntries(
  MARKETS.map((m) => [m.id, seasonMonthsOf(m)]),
) as Record<MarketId, readonly number[]>;

/** 每天有行情的概率：太平凡了就不叫「行情」（每三天来一天左右） */
const MARKET_CHANCE = 0.34;

function roll(state: GameState, salt: string): number {
  // hashString 给的是 32 位无符号整数，这里折回 0–1
  return hashString(`${state.playerId}:market:${state.month}:${state.day}:${salt}`) / 4294967296;
}

/** 今天有没有行情、是哪一条（**不消耗 state.rng** —— 与街坊报同一个做法） */
/**
 * 配对的权重（批 B″）：好事只按六成算。
 *
 * 定六成的理由：它要「抵一抵」，不能「抹平」。停水 −16% 撞上发薪日 +16%
 * 只剩 −3.4%，玩家能感觉到这一天不至于白过，可也不会觉得停水没影响。
 */
const PAIR_WEIGHT = 0.6;

/**
 * 配对那条不在季的时候，不配（批 BZ′ 改的，原来是「退回赶圩」）。
 *
 * 原来的兜底写的是 `PAIR_FALLBACK = "marketRush"`：修路撞上八月（开学在三月和九月），
 * 就硬把「赶圩日」摁上去当那件好事。理由站不住 —— 玩家看到的是「修路围挡 · 好在今天还赶圩日」，
 * 可那天根本不是圩日：文案在替一个不存在的街面背书。
 *
 * 换了之后：配对那行直接不出现（`marketPairWords` 返回空串），那天的坏处照全额吃。
 * 12 个月 × 31 天 × 4 个种子实测：159 个配对日里有 39 天（24.5%）走这条兜底，
 * 全是「修路 → 赶圩」；改完这 39 天少一份 `+28% × 0.6 = +16.8%` 的进店，
 * 也就是四种子里的营收会往下掉一点 —— 这是本批唯一动经济的地方，掉多少见交接。
 */

function hasMarketAt(month: number, day: number, seed: string): boolean {
  return hashString(`${seed}:market:${month}:${day}:has`) / 4294967296 <= MARKET_CHANCE;
}

/**
 * 抽一条：先按老办法抽，抽到被买断的那条才改抽（批 BB′）；
 * 最后再把「买了趁势的那条」摁到台面上（批 BD′）。
 *
 * 为什么不直接把被买断的那条从 `pool` 里剔掉：剔池子会让**每一天**的下标整体错位，
 * 哪怕那天的行情本来与对冲无关 —— 存档里「昨天预告的是赶圩，今天变成了台风」。
 * 所以这里走「先抽、抽中了才避让」：没买对冲的日子与原来自洽（替身不买门路，
 * 数字逐位不变），买了对冲的日子只会少那一条。
 *
 * 趁势（`leaned`）排在避让之后：它买的是「一定来」，所以只要那天**本来就有行情**，
 * 就把那条好行情摁上去；那天本来没行情（`hasMarketAt` 判掉），它也不会凭空造一天出来
 * —— 否则买一次趁势就等于「三天必定有行情」，那是加天数，不是换行情。
 * 用 `pool.find` 而不是直接 `MARKET_BY_ID.get`：好行情要是那个月不在季（开学在九月、
 * 东博会在九月），宁可按原样走，也不抽一条季节外的天气出来。
 */
function pickMarketAt(
  month: number,
  day: number,
  seed: string,
  hedged: ReadonlySet<MarketId> = new Set(),
  leaned: ReadonlySet<MarketId> = new Set(),
): MarketDef | null {
  const pool = MARKETS.filter((m) => marketInSeasonAt(m, month));
  if (pool.length === 0) return null;
  const r = hashString(`${seed}:market:${month}:${day}:pick`) / 4294967296;
  let picked = pool[Math.floor(r * pool.length) % pool.length] ?? null;
  if (picked && hedged.has(picked.id)) {
    // 抽中了被买断的那条：从剩下的里再抽一次（换一个盐，免得与原来同一条）
    const rest = pool.filter((m) => !hedged.has(m.id) && marketOnDayAt(m, month, day));
    if (rest.length === 0) return null;
    const r2 = hashString(`${seed}:market:${month}:${day}:hedge`) / 4294967296;
    picked = rest[Math.floor(r2 * rest.length) % rest.length] ?? null;
  }
  // 日子闸（批 DB′）：池子与抽签盐都没动，只在最后判「这一号到底来不来」。
  // 排在趁势之前：那天抽到的是窗口外的行情，今天本来就该没行情 ——
  // 趁势买的是「本来有行情的那天，摁成这条」，不能把没行情的日子复活。
  if (picked && !marketOnDayAt(picked, month, day)) return null;
  if (picked && leaned.size > 0) {
    // 趁势买的是「一定来」：可它要是那几天才有的行情（发薪日、清明、端午），
    // 今天不在它的日子窗口里，就摁不上去 —— 摁上去等于替一个不存在的日子背书。
    const wanted = pool.find((m) => leaned.has(m.id) && marketOnDayAt(m, month, day));
    if (wanted) picked = wanted;
  }
  return picked;
}

/** 某一天（不一定是今天）的行情：给「明天」的预告用，不碰 state.rng */
export function marketOnDay(state: GameState, month: number, day: number): MarketDef | null {
  if (!hasMarketAt(month, day, state.playerId)) return null;
  // 预告看的是「那一天还剩几天对冲／趁势」，不是今天
  const ahead = Math.max(0, (month - state.month) * 30 + (day - state.day));
  return pickMarketAt(
    month,
    day,
    state.playerId,
    hedgedMarketIds(state, ahead),
    leanedMarketIds(state, ahead),
  );
}

export function todayMarket(state: GameState): MarketDef | null {
  if (roll(state, "has") > MARKET_CHANCE) return null;
  const pool = MARKETS.filter((m) => marketInSeasonAt(m, state.month));
  if (pool.length === 0) return null;
  const idx = Math.floor(roll(state, "pick") * pool.length) % pool.length;
  let picked = pool[idx] ?? null;
  const hedged = hedgedMarketIds(state);
  if (picked && hedged.has(picked.id)) {
    const rest = pool.filter((m) => !hedged.has(m.id) && marketOnDayAt(m, state.month, state.day));
    if (rest.length === 0) return null;
    const idx2 = Math.floor(roll(state, "hedge") * rest.length) % rest.length;
    picked = rest[idx2] ?? null;
  }
  const leaned = leanedMarketIds(state);
  // 日子闸（批 DB′）：同 `pickMarketAt` —— 窗口外抽到，今天就是没行情；
  // 顺序也照它，闸在趁势之前（不然花钱买的「一定来」会把没行情的日子复活）。
  if (picked && !marketOnDayAt(picked, state.month, state.day)) return null;
  if (picked && leaned.size > 0) {
    const wanted = pool.find((m) => leaned.has(m.id) && marketOnDayAt(m, state.month, state.day));
    if (wanted) picked = wanted;
  }
  return picked;
}

/** 今天的行情（给界面与接线读） */
export function marketOf(state: GameState): MarketDef | null {
  return todayMarket(state);
}

/**
 * 今天跟坏事配在一起的那件好事（批 B″，解 P320）。
 *
 * 只给填了 `pair` 的行情算；配对那条要是当月不在季（比如八月撞上修路，
 * 「开学」在三月和九月），**就不配** —— 见上面那段「为什么不退回赶圩」。
 */
export function pairedMarketOf(state: GameState): MarketDef | null {
  const m = marketOf(state);
  if (!m || !m.pair) return null;
  const def = MARKET_BY_ID.get(m.pair);
  if (!def || !marketOnDayAt(def, state.month, state.day)) return null;
  return def;
}

/**
 * 明天的行情（解 P339：配对是当天的，玩家昨天看不出「明天会配哪条」）。
 *
 * 南宁人天天看天气预报，所以「预告一条」不是作弊；预告只给名字，
 * 不给乘数，也不保证玩家能拿它做什么。
 */
export function tomorrowMarketOf(state: GameState): MarketDef | null {
  const day = state.day + 1;
  const month = day > 30 ? state.month + 1 : state.month;
  return marketOnDay(state, month, day > 30 ? 1 : day);
}

/** 明天那条行情配的好事（配对那条不在季就不配，同今天） */
export function tomorrowPairOf(state: GameState): MarketDef | null {
  const day = state.day + 1;
  const month = day > 30 ? state.month + 1 : state.month;
  const m = tomorrowMarketOf(state);
  if (!m || !m.pair) return null;
  const def = MARKET_BY_ID.get(m.pair);
  if (!def || !marketOnDayAt(def, month, day > 30 ? 1 : day)) return null;
  return def;
}

/** 「明天：停水（配发薪日）」—— 没有就返回空串 */
export function tomorrowMarketWords(state: GameState): string {
  const m = tomorrowMarketOf(state);
  if (!m) return "";
  const pair = tomorrowPairOf(state);
  return pair ? `明天：${m.name}（配${pair.name}）` : `明天：${m.name}`;
}

export interface MarketTotals {
  attract: number;
  patience: number;
  wallet: number;
  cost: number;
}

const clampCap = (v: number): number => Math.max(-MARKET_CAP, Math.min(MARKET_CAP, v));

/** 今天所有行情叠起来的总效果（每条一条，同向相加后夹 ±35%） */
export function marketTotals(state: GameState): MarketTotals {
  const m = marketOf(state);
  if (!m) return { attract: 0, patience: 0, wallet: 0, cost: 0 };
  const pair = pairedMarketOf(state);
  const sum = (a?: number, b?: number): number =>
    (a ?? 0) + (b ?? 0) * PAIR_WEIGHT;
  const totals = {
    attract: sum(m.effect.attractPct, pair?.effect.attractPct),
    patience: sum(m.effect.patiencePct, pair?.effect.patiencePct),
    wallet: sum(m.effect.walletPct, pair?.effect.walletPct),
    cost: sum(m.effect.costPct, pair?.effect.costPct),
  };
  // 借两桶水（批 B″）：停水那条的进店惩罚从 −16% 收回到 −6%
  if (m.id === "waterCut" && goodFixesApplied(state, "waterCut")) {
    totals.attract = -0.06;
  }
  return {
    attract: clampCap(totals.attract),
    patience: clampCap(totals.patience),
    wallet: clampCap(totals.wallet),
    cost: clampCap(totals.cost),
  };
}

/** 进店倍率 */
export function marketAttractMult(state: GameState): number {
  return 1 + marketTotals(state).attract;
}

/** 耐心倍率 */
export function marketPatienceMult(state: GameState): number {
  return 1 + marketTotals(state).patience;
}

/** 钱包倍率（客人愿意花多少） */
export function marketWalletMult(state: GameState): number {
  return 1 + marketTotals(state).wallet;
}

/** 料钱倍率 */
export function marketCostFactor(state: GameState): number {
  return 1 + marketTotals(state).cost;
}

/** 「回南天 · 进店 −12% · 耐心 +10%」这样一行话（界面与钩子用） */
/** 「偏偏今天还发薪」这类一句（界面挂在行情后面） */
export function marketPairWords(state: GameState): string {
  const m = marketOf(state);
  const pair = pairedMarketOf(state);
  if (!m || !pair) return "";
  if (m.id === "waterCut" && goodFixesApplied(state, "waterCut")) {
    return "借到了水，人还没散";
  }
  return `好在今天还${pair.name}`;
}

export function marketWords(def: MarketDef): string {
  const parts: string[] = [];
  const e = def.effect;
  const pct = (v: number): string => `${v > 0 ? "+" : "−"}${Math.round(Math.abs(v) * 100)}%`;
  if (e.attractPct) parts.push(`进店 ${pct(e.attractPct)}`);
  if (e.patiencePct) parts.push(`耐心 ${pct(e.patiencePct)}`);
  if (e.walletPct) parts.push(`客单价 ${pct(e.walletPct)}`);
  if (e.costPct) parts.push(`料钱 ${pct(e.costPct)}`);
  return parts.join(" · ");
}

/** 今天一行话：有行情就点名，没有就说「今天街上没什么事」 */
export function marketSummary(state: GameState): string {
  const m = marketOf(state);
  if (!m) return "今天街上没什么特别的";
  return `${m.name} · ${marketWords(m)}`;
}

export const MARKET_TOTAL = MARKETS.length;

export function marketById(id: string): MarketDef | undefined {
  return MARKET_BY_ID.get(id);
}
