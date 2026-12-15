import {
  ARCHETYPE_BY_ID,
  CUSTOMER_ARCHETYPES,
  LIKE_DIMS_ORDER,
  LIKE_LABELS,
  likeValueLabel,
  type CustomerArchetype,
  type CustomerPrefs,
  type LikeDim,
} from "../data/customers";
import { noteOffBook } from "./offbook";
import { FLOW, GAS_PER_BOWL_YUAN } from "../data/balance";
import { unlock } from "./collection";
import { collectGift, maybePickRegular, recordVisit, regularSatisfactionBonus } from "./regulars";
import { FAVOR_GAIN } from "../data/favor";
import { addFavor, addFavorFree, favorAttractMult } from "./favor";
import { nextFloat } from "./rng";
import { isUnlocked, queueMaxOf } from "./unlocks";
import type { RecipeScore } from "./score";
import { costMultiplier, patienceMultiplier, serveMultiplier, serveParallel, surveyRate } from "./staff";
import { equipCostMultiplier, equipServeMultiplier } from "./equipment";
import { costFactorOfKind, seasonBonusOfKind, serveFactorOfKind } from "./noodles";
import { shopAttractMultiplier, shopCharmBonus, shopPatienceMultiplier } from "./shop";
import { demandCapOf, districtEnergy } from "./district";
import { streetAttractMult, streetGiftMult, streetPatienceMult } from "./streets";
import { tierRemark } from "./tier";
import { giftTalkOf } from "./talk";
import { noteTick, rememberNoodle } from "./notebook";
import { rememberToppings, xpPickyEase } from "./topping-xp";
import { stageMinutes } from "./equipment";
import { gearAttractMult, gearCostFactor, gearPatienceMult, gearSatBonus, gearServeFactor } from "./gear";
import {
  marketAttractMult,
  marketCostFactor,
  marketPatienceMult,
  marketTotals,
  marketWalletMult,
} from "./market";
import { investAttractMult } from "./invest";
import { newsCostFactor, newsDemandMult } from "./news";
import { signatureDrawMult, signatureTakeawayEvery } from "./signature";
import { goodsAttractMult, goodsPatienceMult } from "./goods";
import { slotPatienceMult } from "./slots";
import { slotAttractMult } from "./slots";
import { priceWarMult } from "./price-war";
import { localCostFactor, localPatienceMult, localSideCostFactor } from "./local";
import { styleAttractMult, stylePatienceMult, styleSatBonus } from "./style";
import { flavorCostFactor, flavorHits, flavorPatienceMult, flavorSatBonus, flavorServeFactor } from "./flavor";
import { pairCostFactor, pairPatienceMult, pairSatBonus, pairServeFactor } from "./pairing";
import { bowlCostFactor, bowlPatienceMult, bowlSatBonus, bowlServeFactor } from "./bowl";
import { masterServeFactor } from "./master";
import { specialtySatBonus } from "./specialty";
import { rollTier, tierBudgetPct, tierPatiencePct, tierRepWeight, tierSatPenalty } from "./guest-tier";
import { tierById } from "../data/guest-tier";
import { pickSides, recordSides } from "./sides";
import { absMinuteOf } from "./frenzy";
import { mainById, portionOf } from "../data/mains";
import {
  cheapestPrice,
  currentDish,
  dishPrice,
  menuBestTaste,
  menuStoreScore,
  pickDish,
  recordDishSale,
  scoreDish,
} from "./menu";
import { priceTolerance } from "./score";
import { CHANNEL_TASTE_CEIL, TASTE_FACTOR_CAP } from "../data/score-table";
import {
  FRENZY_MIN_SAT,
  frenzyAura,
  frenzyBudgetBoost,
  frenzyPoolBoost,
  frenzyServeBoost,
  frenzySpawnBoost,
  frenzyTick,
} from "./frenzy";
import type { GameState, QueueCustomer, Recipe } from "./state";

/**
 * 一天 120 个游戏分钟。默认时钟 1 游戏分钟 = 1 秒 → 2 分钟一天；
 * HUD 有 ×4 / ×8 / ×16 倍速，×8 下 15 秒一天、7.5 分钟一月。
 * 这是开罗式经营节奏的手感区间 [COMMON, MED]。
 */
export const DAY_MINUTES = 120;
/** 基础同时能坐几桌；扩建后看 state.venue.seats */
export const SEATS = 4;
/** 基础候餐区上限，对应 HUD 的 0/8 */
export const QUEUE_MAX = 8;
/** 一口灶、没有厨师时出一碗要几分钟。这是排队产生的真正瓶颈。 */
export const SERVE_MINUTES = 6;

/** 早餐 / 午市 / 下午 / 晚市，每段等分，基础进店概率（每分钟） */
const DAYPART_CHANCE = [0.18, 0.42, 0.1, 0.36] as const;

/**
 * 4 个风味热度的只读投影，避免 customer 反向依赖 data/events 的 TrendKey。
 * 结构溯源：开罗不是「食材热度条」，而是每个顾客原型自带 4 类风味的喜好度
 * （customer 表每行末 4 列：Student 25/25/0/0、Businessman 0/30/30/0，topics 说明共 4 种汤）。
 */
export interface TrendView {
  sourBamboo: number;
  douchi: number;
  porkOffal: number;
  broth: number;
}

function clamp(v: number, lo: number, hi: number): number {
  return v < lo ? lo : v > hi ? hi : v;
}

/** 问出口味一维需要攒满的进度 */
export const SURVEY_TARGET = 100;

/**
 * 汤种 = 汤底 8 参里占优的那一维。
 *
 * 对应开罗 SoupRecipe.GetFeatureIndex / GetFeatureName：配方只存 param_[8]，
 * 「汤种」是派生值，不是独立字段；Customer.IsLikeSoup(int soup) 拿它做整数相等判定。
 * 平局取下标小的那一维（确定性）。
 */
export function soupFeatureIndex(soup: readonly number[]): number {
  let best = 0;
  for (let i = 1; i < soup.length; i++) {
    if ((soup[i] ?? 0) > (soup[best] ?? 0)) best = i;
  }
  return best;
}

/**
 * 开罗 data.Customer.IsLikeNoodles(int thick, int shape) / IsLikeSoup(int soup) 的对应物：
 * 三维逐项相等即命中，返回命中的维度。
 */
export function likeHitsOf(recipe: Recipe, prefs: CustomerPrefs): LikeDim[] {
  const hits: LikeDim[] = [];
  if (Math.round(recipe.noodle[5] ?? -1) === prefs.thick) hits.push("thick");
  if (Math.round(recipe.noodle[6] ?? -1) === prefs.shape) hits.push("shape");
  if (soupFeatureIndex(recipe.soup) === prefs.soup) hits.push("soup");
  return hits;
}

/**
 * 开罗 game.HumanCustomer.GetLikeRamenScore 的对应物：顾客给这碗粉的喜好分（0-100）。
 * 开罗是三维整数相等，所以分数只有 0/33/67/100 四档——不另造连续曲线。
 */
export function likeScoreOf(recipe: Recipe, prefs: CustomerPrefs): number {
  return prefMatch(recipe, prefs);
}

