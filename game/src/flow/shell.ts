import { applyImported } from "../sim/save-io";
import { SAVE_STORAGE_KEY, serialize } from "../sim/save";
import type { GameState } from "../sim/state";
import { CARDS, cardAvailable, cardById, cardLockText, pickCards } from "./cards";
import { runDay } from "./runDay";
import { LIVE_MINUTES, LIVE_PACE, paceFromQuery, startLiveDay, type LiveDay, type LivePaceId } from "./liveDay";
import { BeatClock } from "./beats";
import { marketFromFacts, marketToday } from "./market";
import { aiNameOf, dialectOf, setAiName, setDialect, type DailyDialect, type TemplateVoice } from "./template";
import { armFireMax, logExperiment, resolveArm } from "./experiment";
import { applyNewbieDefaults, coachTune, defaultsCardHtml, isNewbieDay } from "./defaults";
import { modeHref } from "./mode";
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
export const RUN_MS = 9000;
const MIN_RUN_MS = 800;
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
}

export function mountDailyShell(root: HTMLElement, state: GameState): DailyShell {
  const BOX_MODE = new URLSearchParams(window.location.search).get("daily") === "box";
  const shell = document.createElement("div");
  shell.className = "daily-shell";
  shell.dataset.flow = "daily";
  shell.dataset.view = BOX_MODE ? "box" : "live";
  document.documentElement.dataset.dailyView = shell.dataset.view;
  root.appendChild(shell);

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
  // 批 MB86′：live 控制器的分钟只由 WorldScene 喂；box 保留旧 9 秒纸盒。
  let live: LiveDay | null = null;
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

  function morningHtml(outcome: NarrativeOutcome<MorningText>): string {
    const m = outcome.text;
    const briefAnyLocal = m.brief.some((_, i) => fieldLocal(outcome, `brief.${i}`));
    const market = marketToday(state);
    return `<section class="daily-panel daily-morning" data-flow-act="morning">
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

  /** 牌库一览：今天能打几张、每张赌什么；今天打不了的写清为什么 */
  function deckHtml(): string {
    const playable = CARDS.filter((c) => cardAvailable(state, c.id)).length;
    const rows = CARDS.map((card) => {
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

  function eveningHtml(report: DailyFacts, outcome: NarrativeOutcome<EveningText>): string {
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
        <div class="daily-best"><p class="daily-slot-label">今日之最</p><p data-flow-best data-ai-voice="evening-best" data-ai-local="${slotLocalAttr(outcome, "best")}">${esc(t.best)}</p></div>
        <div class="daily-hook"><p class="daily-slot-label">明日预告</p><p data-flow-hook data-ai-voice="evening-hook" data-ai-local="${slotLocalAttr(outcome, "hook")}">${esc(t.hook)}</p></div>
        <ul class="daily-hotlist" data-ai-local="${hotLocal ? "1" : "0"}">${t.hotlist.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
      </div>
      <div class="daily-actions">
        <button type="button" class="daily-primary" data-flow-cta="next-day" data-act="flow-next-day">收下晚报，等明天</button>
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
    return `<section class="daily-live" data-flow-act="running" aria-label="营业中">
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
      <div class="daily-live-stage" data-live-stage aria-hidden="true"></div>
      <footer class="daily-live-bottom" data-live-bottom>
        <button type="button" data-live-close data-act="flow-live-close">收市</button>
        <button type="button" data-live-pace data-act="flow-live-pace" data-pace="${livePace}" aria-label="切换营业节奏">节奏：${PACE_VISIBLE[livePace]}</button>
      </footer>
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
  }

  function finishLiveRun(): void {
    if (!live) return;
    let result: RunDayResult;
    try {
      result = live.finish();
    } catch {
      return;
    }
    live = null;
    applyImported(state, result.state);
    persistGame();
    save = { ...save, act: "evening", report: result.report, startedAt: null };
    persistDaily();
    preview = null;
    render();
  }

  function onWorldMinute(): boolean {
    if (BOX_MODE || !live || save.act !== "running" || live.done) return false;
    const advance = live.tick();
    if (!advance) {
      finishLiveRun();
      return true;
    }
    paintLive();
    return true;
  }

  function render(): void {
    if (save.act !== "cards") deckOpen = false;
    shell.dataset.act = save.act === "cards" && deckOpen ? "deck" : save.act;
    shell.dataset.day = String(save.day);
    shell.dataset.dialect = dialect;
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
    } else if (save.act === "running") {
      if (BOX_MODE) {
        shell.innerHTML = runningHtml();
      } else {
        shell.innerHTML = liveHtml();
        paintLive();
      }
    } else if (save.act === "evening" && save.report) {
      const ctx = eveningCtx(save.report);
      const outcome = resolveEvening(ctx);
      renderedEveningKey = narrativeCacheKey(ctx);
      shell.innerHTML = eveningHtml(save.report, outcome);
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
        live = startLiveDay(state, id, { fireUsed: 0 });
      } catch {
        return;
      }
      preview = null;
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
    if (BOX_MODE) startRunClock();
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

  // 离线续跑：running 且牌还在就直接用同一个 runDay 收口，不播假进度。
  if (save.act === "running" && save.planId) {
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
  };
}
