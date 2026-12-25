/**
 * 批 MB91′ 看得见的锅气 —— 营业幕纯表现层特效（只读视图，不写 sim）。
 *
 * 真实字段边界（见 docs/批MB91-锅气-2026-12-25.md）：
 *   营业期 state.flow 只有 minuteOfDay / servedToday / revenueToday / customers[].status，
 *   以及 state.phase / state.dayReport 的收市态；**没有真实锅温/起热/滚烫档位字段**。
 *   因此这里保留 heatTier 的事件形状与纯函数分支，但 liveViewOf 永不自造 heatTier，
 *   也绝不画蒸汽/火舌；只做真实可证的「落碗亮点/路径」与「收钱金色小点」。
 *
 * 无 Canvas2D、getContext 抛错、任何运行时绘制异常 → 整个模块静默降级为 noop，
 * 不向营业逻辑抛错、不影响已出碗/营收数值。
 */

import type { GameState } from "../sim/state";

export const LIVE_FX_POOL_MAX = 80;

export type HeatTier = 0 | 1 | 2;
export type LiveFxState = "idle" | "running" | "reduced" | "paused" | "disabled";

export interface LiveView {
  minute: number;
  served: number;
  revenue: number;
  queue: number;
  settled: boolean;
  /** 仅供未来真实烹饪热度字段接入；当前营业视图无此字段，liveViewOf 不产出。 */
  heatTier?: HeatTier;
}

export type LiveFxEvent =
  | { seq: number; kind: "heatTier"; tier: HeatTier }
  | { seq: number; kind: "bowlServed"; count: number }
  | { seq: number; kind: "cashIn"; amount: number }
  | { seq: number; kind: "queueDelta"; delta: number }
  | { seq: number; kind: "settled" };

export interface LiveFxOptions {
  width?: number;
  height?: number;
  dpr?: number;
  reducedMotion?: boolean;
}

export interface LiveFxStats {
  state: LiveFxState;
  active: number;
  frames: number;
  spawned: number;
}

export interface LiveFxHandle {
  /** events 为本分钟 diff 结果；now 只做有效性校验，渲染时钟仍走 rAF 单调时间戳。 */
  apply(events: readonly LiveFxEvent[], now: number): void;
  setReducedMotion(reduced: boolean): void;
  dispose(): void;
  stats(): LiveFxStats;
}

function isFiniteNumber(v: unknown): v is number {
  return typeof v === "number" && Number.isFinite(v);
}

function isValidView(v: unknown): v is LiveView {
  if (!v || typeof v !== "object") return false;
  const o = v as Partial<LiveView>;
  return (
    isFiniteNumber(o.minute) &&
    isFiniteNumber(o.served) &&
    isFiniteNumber(o.revenue) &&
    isFiniteNumber(o.queue) &&
    typeof o.settled === "boolean"
  );
}

function validTier(v: unknown): HeatTier | undefined {
  return v === 0 || v === 1 || v === 2 ? v : undefined;
}

/**
 * 纯函数：把营业视图的两次快照做差。无时间、无随机、无 DOM；
 * 任何一边字段缺失/非有限值/类型不对 → 返回空数组，绝不抛错。
 * 输出顺序固定：heatTier → bowlServed → cashIn → queueDelta → settled。
 * 同一分钟内确定性序号 seq = floor(minute) * 10 + 本分钟事件序号(从 1 起)。
 */
export function diffLiveView(prev: unknown, next: unknown): LiveFxEvent[] {
  if (!isValidView(prev) || !isValidView(next)) return [];
  if (next.minute < prev.minute) return [];
  const events: LiveFxEvent[] = [];
  const base = Math.floor(next.minute) * 10;
  let ordinal = 0;
  const seq = (): number => base + ++ordinal;

  const pt = validTier(prev.heatTier);
  const nt = validTier(next.heatTier);
  if (pt !== undefined && nt !== undefined && nt !== pt) {
    events.push({ seq: seq(), kind: "heatTier", tier: nt });
  }

  const bowlDelta = Math.floor(next.served - prev.served);
  if (bowlDelta > 0) events.push({ seq: seq(), kind: "bowlServed", count: bowlDelta });

  const cashDelta = next.revenue - prev.revenue;
  if (cashDelta > 0.000001) {
    events.push({ seq: seq(), kind: "cashIn", amount: Math.round(cashDelta * 100) / 100 });
  }

  const queueDelta = Math.round(next.queue - prev.queue);
  if (queueDelta !== 0) events.push({ seq: seq(), kind: "queueDelta", delta: queueDelta });

  if (!prev.settled && next.settled) events.push({ seq: seq(), kind: "settled" });
  return events;
}

