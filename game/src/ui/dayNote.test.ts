import { describe, expect, it } from "vitest";
import { capacityOf } from "../sim/bottleneck";
import { openForBusiness } from "../sim/setup";
import { createInitialState, type DayRecord } from "../sim/state";
import { bookHintOf, dayNoteOf, marketHintOf, waitHintOf } from "./dayNote";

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

describe("dayNoteOf：门口站满时点出下一步扩建（批 NA′ 解 P722、批 OA′ 解 P723 / P724 / P725）", () => {
  // 批 OA′ 起 hint 多了三格：要不要段位、门槛几段、当日现金 —— 现金用来把「就能动工」
  // 换成「还差多少」（P724），段位用来在买到第 2 档之后继续点名后巷 / 二楼（P723）。
  // 批 OA2′ 又加两格：第几步 / 共几步（P727）—— 阶梯页四行，写「第 2/4 步」比「还剩两档」好懂。
  const hall = { name: "打通隔墙，多摆两张桌", costYuan: 12_000, seats: 2, stoves: 0, gradeFree: true, minGrade: 0, cashYuan: 30_000, step: 1, steps: 4 };
  const kitchen = { name: "后厨扩容，加一口灶", costYuan: 35_000, seats: 2, stoves: 1, gradeFree: true, minGrade: 0, cashYuan: 60_000, step: 2, steps: 4 };
  const backyard = { name: "后巷搭雨棚，多摆三张桌", costYuan: 60_000, seats: 3, stoves: 0, gradeFree: false, minGrade: 3, cashYuan: 90_000, step: 3, steps: 4 };

  it("队满为主 + 有免段位扩建：句尾给名字、价钱、能多几张桌、第几步（P727）", () => {
    expect(
      dayNoteOf(rec({ served: 20, lost: 20, lostQueue: 12, lostPrice: 0, lostWait: 8 }), 3, null, hall),
    ).toBe(
      "走了 20 位：12 位是门口站满了没进来。 店铺页的「打通隔墙，多摆两张桌」随时能买，¥12,000 就能动工 —— 座位 +2（第 1/4 步）。",
    );
  });

  it("带灶位的那档要把灶位也说出来，步数跟着走", () => {
    expect(dayNoteOf(rec({ served: 20, lost: 20, lostQueue: 12 }), 3, null, kitchen)).toBe(
      "走了 20 位：12 位是门口站满了没进来。 店铺页的「后厨扩容，加一口灶」随时能买，¥35,000 就能动工 —— 座位 +2、灶位 +1（第 2/4 步）。",
    );
  });

  it("钱不够时说还差多少，不说「就能动工」（P724）", () => {
    const short = { ...hall, cashYuan: 3_000 };
    const line = dayNoteOf(rec({ served: 20, lost: 20, lostQueue: 12 }), 3, null, short);
    expect(line).toBe(
      "走了 20 位：12 位是门口站满了没进来。 店铺页的「打通隔墙，多摆两张桌」随时能买，要 ¥12,000，还差 ¥9,000 —— 座位 +2（第 1/4 步）。",
    );
    expect(line).not.toContain("就能动工");
  });

  it("要段位的档在段位够了以后也点名（P723 / P725）", () => {
    expect(dayNoteOf(rec({ served: 20, lost: 20, lostQueue: 12 }), 3, null, backyard)).toBe(
      "走了 20 位：12 位是门口站满了没进来。 店铺页的「后巷搭雨棚，多摆三张桌」第 3 段解锁、你已经够段位，¥60,000 就能动工 —— 座位 +3（第 3/4 步）。",
    );
  });

  it("没有可买的档（已到顶 / 段位还不够）⇒ 与批 NA′ 之前逐字相同", () => {
    expect(dayNoteOf(rec({ served: 20, lost: 20, lostQueue: 12, lostPrice: 0, lostWait: 8 }), 3, null, null)).toBe(
      "走了 20 位：12 位是门口站满了没进来。",
    );
  });

  it("主因不是队满（看价牌 / 等不及）⇒ 不提扩建（那句会答错问题）", () => {
    expect(dayNoteOf(rec({ served: 20, lost: 20, lostQueue: 2, lostPrice: 15, lostWait: 3 }), 3, null, hall)).toBe(
      "走了 20 位：15 位是看价牌掉头的 —— 最便宜那款再低一块试试。",
    );
    expect(dayNoteOf(rec({ served: 20, lost: 20, lostQueue: 3, lostPrice: 2, lostWait: 15 }), 3, null, hall)).toBe(
      "走了 20 位：15 位是等不及 —— 出碗慢的时候，人站着就烦。",
    );
  });

  it("行情与扩建同时在场：先说行情、后说下一步（两件事都要说出来）", () => {
    expect(
      dayNoteOf(
        rec({ marketId: "marketRush", served: 20, lost: 20, lostQueue: 14, lostPrice: 0, lostWait: 6 }),
        3,
        marketHintOf("marketRush", null),
        hall,
      ),
    ).toBe(
      "走了 20 位：14 位是门口站满了没进来。 —— 今天赶圩日，来的人比平时多；想全接住得加座或加灶。 店铺页的「打通隔墙，多摆两张桌」随时能买，¥12,000 就能动工 —— 座位 +2（第 1/4 步）。",
    );
  });
});

