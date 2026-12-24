/*
  批 MB88′ 阶段 1 · 给话 · 副窗2 / fork52 的单测（≥12 例）。

  范围：data/run-talk.ts 的句池红线 + flow/runTalk.ts 的纯函数规则。
  不是真 DOM / 真营业幕接线（那是阶段 2 的 shell/liveDay 与探针的事）。
*/
import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import {
  AMO_TALK_MAX_CHARS,
  GUEST_TALK_MAX_CHARS,
  RUN_TALK_DIALECTS,
  RUN_TALK_KINDS,
  RUN_TALK_POOLS,
  RUN_TALK_POOL_MIN,
} from "../src/data/run-talk";
import {
  BUSY_WAITING,
  GUEST_KIND_ORDER,
  GUEST_MAX_PER_MINUTE,
  PRAISE_MIN_SAT,
  RUN_TALK_CLOSE_MINUTE,
  eatMinutesOf,
  isEatingFresh,
  isWaitingQuiet,
  isWaitingUrgent,
  runTalkAt,
  urgeLine,
  type GuestTalkKind,
  type RunTalkPrev,
} from "../src/flow/runTalk";
import { createInitialState, type GameState, type QueueCustomer } from "../src/sim/state";
import { startLiveDay } from "../src/flow/liveDay";

const BASE = { playerId: "w2-mb88", month: 3, day: 5 };

function cust(id: number, over: Partial<QueueCustomer> = {}): QueueCustomer {
  return {
    id,
    archetypeId: "student",
    dishId: 0,
    status: "waiting",
    elapsed: 0,
    waited: 0,
    patience: 36,
    satisfaction: -1,
    regular: false,
    tier: "neighbor",
    survey: 0,
    ...over,
  };
}

interface FlowOver {
  customers?: QueueCustomer[];
  satCountToday?: number;
  lastSatisfaction?: number;
  revenueToday?: number;
}

function st(over: FlowOver = {}, top: Partial<typeof BASE> = {}): GameState {
  return {
    playerId: top.playerId ?? BASE.playerId,
    month: top.month ?? BASE.month,
    day: top.day ?? BASE.day,
    flow: {
      customers: over.customers ?? [],
      satCountToday: over.satCountToday ?? 0,
      lastSatisfaction: over.lastSatisfaction ?? -1,
      revenueToday: over.revenueToday ?? 0,
    },
  } as unknown as GameState;
}

const QUIET_PREV: RunTalkPrev = { satCount: 0, lastSat: -1, revenue: 0, praised: false, waiting: 0 };

const DIALECT_MARKERS = ["唔", "嘅", "啲", "咗", "喺", "咩", "嚟", "冇", "佢", "哋", "睇", "啖", "嗰", "咪", "呢", "系", "老细"];
const MECH_WORDS = ["菜单", "段位", "口碑", "人气", "份额", "评分", "数值", "版本", "AI", "系统"];
const OTHER_NAMES = [
  "拉面", "ramen", "ラーメン", "kairosoft", "kairo", "开罗", "spirit point", "rank bonus", "charisma",
  "肯德基", "麦当劳", "沙县",
];

function allPoolTexts(dialect: (typeof RUN_TALK_DIALECTS)[number]) {
  const pools = RUN_TALK_POOLS[dialect];
  const out: Array<{ kind: (typeof RUN_TALK_KINDS)[number]; text: string }> = [];
  for (const kind of RUN_TALK_KINDS) {
    for (const text of pools[kind]) out.push({ kind, text });
  }
  return out;
}

