import { describe, expect, it } from "vitest";
import type { DayRecord } from "../sim/state";
import { dayNoteOf, marketHintOf } from "./dayNote";

/**
 * 打烊单日注（批 FA′）。
 *
 * 这一组钉的是两件事：
 * 1. **没有行情时，四句话必须与批 FA′ 之前逐字相同** —— 老存档（没有 `marketId`）
 *    与平静日走的都是这条路，改一个字四种子之外的玩家文案就漂了。
 * 2. **有「进店加成」的行情、又流失超三成时，句子里必须点出那条行情**，
 *    并且给的是能做的动作（加座或加灶），因为量尺显示赶圩日 2 座档流失 35.0%、平静日 26.3%
 *    —— 玩家看到数字却看不到原因，会把行情读成惩罚。
 */
function rec(over: Partial<DayRecord> = {}): DayRecord {
  return {
    month: 0,
    day: 1,
    revenue: 240,
    served: 20,
    lost: 10,
    lostQueue: 6,
    lostPrice: 2,
    lostWait: 2,
    avgSat: 60,
    price: 12,
    taste: 70,
    cash: 1200,
    ...over,
  };
}

describe("dayNoteOf：没有行情时逐字不变", () => {
  it("一碗都没卖出去", () => {
    expect(dayNoteOf(rec({ served: 0, lost: 3 }), 1.5)).toBe(
      "一碗都没卖出去：先回去把味道调上去、把价降到街坊掏得出的数，再开门。",
    );
  });

  it("站住了（流失不到三成）", () => {
    expect(dayNoteOf(rec({ served: 40, lost: 10, lostQueue: 6 }), 6.25)).toBe(
      "今天站住了：一碗毛利约 ¥6.3，明天试试多卖几碗。",
    );
  });

  it("队满为主", () => {
    expect(dayNoteOf(rec({ served: 20, lost: 20, lostQueue: 12, lostPrice: 0, lostWait: 8 }), 3)).toBe(
      "走了 20 位：12 位是门口站满了没进来。",
    );
  });

  it("看价牌为主", () => {
    expect(dayNoteOf(rec({ served: 20, lost: 20, lostQueue: 2, lostPrice: 15, lostWait: 3 }), 3)).toBe(
      "走了 20 位：15 位是看价牌掉头的 —— 最便宜那款再低一块试试。",
    );
  });

  it("等不及为主", () => {
    expect(dayNoteOf(rec({ served: 20, lost: 20, lostQueue: 3, lostPrice: 2, lostWait: 15 }), 3)).toBe(
      "走了 20 位：15 位是等不及 —— 出碗慢的时候，人站着就烦。",
    );
  });
});

describe("dayNoteOf：行情日要点名行情", () => {
  it("赶圩日（进店 +28%）把人说清楚，并给出动作", () => {
    const note = dayNoteOf(rec({ marketId: "marketRush", served: 20, lost: 20, lostQueue: 18, lostPrice: 0, lostWait: 2 }), 3);
    expect(note.startsWith("走了 20 位：18 位是门口站满了没进来。")).toBe(true);
    expect(note).toContain("赶圩日");
    expect(note).toContain("加座或加灶");
  });

  it("街上冷清的行情（台风外围 −22%）也要说，但不给扩座的建议", () => {
    const note = dayNoteOf(rec({ marketId: "storm", served: 20, lost: 20, lostPrice: 18, lostQueue: 0, lostWait: 2 }), 3);
    expect(note).toContain("台风外围");
    expect(note).toContain("冷清");
    expect(note).not.toContain("加座或加灶");
  });

  it("只管钱袋子的行情（猪肉起价）不进这句话 —— 它不解释人来不来", () => {
    expect(marketHintOf("porkUp", null)).toBeNull();
    expect(dayNoteOf(rec({ marketId: "porkUp", served: 20, lost: 20, lostQueue: 12, lostPrice: 0, lostWait: 8 }), 3)).toBe(
      "走了 20 位：12 位是门口站满了没进来。",
    );
  });

  it("一碗都没卖出去时不谈行情（那天什么都没发生，谈行情是转移话题）", () => {
    expect(dayNoteOf(rec({ marketId: "marketRush", served: 0, lost: 3 }), 1.5)).toBe(
      "一碗都没卖出去：先回去把味道调上去、把价降到街坊掏得出的数，再开门。",
    );
  });
});

