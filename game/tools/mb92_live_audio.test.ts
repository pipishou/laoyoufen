import { describe, expect, it } from "vitest";
import {
  LIVE_BUS_GAIN,
  LIVE_COOLDOWNS,
  LIVE_MAX_SOURCES,
  LIVE_MAX_VOICES,
  LIVE_PEAKS,
  createLiveAudio,
  shapeLiveGain,
  type LiveAudioOptions,
  type LiveAudioTrigger,
} from "../src/audio/liveAudio";

class FakeParam {
  value = 0;
  calls: Array<{ op: string; value: number; at: number }> = [];
  setValueAtTime(value: number, at: number): void {
    this.value = value;
    this.calls.push({ op: "set", value, at });
  }
  linearRampToValueAtTime(value: number, at: number): void {
    this.value = value;
    this.calls.push({ op: "linear", value, at });
  }
  exponentialRampToValueAtTime(value: number, at: number): void {
    this.value = value;
    this.calls.push({ op: "exp", value, at });
  }
  cancelScheduledValues(at: number): void {
    this.calls.push({ op: "cancel", value: 0, at });
  }
}

class FakeNode {
  connections: FakeNode[] = [];
  disconnects = 0;
  connect(to: FakeNode): FakeNode {
    this.connections.push(to);
    return to;
  }
  disconnect(): void {
    this.disconnects += 1;
  }
}

class FakeGain extends FakeNode {
  gain = new FakeParam();
}

class FakeSource extends FakeNode {
  starts: number[] = [];
  stops: number[] = [];
  throwOnStart = false;
  throwOnStop = false;
  start(at = 0): void {
    if (this.throwOnStart) throw new Error("start failed");
    this.starts.push(at);
  }
  stop(at = 0): void {
    if (this.throwOnStop) throw new Error("stop failed");
    this.stops.push(at);
  }
}

class FakeOsc extends FakeSource {
  type = "sine";
  frequency = new FakeParam();
}

class FakeFilter extends FakeNode {
  type = "lowpass";
  frequency = new FakeParam();
  Q = new FakeParam();
}

class FakeBuffer {
  data: Float32Array;
  duration: number;
  constructor(length: number, public sampleRate: number) {
    this.data = new Float32Array(length);
    this.duration = length / sampleRate;
  }
  getChannelData(): Float32Array { return this.data; }
}

class FakeSourceNode extends FakeSource {
  buffer: FakeBuffer | null = null;
}

class FakeCtx {
  state: "running" | "suspended" = "running";
  currentTime = 0;
  sampleRate = 1000;
  destination = new FakeNode();
  oscs: FakeOsc[] = [];
  gains: FakeGain[] = [];
  filters: FakeFilter[] = [];
  bufferSources: FakeSourceNode[] = [];
  buffers: FakeBuffer[] = [];
  resumeCalls = 0;
  resumeMode: "ok" | "reject" | "throw" = "ok";
  throwGainAfter = Infinity;
  createGain(): FakeGain {
    if (this.gains.length >= this.throwGainAfter) throw new Error("gain failed");
    const g = new FakeGain();
    this.gains.push(g);
    return g;
  }
  createOscillator(): FakeOsc { const o = new FakeOsc(); this.oscs.push(o); return o; }
  createBufferSource(): FakeSourceNode { const s = new FakeSourceNode(); this.bufferSources.push(s); return s; }
  createBiquadFilter(): FakeFilter { const f = new FakeFilter(); this.filters.push(f); return f; }
  createBuffer(_ch: number, length: number, sr: number): FakeBuffer { const b = new FakeBuffer(length, sr); this.buffers.push(b); return b; }
  resume(): Promise<void> {
    this.resumeCalls += 1;
    if (this.resumeMode === "throw") throw new Error("resume threw");
    if (this.resumeMode === "reject") return Promise.reject(new Error("resume rejected"));
    this.state = "running";
    return Promise.resolve();
  }
}

class FakeVisibility {
  hidden = false;
  listeners = new Set<() => void>();
  addEventListener(_name: string, fn: () => void): void { this.listeners.add(fn); }
  removeEventListener(_name: string, fn: () => void): void { this.listeners.delete(fn); }
  setHidden(next: boolean): void {
    this.hidden = next;
    for (const fn of this.listeners) fn();
  }
}

