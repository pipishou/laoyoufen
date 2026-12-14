/*
  批 MB35′ · W2（B1 三拍做粉）：煸干水分 → 爆炒 5–6 秒 → 汤温 80–100℃。

  判据源是地方标准《非物质文化遗产 南宁老友粉制作技艺》（ICS 67.020，2024-12-24）。
  这一组钉的是「不许被改坏」：
    A 组 · 判档与边界：三拍各自成功/失败档；5.0 与 6.0 算成功、4.99 与 6.01 算失败；
        汤温 79/80/100/101 四值；欠与过分开记（side）。
    B 组 · 恒等与状态机：`beat` 缺省（undefined / null）时四维**逐值**等于不传 beat；
        没做完的一锅不落盘；做完才落 `state.beat` 且带 `atDay`。
    C 组 · 存档与耗时：脏档位整格丢掉不崩；正档位读回保留；做一次三拍的耗时账是数据层常量（一锅 6 碗 6 分钟 ⇒ 1 分钟/碗）。
*/
import { describe, expect, it } from "vitest";
import {
  BEATS,
  BEAT_BATCH_BOWLS,
  BEAT_MINUTES,
  beatDeltas,
  beatGrade,
  beatMinutesPerBowl,
  beatRoundMinutes,
  beatWindowText,
  type BeatResult,
} from "../src/data/beat";
import {
  beginBeat,
  blanchAt,
  boilAt,
  beatLines,
  cleanBeat,
  judgeBeat,
  settleBeat,
  standinBeatPlan,
  stirAt,
} from "../src/sim/beat";
import { scoreOf } from "../src/sim/dish";
import { customCharmFloor, customCostFactor } from "../src/sim/custom";
import { noodleKindOf } from "../src/sim/noodles";
import { perkTasteCap } from "../src/sim/perk";
import { createInitialState, type GameState } from "../src/sim/state";
import { deserialize, serialize } from "../src/sim/save";
import { scoreRecipe } from "../src/sim/score";

const fresh = (): GameState => createInitialState("mb35", 7);

/** 跟 `dish.ts` 的 `scoreOf()` 传的那一份一模一样，只多给一个 `beat` 位 */
function extraOf(s: GameState) {
  return {
    main: s.main,
    portion: s.portion,
    rice: s.rice,
    bone: s.bone,
    quality: s.quality,
    xp: s.ingredientXp,
    perkTaste: perkTasteCap(s),
    customCharm: customCharmFloor(s),
    customCost: customCostFactor(s),
  };
}

const ALL_GOOD: BeatResult = { blanch: 2, stir: 2, boil: 2, atDay: 1 };
const ALL_FAIL: BeatResult = {
  blanch: 0,
  stir: 0,
  boil: 0,
  side: { blanch: 0, stir: 2, boil: 0 },
  atDay: 1,
};

