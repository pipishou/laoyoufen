import { investById } from "../data/invest";
import { lossSplitOf } from "../sim/bottleneck";
import { scoreOf } from "../sim/dish";
import { frenzyManualCheck, shiftCheck } from "../sim/frenzy";
import { nextHook } from "../sim/hook";
import { investSlotsLeft, investToday } from "../sim/invest";
import { todayMarket, tomorrowMarketOf } from "../sim/market";
import { dishPrice, scoreDish } from "../sim/menu";
import { signatureViews } from "../sim/signature";
import type { GameState, MenuItem } from "../sim/state";
import type { CardDef, CardId } from "./types";

/** 一张牌的赌性：健牌（兜底）或赌牌（有代价） */
export type CardKind = "steady" | "gamble";

/**
 * 牌落到 sim 上的一个动作。牌本身只吐「做什么」，真正的数值动作由
 * `runDay` 逐个调 sim 既有导出（invest / 滑杆 / 浇头 / 价格 / shift / 招牌 / 热卖）。
 * 这样牌库不另造一套经济，也不改任何数值权重。
 */
export type PlanAction =
  | { kind: "invest"; investId: string }
  | { kind: "soup"; index: number; value: number }
  | { kind: "topping"; toppingId: string }
  | { kind: "price"; menuIndex: number; price: number }
  | { kind: "shift"; shift: "pull" }
  | { kind: "signature"; signatureId: string }
  | { kind: "frenzy" };

/** 牌库里的牌：在 `CardDef` 四行文案之外带赌性与可用性（effects 返回 null = 今天递不出来）。 */
export interface DeckCard extends CardDef {
  kind: CardKind;
  /** 可用时返回要执行的动作；不可用返回 null。纯函数，不改 state、不耗 rng。 */
  effects(state: GameState): PlanAction[] | null;
}

const TWO_TOPPINGS = ["top.sourbamboo", "top.douchi"] as const;

/** 牌面之外的门槛：整局结束 / 日结单未收 / 还没开档，都不递牌 */
function baseOk(state: GameState | null | undefined): state is GameState {
  if (!state || !state.menu) return false;
  return !state.finished && !state.dayReport && state.phase !== "setup";
}

function investPlan(state: GameState, investId: string): PlanAction[] | null {
  const def = investById(investId);
  if (!def) return null;
  if (investToday(state, def.id)) return null;
  if (investSlotsLeft(state) <= 0) return null;
  if (Math.round(state.cash) < def.costYuan) return null;
  return [{ kind: "invest", investId: def.id }];
}

interface CheapestDish {
  index: number;
  item: MenuItem;
  /** 展示价：菜单价 + 份量加成（和玩家看到的价牌同一个数） */
  shown: number;
  /** 每碗食材成本（scoreDish 的 cost） */
  cost: number;
}

/** 最便宜的在架款（并列取靠前的） */
function cheapestOnSale(state: GameState): CheapestDish | null {
  let best: CheapestDish | null = null;
  for (let i = 0; i < state.menu.length; i += 1) {
    const item = state.menu[i];
    if (!item || !item.on) continue;
    const shown = dishPrice(item);
    if (!best || shown < best.shown) best = { index: i, item, shown, cost: 0 };
  }
  if (!best) return null;
  best.cost = scoreDish(best.item, state).cost;
  return best;
}

/**
 * 十二张牌。id 固定（见 docs/产品/AI轻量化-2026-12-21/03-方案.md 表 5-1）；
 * 牌面四行：牌名 / 做什么 / 赌的是什么 / 阿莫一句。
 * 每张都映射 sim 里既有的动作，牌库本身不改任何数值。
 */
