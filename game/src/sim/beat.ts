/**
 * 三拍做粉的状态机（批 MB35′，B1）。
 *
 * 为什么要有状态机而不是一个函数算完：玩家（MB35b 的界面）是**一拍一拍**做的 ——
 * 煸完才许下蒜蓉，炒完才许浇汤。中间任何一步没做就出锅，这一锅不算数（`phase !== "done"`
 * 时 `settleBeat` 原样退回），否则界面上连点三下空格也能拿满分。
 *
 * 时间口径：**全部用游戏内分钟**（`DAY_MINUTES = 120` 口径，见 `data/beat.ts` 的
 * `BEAT_MINUTES`）。爆炒窗口那 5–6「秒」是按标准原文写在**读数**上的（0–6.5 秒的滑条），
 * 换算成游戏内分钟由 `beginBeat()` 的相位预算负责，**不许拿真实毫秒当判据**
 * —— 真实毫秒会随帧率抖，帧率一低窗口就过不去（这是 P1041 记的坑）。
 */

import {
  BEAT_BATCH_BOWLS,
  BEAT_MINUTES,
  beatDeltas,
  beatGrade,
  beatGradeText,
  beatName,
  beatSide,
  beatVerdict,
  emptyBeatStats,
  isBeatGrade,
  type BeatGrade,
  type BeatId,
  type BeatResult,
  type BeatScore,
  type BeatSide,
  type BeatVerdict,
} from "../data/beat";
import type { GameState } from "./state";

/** 一锅走到哪一步了 */
export type BeatPhase = "idle" | "blanch" | "stir" | "boil" | "done";

/** 正在做的那一锅（只在内存里，不进存档 —— 中途退出等于这锅倒了） */
export interface BeatRun {
  phase: BeatPhase;
  blanch: BeatGrade;
  stir: BeatGrade;
  boil: BeatGrade;
  side: Record<BeatId, BeatSide>;
}

/** 三拍的原始读数（界面/替身递进来的东西，不是存档格式） */
export interface BeatReadings {
  /** 煸：火候条百分比 0–100 */
  blanch: number;
  /** 炒：离火秒数 */
  stir: number;
  /** 煮：出锅汤温 ℃ */
  boil: number;
}

/** 读数范围（挡住手改存档与界面溢出）：煸 0–100%、炒 0–30 秒、汤 40–130℃ */
const SPAN: Record<BeatId, [number, number]> = {
  blanch: [0, 100],
  stir: [0, 30],
  boil: [40, 130],
};

function clamp(id: BeatId, v: number): number | null {
  const [lo, hi] = SPAN[id];
  const n = typeof v === "number" ? v : Number(v);
  if (!Number.isFinite(n)) return null;
  return Math.min(hi, Math.max(lo, n));
}

/** 开一锅：从「煸」开始。中途重开就是把上一锅倒了（读数清零） */
export function beginBeat(): BeatRun {
  return { phase: "blanch", blanch: 1, stir: 1, boil: 1, side: { blanch: 1, stir: 1, boil: 1 } };
}

/** 煸完（`pct` = 火候条落点百分比）。不在「煸」这一步就原样退回 */
export function blanchAt(run: BeatRun, pct: number): BeatRun {
  if (run.phase !== "blanch") return run;
  const v = clamp("blanch", pct);
  if (v === null) return run;
  return {
    ...run,
    phase: "stir",
    blanch: beatGrade("blanch", v),
    side: { ...run.side, blanch: beatSide("blanch", v) },
  };
}

/** 爆炒离火（`seconds` = 离火秒数） */
export function stirAt(run: BeatRun, seconds: number): BeatRun {
  if (run.phase !== "stir") return run;
  const v = clamp("stir", seconds);
  if (v === null) return run;
  return {
    ...run,
    phase: "boil",
    stir: beatGrade("stir", v),
    side: { ...run.side, stir: beatSide("stir", v) },
  };
}

/** 出锅（`celsius` = 出锅汤温）—— 到这一步才 `done` */
export function boilAt(run: BeatRun, celsius: number): BeatRun {
  if (run.phase !== "boil") return run;
  const v = clamp("boil", celsius);
  if (v === null) return run;
  return {
    ...run,
    phase: "done",
    boil: beatGrade("boil", v),
    side: { ...run.side, boil: beatSide("boil", v) },
  };
}

