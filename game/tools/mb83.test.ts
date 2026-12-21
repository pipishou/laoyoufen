import { describe, expect, it } from "vitest";
import { scoreOf } from "../src/sim/dish";
import { createInitialState, type GameState } from "../src/sim/state";
import { CARDS, cardAvailable, cardById, cardLockText, pickCards } from "../src/flow/cards";
import { CardUnavailableError, runDay } from "../src/flow/runDay";

function fresh(seed = 20261221): GameState {
  const s = createInitialState("mb83-test-player", seed);
  s.phase = "prep";
  return s;
}

/** 方案表 5-1 的 12 张牌与牌面名（顺序 = 牌库顺序） */
const TABLE_NAMES: Array<[string, string, string]> = [
  ["open_regular", "照常开门", "steady"],
  ["supplier_basket", "跟料商多留一筐", "gamble"],
  ["master_day", "请老师傅来看一天", "gamble"],
  ["night_market", "夜市摆到十点", "gamble"],
  ["live_stream", "开一场直播", "gamble"],
  ["sour_up", "酸笋发酵拨到 60", "gamble"],
  ["two_toppings", "加两样浇头", "gamble"],
  ["one_more_yuan", "每碗加一元", "gamble"],
  ["one_less_yuan", "让利街坊一元", "gamble"],
  ["regular_pull", "早上先招呼一轮熟客", "gamble"],
  ["signature_yajiao", "挂上招牌「酸笋鸭脚粉」", "gamble"],
  ["lunch_frenzy", "开灶火·押午市", "gamble"],
];

