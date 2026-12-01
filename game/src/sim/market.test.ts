import { describe, expect, it } from "vitest";
import { MARKETS, MARKET_BY_ID, marketById } from "../data/market";
import { calendarMonthOf } from "../data/months";
import { goodFixesApplied } from "./goods";
import {
  MARKET_CAP,
  MARKET_TOTAL,
  SEASON,
  isMarketInSeason,
  marketAttractMult,
  marketById as marketByIdSim,
  marketCostFactor,
  marketDayWindow,
  marketInSeasonAt,
  marketOf,
  marketOnDay,
  marketOnDayAt,
  marketPatienceMult,
  marketSummary,
  marketTotals,
  marketWalletMult,
  marketWords,
  pairedMarketOf,
  seasonMonthsOf,
} from "./market";
import { createInitialState, type GameState } from "./state";

/** 造一个指定月/日的新局 */
function at(month: number, day: number, playerId = "p-market"): GameState {
  const s = createInitialState(playerId, 7);
  s.month = month;
  s.day = day;
  return s;
}

/**
 * 三年里所有出现的行情（够跑出分布）。
 *
 * 批 EA′（P627）：这里原来扫的是绝对月 1–12 并把读到的数当自然月用 ——
 * 与当时的 bug 自洽，所以从来没扫到第二年、也没发现「节日型行情整体偏一个月」。
 * 现在扫 0–35，记录**绝对月**，断言一律经 `calendarMonthOf()` 换成自然月再比。
 */
function scan(): Array<{ abs: number; day: number; id: string }> {
  const out: Array<{ abs: number; day: number; id: string }> = [];
  for (let abs = 0; abs < 36; abs++) {
    for (let day = 1; day <= 30; day++) {
      const m = marketOf(at(abs, day, `scan-${abs}-${day}`));
      if (m) out.push({ abs, day, id: m.id });
    }
  }
  return out;
}

describe("data/market 十六条南宁行情", () => {
  it("十六条、id 唯一、说明齐、能被 marketById 查到", () => {
    expect(MARKET_TOTAL).toBe(16);
    expect(MARKETS).toHaveLength(16);
    expect(new Set(MARKETS.map((m) => m.id)).size).toBe(16);
    for (const m of MARKETS) {
      expect(m.name.length).toBeGreaterThan(1);
      expect(m.when.length).toBeGreaterThan(4);
      expect(m.line.length).toBeGreaterThan(6);
      expect(m.why.length).toBeGreaterThan(10);
      expect(m.kairo.length).toBeGreaterThan(4);
      expect(marketById(m.id)).toBe(m);
      expect(MARKET_BY_ID.get(m.id)).toBe(m);
      expect(marketByIdSim(m.id)).toBe(m);
    }
  });

  it("每条都至少有一个出口是负的（没有「全是好处」的一条）", () => {
    for (const m of MARKETS) {
      const vals = Object.values(m.effect).filter((v): v is number => typeof v === "number");
      expect(vals.length).toBeGreaterThan(0);
      expect(vals.some((v) => v < 0)).toBe(true);
    }
  });

  it("每条乘数都在硬上限之内", () => {
    for (const m of MARKETS) {
      for (const v of Object.values(m.effect)) {
        if (typeof v !== "number") continue;
        expect(Math.abs(v)).toBeLessThanOrEqual(MARKET_CAP);
      }
    }
  });
});

describe("sim/market 什么时候来", () => {
  it("只在它该来的月份出现（回南天不在一月，台风不在三月）", () => {
    const seen = scan();
    expect(seen.length).toBeGreaterThan(0);
    const monthOf = (id: string): number[] =>
      seen.filter((x) => x.id === id).map((x) => calendarMonthOf(x.abs));
    expect(monthOf("huiNanTian").every((m) => m === 2 || m === 3)).toBe(true);
    expect(monthOf("storm").every((m) => m === 7 || m === 8 || m === 9)).toBe(true);
    expect(monthOf("coldSnap").every((m) => m === 1 || m === 2 || m === 12)).toBe(true);
    expect(monthOf("schoolOpen").every((m) => m === 3 || m === 9)).toBe(true);
    // 三年都扫到过（这条就是 P627 的正面陈述：不是只有第一年有四季）
    for (const id of ["huiNanTian", "storm", "coldSnap", "schoolOpen"]) {
      const years = new Set(seen.filter((x) => x.id === id).map((x) => Math.floor(x.abs / 12)));
      expect({ id, years: [...years] }).toEqual({ id, years: [0, 1, 2] });
    }
  });

  it("同一天问几次都同一条（不靠 Math.random）", () => {
    const s = at(7, 12, "same-day");
    const a = marketOf(s);
    const b = marketOf(s);
    expect(a).toBe(b);
  });

  it("不消耗 state.rng", () => {
    const s = at(8, 5, "no-rng");
    const before = JSON.stringify(s.rng);
    const day = s.day;
    for (let i = 0; i < 20; i++) marketOf(s);
    marketTotals(s);
    marketSummary(s);
    expect(JSON.stringify(s.rng)).toBe(before);
    expect(s.day).toBe(day);
  });

  it("有行情的日子占一成到六成（太平凡就不叫行情）", () => {
    const seen = scan();
    // 批 EA′：scan() 现在扫三年（36 个月），分母跟着改 —— 这不是放宽判据，
    // 原来分母写死 12 × 30 是因为只扫了一年。
    const ratio = seen.length / (36 * 30);
    expect(ratio).toBeGreaterThan(0.1);
    expect(ratio).toBeLessThan(0.6);
  });

  it("不是天天同一张脸：一年里至少出现四种行情", () => {
    const ids = new Set(scan().map((x) => x.id));
    expect(ids.size).toBeGreaterThanOrEqual(4);
  });
});

