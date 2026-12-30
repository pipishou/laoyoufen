/**
 * MB104 · 四料手操的最小纯函数状态机。
 * MB108′ · P1431 扩展：文件末尾补上「真实日循环挂载」的纯函数会话（一天一锅），
 *   由 `ui/classicCookManual.ts` 适配给 HUD；**仍未写任何产品状态 / 经济 / 存档**。
 *
 * 为什么只在 sim 层做纯函数：
 *   runs/W0-mb103/gap-map.md 的 P1431 查明真工程日循环里没有「四料手操」的独立阶段
 *   （`sim/state.ts` 的 Phase 只有 setup/prep/open/closing），`ui/hud.ts` 的四步工序只是
 *   `flow.serveCooldown` 派生的只读进度 + 手机端 toast 讲解。本文件不造假按钮、不造存档字段，
 *   只提供可复用的纯函数状态机（MB104 原 6 测 + MB108′ 日循环单测在 tools/mb108-p1431.test.ts）。
 *
 * 范式照抄 `sim/beat.ts`（三拍做粉）：
 *   - 一锅分四拍，必须按标准顺序下四料；错一拍 = 这一拍**失败**（不落下、记一次 `miss`），
 *     补对下一拍仍可继续，最后 `cookGradeOf` 按错序次数给档（不走任何数值表，原型里不编数）。
 *   - `CookRun` 只在内存里，不进存档（中途退出 / 打烊 = 半锅作废）；
 *   - 落档只落 `CookRecord`（四料顺序 + 档位，不落逐帧读数）；
 *   - `settleCook()` 是原型里唯一写 `cook` 的口，**永远返回新对象、绝不改入参**；没做完（phase !== "done"）
 *     原样退回 state（同 `settleBeat` 的半锅不落账）。产品代码**没有调用它**（不改经济）。
 *
 * 四料与顺序的依据：
 *   - `data/ingredients.ts:55`「老友粉的主料固定是酸笋 + 蒜 + 豆豉 + 辣椒酱（地方标准 DB4501/T 0046—2024 §3.1）」
 *   - `data/ingredients.ts:61-64` 四个主料 id：`soup.sourbamboo` / `soup.douchi` / `soup.garlic` / `soup.chili`
 *   - `data/soupbase.ts:58`「热油先下酸笋、豆豉、蒜末与辣椒，爆到呛鼻」→ 顺序取酸笋 → 豆豉 → 蒜米 → 辣椒酱。
 *
 * 这个文件**不做**什么（防止被误当成玩法已接）：
 *   - 不改任何现有 sim 文件、不往 GameState 写字段、不动 scoreRecipe / 满意度 / 营收、不碰存档；
 *   - 不含任何数值（扣分表 / 分钟数 / 价格）—— 那些是立项后要校准的，原型里一个数都不编；
 *   - 不 import 产品模块：日循环只按结构类型读 `day / phase / flow.servedToday / flow.serveCooldown`。
 */

/** 四料的 id —— 与 `data/ingredients.ts:61-64` 的主料 id 同字面，立项接入时可直接 join 成本表 */
export type CookMaterialId = "soup.sourbamboo" | "soup.douchi" | "soup.garlic" | "soup.chili";

/** 下四料的顺序（data/soupbase.ts:58「热油先下酸笋、豆豉、蒜末与辣椒」） */
export const COOK_MATERIAL_ORDER: readonly CookMaterialId[] = [
  "soup.sourbamboo",
  "soup.douchi",
  "soup.garlic",
  "soup.chili",
];

/** 一锅走到哪了（`cooking` 期间还可能错序；`done` = 四料齐了，可落账） */
export type CookPhase = "cooking" | "done";

/** 一锅的档位（与 beat 的 BeatGrade 同形：2 到位 / 1 及格 / 0 失败） */
export type CookGrade = 0 | 1 | 2;

/** 一次错序的记录（「本该下哪一味、实际下了哪一味」） */
export interface CookMiss {
  /** 错在第几拍（0–3） */
  step: number;
  expected: CookMaterialId;
  got: CookMaterialId;
}

/** 正在做的那一锅（只在内存里，不进存档 —— 中途退出等于这锅倒了） */
export interface CookRun {
  phase: CookPhase;
  /** 下一拍该下第几味（0–4；4 = 四料齐了） */
  step: number;
  /** 已按顺序落下的料 */
  placed: readonly CookMaterialId[];
  /** 错序次数（每错一次 +1；错的那一下不算落下） */
  misses: number;
  /** 最近一次错序（没失手过就是 undefined） */
  lastMiss?: CookMiss;
}

/** 落档的四料结果（原型里不进 GameState/save；立项时按 cleanBeat 那套清洗后挂 `cook?`） */
export interface CookRecord {
  /** 最后做这一锅的绝对日（与 BeatResult.atDay 同口径） */
  atDay: number;
  /** 2 = 四料全按顺序（0 次错序）/ 1 = 及格（错过 1 次）/ 0 = 失败（错 2 次及以上） */
  grade: CookGrade;
  /** 实际落下的顺序（done 时恒等于 COOK_MATERIAL_ORDER） */
  placed: readonly CookMaterialId[];
}

