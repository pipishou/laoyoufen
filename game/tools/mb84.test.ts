import { describe, expect, it } from "vitest";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createInitialState } from "../src/sim/state";
import { marketTotals, todayMarket } from "../src/sim/market";
import { pickCards } from "../src/flow/cards";
import { runDay, buildBeats } from "../src/flow/runDay";
import { BeatClock, BEAT_MINUTES, BEAT_DEFAULT_RUN_MS, beatTick } from "../src/flow/beats";
import { marketFromFacts, marketToday, ORDINARY_MARKET } from "../src/flow/market";
import {
  DIALECT_KEY,
  dialectOf,
  eveningTemplate,
  morningTemplate,
  setDialect,
} from "../src/flow/template";
import {
  createNarrativeStore,
  localEveningOutcome,
  localMorningOutcome,
  narrativeCacheKey,
} from "../src/flow/narrative";
import type { GameState } from "../src/sim/state";
import type { DailyFacts } from "../src/flow/types";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const GAME = path.resolve(HERE, "..");

function memoryStorage(): Storage {
  const map = new Map<string, string>();
  return {
    get length() { return map.size; },
    clear() { map.clear(); },
    getItem(key: string) { return map.has(key) ? (map.get(key) as string) : null; },
    key(index: number) { return [...map.keys()][index] ?? null; },
    removeItem(key: string) { map.delete(key); },
    setItem(key: string, value: string) { map.set(key, String(value)); },
  };
}

function seedAt(month: number, day: number, playerId = "mb84-temp-week"): GameState {
  const s = createInitialState(playerId, 20261221);
  s.month = month;
  s.day = day;
  return s;
}

function firstDay(): { state: GameState; result: ReturnType<typeof runDay> } {
  const state = createInitialState("mb84-temp-week", 20261221);
  state.phase = "prep";
  const cards = pickCards(state);
  const result = runDay(state, cards[0].id);
  return { state, result };
}

describe("MB84′ 日循环真行情（只读包装）", () => {
  it("五类真行情逐位对齐 sim 的 id/name/line 与四出口乘数，且不改 state", () => {
    const cases: Array<[number, number, string, string, { attract: number; patience: number; wallet: number; cost: number }]> = [
      [0, 5, "coldSnap", "寒潮", { attract: -0.04, patience: 0.12, wallet: 0.08, cost: 0.08 }],
      [1, 5, "marketRush", "赶圩日", { attract: 0.28, patience: -0.14, wallet: -0.04, cost: 0 }],
      [1, 7, "huiNanTian", "回南天", { attract: -0.12, patience: 0.1, wallet: 0, cost: 0.06 }],
      [6, 12, "heat", "高温天", { attract: -0.1, patience: -0.12, wallet: -0.06, cost: 0 }],
      [7, 12, "storm", "台风外围", { attract: -0.22, patience: -0.08, wallet: 0.05, cost: 0 }],
    ];
    for (const [month, day, id, name, totals] of cases) {
      const s = seedAt(month, day, "mb84-probe-1");
      const before = JSON.stringify(s);
      const raw = todayMarket(s);
      expect(raw?.id).toBe(id);
      expect(raw?.name).toBe(name);
      expect(marketToday(s)).toMatchObject({
        id: raw?.id, name: raw?.name, line: raw?.line,
        trafficMult: 1 + totals.attract, ticketMult: 1 + totals.wallet,
        patienceMult: 1 + totals.patience, costMult: 1 + totals.cost,
      });
      expect(marketTotals(s)).toEqual(totals);
      expect(JSON.stringify(s)).toBe(before);
    }
  });

  it("常规日回落平常天/零加码，日结还原与未知天气也稳定", () => {
    const s = seedAt(0, 1);
    expect(todayMarket(s)).toBeNull();
    expect(marketToday(s)).toMatchObject(ORDINARY_MARKET);
    expect(marketTotals(s)).toEqual({ attract: 0, patience: 0, wallet: 0, cost: 0 });
    const { result } = firstDay();
    expect(marketFromFacts(result.report)).toEqual(ORDINARY_MARKET);
    const road = marketToday(seedAt(0, 3));
    expect(marketFromFacts({ ...result.report, weather: road.name })).toMatchObject({ id: road.id, name: road.name, line: road.line });
    expect(marketFromFacts({ ...result.report, weather: "不存在的街面" }).id).toBe("ordinary");
  });

  it("同一天的真行情贯穿晨报、选牌与日结，晚报还原同一条街面", () => {
    const s = seedAt(1, 7, "mb84-probe-1");
    s.phase = "prep";
    const market = marketToday(s);
    expect(market.id).toBe("huiNanTian");
    expect(pickCards(s)).toEqual(pickCards(s));
    const result = runDay(s, pickCards(s)[0].id);
    expect(result.report.weather).toBe(market.name);
    expect(marketFromFacts(result.report)).toMatchObject({ id: market.id, name: market.name, line: market.line });
    const morning = morningTemplate(result.report, "阿莫", { dialect: "mandarin", market });
    const evening = eveningTemplate(result.report, "阿莫", { dialect: "dialect", market: marketFromFacts(result.report) });
    expect(morning.brief.join("")).toContain(market.name);
    expect(evening.body).toContain(`南宁${market.name}`);
    expect(morning.brief.join("")).not.toContain("平常天");
    expect(evening.hook).not.toContain("平常天");
  });
});

