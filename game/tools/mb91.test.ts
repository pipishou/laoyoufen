/*
  批 MB91′ 看得见的锅气 · 副窗2 / fork52 单测。

  范围：
  - render/liveFx.ts 纯函数：liveViewOf（只读真实字段，不假造热度）/ diffLiveView（缺字段空、确定性序号、无时间随机）
  - createLiveFx：固定池 80、落碗/进账粒子、Canvas2D 缺失/抛错整模块关闭、
    prefers-reduced-motion 不建粒子、document.hidden 暂停与恢复、dispose 清监听、幂等、确定性。
*/
import { afterEach, describe, expect, it, vi } from "vitest";
import { createInitialState, type GameState } from "../src/sim/state";
import {
  LIVE_FX_POOL_MAX,
  createLiveFx,
  diffLiveView,
  liveViewOf,
  type LiveFxEvent,
  type LiveView,
} from "../src/render/liveFx";

afterEach(() => {
  vi.unstubAllGlobals();
  activeRaf = null;
});

function V(over: Partial<LiveView> = {}): LiveView {
  return { minute: 60, served: 10, revenue: 100, queue: 2, settled: false, ...over };
}

const CASH_COLORS = ["#ffc845", "#f2a33c"];
const BOWL_COLORS = ["#fff8e6", "#f5e9cc", "#d05b4f"];

interface DrawCall {
  color: string;
  alpha: number;
  x: number;
  y: number;
  w: number;
  h: number;
}

function fakeCanvas(opts: { ctxNull?: boolean; getThrow?: boolean; drawThrow?: boolean } = {}) {
  const calls: DrawCall[] = [];
  let clears = 0;
  const style = { fill: "#000000", alpha: 1 };
  const ctx = {
    get fillStyle(): string {
      return style.fill;
    },
    set fillStyle(v: string) {
      style.fill = String(v);
    },
    get globalAlpha(): number {
      return style.alpha;
    },
    set globalAlpha(v: number) {
      style.alpha = v;
    },
    imageSmoothingEnabled: true,
    clearRect(): void {
      clears += 1;
    },
    fillRect(x: number, y: number, w: number, h: number): void {
      if (opts.drawThrow) throw new Error("injected draw failure");
      calls.push({ color: style.fill, alpha: style.alpha, x, y, w, h });
    },
  };
  const canvas = {
    width: 0,
    height: 0,
    clientWidth: 360,
    clientHeight: 480,
    dataset: {} as Record<string, string>,
    getContext(kind: string): typeof ctx | null {
      if (kind !== "2d") return null;
      if (opts.getThrow) throw new Error("injected getContext failure");
      if (opts.ctxNull) return null;
      return ctx;
    },
  };
  return { canvas: canvas as unknown as HTMLCanvasElement, raw: canvas, ctx, calls, clears: () => clears };
}

let activeRaf: { pending(): number; step(ts: number): void } | null = null;

function rafHandleStep(ts: number): void {
  activeRaf?.step(ts);
}

function rafPendingCount(): number {
  return activeRaf?.pending() ?? 0;
}

function installRaf() {
  let nextId = 1;
  const q = new Map<number, FrameRequestCallback>();
  const raf = (cb: FrameRequestCallback): number => {
    const id = nextId;
    nextId += 1;
    q.set(id, cb);
    return id;
  };
  const caf = (id: number): void => {
    q.delete(id);
  };
  vi.stubGlobal("requestAnimationFrame", raf);
  vi.stubGlobal("cancelAnimationFrame", caf);
  const env = {
    pending: (): number => q.size,
    step(ts: number): void {
      const list = Array.from(q.values());
      q.clear();
      for (const cb of list) cb(ts);
    },
  };
  activeRaf = env;
  return env;
}

