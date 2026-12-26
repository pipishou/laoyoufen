/**
 * 批 MB93′ · 阿莫记得你 —— 本机、可解释、可清除、克制的记忆。
 *
 * 纯逻辑：不读系统时间、不读随机、不读远程、不直接摸 localStorage（存储用一个可注入的
 * `MemoryStorage` 口传入）。所有事实只从确定性本地历史（出牌/日结/营业/显式方言设置）抽出；
 * 句子由「事实参数 + 审核过的本地模板」确定性重算，**不单独存全文**。
 *
 * 口径（写死，改口径要升版本并留评估样本）：
 *  - 只有四类白名单事实：play-habit / signature-dish / open-streak / dialect。
 *  - 近 7 天（day-6..day）同类牌出牌 ≥3 次且**严格多于**另一类（并列不算）。
 *  - 同一道 topDish 连续 ≥3 天（断一天就断链）。
 *  - 连续 ≥3 天 operated===true（有真实营业，served>0）。
 *  - 方言只在玩家自己点过方言开关且值为 dialect（南宁话）时才抽；没点过不抽。
 *  - 同一事实重复出现只加权/更新证据与最近出现日，不重复记多条；最多 12 条有效事实
 *    （超限按 lastDay desc → evidenceCount desc → id asc 确定性先出局）。
 *  - `day - lastDay > 14` 过期（差 14 天尚在）；`day - lastMentionedDay >= 4` 才可再提（提后空 3 个整游戏日）；
 *    day 1、day 2 一律不展示；同一游戏日最多展示 1 条，同日重复调用幂等（返回同一句）。
 */
export const AMO_MEMORY_KEY = "laoyou.amo.memory.v1";
export const AMO_MEMORY_SCHEMA = "amo-memory-v1";
export const AMO_MEMORY_VERSION = 1 as const;
export const AMO_DIALECT_KEY = "laoyou.ai.dialect";
/** 最多 12 条有效事实 */
export const MEMORY_MAX_FACTS = 12;
/** 证据最近出现后超过 14 天没再出现即过期 */
export const MEMORY_EXPIRE_DAYS = 14;
/** 新存档前两天（day1、day2）不展示任何记忆句 */
export const MEMORY_SILENT_DAYS = 2;
/** 同一事实两次提及的日差下限（提后空出 3 个整游戏日） */
export const MEMORY_COOLDOWN_GAP = 4;
/** 历史只留最近 120 天（够算 7 天窗与连续天数；超过的部分裁掉，连续天数上限即 120） */
export const MEMORY_HISTORY_DAYS = 120;

export type MemoryKind = "play-habit" | "signature-dish" | "open-streak" | "dialect";
export type CardKindLite = "steady" | "gamble";
export type ParamValue = string | number;
export type MemoryParams = Record<string, ParamValue>;

/** 每日确定性历史一条（从真实日结/选牌/营业与显式设置记下，不存自由文本） */
export interface DayLog {
  day: number;
  cardKind?: CardKindLite;
  topDish?: string;
  operated?: boolean;
}

/** 偏好只看显式设置：dialectExplicit=true 且 dialect="dialect" 才算「明示方言」 */
export interface MemoryPrefs {
  dialect?: "mandarin" | "dialect";
  dialectExplicit?: boolean;
  dialectSinceDay?: number;
}

export interface MemoryFact {
  id: string;
  kind: MemoryKind;
  params: MemoryParams;
  /** 证据强度（次数/连续天数）；只做排序/门槛判读，不给玩家看 */
  evidenceCount: number;
  firstDay: number;
  lastDay: number;
  lastMentionedDay: number;
}

export interface AmoMemoryDoc {
  v: 1;
  schema: typeof AMO_MEMORY_SCHEMA;
  history: DayLog[];
  facts: MemoryFact[];
  lastShownDay: number;
  lastShownFactId: string | null;
  lastShownTemplateId: string | null;
  /** 玩家亲手「忘掉」的事实 id：进了这里就不再从历史里重抽回来（清全部＝删整键，不需要墓碑） */
  forgotten: string[];
}

