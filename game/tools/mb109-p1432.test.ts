/**
 * MB109′（P1432 · S0/S1 下一刀）：classic 工作台只读 VM 的增量 sibling 字段。
 *
 * 只测「新增字段 == 旧 hud.ts 口径」与只读/残缺边界；旧字段一个都不改。
 * hud.ts 接线由 W0 负责，这里不读 hud.ts、不碰 sim/经济/存档/schema。
 */
import { describe, expect, it } from "vitest";
import { STATION_NAMES } from "../src/data/equipment";
import { TOPPINGS } from "../src/data/ingredients";
import { stageMinutes, slowestStation } from "../src/sim/equipment";
import { absDayOf, frenzyLeftMinutes, shiftUsedToday } from "../src/sim/frenzy";
import { clockOf, minutesLeft } from "../src/sim/shop-hours";
import { createInitialState, type GameState, type QueueCustomer } from "../src/sim/state";
import { classicWorkbench } from "../src/ui/classicWorkbench";
import { openPillText } from "../src/ui/pillText";

const fresh = (seed = 11): GameState => createInitialState("mb109-p1432", seed);
const clone = (s: GameState): GameState => JSON.parse(JSON.stringify(s)) as GameState;

function cust(partial: Partial<QueueCustomer> & { id: number; status: "waiting" | "eating" }): QueueCustomer {
  return {
    archetypeId: "student",
    dishId: 0,
    elapsed: 0,
    waited: 0,
    patience: 6,
    satisfaction: -1,
    regular: false,
    tier: "neighbor",
    survey: 0,
    ...partial,
  };
}

function richState(): GameState {
  const s = fresh(11);
  s.phase = "open";
  s.price = 14;
  s.todayCustomers = 9;
  s.capacity = 36;
  s.venue.seats = 4;
  s.venue.stoves = 2;
  s.frenzy.gauge = 62;
  s.flow.lastSatisfaction = 58;
  s.flow.serveInterval = 2.5;
  s.flow.serveCooldown = 1.0;
  s.flow.customers = [
    cust({ id: 101, status: "waiting", archetypeId: "student", tier: "passer" }),
    cust({ id: 102, status: "eating", archetypeId: "office", tier: "picky", regular: true, elapsed: 2 }),
    cust({ id: 103, status: "waiting", archetypeId: "neighbor", tier: "neighbor", waited: 3 }),
    cust({ id: 104, status: "eating", archetypeId: "student", tier: "neighbor" }),
    cust({ id: 105, status: "waiting", archetypeId: "office", tier: "passer" }),
    cust({ id: 106, status: "waiting", archetypeId: "neighbor", tier: "picky" }),
    cust({ id: 107, status: "waiting", archetypeId: "student", tier: "neighbor" }),
  ];
  s.recipe.toppings = [TOPPINGS[0].id, TOPPINGS[2].id];
  s.ingredientXp = { [TOPPINGS[0].id]: 160, [TOPPINGS[2].id]: 40 };
  return s;
}

