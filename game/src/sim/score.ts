import { RAMEN_CALC, type CalcGroup } from "../data/ramen-calc";
import { soupBaseById } from "../data/soupbase";
import { BASE_COST, findTopping, type Ingredient } from "../data/ingredients";
import type { NoodleId } from "../data/noodles";
import { DEFAULT_PORTION, START_MAIN, mainCostYuan, portionCostYuan } from "../data/mains";
import { DEFAULT_BONE, DEFAULT_RICE, boneById, riceById } from "../data/grades";
import { qualityById } from "../data/quality";
import { xpCostFactor, xpKey, xpTasteBonus } from "./topping-xp";
import { noodleFit } from "./noodles";
import { flavorBonus } from "./flavor";
import { pairingBonus } from "./pairing";
import { evalRpn } from "./rpn";
import type { Recipe } from "./state";
import { capOf, scoreOf, STORE_SCORE_CAP, TOLERANCE_TASTE_CAP } from "../data/score-table";
import { beatDeltas, type BeatResult } from "../data/beat";

/**
 * 默认客单价（元/碗）。
 *
 * 9 元不是拍的：`data/nanning.ts` 的 `priceVerdict` 实测矩阵显示 ——
 * 9 元时 12 个区有 70%–94% 的人买得起，10 元骤降到 32%–72%，12 元只剩
 * 青秀 52% / 良庆 50%（详见 `docs/南宁区县客流与钱包-2026-11-12.md`）。
 * 钱包是离散十档，跨一档就掉一批人，所以街坊价定 9 元；10 元及以上做成
 * 「加料档」，留给均钱包 ≥ 11 的区（P19）。
 */
export const DEFAULT_PRICE = 9;
/** 价格评分的最优价位：9 元是街坊价，再往上走就靠加料撑 */
const PRICE_SWEET_SPOT = 9;

export interface SubScore {
  id: string;
  label: string;
  group: CalcGroup;
  /** 0-100 */
  value: number;
  weight: number;
}

export interface RecipeScore {
  /** 汤底分 0-100 */
  soup: number;
  /** 米粉分 0-100 */
  noodle: number;
  /** 口味综合分（只含汤/粉，回归锁用这个） */
  total: number;
  grade: "S" | "A" | "B" | "C" | "D";
  /** 魅力：看相 + 配料组合，0-100 */
  charm: number;
  /** 售价（元） */
  price: number;
  /** 价格分：性价比，0-100 */
  valueScore: number;
  /** 每碗食材成本（元） */
  cost: number;
  /** 每碗毛利（元） */
  margin: number;
  /** 毛利率 0-1 */
  marginRate: number;
  /** 门店综合吸引力 0-100，顾客循环用这个，联赛仍用 total */
  storeScore: number;
  subs: SubScore[];
}

function clamp100(v: number): number {
  if (!Number.isFinite(v)) return 0;
  return v < 0 ? 0 : v > 100 ? 100 : v;
}

/** 把 8+7 参数摊平成 RPN 变量表：s0..s7 / n0..n6 */
export function recipeVars(recipe: Recipe): Record<string, number> {
  const vars: Record<string, number> = {};
  recipe.soup.forEach((v, i) => {
    vars[`s${i}`] = v;
  });
  recipe.noodle.forEach((v, i) => {
    vars[`n${i}`] = v;
  });
  return vars;
}

function groupScore(subs: readonly SubScore[], group: CalcGroup): number {
  let sum = 0;
  let weight = 0;
  for (const s of subs) {
    if (s.group !== group) continue;
    sum += s.value * s.weight;
    weight += s.weight;
  }
  return weight === 0 ? 0 : sum / weight;
}

function gradeOf(total: number): RecipeScore["grade"] {
  if (total >= 92) return "S";
  if (total >= 80) return "A";
  if (total >= 66) return "B";
  if (total >= 50) return "C";
  return "D";
}

