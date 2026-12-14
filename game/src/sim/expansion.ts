import { EXPANSION_BY_ID, EXPANSION_ORDER, type ExpansionDef } from "../data/expansion";
import type { GameState } from "./state";
import { capacityGain } from "./bottleneck";
import { marginPerBowl, paybackWords } from "./today";

export interface ExpandResult {
  ok: boolean;
  reason?: string;
}

export function expansionLevel(state: GameState): number {
  return state.venue.expansion ?? 0;
}

/** 下一档扩建；已到顶返回 null */
export function nextExpansion(state: GameState): ExpansionDef | null {
  const id = EXPANSION_ORDER[expansionLevel(state)];
  if (!id) return null;
  return EXPANSION_BY_ID.get(id) ?? null;
}

/** 下一档价格；已到顶返回 Infinity */
export function expansionNextCost(state: GameState): number {
  return nextExpansion(state)?.costYuan ?? Infinity;
}

/**
 * 这一档扩建在**今天这个局面**里能多卖几碗、约几天回本（P2 实测，S2 缺陷的出口）。
 *
 * 为什么需要它：店铺页的扩建行只写「座位 +2 · 日上限 +60」「¥12,000」——
 * 三个数都在，可没有一个是「值不值」。同一页的「塑料矮凳 ¥150」却写着
 * 「多坐一位，一天多卖约 16 碗，约 3 天回本」：小额给判据、大额不给，
 * 而 P2 的同状态 A/B 里恰恰是这笔 ¥12,000 最值（月均营收 +61.7%）。
 *
 * 口径**不许另抄**：碗数走 `capacityGain(state).seat(seats)`（与家当、钩子同一条闸门链），
 * 回本句走 `today.ts` 的 `paybackWords`（同一个「按今天这碗算」的区间口径）。
 * 本函数只读数，不改任何数值 —— 不碰四种子。
 */
export function expansionPayback(
  state: GameState,
  def: ExpansionDef,
): { bowls: number; cost: number; words: string } {
  const bowls = capacityGain(state).seat(def.seats);
  const words =
    bowls <= 0
      ? "抬了也卖不动（卡的不在店里）"
      : paybackWords(def.costYuan, bowls, marginPerBowl(state));
  return { bowls, cost: def.costYuan, words };
}

/**
 * 免段位的那些扩建档（`minGrade === 0`）。
 *
 * 批 NA′（解 P722）：批 P648 的决策地图量出来的事 —— **第二条产能通道早就在，是「买」不是「等」**：
 * `hall`（¥12,000 / +2 座）与 `kitchen`（¥35,000 / +2 座 +1 灶）两档 `minGrade` 都是 0，
 * 开局现金 ¥30,000 就够第一档。可是界面上「需第 N 段」那枚标签只在有门槛时才出现，
 * 两档免段位的行反而**什么都没写** —— 玩家读成「一样要看段位」。
 *
 * 开罗的做法在这里（取证 `storeequip.txt`）：柜台位 4-Spot 免费 / 6-Spot ¥700 / 8-Spot ¥1,750 /
 * 12-Spot ¥7,800，**只看钱、不看排名**。所以这里把「免段位」这条事实变成一个能查的出口，
 * 界面与打烊单都从它取，别在三个地方各写一遍。
 */
export function gradeFreeExpansions(): ExpansionDef[] {
  return EXPANSION_ORDER.map((id) => EXPANSION_BY_ID.get(id))
    .filter((def): def is ExpansionDef => !!def && def.minGrade === 0);
}

/**
 * 下一档「不用段位、只要钱」的扩建；已经买完两档或已到顶返回 null。
 *
 * 打烊单只在**这个出口非 null** 时才提扩建 —— 后巷（第 3 段）与二楼（第 6 段）要段位，
 * 玩家段位不够时点名它们只会变成空话。
 */
export function nextGradeFreeExpansion(state: GameState): ExpansionDef | null {
  const def = nextExpansion(state);
  if (!def) return null;
  return def.minGrade === 0 ? def : null;
}

/**
 * 下一档「现在就能买」的扩建：不管要不要段位，只要**段位已经够**就算。
 *
 * 批 OA′（解 P723）：批 NA′ 的打烊单只认免段位那两档，于是玩家买到第 2 档之后
 * 提示就消失了 —— 后巷（第 3 段）与二楼（第 6 段）在段位够了以后仍然没人提，
 * 读起来像「扩建到此为止」。这里把判据从「minGrade === 0」放宽成
 * 「grade >= minGrade」：门槛是可以查的，不是不能说的。
 */
export function nextBuyableExpansion(state: GameState): ExpansionDef | null {
  const def = nextExpansion(state);
  if (!def) return null;
  const grade = state.gradeLevel ?? 0;
  return grade >= def.minGrade ? def : null;
}

/**
 * 从当前这一档攒到第 `stepIndex` 档要多少钱（含中间每一档）。
 *
 * 批 OA′（解 P726）：阶梯页第 3、4 步原来只写「先买上面那一步」，
 * 玩家想知道「要攒多久」却只看到一个价钱。累计口径比单档价钱更接近这个问题，
 * 也更诚实（第 4 步不是 ¥110,000，是 ¥205,000）。
 */
export function expansionCostTo(state: GameState, stepIndex: number): number {
  const from = expansionLevel(state);
  let sum = 0;
  for (let i = from; i <= stepIndex; i += 1) {
    const id = EXPANSION_ORDER[i];
    const def = id ? EXPANSION_BY_ID.get(id) : null;
    if (!def) break;
    sum += def.costYuan;
  }
  return sum;
}

/**
 * 这一档卡在段位上吗（钱够但段位不够）；够或不卡返回 null。
 *
 * 批 OA′（解 P725）：原来写「要评到第 N 段才准动这个」，与免段位那行的
 * 「不用段位」两种语气混排；现在四档统一成肯定式 ——「第 N 段解锁」。
 */
export function expansionLockReason(state: GameState): string | null {
  const def = nextExpansion(state);
  if (!def) return null;
  const grade = state.gradeLevel ?? 0;
  if (grade >= def.minGrade) return null;
  return `第 ${def.minGrade} 段解锁（现在第 ${grade} 段）`;
}

/**
 * 买下一档扩建：钱不够/段位不够都拒绝且不扣钱；买成功后座位/灶位/日上限当场生效。
 * 必须按 EXPANSION_ORDER 顺序买（隔墙 → 后厨 → 后巷 → 二楼），跳档会被拒绝。
 */
export function buyExpansion(state: GameState): ExpandResult {
  const def = nextExpansion(state);
  if (!def) return { ok: false, reason: "已经扩到顶了" };
  const locked = expansionLockReason(state);
  if (locked) return { ok: false, reason: locked };
  if (state.cash < def.costYuan) {
    return { ok: false, reason: `还差 ¥${Math.ceil(def.costYuan - state.cash).toLocaleString("zh-CN")}` };
  }
  state.cash -= def.costYuan;
  state.venue.expansion = expansionLevel(state) + 1;
  state.venue.seats += def.seats;
  state.venue.stoves += def.stoves;
  state.capacity += def.capacity;
  return { ok: true };
}
