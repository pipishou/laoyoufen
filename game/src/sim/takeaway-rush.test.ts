import { describe, expect, it } from "vitest";
import { resolveEvent } from "./events";
import { marketTotals } from "./market";
import { openForBusiness } from "./setup";
import { advanceMinute, createInitialState } from "./state";

/**
 * 行情日把「端走」加宽（批 GA′，解 P638 / P639 的一半）的接线判据。
 *
 * 量出来的事实（40 个玩家 × 行情日 × 第一天）：
 *
 * | 组 | 段 0（打包没解锁） | 段 9（打包解锁，密度 1/10） | 段 9（加宽到 1/4） |
 * | --- | --- | --- | --- |
 * | alley 4 座 churn | 22.02% | 3.76% | 0.00% |
 * | alley 4 座 served | 67.8 | 76.9 | 85.4 |
 * | stall 2 座 churn | 35.72% | 20.78% | 8.56% |
 * | stall 2 座 served | 37.0 | 44.7 | 53.4 |
 *
 * 这个文件钉的是**方向**而不是数值：段 9 的行情日，端走要真的发生、churn 要低于段 0、
 * served 要高过段 0。数字一旦被钉死，下一次调平衡就得改测试，测试就变成了数值的复印件。
 */
function rushPid(base: string): string {
  for (let k = 0; k < 400; k += 1) {
    const pid = `${base}-${k}`;
    const s = createInitialState(pid, 1);
    if (marketTotals(s).attract > 0) return pid;
  }
  throw new Error("找不到行情日");
}

interface Cell {
  served: number;
  lost: number;
  takeaway: number;
}

function oneDay(pid: string, siteId: string, grade: number): Cell {
  const s = createInitialState(pid, 1);
  s.gradeLevel = grade;
  expect(openForBusiness(s, siteId, "量尺店").ok).toBe(true);
  let guard = 0;
  while (!s.dayReport && guard < 50_000) {
    if (s.events.pending) {
      resolveEvent(s, 0);
      continue;
    }
    advanceMinute(s);
    guard += 1;
  }
  const r = s.dayReport;
  if (!r) throw new Error(`第一天没跑完：${pid}`);
  return { served: r.served, lost: r.lost, takeaway: r.takeaway ?? 0 };
}

function group(n: number, siteId: string, grade: number): Cell {
  let served = 0;
  let lost = 0;
  let takeaway = 0;
  for (let i = 0; i < n; i += 1) {
    const c = oneDay(rushPid(`ga-rush-${siteId}-${grade}-${i}`), siteId, grade);
    served += c.served;
    lost += c.lost;
    takeaway += c.takeaway;
  }
  return { served: served / n, lost: lost / n, takeaway: takeaway / n };
}

describe("行情日的端走加宽（GA′）", () => {
  it("2 座档：解锁之后端走真的发生，churn 掉下去、产量抬起来", () => {
    const g0 = group(8, "stall", 0);
    const g9 = group(8, "stall", 9);
    expect(g0.takeaway).toBe(0); // 没解锁一口都不算 —— 前期逐位不变
    expect(g9.takeaway).toBeGreaterThan(0);
    const churn = (c: Cell) => c.lost / (c.served + c.lost);
    expect(churn(g9)).toBeLessThan(churn(g0) - 0.05);
    expect(g9.served).toBeGreaterThan(g0.served + 5);
  }, 300_000);

  it("4 座档：行情日的门满本来就是「座位到顶」，端走能把它压到很低", () => {
    const g0 = group(8, "alley", 0);
    const g9 = group(8, "alley", 9);
    expect(g0.lost / (g0.served + g0.lost)).toBeGreaterThan(0.1);
    expect(g9.lost / (g9.served + g9.lost)).toBeLessThan(0.06);
    expect(g9.served).toBeGreaterThan(g0.served + 10);
  }, 300_000);
});