/**
 * 魅力：不是「配料越多越高」，而是**递减 + 组合**。
 * 纯堆料会在第 4 种之后几乎不涨，逼玩家做取舍（这是开罗式菜单的核心手感）。
 */
export function charmOf(toppingIds: readonly string[]): number {
  const items = toppingIds
    .map((id) => findTopping(id))
    .filter((t): t is Ingredient => Boolean(t))
    .sort((a, b) => b.charm - a.charm);

  let sum = 0;
  items.forEach((t, i) => {
    sum += t.charm / (1 + i * 0.35);
  });

  const has = (id: string): boolean => items.some((t) => t.id === id);
  const hasTag = (tag: Ingredient["tags"][number]): boolean => items.some((t) => t.tags.includes(tag));

  let bonus = 0;
  // 老友三件套：酸笋 + 豆豉 + 酸辣椒，地方标准的「主料」组合
  if (has("top.sourbamboo") && has("top.douchi") && has("top.chili")) bonus += 12;
  if (hasTag("青菜")) bonus += 8;
  if (has("top.tomato")) bonus += 5;
  if (has("top.offal") && has("top.sourbamboo")) bonus += 6;

  return clamp100(30 + sum * 0.55 + bonus);
}

/** 价格分：偏离甜点价越远越低，每 1 元扣 12 分 */
export function valueScoreOf(price: number): number {
  return clamp100(100 - Math.abs(price - PRICE_SWEET_SPOT) * 12);
}

/** 每碗食材成本 = 汤底/粉基础 + 选中配料 */
export function bowlCost(toppingIds: readonly string[]): number {
  let cost = BASE_COST;
  for (const id of toppingIds) {
    const t = findTopping(id);
    if (t) cost += t.cost;
  }
  return Math.round(cost * 100) / 100;
}

/**
 * 主料与份量带来的额外料钱（P46）。
 * 主料是菜单 SKU（牛肉比碎肉贵），份量是「二两/三两」（三两多一钱料）。
 * 两者都**只动成本**，不动 `total` 的口味分 —— 口味是配方的事，主料是卖什么的事。
 */
export interface ScoreExtra {
  main?: string;
  portion?: number;
  /** 进货档（A5）：米三档、骨三档。默认档零偏移，见 `data/grades.ts` */
  rice?: string;
  bone?: string;
  /**
   * 火候定死（A6）：这一款定过方子，味道就按定的时候那个分算。
   *
   * 传 null/undefined 表示没定过 —— 绝大多数款都是这个情况，
   * 所以历史回归锁一个数都不会动。
   */
  lockedTotal?: number | null;
  /** 配料品质档（批次五）：只抬「相」与料钱，不动味道 total */
  quality?: string;
  /**
   * 浇头熟练度（批 A′）：`{ [toppingId]: 做过几碗 }`。
   * 出口只有两个（味道末段、这一份料的损耗），第三条「识食客少扣分」在 `sim/customer.ts` 里。
   */
  xp?: Readonly<Record<string, number>>;
  /**
   * 手艺点（批 K′）：味道末段 +N，由 `perkTasteCap(state)` 传进来（已过 `PERK_CAP.taste`）。
   * 与浇头熟练度落在同一处 `min(100, …)`，不另开出口。
   */
  perkTaste?: number;
  /**
   * 店底子（批 BA′）：卖相加成（加法，0–0.5）与料钱乘数（乘法，1–0.85）。
   *
   * 两个数由 `sim/custom.ts` 的 `customCharmFloor` / `customCostFactor` 提供，
   * 这里只是**出口**，不自己算。默认 `0` 与 `1`，所以没买过（或老档）时与历史逐位相同。
   *
   * 为什么与 `quality` 分开传而不是并进品质档：品质档是「今天进哪档货」（每天能换），
   * 店底子是「买断了就一直在」—— 两者在同一个乘号里相加，但出处不同，
   * 面板上也要能分开说「这一档值多少」与「你的底子值多少」。
   */
  customCharm?: number;
  customCost?: number;
  /**
   * 【批 MB35′，B1】三拍做粉的结果（煸 / 炒 / 汤温）。
   *
   * **唯一的挂钩**：这里是 `scoreOf()` 的四维出口，三拍只动汤（味道）与面子（满意度）
   * 两维，粉与价不动 —— 火候是做出来的，不是换粉换出来的。
   *
   * `null` / `undefined` = 今天没做三拍（老档、或直接出锅）：两维各加 0，**逐值等于改动前**。
   * 扣多少分不在这里算，查 `data/beat.ts` 的表（`beatDeltas`）；这一层只做加法 + 夹到 0–100。
   */
  beat?: BeatResult | null;
}

