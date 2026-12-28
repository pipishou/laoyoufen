import { CARDS, cardAvailable, cardById, cardLockText } from "../flow/cards";
import type { CardDef } from "../flow/types";
import type { GameState } from "../sim/state";
import {
  PIXEL_V5_SIZE,
  Px,
  clearPixelV5Issues,
  drawBottomHud,
  drawDeckLibrary,
  drawEvening,
  drawLive,
  drawShopBase,
  drawSelect,
  drawTopHud,
  pixelV5Issues,
  setPixelV5Cards,
  setPixelV5Deck,
  setPixelV5Evening,
  setPixelV5SelectMeta,
} from "./pixelV5Art";

/**
 * 批 MB95′ · 广西像素风 V5 的产品绑定。
 *
 * 画艺在 pixelV5Art.ts（只拿数据、只画 Canvas）；这里负责把真实牌面、账本和
 * 营业时钟翻译成画布接受的结构。视觉画布不读时钟、不写存档、不发请求。
 */

type CanvasFactory = OffscreenCanvas | HTMLCanvasElement;

export interface PixelV5SelectMeta {
  day: number;
  time: string;
  served: number;
  revenue: number;
}

export interface PixelV5LiveMeta {
  day: number;
  clock: string;
  served: number;
  revenue: number;
  status: string;
  line: string;
  paceLabel: string;
}

export interface PixelV5EveningMeta {
  day: number;
  topDish: string;
  topDishCount: number | null;
  revenue: number;
  served: number;
  quote: string;
  canPoster: boolean;
  statusText: string;
}

export interface PixelV5DeckRow {
  id: string;
  name: string;
  kind: "steady" | "gamble";
  available: boolean;
  /** 可打时写“赌什么”，不可打时写 cardLockText 给出的玩家话。 */
  note: string;
}

const CARD_THEMES = [
  { fill: "#fbf0cd", tint: "#cfe3b2", tintD: "#9ebd8e", head: "#3d7d50", accent: "#315f3c" },
  { fill: "#fbf0cd", tint: "#f5dc98", tintD: "#d0ad62", head: "#b07a1e", accent: "#9b6513" },
  { fill: "#fbf0cd", tint: "#f3c9b6", tintD: "#d19c86", head: "#b54836", accent: "#9a3527" },
] as const;

function isCardKindSteady(card: CardDef): boolean {
  return cardById(card.id)?.kind === "steady";
}

function paint(canvas: HTMLCanvasElement, run: (p: InstanceType<typeof Px>) => void): boolean {
  if (!canvas || typeof canvas.getContext !== "function") return false;
  if (canvas.width !== PIXEL_V5_SIZE.width) canvas.width = PIXEL_V5_SIZE.width;
  if (canvas.height !== PIXEL_V5_SIZE.height) canvas.height = PIXEL_V5_SIZE.height;
  const ctx = canvas.getContext("2d");
  if (!ctx) {
    canvas.dataset.v5Ready = "0";
    return false;
  }
  clearPixelV5Issues();
  try {
    run(new Px(canvas));
    const issues = pixelV5Issues();
    canvas.dataset.v5Ready = issues.length ? "0" : "1";
    canvas.dataset.v5Issues = issues.slice(0, 8).join(" | ").slice(0, 600);
    return issues.length === 0;
  } catch {
    canvas.dataset.v5Ready = "0";
    canvas.dataset.v5Issues = "paint-failed";
    return false;
  }
}

/** 画晨间选牌幕。真实牌保留在 DOM 透明热区里；这里只负责看起来是一套像素界面。 */
export function paintPixelV5Cards(
  canvas: HTMLCanvasElement,
  cards: readonly CardDef[],
  cardWhy: Readonly<Record<string, string>>,
  meta: PixelV5SelectMeta,
): boolean {
  const chosen = cards.slice(0, 3).map((card, idx) => {
    const steady = isCardKindSteady(card);
    const theme = steady ? CARD_THEMES[0] : CARD_THEMES[(idx % 2) + 1];
    return {
      key: card.id,
      ...theme,
      category: steady ? "稳牌 · 照常开门" : "赌牌 · 押一手",
      title: card.name,
      body: card.do,
      boxes: [["押什么", card.stake]],
      quote: cardWhy[card.id] ?? card.why,
      foot: steady ? "稳牌 · 不赌不亏" : "赌牌 · 输赢看明天",
      no: `${String(idx + 1).padStart(2, "0")} / ${String(Math.max(1, chosenCount(cards))).padStart(2, "0")}`,
      whyLabel: "阿莫说",
    };
  });
  setPixelV5Cards(chosen);
  setPixelV5SelectMeta(meta);
  return paint(canvas, (p) => drawSelect(p, { selected: 0 }));
}