export const CARDS: readonly DeckCard[] = [
  {
    id: "open_regular",
    name: "照常开门",
    do: "不改配方，按今天的价牌开门营业。",
    stake: "不赌什么，只图稳当",
    why: "照常开门最稳，不多赚也不亏，先把今天走顺。",
    kind: "steady",
    effects(state) {
      return baseOk(state) ? [] : null;
    },
  },
  {
    id: "supplier_basket",
    name: "跟料商多留一筐",
    do: "花五十元多留一筐料，再照常营业。",
    stake: "赌灶台用得上",
    why: "多留一筐料灶台多出碗；卖不掉，料钱白花。",
    kind: "gamble",
    effects(state) {
      return baseOk(state) ? investPlan(state, "supplier") : null;
    },
  },
  {
    id: "master_day",
    name: "请老师傅来看一天",
    do: "花一百二十元请老师傅掌一天勺。",
    stake: "赌出碗快不快",
    why: "老师傅掌勺火候稳出碗快；卖不动只多一堆料。",
    kind: "gamble",
    effects(state) {
      return baseOk(state) ? investPlan(state, "master") : null;
    },
  },
  {
    id: "night_market",
    name: "夜市摆到十点",
    do: "花三百元把摊子支到夜市，连摆两天。",
    stake: "赌夜里有人逛",
    why: "摊子支到夜市连摆两晚；夜里冷清，钱就白垫。",
    kind: "gamble",
    effects(state) {
      return baseOk(state) ? investPlan(state, "night_market") : null;
    },
  },
  {
    id: "live_stream",
    name: "开一场直播",
    do: "花一百八十元开一场直播招客。",
    stake: "赌街上正好人多",
    why: "直播只开一天，播完就散；街上人少钱白花。",
    kind: "gamble",
    effects(state) {
      return baseOk(state) ? investPlan(state, "livestream") : null;
    },
  },
  {
    id: "sour_up",
    name: "酸笋发酵拨到 60",
    do: "把酸笋发酵从四十拨到六十。",
    stake: "赌多这一口发酵",
    why: "发酵多一分味道分往上走，料钱也涨一点。",
    kind: "gamble",
    effects(state) {
      if (!baseOk(state)) return null;
      if (!(state.recipe.soup[0] < 60)) return null;
      return [{ kind: "soup", index: 0, value: 60 }];
    },
  },
  {
    id: "two_toppings",
    name: "加两样浇头",
    do: "给这碗加上酸笋和豆豉浇头。",
    stake: "赌两味搭不搭",
    why: "酸笋豆豉都加更对味，浇头也占成本。",
    kind: "gamble",
    effects(state) {
      if (!baseOk(state)) return null;
      const have = state.recipe.toppings;
      if (have.length >= 2) return null;
      const missing = TWO_TOPPINGS.filter((t) => !have.includes(t));
      if (!missing.length) return null;
      return missing.map((toppingId) => ({ kind: "topping" as const, toppingId }));
    },
  },
  {
    id: "one_more_yuan",
    name: "每碗加一元",
    do: "最便宜的在架款加一元，再照常营业。",
    stake: "赌客缘少走客",
    why: "每碗多收一元看客人买不买，嫌贵可能就走。",
    kind: "gamble",
    effects(state) {
      if (!baseOk(state)) return null;
      if (lossSplitOf(state).dominant === "price") return null;
      const best = cheapestOnSale(state);
      if (!best) return null;
      if (best.shown > 11) return null;
      const next = best.item.price + 1;
      if (best.shown + 1 < best.cost + 1) return null;
      return [{ kind: "price", menuIndex: best.index, price: next }];
    },
  },
  {
    id: "one_less_yuan",
    name: "让利街坊一元",
    do: "最便宜的在架款让一元，再照常营业。",
    stake: "赌回头客多来",
    why: "每碗少收一元想留住客，少赚的让出去。",
    kind: "gamble",
    effects(state) {
      if (!baseOk(state)) return null;
      if (lossSplitOf(state).dominant !== "price") return null;
      const best = cheapestOnSale(state);
      if (!best) return null;
      const next = best.item.price - 1;
      if (next < 1) return null;
      // 下限：让完以后展示价仍不低于成本 + 1
      if (best.shown - 1 < best.cost + 1) return null;
      return [{ kind: "price", menuIndex: best.index, price: next }];
    },
  },
  {
    id: "regular_pull",
    name: "早上先招呼一轮熟客",
    do: "花三十元招呼熟客，头一小时来客多两成半。",
    stake: "赌熟客认这口",
    why: "招呼一轮来客多两成半；人不买账白垫三十。",
    kind: "gamble",
    effects(state) {
      if (!baseOk(state)) return null;
      if (!shiftCheck(state, "pull").ok) return null;
      return [{ kind: "shift", shift: "pull" }];
    },
  },
  {
    id: "signature_yajiao",
    name: "挂上招牌「酸笋鸭脚粉」",
    do: "押两万六挂招牌，到店率涨四个点。",
    stake: "赌后面客流回本",
    why: "招牌一挂到店率涨四个点；两万六先押，回本看后面。",
    kind: "gamble",
    effects(state) {
      if (!baseOk(state)) return null;
      const view = signatureViews(state).find((v) => v.def.id === "yajiao");
      if (!view || !view.canOpen) return null;
      return [{ kind: "signature", signatureId: "yajiao" }];
    },
  },
  {
    id: "lunch_frenzy",
    name: "开灶火·押午市",
    do: "槽到二十五点开火，来客翻倍半小时。",
    stake: "赌这半小时撞高峰",
    why: "开火只撑半小时；没撞上峰，这把火就白烧。",
    kind: "gamble",
    effects(state) {
      if (!baseOk(state)) return null;
      if (!frenzyManualCheck(state).ok) return null;
      return [{ kind: "frenzy" }];
    },
  },
] as const;