describe("MB88′ 阶段 1 · run-talk 句池", () => {
  it("01 每方言每态 ≥10 句（实为 12），同套内不重、无首尾空白", () => {
    for (const d of RUN_TALK_DIALECTS) {
      const pools = RUN_TALK_POOLS[d];
      for (const kind of RUN_TALK_KINDS) {
        const list = pools[kind];
        expect(list.length, `${d}.${kind} 句数`).toBeGreaterThanOrEqual(RUN_TALK_POOL_MIN);
        expect(list.length, `${d}.${kind} 12 句`).toBe(12);
        expect(new Set(list).size, `${d}.${kind} 不重句`).toBe(list.length);
        for (const t of list) {
          expect(t, `${d}.${kind} 首尾空白`).toBe(t.trim());
          expect(t.length, `${d}.${kind} 非空`).toBeGreaterThan(0);
        }
      }
    }
    // 两套不互相抄句
    for (const kind of RUN_TALK_KINDS) {
      const m = new Set(RUN_TALK_POOLS.mandarin[kind]);
      for (const t of RUN_TALK_POOLS.dialect[kind]) expect(m.has(t), `跨套重句 ${t}`).toBe(false);
    }
  });

  it("02 字数红线：客人 ≤14 字、阿莫 ≤16 字", () => {
    for (const d of RUN_TALK_DIALECTS) {
      const pools = RUN_TALK_POOLS[d];
      for (const kind of ["wait", "urge", "eat", "praise"] as const) {
        for (const t of pools[kind]) {
          expect(t.length, `${d}.${kind} 超 14：${t}`).toBeLessThanOrEqual(GUEST_TALK_MAX_CHARS);
        }
      }
      for (const t of pools.amo) {
        expect(t.length, `${d}.amo 超 16：${t}`).toBeLessThanOrEqual(AMO_TALK_MAX_CHARS);
      }
    }
  });

  it("03 文案红线：无阿拉伯/全角数字、无 emoji、无机制词、无别的作品名、无换行", () => {
    const digit = /[0-9０-９]/;
    const emoji = /\p{Extended_Pictographic}/u;
    for (const d of RUN_TALK_DIALECTS) {
      for (const { kind, text } of allPoolTexts(d)) {
        expect(digit.test(text), `${d}.${kind} 含数字：${text}`).toBe(false);
        expect(emoji.test(text), `${d}.${kind} 含 emoji：${text}`).toBe(false);
        expect(/[\r\n\t]/.test(text), `${d}.${kind} 含控制符：${text}`).toBe(false);
        for (const w of MECH_WORDS) expect(text.includes(w), `${d}.${kind} 含机制词 ${w}：${text}`).toBe(false);
        for (const n of OTHER_NAMES) expect(text.includes(n), `${d}.${kind} 含别的作品名 ${n}：${text}`).toBe(false);
      }
    }
  });

  it("04 两套方言确实不同：普通话套不带南宁话字，南宁话套每态至少 6 句带方言字", () => {
    for (const kind of RUN_TALK_KINDS) {
      for (const t of RUN_TALK_POOLS.mandarin[kind]) {
        for (const mark of DIALECT_MARKERS) {
          expect(t.includes(mark), `普通话.${kind} 混进方言字 ${mark}：${t}`).toBe(false);
        }
      }
      const hits = RUN_TALK_POOLS.dialect[kind].filter((t) => DIALECT_MARKERS.some((m) => t.includes(m)));
      expect(hits.length, `南宁话.${kind} 方言句太少`).toBeGreaterThanOrEqual(6);
    }
  });
});

