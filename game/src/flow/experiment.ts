/**
 * 批 MB85′（方案 A · 批 5/5）· 三臂实验（成稿表 3-2）。
 *
 * | 组 | 每天最多可主动做的决定 |
 * | A  | 必做 3 下，没有可选（添一把火关闭，总 = 3） |
 * | B  | 必做 3 下 + 可选最多 2 下（默认，总 ≤ 5） |
 * | C  | 必做 3 下 + 可选最多 3 下（端碗 / 招呼 / 热卖全开，总 ≤ 6） |
 *
 * 分组只落本地：`laoyou.ai.arm`（首次进入定死，之后不漂）、
 * 埋点只落本地 `laoyou.ai.experiment`。晋级规则见成稿表 3-2，
 * 数据（D3 回来率、秒选率、改选率、日营收波动…）**待试玩补，不在代码里编数**。
 */
export type ExperimentArm = "A" | "B" | "C";
export const ARM_KEY = "laoyou.ai.arm";
export const EXPERIMENT_KEY = "laoyou.ai.experiment";

/** 每臂每天「可选」次数上限（＝添一把火的上限；必做 3 下不在这里）。 */
export const ARM_FIRE_MAX: Record<ExperimentArm, number> = { A: 0, B: 2, C: 3 };

export function isArm(v: unknown): v is ExperimentArm {
  return v === "A" || v === "B" || v === "C";
}

export function armFireMax(arm: ExperimentArm): number {
  return ARM_FIRE_MAX[arm];
}

/** FNV-1a 32 位；与 template/narrative 同一个散列，纯函数、无随机源。 */
export function fnv32(s: string): number {
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i += 1) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 0x01000193) >>> 0;
  }
  return h >>> 0;
}

/** 无覆盖时的确定性分组：同一 seed 永远同组；不同 seed 均摊在 A / B / C。 */
export function assignArm(seed: string): ExperimentArm {
  const m = fnv32(String(seed ?? "")).valueOf() % 3;
  return m === 0 ? "A" : m === 1 ? "B" : "C";
}

/** 只取本地日期（YYYY-MM-DD）：分组用「日期 + 设备」，不依赖时区以外的任何东西。 */
export function dateKey(now: number = Date.now()): string {
  const d = new Date(now);
  const mm = String(d.getMonth() + 1).padStart(2, "0");
  const dd = String(d.getDate()).padStart(2, "0");
  return `${d.getFullYear()}-${mm}-${dd}`;
}

/**
 * 决定这一臂：
 * 1) URL `?arm=A|B|C` → 覆盖并写入 `laoyou.ai.arm`（探针 / 手动切组）；
 * 2) 本地 `laoyou.ai.arm` 有效 → 沿用（首次进入定死，不再随日期漂）；
 * 3) 都没有 → 用「日期 + 设备 seed」哈希分到 A/B/C 之一，并写入本地。
 */
export function resolveArm(
  storage: Pick<Storage, "getItem" | "setItem"> | null | undefined,
  search: string,
  seed: string,
  now: number = Date.now(),
): ExperimentArm {
  const forced = new URLSearchParams(search).get("arm");
  let saved: string | null = null;
  try {
    saved = storage?.getItem(ARM_KEY) ?? null;
  } catch {
    saved = null;
  }
  let arm: ExperimentArm;
  if (isArm(forced)) arm = forced;
  else if (isArm(saved)) arm = saved;
  else arm = assignArm(`${dateKey(now)}|${seed ?? ""}`);
  try {
    if (storage && saved !== arm) storage.setItem(ARM_KEY, arm);
  } catch {
    /* 写不进去也只留在本次页面 */
  }
  return arm;
}

export interface ExperimentEntry {
  t: number;
  arm: ExperimentArm;
  event: string;
  [k: string]: unknown;
}

/** 本地埋点（可选上报，不上外部）：只保留最近 200 条，写不进去就算了。 */
export function logExperiment(
  storage: Pick<Storage, "getItem" | "setItem"> | null | undefined,
  arm: ExperimentArm,
  event: string,
  data: Record<string, unknown> = {},
): void {
  if (!storage) return;
  try {
    const raw = storage.getItem(EXPERIMENT_KEY);
    const prev = raw ? (JSON.parse(raw) as unknown) : [];
    const list: ExperimentEntry[] = Array.isArray(prev) ? (prev as ExperimentEntry[]) : [];
    list.push({ t: Date.now(), arm, event, ...data });
    storage.setItem(EXPERIMENT_KEY, JSON.stringify(list.slice(-200)));
  } catch {
    /* 埋点不能影响玩法 */
  }
}

/** 读回本地埋点（探针 / 测试用）。 */
export function readExperiment(storage: Pick<Storage, "getItem"> | null | undefined): ExperimentEntry[] {
  try {
    const raw = storage?.getItem(EXPERIMENT_KEY);
    const prev = raw ? (JSON.parse(raw) as unknown) : [];
    return Array.isArray(prev) ? (prev as ExperimentEntry[]) : [];
  } catch {
    return [];
  }
}