/**
 * 把「近期被炒热的味道」折算成客群构成偏移，对应开罗的 LikeFound 机制：
 * 原型偏好的汤种被炒热，权重涨得越多，其他原型相对被稀释。
 * 热潮全 0 时所有原型乘同一个 0.75，相对权重不变——开局零侵入。
 * 汤种 → 热潮键的映射：0 酸笋 / 1 豆豉 / 2 猪杂 / 4 鲜（老友汤）；其余四维无对应热潮。
 */
const SOUP_TREND: Partial<Record<number, keyof TrendView>> = {
  0: "sourBamboo",
  1: "douchi",
  2: "porkOffal",
  4: "broth",
};

export function trendAffinity(c: CustomerArchetype, t: TrendView): number {
  const key = SOUP_TREND[c.prefs.soup];
  const v = key ? t[key] : 0;
  return 0.75 + (v / 100) * 0.5;
}

/**
 * 试玩二轮 F9：谁来吃，得跟时段对得上。
 * 原来 `part` 只用来定「几分钟来一个人」——早市与宵夜来的是同一批随机原型，
 * 于是天没亮的街边摊也能等到网红主播，晚上十点还会来早班环卫。
 *
 * 这张表只调权重，不改 `weight` 的本义（谁本来就是常客），也不碰任何人物的预算与耐心：
 * 0 早市 / 1 上午 / 2 午后 / 3 晚市。表里没写的人 = 1.0（不分时段）。
 */
/** 开关：见上面那段实测说明，等分时段定价落地再打开 */
const DAYPART_BIAS_ENABLED = false;

const DAYPART_BIAS: Record<number, Record<string, number>> = {
  0: { office: 1.3, worker: 1.3, taxi: 1.2, rider: 1.1, sanitation: 1.1, student: 0.8, nightowl: 0.5, ktv: 0.5 },
  1: { office: 1.25, auntie: 1.25, parent: 1.2, teacher: 1.15, boss: 1.1, nightowl: 0.6, ktv: 0.6 },
  2: { student: 1.4, college: 1.35, grandma: 1.2, fitness: 1.1, office: 0.9, ktv: 0.7 },
  3: { nightowl: 1.5, ktv: 1.4, couple: 1.2, streamer: 1.15, worker: 1.1, vendor: 1.1, sanitation: 0.7, parent: 0.8 },
};

/** 按权重挑一个原型。只用传入的 rng，保证确定性。 */
function pickArchetype(roll: number, trend: TrendView, part: number): CustomerArchetype {
  const bias = DAYPART_BIAS_ENABLED ? (DAYPART_BIAS[part] ?? {}) : {};
  const wOf = (c: CustomerArchetype): number => c.weight * trendAffinity(c, trend) * (bias[c.id] ?? 1);
  let total = 0;
  for (const c of CUSTOMER_ARCHETYPES) total += wOf(c);
  let acc = 0;
  const target = roll * total;
  for (const c of CUSTOMER_ARCHETYPES) {
    acc += wOf(c);
    if (target <= acc) return c;
  }
  return CUSTOMER_ARCHETYPES[CUSTOMER_ARCHETYPES.length - 1] as CustomerArchetype;
}

/**
 * 人气倍率。
 *
 * 开罗用 StoreInfo.popularValue_ / AddStoreParamPopular / effectPopular_ 让「人气」持续成长，
 * 客流随人气走高，不是一个 0-5 的硬顶；REA 原来的 reputation 封顶 5，
 * 导致日客流永远卡在 ~32 人，加灶加人都不增营收。
 * 这里用累计接待量做人气代理（1 → 5 倍），不新增存档字段。
 * 公式是自定标定，不是开罗原值 [INFERRED, MED]。
 */
function popularityMultiplier(state: GameState): number {
  return 1 + Math.min(4, state.totalCustomers / 600);
}

/**
 * 味道能撑起的价格倍率（开罗 Rarity 的位置）。
 * 实现已移到 `sim/score.ts`（菜单要按款判「这人买不买得起」，两边共用一个公式），
 * 这里 re-export 保持 HUD 等旧 import 不改。
 */
export { priceTolerance };

/** 口碑越高、门店综合分越高、摆件越多、人气越旺，进店越密 */
function spawnChance(state: GameState): number {
  const part = Math.min(3, Math.floor(state.flow.minuteOfDay / (DAY_MINUTES / 4)));
  return spawnChanceAt(state, part);
}

/**
 * 某一段（0–3）里一分钟来人的概率（批 AN′：把它拆出来，是为了算「一天大概来多少人」）。
 *
 * 为什么要算这个数：`capacityOf` 一直只比「灶 / 座位 / 总闸」三项取小，
 * 于是 4 座时说「灶最紧，日上限 60 碗」—— 可实测这一天能卖 76 碗。
 * 真正卡住的是**来的人就这么些**（开局约 120 人/天），不是灶也不是座位。
 * 少算这一项，钩子就会把人往「加灶」上带（P443）。
 */
/**
 * 热卖与街坊报叠在一起时的客流上限（批 MB21′，解 P900）。
 *
 * **病根**：两个乘数在 `spawnChanceAt` 里是**分开相乘**的 —— 热卖 ×1.45 碰上
 * 「街坊报」+12% 就是 ×1.62，来客比灶口多出一大截，全在门口走掉；
 * 玩家看到的是「我按了热卖，营收反而掉了」（种子1 中段实测 −38.7%，见 P907 归因）。
 *
 * 现在两者先乘、再压到 `SPAWN_BOOST_CAP`：多来的人仍然更多，但不会多到
 * 「排队排到街上、走掉一半」那种程度。**只管客流**，不动出餐能力与流失算法。
 */
export const SPAWN_BOOST_CAP = 1.25;

/** 热卖 × 街坊报的合成客流倍率（带上限）。两个都关掉时正好是 1。 */
export function combinedSpawnBoost(state: GameState): number {
  const both = frenzySpawnBoost(state) * newsDemandMult(state);
  return Math.min(both, SPAWN_BOOST_CAP);
}

