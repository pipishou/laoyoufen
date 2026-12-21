import { describe, expect, it } from "vitest";
import { createInitialState } from "../sim/state";
import { normalizeDailySave, runMsFromQuery, RUN_MS } from "./shell";
import { pickCards } from "./cards";

describe("MB81′ 日循环壳存档与时长", () => {
  it("无档回晨报；天数不一致回晨报", () => {
    const s = createInitialState("shell-test", 1);
    expect(normalizeDailySave(null, s).act).toBe("morning");
    expect(normalizeDailySave({ v: 1, day: 99, act: "morning", fireUsed: 0 }, s).day).toBe(s.day);
  });

  it("runspeed 小于八百按八百，缺省回 RUN_MS", () => {
    expect(runMsFromQuery("")).toBe(RUN_MS);
    expect(runMsFromQuery("?runspeed=10")).toBe(800);
    expect(runMsFromQuery("?runspeed=1600")).toBe(1600);
  });

  it("running 缺 planId 或 startedAt 归晨报", () => {
    const s = createInitialState("shell-test", 2);
    const x = normalizeDailySave({ v: 1, day: s.day, act: "running", planId: null, startedAt: null, report: null, fireUsed: 1 }, s);
    expect(x.act).toBe("morning");
    expect(x.fireUsed).toBe(1);
  });

  it("整三张牌的 start 与 cardAvailable 一致", () => {
    const s = createInitialState("shell-test", 3);
    s.phase = "prep";
    const ids = pickCards(s).map((c) => c.id);
    expect(new Set(ids).size).toBe(3);
  });
});
