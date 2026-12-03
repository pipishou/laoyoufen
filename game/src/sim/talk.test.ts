import { describe, expect, it } from "vitest";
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
  it("六种场面都在，每样至少二十一句长对白", () => {
    expect(TALK_TOTAL).toBe(6);
    const ids = TALKS.map((t) => t.id).sort();
    expect(ids).toEqual(["complain", "gift", "plain", "praise", "queue", "regular"]);
    // 批 N′：六种场面各十句；批 HA′（P655）：各十四句；批 JB′（P659）：`complain` 补到 23 句。
    // 批 KA′（P681）：其余五个池子也各补到 21 句 —— 抱怨有 23 张嘴，别的场面只有 14 句，
    // 玩家点十下就有八下在听抱怨。判据写下限而不是等号（邻批合法加句不该撞红）。
    for (const t of TALKS) expect(t.lines.length).toBeGreaterThanOrEqual(21);
    // 长对白：不能是一句口号，至少 12 个字（粤语短句也算一句）
    for (const t of TALKS) for (const line of t.lines) expect(line.length).toBeGreaterThanOrEqual(12);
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

  it("专属口吻登记的是池子里真有的句子（P679）", () => {
    const all = new Set(TALKS.flatMap((t) => t.lines));
    for (const [arch, lines] of Object.entries(VOICE_LINES)) {
      expect({ arch, enough: lines.length >= 2 }).toEqual({ arch, enough: true });
      for (const line of lines) expect({ arch, inPool: all.has(line) }).toEqual({ arch, inPool: true });
    }
  });

  it("工地大哥 / 学生仔真的说得出自己那句，但不是每次都只说那句（P679）", () => {
    const s = fresh();
    s.reputation = 1.0; // 口碑低 ⇒ 吃完会挑刺，专属句都在 complain 池
    const complain = new Set(talkById("complain")!.lines);
    for (const arch of ["worker", "student"] as const) {
      const mine = new Set(VOICE_LINES[arch]);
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
      expect(own).toBeLessThan(shared);
    }
    // 与身份无关的原型不会因为这条规则改口
    const plainArch = talkFor(s, cust({ id: 7, archetypeId: "office", waited: 9 })).text;
    expect(VOICE_LINES.office).toBeUndefined();
    expect(typeof plainArch).toBe("string");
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
