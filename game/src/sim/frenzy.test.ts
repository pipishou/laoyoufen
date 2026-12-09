import { describe, expect, it } from "vitest";
import {
  absDayOf,
  absMinuteOf,
  FRENZY_DECAY,
  FRENZY_COOLDOWN_MINUTES,
  FRENZY_MANUAL_MIN,
  FRENZY_MAX,
  FRENZY_MAX_GAIN,
  FRENZY_MINUTES,
  FRENZY_PER_BOWL,
  frenzyActive,
  frenzyAura,
  frenzyBudgetBoost,
  frenzyLeftMinutes,
  frenzyManualCheck,
  frenzyManualStart,
  frenzySpawnBoost,
  frenzyTick,
} from "./frenzy";
import { createInitialState } from "./state";

function fresh() {
  const s = createInitialState("frenzy-test", 2026);
  s.phase = "prep";
  return s;
}

describe("热卖槽（开罗 Ramen Frenzy）", () => {
  it("新局没在热卖：倍率都是中性、剩余 0 分钟", () => {
    const s = fresh();
    expect(s.frenzy).toEqual({ gauge: 0, until: -1, restUntil: -1, count: 0, manualDay: -1 });
    expect(frenzyActive(s)).toBe(false);
    expect(frenzySpawnBoost(s)).toBe(1);
    expect(frenzyBudgetBoost(s)).toBe(1);
    expect(frenzyAura(s)).toBe(0);
    expect(frenzyLeftMinutes(s)).toBe(0);
  });

  it("吃得满意就涨槽，排队是加成；一分钟没卖出好碗就回落", () => {
    const s = fresh();
    // 有人排 + 两碗满意的：基础 2 碗 × 2 点，排队加成 ×1.5
    frenzyTick(s, 2, 2);
    expect(s.frenzy.gauge).toBe(FRENZY_PER_BOWL * 2 * 1.5);

    // 没人排但依然卖出两碗满意的：照涨，只是没有加成（批次十二去噪）
    frenzyTick(s, 0, 2);
    expect(s.frenzy.gauge).toBe(FRENZY_PER_BOWL * 2 * 1.5 + FRENZY_PER_BOWL * 2);

    // 一分钟一碗好的都没有：回落
    const peak = s.frenzy.gauge;
    frenzyTick(s, 2, 0);
    expect(s.frenzy.gauge).toBe(peak - FRENZY_DECAY);

    for (let i = 0; i < 40; i += 1) frenzyTick(s, 0, 0);
    expect(s.frenzy.gauge).toBe(0); // 不会掉成负数
  });

  it("槽涨满就触发热卖：30 分钟内来客翻倍、钱包 +15%、aura +4", () => {
    const s = fresh();
    let triggered = 0;
    for (let i = 0; i < FRENZY_MAX / (FRENZY_PER_BOWL * 2); i++) {
      if (frenzyTick(s, 3, 2).triggered) triggered += 1;
    }
    expect(triggered).toBe(1);
    expect(s.frenzy.count).toBe(1);
    expect(s.frenzy.gauge).toBe(0);
    expect(frenzyActive(s)).toBe(true);
    expect(frenzyLeftMinutes(s)).toBe(FRENZY_MINUTES);
    expect(frenzySpawnBoost(s)).toBe(2);
    expect(frenzyBudgetBoost(s)).toBeCloseTo(1.15, 6);
    expect(frenzyAura(s)).toBe(4);
  });

  it("热卖期间槽不动；结束之后进入冷却，冷却完才继续涨", () => {
    const s = fresh();
    s.frenzy.until = absMinuteOf(s) + 10;
    const before = s.frenzy.gauge;
    frenzyTick(s, 5, 3);
    expect(s.frenzy.gauge).toBe(before);
    expect(frenzyActive(s)).toBe(true);

    s.frenzy.until = absMinuteOf(s); // 热卖结束
    s.frenzy.restUntil = absMinuteOf(s) + 60; // 还在冷却
    expect(frenzyActive(s)).toBe(false);
    frenzyTick(s, 5, 3);
    expect(s.frenzy.gauge).toBe(before); // 冷却期不涨

    s.frenzy.restUntil = absMinuteOf(s); // 冷却结束
    frenzyTick(s, 5, 3);
    expect(s.frenzy.gauge).toBe(before + Math.min(FRENZY_MAX_GAIN, FRENZY_PER_BOWL * 3 * 1.5)); // 5 人在排 → 有加成
  });

  it("绝对分钟跨日跨月连续：第 1 天 0 分 < 第 1 天 120 分 = 第 2 天 0 分", () => {
    const s = fresh();
    s.month = 1;
    s.day = 1;
    s.flow.minuteOfDay = 0;
    const a = absMinuteOf(s);
    s.flow.minuteOfDay = 120;
    const b = absMinuteOf(s);
    s.day = 2;
    s.flow.minuteOfDay = 0;
    const c = absMinuteOf(s);
    expect(b).toBe(c); // 跨日连续
    expect(b - a).toBe(120);
    s.month = 2;
    s.day = 1;
    expect(absMinuteOf(s)).toBeGreaterThan(c); // 跨月继续涨
  });
});

/**
 * 批 MB20′（解 P891）：营业期给玩家一个动作 —— 槽攒够门槛就能自己兑现。
 *
 * 这一块钉的是**规则**，不是界面：门槛（`FRENZY_MANUAL_MIN`，不是 0 也不是 100）、
 * 消耗全部槽、当日一次、冷却照吃、与自动触发共用同一个 `startFrenzy()` 出口。
 * 界面只负责把 `frenzyManualCheck()` 的结论翻译成「还差 N / 今天开过了 / 冷却 M 分」。
 *
 * 门槛的值本身不在这里钉死（一开始是 60，实测 36 个月替身手动 0 次，见 `frenzy.ts`
 * 那段注释）；这里钉的是「差 1 点不行、够数才行」这个形状。
 */