export interface MemoryLine {
  factId: string;
  templateId: string;
  text: string;
  mentionKey: string;
}

/** 只读注入：浏览器 localStorage 结构上满足它，单测传假对象 */
export interface MemoryStorage {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem(key: string): void;
}

export interface MemoryTemplate {
  id: string;
  kind: MemoryKind;
  text(params: MemoryParams): string;
}

const pStr = (v: ParamValue | undefined, fallback: string): string =>
  typeof v === "string" && v ? v : typeof v === "number" ? String(v) : fallback;
const pNum = (v: ParamValue | undefined, fallback: number): number =>
  typeof v === "number" && Number.isFinite(v) ? Math.round(v) : fallback;

/**
 * 审核过的本地中文模板（每类 ≥2 条）。语气克制、像熟人轻提；带真实事实参数；
 * 禁用词：监视 / 监控 / 画像 / 一切 / 永远 / 一直在。
 */
export const MEMORY_TEMPLATES: MemoryTemplate[] = [
  {
    id: "play-habit-a",
    kind: "play-habit",
    text: (p) => `最近七天你出了 ${pNum(p.count, 0)} 回「${pStr(p.label, "稳牌")}」，阿莫记着呢。`,
  },
  {
    id: "play-habit-b",
    kind: "play-habit",
    text: (p) => `这阵子你出牌偏「${pStr(p.label, "稳牌")}」（七天 ${pNum(p.count, 0)} 回），阿莫记下了。`,
  },
  {
    id: "signature-dish-a",
    kind: "signature-dish",
    text: (p) => `「${pStr(p.dish, "招牌菜")}」连着 ${pNum(p.streak, 0)} 天都是卖得最好的那碗，阿莫记着呢。`,
  },
  {
    id: "signature-dish-b",
    kind: "signature-dish",
    text: (p) => `连着 ${pNum(p.streak, 0)} 天，卖得最俏的都是「${pStr(p.dish, "招牌菜")}」，阿莫替你高兴。`,
  },
  {
    id: "open-streak-a",
    kind: "open-streak",
    text: (p) => `你已经连着 ${pNum(p.streak, 0)} 天开门营业，阿莫替你记着这份勤快。`,
  },
  {
    id: "open-streak-b",
    kind: "open-streak",
    text: (p) => `连开 ${pNum(p.streak, 0)} 天，炉火没断过，阿莫记得。`,
  },
  {
    id: "dialect-a",
    kind: "dialect",
    text: (p) => `你把阿莫的话换成了${pStr(p.dialect, "南宁话")}，阿莫记着呢。`,
  },
  {
    id: "dialect-b",
    kind: "dialect",
    text: (p) => `上回你选了${pStr(p.dialect, "南宁话")}，阿莫还记着。`,
  },
];

const KINDS: MemoryKind[] = ["play-habit", "signature-dish", "open-streak", "dialect"];
/** 选句的固定优先级（合格事实先按类再按 id 定序，再按 cycle 轮换，不随机） */
const KIND_ORDER: MemoryKind[] = ["open-streak", "signature-dish", "play-habit", "dialect"];

function hashId(s: string): number {
  let h = 0;
  for (let i = 0; i < s.length; i += 1) h = (h * 31 + s.charCodeAt(i)) >>> 0;
  return h;
}

function isRecord(v: unknown): v is Record<string, unknown> {
  return typeof v === "object" && v !== null && !Array.isArray(v);
}

function isFiniteNum(v: unknown): v is number {
  return typeof v === "number" && Number.isFinite(v);
}

function isParamValue(v: unknown): v is ParamValue {
  return typeof v === "string" || (typeof v === "number" && Number.isFinite(v));
}

function isValidParams(v: unknown): v is MemoryParams {
  if (!isRecord(v)) return false;
  return Object.values(v).every(isParamValue);
}