export function spawnChanceAt(state: GameState, part: number): number {
  const base = DAYPART_CHANCE[Math.max(0, Math.min(3, part))] ?? 0.1;
  const repFactor = 0.35 + (state.reputation / 5) * 0.65;
  // 开罗 `Shop Stats`：人气是**菜单里所有款聚合**的。我们取最好的那款，再按款数给一点奖励。
  const scoreFactor = 0.4 + (menuStoreScore(state) + shopCharmBonus(state)) / 160;
  /**
   * 味道直通来访率（开罗 Charisma I–IV「顾客来访率 +X%」）。
   * 之前味道只能经 满意度→口碑 这条慢通道影响客流，做得好与做得一般拉不开差距；
   * 系数 0.7/1.0/1.3 对应 味道 0/50/100 倍率 [INFERRED, MED]，靠 winnable.probe 校准。
   */
  // 夹顶（P1060）：注释写死 0.7/1.0/1.3 三点，味道 100 就是上限。
  // 不夹的话满配玩家（味道 108）会白拿 1.348（+3.7% 来访率），而这一条是六条通道里唯一
  // 直接乘在客流上的 —— 「夹了就得关掉一条」的第一条。
  const tasteFactor = Math.min(TASTE_FACTOR_CAP, 0.7 + (menuBestTaste(state) / 100) * 0.6);
  return (
    base *
    repFactor *
    scoreFactor *
    tasteFactor *
    shopAttractMultiplier(state) *
    // 街面（M2）：路灯/广告牌/公告栏，以及只在某一段生效的斑马线、球场、棋牌室
    streetAttractMult(state) *
    // 家当（M3）：排风扇把香味吹到街上
    gearAttractMult(state) *
    // 店的样子（A1）：门头好不好看，路过的人愿不愿意进来
    styleAttractMult(state) *
    // 人情（M3b）：今天摆了桌请街坊
    favorAttractMult(state) *
    popularityMultiplier(state) *
    // 区能量（开罗 Sales Areas 2：本区吃腻、别区长肉）
    districtEnergy(state) *
    // 热卖 × 街坊报（批 MB21′，解 P900）：两个乘数合成一道上限，见 combinedSpawnBoost
    combinedSpawnBoost(state) *
    // 南宁行情（批次三）：下雨、赶圩、开学，都在这一天
    marketAttractMult(state) *
    // 比价（批次 4.5）：同行的便宜粉摆在那里，你的价牌贵一点人就少一点
    priceWarMult(state) *
    // 杂货铺（批次 J′）：门口多亮一盏灯、挂块价牌，路过的人多看一眼
    goodsAttractMult(state) *
    // 成套度（批 J′）：门面齐了，巷口一眼看得见这家
    slotAttractMult(state) *
    // 招牌（批 BI′）：门口立着一块自己的牌子，冲着名字来的人多几成。
    // **只算主店**：这个函数只算主店这一间的到店率，分店走 `sim/branches.ts`；
    // 没挂招牌时它是 1（老档逐位不变）。
    signatureDrawMult(state) *
    FLOW.spawnScale *
    // 开局分流（P67）：前七天别把产能压垮
    spawnScaleByDay(state)
  );
}

/**
 * 一天大概会来多少人（批 AN′）。
 *
 * 四段各 `DAY_MINUTES/4` 分钟，乘上该段的每分钟到店概率；再乘「街上门路」那点来访加成。
 * 上限是 `demandCapOf`（区池子：本区就这么多人）。**这不是精确值**，是给「今天最多做几碗」
 * 用的天花板：实测开局座位放到 40 也只卖 120 碗，说明真正卡住的是来客量。
 */
export function demandPerDay(state: GameState): number {
  const perPart = DAY_MINUTES / 4;
  let sum = 0;
  for (let part = 0; part < 4; part += 1) sum += perPart * spawnChanceAt(state, part);
  return Math.min(demandCapOf(state), sum * investAttractMult(state));
}

/**
 * 开局客流分档（P67 / 账本行 50 的方案 A）。
 *
 * 现实里巷口新开的小店，头几天是「街坊来试一口」，不是「半条街的人都来」。
 * 我们原来的配平是首日到店 146 人、产能约 70 碗 —— **一半客人从门口走掉**，
 * 玩家的第一课变成「我做不好」。试玩报告里两个真人都是这么停的。
 *
 * 只压进店频率，不动产能、耐心、钱包：修的是配平，不是难度。
 *
 * **分档是量出来的，不是拍的**（`src/sim/start.probe.ts` + `probe:standin` 对照）：
 * - 「前 3 天 ×0.55」：首日漂亮，但替身种子 1 的月均从 ¥78,485 掉到 **¥62,385**、
 *   热卖从 138 次掉到 **12 次** —— 开局少的那点现金流掐断了热卖正反馈，36 个月都追不回来。
 * - 「只压首日 ×0.55、第 2–7 天 ×0.85」：首日流失 24%（判据 ≤40%），
 *   替身 ¥69,992 / 热卖 151 次 / 成长 ×3.03 / T3 8 月，**没有退化**。
 *
 * 结论：**只压第 1 天**。玩家第一次开门是「街坊来试」，第 2 天街坊会带人来 ——
 * 那天开始该让他练习「接不住」这件事，正是买矮凳、扩门面的动力。
 */
export function spawnScaleByDay(state: GameState): number {
  // 座位系数（批 BH′ / P547）：4 座是基准，少于 4 座按 sqrt 压客流。
  const seatFactor = spawnSeatFactor(state.venue.seats);
  if (state.month !== 0) return seatFactor;
  if (state.day <= 1) return 0.55 * seatFactor;
  if (state.day <= 7) return 0.85 * seatFactor;
  return seatFactor;
}

/** 座位基准：从这里往上不再压客流（替身全程 4 座，所以它的数字一个字节都不会变） */
const SEAT_BASE = 4;

/**
 * 座位系数（批 BH′，解 P545 + P547）：**座位少，街上愿意进来的人就少**。
 *
 * 为什么需要它：线上 97 局真实试玩里 **48 局**选了免费的「街边摊」（2 座），
 * 中位只活 **2 天**、**0 局**活过第 5 天；而 4 座 39 局中位 5 天、6 座 10 局 70% 活过 5 天。
 * 2 座的理论产能 `2 × 120 × 0.9 / 6.6 ≈ 32.7 碗/天`，可原来按 4 座的客流放人进来
 * —— 首日到店 58 人、只能卖 36 碗，**22 个人当场掉头走**（38%）。
 * 玩家看到的是「开门就有人走」，会误判成「我定价错了」，然后调价、然后一天退出。
 * 三轮探针（`_tmp_bh_seat.probe.ts`，种子 1/2/3、同数值只换铺位）：
 * 2 座 D1 卖 36 / 走 22（38%）、4 座 64 / 0、6 座 72 / 0。
 *
 * 为什么是 `sqrt(seats / 4)` 而不是线性：
 * - 线性（2 座 ×0.5）会把首日到店压到 29 人，2 座卖 29 碗 —— 玩家看不到「忙」，
 *   也就没有「接不住要加凳」的动机；sqrt 给 0.707，到店 41 人，仍会排一点队。
 * - 这条系数**不碰产能**（`bottleneck.ts` 的座位闸照旧 32.7 碗）：修的是「来的人比能接的多」
 *   这个配平错位，不是放宽难度。
 * - **`seats >= 4` 恒等于 1.0**（`SEAT_BASE` 之上不压），替身全程 4 座 ⇒ 四种子逐位不变。
 */
export function spawnSeatFactor(seats: number): number {
  if (seats >= SEAT_BASE) return 1;
  return Math.sqrt(Math.max(0, seats) / SEAT_BASE);
}

/**
 * 一分钟里最多来几个人（开罗把「来访率」做成连续量，我们每分钟结算一次，需要上限）。
 * 4 是安全阀：再高就不是嗦粉店，是早高峰地铁站。
 */
const MAX_ARRIVALS_PER_MINUTE = 4;

