/**
 * P732：灶到底是不是「能多卖」的那道闸（批 MB3′）。
 *
 * 上一批（OA2′）写了「只有 `capacityGain().stove >= 1` 时才劝人升猛火灶」。批 MB3′ 把终局
 * 摆上桌量了一遍（总闸 200 / 400 / 700 / 900 × 座 15 / 20 / 22 / 24 / 26 / 30，共 24 格）：
 *
 * - 座 ≤ 22 时 `灶增益 = 0`（座位那台闸先卡住，升灶一碗不多）；
 * - 座 ≥ 24 且总闸 ≥ 400 时 `灶增益` 才到 32.7 / 65.5 / 80.8 碗 —— **可那时 `tight` 仍是 `demand`**：
 *   来客天花板只有 59–90 碗，多出来的 33–80 碗**一碗也卖不出去**。
 *
 * 所以「`capacityGain().stove >= 1`」与「今天真能多卖」从来不同时成立。这条测把它钉死：
 * **只要某个状态的灶增益 ≥ 1，它的 `tight` 就一定是 `demand`**（买了也卖不动）。
 * 将来若有人把「灶」改成真能多卖的那道闸，这条会红 —— 那是好事：打烊单的写法必须跟着重写。
 */
import { describe, expect, it } from "vitest";
import { createInitialState } from "./state";
import { openForBusiness } from "./setup";
import { capacityGain, capacityOf } from "./bottleneck";

interface Cell {
  cap: number;
  seats: number;
  stoveGain: number;
  tight: string;
}

function matrix(): Cell[] {
  const out: Cell[] = [];
  for (const cap of [200, 400, 700, 900]) {
    for (const seats of [15, 20, 22, 24, 26, 30]) {
      const s = createInitialState(`p732-${cap}-${seats}`, 1);
      s.gradeLevel = 11;
      expect(openForBusiness(s, "alley", "量尺老友粉").ok).toBe(true);
      s.venue.seats = seats;
      s.venue.stoves = 3;
      s.capacity = cap;
      const c = capacityOf(s);
      out.push({ cap, seats, stoveGain: capacityGain(s).stove, tight: c.tight });
    }
  }
  return out;
}

describe("P732：灶从来不是「能多卖」的那道闸", () => {
  it("24 格终局矩阵：灶增益 ≥ 1 的那些格，tight 全是 demand", () => {
    const cells = matrix();
    expect(cells).toHaveLength(24);
    const positive = cells.filter((c) => c.stoveGain >= 1);
    expect(positive.length).toBeGreaterThan(0);
    for (const c of positive) {
      expect(c.tight).toBe("demand");
    }
  });

  it("小店（4 座 1 灶）永远算不出灶增益 —— 劝人升灶就是花 ¥3,800 买 0 碗", () => {
    const s = createInitialState("p732-small", 1);
    expect(openForBusiness(s, "alley", "量尺老友粉").ok).toBe(true);
    expect(capacityGain(s).stove).toBeLessThan(1);
  });

  it("座位才是那道闸的时期：座位增益 > 0 而灶增益 = 0", () => {
    const s = createInitialState("p732-seat-gate", 1);
    s.gradeLevel = 8;
    expect(openForBusiness(s, "stall", "量尺老友粉").ok).toBe(true);
    s.venue.seats = 2;
    const gain = capacityGain(s);
    expect(capacityOf(s).tight).toBe("seats");
    expect(gain.seat(1)).toBeGreaterThan(0);
    expect(gain.stove).toBeLessThan(1);
  });
});