export function cardById(id: CardId): DeckCard | undefined {
  return CARDS.find((c) => c.id === id);
}

export function cardAvailable(state: GameState, id: CardId): boolean {
  const card = cardById(id);
  if (!card) return false;
  return card.effects(state) !== null;
}

/** 递牌权重：和晨报「今天最该干的一件事」（nextHook）同源，再看昨日流失主因、行情、段位、钱。 */
function pickWeight(state: GameState, id: CardId): number {
  let w = 1;
  const hook = nextHook(state);
  const dom = lossSplitOf(state).dominant;
  const total = scoreOf(state).total;
  const hookBonus: Record<string, string[]> = {
    capacity: ["supplier_basket", "master_day", "lunch_frenzy"],
    price: ["one_less_yuan", "one_more_yuan"],
    grade: ["two_toppings", "sour_up"],
    gear: ["supplier_basket", "master_day"],
    street: ["night_market", "live_stream"],
    arena: ["signature_yajiao"],
    menu: ["two_toppings", "sour_up"],
    none: [],
  };
  if ((hookBonus[hook.kind] ?? []).includes(id)) w += 2;
  if (dom === "price" && id === "one_less_yuan") w += 3;
  if (dom === "queue" && id === "supplier_basket") w += 2;
  if (dom === "wait" && id === "master_day") w += 2;
  if (dom !== "price" && id === "one_more_yuan") w += 1;
  if (total >= 68 && total <= 70 && id === "sour_up") w += 3;
  if (todayMarket(state) && id === "live_stream") w += 1;
  if (tomorrowMarketOf(state) && id === "night_market") w += 1;
  if ((state.days?.length ?? 0) < 3 && id === "two_toppings") w += 2;
  if (id === "regular_pull" && shiftCheck(state, "pull").ok) w += 1;
  if (id === "lunch_frenzy" && frenzyManualCheck(state).ok) w += 1;
  const sig = signatureViews(state).find((v) => v.def.id === "yajiao");
  if (id === "signature_yajiao" && sig?.canOpen) w += 4;
  if (id === "signature_yajiao" && Math.round(state.cash) >= 26000) w += 1;
  return w;
}

/**
 * 今天递哪三张：一张稳牌（照常开门）+ 两张赌牌。
 * 确定性、不耗 rng；同 state 同结果。新玩家前三天一定含照常开门。
 * 可选牌不够时只返仍可执行的；一张都没有时兜底照常开门。
 */