/**
 * 一分钟里最多出几批（批 AN′ / P445）。
 *
 * 出碗冷却的地板是 0.2 分（`sim/customer.ts` 的 `Math.max(0.2, serveCooldown)`），
 * 一分钟理论最多 5 批；留 6 当兜底，防止某天冷却算出 0 变成死循环。
 */
const MAX_BATCHES_PER_MINUTE = 6;

/**
 * 这位客人是不是「打包带走」（批 AZ′，解 GAP 四轮 A 条的 `takeaway`）。
 *
 * 开罗 `help.txt` 的 More Active Items 系给的是「同时能操作更多」；本作第 9 段的
 * 承诺原话是「每分钟有一成客人打包带走（不占座）」—— 所以这里只有一条效果：
 * **他出碗不吃座位**。碗要出的时间、这人付的钱、满意度，一条都不改。
 *
 * 为什么用 `id % 10` 而不是掷骰子：`arriveOne` 的纪律是「来一个人固定消耗 4 个随机数」
 * （见那里的长注释），多掷一次会让整条 rng 流错位、36 个月全变 —— 那时我们以为在调
 * 打包窗口，其实在掷骰子。客人 id 是单调递增的，取模十就够「一成」，且同一份存档
 * 跑两遍结果一样。
 *
 * **批 BI′：招牌把这一成加宽**。挂在门口的招牌把「端走」从每 10 位 1 个抬到更多
 * （`signatureTakeawayEvery`：挂一块每 8 位 1 个、两块 6 位、三块 4 位）。
 * 没挂招牌时那个函数原样返回 10 ⇒ 老档、四种子在挂招牌之前逐位不变。
 * 这是招牌真正起作用的唯一一条路径 —— 抬产能闸没用（见 `sim/signature.ts` 的长注释）。
 */
/**
 * 行情日（有进店加成的那天）的「端走」密度（批 GA′，解 P638 / P639 的一半）。
 *
 * 量出来的事实（40 个玩家 × 4 座档 × 行情日，第一天）：
 * - 第 9 段之前没有打包窗口：churn **22.02%**、served 67.8、队满流失 19.2、等超时 **0**
 * - 第 9 段之后（一成打包）：churn **3.76%**、served **76.9**、队满流失 2.0
 * - 座位加到 6 / 8：churn 2.52% / 0.00%、served 85.6 / 92.7
 * ⇒ 4 座档的门满不是「耐心不够」，是**座位这一侧到顶**；而「端走」是唯一不改座位、
 * 真能抬产量的通道（他站在窗口拿走，不占桌）。
 *
 * 圩日街上的人本来就行色匆匆，端走的比平日多。所以行情日把密度从 1/10 抬到 1/4
 * （**只在打包窗口解锁后**生效；没解锁时一位都不算，老档与前期逐位不变）。
 *
 * 为什么用 `id % every` 而不是掷骰子：`arriveOne` 的纪律是「来一个人固定消耗 4 个随机数」，
 * 这里多掷一次会让整条 rng 流错位、36 个月全变（见 `isTakeawayGuest` 的长注释）。
 * 客人 id 单调递增，取模是确定性的，同一份存档跑两遍一样。
 */
export const TAKEAWAY_RUSH_EVERY = 4;

/** 今天每几位里有 1 位端走（招牌抬密度 → 行情日再抬一档） */
export function takeawayEveryOf(state: GameState): number {
  const base = signatureTakeawayEvery(state);
  if (!isUnlocked(state, "takeaway")) return base;
  return marketTotals(state).attract > 0 ? Math.min(base, TAKEAWAY_RUSH_EVERY) : base;
}

export function isTakeawayGuest(
  state: GameState,
  c: QueueCustomer,
  every = takeawayEveryOf(state),
): boolean {
  return isUnlocked(state, "takeaway") && every > 0 && c.id % every === 0;
}

/**
 * 一位客人到店：掷「来不来」的骰子在调用方已经掷完，这里只负责
 * 「队满就走 / 看价牌就走 / 坐下等」。
 *
 * 抽出来的原因：来客从「每分钟一次伯努利」改成「每分钟一批」时，这段要能被循环调用。
 */
/**
 * 钱包地板（MB51′ · P1150：**已拆**）。
 *
 * 原来这里把钱包抬到「至少买得起菜单上最便宜那一款」（照开罗最穷钱包 840 ≥ 最便宜 800
 * 的形状）。后果：`pickDish` 恒能挑到一款 ⇒ `flow.lostPrice` 是死代码 ⇒ 涨价不掉客、
 * **价格弹性为零**（MB35′ 前的试玩 A/B：+¥1 营收 +9.6%、+¥2 +19.0%，流失率反而 70.4%→66.3%）。
 *
 * 现在原样返回 `raw`：客人兜里有多少就是多少，买不起最便宜那款就真的「看价牌走了」。
 * 函数名与签名保留（`customer.ts` 调用方与 `calibration.test.ts` 还在用），语义＝进店时的可花预算。
 * 注意：`src/data/manual.ts:95` 手册里「钱包硬地板」那句旧说法已随之过时，本批边界不改手册（记缺口）。
 */
export function walletFloor(_state: GameState, raw: number): number {
  return raw;
}

/**
 * 客人的购买力上限（批 MB37′ · P1078）：`预算 × 味道换来的容忍价`。
 *
 * 抽成函数有两个原因：
 *  ① 六条「把味道当 0–100 读」的通道里，这条与比价护盾是最后两条；
 *  ② 能被单测直接量 —— 味道 108 与 100 喂进来必须**逐位相同**（超出的 8 分是
 *     配方分上的余量，不许在这里换购买力）。
 *
 * 注意 `priceTolerance` 自己已经有了味道夹（`TOLERANCE_TASTE_CAP`）；这里的
 * `CHANNEL_TASTE_CEIL` 是**这道门自己的口径**，不是重复夹 —— 将来若有人改
 * `priceTolerance` 的夹法，这条通道仍然按「味道 0–100」的常识算。
 */
export function walletAffordable(budget: number, taste: number): number {
  return budget * priceTolerance(Math.min(CHANNEL_TASTE_CEIL, taste));
}