export function isValidFact(v: unknown): v is MemoryFact {
  if (!isRecord(v)) return false;
  const f = v as Partial<MemoryFact>;
  if (typeof f.id !== "string" || !f.id) return false;
  if (!KINDS.includes(f.kind as MemoryKind)) return false;
  const kind = f.kind as MemoryKind;
  if (!f.id.startsWith(kind)) return false;
  if (!isValidParams(f.params)) return false;
  if (!isFiniteNum(f.evidenceCount) || f.evidenceCount < 0) return false;
  if (!isFiniteNum(f.firstDay) || f.firstDay < 1) return false;
  if (!isFiniteNum(f.lastDay) || f.lastDay < 1) return false;
  if (!isFiniteNum(f.lastMentionedDay) || f.lastMentionedDay < 0) return false;
  return true;
}

function cleanLog(raw: unknown): DayLog | null {
  if (!isRecord(raw)) return null;
  const day = raw.day;
  if (!isFiniteNum(day) || day < 1) return null;
  const out: DayLog = { day: Math.floor(day) };
  if (raw.cardKind === "steady" || raw.cardKind === "gamble") out.cardKind = raw.cardKind;
  if (typeof raw.topDish === "string" && raw.topDish.trim()) out.topDish = raw.topDish.trim();
  if (raw.operated === true) out.operated = true;
  return out;
}

function cleanHistory(raw: unknown): DayLog[] {
  if (!Array.isArray(raw)) return [];
  const byDay = new Map<number, DayLog>();
  for (const item of raw) {
    const log = cleanLog(item);
    if (log) byDay.set(log.day, log);
  }
  return [...byDay.values()].sort((a, b) => a.day - b.day).slice(-MEMORY_HISTORY_DAYS);
}

export function emptyMemoryDoc(): AmoMemoryDoc {
  return {
    v: AMO_MEMORY_VERSION,
    schema: AMO_MEMORY_SCHEMA,
    history: [],
    facts: [],
    lastShownDay: 0,
    lastShownFactId: null,
    lastShownTemplateId: null,
    forgotten: [],
  };
}

/** 校验并规整一份文档；顶层不是本 schema 一律 null（坏数据/未来版本不猜） */
export function normalizeDoc(raw: unknown): AmoMemoryDoc | null {
  if (!isRecord(raw)) return null;
  if (raw.v !== AMO_MEMORY_VERSION || raw.schema !== AMO_MEMORY_SCHEMA) return null;
  if (!Array.isArray(raw.facts) || !Array.isArray(raw.history)) return null;
  const facts = raw.facts.filter(isValidFact).slice(0, MEMORY_MAX_FACTS).map((f) => ({
    id: f.id,
    kind: f.kind,
    params: { ...f.params },
    evidenceCount: Math.floor(f.evidenceCount),
    firstDay: Math.floor(f.firstDay),
    lastDay: Math.floor(f.lastDay),
    lastMentionedDay: Math.floor(f.lastMentionedDay),
  }));
  const lastShownDay = isFiniteNum(raw.lastShownDay) && raw.lastShownDay >= 0 ? Math.floor(raw.lastShownDay) : 0;
  const lastShownFactId = typeof raw.lastShownFactId === "string" && raw.lastShownFactId ? raw.lastShownFactId : null;
  const lastShownTemplateId =
    typeof raw.lastShownTemplateId === "string" && raw.lastShownTemplateId ? raw.lastShownTemplateId : null;
  return {
    v: AMO_MEMORY_VERSION,
    schema: AMO_MEMORY_SCHEMA,
    history: cleanHistory(raw.history),
    facts,
    lastShownDay,
    lastShownFactId,
    lastShownTemplateId,
    forgotten: Array.isArray(raw.forgotten)
      ? raw.forgotten.filter((x): x is string => typeof x === "string" && x.length > 0).slice(0, 64)
      : [],
  };
}

/** 读：缺键/坏 JSON/类型不对/读抛错 → 空记忆（静默降级，不崩不猜） */
export function loadMemoryDoc(storage: MemoryStorage | null | undefined): AmoMemoryDoc {
  if (!storage) return emptyMemoryDoc();
  try {
    const raw = storage.getItem(AMO_MEMORY_KEY);
    if (!raw) return emptyMemoryDoc();
    return normalizeDoc(JSON.parse(raw)) ?? emptyMemoryDoc();
  } catch {
    return emptyMemoryDoc();
  }
}