function harness(over: { ctx?: FakeCtx | null; hidden?: boolean; active?: boolean; options?: Partial<LiveAudioOptions> } = {}) {
  const ctx = over.ctx === undefined ? new FakeCtx() : over.ctx;
  const output = new FakeGain();
  const vis = new FakeVisibility();
  vis.hidden = Boolean(over.hidden);
  const state = { active: over.active ?? true, changes: 0 };
  const handle = createLiveAudio(ctx as unknown as AudioContext, {
    output: output as unknown as AudioNode,
    visibility: vis as unknown as Pick<Document, "hidden" | "addEventListener" | "removeEventListener">,
    isActive: () => state.active,
    onChange: () => { state.changes += 1; },
    ...over.options,
  });
  return { ctx, output, vis, state, handle };
}

const audioParamCalls = (p: FakeParam) => p.calls.map((x) => x.op);

describe("MB92 live audio · shape", () => {
  it("shapeLiveGain uses a smooth attack/hold/release and both ends meet the zero floor", () => {
    const p = new FakeParam();
    shapeLiveGain(p as unknown as AudioParam, 2, 0.04, 0.12, 0.01, 0.02);
    expect(audioParamCalls(p)).toEqual(["cancel", "set", "linear", "set", "exp"]);
    expect(p.calls[1]).toEqual({ op: "set", value: 0.0001, at: 2 });
    expect(p.calls[2]).toEqual({ op: "linear", value: 0.04, at: 2.01 });
    expect(p.calls[3]).toEqual({ op: "set", value: 0.04, at: 2.03 });
    expect(p.calls[4].op).toBe("exp");
    expect(p.calls[4].value).toBeLessThanOrEqual(0.0001);
    expect(p.calls[4].at).toBeCloseTo(2.12, 8);
  });
});

describe("MB92 live audio · availability and unlock ownership", () => {
  it("without WebAudio it is a silent safe shell and never throws or counts plays", () => {
    const { handle, ctx } = harness({ ctx: null });
    expect(ctx).toBeNull();
    expect(handle.stats()).toMatchObject({ state: "unavailable", available: false, activeVoices: 0, activeSources: 0, failed: 0 });
    expect(handle.trigger("sizzle")).toBe(false);
    expect(handle.trigger("bowl", { count: 2 })).toBe(false);
    expect(handle.trigger("coin", { amount: 12.5 })).toBe(false);
    expect(handle.setMuted(false)).toBeUndefined();
    expect(handle.resume()).toBe(false);
    expect(handle.stats()).toMatchObject({ gated: { sizzle: 1, bowl: 1, coin: 1 }, played: { sizzle: 0, bowl: 0, coin: 0 }, failed: 0, bowls: 2, coinEvents: 1, coinAmount: 12.5 });
    expect(() => handle.dispose()).not.toThrow();
    expect(() => handle.dispose()).not.toThrow();
    expect(handle.stats().state).toBe("disposed");
  });

  it("constructing the controller never creates or resumes an AudioContext", () => {
    const ctx = new FakeCtx();
    ctx.state = "suspended";
    const { handle, output } = harness({ ctx });
    expect(ctx.resumeCalls).toBe(0);
    expect(ctx.oscs.length).toBe(0);
    expect(ctx.bufferSources.length).toBe(0);
    expect(ctx.gains[0].gain.value).toBe(LIVE_BUS_GAIN);
    expect(ctx.gains[0].connections).toEqual([output]);
    expect(handle.resume()).toBe(true);
    expect(ctx.resumeCalls).toBe(1);
  });

  it("bus creation failure degrades to unavailable with zero thrown errors", () => {
    const ctx = new FakeCtx();
    ctx.throwGainAfter = 0;
    const { handle } = harness({ ctx });
    expect(handle.stats()).toMatchObject({ state: "unavailable", available: false, failed: 0 });
    expect(handle.trigger("bowl", { count: 3 })).toBe(false);
    expect(handle.stats()).toMatchObject({ gated: { bowl: 1 }, bowls: 3, failed: 0 });
  });

  it("disposed controller gates future triggers and disconnects its bus exactly once", () => {
    const { ctx, handle } = harness();
    const bus = ctx.gains[0];
    handle.trigger("bowl", { count: 1 });
    expect(handle.stats().activeVoices).toBe(1);
    handle.dispose();
    expect(bus.disconnects).toBe(1);
    expect(handle.stats()).toMatchObject({ state: "disposed", activeVoices: 0, activeSources: 0 });
    expect(handle.trigger("coin", { amount: 5 })).toBe(false);
    handle.dispose();
    expect(bus.disconnects).toBe(1);
    expect(handle.resume()).toBe(false);
    expect(handle.stats()).toMatchObject({ gated: { coin: 1 }, coinEvents: 1, coinAmount: 5 });
  });
});

