/**
 * P731：「等不及」那一支到底走不走得到（批 MB3′）。
 *
 * 上一批（OA2′）的结论是「552 天里 wait 当主因 0 次」，我照着那句话把这一支写成
 * 「很少见」。批 MB3′ 重新量发现**那句话是量尺的错**：那 552 天全是**段 0**（`queueMax = 12`），
 * 队伍一满，新来的人直接被记成「门口站满」；只有**第 7 段解锁 `queue4`（12 → 18）之后**，
 * 队伍才装得下更多人 —— 于是「进来了但等超时」才可能多过「门口站满」。
 *
 * 实测（行情日、第一天、每档 6 个 pid、seed 1）：
 * - 段 0 / 座 2：q 5.8 · w 3.8 ⇒ 主因是 `queue`
 * - 段 8 / 座 2：q 0.8 · w 6.5 ⇒ **主因是 `wait`**
 *
 * 这条测不是「文案对不对」，是**这一支可达性的证据**：它一旦红，说明排队位或耐心口径被改了，
 * 打烊单那句「等不及」的写法要重新量过（而不是把测试改绿）。
 */
import { describe, expect, it } from "vitest";
import { advanceMinute, createInitialState } from "./state";
import { openForBusiness } from "./setup";
import { resolveEvent } from "./events";
import { marketTotals } from "./market";

interface Sum {
  served: number;
  lost: number;
  queue: number;
  wait: number;
  price: number;
}

/** 找行情日（`marketTotals().attract > 0`）的 pid —— 行情日人多，流失才有样本 */
function rushPid(tag: string, i: number): string {
  for (let k = 0; k < 400; k += 1) {
    const pid = `p731-${tag}-${i}-${k}`;
    const s = createInitialState(pid, 1);
    s.month = 1;
    s.day = 1;
    if (marketTotals(s).attract > 0) return pid;
  }
  throw new Error("找不到行情日");
}

/** 跑满一天，把三种流失分开加总 */
function sumDays(tag: string, grade: number, seats: number, n = 6): Sum {
  const acc: Sum = { served: 0, lost: 0, queue: 0, wait: 0, price: 0 };
  for (let i = 0; i < n; i += 1) {
    const pid = rushPid(tag, i);
    const s = createInitialState(pid, 1);
    s.gradeLevel = grade;
    expect(openForBusiness(s, "stall", "量尺老友粉").ok).toBe(true);
    s.venue.seats = seats;
    let guard = 0;
    while (!s.dayReport && guard < 3000) {
      if (s.events.pending) resolveEvent(s, 0);
      advanceMinute(s);
      guard += 1;
    }
    const rep = s.dayReport!;
    acc.served += rep.served;
    acc.lost += rep.lost;
    acc.queue += rep.lostQueue ?? 0;
    acc.wait += rep.lostWait ?? 0;
    acc.price += rep.lostPrice ?? 0;
  }
  return acc;
}

describe("P731：等不及这一支什么时候才走得到", () => {
  it("段 0（queueMax 12）：流失主因是门口站满，不是等不及", () => {
    const r = sumDays("g0", 0, 2);
    expect(r.lost).toBeGreaterThan(0);
    expect(r.queue).toBeGreaterThan(r.wait);
  });

  it("段 8（queue4 已解锁，12 → 18）：等超时反过来多过门口站满", () => {
    const r = sumDays("g8", 8, 2);
    expect(r.lost).toBeGreaterThan(0);
    expect(r.wait).toBeGreaterThan(r.queue);
    // 座 2 一天只坐得下 33 碗，而灶能出 360 碗 —— 这句话的前提要一直成立（P732）
    expect(r.wait).toBeGreaterThan(3);
  });

  it("两档的差不是骰子：同一天同 seed，只有段位不同", () => {
    const a = sumDays("pair", 0, 2, 3);
    const b = sumDays("pair", 8, 2, 3);
    expect(a.queue).toBeGreaterThan(a.wait);
    expect(b.wait).toBeGreaterThan(b.queue);
  });
});
