import { describe, expect, it } from "vitest";
import { TALKS, talkById, VOICE_LINES } from "../data/talk";
import { giftTalkOf, talkFor } from "./talk";
import { createInitialState, type QueueCustomer } from "./state";

/**
 * 批 HA′（解 P653）：`gift` 那十句台词从批 N′ 落地起一次都没被取到过。
 *
 * 这一组测试守两件事：
 * 1. 回礼那句**真的来自 gift 池**，且确定性（不消耗 rng）；
 * 2. **一百八十五句一句都不是死代码** —— 每个场面的每一句都能被某个玩家在某一天取到。
 *    第 2 条是这批最关键的判据：P653 的病根不是「没写台词」，是「写了没人取」。
 */

function fresh(pid = "p1"): ReturnType<typeof createInitialState> {
  const s = createInitialState(pid, 7);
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

describe("回礼那句（P653）", () => {
  it("取的是 gift 池里的句子", () => {
    const s = fresh();
    const gift = talkById("gift")!;
    const text = giftTalkOf(s, cust({ regular: true }));
    expect(gift.lines).toContain(text);
  });

  it("同一局同一人同一句，且不消耗随机数", () => {
    const s = fresh();
    const before = JSON.stringify(s.rng);
    const a = giftTalkOf(s, cust({ regular: true }));
    const b = giftTalkOf(s, cust({ regular: true }));
    expect(a).toBe(b);
    expect(JSON.stringify(s.rng)).toBe(before);
  });

  it("盐不同 ⇒ 回礼那句不必跟他点开时那句一样", () => {
    // 不保证 100% 不同（池子只有十四句），但换一天就该换句；
    // 这里只钉「两个函数不是同一个取法」——同一人同一天，若两句恒等则说明盐没生效。
    const s = fresh();
    const c = cust({ regular: true });
    const opened = talkFor(s, c).text;
    const gift = giftTalkOf(s, c);
    expect(typeof opened).toBe("string");
    expect(typeof gift).toBe("string");
    // 盐生效的硬证据：把日期推到能取到不同句子的那些天里，至少有一天不同
    let differs = 0;
    for (let d = 1; d <= 20; d += 1) {
      s.day = d;
      if (giftTalkOf(s, c) !== talkFor(s, c).text) differs += 1;
    }
    expect(differs).toBeGreaterThan(0);
  });

  it("回礼那句也走专属桶 —— 两场话用同一条规则（P694）", () => {
    // 批 MA′（解 P694）：`talkFor` 与 `giftTalkOf` 现在都调 `voicePickOf`，
    // 于是「这位客人在 gift 池有没有自己的那句」和「他说不说得出来」是同一套判断。
    // 这里挑三个在 gift 池登记过专属句的原型（office / auntie / couple）。
    const giftLines = new Set(talkById("gift")!.lines);
    for (const arch of ["office", "auntie", "couple"] as const) {
      const mine = new Set(VOICE_LINES[arch] ?? []);
      expect(mine.size).toBeGreaterThanOrEqual(2);
      let own = 0;
      let shared = 0;
      for (let p = 0; p < 400; p += 1) {
        const st = createInitialState(`giftvoice-${p}`, 1);
        st.month = p % 12;
        st.day = (p % 28) + 1;
        const text = giftTalkOf(st, cust({ id: 100 + (p % 17), archetypeId: arch, regular: true }));
        expect(giftLines.has(text)).toBe(true);
        if (mine.has(text)) own += 1;
        else shared += 1;
      }
      // 1/3 优先说专属那句 ⇒ 两个桶都非空，且专属那桶更少（不是每次都只说那句）
      expect({ arch, own: own > 0, shared: shared > 0 }).toEqual({ arch, own: true, shared: true });
      expect({ arch, less: own < shared }).toEqual({ arch, less: true });
    }
  });

  it("一百八十五句全部可达 —— 没有一句是死代码", () => {
    const seen = new Map<string, Set<string>>();
    for (const t of TALKS) seen.set(t.id, new Set<string>());
    const giftSeen = seen.get("gift")!;
    const talkSeen = new Map<string, Set<string>>();
    for (const t of TALKS) if (t.id !== "gift") talkSeen.set(t.id, new Set<string>());

    // 200 个玩家 × 40 天 × 8 位客人，够把每个池子都铺满
    for (let p = 0; p < 200; p += 1) {
      const st = createInitialState(`cover-${p}`, 1);
      for (let d = 1; d <= 40; d += 1) {
        st.day = d;
        for (let k = 0; k < 8; k += 1) {
          const c = cust({ id: 100 + k, archetypeId: ["student", "worker", "auntie", "driver"][k % 4]! });
          giftSeen.add(giftTalkOf(st, c));
          // 排队 / 常客 / 夸 / 挑刺 / 平铺 五种场面各取一次，覆盖非 gift 的池子
          talkSeen.get("queue")!.add(talkFor(st, cust({ ...c, status: "waiting" })).text);
          talkSeen.get("regular")!.add(talkFor(st, cust({ ...c, regular: true })).text);
          st.reputation = 4.2;
          talkSeen.get("praise")!.add(talkFor(st, cust({ ...c, waited: 1 })).text);
          talkSeen.get("complain")!.add(talkFor(st, cust({ ...c, waited: 9 })).text);
          st.reputation = 2.0;
          talkSeen.get("plain")!.add(talkFor(st, cust({ ...c, waited: 1 })).text);
        }
      }
    }

    for (const t of TALKS) {
      const got = t.id === "gift" ? giftSeen : talkSeen.get(t.id)!;
      const missed = t.lines.filter((line) => !got.has(line));
      expect({ kind: t.id, missed }).toEqual({ kind: t.id, missed: [] });
    }
  });
});