/** 读数一次判完（替身/探针用；界面走上面三拍） */
export function judgeBeat(readings: BeatReadings, atDay = 0): BeatResult {
  const b = clamp("blanch", readings.blanch) ?? 0;
  const s = clamp("stir", readings.stir) ?? 0;
  const w = clamp("boil", readings.boil) ?? 0;
  return {
    blanch: beatGrade("blanch", b),
    stir: beatGrade("stir", s),
    boil: beatGrade("boil", w),
    side: { blanch: beatSide("blanch", b), stir: beatSide("stir", s), boil: beatSide("boil", w) },
    atDay,
  };
}

/**
 * 替身这一天的三拍手艺（批 MB35′，B1）。
 *
 * 刻意**不写死满分**：四种手按「今天第几天」轮着来 ——
 *   k=0 三拍全到位（75% / 5.5 秒 / 90℃）
 *   k=1 三拍全及格（64% / 5.05 秒 / 83℃）
 *   k=2 煸欠火候（48%：水气重，味 −1 档）
 *   k=3 煸过火 + 炒焦苦（96% / 6.4 秒）
 * 四种手在 30 天里各出现七八次，`state.beatStats` 的 good / miss 两个数都能涨上去。
 *
 * 为什么放在这里而不是 `standin.probe.ts`：那个文件一 import 就会把「替身 36 个月」那
 * 四百多秒的用例注册进来，单测与探针只想拿这份手艺，不该顺带跑一遍半年模拟。
 */
export function standinBeatPlan(day: number): BeatReadings {
  const k = ((Math.floor(day) % 4) + 4) % 4;
  if (k === 1) return { blanch: 64, stir: 5.05, boil: 83 };
  if (k === 2) return { blanch: 48, stir: 5.4, boil: 88 };
  if (k === 3) return { blanch: 96, stir: 6.4, boil: 92 };
  return { blanch: 75, stir: 5.5, boil: 90 };
}

/**
 * 存档清洗：档位必须是 0/1/2 的整数，缺一格/脏一格 ⇒ **整格丢掉**，
 * 退回 `undefined`（= 没做过，四维按改动前的算，不崩）。
 *
 * 为什么整格丢而不是补 1：补 1 等于替玩家「及格」了一次，
 * 手改存档就能白拿及格分；丢成 undefined 才是真的没做过。
 */
export function cleanBeat(v: unknown): BeatResult | null {
  if (!v || typeof v !== "object") return null;
  const r = v as Record<string, unknown>;
  if (!isBeatGrade(r.blanch) || !isBeatGrade(r.stir) || !isBeatGrade(r.boil)) return null;
  const atDay = typeof r.atDay === "number" && Number.isFinite(r.atDay) && r.atDay >= 0 ? Math.floor(r.atDay) : 0;
  const rawSide = r.side;
  let side: Record<BeatId, BeatSide> | undefined;
  if (rawSide && typeof rawSide === "object") {
    const s = rawSide as Record<string, unknown>;
    if (isBeatGrade(s.blanch) && isBeatGrade(s.stir) && isBeatGrade(s.boil)) {
      side = { blanch: s.blanch as BeatSide, stir: s.stir as BeatSide, boil: s.boil as BeatSide };
    }
  }
  const out: BeatResult = { blanch: r.blanch, stir: r.stir, boil: r.boil, atDay };
  if (side) out.side = side;
  return out;
}

/**
 * 把一锅的结果落到状态上（这是唯一写 `state.beat` 的口）。
 *
 * 收三种东西：
 *   1. 做完的 `BeatRun`（`phase === "done"`）—— 界面走这条
 *   2. `{ blanch, stir, boil }` 原始读数 —— 替身/探针走这条
 *   3. 已经判好的 `BeatResult`（有 side/atDay）—— 探针塞脏值走这条
 *
 * 没做完的 `BeatRun`（`phase !== "done"`）**原样退回**，不落半锅。
 */