/**
 * 纯函数：同一份配方永远得到同一个分数，服务端可原样复算（不用客户端结果）。
 * `total` 只算口味（汤 0.55 + 粉 0.45），保持回归锁不变；
 * 魅力/价格/成本是并列维度，最后合成 `storeScore` 供顾客循环使用。
 */
export function scoreRecipe(
  recipe: Recipe,
  price: number = DEFAULT_PRICE,
  kind: NoodleId = "flat",
  extra: ScoreExtra = {},
): RecipeScore {
  const mainId = extra.main ?? START_MAIN;
  const portion = extra.portion ?? DEFAULT_PORTION;
  const rice = riceById(extra.rice ?? DEFAULT_RICE);
  const bone = boneById(extra.bone ?? DEFAULT_BONE);
  const qq = qualityById(extra.quality);
  /**
   * 店底子（批 BA′）：0 级时这两个数就是 `0` 与 `1`，所以 memo 键里也必须带上 ——
   * 不带的话「买断前后同一份配方」会命中同一条缓存，面板上永远是买断前的数（键漏字段的老坑）。
   */
  const customCharm = Number.isFinite(extra.customCharm) ? Math.max(0, extra.customCharm ?? 0) : 0;
  const customCost = Number.isFinite(extra.customCost) ? Math.max(0, extra.customCost ?? 1) : 1;
  /**
   * 三拍（批 MB35′）：`null` 时两维各加 0，所以**键里那一格写成 `-`** ——
   * 不写的话「昨天做过三拍」与「今天没做」会命中同一条缓存（键漏字段的老坑，已踩 13 次）。
   */
  const beat = extra.beat ?? null;
  const beatKey = beat ? `${beat.blanch}${beat.side?.blanch ?? ""}${beat.stir}${beat.side?.stir ?? ""}${beat.boil}${beat.side?.boil ?? ""}` : "-";
  /**
   * 键漏字段（批 MB36′ 当场踩到，与「面板缓存键」同一类，这是第 14 次）：
   *  - `lockedTotal`（师傅定方子）不进步，两个配方相同、只差「定死火候」的款会命中同一条缓存 ——
   *    第二款拿到的还是第一款的分；`menuStoreScore` 逐款循环时正好会撞上。
   *  - `perkTaste`（手艺点）不进步，买了手艺点之后同配方仍回老分。
   * 两个都写进键；`null/undefined` 统一写 `-`，与 `beatKey` 同一写法。
   */
  const lockedKey = typeof extra.lockedTotal === "number" ? String(extra.lockedTotal) : "-";
  const perkKey = String(Math.max(0, Math.min(6, extra.perkTaste ?? 0)));
  const key = `${kind}|${mainId}|${portion}|${rice?.id ?? ""}|${bone?.id ?? ""}|${qq.id}|${xpKey(extra.xp, recipe.toppings)}|${recipe.soup.join(",")}|${recipe.noodle.join(",")}|${recipe.toppings.join(",")}|${recipe.base ?? ""}|${price}|${customCharm}|${customCost}|${beatKey}|${lockedKey}|${perkKey}`;
  if (memoScore && key === memoKey) return memoScore;

  const vars = recipeVars(recipe);
  const subs: SubScore[] = RAMEN_CALC.map((p) => ({
    id: p.id,
    label: p.label,
    group: p.group,
    weight: p.weight,
    value: clamp100(evalRpn(p.expr, vars)),
  }));

  /**
   * 味道层（B1）：六条成型吃法只在**成立**时加一点味道分，封顶 +5。
   * 加成放在 soup 而不是 total —— total 是回归锁，动它等于把历史分数全作废。
   */
  const flavor = flavorBonus(recipe.toppings, kind);
  /**
   * 配料组合（A2）：24 条两件套的顺手加成，封顶 +3。
   * 与味道层分开算、分开封顶，再一起并入 soup / charm ——
   * 这样两层都能单独调，也不会因为叠乘把某一维顶到 100。
   */
  const pairing = pairingBonus(recipe.toppings);
  /**
   * 进货档（A5）：米只动米粉分与料钱，骨只动汤分与料钱。
   * 默认档（晚籼米 / 脊骨）增减都是 0，所以所有历史回归锁不动。
   */
  const riceNoodle = rice?.noodleDelta ?? 0;
  const boneSoup = bone?.soupDelta ?? 0;
  const gradeCost =
      (rice?.costDelta ?? 0) + (bone?.costDelta ?? 0) + soupBaseById(recipe.base).costDelta;
  const baseSoup = soupBaseById(recipe.base).soupDelta;
  const soupRaw = Math.min(capOf("taste"), groupScore(subs, "soup") + flavor.soup + pairing.soup + boneSoup + baseSoup);
  // 三拍只在这里动汤：`beat` 为 null 时 delta 是 {0,0}，下面两个 clamp 结果与 soupRaw 逐值相同
  const beatDelta = beatDeltas(beat);
  const soup = beat ? clamp100(soupRaw + beatDelta.soup) : soupRaw;
  // 粉型 × 汤 的契合度（REA soupaffinity）：切粉恒 100，所以默认粉型下分数不变。
  // 选错粉最多把「粉」这半分砍掉四成，选对最多加四成 —— 不碰 total 的权重公式。
  const fit = noodleFit(kind, recipe.soup);
  const noodle = Math.min(capOf("taste"), groupScore(subs, "noodle") * (0.6 + 0.4 * (fit / 100)) + riceNoodle);
  const total = soup * 0.55 + noodle * 0.45;
  /**
   * 火候定死（A6）：定过方子的款，味道就是定的时候那个数。
   * 滑条再怎么动，这一碗出锅都是同一个味道 —— 这是「方子」的意思，
   * 不是又一层加成，所以它换掉 total 而不是加 total。
   */
  const totalOut = typeof extra.lockedTotal === "number" ? extra.lockedTotal : total;
  /**
   * 浇头熟练度（批 A′）：练熟的那几手确实让这一碗更好吃，封顶 +2。
   * 加在 total 的末段而不是 soup / noodle —— 手熟是「这一碗」的事，
   * 挂在哪一维上都会把那一维的读数搅浑。
   */
  const xpTaste = xpTasteBonus(extra.xp, recipe.toppings);
  const perkTaste = Math.max(0, Math.min(6, extra.perkTaste ?? 0));
  const totalFinal = totalOut + xpTaste + perkTaste;

  const safePrice = Math.max(0, price);
  /**
   * 配料品质档（批次五）：靓货/头手货抬的是「卖相与分量感」，也就是相（charm）。
   * 只抬 30 以上的那一部分 —— 30 是「一碗粉该有的样子」的地板，地板不因为进货贵就变高。
   */
  const charmBase = charmOf(recipe.toppings) + flavor.charm + pairing.charm;
  // 店底子（批 BA′）：买断的那一半与品质档的加成在同一个乘号里相加（见 `sim/custom.ts`）
  const charmRaw = Math.min(capOf("look"), 30 + (charmBase - 30) * (1 + qq.charmBoost + customCharm));
  // 三拍动面子（`beat` 为 null 时 delta 是 0，逐值等于改动前）
  const charm = beat ? clamp100(charmRaw + beatDelta.charm) : charmRaw;
  const valueScore = valueScoreOf(safePrice);
  // 品质档只乘配料那一段：主料、分量、进货档的米与骨都按原价（不然「头手货」会把整碗都变贵）
  // 熟练度只压「这一份料」的损耗，不压主料/份量/进货档
  let cookedTopCost = 0;
  for (const id of recipe.toppings) {
    const t = findTopping(id);
    if (t) cookedTopCost += t.cost * xpCostFactor(extra.xp, id);
  }
  const topCost = Math.round(cookedTopCost * 100) / 100;
  const cost =
    Math.round(
      (BASE_COST + topCost * qq.costMult * customCost + mainCostYuan(mainId) + portionCostYuan(portion) + gradeCost) * 100,
    ) / 100;
  const margin = safePrice - cost;
  const marginRate = safePrice > 0 ? margin / safePrice : 0;
  // 毛利率 55% 视为优秀；低于 0 直接 0 分
  const costScore = clamp100(marginRate * 160);

  /**
   * 权重与顺序都在 `data/score-table.ts`（味 → 相 → 价 → 本），这里只剩乘加。
   *
   * 夹顶（P1060 · 决策卡 D 档）：`scoreOf` 本身是**纯加权和、故意不截断**
   * （`score-table.test.ts` 用味道 108 钉着这条口径），所以夹在**门店分这个出口**：
   *  ① 先把「喂进去的味道」夹到 100 —— 少了这一步，味道 108 与 100 会算出
   *     两个不同的门店分（0.45×8 = 3.6 分），来访系数跟着差 2.2%，
   *     判据「108 与 100 两态 `spawnChanceAt` 逐位相等」就永远不成立；
   *  ② 再把加权和夹到 100 —— 门面分是 0–100 的分，界面（`hud.ts` 的「门店 104」）按它读。
   * 总分 `total` 不夹：玩家仍看得见手艺加成的那 8 分（`score-cap.test.ts` ④ 钉着）。
   */
  const tasteForStore = Math.min(capOf("taste"), totalFinal);
  const storeScore = Math.min(
    STORE_SCORE_CAP,
    scoreOf({ taste: tasteForStore, look: charm, value: valueScore, cost: costScore }),
  );

  const result: RecipeScore = {
    soup: Math.round(soup),
    noodle: Math.round(noodle),
    total: Math.round(totalFinal),
    grade: gradeOf(totalFinal),
    charm: Math.round(charm),
    price: safePrice,
    valueScore: Math.round(valueScore),
    cost,
    margin: Math.round(margin * 100) / 100,
    marginRate,
    storeScore: Math.round(storeScore),
    subs,
  };
  memoKey = key;
  memoScore = result;
  return result;
}

