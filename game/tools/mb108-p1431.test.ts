// MB108′ · P1431：四料手操在真实日循环里的入口（状态机 + 只读适配）单测。
// 范围：只测 game/src/sim/cookManual.ts 新增的日循环会话 + game/src/ui/classicCookManual.ts。
// 契约：不改经济（state 冻结后 JSON 逐字不变、不出现 cook 字段），不改存档；会话只在内存里。
// 日循环挂载：一天一锅；营业期第一碗出碗才开锅；打烊收锅（半锅作废）；跨日重置。
import { describe, expect, it } from "vitest";
import {
  COOK_MATERIAL_ORDER,
  beginCookManualSession,
  createCookManualSession,
  syncCookManual,
  type CookLoopFlow,
  type CookLoopState,
  type CookManualSession,
  type CookMaterialId,
} from "../src/sim/cookManual";
import {
  COOK_MANUAL_LABELS,
  COOK_MANUAL_TOTAL,
  cookManualFrame,
  cookManualView,
  tapCookMaterial,
  type CookManualTapResult,
} from "../src/ui/classicCookManual";

interface TestFlow extends CookLoopFlow {
  servedToday: number;
  serveCooldown: number;
  serveBank: number;
}

/** 模拟真实 GameState 的结构（带经济字段，用来证明一个都不动） */
interface TestState extends CookLoopState {
  cash: number;
  score: number;
  flow: TestFlow;
}

const freshState = (over: Partial<Pick<TestState, "day" | "phase" | "cash" | "score">> = {}, flow: Partial<TestFlow> = {}): TestState => ({
  day: 3,
  phase: "open",
  cash: 12345,
  score: 678,
  ...over,
  flow: { servedToday: 0, serveCooldown: 0, serveBank: 0, ...flow },
});

const ORDER: readonly CookMaterialId[] = ["soup.sourbamboo", "soup.douchi", "soup.garlic", "soup.chili"];

