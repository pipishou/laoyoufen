import { describe, expect, it } from "vitest";
import { CARDS, cardAvailable, cardById, cardLockText, pickCards } from "../src/flow/cards";
import { classicDeckRows, classicTodayCards } from "../src/ui/classicCards";
import { createInitialState, type GameState } from "../src/sim/state";

/** 固定夹具：classic 日循环的营业中（phase:"open"、day:1、finished:false、无 dayReport）。 */
function openState(seed = 11): GameState {
  const s = createInitialState("mb104-test-player", seed);
  s.phase = "open";
  return s;
}

describe("MB104′ P1445 · classic 今日牌只读适配器", () => {
  it("固定 open state：两次调用结果一致、3 张牌、source=pickCards、不改 state 深拷贝", () => {
    const s = openState();
    const before = structuredClone(s);
    expect(s.day).toBe(1);
    expect(s.finished).toBe(false);
    expect(s.dayReport).toBeNull();

    const a = classicTodayCards(s);
    const b = classicTodayCards(s);

    expect(a).toEqual(b);
    expect(a.source).toBe("pickCards");
    expect(a.ok).toBe(true);
    expect(a.reason).toBe("");
    expect(a.cards).toHaveLength(3);
    expect(a.cards.map((c) => c.id)).toEqual(pickCards(s).map((c) => c.id));
    expect(a.cards[0]!.id).toBe("open_regular");
    // 纯函数：state 深度不变（不走 JSON 近似，直接深拷贝比对）
    expect(s).toEqual(before);
  });

  it("每张牌 available/lockText 与 cardAvailable/cardLockText 一致，牌面与牌库一致", () => {
    const s = openState();
    const r = classicTodayCards(s);
    for (const card of r.cards) {
      const def = cardById(card.id)!;
      expect(card.name).toBe(def.name);
      expect(card.stake).toBe(def.stake);
      expect(card.available).toBe(cardAvailable(s, card.id));
      expect(card.lockText).toBe(cardLockText(s, card.id));
      // 抽出来的牌当天都能打 → 锁因为空串；若源函数说不能打，锁因必须非空
      if (card.available) expect(card.lockText).toBe("");
      else expect(card.lockText.length).toBeGreaterThan(0);
    }
  });

  it("非 open 状态返回空并说明原因：setup/prep/closing/finished/dayReport，且不改 state", () => {
    const setup = createInitialState("mb104-test-player", 11);
    const setupSnap = structuredClone(setup);
    const rSetup = classicTodayCards(setup);
    expect(rSetup.cards).toEqual([]);
    expect(rSetup.ok).toBe(false);
    expect(rSetup.source).toBe("pickCards");
    expect(rSetup.reason).toContain("还没开张");
    expect(setup).toEqual(setupSnap);

    for (const phase of ["prep", "closing"] as const) {
      const s = openState();
      s.phase = phase;
      const snap = structuredClone(s);
      const r = classicTodayCards(s);
      expect(r.cards, phase).toEqual([]);
      expect(r.ok, phase).toBe(false);
      expect(r.reason, phase).toContain("营业中");
      expect(s, phase).toEqual(snap);
    }

    const fin = openState();
    fin.finished = true;
    const finSnap = structuredClone(fin);
    const rFin = classicTodayCards(fin);
    expect(rFin.cards).toEqual([]);
    expect(rFin.ok).toBe(false);
    expect(rFin.reason).toBe("这局已经收摊了");
    expect(fin).toEqual(finSnap);

    const rep = openState();
    rep.dayReport = {} as NonNullable<GameState["dayReport"]>;
    const repSnap = structuredClone(rep);
    const rRep = classicTodayCards(rep);
    expect(rRep.cards).toEqual([]);
    expect(rRep.ok).toBe(false);
    expect(rRep.reason).toBe("先把今天的日结单收下");
    expect(rep).toEqual(repSnap);
  });

  it("open 但现金只剩 5 元：抽出的都是可打牌；牌库一览 12 行标出打不了的与原因", () => {
    const s = openState();
    s.cash = 5;
    const snap = structuredClone(s);

    const r = classicTodayCards(s);
    expect(r.ok).toBe(true);
    expect(r.cards.length).toBeGreaterThanOrEqual(1);
    expect(r.cards.length).toBeLessThanOrEqual(3);
    for (const card of r.cards) {
      expect(card.available, card.id).toBe(true);
      expect(card.lockText, card.id).toBe("");
      expect(card.available, card.id).toBe(cardAvailable(s, card.id));
    }

    const rows = classicDeckRows(s);
    expect(rows).toHaveLength(12);
    for (const row of rows) {
      expect(row.available, row.id).toBe(cardAvailable(s, row.id));
      expect(row.lockText, row.id).toBe(cardLockText(s, row.id));
      if (!row.available) expect(row.lockText.length, row.id).toBeGreaterThan(0);
    }
    // 钱不够时「跟料商多留一筐」应当打不了，且锁定原因与源函数逐字一致
    const supplier = rows.find((x) => x.id === "supplier_basket")!;
    expect(supplier.available).toBe(false);
    expect(supplier.lockText).toBe(cardLockText(s, "supplier_basket"));
    expect(supplier.lockText).toContain("手头还差");
    // 稳定牌不花现钱，照常可打
    expect(rows.find((x) => x.id === "open_regular")!.available).toBe(true);
    expect(s).toEqual(snap);
  });

  it("牌库一览：12 行顺序/牌名/赌性/可用性/锁因与牌库逐项一致；setup 下 12 张全不可打", () => {
    const s = openState();
    const before = structuredClone(s);
    const rows = classicDeckRows(s);
    expect(rows.map((r) => r.id)).toEqual(CARDS.map((c) => c.id));
    expect(rows.map((r) => r.name)).toEqual(CARDS.map((c) => c.name));
    expect(rows.map((r) => r.kind)).toEqual(CARDS.map((c) => c.kind));
    for (const row of rows) {
      expect(row.available, row.id).toBe(cardAvailable(s, row.id));
      expect(row.lockText, row.id).toBe(cardLockText(s, row.id));
    }
    expect(s).toEqual(before);

    const setup = createInitialState("mb104-test-player", 11);
    const setupRows = classicDeckRows(setup);
    expect(setupRows).toHaveLength(12);
    for (const row of setupRows) {
      expect(row.available, row.id).toBe(false);
      expect(row.lockText, row.id).toBe("还没开张，开档以后才能打牌");
      expect(row.lockText, row.id).toBe(cardLockText(setup, row.id));
    }
  });
});