describe("MB92 live audio · sound identity and restraint", () => {
  it("sizzle is one band-passed noise source with the exact soft peak and short envelope", () => {
    const { ctx, handle } = harness();
    expect(handle.trigger("sizzle")).toBe(true);
    expect(handle.trigger("sizzle")).toBe(false);
    expect(ctx.oscs.length).toBe(0);
    expect(ctx.bufferSources.length).toBe(1);
    expect(ctx.filters.length).toBe(1);
    expect(ctx.filters[0].type).toBe("bandpass");
    expect(ctx.filters[0].frequency.value).toBeGreaterThanOrEqual(900);
    expect(ctx.filters[0].frequency.value).toBeLessThan(950);
    expect(ctx.filters[0].Q.value).toBeCloseTo(0.8, 8);
    const src = ctx.bufferSources[0];
    expect(src.buffer?.duration).toBeCloseTo(0.24, 8);
    expect(src.starts).toEqual([0.004]);
    expect(src.stops).toEqual([0.244]);
    const voice = ctx.gains[1];
    expect(voice.gain.calls[2].value).toBe(LIVE_PEAKS.sizzle);
    expect(voice.gain.calls[1].value).toBeLessThanOrEqual(0.0001);
    expect(voice.gain.calls[voice.gain.calls.length - 1].value).toBeLessThanOrEqual(0.0001);
    expect(handle.stats()).toMatchObject({ played: { sizzle: 1 }, throttled: { sizzle: 1 }, activeVoices: 1, activeSources: 1, peakLocalGain: LIVE_PEAKS.sizzle });
  });

  it("bowl is a soft triangle body plus low-pass tick; count is for accounting only, never extra voices", () => {
    const { ctx, handle } = harness();
    expect(handle.trigger("bowl", { count: 9, eventId: 7 })).toBe(true);
    expect(ctx.oscs.length).toBe(1);
    expect(ctx.bufferSources.length).toBe(1);
    expect(ctx.oscs.every((o) => o.type === "triangle")).toBe(true);
    expect(ctx.oscs[0].frequency.calls[0].value).toBeGreaterThan(300);
    expect(ctx.oscs[0].frequency.calls[1].value).toBeLessThan(ctx.oscs[0].frequency.calls[0].value as number);
    expect(ctx.oscs[0].starts).toEqual([0.004]);
    expect(ctx.oscs[0].stops[0]).toBeGreaterThan(ctx.oscs[0].starts[0]);
    expect(ctx.filters[0].type).toBe("lowpass");
    expect(ctx.gains[1].gain.calls[2].value).toBeCloseTo(LIVE_PEAKS.bowl * 0.7, 8);
    expect(ctx.gains[2].gain.calls[2].value).toBeCloseTo(LIVE_PEAKS.bowl * 0.3, 8);
    expect(handle.stats()).toMatchObject({ played: { bowl: 1 }, bowls: 9, activeVoices: 1, activeSources: 2, peakSources: 2 });
  });

  it("coin is two short bright triangle strikes and amount affects neither tuning nor number of voices", () => {
    const a = harness();
    expect(a.handle.trigger("coin", { amount: 1, eventId: 3 })).toBe(true);
    const b = harness();
    expect(b.handle.trigger("coin", { amount: 999999, eventId: 99 })).toBe(true);
    expect(a.ctx.oscs.length).toBe(2);
    expect(b.ctx.oscs.length).toBe(2);
    expect(a.ctx.oscs.every((o) => o.type === "triangle")).toBe(true);
    expect(a.ctx.oscs[0].frequency.calls[0].value).toBe(1186);
    expect(a.ctx.oscs[1].frequency.calls[0].value).toBe(1714);
    expect(a.ctx.oscs[0].starts).toEqual([0.004]);
    expect(a.ctx.oscs[1].starts).toEqual([0.059]);
    expect(b.ctx.oscs[0].frequency.calls[0].value).toBe(a.ctx.oscs[0].frequency.calls[0].value);
    expect(b.ctx.oscs[1].frequency.calls[0].value).toBe(a.ctx.oscs[1].frequency.calls[0].value);
    expect(a.ctx.oscs[0].frequency.calls).toEqual(b.ctx.oscs[0].frequency.calls);
    expect(a.handle.stats()).toMatchObject({ coinEvents: 1, coinAmount: 1, played: { coin: 1 }, peakLocalGain: LIVE_PEAKS.coin });
    expect(b.handle.stats()).toMatchObject({ coinEvents: 1, coinAmount: 999999, played: { coin: 1 }, peakLocalGain: LIVE_PEAKS.coin });
    expect(LIVE_COOLDOWNS.coin).toBeGreaterThanOrEqual(0.16);
  });

  it("local peaks stay far below unity while all three identities are active together", () => {
    const { ctx, handle } = harness();
    expect(handle.trigger("sizzle")).toBe(true);
    expect(handle.trigger("bowl", { count: 1 })).toBe(true);
    expect(handle.trigger("coin", { amount: 8 })).toBe(true);
    const s = handle.stats();
    expect(s.peakVoices).toBe(3);
    expect(s.peakSources).toBe(5);
    expect(s.peakVoices).toBeLessThanOrEqual(LIVE_MAX_VOICES);
    expect(s.peakSources).toBeLessThanOrEqual(LIVE_MAX_SOURCES);
    expect(s.peakLocalGain).toBeCloseTo(LIVE_PEAKS.sizzle + LIVE_PEAKS.bowl + LIVE_PEAKS.coin, 8);
    expect(LIVE_BUS_GAIN * s.peakLocalGain).toBeLessThan(0.1);
    ctx.currentTime = 0.5;
    expect(handle.stats()).toMatchObject({ activeVoices: 0, activeSources: 0, peakVoices: 3, peakSources: 5 });
  });
});

