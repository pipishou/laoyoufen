/**
 * 批 MB20′ 的判据（解 P892 / P893）：新闻那条乘数、事件留下的后续。
 *
 * 这里只钉两件事：**改了就得动数**、**报上说了就得算数**。
 * 面板上那句「因为报上写了《X》，今天客流 +8%」不在这里测句子好不好看 ——
 * 只测它的百分比是从数据里来的（改 pct，句子跟着变；界面不许自己写死）。
 */
import { describe, expect, it } from "vitest";
import { EVENTS, EVENTS_BY_ID } from "../src/data/events";
import { NEWS } from "../src/data/news";
import { DAYS_PER_MONTH, dayIndex } from "../src/sim/calendar";
import { demandCapOf } from "../src/sim/district";
import { demandPerDay, spawnChanceAt } from "../src/sim/customer";
import { EVENT_QUEUE_LIMIT, dismissEvent, resolveEvent, tickEvents } from "../src/sim/events";
import { activeNewsEffect, newsCostFactor, newsDemandMult, newsEffectWords } from "../src/sim/news";
import { advanceMinute, createInitialState, type GameState } from "../src/sim/state";

function fresh(seed = 7): GameState {
  return createInitialState("p-mb20c", seed);
}

/** 把「今天」那条报上的乘数直接摆进状态（等价于昨晚打烊写了一条带效果的报） */
function withEffect(s: GameState, line: "demand" | "cost", pct: number): GameState {
  s.newsEffect = {
    day: dayIndex(s.month, s.day),
    newsId: "n_test",
    topic: "天转凉",
    tag: "行情",
    line,
    pct,
  };
  return s;
}

describe("P892 · 新闻接上数值乘数", () => {
  it("news_no_effect_before：没挂乘数时，客流一点不变（老档逐位不变）", () => {
    const s = fresh();
    const before = demandPerDay(s);
    expect(s.newsEffect).toBeNull();
    expect(activeNewsEffect(s)).toBeNull();
    expect(newsDemandMult(s)).toBe(1);
    expect(newsCostFactor(s)).toBe(1);
    expect(newsEffectWords(s)).toBe("");
    // 再调一次还是同一个数：乘数是 1，不是「小到看不出来」
    expect(demandPerDay(s)).toBe(before);
  });

  it("news_effect_applied：今天客流 +8%，到店率与日需求都真的跟着走", () => {
    const s = fresh();
    const p0 = spawnChanceAt(s, 0);
    const d0 = demandPerDay(s);
    withEffect(s, "demand", 0.08);
    const p1 = spawnChanceAt(s, 0);
    const d1 = demandPerDay(s);
    // 到店率是纯乘：一字不差 1.08
    expect(p1 / p0).toBeCloseTo(1.08, 9);
    // 日需求会被区池子夹住，这里要求没夹（夹住了这条判据就测不出东西）
    expect(d1).toBeLessThan(demandCapOf(s));
    expect(d1 / d0).toBeGreaterThanOrEqual(1.06);
    expect(newsDemandMult(s)).toBeCloseTo(1.08, 9);
    // 句子由数据拼：换了 pct，句子里的数字跟着换 —— 界面不许自己写死
    expect(newsEffectWords(s)).toContain("天转凉");
    expect(newsEffectWords(s)).toContain("8%");
    withEffect(s, "demand", 0.1);
    expect(newsEffectWords(s)).toContain("10%");
  });

  it("料钱那条：报上写涨价，这一碗的料钱乘数就是 1.08（不进客流）", () => {
    const s = fresh();
    const p0 = spawnChanceAt(s, 0);
    withEffect(s, "cost", 0.08);
    expect(newsCostFactor(s)).toBeCloseTo(1.08, 9);
    expect(newsDemandMult(s)).toBe(1);
    expect(spawnChanceAt(s, 0)).toBeCloseTo(p0, 9);
    expect(newsEffectWords(s)).toContain("料钱");
  });

  it("news_effect_expires：过一天就归零，句子也跟着消失", () => {
    const s = fresh();
    withEffect(s, "demand", 0.08);
    expect(newsDemandMult(s)).toBeCloseTo(1.08, 9);
    s.day += 1;
    if (s.day > DAYS_PER_MONTH) {
      s.day = 1;
      s.month += 1;
    }
    expect(activeNewsEffect(s)).toBeNull();
    expect(newsDemandMult(s)).toBe(1);
    expect(newsCostFactor(s)).toBe(1);
    expect(newsEffectWords(s)).toBe("");
  });

  it("报纸数据里三类都有带乘数的（行情 / 政策 / 同行）", () => {
    const tags = new Set(NEWS.filter((n) => n.effect).map((n) => n.effect!.tag));
    expect(tags.has("行情")).toBe(true);
    expect(tags.has("政策")).toBe(true);
    expect(tags.has("同行")).toBe(true);
    // 幅度都在 6%–12%：再小就是看不见，再大就是一条报改写一天
    for (const n of NEWS) {
      if (!n.effect) continue;
      const p = Math.abs(n.effect.pct);
      expect(p).toBeGreaterThanOrEqual(0.06);
      expect(p).toBeLessThanOrEqual(0.12);
    }
    // 还有故意不改账的那几条（对照组）
    expect(NEWS.some((n) => !n.effect)).toBe(true);
  });
});

