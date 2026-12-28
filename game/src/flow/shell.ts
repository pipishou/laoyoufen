import { applyImported } from "../sim/save-io";
import { resolveEvent } from "../sim/events";
import { SAVE_STORAGE_KEY, deserialize, serialize } from "../sim/save";
import type { GameState } from "../sim/state";
import { CARDS, cardAvailable, cardById, cardLockText, pickCards } from "./cards";
import { runDay } from "./runDay";
import { LIVE_MINUTES, LIVE_PACE, paceFromQuery, startLiveDay, type LiveDay, type LivePaceId } from "./liveDay";
import {
  EVENT_PAPER_MS,
  HAND_LABEL,
  createHandRuntime,
  eventPaper,
  handClick,
  handResolve,
  handStep,
  paperSecondsLeft,
  restoreHandRuntime,
  useHand,
  type HandKind,
  type HandRuntime,
  type LiveLogEntry,
} from "./hand";
import { BeatClock } from "./beats";
import { marketFromFacts, marketToday } from "./market";
import { aiNameOf, dialectOf, eveningBestLine, setAiName, setDialect, type DailyDialect, type TemplateVoice } from "./template";
import { armFireMax, logExperiment, resolveArm } from "./experiment";
import {
  clearMemoryStorage,
  emptyMemoryDoc,
  forgetMemoryFact,
  lineForDay,
  loadMemoryDoc,
  memoryPanelItems,
  prefsFromStorage,
  saveMemoryDoc,
  updateMemoryDoc,
  type AmoMemoryDoc,
  type MemoryLine,
} from "../memory/amoMemory";
import { applyNewbieDefaults, coachTune, defaultsCardHtml, isNewbieDay } from "./defaults";
import { modeHref } from "./mode";
import { runTalkAt, formatMoney, BUSY_WAITING, type GuestBubble, type RunTalkPrev } from "./runTalk";
import { createLiveFx, diffLiveView, liveViewOf, type LiveFxHandle, type LiveView } from "../render/liveFx";
import { audioContext, isMuted, isSfxOn, masterGain, subscribeAudio } from "../audio/engine";
import { createLiveAudio, type LiveAudioHandle } from "../audio/liveAudio";
import { POSTER_THEME, buildPosterModel, supportsPosterCanvas, type PosterModel } from "../render/posterModel";
import type { PosterOverlayHandle } from "../render/posterView";
import { paintPixelV5Cards, paintPixelV5Deck, paintPixelV5Evening, paintPixelV5Live } from "../ui/pixelV5";
import {
  createNarrativeStore,
  localEveningOutcome,
  localMorningOutcome,
  narrativeCacheKey,
  type EveningText,
  type MorningText,
  type NarrativeCtx,
  type NarrativeOutcome,
} from "./narrative";
import type { CardDef, CardId, DailyFacts, DailySave, RunDayResult } from "./types";
import type { Beat } from "./types";

export const DAILY_SAVE_KEY = "laoyou.daily.v1";
/** 批 MB87′：营业中（live）快照键；收市/进晚报即删。 */
export const LIVE_SAVE_KEY = "laoyou.daily.live.v1";
/** 批 MB88′ 给话：三层装饰的墙钟存活（毫秒）；只为观看节奏服务，不参与 sim。 */
export const TALK_BUBBLE_MS = 2800;
export const TALK_MONEY_MS = 1200;
export const TALK_AMO_MS = 3000;
export const TALK_MAX_GUESTS = 3;
export const TALK_MAX_MONEYS = 2;
export const RUN_MS = 9000;
const MIN_RUN_MS = 800;

/** 批 MB87′：营业中快照（`laoyou.daily.live.v1`）。`state` 是当刻营业态；`from+log` 用于确定性重放出同一分钟。 */
export interface LiveSnapshot {
  v: 1;
  day: number;
  month: number;
  planId: CardId;
  fireUsed: number;
  pace: LivePaceId;
  startedAt: number;
  minute: number;
  served: number;
  pendingSince: number | null;
  state: string;
  from: string;
  log: LiveLogEntry[];
  spent: HandKind[];
  slot: HandKind | null;
}
const BEAT_MINUTES = 120;
/** 飘字至少看满 1.2 秒；两条之间留 1.4 秒，末尾太晚的节拍只进日账不抢收市。 */
export const POP_VISIBLE_MS = 1600;
export const POP_MIN_VISIBLE_MS = 1200;
const POP_GAP_MS = 1400;

function blankSave(day: number): DailySave {
  return {
    v: 1,
    day: Math.max(1, Math.round(day)),
    act: "morning",
    planId: null,
    startedAt: null,
    report: null,
    fireUsed: 0,
  };
}

function looksLikeFacts(v: unknown): v is DailyFacts {
  if (!v || typeof v !== "object") return false;
  const f = v as Partial<DailyFacts>;
  return (
    typeof f.day === "number" &&
    typeof f.weather === "string" &&
    typeof f.served === "number" &&
    typeof f.revenue === "number" &&
    typeof f.cash === "number" &&
    typeof f.score === "number" &&
    Array.isArray(f.events) &&
    Array.isArray(f.memory)
  );
}

/** 读回来的日循环档必须与游戏本体这一天对得上；坏档只回到今天晨报并重存。 */
export function normalizeDailySave(raw: unknown, state: GameState): DailySave {
  if (!raw || typeof raw !== "object") return blankSave(state.day);
  const r = raw as Partial<DailySave>;
  if (r.v !== 1 || !Number.isFinite(r.day) || !Number.isInteger(r.day) || (r.day as number) < 1) return blankSave(state.day);
  const day = r.day as number;
  const act = r.act;
  if (act !== "morning" && act !== "cards" && act !== "running" && act !== "evening") return blankSave(state.day);
  if (act === "morning" || act === "cards" || act === "running") {
    if (day !== state.day) return blankSave(state.day);
  }
  const fireRaw = typeof r.fireUsed === "number" && Number.isFinite(r.fireUsed) ? Math.floor(r.fireUsed) : 0;
  // 批 MB85′：C 臂一天可选三次，存档里的旧 2 次仍合法。
  const fireUsed = Math.max(0, Math.min(3, fireRaw));
  const name = typeof r.aiName === "string" && r.aiName.trim() ? r.aiName.trim().slice(0, 12) : undefined;
  if (act === "running") {
    if (!r.planId || !cardById(r.planId) || typeof r.startedAt !== "number" || !Number.isFinite(r.startedAt)) {
      return { ...blankSave(state.day), fireUsed, ...(name ? { aiName: name } : {}) };
    }
    return {
      v: 1,
      day,
      act,
      planId: r.planId,
      startedAt: r.startedAt,
      report: null,
      fireUsed,
      ...(name ? { aiName: name } : {}),
    };
  }
  if (act === "evening") {
    if (!looksLikeFacts(r.report) || r.report.day !== day) return blankSave(state.day);
    if (!(state.day === day + 1 || (state.day === 1 && state.finished) || (state.day === 1 && day >= 28))) return blankSave(state.day);
    return {
      v: 1,
      day,
      act,
      planId: r.planId && cardById(r.planId) ? r.planId : null,
      startedAt: null,
      report: r.report,
      fireUsed,
      ...(name ? { aiName: name } : {}),
    };
  }
  return {
    v: 1,
    day,
    act,
    planId: null,
    startedAt: null,
    report: null,
    fireUsed,
    ...(name ? { aiName: name } : {}),
  };
}

export function runMsFromQuery(search: string): number {
  const raw = new URLSearchParams(search).get("runspeed");
  const n = raw === null ? NaN : Number(raw);
  if (!Number.isFinite(n) || n <= 0) return RUN_MS;
  return Math.max(MIN_RUN_MS, Math.round(n));
}

const esc = (s: string): string =>
  s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

export interface DailyShell {
  render(): void;
  /** WorldScene 的每分钟入口：仅 live running 时推进真 sim 并只改顶条数字。 */
  onWorldMinute(): boolean;
  /** WorldScene 取景用：live running 时读控制器副本，其余回退 main 的 state。 */
  liveState(): GameState | null;
  /** live running 时返回当前节奏倍速，其余回退 classic 倍速。 */
  liveSpeed(): number | null;
  /** 批 MB94′：当前晚报小报模型（不合法/非晚报/环境无 Canvas2D 时为 null）；只读快照。 */
  posterModel(): PosterModel | null;
}

