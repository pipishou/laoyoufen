/**
 * 批 MB92′：营业现场的克制反馈声。
 *
 * 只读表现层的真实增量（起热边沿 / 落碗份数 / 进账笔数），不碰 sim、不产数字。
 * 控制器不碰共享 AudioContext 的生命周期：只在已由用户手势解锁的输出总线上
 * 挂一条低增益 local bus，静音/切页/收市时立即停掉自己正在响的声源。
 *
 * 纯逻辑可测：注入真实 AudioContext 或单测假时钟；无 WebAudio 时返回安全空壳。
 */
import { noiseSample } from "./synth";

export type LiveAudioTrigger = "sizzle" | "bowl" | "coin";
export type LiveAudioState = "idle" | "unlocked" | "suspended" | "muted" | "disposed" | "unavailable";

export interface LiveAudioDetail {
  /** diffLiveView 的事件序号：同一个真实事件重复投递时不会二次入账/叠声。 */
  eventId?: number;
  /** 一次真实 tick 内的落碗份数，缺省 1。只取整、只认正数。 */
  count?: number;
  /** 这笔真实进账的金额，仅用于对账，绝不拿来乘声部数或频率。 */
  amount?: number;
}

export interface LiveAudioOptions {
  /** 已解锁的共享输出（shell 传 masterGain）；缺省用 ctx.destination。 */
  output?: AudioNode | null;
  /** 切后台的文档；缺省真实 document（单测传 null 或假对象）。 */
  visibility?: Pick<Document, "hidden" | "addEventListener" | "removeEventListener"> | null;
  /** visible 时是否仍在营业；由 shell 给真实条件，不积压重放。 */
  isActive?: () => boolean;
  /** 状态变化（静音/暂停/恢复/切页）后的只读通知，用于发布 DOM 调试读数。 */
  onChange?: () => void;
  /** 仅供单测注入更短时钟/更小上限以压到边界；线上不传，固定用 LIVE_COOLDOWNS / LIVE_MAX_*。 */
  cooldowns?: Partial<Record<LiveAudioTrigger, number>>;
  limits?: { maxVoices?: number; maxSources?: number };
}

export interface LiveAudioStats {
  state: LiveAudioState;
  available: boolean;
  muted: boolean;
  suspended: boolean;
  disposed: boolean;
  received: Record<LiveAudioTrigger, number>;
  played: Record<LiveAudioTrigger, number>;
  throttled: Record<LiveAudioTrigger, number>;
  gated: Record<LiveAudioTrigger, number>;
  /** 所有收到的真实落碗份数（含被合并/静音/限频的；对账用，不因省声丢数）。 */
  bowls: number;
  coinEvents: number;
  coinAmount: number;
  duplicates: number;
  invalid: number;
  failed: number;
  resumeRejects: number;
  activeVoices: number;
  activeSources: number;
  peakVoices: number;
  peakSources: number;
  /** 单个声部群峰值增益之和；真正到扬声器还要乘 LIVE_BUS_GAIN 与共享 master。 */
  peakLocalGain: number;
}

export interface LiveAudioHandle {
  readonly context: AudioContext | null;
  trigger(name: LiveAudioTrigger, detail?: LiveAudioDetail): boolean;
  setMuted(muted: boolean): void;
  suspend(): void;
  resume(): boolean;
  dispose(): void;
  stats(): LiveAudioStats;
}

/** 现场声自己的小总线：远小于既有 BGM 的独立 outGain，不抬总增益。 */
export const LIVE_BUS_GAIN = 0.8;
export const LIVE_MAX_VOICES = 4;
export const LIVE_MAX_SOURCES = 6;
export const LIVE_COOLDOWNS: Readonly<Record<LiveAudioTrigger, number>> = Object.freeze({
  sizzle: 0.5,
  bowl: 0.16,
  coin: 0.24,
});
export const LIVE_PEAKS: Readonly<Record<LiveAudioTrigger, number>> = Object.freeze({
  sizzle: 0.024,
  bowl: 0.036,
  coin: 0.03,
});
const COSTS: Readonly<Record<LiveAudioTrigger, number>> = Object.freeze({ sizzle: 1, bowl: 2, coin: 2 });
const FLOOR = 0.0001;