function installDom(opts: { hidden?: boolean; reduced?: boolean } = {}) {
  const docL = new Map<string, Set<(ev?: unknown) => void>>();
  const winL = new Map<string, Set<(ev?: unknown) => void>>();
  const mqlL = new Map<string, Set<(ev?: unknown) => void>>();
  const add = (m: Map<string, Set<(ev?: unknown) => void>>, t: string, fn: (ev?: unknown) => void): void => {
    let s = m.get(t);
    if (!s) {
      s = new Set();
      m.set(t, s);
    }
    s.add(fn);
  };
  const remove = (m: Map<string, Set<(ev?: unknown) => void>>, t: string, fn: (ev?: unknown) => void): void => {
    m.get(t)?.delete(fn);
  };
  let hidden = !!opts.hidden;
  const mql = {
    matches: !!opts.reduced,
    media: "(prefers-reduced-motion: reduce)",
    addEventListener(t: string, fn: (ev?: unknown) => void): void {
      add(mqlL, t, fn);
    },
    removeEventListener(t: string, fn: (ev?: unknown) => void): void {
      remove(mqlL, t, fn);
    },
  };
  const doc = {
    get hidden(): boolean {
      return hidden;
    },
    addEventListener(t: string, fn: (ev?: unknown) => void): void {
      add(docL, t, fn);
    },
    removeEventListener(t: string, fn: (ev?: unknown) => void): void {
      remove(docL, t, fn);
    },
  };
  const win = {
    devicePixelRatio: 1,
    matchMedia(): typeof mql {
      return mql;
    },
    addEventListener(t: string, fn: (ev?: unknown) => void): void {
      add(winL, t, fn);
    },
    removeEventListener(t: string, fn: (ev?: unknown) => void): void {
      remove(winL, t, fn);
    },
  };
  vi.stubGlobal("document", doc);
  vi.stubGlobal("window", win);
  return {
    setHidden(v: boolean): void {
      hidden = v;
      for (const fn of Array.from(docL.get("visibilitychange") ?? [])) fn();
    },
    setMatches(v: boolean): void {
      mql.matches = v;
      for (const fn of Array.from(mqlL.get("change") ?? [])) fn({ matches: v });
    },
    fireWin(t: string): void {
      for (const fn of Array.from(winL.get(t) ?? [])) fn();
    },
    docListeners: (t: string): number => docL.get(t)?.size ?? 0,
    winListeners: (t: string): number => winL.get(t)?.size ?? 0,
    mqlListeners: (t: string): number => mqlL.get(t)?.size ?? 0,
  };
}

