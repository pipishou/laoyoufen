import { describe, expect, it } from "vitest";
import { CARDS, cardAvailable, cardLockText } from "../src/flow/cards";
import { createInitialState, type GameState } from "../src/sim/state";
import {
  PIXEL_V5_SIZE,
  paintPixelV5Deck,
  pixelV5DeckRows,
} from "../src/ui/pixelV5";

function fresh(seed = 20261228): GameState {
  const s = createInitialState("mb96-test-player", seed);
  s.phase = "prep";
  return s;
}

function noContextCanvas(): HTMLCanvasElement {
  const canvas = {
    width: 0,
    height: 0,
    dataset: {} as DOMStringMap,
    getContext() {
      return null;
    },
  };
  return canvas as unknown as HTMLCanvasElement;
}

describe("MB96′ 广西像素风 V5 · 牌库页", () => {
  it("牌库绑定真实十二张牌：顺序、名字、稳赌类型逐项取自 CARDS，不写死样张", () => {
    const rows = pixelV5DeckRows(fresh());
    expect(rows).toHaveLength(12);
    expect(rows.map((r) => r.id)).toEqual(CARDS.map((c) => c.id));
    expect(rows.map((r) => r.name)).toEqual(CARDS.map((c) => c.name));
    expect(rows.filter((r) => r.kind === "steady")).toHaveLength(1);
    expect(rows[0]).toMatchObject({ id: "open_regular", kind: "steady", available: true });
  });

  it("可打牌写押什么，不可打牌写清为什么：跟 cardAvailable/cardLockText 同源", () => {
    const s = fresh();
    s.recipe.toppings = ["top.sourbamboo", "top.douchi"];
    const rows = pixelV5DeckRows(s);
    const byId = Object.fromEntries(rows.map((r) => [r.id, r]));
    for (const card of CARDS) {
      const ok = cardAvailable(s, card.id);
      expect(byId[card.id].available, card.id).toBe(ok);
      expect(byId[card.id].note, card.id).toBe(ok ? card.stake : cardLockText(s, card.id));
    }
    expect(byId.two_toppings.available).toBe(false);
    expect(byId.two_toppings.note).toContain("两样");
    expect(byId.one_less_yuan.available).toBe(false);
    expect(byId.one_less_yuan.note).toContain("价高");
  });

  it("无 2D 时牌库守卫返回 false、标记 v5Ready=0，不抛错并锁定 720×450", () => {
    const canvas = noContextCanvas();
    const ok = paintPixelV5Deck(canvas, fresh(), { day: 2, time: "06:05", served: 0, revenue: 0 });
    expect(ok).toBe(false);
    expect(canvas.width).toBe(PIXEL_V5_SIZE.width);
    expect(canvas.height).toBe(PIXEL_V5_SIZE.height);
    expect(canvas.dataset.v5Ready).toBe("0");
  });
});
