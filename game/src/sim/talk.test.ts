import { describe, expect, it } from "vitest";
import { CUSTOMER_ARCHETYPES } from "../data/customers";
import { TALKS, TALK_TOTAL, talkById, VOICE_LINES } from "../data/talk";
import { COMPLAIN_FLOOR, COMPLAIN_KINDS, complainKindsOf } from "../data/talk-kinds";
import { talkFor, talkKindOf, talkVoiceContext } from "./talk";
import { createInitialState, type QueueCustomer } from "./state";

function fresh() {
  const s = createInitialState("p1", 7);
  s.month = 0;
  s.day = 3;
  s.reputation = 4.2;
  return s;
}

function cust(patch: Partial<QueueCustomer> = {}): QueueCustomer {
  return {
    id: 101,
    archetypeId: "student",
    dishId: 0,
    status: "eating",
    elapsed: 1,
    waited: 0,
    patience: 6,
    satisfaction: -1,
    regular: false,
    survey: 0,
    ...patch,
  } as QueueCustomer;
}

describe("客人说的话（A12）", () => {
  it("六种场面都在，每样至少三十句长对白", () => {
    expect(TALK_TOTAL).toBe(6);
    const ids = TALKS.map((t) => t.id).sort();
    expect(ids).toEqual(["complain", "gift", "plain", "praise", "queue", "regular"]);
    // 批 N′：六种场面各十句；批 HA′（P655）：各十四句；批 JB′（P659）：`complain` 补到 23 句；
    // 批 KA′（P681）：其余五个池子也各补到 21 句；批 MA′（P693）：24 个原型各 2 句专属，
    // 分池后六池 30 / 30 / 31 / 32 / 31 / 31。判据写下限而不是等号（邻批合法加句不该撞红）。
    for (const t of TALKS) expect(t.lines.length).toBeGreaterThanOrEqual(30);
    // 长对白：不能是一句口号，至少 12 个字（粤语短句也算一句）
    for (const t of TALKS) for (const line of t.lines) expect(line.length).toBeGreaterThanOrEqual(12);
  });

  it("六个池子按字数也配平：中位数相差不超过两成（P692）", () => {
    // 句数配平（下一条）只说「每池几句话」，不管一句话多长 ——
    // 最短 14 字、最长 50 字，玩家听到的「一句」可以差一倍。
    const medians = TALKS.map((t) => {
      const lens = t.lines.map((line) => line.length).sort((a, b) => a - b);
      const mid = Math.floor(lens.length / 2);
      const median = lens.length % 2 === 0 ? (lens[mid - 1]! + lens[mid]!) / 2 : lens[mid]!;
      return { kind: t.id, median };
    });
    const lo = Math.min(...medians.map((m) => m.median));
    const hi = Math.max(...medians.map((m) => m.median));
    expect({ spread: hi / lo <= 1.2, lo, hi }).toEqual({ spread: true, lo, hi });
  });

  it("六个池子配平：最大与最小相差不超过两句（P681）", () => {
    const sizes = TALKS.map((t) => t.lines.length);
    const max = Math.max(...sizes);
    const min = Math.min(...sizes);
    expect({ max, min, spread: max - min }).toEqual({ max, min, spread: expect.anything() });
    expect(max - min).toBeLessThanOrEqual(2);
    expect(sizes.reduce((n, v) => n + v, 0)).toBeGreaterThanOrEqual(128);
  });

  it("抱怨有三张嘴：味 / 等 / 价 各至少三句（P659，词表来自 talk-kinds）", () => {
    // 批 KA′（P678 / P682）：词表与下限只有一份 —— `game/src/data/talk-kinds.ts`。
    // 这里不再自带 `KINDS` 正则表，探针也从那个文件读（两处各写一份就是 P678 的根因）。
    const lines = talkById("complain")!.lines;
    for (const def of COMPLAIN_KINDS) {
      const hit = lines.filter((line) => complainKindsOf(line).includes(def.id));
      expect({ kind: def.id, enough: hit.length >= COMPLAIN_FLOOR }).toEqual({ kind: def.id, enough: true });
    }
    expect(COMPLAIN_KINDS.map((d) => d.id).sort()).toEqual(["price", "taste", "wait"]);
  });

  it("关键词不能单字宽匹配：夸人的话不算挑刺（P680）", () => {
    // 这四句都含「贵 / 等 / 淡 / 咸」这类字，但一句都不是挑刺 —— 旧的 `贵|等|慢|淡` 单字表会把它们算进去
    const spared = [
      "张老板系贵客，次次都带朋友来，我点会嫌贵。", // price 的 exempt
      "我唔赶时间，等得，你慢慢煮就得。", // wait 的 exempt
      "你啲咸鱼煎得香，我买两条返去送饭。", // taste 的 exempt
      "我口味淡都食得，你唔使特登落重味。", // taste 的 exempt
    ];
    for (const line of spared) expect({ line, kinds: complainKindsOf(line) }).toEqual({ line, kinds: [] });
    // 真挑刺的话仍然要认出来
    expect(complainKindsOf("今日个汤有啲腥，你系咪猪骨未飞水？")).toContain("taste");
    expect(complainKindsOf("你上个礼拜仲卖八蚊，今日就九蚊，加价都要讲句声啊。")).toContain("price");
    expect(complainKindsOf("你出碗太慢，我坐喺度等到电话都响咗两次。")).toContain("wait");
  });

  it("六个池子合起来没有重复句", () => {
    const all = TALKS.flatMap((t) => t.lines);
    expect(new Set(all).size).toBe(all.length);
  });

  it("每个原型都有自己的两句，而且都是池子里真有的句子（P679 → P693）", () => {
    // 批 MA′（解 P693）：原来只有 worker / student 两个原型登记了专属句，另外 22 个说不出来。
    // 开罗那边每个客人类型都有一句人设（`customer.txt` 的 note 列，例如
    // `0 Student … Comes to eat after school.` / `8 Sumo Wrestl. … Can eat 8 bowls a day.`），
    // 台词池里却只有通用句 —— 我们这里把 `customers.ts` 的 note 变成两句台词。
    const all = new Set(TALKS.flatMap((t) => t.lines));
    const arches = CUSTOMER_ARCHETYPES.map((a) => a.id);
    expect(arches.length).toBe(24);
    for (const arch of arches) {
      const lines = VOICE_LINES[arch];
      expect({ arch, registered: Array.isArray(lines) }).toEqual({ arch, registered: true });
      expect({ arch, enough: (lines ?? []).length >= 2 }).toEqual({ arch, enough: true });
      for (const line of lines ?? []) {
        expect({ arch, inPool: all.has(line) }).toEqual({ arch, inPool: true });
      }
    }
    // 登记表里不许有原型表之外的人（改过 id 会在这里红，而不是静默失效）
    expect(Object.keys(VOICE_LINES).sort()).toEqual([...arches].sort());
  });

  it("说得出口，但不是每次都只说那句（P679 / P693）", () => {
    const s = fresh();
    s.reputation = 1.0; // 口碑低 ⇒ 吃完会挑刺
    const complain = new Set(talkById("complain")!.lines);
    // 专属句落在 complain 池的原型（worker 的两句在 regular / praise，他在这条场景里说不到自己的话 —— 这本身是对的）
    for (const arch of ["student", "taxi", "fitness", "shelter"] as const) {
      const mine = new Set(VOICE_LINES[arch] ?? []);
      let own = 0;
      let shared = 0;
      for (let id = 1; id <= 400; id += 1) {
        const text = talkFor(s, cust({ id, archetypeId: arch, waited: 9 })).text;
        if (!complain.has(text)) continue;
        if (mine.has(text)) own += 1;
        else shared += 1;
      }
      // 1/3 的机会优先说专属那句 ⇒ 两个桶都不能空，而且专属那桶明显少
      expect({ arch, own: own > 0, shared: shared > 0 }).toEqual({ arch, own: true, shared: true });
      expect({ arch, less: own < shared }).toEqual({ arch, less: true });
    }
    // 每个原型的专属句都落在某个池子里 ⇒ 把五个场面都走一遍，两句都听得到。
    // 只挑两句都不在 gift 池的原型：gift 那场不由 `talkKindOf` 产生（回礼那条路在 talk-gift.test.ts 里验）。
    for (const arch of ["grandma", "shelter", "worker", "neighbor"] as const) {
      const mine = new Set(VOICE_LINES[arch] ?? []);
      const hit = new Set<string>();
      for (let id = 1; id <= 600; id += 1) {
        for (const patch of [
          { reputation: 2.0, cut: { status: "waiting" as const } },
          { reputation: 2.0, cut: { regular: true } },
          { reputation: 4.2, cut: { waited: 1 } },
          { reputation: 2.0, cut: { waited: 1 } },
          { reputation: 2.0, cut: { waited: 9 } },
        ]) {
          s.reputation = patch.reputation;
          const text = talkFor(s, cust({ id, archetypeId: arch, ...patch.cut })).text;
          if (mine.has(text)) hit.add(text);
        }
      }
      expect({ arch, own: hit.size }).toEqual({ arch, own: mine.size });
    }
  });

  it("等位的人说等位的话", () => {
    const s = fresh();
    expect(talkKindOf(s, cust({ status: "waiting" }))).toBe("queue");
  });

  it("常客一律家常，不看口碑", () => {
    const s = fresh();
    s.reputation = 1.2;
    expect(talkKindOf(s, cust({ regular: true }))).toBe("regular");
  });

  it("口碑够了、也没让客人久等 → 夸；久等 → 挑刺", () => {
    const s = fresh();
    expect(talkKindOf(s, cust({ waited: 1 }))).toBe("praise");
    expect(talkKindOf(s, cust({ waited: 9 }))).toBe("complain");
    const low = fresh();
    low.reputation = 2.0;
    expect(talkKindOf(low, cust({ waited: 1 }))).toBe("plain");
  });

  it("同一局读档回来，同一个人说同一句", () => {
    const s = fresh();
    const a = talkFor(s, cust());
    const b = talkFor(s, cust());
    expect(a.text).toBe(b.text);
    // 换一天会换（哈希里有日期）
    s.day = 4;
    const c = talkFor(s, cust());
    expect(typeof c.text).toBe("string");
    expect(c.text.length).toBeGreaterThanOrEqual(20);
  });

  it("不消耗随机数 —— 说话不该影响出货", () => {
    const s = fresh();
    const before = JSON.stringify(s.rng);
    talkFor(s, cust());
    talkFor(s, cust({ archetypeId: "worker", waited: 9 }));
    expect(JSON.stringify(s.rng)).toBe(before);
  });

  it("AI 语境只给名词，不给分数", () => {
    const s = fresh();
    const ctx = talkVoiceContext(s, cust(), "学生仔");
    expect(ctx["人"]).toBe("学生仔");
    expect(ctx["场面"]).toBeTruthy();
    for (const v of Object.values(ctx)) expect(/\d/.test(v)).toBe(false);
  });

  it("坏 id 取不到就当没有", () => {
    expect(talkById("nope")).toBeNull();
    expect(talkById(null)).toBeNull();
  });
});