/**
 * 从真实营业态读出视图读数。只读 state.flow / phase / dayReport：
 *   - served = flow.servedToday（已出碗数，真实累计）
 *   - revenue = flow.revenueToday（今日营收，真实累计）
 *   - queue = flow.customers 中 status === "waiting" 的人数
 *   - settled = phase !== "open" 或 dayReport 已存在
 * 注意：不返回 heatTier（sim 无此字段，绝不假造）。
 */
export function liveViewOf(state: GameState | null | undefined): LiveView {
  const empty: LiveView = { minute: 0, served: 0, revenue: 0, queue: 0, settled: false };
  if (!state || typeof state !== "object") return empty;
  const flow = (state as { flow?: unknown }).flow as
    | { minuteOfDay?: unknown; servedToday?: unknown; revenueToday?: unknown; customers?: unknown }
    | undefined;
  if (!flow || typeof flow !== "object") return empty;
  const minute = isFiniteNumber(flow.minuteOfDay) ? Math.max(0, flow.minuteOfDay) : 0;
  const served = isFiniteNumber(flow.servedToday) ? Math.max(0, flow.servedToday) : 0;
  const revenue = isFiniteNumber(flow.revenueToday) ? Math.max(0, flow.revenueToday) : 0;
  let queue = 0;
  if (Array.isArray(flow.customers)) {
    for (const c of flow.customers) {
      if (c && typeof c === "object" && (c as { status?: unknown }).status === "waiting") queue += 1;
    }
  }
  const phase = (state as { phase?: unknown }).phase;
  const settled = phase !== "open" || !!(state as { dayReport?: unknown }).dayReport;
  return { minute, served, revenue, queue, settled };
}

type ParticleKind = 0 | 1;

interface Particle {
  active: boolean;
  kind: ParticleKind;
  x: number;
  y: number;
  vx: number;
  vy: number;
  g: number;
  life: number;
  maxLife: number;
  size: number;
  color: string;
}

// 落碗只用纸白/米白/砖红，不进金色系（金色只给进账，便于像素证据隔离）。
const BOWL_COLORS = ["#fff8e6", "#f5e9cc", "#d05b4f"];
const CASH_COLORS = ["#ffc845", "#f2a33c"];

/**
 * Canvas 2D 粒子渲染器。固定池 LIVE_FX_POOL_MAX=80，环形复用不扩容。
 * - prefers-reduced-motion: reduce → 不创建/不推进/不绘制粒子，只留状态位 reduced
 * - document.hidden → 暂停 rAF；恢复可见时续跑（若仍有活性粒子）并重置时钟钳制
 * - getContext 返回 null / 抛错 / 任何绘制异常 → 整模块关闭（state=disabled）
 */