/** 写：整体覆盖一份完整文档；失败返回 false（不留半截脏数据），调用方保留内存里的真值 */
export function saveMemoryDoc(storage: MemoryStorage | null | undefined, doc: AmoMemoryDoc): boolean {
  if (!storage) return false;
  try {
    storage.setItem(AMO_MEMORY_KEY, JSON.stringify(doc));
    return true;
  } catch {
    return false;
  }
}

/** 全清：删整个键；失败（比如浏览器拒绝写）返回 false，原样保留 */
export function clearMemoryStorage(storage: MemoryStorage | null | undefined): boolean {
  if (!storage) return false;
  try {
    storage.removeItem(AMO_MEMORY_KEY);
    return true;
  } catch {
    return false;
  }
}

/** 新档/重置：同步清记忆（删不掉就算了，下次能删时再清；不阻断新档） */
export function clearMemoryOnNewGame(storage: MemoryStorage | null | undefined): void {
  if (!storage) return;
  try {
    storage.removeItem(AMO_MEMORY_KEY);
  } catch {
    /* 新档照常开 */
  }
}

/** 从显式设置读偏好：键存在才算「选过」；键不存在＝从没选过，不抽方言事实 */
export function prefsFromStorage(storage: MemoryStorage | null | undefined): MemoryPrefs {
  if (!storage) return { dialectExplicit: false };
  try {
    const raw = storage.getItem(AMO_DIALECT_KEY);
    if (raw === "dialect" || raw === "mandarin") {
      return { dialect: raw, dialectExplicit: true };
    }
  } catch {
    /* 读不到设置＝没选过 */
  }
  return { dialectExplicit: false };
}

/**
 * 纯函数：从历史 + 偏好 + 「今天」抽合格事实（不含 lastMentionedDay 的旧值，merge 时继承）。
 * 历史里字段缺失/NaN/类型不对的条目一律跳过，不猜不崩。
 */