function arriveOne(state: GameState): void {
  const flow = state.flow;
  /**
   * 抽签前置（批次十二 · P171）：**先掷骰子，再判队满**。
   *
   * 原来是「队满 → 直接 return」，于是被挡在门外的那位客人**不消耗随机数**；
   * 任何让客流变动一点点的改动（行情 ±2%、段位、家当）都会改变「谁被挡住」，
   * 从而整条 rng 流错位，热卖点火/熄火、36 个月全变 —— 四种子营收差 30%，
   * 我们以为在调经济，其实在掷骰子。
   *
   * 现在「来一个人」固定消耗 4 个随机数（常客判定 + 原型 + 档位 + 挑款），
   * 无论他最后是坐下、看价牌走，还是被队满挡住 —— 随机流与经营结果解耦。
   */
  const regularId = maybePickRegular(state);
  const archRoll = nextFloat(state.rng);
  const tierRoll = nextFloat(state.rng);
  const dishRoll = nextFloat(state.rng);

  const waiting = flow.customers.reduce((n, c) => n + (c.status === "waiting" ? 1 : 0), 0);
  if (waiting >= queueMaxOf(state)) {
    flow.lostToday += 1;
    flow.lostQueue += 1;
    state.monthLost += 1;
    return;
  }
  const arch = regularId
    ? ARCHETYPE_BY_ID.get(regularId)
    : pickArchetype(
        archRoll,
        state.trend,
        Math.min(3, Math.floor(state.flow.minuteOfDay / (DAY_MINUTES / 4))),
      );
  if (!arch) return;
  /**
   * 顾客等级（A8）：钱包、耐心、口碑权重、挑剔扣分四个出口。
   * 常客直接给「街坊」—— 老客不是抽中的，是他自己回来的。
   */
  const tier = rollTier(state, tierRoll, regularId !== null);
  /**
   * 到售卖机前挑券（开罗 `Staff 3`：After a customer buys a ticket…）。
   *
   * 多款同时上菜单（P47）之后，「吃不吃得起」不再是一句话，而是**按款判**：
   * 每一款各按自己的味道算品质溢价，客人挑一款买得起的、味道好一点的。
   * 一款都买不起 = 掉头走（开罗 `Customers 1`：超出钱包的产品更难卖）。
   *
   * 热卖期间的来客「stats 更高」（开罗 Frenzy 2），钱包也跟着抬一档。
   */
  const walletRaw =
    arch.budget * frenzyBudgetBoost(state) * tierBudgetPct(tier) * marketWalletMult(state);
  /**
   * 钱包地板（MB51′ · P1150）：**已拆** —— `walletFloor` 现在原样返回 `walletRaw`。
   * 原来它把钱包抬到「至少买得起最便宜那一款」，于是 `pickDish` 恒成功、`lostPrice`
   * 成了死代码、涨价不掉客（价格弹性为零）。现在买不起就真的走，走的人数进
   * `flow.lostPrice`，原因写进 `lastLostReason`（「看价牌走了」）。
   * 这一处不消耗随机数：`dishRoll` 早已在前 4 个 `nextFloat` 里掷好，随机流不错位。
   */
  const wallet = walletFloor(state, walletRaw);
  const dish = pickDish(state, wallet, dishRoll);
  if (!dish) {
    flow.lostToday += 1;
    flow.lostPrice += 1;
    state.monthLost += 1;
    const cheap = cheapestPrice(state);
    flow.lastLostReason = `${arch.name}看价牌走了（最便宜 ¥${cheap} 超预算 ¥${Math.round(wallet)}）`;
    return;
  }
  const regular = regularId !== null;
  const patienceScale =
    patienceMultiplier(state) *
    shopPatienceMultiplier(state) *
    streetPatienceMult(state) *
    gearPatienceMult(state) *
    // 店的样子（A1）：有地方坐、有风扇吹，等一会儿不算事
    stylePatienceMult(state) *
    // 味道层（B1）：砂锅那类「烫着吃」的组合让客人愿意多等一会儿
    flavorPatienceMult(dish.recipe.toppings, dish.noodle) *
    // 配料组合（A2）与碗（A4）：瓦煲端上来还在冒泡，多等一会儿不恼
    pairPatienceMult(dish.recipe.toppings) *
    bowlPatienceMult(state) *
    (regular ? 1.6 : 1) *
    tierPatiencePct(tier) *
    // 南宁行情（批次三）：台风天人心急，寒潮里人愿意等砂锅
    marketPatienceMult(state) *
    // 物产（批次九）：横州的花茶，坐下来的人不催
    localPatienceMult(state) *
    // 杂货铺（批 B′）：借来的三台电扇，等的人不急着走
    goodsPatienceMult(state) *
    // 成套（批 P′）：桌子摆开了，坐着的人不挤，等的人也不催
    slotPatienceMult(state) *
    FLOW.patienceScale;
  flow.customers.push({
    id: flow.nextId++,
    archetypeId: arch.id,
    dishId: dish.id,
    status: "waiting",
    elapsed: 0,
    waited: 0,
    patience: Math.round((arch.lineLimit + 1) * 6 * patienceScale),
    satisfaction: -1,
    regular,
    survey: 0,
    tier: tier.id,
  });
}

/** 三维偏好（粉宽/粉型/汤种）与配方的贴合度 0-100：命中一维 1/3 */
export function prefMatch(recipe: Recipe, prefs: CustomerPrefs): number {
  return (likeHitsOf(recipe, prefs).length / LIKE_DIMS_ORDER.length) * 100;
}

/**
 * 满意度 0-100。四项加权，等待超时直接扣。
 * 这个数决定口碑涨跌——**不是**营收，营收只看有没有坐下吃完。
 */
export function satisfactionOf(
  score: RecipeScore,
  arch: CustomerArchetype,
  recipe: Recipe,
  price: number,
  waitedMinutes: number,
  lineLimit: number,
  bonus = 0,
): number {
  const taste = score.total * 0.45;
  const pref = prefMatch(recipe, arch.prefs) * 0.3;
  /**
   * 品质溢价（开罗 Rarity I–IV「拉面售价 +X%」）：
   * 味道 55 以下无溢价，味道 100 时容忍价 +25%。
   * 这样「把粉做好」才换得回涨价空间，而不是只有扩座一条路。
   */
  const affordable = walletAffordable(arch.budget, score.total);
  const priceFit = clamp(100 - Math.max(0, price - affordable) * 25, 0, 100) * 0.25;
  const waitPenalty = Math.max(0, waitedMinutes - lineLimit * 4) * 4;
  return clamp(taste + pref + priceFit + bonus - waitPenalty, 0, 100);
}

/**
 * 问口味：顾客在店里（等位或进食）时，跑堂按服务技能攒问询进度；
 * 攒满一格就揭示该原型下一维未知偏好。
 *
 * 对应开罗 data.Customer.AddLikeFound(int)->bool（只有第一次问出来才弹提示）
 * 与 GetLikeFoundRatio / likeFound_ 字段。速率来源见 staff.ts 的 surveyRate。
 */
function surveyTick(state: GameState, c: QueueCustomer): void {
  const arch = ARCHETYPE_BY_ID.get(c.archetypeId);
  if (!arch) return;
  const nextDim = LIKE_DIMS_ORDER.find((d) => !state.collection.likes.includes(`${arch.id}:${d}`));
  if (!nextDim) return;
  c.survey += surveyRate(state);
  if (c.survey < SURVEY_TARGET) return;
  c.survey = 0;
  if (unlock(state, "likes", `${arch.id}:${nextDim}`)) {
    state.flow.lastLikeFound = `${arch.name}好这口${LIKE_LABELS[nextDim]}：${likeValueLabel(arch.prefs, nextDim)}`;
  }
}