describe("MB109′ P1432 · classicWorkbench 新增 sibling 字段（只读，不接 hud）", () => {
  it("topbar.openPill：clock/left/wide/compact 与 openPillText(clockOf, minutesLeft, isPortrait) 旧式同源", () => {
    for (const minute of [0, 47, 359, 720, 1079]) {
      const s = richState();
      s.flow.minuteOfDay = minute;
      const top = classicWorkbench(s).topbar;
      const c = clockOf(minute);
      const left = minutesLeft(minute);
      expect(top.openPill.clock, `minute=${minute}`).toBe(c);
      expect(top.openPill.left, `minute=${minute}`).toBe(left);
      expect(top.openPill.wide, `minute=${minute}`).toBe(openPillText(c, left, false));
      expect(top.openPill.compact, `minute=${minute}`).toBe(openPillText(c, left, true));
      // 竖屏两行、不抄钟面；宽屏一句含钟面与「还剩」
      expect(top.openPill.compact).toContain("\n");
      expect(top.openPill.compact).not.toContain("● 营业中 ·");
      expect(top.openPill.wide).toContain(c);
      expect(top.openPill.wide).not.toContain("\n");
      // 旧字段不动：open 相下 date.clock 仍是 clockOf(minuteOfDay)
      expect(top.date.clock).toBe(c);
    }
  });

  it("left.hot：actionsUsed/actionsTag/tooltip == 旧 HUD 的 热卖/端碗/招呼 三条表达式（含 live 与非营业态）", () => {
    const s = richState();
    const flow = s.flow as typeof s.flow & { serveDay?: number; pullDay?: number };

    // 未用任何动作
    let hot = classicWorkbench(s).left.hot;
    expect(hot.actionsUsed).toBe(0);
    expect(hot.actionsTag).toBe(" · 今日动作 0/3");
    expect(hot.tooltip).toBe(`热卖槽 ${hot.gaugePct}%（有人排队且满意才涨） · 今日动作 0/3`);

    // 三个动作今天都用了（跨月口径走 absDayOf，不是 state.day）
    s.month = 1;
    s.day = 3;
    s.frenzy.manualDay = absDayOf(s);
    flow.serveDay = absDayOf(s);
    flow.pullDay = absDayOf(s);
    const legacyUsed =
      (s.frenzy && s.frenzy.manualDay === absDayOf(s) ? 1 : 0) +
      (shiftUsedToday(s, "serve") ? 1 : 0) +
      (shiftUsedToday(s, "pull") ? 1 : 0);
    expect(legacyUsed).toBe(3);
    hot = classicWorkbench(s).left.hot;
    expect(hot.actionsUsed).toBe(3);
    expect(hot.actionsTag).toBe(" · 今日动作 3/3");
    expect(hot.tooltip).toBe(`热卖槽 ${hot.gaugePct}%（有人排队且满意才涨） · 今日动作 3/3`);

    // live 分支
    s.frenzy.until = 9_999_999;
    hot = classicWorkbench(s).left.hot;
    expect(hot.live).toBe(true);
    expect(hot.leftMinutes).toBe(frenzyLeftMinutes(s));
    expect(hot.tooltip).toBe(`🔥 热卖中 · 还剩 ${hot.leftMinutes} 分（人比平时多一倍） · 今日动作 3/3`);
    expect(hot.actionsUsed).toBe(3);

    // 非营业 phase：actionsTag 为空串（tooltip 里也就没有「今日动作」），旧 HUD 分支照旧
    s.phase = "closing";
    hot = classicWorkbench(s).left.hot;
    expect(hot.actionsTag).toBe("");
    expect(hot.actionsUsed).toBe(3);
    expect(hot.tooltip).toBe(`🔥 热卖中 · 还剩 ${hot.leftMinutes} 分（人比平时多一倍）`);
  });

  it("right.customerRowsKey/hasCustomers：按原始 flow.customers 全量原序拼接，不受 6 行展示上限影响", () => {
    const s = richState();
    // 再加 2 条：一条非标准状态、一条 regular+elapsed（总数 9 > 展示 6）
    s.flow.customers.push(
      cust({ id: 108, status: "waiting", archetypeId: "student", tier: "neighbor" }),
      cust({ id: 109, status: "eating", archetypeId: "office", tier: "picky", regular: true, elapsed: 4 }),
    );
    (s.flow.customers[7] as QueueCustomer & { status: string }).status = "left";
    const vm = classicWorkbench(s).right;
    const legacy = s.flow.customers
      .map((c) => `${c.id}${c.status[0]}${c.elapsed}${c.regular ? "R" : ""}${c.tier ?? ""}`)
      .join("|");
    expect(vm.customers.length).toBe(6);
    expect(vm.customerRowsKey).toBe(legacy);
    expect(vm.customerRowsKey.split("|").length).toBe(9);
    expect(vm.customerRowsKey).toContain("108l0"); // 被 6 行上限截掉的行也在 key 里
    expect(vm.hasCustomers).toBe(true);

    // 空列表：key 为空串、hasCustomers=false
    s.flow.customers = [];
    const empty = classicWorkbench(s).right;
    expect(empty.customerRowsKey).toBe("");
    expect(empty.hasCustomers).toBe(false);

    // 原始列表里有非对象脏数据：hasCustomers 仍按原始长度（与旧 HUD length>0 同口径），行数为 0
    s.flow.customers = [null as unknown as QueueCustomer];
    const dirty = classicWorkbench(s).right;
    expect(dirty.hasCustomers).toBe(true);
    expect(dirty.customers).toEqual([]);
    expect(dirty.customerRowsKey).toBe("");
  });

  it("left.dish.stationTitle：与 stageMinutes/slowestStation/STATION_NAMES 旧 HUD 句子逐字同值", () => {
    const s = richState();
    const expectedOf = (g: GameState): string => {
      const sm = stageMinutes(g);
      const slow = slowestStation(g);
      return `一碗 ${sm.total.toFixed(1)} 分：炒锅 ${sm.wok.toFixed(1)} · 汤锅 ${sm.pot.toFixed(1)} · 粉篓 ${sm.basket.toFixed(1)}｜最慢是${STATION_NAMES[slow.station]}（${slow.minutes.toFixed(1)} 分）`;
    };
    const first = classicWorkbench(s).left.dish.stationTitle;
    expect(first).toBe(expectedOf(s));
    expect(first).toContain("最慢是");
    expect(first).toMatch(/一碗 \d+\.\d 分：炒锅 \d+\.\d · 汤锅 \d+\.\d · 粉篓 \d+\.\d｜最慢是(炒锅|汤锅|粉篓)（\d+\.\d 分）$/);

    // 改灶数/设备后句子跟着变，仍与旧式同值
    s.venue.stoves = 4;
    if (s.venue.equipment) s.venue.equipment.wok = 2;
    const second = classicWorkbench(s).left.dish.stationTitle;
    expect(second).toBe(expectedOf(s));
  });

  it("纯函数与残缺 state：不改 state、两次调用深度相等、{} as GameState 新字段有安全默认", () => {
    const s = richState();
    const before = clone(s);
    const a = classicWorkbench(s);
    const b = classicWorkbench(s);
    expect(s).toEqual(before);
    expect(b).toEqual(a);
    expect(typeof a.topbar.openPill.wide).toBe("string");
    expect(typeof a.topbar.openPill.compact).toBe("string");
    expect(typeof a.left.hot.actionsUsed).toBe("number");
    expect(typeof a.left.hot.actionsTag).toBe("string");
    expect(typeof a.left.hot.tooltip).toBe("string");
    expect(typeof a.left.dish.stationTitle).toBe("string");
    expect(typeof a.right.customerRowsKey).toBe("string");
    expect(typeof a.right.hasCustomers).toBe("boolean");

    const empty = {} as GameState;
    const bare = classicWorkbench(empty);
    expect(Object.keys(empty)).toEqual([]);
    expect(bare.topbar.openPill.wide).toBe(openPillText(clockOf(0), minutesLeft(0), false));
    expect(bare.topbar.openPill.compact).toBe(openPillText(clockOf(0), minutesLeft(0), true));
    expect(bare.left.hot.actionsUsed).toBe(0);
    expect(bare.left.hot.actionsTag).toBe("");
    expect(bare.left.hot.tooltip).toBe("热卖槽 0%（有人排队且满意才涨）");
    expect(bare.right.customerRowsKey).toBe("");
    expect(bare.right.hasCustomers).toBe(false);
    expect(typeof bare.left.dish.stationTitle).toBe("string"); // 算不出时为空串，不抛
  });
});
