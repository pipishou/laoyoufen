/**
 * 批 MB32′（解 P1033）：到期结算「结一次、结得对、结得回」。
 *
 * 这一批的病根不是「月结算错了」——`closeMonth` 一直是对的。病根是**没人保证它到点会跑，
 * 也没人知道它跑过没有**：判定只看月内第几天（`state.day > 30`），流里没有一处记着
 * 「已经结到第几天」，界面也只能自己把房租/工资/回礼重加一遍。
 *
 * 所以下面这叠用例按四个面钉：
 * 1. **回报**：`closeMonth` 返回的净额 === 现金逐分变化（界面从此只认这一个数）；
 * 2. **到点**：跨月边界那天结一次、月中那天一次都不结；
 * 3. **幂等**：同一个月结十次也只扣一次（`settleMonthOnce` 的闸）；
 * 4. **读档**：老档只落标记不搬钱（E1）、新档落后补一笔并留提示、往返序列化标记不丢。
 */
import { describe, expect, it } from "vitest";
import { DAYS_PER_MONTH } from "./calendar";
import { DAY_MINUTES } from "./customer";
import { closeMonth } from "./ledger";
import { deserialize, serialize } from "./save";
import {
  ackSettleNotice,
  advanceMinute,
  createInitialState,
  monthBoundaryDayOf,
  resumeSettle,
  settleMonthOnce,
  type GameState,
} from "./state";

/** 把一个月推到「已经过完、下一次打烊就该结」的状态：月末最后一天的最后一分钟。 */
function newGame(seed = 7): GameState {
  const s = createInitialState("p", seed);
  s.phase = "open";
  return s;
}

/**
 * 走完「当前这一天」。`tickEvents` 会随机排事件并把时钟卡住（`events.pending`），
 * 那是另一条线的判据（事件弹窗必停表），这里为了只测结算，每拍把它清掉。
 */
function finishDay(s: GameState): void {
  const day = s.day;
  for (let i = 0; i < DAY_MINUTES + 8 && s.day === day && !s.finished; i++) {
    s.events.pending = null;
    advanceMinute(s);
  }
}

/** 现金的分位整数（与 `hud` 的 `data-cents`、探针的读数同一口径）。 */
const cents = (v: number): number => Math.round(v * 100);

describe("closeMonth 回报净额（判据 A5 / B16）", () => {
  it("返回的净额与现金的逐分变化相等", () => {
    const s = newGame();
    s.month = 3;
    s.cash = 12_345.67;
    s.monthRevenue = 20_000;
    s.monthTarget = 18_000;
    s.monthWages = 2_400;
    const before = s.cash;
    const net = closeMonth(s);
    expect(cents(net)).toBe(cents(s.cash - before));
    // 净额必须是**一笔**：房租 + 分店 + 维护在里面，回礼也在里面
    const rec = s.months[s.months.length - 1]!;
    expect(rec).toBeDefined();
    expect(net).toBe((rec.rivalGift ?? 0) - rec.rent - (rec.branchCost ?? 0) - (rec.upkeep ?? 0));
  });

  it("年界那一个月把 YEAR_BONUS 算进净额（否则第 12/24/36 月的打烊单必假红）", () => {
    const s = newGame();
    s.month = 11; // 第 12 个月，过完就该进年度
    s.cash = 50_000;
    // 营收打到目标 1.3 倍 ⇒ 评级 S（8000 奖金）
    s.monthRevenue = 30_000;
    s.monthTarget = 20_000;
    s.monthWages = 1_000;
    const before = s.cash;
    const net = closeMonth(s);
    expect(s.years.length).toBe(1);
    const year = s.years[0]!;
    const rec = s.months[s.months.length - 1]!;
    // 奖金档位由「全年营收 / 全年目标」定（不是单月评级），这里只钉两件事：
    // ① 这一笔真的发了；② 它确实算进了回报的净额 —— 而不是漏在回报之外。
    expect(year.bonus).toBeGreaterThan(0);
    expect(net).toBe(
      (rec.rivalGift ?? 0) - rec.rent - (rec.branchCost ?? 0) - (rec.upkeep ?? 0) + year.bonus,
    );
    expect(cents(net)).toBe(cents(s.cash - before));
  });
});