describe("sim/market 四个乘数", () => {
  it("没有行情的日子，四个乘数全是 1", () => {
    let plain: GameState | null = null;
    for (let day = 1; day <= 30 && !plain; day++) {
      const s = at(4, day, `plain-${day}`);
      if (!marketOf(s)) plain = s;
    }
    expect(plain).not.toBeNull();
    const s = plain!;
    expect(marketTotals(s)).toEqual({ attract: 0, patience: 0, wallet: 0, cost: 0 });
    expect(marketAttractMult(s)).toBe(1);
    expect(marketPatienceMult(s)).toBe(1);
    expect(marketWalletMult(s)).toBe(1);
    expect(marketCostFactor(s)).toBe(1);
  });

  it("有行情的日子：本条全额 + 配对那条按六成，且不越 ±35%（批 B″）", () => {
    const seen = scan();
    expect(seen.length).toBeGreaterThan(0);
    for (const x of seen.slice(0, 24)) {
      const s = at(x.abs, x.day, `scan-${x.abs}-${x.day}`);
      const m = marketOf(s)!;
      const pair = pairedMarketOf(s);
      const t = marketTotals(s);
      const e = m.effect;
      const p = pair?.effect;
      const mix = (a?: number, b?: number): number => (a ?? 0) + (b ?? 0) * 0.6;
      // 停水那天借了水会单独收回进店惩罚，这里只核没借水的情形
      if (!(m.id === "waterCut" && goodFixesApplied(s, "waterCut"))) {
        expect(t.attract).toBeCloseTo(mix(e.attractPct, p?.attractPct), 6);
      }
      expect(t.patience).toBeCloseTo(mix(e.patiencePct, p?.patiencePct), 6);
      expect(t.wallet).toBeCloseTo(mix(e.walletPct, p?.walletPct), 6);
      expect(t.cost).toBeCloseTo(mix(e.costPct, p?.costPct), 6);
      for (const v of Object.values(t)) expect(Math.abs(v)).toBeLessThanOrEqual(MARKET_CAP + 1e-9);
    }
  });

  it("一行话写清是哪几口子变了，涨的写「+」降的写「−」", () => {
    const rain = marketById("huiNanTian")!;
    const words = marketWords(rain);
    expect(words).toContain("进店 −12%");
    expect(words).toContain("耐心 +10%");
    expect(words).toContain("料钱 +6%");
    expect(words).not.toContain("-12");
    expect(marketWords(marketById("porkUp")!)).toContain("料钱 +14%");
  });

  it("摘要：有行情就点名，没行情就说街上没事", () => {
    const s = at(2, 3, "sum-has");
    const m = marketOf(s);
    const text = marketSummary(s);
    if (m) {
      expect(text).toContain(m.name);
      expect(text).toContain(marketWords(m));
    } else {
      expect(text).toBe("今天街上没什么特别的");
    }
  });
});

