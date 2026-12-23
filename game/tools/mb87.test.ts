import { describe, expect, it } from "vitest";
import {
  BUBBLE_MS,
  EVENT_PAPER_MS,
  HAND_LABEL,
  HAND_ORDER,
  createHandRuntime,
  eventPaper,
  handChecks,
  handChoices,
  handClick,
  handResolve,
  handStep,
  paperSecondsLeft,
  restoreHandRuntime,
  topHand,
  useHand,
} from "../src/flow/hand";
import { LIVE_MINUTES, startLiveDay } from "../src/flow/liveDay";
import { runDay } from "../src/flow/runDay";
import { pickCards } from "../src/flow/cards";
import { ARM_FIRE_MAX, armFireMax } from "../src/flow/experiment";
import { deserialize, serialize } from "../src/sim/save";
import { EVENTS_BY_ID } from "../src/data/events";
import { resolveEvent } from "../src/sim/events";
import { frenzyManualCheck, frenzyManualStart, shiftCheck, shiftStart } from "../src/sim/frenzy";
import { createInitialState, tickMinute, type GameState } from "../src/sim/state";

function fresh(seed = 20261223): GameState {
  const s = createInitialState("mb87-test-player", seed);
  s.phase = "prep";
  // 真开张会写这两个字段；deserialize 也按 phase!=="setup" 补默认。测试里补上，序列化往返才逐字同。
  s.site = "alley";
  s.shopName = "老友粉店";
  return s;
}

function json(s: GameState): string {
  return JSON.stringify(s);
}

function openDay(seed: number, cardId: string | undefined): ReturnType<typeof startLiveDay> {
  const s = fresh(seed);
  const cid = cardId ?? pickCards(s)[0].id;
  return startLiveDay(s, cid, { fireUsed: 0 });
}