/** 吃完结算：付款 + 口碑漂移 + 常客档案 + 图鉴解锁 */
function settle(state: GameState, c: QueueCustomer): void {
  const arch = ARCHETYPE_BY_ID.get(c.archetypeId);
  const regularBonus = c.regular ? regularSatisfactionBonus(state, c.archetypeId) : 0;
  /**
   * 他点的是哪一款（P47）：客人在售卖机上挑的那张券。
   * 款可能在他等待期间被下架/删掉 —— 那就按当前编辑款结账，别让这人白吃。
   */
  const item = state.menu.find((d) => d.id === c.dishId) ?? currentDish(state);
  const sc = scoreDish(item, state);
  /**
   * 阿婆的笔记本（批次八）：一碗出锅就是一次观察 —— 这一碗什么粉、配料哪几样、
   * 汤够不够、出锅要几分钟，都是玩家亲手做出来的事，够解锁哪条就记哪条。
   */
  rememberNoodle(state, item.noodle);
  noteTick(state, {
    noodle: item.noodle,
    noodlesTried: state.flow.noodleTried?.length ?? 0,
    soup: sc.soup,
    toppings: item.recipe.toppings,
    serveMinutes: stageMinutes(state).total,
  });
  // 浇头熟练度（批 A′）：这一碗用到的每一份料都长一碗的手熟
  rememberToppings(state, item.recipe.toppings);

  // 主料与份量（P46）：牛肉比碎肉香，三两比二两管饱 —— 现在按**这一款**算
  const mainDef = mainById(item.main);
  const portionDef = portionOf(item.portion);
  const menuBonus = (mainDef?.satBonus ?? 0) + portionDef.satBonus;
  let sat = arch
    ? satisfactionOf(
        sc,
        arch,
        item.recipe,
        item.price,
        c.waited,
        arch.lineLimit,
        // 热卖时店员起 aura（开罗 Frenzy 2），吃到的人更满意；
        // 当季粉型（夏天干捞、冬天砂锅）+3，反季 −3（P42），按款的粉型算
        regularBonus +
      frenzyAura(state) +
      seasonBonusOfKind(state, item.noodle) +
      menuBonus +
      gearSatBonus(state) +
      // 店的样子（A1）：坐得舒不舒服，直接算进这一碗的满意
      styleSatBonus(state) +
      // 专精（A9）：跑堂学过「记性」，这一碗少一点磕碰
      specialtySatBonus(state) +
      // 味道层（B1）：这一款凑成了哪几条成型吃法，当场加分
      flavorSatBonus(item.recipe.toppings, item.noodle) +
      // 配料组合（A2）：两件套的顺手加成，与上面两层各算各的
      pairSatBonus(item.recipe.toppings) +
      // 碗（A4）：端出来的是钢碗还是瓦煲，客人心里有数
      bowlSatBonus(state),
      )
    : 50;

  /** 这碗的实收价 = 该款菜单价 + 份量加成（三两 +¥2，见 data/mains.ts） */
  const bowlPrice = dishPrice(item);

  /**
   * 客单价结构（P41）：客人吃完这碗，还愿意再加一件吗？
   * 加购受钱包上限约束（开罗 Customers 1「Products that exceed a customer's wallet
   * are harder for them to buy」），所以 room = 钱包 − 这款的菜单价。
   *
   * 这里刻意**不扣份量加价**（P46）：点三两的人本来就饿，还会再加一份腐竹；
   * 把 +¥2 从 room 里扣掉，等于「多要一两粉就买不起加料了」，替身实测加购从 5.6% 掉到 0.7%。
   */
  // 批 MB37′（P1078）：加购的“钱包”也是同一条购买力通道，同样按 0–100 的味道算
  const wallet = arch ? walletAffordable(arch.budget, sc.total) * marketWalletMult(state) : bowlPrice;
  const sidePick = arch ? pickSides(state, arch, sat, wallet - item.price) : { items: [], paid: 0, cost: 0, combo: null, satBonus: 0 };
  if (sidePick.items.length > 0) {
    sat = clamp(sat + sidePick.satBonus, 0, 100);
    recordSides(state, sidePick);
    // 凑出组合才吭声，而且一个半小时只吭一次 —— 组合现在要三件才凑得出，但仍可能连着来
    if (sidePick.combo) {
      const nowMin = absMinuteOf(state);
      if (nowMin - state.flow.sideToastAt >= 90) {
        state.flow.sideToastAt = nowMin;
        state.flow.lastSides = `${sidePick.combo}！${sidePick.items.map((d) => d.name).join(" + ")}（+¥${sidePick.paid}）`;
      }
    }
  }

  const paid = bowlPrice + sidePick.paid;
  // 粉型影响一碗的成本：伊面贵、干捞省粉（按款的粉型）
  const cost =
    sc.cost *
      costMultiplier(state) *
      equipCostMultiplier(state) *
      costFactorOfKind(item.noodle) *
      gearCostFactor(state) *
      // 配料组合（A2）：标配那几样反而省钱
      pairCostFactor(item.recipe.toppings) *
      // 碗（A4）：大盆装得多也费料，打包碗有盒子钱
      bowlCostFactor(state) *
      // 南宁行情（批次三）：回南天受潮、猪肉起价，都落在料钱上
      marketCostFactor(state) *
      // 街坊报（批 MB20′，解 P892）：报上写了涨价，这一碗的料钱也跟着涨
      newsCostFactor(state) *
      // 物产（批次九）：马山的八角，香料这一项省两个点
      localCostFactor(state) *
      flavorCostFactor(item.recipe.toppings, item.noodle) +
    sidePick.cost * localSideCostFactor(state) +
    // 燃气与水（批次十二后半）：按碗算，不按天算 —— 灶一直点着，煮一碗与煮七十碗不是一个量级的火
    GAS_PER_BOWL_YUAN;
  state.cash += paid - cost;
  state.monthRevenue += paid;
  state.flow.revenueToday += paid;
  state.todayCustomers += 1;
  state.totalCustomers += 1;
  state.monthServed += 1;
  state.flow.servedToday += 1;
  // 挂汤（批 AB′，解 P397）：这一碗用的是什么底。猪脚卤水的胶质没有格子可以落，
  // 但报得出来 —— 只记账，不动钱、不动乘数。
  if ((item.recipe.base ?? "") === "piglioo") {
    state.flow.thickToday = (state.flow.thickToday ?? 0) + 1;
  }
  state.tally.bowls += 1; // K1 成就计数：累计出碗（只增不减）
  recordDishSale(state, item.id); // 这一款卖出去一碗
  /**
   * 味道层（B1）：第一次凑成某条成型吃法 —— 记进图鉴，并留一句播报。
   * 数值全在本地算（sim/flavor.ts），AI 只负责补那一句话，拿不到就退回本地句。
   */
  for (const def of flavorHits(item.recipe.toppings, item.noodle)) {
    if (unlock(state, "flavors", def.id)) state.flow.lastFlavor = def.id;
  }
  // 人情（M3b）：一碗吃到底才给。开罗 Customer Fullness 的原话是「吃满给 Spirit Point，
  // 份量越大越容易吃满」，所以三两必给 2 点、其余满意过线才给 1 点。
  const finished = item.portion >= 3 || sat >= FAVOR_GAIN.finishSat;
  if (finished) {
    addFavor(
      state,
      item.portion >= 3 ? FAVOR_GAIN.finishBigBowl : FAVOR_GAIN.finishBowl,
      `${arch?.name ?? "客人"}把碗吃干净了`,
    );
  }
  state.flow.lastSatisfaction = Math.round(sat);
  state.monthSatSum += sat;
  state.monthSatCount += 1;
  state.flow.satSumToday += sat;
  // 热卖槽按「这一分钟满意的碗」计分（I-07）
  if (sat >= FRENZY_MIN_SAT) state.flow.goodBowls = (state.flow.goodBowls ?? 0) + 1;
  state.flow.satCountToday += 1;

  // 评价逐碗微调。原来还额外「sat < 35 就 −0.05」，逐碗结算时那是一台绞肉机：
  // 街边摊开局 2 座、客流 160/日，一上午就掉到 0.0，而且再没有回升的斜率（I-17）。
  // 下限留 0.5：名不见经传，但不是「已经被街坊拉黑」。
  // 顾客等级（A8）：识食的吃到不满意的会当场减分（只减满意度，口碑那一层由权重管）
  const tierDef = tierById(c.tier);
  // 浇头熟练度（批 A′）：手熟的那一手，识食客也挑不出那么多毛病
  const tierPenalty = Math.max(
    0,
    tierSatPenalty(tierDef, sc.total) - xpPickyEase(state.ingredientXp, item.recipe.toppings),
  );
  if (tierPenalty > 0) {
    sat = Math.max(0, sat - tierPenalty);
    state.flow.lastTier = tierDef.id;
  }
  // 口碑权重：识食的一句抵一句半，路过的只算七成
  state.reputation = clamp(state.reputation + ((sat - 55) / 800) * tierRepWeight(tierDef), 0.5, 5);
  noteTick(state, { reputation: state.reputation });

  /**
   * 四维评价（批次一）：只有极端档位客人才会特意开口。
   * 限一天两次 —— 一家粉店一天里能记住的「有人夸/有人嫌」就那么几回，
   * 每碗都说会变成弹幕，玩家反而听不见。
   */
  const remark = tierRemark(item, sc);
  if (remark) {
    if (state.flow.tierVoiceDay !== state.day) {
      state.flow.tierVoiceDay = state.day;
      state.flow.tierVoiceCount = 0;
    }
    if ((state.flow.tierVoiceCount ?? 0) < 2) {
      state.flow.tierVoiceCount = (state.flow.tierVoiceCount ?? 0) + 1;
      state.flow.lastTierVoice = `${remark.dim}:${remark.tier}`;
    }
  }

  const likeHits = arch ? likeHitsOf(item.recipe, arch.prefs) : [];
  // 命中喜好 → 记进常客档案（开罗 AddRegularCount）；「问出口味」在顾客还在店里时由 surveyTick 完成
  recordVisit(state, c.archetypeId, sat, item.recipe.toppings, likeHits.length > 0);
  // 熟客回礼（开罗 gift_ / GetGiftRatio）：喂对味累计到档位才给，不进货架、不冲营业额
  // 街面（M2）充电桩：骑手愿意多停一会，回礼更常来（乘数只放大金额，不改触发频率）
  const gift = Math.round(collectGift(state, c.archetypeId) * streetGiftMult(state));
  if (gift > 0) {
    state.cash += gift;
  noteOffBook(state, "gift", gift);
    // 批 IB′（解 P658 的另一半）：`flow.lastGift` 是「待播的读点」，念它的人在
    // `main.ts` 的 `tickFeedback()`（每游戏分钟一次，念完清空）。同一分钟两位熟客都回礼时，
    // 后一位会盖掉前一位 —— 还没被念走时把两笔并成一条；并到 60 字就停（替身跑四种子时
    // HUD 不在，不设上限这串会一路长到月底，白占内存）。
    const giftLine = `${arch?.name ?? "熟客"}回礼：+${gift} 元`;
    const prevGift = state.flow.lastGift;
    state.flow.lastGift = prevGift && prevGift.length < 60 ? `${prevGift}；${giftLine}` : giftLine;
    // 批 HA′（解 P653）：回礼要有人说话。以前这里只加钱，「gift」那十句台词
    // 因为判定只认「还在店里的人」而整整一个月 0 次触发（批 GC′ 的 GD′ 审计逮到）。
    // 现在取一句跟着回礼一起进日结单（DayRecord.giftLine），玩家当天就看得到。
    const line = giftTalkOf(state, c);
    state.flow.giftTodayYuan = (state.flow.giftTodayYuan ?? 0) + gift;
    if (line) {
      state.flow.giftTodayWho = c.archetypeId;
      state.flow.giftTodayLine = line;
    }
    // 熟客回礼顺带攒一点人情（开罗 Customers 2：喂对味会有回礼）
    addFavorFree(state, FAVOR_GAIN.gift);
  }
  unlock(state, "customers", c.archetypeId);
  unlock(state, "grades", sc.grade);
  for (const id of item.recipe.toppings) unlock(state, "toppings", id);
}

