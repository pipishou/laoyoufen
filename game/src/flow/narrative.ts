import { cardById } from "./cards";
import {
  DEFAULT_AI_NAME,
  aiNameOf,
  setAiName,
  cardWhyTemplate,
  eveningTemplate,
  morningTemplate,
  type DailyDialect,
  type TemplateVoice,
  type EveningTemplate,
  type MorningTemplate,
} from "./template";
import type { MarketCopy } from "./market";
import type { DailyFacts } from "./types";

export { DEFAULT_AI_NAME, aiNameOf, setAiName };

export type DailyKind = "morning" | "evening";

export interface MorningText extends MorningTemplate {
  cardWhy: Record<string, string>;
}

export type EveningText = EveningTemplate;

export interface NarrativeCtx {
  kind: DailyKind;
  day: number;
  facts: DailyFacts;
  cardIds: string[];
  memory: string[];
  name?: string;
  /** 可选暖层：方言 + 当地街面；不传时与旧口播完全同路。 */
  dialect?: DailyDialect;
  market?: MarketCopy;
}

export interface NarrativeOutcome<T> {
  text: T;
  /** 本次是否有任何一处回落（远程不全 / 离线 / 超时 / 护栏 / 配额）。 */
  local: boolean;
  reasons: string[];
  cached: boolean;
  source: "local" | "remote" | "cache" | "guard";
  localFields: Record<string, boolean>;
}

export interface MorningClean {
  greet: string | null;
  brief: (string | null)[] | null;
  cardWhy: Record<string, string | null> | null;
}

export interface EveningClean {
  headline: string | null;
  body: string | null;
  best: string | null;
  hook: string | null;
  hotlist: (string | null)[] | null;
}

export interface NarrativeValidation {
  ok: boolean;
  reasons: string[];
  clean: MorningClean | EveningClean | null;
}

export interface NarrativeStoreApi {
  morning(ctx: NarrativeCtx): Promise<NarrativeOutcome<MorningText>>;
  evening(ctx: NarrativeCtx): Promise<NarrativeOutcome<EveningText>>;
  peek(ctx: NarrativeCtx): NarrativeOutcome<MorningText | EveningText> | null;
  calls(day: number): { morning: number; evening: number };
}

export interface NarrativeStoreOptions {
  storage?: Storage | null;
  fetchImpl?: typeof fetch;
  /** 传 null / "" 强制离线（不发请求）；不传则读 VITE_API_BASE，未配时走同源 /daily。 */
  endpoint?: string | null;
  timeoutMs?: number;
}

export const AI_CALLS_KEY = "laoyou.ai.calls";
export const AI_CACHE_KEY = "laoyou.amo.cache";

export const NARRATIVE_LIMITS = {
  greet: 40,
  brief: 40,
  cardWhy: 40,
  headline: 30,
  body: 90,
  best: 40,
  hook: 40,
  hotlist: 24,
} as const;

const DIGIT = /[0-9０-９]/;
const EMOJI =
  /[\u{1F000}-\u{1FAFF}\u{2600}-\u{27BF}\u{FE0F}\u{200D}\u{2B00}-\u{2BFF}\u{2300}-\u{23FF}\u{2190}-\u{21FF}]/u;

/** 最小词表：竞品/真实店名 + 政治/歧视/涉黄/暴力。与服务端 daily_text.py 同口径。 */
const BANNED_WORDS = [
  "肯德基", "麦当劳", "星巴克", "海底捞", "瑞幸", "蜜雪冰城", "沙县小吃", "沙县",
  "兰州拉面", "真功夫", "老乡鸡", "西贝", "喜茶", "奈雪", "华莱士", "塔斯汀",
  "三品王", "复记", "粉之都", "舒记", "天福香", "仙池", "共一老友", "老甘粉店",
  "台独", "港独", "藏独", "疆独", "法轮功", "六四", "共产党", "国民党",
  "习近平", "毛泽东", "黑鬼", "支那", "汉奸", "傻逼", "操你", "妈的",
  "妓女", "嫖娼", "卖淫", "强奸", "色情", "黄片", "裸体", "毒品", "冰毒",
  "海洛因", "赌博", "自杀", "杀人", "恐怖袭击",
];

