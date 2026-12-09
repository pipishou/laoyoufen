// 批 MB21′ / P896：打烊单要说出「今天产能顶到几碗、多来的人为什么走」。
//
// 口径（写死在这里，探针按同样的口径验界面）：
//   ① 只有真的有人被挡在门口（`lostQueue > 0`）且模型给得出天花板时才说 —— 宁可不说，也不说错；
//   ② 天花板与卡口只能来自 `capacityOf()`，人数只能来自 `DayRecord`，文案不产数字；
//   ③ 主句已经点过「门口站满了没进来」时不重复人数，只补天花板；
//   ④ 「热卖 / 街坊报」只在真在拉客流时出现（`frenzyActive`、`newsDemandMult > 1`）。
import { describe, expect, it } from "vitest";

import { createInitialState } from "../src/sim/state";
import type { DayRecord } from "../src/sim/state";
import { capacityOf } from "../src/sim/bottleneck";
import { absMinuteOf } from "../src/sim/frenzy";
import { dayIndex } from "../src/sim/calendar";
import { dayNoteOf, waitHintOf } from "../src/ui/dayNote";
import { combinedSpawnBoost, SPAWN_BOOST_CAP, spawnChanceAt } from "../src/sim/customer";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..");

/** 读源码，行尾统一成 \n；`//` 整行注释不算（注释里会写旧写法，踩过假绿） */
function codeOnly(rel: string): string {
  return readFileSync(resolve(ROOT, rel), "utf8")
    .replace(/\r\n/g, "\n")
    .split("\n")
    .filter((line) => !line.trimStart().startsWith("//"))
    .join("\n");
}

const fresh = () => createInitialState("p896", 21);

/** 造一份「门口站了一堆、有 N 位没进来」的打烊记录 */
function withQueue(lostQueue: number, served = 40): DayRecord {
  const s = fresh();
  return {
    day: s.day,
    month: s.month,
    revenue: 900,
    cost: 700,
    wages: 120,
    served,
    lost: lostQueue,
    lostQueue,
    lostPrice: 0,
    lostWait: 0,
    avgScore: 72,
    customers: served + lostQueue,
  } as unknown as DayRecord;
}

describe("P896 · 打烊单说出产能天花板", () => {
  it("有读数、有人被挡 ⇒ 天花板与卡口都出现，且人数来自记录", () => {
    const note = dayNoteOf(withQueue(7), 3, null, null, {
      stoveCeil: 360,
      seatCeil: 33,
      seatGain: 6.3,
      demandBlocked: false,
      total: 210,
      tight: "seats",
      boost: "",
    });
    expect(note).toContain("出餐能力今天顶到 210 碗");
    expect(note).toContain("卡在座位");
    expect(note).toContain("多来的 7 位站在门口没进来");
  });

  it("主句已经说过「门口站满了」⇒ 不再重复人数，只补天花板", () => {
    // 流失 30% 以上且主因是 queue ⇒ 主句里会出现「门口站满了没进来」
    const rep = withQueue(30, 40);
    const note = dayNoteOf(rep, 3, null, null, {
      stoveCeil: 360,
      seatCeil: 33,
      seatGain: 0,
      demandBlocked: true,
      total: 210,
      tight: "seats",
      boost: "",
    });
    expect(note).toContain("门口站满了没进来");
    expect(note).toContain("上面那 30 位就是这么走的");
    expect(note).not.toContain("多来的 30 位站在门口没进来");
  });

  it("热卖与街坊报在拉客流时，句子点名这两件事", () => {
    const note = dayNoteOf(withQueue(5), 3, null, null, {
      stoveCeil: 360,
      seatCeil: 33,
      seatGain: 0,
      demandBlocked: false,
      total: 210,
      tight: "stove",
      boost: "热卖和街坊报",
    });
    expect(note).toContain("今天热卖和街坊报把门口的人推多了");
    expect(note).toContain("卡在灶");
  });

  it("没人被挡 / 没有读数 ⇒ 一个字都不多说（老句子逐字不变）", () => {
    const calm = dayNoteOf(withQueue(0), 3, null, null, {
      stoveCeil: 360,
      seatCeil: 33,
      seatGain: 0,
      demandBlocked: false,
      total: 210,
      tight: "seats",
      boost: "热卖",
    });
    expect(calm).not.toContain("出餐能力今天顶到");
    const noRead = dayNoteOf(withQueue(7), 3, null, null, {
      stoveCeil: 360,
      seatCeil: 33,
      seatGain: 0,
      demandBlocked: false,
    });
    expect(noRead).not.toContain("出餐能力今天顶到");
  });

  it("`waitHintOf` 的天花板与卡口就是 `capacityOf()` 的那两个数（不另行发明）", () => {
    const s = fresh();
    const cap = capacityOf(s);
    const hint = waitHintOf(s);
    expect(hint.total).toBe(Math.round(cap.total));
    expect(hint.tight).toBe(cap.tight);
    expect(hint.boost).toBe("");
  });

  it("热卖进行中 ⇒ `boost` 里出现「热卖」；街坊报在拉客流 ⇒ 出现「街坊报」", () => {
    const s = fresh();
    s.frenzy.until = absMinuteOf(s) + 5;
    expect(waitHintOf(s).boost).toContain("热卖");
    const t = fresh();
    t.newsEffect = {
      day: dayIndex(t.month, t.day),
      newsId: "n_street",
      pct: 0.08,
      line: "demand",
      topic: "街面",
    } as never;
    expect(waitHintOf(t).boost).toContain("街坊报");
  });
});