export function createLiveFx(canvas: HTMLCanvasElement, opts: LiveFxOptions = {}): LiveFxHandle {
  const noopStats: LiveFxStats = { state: "disabled", active: 0, frames: 0, spawned: 0 };
  const noop: LiveFxHandle = {
    apply(): void {},
    setReducedMotion(): void {},
    dispose(): void {},
    stats(): LiveFxStats {
      return { ...noopStats };
    },
  };
  if (!canvas || typeof canvas.getContext !== "function") return noop;

  let ctx: CanvasRenderingContext2D | null = null;
  try {
    ctx = canvas.getContext("2d");
  } catch {
    ctx = null;
  }
  if (!ctx) {
    try {
      if (canvas.dataset) canvas.dataset.fxState = "disabled";
    } catch {
      /* ignore */
    }
    return noop;
  }
  const c = ctx;
  const dataset = canvas.dataset;

  const doc: Document | null = typeof document !== "undefined" ? document : null;
  const win: Window | null = typeof window !== "undefined" ? window : null;

  let cssW = Math.round(
    isFiniteNumber(opts.width) && opts.width > 0 ? opts.width : (canvas.clientWidth || 360),
  );
  let cssH = Math.round(
    isFiniteNumber(opts.height) && opts.height > 0 ? opts.height : (canvas.clientHeight || 480),
  );
  let dpr = 1;
  if (isFiniteNumber(opts.dpr) && opts.dpr > 0) dpr = Math.min(2, opts.dpr);
  else if (win && isFiniteNumber(win.devicePixelRatio) && win.devicePixelRatio > 1) {
    dpr = Math.min(2, win.devicePixelRatio);
  }

  let state: LiveFxState = "idle";
  let disposed = false;
  let docHidden = !!(doc && doc.hidden);
  let reduced = false;
  let activeCount = 0;
  let frames = 0;
  let spawned = 0;
  let rafId = 0;
  let lastTs = 0;
  let hasLast = false;
  let nextSlot = 0;
  let rng = 0x9e3779b9 >>> 0;

  let visBound = false;
  let resizeBound = false;
  let mqlBound = false;
  let mql: MediaQueryList | null = null;
  let onMql: ((ev: MediaQueryListEvent) => void) | null = null;

  const pool: Particle[] = [];
  for (let i = 0; i < LIVE_FX_POOL_MAX; i += 1) {
    pool.push({
      active: false,
      kind: 0,
      x: 0,
      y: 0,
      vx: 0,
      vy: 0,
      g: 0,
      life: 0,
      maxLife: 1,
      size: 2,
      color: "#fff8e6",
    });
  }

  function syncAttrs(): void {
    try {
      if (!dataset) return;
      dataset.fxState = state;
      dataset.fxActive = String(activeCount);
      dataset.fxFrames = String(frames);
      dataset.fxSpawned = String(spawned);
    } catch {
      /* ignore */
    }
  }

  function syncSize(): void {
    canvas.width = Math.max(1, Math.round(cssW * dpr));
    canvas.height = Math.max(1, Math.round(cssH * dpr));
    try {
      c.imageSmoothingEnabled = false;
    } catch {
      /* ignore */
    }
  }

  function clearCanvas(): void {
    try {
      c.clearRect(0, 0, canvas.width, canvas.height);
    } catch {
      /* ignore */
    }
  }

  function cancelLoop(): void {
    if (rafId !== 0) {
      try {
        if (typeof cancelAnimationFrame === "function") cancelAnimationFrame(rafId);
      } catch {
        /* ignore */
      }
    }
    rafId = 0;
  }

  function clearParticles(): void {
    for (let i = 0; i < pool.length; i += 1) pool[i].active = false;
    activeCount = 0;
    nextSlot = 0;
  }

  function rnd(): number {
    rng = (rng + 0x6d2b79f5) >>> 0;
    let t = rng;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  }

  function spawn(
    kind: ParticleKind,
    x: number,
    y: number,
    vx: number,
    vy: number,
    g: number,
    life: number,
    size: number,
    color: string,
  ): void {
    const p = pool[nextSlot];
    nextSlot = (nextSlot + 1) % LIVE_FX_POOL_MAX;
    if (!p.active) activeCount += 1;
    p.active = true;
    p.kind = kind;
    p.x = x;
    p.y = y;
    p.vx = vx;
    p.vy = vy;
    p.g = g;
    p.life = life;
    p.maxLife = life;
    p.size = size;
    p.color = color;
    spawned += 1;
  }

  function spawnBowl(count: number): void {
    const n = Math.max(1, Math.min(8, Math.floor(count)));
    for (let i = 0; i < n; i += 1) {
      const hx = cssW * (0.28 + 0.34 * rnd());
      const hy = cssH * (0.50 + 0.14 * rnd());
      const sx = hx - cssW * (0.10 + 0.08 * rnd());
      const sy = hy - cssH * (0.26 + 0.06 * rnd());
      const life = 0.48 + 0.18 * rnd();
      // 落碗亮点：从左上斜落到落点
      spawn(
        0,
        sx,
        sy,
        (hx - sx) / (life * 0.75),
        (hy - sy) / (life * 0.55),
        cssH * 0.25,
        life,
        3 + Math.floor(rnd() * 2),
        BOWL_COLORS[0],
      );
      // 落点飞起的 4 枚亮点
      for (let j = 0; j < 4; j += 1) {
        const ci = Math.floor(rnd() * BOWL_COLORS.length);
        spawn(
          0,
          hx + (rnd() - 0.5) * cssW * 0.1,
          hy + (rnd() - 0.5) * cssH * 0.06,
          (rnd() - 0.5) * cssW * 0.3,
          -cssH * (0.04 + 0.12 * rnd()),
          cssH * 0.75,
          0.32 + 0.25 * rnd(),
          2 + Math.floor(rnd() * 2),
          BOWL_COLORS[Math.min(BOWL_COLORS.length - 1, ci)],
        );
      }
    }
  }

  function spawnCash(amount: number): void {
    const n = Math.max(6, Math.min(12, 6 + Math.floor(amount / 8)));
    for (let i = 0; i < n; i += 1) {
      const x = cssW * (0.72 + 0.18 * rnd());
      const y = cssH * (0.16 + 0.12 * rnd());
      const life = 0.5 + 0.3 * rnd();
      const ci = Math.floor(rnd() * CASH_COLORS.length);
      spawn(
        1,
        x,
        y,
        (rnd() - 0.5) * cssW * 0.22,
        -cssH * (0.12 + 0.22 * rnd()),
        cssH * 0.28,
        life,
        2 + Math.floor(rnd() * 2),
        CASH_COLORS[Math.min(CASH_COLORS.length - 1, ci)],
      );
    }
  }

  function update(dt: number): void {
    for (let i = 0; i < pool.length; i += 1) {
      const p = pool[i];
      if (!p.active) continue;
      p.life -= dt;
      if (p.life <= 0) {
        p.active = false;
        p.life = 0;
        activeCount -= 1;
        continue;
      }
      p.vy += p.g * dt;
      p.x += p.vx * dt;
      p.y += p.vy * dt;
    }
    if (activeCount < 0) activeCount = 0;
  }

  function draw(): void {
    c.clearRect(0, 0, canvas.width, canvas.height);
    for (let i = 0; i < pool.length; i += 1) {
      const p = pool[i];
      if (!p.active) continue;
      const k = Math.max(0, Math.min(1, p.life / p.maxLife));
      c.globalAlpha = Math.min(1, k * 1.4);
      c.fillStyle = p.color;
      const s = Math.max(1, Math.round(p.size * dpr));
      c.fillRect(Math.round(p.x * dpr), Math.round(p.y * dpr), s, s);
    }
    c.globalAlpha = 1;
  }

  function removeListeners(): void {
    try {
      if (visBound && doc) doc.removeEventListener("visibilitychange", onVisibility);
    } catch {
      /* ignore */
    }
    visBound = false;
    try {
      if (resizeBound && win) win.removeEventListener("resize", onResize);
    } catch {
      /* ignore */
    }
    resizeBound = false;
    try {
      if (mqlBound && mql && onMql) mql.removeEventListener("change", onMql);
    } catch {
      /* ignore */
    }
    mqlBound = false;
  }

  function failClosed(): void {
    try {
      cancelLoop();
      removeListeners();
      clearParticles();
      clearCanvas();
    } catch {
      /* ignore */
    }
    disposed = true;
    state = "disabled";
    hasLast = false;
    rafId = 0;
    try {
      if (dataset) {
        dataset.fxState = "disabled";
        dataset.fxActive = "0";
        dataset.fxFrames = String(frames);
        dataset.fxSpawned = String(spawned);
      }
    } catch {
      /* ignore */
    }
  }

  function frame(ts: number): void {
    rafId = 0;
    if (disposed || state === "disabled" || state === "paused" || state === "reduced") return;
    try {
      const t = isFiniteNumber(ts) ? ts : lastTs;
      const dt = hasLast ? Math.min(50, Math.max(0, t - lastTs)) / 1000 : 0;
      lastTs = t;
      hasLast = true;
      update(dt);
      draw();
      frames += 1;
      if (activeCount > 0) {
        state = "running";
        schedule();
      } else {
        state = "idle";
        hasLast = false;
      }
      syncAttrs();
    } catch {
      failClosed();
    }
  }

  function schedule(): void {
    if (rafId !== 0 || disposed) return;
    if (typeof requestAnimationFrame !== "function") return;
    try {
      rafId = requestAnimationFrame(frame);
    } catch {
      rafId = 0;
      failClosed();
    }
  }

  function onVisibility(): void {
    if (disposed || state === "disabled") return;
    try {
      docHidden = !!(doc && doc.hidden);
      if (docHidden) {
        cancelLoop();
        hasLast = false;
        state = "paused";
      } else if (reduced) {
        state = "reduced";
      } else if (activeCount > 0) {
        state = "running";
        hasLast = false;
        schedule();
      } else {
        state = "idle";
      }
      syncAttrs();
    } catch {
      failClosed();
    }
  }

  function onResize(): void {
    if (disposed || state === "disabled") return;
    try {
      const cw = canvas.clientWidth > 0 ? canvas.clientWidth : cssW;
      const ch = canvas.clientHeight > 0 ? canvas.clientHeight : cssH;
      if (Math.round(cw) !== cssW || Math.round(ch) !== cssH) {
        cssW = Math.max(1, Math.round(cw));
        cssH = Math.max(1, Math.round(ch));
        cancelLoop();
        clearParticles();
        hasLast = false;
        syncSize();
        clearCanvas();
        if (state === "running" || state === "idle") state = reduced ? "reduced" : docHidden ? "paused" : "idle";
        syncAttrs();
      }
    } catch {
      failClosed();
    }
  }

  function apply(events: readonly LiveFxEvent[], now: number): void {
    if (disposed || state === "disabled") return;
    if (!isFiniteNumber(now)) return;
    if (reduced || state === "paused" || state === "reduced") return;
    try {
      if (!Array.isArray(events)) return;
      let touched = false;
      for (let i = 0; i < events.length; i += 1) {
        const ev = events[i];
        if (!ev || typeof ev !== "object") continue;
        switch (ev.kind) {
          case "bowlServed":
            if (isFiniteNumber(ev.count) && ev.count > 0) {
              spawnBowl(ev.count);
              touched = true;
            }
            break;
          case "cashIn":
            if (isFiniteNumber(ev.amount) && ev.amount > 0) {
              spawnCash(ev.amount);
              touched = true;
            }
            break;
          case "settled":
            cancelLoop();
            clearParticles();
            clearCanvas();
            hasLast = false;
            state = "idle";
            syncAttrs();
            return;
          default:
            // heatTier / queueDelta 当前不绘制（无真实热度；队列用 DOM 气泡表达）
            break;
        }
      }
      if (touched && activeCount > 0) {
        if (state === "idle") {
          state = "running";
          hasLast = false;
        }
        schedule();
      }
      syncAttrs();
    } catch {
      failClosed();
    }
  }

  function setReducedMotion(next: boolean): void {
    if (disposed || state === "disabled") return;
    try {
      reduced = !!next;
      if (reduced) {
        cancelLoop();
        clearParticles();
        clearCanvas();
        hasLast = false;
        state = docHidden ? "paused" : "reduced";
      } else if (docHidden) {
        state = "paused";
      } else if (activeCount > 0) {
        state = "running";
        hasLast = false;
        schedule();
      } else {
        state = "idle";
      }
      syncAttrs();
    } catch {
      failClosed();
    }
  }

  function dispose(): void {
    if (disposed) return;
    disposed = true;
    cancelLoop();
    removeListeners();
    clearParticles();
    clearCanvas();
    hasLast = false;
    state = "disabled";
    syncAttrs();
  }

  const handle: LiveFxHandle = {
    apply,
    setReducedMotion,
    dispose,
    stats(): LiveFxStats {
      return { state, active: activeCount, frames, spawned };
    },
  };

  try {
    syncSize();
    if (typeof opts.reducedMotion === "boolean") reduced = opts.reducedMotion;
    if (win && typeof win.matchMedia === "function") {
      try {
        mql = win.matchMedia("(prefers-reduced-motion: reduce)");
        if (mql && opts.reducedMotion === undefined) reduced = !!mql.matches;
        if (mql && typeof mql.addEventListener === "function") {
          onMql = (ev: MediaQueryListEvent): void => {
            setReducedMotion(!!ev.matches);
          };
          mql.addEventListener("change", onMql);
          mqlBound = true;
        }
      } catch {
        mql = null;
      }
    }
    state = docHidden ? "paused" : reduced ? "reduced" : "idle";
    if (doc && typeof doc.addEventListener === "function") {
      doc.addEventListener("visibilitychange", onVisibility);
      visBound = true;
    }
    if (win && typeof win.addEventListener === "function") {
      win.addEventListener("resize", onResize);
      resizeBound = true;
    }
    syncAttrs();
  } catch {
    removeListeners();
    try {
      if (dataset) dataset.fxState = "disabled";
    } catch {
      /* ignore */
    }
    return noop;
  }

  return handle;
}