/**
 * 批 OA2′（解 P730）：「等不及」那一支原来什么都不说。
 *
 * 但量尺说「加灶」是错的方向（216 天里 wait 当主因 0 天，灶一天能出 360 碗、2 座只坐得下 33 碗）——
 * 所以判据是**只有 `capacityGain().stove >= 1` 时才提灶**，否则说清「卡的不是灶」。
 */
describe("dayNoteOf：等不及那一支说什么（批 OA2′ 解 P730；批 MB3′ 按 P732 重写）", () => {
  const hall = { name: "打通隔墙，多摆两张桌", costYuan: 12_000, seats: 2, stoves: 0, gradeFree: true, minGrade: 0, cashYuan: 30_000, step: 1, steps: 4 };
  const waitRow = () => rec({ served: 20, lost: 20, lostQueue: 3, lostPrice: 2, lostWait: 15 });

  it("添一张凳真能多卖（默认小店）：说清卡的是座位，并照旧给出扩建下一步", () => {
    expect(
      dayNoteOf(waitRow(), 3, null, hall, { stoveCeil: 360, seatCeil: 33, seatGain: 6.3, demandBlocked: false }),
    ).toBe(
      "走了 20 位：15 位是等不及 —— 出碗慢的时候，人站着就烦。" +
        " 灶不是瓶颈 —— 加座比加灶管用（灶一天能出 360 碗，座位只坐得下 33 碗）。" +
        " 店铺页的「打通隔墙，多摆两张桌」随时能买，¥12,000 就能动工 —— 座位 +2（第 1/4 步）。",
    );
  });

  /**
   * P732 的量尺结论：`capacityGain().stove >= 1` 只在**座 24 + 总闸 400** 之后成立，
   * 而那时 `tight` 依旧是 `demand` —— 升灶多出来的碗一碗也卖不出去。
   * 所以这个分支**不再给「升猛火灶」这个动作**（给了就是让人花 ¥3,800 买 0 碗）。
   */
  it("添凳也不多卖（来客天花板压顶）：直说街上就这么多人，不劝任何人买东西", () => {
    const line = dayNoteOf(waitRow(), 3, null, hall, {
      stoveCeil: 360,
      seatCeil: 393,
      seatGain: 0,
      demandBlocked: true,
    });
    expect(line).toContain("灶和座位都不是瓶颈 —— 街上今晚就这么些人，添什么都不多卖。");
    expect(line).not.toContain("加座比加灶管用");
    expect(line).not.toContain("猛火灶");
    expect(line).not.toContain("店铺页的");
  });

  it("灶和座位都算不出增益、又不是天花板压顶 ⇒ 不给动作（宁可不说话）", () => {
    expect(
      dayNoteOf(waitRow(), 3, null, hall, { stoveCeil: 360, seatCeil: 393, seatGain: 0, demandBlocked: false }),
    ).toBe("走了 20 位：15 位是等不及 —— 出碗慢的时候，人站着就烦。");
  });

  it("没有读数（老存档 / 没传）⇒ 与批 FA′ 的原句逐字相同", () => {
    expect(dayNoteOf(waitRow(), 3, null, hall)).toBe("走了 20 位：15 位是等不及 —— 出碗慢的时候，人站着就烦。");
  });

  it("看价牌那支不受影响（两件事不互相顶掉）", () => {
    expect(
      dayNoteOf(rec({ served: 20, lost: 20, lostQueue: 2, lostPrice: 15, lostWait: 3 }), 3, null, hall, {
        stoveCeil: 60,
        seatCeil: 200,
        seatGain: 0,
        demandBlocked: true,
      }),
    ).toBe("走了 20 位：15 位是看价牌掉头的 —— 最便宜那款再低一块试试。");
  });

  /**
   * P730 那句「加座比加灶管用」的前提，钉在模型上而不是钉在我的印象里。
   *
   * 量尺（216 天）显示：2 座的小店灶一天能出 360 碗、座位只坐得下 33 碗 ——
   * 所以「等不及」时劝人加灶是骗钱。这条断言一旦红，说明产能口径被改了，
   * 那句话就要跟着重写（而不是把测试改绿）。
   */
  it("前提：2 座的小店灶不是那道闸（灶能出的碗至少是座位的 5 倍）", () => {
    const s = createInitialState("oa2-gate-premise", 1);
    expect(openForBusiness(s, "stall", "量尺店").ok).toBe(true);
    const cap = capacityOf(s);
    expect(cap.tight).toBe("seats");
    expect(cap.stove / cap.seats).toBeGreaterThanOrEqual(5);
  });
});

