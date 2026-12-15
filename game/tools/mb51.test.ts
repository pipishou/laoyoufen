/**
 * 批 MB51′（P1150 价格弹性：拆钱包地板）的单测。
 *
 * 这里钉四件事：
 *  1. `walletFloor` 不再兜底（原样返回），地板拆干净；
 *  2. `lostPrice` 活起来：最便宜款 ¥9 时定价 ¥9 流失 0、¥12 流失 >0；且 `lastLostReason`
 *     仍是真话（「看价牌走了（最便宜 ¥X 超预算 ¥Y）」）；
 *  3. 随机流不错位：`tickCustomers` 每分钟抽「来不来」1 个 + 每个来客 `arriveOne` 固定抽 3 个
 *     （原型 / 档位 / 挑款），看价牌走的客人一文不少抽；
 *  4. 五档价签表（9 / 10 / 11 / 12 / 15）是本批的价格弹性证据：涨价要有代价。
 *
 * 探针 `tools/gate/mb51_probe.py` 通过环境变量 `MB51_PRICE_OUT` 让本文件把五档表写到磁盘。
 */
import { readFileSync, writeFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { DAY_MINUTES, tickCustomers } from "../src/sim/customer";
import { openForBusiness } from "../src/sim/setup";
import {
  ackDayReport,
  createInitialState,
  openShop,
  tickMinute,
  type GameState,
} from "../src/sim/state";
import { cheapestPrice } from "../src/sim/menu";
import { walletFloor } from "../src/sim/customer";
import { priceTable, PRICE_TABLE_POINTS } from "../src/sim/price-elastic";

/**
 * 开一家巷内小店，把在架款都钉成同一个价。
 * `master=true` 给每款打上「售价顶住」（定方子的贵两块不容易被嫌）——
 * 这是 d_lost_price_alive 的构造态：让 ¥9 这一档「谁都吃得起」，
 * 只看 ¥12 开始有没有人看价牌走。
 */
function shopAt(price: number, seed = 515051, master = false): GameState {
  const s = createInitialState("mb51-test", seed);
  const r = openForBusiness(s, "alley", "价签测试");
  expect(r.ok).toBe(true);
  s.price = price;
  for (const item of s.menu) {
    if (item.on) {
      item.price = price;
      if (master) item.master = "price_set";
    }
  }
  return s;
}

/** 跑满 `days` 天，返回累计的 served / lost / lostPrice / revenue */
function runDays(s: GameState, days: number) {
  let bowls = 0;
  let lost = 0;
  let lostPrice = 0;
  let revenue = 0;
  let done = 0;
  let guard = 0;
  while (done < days && guard < days * (DAY_MINUTES + 20) + 500) {
    guard += 1;
    if (s.finished) break;
    const rep = s.dayReport;
    if (rep) {
      bowls += rep.served;
      lost += rep.lost;
      lostPrice += rep.lostPrice ?? 0;
      revenue += rep.revenue;
      done += 1;
      ackDayReport(s);
      continue;
    }
    if (s.events.pending) {
      s.events.pending = null;
      continue;
    }
    if (s.phase !== "open") {
      openShop(s);
      continue;
    }
    tickMinute(s);
  }
  return { bowls, lost, lostPrice, revenue, done };
}

describe("MB51′ · 钱包地板已拆", () => {
  it("walletFloor 原样返回 raw（不再抬到最便宜那款）", () => {
    const s = shopAt(12);
    const cheap = cheapestPrice(s);
    expect(cheap).toBe(12);
    expect(walletFloor(s, cheap - 3)).toBe(cheap - 3);
  });

  it("c_rng_stream：每个来客固定抽 3 个 random，看价牌走的一文不少（每分钟 1 个来客骰）", () => {
    const s = shopAt(100); // 谁都买不起：来的人都走 lostPrice 路径
    // 用 Proxy 数 nextU32 的写入次数（每个 nextFloat 恰一次写 rng.s）
    let calls = 0;
    const target = { s: s.rng.s };
    s.rng = new Proxy(target, {
      set(t, p, v) {
        if (p === "s") calls += 1;
        (t as { s: number })[p] = v as number;
        return true;
      },
    }) as unknown as GameState["rng"];

    let arrivals = 0;
    for (let m = 0; m < 100; m++) {
      s.flow.minuteOfDay = m; // 只取一天里的前 100 分钟，不跨日
      calls = 0;
      const prevLostPrice = s.flow.lostPrice;
      tickCustomers(s); // 直接调被量的函数：只含「来不来 + 每个来客的 arriveOne」
      const dLost = s.flow.lostPrice - prevLostPrice;
      arrivals += dLost;
      // 1 个来客骰 + 每个来客 3 个（原型/档位/挑款）= 1 + 3*dLost
      expect(calls).toBe(1 + 3 * dLost);
    }
    expect(arrivals).toBeGreaterThan(0);
  });

  it("d_lost_price_alive：最便宜款 ¥9 时（售价顶住的构造态）¥9 流失 0、¥12 流失 >0", () => {
    const at9 = runDays(shopAt(9, 515051, true), 1);
    expect(at9.lostPrice).toBe(0);
    const at12 = runDays(shopAt(12, 515051, true), 1);
    expect(at12.lostPrice).toBeGreaterThan(0);
  });

  it("d_lost_price_alive：构造态（钱包 < 最便宜价 ¥100）下 lostPrice 从 0 → 1，且 lastLostReason 是真话", () => {
    const s = shopAt(100);
    openShop(s);
    const before = s.flow.lostPrice;
    expect(before).toBe(0);
    let guard = 0;
    while (s.flow.lostPrice === before && guard < DAY_MINUTES) {
      if (s.events.pending) s.events.pending = null;
      tickMinute(s);
      guard += 1;
    }
    expect(s.flow.lostPrice - before).toBeGreaterThanOrEqual(1);
    expect(s.flow.lastLostReason).toContain("看价牌走了");
    expect(s.flow.lastLostReason).toContain("最便宜 ¥100");
  });

  it("五档价签表：9 / 10 / 11 / 12 / 15 都有值，且涨价有代价", () => {
    // 证据表同时落盘给探针（MB51_PRICE_OUT）
    const rows = priceTable();
    expect(rows.map((r) => r.price)).toEqual([...PRICE_TABLE_POINTS]);
    for (const r of rows) {
      expect(r.days).toBe(30);
      expect(r.bowls).toBeGreaterThan(0);
      expect(r.revenue).toBeGreaterThan(0);
    }
    // 价格弹性：最贵那档（¥15）比 ¥9 那档的碗数更少，或者流失率更高
    const byPrice = new Map(rows.map((r) => [r.price, r]));
    const cheap = byPrice.get(9)!;
    const dear = byPrice.get(15)!;
    expect(dear.bowls < cheap.bowls || dear.lostRatePct > cheap.lostRatePct).toBe(true);

    const out = process.env.MB51_PRICE_OUT;
    if (out) {
      writeFileSync(
        out,
        JSON.stringify({ generatedAt: new Date().toISOString(), seed: 515051, days: 30, rows }, null, 2),
        "utf8",
      );
    }
  }, 60_000);
});

describe("MB51′ · 源码自证", () => {
  it("price-elastic.ts 存在且只读模拟（不写 UI/网络）", () => {
    const src = readFileSync(new URL("../src/sim/price-elastic.ts", import.meta.url), "utf8");
    expect(src).toContain("export function priceTable");
    expect(src).not.toContain("fetch(");
    expect(src).not.toContain("localStorage");
  });
});
