/**
 * 批 MB85′（方案 A · 批 5/5）· 新手默认三件（成稿表 3-1 / 6-1）。
 *
 * 默认路径只留三件，少做一根滑杆：
 * 1. 调味道：点「跟教练调」一键把综合分拨到 70+（复用 guide.ts 的 bestSlider，只动默认可调的滑杆，不改 sim 数值表）；
 * 2. 定价：默认价 ¥10（sim 的 DEFAULT_PRICE 不改；这里只把新手首日的编辑缓冲设到 10，并写回菜单）；
 * 3. 浇头：酸笋 + 豆豉两样自动备齐。
 *
 * 都是纯函数：改的是传入的 state（和 sim 的滑杆动作同一套写法：改 recipe → syncEditing）。
 */
import { bestSlider } from "../ui/guide";
import { syncEditing } from "../sim/menu";
import { scoreOf } from "../sim/dish";
import type { GameState } from "../sim/state";

export const NEWBIE_PRICE = 10;
export const NEWBIE_TOPPINGS = ["top.sourbamboo", "top.douchi"] as const;
export const NEWBIE_SCORE_GOAL = 70;
/** 老引导记录键（旧主线引导进度）：有记录的老玩家不算「新手首日」。 */
export const GUIDE_RECORD_KEY = "laoyou.guide.v2";

/**
 * 新手首日判定：没日循环存档、没老引导记录、day===1、且已选过铺面（不是 setup 屏）。
 * 老档（哪怕 day 回到 1 的坏档，带引导记录）一律不动 —— 不替老玩家改配方、不改价。
 */
export function isNewbieDay(storage: Pick<Storage, "getItem">, state: GameState, dailyKey: string): boolean {
  return (
    !storage.getItem(dailyKey) &&
    !storage.getItem(GUIDE_RECORD_KEY) &&
    state.day === 1 &&
    state.phase !== "setup"
  );
}

/** 默认价 + 酸笋 + 豆豉：写进编辑缓冲并落笔到当前款菜单。返回是否有改动。 */
export function applyNewbieDefaults(state: GameState): boolean {
  let changed = false;
  if (state.price !== NEWBIE_PRICE) {
    state.price = NEWBIE_PRICE;
    changed = true;
  }
  for (const id of NEWBIE_TOPPINGS) {
    if (!state.recipe.toppings.includes(id)) {
      state.recipe.toppings.push(id);
      changed = true;
    }
  }
  if (changed) syncEditing(state);
  return changed;
}

export interface CoachTune {
  before: number;
  after: number;
  label: string;
  value: number;
  changed: boolean;
}

/** 已经到 70 就不用再调了（再调只会多花钱不涨分）。 */
function currentTotal(state: GameState): number {
  return Math.round(scoreOf(state).total);
}

/**
 * 「跟教练调」一键：按 bestSlider 贪心拨，拨到综合分 ≥ 70 就停。
 * 只拨 bestSlider 给的那一根（默认「调味」子页优先，三根没增益才退回全量）。
 */
export function coachTune(state: GameState): CoachTune {
  const before = currentTotal(state);
  if (before >= NEWBIE_SCORE_GOAL) {
    return { before, after: before, label: "", value: 0, changed: false };
  }
  let label = "";
  let value = 0;
  let changed = false;
  for (let guard = 0; guard < 12; guard += 1) {
    const pick = bestSlider(state);
    if (!pick) break;
    const now = currentTotal(state);
    if (pick.after <= now) break;
    if (pick.group === "soup") {
      const arr = [...state.recipe.soup] as unknown as number[];
      arr[pick.index] = pick.value;
      state.recipe.soup = arr as unknown as GameState["recipe"]["soup"];
    } else {
      const arr = [...state.recipe.noodle] as unknown as number[];
      arr[pick.index] = pick.value;
      state.recipe.noodle = arr as unknown as GameState["recipe"]["noodle"];
    }
    label = pick.label;
    value = pick.value;
    changed = true;
    syncEditing(state);
    if (currentTotal(state) >= NEWBIE_SCORE_GOAL) break;
  }
  return { before, after: currentTotal(state), label, value, changed };
}

const esc = (s: string): string =>
  s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

/**
 * 晨报上的「默认三件」说明卡（DOM 上 `[data-flow-defaults]`，三行各写当前值）。
 * 纯函数返回 HTML 字符串，便于单测；不写任何 `<input type="range">`。
 */
export function defaultsCardHtml(state: GameState): string {
  const sc = currentTotal(state);
  const ready = sc >= NEWBIE_SCORE_GOAL;
  const priceLine = state.price === NEWBIE_PRICE ? `售价 ¥${state.price} · 默认价，先不用改` : `售价 ¥${state.price}`;
  const have = NEWBIE_TOPPINGS.filter((id) => state.recipe.toppings.includes(id));
  const topsLine = have.length === NEWBIE_TOPPINGS.length ? "酸笋 + 豆豉，两样都备好了" : `已备 ${have.length} 样（酸笋、豆豉）`;
  return `<section class="daily-defaults" data-flow-defaults aria-label="开张就三件事" data-flow-score="${sc}">
        <p class="daily-defaults-title">开张就三件事</p>
        <div class="daily-default-row">
          <span class="daily-default-k">调味道</span>
          <span class="daily-default-v" data-flow-default="taste">味道 ${sc} 分${ready ? " · 够 70 了" : ` · 还差 ${NEWBIE_SCORE_GOAL - sc} 分`}</span>
          <span class="daily-default-link${ready ? " is-done" : ""}" role="link" tabindex="0" data-flow-coach data-act="flow-coach">${ready ? "已调好 ✓" : "跟教练调"}</span>
        </div>
        <div class="daily-default-row">
          <span class="daily-default-k">定价</span>
          <span class="daily-default-v" data-flow-default="price">${esc(priceLine)}</span>
        </div>
        <div class="daily-default-row">
          <span class="daily-default-k">浇头</span>
          <span class="daily-default-v" data-flow-default="toppings">${esc(topsLine)}</span>
        </div>
      </section>`;
}