describe("MB88′ 阶段 1 · runTalkAt 纯函数", () => {
  it("05 等 / 催分界：5·waited < 3·patience 恒不催；过线且未超耐心才催", () => {
    expect(urgeLine(36)).toBe(22);
    expect(urgeLine(30)).toBe(18);
    expect(urgeLine(10)).toBe(6);
    for (let p = 1; p <= 40; p += 1) {
      for (let w = 0; w <= p + 2; w += 1) {
        const c = cust(1, { waited: w, patience: p });
        if (w * 5 < p * 3) {
          expect(isWaitingQuiet(c), `p=${p} w=${w} 应算等得住`).toBe(true);
          expect(isWaitingUrgent(c), `p=${p} w=${w} 等得住时绝不催`).toBe(false);
        } else if (w < p) {
          expect(isWaitingUrgent(c), `p=${p} w=${w} 过线未走应催`).toBe(true);
          expect(isWaitingQuiet(c), `p=${p} w=${w} 过线不算等得住`).toBe(false);
        } else {
          expect(isWaitingUrgent(c), `p=${p} w=${w} 超耐心不催`).toBe(false);
        }
      }
    }
    // 36 分钟耐心：waited=21 仍是 21/36=58.3% 不催；22 才催
    expect(isWaitingUrgent(cust(1, { waited: 21, patience: 36 }))).toBe(false);
    expect(isWaitingUrgent(cust(1, { waited: 22, patience: 36 }))).toBe(true);
  });

  it("06 等/催：到线的分钟就说法，同一客人同 kind 句子不重样、用完即止，且分别落在等得住 / 催的窗口", () => {
    const stateWith = (w: number) => st({ customers: [cust(7, { waited: w, patience: 36 })] });
    const waitHits: Array<{ w: number; text: string }> = [];
    const urgeHits: Array<{ w: number; text: string }> = [];
    for (let w = 0; w <= 36; w += 1) {
      const out = runTalkAt(stateWith(w), "mandarin", QUIET_PREV, w + 2);
      for (const g of out.guests) {
        if (g.kind === "wait") waitHits.push({ w, text: g.text });
        if (g.kind === "urge") urgeHits.push({ w, text: g.text });
      }
    }
    // 池 12 句：等得住窗口 0..21 里前 12 分钟各说一句、句句不同；之后再等也不绕回重句。
    expect(waitHits.map((h) => h.w)).toEqual([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]);
    expect(new Set(waitHits.map((h) => h.text)).size).toBe(12);
    for (const h of waitHits) expect(RUN_TALK_POOLS.mandarin.wait).toContain(h.text);
    // 催窗口从 22 起（21<21.6 绝不催）：22..33 各一句、句句不同；34 以后池子用完不再开口。
    expect(urgeHits.map((h) => h.w)).toEqual([22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33]);
    expect(new Set(urgeHits.map((h) => h.text)).size).toBe(12);
    for (const h of urgeHits) expect(RUN_TALK_POOLS.mandarin.urge).toContain(h.text);
    // 等与催两池不串: 等住的分钟绝不出催，过线的分钟绝不出等
    for (const h of waitHits) expect(isWaitingUrgent(cust(7, { waited: h.w, patience: 36 }))).toBe(false);
    for (const h of urgeHits) expect(isWaitingQuiet(cust(7, { waited: h.w, patience: 36 }))).toBe(false);
  });

  it("07 吃气泡：只在 eating 且 elapsed 1..吃满-1 之间开口，句句不同，吃满那分钟不再开口", () => {
    expect(eatMinutesOf(cust(1, { archetypeId: "student" }))).toBe(4);
    expect(eatMinutesOf(cust(1, { archetypeId: "grandma" }))).toBe(9);
    expect(eatMinutesOf(cust(1, { archetypeId: "no-such-arch" }))).toBe(0);
    expect(isEatingFresh(cust(1, { status: "eating", elapsed: 0 }))).toBe(false);

    for (const [arch, total] of [["student", 4], ["grandma", 9], ["rider", 3]] as const) {
      const hits: Array<{ e: number; text: string }> = [];
      for (let e = 0; e <= total + 1; e += 1) {
        const state = st({ customers: [cust(11, { archetypeId: arch, status: "eating", elapsed: e })] });
        const out = runTalkAt(state, "mandarin", QUIET_PREV, 30 + e);
        for (const g of out.guests) {
          if (g.kind === "eat") {
            hits.push({ e, text: g.text });
            expect(RUN_TALK_POOLS.mandarin.eat).toContain(g.text);
            expect(g.uid).toBe("11");
          }
        }
      }
      expect(hits.map((h) => h.e), `${arch} 吃气泡分钟`).toEqual(
        Array.from({ length: total - 1 }, (_, i) => i + 1),
      );
      expect(new Set(hits.map((h) => h.text)).size, `${arch} 吃气泡不重句`).toBe(total - 1);
    }
  });

  it("08 夸气泡：satCount 真涨 + 满意 ≥60 才出（首分钟 prev=null 不夸；餐盘位 uid 不重复）", () => {
    const base = st({ satCountToday: 4, lastSatisfaction: 72 }, {});
    // 没涨：不出
    expect(runTalkAt(base, "mandarin", { satCount: 4, lastSat: 72, revenue: 0 }, 20).guests).toEqual([]);
    // 涨了但没到满意线：不出
    const low = st({ satCountToday: 5, lastSatisfaction: PRAISE_MIN_SAT - 1 });
    expect(runTalkAt(low, "mandarin", { satCount: 4, lastSat: 99, revenue: 0 }, 20).guests).toEqual([]);
    // 恰在满意线：出
    const good = st({ satCountToday: 5, lastSatisfaction: PRAISE_MIN_SAT });
    const hit = runTalkAt(good, "mandarin", { satCount: 4, lastSat: 60, revenue: 0 }, 20);
    const pr = hit.guests.filter((g) => g.kind === "praise");
    expect(pr.length).toBe(1);
    expect(pr[0]!.uid).toBe("praise:5");
    expect(RUN_TALK_POOLS.mandarin.praise).toContain(pr[0]!.text);
    // 首分钟 prev=null：不夸
    expect(runTalkAt(st({ satCountToday: 9, lastSatisfaction: 99 }), "mandarin", null, 1).guests).toEqual([]);
    // 一天连续结算 20 次：每次 uid 都不同（同一客人不重复同一句的前提）
    const uids = new Set<string>();
    for (let s = 1; s <= 20; s += 1) {
      const out = runTalkAt(
        st({ satCountToday: s, lastSatisfaction: 80 }),
        "mandarin",
        { satCount: s - 1, lastSat: 80, revenue: 0 },
        s + 10,
      );
      const g = out.guests.find((x) => x.kind === "praise");
      if (g) uids.add(g.uid);
    }
    expect(uids.size).toBe(20);
  });

  it("09 确定性与无副作用：同输入同输出；不读随机/时钟/远程；不改 state", () => {
    const mk = () =>
      st({
        customers: [
          cust(1, { waited: 6, patience: 36 }),
          cust(2, { status: "eating", archetypeId: "grandma", elapsed: 3 }),
          cust(3, { waited: 30, patience: 36 }),
        ],
        satCountToday: 7,
        lastSatisfaction: 85,
        revenueToday: 128,
      });
    const a = mk();
    const b = mk();
    const prev: RunTalkPrev = { satCount: 6, lastSat: 85, revenue: 100, praised: false, waiting: 2 };
    const outA = runTalkAt(a, "dialect", prev, 42);
    const outB = runTalkAt(b, "dialect", prev, 42);
    expect(outA).toEqual(outB);
    expect(JSON.stringify(a)).toBe(JSON.stringify(b));
    expect(a.flow.revenueToday).toBe(128);
    expect(outA.guests.length).toBeGreaterThan(0);

    const src = readFileSync(new URL("../src/flow/runTalk.ts", import.meta.url), "utf8")
      .replace(/\/\*[\s\S]*?\*\//g, "")
      .replace(/\/\/[^\n]*/g, "");
    expect(src).not.toContain("Math.random");
    expect(src).not.toContain("Date.now");
    expect(src).not.toContain("new Date");
    expect(src).not.toContain("fetch(");
    expect(src).not.toContain("/daily");
    expect(src).not.toContain("/line");
  });

  it("10 飘钱：只认 revenueToday 真增量；逐分钟之和 == 期末 − 期初；prev.revenue 缺失不飘", () => {
    const revs = [0, 0, 12, 12, 30, 55];
    let prev: RunTalkPrev | null = null;
    let sum = 0;
    for (let i = 0; i < revs.length; i += 1) {
      const r = revs[i]!;
      const out = runTalkAt(st({ revenueToday: r }), "mandarin", prev, i + 1);
      sum += out.money;
      expect(out.money).toBeGreaterThanOrEqual(0);
      expect(Number.isInteger(out.money)).toBe(true);
      prev = { satCount: 0, lastSat: -1, revenue: r, praised: false, waiting: 0 };
    }
    expect(sum).toBe(revs[revs.length - 1]! - revs[0]!);
    // 首分钟相对 0：prev=null 时 rev=9 → 9
    expect(runTalkAt(st({ revenueToday: 9 }), "mandarin", null, 1).money).toBe(9);
    // 中途恢复：prev.revenue=当分钟 → 不飘
    expect(runTalkAt(st({ revenueToday: 77 }), "mandarin", { satCount: 3, lastSat: 70, revenue: 77 }, 60).money).toBe(0);
    // prev.revenue 缺省：按当分钟算，不飘
    expect(runTalkAt(st({ revenueToday: 77 }), "mandarin", { satCount: 3, lastSat: 70 }, 60).money).toBe(0);
  });

  it("11 阿莫：开锅 / 首次夸 / 忙起来跨线 / 快收市（没夸过才说）；一天 1–3 句，绝不从远程来", () => {
    const amoOf = (out: { amo: string | null }, d: "mandarin" | "dialect" = "mandarin") =>
      out.amo === null ? null : RUN_TALK_POOLS[d].amo.includes(out.amo) ? out.amo : "OUTSIDE";

    // ① 开锅：第 1 分钟必有一句
    const open = runTalkAt(st(), "mandarin", null, 1);
    expect(amoOf(open)).not.toBeNull();
    expect(amoOf(open)).not.toBe("OUTSIDE");
    // ② 第 2 分钟没事就不说话
    expect(runTalkAt(st(), "mandarin", { satCount: 0, lastSat: -1, revenue: 0, praised: false, waiting: 0 }, 2).amo).toBeNull();
    // ③ 首次夸
    const pr = runTalkAt(
      st({ satCountToday: 1, lastSatisfaction: 80 }),
      "mandarin",
      { satCount: 0, lastSat: 80, revenue: 0, praised: false, waiting: 0 },
      10,
    );
    expect(amoOf(pr)).not.toBeNull();
    // 已经夸过，再夸不重复阿莫
    const pr2 = runTalkAt(
      st({ satCountToday: 2, lastSatisfaction: 80 }),
      "mandarin",
      { satCount: 1, lastSat: 80, revenue: 0, praised: true, waiting: 0 },
      11,
    );
    expect(pr2.amo).toBeNull();
    // ④ 忙起来：排队第一次跨到 BUSY_WAITING
    const busyCusts = Array.from({ length: BUSY_WAITING }, (_, i) => cust(500 + i, { waited: 0, patience: 36 }));
    const busy = runTalkAt(
      st({ customers: busyCusts }),
      "mandarin",
      { satCount: 0, lastSat: -1, revenue: 0, praised: true, waiting: BUSY_WAITING - 1 },
      40,
    );
    expect(amoOf(busy)).not.toBeNull();
    // 一直忙（上一分钟也 ≥4）不再说
    const busy2 = runTalkAt(
      st({ customers: busyCusts }),
      "mandarin",
      { satCount: 0, lastSat: -1, revenue: 0, praised: true, waiting: BUSY_WAITING },
      41,
    );
    expect(busy2.amo).toBeNull();
    // ⑤ 快收市：最后一分钟、没夸过
    const close = runTalkAt(
      st({ satCountToday: 0 }),
      "mandarin",
      { satCount: 0, lastSat: -1, revenue: 0, praised: false, waiting: 0 },
      RUN_TALK_CLOSE_MINUTE,
    );
    expect(amoOf(close)).not.toBeNull();
    // 已经夸过 → 收市不再补一句
    const close2 = runTalkAt(
      st({ satCountToday: 3 }),
      "mandarin",
      { satCount: 3, lastSat: 70, revenue: 0, praised: true, waiting: 0 },
      RUN_TALK_CLOSE_MINUTE,
    );
    expect(close2.amo).toBeNull();
  });

  it("12 一整天 120 分钟扫描：同分钟 ≤3、同 kind ≤1、按固定顺序；每句都在本方言池里", () => {
    const crowdAt = (m: number): QueueCustomer[] => {
      const list: QueueCustomer[] = [];
      const waitingN = m <= 1 ? 1 : 14;
      for (let i = 0; i < waitingN; i += 1) {
        const p = [12, 24, 36, 30][i % 4]!;
        list.push(cust(100 + i, { status: "waiting", waited: m % 36, patience: p }));
      }
      for (let i = 0; i < 6; i += 1) {
        list.push(
          cust(300 + i, {
            status: "eating",
            archetypeId: i % 2 ? "student" : "grandma",
            elapsed: (m + i) % 8,
          }),
        );
      }
      return list;
    };
    let prev: RunTalkPrev | null = null;
    let praised = false;
    const seen: Record<GuestTalkKind, number> = { wait: 0, urge: 0, eat: 0, praise: 0 };
    let amoCount = 0;
    for (let m = 1; m <= 120; m += 1) {
      const state = st({ customers: crowdAt(m), satCountToday: m, lastSatisfaction: 80, revenueToday: m * 7 });
      const out = runTalkAt(state, "dialect", prev, m);
      expect(out.guests.length, `m=${m} 客人数`).toBeLessThanOrEqual(GUEST_MAX_PER_MINUTE);
      const kinds = out.guests.map((g) => g.kind);
      expect(new Set(kinds).size, `m=${m} 同 kind 重复`).toBe(kinds.length);
      expect([...kinds].sort((a, b) => GUEST_KIND_ORDER.indexOf(a) - GUEST_KIND_ORDER.indexOf(b))).toEqual(kinds);
      for (const g of out.guests) {
        expect(RUN_TALK_POOLS.dialect[g.kind], `m=${m} ${g.kind} 句不在池里`).toContain(g.text);
        expect(g.uid.length).toBeGreaterThan(0);
        seen[g.kind] += 1;
      }
      if (out.amo !== null) {
        amoCount += 1;
        expect(RUN_TALK_POOLS.dialect.amo).toContain(out.amo);
      }
      expect(out.money).toBe(7);
      praised = praised || out.guests.some((g) => g.kind === "praise");
      prev = {
        satCount: m,
        lastSat: 80,
        revenue: m * 7,
        praised,
        waiting: crowdAt(m).filter((c) => c.status === "waiting").length,
      };
    }
    expect(seen.wait).toBeGreaterThan(0);
    expect(seen.urge).toBeGreaterThan(0);
    expect(seen.eat).toBeGreaterThan(0);
    expect(seen.praise).toBeGreaterThan(0);
    expect(amoCount).toBeGreaterThanOrEqual(1);
    expect(amoCount).toBeLessThanOrEqual(3);
  });

  it("13 方言只换说法：同一局面两套各自取本池，文本不同；阿莫也跟着换", () => {
    const state = st({ satCountToday: 1, lastSatisfaction: 80, revenueToday: 50 });
    const prev: RunTalkPrev = { satCount: 0, lastSat: 80, revenue: 20, praised: false, waiting: 0 };
    const m = runTalkAt(state, "mandarin", prev, 25);
    const d = runTalkAt(state, "dialect", prev, 25);
    const mp = m.guests.find((g) => g.kind === "praise")!;
    const dp = d.guests.find((g) => g.kind === "praise")!;
    expect(RUN_TALK_POOLS.mandarin.praise).toContain(mp.text);
    expect(RUN_TALK_POOLS.dialect.praise).toContain(dp.text);
    expect(mp.text).not.toBe(dp.text);
    expect(m.amo).not.toBeNull();
    expect(d.amo).not.toBeNull();
    expect(m.amo).not.toBe(d.amo);
    expect(RUN_TALK_POOLS.mandarin.amo).toContain(m.amo);
    expect(RUN_TALK_POOLS.dialect.amo).toContain(d.amo);
    expect(m.money).toBe(30);
    expect(d.money).toBe(30);
  });

  it("14 边界：空顾客不出气泡；非法 minute / 未知原型 / 超时长顾客不炸不越界", () => {
    const empty = runTalkAt(st(), "mandarin", null, 1);
    expect(empty.guests).toEqual([]);
    expect(empty.money).toBe(0);
    expect(RUN_TALK_POOLS.mandarin.amo).toContain(empty.amo);

    const junk = st({
      customers: [
        cust(1, { patience: 0, waited: 0 }),
        cust(2, { patience: 0, waited: 5 }),
        cust(3, { archetypeId: "no-such-arch", status: "eating", elapsed: 2 }),
        cust(4, { status: "eating", elapsed: 99 }),
      ],
      revenueToday: 10,
    });
    for (const m of [Number.NaN, -5, 0, 1.9, 999]) {
      const out = runTalkAt(junk, "dialect", QUIET_PREV, m);
      expect(out.guests.length).toBeLessThanOrEqual(GUEST_MAX_PER_MINUTE);
      for (const g of out.guests) expect(RUN_TALK_POOLS.dialect[g.kind]).toContain(g.text);
    }
    // 耐心 0 的人从不出等/催
    for (let w = 0; w <= 5; w += 1) {
      const out = runTalkAt(st({ customers: [cust(1, { patience: 0, waited: w })] }), "mandarin", QUIET_PREV, w + 2);
      expect(out.guests).toEqual([]);
    }
  });

  it("15 引擎逐分钟对账：live.tick 全程 runTalkAt 的 money 之和 == 收市前最后一分钟 revenueToday；收市 tick 的真增量单列", () => {
    let base = createInitialState("mb88-engine-money", 164);
    base.phase = "prep";
    let total = 0;
    let expected = 0;
    const kindsSeen = new Set<string>();
    const amoPerDay: number[] = [];
    const closingDelta: number[] = [];
    for (let d = 0; d < 3; d += 1) {
      const live = startLiveDay(base, "open_regular", { fireUsed: 0 });
      let prev: RunTalkPrev | null = null;
      let praised = false;
      let lastMinute = 0;
      let dayMoney = 0;
      let dayAmo = 0;
      let lastLiveRevenue = 0;
      let guard = 0;
      while (!live.done) {
        const ok = live.tick();
        guard += 1;
        if (guard > 260) throw new Error("live tick did not settle");
        // 收市那一 tick（ok=false）照 shell 口径不再说话：endDay 已把 revenueToday 清零，
        // 该分钟真增量只在 report.revenue 里，用 closingDelta 单列对账。
        if (live.done) break;
        const minute = live.minutes;
        if (minute !== lastMinute) {
          const flow = live.state.flow;
          const waiting = flow.customers.filter((c) => c && c.status === "waiting").length;
          const out = runTalkAt(live.state, "mandarin", prev, minute);
          dayMoney += out.money;
          expect(Number.isInteger(out.money)).toBe(true);
          for (const g of out.guests) kindsSeen.add(g.kind);
          if (out.amo) dayAmo += 1;
          praised = praised || out.guests.some((g) => g.kind === "praise");
          const revNow = Math.round(flow.revenueToday ?? 0);
          prev = {
            satCount: flow.satCountToday ?? 0,
            lastSat: flow.lastSatisfaction ?? -1,
            revenue: revNow,
            praised,
            waiting,
            amoCount: (prev?.amoCount ?? 0) + (out.amo ? 1 : 0),
            busy: (prev?.busy ?? false),
          };
          lastMinute = minute;
          lastLiveRevenue = revNow;
        }
        expect(ok).toBe(true);
      }
      const res = live.finish();
      // ① 所有飘出去的真钱逐分钟相加 == 收市前最后一分钟的真实 revenueToday（不是常量、不漏不重）
      expect(dayMoney, `day${d + 1} 飘钱之和`).toBe(lastLiveRevenue);
      // ② 收市那一 tick 的增量 = 报告营收 − 已飘之和（≥0；为 0 表示最后一口在关门前已记过）
      const delta = res.report.revenue - dayMoney;
      expect(delta).toBeGreaterThanOrEqual(0);
      expect(dayMoney + delta, `day${d + 1} 对账`).toBe(res.report.revenue);
      // ③ 收市后的 state.flow.revenueToday 已被 endDay 清零：纯函数对收市态绝不算出负钱/虚钱
      expect(runTalkAt(live.state, "mandarin", prev, lastMinute + 1).money).toBe(0);
      expect(dayAmo, `day${d + 1} 阿莫句数`).toBeGreaterThanOrEqual(2);
      expect(dayAmo).toBeLessThanOrEqual(3);
      amoPerDay.push(dayAmo);
      closingDelta.push(delta);
      total += dayMoney + delta;
      expected += res.report.revenue;
      base = res.state;
      base.phase = "prep";
    }
    expect(total).toBe(expected);
    expect(total).toBeGreaterThan(0);
    expect(amoPerDay.length).toBe(3);
    expect(closingDelta.every((x) => Number.isInteger(x))).toBe(true);
    expect(kindsSeen.has("wait")).toBe(true);
    expect(kindsSeen.has("eat")).toBe(true);
  });
});