describe("MB108′ P1431 四料手操 · 真实日循环入口（一天一锅，不改经济）", () => {
  it("没出第一碗不开锅（serveBank 涨了也不算）；第一碗出碗才开锅；未开锅 / 非营业期点料被拒", () => {
    const waiting = freshState({}, { servedToday: 0, serveCooldown: 0, serveBank: 9 });
    const s0 = createCookManualSession(waiting);
    expect(s0).toMatchObject({ day: 3, inOpen: true, startedToday: false, run: null, records: [] });

    const v0 = cookManualView(s0);
    expect(v0.status).toBe("idle");
    expect(v0.active).toBe(false);
    expect(v0.canTap).toBe(false);
    expect(v0.nextId).toBeNull();
    expect(v0.hint).toContain("第一碗");
    expect(v0.progressPct).toBe(0);
    expect(v0.steps.map((x) => x.state)).toEqual(["pending", "pending", "pending", "pending"]);

    const rej = tapCookMaterial(s0, waiting, "soup.sourbamboo");
    expect(rej.accepted).toBe(false);
    expect(rej.reason).toBe("not-started");
    expect(rej.got).toBe("soup.sourbamboo");
    expect(rej.expected).toBeNull();
    expect(rej.step).toBe(0);
    expect(rej.session).toEqual(s0);
    expect(rej.session.run).toBeNull();

    // 不在营业期：同样拒绝，理由区分（不造假入口）
    const closing = freshState({ phase: "closing" });
    const rejClosed = tapCookMaterial(s0, closing, "soup.sourbamboo");
    expect(rejClosed.accepted).toBe(false);
    expect(rejClosed.reason).toBe("not-open");
    expect(rejClosed.session.inOpen).toBe(false);
    expect(rejClosed.session.run).toBeNull();

    // 第一碗出碗（servedToday 1）→ 才开今天这一锅，且只开一锅
    const served = freshState({}, { servedToday: 1 });
    const s1 = syncCookManual(s0, served);
    expect(s1.startedToday).toBe(true);
    expect(s1.run).toMatchObject({ phase: "cooking", step: 0, placed: [], misses: 0 });
    const v1 = cookManualView(s1);
    expect(v1.status).toBe("cooking");
    expect(v1.canTap).toBe(true);
    expect(v1.active).toBe(true);
    expect(v1.nextId).toBe("soup.sourbamboo");
    expect(v1.nextLabel).toBe("酸笋");
    expect(v1.hint).toContain("酸笋");
    expect(v1.steps.map((x) => x.state)).toEqual(["next", "pending", "pending", "pending"]);

    // serveCooldown>0（没有 servedToday 的残缺帧）也算灶上出过碗
    const cooled = freshState({}, { servedToday: 0, serveCooldown: 0.5 });
    const s2 = syncCookManual(beginCookManualSession(3), cooled);
    expect(s2.startedToday).toBe(true);
    expect(s2.run).toMatchObject({ phase: "cooking", step: 0 });

    // 纯函数：原来的 s0 一点没变
    expect(s0.run).toBeNull();
    expect(s0.startedToday).toBe(false);
    expect(s0.records).toEqual([]);
  });

  it("四步按序：酸笋→豆豉→蒜米→辣椒酱，每步推进；第四味下齐 grade 2 并落当天记录（只在内存）", () => {
    const st = freshState({}, { servedToday: 2 });
    let session = createCookManualSession(st);

    const results: CookManualTapResult[] = [];
    for (const id of ORDER) {
      const r = tapCookMaterial(session, st, id);
      results.push(r);
      session = r.session;
      expect(r.accepted).toBe(true);
      expect(r.reason).toBe("ok");
    }

    expect(results.map((r) => r.step)).toEqual([1, 2, 3, 4]);
    expect(results.map((r) => r.got)).toEqual([...ORDER]);
    expect(results[0].message).toContain("酸笋");
    expect(results[0].message).toContain("1/4");
    expect(results[2].message).toContain("下一味：辣椒酱");
    expect(results[3]).toMatchObject({ accepted: true, done: true, grade: 2, step: 4 });
    expect(results[3].message).toContain("四料下齐");
    expect(results[3].message).toContain("到位");

    expect(COOK_MANUAL_LABELS).toEqual({
      "soup.sourbamboo": "酸笋",
      "soup.douchi": "豆豉",
      "soup.garlic": "蒜米",
      "soup.chili": "辣椒酱",
    });
    expect(COOK_MANUAL_TOTAL).toBe(4);

    const v = cookManualView(session);
    expect(v.status).toBe("done");
    expect(v.done).toBe(true);
    expect(v.canTap).toBe(false);
    expect(v.step).toBe(4);
    expect(v.total).toBe(4);
    expect(v.progressPct).toBe(100);
    expect(v.grade).toBe(2);
    expect(v.hasGrade).toBe(true);
    expect(v.hint).toContain("到位");
    expect(v.verdict).toContain("到位");
    expect(v.steps.map((x) => [x.index, x.label, x.state, x.stateLabel, x.pressed, x.dataMaterial])).toEqual([
      [0, "酸笋", "done", "已下", true, "soup.sourbamboo"],
      [1, "豆豉", "done", "已下", true, "soup.douchi"],
      [2, "蒜米", "done", "已下", true, "soup.garlic"],
      [3, "辣椒酱", "done", "已下", true, "soup.chili"],
    ]);

    expect(session.records).toEqual([
      { atDay: 3, grade: 2, placed: ["soup.sourbamboo", "soup.douchi", "soup.garlic", "soup.chili"], misses: 0 },
    ]);
    expect("cook" in st).toBe(false); // 没有往 GameState 写 cook 字段

    // 下齐后再点：拒绝，记录不重复
    const after = tapCookMaterial(session, st, "soup.chili");
    expect(after.accepted).toBe(false);
    expect(after.reason).toBe("done");
    expect(after.session.records).toHaveLength(1);
    expect(cookManualView(after.session).key).toBe(cookManualView(session).key);
  });

  it("错误步被拒绝：错序不落下、记一次错序，补对还能收这一锅（grade 1）", () => {
    const st = freshState({}, { servedToday: 1 });
    const s0 = createCookManualSession(st);

    // 第一拍该下酸笋，偏下蒜米 → 拒绝这一步
    const wrong = tapCookMaterial(s0, st, "soup.garlic");
    expect(wrong.accepted).toBe(false);
    expect(wrong.reason).toBe("wrong-step");
    expect(wrong.expected).toBe("soup.sourbamboo");
    expect(wrong.got).toBe("soup.garlic");
    expect(wrong.step).toBe(0);
    expect(wrong.done).toBe(false);
    expect(wrong.message).toContain("顺序不对");
    expect(wrong.message).toContain("酸笋");
    expect(wrong.message).toContain("蒜米");

    expect(wrong.session.run).toMatchObject({ phase: "cooking", step: 0, placed: [], misses: 1 });
    expect(wrong.session.run?.lastMiss).toEqual({ step: 0, expected: "soup.sourbamboo", got: "soup.garlic" });
    expect(wrong.session.records).toHaveLength(0);

    const vWrong = cookManualView(wrong.session);
    expect(vWrong.misses).toBe(1);
    expect(vWrong.hint).toContain("错序 1 次");
    expect(vWrong.steps.map((x) => x.state)).toEqual(["next", "pending", "pending", "pending"]);

    // 补对：酸笋 → 豆豉 → 蒜米 → 辣椒酱
    let s = wrong.session;
    for (const id of ORDER) {
      const r = tapCookMaterial(s, st, id);
      expect(r.accepted).toBe(true);
      s = r.session;
    }
    expect(s.run).toMatchObject({ phase: "done", step: 4, misses: 1, placed: [...ORDER] });
    expect(cookManualView(s).grade).toBe(1);
    expect(cookManualView(s).hint).toContain("及格");
    expect(s.records).toEqual([{ atDay: 3, grade: 1, placed: [...ORDER], misses: 1 }]);
  });

  it("两次错序 → 失败（grade 0）；未知料不落也不罚；错序后仍可补完", () => {
    const st = freshState({}, { servedToday: 1 });
    let s = createCookManualSession(st);

    // 认不出的料：拒绝但不记错序
    const unknown = tapCookMaterial(s, st, "soup.porkbone");
    expect(unknown).toMatchObject({ accepted: false, reason: "unknown-material", expected: "soup.sourbamboo", got: null, step: 0 });
    expect(unknown.session.run).toMatchObject({ misses: 0, placed: [] });
    const unknown2 = tapCookMaterial(s, st, 42);
    expect(unknown2.accepted).toBe(false);
    expect(unknown2.reason).toBe("unknown-material");
    expect(unknown2.session.run).toMatchObject({ misses: 0, placed: [] });

    // 错 1：第一拍下蒜米
    s = tapCookMaterial(s, st, "soup.garlic").session;
    expect(s.run?.misses).toBe(1);
    // 对 1、对 2：酸笋、豆豉
    s = tapCookMaterial(s, st, "soup.sourbamboo").session;
    s = tapCookMaterial(s, st, "soup.douchi").session;
    // 错 2：第三拍越过蒜米下辣椒酱
    const wrong2 = tapCookMaterial(s, st, "soup.chili");
    expect(wrong2.accepted).toBe(false);
    expect(wrong2.expected).toBe("soup.garlic");
    expect(wrong2.session.run).toMatchObject({
      phase: "cooking",
      step: 2,
      misses: 2,
      placed: ["soup.sourbamboo", "soup.douchi"],
    });
    s = wrong2.session;
    // 补对：蒜米、辣椒酱
    s = tapCookMaterial(s, st, "soup.garlic").session;
    const fin = tapCookMaterial(s, st, "soup.chili");
    expect(fin).toMatchObject({ accepted: true, done: true, grade: 0, step: 4 });
    s = fin.session;

    expect(s.records).toHaveLength(1);
    expect(s.records[0]).toMatchObject({ atDay: 3, grade: 0, misses: 2, placed: [...ORDER] });
    const v = cookManualView(s);
    expect(v.grade).toBe(0);
    expect(v.hasGrade).toBe(true);
    expect(v.hint).toContain("失败");
    expect(v.verdict).toContain("失败");
  });

  it("一天一锅：后续出碗 / 同日再进 open 都不重开；打烊收锅保留记录；新的一天重置", () => {
    const open1 = freshState({}, { servedToday: 1 });
    let s = createCookManualSession(open1);
    for (const id of ORDER) s = tapCookMaterial(s, open1, id).session;
    expect(s.records).toHaveLength(1);

    // 同一天继续出碗（第 7 碗、冷却中、还有 bank）：不重开、记录不加
    const openMany = freshState({}, { servedToday: 7, serveCooldown: 0.3, serveBank: 2 });
    const s2 = syncCookManual(s, openMany);
    expect(s2.run).toEqual(s.run);
    expect(s2.records).toEqual(s.records);
    expect(s2.startedToday).toBe(true);
    expect(cookManualView(s2).status).toBe("done");

    // 打烊：run 清掉，记录保留（今天这份仍看得到）
    const closing = freshState({ phase: "closing" }, { servedToday: 7 });
    const s3 = syncCookManual(s2, closing);
    expect(s3.run).toBeNull();
    expect(s3.inOpen).toBe(false);
    expect(s3.records).toEqual(s.records);
    const v3 = cookManualView(s3);
    expect(v3.status).toBe("closed");
    expect(v3.done).toBe(true);
    expect(v3.canTap).toBe(false);
    expect(v3.record?.grade).toBe(2);
    expect(v3.hint).toContain("已收锅");
    expect(tapCookMaterial(s3, closing, "soup.sourbamboo").reason).toBe("not-open");

    // 同一天又进 open（异常路径）：一天只一锅，不重开
    const s4 = syncCookManual(s3, open1);
    expect(s4.run).toBeNull();
    expect(s4.records).toHaveLength(1);
    expect(s4.startedToday).toBe(true);
    expect(cookManualView(s4).status).toBe("closed");

    // 新的一天：prep → open 还没出碗 → 不开锅；第一碗出碗才开新锅
    const nextPrep = freshState({ day: 4, phase: "prep" }, { servedToday: 0 });
    const s5 = syncCookManual(s4, nextPrep);
    expect(s5).toMatchObject({ day: 4, inOpen: false, startedToday: false, run: null, records: [] });
    const nextOpen = freshState({ day: 4, phase: "open" }, { servedToday: 0 });
    const s6 = syncCookManual(s5, nextOpen);
    expect(s6.run).toBeNull();
    expect(s6.startedToday).toBe(false);
    expect(s6.records).toEqual([]);
    const s7 = syncCookManual(s6, freshState({ day: 4, phase: "open" }, { servedToday: 1 }));
    expect(s7.run).toMatchObject({ phase: "cooking", step: 0, misses: 0 });
    expect(s7.day).toBe(4);
    expect(s7.records).toEqual([]);
  });

  it("半锅打烊作废（不留记录、不显示进度）；跨日清零；同日再开门也不给第二锅", () => {
    const st = freshState({}, { servedToday: 1 });
    let s = createCookManualSession(st);
    s = tapCookMaterial(s, st, "soup.sourbamboo").session;
    expect(s.run).toMatchObject({ phase: "cooking", step: 1 });

    const closing = freshState({ phase: "closing" }, { servedToday: 1 });
    const sealed = syncCookManual(s, closing);
    expect(sealed.run).toBeNull();
    expect(sealed.records).toEqual([]);
    const v = cookManualView(sealed);
    expect(v.status).toBe("discarded");
    expect(v.hasGrade).toBe(false);
    expect(v.done).toBe(false);
    expect(v.canTap).toBe(false);
    expect(v.hint).toContain("作废");
    expect(v.progressPct).toBe(0);
    expect(v.steps.every((x) => x.state === "pending")).toBe(true);

    const rej = tapCookMaterial(sealed, closing, "soup.douchi");
    expect(rej).toMatchObject({ accepted: false, reason: "not-open", step: 0 });
    expect(rej.session.run).toBeNull();

    // 同一日重新开门：不给第二锅（半锅也没了），直到明天
    const sameDayReopen = syncCookManual(sealed, st);
    expect(sameDayReopen.run).toBeNull();
    expect(sameDayReopen.records).toEqual([]);
    expect(sameDayReopen.startedToday).toBe(true);
    expect(cookManualView(sameDayReopen).status).toBe("discarded");

    // 跨日：昨天半锅不串到今天
    const nextDay = syncCookManual(sealed, freshState({ day: 4, phase: "prep" }, { servedToday: 0 }));
    expect(nextDay).toMatchObject({ day: 4, inOpen: false, startedToday: false, run: null, records: [] });
  });

  it("纯函数且不改经济：冻结的 GameState / 会话跑完整四步，JSON 逐字不变、无 cook 字段、无任何写回", () => {
    const flow = Object.freeze({ servedToday: 3, serveCooldown: 0.4, serveBank: 1, serveInterval: 1 });
    const st = Object.freeze({ day: 3, phase: "open" as const, cash: 12345, score: 678, reputation: 2.5, flow });
    const stSnap = JSON.stringify(st);

    const s0 = Object.freeze(createCookManualSession(st));
    const s0Snap = JSON.stringify(s0);
    expect(s0.run).toMatchObject({ phase: "cooking", step: 0 });

    let s: CookManualSession = s0;
    for (const id of ORDER) {
      const r = tapCookMaterial(s, st, id);
      expect(r.accepted).toBe(true);
      expect(r.session).not.toBe(s);
      s = r.session;
    }

    // 入参一个字节没变；会话原对象也没变
    expect(JSON.stringify(st)).toBe(stSnap);
    expect(JSON.stringify(s0)).toBe(s0Snap);
    expect(Object.isFrozen(st)).toBe(true);
    expect(Object.isFrozen(flow)).toBe(true);
    expect(s0.run).toMatchObject({ phase: "cooking", step: 0, placed: [], misses: 0 });

    // 不往 GameState 写任何东西（含 cook 字段）；经济字段保持原值
    expect("cook" in st).toBe(false);
    expect(st).toMatchObject({ cash: 12345, score: 678, reputation: 2.5 });
    expect(st.flow).toMatchObject({ servedToday: 3, serveCooldown: 0.4, serveBank: 1 });
    // 会话里不含经济字段，记录只在 session.records
    expect("cash" in s).toBe(false);
    expect("score" in s).toBe(false);
    expect("cook" in s).toBe(false);
    expect(s.records).toEqual([
      { atDay: 3, grade: 2, placed: ["soup.sourbamboo", "soup.douchi", "soup.garlic", "soup.chili"], misses: 0 },
    ]);
    // 记录里的 placed 是副本，不是 COOK_MATERIAL_ORDER 常量数组
    expect(s.records[0].placed).not.toBe(COOK_MATERIAL_ORDER);
    expect(s.records[0].placed).toEqual(COOK_MATERIAL_ORDER);
  });

  it("cookManualFrame 对齐真实日循环并给 VM：key 随开门 / 步数 / 错序变化（HUD 缓存键不会漏重画）", () => {
    let session = beginCookManualSession(3);

    // prep 还没开门
    const prep = freshState({ phase: "prep" }, { servedToday: 0 });
    const f0 = cookManualFrame(session, prep);
    session = f0.session;
    expect(f0.view.status).toBe("idle");
    expect(f0.view.hint).toContain("开门");
    expect(session.inOpen).toBe(false);
    const kPrep = f0.view.key;

    // 开门但还没出第一碗 → hint 要变，key 也必须变（inOpen 进 key）
    const waiting = freshState({}, { servedToday: 0 });
    const f1 = cookManualFrame(session, waiting);
    session = f1.session;
    expect(session.inOpen).toBe(true);
    expect(f1.view.status).toBe("idle");
    expect(f1.view.hint).toContain("第一碗");
    expect(f1.view.key).not.toBe(kPrep);

    // 第一碗出碗 → 开锅
    const live = freshState({}, { servedToday: 1 });
    const f2 = cookManualFrame(session, live);
    session = f2.session;
    expect(f2.view.status).toBe("cooking");
    expect(f2.view.canTap).toBe(true);
    const kCooking = f2.view.key;
    expect(kCooking).not.toBe(f1.view.key);
    expect(f2.view.key).toContain("d3:o1:cooking:0:0");

    // 对一步 → 步数变，key 变
    const r1 = tapCookMaterial(session, live, "soup.sourbamboo");
    expect(r1.accepted).toBe(true);
    session = r1.session;
    const f3 = cookManualFrame(session, live);
    expect(f3.view.key).not.toBe(kCooking);
    expect(f3.view.step).toBe(1);
    expect(f3.view.progressPct).toBe(25);
    expect(f3.view.steps.map((x) => x.state)).toEqual(["done", "next", "pending", "pending"]);
    expect(f3.view.steps.map((x) => x.dataMaterial)).toEqual([...COOK_MATERIAL_ORDER]);

    // 错一步 → 错序次数变，key 必须变（否则错序提示不重画）
    const rWrong = tapCookMaterial(session, live, "soup.garlic");
    expect(rWrong.accepted).toBe(false);
    session = rWrong.session;
    const f4 = cookManualFrame(session, live);
    expect(f4.view.key).not.toBe(f3.view.key);
    expect(f4.view.misses).toBe(1);
    expect(f4.view.key).toContain("1:1");
    expect(f4.view.verdict).toBe("");
    expect("cash" in f4.view).toBe(false);
  });
});
