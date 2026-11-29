import { describe, expect, it } from "vitest";
import { createInitialState, type DayRecord, type GameState } from "./state";
import { openForBusiness } from "./setup";
import {
  CAPACITY_LOST_RATE,
  hookVoiceContext,
  hookVoiceKeyFor,
  lostRateOf,
  nextHook,
  nextHookOf,
} from "./hook";
import { spawnScaleByDay } from "./customer";
import { checkGrade } from "./grade";
import { buyGear } from "./gear";
import { buyStreet } from "./streets";
import { GRADES } from "./grade";
import { openSignature } from "./signature";
import { SIGNATURES } from "../data/signature";

function fresh(): GameState {
  const s = createInitialState("hook-player", 11);
  expect(openForBusiness(s, "alley", "测试老友粉").ok).toBe(true);
  return s;
}

describe("打烊单的「明天」", () => {
  it("新局第一段要 110 位客人：差值在一天量内就给客人目标", () => {
    const s = fresh();
    expect(GRADES[0]!.minCustomers).toBe(110);
    expect(s.totalCustomers).toBe(0);
    const hook = nextHookOf(s);
    // 新局差 110 人 > 80 的阈值，所以不该说「明天再来 N 位」
    expect(hook).not.toContain("再来");
  });

  it("差 80 位以内会说「明天再来 N 位客人」", () => {
    const s = fresh();
    s.totalCustomers = 90; // 差 60
    s.cash = 0;
    expect(nextHookOf(s)).toContain("再来 20 位客人");
  });

  it("人次够了但钱不够：提示凑钱", () => {
    const s = fresh();
    s.totalCustomers = 400;
    s.cash = 100; // 判定费还不够
    const g = checkGrade(s);
    expect(g.shortCustomers).toBe(0);
    expect(g.shortCash).toBeGreaterThan(0);
    expect(nextHookOf(s)).toContain("凑到");
  });

  it("钱和人次都够：提示明天去评", () => {
    const s = fresh();
    s.totalCustomers = 400;
    s.cash = 200_000;
    expect(nextHookOf(s)).toContain("去评");
  });

  it("段位说不了话时，退到「明天添一件家当」", () => {
    const s = fresh();
    s.totalCustomers = 400;
    s.cash = 5_000;
    // 把钱花到买不起下一段，但也买得起塑料矮凳
    const g = checkGrade(s);
    s.cash = Math.max(0, (g.next?.feeYuan ?? 0) - 1);
    // 差钱但差值 > 0 且不是「凑到」场景：shortCustomers > 0 时不说凑钱
    s.totalCustomers = 0;
    expect(nextHookOf(s)).toContain("添一件");
  });

  it("家当都买完之后退到街面", () => {
    const s = fresh();
    s.totalCustomers = 0;
    s.cash = 1_000_000;
    // 先把最便宜的几件家当买掉，让第一条 affordable 的家当不存在
    for (const id of ["plastic_stool", "wall_fan", "wash_sink", "big_board", "aroma_fan", "serve_manual"]) {
      buyGear(s, id);
    }
    s.cash = 1_000_000;
    // 把剩下的家当也买完
    for (const id of ["bamboo_chair", "hood", "sour_plum", "freezer", "banner", "lucky_statue"]) {
      buyGear(s, id);
    }
    s.cash = 1_000_000;
    expect(nextHookOf(s)).toContain("修");
  });

  it("街面也修完之后退到落场", () => {
    const s = fresh();
    s.cash = 1_000_000;
    for (const id of [
      "plastic_stool", "wall_fan", "wash_sink", "big_board", "aroma_fan", "serve_manual",
      "bamboo_chair", "hood", "sour_plum", "freezer", "banner", "lucky_statue",
    ]) {
      buyGear(s, id);
    }
    for (const id of [
      "lane_lamp", "market_canopy", "tea_shop", "crosswalk", "court", "banyan_bench",
      "toilet_sign", "billboard", "charger", "notice_board", "market_back", "mahjong",
    ]) {
      buyStreet(s, id);
    }
    s.cash = 1_000_000;
    expect(nextHookOf(s)).toContain("落一场");
  });

  it("段位满了、什么都买完了：给空串，不编目标", () => {
    const s = fresh();
    s.gradeLevel = 11;
    s.cash = 1_000_000;
    for (const id of [
      "plastic_stool", "wall_fan", "wash_sink", "big_board", "aroma_fan", "serve_manual",
      "bamboo_chair", "hood", "sour_plum", "freezer", "banner", "lucky_statue",
    ]) {
      buyGear(s, id);
    }
    for (const id of [
      "lane_lamp", "market_canopy", "tea_shop", "crosswalk", "court", "banyan_bench",
      "toilet_sign", "billboard", "charger", "notice_board", "market_back", "mahjong",
    ]) {
      buyStreet(s, id);
    }
    s.tally.arenaRuns = 99;
    s.arenaDay = s.month * 100 + s.day;
    s.arenaRuns = 99;
    // 批 BI′：招牌也是「可做的事」，三块都挂上之后才算真的什么都做完了
    for (const def of SIGNATURES) expect(openSignature(s, def.id).ok).toBe(true);
    expect(nextHookOf(s)).toBe("");
  });
});

