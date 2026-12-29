/**
 * MB104 · 四料手操的最小纯函数状态机 —— **仅纯函数原型：未接 UI / 经济 / 日循环**。
 *
 * 为什么只到这一层：
 *   runs/W0-mb103/gap-map.md 的 P1431 查明真工程日循环里没有「四料手操」的阶段 / 状态 / 动作
 *   （`sim/state.ts` 的 Phase 只有 setup/prep/open/closing），`ui/hud.ts` 的四步工序只是
 *   `flow.serveCooldown` 派生的只读进度 + 手机端 toast 讲解。本批按「不造假按钮」红线，
 *   只把可复用的范式先落成一份**没有任何 import 方**的纯函数（默认不接日循环，四种子逐位不变）。
 *
 * 范式照抄 `sim/beat.ts`（三拍做粉）：
 *   - 一锅分四拍，必须按标准顺序下四料；错一拍 = 这一拍**失败**（不落下、记一次 `miss`），
 *     补对下一拍仍可继续，最后 `cookGradeOf` 按错序次数给档（不走任何数值表，原型里不编数）。
 *   - `CookRun` 只在内存里，不进存档（中途退出 = 这锅倒了）；
 *   - 落档只落 `CookRecord`（四料顺序 + 档位，不落逐帧读数）；
 *   - `settleCook()` 是唯一写 state 的口，**永远返回新对象、绝不改入参**；没做完（phase !== "done"）
 *     原样退回 state（同 `settleBeat` 的半锅不落账）。
 *
 * 四料与顺序的依据：
 *   - `data/ingredients.ts:55`「老友粉的主料固定是酸笋 + 蒜 + 豆豉 + 辣椒酱（地方标准 DB4501/T 0046—2024 §3.1）」
 *   - `data/ingredients.ts:61-64` 四个主料 id：`soup.sourbamboo` / `soup.douchi` / `soup.garlic` / `soup.chili`
 *   - `data/soupbase.ts:58`「热油先下酸笋、豆豉、蒜末与辣椒，爆到呛鼻」→ 顺序取酸笋 → 豆豉 → 蒜米 → 辣椒酱。
 *
 * 这个文件**不做**什么（防止被误当成玩法已接）：
 *   - 不改任何现有 sim 文件、不往 GameState 写字段、不动 scoreRecipe / 满意度 / 营收；
 *   - 不含任何数值（扣分表 / 分钟数 / 价格）—— 那些是立项后要校准的，原型里一个数都不编；
 *   - 不导出到 main.ts / hud.ts / state.ts；grep 全仓应当只有本文件、其单测与 MB104 文档提到它。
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