/** 是不是四料之一 */
export function isCookMaterial(v: unknown): v is CookMaterialId {
  return typeof v === "string" && (COOK_MATERIAL_ORDER as readonly string[]).includes(v);
}

/** 开一锅：从第一味（酸笋）开始。中途重开 = 把上一锅倒了（计数清零） */
export function beginCook(): CookRun {
  return { phase: "cooking", step: 0, placed: [], misses: 0 };
}

/**
 * 下一味料。纯函数：返回新 `CookRun`，不改入参。
 *   - 不是四料之一（认不出的 id / 非字符串）→ 原样退回（不落、不罚；同 beat.ts 的 clamp 返回 null）
 *   - 与「这一拍该下的那一味」不符 → **这一拍失败**：不落下、`misses + 1`、记 `lastMiss`、step 不动
 *   - 相符 → 落下、step + 1；满 4 味转 `done`
 *   - 已经 `done`（或脏 phase）→ 原样退回（出锅后不能再加料）
 */
export function addMaterial(run: CookRun, raw: unknown): CookRun {
  if (run.phase !== "cooking") return run;
  if (!isCookMaterial(raw)) return run;
  if (run.step < 0 || run.step >= COOK_MATERIAL_ORDER.length) return run;
  const expected = COOK_MATERIAL_ORDER[run.step];
  if (raw !== expected) {
    return {
      ...run,
      misses: run.misses + 1,
      lastMiss: { step: run.step, expected, got: raw },
    };
  }
  const placed = [...run.placed, raw];
  const step = run.step + 1;
  return {
    ...run,
    step,
    placed,
    phase: step >= COOK_MATERIAL_ORDER.length ? "done" : "cooking",
  };
}

/** 档位：没做完一律 0（半锅按失败算）；做完按错序次数定档（不查任何数值表） */
export function cookGradeOf(run: CookRun): CookGrade {
  if (run.phase !== "done") return 0;
  if (run.misses === 0) return 2;
  if (run.misses === 1) return 1;
  return 0;
}

/** 一锅的人话（日结单 / 提示语候用；不接 UI） */
export function cookVerdictText(run: CookRun): string {
  if (run.phase !== "done") {
    const next = COOK_MATERIAL_ORDER[run.step];
    return next ? `这一锅还没下完：下一味该下 ${next}。` : "这一锅还没做完。";
  }
  const grade = cookGradeOf(run);
  if (grade === 2) return "这一锅四料按序下齐：到位。";
  if (grade === 1) return `这一锅四料下齐，但错序 ${run.misses} 次：及格。`;
  return `这一锅四料下齐，错序 ${run.misses} 次：失败。`;
}

/**
 * 存档清洗（照 `cleanBeat` 的口径，原型里不接 save.ts）：
 *   - grade 必须是 0/1/2 的整数、atDay 必须是非负有限数、placed 必须是四味齐且顺序全对；
 *   - 缺一格 / 脏一格 ⇒ 整格丢掉返回 null（不替玩家补及格，也不编一个「没做过」）。
 */
export function cleanCook(v: unknown): CookRecord | null {
  if (!v || typeof v !== "object") return null;
  const r = v as Record<string, unknown>;
  if (r.grade !== 0 && r.grade !== 1 && r.grade !== 2) return null;
  if (typeof r.atDay !== "number" || !Number.isFinite(r.atDay) || r.atDay < 0) return null;
  const placed = r.placed;
  if (!Array.isArray(placed) || placed.length !== COOK_MATERIAL_ORDER.length) return null;
  for (let i = 0; i < COOK_MATERIAL_ORDER.length; i += 1) {
    if (placed[i] !== COOK_MATERIAL_ORDER[i]) return null;
  }
  return {
    atDay: Math.floor(r.atDay),
    grade: r.grade,
    placed: [...COOK_MATERIAL_ORDER],
  };
}

/**
 * 把这一锅落进状态：**唯一写 `cook` 的口**，纯函数，永远返回新对象。
 *
 * - 没做完（`phase !== "done"`）：**原样退回同一个 state 引用**（半锅不落账，同 `settleBeat`）。
 * - 做完：返回 `{ ...state, cook: { atDay, grade, placed } }`；`state` 本身一个字段都不改。
 *
 * 模板类型只要求 `{ day: number }` —— 不 import `GameState`，所以这份原型不依赖任何产品模块；
 * 立项接入时把 `cook?: CookRecord` 加进 `GameState`（state.ts）+ save.ts 清洗即可换名成实装。
 */
export function settleCook<S extends { day: number }>(state: S, run: CookRun): S | (S & { cook: CookRecord }) {
  if (run.phase !== "done") return state;
  const record: CookRecord = {
    atDay: Math.floor(state.day),
    grade: cookGradeOf(run),
    placed: [...run.placed],
  };
  return { ...state, cook: record };
}

