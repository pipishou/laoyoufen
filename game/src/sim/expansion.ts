import { EXPANSION_BY_ID, EXPANSION_ORDER, type ExpansionDef } from "../data/expansion";
import type { GameState } from "./state";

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

/** 这一档卡在段位上吗（钱够但段位不够）；够或不卡返回 null */
export function expansionLockReason(state: GameState): string | null {
  const def = nextExpansion(state);
  if (!def) return null;
  const grade = state.gradeLevel ?? 0;
  if (grade >= def.minGrade) return null;
  return `要评到第 ${def.minGrade} 段才准动这个（现在第 ${grade} 段）`;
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