interface Voice {
  endsAt: number;
  peak: number;
  sources: number;
  stop: () => void;
  disconnect: () => void;
}

function counts(): Record<LiveAudioTrigger, number> {
  return { sizzle: 0, bowl: 0, coin: 0 };
}

function isType(name: unknown): name is LiveAudioTrigger {
  return name === "sizzle" || name === "bowl" || name === "coin";
}

function quietDisconnect(nodes: Array<{ disconnect?: () => void }>): void {
  for (let i = nodes.length - 1; i >= 0; i -= 1) {
    try {
      nodes[i].disconnect?.();
    } catch {
      /* 节点可能已自动结束 */
    }
  }
}

function stopQuiet(node: { stop?: (when?: number) => void }, when: number): void {
  try {
    node.stop?.(when);
  } catch {
    /* 已经停过的 source 再次 stop 会抛，纯表现层直接吞掉 */
  }
}

/**
 * 开→峰→近零的短包络。线性起步 + 短保持 + 指数收尾，起止都不从非零硬切。
 * 同时导出，方便单测直接核对每个节点的包络形状。
 */
export function shapeLiveGain(param: AudioParam, at: number, peak: number, dur: number, attack: number, hold: number): void {
  const on = at + Math.max(0.001, attack);
  const down = Math.max(on + 0.004, at + dur);
  const held = Math.min(down - 0.004, on + Math.max(0, hold));
  param.cancelScheduledValues(at);
  param.setValueAtTime(FLOOR, at);
  param.linearRampToValueAtTime(peak, on);
  if (held > on) param.setValueAtTime(peak, held);
  param.exponentialRampToValueAtTime(FLOOR, down);
}

