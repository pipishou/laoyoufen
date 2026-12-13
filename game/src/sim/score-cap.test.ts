import { describe, expect, it } from "vitest";
import { createInitialState, type GameState } from "./state";
import { openForBusiness } from "./setup";
import { priceTolerance, scoreRecipe } from "./score";
import { addDish, menuStoreScore } from "./menu";
import { spawnChanceAt } from "./customer";
import { STORE_SCORE_CAP, TASTE_FACTOR_CAP, TOLERANCE_TASTE_CAP } from "../data/score-table";

/**
 * P1060「味道越顶 8 分漏进经济」的回归锁（批 MB36′ · 决策卡 D 档）
 *
 * 病：味道能算到 108（汤 100 + 粉 100 + 熟手 +2 + 手艺点 +6），
 * 下游六条通道（门店分、来访系数、容忍价、两条钱包上限、比价护盾）都当 0–100 用、一条都没夹。
 *
 * 这批只夹**出口**：`scoreRecipe` 的门店分、`menuStoreScore`、`priceTolerance`、`tasteFactor`。
 * 四种子逐位不变是这一批的硬判据（替身味道最高 78，摸不到 100 以上）——
 * 所以这些用例全部是**构造态**（`lockedTaste` 钉死味道），一根毛都不靠替身跑出来。
 */
function fresh(): GameState {
  const s = createInitialState("cap-player", 11);
  expect(openForBusiness(s, "alley", "测试老友粉").ok).toBe(true);
  return s;
}

/** 造一碗「味道已知」的粉：不走配方，直接把火候钉死（`lockedTotal` 是既有机制） */
function dishAt(total: number) {
  const s = fresh();
  s.menu[0]!.lockedTaste = total;
  return s;
}

describe("P1060 夹顶（出口函数各夹一次）", () => {
  it("① 门店分封顶：味道 100 / 108 / 130 三态的门店分逐位相等且不越 100", () => {
    const item = fresh().menu[0]!;
    const at = (t: number) => scoreRecipe(item.recipe, item.price, "flat", { lockedTotal: t }).storeScore;
    const s100 = at(100);
    const s108 = at(108);
    const s130 = at(130);
    expect(s100).toBeLessThanOrEqual(STORE_SCORE_CAP);
    // 三个数必须**完全相同**：只要不等，就是「喂进去的味道没夹」或「加权和没夹」
    expect(s108).toBe(s100);
    expect(s130).toBe(s100);
    // 顶以下仍按原样算（不许把整段都压平）
    const s78 = at(78);
    expect(s78).toBeLessThan(s100);
    expect(Number.isFinite(s78)).toBe(true);
  });

  it("② 容忍价有顶：108 / 130 / 999 都退回 1.25，与味道 100 逐位相同", () => {
    expect(priceTolerance(100)).toBe(1.25);
    expect(priceTolerance(108)).toBe(priceTolerance(100));
    expect(priceTolerance(130)).toBe(priceTolerance(100));
    expect(priceTolerance(999)).toBe(priceTolerance(TOLERANCE_TASTE_CAP));
    // 顶以下仍按原公式走（不许把下限也一起夹死）
    expect(priceTolerance(55)).toBe(1);
    expect(priceTolerance(0)).toBe(1);
    expect(priceTolerance(91)).toBeCloseTo(1 + 36 / 180, 10);
  });

  it("③ 来访系数有顶：味道 100 与 108 两态 spawnChanceAt 逐位相等，78 必须真的不等", () => {
    const a = dishAt(100);
    const b = dishAt(108);
    const c = dishAt(78);
    // 先自证「这个比较是有效的」：换成 78 必须真的不相等（否则整条判据是空转）
    expect(spawnChanceAt(c, 1)).not.toBeCloseTo(spawnChanceAt(a, 1), 6);
    expect(spawnChanceAt(b, 1)).toBeCloseTo(spawnChanceAt(a, 1), 12);
    // 1.3 是注释写死的上限（0.7 / 1.0 / 1.3 对应味道 0 / 50 / 100）
    expect(TASTE_FACTOR_CAP).toBe(1.3);
  });

  it("④ 夹的是出口不是总分：total 仍能越过 100（玩家看得见手艺加成）", () => {
    const item = fresh().menu[0]!;
    const sc = scoreRecipe(item.recipe, item.price, "flat", { lockedTotal: 108 });
    expect(sc.total).toBe(108);
    // 门店分被夹住、总分不被夹 —— 两件事不许混成一件
    expect(sc.storeScore).toBeLessThanOrEqual(STORE_SCORE_CAP);
  });

  it("⑤ 菜单聚合分同样有顶：108 与 100 两态相等，款数奖励不许把门面分推过 100", () => {
    const at = (t: number, dishes: number) => {
      const s = dishAt(t);
      // 菜单格数由段位开（1 段 1 款），这里直接给到顶 —— 这条测的是封顶，不是菜单容量
      s.gradeLevel = 10;
      for (let i = 1; i < dishes; i += 1) addDish(s);
      for (const item of s.menu) item.lockedTaste = t;
      return menuStoreScore(s);
    };
    for (const n of [1, 2, 3]) {
      const one = at(100, n);
      const over = at(108, n);
      expect(over).toBeCloseTo(one, 12);
      expect(one).toBeLessThanOrEqual(STORE_SCORE_CAP);
    }
    // 款数奖励仍然在工作（不然这条就成了「把聚合也压平」）
    expect(at(100, 2)).toBeGreaterThan(at(100, 1));
  });
});