describe("MB84′ 真实节拍与速率无关时钟", () => {
  it("beatTick 同输入同输出、不改游标，pause 到最后进度恰好 clamp 到一", () => {
    const beats = [
      { atMin: 1, kind: "serve" as const, text: "开锅" },
      { atMin: 5, kind: "combo" as const, text: "三连" },
      { atMin: 120, kind: "bills" as const, text: "点账" },
    ];
    const run = { startedAt: 1000, runMs: 30000, beats, cursor: 0 };
    const frozen = JSON.stringify(run);
    const early = beatTick(1000, run);
    expect(early.atMin).toBe(0);
    expect(early.due).toEqual([]);
    const mid = beatTick(1000 + 1250, run);
    expect(mid.atMin).toBe(5);
    expect(mid.due.map((b) => b.text)).toEqual(["开锅", "三连"]);
    expect(mid.cursor).toBe(2);
    expect(beatTick(1000 + 1250, run)).toEqual(mid);
    const late = beatTick(1000 + 999999, run);
    expect(late.progress).toBe(1);
    expect(late.atMin).toBe(BEAT_MINUTES);
    expect(late.cursor).toBe(3);
    expect(JSON.stringify(run)).toBe(frozen);
  });

  it("BeatClock 慢放到 30 秒不会蜂拥在开头，逐帧推进只吐新 due", () => {
    const beats = [
      { atMin: 1, kind: "serve" as const, text: "开锅" },
      { atMin: 35, kind: "serve" as const, text: "三十五分" },
      { atMin: 70, kind: "combo" as const, text: "七十分" },
      { atMin: 100, kind: "revenue" as const, text: "收钱" },
    ];
    const clock = new BeatClock(30000);
    clock.reset(5000, 30000);
    const start = clock.tick(5000, { beats });
    expect(start.due).toEqual([]);
    const half = clock.tick(5000 + 15000, { beats });
    expect(half.atMin).toBe(60);
    expect(half.due.map((b) => b.atMin)).toEqual([1, 35]);
    expect(half.nextAtMin).toBe(70);
    const again = clock.tick(5000 + 15500, { beats });
    expect(again.due).toEqual([]);
    const end = clock.tick(5000 + 30000, { beats });
    expect(end.due.map((b) => b.atMin)).toEqual([70, 100]);
    expect(end.nextAtMin).toBeNull();
  });

  it("runDay 的首日节拍非空、严格递增、不晚收，并真读到卖出/进账/熟客事件", () => {
    const { result } = firstDay();
    expect(result.beats.length).toBeGreaterThanOrEqual(3);
    for (let i = 1; i < result.beats.length; i += 1) expect(result.beats[i].atMin).toBeGreaterThan(result.beats[i - 1].atMin);
    expect(result.beats[0].atMin).toBeLessThanOrEqual(6);
    expect(Math.max(...result.beats.map((b) => b.atMin))).toBeLessThanOrEqual(102);
    const all = result.beats.map((b) => `${b.kind}:${b.text}`).join("\n");
    expect(all).toContain("老友粉下锅了");
    expect(all).toContain("第十碗端出去了");
    expect(all).toContain("进账跨过一百元");
    expect(all).toContain("有新面孔记住这家店了");
    expect(result.report.served).toBeGreaterThanOrEqual(10);
    expect(result.report.revenue).toBeGreaterThanOrEqual(100);
    expect(result.report.newRegulars).toBeGreaterThan(0);
    expect(result.beats.some((b) => b.kind === "combo" && b.text.includes("三连"))).toBe(true);
  });

  it("不同牌的真实采样会产生不同的节拍配方；不是每日同一张假时刻表", () => {
    const s = createInitialState("mb84-temp-week", 20261221);
    s.phase = "prep";
    const pools = pickCards(s).map((c) => runDay(s, c.id).beats.map((b) => `${b.atMin}|${b.kind}|${b.text}`).join("\n"));
    expect(new Set(pools).size).toBeGreaterThan(1);
    const off = { ...runDay(s, pickCards(s)[0].id).report };
    const sparse = buildBeats(off, []);
    expect(sparse.map((b) => b.atMin)).toEqual([1, 35, 70, 100]);
    for (let i = 1; i < sparse.length; i += 1) expect(sparse[i].atMin - sparse[i - 1].atMin).toBeLessThanOrEqual(60);
  });
});