describe("招牌（批 BI′）", () => {
  it("段位打满 + 有招牌可开 + 钱够：先推招牌，排在家当与街面之前", () => {
    const s = fresh();
    s.gradeLevel = 11;
    s.cash = 1_000_000;
    // 家当与街面都还买得起 —— 招牌仍要排在它们前面（这是「中期没有新决策」的补丁）
    const hook = nextHook(s);
    expect(hook.kind).toBe("menu");
    expect(hook.key).toBe("menu:chaofen");
    expect(hook.text).toContain("老友炒粉");
    expect(hook.text).toContain("¥18,000");
    expect(hook.ref).toEqual({ cost: 18_000, gain: 12 });
    // 三块都挂上之后，这句话就不再出现（退回到家当/街面/落场那条老路）
    for (const def of SIGNATURES) openSignature(s, def.id);
    expect(nextHook(s).kind).not.toBe("menu");
  });

  it("段位没到第 8 段：不推招牌（这一层锁在段位上）", () => {
    const s = fresh();
    s.gradeLevel = 7;
    s.cash = 1_000_000;
    expect(nextHook(s).kind).not.toBe("menu");
    // 钱够了但段位差一段，就仍然什么都不说（它还没到「可开」）
    s.gradeLevel = 8;
    expect(nextHook(s).kind).toBe("menu");
  });
});

describe("开局客流分档（P67）", () => {
  it("只压首日 ×0.55、第 2–7 天 ×0.85、第 8 天起 ×1", () => {
    const s = fresh();
    s.month = 0;
    for (const [day, want] of [[1, 0.55], [2, 0.85], [7, 0.85], [8, 1]] as const) {
      s.day = day;
      expect(spawnScaleByDay(s)).toBe(want);
    }
  });

  it("第二个月起不再压客流（换区、重开都不该回到新手期）", () => {
    const s = fresh();
    s.month = 1;
    s.day = 1;
    expect(spawnScaleByDay(s)).toBe(1);
  });
});

/** 造一张打烊单快照：endDay 会把 flow 里的计数清零，只有快照留得住 */
function report(s: GameState, lost: number, served: number): void {
  const rec: DayRecord = {
    month: s.month,
    day: s.day,
    revenue: 0,
    served,
    lost,
    avgSat: -1,
    price: s.price,
    taste: 0,
    cash: s.cash,
  };
  s.dayReport = rec;
}