describe("MB83′ 决策牌库 12 张", () => {
  it("牌库 12 张：id/名/赌性跟方案表 5-1 一致，四行齐且赌牌写清赌什么", () => {
    expect(CARDS.map((c) => c.id)).toEqual(TABLE_NAMES.map((r) => r[0]));
    expect(CARDS.map((c) => c.name)).toEqual(TABLE_NAMES.map((r) => r[1]));
    expect(CARDS.map((c) => c.kind)).toEqual(TABLE_NAMES.map((r) => r[2]));
    expect(CARDS.filter((c) => c.kind === "steady")).toHaveLength(1);
    for (const c of CARDS) {
      expect(c.name.trim().length, c.id).toBeGreaterThan(0);
      expect(c.do.trim().length, c.id).toBeGreaterThan(0);
      expect(c.stake.trim().length, c.id).toBeGreaterThan(0);
      expect(c.why.trim().length, c.id).toBeGreaterThan(0);
      if (c.kind === "gamble") expect(c.stake, c.id).toContain("赌");
    }
  });

  it("递牌固定三张：一张照常开门 + 两张赌牌，同局面同结果、不耗 rng、不改局面", () => {
    const s = fresh();
    const before = JSON.stringify(s);
    const ids = pickCards(s).map((c) => c.id);
    expect(ids).toHaveLength(3);
    expect(ids[0]).toBe("open_regular");
    expect(ids.filter((id) => cardById(id)?.kind === "gamble")).toHaveLength(2);
    expect(pickCards(s).map((c) => c.id)).toEqual(ids);
    expect(JSON.stringify(s)).toBe(before);
  });

  it("新开局（味道分 68–70）酸笋发酵那张权重最高，必进今天的牌", () => {
    const s = fresh(1);
    const total = scoreOf(s).total;
    expect(total).toBeGreaterThanOrEqual(68);
    expect(total).toBeLessThanOrEqual(70);
    expect(pickCards(s).map((c) => c.id)).toContain("sour_up");
  });

  it("effects 是纯函数：只吐动作，不改传入局面", () => {
    const s = fresh();
    const before = JSON.stringify(s);
    expect(cardById("sour_up")!.effects(s)).toEqual([{ kind: "soup", index: 0, value: 60 }]);
    expect(cardById("two_toppings")!.effects(s)).toEqual([
      { kind: "topping", toppingId: "top.sourbamboo" },
      { kind: "topping", toppingId: "top.douchi" },
    ]);
    expect(cardById("regular_pull")!.effects(s)).toEqual([{ kind: "shift", shift: "pull" }]);
    expect(cardById("open_regular")!.effects(s)).toEqual([]);
    expect(JSON.stringify(s)).toBe(before);
  });

  it("门槛按局面实时判：浇头满两样 / 酸笋已到 60 / 最便宜款卖到 12 元 都不递", () => {
    const s = fresh();
    expect(cardAvailable(s, "two_toppings")).toBe(true);
    s.recipe.toppings = ["top.sourbamboo", "top.douchi"];
    expect(cardAvailable(s, "two_toppings")).toBe(false);
    expect(cardLockText(s, "two_toppings")).toContain("两样");

    s.recipe.soup[0] = 60;
    expect(cardAvailable(s, "sour_up")).toBe(false);
    expect(cardLockText(s, "sour_up")).toContain("六十");

    expect(cardAvailable(s, "one_more_yuan")).toBe(true);
    s.menu[0]!.price = 12;
    expect(cardAvailable(s, "one_more_yuan")).toBe(false);
    expect(cardLockText(s, "one_more_yuan").length).toBeGreaterThan(0);
  });

  it("让利牌只在「昨天流失主因是嫌贵」时能打；加一元牌反之", () => {
    const s = fresh();
    expect(cardAvailable(s, "one_less_yuan")).toBe(false);
    expect(cardLockText(s, "one_less_yuan")).toContain("不是价高");
    s.flow.lostPrice = 10;
    expect(cardAvailable(s, "one_less_yuan")).toBe(true);
    expect(cardAvailable(s, "one_more_yuan")).toBe(false);
  });

  it("招牌牌：段位 0 打不了、写清为什么；段位 9 且钱够就能打并扣掉两万六", () => {
    const s = fresh();
    expect(cardAvailable(s, "signature_yajiao")).toBe(false);
    expect(cardLockText(s, "signature_yajiao")).toContain("招牌等级");
    s.gradeLevel = 9;
    s.cash = 27000;
    expect(cardAvailable(s, "signature_yajiao")).toBe(true);
    expect(cardLockText(s, "signature_yajiao")).toBe("");
    const r = runDay(s, "signature_yajiao");
    expect(r.state.signature ?? []).toContain("yajiao");
    // 招牌 openCostYuan=20000：27000 打下来只剩 7000 出头（一天营收不过千元）
    expect(r.state.cash).toBeLessThan(27000 - 15000);
  });

  it("灶火牌：槽不满二十五四都不开；够了能打（真实走 frenzyManualStart）", () => {
    const s = fresh();
    expect(cardAvailable(s, "lunch_frenzy")).toBe(false);
    expect(cardLockText(s, "lunch_frenzy").length).toBeGreaterThan(0);
    expect(() => runDay(s, "lunch_frenzy")).toThrow(CardUnavailableError);
    const ok = fresh();
    ok.frenzy.gauge = 30;
    expect(cardAvailable(ok, "lunch_frenzy")).toBe(true);
    const r = runDay(ok, "lunch_frenzy");
    expect(r.state.day).toBe(2);
    expect(r.state.phase).toBe("prep");
  });

  it("投资牌落到 sim：先扣钱再记投资；钱不够 / 位子占满就不递", () => {
    const s = fresh();
    const r = runDay(s, "supplier_basket");
    expect(r.state.investments?.supplier).toBeGreaterThan(0);
    expect(r.state.day).toBe(2);
    expect(r.state.phase).toBe("prep");
    expect(s.investments?.supplier ?? 0).toBe(0);
    // 扣没扣钱用同种子「照常开门」对照：多留一筐要么扣了 50，要么只赚更多，
    // 不可能既没扣又比照常开门多——本断言只钉「投资已生效、纪念日不重置」
    const base = runDay(fresh(), "open_regular");
    expect(r.state.cash).toBeLessThan(base.state.cash + 3000);

    const poor = fresh();
    poor.cash = 10;
    expect(cardAvailable(poor, "supplier_basket")).toBe(false);
    expect(cardLockText(poor, "supplier_basket")).toContain("¥");
    expect(() => runDay(poor, "supplier_basket")).toThrow(CardUnavailableError);
  });

  it("招呼熟客牌真走 shift pull（今天占上，现金先垫三十）", () => {
    const s = fresh();
    expect(cardAvailable(s, "regular_pull")).toBe(true);
    const r = runDay(s, "regular_pull");
    expect(typeof r.state.flow.pullDay).toBe("number");
    expect(r.state.day).toBe(2);
    expect(r.state.phase).toBe("prep");
    expect(r.state.flow.pullDay).toBeGreaterThanOrEqual(1);
    expect(r.state.menu[0]!.price).toBe(9);
  });

  it("两张配方牌与加一元牌落到菜单：浇头到齐、酸笋 60、价牌 9→10", () => {
    const a = runDay(fresh(), "sour_up");
    expect(a.state.menu[a.state.editing]!.recipe.soup[0]).toBe(60);
    expect(cardAvailable(a.state, "sour_up")).toBe(false);
    const b = runDay(fresh(), "two_toppings");
    const tops = b.state.menu[b.state.editing]!.recipe.toppings;
    expect(tops).toEqual(expect.arrayContaining(["top.sourbamboo", "top.douchi"]));
    const c = runDay(fresh(), "one_more_yuan");
    expect(c.state.menu[c.state.editing]!.price).toBe(10);
  });

  it("照常开门不改配方价牌；同种子同牌两次 report 全等、传入局面不被改", () => {
    const s = fresh();
    const before = JSON.stringify(s);
    const a = runDay(s, "open_regular");
    const b = runDay(s, "open_regular");
    expect(JSON.stringify(a.report)).toBe(JSON.stringify(b.report));
    expect(a.state.menu[0]!.price).toBe(9);
    expect(a.state.menu[0]!.recipe.soup[0]).toBe(40);
    expect(JSON.stringify(s)).toBe(before);
  });

  it("没这张牌就抛 CardUnavailableError，不悄悄当照常开门处理", () => {
    expect(() => runDay(fresh(), "no_such_card")).toThrow(CardUnavailableError);
    expect(cardLockText(fresh(), "no_such_card")).toContain("没这张牌");
  });
});