describe("dayNoteOf：好日子里说清「为什么好」（批 GA′，解 P640）", () => {
  it("行情日 + 有端走：点名行情，并把端走的份数报出来", () => {
    expect(
      dayNoteOf(rec({ marketId: "marketRush", served: 48, lost: 6, lostQueue: 4, lostPrice: 0, lostWait: 2, takeaway: 7 }), 6.25),
    ).toBe("今天站住了：一碗毛利约 ¥6.3。今天赶圩日，打包带走 7 份 —— 这些不占座，桌子才翻得过来。");
  });

  it("行情日 + 没人端走（打包窗口没解锁）：只点名行情，不编数字", () => {
    expect(dayNoteOf(rec({ marketId: "marketRush", served: 48, lost: 6, lostQueue: 4, lostPrice: 0, lostWait: 2 }), 6.25)).toBe(
      "今天站住了：一碗毛利约 ¥6.3。今天赶圩日，坐满了一轮接一轮。",
    );
  });

  it("冷清的行情 + 好日子不硬塞正面话（−22% 那天不该夸生意）", () => {
    expect(dayNoteOf(rec({ marketId: "storm", served: 40, lost: 10, takeaway: 3 }), 6.25)).toBe(
      "今天站住了：一碗毛利约 ¥6.3，明天试试多卖几碗。",
    );
  });

  it("老存档（没有 marketId、没有 takeaway）逐字不变", () => {
    expect(dayNoteOf(rec({ served: 40, lost: 10 }), 6.25)).toBe("今天站住了：一碗毛利约 ¥6.3，明天试试多卖几碗。");
  });
});

describe("dayNoteOf：回礼那句（批 HA′，解 P653）", () => {
  it("有人回礼：句尾挂上名字、金额与他说的那句", () => {
    expect(
      dayNoteOf(rec({ served: 40, lost: 10, giftYuan: 160, giftWho: "student", giftLine: "呢袋花生我地自己炒的，你收住先。" }), 6.25),
    ).toBe(
      "今天站住了：一碗毛利约 ¥6.3，明天试试多卖几碗。 熟客「学生仔」回礼 ¥160：「呢袋花生我地自己炒的，你收住先。」",
    );
  });

  it("回礼但没有台词（老存档 / 池子取空）：只报钱，不编话", () => {
    expect(dayNoteOf(rec({ served: 40, lost: 10, giftYuan: 80 }), 6.25)).toBe(
      "今天站住了：一碗毛利约 ¥6.3，明天试试多卖几碗。 熟客「熟客」回礼 ¥80",
    );
  });

  it("回礼也照样接在行情那句后面（两件事不互相顶掉）", () => {
    expect(
      dayNoteOf(
        rec({ marketId: "marketRush", served: 48, lost: 6, lostQueue: 4, lostPrice: 0, lostWait: 2, takeaway: 7, giftYuan: 120, giftWho: "worker", giftLine: "得闲过嚟饮茶。" }),
        6.25,
      ),
    ).toBe(
      "今天站住了：一碗毛利约 ¥6.3。今天赶圩日，打包带走 7 份 —— 这些不占座，桌子才翻得过来。 熟客「工地大哥」回礼 ¥120：「得闲过嚟饮茶。」",
    );
  });

  it("没有回礼（giftYuan 缺省或 0）⇒ 与批 FA′ / GA′ 逐字相同", () => {
    const plain = "今天站住了：一碗毛利约 ¥6.3，明天试试多卖几碗。";
    expect(dayNoteOf(rec({ served: 40, lost: 10 }), 6.25)).toBe(plain);
    expect(dayNoteOf(rec({ served: 40, lost: 10, giftYuan: 0, giftWho: "student" }), 6.25)).toBe(plain);
  });
});

describe("marketHintOf：配对那条也要算进来", () => {
  it("气价上调本身不看客流，但它配的是赶圩日 —— 说赶圩", () => {
    const hint = marketHintOf("gasUp", "marketRush");
    expect(hint?.name).toBe("赶圩日");
    expect(hint?.attractPct).toBeGreaterThan(0);
  });

  it("两条都影响客流时取影响大的那条", () => {
    expect(marketHintOf("roadWork", "schoolOpen")?.name).toBe("开学");
    expect(marketHintOf("schoolOpen", "roadWork")?.name).toBe("开学");
  });

  it("两条都不影响客流 / 未知 id / 老存档 → 没有提示", () => {
    expect(marketHintOf("porkUp", "gasUp")).toBeNull();
    expect(marketHintOf("不存在的行情", null)).toBeNull();
    expect(marketHintOf(undefined, undefined)).toBeNull();
    expect(marketHintOf(null, null)).toBeNull();
  });
});
