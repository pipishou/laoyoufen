import { describe, expect, it } from "vitest";
import { deserialize, serialize } from "./save";
import { createInitialState, type GameState } from "./state";

/**
 * P2-08（读档口径）：`closing` 的不变量是「日结单在等玩家确认」。
 * 老档 / dayReport 丢失的档读回来时，界面会画出一张全 0 的日结单（营业额 ¥0，同屏本月营收是真数）。
 * 迁移侧把它打回「今日准备」——那张单本来就不存在。
 *
 * 三条断言各自钉一头，避免「修一头踩另一头」：
 *   1) closing 且没有日结单 → 回 prep，当日累计清零（本批修的）
 *   2) closing 且有日结单   → 原样保留（正常打烊档绝不能被改）
 *   3) open 但有日结单     → 不动（不做这种纠正，免得踩另一头）
 */

/** 造一个「读档前」的原始对象：先拿正常新档序列化，再按需改字段、去掉 version 之外的东西 */
function rawOf(mutate: (o: Record<string, unknown>) => void): string {
  const state = createInitialState("player-p208", 20260101);
  const o = JSON.parse(serialize(state)) as Record<string, unknown>;
  mutate(o);
  return JSON.stringify(o);
}

const flow = (o: Record<string, unknown>) => o.flow as Record<string, unknown>;

describe("P2-08 · closing 态读档不变量（批 play-p2）", () => {
  it("1) closing 且 dayReport 缺失 → 回 prep，且当日累计全 0", () => {
    const raw = rawOf((o) => {
      o.phase = "closing";
      delete o.dayReport;
      const f = flow(o);
      f.minuteOfDay = 512;
      f.servedToday = 63;
      f.lostToday = 21;
      f.lostQueue = 7;
      f.lostPrice = 5;
      f.lostWait = 9;
      f.revenueToday = 733;
      f.serveCooldown = 3.5;
      // 一位正在吃的客人（形状照 QueueCustomer，否则 isGameState 这关就先把整档判废）
      f.customers = [
        {
          id: 101,
          archetypeId: "student",
          dishId: 0,
          status: "eating",
          elapsed: 1,
          waited: 0,
          patience: 6,
          satisfaction: 70,
          regular: false,
          survey: 0,
        },
      ];
    });

    const s = deserialize(raw) as GameState;
    expect(s).not.toBeNull();
    expect(s.phase).toBe("prep");
    expect(s.dayReport).toBeNull();
    expect(s.flow.minuteOfDay).toBe(0);
    expect(s.flow.customers).toEqual([]);
    expect(s.flow.servedToday).toBe(0);
    expect(s.flow.lostToday).toBe(0);
    expect(s.flow.lostQueue).toBe(0);
    expect(s.flow.lostPrice).toBe(0);
    expect(s.flow.lostWait).toBe(0);
    expect(s.flow.revenueToday).toBe(0);
    expect(s.flow.serveCooldown).toBe(0);
  });

  it("2) closing 且 dayReport 完好 → 原样保留（正常打烊档不许被打回 prep）", () => {
    const raw = rawOf((o) => {
      o.phase = "closing";
      o.dayReport = {
        day: 12,
        revenue: 883,
        served: 79,
        lost: 107,
        avgSatisfaction: 50,
        cash: 35239,
      };
      const f = flow(o);
      f.minuteOfDay = 720;
      f.revenueToday = 883;
      f.servedToday = 79;
    });

    const s = deserialize(raw) as GameState;
    expect(s).not.toBeNull();
    expect(s.phase).toBe("closing");
    expect(s.dayReport).not.toBeNull();
    expect(s.dayReport?.revenue).toBe(883);
    expect(s.dayReport?.served).toBe(79);
    expect(s.flow.revenueToday).toBe(883);
    expect(s.flow.minuteOfDay).toBe(720);
  });

  it("3) open 却有 dayReport（脏档）→ 不做这种纠正，phase 与日结单都留着", () => {
    const raw = rawOf((o) => {
      o.phase = "open";
      o.dayReport = { day: 3, revenue: 500, served: 40, lost: 2, avgSatisfaction: 60, cash: 9000 };
      const f = flow(o);
      f.minuteOfDay = 300;
      f.revenueToday = 240;
    });

    const s = deserialize(raw) as GameState;
    expect(s).not.toBeNull();
    expect(s.phase).toBe("open");
    expect(s.dayReport?.revenue).toBe(500);
    expect(s.flow.revenueToday).toBe(240);
  });
});