describe("季节闸（批 BZ′ / P601 更正后）", () => {
  it("季节是数据：同名导出 SEASON 派生自 MARKETS，不再另写一份", () => {
    for (const m of MARKETS) {
      expect(SEASON[m.id]).toEqual(seasonMonthsOf(m));
      expect(SEASON[m.id]).toEqual(m.months ?? [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]);
    }
  });

  it("没写 months 就是全年（seasonMonthsOf 返回 1..12）", () => {
    const allYear = MARKETS.filter((m) => !m.months);
    expect(allYear.length).toBeGreaterThanOrEqual(1);
    for (const m of allYear) expect([...seasonMonthsOf(m)]).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]);
    const fake = { ...MARKETS[0], months: undefined };
    expect([...seasonMonthsOf(fake)]).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]);
  });

  it("清明只在四月，发薪日全年，说不准的那几条全年", () => {
    const qm = MARKET_BY_ID.get("qingming")!;
    expect(isMarketInSeason(qm, 4)).toBe(true);
    for (const m of [1, 2, 3, 5, 6, 7, 8, 9, 10, 11, 12]) expect(isMarketInSeason(qm, m)).toBe(false);
    const pay = MARKET_BY_ID.get("payday")!;
    for (let month = 1; month <= 12; month++) expect(isMarketInSeason(pay, month)).toBe(true);
    for (const id of ["porkUp", "waterCut", "roadWork", "gasUp", "inspection", "marketRush"]) {
      const def = MARKET_BY_ID.get(id)!;
      expect(seasonMonthsOf(def)).toHaveLength(12);
    }
  });

  it("12 个月 × 31 天 × 4 个种子：抽到的行情一次都不在季外", () => {
    // 批 EA′（P627）之后这里必须喂**绝对月**（0–11 = 第一年一月到十二月），
    // 校验用 `marketOnDayAt`。原来喂的是 1–12 并且拿自然月的 `isMarketInSeason` 校验，
    // 两头都错同一个方向，所以一直是绿的。
    let outOfSeason = 0;
    let hits = 0;
    for (const seed of ["bz-1", "bz-2", "bz-3", "bz-4"]) {
      for (let abs = 0; abs < 36; abs++) {
        for (let day = 1; day <= 31; day++) {
          const m = marketOf(at(abs, day, seed));
          if (!m) continue;
          hits += 1;
          if (!marketOnDayAt(m, abs, day)) outOfSeason += 1;
        }
      }
    }
    expect(hits).toBeGreaterThan(0);
    expect(outOfSeason).toBe(0);
  });

  it("配对不跨季：修路在九月配开学，在四月不配（原来是硬配赶圩）", () => {
    // 绝对月 8 = 九月（开学在季）、3 = 四月（开学不在季）。批 EA′ 之前这里写的是 9 与 4，
    // 也就是把「九月」当成绝对月 9（= 十月）在扫 —— 扫出来的其实是十月。
    let sep: GameState | null = null;
    for (let day = 1; day <= 31 && !sep; day++) {
      const s = at(8, day, `pair-sep-${day}`);
      if (marketOf(s)?.id === "roadWork") sep = s;
    }
    let apr: GameState | null = null;
    for (let day = 1; day <= 31 && !apr; day++) {
      const s = at(3, day, `pair-apr-${day}`);
      if (marketOf(s)?.id === "roadWork") apr = s;
    }
    expect(sep).not.toBeNull();
    expect(apr).not.toBeNull();
    expect(pairedMarketOf(sep!)?.id).toBe("schoolOpen");
    expect(pairedMarketOf(apr!)).toBeNull();
  });

  it("文案与月份一致：有月份的 nine 条 when 里写了月份，全年的七条一个「N月」都不写", () => {
    const seasonal = MARKETS.filter((m) => m.months && m.months.length < 12);
    expect(seasonal).toHaveLength(9);
    for (const m of seasonal) {
      // 「十二到二月」这种写法也要认：至少出现一个中文月份字样
      expect(/(一|二|三|四|五|六|七|八|九|十|十一|十二)月/.test(m.when)).toBe(true);
    }
    const allYear = MARKETS.filter((m) => !m.months || m.months.length === 12);
    expect(allYear).toHaveLength(7);
    for (const m of allYear) {
      // 全年来的行情不许在文案里许诺某个月份（「半个月」不算月份）
      expect(/(一|二|三|四|五|六|七|八|九|十|十一|十二)月/.test(m.when)).toBe(false);
    }
    // 漂过的那一条单独钉死
    expect(MARKET_BY_ID.get("schoolOpen")!.when).toContain("三月");
    expect(MARKET_BY_ID.get("schoolOpen")!.when).toContain("九月");
  });
});

/**
 * 日子闸（批 DB′，解 P615）。
 *
 * 这一组钉的是「哪天来」，**不是**「倍率多少」：改窗口不许顺手改乘数。
 * 扫全量时用 `marketOnDay(state, month, day)` 而不是 `marketOf(at(month, day))`：
 * 前者能显式给月份，后者要经过 `state.month`。
 *
 * 批 EA′（P627）之后两者的月份都必须是**绝对月**（0–35），校验一律走
 * `marketOnDayAt`。原来这里传的是 1–12 并按自然月校验 —— 与当时那个 bug
 * 自洽，所以扫了三年也没发现二三年整片空掉。
 */