function chosenCount(cards: readonly CardDef[]): number {
  return Math.max(1, Math.min(3, cards.length));
}

/** 画营业中的整店底图 + HUD；真实数字由 paintLive() 在每次 sim 分钟推进后喂进来。 */
export function paintPixelV5Live(canvas: HTMLCanvasElement, meta: PixelV5LiveMeta): boolean {
  const served = Math.max(0, Math.round(meta.served));
  const revenue = Math.max(0, Math.round(meta.revenue));
  return paint(canvas, (p) => {
    drawLive(p, { chrome: false });
    drawTopHud(p, {
      time: `第 ${Math.max(1, Math.round(meta.day))} 天 · ${meta.clock}`,
      status: meta.status,
      statusBg: "#315f3c",
      statusDot: "#76bb96",
      served: `${served} 碗`,
      income: `¥${revenue}`,
    });
    drawBottomHud(p, {
      a1: meta.line,
      a2: "",
      centerLabel: "收 市",
      rightLabel: `节奏 ${meta.paceLabel} ›`,
    });
  });
}

/** 画收市晚报。topDishCount 缺失时由 drawEvening 写「碗数未记」，不填 0 假装真实。 */
export function paintPixelV5Evening(canvas: HTMLCanvasElement, meta: PixelV5EveningMeta): boolean {
  setPixelV5Evening({
    day: Math.max(1, Math.round(meta.day)),
    title: "今日晚报",
    topDish: meta.topDish,
    topDishCount: meta.topDishCount,
    revenue: Math.max(0, Math.round(meta.revenue)),
    served: Math.max(0, Math.round(meta.served)),
    quote: meta.quote,
    canPoster: meta.canPoster,
    statusText: meta.statusText,
  });
  return paint(canvas, (p) => drawEvening(p));
}

/**
 * 批 MB97′ · classic 的同一张 V5 整店底图。
 *
 * 它只做 HUD 的静态背景：不读存档、不接收点击，classic 的模拟与所有 DOM 控件
 * 仍然由 ui/hud.ts 负责。底图略压暗，给纸账页和文字让对比度。
 */
export function paintPixelV5ClassicBackdrop(canvas: HTMLCanvasElement): boolean {
  return paint(canvas, (p) => {
    p.reset();
    drawShopBase(p);
    p.R(0, 0, 480, 300, "rgba(13,17,23,0.26)");
  });
}

/** 牌库一览：完整十二张牌 + 今天真实可用性；不可用的原因直接取 cardLockText，不在画布里编。 */
export function pixelV5DeckRows(state: GameState): PixelV5DeckRow[] {
  return CARDS.map((card) => {
    const available = cardAvailable(state, card.id);
    return {
      id: card.id,
      name: card.name,
      kind: cardById(card.id)?.kind === "steady" ? "steady" : "gamble",
      available,
      note: available ? card.stake : cardLockText(state, card.id),
    };
  });
}

export function paintPixelV5Deck(canvas: HTMLCanvasElement, state: GameState, meta: PixelV5SelectMeta): boolean {
  const rows = pixelV5DeckRows(state);
  setPixelV5Deck(rows, meta);
  return paint(canvas, (p) => drawDeckLibrary(p));
}

export function supportsPixelV5Canvas(): boolean {
  try {
    const c: CanvasFactory = document.createElement("canvas");
    if (!("getContext" in c)) return false;
    const ctx = c.getContext("2d");
    return !!ctx;
  } catch {
    return false;
  }
}

export { PIXEL_V5_SIZE };