describe("手动开热卖（批 MB20′，解 P891）", () => {
  /** 营业期、槽够、没在热卖、冷却也过了 */
  function ready(gauge = FRENZY_MANUAL_MIN) {
    const s = fresh();
    s.phase = "open";
    s.frenzy.gauge = gauge;
    s.frenzy.until = -1;
    s.frenzy.restUntil = -1;
    s.frenzy.manualDay = -1;
    return s;
  }

  it("差 1 点不能开，够门槛才 ok（不是 0 也不是 100）", () => {
    const s = ready(FRENZY_MANUAL_MIN - 1);
    const no = frenzyManualCheck(s);
    expect(no.ok).toBe(false);
    expect(no.block).toBe("short");
    expect(no.short).toBe(1);
    expect(frenzyManualStart(s).started).toBe(false);
    expect(s.frenzy.until).toBe(-1); // 没开出去

    s.frenzy.gauge = FRENZY_MANUAL_MIN;
    expect(frenzyManualCheck(s)).toEqual({ ok: true, block: "ok", short: 0, cooldownLeft: 0 });
  });

  it("手动开＝消耗全部槽，且走同一个 startFrenzy：30 分钟 + 4 小时冷却 + 计数 +1", () => {
    const s = ready(100);
    const now = absMinuteOf(s);
    const res = frenzyManualStart(s);
    expect(res.started).toBe(true);
    expect(s.frenzy.gauge).toBe(0);
    expect(s.frenzy.count).toBe(1);
    expect(s.frenzy.until).toBe(now + FRENZY_MINUTES);
    expect(s.frenzy.restUntil).toBe(now + FRENZY_MINUTES + FRENZY_COOLDOWN_MINUTES);
    expect(s.frenzy.manualDay).toBe(absDayOf(s));
    expect(frenzyActive(s)).toBe(true);
    // 与自动触发同一种状态：倍率一模一样（不许出现第二条乘数层）
    expect(frenzySpawnBoost(s)).toBe(2);
    expect(frenzyAura(s)).toBe(4);
  });

  it("当日只能手动开一次：冷却都过了也一样，第二天同一槽位又能开", () => {
    const s = ready(100);
    expect(frenzyManualStart(s).started).toBe(true);
    // 把热卖与冷却都拨回过去、槽重新攒满 —— 只剩「今天开过」这一条在拦
    s.frenzy.until = absMinuteOf(s) - 1;
    s.frenzy.restUntil = absMinuteOf(s) - 1;
    s.frenzy.gauge = 100;
    const again = frenzyManualCheck(s);
    expect(again.ok).toBe(false);
    expect(again.block).toBe("used");
    expect(frenzyManualStart(s).started).toBe(false);
    expect(s.frenzy.count).toBe(1);
    // 拦的是「日」不是「次数」：跨到第二天就能开
    s.day += 1;
    expect(frenzyManualCheck(s).ok).toBe(true);
  });

  it("落场 / 事件弹窗 / 打烊单 / 正在热卖 / 冷却中都不许开，五种理由各不相同", () => {
    const s = ready(100);
    // 落场（擂台）
    (s as unknown as { arena: unknown }).arena = { id: "tourney" };
    expect(frenzyManualCheck(s).block).toBe("away");
    (s as unknown as { arena: unknown }).arena = null;
    (s.events as { pending: unknown }).pending = { id: "rival_shop", absDay: absDayOf(s) };
    expect(frenzyManualCheck(s).block).toBe("event");
    (s.events as { pending: unknown }).pending = null;
    // 打烊单还挂着（时钟停着，点了等于白花一次槽）
    (s as unknown as { dayReport: unknown }).dayReport = { day: 1 };
    expect(frenzyManualCheck(s).block).toBe("report");
    (s as unknown as { dayReport: unknown }).dayReport = null;
    s.frenzy.until = absMinuteOf(s) + 5;
    expect(frenzyManualCheck(s).block).toBe("live");
    s.frenzy.until = -1;
    s.frenzy.restUntil = absMinuteOf(s) + 30;
    const cool = frenzyManualCheck(s);
    expect(cool.block).toBe("cooling");
    expect(cool.cooldownLeft).toBe(30);
    // 全程一次都没真的开出去
    expect(s.frenzy.count).toBe(0);
  });

  it("规则不看 phase：替身/量尺直接跑分钟时 phase 停在 prep/closing，按钮仍算「可开」", () => {
    // 批 MB20′ 实测：替身从不经过 openForBusiness()，phase 一辈子是 setup/closing；
    // 把 phase 写进规则会让替身一次都按不到（36 个月 {"not-open": 43200}、手动 0 次）。
    const s = ready(100);
    for (const ph of ["setup", "prep", "closing"] as const) {
      s.phase = ph;
      expect(frenzyManualCheck(s)).toEqual({ ok: true, block: "ok", short: 0, cooldownLeft: 0 });
    }
    s.phase = "open";
    expect(frenzyManualStart(s).started).toBe(true);
    expect(s.frenzy.count).toBe(1);
  });

  it("自动触发照旧：满槽自己开，而且不占掉当天的手动名额", () => {
    const s = fresh();
    s.frenzy.gauge = FRENZY_MAX - 1;
    const r = frenzyTick(s, 3, 3);
    expect(r.triggered).toBe(true);
    expect(s.frenzy.count).toBe(1);
    expect(s.frenzy.manualDay).toBe(-1);
  });
});
