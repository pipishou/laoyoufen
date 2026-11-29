/**
 * 招牌（批 BI′）的模拟层：挂、读、结算。
 *
 * 三个出口：
 *   `signatureViews`        面板与钩子读「这一块能不能挂、为什么不能」
 *   `openSignature`         挂一块（扣钱、进 `state.signature`）
 *   `signatureDailyBowls` / `signatureDrawBonus`  结算：座位闸 +N 碗、到店率 +N
 *
 * **只在主店（现在这个区）生效**：`capacityOf` 与 `spawnChanceAt` 都只描述主店
 * 这一间 —— 分店有自己的一套（`sim/branches.ts` 按 `monthNetOfBranch` 算），不读这两个出口。
 * 所以「在别的区开分店」不会白拿招牌的客流，也不会替分店抬高上限。
 * 界面上必须有一句「只算本店这一间」，见 `SIGNATURE_SCOPE_WORDS`（批 BN′ / P560）。
 *
 * **6 / 7 / 8 是摊分不是边际**（批 BN′ / P559）：三块挂满合计 21 碗，
 * 那三个数是这 21 碗按档位摊下来的份额。所以 `signatureWords` 说单块时
 * 一定带着「（三块合计 21 碗）」，`signatureSummary` 说合计时一定说清「已挂 N 块」。
 */
import { SIGNATURE_BOWLS_TOTAL, SIGNATURES, signatureById, type SignatureDef } from "../data/signature";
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
 * 招牌一共带来多少碗的「多卖」（`extraBowls` 相加）。
 *
 * **这个数是说给人听的**（面板那一行「每天多卖约 N 碗」、钩子副行、段头抬头），
 * 它本身不进任何闸 —— 真正让它成真的是 `signatureTakeawayEvery`：
 * 招牌把「端走的人」从一成抬到更多，同一个座位一天才能多翻几轮。
 *
 * 前两版都错在「让这个数直接改产能」：
 * 第一版 `state.capacity += extraBowls`（终局总闸 860，根本没人撞）、
 * 第二版加到 `capacityOf().seats`（那个数只给玩家看，出碗路径读的是
 * `state.venue.seats - eatingNow`）—— 两次**四种子营收都逐位不动**，
 * 第一版还让期末现金凭空涨 ¥312k（钱只是从置办挪到招牌上）。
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
 * 成功时只做一件事：`state.signature` 追加 id。
 * 到店率从明天起按 `signatureDrawBonus` 抬、打包客密度按 `signatureTakeawayEvery` 抬 ——
 * **两个都是「读的时候算」，不在挂的这一刻写进任何字段**。
 *
 * 第一版把 `extraBowls` 直接加进 `state.capacity`（`+= extraBowls`），那是错的：
 * ① 那道闸（总闸 / 案台）在终局根本没人撞，加进去一碗都不多卖；
 * ② 写进字段就意味着「读档 / 撤招牌 / 重算」都要记得回滚，多一处能忘的地方。
 * 现在两个出口都是纯函数（看 `signatureDrawBonus` / `signatureTakeawayEvery`），
 * 挂与不挂只差 `state.signature` 一个数组。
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
  return { ok: true, line: `「${def.name}」挂到门口了：${def.pitch}` };
}

/**
 * 招牌抬起来的「端走」密度（批 BI′ 真正的把戏）。
 *
 * 南宁街边老友粉一直有一半生意是端走的，碗端走就不占座位。
 * 第 9 段本来就有打包客（`isUnlocked(state,"takeaway")`、`id % 10 === 0`，即一成），
 * 招牌把这个比例抬高：挂得越多，端走的人越多，同一批座位一天能多翻几轮。
 *
 * **没挂招牌时原样返回 10** ⇒ 老档与四个种子在挂招牌之前逐位不变。
 */
const TAKEAWAY_EVERY_BASE = 10;
const TAKEAWAY_EVERY_STEP = 2;
const TAKEAWAY_EVERY_FLOOR = 4;

export function signatureTakeawayEvery(state: GameState): number {
  const n = openedSignatures(state).length;
  return Math.max(TAKEAWAY_EVERY_FLOOR, TAKEAWAY_EVERY_BASE - TAKEAWAY_EVERY_STEP * n);
}

/** 招牌带来的「不占座位的客人」占比（0 = 没挂招牌时不变，仍是基础的 1/10） */
export function signatureTakeawayShare(state: GameState): number {
  return 1 / signatureTakeawayEvery(state);
}

/**
 * 招牌那一行的说法（面板与钩子共用，别再各写一遍）。
 *
 * 批 BN′（P559）：括号里那句**不能省**。三个 `extraBowls` 是三块合计
 * `SIGNATURE_BOWLS_TOTAL` 碗的摊分，单独报一个「多卖 6 碗」会被读成
 * 「再挂第二块又能多 7 碗」。
 */
export function signatureWords(def: SignatureDef): string {
  return `摊分约 ${def.extraBowls} 碗（三块合计 ${SIGNATURE_BOWLS_TOTAL} 碗） · 进店多 ${Math.round(
    def.drawBonus * 100,
  )}% · 管一辈子`;
}

/**
 * 只算本店这一间（批 BN′ / P560）。
 *
 * 机制上 `signatureTakeawayEvery` 读的是主店 `venue.seats`、`signatureDrawMult` 也只在
 * `spawnChanceAt` 里；分店走 `runBranchDay` 那一套，一块招牌也不认。
 * 这句话是给玩家看的：分店第 8–11 段就解锁，那时不能让人以为挂一块全城受益。
 */
export const SIGNATURE_SCOPE_WORDS = "只算本店这一间，分店另算（分店的账在街面那边算）";

/**
 * 段头那句抬头（面板段头用）。
 *
 * 批 BN′（P559）改口径：**每一档都说清「合计」这件事**——
 * 一块都没挂时先给三块的总量（21 碗），挂上一两块时说「已挂 N 块 · 合计多卖约 M 碗」
 * 再补一句「三块挂满约 21 碗」，挂满就只说合计。
 * 不再罗列已经挂了哪几块：名字就写在下面每一行里，段头重复一遍只会把口径挤掉。
 */
export function signatureSummary(state: GameState): string {
  const opened = openedSignatures(state);
  if (opened.length === 0) return `一块都没挂 · ${SIGNATURES.length} 块可选 · 三块合计约 ${SIGNATURE_BOWLS_TOTAL} 碗`;
  const sum = signatureDailyBowls(state);
  if (opened.length >= SIGNATURES.length) return `已挂 ${opened.length} 块 · 合计多卖约 ${sum} 碗`;
  return `已挂 ${opened.length} 块 · 合计多卖约 ${sum} 碗 · 三块挂满约 ${SIGNATURE_BOWLS_TOTAL} 碗`;
}