describe("产能优先（P70）", () => {
  it("当天流失过 45%：钩子换成「先把灶台加上」，并标成 high", () => {
    const s = fresh();
    s.cash = 200_000;
    report(s, 60, 40); // 60 / 100 = 60%
    const plan = nextHook(s);
    expect(plan.kind).toBe("capacity");
    expect(plan.urgency).toBe("high");
    expect(plan.why ?? "").toContain("今天走了 60 位");
    expect(plan.text).toMatch(/¥/);
  });

  it("流失刚好不到 45%：还是按原来的顺序走，不说产能", () => {
    const s = fresh();
    s.cash = 200_000;
    report(s, 44, 56); // 44%
    expect(nextHook(s).kind).not.toBe("capacity");
  });

  it("产能压过段位：能评段位但今天流失六成，先说产能", () => {
    const s = fresh();
    s.totalCustomers = 400;
    s.cash = 200_000;
    report(s, 70, 30);
    expect(checkGrade(s).ready).toBe(true);
    expect(nextHook(s).kind).toBe("capacity");
  });

  it("钱不够也照说，只是把「先添」换成「卖了钱先添」", () => {
    const s = fresh();
    s.cash = 0;
    report(s, 80, 20);
    expect(nextHook(s).text).toContain("卖了钱先添");
  });

  it("lostRateOf 优先读打烊单快照（flow 已清零也不影响）", () => {
    const s = fresh();
    s.flow.lostToday = 0;
    s.flow.servedToday = 0;
    report(s, 50, 50);
    expect(lostRateOf(s)).toBeCloseTo(0.5, 5);
  });

  it("没客人的一天不算流失（0 人不该除出 0/0）", () => {
    const s = fresh();
    expect(lostRateOf(s)).toBe(0);
    expect(CAPACITY_LOST_RATE).toBeGreaterThan(0);
  });

  it("给 AI 的上下文只有名词、没有数字", () => {
    const s = fresh();
    s.cash = 200_000;
    report(s, 60, 40);
    const ctx = hookVoiceContext(nextHook(s));
    const text = JSON.stringify(ctx);
    expect(text).not.toMatch(/\d/);
    expect(Object.keys(ctx).length).toBeGreaterThan(0);
    // kind none 时没有上下文
    expect(hookVoiceContext({ text: "", kind: "none", key: "none", urgency: "normal" })).toEqual({});
  });
});

describe("次日仍然算得清流失（试玩二轮 F1）", () => {
  function yesterday(s: GameState, lost: number, served: number): void {
    s.days.push({
      month: s.month,
      day: Math.max(1, s.day - 1),
      revenue: 0,
      served,
      lost,
      avgSat: -1,
      price: s.price,
      taste: 0,
      cash: s.cash,
    });
  }

  it("点过「明天继续」之后（快照清空、计数归零）仍然算得出昨天的流失", () => {
    const s = fresh();
    s.cash = 200_000;
    yesterday(s, 60, 40);
    s.dayReport = null;
    s.flow.lostToday = 0;
    s.flow.servedToday = 0;
    expect(lostRateOf(s)).toBeCloseTo(0.6, 5);
    const plan = nextHook(s);
    expect(plan.kind).toBe("capacity");
    expect(plan.urgency).toBe("high");
    expect(plan.why ?? "").toContain("昨天走了 60 位");
  });

  it("打烊当时仍然写「今天」（快照还在）", () => {
    const s = fresh();
    s.cash = 200_000;
    report(s, 60, 40);
    expect(nextHook(s).why ?? "").toContain("今天走了 60 位");
  });

  it("营业头几分钟样本太少时接着用昨天的比例，不被两三个人带偏", () => {
    const s = fresh();
    yesterday(s, 60, 40);
    s.flow.servedToday = 1;
    s.flow.lostToday = 0;
    expect(lostRateOf(s)).toBeCloseTo(0.6, 5);
  });

  it("今天的样本够多时，用今天的", () => {
    const s = fresh();
    yesterday(s, 60, 40);
    s.flow.servedToday = 90;
    s.flow.lostToday = 10;
    expect(lostRateOf(s)).toBeCloseTo(0.1, 5);
  });
});

