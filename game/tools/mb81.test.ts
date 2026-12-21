import { describe, expect, it } from "vitest";
import { EVENTS } from "../src/data/events";
import { pickCards } from "../src/flow/cards";
import { fireOnce, runDay } from "../src/flow/runDay";
import { cnNumber, eveningTemplate, morningTemplate } from "../src/flow/template";
import { createInitialState, openShop, type GameState } from "../src/sim/state";

function fresh(seed = 20261221): GameState {
  const s = createInitialState("mb81-test-player", seed);
  s.phase = "prep";
  return s;
}

describe("MB81′ 日循环纯函数", () => {
  it("同种子同牌十次 report 全等，传入局面不被改", () => {
    const state = fresh();
    const before = JSON.stringify(state);
    const first = JSON.stringify(runDay(state, "open_regular").report);
    for (let i = 0; i < 10; i += 1) expect(JSON.stringify(runDay(state, "open_regular").report)).toBe(first);
    expect(JSON.stringify(state)).toBe(before);
  });

  it("非法牌抛 CardUnavailableError，结果不污染输入", () => {
    const state = fresh();
    expect(() => runDay(state, "nope")).toThrowError(/不能打/);
    expect(state.day).toBe(1);
    expect(state.phase).toBe("prep");
  });

  it("三种牌各自改真实配方/菜单，结果进入次日 prep", () => {
    const a = runDay(fresh(), "sour_up");
    expect(a.state.menu[a.state.editing].recipe.soup[0]).toBe(60);
    expect(a.report.score).toBeGreaterThanOrEqual(70);
    const b = runDay(fresh(), "two_toppings");
    expect(b.state.menu[b.state.editing].recipe.toppings).toEqual(expect.arrayContaining(["top.sourbamboo", "top.douchi"]));
    const c = runDay(fresh(), "one_more_yuan");
    expect(c.state.menu[c.state.editing].price).toBe(10);
    for (const x of [a, b, c]) {
      expect(x.state.day).toBe(2);
      expect(x.state.phase).toBe("prep");
      expect(x.state.dayReport).toBeNull();
      expect(x.report.served).toBeGreaterThanOrEqual(0);
      expect(x.report.revenue).toBeGreaterThanOrEqual(0);
    }
  });

  it("自动选牌固定三张：一张稳牌两张风险牌，不耗 rng", () => {
    const s = fresh(88);
    const rngBefore = JSON.stringify(s.rng);
    const ids = pickCards(s).map((c) => c.id);
    expect(ids).toHaveLength(3);
    expect(ids).toContain("open_regular");
    expect(ids.filter((x) => x !== "open_regular")).toHaveLength(2);
    expect(JSON.stringify(s.rng)).toBe(rngBefore);
    expect(pickCards(fresh(88)).map((c) => c.id)).toEqual(ids);
  });

  it("pending 事件自动选第一项、清 pending 并记真实标题", () => {
    const s = fresh();
    const event = EVENTS[0];
    if (!event) throw new Error("no event fixture");
    s.events.pending = { id: event.id, absDay: 0 };
    const r = runDay(s, "open_regular");
    expect(r.state.events.pending).toBeNull();
    expect(r.report.events).toContain(event.title);
    expect(r.state.day).toBe(2);
  });

  it("跨月日打烊会结月并在事实里报 settledMonth", () => {
    const s = fresh();
    s.month = 0;
    s.day = 30;
    const r = runDay(s, "open_regular");
    expect(r.report.settledMonth).toBe(true);
    expect(r.state.month).toBe(1);
    expect(r.state.day).toBe(1);
  });

  it("maxMinutes 上限会抛错且不改输入", () => {
    const s = fresh();
    const before = JSON.stringify(s);
    expect(() => runDay(s, "open_regular", { maxMinutes: 5 })).toThrowError(/上限/);
    expect(JSON.stringify(s)).toBe(before);
  });

  it("fireOnce 最多两次，无动作不消耗且输入不变", () => {
    const s = fresh();
    const before = JSON.stringify(s);
    const one = fireOnce(s, 0);
    expect(one.used).toBe(true);
    expect(JSON.stringify(s)).toBe(before);
    if (!one.used) throw new Error("first fire should be usable");
    const two = fireOnce(one.state, 1);
    expect(two.used === false || JSON.stringify(two.state) !== JSON.stringify(one.state)).toBe(true);
    const stop = fireOnce(s, 2);
    expect(stop.used).toBe(false);
    expect(stop.state).toBe(s);
    const none = fireOnce(fresh(), 0);
    expect(none.used).toBe(true);
  });

  it("模板非空、≤80 字、无阿拉伯数字与 emoji；中文数字覆盖零和万", () => {
    const r = runDay(fresh(), "open_regular");
    const m = morningTemplate(r.report);
    const e = eveningTemplate(r.report);
    const all = [m.greet, ...m.brief, e.headline, e.body, e.best, e.hook, ...e.hotlist];
    for (const text of all) {
      expect(text.trim().length).toBeGreaterThan(0);
      expect(text.length).toBeLessThanOrEqual(80);
      expect(text).not.toMatch(/[0-9]/);
      expect(text).not.toMatch(/[\u{1f000}-\u{1faff}]/u);
    }
    expect(cnNumber(0)).toBe("零");
    expect(cnNumber(20)).toBe("二十");
    expect(cnNumber(10020)).toBe("一万零二十");
    expect(e.hotlist.length).toBeGreaterThan(0);
  });

  it("同一状态重复 runDay 同值；再 clone 同牌仍相等", () => {
    const s = fresh(7);
    const a = runDay(s, "two_toppings");
    const b = runDay(structuredClone(s), "two_toppings");
    expect(JSON.stringify(a)).toBe(JSON.stringify(b));
  });

  it("score/cashDelta/cash 来自真实 sim 结果", () => {
    const s = fresh(99);
    const r = runDay(s, "sour_up");
    expect(Number.isInteger(r.report.score)).toBe(true);
    expect(r.report.cash).toBe(r.state.cash);
    expect(Number.isInteger(r.report.cashDelta)).toBe(true);
    expect(r.report.topDish.length).toBeGreaterThan(0);
  });

  it("日结后的 state 能直接再跑下一天，连续确定性", () => {
    const first = runDay(fresh(123), "open_regular");
    const again = runDay(first.state, "sour_up");
    expect(again.report.day).toBe(2);
    expect(again.state.day).toBe(3);
    expect(again.state.phase).toBe("prep");
  });

  it("添火次数由 runDay 在开门后按既有动作重放，刷新重算同值且首日不误结月", () => {
    const s = fresh(41);
    const before = JSON.stringify(s);
    const one = runDay(s, "open_regular", { fireUsed: 1 });
    const twice = runDay(s, "open_regular", { fireUsed: 1 });
    expect(JSON.stringify(s)).toBe(before);
    expect(one.firesApplied).toBe(1);
    expect(one.fireLabels?.[0]).toContain("招呼熟客");
    expect(JSON.stringify(twice)).toBe(JSON.stringify(one));
    expect(one.report.settledMonth).toBe(false);
    expect(one.state.months).toEqual([]);
  });
});