describe("P893 · 事件留下的后续", () => {
  it("至少十条现有事件带 followUp，且每条的后续都在数据表里", () => {
    const withFu = EVENTS.filter((e) => e.followUp);
    expect(withFu.length).toBeGreaterThanOrEqual(10);
    for (const e of withFu) {
      const fu = EVENTS_BY_ID.get(e.followUp!.id);
      expect(fu).toBeDefined();
      expect(fu!.followUpOnly).toBe(true);
      expect(fu!.body.length).toBeLessThanOrEqual(40);
      expect(e.followUp!.days).toBeGreaterThanOrEqual(1);
    }
  });

  it("followup_scheduled：结算后把 {day, id} 排进队列，同 id 只排一次", () => {
    const s = fresh(3);
    s.events.pending = { id: "bamboo_press", absDay: dayIndex(s.month, s.day) };
    const today = dayIndex(s.month, s.day);
    resolveEvent(s, 0);
    const entry = s.events.queue.find((q) => q.id === "fu_bamboo_visit");
    expect(entry).toBeDefined();
    expect(entry!.day).toBe(today + 3);
  });

  it("followup_fires：到日子那条先弹（优先于七日随机），同一天只弹一条", () => {
    const s = fresh();
    // 第 2 天：`today >= EVENT_START_ABS_DAY` 才开闸（第 1 天的索引是 0）
    s.day = 2;
    const today = dayIndex(s.month, s.day);
    s.flow.minuteOfDay = 0;
    s.events.queue.push({ day: today, id: "fu_water_back", note: "两天后还水" });
    s.events.queue.push({ day: today, id: "fu_rain_repair" });
    tickEvents(s);
    expect(s.events.pending?.id).toBe("fu_water_back");
    // 只弹一条：第二条还在队里，不会叠窗
    expect(s.events.queue.length).toBe(2);
  });

  it("followup_dismiss_clears：关掉/结算后出队，队列不会自己复活", () => {
    const s = fresh();
    s.day = 2;
    const today = dayIndex(s.month, s.day);
    s.flow.minuteOfDay = 0;
    s.events.queue.push({ day: today, id: "fu_spice_bill" });
    tickEvents(s);
    expect(s.events.pending?.id).toBe("fu_spice_bill");
    expect(dismissEvent(s)).toBe(true);
    expect(s.events.pending).toBeNull();
    expect(s.events.queue.some((q) => q.id === "fu_spice_bill")).toBe(false);
  });

  it("弹窗还开着就不弹第二条：时钟照旧停着（红线）", () => {
    const s = fresh();
    s.day = 2;
    const today = dayIndex(s.month, s.day);
    s.flow.minuteOfDay = 0;
    s.events.queue.push({ day: today, id: "fu_blogger_post" });
    tickEvents(s);
    const minute = s.flow.minuteOfDay;
    s.events.queue.push({ day: today, id: "fu_classmate_back" });
    tickEvents(s);
    expect(s.events.pending?.id).toBe("fu_blogger_post");
    expect(s.flow.minuteOfDay).toBe(minute);
  });

  it("队列有上限，老排期自己掉出去（不撑爆存档）", () => {
    const s = fresh();
    const today = dayIndex(s.month, s.day);
    for (let i = 0; i < EVENT_QUEUE_LIMIT + 5; i += 1) {
      s.events.pending = { id: "bamboo_press", absDay: today };
      resolveEvent(s, 0);
    }
    expect(s.events.queue.length).toBeLessThanOrEqual(EVENT_QUEUE_LIMIT);
  });
});