describe("settleMonthOnce 幂等（判据 A3 / A4 / B9）", () => {
  it("同一个月只扣一次：第二次返回 null，现金一分不动", () => {
    const s = newGame();
    s.month = 2;
    s.day = 30;
    s.cash = 9_000;
    s.monthRevenue = 18_000;
    s.monthTarget = 18_000;

    const first = settleMonthOnce(s);
    expect(first).not.toBeNull();
    expect(first!.throughDay).toBe(3 * DAYS_PER_MONTH);
    expect(s.settledThroughDay).toBe(3 * DAYS_PER_MONTH);
    const cashAfterFirst = s.cash;

    const second = settleMonthOnce(s);
    expect(second).toBeNull();
    expect(s.cash).toBe(cashAfterFirst);
    expect(s.months.length).toBe(1);
  });

  it("结算的现金差与回报的净额逐分相等（B16 的单元测试版）", () => {
    const s = newGame();
    s.month = 5;
    s.day = 30;
    s.cash = 3_333.33;
    s.monthRevenue = 21_000;
    s.monthTarget = 20_000;
    s.monthWages = 1_700;
    const before = s.cash;
    const notice = settleMonthOnce(s)!;
    expect(cents(notice.net)).toBe(cents(s.cash - before));
  });
});

describe("到点判定（判据 B7 / B8 / B19 / B21）", () => {
  it("第 30 天打完烊就结，并把「结到哪一天」写进日结单", () => {
    const s = newGame();
    s.month = 0;
    s.day = 30;
    s.cash = 6_000;
    finishDay(s);
    expect(s.day).toBe(1);
    expect(s.month).toBe(1);
    expect(s.settledThroughDay).toBe(DAYS_PER_MONTH);
    expect(s.months.length).toBe(1);
    expect(typeof s.dayReport?.settleNet).toBe("number");
    expect(s.dayReport?.settleThroughDay).toBe(DAYS_PER_MONTH);
  });

  it("月中（第 15 天）打完烊一次都不结", () => {
    const s = newGame();
    s.month = 0;
    s.day = 14;
    s.cash = 6_000;
    finishDay(s);
    expect(s.day).toBe(15);
    expect(s.month).toBe(0);
    expect(s.settledThroughDay).toBe(0);
    expect(s.months.length).toBe(0);
    expect(s.dayReport?.settleNet).toBeUndefined();
  });

  it("第 12 个月边界一次结掉月账与年账（月度 + 年度都进账本）", () => {
    const s = newGame();
    s.month = 11;
    s.day = 30;
    s.cash = 40_000;
    s.monthRevenue = 24_000;
    s.monthTarget = 20_000;
    finishDay(s);
    expect(s.settledThroughDay).toBe(12 * DAYS_PER_MONTH);
    expect(s.months.length).toBe(1);
    expect(s.years.length).toBe(1);
    expect(s.month).toBe(12);
  });

  it("第 36 个月边界也结，并且这一局收尾（B21）", () => {
    const s = newGame();
    s.month = 35;
    s.day = 30;
    s.cash = 40_000;
    s.monthRevenue = 24_000;
    s.monthTarget = 20_000;
    finishDay(s);
    expect(s.finished).toBe(true);
    expect(s.settledThroughDay).toBe(36 * DAYS_PER_MONTH);
    expect(s.months.length).toBe(1);
  });

  it("边界日的绝对日判定用的是「月边界」，不是「月内第几天」", () => {
    const s = newGame();
    s.month = 13;
    s.day = 30;
    expect(monthBoundaryDayOf(s)).toBe(14 * DAYS_PER_MONTH);
    expect(s.day).toBeLessThanOrEqual(DAYS_PER_MONTH); // 月内日每月回 1，锚不住
  });
});