export function extractFacts(history: DayLog[], prefs: MemoryPrefs | undefined, day: number): MemoryFact[] {
  const facts: MemoryFact[] = [];
  if (!isFiniteNum(day) || day < 1) return facts;
  const D = Math.floor(day);
  const clean = cleanHistory(history);
  const byDay = new Map<number, DayLog>();
  for (const h of clean) byDay.set(h.day, h);

  // 1) 出牌习惯：近 7 天（D-6..D）同类牌 ≥3 且严格最多（并列不算）
  let steady = 0;
  let gamble = 0;
  let firstSteady = 0;
  let lastSteady = 0;
  let firstGamble = 0;
  let lastGamble = 0;
  for (let d = D - 6; d <= D; d += 1) {
    const rec = byDay.get(d);
    if (!rec || !rec.cardKind) continue;
    if (rec.cardKind === "steady") {
      steady += 1;
      if (!firstSteady) firstSteady = d;
      lastSteady = d;
    } else {
      gamble += 1;
      if (!firstGamble) firstGamble = d;
      lastGamble = d;
    }
  }
  if (steady >= 3 && steady > gamble) {
    facts.push({
      id: "play-habit:steady",
      kind: "play-habit",
      params: { kind: "steady", label: "稳牌", count: steady },
      evidenceCount: steady,
      firstDay: firstSteady,
      lastDay: lastSteady,
      lastMentionedDay: 0,
    });
  }
  if (gamble >= 3 && gamble > steady) {
    facts.push({
      id: "play-habit:gamble",
      kind: "play-habit",
      params: { kind: "gamble", label: "赌牌", count: gamble },
      evidenceCount: gamble,
      firstDay: firstGamble,
      lastDay: lastGamble,
      lastMentionedDay: 0,
    });
  }

  // 2) 常青招牌：同一道 topDish 从今天往回连续 ≥3 天（缺记录/不同/空即断链）
  const todayDish = byDay.get(D)?.topDish;
  if (todayDish) {
    let streak = 0;
    for (let d = D; d >= 1; d -= 1) {
      const rec = byDay.get(d);
      if (!rec || rec.topDish !== todayDish) break;
      streak += 1;
    }
    if (streak >= 3) {
      facts.push({
        id: `signature-dish:${todayDish}`,
        kind: "signature-dish",
        params: { dish: todayDish, streak },
        evidenceCount: streak,
        firstDay: D - streak + 1,
        lastDay: D,
        lastMentionedDay: 0,
      });
    }
  }

  // 3) 坚持营业：operated===true 从今天往回连续 ≥3 天
  let run = 0;
  for (let d = D; d >= 1; d -= 1) {
    const rec = byDay.get(d);
    if (!rec || rec.operated !== true) break;
    run += 1;
  }
  if (run >= 3) {
    facts.push({
      id: "open-streak",
      kind: "open-streak",
      params: { streak: run },
      evidenceCount: run,
      firstDay: D - run + 1,
      lastDay: D,
      lastMentionedDay: 0,
    });
  }

  // 4) 明示方言：只认玩家自己点过并选成 dialect（南宁话）；没选过/选普通话不抽
  if (prefs && prefs.dialectExplicit === true && prefs.dialect === "dialect") {
    const sinceRaw = prefs.dialectSinceDay;
    const since = isFiniteNum(sinceRaw) && sinceRaw >= 1 ? Math.min(Math.floor(sinceRaw), D) : D;
    facts.push({
      id: "dialect:nanning",
      kind: "dialect",
      params: { dialect: "南宁话" },
      evidenceCount: 1,
      firstDay: since,
      lastDay: D,
      lastMentionedDay: 0,
    });
  }

  facts.sort((a, b) => KIND_ORDER.indexOf(a.kind) - KIND_ORDER.indexOf(b.kind) || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
  return facts;
}

/**
 * 合并：同 id 只更新证据与最近出现日，firstDay 取更早、lastMentionedDay 保留；
 * 本轮没再达标但未过期的旧事实保留（等 14 天过期）；>14 天剔除；>12 条确定性先出局。
 */
export function mergeFacts(prev: MemoryFact[], fresh: MemoryFact[], day: number): MemoryFact[] {
  const D = isFiniteNum(day) ? Math.floor(day) : 0;
  const map = new Map<string, MemoryFact>();
  if (Array.isArray(prev)) {
    for (const f of prev) {
      if (isValidFact(f)) map.set(f.id, { ...f, params: { ...f.params } });
    }
  }
  for (const f of fresh) {
    if (!isValidFact(f)) continue;
    const old = map.get(f.id);
    if (old) {
      map.set(f.id, {
        ...f,
        params: { ...f.params },
        firstDay: Math.min(old.firstDay, f.firstDay),
        lastMentionedDay: Math.max(0, Math.floor(old.lastMentionedDay)),
      });
    } else {
      map.set(f.id, { ...f, params: { ...f.params } });
    }
  }
  const kept = [...map.values()].filter((f) => D - f.lastDay <= MEMORY_EXPIRE_DAYS);
  kept.sort((a, b) => b.lastDay - a.lastDay || b.evidenceCount - a.evidenceCount || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
  return kept.slice(0, MEMORY_MAX_FACTS);
}

/**
 * 一天收口时调用：记下当天历史 → 重抽 → 合并。同一天重复调用幂等（按 day 覆盖那一条）。
 */
export function updateMemoryDoc(
  doc: AmoMemoryDoc,
  log: DayLog | null,
  prefs: MemoryPrefs | undefined,
  day: number,
): AmoMemoryDoc {
  const base = normalizeDoc(doc) ?? emptyMemoryDoc();
  if (!isFiniteNum(day) || day < 1) return base;
  const D = Math.floor(day);
  const history = base.history.filter((h) => h.day !== D);
  if (log) {
    const cleaned = cleanLog({ ...log, day: D });
    if (cleaned) history.push(cleaned);
  }
  history.sort((a, b) => a.day - b.day);
  const trimmed = history.filter((h) => h.day > D - MEMORY_HISTORY_DAYS).slice(-MEMORY_HISTORY_DAYS);
  const fresh = extractFacts(trimmed, prefs, D).filter((f) => !base.forgotten.includes(f.id));
  const facts = mergeFacts(base.facts, fresh, D);
  return { ...base, history: trimmed, facts };
}

/** 模板文字：按 fact.params 确定性重算；找不到模板返回 null */
export function textForTemplate(fact: MemoryFact, templateId: string): string | null {
  const tpl = MEMORY_TEMPLATES.find((t) => t.id === templateId && t.kind === fact.kind);
  return tpl ? tpl.text(fact.params) : null;
}

/**
 * 纯函数选句：无合格事实/前两天/冷却内 → null。
 * - silent: day <= 2
 * - 过期: day - lastDay > 14
 * - 冷却: lastMentionedDay>0 且 day - lastMentionedDay < 4
 * - 定序：kind 固定优先级 → id；再按 cycle 轮换（确定性，不随机）。
 * - 同事实多模板按 (cycle + evidenceCount + day + hash(id)) 确定性轮换。
 */
export function selectMemoryLine(facts: MemoryFact[], day: number, cycle = 0): MemoryLine | null {
  if (!isFiniteNum(day) || day < 1) return null;
  const D = Math.floor(day);
  if (D <= MEMORY_SILENT_DAYS) return null;
  const list = Array.isArray(facts) ? facts.filter(isValidFact) : [];
  const eligible = list.filter(
    (f) =>
      f.lastDay <= D &&
      D - f.lastDay <= MEMORY_EXPIRE_DAYS &&
      (f.lastMentionedDay <= 0 || D - f.lastMentionedDay >= MEMORY_COOLDOWN_GAP),
  );
  if (!eligible.length) return null;
  eligible.sort(
    (a, b) =>
      KIND_ORDER.indexOf(a.kind) - KIND_ORDER.indexOf(b.kind) || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0),
  );
  const n = isFiniteNum(cycle) ? Math.abs(Math.floor(cycle)) : 0;
  const fact = eligible[n % eligible.length];
  const tpls = MEMORY_TEMPLATES.filter((t) => t.kind === fact.kind);
  if (!tpls.length) return null;
  const tpl = tpls[(n + Math.floor(fact.evidenceCount) + D + hashId(fact.id)) % tpls.length];
  return {
    factId: fact.id,
    templateId: tpl.id,
    text: tpl.text(fact.params),
    mentionKey: `${fact.id}@${D}`,
  };
}

export interface MemoryDayResult {
  doc: AmoMemoryDoc;
  line: MemoryLine | null;
}

/**
 * 一天的展示口（幂等的根）：同一 day 再调用返回同一句（按最后展示的 fact+template 重算），
 * 不换句、不再消耗；真正选到新句时才把 lastMentionedDay 记成 day 并写 lastShown*。
 * 不落盘 —— 调用方把返回的 doc 交给 saveMemoryDoc。
 */
export function lineForDay(doc: AmoMemoryDoc, day: number, cycle = day): MemoryDayResult {
  const D = isFiniteNum(day) ? Math.floor(day) : 0;
  if (D <= MEMORY_SILENT_DAYS) return { doc, line: null };
  if (doc.lastShownDay === D) {
    if (!doc.lastShownFactId || !doc.lastShownTemplateId) return { doc, line: null };
    const fact = doc.facts.find((f) => f.id === doc.lastShownFactId);
    if (!fact) return { doc, line: null };
    const text = textForTemplate(fact, doc.lastShownTemplateId);
    if (text === null) return { doc, line: null };
    return {
      doc,
      line: { factId: fact.id, templateId: doc.lastShownTemplateId, text, mentionKey: `${fact.id}@${D}` },
    };
  }
  if (doc.lastShownDay > D) return { doc, line: null };
  const line = selectMemoryLine(doc.facts, D, cycle);
  if (!line) return { doc, line: null };
  const next: AmoMemoryDoc = {
    ...doc,
    lastShownDay: D,
    lastShownFactId: line.factId,
    lastShownTemplateId: line.templateId,
    facts: doc.facts.map((f) => (f.id === line.factId ? { ...f, lastMentionedDay: D } : f)),
  };
  return { doc: next, line };
}

export interface MemoryForgetResult {
  ok: boolean;
  doc: AmoMemoryDoc;
}

/** 单条清除：成功返回新文档；写失败返回 false + 原样文档（不假装已清） */
export function forgetMemoryFact(storage: MemoryStorage | null | undefined, factId: string): MemoryForgetResult {
  const current = loadMemoryDoc(storage);
  const exists = current.facts.some((f) => f.id === factId);
  if (!exists) return { ok: true, doc: current };
  const next: AmoMemoryDoc = {
    ...current,
    facts: current.facts.filter((f) => f.id !== factId),
    lastShownFactId: current.lastShownFactId === factId ? null : current.lastShownFactId,
    lastShownTemplateId: current.lastShownFactId === factId ? null : current.lastShownTemplateId,
    forgotten: current.forgotten.includes(factId) ? current.forgotten : [...current.forgotten, factId],
  };
  if (!saveMemoryDoc(storage, next)) return { ok: false, doc: current };
  return { ok: true, doc: next };
}

/** 面板摘要（人话、不含内部 id / evidenceCount 数字 / 置信分） */
export function describeMemoryFact(fact: MemoryFact): string {
  const p = fact.params;
  switch (fact.kind) {
    case "play-habit": {
      const label = pStr(p.label, p.kind === "gamble" ? "赌牌" : "稳牌");
      return `你最近出牌偏「${label}」`;
    }
    case "signature-dish":
      return `「${pStr(p.dish, "招牌菜")}」连着几天都是卖得最好的那碗`;
    case "open-streak":
      return "连着几天都开门营业";
    case "dialect":
      return `你把阿莫的话调成了${pStr(p.dialect, "南宁话")}`;
    default:
      return "阿莫记着的一件小事";
  }
}

export interface MemoryPanelItem {
  factId: string;
  kind: MemoryKind;
  label: string;
}

export function memoryPanelItems(doc: AmoMemoryDoc): MemoryPanelItem[] {
  return doc.facts
    .filter(isValidFact)
    .slice(0, MEMORY_MAX_FACTS)
    .map((f) => ({ factId: f.id, kind: f.kind, label: describeMemoryFact(f) }));
}

/** 导出块：记忆作为存档导出信封里的「可选附加块」 */
export type MemoryExportBlock = AmoMemoryDoc;

export function buildMemoryExportBlock(storage: MemoryStorage | null | undefined): MemoryExportBlock {
  return loadMemoryDoc(storage);
}

/**
 * 给已有的存档导出信封（sim/save-io 的 buildExportedText 原文）附上可选的 `memory` 块。
 * 不动 format/sum/payload，旧读取方照旧只读那三个键；没有记忆可写时也附一份空块（读回来即空）。
 */
export function attachMemoryBlock(exportedText: string, storage: MemoryStorage | null | undefined): string {
  try {
    const env = JSON.parse(exportedText) as unknown;
    if (!isRecord(env)) return exportedText;
    return JSON.stringify({ ...env, memory: buildMemoryExportBlock(storage) });
  } catch {
    return exportedText;
  }
}

export interface ReadMemoryBlockResult {
  present: boolean;
  ok: boolean;
  doc: AmoMemoryDoc | null;
}

/** 从导入文件读可选 `memory` 块：旧导出包（无该键）→ present:false,ok:true；块坏了 → present:true,ok:false */
export function readMemoryBlockFromExport(importedText: string): ReadMemoryBlockResult {
  let env: unknown;
  try {
    env = JSON.parse(importedText);
  } catch {
    return { present: false, ok: true, doc: null };
  }
  if (!isRecord(env)) return { present: false, ok: true, doc: null };
  const mem = env.memory;
  if (mem === undefined || mem === null) return { present: false, ok: true, doc: null };
  const doc = normalizeDoc(mem);
  if (!doc) return { present: true, ok: false, doc: null };
  return { present: true, ok: true, doc };
}