describe("MB92 live audio · burst, dedupe and invalid input", () => {
  it("coalesces bursts, drops stale same-frame repeats and counts every real bowl", () => {
    const { ctx, handle } = harness();
    expect(handle.trigger("bowl", { count: 3, eventId: 101 })).toBe(true);
    expect(handle.trigger("bowl", { count: 4, eventId: 101 })).toBe(false); // exact duplicate is not counted as a new bowl
    expect(handle.trigger("bowl", { count: 2, eventId: 102 })).toBe(false);
    expect(handle.trigger("bowl", { count: 4, eventId: 103 })).toBe(false);
    expect(ctx.oscs.length).toBe(1);
    expect(handle.stats()).toMatchObject({ received: { bowl: 3 }, played: { bowl: 1 }, throttled: { bowl: 2 }, bowls: 9, duplicates: 1, activeVoices: 1 });
    ctx.currentTime = 0.13; // old voice is over; its cooldown is not
    expect(handle.trigger("bowl", { count: 1, eventId: 104 })).toBe(false);
    ctx.currentTime = LIVE_COOLDOWNS.bowl;
    expect(handle.trigger("bowl", { count: 1, eventId: 105 })).toBe(true);
    ctx.currentTime = 0.4;
    expect(handle.trigger("bowl", { count: 1, eventId: 101 })).toBe(false);
    expect(handle.stats()).toMatchObject({ bowls: 11, duplicates: 2, played: { bowl: 2 }, received: { bowl: 5 } });
  });

  it("deduplicates coin events by event id after the cooldown and does not add amount again", () => {
    const { ctx, handle } = harness();
    expect(handle.trigger("coin", { amount: 12.5, eventId: 8 })).toBe(true);
    ctx.currentTime = 1;
    expect(handle.trigger("coin", { amount: 12.5, eventId: 8 })).toBe(false);
    ctx.currentTime = 2;
    expect(handle.trigger("coin", { amount: 12.5, eventId: 9 })).toBe(true);
    expect(ctx.oscs.length).toBe(4);
    expect(handle.stats()).toMatchObject({ coinEvents: 2, coinAmount: 25, duplicates: 1, played: { coin: 2 } });
  });

  it("ignores malformed names/counts/amounts without corrupting accounting", () => {
    const { handle } = harness();
    expect(handle.trigger("boom" as LiveAudioTrigger)).toBe(false);
    expect(handle.trigger("bowl", { count: 0 })).toBe(false);
    expect(handle.trigger("bowl", { count: Number.NaN })).toBe(false);
    expect(handle.trigger("bowl", { count: Number.POSITIVE_INFINITY })).toBe(false);
    expect(handle.trigger("coin", { amount: -1 })).toBe(false);
    expect(handle.trigger("coin", { amount: Number.NaN })).toBe(false);
    expect(handle.trigger("sizzle", { count: -2 })).toBe(false);
    expect(handle.stats()).toMatchObject({ invalid: 7, bowls: 0, coinEvents: 0, coinAmount: 0, played: { sizzle: 0, bowl: 0, coin: 0 } });
    expect(handle.trigger("bowl", { count: 2.9 })).toBe(true);
    expect(handle.stats().bowls).toBe(2);
  });

  it("enforces voice/source ceilings under injected worst-case burst without replay", () => {
    const { ctx, handle } = harness({ options: { cooldowns: { bowl: 0.05, coin: 0.01 }, limits: { maxVoices: 4, maxSources: 6 } } });
    expect(handle.trigger("bowl")).toBe(true); // 2 sources, 1 voice
    ctx.currentTime = 0.06;
    expect(handle.trigger("bowl", { count: 2 })).toBe(true); // previous still sounding: 4 sources, 2 voices
    ctx.currentTime = 0.10;
    const result = handle.trigger("coin", { amount: 7, eventId: 1 }); // would be 6 sources, 3 voices: allowed
    expect(result).toBe(true);
    ctx.currentTime = 0.115; // first bowl still has 1ms of tail, so all six sources are still live
    expect(handle.trigger("coin", { amount: 7, eventId: 2 })).toBe(false); // would exceed six sources
    expect(handle.trigger("bowl", { count: 3 })).toBe(false); // same ceiling
    expect(handle.stats()).toMatchObject({ activeSources: 6, activeVoices: 3, peakSources: 6, peakVoices: 3, bowls: 6, coinEvents: 2, coinAmount: 14 });
    expect(handle.stats().peakSources).toBeLessThanOrEqual(LIVE_MAX_SOURCES);
    ctx.currentTime = 1;
    handle.setMuted(true);
    ctx.currentTime = 2;
    handle.setMuted(false);
    expect(handle.stats()).toMatchObject({ activeVoices: 0, activeSources: 0 });
    expect(ctx.oscs.length).toBe(4); // two bowls + one coin = four oscillators; dropped sounds never replayed
  });

  it("a failed source start is counted, rolled back and the next allowed sound still works", () => {
    const { ctx, handle } = harness();
    const realOsc = ctx.createOscillator.bind(ctx);
    let first = true;
    ctx.createOscillator = () => {
      const osc = realOsc();
      if (first) { first = false; osc.throwOnStart = true; }
      return osc;
    };
    expect(handle.trigger("bowl", { count: 2 })).toBe(false);
    expect(handle.stats()).toMatchObject({ failed: 1, played: { bowl: 0 }, bowls: 2, activeVoices: 0, activeSources: 0 });
    expect(handle.trigger("bowl", { count: 1 })).toBe(true);
    expect(handle.stats()).toMatchObject({ failed: 1, played: { bowl: 1 }, bowls: 3, activeVoices: 1, activeSources: 2 });
  });
});

