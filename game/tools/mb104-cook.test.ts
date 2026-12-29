// MB104 · 四料手操纯函数原型的单测（runs/W0-mb104/cook-feasibility.md 的证据之一）。
// 只测 game/src/sim/cookManual.ts 自己：默认不接 UI / 经济 / 日循环，四种子（probe:standin）不受影响。
// 注意：本批不跑 build / commit / deploy；这支单测是纯函数层唯一的放行口径。
import { describe, expect, it } from "vitest";
import { SOUP_MATERIALS } from "../src/data/ingredients";
import {
  COOK_MATERIAL_ORDER,
  addMaterial,
  beginCook,
  cleanCook,
  cookGradeOf,
  cookOf,
  cookVerdictText,
  isCookMaterial,
  settleCook,
  type CookRecord,
  type CookRun,
} from "../src/sim/cookManual";

/** 从当前这一拍起，按正确顺序把剩下的料下完（错序那一拍不算落下，step 停在哪就从哪接着下） */
function cookByOrder(run: CookRun = beginCook()): CookRun {
  let r = run;
  for (const id of COOK_MATERIAL_ORDER.slice(run.step)) r = addMaterial(r, id);
  return r;
}

const freshState = () => ({ day: 3, cash: 120, reputation: 2.5 });
type CookState = { day: number; cash: number; reputation: number; cook?: CookRecord };