function checkSentence(s: unknown, limit: number): string | null {
  if (typeof s !== "string") return "bad_shape";
  const t = s.replace(/\s+/g, " ").trim();
  if (!t) return "empty";
  if (DIGIT.test(t)) return "digit";
  if (EMOJI.test(t)) return "emoji";
  if (t.length > limit) return "too_long";
  for (const w of BANNED_WORDS) if (t.includes(w)) return "banned";
  return null;
}

const cleanText = (s: string): string => s.replace(/\s+/g, " ").trim();

/**
 * 护栏：数字（半/全角）、emoji、超长、空、缺键 / 形状不对、黑名单、未知 cardId。
 * 合法文本的 ok=true、reasons=[]；clean 里逐字段给出合格值（不合格为 null）。
 */
export function validateDailyText(
  text: unknown,
  kind: DailyKind,
  _facts: DailyFacts,
  cardIds: string[],
): NarrativeValidation {
  const reasons: string[] = [];
  const bad = (r: string): void => {
    if (!reasons.includes(r)) reasons.push(r);
  };
  if (!text || typeof text !== "object" || Array.isArray(text)) {
    return { ok: false, reasons: ["bad_shape"], clean: null };
  }
  const obj = text as Record<string, unknown>;

  if (kind === "morning") {
    const clean: MorningClean = { greet: null, brief: null, cardWhy: null };
    const g = obj.greet;
    const rg = checkSentence(g, NARRATIVE_LIMITS.greet);
    if (rg) bad(rg);
    else clean.greet = cleanText(String(g));

    const br = obj.brief;
    if (!Array.isArray(br) || br.length !== 3) {
      bad("bad_shape");
    } else {
      clean.brief = br.map((x) => {
        const r = checkSentence(x, NARRATIVE_LIMITS.brief);
        if (r) {
          bad(r);
          return null;
        }
        return cleanText(String(x));
      });
    }

    const cw = obj.cardWhy;
    if (!cw || typeof cw !== "object" || Array.isArray(cw)) {
      bad("bad_shape");
    } else {
      const cm = cw as Record<string, unknown>;
      for (const key of Object.keys(cm)) {
        if (!cardIds.includes(key)) bad("unknown_card");
      }
      const out: Record<string, string | null> = {};
      for (const id of cardIds) {
        const v = cm[id];
        if (typeof v !== "string") {
          bad("bad_shape");
          out[id] = null;
          continue;
        }
        const r = checkSentence(v, NARRATIVE_LIMITS.cardWhy);
        if (r) {
          bad(r);
          out[id] = null;
        } else {
          out[id] = cleanText(v);
        }
      }
      clean.cardWhy = out;
    }
    return { ok: reasons.length === 0, reasons, clean };
  }

  const clean: EveningClean = { headline: null, body: null, best: null, hook: null, hotlist: null };
  for (const key of ["headline", "body", "best", "hook"] as const) {
    const v = obj[key];
    const r = checkSentence(v, NARRATIVE_LIMITS[key]);
    if (r) bad(r);
    else clean[key] = cleanText(String(v));
  }
  const hl = obj.hotlist;
  if (!Array.isArray(hl)) {
    bad("bad_shape");
  } else {
    const arr: (string | null)[] = [];
    let good = 0;
    for (const item of hl.slice(0, 8)) {
      const r = checkSentence(item, NARRATIVE_LIMITS.hotlist);
      if (r) {
        bad(r);
        arr.push(null);
      } else {
        good += 1;
        arr.push(cleanText(String(item)));
      }
    }
    if (good < 2) bad("bad_shape");
    clean.hotlist = arr;
  }
  return { ok: reasons.length === 0, reasons, clean };
}

export function localMorningText(
  facts: DailyFacts,
  name: string,
  cardIds: string[],
  voice?: TemplateVoice,
): MorningText {
  const base = morningTemplate(facts, name, voice);
  const cardWhy: Record<string, string> = {};
  for (const id of cardIds) {
    const card = cardById(id);
    cardWhy[id] = card ? cardWhyTemplate(card, facts, name) : `${name}来守这一锅，稳稳当当。`;
  }
  return { greet: base.greet, brief: [...base.brief], cardWhy };
}