/**
 * 单条 memo：配方不变时每分钟都重算是纯浪费——
 * 1000 局 × 600 分钟的确定性测试就是靠这个从 12s 压到毫秒级。
 * 返回值按只读对待，禁止调用方改写。
 */
let memoKey = "";
let memoScore: RecipeScore | null = null;

/**
 * 味道能撑起的价格倍率（开罗 Rarity 的位置）。
 * 味道 55 及以下 = 1.0（街坊价），味道 100 = 1.25（敢卖贵 25%）。
 * 顾客进店前按这个乘自己的钱包判「吃不吃得起」，吃不起就掉头走 ——
 * 所以涨价不是白捡的，得先把粉做好。 [INFERRED, MED]
 *
 * 放在 score.ts 而不是 customer.ts：菜单（P47）在顾客进门前就要按款判
 * 「这款我的钱够不够」，两边共用一个公式，别各写一套。
 */
export function priceTolerance(total: number): number {
  // 夹顶（P1060）：这条通道是「贵款吃不吃得起」，文档写的就是「味道 100 = 敢卖贵 25%」。
  // 味道能算到 108，不夹的话满配玩家会白拿 1.294（比 1.25 多 3.5% 的客单价）。
  return 1 + Math.max(0, Math.min(TOLERANCE_TASTE_CAP, total) - 55) / 180;
}