export function mountDailyShell(root: HTMLElement, state: GameState): DailyShell {
  const BOX_MODE = new URLSearchParams(window.location.search).get("daily") === "box";
  /**
   * 批 MB95′：V5 的 16:10 整店画布在桌面与横屏手机共用；
   * 竖屏窄机只显示“请横过来”的提示，不再落回旁边那套已经破版的旧 HTML 壳。
   */
  // 批 MB96：2D 或绘制失败时只降级一次，回到旧 DOM 的可读界面，避免只剩透明热区。
  let v5Fallback = false;
  let v5FallbackQueued = false;
  const v5Active = (): boolean => !BOX_MODE && !v5Fallback;
  const shell = document.createElement("div");
  shell.className = "daily-shell";
  shell.dataset.flow = "daily";
  shell.dataset.view = BOX_MODE ? "box" : "live";
  document.documentElement.dataset.dailyView = shell.dataset.view;
  root.appendChild(shell);

  /** 批 MB97′：只让 V5 的选牌/营业/晚报三幕接管整个舞台，晨报和牌库仍旧纸页布局。 */
  const syncV5Stage = (): void => {
    const dailyFull = v5Active() && shell.dataset.art === "v5" && shell.dataset.act !== "morning";
    if (dailyFull) document.documentElement.dataset.v5Stage = "1";
    else delete document.documentElement.dataset.v5Stage;
  };

  const storage = window.localStorage;
  let save: DailySave;
  try {
    const raw = storage.getItem(DAILY_SAVE_KEY);
    save = normalizeDailySave(raw ? (JSON.parse(raw) as unknown) : null, state);
  } catch {
    save = blankSave(state.day);
  }
  let aiName = save.aiName ?? aiNameOf(storage);
  let dialect: DailyDialect = dialectOf(storage);
  const store = createNarrativeStore({ storage });
  let aiOffline = false;
  let openingRename = false;
  let morningRes: { key: string; outcome: NarrativeOutcome<MorningText> } | null = null;
  let eveningRes: { key: string; outcome: NarrativeOutcome<EveningText> } | null = null;
  let renderedMorningKey = "";
  let renderedEveningKey = "";
  const attempted = new Set<string>();
  let preview: RunDayResult | null = null;
  let startedAt = save.startedAt;
  let raf = 0;
  let fireDead = false;
  let runNotice = "";
  const beatClock = new BeatClock(RUN_MS);
  const popTimers: number[] = [];
  let lastPopAtMs = -Infinity;
  let popBacklog: Beat[] = [];
  let popNextKind = 0;
  /** 牌库一览幕：只是选牌幕外加的一层，不改进度（不写 DailyAct） */
  let deckOpen = false;
  // 批 MB93′：阿莫记得你 —— 本机记忆（独立键 laoyou.amo.memory.v1），纯逻辑在 ../memory/amoMemory
  let amoDoc: AmoMemoryDoc = loadMemoryDoc(storage);
  let amoLine: MemoryLine | null = null;
  let amoPanelEl: HTMLElement | null = null;
  let amoPanelOpener: HTMLElement | null = null;
  let amoConfirmAll = false;
  let amoMsg = "";
  // 批 MB94′ · 晚报小报：模型只来自 save.report + 主 state（真实 days[].menuSold）+ MB93′ amoLine。
  let posterModel: PosterModel | null = null;
  let posterOpening = false;
  let posterHandle: PosterOverlayHandle | null = null;
  let posterLoadNote = 0;
  // 批 MB86′：live 控制器的分钟只由 WorldScene 喂；box 保留旧 9 秒纸盒。
  let live: LiveDay | null = null;
  // 批 MB87′：给手 —— 头顶气泡 8 秒→手边 1 枚；事件纸条 6 秒自动选 0；快照刷新续走。
  let hand: HandRuntime = createHandRuntime(state.day, 0);
  /** 开局前（牌效果未套用、未开门）的 state 序列化；刷新恢复靠它重放出同一分钟。 */
  let liveFrom: string | null = null;
  let liveLog: LiveLogEntry[] = [];
  let handTimer = 0;
  // 批 MB88′：给话 —— 三层纯装饰（客人气泡 / 飘钱 / 阿莫），只读 live.state 的真快照，不改 sim。
  let talkGuests: Array<{ uid: string; kind: GuestBubble["kind"]; text: string; bornAt: number }> = [];
  let talkMoneys: Array<{ amount: number; bornAt: number; seq: number }> = [];
  let talkAmo: { text: string; bornAt: number } | null = null;
  let talkPrev: RunTalkPrev | null = null;
  let talkLastMinute = 0;
  let talkMoneySeq = 0;
  // 批 MB91′：看得见的锅气 —— 只做落碗亮点/路径与进账金色小点（纯表现层，只读 live.state）。
  let liveFx: LiveFxHandle | null = null;
  let liveFxPrev: LiveView | null = null;
  // 批 MB92′：现场声只挂真实营业增量。控制器跨日复用，但每个营业日有独立的热起边沿与差分基线。
  let liveAudio: LiveAudioHandle | null = null;
  let liveAudioLive: LiveDay | null = null;
  let liveAudioPrev: LiveView | null = null;
  let liveAudioHeatHandled = false;
  const paceQuery = new URLSearchParams(window.location.search).get("livepace");
  let livePace: LivePaceId =
    paceQuery === "slow" || paceQuery === "std" || paceQuery === "fast"
      ? paceQuery
      : (() => {
          try {
            const p = storage.getItem("laoyou.daily.pace");
            return p === "slow" || p === "std" || p === "fast" ? p : paceFromQuery(window.location.search);
          } catch {
            return paceFromQuery(window.location.search);
          }
        })();
  // 批 MB85′：三臂（A=0 / B=2 / C=3 次可选添火）+ 新手首日默认三件。
  const arm = resolveArm(storage, window.location.search, state.playerId || "player");
  const fireMax = armFireMax(arm);
  shell.dataset.arm = arm;
  if (isNewbieDay(storage, state, DAILY_SAVE_KEY)) {
    if (applyNewbieDefaults(state)) persistGame();
  }

  function persistDaily(): void {
    try {
      storage.setItem(DAILY_SAVE_KEY, JSON.stringify(save));
    } catch {
      /* 存档写不进去也只留在本次页面，不破坏局面 */
    }
  }

  function persistGame(): void {
    try {
      storage.setItem(SAVE_STORAGE_KEY, serialize(state));
    } catch {
      /* 内存里的玩法仍然可继续 */
    }
  }

  function factsOrPreview(): DailyFacts | null {
    if (save.report) return save.report;
    return preview?.report ?? null;
  }

  function factsNow(): DailyFacts {
    const facts = factsOrPreview();
    if (facts) return { ...facts, day: save.day };
    return {
      day: save.day,
      weather: "平常天",
      phase: state.phase,
      served: 0,
      revenue: 0,
      cost: 0,
      cash: state.cash,
      cashDelta: 0,
      score: 0,
      topDish: "老友粉",
      newRegulars: 0,
      lostMain: "",
      events: [],
      memory: [],
      settledMonth: false,
      notices: [],
    };
  }

  function voiceOf(ctx: NarrativeCtx): TemplateVoice | undefined {
    return ctx.dialect || ctx.market
      ? { ...(ctx.dialect ? { dialect: ctx.dialect } : {}), ...(ctx.market ? { market: ctx.market } : {}) }
      : undefined;
  }

  function morningCtx(): NarrativeCtx {
    const facts = factsNow();
    const cardIds = pickCards(state).map((c) => c.id);
    const market = marketToday(state);
    const voice =
      dialect === "dialect" || market.id !== "ordinary" ? { dialect, market } : {};
    return { kind: "morning", day: save.day, facts, cardIds, memory: facts.memory ?? [], name: aiName, ...voice };
  }

  function eveningCtx(report: DailyFacts): NarrativeCtx {
    const facts: DailyFacts = { ...report, day: save.day };
    const market = marketFromFacts(facts);
    const voice =
      dialect === "dialect" || market.id !== "ordinary" ? { dialect, market } : {};
    return { kind: "evening", day: save.day, facts, cardIds: [], memory: facts.memory ?? [], name: aiName, ...voice };
  }

  function resolveMorning(ctx: NarrativeCtx): NarrativeOutcome<MorningText> {
    const key = narrativeCacheKey(ctx);
    if (morningRes && morningRes.key === key) return morningRes.outcome;
    const hit = store.peek(ctx);
    if (hit) {
      const o = hit as NarrativeOutcome<MorningText>;
      morningRes = { key, outcome: o };
      if (o.local) aiOffline = true;
      return o;
    }
    return localMorningOutcome(ctx.facts, ctx.name ?? aiName, ctx.cardIds, [], voiceOf(ctx));
  }

  function resolveEvening(ctx: NarrativeCtx): NarrativeOutcome<EveningText> {
    const key = narrativeCacheKey(ctx);
    if (eveningRes && eveningRes.key === key) return eveningRes.outcome;
    const hit = store.peek(ctx);
    if (hit) {
      const o = hit as NarrativeOutcome<EveningText>;
      eveningRes = { key, outcome: o };
      if (o.local) aiOffline = true;
      return o;
    }
    return localEveningOutcome(ctx.facts, ctx.name ?? aiName, [], voiceOf(ctx));
  }

  function ensureMorning(ctx: NarrativeCtx): void {
    const key = narrativeCacheKey(ctx);
    if (morningRes && morningRes.key === key) return;
    if (attempted.has(key)) return;
    attempted.add(key);
    const day = ctx.day;
    const name = ctx.name ?? aiName;
    void store
      .morning(ctx)
      .then((out) => {
        if (save.day !== day || aiName !== name || (dialect === "dialect") !== (ctx.dialect === "dialect")) return;
        morningRes = { key, outcome: out };
        if (out.local) aiOffline = true;
        if (save.act === "morning" || save.act === "cards") patchMorning(out);
        applyRootAiAttrs();
      })
      .catch(() => {
        if (save.day !== day || aiName !== name || (dialect === "dialect") !== (ctx.dialect === "dialect")) return;
        const local = localMorningOutcome(ctx.facts, name, ctx.cardIds, ["offline"], voiceOf(ctx));
        morningRes = { key, outcome: local };
        aiOffline = true;
        if (save.act === "morning" || save.act === "cards") patchMorning(local);
        applyRootAiAttrs();
      });
  }

  function ensureEvening(ctx: NarrativeCtx): void {
    const key = narrativeCacheKey(ctx);
    if (eveningRes && eveningRes.key === key) return;
    if (attempted.has(key)) return;
    attempted.add(key);
    const day = ctx.day;
    const name = ctx.name ?? aiName;
    void store
      .evening(ctx)
      .then((out) => {
        if (save.day !== day || aiName !== name || (dialect === "dialect") !== (ctx.dialect === "dialect")) return;
        eveningRes = { key, outcome: out };
        if (out.local) aiOffline = true;
        if (save.act === "evening") patchEvening(out);
        applyRootAiAttrs();
      })
      .catch(() => {
        if (save.day !== day || aiName !== name || (dialect === "dialect") !== (ctx.dialect === "dialect")) return;
        const local = localEveningOutcome(ctx.facts, name, ["offline"], voiceOf(ctx));
        eveningRes = { key, outcome: local };
        aiOffline = true;
        if (save.act === "evening") patchEvening(local);
        applyRootAiAttrs();
      });
  }

  function fieldLocal(outcome: NarrativeOutcome<unknown>, field: string): boolean {
    if (outcome.source === "local") return true;
    const flags = outcome.localFields;
    if (flags && field in flags) return flags[field] === true;
    return outcome.local;
  }

  function slotLocalAttr(outcome: NarrativeOutcome<unknown>, field: string): "0" | "1" {
    return fieldLocal(outcome, field) ? "1" : "0";
  }

  function setLocalAttr(el: Element | null, local: boolean): void {
    if (el instanceof HTMLElement) el.dataset.aiLocal = local ? "1" : "0";
  }

  function patchMorning(outcome: NarrativeOutcome<MorningText>): void {
    const t = outcome.text;
    const greetWrap = shell.querySelector<HTMLElement>('[data-ai-voice="morning-greet"]');
    if (greetWrap) {
      const span = greetWrap.querySelector<HTMLElement>("[data-flow-greet]");
      if (span) span.textContent = t.greet;
      else greetWrap.textContent = t.greet;
      setLocalAttr(greetWrap, fieldLocal(outcome, "greet"));
    }
    const lis = shell.querySelectorAll<HTMLElement>("li[data-flow-brief]");
    lis.forEach((li, i) => {
      if (i >= t.brief.length) return;
      li.textContent = t.brief[i];
      setLocalAttr(li, fieldLocal(outcome, `brief.${i}`));
    });
    const ul = shell.querySelector<HTMLElement>('[data-ai-voice="morning-brief"]');
    if (ul) setLocalAttr(ul, t.brief.some((_, i) => fieldLocal(outcome, `brief.${i}`)));
    shell.querySelectorAll<HTMLElement>("[data-card-id]").forEach((btn) => {
      const cid = btn.dataset.cardId ?? "";
      const whyEl = btn.querySelector<HTMLElement>("[data-card-why]");
      if (!whyEl) return;
      const why = t.cardWhy[cid];
      if (typeof why === "string") whyEl.textContent = why;
      setLocalAttr(whyEl, fieldLocal(outcome, `cardWhy.${cid}`));
    });
  }

  function patchEvening(outcome: NarrativeOutcome<EveningText>): void {
    const t = outcome.text;
    const h = shell.querySelector<HTMLElement>('[data-ai-voice="evening-headline"]');
    if (h) {
      const span = h.querySelector<HTMLElement>("[data-flow-headline]");
      if (span) span.textContent = t.headline;
      else h.textContent = t.headline;
      setLocalAttr(h, fieldLocal(outcome, "headline"));
    }
    const body = shell.querySelector<HTMLElement>("[data-flow-body]");
    if (body) {
      body.textContent = t.body;
      setLocalAttr(body, fieldLocal(outcome, "body"));
    }
    const best = shell.querySelector<HTMLElement>('[data-ai-voice="evening-best"]');
    if (best) {
      best.textContent = t.best;
      setLocalAttr(best, fieldLocal(outcome, "best"));
    }
    const hook = shell.querySelector<HTMLElement>('[data-ai-voice="evening-hook"]');
    if (hook) {
      hook.textContent = t.hook;
      setLocalAttr(hook, fieldLocal(outcome, "hook"));
    }
    const ul = shell.querySelector<HTMLElement>("ul.daily-hotlist");
    if (ul) {
      ul.innerHTML = t.hotlist.map((x) => `<li>${esc(x)}</li>`).join("");
      setLocalAttr(ul, fieldLocal(outcome, "hotlist"));
    }
    if (save.act === "evening" && save.report) paintV5Evening(outcome, save.report);
  }

  function activeIsLocal(): boolean {
    if (save.act === "evening") {
      return eveningRes && eveningRes.key === renderedEveningKey ? eveningRes.outcome.local : true;
    }
    return morningRes && morningRes.key === renderedMorningKey ? morningRes.outcome.local : true;
  }

  function applyRootAiAttrs(): void {
    shell.dataset.aiOffline = aiOffline ? "1" : "0";
    shell.dataset.aiLocal = activeIsLocal() ? "1" : "0";
  }

  // ── 批 MB95′ · 广西像素风 V5：只重画视觉画布，不替换真实 DOM 数据源 ─────────
  let v5FontReady = false;
  let v5FontLoading: Promise<void> | null = null;

  /** V5 画不出来（无 2D、缺画布、字框溢出或绘制异常）时，回退到旧 DOM 的可读界面。 */
  function fallBackFromV5(): void {
    if (v5Fallback || v5FallbackQueued) return;
    v5FallbackQueued = true;
    queueMicrotask(() => {
      v5Fallback = true;
      v5FallbackQueued = false;
      shell.dataset.v5Fallback = "1";
      render();
    });
  }

  function paintV5Now(canvas: HTMLCanvasElement | null, draw: () => boolean): void {
    if (!canvas) {
      fallBackFromV5();
      return;
    }
    let ok = false;
    try {
      ok = !!draw();
    } catch {
      ok = false;
    }
    if (!ok) {
      fallBackFromV5();
      return;
    }
    if (v5FontReady) return;
    if (!document.fonts?.load) {
      v5FontReady = true;
      return;
    }
    if (!v5FontLoading) {
      v5FontLoading = document.fonts
        .load('24px "Laoyou Pixel"')
        .then(() => {
          v5FontReady = true;
        })
        .catch(() => {
          /* 字体加载失败时继续用 CSS 回退字，不把视觉失败升级成营业失败 */
        });
    }
    void v5FontLoading.then(() => {
      if (!canvas.isConnected) return;
      let redrawn = false;
      try {
        redrawn = !!draw();
      } catch {
        redrawn = false;
      }
      if (!redrawn) fallBackFromV5();
    });
  }

  /** 把真实待选牌和叙事给句画到 V5 选牌画布；不改 outcome、不重新发 AI 请求。 */
  function paintV5Cards(outcome: NarrativeOutcome<MorningText>): void {
    if (!v5Active()) return;
    const canvas = shell.querySelector<HTMLCanvasElement>("[data-v5-select-canvas]");
    if (!canvas) return;
    const cards = pickCards(state);
    paintV5Now(canvas, () =>
      paintPixelV5Cards(canvas, cards, outcome.text.cardWhy, {
        day: save.day,
        time: liveClock(0),
        served: Math.max(0, Math.round(state.flow.servedToday ?? 0)),
        revenue: Math.max(0, Math.round(state.flow.revenueToday ?? 0)),
      }),
    );
  }

  /** 牌库一览：十二张真实牌与今天的可用性全画进同一张 720×450 像素纸。 */
  function paintV5Deck(): void {
    if (!v5Active()) return;
    const canvas = shell.querySelector<HTMLCanvasElement>("[data-v5-deck-canvas]");
    if (!canvas) return;
    paintV5Now(canvas, () =>
      paintPixelV5Deck(canvas, state, {
        day: save.day,
        time: liveClock(0),
        served: Math.max(0, Math.round(state.flow.servedToday ?? 0)),
        revenue: Math.max(0, Math.round(state.flow.revenueToday ?? 0)),
      }),
    );
  }

  /** 营业幕：用当前 live 副本的真实分钟、已卖和营收重画店景 + 顶底栏。 */
  function paintV5Live(): void {
    if (!v5Active() || !live || save.act !== "running") return;
    const canvas = shell.querySelector<HTMLCanvasElement>("[data-v5-live-canvas]");
    if (!canvas) return;
    const st = live.state;
    const minute = st.flow.minuteOfDay;
    const line = minute < 40 ? "开档第一锅" : minute < 80 ? "早市正热" : "续汤收尾";
    paintV5Now(canvas, () =>
      paintPixelV5Live(canvas, {
        day: save.day,
        clock: liveClock(minute),
        served: st.flow.servedToday,
        revenue: st.flow.revenueToday,
        status: "营业中",
        line,
        paceLabel: PACE_VISIBLE[livePace],
      }),
    );
  }

  /** 收市晚报：所有数字都读当天结算；头牌单碗数只认与小报同源的已核对记录，缺失写“碗数未记”。 */
  function paintV5Evening(outcome: NarrativeOutcome<EveningText>, report: DailyFacts): void {
    if (!v5Active() || save.act !== "evening") return;
    const canvas = shell.querySelector<HTMLCanvasElement>("[data-v5-evening-canvas]");
    if (!canvas) return;
    paintV5Now(canvas, () =>
      paintPixelV5Evening(canvas, {
        day: report.day,
        topDish: report.topDish,
        topDishCount: posterModel ? posterModel.topDishCount : null,
        revenue: report.revenue,
        served: report.served,
        quote: outcome.text.body,
        canPoster: !!posterModel,
        statusText: "营业结束 · 晚报已出",
      }),
    );
  }

  function morningHtml(outcome: NarrativeOutcome<MorningText>): string {
    const m = outcome.text;
    const briefAnyLocal = m.brief.some((_, i) => fieldLocal(outcome, `brief.${i}`));
    const market = marketToday(state);
    return `<section class="daily-panel daily-morning${v5Active() ? " daily-v5-morning" : ""}" data-flow-act="morning">
      <p class="daily-kicker">日循环 · 第 ${save.day} 天</p>
      <div class="daily-ai-card">
        <div class="daily-who-row">
          <p class="daily-who">${esc(aiName)} · 晨报</p>
          ${
            openingRename
              ? `<span class="daily-rename-form"><input class="daily-rename-input" type="text" data-flow-ai-name maxlength="4" value="${esc(aiName)}" aria-label="店长名（二到四字）" autocomplete="off" /><button type="button" class="daily-rename-save" data-flow-ai-name-save>就叫这个</button></span>`
              : `<button type="button" class="daily-rename" data-flow-rename>店长：${esc(aiName)} ✎</button>`
          }
        </div>
        <div class="daily-local-market" data-local-market><b>南宁 · ${esc(market.name)}</b><span>${esc(market.line)}</span></div>
        <p class="daily-greet" data-ai-voice="morning-greet" data-ai-local="${slotLocalAttr(outcome, "greet")}"><span data-flow-greet>${esc(m.greet)}</span></p>
        <ul class="daily-brief" data-ai-voice="morning-brief" data-ai-local="${briefAnyLocal ? "1" : "0"}">
          ${m.brief.map((line, i) => `<li data-flow-brief data-ai-local="${slotLocalAttr(outcome, `brief.${i}`)}">${esc(line)}</li>`).join("")}
        </ul>
      </div>
      ${defaultsCardHtml(state)}
      <div class="daily-morning-tools">
        <span class="daily-dialect" role="switch" tabindex="0" data-flow-dialect data-act="flow-dialect" data-dialect="${dialect}" aria-checked="${dialect === "dialect"}" aria-label="切换阿莫方言，当前${dialect === "dialect" ? "南宁话" : "普通话"}">方言：${dialect === "dialect" ? "南宁话" : "普通话"}</span>
        <span class="daily-amo-open" role="link" tabindex="0" data-amo-open data-act="flow-memory">阿莫记得的小事 ›</span>
      </div>
      <div class="daily-actions">
        <button type="button" class="daily-primary" data-flow-cta="to-cards" data-act="flow-to-cards">看今天的牌</button>
      </div>
      <p class="daily-more">
        <span class="daily-link daily-more-link" role="link" tabindex="0" data-flow-cta="craft" data-act="flow-craft">老手艺（自己调）›</span>
        <span class="daily-link daily-more-link" role="link" tabindex="0" data-flow-effort="classic" data-act="flow-effort-classic">自己看店 ›</span>
      </p>
    </section>`;
  }

  function cardsHtml(outcome: NarrativeOutcome<MorningText>): string {
    const cards: CardDef[] = pickCards(state);
    if (v5Active()) return cardsV5Html(cards, outcome);
    return `<section class="daily-panel daily-cards" data-flow-act="cards">
      <header class="daily-head">
        <p class="daily-kicker daily-kicker-row"><span>选一张今天的牌</span><span class="daily-deck-open" role="link" tabindex="0" data-flow-cta="deck" data-act="flow-deck">牌库 ${CARDS.length} 张 ›</span></p>
        <h1>老板，今天怎么卖？</h1>
      </header>
      <div class="daily-deck">
        ${cards
          .map(
            (card) => `<button type="button" class="daily-card" data-card-id="${esc(card.id)}" data-act="flow-pick-card">
              <span class="daily-card-top"><b data-card-name>${esc(card.name)}</b><em data-card-stake>${esc(card.stake)}</em></span>
              <span class="daily-card-do" data-card-do>${esc(card.do)}</span>
              <span class="daily-card-why" data-card-why data-ai-voice="card-why" data-ai-local="${slotLocalAttr(outcome, `cardWhy.${card.id}`)}">${esc(outcome.text.cardWhy[card.id] ?? "")}</span>
            </button>`,
          )
          .join("")}
      </div>
      <button type="button" class="daily-link" data-flow-cta="back-morning" data-act="flow-back">回晨报</button>
    </section>`;
  }

  /**
   * 批 MB95′ · 广西像素风 V5 选牌幕。
   * 画布负责已拍板的样子；下面透明热区保留旧 DOM 字段与一键开张，
   * 让读屏、键盘、已有探针和无障碍焦点仍然走真实按钮。
   */
  function cardsV5Html(cards: CardDef[], outcome: NarrativeOutcome<MorningText>): string {
    const count = Math.max(1, Math.min(3, cards.length));
    const cardButtons = cards
      .slice(0, 3)
      .map((card, idx) => {
        const why = outcome.text.cardWhy[card.id] ?? card.why;
        const kind = cardById(card.id)?.kind === "steady" ? "稳牌" : "赌牌";
        const label = `${kind}：${card.name}。做什么：${card.do} 押什么：${card.stake} 阿莫说：${why}`;
        return `<button type="button" class="daily-card v5-hit v5-card-hot v5-card-${idx}" style="--v5-card:${idx}" data-card-id="${esc(card.id)}" data-act="flow-pick-card" aria-label="${esc(label)}">
          <span class="v5-ghost v5-ghost-name" data-card-name aria-hidden="true">${esc(card.name)}</span>
          <span class="v5-ghost v5-ghost-do" data-card-do aria-hidden="true">${esc(card.do)}</span>
          <span class="v5-ghost v5-ghost-stake" data-card-stake aria-hidden="true">${esc(card.stake)}</span>
          <span class="v5-ghost v5-ghost-why" data-card-why data-ai-voice="card-why" data-ai-local="${slotLocalAttr(outcome, `cardWhy.${card.id}`)}" aria-hidden="true">${esc(why)}</span>
        </button>`;
      })
      .join("");
    return `<section class="daily-panel daily-cards daily-v5-cards" data-flow-act="cards" data-v5-screen="select">
      <canvas class="daily-v5-canvas v5-select-canvas" data-v5-select-canvas width="720" height="450" role="img" aria-label="广西像素风选牌界面：老友，今天怎么卖？壮锦边托盘上放着今天可打的牌"></canvas>
      <header class="daily-head v5-a11y">
        <p class="daily-kicker daily-kicker-row"><span>选一张今天的牌</span></p>
        <h1>老友，今天怎么卖？</h1>
        <p>今天有 ${count} 张牌可打。</p>
      </header>
      ${cardButtons}
  <span class="v5-hit v5-deck-hit daily-deck-open" role="link" tabindex="0" data-v5-short="牌库" data-flow-cta="deck" data-act="flow-deck" aria-label="打开牌库一览">牌库 ${CARDS.length} 张</span>
  <button type="button" class="v5-hit v5-back-hit daily-link" data-v5-short="回晨报" data-flow-cta="back-morning" data-act="flow-back" aria-label="回晨报">回晨报</button>
  <button type="button" class="v5-hit v5-primary-hit daily-primary" data-v5-short="开张" data-flow-cta="pick-current" data-act="flow-pick-current" aria-label="就按第一张牌卖">就按这张卖 →</button>
    </section>`;
  }

  /** 牌库的真实语义 DOM：旧样式直接显示；V5 时退到无障碍层，数据一个字段不改。 */
  function deckRowsHtml(): string {
    return CARDS.map((card) => {
      const ok = cardAvailable(state, card.id);
      const lock = ok ? "" : cardLockText(state, card.id);
      const tag = card.kind === "steady" ? "稳" : "赌";
      return `<article class="daily-deck-row${ok ? "" : " is-locked"}" data-deck-card="${esc(card.id)}" data-deck-avail="${ok ? "1" : "0"}" data-deck-kind="${esc(card.kind)}"${ok ? "" : ` data-card-locked="1" aria-disabled="true"`}>
        <div class="daily-deck-rowtop">
          <b class="daily-deck-name" data-deck-name>${esc(card.name)}</b>
          <span class="daily-deck-state" data-deck-state>${ok ? "今天能打" : "今天打不了"}</span>
        </div>
        <p class="daily-deck-do" data-deck-do>${esc(card.do)}</p>
        <p class="daily-deck-stake" data-deck-stake><span class="daily-deck-tag">${tag}</span>${esc(card.stake)}</p>
        ${ok ? "" : `<p class="daily-deck-lock" data-deck-lock>为什么打不了：${esc(lock)}</p>`}
      </article>`;
    }).join("");
  }

  /** V5 牌库：同一张米纸账页上的 3×4 像素格；可见热区只保留“回选牌”，牌格不冒充可点。 */
  function deckV5Html(): string {
    const playable = CARDS.filter((c) => cardAvailable(state, c.id)).length;
    const rows = deckRowsHtml();
    return `<section class="daily-panel daily-deck-page daily-v5-cards daily-v5-deck" data-flow-act="deck" data-v5-screen="deck">
      <canvas class="daily-v5-canvas v5-deck-canvas" data-v5-deck-canvas width="720" height="450" role="img" aria-label="晨报牌库：${CARDS.length} 张牌，今天能打 ${playable} 张。每张牌的牌名、稳赌和能不能打列在本页文字中。"></canvas>
      <div class="v5-a11y">
        <header class="daily-head"><p class="daily-kicker">牌库 · 共 ${CARDS.length} 张（今天能打 ${playable} 张）</p><h1>十二张牌都在这儿</h1></header>
        <p class="daily-deck-lead">每张牌都写清做什么、赌什么。灰着的今天打不了，下面写着为什么。</p>
        <div class="daily-deck-list">${rows}</div>
      </div>
      <span role="link" tabindex="0" class="daily-link v5-hit v5-deck-back-hit daily-deck-back" data-flow-cta="deck-back" data-act="flow-deck-back" aria-label="回选牌">回选牌</span>
    </section>`;
  }

  /** 牌库一览：今天能打几张、每张赌什么；今天打不了的写清为什么 */
  function deckHtml(): string {
    if (v5Active()) return deckV5Html();
    const playable = CARDS.filter((c) => cardAvailable(state, c.id)).length;
    const rows = deckRowsHtml();
    return `<section class="daily-panel daily-deck-page" data-flow-act="deck">
      <header class="daily-head"><p class="daily-kicker">牌库 · 共 ${CARDS.length} 张（今天能打 ${playable} 张）</p><h1>十二张牌都在这儿</h1></header>
      <p class="daily-deck-lead">每张牌都写清做什么、赌什么。灰着的今天打不了，下面写着为什么。</p>
      <div class="daily-deck-list">${rows}</div>
      <span role="link" tabindex="0" class="daily-link daily-deck-back" data-flow-cta="deck-back" data-act="flow-deck-back">回选牌</span>
    </section>`;
  }

  function runningHtml(): string {
    const report = preview?.report;
    const total = report?.served ?? 0;
    return `<section class="daily-panel daily-running" data-flow-act="running">
      <p class="daily-kicker">开档营业中</p>
      <div class="daily-cook">
        <div class="daily-steam" aria-hidden="true"><i></i><i></i><i></i></div>
        <p class="daily-who">${esc(aiName)}在掌勺，不用点也会开完。</p>
        <p class="daily-running-title">今天卖出 <b data-flow-served>${total} 碗</b></p>
        <div class="daily-progress" data-flow-progress role="progressbar" aria-label="今天营业进度" aria-valuemin="0" aria-valuemax="100" aria-valuenow="0"><i></i></div>
        <div class="daily-pop-layer" data-flow-pops aria-live="polite" aria-atomic="false"></div>
        <p class="daily-beat" data-flow-beat>炉火正旺，等第一碗出锅。</p>
      </div>
      <div class="daily-actions">
        ${
          fireMax > 0
            ? `<button type="button" class="daily-fire" data-flow-fire data-act="flow-fire" data-arm="${arm}"${save.fireUsed >= fireMax || fireDead ? " disabled" : ""}>添一把火（还剩 ${Math.max(0, fireMax - save.fireUsed)} 次）</button>`
            : `<button type="button" class="daily-fire" data-flow-fire data-act="flow-fire" data-arm="${arm}" disabled>添一把火（这一组今天不添火）</button>`
        }
      </div>
      ${runNotice ? `<p class="daily-run-note">${esc(runNotice)}</p>` : ""}
    </section>`;
  }

  /**
   * 批 MB95′ · 广西像素风 V5 晚报幕。
   * Canvas 画已确认的像素晚报；完整真实文案仍留在无障碍层里，日结、小报、记忆数据一个不改。
   */
  function eveningV5Html(report: DailyFacts, outcome: NarrativeOutcome<EveningText>): string {
    const t = outcome.text;
    return `<section class="daily-panel daily-evening daily-v5-evening" data-flow-act="evening" data-v5-screen="evening">
      <canvas class="daily-v5-canvas v5-evening-canvas" data-v5-evening-canvas width="720" height="450" role="img" aria-label="广西像素风收市晚报：今日头牌、进账、卖出碗数与阿莫的收尾"></canvas>
      <div class="daily-ai-card daily-evening-card v5-a11y">
        <p class="daily-who">${esc(aiName)} · 晚报</p>
        <h1 class="daily-evening-title" data-ai-voice="evening-headline" data-ai-local="${slotLocalAttr(outcome, "headline")}"><span data-flow-headline>${esc(t.headline)}</span></h1>
        <p class="daily-evening-body" data-flow-body data-ai-local="${slotLocalAttr(outcome, "body")}">${esc(t.body)}</p>
        <div class="daily-stats" aria-label="今日四格账">
          <div class="daily-stat"><span>进账</span><b data-flow-stat="revenue">${Math.round(report.revenue)}</b></div>
          <div class="daily-stat"><span>卖出</span><b data-flow-stat="served">${Math.round(report.served)}</b></div>
          <div class="daily-stat"><span>钱匣</span><b data-flow-stat="cash">${Math.round(report.cash)}</b></div>
          <div class="daily-stat"><span>味道</span><b data-flow-stat="score">${Math.round(report.score)}</b></div>
        </div>
        <div class="daily-best"><p class="daily-slot-label">今日之最</p><p data-flow-best data-ai-voice="evening-best" data-ai-local="${slotLocalAttr(outcome, "best")}">${esc(eveningBestLine(t.best, report, aiName, dialect === "dialect" ? { dialect } : undefined))}</p></div>
        <div class="daily-hook"><p class="daily-slot-label">明日预告</p><p data-flow-hook data-ai-voice="evening-hook" data-ai-local="${slotLocalAttr(outcome, "hook")}">${esc(t.hook)}</p></div>
        <ul class="daily-hotlist" data-ai-local="${slotLocalAttr(outcome, "hotlist") === "1" ? "1" : "0"}">${t.hotlist.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
      </div>
      ${
        amoLine
          ? `<p class="daily-amo-remember v5-a11y" data-amo-remember data-amo-fact="${esc(amoLine.factId)}" data-amo-template="${esc(amoLine.templateId)}" data-amo-mention="${esc(amoLine.mentionKey)}"><span class="daily-amo-tag">阿莫记得</span><span data-amo-line-text>${esc(amoLine.text)}</span></p>`
          : ""
      }
      <div class="daily-actions v5-evening-actions">
    <button type="button" class="daily-primary v5-hit v5-next-hit" data-v5-short="等明天" data-flow-cta="next-day" data-act="flow-next-day" aria-label="明天见，开始下一天">收下晚报，等明天</button>
    ${posterModel ? `<button type="button" class="daily-link daily-poster-open v5-hit v5-poster-hit" data-v5-short="印晚报" data-flow-cta="poster" data-act="flow-poster" aria-label="把今天印成晚报小报">把今天印成晚报</button><span class="daily-poster-note" data-flow-poster-note role="status" hidden></span>` : ""}
      </div>
    </section>`;
  }

  function eveningHtml(report: DailyFacts, outcome: NarrativeOutcome<EveningText>): string {
    if (v5Active()) return eveningV5Html(report, outcome);
    const t = outcome.text;
    const hotLocal = slotLocalAttr(outcome, "hotlist") === "1";
    return `<section class="daily-panel daily-evening" data-flow-act="evening">
      <p class="daily-kicker">日循环 · 晚报</p>
      <div class="daily-ai-card daily-evening-card">
        <p class="daily-who">${esc(aiName)} · 晚报</p>
        <h1 class="daily-evening-title" data-ai-voice="evening-headline" data-ai-local="${slotLocalAttr(outcome, "headline")}"><span data-flow-headline>${esc(t.headline)}</span></h1>
        <p class="daily-evening-body" data-flow-body data-ai-local="${slotLocalAttr(outcome, "body")}">${esc(t.body)}</p>
        <div class="daily-stats" aria-label="今日四格账">
          <div class="daily-stat"><span>进账</span><b data-flow-stat="revenue">${Math.round(report.revenue)}</b></div>
          <div class="daily-stat"><span>卖出</span><b data-flow-stat="served">${Math.round(report.served)}</b></div>
          <div class="daily-stat"><span>钱匣</span><b data-flow-stat="cash">${Math.round(report.cash)}</b></div>
          <div class="daily-stat"><span>味道</span><b data-flow-stat="score">${Math.round(report.score)}</b></div>
        </div>
        <div class="daily-best"><p class="daily-slot-label">今日之最</p><p data-flow-best data-ai-voice="evening-best" data-ai-local="${slotLocalAttr(outcome, "best")}">${esc(eveningBestLine(t.best, report, aiName, dialect === "dialect" ? { dialect } : undefined))}</p></div>
        <div class="daily-hook"><p class="daily-slot-label">明日预告</p><p data-flow-hook data-ai-voice="evening-hook" data-ai-local="${slotLocalAttr(outcome, "hook")}">${esc(t.hook)}</p></div>
        <ul class="daily-hotlist" data-ai-local="${hotLocal ? "1" : "0"}">${t.hotlist.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
      </div>
      ${amoLine ? `<p class="daily-amo-remember" data-amo-remember data-amo-fact="${esc(amoLine.factId)}" data-amo-template="${esc(amoLine.templateId)}" data-amo-mention="${esc(amoLine.mentionKey)}"><span class="daily-amo-tag">阿莫记得</span><span data-amo-line-text>${esc(amoLine.text)}</span></p>` : ""}
      <div class="daily-actions">
        <button type="button" class="daily-primary" data-flow-cta="next-day" data-act="flow-next-day">收下晚报，等明天</button>
        ${posterModel ? `<button type="button" class="daily-link daily-poster-open" data-flow-cta="poster" data-act="flow-poster">把今天印成晚报</button><span class="daily-poster-note" data-flow-poster-note role="status" hidden></span>` : ""}
      </div>
    </section>`;
  }

  const PACE_VISIBLE: Record<LivePaceId, string> = { slow: "慢", std: "标准", fast: "快" };

  function liveClock(minute: number): string {
    const m = Math.max(0, Math.min(LIVE_MINUTES, Math.floor(minute)));
    return `${String(6 + Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
  }

  /** live 营业幕只有透明取景槽、顶条和底条；店景 canvas 始终在下面。 */
  function liveHtml(): string {
    const v5 = v5Active();
    return `<section class="daily-live" data-flow-act="running" aria-label="营业中">
      ${v5 ? `<div class="daily-v5-frame">
      <canvas class="daily-v5-live-bg" data-v5-live-canvas width="720" height="450" aria-hidden="true"></canvas>` : ""}
      <header class="daily-live-top" data-live-top>
        <div class="daily-live-row">
          <b data-live-day>第 ${save.day} 天</b>
          <span data-live-clock>${liveClock(0)}</span>
        </div>
        <div class="daily-live-row">
          <span class="daily-live-metric">已卖 <b data-live-served>0</b> 碗</span>
          <span class="daily-live-metric" data-live-revenue>今日营收 ¥0</span>
        </div>
      </header>
      <div class="daily-live-stage" data-live-stage>
        <canvas class="daily-live-fx" data-live-fx aria-hidden="true"></canvas>
        <div class="daily-live-overlay" data-live-overlay></div>
        <div class="daily-live-talk" data-live-talk-layer aria-hidden="true"></div>
        <div class="daily-live-money" data-live-money-layer aria-hidden="true"></div>
        <div class="daily-live-amo" data-live-amo-layer aria-hidden="true"></div>
      </div>
      <footer class="daily-live-bottom" data-live-bottom data-hand-arm="${arm}" data-hand-used="${hand.fireUsed}" data-hand-max="${fireMax}">
        <button type="button" data-live-close data-v5-short="收市" data-act="flow-live-close">收市</button>
        <button type="button" data-live-pace data-v5-short="节奏" data-act="flow-live-pace" data-pace="${livePace}" aria-label="切换营业节奏">节奏：${PACE_VISIBLE[livePace]}</button>
      </footer>
      ${v5 ? "</div>" : ""}
    </section>`;
  }

  function paintLive(): void {
    if (!live || BOX_MODE || save.act !== "running") return;
    const st = live.state;
    const served = shell.querySelector<HTMLElement>("[data-live-served]");
    const revenue = shell.querySelector<HTMLElement>("[data-live-revenue]");
    const clock = shell.querySelector<HTMLElement>("[data-live-clock]");
    if (served) served.textContent = String(st.flow.servedToday);
    if (revenue) revenue.textContent = `今日营收 ¥${st.flow.revenueToday}`;
    if (clock) clock.textContent = liveClock(st.flow.minuteOfDay);
    paintV5Live();
  }

  /** 批 MB87′：手边（底栏 1 枚）、头顶气泡（舞台 1 枚）、事件纸条（6 秒倒计时）——只动自己建的节点。 */
  function paintHand(now: number): void {
    if (BOX_MODE || !live || save.act !== "running") return;
    const bottom = shell.querySelector<HTMLElement>("[data-live-bottom]");
    const overlay = shell.querySelector<HTMLElement>("[data-live-overlay]");
    if (!bottom || !overlay) return;
    bottom.dataset.handArm = arm;
    bottom.dataset.handUsed = String(hand.fireUsed);
    bottom.dataset.handMax = String(fireMax);
    const pending = live.state.events.pending;
    // 手边：底栏按钮，有才出现
    let slotBtn = bottom.querySelector<HTMLButtonElement>("[data-live-hand]");
    const wantSlot = !pending && hand.slot ? hand.slot : null;
    if (!wantSlot) {
      slotBtn?.remove();
    } else {
      if (!slotBtn) {
        slotBtn = document.createElement("button");
        slotBtn.type = "button";
        slotBtn.dataset.liveHand = "";
        slotBtn.dataset.act = "flow-live-hand";
        bottom.insertBefore(slotBtn, bottom.firstChild);
      }
      if (slotBtn.dataset.handKind !== wantSlot) {
        slotBtn.dataset.handKind = wantSlot;
        slotBtn.textContent = `手边：${HAND_LABEL[wantSlot]}`;
        slotBtn.setAttribute("aria-label", `手边：${HAND_LABEL[wantSlot]}（可选）`);
      }
    }
    // 头顶气泡：舞台浮层，最多 1 枚
    let bubble = overlay.querySelector<HTMLButtonElement>("[data-live-bubble]");
    const wantBubble = !pending && hand.bubble ? hand.bubble.kind : null;
    if (!wantBubble) {
      bubble?.remove();
    } else {
      if (!bubble) {
        bubble = document.createElement("button");
        bubble.type = "button";
        bubble.dataset.liveBubble = "";
        bubble.dataset.act = "flow-live-hand";
        overlay.appendChild(bubble);
      }
      if (bubble.dataset.handKind !== wantBubble) {
        bubble.dataset.handKind = wantBubble;
        bubble.textContent = HAND_LABEL[wantBubble];
        bubble.setAttribute("aria-label", `${HAND_LABEL[wantBubble]}（可选）`);
      }
    }
    // 事件纸条：真标题 + 两枚选项 + 倒计时
    const info = pending ? eventPaper(live.state) : null;
    let paper = overlay.querySelector<HTMLElement>("[data-live-event]");
    if (!info) {
      paper?.remove();
      return;
    }
    if (!paper) {
      bubble?.remove();
      paper = document.createElement("div");
      paper.dataset.liveEvent = "";
      paper.setAttribute("role", "dialog");
      paper.setAttribute("aria-label", "今日一件事");
      const title = document.createElement("div");
      title.className = "daily-live-event-title";
      title.dataset.liveEventTitle = "";
      title.textContent = info.title;
      const choices = document.createElement("div");
      choices.className = "daily-live-event-choices";
      for (let i = 0; i < 2; i += 1) {
        const b = document.createElement("button");
        b.type = "button";
        b.dataset.liveEventChoice = String(i);
        b.dataset.act = "flow-live-event";
        b.textContent = info.choices[i];
        if (!info.choices[i]) b.hidden = true;
        choices.appendChild(b);
      }
      const count = document.createElement("div");
      count.className = "daily-live-event-count";
      count.dataset.liveEventCount = "";
      paper.append(title, choices, count);
      overlay.appendChild(paper);
    }
    const count = paper.querySelector<HTMLElement>("[data-live-event-count]");
    const secs = String(paperSecondsLeft(hand, now));
    if (count && count.textContent !== secs) count.textContent = secs;
  }

  /** 批 MB88′ 给话：清空三层与分钟读数（新开一局 / 收市 / 恢复重放前）。不动 MB87 的手边、气泡、纸条。 */
  function resetTalk(): void {
    talkGuests = [];
    talkMoneys = [];
    talkAmo = null;
    talkPrev = null;
    talkLastMinute = 0;
    for (const sel of ["[data-live-talk-layer]", "[data-live-money-layer]", "[data-live-amo-layer]"]) {
      const layer = shell.querySelector<HTMLElement>(sel);
      if (layer) {
        layer.textContent = "";
        delete layer.dataset.sig;
      }
    }
  }

  /** MB91′：释放上一幕的 FX 句柄（render 重建 DOM / 收市 / 切幕前调用）。 */
  function disposeLiveFx(): void {
    if (liveFx) {
      try {
        liveFx.dispose();
      } catch {
        /* 纯表现层：绝不影响营业 */
      }
    }
    liveFx = null;
    liveFxPrev = null;
  }

  /** MB91′：营业幕挂载 FX；无 Canvas2D/异常时 createLiveFx 自己退回 noop。 */
  function mountLiveFx(): void {
    disposeLiveFx();
    if (BOX_MODE || save.act !== "running" || !live) return;
    const canvas = shell.querySelector<HTMLCanvasElement>("canvas[data-live-fx]");
    if (!canvas) return;
    const stage = shell.querySelector<HTMLElement>("[data-live-stage]");
    const rect = stage ? stage.getBoundingClientRect() : null;
    try {
      liveFx = createLiveFx(canvas, {
        width: rect && rect.width > 0 ? rect.width : 360,
        height: rect && rect.height > 0 ? rect.height : 480,
      });
      liveFxPrev = liveViewOf(live.state);
    } catch {
      liveFx = null;
      liveFxPrev = null;
    }
  }

  /** MB92′：把现场音频控制器的只读读数挂在既有 daily 根节点上，探针不需要新增 window 出口。 */
  function publishAudioState(): void {
    const s = liveAudio?.stats();
    if (!s) {
      shell.dataset.audioState = "idle";
      shell.dataset.audioPlayed = "0,0,0";
      shell.dataset.audioAccount = "0,0,0";
      shell.dataset.audioActive = "0,0";
      shell.dataset.audioPeaks = "0,0,0.0000";
      shell.dataset.audioThrottled = "0,0,0";
      return;
    }
    shell.dataset.audioState = s.state;
    shell.dataset.audioPlayed = `${s.played.sizzle},${s.played.bowl},${s.played.coin}`;
    shell.dataset.audioAccount = `${s.bowls},${s.coinEvents},${Math.round(s.coinAmount * 100) / 100}`;
    shell.dataset.audioActive = `${s.activeVoices},${s.activeSources}`;
    shell.dataset.audioPeaks = `${s.peakVoices},${s.peakSources},${s.peakLocalGain.toFixed(4)}`;
    shell.dataset.audioThrottled = `${s.throttled.sizzle},${s.throttled.bowl},${s.throttled.coin}`;
  }

  /**
   * MB92′：只有已解锁总线的真实输出可用时才挂现场声。
   * 此函数由 audio/engine 的解锁、静音、SFX 开关事件重入；它自己不创建/恢复 WebAudio 上下文。
   */
  function reconcileLiveAudio(): void {
    const eligible = !BOX_MODE && save.act === "running" && !!live && !live.done;
    if (!eligible || !live) {
      if (liveAudio) liveAudio.suspend();
      liveAudioLive = null;
      liveAudioPrev = null;
      liveAudioHeatHandled = false;
      publishAudioState();
      return;
    }
    const ctx = audioContext();
    const out = masterGain();
    if (!ctx || !out) {
      publishAudioState();
      return;
    }
    if (!liveAudio) {
      try {
        liveAudio = createLiveAudio(ctx, {
          output: out,
          isActive: () => !BOX_MODE && save.act === "running" && !!live && !live.done,
          onChange: publishAudioState,
        });
      } catch {
        liveAudio = null;
      }
    }
    if (!liveAudio) {
      publishAudioState();
      return;
    }
    liveAudio.setMuted(isMuted() || !isSfxOn());
    if (document.visibilityState === "hidden") liveAudio.suspend();
    else liveAudio.resume();
    if (liveAudioLive !== live) {
      liveAudioLive = live;
      liveAudioPrev = liveViewOf(live.state);
      liveAudioHeatHandled = false;
    }
    if (!liveAudioHeatHandled) {
      // 边沿只消费一次：若此刻正好静音/隐藏，也标记已处理，解除后绝不补放。
      liveAudioHeatHandled = true;
      liveAudio.trigger("sizzle");
    }
    publishAudioState();
  }

  /** 收市/切幕/离开营业时停本批的声源；控制器的只读累计保留到页面末，便于跨日核对无重响。 */
  function stopLiveAudioRun(): void {
    if (liveAudio) liveAudio.suspend();
    liveAudioLive = null;
    liveAudioPrev = null;
    liveAudioHeatHandled = false;
    publishAudioState();
  }

  /** MB91′：每次真实推进分钟后做视图差分；只把真增量交给粒子层。 */
  function applyLiveFx(now: number): void {
    if (!live) return;
    const next = liveViewOf(live.state);
    if (liveFx) {
      const prev = liveFxPrev ?? next;
      const events = diffLiveView(prev, next);
      liveFxPrev = next;
      if (events.length > 0) {
        try {
          liveFx.apply(events, now);
        } catch {
          /* 纯表现层：绝不影响营业 */
        }
      }
    }
    if (liveAudio) {
      const prev = liveAudioPrev ?? next;
      const events = diffLiveView(prev, next);
      liveAudioPrev = next;
      let audioEvents = 0;
      for (const event of events) {
        // 只认三种真实事件。heatTier / queueDelta / settled 不进声音，绝不把热度换成倒计时或假进度。
        if (event.kind === "bowlServed" && event.count > 0) {
          audioEvents += 1;
          liveAudio.trigger("bowl", { count: event.count, eventId: event.seq });
        } else if (event.kind === "cashIn" && event.amount > 0) {
          audioEvents += 1;
          liveAudio.trigger("coin", { amount: event.amount, eventId: event.seq });
        }
      }
      if (audioEvents > 0) publishAudioState();
    }
  }

  /** 批 MB88′：把三层里还活着的节点同步到 DOM；按 uid / seq 增量增删，已有节点不重建、不打断入场动画。 */
  function paintTalk(now: number): void {
    if (BOX_MODE || save.act !== "running") return;
    const gLayer = shell.querySelector<HTMLElement>("[data-live-talk-layer]");
    const mLayer = shell.querySelector<HTMLElement>("[data-live-money-layer]");
    const aLayer = shell.querySelector<HTMLElement>("[data-live-amo-layer]");
    talkGuests = talkGuests.filter((g) => now - g.bornAt < TALK_BUBBLE_MS);
    talkMoneys = talkMoneys.filter((m) => now - m.bornAt < TALK_MONEY_MS);
    if (talkAmo && now - talkAmo.bornAt >= TALK_AMO_MS) talkAmo = null;
    if (gLayer) {
      // 同一 uid 至多一枚；过期只摘对应节点，仍活着的保持原节点（动画不重播）。
      const alive = new Map<string, GuestBubble>();
      for (const g of talkGuests) alive.set(g.uid, g);
      for (const el of Array.from(gLayer.children) as HTMLElement[]) {
        if (!alive.has(el.dataset.talkUid ?? "")) el.remove();
      }
      for (const g of alive.values()) {
        if (Array.from(gLayer.children).some((el) => (el as HTMLElement).dataset.talkUid === g.uid)) continue;
        const span = document.createElement("span");
        span.dataset.liveTalk = "";
        span.dataset.talkKind = g.kind;
        span.dataset.talkUid = g.uid;
        span.textContent = g.text;
        gLayer.appendChild(span);
      }
    }
    if (mLayer) {
      const seqs = new Set(talkMoneys.map((m) => String(m.seq)));
      for (const el of Array.from(mLayer.children) as HTMLElement[]) {
        if (!seqs.has(el.dataset.talkSeq ?? "")) el.remove();
      }
      for (const m of talkMoneys) {
        if (Array.from(mLayer.children).some((el) => (el as HTMLElement).dataset.talkSeq === String(m.seq))) continue;
        const span = document.createElement("span");
        span.dataset.liveMoney = "";
        span.dataset.amount = String(m.amount);
        span.dataset.talkSeq = String(m.seq);
        span.textContent = formatMoney(m.amount);
        mLayer.appendChild(span);
      }
    }
    if (aLayer) {
      const born = talkAmo ? String(talkAmo.bornAt) : "";
      const cur = aLayer.firstElementChild as HTMLElement | null;
      if (!talkAmo) {
        if (cur) aLayer.textContent = "";
      } else if (!cur || cur.dataset.talkSeq !== born) {
        // 新的一句阿莫：换新节点让入场动画重播（同刻仍只有 1 枚）。
        aLayer.textContent = "";
        const span = document.createElement("span");
        span.dataset.liveAmo = "";
        span.dataset.talkSeq = born;
        span.textContent = talkAmo.text;
        aLayer.appendChild(span);
      }
    }
  }

  /**
   * 批 MB88′：live 每次真推进一分钟后读一次真实快照，产出这一分钟该有的话与真钱增量。
   * 只做展示取舍：气泡/飘钱/阿莫都不写回 sim；同刻客人 ≤3、飘钱 ≤2、阿莫 ≤1。
   */
  function speakAtMinute(now: number): void {
    if (BOX_MODE || !live || save.act !== "running") return;
    const st = live.state;
    const minute = live.minutes;
    if (minute <= talkLastMinute) return;
    const out = runTalkAt(st, dialect, talkPrev, minute);
    talkLastMinute = minute;
    for (const g of out.guests) {
      if (talkGuests.some((x) => x.uid === g.uid)) continue;
      if (talkGuests.length >= TALK_MAX_GUESTS) break;
      talkGuests.push({ uid: g.uid, kind: g.kind, text: g.text, bornAt: now });
    }
    if (out.money > 0) {
      talkMoneySeq += 1;
      talkMoneys.push({ amount: out.money, bornAt: now, seq: talkMoneySeq });
      while (talkMoneys.length > TALK_MAX_MONEYS) talkMoneys.shift();
    }
    if (out.amo) talkAmo = { text: out.amo, bornAt: now };
    const flow = st.flow;
    const waitingNow = Array.isArray(flow.customers)
      ? flow.customers.filter((c) => c && c.status === "waiting").length
      : 0;
    talkPrev = {
      satCount: Number.isFinite(flow.satCountToday) ? flow.satCountToday : 0,
      lastSat: Number.isFinite(flow.lastSatisfaction) ? flow.lastSatisfaction : -1,
      revenue: Number.isFinite(flow.revenueToday) ? Math.round(flow.revenueToday) : 0,
      praised: (talkPrev?.praised ?? false) || out.guests.some((g) => g.kind === "praise"),
      waiting: waitingNow,
      amoCount: (talkPrev?.amoCount ?? 0) + (out.amo ? 1 : 0),
      busy: (talkPrev?.busy ?? false) || out.amoTrigger === "busy",
    };
  }

  /** 刷新恢复时用恢复出来的快照重取读数：money 首分钟不飘、praise 不重播、amo 不乱补。 */
  function resumeTalk(now: number): void {
    if (BOX_MODE || !live || save.act !== "running") return;
    const flow = live.state.flow;
    talkGuests = [];
    talkMoneys = [];
    talkAmo = null;
    talkLastMinute = live.minutes;
    const waitingNow = Array.isArray(flow.customers)
      ? flow.customers.filter((c) => c && c.status === "waiting").length
      : 0;
    talkPrev = {
      satCount: Number.isFinite(flow.satCountToday) ? flow.satCountToday : 0,
      lastSat: Number.isFinite(flow.lastSatisfaction) ? flow.lastSatisfaction : -1,
      revenue: Number.isFinite(flow.revenueToday) ? Math.round(flow.revenueToday) : 0,
      praised: Number.isFinite(flow.satCountToday) && flow.satCountToday > 0,
      waiting: waitingNow,
      // 恢复不重播开锅句；当天已说过的不补说，最多只剩首次夸或忙/收市之一，不会连发。
      amoCount: 1,
      busy: waitingNow >= BUSY_WAITING,
    };
    paintTalk(now);
  }

  /** 把 live 当刻的 state 刷回主 state 与 laoyou.save.v4（点击后 / 事件结算后 / 收市时）。 */
  function flushLive(): void {
    if (BOX_MODE || !live) return;
    applyImported(state, live.state);
    persistGame();
  }

  function persistLive(): void {
    if (BOX_MODE || !live || save.act !== "running" || !save.planId) return;
    try {
      const snap: LiveSnapshot = {
        v: 1,
        day: live.state.day,
        month: live.state.month,
        planId: save.planId,
        fireUsed: hand.fireUsed,
        pace: livePace,
        startedAt: startedAt ?? Date.now(),
        minute: live.minutes,
        served: live.state.flow.servedToday,
        pendingSince: hand.pendingSince,
        state: serialize(live.state),
        from: liveFrom ?? serialize(state),
        log: liveLog.slice(),
        spent: hand.spent.slice(),
        slot: hand.slot,
      };
      storage.setItem(LIVE_SAVE_KEY, JSON.stringify(snap));
    } catch {
      /* 快照写不进去只影响刷新续走，不打断营业 */
    }
  }

  function clearLive(): void {
    try {
      storage.removeItem(LIVE_SAVE_KEY);
    } catch {
      /* 无存储时无键可删 */
    }
  }

  /** 批 MB87′：从 `laoyou.daily.live.v1` 续走营业。坏快照 → 删键返 false（调用方按旧口径 runDay 收口，不白屏）。 */
  function restoreLive(): boolean {
    if (BOX_MODE || save.act !== "running" || !save.planId) return false;
    let raw: string | null = null;
    try {
      raw = storage.getItem(LIVE_SAVE_KEY);
    } catch {
      raw = null;
    }
    if (!raw) return false;
    try {
      const snap = JSON.parse(raw) as Partial<LiveSnapshot> | null;
      if (
        !snap || snap.v !== 1 || typeof snap.planId !== "string" || snap.planId !== save.planId ||
        snap.day !== state.day || snap.month !== state.month ||
        typeof snap.from !== "string" || typeof snap.state !== "string" ||
        typeof snap.minute !== "number" || !Number.isFinite(snap.minute) ||
        snap.minute < 0 || snap.minute > LIVE_MINUTES ||
        typeof snap.startedAt !== "number" || !Number.isFinite(snap.startedAt) ||
        !Array.isArray(snap.log) || !cardById(snap.planId)
      ) {
        clearLive();
        return false;
      }
      const from = deserialize(snap.from);
      const mid = deserialize(snap.state);
      if (!from || !mid) {
        clearLive();
        return false;
      }
      const eng = startLiveDay(from, snap.planId, { fireUsed: 0 });
      const logs = (snap.log as LiveLogEntry[]).filter(
        (e) =>
          e && typeof e.at === "number" && Number.isFinite(e.at) && e.at >= 0 && e.at <= LIVE_MINUTES &&
          ((e.t === "hand" && (e.kind === "frenzy" || e.kind === "serve" || e.kind === "pull")) ||
            (e.t === "evt" && (e.idx === 0 || e.idx === 1))),
      );
      let li = 0;
      const applyAt = (minute: number): void => {
        while (li < logs.length && logs[li].at <= minute) {
          const e = logs[li];
          li += 1;
          if (e.t === "hand" && e.kind) useHand(eng.state, e.kind);
          else if (e.t === "evt") resolveEvent(eng.state, e.idx === 1 ? 1 : 0);
        }
      };
      const target = Math.floor(snap.minute);
      applyAt(0);
      while (eng.minutes < target && !eng.done) {
        if (eng.state.events.pending) {
          // 纸条开着时 live 不 tick：只有日志里记着这枚事件的选项才放行
          if (li < logs.length && logs[li].t === "evt" && logs[li].at <= eng.minutes) {
            applyAt(eng.minutes);
            continue;
          }
          break;
        }
        if (!eng.tick()) break;
        applyAt(eng.minutes);
      }
      // 重放必须逐字回到快照那一刻；对不上说明快照与日志不配套（坏快照）→ 回落旧口径
      if (eng.minutes !== target || serialize(eng.state) !== serialize(mid)) {
        clearLive();
        return false;
      }
      const paceOk = snap.pace === "slow" || snap.pace === "std" || snap.pace === "fast";
      const usedRaw = typeof snap.fireUsed === "number" && Number.isFinite(snap.fireUsed) ? Math.floor(snap.fireUsed) : 0;
      const used = Math.max(0, Math.min(fireMax, usedRaw));
      const spent = Array.isArray(snap.spent)
        ? (snap.spent as HandKind[]).filter((k) => k === "frenzy" || k === "serve" || k === "pull")
        : [];
      const slot = snap.slot === "frenzy" || snap.slot === "serve" || snap.slot === "pull" ? snap.slot : null;
      live = eng;
      resumeTalk(Date.now());
      liveFrom = snap.from;
      liveLog = logs.slice(0, li);
      if (paceOk) livePace = snap.pace as LivePaceId;
      startedAt = snap.startedAt;
      hand = restoreHandRuntime(state.day, used, spent, slot);
      hand.pendingSince = null;
      save = { ...save, fireUsed: used, startedAt: snap.startedAt };
      applyImported(state, eng.state);
      persistGame();
      persistLive();
      return true;
    } catch {
      clearLive();
      return false;
    }
  }

  function ensureHandTimer(): void {
    if (handTimer) return;
    handTimer = window.setInterval(() => handHeartbeat(), 120);
  }

  function stopHandTimer(): void {
    if (!handTimer) return;
    window.clearInterval(handTimer);
    handTimer = 0;
  }

  function handHeartbeat(): void {
    if (BOX_MODE || !live || save.act !== "running" || live.done) return;
    let now = Date.now();
    hand = handStep(hand, live.state, now, fireMax);
    if (live.state.events.pending && hand.pendingSince != null && now - hand.pendingSince >= EVENT_PAPER_MS) {
      const at = live.minutes;
      const out = handResolve(hand, live.state, 0);
      hand = out.rt;
      if (out.resolved) liveLog.push({ at, t: "evt", idx: 0 });
      flushLive();
      now = Date.now();
      hand = handStep(hand, live.state, now, fireMax);
      persistLive();
    }
    paintHand(now);
    paintTalk(Date.now());
  }

  function liveHandClick(kind: HandKind): void {
    if (BOX_MODE || !live || save.act !== "running" || live.done) return;
    const res = handClick(hand, live.state, kind, fireMax);
    hand = res.rt;
    if (res.ok) liveLog.push({ at: live.minutes, t: "hand", kind });
    flushLive();
    const now = Date.now();
    hand = handStep(hand, live.state, now, fireMax);
    persistLive();
    paintLive();
    paintHand(now);
  }

  function liveEventClick(idx: 0 | 1): void {
    if (BOX_MODE || !live || save.act !== "running" || live.done || !live.state.events.pending) return;
    const at = live.minutes;
    const out = handResolve(hand, live.state, idx);
    hand = out.rt;
    if (out.resolved) liveLog.push({ at, t: "evt", idx });
    flushLive();
    const now = Date.now();
    hand = handStep(hand, live.state, now, fireMax);
    persistLive();
    paintLive();
    paintHand(now);
  }

  function finishLiveRun(): void {
    if (!live) return;
    let result: RunDayResult;
    try {
      result = live.finish();
    } catch {
      return;
    }
    // MB92′ 收官对账：日结那一步可能把时钟翻回清晨，普通分钟差分因时钟回退会跳过。
    // 此时 liveAudioPrev 仍是最后一个营业分钟；按晚报里真实的出碗/营收补最后一笔。
    // 数值只来自引擎日结，不制造也不改动任何经济量；若差分已入账，则为零不再触发。
    if (liveAudio && liveAudioPrev) {
      let tailEvents = 0;
      const bowlTail = Math.max(0, Math.floor(result.report.served - liveAudioPrev.served));
      const cashTail = Math.round((result.report.revenue - liveAudioPrev.revenue) * 100) / 100;
      // 负数是收官专用标记；按营业日区分，避免跨日复用同一 eventId 被去重。
      const dayTag = -(1000000 + result.report.day * 2);
      if (bowlTail > 0) {
        liveAudio.trigger("bowl", { count: bowlTail, eventId: dayTag });
        tailEvents += 1;
      }
      if (cashTail > 0.000001) {
        liveAudio.trigger("coin", { amount: cashTail, eventId: dayTag - 1 });
        tailEvents += 1;
      }
      if (tailEvents > 0) publishAudioState();
    }
    live = null;
    disposeLiveFx();
    stopHandTimer();
    clearLive();
    resetTalk();
    hand = createHandRuntime(state.day, 0);
    liveLog = [];
    liveFrom = null;
    applyImported(state, result.state);
    persistGame();
    save = { ...save, act: "evening", report: result.report, startedAt: null };
    persistDaily();
    preview = null;
    render();
  }

  function onWorldMinute(): boolean {
    if (BOX_MODE || !live || save.act !== "running" || live.done) return false;
    // 批 MB87′：事件 pending → 纸条期间不推进 sim 分钟（tick 会按 runDay 口径自动选 0，这里要等 6 秒或玩家点）
    if (live.state.events.pending) {
      const held = Date.now();
      hand = handStep(hand, live.state, held, fireMax);
      paintHand(held);
      return true;
    }
    const advance = live.tick();
    if (!advance) {
      finishLiveRun();
      return true;
    }
    const now = Date.now();
    paintLive();
    speakAtMinute(now);
    hand = handStep(hand, live.state, now, fireMax);
    paintHand(now);
    paintTalk(now);
    applyLiveFx(now);
    persistLive();
    return true;
  }

  // ── 批 MB93′ · 阿莫记得你 ───────────────────────────────────────────────
  /** 一天收口（晚报）时把当天真实历史记进本机记忆，再幂等选一句；独立于远程 AI，不被 patchEvening 触碰 */
  function syncEveningMemory(report: DailyFacts): void {
    const day = save.day;
    const card = save.planId ? cardById(save.planId) : undefined;
    const kind = card && (card.kind === "steady" || card.kind === "gamble") ? card.kind : undefined;
    const log = {
      day,
      ...(kind ? { cardKind: kind } : {}),
      ...(report.topDish ? { topDish: report.topDish } : {}),
      operated: report.served > 0,
    };
    const prefs = prefsFromStorage(storage);
    const updated = updateMemoryDoc(amoDoc, log, prefs, day);
    const picked = lineForDay(updated, day, day);
    amoDoc = picked.doc;
    amoLine = picked.line;
    saveMemoryDoc(storage, amoDoc);
  }

  // ── 批 MB94′ · 晚报小报 ───────────────────────────────────────────────
  function setPosterNote(text: string): void {
    const el = shell.querySelector<HTMLElement>("[data-flow-poster-note]");
    if (!el) return;
    el.textContent = text;
    el.hidden = text === "";
  }

  function closePosterHandle(): void {
    const handle = posterHandle;
    posterHandle = null;
    if (!handle) return;
    try {
      handle.forceClose();
    } catch {
      /* 浮层关闭失败不影响晚报本体 */
    }
  }

  /**
   * 点开才懒加载小报 chunk（同源 Vite 静态文件，零 /laoyou-api、零外链、零 fetch）。
   * 冷离线/旧缓存没 chunk：动态 import 失败只写安全提示，不抛到页面，不改营业状态。
   */
  function openPoster(opener: HTMLElement): void {
    if (posterOpening || posterHandle || save.act !== "evening" || !save.report || !posterModel) return;
    const model = posterModel;
    posterOpening = true;
    setPosterNote("");
    import("../render/posterView")
      .then((mod) => mod.openPosterView(model, opener, { onClosed: () => {
        posterHandle = null;
      } }))
      .then(({ opened, handle }) => {
        posterOpening = false;
        if (!opened || !handle) {
          posterLoadNote += 1;
          handle?.forceClose();
          if (save.act === "evening") setPosterNote("小报没铺开，晚报还在；过会儿再试一次。");
          return;
        }
        if (save.act !== "evening") {
          handle.forceClose();
          return;
        }
        posterHandle = handle;
      })
      .catch(() => {
        posterOpening = false;
        posterLoadNote += 1;
        if (save.act === "evening") setPosterNote("小报没铺开，晚报还在；过会儿再试一次。");
      });
  }

  function amoPanelInner(): string {
    const items = memoryPanelItems(amoDoc);
    const rows = items.length
      ? `<ul class="amo-memo-list">${items
          .map(
            (it) =>
              `<li class="amo-memo-item" data-amo-item="${esc(it.factId)}">` +
              `<span class="amo-memo-text" data-amo-text>${esc(it.label)}</span>` +
              `<button type="button" class="amo-memo-forget" data-amo-forget="${esc(it.factId)}" aria-label="忘掉这条：${esc(it.label)}">忘掉</button></li>`,
          )
          .join("")}</ul>`
      : `<p class="amo-memo-empty" data-amo-empty>阿莫还没记下什么。</p>`;
    const foot = amoConfirmAll
      ? `<div class="amo-memo-confirm" data-amo-confirm><p class="amo-memo-confirm-text">全清掉？清掉后阿莫就不记得这些小事了。</p>` +
        `<span class="amo-memo-confirm-btns"><button type="button" class="amo-memo-btn amo-memo-danger" data-amo-clear-confirm>确定清除</button>` +
        `<button type="button" class="amo-memo-btn" data-amo-cancel>再想想</button></span></div>`
      : `<button type="button" class="amo-memo-btn amo-memo-danger" data-amo-clear-all${items.length ? "" : " disabled"}>清除记忆</button>`;
    return (
      `<section class="amo-memo" role="dialog" aria-modal="true" aria-labelledby="amo-memo-title" tabindex="-1">` +
      `<header class="amo-memo-head"><h2 class="amo-memo-title" id="amo-memo-title">阿莫记得的小事</h2>` +
      `<button type="button" class="amo-memo-close" data-amo-close aria-label="关闭">关</button></header>` +
      `<p class="amo-memo-note">这些只记在这台设备，可随时清除。</p>` +
      rows +
      `<div class="amo-memo-foot">${foot}</div>` +
      `<p class="amo-memo-msg" role="status" data-amo-msg${amoMsg ? "" : " hidden"}>${esc(amoMsg)}</p>` +
      `</section>`
    );
  }

  function amoPanelFocus(sel = ""): void {
    if (!amoPanelEl) return;
    const el =
      (sel ? amoPanelEl.querySelector<HTMLElement>(sel) : null) ??
      amoPanelEl.querySelector<HTMLElement>("[data-amo-close]");
    if (el) el.focus();
  }

  function amoPanelRepaint(sel = "[data-amo-close]"): void {
    if (!amoPanelEl) return;
    amoPanelEl.innerHTML = amoPanelInner();
    amoPanelFocus(sel);
  }

  function closeMemoryPanel(restoreFocus = true): void {
    if (amoPanelEl) {
      amoPanelEl.remove();
      amoPanelEl = null;
    }
    amoConfirmAll = false;
    if (restoreFocus) {
      const opener = amoPanelOpener;
      if (opener && opener.isConnected) opener.focus();
      else shell.querySelector<HTMLElement>("[data-amo-open]")?.focus();
    }
    amoPanelOpener = null;
  }

  function openMemoryPanel(opener: HTMLElement): void {
    closeMemoryPanel(false);
    amoPanelOpener = opener;
    amoConfirmAll = false;
    amoMsg = "";
    amoDoc = loadMemoryDoc(storage);
    const backdrop = document.createElement("div");
    backdrop.className = "amo-memo-backdrop";
    backdrop.dataset.amoPanel = "1";
    backdrop.innerHTML = amoPanelInner();
    document.body.appendChild(backdrop);
    amoPanelEl = backdrop;
    backdrop.addEventListener("click", (ev) => {
      const t = ev.target instanceof Element ? ev.target : null;
      if (!t) return;
      if (t === backdrop || t.closest("[data-amo-close]")) {
        closeMemoryPanel();
        return;
      }
      const forget = t.closest<HTMLElement>("[data-amo-forget]");
      if (forget) {
        const id = forget.dataset.amoForget ?? "";
        const res = forgetMemoryFact(storage, id);
        amoDoc = res.doc;
        if (res.ok) {
          amoMsg = "";
          amoConfirmAll = false;
          amoPanelRepaint();
        } else {
          amoMsg = "没清掉（浏览器没让改），条目还在，再点一次试试。";
          amoPanelRepaint("[data-amo-forget]");
        }
        return;
      }
      if (t.closest("[data-amo-clear-all]")) {
        if (!memoryPanelItems(amoDoc).length) return;
        amoConfirmAll = true;
        amoMsg = "";
        amoPanelRepaint("[data-amo-clear-confirm]");
        return;
      }
      if (t.closest("[data-amo-cancel]")) {
        amoConfirmAll = false;
        amoMsg = "";
        amoPanelRepaint("[data-amo-clear-all]");
        return;
      }
      if (t.closest("[data-amo-clear-confirm]")) {
        if (clearMemoryStorage(storage)) {
          amoDoc = emptyMemoryDoc();
          amoLine = null;
          amoConfirmAll = false;
          amoMsg = "";
          amoPanelRepaint();
        } else {
          amoConfirmAll = false;
          amoMsg = "没清掉（浏览器没让改），阿莫还记得这些，稍后再点一次试试。";
          amoPanelRepaint("[data-amo-clear-all]");
        }
      }
    });
    backdrop.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape") {
        ev.preventDefault();
        closeMemoryPanel();
        return;
      }
      if (ev.key === "Tab") {
        const els = [...backdrop.querySelectorAll<HTMLElement>('button:not([disabled]), [href], [tabindex="0"]')].filter(
          (e) => e.getClientRects().length > 0,
        );
        if (!els.length) return;
        const first = els[0];
        const last = els[els.length - 1];
        const active = document.activeElement;
        if (ev.shiftKey && active === first) {
          ev.preventDefault();
          last.focus();
        } else if (!ev.shiftKey && active === last) {
          ev.preventDefault();
          first.focus();
        }
      }
    });
    amoPanelFocus("[data-amo-close]");
  }

  function render(): void {
    disposeLiveFx();
    if (BOX_MODE || save.act !== "running" || !live || live.done) stopLiveAudioRun();
    closePosterHandle();
    if (save.act !== "cards") deckOpen = false;
    if (save.act !== "evening" || !save.report) {
      amoLine = null;
      posterModel = null;
    }
    shell.dataset.act = save.act === "cards" && deckOpen ? "deck" : save.act;
    shell.dataset.day = String(save.day);
    shell.dataset.dialect = dialect;
    if (
      v5Active() &&
      (save.act === "running" ||
        save.act === "morning" ||
        save.act === "cards" ||
        (save.act === "evening" && !!save.report))
    ) {
      shell.dataset.art = "v5";
    } else {
      delete shell.dataset.art;
    }
    syncV5Stage();
    if (save.act === "running" && !BOX_MODE) shell.dataset.flowLive = "1";
    else delete shell.dataset.flowLive;
    if (save.act === "morning" || save.act === "cards") {
      const ctx = morningCtx();
      const outcome = resolveMorning(ctx);
      renderedMorningKey = narrativeCacheKey(ctx);
      shell.innerHTML = save.act === "morning"
        ? morningHtml(outcome)
        : deckOpen ? deckHtml() : cardsHtml(outcome);
      ensureMorning(ctx);
      if (save.act === "cards" && v5Active()) {
        if (deckOpen) paintV5Deck();
        else paintV5Cards(outcome);
      }
    } else if (save.act === "running") {
      if (BOX_MODE) {
        shell.innerHTML = runningHtml();
      } else {
        shell.innerHTML = liveHtml();
        paintLive();
        paintHand(Date.now());
        paintTalk(Date.now());
        mountLiveFx();
        reconcileLiveAudio();
      }
    } else if (save.act === "evening" && save.report) {
      syncEveningMemory(save.report);
      const ctx = eveningCtx(save.report);
      const outcome = resolveEvening(ctx);
      renderedEveningKey = narrativeCacheKey(ctx);
      posterModel = null;
      if (!BOX_MODE && supportsPosterCanvas()) {
        const built = buildPosterModel({
          theme: POSTER_THEME,
          facts: save.report,
          state,
          amoLine: amoLine?.text ?? null,
        });
        if (built.ok) posterModel = built.model;
        else posterLoadNote += 1;
      }
      shell.innerHTML = eveningHtml(save.report, outcome);
      paintV5Evening(outcome, save.report);
      ensureEvening(ctx);
    } else {
      const ctx = morningCtx();
      const outcome = resolveMorning(ctx);
      renderedMorningKey = narrativeCacheKey(ctx);
      shell.innerHTML = morningHtml(outcome);
      ensureMorning(ctx);
    }
    applyRootAiAttrs();
  }

  function paintProgress(progress: number): void {
    const p = Math.max(0, Math.min(1, progress));
    const bar = shell.querySelector<HTMLElement>("[data-flow-progress]");
    if (bar) {
      const fill = bar.querySelector<HTMLElement>("i");
      if (fill) fill.style.width = `${Math.round(p * 100)}%`;
      bar.setAttribute("aria-valuenow", String(Math.round(p * 100)));
    }
    const report = preview?.report;
    if (report) {
      const servedEl = shell.querySelector<HTMLElement>("[data-flow-served]");
      if (servedEl) servedEl.textContent = `${Math.round(report.served * p)} 碗`;
    }
    const beatEl = shell.querySelector<HTMLElement>("[data-flow-beat]");
    if (beatEl && preview) {
      const atMin = p * BEAT_MINUTES;
      let current = "炉火正旺，等第一碗出锅。";
      for (const beat of preview.beats) if (beat.atMin <= atMin) current = beat.text;
      beatEl.textContent = current;
    }
  }

  function clearPopTimers(): void {
    for (const timer of popTimers) window.clearTimeout(timer);
    popTimers.length = 0;
  }

  /** 只把真实 runDay 节拍里挑中的一条端上屏幕；离收市不足 1.2 秒或挨得太近的留给静态日账。 */
  function floatBeat(beat: Beat, now: number, total: number): void {
    const leftInRun = total - Math.max(0, now - (startedAt ?? now));
    const remain = Math.min(leftInRun, total * (1 - beat.atMin / BEAT_MINUTES));
    if (remain < POP_MIN_VISIBLE_MS + 150) return;
    if (now - lastPopAtMs < POP_GAP_MS) return;
    const host = shell.querySelector<HTMLElement>("[data-flow-pops]");
    if (!host) return;
    host.querySelectorAll<HTMLElement>(".pop-text").forEach((old) => old.remove());
    const span = document.createElement("span");
    span.className = beat.kind === "combo" ? "pop-text combo" : "pop-text";
    span.dataset.beatKind = beat.kind;
    span.dataset.popKind = beat.kind;
    span.dataset.popAtMin = String(beat.atMin);
    if (beat.kind === "praise") span.dataset.beatPraise = "1";
    span.textContent = beat.text;
    host.appendChild(span);
    lastPopAtMs = now;
    const timer = window.setTimeout(() => {
      span.remove();
      const at = popTimers.indexOf(timer);
      if (at >= 0) popTimers.splice(at, 1);
    }, POP_VISIBLE_MS);
    popTimers.push(timer);
  }

  function finishRun(): void {
    window.cancelAnimationFrame(raf);
    raf = 0;
    clearPopTimers();
    popBacklog = [];
    if (!preview || save.act !== "running") return;
    applyImported(state, preview.state);
    persistGame();
    save = { ...save, act: "evening", report: preview.report, startedAt: null };
    persistDaily();
    preview = null;
    render();
  }

  const POP_ORDER: Beat["kind"][] = ["praise", "combo", "milestone", "event", "regular", "revenue", "frenzy", "fire", "serve"];

  /**
   * rAF 很短时多条节拍会挤在同一帧；不按时间先后贪心丢掉后面的夸赞。
   * 先收进待播篮，到 1.4s 的展示间隔就从轮到的类型里端一条真实节拍；
   * 仅做展示取舍，不改 preview.beats / report，也不补造文案。
   */
  function offerPops(due: Beat[], now: number, total: number): void {
    popBacklog.push(...due);
    if (!popBacklog.length || now - lastPopAtMs < POP_GAP_MS) return;
    let picked: Beat | undefined;
    for (let n = 0; n < POP_ORDER.length && !picked; n += 1) {
      const kindAt = (popNextKind + n) % POP_ORDER.length;
      picked = popBacklog.find((beat) => beat.kind === POP_ORDER[kindAt]);
      if (picked) popNextKind = (kindAt + 1) % POP_ORDER.length;
    }
    popBacklog = [];
    if (picked) floatBeat(picked, now, total);
  }

  function startRunClock(): void {
    window.cancelAnimationFrame(raf);
    const total = runMsFromQuery(window.location.search);
    const tick = (): void => {
      if (save.act !== "running") return;
      const start = startedAt ?? Date.now();
      const now = Date.now();
      const p = Math.max(0, Math.min(1, (now - start) / total));
      paintProgress(p);
      if (preview) {
        const res = beatClock.tick(now, { beats: preview.beats });
        offerPops(res.due, now, total);
      }
      if (p >= 1) {
        finishRun();
        return;
      }
      raf = window.requestAnimationFrame(tick);
    };
    raf = window.requestAnimationFrame(tick);
  }

  function pickCard(id: CardId): void {
    if (save.act !== "cards" || !cardById(id)) return;
    if (BOX_MODE) {
      try {
        preview = runDay(state, id, { fireUsed: save.fireUsed, fireMax });
      } catch {
        return;
      }
      live = null;
    } else {
      try {
        liveFrom = serialize(state);
        live = startLiveDay(state, id, { fireUsed: 0, fireMax });
      } catch {
        live = null;
        liveFrom = null;
        return;
      }
      preview = null;
      hand = createHandRuntime(live.state.day, 0);
      liveLog = [];
      resetTalk();
    }
    const now = Date.now();
    startedAt = now;
    const total = runMsFromQuery(window.location.search);
    beatClock.reset(now, total);
    lastPopAtMs = -Infinity;
    popBacklog = [];
    popNextKind = 0;
    clearPopTimers();
    runNotice = "";
    fireDead = false;
    save = { ...save, act: "running", planId: id, startedAt: now, fireUsed: 0, report: null };
    persistDaily();
    logExperiment(storage, arm, "pick", { day: save.day, cardId: id });
    render();
    if (BOX_MODE) {
      startRunClock();
    } else if (live) {
      const t0 = Date.now();
      hand = handStep(hand, live.state, t0, fireMax);
      persistLive();
      paintHand(t0);
      ensureHandTimer();
    }
  }

  function addFire(): void {
    if (save.act !== "running" || !save.planId || fireMax <= 0 || save.fireUsed >= fireMax || fireDead) return;
    const planId: CardId = save.planId;
    const nextUsed = save.fireUsed + 1;
    let nextPreview: RunDayResult | null = null;
    try {
      nextPreview = runDay(state, planId, { fireUsed: nextUsed, fireMax });
    } catch {
      nextPreview = null;
    }
    if (!nextPreview || (nextPreview.firesApplied ?? 0) < nextUsed) {
      fireDead = true;
      runNotice = "眼下没有能添的那把火";
      render();
      paintProgress(Math.max(0, Math.min(1, (Date.now() - (startedAt ?? Date.now())) / runMsFromQuery(window.location.search))));
      return;
    }
    preview = nextPreview;
    fireDead = false;
    save = { ...save, fireUsed: nextUsed };
    runNotice = nextPreview.fireLabels?.[nextPreview.fireLabels.length - 1] ?? "添了一把火";
    persistDaily();
    render();
    paintProgress(Math.max(0, Math.min(1, (Date.now() - (startedAt ?? Date.now())) / runMsFromQuery(window.location.search))));
  }

  shell.addEventListener("click", (ev) => {
    const target = ev.target instanceof Element ? ev.target.closest<HTMLElement>("[data-act]") : null;
    if (!target || !shell.contains(target)) return;
    const act = target.dataset.act;
    if (act === "flow-dialect" && save.act === "morning") {
      dialect = setDialect(dialect === "dialect" ? "mandarin" : "dialect", storage);
      render();
      shell.querySelector<HTMLElement>("[data-flow-dialect]")?.focus();
    } else if (act === "flow-memory" && save.act === "morning") {
      openMemoryPanel(target);
    } else if (act === "flow-to-cards" && save.act === "morning") {
      openingRename = false;
      save = { ...save, act: "cards" };
      persistDaily();
      render();
    } else if (act === "flow-back" && save.act === "cards") {
      openingRename = false;
      save = { ...save, act: "morning" };
      persistDaily();
      render();
    } else if (act === "flow-pick-card") {
      deckOpen = false;
      pickCard(target.dataset.cardId ?? "");
    } else if (act === "flow-pick-current" && save.act === "cards") {
      const first = pickCards(state)[0];
      if (first) {
        deckOpen = false;
        pickCard(first.id);
      }
    } else if (act === "flow-deck" && save.act === "cards") {
      deckOpen = true;
      render();
    } else if (act === "flow-deck-back" && save.act === "cards") {
      deckOpen = false;
      render();
    } else if (act === "flow-fire") {
      addFire();
    } else if (act === "flow-live-close" && save.act === "running" && live) {
      finishLiveRun();
    } else if (act === "flow-live-pace" && save.act === "running" && live) {
      const order: LivePaceId[] = ["slow", "std", "fast"];
      livePace = order[(order.indexOf(livePace) + 1) % order.length];
      try {
        storage.setItem("laoyou.daily.pace", livePace);
      } catch {
        /* 只影响下次默认，当前局仍照常变速 */
      }
      const button = shell.querySelector<HTMLElement>("[data-live-pace]");
      if (button) {
        button.dataset.pace = livePace;
        button.textContent = `节奏：${PACE_VISIBLE[livePace]}`;
      }
      paintLive();
    } else if (act === "flow-live-hand" && save.act === "running" && live) {
      const kind = target.dataset.handKind;
      if (kind === "frenzy" || kind === "serve" || kind === "pull") liveHandClick(kind);
    } else if (act === "flow-live-event" && save.act === "running" && live) {
      liveEventClick(target.dataset.liveEventChoice === "1" ? 1 : 0);
    } else if (act === "flow-poster" && save.act === "evening") {
      openPoster(target);
    } else if (act === "flow-next-day" && save.act === "evening") {
      openingRename = false;
      save = { ...save, act: "morning", day: save.day + 1, planId: null, startedAt: null, report: null, fireUsed: 0 };
      persistDaily();
      render();
    } else if (act === "flow-coach" && save.act === "morning") {
      const r = coachTune(state);
      if (r.changed) persistGame();
      logExperiment(storage, arm, "coach", { day: save.day, before: r.before, after: r.after });
      render();
    } else if (act === "flow-craft") {
      window.location.href = modeHref("classic", window.location.search, window.location.pathname, "#recipe");
    } else if (act === "flow-effort-classic") {
      window.location.href = modeHref("classic", window.location.search, window.location.pathname);
    }
  });
  // 牌库入口是 role="link" 的 span（不占选牌幕那两个按钮的位置），回车/空格也能开
  shell.addEventListener("keydown", (ev) => {
    if (ev.key !== "Enter" && ev.key !== " ") return;
    const target = ev.target instanceof Element ? ev.target.closest<HTMLElement>("[data-act]") : null;
    if (!target || !shell.contains(target) || target.tagName === "BUTTON") return;
    ev.preventDefault();
    target.click();
  });

  shell.addEventListener("click", (ev) => {
    const target =
      ev.target instanceof Element ? ev.target.closest<HTMLElement>("[data-flow-rename],[data-flow-ai-name-save]") : null;
    if (!target || !shell.contains(target)) return;
    if (target.hasAttribute("data-flow-rename")) {
      if (save.act !== "morning") return;
      openingRename = true;
      render();
      const input = shell.querySelector<HTMLInputElement>("[data-flow-ai-name]");
      input?.focus();
      input?.select();
      return;
    }
    const input = shell.querySelector<HTMLInputElement>("[data-flow-ai-name]");
    const next = setAiName(input?.value ?? "", storage);
    aiName = next;
    openingRename = false;
    save = { ...save, aiName: next };
    persistDaily();
    render();
  });

  shell.addEventListener("keydown", (ev) => {
    const el = ev.target;
    if (!(el instanceof HTMLInputElement) || !el.hasAttribute("data-flow-ai-name")) return;
    if (ev.key === "Enter") {
      ev.preventDefault();
      shell.querySelector<HTMLElement>("[data-flow-ai-name-save]")?.click();
    } else if (ev.key === "Escape") {
      openingRename = false;
      render();
    }
  });

  // 批 MB87′：营业中刷新 → 优先从 laoyou.daily.live.v1 续走（确定性重放到同一分钟）；坏快照/缺快照回落旧口径。
  const persistOnHide = (): void => {
    if (save.act === "running" && live && !BOX_MODE) persistLive();
  };
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "hidden") persistOnHide();
    else if (live && !BOX_MODE) handHeartbeat();
  });
  window.addEventListener("pagehide", persistOnHide);
  window.addEventListener("beforeunload", persistOnHide);
  subscribeAudio(() => reconcileLiveAudio());

  let liveRestored = false;
  if (save.act === "running" && save.planId && !BOX_MODE) {
    liveRestored = restoreLive();
  }
  // 离线续跑（纸盒 / live 快照缺或坏）：running 且牌还在就直接用同一个 runDay 收口，不播假进度。
  if (save.act === "running" && save.planId && !liveRestored) {
    try {
      preview = runDay(state, save.planId, { fireUsed: save.fireUsed, fireMax });
      finishRun();
    } catch {
      save = blankSave(state.day);
    }
  }
  persistDaily();
  persistGame();
  render();
  const bootedLive = live as LiveDay | null;
  if (bootedLive && !BOX_MODE) {
    const now = Date.now();
    hand = handStep(hand, bootedLive.state, now, fireMax);
    persistLive();
    paintHand(now);
    paintTalk(now);
    ensureHandTimer();
  }

  return {
    render: () => {
      if (save.act === "running" && !preview && !live) {
        try {
          if (save.planId) preview = runDay(state, save.planId, { fireUsed: save.fireUsed, fireMax });
          finishRun();
        } catch {
          save = blankSave(state.day);
          persistDaily();
          render();
        }
      } else {
        render();
      }
    },
    onWorldMinute,
    liveState: () => (save.act === "running" && live && !live.done ? live.state : null),
    liveSpeed: () => (save.act === "running" && live && !live.done ? LIVE_PACE[livePace].speed : null),
    posterModel: () => (posterModel ? { ...posterModel } : null),
  };
}