describe("日子闸（批 DB′ / P615）", () => {
  /** 36 个绝对月 × 30 天，用 `marketOnDay` 逐日问一次 */
  function scanDays(seed: string): Array<{ abs: number; day: number; id: string }> {
    const s = at(0, 1, seed);
    const out: Array<{ abs: number; day: number; id: string }> = [];
    for (let abs = 0; abs < 36; abs++) {
      for (let day = 1; day <= 30; day++) {
        const m = marketOnDay(s, abs, day);
        if (m) out.push({ abs, day, id: m.id });
      }
    }
    return out;
  }

  const windowOf = (id: string): readonly [number, number] => marketDayWindow(MARKET_BY_ID.get(id)!);

  it("三条行情有自己的日子窗口，其余十三条没有", () => {
    const windowed = MARKETS.filter((m) => m.dayWindow);
    expect(windowed.map((m) => m.id).sort()).toEqual(["dragonBoat", "payday", "qingming"]);
    expect(windowOf("payday")).toEqual([9, 11]);
    expect(windowOf("qingming")).toEqual([1, 8]);
    expect(windowOf("dragonBoat")).toEqual([1, 10]);
    for (const m of MARKETS) {
      if (!m.dayWindow) continue;
      const [from, to] = m.dayWindow;
      expect(from).toBeGreaterThanOrEqual(1);
      expect(to).toBeLessThanOrEqual(30);
      expect(from).toBeLessThanOrEqual(to);
    }
    // 不写就是整月（1–30）
    expect(marketDayWindow(MARKET_BY_ID.get("storm")!)).toEqual([1, 30]);
  });

  it("窗口内每一天闸都放行，窗口外每一天都拦住（36 个绝对月 × 30 天全量）", () => {
    for (const id of ["payday", "qingming", "dragonBoat"]) {
      const def = MARKET_BY_ID.get(id)!;
      const [from, to] = windowOf(id);
      let inside = 0;
      let outside = 0;
      for (let abs = 0; abs < 36; abs++) {
        for (let day = 1; day <= 30; day++) {
          const ok = marketOnDayAt(def, abs, day);
          const wantIn = marketInSeasonAt(def, abs) && day >= from && day <= to;
          expect({ id, abs, day, ok }).toEqual({ id, abs, day, ok: wantIn });
          if (ok) inside += 1;
          else outside += 1;
        }
      }
      expect(inside).toBeGreaterThan(0);
      expect(outside).toBeGreaterThan(0);
    }
  });

  it("窗口外一次都不出现、窗口内确实会出现（4 个种子 × 36 月 × 30 天）", () => {
    const hits: Record<string, number> = { payday: 0, qingming: 0, dragonBoat: 0 };
    let outOfWindow = 0;
    for (const seed of ["db-1", "db-2", "db-3", "db-4"]) {
      for (const h of scanDays(seed)) {
        const def = MARKET_BY_ID.get(h.id)!;
        if (!def.dayWindow) continue;
        hits[h.id] = (hits[h.id] ?? 0) + 1;
        if (!marketOnDayAt(def, h.abs, h.day)) outOfWindow += 1;
      }
    }
    expect(outOfWindow).toBe(0);
    for (const id of ["payday", "qingming", "dragonBoat"]) expect({ id, hits: hits[id] > 0 }).toEqual({ id, hits: true });
  });

  it("跨年不掉天：绝对月 11（十二月）十号与 0（一月）十号都是发薪日", () => {
    const pay = MARKET_BY_ID.get("payday")!;
    expect(marketOnDayAt(pay, 11, 10)).toBe(true);
    expect(marketOnDayAt(pay, 0, 10)).toBe(true);
    expect(marketOnDayAt(pay, 23, 10)).toBe(true); // 第二年十二月
    expect(marketOnDayAt(pay, 11, 1)).toBe(false);
    // 合成一条跨年季节的行情：月份 [12,1,2]、日子 5–7，三个月都要认
    const fake = { ...pay, months: [12, 1, 2] as const, dayWindow: [5, 7] as const };
    for (const abs of [11, 0, 1, 23, 12, 13]) {
      expect(marketOnDayAt(fake, abs, 6)).toBe(true);
      expect(marketOnDayAt(fake, abs, 4)).toBe(false);
    }
    expect(marketOnDayAt(fake, 2, 6)).toBe(false);
  });

  it("配对那条也要过日子闸：配上的日子一定在它自己的窗口里", () => {
    let pairs = 0;
    for (const seed of ["pair-db-1", "pair-db-2"]) {
      for (let abs = 0; abs < 36; abs++) {
        for (let day = 1; day <= 30; day++) {
          const s = at(abs, day, `${seed}-${abs}-${day}`);
          const pair = pairedMarketOf(s);
          if (!pair) continue;
          pairs += 1;
          expect({ id: pair.id, ok: marketOnDayAt(pair, abs, day) }).toEqual({ id: pair.id, ok: true });
        }
      }
    }
    expect(pairs).toBeGreaterThan(0);
  });
});