describe("产能件要真能接客（试玩二轮 F2 / 三轮 D1–D2）", () => {
  it("座位紧的时候先推 ¥150 的矮凳，再贵就不叫「先把人接住」（试玩 11-22）", () => {
    const s = fresh();
    s.cash = 200_000;
    s.venue.seats = 2;
    report(s, 60, 40);
    const plan = nextHook(s);
    expect(plan.kind).toBe("capacity");
    // 两座、吃一碗六分多 —— 一天只接得住三十来碗，加一张 ¥150 的矮凳立刻多十五碗；
    // 而 ¥1,500 的灶在座位卡住时一碗也多不出来
    expect(plan.text).toContain("塑料矮凳");
    expect(plan.text).not.toContain("猛火灶");
    expect(plan.text).not.toContain("打通隔墙");
  });

  it("三段设备都到顶、座位还紧时，推的仍是便宜的加座件而不是一万二的隔墙", () => {
    const s = fresh();
    s.cash = 200_000;
    s.venue.seats = 2;
    s.equipment.stove = 4; // 三段都满档，设备侧没有可买的了
    s.equipment.pot = 4;
    s.equipment.strainer = 4;
    s.equipment.bench = 4;
    report(s, 60, 40);
    const text = nextHook(s).text;
    expect(text.includes("塑料矮凳") || text.includes("竹躺椅")).toBe(true);
    expect(text).not.toContain("打通隔墙");
  });

  it("粉篓也是三段之一：只在它那段最慢时才被点名（批次二）", () => {
    const s = fresh();
    s.cash = 400_000;
    s.venue.seats = 8;
    s.capacity = 999;
    report(s, 60, 40);
    // 八座时座位已经不算卡（8 座一天能接一百多碗），但门口站满时钩子仍会先推加座件
    expect(nextHook(s).text).not.toContain("粉篓");
    // 座位彻底给够（四十座 ≈ 654 碗，宽过炒锅四档的 600 碗），再把炒锅与汤锅买满 ——
    // 这时最慢的是粉篓那一段，才点名粉篓
    s.venue.seats = 40;
    // 批 AN′：总闸也不能成闸（旧版 200 碗的总闸会先把三段压成 0，粉篓就永远点不到）
    s.capacity = 999;
    s.equipment.stove = 4;
    s.equipment.pot = 4;
    expect(nextHook(s).text).toContain("粉篓");
  });

  it("扩建被段位锁住时，退回能真正接客的那一件（批 AN′：八座往后就不推产能了）", () => {
    const s = fresh();
    s.cash = 200_000;
    s.venue.seats = 4;
    s.venue.expansion = 1;
    s.gradeLevel = 0;
    report(s, 60, 40);
    // 四座还差座位（模型 65.5 碗、实测 64.0），扩建被锁 → 退回座位家当，而不是非得买灶
    const plan = nextHook(s);
    expect(plan.kind).toBe("capacity");
    expect(plan.ref?.gearId).toBeTruthy();

    // 八座往后实测已经到 72.3 碗（来客天花板）：这时一个字都不该再劝人添设备，
    // 改成一档专门的话（批 AP′，P448），不点名任何一件东西
    s.venue.seats = 8;
    const plan8 = nextHook(s);
    expect(plan8.key).toBe("capacity:demand");
    expect(plan8.ref).toBeUndefined();
    expect(plan8.text).not.toContain("猛火灶");
    expect(plan8.text).not.toContain("凳");
  });
});

describe("时间前缀只在 CSS 里说一次（试玩二轮 F3）", () => {
  it("正文里不许再出现「明天」——否则会叠成「明天 · 明天先把…」", () => {
    const s = fresh();
    s.cash = 0;
    report(s, 60, 40);
    expect(nextHook(s).text).not.toContain("明天");

    const g = fresh();
    g.totalCustomers = 90;
    g.cash = 0;
    expect(nextHook(g).text).not.toContain("明天");
  });
});

describe("副行不重样（批 E′，试玩 11-22-2109 第 4 条）", () => {
  it("同一个钩子，相邻两天用不同的键", () => {
    const s = fresh();
    s.gradeLevel = 4;
    s.capacity = 40;
    s.venue.seats = 2;
    s.flow.lostQueue = 30;
    s.flow.lostPrice = 0;
    s.flow.lostWait = 0;
    s.flow.lostToday = 30;
    const plan = nextHook(s);
    if (plan.kind === "none") return;
    const keys = [1, 2, 3, 4, 5, 6].map((d) => hookVoiceKeyFor(plan, d));
    // 三天一循环：隔天不同，第四天回到第一份
    expect(keys[0]).not.toBe(keys[1]);
    expect(keys[1]).not.toBe(keys[2]);
    expect(keys[3]).toBe(keys[0]);
    expect(keys[4]).toBe(keys[1]);
    // 键空间只放大三倍，不是每局都换新键
    expect(new Set(keys).size).toBe(3);
  });

  it("没有钩子时键是 none（不占预算）", () => {
    const s = fresh();
    s.phase = "open";
    const plan = nextHook(s);
    if (plan.kind === "none") {
      expect(hookVoiceKeyFor(plan, 3)).toBe("none");
    }
  });
});