describe("MB35′ A · 判档与边界", () => {
  it("A1 三拍全落在甜点里 ⇒ 三个 2", () => {
    const got = judgeBeat({ blanch: 75, stir: 5.5, boil: 90 }, 12);
    expect(got.blanch).toBe(2);
    expect(got.stir).toBe(2);
    expect(got.boil).toBe(2);
    expect(got.atDay).toBe(12);
  });

  it("A2 煸欠火候（<60%）⇒ blanch=0 且 side=0（欠），味分比及格档低", () => {
    const under = judgeBeat({ blanch: 59, stir: 5.5, boil: 90 }, 1);
    expect(under.blanch).toBe(0);
    expect(under.side?.blanch).toBe(0);
    const pass = judgeBeat({ blanch: 64, stir: 5.5, boil: 90 }, 1);
    expect(pass.blanch).toBe(1);
    const s = fresh();
    const a = scoreRecipe(s.recipe, s.price, noodleKindOf(s), { ...extraOf(s), beat: pass });
    const b = scoreRecipe(s.recipe, s.price, noodleKindOf(s), { ...extraOf(s), beat: under });
    // 批 MB35c2（P1084）：blanch.missLow.soup 由 −3 调到 −6（治「煸欠」净赚），
    // 于是 pass(−1) 与欠火(−6) 的差距从 2 变成 5 —— 本例只验「欠火比及格更差」，差距随表变。
    expect(a.soup - b.soup).toBe(5); // 表里 pass.soup = -1、missLow.soup = -6
  });

  it("A3 煸过火（>90%）在面子上比欠火候更狠；味上现在两档同罚（批 MB35c2 改表）", () => {
    const under = judgeBeat({ blanch: 59, stir: 5.5, boil: 90 }, 1);
    const over = judgeBeat({ blanch: 96, stir: 5.5, boil: 90 }, 1);
    expect(over.blanch).toBe(0);
    expect(over.side?.blanch).toBe(2);
    const s = fresh();
    const a = scoreRecipe(s.recipe, s.price, noodleKindOf(s), { ...extraOf(s), beat: under });
    const b = scoreRecipe(s.recipe, s.price, noodleKindOf(s), { ...extraOf(s), beat: over });
    /**
     * 批 MB35c2（P1084）把「煸欠」的味罚 −3 → −6，与「煸过」同价：
     * 于是「过火更狠」在**味**上不再成立（差 0），只在**面子**上成立（−1 对 −4，差 3）。
     * 这条不是把测试改绿，是把表的真相写清楚：欠/过的差别现在只剩面子。
     */
    expect(a.soup - b.soup).toBe(0); // −6 对 −6（改表前是 −3 对 −6 ⇒ 差 3）
    expect(a.charm - b.charm).toBe(3); // −1 对 −4，不变
  });

  it("A4 爆炒窗口：4.99 / 5.0 / 6.0 / 6.01 ⇒ 0 / 1 / 1 / 0（闭区间）", () => {
    expect(beatGrade("stir", 4.99)).toBe(0);
    expect(beatGrade("stir", 5)).toBe(1);
    expect(beatGrade("stir", 6)).toBe(1);
    expect(beatGrade("stir", 6.01)).toBe(0);
  });

  it("A5 汤温窗口：79 / 80 / 100 / 101 ⇒ 0 / 1 / 1 / 0", () => {
    expect(beatGrade("boil", 79)).toBe(0);
    expect(beatGrade("boil", 80)).toBe(1);
    expect(beatGrade("boil", 100)).toBe(1);
    expect(beatGrade("boil", 101)).toBe(0);
  });

  it("A6 煸的窗口是百分比 60–90，甜点 68–82", () => {
    expect(beatGrade("blanch", 59.9)).toBe(0);
    expect(beatGrade("blanch", 60)).toBe(1);
    expect(beatGrade("blanch", 68)).toBe(2);
    expect(beatGrade("blanch", 82)).toBe(2);
    expect(beatGrade("blanch", 90)).toBe(1);
    expect(beatGrade("blanch", 90.1)).toBe(0);
    expect(beatWindowText("blanch")).toBe("60–90%");
  });

  it("A7 三拍全失败扣得比全到位多（味道与面子两维都动，粉与价不动）", () => {
    const good = beatDeltas(ALL_GOOD);
    const bad = beatDeltas(ALL_FAIL);
    expect(good.soup).toBe(0);
    expect(bad.soup).toBeLessThan(good.soup);
    expect(bad.charm).toBeLessThan(good.charm);
    const s = fresh();
    const a = scoreRecipe(s.recipe, s.price, noodleKindOf(s), { ...extraOf(s), beat: ALL_GOOD });
    const b = scoreRecipe(s.recipe, s.price, noodleKindOf(s), { ...extraOf(s), beat: ALL_FAIL });
    expect(a.total).toBeGreaterThan(b.total);
    expect(a.noodle).toBe(b.noodle); // 粉那一维不吃火候
    expect(a.cost).toBe(b.cost);
  });

  it("A8 表里三拍的窗口就是标准原文那三个数", () => {
    const byId = Object.fromEntries(BEATS.map((b) => [b.id, b.band]));
    expect(byId.blanch.lo).toBe(60);
    expect(byId.blanch.hi).toBe(90);
    expect(byId.stir.lo).toBe(5);
    expect(byId.stir.hi).toBe(6);
    expect(byId.boil.lo).toBe(80);
    expect(byId.boil.hi).toBe(100);
  });
});