export function settleBeat(state: GameState, input: unknown): GameState {
  if (!input || typeof input !== "object") return state;
  const r = input as Record<string, unknown>;
  if (typeof r.phase === "string") {
    if (r.phase !== "done") return state;
    if (!isBeatGrade(r.blanch) || !isBeatGrade(r.stir) || !isBeatGrade(r.boil)) return state;
    const sideOk =
      r.side && typeof r.side === "object" && isBeatGrade((r.side as Record<string, unknown>).blanch);
    const beat: BeatResult = {
      blanch: r.blanch,
      stir: r.stir,
      boil: r.boil,
      atDay: state.day,
    };
    if (sideOk) {
      const s = r.side as Record<string, BeatSide>;
      beat.side = { blanch: s.blanch, stir: s.stir, boil: s.boil };
    }
    return withBeat(state, beat);
  }
  if (isBeatGrade(r.blanch) && isBeatGrade(r.stir) && isBeatGrade(r.boil) && "atDay" in r) {
    const cleaned = cleanBeat(r);
    if (cleaned) return withBeat(state, { ...cleaned, atDay: state.day });
  }
  const readings = readBeat(input);
  if (!readings) return state;
  return withBeat(state, judgeBeat(readings, state.day));
}

/** 从任意输入里读三拍原始读数（读不到/越界一半 ⇒ null，整锅不收） */
export function readBeat(input: unknown): BeatReadings | null {
  if (!input || typeof input !== "object") return null;
  const r = input as Record<string, unknown>;
  const blanch = clamp("blanch", r.blanch as number);
  const stir = clamp("stir", r.stir as number);
  const boil = clamp("boil", r.boil as number);
  if (blanch === null || stir === null || boil === null) return null;
  return { blanch, stir, boil };
}

/**
 * 落盘 + 顺手记一格诊断计数（探针 `h_standin_uses_it` 靠它看「替身真会犯错」）。
 *
 * 批 MB35c（P1068）：计数从 good / miss 两格改成三态 `good / pass / flunk`，
 * 判口只有一个 `beatVerdict()`（`data/beat.ts`）。原来的两格会把「及格但没到位」
 * 与「有一拍 0 档」混成一格、还会让第三种情况**两格都不进**（30 天里少算 8 锅）。
 */
function withBeat(state: GameState, beat: BeatResult): GameState {
  const prev: Record<BeatVerdict, number> = { ...emptyBeatStats(), ...(state.beatStats ?? {}) };
  const verdict = beatVerdict(beat);
  return {
    ...state,
    beat,
    beatStats: { ...prev, [verdict]: (prev[verdict] ?? 0) + 1 },
  };
}

/**
 * **今天**这一锅；「昨天做过、今天没做」返回 `null`。
 *
 * 批 MB35c（P1077）：原来这里是 `return state.beat ?? null` —— 不看 `atDay`，
 * 于是第 3 天做过、第 4 天没做时，`stageMinutes()` 照样按「做过」收灶位分钟，
 * 而界面又拿 `state.beat` 显示「这一锅（第 3 天）」，玩家以为今天做过了。
 * 「今天做过没有」全仓只认这一个判据；`state.beat` 本身保留「最近一锅」的历史语义。
 */
export function beatOf(state: GameState): BeatResult | null {
  const b = state.beat ?? null;
  return b && b.atDay === state.day ? b : null;
}

/** 三拍一共扣多少（`score.ts` 的唯一入口；跨天不扣，见 `beatOf`） */
export function beatPenalty(state: GameState): BeatScore {
  return beatDeltas(beatOf(state));
}

/** 一锅出几碗（文档与日结单共用） */
export function batchBowls(): number {
  return BEAT_BATCH_BOWLS;
}

/** 做一锅要几个游戏内分钟（`stageMinutes()` 的输入，别在那边再写一遍 6） */
export function beatMinutes(): number {
  return BEAT_MINUTES;
}

/** 三拍的人话（日结单/试玩报告用）：一句一拍 */
export function beatLines(state: GameState): string[] {
  const beat = beatOf(state);
  if (!beat) return ["今天没做三拍（老档或直接出锅）"];
  return (["blanch", "stir", "boil"] as BeatId[]).map(
    (id) => `${beatName(id)}：${beatGradeText(id, beat[id], beat.side?.[id] ?? 1)}`,
  );
}
