import { describe, expect, it } from "vitest";
import { CardUnavailableError, LIVE_MINUTES, LIVE_PACE, paceFromQuery, startLiveDay, type LiveDay } from "../src/flow/liveDay";
import { runDay } from "../src/flow/runDay";
import { EVENTS_BY_ID } from "../src/data/events";
import { resolveEvent } from "../src/sim/events";
import { createInitialState, openShop, tickMinute, type GameState } from "../src/sim/state";

function fresh(seed = 20261221): GameState {
  const s = createInitialState("mb86-test-player", seed);
  s.phase = "prep";
  return s;
}

function drive(live: LiveDay): void {
  let guard = 0;
  while (!live.done) {
    expect(live.tick()).toBe(!live.done);
    guard += 1;
    if (guard > LIVE_MINUTES + 10) throw new Error("live controller did not settle");
  }
}

describe("MB86 liveDay: same clock, same accounts", () => {
  it("three pace stops multiply to the same 120 sim minutes", () => {
    for (const pace of Object.values(LIVE_PACE)) {
      expect(pace.seconds * pace.speed).toBeCloseTo(LIVE_MINUTES, 10);
    }
    expect(LIVE_PACE).toEqual({
      slow: { seconds: 60, speed: 2 },
      std: { seconds: 40, speed: 3 },
      fast: { seconds: 25, speed: 4.8 },
    });
  });

  it("paceFromQuery reads only known stops and falls back to standard", () => {
    expect(paceFromQuery("?livepace=slow")).toBe("slow");
    expect(paceFromQuery("?livepace=fast")).toBe("fast");
    expect(paceFromQuery("?livepace=std")).toBe("std");
    expect(paceFromQuery("?livepace=warp")).toBe("std");
    expect(paceFromQuery("")).toBe("std");
  });

  it("day 1, 2 and 3 regular plan: report and state deep-equal runDay at every step", () => {
    const initial = fresh();
    const snapshot = JSON.stringify(initial);
    let liveState = initial;
    let refState = initial;
    for (let d = 0; d < 3; d += 1) {
      const live = startLiveDay(liveState, "open_regular", { fireUsed: 0 });
      drive(live);
      const got = live.finish();
      const ref = runDay(refState, "open_regular", { fireUsed: 0 });
      expect(got.report).toEqual(ref.report);
      expect(got.state).toEqual(ref.state);
      expect(got.beats).toEqual(ref.beats);
      expect(got.report.day).toBe(d + 1);
      expect(got.state.day).toBe(d + 2);
      expect(got.state.phase).toBe("prep");
      expect(got.state.dayReport).toBeNull();
      liveState = got.state;
      refState = ref.state;
    }
    expect(JSON.stringify(initial)).toBe(snapshot);
  });

  it("a confident price card and a recipe card keep the same books", () => {
    for (const id of ["sour_up", "one_more_yuan", "two_toppings"]) {
      const input = fresh();
      const before = JSON.stringify(input);
      const live = startLiveDay(input, id, { fireUsed: 0 });
      drive(live);
      expect(live.finish()).toEqual(runDay(input, id, { fireUsed: 0 }));
      expect(JSON.stringify(input)).toBe(before);
    }
  });

  it("finish halfway fills in the remaining minutes and equals uninterrupted ticking", () => {
    const input = fresh(73);
    const before = JSON.stringify(input);
    const full = startLiveDay(input, "open_regular", { fireUsed: 0 });
    drive(full);
    const partial = startLiveDay(input, "open_regular", { fireUsed: 0 });
    for (let i = 0; i < 37; i += 1) partial.tick();
    expect(partial.done).toBe(false);
    expect(partial.minutes).toBeLessThan(LIVE_MINUTES);
    const early = partial.finish();
    expect(early).toEqual(full.finish());
    expect(JSON.stringify(input)).toBe(before);
  });

  it("finish is idempotent and later ticks cannot settle a second day", () => {
    const live = startLiveDay(fresh(91), "open_regular", { fireUsed: 0 });
    const one = live.finish();
    const frozen = JSON.stringify(one.state.report ?? null);
    const two = live.finish();
    expect(two).toBe(one);
    expect(JSON.stringify(two.state)).toBe(JSON.stringify(one.state));
    expect(JSON.stringify(two.state.dayReport ?? null)).toBe(frozen);
    expect(live.tick()).toBe(false);
    expect(live.finish()).toBe(one);
    expect(live.state.day).toBe(2);
  });

  it("ticks are real sim minutes: served at 30/60/90 matches an independent sim loop", () => {
    const input = fresh();
    const live = startLiveDay(input, "open_regular", { fireUsed: 0 });
    expect(live.minutes).toBe(0);
    const ref = structuredClone(input);
    expect(openShop(ref)).toBe(true);
    const readings: Array<[number, number]> = [];
    for (const minute of [30, 60, 90]) {
      while (live.minutes < minute) live.tick();
      while (live.minutes < minute) live.tick();
      while (ref.flow.minuteOfDay < minute) {
        const pending = ref.events.pending;
        if (pending) {
          expect(EVENTS_BY_ID.has(pending.id) || pending.id.length > 0).toBe(true);
          expect(resolveEvent(ref, 0)).not.toBeNull();
          continue;
        }
        if (!tickMinute(ref)) break;
      }
      expect(live.minutes).toBe(minute);
      expect(live.state.flow.minuteOfDay).toBe(ref.flow.minuteOfDay);
      expect(live.state.flow.servedToday).toBe(ref.flow.servedToday);
      expect(live.state.flow.revenueToday).toBe(ref.flow.revenueToday);
      expect(live.state.cash).toBe(ref.cash);
      readings.push([minute, live.state.flow.servedToday]);
    }
    expect(readings[0]![1]).toBeGreaterThan(0);
    expect(readings[1]![1]).toBeGreaterThan(readings[0]![1]);
    expect(readings[2]![1]).toBeGreaterThan(readings[1]![1]);
  });

  it("start opens the shop without pre-running any minute", () => {
    const input = fresh();
    const live = startLiveDay(input, "sour_up", { fireUsed: 0 });
    expect(live.minutes).toBe(0);
    expect(live.state.phase).toBe("open");
    expect(live.state.flow.minuteOfDay).toBe(0);
    expect(live.state.flow.servedToday).toBe(0);
    expect(live.state.dayReport).toBeNull();
    expect(input.phase).toBe("prep");
  });

  it("invalid and unavailable plans throw the shared CardUnavailableError immediately", () => {
    expect(() => startLiveDay(fresh(), "not-a-card")).toThrowError(CardUnavailableError);
    const opening = fresh();
    opening.recipe.toppings = ["top.sourbamboo", "top.douchi"];
    expect(() => startLiveDay(opening, "two_toppings", { fireUsed: 0 })).toThrowError(CardUnavailableError);
    expect(opening.phase).toBe("prep");
  });

  it("settled state ignores extra ticks and keeps its day-2 boundary", () => {
    const live = startLiveDay(fresh(20261223), "open_regular", { fireUsed: 0 });
    drive(live);
    const report = JSON.stringify(live.state.dayReport);
    const atEnd = JSON.stringify(live.state);
    for (let i = 0; i < 20; i += 1) expect(live.tick()).toBe(false);
    expect(JSON.stringify(live.state)).toBe(atEnd);
    expect(JSON.stringify(live.state.dayReport)).toBe(report);
  });
});