// 批 MB21′ / P900 + P907：热卖 × 街坊报的客流合成一道上限。
describe("P900 · 两个客流乘数合成一道上限", () => {
  it("上限落在 1.1–1.35：改大到 2.0 就等于名存实亡", () => {
    expect(SPAWN_BOOST_CAP).toBeGreaterThanOrEqual(1.1);
    expect(SPAWN_BOOST_CAP).toBeLessThanOrEqual(1.35);
  });

  it("新局什么都没开 ⇒ 合成倍率正好 1（老档逐位不变）", () => {
    expect(combinedSpawnBoost(fresh())).toBe(1);
  });

  it("开了热卖又碰上「街坊报」要求多来人 ⇒ 只到上限，不是 2 × 1.12", () => {
    const s = fresh();
    s.frenzy.until = absMinuteOf(s) + 5;
    s.newsEffect = {
      day: dayIndex(s.month, s.day),
      newsId: "n_demand",
      pct: 0.12,
      line: "demand",
      topic: "街面",
    } as never;
    expect(combinedSpawnBoost(s)).toBe(SPAWN_BOOST_CAP);
  });

  it("到了上限以后，街坊报再喊也不会再多来人（`spawnChanceAt` 不再涨）", () => {
    const a = fresh();
    a.frenzy.until = absMinuteOf(a) + 5;
    a.newsEffect = { day: dayIndex(a.month, a.day), newsId: "x", pct: 0.05, line: "demand", topic: "街面" } as never;
    const b = fresh();
    b.frenzy.until = absMinuteOf(b) + 5;
    b.newsEffect = { day: dayIndex(b.month, b.day), newsId: "y", pct: 0.3, line: "demand", topic: "街面" } as never;
    expect(spawnChanceAt(a, 1)).toBeCloseTo(spawnChanceAt(b, 1), 10);
  });

  it("源码里两处分开相乘已经并成一处（`spawnChanceAt` 里不许再直接乘热卖）", () => {
    const c = codeOnly("src/sim/customer.ts");
    expect(c).toContain("combinedSpawnBoost(state) *");
    expect(c.split("combinedSpawnBoost(state) *").length - 1).toBe(1);
    // 热卖自己的那个乘数只许留在 combinedSpawnBoost 里（它是合成函数的原料）
    const at = c.slice(c.indexOf("export function spawnChanceAt"));
    const body = at.slice(0, at.indexOf("\n}"));
    expect(body).not.toContain("frenzySpawnBoost(");
    expect(body).not.toContain("newsDemandMult(");
  });
});
