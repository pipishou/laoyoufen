import { describe, expect, it } from "vitest";
import {
  BUCKET_BOUNDS,
  SCORE_DIMS,
  bucketOf,
  boundsOf,
  capOf,
  dimRow,
  scoreOf,
  weightOf,
} from "./score-table";
import { DIMS, TIER_CUTS, TIER_TOTAL, tierOf, tierRange } from "./tier";

/**
 * MB34′ B6：四维常量表化。
 *
 * 这张表的意义是「一处写死」——所以测试也测三件：
 *  ① 表本身结构对不对（九段、单调、权重和为 1）；
 *  ② 落桶口径与表化之前**逐值等价**（0–100 全扫，含越界与非有限值）；
 *  ③ 加权总分与旧写法 `t*0.45 + c*0.25 + v*0.2 + s*0.1` 逐位相等。
 */
describe("score-table：四维常量表", () => {
  it("四维齐全，一行一维，权重与封顶为旧值", () => {
    expect(SCORE_DIMS.map((r) => r.dim)).toEqual(["taste", "look", "value", "cost"]);
    expect(SCORE_DIMS.map((r) => r.weight)).toEqual([0.45, 0.25, 0.2, 0.1]);
    expect(SCORE_DIMS.map((r) => r.cap)).toEqual([100, 100, 100, 100]);
    expect(weightOf("taste")).toBe(0.45);
    expect(capOf("cost")).toBe(100);
    expect(dimRow("look").name).toBe("相");
  });

  it("每维桶边界九个、单调递增、末位等于封顶", () => {
    for (const row of SCORE_DIMS) {
      const b = boundsOf(row.dim);
      expect(b).toHaveLength(9);
      expect(b[b.length - 1]).toBe(row.cap);
      for (let i = 1; i < b.length; i += 1) expect(b[i]!).toBeGreaterThan(b[i - 1]!);
    }
    // 四个界面维共用的还是同一套边界
    expect(BUCKET_BOUNDS).toEqual([15, 28, 40, 52, 64, 76, 86, 95, 100]);
    expect(TIER_CUTS).toEqual(BUCKET_BOUNDS.slice(0, -1));
    expect(TIER_TOTAL).toBe(9);
  });

  it("权重之和为 1（改成 0.9 会让 storeScore 整体缩水，这条先红）", () => {
    const sum = SCORE_DIMS.reduce((s, r) => s + r.weight, 0);
    expect(Math.round(sum * 1000) / 1000).toBe(1);
  });

  it("bucketOf 与表化前的「数切点」口径逐值等价：0–100 全扫 + 越界 + 非有限值", () => {
    const oldTier = (value: number): number => {
      const v = Number.isFinite(value) ? value : 0;
      let tier = 1;
      for (const cut of TIER_CUTS) if (v >= cut) tier += 1;
      return tier;
    };
    for (let v = 0; v <= 100; v += 1) expect(bucketOf(v)).toBe(oldTier(v));
    for (const v of [-0.5, -100, 100.5, 200, 1e9]) expect(bucketOf(v)).toBe(oldTier(v));
    for (const v of [Number.NaN, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY]) {
      expect(bucketOf(v)).toBe(1);
    }
    // 切点落上一档：15 归第 2 档，14 归第 1 档
    expect(bucketOf(14)).toBe(1);
    expect(bucketOf(15)).toBe(2);
    expect(bucketOf(95)).toBe(9);
    expect(bucketOf(100)).toBe(9);
  });

  it("tierOf 与 bucketOf 是同一个口径（表化后不许两套算法）", () => {
    for (let v = 0; v <= 120; v += 0.5) expect(tierOf(v)).toBe(bucketOf(v));
    expect(tierOf(Number.NaN)).toBe(1);
  });

  it("九档区间首尾相接、覆盖 0–100，四个界面维共用", () => {
    expect(tierRange(1)).toBe("0–15");
    expect(tierRange(9)).toBe("95–100");
    for (let t = 2; t <= 9; t += 1) {
      const prev = tierRange(t - 1).split("–")[1];
      const cur = tierRange(t).split("–")[0];
      expect(cur).toBe(prev);
    }
    for (const d of DIMS) expect(d.id).toBeTruthy();
  });

  it("scoreOf 与旧写法逐位相等（含越过 100 的味道分：表不截断）", () => {
    const cases: Array<[number, number, number, number]> = [
      [0, 0, 0, 0],
      [100, 100, 100, 100],
      [72, 61, 88, 43],
      [108, 100, 100, 100], // 味道带熟练度加成越过封顶，旧写法同样不截断
      [95.5, 30.25, 12.75, 99.5],
    ];
    for (const [t, l, v, c] of cases) {
      const old = t * 0.45 + l * 0.25 + v * 0.2 + c * 0.1;
      expect(scoreOf({ taste: t, look: l, value: v, cost: c })).toBe(old);
    }
  });
});