describe("MB104 四料手操纯函数原型（仅原型，未接 UI/经济）", () => {
  it("正确步骤成功：酸笋→豆豉→蒜米→辣椒酱，四拍齐 → done、grade 2；settleCook 落进新 state", () => {
    expect(COOK_MATERIAL_ORDER).toEqual(["soup.sourbamboo", "soup.douchi", "soup.garlic", "soup.chili"]);

    let run = beginCook();
    expect(run).toMatchObject({ phase: "cooking", step: 0, placed: [], misses: 0 });
    expect(cookGradeOf(run)).toBe(0); // 半锅不算

    run = addMaterial(run, "soup.sourbamboo");
    expect(run).toMatchObject({ phase: "cooking", step: 1, misses: 0 });
    run = addMaterial(run, "soup.douchi");
    run = addMaterial(run, "soup.garlic");
    expect(run.phase).toBe("cooking");
    run = addMaterial(run, "soup.chili");
    expect(run).toMatchObject({ phase: "done", step: 4, misses: 0, placed: [...COOK_MATERIAL_ORDER] });
    expect(cookGradeOf(run)).toBe(2);
    expect(run.lastMiss).toBeUndefined();
    expect(cookVerdictText(run)).toContain("到位");

    // done 之后再加料：原样退回（出锅后不许再加）
    expect(addMaterial(run, "soup.sourbamboo")).toBe(run);

    const state = freshState();
    const next = settleCook(state, run) as CookState;
    expect(next).not.toBe(state);
    expect(next.cook).toEqual({
      atDay: 3,
      grade: 2,
      placed: [...COOK_MATERIAL_ORDER],
    });
    expect(next.cash).toBe(state.cash); // 经济一个数都没动
    expect(next.day).toBe(state.day);
    expect(cookOf(next)).toEqual(next.cook);
    expect(cookOf({ ...next, day: 4 })).toBeNull(); // 「今天做过没有」只认 atDay === day
  });

  it("错序失败：第一拍先下蒜米 → 不落下、记一次 miss、step 仍 0；此时 settleCook 原样退回；补完只算及格", () => {
    const start = beginCook();
    const wrong = addMaterial(start, "soup.garlic");
    expect(wrong).not.toBe(start);
    expect(wrong).toMatchObject({ phase: "cooking", step: 0, placed: [], misses: 1 });
    expect(wrong.lastMiss).toEqual({ step: 0, expected: "soup.sourbamboo", got: "soup.garlic" });
    expect(cookGradeOf(wrong)).toBe(0);

    // 错序后这一锅没做完 → settleCook 原样退回同一个引用（半锅不落账）
    const state = freshState();
    expect(settleCook(state, wrong)).toBe(state);

    // 接着把对的顺序补完：四料齐了但错了一次 → grade 1
    const finished = cookByOrder(wrong);
    expect(finished.phase).toBe("done");
    expect(finished.misses).toBe(1);
    expect(cookGradeOf(finished)).toBe(1);
    const rec = settleCook(state, finished) as CookState;
    expect(rec.cook).toMatchObject({ atDay: 3, grade: 1, placed: [...COOK_MATERIAL_ORDER] });
    expect(cookVerdictText(finished)).toContain("及格");
  });

  it("错序两次 → 失败（grade 0）；乱序（跳过中间一味）同样失败；认不出的料不落也不罚", () => {
    // 乱序：先酸笋、豆豉，第三拍越过蒜米直接下辣椒酱
    let run = beginCook();
    run = addMaterial(run, "soup.sourbamboo");
    run = addMaterial(run, "soup.douchi");
    const skipped = addMaterial(run, "soup.chili");
    expect(skipped).toMatchObject({ step: 2, misses: 1 });
    expect(skipped.lastMiss).toEqual({ step: 2, expected: "soup.garlic", got: "soup.chili" });
    // 再来一次错序（仍不下蒜米，改下已经下过的酸笋）→ misses 2
    const twice = addMaterial(skipped, "soup.sourbamboo");
    expect(twice.misses).toBe(2);
    expect(twice.step).toBe(2);
    // 最后按正确的补完：四料齐了，但错了两次 → grade 0
    const done = cookByOrder(twice);
    expect(done.phase).toBe("done");
    expect(done.misses).toBe(2);
    expect(cookGradeOf(done)).toBe(0);
    expect(cookVerdictText(done)).toContain("失败");

    // 认不出的 id / 非字符串：原样退回（同一个引用），不改任何计数
    const r = beginCook();
    expect(addMaterial(r, "soup.porkbone")).toBe(r);
    expect(addMaterial(r, "bogus")).toBe(r);
    expect(addMaterial(r, 42)).toBe(r);
    expect(addMaterial(r, undefined)).toBe(r);
    expect(r).toMatchObject({ step: 0, misses: 0, placed: [] });
  });

  it("不修改原 state 与原 run：冻结入参照跑，原对象一个字段都不变", () => {
    // 冻结 state（含 nested cook 都不给加）与 run（placed 数组也冻）
    const state = Object.freeze({ ...freshState() });
    const base = beginCook();
    const frozenRun: CookRun = Object.freeze({
      ...base,
      placed: Object.freeze([]) as CookRun["placed"],
    });

    const run = cookByOrder(frozenRun);
    expect(run).not.toBe(frozenRun);
    // 原 run 一点没动
    expect(frozenRun).toEqual({ phase: "cooking", step: 0, placed: [], misses: 0 });
    expect(Object.isFrozen(frozenRun)).toBe(true);

    const snapshot = JSON.stringify(state);
    const next = settleCook(state, run) as CookState;
    expect(next).not.toBe(state);
    expect(next.cook).toBeDefined();
    // 原 state 无 cook、逐字段未变
    expect("cook" in state).toBe(false);
    expect(JSON.stringify(state)).toBe(snapshot);
    // 改返回值的 placed 不影响 run（数组已复制）
    (next.cook!.placed as string[]).push("mutated");
    expect(run.placed).toEqual([...COOK_MATERIAL_ORDER]);

    // 错序函数同样不改原 run
    const r2 = beginCook();
    const r2snap = JSON.stringify(r2);
    addMaterial(r2, "soup.chili");
    expect(JSON.stringify(r2)).toBe(r2snap);
    expect(r2.step).toBe(0);
  });

  it("存档清洗 cleanCook：好样本原样保留，缺格/脏格/乱序整格丢掉", () => {
    const good: CookRecord = { atDay: 3.9, grade: 2, placed: [...COOK_MATERIAL_ORDER] };
    expect(cleanCook(good)).toEqual({ atDay: 3, grade: 2, placed: [...COOK_MATERIAL_ORDER] });
    expect(cleanCook(null)).toBeNull();
    expect(cleanCook({ atDay: 3, grade: 3, placed: [...COOK_MATERIAL_ORDER] })).toBeNull(); // 脏档位
    expect(cleanCook({ atDay: -1, grade: 2, placed: [...COOK_MATERIAL_ORDER] })).toBeNull(); // 负日
    expect(cleanCook({ atDay: 3, grade: 2, placed: COOK_MATERIAL_ORDER.slice(0, 3) })).toBeNull(); // 缺一味
    expect(
      cleanCook({ atDay: 3, grade: 2, placed: ["soup.douchi", "soup.sourbamboo", "soup.garlic", "soup.chili"] }),
    ).toBeNull(); // 乱序
    expect(cleanCook({ atDay: 3, grade: 2 })).toBeNull(); // 没有 placed
  });

  it("四料 id 与 data/ingredients.ts 的主料表同字面（立项接入不用另造一套词汇）", () => {
    const ids = SOUP_MATERIALS.map((m) => m.id);
    for (const id of COOK_MATERIAL_ORDER) {
      expect(ids, `${id} 应在 SOUP_MATERIALS 里`).toContain(id);
      expect(isCookMaterial(id)).toBe(true);
    }
    expect(isCookMaterial("soup.porkbone")).toBe(false);
  });
});