describe("MB92 live audio · mute, visibility and disposal", () => {
  it("muting stops currently sounding voices, gates new ones, keeps accounting, and unmute never replays", () => {
    const { ctx, handle, state } = harness();
    expect(handle.trigger("bowl", { count: 4, eventId: 1 })).toBe(true);
    const before = handle.stats();
    handle.setMuted(true);
    expect(ctx.oscs.every((o) => o.stops.length > 0)).toBe(true);
    expect(handle.stats()).toMatchObject({ state: "muted", muted: true, activeVoices: 0, activeSources: 0 });
    ctx.currentTime = 1;
    expect(handle.trigger("coin", { amount: 25, eventId: 2 })).toBe(false);
    expect(handle.trigger("bowl", { count: 2, eventId: 3 })).toBe(false);
    expect(ctx.oscs.length).toBe(1); // only the first bowl's body oscillator; no sounds created while muted
    handle.setMuted(false);
    expect(handle.stats()).toMatchObject({ state: "unlocked", activeVoices: 0, gated: { coin: 1, bowl: 1 }, bowls: 6, coinEvents: 1, coinAmount: 25 });
    expect(ctx.oscs.length).toBe(1);
    ctx.currentTime = 2;
    expect(handle.trigger("bowl", { count: 1 })).toBe(true);
    expect(state.changes).toBe(2);
  });

  it("hidden tab suspends and drops sounds; visible resumes only future triggers when still active", () => {
    const { ctx, handle, vis, state } = harness();
    handle.trigger("sizzle");
    vis.setHidden(true);
    expect(handle.stats()).toMatchObject({ state: "suspended", activeVoices: 0, activeSources: 0 });
    ctx.currentTime = 1;
    expect(handle.trigger("bowl", { count: 3 })).toBe(false);
    expect(handle.stats()).toMatchObject({ bowls: 3, gated: { bowl: 1 }, played: { sizzle: 1, bowl: 0 } });
    vis.setHidden(false);
    expect(handle.stats().state).toBe("unlocked");
    expect(ctx.oscs.length).toBe(0);
    expect(handle.trigger("bowl", { count: 1 })).toBe(true);
    expect(state.changes).toBeGreaterThan(0);
  });

  it("visibility while not running, or muted, does not resume or make sound", () => {
    const { ctx, handle, vis, state } = harness();
    state.active = false;
    vis.setHidden(true);
    vis.setHidden(false);
    expect(handle.stats().state).toBe("suspended");
    expect(handle.resume()).toBe(false);
    state.active = true;
    handle.setMuted(true);
    vis.setHidden(true);
    vis.setHidden(false);
    expect(handle.stats().state).toBe("muted");
    expect(ctx.oscs.length).toBe(0);
    expect(handle.trigger("coin", { amount: 3 })).toBe(false);
    expect(handle.stats()).toMatchObject({ gated: { coin: 1 }, coinEvents: 1, coinAmount: 3 });
  });

  it("explicit resume distinguishes a rejected context promise from a thrown call", async () => {
    const a = harness();
    a.handle.suspend();
    a.ctx.state = "suspended";
    a.ctx.resumeMode = "reject";
    expect(a.handle.resume()).toBe(true);
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(a.handle.stats()).toMatchObject({ suspended: false, gated: { sizzle: 0 }, resumeRejects: 1 });
    expect(a.handle.trigger("sizzle")).toBe(true);

    const b = harness();
    b.ctx.state = "suspended";
    b.ctx.resumeMode = "throw";
    expect(b.handle.resume()).toBe(false);
    expect(b.handle.stats().resumeRejects).toBe(1);
  });

  it("dispose removes the visibility listener and stops active tails exactly once", () => {
    const { ctx, handle, vis } = harness();
    handle.trigger("coin", { amount: 5 });
    expect(vis.listeners.size).toBe(1);
    handle.dispose();
    expect(vis.listeners.size).toBe(0);
    expect(ctx.oscs.every((o) => o.stops.length >= 1)).toBe(true);
    vis.setHidden(true);
    vis.setHidden(false);
    expect(handle.stats()).toMatchObject({ state: "disposed", activeVoices: 0, activeSources: 0 });
  });
});