/**
 * 推进一个游戏分钟：进店 → 等位 → 坐下吃 → 吃完结算。
 * 满座时排队；排到 QUEUE_MAX 之后不再放人进店（直接算流失）。
 */
export function tickCustomers(state: GameState): void {
  const flow = state.flow;
  if (state.todayCustomers >= state.capacity) return;
  // 区客流池：这个区一天就这么多人，座位再多也喂不出更多碗（开罗 Sales Areas）。
  // 今天到过店的人数 = 已服务 + 还在店里（吃/等）。
  // 热卖期间池子上浮（开罗 Frenzy 2「很多人会来」）—— 否则翻倍的来客全被池子吃掉，等于没发生。
  const poolCap = Math.round(demandCapOf(state) * frenzyPoolBoost(state));
  if (state.todayCustomers + flow.customers.length >= poolCap) return;

  const waiting = flow.customers.reduce((n, c) => n + (c.status === "waiting" ? 1 : 0), 0);
  if (waiting > state.tally.maxQueue) state.tally.maxQueue = waiting; // K1 成就：排队峰值
  // 批 GA′：这一分钟的「端走密度」只算一次（行情日 1/4，平日看招牌）
  const taEvery = takeawayEveryOf(state);
  // 开罗 Popularity 影响「来访率」：来客是**每分钟一批**，不是一个个来。
  // 旧实现每分钟最多 1 人 → 一天上限 120 人，这个天花板比座位/灶位/人手都硬（P35）：
  // 8 座满编实测也只有 63 碗/日，扩建与雇人全被这道天花板吃掉。
  // 街上的门路（批 B′）：美食号写一篇，三天里多一点生面孔
  const expected = spawnChance(state) * investAttractMult(state);
  let arrivals = Math.floor(expected);
  if (nextFloat(state.rng) < expected - arrivals) arrivals += 1;
  for (let i = 0; i < Math.min(arrivals, MAX_ARRIVALS_PER_MINUTE); i++) {
    // 区池子到顶就停（开罗 Sales Areas：本区就这么多人；热卖时池子上浮）
    if (state.todayCustomers + flow.customers.length >= poolCap) break;
    arriveOne(state);
  }

  // 1. 推进已入座的人；吃完的结算离场
  const staying: QueueCustomer[] = [];
  let eatingNow = 0;
  for (const c of flow.customers) {
    if (c.status === "eating") {
      c.elapsed += 1;
      surveyTick(state, c);
      const arch = ARCHETYPE_BY_ID.get(c.archetypeId);
      if (arch && c.elapsed >= Math.max(1, Math.round(arch.eatSpeed * FLOW.eatScale))) {
        settle(state, c);
        continue;
      }
      // 批 AZ′：打包客吃的是路，不是座位 —— 他不在 `eatingNow` 里
      if (!isTakeawayGuest(state, c, taEvery)) eatingNow += 1;
    }
    staying.push(c);
  }
  flow.customers = staying;

  // 2. 灶台空闲且有空位时，队首入座
  //    先减冷却再判：否则 1 分钟的灶也会变成「每 2 分钟一碗」，
  //    实测差 2 倍（57.7 vs 119 碗/日的上限）。
  // 出碗按「攒分钟」推进，不是整分钟倒计时。
  // `FLOW.serveMinutes = 1` 之下，任何小于 1 的系数（灶 0.8167、汤锅、粉篓、洗碗池、碗、组合）
  // 用「每分减 1、≤0 出一批」都会被吞成「还是每分钟一碗」——
  // 于是所有「出碗更快」的升级在真实模拟里全部无效（试玩 11-22：买灶后碗数一动不动）。
  //
  // **批 AN′（P445）：一分钟里要能出多批，不然 0.8 分的灶永远等于 1.0 分的灶。**
  // 原来这里是 `if (bank >= interval)`，一分钟只判一次 —— 攒下的分钟明明够两批，也只出一批。
  // 现在改成循环：把这一分钟攒的时间花完为止（每批按当时的冷却重算，最多 6 批兜底）。
  flow.serveBank = (flow.serveBank ?? 0) + 1;
  for (let batch = 0; batch < MAX_BATCHES_PER_MINUTE; batch += 1) {
    const serveInterval = Math.max(0.2, flow.serveCooldown);
    if (flow.serveBank + 1e-9 < serveInterval) break;
    // 开罗 Staff 2：一锅同时煮 N 份、一趟同时端 N 碗 —— 冷却到点一次出一批。
    // 旧版这里只出一碗，于是 8 座满编实测也只有 63 碗/日，座位与灶位形同装饰（P35）。
    let slots = Math.max(1, Math.floor(serveParallel(state) * frenzyServeBoost(state)));
    let servedAny = false;
    // 这一批客人点的是不同款的粉（P47）：出碗时间取批内平均 ——
    // 一锅同时下粉，锅里的进度看最慢那碗，但批次里大多数是普通款，用均值最稳。
    let serveFactorSum = 0;
    let serveFactorCount = 0;
    while (slots > 0) {
      // 批 AZ′：打包客（`isTakeawayGuest`）不吃座位 —— 他站在窗口拿走。
      // 所以「座位满了」不再是「这一批到此为止」，而是「只给打包客出碗」：
      // 队头是坐吃的、位子满了，就往后找一位打包的；找不到才真的停。
      // 旧写法（先判 freeSeats 再找队头）会让第 9 段的承诺等于零：一满座就 break，
      // 打包客永远排在队里等不到窗口。
      const headGuest = flow.customers.find((c) => c.status === "waiting");
      if (!headGuest) break;
      let next = headGuest;
      if (!isTakeawayGuest(state, headGuest, taEvery) && state.venue.seats - eatingNow <= 0) {
        const packed = flow.customers.find(
          (c) => c.status === "waiting" && isTakeawayGuest(state, c, taEvery),
        );
        if (!packed) break;
        next = packed;
      }
      const carryOut = isTakeawayGuest(state, next, taEvery);
      // 批 GA′：记下今天端走了几份 —— 日结单要能说「这些不占座」
      if (carryOut) flow.takeawayToday += 1;
      const dish = state.menu.find((d) => d.id === next.dishId);
      serveFactorSum += serveFactorOfKind(dish?.noodle ?? state.noodle);
      serveFactorCount += 1;
      next.status = "eating";
      next.elapsed = 0;
      // 打包客不占座位：`eatingNow` 只数坐着的，座位账一天都不会因为第 9 段变松
      if (!carryOut) eatingNow += 1;
      slots -= 1;
      servedAny = true;
    }
    // 空转（没人排队）就不进冷却，否则下一分钟来的客人要多等一轮
    if (!servedAny) break;
    const noodleFactor = serveFactorCount > 0 ? serveFactorSum / serveFactorCount : 1;
    // 出碗是全店一锅，味道层按「当前在编辑的这一款」算（与 portionOf 同口径）
    const curDish = currentDish(state);
    flow.serveCooldown =
      FLOW.serveMinutes *
      serveMultiplier(state) *
      equipServeMultiplier(state) *
      noodleFactor *
      // 三两的锅更满，一锅少下几碗（P46）
      portionOf(state.portion).serveFactor *
      // 家当（M3）巷口洗碗池：碗当场冲，不用堆到收摊
      gearServeFactor(state) *
      // 配料组合（A2）：好熟的那几样起锅快
      pairServeFactor(curDish.recipe.toppings) *
      // 碗（A4）：钢碗不用洗，瓦煲要现煮
      bowlServeFactor(state) *
      // 出碗定死（A6）：师傅教过「数三十下就起」的那一款最快
      masterServeFactor(curDish) *
      flavorServeFactor(curDish.recipe.toppings, curDish.noodle);
    // HUD 左下的「一碗约 N 分钟」读这个数：写死常量会和右边 HUD 的 2.0/1.6/1.3 打架（试玩 11-22-2109 备注）
    flow.serveInterval = flow.serveCooldown;
    // 攒下的分钟扣掉这一轮的间隔，余数接着在这一分钟内用（批 AN′：一分钟可以出多批）——
    // 0.8 分/碗 的一天是 150 批，1.0 分/碗 的一天是 120 批，差别终于是真的
    flow.serveBank = Math.max(0, flow.serveBank - Math.max(0.2, flow.serveCooldown));
  }

  // 3. 等不及的走人
  flow.customers = flow.customers.filter((c) => {
    if (c.status !== "waiting") return true;
    c.waited += 1;
    surveyTick(state, c);
    if (c.waited > c.patience) {
      flow.lostToday += 1;
      flow.lostWait += 1;
      state.monthLost += 1;
      return false;
    }
    return true;
  });

  // 4. 热卖槽：门口还在排队 + 这一分钟有人吃得满意 → 槽涨，按满意的碗数算。
  //    这一句必须放在最后：此时的 waiting 与今日满意度才是「这一分钟的真实盘面」。
  const waitingNow = flow.customers.reduce((n, c) => n + (c.status === "waiting" ? 1 : 0), 0);
  const goodBowls = flow.goodBowls ?? 0;
  flow.goodBowls = 0;
  const tick = frenzyTick(state, waitingNow, goodBowls);
  if (tick.triggered) {
    state.monthRevenue += 0; // 热卖本身不进账，账由卖出的碗产生
    flow.lastFrenzy = `热卖！门口排起长队，今天后面 30 分钟人多一倍（第 ${state.frenzy.count} 次）`;
  }
}