describe("MB91′ 阶段 1 · diffLiveView 纯函数", () => {
  it("01 null/undefined 快照 → 空数组，不抛错", () => {
    expect(diffLiveView(null, V())).toEqual([]);
    expect(diffLiveView(V(), undefined)).toEqual([]);
    expect(diffLiveView(null, null)).toEqual([]);
  });

  it("02 缺字段 / NaN / 字符串 / 非布尔 settled → 空数组", () => {
    expect(diffLiveView({ minute: 1 }, V())).toEqual([]);
    expect(diffLiveView(V(), { ...V(), served: Number.NaN })).toEqual([]);
    expect(diffLiveView(V(), { ...V(), revenue: "120" })).toEqual([]);
    expect(diffLiveView(V(), { ...V(), settled: "no" })).toEqual([]);
    expect(diffLiveView(V(), { ...V(), queue: Infinity })).toEqual([]);
  });

  it("03 一帧真增量：落碗→进账→队列，顺序与 seq 确定", () => {
    const ev = diffLiveView(
      V({ minute: 61, served: 10, revenue: 80, queue: 2 }),
      V({ minute: 62, served: 11, revenue: 88, queue: 1 }),
    );
    expect(ev).toEqual([
      { seq: 621, kind: "bowlServed", count: 1 },
      { seq: 622, kind: "cashIn", amount: 8 },
      { seq: 623, kind: "queueDelta", delta: -1 },
    ]);
  });

  it("04 heatTier 仅在两次都合法且变化时产出（当前 liveViewOf 从不给）", () => {
    expect(diffLiveView(V({ heatTier: 0 }), V({ heatTier: 1 }))).toEqual([
      { seq: 601, kind: "heatTier", tier: 1 },
    ]);
    expect(diffLiveView(V({ heatTier: 1 }), V({ heatTier: 1 }))).toEqual([]);
    expect(diffLiveView(V(), V())).toEqual([]);
    expect(diffLiveView(V({ heatTier: 1 }), V({ heatTier: 3 as unknown as 1 }))).toEqual([]);
  });

  it("05 多项同时变化时 heatTier 排最前，序号连续", () => {
    const ev = diffLiveView(
      V({ minute: 70, heatTier: 0, served: 5, revenue: 40, queue: 3 }),
      V({ minute: 70, heatTier: 2, served: 6, revenue: 46, queue: 5, settled: true }),
    );
    expect(ev.map((e) => e.kind)).toEqual(["heatTier", "bowlServed", "cashIn", "queueDelta", "settled"]);
    expect(ev.map((e) => e.seq)).toEqual([701, 702, 703, 704, 705]);
  });

  it("06 同一快照 / 分钟倒退 → 空数组（防刷新回放误喷）", () => {
    expect(diffLiveView(V(), V())).toEqual([]);
    expect(diffLiveView(V({ minute: 70 }), V({ minute: 69, served: 11 }))).toEqual([]);
  });

  it("07 一次出多碗只发一枚 bowlServed，count 为真增量；归零/负增量不发", () => {
    expect(diffLiveView(V({ served: 10 }), V({ served: 13 }))).toEqual([
      { seq: 601, kind: "bowlServed", count: 3 },
    ]);
    expect(diffLiveView(V({ served: 10 }), V({ served: 10 }))).toEqual([]);
    expect(diffLiveView(V({ served: 10 }), V({ served: 9 }))).toEqual([]);
  });

  it("08 收入支持小数金额；金额 0 / 负不发；结算只发一次", () => {
    expect(diffLiveView(V({ revenue: 10.1 }), V({ revenue: 10.35 }))).toEqual([
      { seq: 601, kind: "cashIn", amount: 0.25 },
    ]);
    expect(diffLiveView(V({ revenue: 10 }), V({ revenue: 10 }))).toEqual([]);
    expect(diffLiveView(V({ settled: false }), V({ settled: true }))).toEqual([
      { seq: 601, kind: "settled" },
    ]);
    expect(diffLiveView(V({ settled: true }), V({ settled: true }))).toEqual([]);
  });

  it("09 确定性：同一输入连调两次逐字段相同，seq = minute*10 + i", () => {
    const a = V({ minute: 63, served: 10, revenue: 80, queue: 2 });
    const b = V({ minute: 64, served: 12, revenue: 99, queue: 0 });
    const first = diffLiveView(a, b);
    const second = diffLiveView(a, b);
    expect(first).toEqual(second);
    expect(first.map((e) => e.seq)).toEqual([641, 642, 643]);
  });

  it("10 队列正变化、收入不动 → 仅 queueDelta", () => {
    expect(diffLiveView(V({ queue: 1 }), V({ queue: 4 }))).toEqual([
      { seq: 601, kind: "queueDelta", delta: 3 },
    ]);
  });

  it("11 liveViewOf 只读真实字段：served/revenue/queue/settled，且不返回 heatTier", () => {
    const base = createInitialState("mb91-unit", 164);
    const state = {
      ...base,
      phase: "open",
      dayReport: undefined,
      flow: {
        ...base.flow,
        minuteOfDay: 61,
        servedToday: 7,
        revenueToday: 88,
        customers: [{ status: "waiting" }, { status: "eating" }, { status: "waiting" }],
      },
    } as unknown as GameState;
    const view = liveViewOf(state);
    expect(view).toEqual({ minute: 61, served: 7, revenue: 88, queue: 2, settled: false });
    expect(Object.prototype.hasOwnProperty.call(view, "heatTier")).toBe(false);
    expect(liveViewOf(null as unknown as GameState)).toEqual({
      minute: 0,
      served: 0,
      revenue: 0,
      queue: 0,
      settled: false,
    });
  });

  it("12 结算判定：phase 离开 open 或 dayReport 出现即为 true", () => {
    const base = createInitialState("mb91-unit2", 164);
    expect(liveViewOf({ ...base, phase: "closing" } as unknown as GameState).settled).toBe(true);
    expect(liveViewOf({ ...base, phase: "open", dayReport: {} } as unknown as GameState).settled).toBe(true);
    expect(liveViewOf({ ...base, phase: "open", dayReport: undefined } as unknown as GameState).settled).toBe(false);
  });
});

