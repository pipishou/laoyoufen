/**
 * 招牌（批 BI′）的模拟层：挂、读、结算。
 *
 * 三个出口：
 *   `signatureViews`        面板与钩子读「这一块能不能挂、为什么不能」
 *   `openSignature`         挂一块（扣钱、进 state.signature、把日上限兜底闸抬高）
 *   `signatureDailyBowls` / `signatureDrawBonus`  结算：日上限 +N 碗、到店率 +N
 *
 * **只在主店（现在这个区）生效**：`state.capacity` 与 `spawnChanceAt` 都只描述主店
 * 这一间 —— 分店有自己的一套（`sim/branches.ts` 按 `monthNetOfBranch` 算），不读这两个出口。
 * 所以「在别的区开分店」不会白拿招牌的客流，也不会替分店抬高上限。
 */
import { SIGNATURES, signatureById, type SignatureDef } from "../data/signature";
import type { GameState } from "./state";

export interface SignatureView {
  def: SignatureDef;
  /** 已经挂在门口了 */
  opened: boolean;
  /** 段位够 */
  gradeOk: boolean;
  /** 钱够 */
  affordable: boolean;
  /** 现在点得动（段位够 + 没挂过 + 钱够） */
  canOpen: boolean;
  /** 开不了的原因；开得了就是 undefined */
  reason?: string;
}

export function hasSignature(state: GameState, id: string): boolean {
  return (state.signature ?? []).includes(id);
}

/** 已经挂上的招牌（按表里的顺序，不是挂的先后） */
export function openedSignatures(state: GameState): SignatureDef[] {
  const has = new Set(state.signature ?? []);
  return SIGNATURES.filter((d) => has.has(d.id));
}

/**
 * 招牌一共带来多少碗的日上限（`extraBowls` 相加）。
 *
 * 这个数在**挂的那一刻**已经加进 `state.capacity` 了（见 `openSignature`），
 * 所以它只用来「说」——面板上的「每天多卖约 N 碗」、钩子副行、测试判据都读它。
 * 不要拿它再往 `capacityOf` 里加一次，那会双算。
 */
export function signatureDailyBowls(state: GameState): number {
  let sum = 0;
  for (const def of openedSignatures(state)) sum += def.extraBowls;
  return sum;
}

/** 招牌带来的到店率增量（`drawBonus` 相加，0.03 = +3%）；`sim/customer.ts` 读它 */
export function signatureDrawBonus(state: GameState): number {
  let sum = 0;
  for (const def of openedSignatures(state)) sum += def.drawBonus;
  return sum;
}

/** 到店率乘数：没挂招牌时**恰好是 1**（老档逐位不变） */
export function signatureDrawMult(state: GameState): number {
  return 1 + signatureDrawBonus(state);
}

export function signatureViews(state: GameState): SignatureView[] {
  const grade = state.gradeLevel ?? 0;
  return SIGNATURES.map((def) => {
    const opened = hasSignature(state, def.id);
    const gradeOk = grade >= def.minGrade;
    const affordable = Math.round(state.cash) >= def.openCostYuan;
    let reason: string | undefined;
    if (opened) reason = "已挂上";
    else if (!gradeOk) reason = `第 ${def.minGrade} 段才做（现在第 ${grade} 段）`;
    else if (!affordable) reason = `还差 ¥${Math.ceil(def.openCostYuan - state.cash).toLocaleString("zh-CN")}`;
    return { def, opened, gradeOk, affordable, canOpen: !opened && gradeOk && affordable, reason };
  });
}

export interface SignatureResult {
  ok: boolean;
  reason?: string;
  line?: string;
}

/**
 * 挂一块招牌：段位不够 / 已经挂过 / 钱不够都拒绝，且**一分不扣**。
 *
 * 成功时两件事同时发生：
 *   1. `state.signature` 追加 id —— 到店率从明天起按 `signatureDrawBonus` 抬；
 *   2. `state.capacity += extraBowls` —— 日上限兜底闸跟着抬，否则「多卖 N 碗」是句空话
 *      （来的人多了，闸没抬就只会多走几个人）。
 */
export function openSignature(state: GameState, id: string): SignatureResult {
  const def = signatureById(id);
  if (!def) return { ok: false, reason: "店里没有这块招牌" };
  if (hasSignature(state, def.id)) return { ok: false, reason: `「${def.name}」已经挂上了` };
  const grade = state.gradeLevel ?? 0;
  if (grade < def.minGrade) {
    return { ok: false, reason: `要评到第 ${def.minGrade} 段才准挂这块招牌（现在第 ${grade} 段）` };
  }
  if (state.cash < def.openCostYuan) {
    return { ok: false, reason: `还差 ¥${Math.ceil(def.openCostYuan - state.cash).toLocaleString("zh-CN")}` };
  }
  state.cash -= def.openCostYuan;
  state.signature = [...(state.signature ?? []), def.id];
  state.capacity += def.extraBowls;
  return { ok: true, line: `「${def.name}」挂到门口了：${def.pitch}` };
}

/** 招牌那一行的说法（面板与钩子共用，别再各写一遍） */
export function signatureWords(def: SignatureDef): string {
  return `每天多卖约 ${def.extraBowls} 碗 · 进店多 ${Math.round(def.drawBonus * 100)}% · 管一辈子`;
}

/** 门路位那种「N / M」式的抬头（面板段头用） */
export function signatureSummary(state: GameState): string {
  const opened = openedSignatures(state);
  if (opened.length === 0) return `一块都没挂 · ${SIGNATURES.length} 块可选`;
  return `${opened.map((d) => d.name).join("、")} · 每天多卖约 ${signatureDailyBowls(state)} 碗`;
}