export function pickCards(state: GameState): CardDef[] {
  const roundOne = CARDS.filter((c) => cardAvailable(state, c.id));
  if (!roundOne.length) {
    const fallback = cardById("open_regular");
    return fallback ? [fallback] : [];
  }
  const steady = roundOne.find((c) => c.kind === "steady");
  const gambles = roundOne
    .filter((c) => c.kind === "gamble")
    .map((c, order) => ({ c, w: pickWeight(state, c.id), order }))
    .sort((a, b) => b.w - a.w || a.order - b.order)
    .map((x) => x.c);
  const out: DeckCard[] = [];
  if (steady) out.push(steady);
  for (const g of gambles) {
    if (out.length >= 3) break;
    out.push(g);
  }
  // 赌牌不够时拿剩下的稳牌/其它牌补到三张（通常只剩 open_regular 是稳牌，不会重复）
  if (out.length < 3) {
    for (const c of roundOne) {
      if (out.length >= 3) break;
      if (!out.includes(c)) out.push(c);
    }
  }
  return out;
}

function investLockText(state: GameState, investId: string): string {
  const def = investById(investId);
  if (!def) return "这项生意眼下盘不下来";
  if (investToday(state, def.id)) return "今天已经排上这项了";
  if (investSlotsLeft(state) <= 0) return "今天的两个投资位已经占满";
  if (Math.round(state.cash) < def.costYuan) return `手头还差 ¥${def.costYuan - Math.round(state.cash)}`;
  return "今天盘不动这项";
}

function shiftLockText(block: string): string {
  switch (block) {
    case "used": return "今天已经招呼过一轮了";
    case "cash": return "手头现金不够先垫这三十元";
    case "empty": return "今天还没开档";
    case "event": return "手上还有事没处理完";
    case "report": return "先把今天的日结单收下";
    case "away": return "人不在店里";
    default: return "眼下招呼不了熟客";
  }
}

function frenzyLockText(block: string): string {
  switch (block) {
    case "used": return "今天已经押过一次午市了";
    case "live": return "灶上的火还旺着";
    case "cooling": return "灶刚撤火，还得再缓一阵";
    case "short": return "灶温还没攒到二十五，再等等";
    case "event": return "手上还有事没处理完";
    case "report": return "先把今天的日结单收下";
    case "away": return "人不在店里";
    default: return "眼下押不了午市";
  }
}

/**
 * 牌库一览里「今天为什么打不出这张」的一句玩家话；今天能打时返回空串。
 * 与 cardAvailable 同源：effects(state) 不为 null 就算能打。
 */
export function cardLockText(state: GameState, id: CardId): string {
  const card = cardById(id);
  if (!card) return "没这张牌";
  if (card.effects(state) !== null) return "";
  if (state.finished) return "这局已经收摊了";
  if (state.dayReport) return "先把今天的日结单收下";
  if (state.phase === "setup") return "还没开张，开档以后才能打牌";
  switch (id) {
    case "supplier_basket": return investLockText(state, "supplier");
    case "master_day": return investLockText(state, "master");
    case "night_market": return investLockText(state, "night_market");
    case "live_stream": return investLockText(state, "livestream");
    case "sour_up": return "酸笋发酵已经六十或更高";
    case "two_toppings": return "浇头已经加满两样";
    case "one_more_yuan": {
      const best = cheapestOnSale(state);
      if (!best) return "店里没有在架的款";
      if (lossSplitOf(state).dominant === "price") return "昨天流失主因是价高，今天再涨不合适";
      return "最便宜那款已经卖到十一元以上";
    }
    case "one_less_yuan": {
      const best = cheapestOnSale(state);
      if (!best) return "店里没有在架的款";
      if (lossSplitOf(state).dominant !== "price") return "昨天流失主因不是价高，让利不对症";
      if (best.shown - 1 < best.cost + 1) return "再让一元就贴到成本了";
      if (best.shown - 1 < 1) return "价牌不能再低了";
      return "今天让不动";
    }
    case "regular_pull": return shiftLockText(shiftCheck(state, "pull").block);
    case "signature_yajiao": {
      const view = signatureViews(state).find((v) => v.def.id === "yajiao");
      if (!view) return "招牌还没解锁";
      if (!view.gradeOk) return "招牌等级还不够";
      if (!view.affordable) return "手头现金不够挂招牌";
      return "今天挂不了这块招牌";
    }
    case "lunch_frenzy": return frenzyLockText(frenzyManualCheck(state).block);
    case "open_regular": return "今天开不了门";
    default: return "今天打不出这张牌";
  }
}