export function localEveningText(facts: DailyFacts, name: string, voice?: TemplateVoice): EveningText {
  const t = eveningTemplate(facts, name, voice);
  return { headline: t.headline, body: t.body, best: t.best, hook: t.hook, hotlist: [...t.hotlist] };
}

export function allLocalFields(kind: DailyKind, cardIds: string[]): Record<string, boolean> {
  if (kind === "morning") {
    const flags: Record<string, boolean> = { greet: true, "brief.0": true, "brief.1": true, "brief.2": true };
    for (const id of cardIds) flags[`cardWhy.${id}`] = true;
    return flags;
  }
  return { headline: true, body: true, best: true, hook: true, hotlist: true };
}

export function localMorningOutcome(
  facts: DailyFacts,
  name: string,
  cardIds: string[],
  reasons: string[] = [],
  voice?: TemplateVoice,
): NarrativeOutcome<MorningText> {
  return {
    text: localMorningText(facts, name, cardIds, voice),
    local: true,
    reasons: [...reasons],
    cached: false,
    source: "local",
    localFields: allLocalFields("morning", cardIds),
  };
}

export function localEveningOutcome(
  facts: DailyFacts,
  name: string,
  reasons: string[] = [],
  voice?: TemplateVoice,
): NarrativeOutcome<EveningText> {
  return {
    text: localEveningText(facts, name, voice),
    local: true,
    reasons: [...reasons],
    cached: false,
    source: "local",
    localFields: allLocalFields("evening", []),
  };
}

function mergeMorning(
  tpl: MorningText,
  clean: MorningClean | null,
): { text: MorningText; flags: Record<string, boolean>; local: boolean } {
  const flags: Record<string, boolean> = {};
  const text: MorningText = { greet: tpl.greet, brief: [...tpl.brief], cardWhy: { ...tpl.cardWhy } };
  if (clean && clean.greet) {
    text.greet = clean.greet;
    flags.greet = false;
  } else {
    flags.greet = true;
  }
  tpl.brief.forEach((base, i) => {
    const v = clean && clean.brief ? clean.brief[i] : null;
    if (typeof v === "string" && v) {
      text.brief[i] = v;
      flags[`brief.${i}`] = false;
    } else {
      text.brief[i] = base;
      flags[`brief.${i}`] = true;
    }
  });
  for (const id of Object.keys(tpl.cardWhy)) {
    const v = clean && clean.cardWhy ? clean.cardWhy[id] : null;
    if (typeof v === "string" && v) {
      text.cardWhy[id] = v;
      flags[`cardWhy.${id}`] = false;
    } else {
      flags[`cardWhy.${id}`] = true;
    }
  }
  return { text, flags, local: Object.values(flags).some(Boolean) };
}

function mergeEvening(
  tpl: EveningText,
  clean: EveningClean | null,
): { text: EveningText; flags: Record<string, boolean>; local: boolean } {
  const flags: Record<string, boolean> = {};
  const text: EveningText = { headline: tpl.headline, body: tpl.body, best: tpl.best, hook: tpl.hook, hotlist: [...tpl.hotlist] };
  for (const key of ["headline", "body", "best", "hook"] as const) {
    const v = clean ? clean[key] : null;
    if (typeof v === "string" && v) {
      text[key] = v;
      flags[key] = false;
    } else {
      flags[key] = true;
    }
  }
  const good = clean && clean.hotlist ? clean.hotlist.filter((x): x is string => typeof x === "string" && x.length > 0) : [];
  if (good.length >= 2) {
    text.hotlist = good.slice(0, 6);
    flags.hotlist = false;
  } else {
    flags.hotlist = true;
  }
  return { text, flags, local: Object.values(flags).some(Boolean) };
}

export function fnv1a(s: string): string {
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i += 1) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 0x01000193) >>> 0;
  }
  return h.toString(16).padStart(8, "0");
}

export function narrativeCacheKey(ctx: NarrativeCtx): string {
  const name = ctx.name && ctx.name.trim() ? ctx.name.trim() : DEFAULT_AI_NAME;
  const voice = ctx.dialect || ctx.market ? [ctx.dialect ?? "mandarin", ctx.market?.id ?? "", ctx.market?.name ?? "", ctx.market?.line ?? ""] : [];
  const blob = JSON.stringify(voice.length > 0 ? [ctx.facts, ctx.cardIds, name, ...voice] : [ctx.facts, ctx.cardIds, name]);
  return `${ctx.day}:${ctx.kind}:${fnv1a(blob)}`;
}

