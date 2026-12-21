import { syncEditing, selectDish } from "../sim/menu";
import type { GameState } from "../sim/state";
import type { CardDef, CardId } from "./types";

/** 三张牌是当天可执行、可见后果的选择；永远不含随机数与时钟。 */
export const CARDS: readonly CardDef[] = [
  {
    id: "open_regular",
    name: "照常开门",
    do: "不改配方，按今天的价牌开门营业。",
    stake: "稳当",
    why: "照常开门最稳，客人照旧上门，先把今天走顺。",
  },
  {
    id: "sour_up",
    name: "多发酵一分",
    do: "把酸笋发酵拨到六十，再照常营业。",
    stake: "赌味道",
    why: "酸笋那勺再发酵些，味道分数往上走，客人更买账。",
  },
  {
    id: "two_toppings",
    name: "两味浇头都加",
    do: "给这碗加上酸笋和豆豉，再照常营业。",
    stake: "赌搭配",
    why: "酸笋和豆豉都加进碗里，老友味更全，吃着更香。",
  },
  {
    id: "one_more_yuan",
    name: "每碗多要一元",
    do: "把最便宜的在架那款加一元，再照常营业。",
    stake: "赌客缘",
    why: "挑一碗最便宜的添一元，每碗多收一点，看客人还买不买。",
  },
] as const;

export function cardById(id: CardId): CardDef | undefined {
  return CARDS.find((c) => c.id === id);
}

export function cardAvailable(state: GameState, id: CardId): boolean {
  if (!state || state.finished || state.dayReport || state.phase === "setup") return false;
  if (!cardById(id)) return false;
  if (id === "one_more_yuan") {
    return state.menu.some((m) => m.on && m.price < 99);
  }
  return true;
}

/**
 * 固定三张：一张稳牌，加两张当天的风险牌。按日号轮换，不读 rng。
 * 可选牌不够时只返仍可执行的牌；正常新档初始必为三张。
 */
export function pickCards(state: GameState): CardDef[] {
  const out: CardDef[] = [];
  const regular = cardById("open_regular");
  if (regular && cardAvailable(state, regular.id)) out.push(regular);
  const risky = ["sour_up", "two_toppings", "one_more_yuan"].filter((id) => cardAvailable(state, id));
  if (!risky.length) return out;
  const start = Math.abs(state.day) % risky.length;
  for (let i = 0; i < risky.length && out.length < 3; i += 1) {
    const c = cardById(risky[(start + i) % risky.length]);
    if (c) out.push(c);
  }
  return out;
}

/**
 * 把牌落到当天的编辑缓冲与菜单上。只改副本 state；调用者负责确认可用。
 * 配方效果全部走 sim 的 syncEditing，不另造第二套菜谱。
 */
export function applyCard(state: GameState, id: CardId): void {
  if (id === "open_regular") return;
  if (id === "sour_up") {
    state.recipe.soup[0] = 60;
    syncEditing(state);
    return;
  }
  if (id === "two_toppings") {
    for (const top of ["top.sourbamboo", "top.douchi"]) {
      if (!state.recipe.toppings.includes(top)) state.recipe.toppings.push(top);
    }
    syncEditing(state);
    return;
  }
  if (id === "one_more_yuan") {
    let best = -1;
    for (let i = 0; i < state.menu.length; i += 1) {
      const item = state.menu[i];
      if (!item || !item.on) continue;
      if (best < 0 || item.price < state.menu[best].price) best = i;
    }
    if (best >= 0) {
      selectDish(state, best);
      state.price = Math.min(99, state.price + 1);
      syncEditing(state);
    }
  }
}