export function createLiveAudio(ctx: AudioContext | null, opts: LiveAudioOptions = {}): LiveAudioHandle {
  const received = counts();
  const played = counts();
  const throttled = counts();
  const gated = counts();
  const lastAt: Partial<Record<LiveAudioTrigger, number>> = {};
  // 最近 16 个已接收的真实事件序号：防同一事件被重复投递/延迟重放；有界，不随一局增长。
  const recentEvents: Record<LiveAudioTrigger, number[]> = { sizzle: [], bowl: [], coin: [] };
  const active = new Map<number, Voice>();
  let bus: GainNode | null = null;
  let available = false;
  let muted = false;
  let suspended = false;
  let disposed = false;
  let activeSources = 0;
  let localActivePeak = 0;
  let nextVoice = 1;
  let bowls = 0;
  let coinEvents = 0;
  let coinAmount = 0;
  let duplicates = 0;
  let invalid = 0;
  let failed = 0;
  let resumeRejects = 0;
  let peaks = { voices: 0, sources: 0, gain: 0 };
  const visibility = opts.visibility === undefined ? (typeof document !== "undefined" ? document : null) : opts.visibility;
  const cooldowns = { ...LIVE_COOLDOWNS, ...(opts.cooldowns ?? {}) };
  const maxVoices = Math.max(1, Math.min(LIVE_MAX_VOICES, Math.floor(opts.limits?.maxVoices ?? LIVE_MAX_VOICES)));
  const maxSources = Math.max(1, Math.min(LIVE_MAX_SOURCES, Math.floor(opts.limits?.maxSources ?? LIVE_MAX_SOURCES)));

  if (ctx) {
    try {
      bus = ctx.createGain();
      bus.gain.setValueAtTime(LIVE_BUS_GAIN, ctx.currentTime);
      bus.connect(opts.output ?? ctx.destination);
      available = true;
    } catch {
      available = false;
      bus = null;
    }
  }

  function state(): LiveAudioState {
    if (disposed) return "disposed";
    if (!available) return "unavailable";
    if (muted) return "muted";
    if (suspended) return "suspended";
    return "unlocked";
  }

  function changed(): void {
    try {
      opts.onChange?.();
    } catch {
      /* 纯表现层观察者不能影响营业 */
    }
  }

  function stopAll(): void {
    if (!ctx) {
      active.clear();
      activeSources = 0;
      localActivePeak = 0;
      return;
    }
    const now = ctx.currentTime;
    for (const voice of active.values()) {
      voice.stop();
      voice.disconnect();
    }
    active.clear();
    activeSources = 0;
    localActivePeak = 0;
    // now 仅作可读锚点；不重新调度任何历史声音。
    void now;
  }

  function prune(now: number): void {
    for (const [id, voice] of active) {
      if (voice.endsAt <= now + 1e-6) {
        voice.disconnect();
        active.delete(id);
        activeSources -= voice.sources;
        localActivePeak = Math.max(0, localActivePeak - voice.peak);
      }
    }
  }

  function noiseBuffer(seconds: number): AudioBuffer {
    if (!ctx) throw new Error("no audio context");
    const length = Math.max(1, Math.floor(ctx.sampleRate * seconds));
    const buffer = ctx.createBuffer(1, length, ctx.sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < length; i += 1) data[i] = noiseSample();
    return buffer;
  }

  /** 建一个声部的公共登记：任一步失败就停掉/断开已建节点，再把异常交给 trigger 计数。 */
  function commit(
    sources: Array<{ stop: (when?: number) => void }>,
    nodes: Array<{ disconnect: () => void }>,
    endsAt: number,
    peak: number,
  ): void {
    if (!ctx) throw new Error("no ctx");
    const now = ctx.currentTime;
    const made = sources.length;
    const stop = (): void => {
      for (const source of sources) stopQuiet(source, Math.max(now, ctx.currentTime));
    };
    const disconnect = (): void => quietDisconnect(nodes);
    const voice: Voice = { endsAt, peak, sources: made, stop, disconnect };
    active.set(nextVoice++, voice);
    activeSources += made;
    localActivePeak += peak;
    peaks = {
      voices: Math.max(peaks.voices, active.size),
      sources: Math.max(peaks.sources, activeSources),
      gain: Math.max(peaks.gain, localActivePeak),
    };
  }

  function withNodes<T>(build: (nodes: AudioNode[], sources: Array<{ stop: (when?: number) => void }>) => T): T {
    const nodes: AudioNode[] = [];
    const sources: Array<{ stop: (when?: number) => void }> = [];
    try {
      return build(nodes, sources);
    } catch (error) {
      for (const source of sources) stopQuiet(source, ctx ? ctx.currentTime : 0);
      quietDisconnect(nodes);
      throw error;
    }
  }

  function scheduleSizzle(now: number): void {
    if (!ctx || !bus) throw new Error("no bus");
    const at = now + 0.004;
    const dur = 0.24;
    withNodes((nodes, sources) => {
      const src = ctx.createBufferSource();
      const filt = ctx.createBiquadFilter();
      const gain = ctx.createGain();
      src.buffer = noiseBuffer(dur);
      filt.type = "bandpass";
      filt.frequency.setValueAtTime(900 + (played.sizzle % 3) * 22, at);
      filt.Q.setValueAtTime(0.8, at);
      src.connect(filt);
      filt.connect(gain);
      gain.connect(bus as GainNode);
      nodes.push(src, filt, gain);
      sources.push(src);
      shapeLiveGain(gain.gain, at, LIVE_PEAKS.sizzle, dur, 0.018, 0.034);
      src.start(at);
      src.stop(at + dur);
      commit(sources, nodes, at + dur, LIVE_PEAKS.sizzle);
    });
  }

  function scheduleBowl(now: number): void {
    if (!ctx || !bus) throw new Error("no bus");
    const at = now + 0.004;
    const dur = 0.112;
    // 音高只随真实累计落碗计数小幅变化，不随金额/营收。
    const variant = bowls % 4;
    withNodes((nodes, sources) => {
      const body = ctx.createOscillator();
      const bodyGain = ctx.createGain();
      body.type = "triangle";
      const hz = 326 + variant * 13;
      body.frequency.setValueAtTime(hz, at);
      body.frequency.exponentialRampToValueAtTime(hz * 0.74, at + dur);
      body.connect(bodyGain);
      bodyGain.connect(bus as GainNode);
      nodes.push(body, bodyGain);
      sources.push(body);
      shapeLiveGain(bodyGain.gain, at, LIVE_PEAKS.bowl * 0.7, dur, 0.004, 0.009);
      body.start(at);
      body.stop(at + dur);

      const tick = ctx.createBufferSource();
      const low = ctx.createBiquadFilter();
      const tickGain = ctx.createGain();
      tick.buffer = noiseBuffer(0.048);
      low.type = "lowpass";
      low.frequency.setValueAtTime(1280 + variant * 45, at);
      tick.connect(low);
      low.connect(tickGain);
      tickGain.connect(bus as GainNode);
      nodes.push(tick, low, tickGain);
      sources.push(tick);
      shapeLiveGain(tickGain.gain, at, LIVE_PEAKS.bowl * 0.3, 0.048, 0.003, 0.006);
      tick.start(at);
      tick.stop(at + 0.048);

      commit(sources, nodes, at + dur, LIVE_PEAKS.bowl);
    });
  }

  function scheduleCoin(now: number): void {
    if (!ctx || !bus) throw new Error("no bus");
    const at = now + 0.004;
    const dur = 0.09;
    // 两枚轻响组成一小串；只按真实进账的笔数变体，不按 amount 展开声部。
    const variant = coinEvents % 4;
    withNodes((nodes, sources) => {
      const strike = (offset: number, hz: number, peak: number, hold: number): void => {
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = "triangle";
        osc.frequency.setValueAtTime(hz, at + offset);
        osc.connect(gain);
        gain.connect(bus as GainNode);
        nodes.push(osc, gain);
        sources.push(osc);
        shapeLiveGain(gain.gain, at + offset, peak, hold, 0.003, 0.007);
        osc.start(at + offset);
        osc.stop(at + offset + hold);
      };
      strike(0, 1160 + variant * 26, LIVE_PEAKS.coin * 0.6, dur);
      strike(0.055, 1680 + variant * 34, LIVE_PEAKS.coin * 0.4, 0.105);
      commit(sources, nodes, at + 0.055 + 0.105, LIVE_PEAKS.coin);
    });
  }

  function trigger(name: LiveAudioTrigger, detail?: LiveAudioDetail): boolean {
    if (!isType(name)) {
      invalid += 1;
      return false;
    }
    const rawCount = detail?.count;
    const count = rawCount === undefined ? 1 : Math.floor(rawCount);
    const rawAmount = detail?.amount;
    const amount = rawAmount === undefined ? 0 : rawAmount;
    if ((rawCount !== undefined && (!Number.isFinite(rawCount) || rawCount < 1)) ||
        (rawAmount !== undefined && (!Number.isFinite(rawAmount) || rawAmount < 0))) {
      invalid += 1;
      return false;
    }
    const eventId = detail?.eventId;
    const trackingEvent = eventId !== undefined && Number.isFinite(eventId);
    if (trackingEvent && recentEvents[name].includes(eventId)) {
      duplicates += 1;
      return false;
    }
    received[name] += 1;
    if (trackingEvent) {
      recentEvents[name].push(eventId);
      if (recentEvents[name].length > 16) recentEvents[name].shift();
    }
    // 对账：真实落碗份数与进账笔数先全额入账，后面省声/静音/限频都不改它。
    if (name === "bowl") bowls += count;
    if (name === "coin") {
      coinEvents += 1;
      coinAmount += amount;
    }
    if (!available || disposed || muted || suspended || !ctx || !bus) {
      gated[name] += 1;
      return false;
    }
    const now = ctx.currentTime;
    if (!Number.isFinite(now)) {
      failed += 1;
      return false;
    }
    prune(now);
    const previous = lastAt[name];
    if (previous !== undefined && (now < previous || now - previous < cooldowns[name])) {
      throttled[name] += 1;
      return false;
    }
    if (active.size >= maxVoices || activeSources + COSTS[name] > maxSources) {
      throttled[name] += 1;
      return false;
    }
    try {
      if (name === "sizzle") scheduleSizzle(now);
      else if (name === "bowl") scheduleBowl(now);
      else scheduleCoin(now);
      lastAt[name] = now;
      played[name] += 1;
      return true;
    } catch {
      failed += 1;
      return false;
    }
  }

  function setMuted(next: boolean): void {
    muted = Boolean(next);
    if (muted) stopAll();
    changed();
  }

  function suspend(): void {
    suspended = true;
    stopAll();
    changed();
  }

  function resume(): boolean {
    if (disposed || !available || muted || suspended) return false;
    if (visibility?.hidden) return false;
    if (opts.isActive && !opts.isActive()) return false;
    // 显式恢复只影响之后的真实触发；绝不重播暂停前的增量。
    if (ctx && ctx.state === "suspended") {
      try {
        void Promise.resolve(ctx.resume()).catch(() => {
          resumeRejects += 1;
        });
      } catch {
        resumeRejects += 1;
        return false;
      }
    }
    changed();
    return true;
  }

  function dispose(): void {
    if (disposed) return;
    disposed = true;
    stopAll();
    visibility?.removeEventListener("visibilitychange", onVisibility);
    quietDisconnect(bus ? [bus] : []);
    bus = null;
    changed();
  }

  function onVisibility(): void {
    if (!visibility) return;
    if (visibility.hidden) {
      suspend();
      return;
    }
    if (!muted && !disposed && available && (!opts.isActive || opts.isActive())) {
      // 清掉暂停标记后只恢复“以后”的触发；这里没有队列，也没有历史增量。
      suspended = false;
      resume();
    }
  }

  if (visibility && available) {
    try {
      visibility.addEventListener("visibilitychange", onVisibility);
      if (visibility.hidden) suspended = true;
    } catch {
      /* 注入的宿主不支持监听时退化为仅手动静音/暂停 */
    }
  }

  // 静音时刚解除、尚未 resume()：允许 resume() 清掉 suspended；setMuted(false) 本身不重播。
  function setMutedAllowingResume(next: boolean): void {
    setMuted(next);
  }

  function resumeExternal(): boolean {
    if (disposed || !available || muted || visibility?.hidden) return false;
    if (opts.isActive && !opts.isActive()) return false;
    suspended = false;
    return resume();
  }

  function stats(): LiveAudioStats {
    if (ctx && Number.isFinite(ctx.currentTime)) prune(ctx.currentTime);
    return {
      state: state(),
      available,
      muted,
      suspended,
      disposed,
      received: { ...received },
      played: { ...played },
      throttled: { ...throttled },
      gated: { ...gated },
      bowls,
      coinEvents,
      coinAmount,
      duplicates,
      invalid,
      failed,
      resumeRejects,
      activeVoices: active.size,
      activeSources,
      peakVoices: peaks.voices,
      peakSources: peaks.sources,
      peakLocalGain: peaks.gain,
    };
  }

  return {
    context: ctx,
    trigger,
    setMuted: setMutedAllowingResume,
    suspend,
    resume: resumeExternal,
    dispose,
    stats,
  };
}