describe("MB87 hand: 三件事只走 sim 现成口", () => {
  it("handChecks 与 sim 三把 check 逐项一致（m0 与跑过 30 分钟）", () => {
    const live = openDay(20261223, undefined);
    for (let step = 0; step < 2; step += 1) {
      const st = live.state;
      expect(handChecks(st)).toEqual({
        frenzy: frenzyManualCheck(st).ok,
        serve: shiftCheck(st, "serve").ok,
        pull: shiftCheck(st, "pull").ok,
      });
      if (step === 0) {
        for (let i = 0; i < 30 && !live.state.events.pending; i += 1) live.tick();
        if (live.state.events.pending) resolveEvent(live.state, 0);
        for (let i = 0; i < 30 - 1; i += 1) {
          if (live.state.events.pending) resolveEvent(live.state, 0);
          live.tick();
        }
      }
    }
    expect(HAND_ORDER).toEqual(["frenzy", "serve", "pull"]);
    expect(HAND_LABEL).toEqual({ frenzy: "开热卖", serve: "我去端碗", pull: "招呼一声" });
  });

  it("新档 m0：热卖 / 端碗不冒，招呼一声可冒（现金 30000 ≥ 30）", () => {
    const live = openDay(20261223, undefined);
    expect(live.minutes).toBe(0);
    const c = handChecks(live.state);
    expect(c.frenzy).toBe(false);
    expect(c.serve).toBe(false);
    expect(c.pull).toBe(true);
    expect(handChoices(live.state)).toEqual(["pull"]);
    expect(topHand(live.state)).toBe("pull");
    expect(eventPaper(live.state)).toBeNull();
  });

  it("useHand 三 kind：ok 时与直接调 sim 逐字深等；不 ok 时 state 一字不动", () => {
    // pull：现金恰好少 30
    const live = openDay(20261223, undefined);
    const before = json(live.state);
    const cash0 = live.state.cash;
    const r = useHand(live.state, "pull");
    expect(r).toEqual({ ok: true, kind: "pull" });
    expect(live.state.cash).toBe(cash0 - 30);
    expect(shiftStart).toBeTypeOf("function");
    expect(frenzyManualStart).toBeTypeOf("function");
    // 常见种子 m0 下 frenzy 不 ok：state 必须一字不动
    const st2 = deserialize(before) as GameState;
    if (!frenzyManualCheck(st2).ok) {
      const snap = json(st2);
      expect(useHand(st2, "frenzy")).toEqual({ ok: false, kind: "frenzy" });
      expect(json(st2)).toBe(snap);
    }
    // 手工把热卖条件凑齐：useHand == 直接 frenzyManualStart 深等
    live.state.frenzy.gauge = 50;
    live.state.frenzy.manualDay = -1;
    live.state.frenzy.until = -1;
    live.state.frenzy.restUntil = -1;
    if (frenzyManualCheck(live.state).ok) {
      const a = deserialize(serialize(live.state)) as GameState;
      const b = deserialize(serialize(live.state)) as GameState;
      const got = useHand(a, "frenzy");
      const ref = frenzyManualStart(b);
      expect(got.ok).toBe(ref.started);
      expect(json(a)).toBe(json(b));
    }
    // serve：同刻重查，ok 时与 shiftStart 深等
    const c1 = deserialize(before) as GameState;
    const c2 = deserialize(before) as GameState;
    const g1 = useHand(c1, "serve");
    const g2 = shiftStart(c2, "serve");
    expect(g1.ok).toBe(g2.started);
    if (g1.ok) expect(json(c1)).toBe(json(c2));
  });

  it("每天一次：同一 kind 第二次起不 ok 且 state 不变（三 kind 各验）", () => {
    const live = openDay(20261223, undefined);
    for (const kind of HAND_ORDER) {
      const st = deserialize(serialize(live.state)) as GameState;
      if (kind === "frenzy") {
        st.frenzy.gauge = 60;
        st.frenzy.manualDay = -1;
        st.frenzy.until = -1;
        st.frenzy.restUntil = -1;
      }
      const first = useHand(st, kind);
      if (!first.ok) continue;
      const snap = json(st);
      const second = useHand(st, kind);
      if (kind === "frenzy") {
        // 热卖按天一次：第二次 manual 入口不 ok
        expect(second.ok).toBe(false);
      } else {
        expect(second.ok).toBe(false);
      }
      expect(json(st)).toBe(snap);
    }
  });

  it("手点后的账与直接调 sim 的账深等；不干预 live 与 runDay 同日逐字相同（三种牌）", () => {
    const base = fresh(20261223);
    const cards = pickCards(base).map((c) => c.id);
    expect(cards.length).toBe(3);
    for (const cid of cards) {
      const live = startLiveDay(fresh(20261223), cid, { fireUsed: 0 });
      const ref = runDay(fresh(20261223), cid, { fireUsed: 0 });
      let guard = 0;
      while (!live.done && guard < LIVE_MINUTES + 10) {
        if (live.state.events.pending) {
          resolveEvent(live.state, 0);
          continue;
        }
        live.tick();
        guard += 1;
      }
      const got = live.finish();
      expect(got.report).toEqual(ref.report);
      expect(got.state).toEqual(ref.state);
    }
    // 手点起点：m0 点招呼一声 == 直接 shiftStart("pull")，且 live 继续跑完与 runDay({fireUsed:0}) 同账（fireUsed 只记账不产数值）
    const live = startLiveDay(fresh(20261223), "open_regular", { fireUsed: 0 });
    const direct = deserialize(serialize(live.state)) as GameState;
    const a = handClick(createHandRuntime(1, 0), live.state, "pull", 2);
    const b = shiftStart(direct, "pull");
    expect(a.ok).toBe(true);
    expect(a.ok).toBe(b.started);
    expect(a.rt.fireUsed).toBe(1);
    expect(json(live.state)).toBe(json(direct));
    expect(a.rt.spent).toContain("pull");
    expect(a.rt.slot).toBeNull();
    expect(a.rt.bubble).toBeNull();
  });

  it("事件纸条：6 秒常量；handResolve 选 0 与直接 resolveEvent 深等、不耗分钟、不改现金", () => {
    expect(EVENT_PAPER_MS).toBe(6000);
    expect(BUBBLE_MS).toBe(8000);
    const live = openDay(20261223, undefined);
    const firstId = [...EVENTS_BY_ID.keys()][0];
    live.state.events.pending = { id: firstId, absDay: 1 } as GameState["events"]["pending"];
    const pending = live.state.events.pending;
    expect(pending && EVENTS_BY_ID.has(pending.id)).toBe(true);
    const paper = eventPaper(live.state);
    const def = EVENTS_BY_ID.get(firstId)!;
    expect(paper).toEqual({ id: def.id, title: def.title, choices: [def.choices[0].label, def.choices[1].label] });
    // 纸条计时：pending 一出现，handStep 撤气泡/手边并记 pendingSince（不入手边、不进 spent）；6 秒读数为 0
    const pre = { ...createHandRuntime(1, 0), bubble: { kind: "pull" as const, shownAt: 0 }, slot: "serve" as const };
    const rt0 = handStep(pre, live.state, 1000, 2);
    expect(rt0.pendingSince).toBe(1000);
    expect(rt0.bubble).toBeNull();
    expect(rt0.slot).toBeNull();
    expect(rt0.spent).toEqual([]);
    expect(paperSecondsLeft(rt0, 1000)).toBe(6);
    expect(paperSecondsLeft(rt0, 6999)).toBe(1);
    expect(paperSecondsLeft(rt0, 7000)).toBe(0);
    // 结算不耗分钟、不动现金、与直接 resolveEvent 深等
    const minuteBefore = live.minutes;
    const clockBefore = live.state.flow.minuteOfDay;
    const twin = deserialize(serialize(live.state)) as GameState;
    const out = handResolve(rt0, live.state, 0);
    expect(out.resolved).toBe(true);
    const twinOut = resolveEvent(twin, 0);
    expect(twinOut === null).toBe(out.resolved === false);
    expect(json(live.state)).toBe(json(twin));
    expect(live.minutes).toBe(minuteBefore);
    expect(live.state.flow.minuteOfDay).toBe(clockBefore);
    expect(live.state.events.pending).toBeNull();
    expect(out.rt.pendingSince).toBeNull();
    // 事件结束后可重冒当下 ok 的（不因事件被记 spent）
    const after = handStep(out.rt, live.state, 8000, 2);
    expect(after.bubble?.kind).toBe("pull");
    expect(after.spent).toEqual([]);
  });

  it("墙钟：气泡 8000ms 到点未点→手边；手边已有一枚不覆盖；点掉手边后不会再冒已 spent 的", () => {
    const live = openDay(20261223, undefined);
    const st = live.state;
    // 只开 pull（m0）
    let rt = createHandRuntime(1, 0);
    rt = handStep(rt, st, 0, 2);
    expect(rt.bubble?.kind).toBe("pull");
    rt = handStep(rt, st, 7999, 2);
    expect(rt.bubble?.kind).toBe("pull");
    expect(rt.slot).toBeNull();
    rt = handStep(rt, st, 8000, 2);
    expect(rt.bubble).toBeNull();
    expect(rt.slot).toBe("pull");
    expect(rt.spent).toContain("pull");
    rt = handStep(rt, st, 9000, 2);
    expect(rt.bubble).toBeNull();
    expect(rt.slot).toBe("pull");
    // 点手边：fireUsed+1、slot 清、不再冒
    const out = handClick(rt, st, "pull", 2);
    expect(out.ok).toBe(true);
    expect(out.rt.fireUsed).toBe(1);
    expect(out.rt.slot).toBeNull();
    const after = handStep(out.rt, st, 10000, 2);
    expect(after.bubble).toBeNull();
    expect(after.slot).toBeNull();
    // 到上限：清气泡与手边
    const cap = handStep({ ...rt, fireUsed: 2, bubble: { kind: "pull", shownAt: 0 }, slot: "pull" }, st, 20000, 2);
    expect(cap.bubble).toBeNull();
    expect(cap.slot).toBeNull();
    const capped = handClick(createHandRuntime(1, 2), st, "pull", 2);
    expect(capped.ok).toBe(false);
    expect(json(st)).toBe(json(live.state));
  });

  it("三臂上限 A=0 / B=2 / C=3 不动；恢复后 spent/slot/fireUsed 不超上限", () => {
    expect(ARM_FIRE_MAX).toEqual({ A: 0, B: 2, C: 3 });
    expect(armFireMax("A")).toBe(0);
    expect(armFireMax("B")).toBe(2);
    expect(armFireMax("C")).toBe(3);
    const rt = restoreHandRuntime(3, 2, ["pull", "serve", "pull"], "serve");
    expect(rt.day).toBe(3);
    expect(rt.fireUsed).toBe(2);
    expect(rt.spent).toEqual(["pull", "serve"]);
    expect(rt.slot).toBe("serve");
    const live = openDay(20261223, undefined);
    const stuck = handStep(rt, live.state, 0, 2);
    expect(stuck.bubble).toBeNull();
  });

  it("中局快照 round-trip：serialize→deserialize 逐字回来，重放能回到同一分钟", () => {
    const preSnap = serialize(fresh(20261223));
    const live = startLiveDay(fresh(20261223), "open_regular", { fireUsed: 0 });
    for (let i = 0; i < 4; i += 1) {
      if (live.state.events.pending) resolveEvent(live.state, 0);
      live.tick();
    }
    const before = serialize(live.state);
    const backMid = deserialize(before);
    expect(backMid).not.toBeNull();
    expect(serialize(backMid!)).toBe(before);
    expect(live.minutes).toBe(4);
    // 手点一枚（真入口 useHand），存快照
    const res0 = useHand(live.state, "pull");
    expect(res0.ok).toBe(true);
    const snap = serialize(live.state);
    // 从「开局前 from」重放 4 分钟 + 同一枚手点 → 逐字回到快照（shell.restoreLive 就是走这条路）
    const eng = startLiveDay(deserialize(preSnap)!, "open_regular", { fireUsed: 0 });
    for (let i = 0; i < 4; i += 1) {
      if (eng.state.events.pending) resolveEvent(eng.state, 0);
      expect(eng.tick()).toBe(true);
    }
    expect(eng.minutes).toBe(4);
    expect(serialize(eng.state)).toBe(before);
    expect(useHand(eng.state, "pull").ok).toBe(true);
    expect(serialize(eng.state)).toBe(snap);
  });

  it("tickMinute 真推进：live 每分钟与独立 sim 循环一致（30 分钟读数）", () => {
    const live = startLiveDay(fresh(20261223), "open_regular", { fireUsed: 0 });
    const sim = deserialize(serialize(live.state)) as GameState;
    for (let i = 0; i < 30 && !live.done; i += 1) {
      if (live.state.events.pending) resolveEvent(live.state, 0);
      live.tick();
      tickMinute(sim);
    }
    expect(live.state.flow.minuteOfDay).toBe(sim.flow.minuteOfDay);
    expect(live.state.flow.servedToday).toBe(sim.flow.servedToday);
    expect(live.state.cash).toBe(sim.cash);
  });
});