/** **今天**这一锅；「昨天做过、今天没做」返回 null（同 `beatOf` 的口径，挂不挂 state 由接入方定） */
export function cookOf(state: { day: number; cook?: CookRecord }): CookRecord | null {
  const c = state.cook ?? null;
  return c && c.atDay === state.day ? c : null;
}

// ─────────────────────────────────────────────────────────────
// MB108′ · P1431：把一锅四料挂到真实日循环（仍纯函数、仍不碰经济）
// ─────────────────────────────────────────────────────────────

/** 真实日循环里读得到的相位（与 `sim/state.ts` 的 Phase 同字面；这里不 import 产品模块） */
export type CookLoopPhase = "setup" | "prep" | "open" | "closing";

/** 只读 `state.flow` 里跟「今天出过碗没有」有关的字段；认不出的字段一概不读 */
export interface CookLoopFlow {
  readonly servedToday?: number;
  readonly serveBank?: number;
  readonly serveCooldown?: number;
  readonly serveInterval?: number;
}

/** 结构类型只要求 day / phase / flow（`GameState` 可直接传入，无需 cast） */
export interface CookLoopState {
  readonly day: number;
  readonly phase: CookLoopPhase;
  readonly flow?: CookLoopFlow;
}

/** 日循环里那一锅的记录：`CookRecord` 全部字段 + 错序次数（界面够用；仍只在内存，不进存档） */
export interface CookManualRecord extends CookRecord {
  readonly misses: number;
}

/**
 * 一天一锅的会话（纯内存，不写 GameState / 不进存档）。
 *   - `startedToday`：今天这锅是否已经开过（`open` 里第一回见到真实出过碗才置 true）
 *   - `run`：当前这锅；`done` 后保留到打烊再清掉；半锅在 phase 离开 open 时直接丢
 *   - `records`：今天已下齐的记录（0 或 1 条；新的一天从空数组开始）
 */
export interface CookManualSession {
  readonly day: number;
  readonly inOpen: boolean;
  readonly startedToday: boolean;
  readonly run: CookRun | null;
  readonly records: readonly CookManualRecord[];
}

function loopDay(day: number): number {
  return Number.isFinite(day) && day > 0 ? Math.floor(day) : 0;
}

function flowNum(v: number | undefined): number {
  return typeof v === "number" && Number.isFinite(v) ? v : 0;
}

/**
 * 今天灶上真的出过碗没有：`servedToday > 0` 或 `serveCooldown > 0`（两者都只在出碗后出现）。
 * `serveBank` 不参与：无客人时它每轮也会涨，不能证明灶上出过碗。
 */
function stoveHasServedToday(state: CookLoopState): boolean {
  return flowNum(state.flow?.servedToday) > 0 || flowNum(state.flow?.serveCooldown) > 0;
}

/** 空会话：day 归整；当天还没开过锅、没有记录 */
export function beginCookManualSession(day = 0): CookManualSession {
  return { day: loopDay(day), inOpen: false, startedToday: false, run: null, records: [] };
}

/**
 * 把会话对齐到当前这一帧的真实日循环（纯函数，不改入参，永远返回新对象）：
 *   - 日切（state.day 变了）→ 丢弃昨天的 run / records，从空会话开始；
 *   - 不在 open → 关锅：半锅直接作废（开始过但没下齐 → 不留记录）；`done` 的记录已在 records 里；
 *   - 在 open 且今天还没开过锅，且灶上真的出过碗（servedToday>0 / serveCooldown>0）→ 开今天这一锅；
 *   - 一天只开一锅：`done` / 半锅打烊之后不会因为再进 open 或出下一碗而重开。
 * 不读 / 不写任何经济字段。
 */
export function syncCookManual(session: CookManualSession, state: CookLoopState): CookManualSession {
  const day = loopDay(state.day);
  let s = session.day === day ? session : beginCookManualSession(day);

  if (state.phase !== "open") {
    if (s.run === null && !s.inOpen) return s;
    return { ...s, inOpen: false, run: null };
  }

  if (!s.inOpen) s = { ...s, inOpen: true };
  if (!s.startedToday && stoveHasServedToday(state)) {
    return { ...s, startedToday: true, run: beginCook() };
  }
  return s;
}

/** 开局便捷口：等价于 `syncCookManual(beginCookManualSession(state.day), state)` */
export function createCookManualSession(state: CookLoopState): CookManualSession {
  return syncCookManual(beginCookManualSession(state.day), state);
}

/** 下一味该下什么；已下齐 / 脏 step → null（视图层用，不改 run） */
export function cookNextMaterial(run: CookRun): CookMaterialId | null {
  if (run.phase !== "cooking" || run.step < 0 || run.step >= COOK_MATERIAL_ORDER.length) return null;
  return COOK_MATERIAL_ORDER[run.step] ?? null;
}

/** 从一锅生成当天记录；没下齐 → null（半锅不落账）。纯函数，`placed` 已复制。 */
export function recordCookRun(run: CookRun, atDay: number): CookManualRecord | null {
  if (run.phase !== "done") return null;
  return {
    atDay: loopDay(atDay),
    grade: cookGradeOf(run),
    placed: [...run.placed],
    misses: run.misses,
  };
}