describe("MB84′ 模板：南宁街面与两版方言", () => {
  it("不传 voice 的晨报/晚报输出保持原样（老档不被动）", () => {
    const { result } = firstDay();
    expect(morningTemplate(result.report, "阿莫")).toEqual({
      greet: "阿莫一早就守在灶边了，老板，今天也稳稳当当。",
      brief: ["第一天，平常天。", "先选一张今天的牌，再开门迎客。", "客人会照常来，掌勺和看账都交给我。"],
    });
    expect(eveningTemplate(result.report, "阿莫")).toEqual({
      headline: "阿莫算完账了：今天卖出五十五碗。",
      body: "第一天，进账六百五十三元，钱匣比出门时多了四百八十二元，味道分六十八。",
      best: "今日之最：老友粉最多人点，熟客簿添了十九位新面孔。",
      hook: "今天有客人嫌价高走了，明天先把这一处补齐。",
      hotlist: ["老友粉卖得最俏", "味道分六十八", "进账六百五十三元"],
    });
  });

  it("晨报真行情带南宁+修路围挡，并保留老板原句的街面", () => {
    const s = seedAt(0, 3);
    const market = marketToday(s);
    const m = marketToday(s);
    expect(market.id).toBe("roadWork");
    const { result } = firstDay();
    const facts: DailyFacts = { ...result.report, weather: market.name };
    const out = morningTemplate(facts, "阿莫", { dialect: "mandarin", market });
    expect(out.greet).toBe("阿莫一早就守在灶边了，老板，今天也稳稳当当。");
    expect(out.brief[0]).toContain("南宁");
    expect(out.brief[0]).toContain(m.name);
    expect(out.brief[0]).toContain("修路围挡");
    expect(m.line).toContain("蓝铁皮");
    expect(out.brief.join("")).not.toMatch(/[0-9０-９]/);
  });

  it("方言晨报与晚报均与普通话不同，全是本地模板、无阿拉伯数字且不过护栏", () => {
    const { result } = firstDay();
    const report = result.report;
    const mandM = morningTemplate(report, "阿莫", { dialect: "mandarin" });
    const dialM = morningTemplate(report, "阿莫", { dialect: "dialect" });
    expect(dialM.greet).not.toBe(mandM.greet);
    expect(dialM.brief).not.toEqual(mandM.brief);
    expect(dialM.greet.length).toBeLessThanOrEqual(40);
    for (const line of dialM.brief) expect(line.length).toBeLessThanOrEqual(40);
    for (const line of [dialM.greet, ...dialM.brief]) expect(line).not.toMatch(/[0-9０-９]/);

    const mandE = eveningTemplate(report, "阿莫", { dialect: "mandarin" });
    const dialE = eveningTemplate(report, "阿莫", { dialect: "dialect" });
    expect(dialE.headline).not.toBe(mandE.headline);
    expect(dialE.body).not.toBe(mandE.body);
    expect(dialE.hook).not.toBe(mandE.hook);
    expect(dialE.headline.length).toBeLessThanOrEqual(30);
    expect(dialE.body.length).toBeLessThanOrEqual(90);
    expect(dialE.best.length).toBeLessThanOrEqual(40);
    expect(dialE.hook.length).toBeLessThanOrEqual(40);
    for (const line of [dialE.headline, dialE.body, dialE.best, dialE.hook, ...dialE.hotlist]) {
      expect(line).not.toMatch(/[0-9０-９]/);
      expect(line.length).toBeGreaterThan(0);
    }
  });

  it("方言选择持久化：默认普通话、切南宁话重开保留、无效值回落普通话", () => {
    const st = memoryStorage();
    expect(dialectOf(st)).toBe("mandarin");
    expect(setDialect("dialect", st)).toBe("dialect");
    expect(st.getItem(DIALECT_KEY)).toBe("dialect");
    expect(dialectOf(st)).toBe("dialect");
    expect(setDialect("garbage", st)).toBe("mandarin");
    expect(dialectOf(st)).toBe("mandarin");
    const st2 = memoryStorage();
    setDialect("dialect", st2);
    expect(dialectOf(st)).toBe("mandarin");
    expect(dialectOf(st2)).toBe("dialect");
  });

  it("方言/真行情进入远端请求体，远端不可用时回落本地且切方言缓存键改变", async () => {
    const st = memoryStorage();
    const bodies: Array<Record<string, unknown>> = [];
    const fetchImpl = (async (_url: string, init?: RequestInit) => {
      bodies.push(JSON.parse(String(init?.body ?? "{}")));
      throw new Error("remote unavailable");
    }) as unknown as typeof fetch;
    const store = createNarrativeStore({ storage: st, endpoint: "http://offline.invalid/daily", fetchImpl });
    const { result } = firstDay();
    const facts = result.report;
    const base = { kind: "morning" as const, day: 1, facts, cardIds: pickCards(createInitialState("mb84-temp-week", 20261221)).map((c) => c.id), memory: [], name: "阿莫" };
    const dialectCtx = { ...base, dialect: "dialect" as const, market: ORDINARY_MARKET };
    const out = await store.morning(dialectCtx);
    expect(out.local).toBe(true);
    expect(out.reasons).toContain("offline");
    expect(out.text.greet).toBe(localMorningOutcome(facts, "阿莫", base.cardIds, [],
      { dialect: "dialect", market: ORDINARY_MARKET }).text.greet);
    expect(bodies).toHaveLength(1);
    expect(bodies[0].dialect).toBe("dialect");
    expect(bodies[0].market).toEqual(ORDINARY_MARKET);
    expect(store.calls(1)).toEqual({ morning: 1, evening: 0 });
    expect(narrativeCacheKey(dialectCtx)).not.toBe(narrativeCacheKey(base));

    const market = marketToday(seedAt(0, 3));
    const hitCtx = { ...base, day: 2, dialect: "mandarin" as const, market };
    const hit = await store.morning(hitCtx);
    expect(hit.local).toBe(true);
    expect(hit.reasons).toContain("offline");
    expect(bodies).toHaveLength(2);
    expect(bodies[1].dialect).toBe("mandarin");
    expect(bodies[1].market).toEqual(market);
    expect(hit.text.brief[0]).toContain("南宁");
    expect(hit.text.brief[0]).toContain(market.name);
    expect(hit.text.brief[0]).toContain("修路围挡");
    expect(store.calls(2)).toEqual({ morning: 1, evening: 0 });
  });

  it("晚报方言本地输出正文与普通话不同，且两版都无阿拉伯数字", () => {
    const { result } = firstDay();
    const a = localEveningOutcome(result.report, "阿莫", [], { dialect: "mandarin", market: ORDINARY_MARKET });
    const b = localEveningOutcome(result.report, "阿莫", [], { dialect: "dialect", market: ORDINARY_MARKET });
    expect(a.text.body).not.toBe(b.text.body);
    expect(b.text.body).toContain("南宁平常天");
    expect(b.local).toBe(true);
    expect(a.text.body).not.toMatch(/[0-9０-９]/);
    expect(b.text.body).not.toMatch(/[0-9０-９]/);
  });

  it("晨报方言本地输出与普通话不同、稳定且无阿拉伯数字", () => {
    const { result } = firstDay();
    const ids = pickCards(createInitialState("mb84-temp-week", 20261221)).map((c) => c.id);
    const a = localMorningOutcome(result.report, "阿莫", ids, [], { dialect: "mandarin", market: ORDINARY_MARKET });
    const b1 = localMorningOutcome(result.report, "阿莫", ids, [], { dialect: "dialect", market: ORDINARY_MARKET });
    const b2 = localMorningOutcome(result.report, "阿莫", ids, [], { dialect: "dialect", market: ORDINARY_MARKET });
    expect(a.text.greet).not.toBe(b1.text.greet);
    expect(b1.text.brief).not.toEqual(a.text.brief);
    expect(b1).toEqual(b2);
    expect(b1.text.brief.join("")).not.toMatch(/[0-9０-９]/);
  });
});