describe("MB91′ 阶段 1 · createLiveFx 渲染器", () => {
  it("13 初始化：DPR 写画布尺寸、初始 idle 属性", () => {
    installRaf();
    const fc = fakeCanvas();
    const h = createLiveFx(fc.canvas, { width: 360, height: 480, dpr: 2 });
    expect(fc.raw.width).toBe(720);
    expect(fc.raw.height).toBe(960);
    expect(h.stats()).toEqual({ state: "idle", active: 0, frames: 0, spawned: 0 });
    expect(fc.raw.dataset.fxState).toBe("idle");
    h.dispose();
  });

  it("14 落碗事件：真的 spawn 亮点，跑一帧真的 fillRect（只用碗色，不用金色）", () => {
    installRaf();
    const fc = fakeCanvas();
    const h = createLiveFx(fc.canvas, { width: 360, height: 480, dpr: 1 });
    const ev: LiveFxEvent[] = [{ seq: 601, kind: "bowlServed", count: 1 }];
    h.apply(ev, 1000);
    const s = h.stats();
    expect(s.active).toBeGreaterThan(0);
    expect(s.spawned).toBe(5);
    expect(s.state).toBe("running");
    expect(fc.raw.dataset.fxState).toBe("running");
    rafHandleStep(1000);
    expect(h.stats().frames).toBe(1);
    expect(fc.calls.length).toBe(5);
    for (const c of fc.calls) {
      expect(BOWL_COLORS).toContain(c.color);
      expect(CASH_COLORS).not.toContain(c.color);
      expect(c.alpha).toBeGreaterThan(0);
      expect(c.x).toBeGreaterThanOrEqual(0);
      expect(c.x).toBeLessThanOrEqual(360);
      expect(c.y).toBeGreaterThanOrEqual(0);
      expect(c.y).toBeLessThanOrEqual(480);
    }
    h.dispose();
  });

  it("15 进账事件：至少 6 枚金色粒子，颜色全在进账金色系", () => {
    installRaf();
    const fc = fakeCanvas();
    const h = createLiveFx(fc.canvas, { width: 360, height: 480, dpr: 1 });
    h.apply([{ seq: 601, kind: "cashIn", amount: 30 }], 1000);
    expect(h.stats().active).toBeGreaterThanOrEqual(6);
    rafHandleStep(1000);
    expect(fc.calls.length).toBeGreaterThanOrEqual(6);
    for (const c of fc.calls) expect(CASH_COLORS).toContain(c.color);
    h.dispose();
  });

  it("16 固定池上限：灌 2000 次落碗也不超过 80 粒子", () => {
    installRaf();
    const fc = fakeCanvas();
    const h = createLiveFx(fc.canvas, { width: 360, height: 480, dpr: 1 });
    const events: LiveFxEvent[] = [];
    for (let i = 0; i < 50; i += 1) events.push({ seq: i + 1, kind: "bowlServed", count: 8 });
    h.apply(events, 1000);
    expect(h.stats().active).toBe(LIVE_FX_POOL_MAX);
    expect(h.stats().spawned).toBe(50 * 8 * 5);
    h.apply([{ seq: 9999, kind: "cashIn", amount: 100 }], 1010);
    expect(h.stats().active).toBe(LIVE_FX_POOL_MAX);
    h.dispose();
  });

  it("17 生命周期：粒子衰减完后自动 idle、无残留 rAF", () => {
    installRaf();
    const fc = fakeCanvas();
    const h = createLiveFx(fc.canvas, { width: 360, height: 480, dpr: 1 });
    h.apply([{ seq: 601, kind: "bowlServed", count: 1 }], 1000);
    let t = 1000;
    for (let i = 0; i < 120 && h.stats().active > 0; i += 1) {
      rafHandleStep(t);
      t += 16;
    }
    expect(h.stats().active).toBe(0);
    expect(h.stats().state).toBe("idle");
    expect(rafPendingCount()).toBe(0);
    expect(fc.raw.dataset.fxActive).toBe("0");
    h.dispose();
  });

  it("18 heatTier / queueDelta 不造假粒子；settled 清空并停 rAF", () => {
    installRaf();
    const fc = fakeCanvas();
    const h = createLiveFx(fc.canvas, { width: 360, height: 480, dpr: 1 });
    h.apply(
      [
        { seq: 1, kind: "heatTier", tier: 2 },
        { seq: 2, kind: "queueDelta", delta: 3 },
      ],
      1000,
    );
    expect(h.stats().active).toBe(0);
    expect(h.stats().spawned).toBe(0);
    expect(rafPendingCount()).toBe(0);
    h.apply([{ seq: 3, kind: "bowlServed", count: 1 }], 1010);
    expect(h.stats().active).toBeGreaterThan(0);
    h.apply([{ seq: 4, kind: "settled" }], 1020);
    expect(h.stats().active).toBe(0);
    expect(h.stats().state).toBe("idle");
    expect(rafPendingCount()).toBe(0);
    h.dispose();
  });

  it("19 prefers-reduced-motion: reduce → 不建粒子不调度，setReducedMotion(false) 后可恢复", () => {
    const raf = installRaf();
    installDom({ reduced: true });
    const fc = fakeCanvas();
    const h = createLiveFx(fc.canvas, { width: 360, height: 480, dpr: 1 });
    expect(h.stats().state).toBe("reduced");
    h.apply([{ seq: 1, kind: "bowlServed", count: 1 }], 1000);
    expect(h.stats().active).toBe(0);
    expect(h.stats().spawned).toBe(0);
    expect(raf.pending()).toBe(0);
    expect(fc.calls.length).toBe(0);
    // 运行中切换 reduce：清掉已有粒子并停 rAF
    h.setReducedMotion(false);
    expect(h.stats().state).toBe("idle");
    h.apply([{ seq: 2, kind: "bowlServed", count: 1 }], 1010);
    expect(h.stats().active).toBeGreaterThan(0);
    expect(raf.pending()).toBe(1);
    h.setReducedMotion(true);
    expect(h.stats().state).toBe("reduced");
    expect(h.stats().active).toBe(0);
    expect(raf.pending()).toBe(0);
    h.dispose();
  });

  it("20 matchMedia 的 change 事件在线切换 reduce，不重载也生效", () => {
    const raf = installRaf();
    const dom = installDom({ reduced: false });
    const fc = fakeCanvas();
    const h = createLiveFx(fc.canvas, { width: 360, height: 480, dpr: 1 });
    h.apply([{ seq: 1, kind: "cashIn", amount: 20 }], 1000);
    expect(h.stats().active).toBeGreaterThan(0);
    expect(raf.pending()).toBe(1);
    dom.setMatches(true);
    expect(h.stats().state).toBe("reduced");
    expect(h.stats().active).toBe(0);
    expect(raf.pending()).toBe(0);
    dom.setMatches(false);
    expect(h.stats().state).toBe("idle");
    h.apply([{ seq: 2, kind: "cashIn", amount: 20 }], 1020);
    expect(h.stats().active).toBeGreaterThan(0);
    expect(raf.pending()).toBe(1);
    h.dispose();
  });

  it("21 document.hidden → 暂停且不推进帧；恢复可见后续跑", () => {
    const raf = installRaf();
    const dom = installDom({ hidden: true });
    const fc = fakeCanvas();
    const h = createLiveFx(fc.canvas, { width: 360, height: 480, dpr: 1 });
    expect(h.stats().state).toBe("paused");
    h.apply([{ seq: 1, kind: "bowlServed", count: 1 }], 1000);
    expect(h.stats().active).toBe(0);
    expect(raf.pending()).toBe(0);
    dom.setHidden(false);
    h.apply([{ seq: 2, kind: "bowlServed", count: 1 }], 1010);
    expect(h.stats().state).toBe("running");
    expect(raf.pending()).toBe(1);
    raf.step(1020);
    const framesBefore = h.stats().frames;
    expect(framesBefore).toBe(1);
    dom.setHidden(true);
    expect(h.stats().state).toBe("paused");
    expect(raf.pending()).toBe(0);
    raf.step(1040);
    expect(h.stats().frames).toBe(framesBefore);
    dom.setHidden(false);
    expect(h.stats().state).toBe("running");
    expect(raf.pending()).toBe(1);
    raf.step(1050);
    expect(h.stats().frames).toBe(framesBefore + 1);
    h.dispose();
  });

  it("22 getContext 返回 null / 抛错 → 整模块 disabled，不抛错不调度", () => {
    const raf = installRaf();
    for (const opts of [{ ctxNull: true }, { getThrow: true }]) {
      const fc = fakeCanvas(opts);
      const h = createLiveFx(fc.canvas, { width: 360, height: 480 });
      expect(h.stats()).toEqual({ state: "disabled", active: 0, frames: 0, spawned: 0 });
      expect(fc.raw.dataset.fxState).toBe("disabled");
      expect(() => h.apply([{ seq: 1, kind: "bowlServed", count: 1 }], 1000)).not.toThrow();
      expect(() => h.setReducedMotion(true)).not.toThrow();
      expect(() => h.dispose()).not.toThrow();
      expect(raf.pending()).toBe(0);
    }
  });

  it("23 运行中绘制抛错 → failClosed 到 disabled，后续 apply 静默 no-op", () => {
    const raf = installRaf();
    const fc = fakeCanvas({ drawThrow: true });
    const h = createLiveFx(fc.canvas, { width: 360, height: 480, dpr: 1 });
    h.apply([{ seq: 1, kind: "bowlServed", count: 1 }], 1000);
    expect(raf.pending()).toBe(1);
    expect(() => raf.step(1010)).not.toThrow();
    expect(h.stats().state).toBe("disabled");
    expect(h.stats().active).toBe(0);
    expect(raf.pending()).toBe(0);
    expect(fc.raw.dataset.fxState).toBe("disabled");
    expect(() => h.apply([{ seq: 2, kind: "cashIn", amount: 10 }], 1020)).not.toThrow();
    expect(raf.pending()).toBe(0);
  });

  it("24 dispose 移除 visibility / resize / matchMedia 监听、清池停帧、可重复调用", () => {
    const raf = installRaf();
    const dom = installDom({ reduced: false });
    const fc = fakeCanvas();
    const h = createLiveFx(fc.canvas, { width: 360, height: 480, dpr: 1 });
    h.apply([{ seq: 1, kind: "bowlServed", count: 1 }], 1000);
    expect(raf.pending()).toBe(1);
    expect(dom.docListeners("visibilitychange")).toBe(1);
    expect(dom.winListeners("resize")).toBe(1);
    expect(dom.mqlListeners("change")).toBe(1);
    h.dispose();
    expect(h.stats().state).toBe("disabled");
    expect(h.stats().active).toBe(0);
    expect(raf.pending()).toBe(0);
    expect(dom.docListeners("visibilitychange")).toBe(0);
    expect(dom.winListeners("resize")).toBe(0);
    expect(dom.mqlListeners("change")).toBe(0);
    expect(fc.raw.dataset.fxState).toBe("disabled");
    expect(() => h.dispose()).not.toThrow();
    expect(() => h.apply([{ seq: 2, kind: "bowlServed", count: 1 }], 1020)).not.toThrow();
    expect(raf.pending()).toBe(0);
  });

  it("25 确定性：两个新实例跑同一串事件+同一帧时间 → 绘制序列逐项相同", () => {
    function runOnce(): DrawCall[] {
      const raf = installRaf();
      const fc = fakeCanvas();
      const h = createLiveFx(fc.canvas, { width: 360, height: 480, dpr: 1 });
      h.apply([{ seq: 1, kind: "bowlServed", count: 2 }], 1000);
      h.apply([{ seq: 2, kind: "cashIn", amount: 24 }], 1000);
      raf.step(1000);
      raf.step(1016);
      raf.step(1032);
      h.dispose();
      vi.unstubAllGlobals();
      return fc.calls.slice();
    }
    const a = runOnce();
    const b = runOnce();
    expect(a.length).toBeGreaterThan(0);
    expect(a).toEqual(b);
  });
});
