/**
 * MB108′（P1432 · 下一刀）：classic 工作台只读 VM 的增量字段。
 *
 * 只测「新增字段 == 旧 HUD 口径」与边界（残缺 state 不抛、旧导出口径不动）。
 * hud.ts 的接线由 W0 负责；这里不读 hud.ts。
 */
import { describe, expect, it } from "vitest";
import { tierById } from "../src/data/guest-tier";
import { TOPPINGS } from "../src/data/ingredients";
import { alignMarks } from "../src/sim/align";
import { isContestMonth, monthsToContest } from "../src/sim/calendar";
import { createInitialState, type GameState, type QueueCustomer } from "../src/sim/state";
import { nextStep } from "../src/sim/topping-xp";
import { classicWorkbench } from "../src/ui/classicWorkbench";

const fresh = (seed = 11): GameState => createInitialState("mb108-p1432", seed);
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

describe("MB108′ P1432 · classicWorkbench 增量只读字段", () => {
  it("shownDate 跟 dayReport 的月/日与钟面，旧 date 口径保持当前月/日", () => {
    const s = richState();
    s.month = 2;
    s.day = 9;
    s.phase = "prep";
    s.dayReport = { month: 0, day: 3 } as unknown as GameState["dayReport"];

    const vm = classicWorkbench(s);
    expect(vm.topbar.fromDayReport).toBe(true);
    // 旧口径：date 仍是状态当前月/日（mb106 旁证它不读 dayReport）
    expect(vm.topbar.date).toEqual({
      year: 1,
      month: 3,
      day: 9,
      clock: "06:00",
      label: "第1年3月9日 06:00",
    });
    // 新字段：顶栏真正显示 dayReport 刚过完的那天（跨年/钟面同一套）
    expect(vm.topbar.shownDate).toEqual({
      year: 1,
      month: 1,
      day: 3,
      clock: "06:00",
      label: "第1年1月3日 06:00",
    });

    // 跨年：monthIndex 14 → 第2年3月；没有 dayReport 时 shownDate 与 date 同值
    s.month = 14;
    s.day = 9;
    s.phase = "open";
    s.flow.minuteOfDay = 47;
    s.dayReport = { month: 14, day: 5 } as unknown as GameState["dayReport"];
    const cross = classicWorkbench(s).topbar;
    expect(cross.date.day).toBe(9);
    expect(cross.shownDate).toEqual({
      year: 2,
      month: 3,
      day: 5,
      clock: cross.date.clock,
      label: `第2年3月5日 ${cross.date.clock}`,
    });

    s.dayReport = null;
    const plain = classicWorkbench(s).topbar;
    expect(plain.fromDayReport).toBe(false);
    expect(plain.shownDate).toEqual(plain.date);
  });

  it("gradeChip：contest 串与日历同源；ready 且今日焦点是评定时才喊可评定，其余退回日历", () => {
    // 普通态（未够格）：各月 contest 与旧 isContestMonth/monthsToContest 同值
    for (const month of [0, 5, 6, 11, 12, 35]) {
      const s = richState();
      s.month = month;
      s.totalCustomers = 1;
      s.cash = 0;
      const chip = classicWorkbench(s).left.monthReport.gradeChip;
      const contest = isContestMonth(month) ? "本月比赛" : `比赛 ${monthsToContest(month)} 个月后`;
      expect(chip.contest, `month=${month}`).toBe(contest);
      expect(chip.canPromote, `month=${month}`).toBe(false);
      expect(chip.label, `month=${month}`).toBe(contest);
      expect(chip.title, `month=${month}`).toBe("");
      expect(chip.className, `month=${month}`).toBe("chip grade");
    }

    // 够格态：grade.ready=true，且没有产能/招牌优先项 → 今日焦点应为评定
    const ready = richState();
    ready.month = 5; // 6 月（0 基）→ 本月比赛
    ready.totalCustomers = 5000;
    ready.cash = 1_000_000;
    ready.gradeLevel = 0;
    ready.flow.lostToday = 0;
    const before = clone(ready);
    const vm = classicWorkbench(ready);
    const m = vm.left.monthReport;
    const marks = alignMarks(ready);
    expect(m.grade).toEqual({
      current: 0,
      ready: true,
      nextTitle: "摆摊仔",
      shortCustomers: 0,
      shortCash: 0,
    });
    expect(m.gradeChip.contest).toBe("本月比赛");
    expect(m.gradeChip.canPromote).toBe(m.grade.ready && marks.hudGradeChip);
    expect(m.gradeChip.canPromote).toBe(true);
    expect(m.gradeChip.label).toBe("可评定「摆摊仔」");
    expect(m.gradeChip.title).toBe("够格了：去「店铺」页最上面交费评定");
    expect(m.gradeChip.className).toBe("chip grade hot");
    // alignMarks 也是只读的：整套 VM 调完状态逐位不变
    expect(ready).toEqual(before);
  });

  it("趋势条 className、热卖 barWidth、今日牌 connectCode 与旧 HUD 表达式同值（含超界边界）", () => {
    const s = richState();
    s.trend = { sourBamboo: 60, douchi: 40, porkOffal: 39.6, broth: 0 };
    s.connectCode = "LYF-0815";
    const vm = classicWorkbench(s);

    // 阈值按原值判：39.6 < 40 → calm → ""，尽管 pctText 四舍五入为 "40%"
    expect(vm.left.trends.map((r) => r.className)).toEqual(["hot", "warm", "", ""]);
    expect(vm.left.trends.map((r) => r.pctText)).toEqual(["60%", "40%", "40%", "0%"]);
    expect(vm.left.trends.map((r) => r.tone)).toEqual(["hot", "warm", "calm", "calm"]);

    // 正常槽位：62%
    expect(vm.left.hot.live).toBe(false);
    expect(vm.left.hot.barWidth).toBe("62%");
    expect(vm.left.hot.barPct).toBe(62);

    // 超界/负值：旧 HUD 的 width 不钳（barPct 仍钳 0..100，两者分工不同）
    s.frenzy.gauge = 162;
    const high = classicWorkbench(s).left.hot;
    expect(high.live).toBe(false);
    expect(high.barWidth).toBe("162%");
    expect(high.barPct).toBe(100);

    s.frenzy.gauge = -20;
    const low = classicWorkbench(s).left.hot;
    expect(low.barWidth).toBe("-20%");
    expect(low.barPct).toBe(0);

    expect(vm.left.dish.connectCode).toBe("LYF-0815");
  });

  it("顾客行 tierNote == tierById(tierId).note（三档位各覆盖）；满意度 meter 宽/类逐字照旧式", () => {
    const s = richState();
    const vm = classicWorkbench(s);
    expect(vm.right.customers.length).toBe(6);
    expect(new Set(vm.right.customers.map((c) => c.tierId))).toEqual(new Set(["passer", "neighbor", "picky"]));
    for (const row of vm.right.customers) {
      expect(row.tierNote, row.tierId).toBe(tierById(row.tierId).note);
    }

    const cases: readonly {
      sat: number;
      width: string;
      className: string;
      tone: string;
      display: string;
    }[] = [
      { sat: -1, width: "0%", className: "hot", tone: "unknown", display: "--" },
      { sat: 0, width: "0%", className: "hot", tone: "low", display: "0" },
      { sat: 39, width: "39%", className: "hot", tone: "low", display: "39" },
      { sat: 40, width: "40%", className: "warm", tone: "mid", display: "40" },
      { sat: 59, width: "59%", className: "warm", tone: "mid", display: "59" },
      { sat: 60, width: "60%", className: "", tone: "ok", display: "60" },
      { sat: 150, width: "150%", className: "", tone: "ok", display: "150" },
    ];
    for (const c of cases) {
      s.flow.lastSatisfaction = c.sat;
      const r = classicWorkbench(s).right;
      expect(r.satisfaction.value, `sat=${c.sat}`).toBe(c.sat);
      expect(r.satisfaction.display, `sat=${c.sat}`).toBe(c.display);
      expect(r.satisfaction.tone, `sat=${c.sat}`).toBe(c.tone);
      expect(r.satisfactionMeter.width, `sat=${c.sat}`).toBe(c.width);
      // 未知 -1 在旧 HUD 里也落 hot（旧分支 sat<40），这里保留旧语义
      expect(r.satisfactionMeter.className, `sat=${c.sat}`).toBe(c.className);
    }
  });

  it("浇头 note/source/nextXp 与 TOPPINGS/nextStep 同值；残缺 state 不抛、不写回", () => {
    const s = richState();
    s.ingredientXp = { [TOPPINGS[0].id]: 160, [TOPPINGS[2].id]: 400 };
    const vm = classicWorkbench(s);
    expect(vm.topbar).toBeTruthy();
    expect(vm.toppings.items.length).toBe(TOPPINGS.length);
    for (const item of vm.toppings.items) {
      const src = TOPPINGS.find((t) => t.id === item.id);
      expect(src, item.id).toBeTruthy();
      expect(item.note, item.id).toBe(src?.note ?? "");
      const first = src?.source?.[0];
      expect(item.source, item.id).toEqual(first ? { label: first.label, quote: first.quote } : null);
      expect(item.nextXp, item.id).toBe(nextStep(item.xp));
    }
    const firstItem = vm.toppings.items.find((t) => t.id === TOPPINGS[0].id);
    expect(firstItem?.nextXp).toBe(240); // xp 160，下一档 400
    const maxItem = vm.toppings.items.find((t) => t.id === TOPPINGS[2].id);
    expect(maxItem?.levelText).toBe("拿手");
    expect(maxItem?.nextXp).toBeNull(); // 满级边界

    // 残缺 state：新字段全部有安全默认值，且不改调用方对象
    const empty = {} as GameState;
    const bare = classicWorkbench(empty);
    expect(Object.keys(empty)).toEqual([]);
    expect(bare.topbar.fromDayReport).toBe(false);
    expect(bare.topbar.shownDate).toEqual(bare.topbar.date);
    expect(bare.topbar.shownDate.label).toBe("第1年1月1日 06:00");
    expect(bare.left.monthReport.gradeChip).toEqual({
      contest: "比赛 5 个月后",
      canPromote: false,
      label: "比赛 5 个月后",
      title: "",
      className: "chip grade",
    });
    expect(bare.left.trends.every((r) => r.className === "")).toBe(true);
    expect(bare.left.hot.barWidth).toBe("0%");
    expect(bare.left.dish.connectCode).toBe("");
    expect(bare.right.customers).toEqual([]);
    expect(bare.right.satisfactionMeter).toEqual({ width: "0%", className: "hot" });
    expect(bare.toppings.items[0]?.nextXp).toBe(nextStep(0));
    expect(bare.toppings.items[0]?.note).toBe(TOPPINGS[0].note ?? "");
    expect(bare.toppings.items[0]?.source).toEqual(
      TOPPINGS[0].source?.[0]
        ? { label: TOPPINGS[0].source[0].label, quote: TOPPINGS[0].source[0].quote }
        : null,
    );
  });
});