describe("marketHintOf：配对那条也要算进来", () => {  it("气价上调本身不看客流，但它配的是赶圩日 —— 说赶圩", () => {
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

/**
 * 批 MB23′（解 P933）：约好的账。
 *
 * 病根：后续事件只在到期那天的弹窗里露一次脸，弹窗一关就再也看不到「我约了谁、哪天来」。
 * 打烊单每天必看，这一行把队列摊开；口径是「明天以后」才列（今天到期的正在被处理）。
 */
describe("dayNoteOf：约好的账（批 MB23′，解 P933）", () => {
  // rec 默认 0 月 1 日 ⇒ dayIndex = 0；条目用绝对日写，和 state.events.queue 同口径
  const plain = "今天站住了：一碗毛利约 ¥6.3，明天试试多卖几碗。";
  const rows = (...pairs: [number, string][]) => pairs.map(([day, who]) => ({ day, who }));
  /** DayWaitHint 的必填四格照旧，只换 book（hud 传的就是这个对象） */
  const wait = (book: { day: number; who: string; fired?: boolean }[]) => ({ stoveCeil: 360, seatCeil: 33, seatGain: 6, demandBlocked: false, book });

  it("有约好时，打烊单多一行：日期（从 day − 今天算）+ 谁要来", () => {
    expect(dayNoteOf(rec({ served: 40, lost: 10 }), 6.25, null, null, wait(rows([2, "夜市开档"])))).toBe(
      plain + " 约好的账：后天（1 月 3 日）· 夜市开档。",
    );
  });

  it("队列空（或没有这个读数）⇒ 一行都不多（不留空壳）", () => {
    expect(dayNoteOf(rec({ served: 40, lost: 10 }), 6.25, null, null, wait([]))).toBe(plain);
    expect(dayNoteOf(rec({ served: 40, lost: 10 }), 6.25, null, null)).toBe(plain);
  });

  it("超过 3 条：全部列出，不再截断（批 MB24′，解 P953）", () => {
    const line = dayNoteOf(rec({ served: 40, lost: 10 }), 6.25, null, null, {
      ...wait(rows([5, "香料账来了"], [1, "老同学又来了"], [3, "夜市开档"], [9, "稿子发出来了"])),
    });
    expect(line).toBe(
      plain +
        " 约好的账：明天（1 月 2 日）· 老同学又来了、3 天后（1 月 4 日）· 夜市开档、5 天后（1 月 6 日）· 香料账来了、9 天后（1 月 10 日）· 稿子发出来了。",
    );
    expect(line).not.toContain("还有");
  });

  it("超过队列上限（12）才用「还有 N 条」兜底", () => {
    const many: [number, string][] = Array.from({ length: 13 }, (_, i) => [i + 1, `后续 ${i + 1}`]);
    const line = dayNoteOf(rec({ served: 40, lost: 10 }), 6.25, null, null, wait(rows(...many)));
    expect(line).toContain("后续 12");
    expect(line).not.toContain("后续 13");
    expect(line).toContain("还有 1 条");
  });

  it("已弹成当前事件的过期条目（pending 指着它）不列也不数", () => {
    const fired = [
      { day: 0, who: "夜市开档", fired: true },
      { day: -2, who: "稿子发出来了", fired: true },
    ];
    expect(dayNoteOf(rec({ served: 40, lost: 10 }), 6.25, null, null, wait(fired))).toBe(plain);
  });

  it("到期未处理（day ≤ 今天、又没弹）⇒ 单独一句：报条数 + 点名前两条（批 MB24′ 解 P955；批 MB25′ 解 P969）", () => {
    const line = dayNoteOf(rec({ served: 40, lost: 10 }), 6.25, null, null, wait(rows([0, "夜市开档"], [-2, "稿子发出来了"])));
    // 老口径留着：条数那句一个字没改（批 MB25′ 只是把名字接在冒号后面）
    expect(line).toContain("有 2 件约好的事已经到期，还没来");
    // 批 MB25′（解 P969）：两条都点名；谁先说按 day 升序（最久没来的排最前）
    expect(line).toBe(plain + " 有 2 件约好的事已经到期，还没来：稿子发出来了、夜市开档。");
    // 混着一条将来的：将来那条照常列；过期的只有 1 条 ⇒ 老句逐字不变（不点名、不写「等」）
    expect(dayNoteOf(rec({ served: 40, lost: 10 }), 6.25, null, null, wait(rows([0, "夜市开档"], [4, "香料账来了"])))).toBe(
      plain + " 约好的账：4 天后（1 月 5 日）· 香料账来了。 有 1 件约好的事已经到期，还没来。",
    );
  });

  it("跨月也按绝对日算（month=1 的 30 日约在两天后 ⇒ 后天，日期给 3 月 2 日）", () => {
    // dayIndex(1,30)=59；+2 = 61 ⇒ floor(61/30)=2 ⇒ 显示 3 月；61%30+1=2 日
    expect(
      dayNoteOf(rec({ month: 1, day: 30, served: 40, lost: 10 }), 6.25, null, null, wait(rows([61, "夜市开档"]))),
    ).toBe(plain + " 约好的账：后天（3 月 2 日）· 夜市开档。");
  });

  it("跨年也按绝对日算，并写出年份（12 月 30 日约在 5 天后 ⇒ 2 年 1 月 5 日；批 MB25′ 解 P970）", () => {
    // month 11 = 12 月；dayIndex(11,30)=359；+5 = 364 ⇒ 12 % 12 = 0 ⇒ 1 月；364%30+1=5
    // 年份：floor(364 / 360) = 1 ≠ floor(359 / 360) = 0 ⇒ 写「年序号 + 1」= 2 年（与抬头「第 N 年」同源）
    const line = dayNoteOf(rec({ month: 11, day: 30, served: 40, lost: 10 }), 6.25, null, null, wait(rows([364, "夜市开档"])));
    expect(line).toContain("5 天后");
    expect(line).toBe(plain + " 约好的账：5 天后（2 年 1 月 5 日）· 夜市开档。");
  });

  it("bookHintOf：从 state.events.queue 取标题；未知 id 退回 note", () => {
    const s = createInitialState("mb23c", 1);
    s.events.queue.push({ day: 3, id: "fu_night_crowd" }, { day: 4, id: "不存在的后续", note: "他说过几天来" });
    expect(bookHintOf(s)).toEqual([
      { day: 3, who: "夜市开档" },
      { day: 4, who: "他说过几天来" },
    ]);
  });

  it("bookHintOf：pending 指着的那条标 fired；没弹时不多写字段（老断言不变）", () => {
    const s = createInitialState("mb24c", 1);
    s.events.queue.push({ day: 3, id: "fu_night_crowd" });
    expect(bookHintOf(s)).toEqual([{ day: 3, who: "夜市开档" }]);
    s.events.pending = { id: "fu_night_crowd", absDay: 0 };
    expect(bookHintOf(s)).toEqual([{ day: 3, who: "夜市开档", fired: true }]);
  });

  it("waitHintOf 把队列带上：hud 的调用点一个字不改也能到打烊单", () => {
    const s = createInitialState("mb23c", 1);
    s.events.queue.push({ day: 6, id: "fu_spice_bill" });
    expect(waitHintOf(s).book).toEqual([{ day: 6, who: "香料账来了" }]);
  });
});

/**
 * 批 MB24′（解 P960）：让位也要落在当天这张单上。
 *
 * 病根：让位只写进 state.events.log（账本页里能看到），不翻账本就不知道
 * 「今天约好的后续把剧本那一幕挤掉了」。判据三条：当天有、次日没有、没让位没有。
 */
describe("dayNoteOf：让位写到当天单上（批 MB24′，解 P960）", () => {
  const plain = "今天站住了：一碗毛利约 ¥6.3，明天试试多卖几碗。";
  // rec 默认 0 月 1 日 ⇒ today = 0
  const wait = (yieldDays: number[]) => ({ stoveCeil: 360, seatCeil: 33, seatGain: 6, demandBlocked: false, yieldDays });

  it("当天让位过 ⇒ 有一句；次日不再有；没让位 ⇒ 没有", () => {
    expect(dayNoteOf(rec({ served: 40, lost: 10 }), 6.25, null, null, wait([0]))).toBe(
      plain + " 今天让掉了一件事（街上的人散了）。",
    );
    expect(dayNoteOf(rec({ served: 40, lost: 10 }), 6.25, null, null, wait([-1]))).toBe(plain);
    expect(dayNoteOf(rec({ served: 40, lost: 10 }), 6.25, null, null, wait([]))).toBe(plain);
  });

  it("waitHintOf 只从 state.events.log 里挑 result 含「让位」的日子", () => {
    const s = createInitialState("mb24c", 1);
    s.events.log.unshift(
      { day: 7, title: "让位", result: "今天剧本幕《有人来》让位给后续《夜市开档》" },
      { day: 8, title: "没理会", result: "没理会，街上的人散了" },
    );
    expect(waitHintOf(s).yieldDays).toEqual([7]);
  });
});