describe("读档补结（判据 A2 / B14 / B15 / B22 / E1）", () => {
  it("老档（标记 -1）：只落标记，一分钱不动", () => {
    const s = newGame();
    s.month = 4;
    s.day = 8;
    s.settledThroughDay = -1;
    s.cash = 8_888.88;
    const before = s.cash;
    const notice = resumeSettle(s);
    expect(notice).toBeNull();
    expect(s.cash).toBe(before);
    expect(s.months.length).toBe(0);
    // 已经过完的整月边界：第 5 个月过到第 8 天 ⇒ 只走完 4 个整月
    expect(s.settledThroughDay).toBe(4 * DAYS_PER_MONTH);
  });

  it("新档落后：补结一次并留下提示，第二次调用返回 null", () => {
    const s = newGame();
    s.month = 2;
    s.day = 9;
    s.settledThroughDay = 0;
    s.cash = 20_000;
    s.monthRevenue = 15_000;
    s.monthTarget = 18_000;
    const before = s.cash;
    const notice = resumeSettle(s);
    expect(notice).not.toBeNull();
    // 第 3 个月过到第 9 天 ⇒ 走完 2 个整月
    expect(notice!.throughDay).toBe(2 * DAYS_PER_MONTH);
    expect(cents(notice!.net)).toBe(cents(s.cash - before));
    expect(s.settleNotice).toEqual(notice);
    expect(s.settledThroughDay).toBe(2 * DAYS_PER_MONTH);
    expect(resumeSettle(s)).toBeNull();
  });

  it("标记已经跟上边界：什么都不做", () => {
    const s = newGame();
    s.month = 1;
    s.day = 1;
    s.settledThroughDay = DAYS_PER_MONTH;
    s.cash = 5_000;
    expect(resumeSettle(s)).toBeNull();
    expect(s.cash).toBe(5_000);
  });

  it("第一天就读档（还没过完任何整月）：不结、不弹提示", () => {
    const s = newGame();
    s.day = 3;
    s.settledThroughDay = 0;
    expect(resumeSettle(s)).toBeNull();
    expect(s.settleNotice).toBeNull();
  });

  it("提示只认一次（ackSettleNotice）", () => {
    const s = newGame();
    s.month = 1;
    s.day = 5;
    s.settledThroughDay = 0;
    s.monthRevenue = 10_000;
    resumeSettle(s);
    expect(s.settleNotice).not.toBeNull();
    expect(ackSettleNotice(s)).toBe(true);
    expect(s.settleNotice).toBeNull();
    expect(ackSettleNotice(s)).toBe(false);
  });
});

describe("存档往返（判据 B13 / B14 / E1）", () => {
  it("序列化→反序列化保住「结到哪一天」", () => {
    const s = newGame();
    s.month = 3;
    s.day = 12;
    s.settledThroughDay = 3 * DAYS_PER_MONTH;
    const back = deserialize(serialize(s));
    expect(back).not.toBeNull();
    expect(back!.settledThroughDay).toBe(3 * DAYS_PER_MONTH);
    expect(back!.saveVersion).toBe(s.saveVersion);
  });

  it("老档（没有这个字段）反序列化成 -1 哨兵，而不是 0", () => {
    const s = newGame();
    const raw = JSON.parse(serialize(s)) as Record<string, unknown>;
    delete raw.settledThroughDay;
    delete raw.settleNotice;
    const back = deserialize(JSON.stringify(raw));
    expect(back).not.toBeNull();
    // 0 是「新局、一天都没结」；老档必须区分出来，否则会被当成落后档白扣一笔
    expect(back!.settledThroughDay).toBe(-1);
    expect(back!.settleNotice).toBeNull();
  });

  it("老档读进来再过一次 resumeSettle：仍然一分钱不动（E1 的验收口径）", () => {
    const s = newGame();
    s.month = 6;
    s.day = 20;
    s.cash = 12_000;
    const raw = JSON.parse(serialize(s)) as Record<string, unknown>;
    delete raw.settledThroughDay;
    const back = deserialize(JSON.stringify(raw))!;
    const before = back.cash;
    resumeSettle(back);
    expect(back.cash).toBe(before);
    expect(back.settledThroughDay).toBe(6 * DAYS_PER_MONTH);
    expect(back.settleNotice).toBeNull();
  });

  it("新的存档版本号是 38（老档靠 isGameState 的版本闸进来迁移）", () => {
    const s = newGame();
    expect(s.saveVersion).toBe(38);
  });
});