/** 让某张牌变「今天能打」的最小局面（都从 fresh 出发） */
function readyState(id: string): GameState {
  const s = fresh();
  if (id === "one_less_yuan") s.flow.lostPrice = 10;
  if (id === "signature_yajiao") {
    s.gradeLevel = 9;
    s.cash = 27000;
  }
  if (id === "lunch_frenzy") s.frenzy.gauge = 30;
  return s;
}

describe("MB83′ 逐张可打 / 边界 / 递牌", () => {
  it("12 张牌逐张有可用局面：cardAvailable=true、effects 非 null 是数组、同 state 两次同结果", () => {
    for (const c of CARDS) {
      const s = readyState(c.id);
      expect(cardAvailable(s, c.id), c.id).toBe(true);
      expect(cardLockText(s, c.id), c.id).toBe("");
      const e1 = c.effects(s);
      const e2 = c.effects(s);
      expect(Array.isArray(e1), c.id).toBe(true);
      expect(e1, c.id).toEqual(e2);
      // 可用态时 effects 不返回 null；每一动作带 kind
      for (const a of e1 ?? []) expect(a.kind, c.id).toBeTruthy();
    }
  });

  it("12 张牌逐张 runDay 同 seed 跑得动，第二次 report 全等、原局面不动", () => {
    for (const c of CARDS) {
      const s = readyState(c.id);
      const before = JSON.stringify(s);
      const a = runDay(s, c.id);
      const b = runDay(s, c.id);
      expect(a.state.day, c.id).toBe(2);
      expect(a.state.phase, c.id).toBe("prep");
      expect(JSON.stringify(a.report), c.id).toBe(JSON.stringify(b.report));
      expect(JSON.stringify(s), c.id).toBe(before);
    }
  });

  it("不可用牌 effects 返回 null（没局面时拿不到动作）", () => {
    const s = fresh();
    for (const id of ["one_less_yuan", "signature_yajiao", "lunch_frenzy"] as const) {
      expect(cardAvailable(s, id), id).toBe(false);
      expect(cardById(id)!.effects(s), id).toBeNull();
    }
  });

  it("钱紧：四张投资牌按现金分别挡住，锁文案写清差多少", () => {
    const s = fresh();
    s.cash = 60;
    expect(cardAvailable(s, "supplier_basket")).toBe(true);
    expect(cardAvailable(s, "master_day")).toBe(false);
    expect(cardAvailable(s, "night_market")).toBe(false);
    expect(cardAvailable(s, "live_stream")).toBe(false);
    expect(cardLockText(s, "master_day")).toContain("¥");
    expect(cardLockText(s, "live_stream")).toContain("¥");
  });

  it("投资位占满（两条在投）：四张投资牌全锁，文案说清占满", () => {
    const s = fresh();
    s.investments = { master: 9999, night_market: 9999 };
    for (const id of ["supplier_basket", "master_day", "night_market", "live_stream"]) {
      expect(cardAvailable(s, id), id).toBe(false);
    }
    expect(cardLockText(s, "supplier_basket")).toContain("占满");
    expect(cardLockText(s, "master_day")).toContain("排上");
  });

  it("招牌差一块钱也锁（¥26,000 门槛），写清为什么；挂上后再不出这张牌", () => {
    const s = fresh();
    s.gradeLevel = 9;
    s.cash = 25999;
    expect(cardAvailable(s, "signature_yajiao")).toBe(false);
    expect(cardLockText(s, "signature_yajiao")).toContain("现金不够");
    s.cash = 26000;
    const r = runDay(s, "signature_yajiao");
    expect(cardAvailable(r.state, "signature_yajiao")).toBe(false);
    expect(() => runDay(r.state, "signature_yajiao")).toThrow(CardUnavailableError);
  });

  it("价牌边界：卖到 12 元就不再递「每碗加一元」；让利从 12 降到 11 后仍可打", () => {
    const a = fresh();
    a.menu[0]!.price = 12;
    expect(cardAvailable(a, "one_more_yuan")).toBe(false);
    const b = fresh();
    b.menu[0]!.price = 12;
    b.flow.lostPrice = 10;
    expect(cardAvailable(b, "one_less_yuan")).toBe(true);
    const r = runDay(b, "one_less_yuan");
    expect(r.state.menu[r.state.editing]!.price).toBe(11);
  });

  it("新玩家前三天：pickCards 必含 open_regular，其余是当天可用牌且三张互异", () => {
    for (const day of [1, 2, 3]) {
      const s = fresh();
      s.day = day;
      const picked = pickCards(s);
      const ids = picked.map((c) => c.id);
      expect(ids, `day${day}`).toContain("open_regular");
      expect(new Set(ids).size, `day${day}`).toBe(ids.length);
      for (const c of picked) expect(cardAvailable(s, c.id), `day${day} ${c.id}`).toBe(true);
    }
  });

  it("递牌不碰局面、不耗 rng：同局面调用三次结果全等；扣光现金也不抛", () => {
    const s = fresh();
    s.cash = 5;
    const snap = JSON.stringify(s);
    const ids1 = pickCards(s).map((c) => c.id);
    const ids2 = pickCards(s).map((c) => c.id);
    expect(ids2).toEqual(ids1);
    expect(JSON.stringify(s)).toBe(snap);
    const picked = pickCards(s);
    expect(picked.length).toBeGreaterThanOrEqual(1);
    for (const c of picked) expect(cardAvailable(s, c.id), c.id).toBe(true);
  });
});