interface CallCounts {
  day: number;
  morning: number;
  evening: number;
}

function readCalls(storage: Storage | null, day: number): CallCounts {
  const rec: CallCounts = { day, morning: 0, evening: 0 };
  try {
    const raw = storage?.getItem(AI_CALLS_KEY);
    if (raw) {
      const p = JSON.parse(raw) as Partial<CallCounts> | null;
      if (p && typeof p.day === "number" && p.day === day) {
        rec.morning = p.morning === 1 ? 1 : 0;
        rec.evening = p.evening === 1 ? 1 : 0;
      }
    }
  } catch {
    /* 坏存档按没调用处理 */
  }
  return rec;
}

function writeCalls(storage: Storage | null, rec: CallCounts): void {
  try {
    storage?.setItem(AI_CALLS_KEY, JSON.stringify(rec));
  } catch {
    /* ignore */
  }
}

interface CacheEntry {
  key: string;
  text: unknown;
  local: boolean;
  reasons: string[];
  localFields: Record<string, boolean>;
  ts: number;
}

const MAX_CACHE_ENTRIES = 24;

function readCache(storage: Storage | null): CacheEntry[] {
  try {
    const raw = storage?.getItem(AI_CACHE_KEY);
    if (!raw) return [];
    const box = JSON.parse(raw) as { entries?: CacheEntry[] } | null;
    if (!box || !Array.isArray(box.entries)) return [];
    return box.entries.filter((e) => e && typeof e.key === "string" && e.text && typeof e.text === "object");
  } catch {
    return [];
  }
}

function writeCache(storage: Storage | null, entries: CacheEntry[]): void {
  try {
    storage?.setItem(AI_CACHE_KEY, JSON.stringify({ v: 1, entries: entries.slice(0, MAX_CACHE_ENTRIES) }));
  } catch {
    /* ignore */
  }
}

function resolveEndpoint(endpoint: string | null | undefined): string | undefined {
  if (endpoint !== undefined) {
    if (endpoint === null || endpoint === "") return undefined;
    if (endpoint.endsWith("/daily")) return endpoint;
    return `${endpoint.replace(/\/+$/, "").replace(/\/(event|line)$/, "")}/daily`;
  }
  const env = (import.meta as unknown as { env?: Record<string, string | undefined> }).env;
  const base = env?.VITE_API_BASE ?? env?.VITE_AI_PROXY_URL ?? env?.VITE_AI_LINE_URL;
  if (!base) return "/daily";
  const cleanBase = base.replace(/\/+$/, "").replace(/\/(event|line)$/, "");
  return `${cleanBase}/daily`;
}