describe("MB35′ B · 恒等与状态机", () => {
  it("B1 beat 缺省（undefined）时四维逐值等于不传 beat", () => {
    const s = fresh();
    const plain = scoreRecipe(s.recipe, s.price, noodleKindOf(s), extraOf(s));
    const nulled = scoreRecipe(s.recipe, s.price, noodleKindOf(s), { ...extraOf(s), beat: null });
    expect(nulled.soup).toBe(plain.soup);
    expect(nulled.noodle).toBe(plain.noodle);
    expect(nulled.charm).toBe(plain.charm);
    expect(nulled.total).toBe(plain.total);
    expect(nulled.storeScore).toBe(plain.storeScore);
    expect(nulled.cost).toBe(plain.cost);
    // `scoreOf(state)` 走的也是这一条：状态上没有 beat 就与不传一致
    expect(scoreOf(s).total).toBe(plain.total);
    expect(scoreOf({ ...s, beat: undefined }).total).toBe(plain.total);
  });

  it("B2 状态机顺序：煸 → 炒 → 煮，跳步不生效；做完才 done", () => {
    let run = beginBeat();
    expect(run.phase).toBe("blanch");
    run = stirAt(run, 5.5); // 还没煸，跳步无效
    expect(run.phase).toBe("blanch");
    run = blanchAt(run, 75);
    expect(run.phase).toBe("stir");
    expect(run.blanch).toBe(2);
    run = boilAt(run, 90); // 还没炒，跳步无效
    expect(run.phase).toBe("stir");
    run = stirAt(run, 5.5);
    expect(run.phase).toBe("boil");
    run = boilAt(run, 90);
    expect(run.phase).toBe("done");
    expect(run.boil).toBe(2);
  });

  it("B3 没做完的一锅不落盘（settleBeat 原样退回），做完才写 state.beat", () => {
    const s = fresh();
    const half = blanchAt(beginBeat(), 75);
    expect(settleBeat(s, half)).toBe(s);
    expect(settleBeat(s, half).beat).toBeUndefined();

    let run = blanchAt(beginBeat(), 75);
    run = stirAt(run, 5.5);
    run = boilAt(run, 90);
    const done = settleBeat(s, run);
    expect(done.beat?.blanch).toBe(2);
    expect(done.beat?.stir).toBe(2);
    expect(done.beat?.boil).toBe(2);
    expect(done.beat?.atDay).toBe(s.day);
    expect(done.beatStats?.good).toBe(1);
    // 批 MB35c（P1068）：两格 `good/miss` 换成三态，这一锅是「全到位」
    expect(done.beatStats).toEqual({ good: 1, pass: 0, flunk: 0 });
  });

  it("B4 替身的手艺四种轮着来：既出全到位也出失败档（不是永远满分）", () => {
    const plans = [0, 1, 2, 3].map((d) => judgeBeat(standinBeatPlan(d), d));
    expect(plans.filter((p) => p.blanch === 2 && p.stir === 2 && p.boil === 2).length).toBe(1);
    expect(plans.filter((p) => p.blanch === 0 || p.stir === 0 || p.boil === 0).length).toBeGreaterThanOrEqual(2);
  });

  it("B5 beatLines 三行（没做过只有一行）", () => {
    const s = fresh();
    expect(beatLines(s)).toHaveLength(1);
    expect(beatLines({ ...s, beat: ALL_GOOD })).toHaveLength(3);
  });
});

describe("MB35′ C · 存档与耗时", () => {
  it("C1 脏档位整格丢掉：{blanch:9, stir:'x'} ⇒ undefined，不崩", () => {
    expect(cleanBeat({ blanch: 9, stir: "x" })).toBeNull();
    expect(cleanBeat({ blanch: 2, stir: 1 })).toBeNull();
    expect(cleanBeat(null)).toBeNull();
    expect(cleanBeat({ blanch: 2, stir: 1, boil: 2, atDay: 5 })?.atDay).toBe(5);
  });

  it("C2 存档读回：脏 beat 丢掉、正 beat 保留（不升 SAVE_VERSION）", () => {
    const s = fresh();
    const raw = JSON.parse(serialize(s)) as Record<string, unknown>;
    raw.beat = { blanch: 9, stir: "x" };
    const bad = deserialize(JSON.stringify(raw));
    expect(bad?.beat).toBeUndefined();

    raw.beat = { blanch: 2, stir: 1, boil: 2, atDay: 33, side: { blanch: 1, stir: 1, boil: 1 } };
    const good = deserialize(JSON.stringify(raw));
    expect(good?.beat?.blanch).toBe(2);
    expect(good?.beat?.stir).toBe(1);
    expect(good?.beat?.boil).toBe(2);
    expect(good?.beat?.atDay).toBe(33);
  });

  it("C3 做一次三拍的耗时账是数据层常量：一锅 6 碗 6 分钟 ⇒ 1 分钟/碗", () => {
    // 接进 `stageMinutes()` 属 MB35b（P1064）：本批只把「一锅几碗、一轮几分钟」钉死，
    // 谁都能复算出同一个 1 分钟/碗，且这个数不是随手写的。
    expect(BEAT_BATCH_BOWLS).toBe(6);
    expect(BEAT_MINUTES).toBe(6);
    expect(BEAT_MINUTES / BEAT_BATCH_BOWLS).toBe(1);
    expect(beatRoundMinutes()).toBe(BEAT_MINUTES);
    expect(beatMinutesPerBowl()).toBe(1);
    // 6 碗摊薄：第二碗起不多花时间（批量收益的口径写死在这里，MB35b 照这个接）
    expect(beatMinutesPerBowl() * BEAT_BATCH_BOWLS).toBe(beatRoundMinutes());
  });

  it("C4 settleBeat 收原始读数也收判好的结果，atDay 一律记成今天", () => {
    const s = { ...fresh(), day: 21 };
    const a = settleBeat(s, { blanch: 75, stir: 5.5, boil: 90 });
    expect(a.beat?.atDay).toBe(21);
    expect(a.beat?.blanch).toBe(2);
    const b = settleBeat(s, { blanch: 2, stir: 0, boil: 2, atDay: 3 });
    expect(b.beat?.atDay).toBe(21);
    expect(b.beat?.stir).toBe(0);
  });
});