describe("MB84′ 壳接线与样式契约", () => {
  const ts = fs.readFileSync(path.join(GAME, "src/flow/shell.ts"), "utf8");
  const css = fs.readFileSync(path.join(GAME, "src/flow/shell.css"), "utf8");
  it("壳引入 BeatClock、三处新钩子在、方言切换点击入口写回存储", () => {
    expect(ts).toContain("new BeatClock(");
    expect(ts).toContain("data-flow-dialect");
    expect(ts).toContain('data-act="flow-dialect"');
    expect(ts).toContain('role="switch"');
    expect(ts).toContain('aria-checked="${dialect === "dialect"}"');
    expect(ts).toContain("data-local-market");
    expect(ts).toContain("data-flow-pops");
    expect(ts).toContain('setDialect(dialect === "dialect" ? "mandarin" : "dialect", storage)');
    expect(ts).toContain("beatClock.tick(now, { beats: preview.beats })");
    expect(css).toContain(".daily-dialect[aria-checked=\"true\"]");
  });
  it("飘字层不抢点击，1.6 秒动画与减动效兜底都有，pop/combo 样式存在", () => {
    expect(css).toContain(".daily-pop-layer");
    expect(css).toContain("pointer-events: none;");
    expect(css).toContain(".pop-text {");
    expect(css).toContain(".pop-text.combo {");
    expect(css).toContain("animation: daily-pop-float 1.6s ease-out both;");
    expect(css).toContain("@media (prefers-reduced-motion: reduce)");
  });
  it("默认运行时长常量为 9 秒，至少留出三拍飘字的可见窗口", () => {
    expect(BEAT_DEFAULT_RUN_MS).toBe(9000);
    expect(POP_VISIBLE_TEXTS()).toBeGreaterThanOrEqual(3);
  });
});

/** 9 秒里以 1.4 秒间隔选节拍，且末拍至少留 1.28 秒：最多能亮几条（不依赖 DOM）。 */
function POP_VISIBLE_TEXTS(): number {
  const beats = [1, 20, 40, 60, 80, 99].map((atMin) => ({ atMin, kind: "serve" as const, text: String(atMin) }));
  let last = -Infinity;
  let count = 0;
  for (const b of beats) {
    const at = (b.atMin / BEAT_MINUTES) * BEAT_DEFAULT_RUN_MS;
    const remain = BEAT_DEFAULT_RUN_MS - at;
    if (remain < 1280) continue;
    if (at - last < 1400) continue;
    last = at;
    count += 1;
  }
  return count;
}