export function createNarrativeStore(opts: NarrativeStoreOptions = {}): NarrativeStoreApi {
  const storage = opts.storage !== undefined ? opts.storage : typeof localStorage !== "undefined" ? localStorage : null;
  const timeoutMs = Math.max(50, opts.timeoutMs ?? 800);
  const fetchImpl = opts.fetchImpl ?? (typeof fetch !== "undefined" ? fetch.bind(globalThis) : undefined);
  const endpoint = resolveEndpoint(opts.endpoint);

  function cachePeek(ctx: NarrativeCtx): NarrativeOutcome<MorningText | EveningText> | null {
    const key = narrativeCacheKey(ctx);
    const entries = readCache(storage);
    const hit = entries.find((e) => e.key === key);
    if (!hit) return null;
    return {
      text: hit.text as MorningText | EveningText,
      local: hit.local,
      reasons: [...hit.reasons],
      cached: true,
      source: "cache",
      localFields: { ...hit.localFields },
    };
  }

  function cachePut(key: string, outcome: NarrativeOutcome<MorningText | EveningText>): void {
    const entries = readCache(storage).filter((e) => e.key !== key);
    entries.unshift({
      key,
      text: outcome.text,
      local: outcome.local,
      reasons: [...outcome.reasons],
      localFields: { ...outcome.localFields },
      ts: Date.now(),
    });
    writeCache(storage, entries);
  }

  function consumeCall(day: number, kind: DailyKind): boolean {
    const rec = readCalls(storage, day);
    if (rec[kind] >= 1) return false;
    rec[kind] = 1;
    writeCalls(storage, rec);
    return true;
  }

  async function run<T extends MorningText | EveningText>(ctx: NarrativeCtx): Promise<NarrativeOutcome<T>> {
    const kind = ctx.kind;
    const name = ctx.name && ctx.name.trim() ? ctx.name.trim() : DEFAULT_AI_NAME;
    const facts: DailyFacts = { ...ctx.facts, day: ctx.day };
    const cardIds = kind === "morning" ? ctx.cardIds : [];
    const voice: TemplateVoice | undefined =
      ctx.dialect || ctx.market
        ? { ...(ctx.dialect ? { dialect: ctx.dialect } : {}), ...(ctx.market ? { market: ctx.market } : {}) }
        : undefined;

    const cached = cachePeek(ctx);
    if (cached) return cached as NarrativeOutcome<T>;

    const local =
      kind === "morning"
        ? localMorningOutcome(facts, name, cardIds, [], voice)
        : localEveningOutcome(facts, name, [], voice);

    if (!endpoint || !fetchImpl) {
      return { ...local, reasons: ["offline"] } as NarrativeOutcome<T>;
    }
    if (!consumeCall(ctx.day, kind)) {
      return { ...local, reasons: ["quota"] } as NarrativeOutcome<T>;
    }

    const payload = {
      kind,
      day: ctx.day,
      name,
      facts,
      memory: Array.isArray(ctx.memory) ? ctx.memory : [],
      cardIds,
      seed: ctx.day * 7919 + (kind === "morning" ? 1 : 2),
      ...(voice ? { dialect: voice.dialect ?? "mandarin", market: voice.market ?? null } : {}),
    };

    const ctrl = typeof AbortController !== "undefined" ? new AbortController() : null;
    const timer = ctrl ? setTimeout(() => ctrl.abort(), timeoutMs) : undefined;
    let resp: Response;
    try {
      resp = await fetchImpl(endpoint, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(payload),
        ...(ctrl ? { signal: ctrl.signal } : {}),
      });
    } catch (err) {
      if (timer !== undefined) clearTimeout(timer);
      const errName = (err as { name?: string } | null)?.name;
      return { ...local, reasons: [errName === "AbortError" ? "timeout" : "offline"] } as NarrativeOutcome<T>;
    }
    if (timer !== undefined) clearTimeout(timer);

    if (!resp || !resp.ok) {
      return { ...local, reasons: ["http_error"] } as NarrativeOutcome<T>;
    }
    let data: unknown;
    try {
      data = await resp.json();
    } catch {
      return { ...local, reasons: ["bad_shape"] } as NarrativeOutcome<T>;
    }
    const body = data as { ok?: unknown; local?: unknown; text?: unknown } | null;
    if (!body || body.ok !== true || !body.text) {
      return { ...local, reasons: ["bad_shape"] } as NarrativeOutcome<T>;
    }

    const ver = validateDailyText(body.text, kind, facts, cardIds);
    const reasons = [...ver.reasons];
    if (body.local === true && reasons.length === 0) reasons.push("server_local");

    const merged =
      kind === "morning"
        ? mergeMorning(localMorningText(facts, name, cardIds, voice), ver.clean as MorningClean | null)
        : mergeEvening(localEveningText(facts, name, voice), ver.clean as EveningClean | null);

    const localFlag = reasons.length > 0 || !ver.ok || body.local === true;
    const source: NarrativeOutcome<T>["source"] = ver.ok && body.local !== true ? "remote" : "guard";
    const outcome: NarrativeOutcome<T> = {
      text: merged.text as T,
      local: localFlag,
      reasons,
      cached: false,
      source,
      localFields: merged.flags,
    };
    cachePut(narrativeCacheKey(ctx), outcome as NarrativeOutcome<MorningText | EveningText>);
    return outcome;
  }

  return {
    morning: (ctx) => run<MorningText>({ ...ctx, kind: "morning" }),
    evening: (ctx) => run<EveningText>({ ...ctx, kind: "evening" }),
    peek: (ctx) => cachePeek(ctx),
    calls: (day) => {
      const r = readCalls(storage, day);
      return { morning: r.morning, evening: r.evening };
    },
  };
}
