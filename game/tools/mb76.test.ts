/*
  批 MB76′（P1299 / P1300 / P1301 / P1311）目标条 + 就地小教练 单测。
  goalFor / coachFor 是纯函数，直接跑状态；结构断言走源码。
*/
import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { createInitialState } from "../src/sim/state";
import { scoreOf } from "../src/sim/dish";
import { coachFor, goalFor } from "../src/ui/guide";

const GAME = new URL("..", import.meta.url);
const read = (rel: string): string => readFileSync(new URL(rel, GAME), "utf8").replace(/\r\n/g, "\n");
const GUIDE_TS = read("src/ui/guide.ts");
const GUIDE_CSS = read("src/ui/guide.css");
const fresh = () => {
  const s = createInitialState("p1", 1);
  s.phase = "prep";
  return s;
};

describe("MB76 goalFor —— 四步主线", () => {
  it("初始局：味道 68 < 70 → taste 步，MB80′ 文案报 68 / 70 / 还差 2 分", () => {
    const s = fresh();
    expect(scoreOf(s).total).toBe(68);
    const g = goalFor(s, []);
    expect(g?.stepId).toBe("taste");
    expect(g?.text).toBe("把味道从 68 调到 70+ · 还差 2 分");
    expect(g?.title).toBe("把味道从 68 调到 70+");
    expect(g?.sub).toBe("还差 2 分");
    expect(g?.gap).toBe(2);
    expect(g?.state).toBe("need");
    expect(g?.cta).toBe("去配方 ›");
    expect(g?.act).toBe("recipe");
    expect(g?.pct).toBeLessThan(100);
  });

  it("分数 ≥70 → 目标条绿色达标，主线直接去开门；两枚浇头改报 n / 2 小步", () => {
    const s = fresh();
    s.recipe.noodle[3] = 100;
    expect(scoreOf(s).total).toBeGreaterThanOrEqual(70);
    const g = goalFor(s, []);
    expect(g?.stepId).toBe("open");
    expect(g?.state).toBe("ok");
    expect(g?.title).toBe("达标 · 回主界面开门");
    expect(g?.sub).toContain("再点两枚浇头（0 / 2）");
    expect(g?.cta).toBe("开门营业 ›");
    expect(g?.act).toBe("open");
  });

  it("passed 里有旧值也以当前分数为准：68 分仍老实报还差 2 分", () => {
    const g = goalFor(fresh(), ["taste"]);
    expect(g?.stepId).toBe("taste");
    expect(g?.gap).toBe(2);
    expect(g?.state).toBe("need");
  });

  it("两枚浇头齐 → open 步，百分比 75", () => {
    const s = fresh();
    s.recipe.noodle[3] = 100;
    s.recipe.toppings = ["top.sourbamboo", "top.douchi"];
    const g = goalFor(s, []);
    expect(g?.stepId).toBe("open");
    expect(g?.text).toContain("达标 · 回主界面开门");
    expect(g?.cta).toBe("开门营业 ›");
    expect(g?.act).toBe("open");
    expect(g?.pct).toBe(75);
  });

  it("达标且 passed 含 topping → open 步，不再提浇头小步", () => {
    const s = fresh();
    s.recipe.noodle[3] = 100;
    const g = goalFor(s, ["taste", "topping"]);
    expect(g?.stepId).toBe("open");
    expect(g?.sub).toContain("已够 70");
  });

  it("营业中 0 碗 → first20 步，无 CTA，文案含 已卖 0 / 20", () => {
    const s = fresh();
    s.phase = "open";
    s.flow.servedToday = 0;
    const g = goalFor(s, []);
    expect(g?.stepId).toBe("first20");
    expect(g?.text).toBe("今天卖够 20 碗（已卖 0 / 20）");
    expect(g?.cta).toBeNull();
    expect(g?.act).toBeNull();
  });

  it("营业中 20 碗 → first20 满分 100", () => {
    const s = fresh();
    s.phase = "open";
    s.flow.servedToday = 20;
    const g = goalFor(s, []);
    expect(g?.pct).toBe(100);
    expect(g?.text).toContain("已卖 20 / 20");
  });

  it("打烊（closing）→ 无步骤目标，文案说打烊", () => {
    const s = fresh();
    s.phase = "closing";
    const g = goalFor(s, []);
    expect(g?.stepId).toBeNull();
    expect(g?.text).toContain("打烊");
    expect(g?.cta).toBeNull();
  });
});

describe("MB76 coachFor —— 就地教练", () => {
  it("初始局：锚 recipe 页签，指向默认「调味」页的 soup:0；MB80′ 短句带差值/方向/目标值", () => {
    const c = coachFor(fresh(), []);
    expect(c?.tab).toBe("recipe");
    expect(c?.selector).toBe('[data-param="soup:0"]');
    expect(c?.text).toContain("酸笋发酵");
    expect(c?.text).toContain("还差 2 分到 70");
    expect(c?.text).toContain("往右拉到 60");
    expect(c?.text).toContain("68→71");
    expect([...(c?.text ?? "")].length).toBeLessThanOrEqual(40);
  });

  it("旧 passed 不盖过当前分数：68 分仍指向调味滑杆，一次只给一个 selector", () => {
    const c = coachFor(fresh(), ["taste"]);
    expect(c?.selector).toBe('[data-param="soup:0"]');
    expect(c?.selectors ?? [c!.selector]).toEqual(['[data-param="soup:0"]']);
    expect(c?.text).toContain("还差 2 分");
    expect(c?.tab).toBe("recipe");
  });

  it("已加一枚浇头且达标：主行动已是开门；goal 仍记 1 / 2 进度但只亮开门一枚", () => {
    const s = fresh();
    s.recipe.noodle[3] = 100;
    s.recipe.toppings = ["top.sourbamboo"];
    const c = coachFor(s, ["taste"]);
    expect(c?.selector).toBe("[data-openpill]");
    expect(c?.selectors ?? [c!.selector]).toEqual(["[data-openpill]"]);
    expect(goalFor(s, [])?.sub).toContain("1 / 2");
  });

  it("浇头齐且达标、没点过 open：锚开门营业按钮", () => {
    const s = fresh();
    s.recipe.noodle[3] = 100;
    s.recipe.toppings = ["top.sourbamboo", "top.douchi"];
    const c = coachFor(s, ["taste", "topping"]);
    expect(c?.selector).toBe("[data-openpill]");
    expect(c?.text).toContain("开门营业");
  });

  it("营业中（open）不再摆教练（目标条已写碗数）", () => {
    const s = fresh();
    s.phase = "open";
    expect(coachFor(s, [])).toBeNull();
  });
});

describe("MB76 结构守卫（源码钉住）", () => {
  it("GoalStepId 只剩四步，没有 price 步", () => {
    expect(GUIDE_TS).toContain('export type GoalStepId = "taste" | "topping" | "open" | "first20";');
    const m = /export type GoalStepId = ([^;]+);/.exec(GUIDE_TS);
    expect(m?.[1]).not.toContain("price");
  });

  it("pane 内挂载：dataset.guideInPane + 面板重渲补回 + 子树观察", () => {
    expect(GUIDE_TS).toMatch(/coach\.dataset\.guideInPane = on \? "1" : "0"/);
    expect(GUIDE_TS).toMatch(/mutationObs\.observe\(hudRoot, \{ childList: true, subtree: true \}\);/);
    expect(GUIDE_TS).toMatch(/paneNow\.insertBefore\(coach, paneNow\.firstChild\)/);
    expect(GUIDE_CSS).toContain('.guide-coach[data-guide-in-pane="1"]');
    expect(GUIDE_CSS).toContain(".guide-coach .gc-btn[hidden]{display:none}");
  });

  it("目标条与教练带自己的选择器，panel 关闭时 HUD 目标走 root 查找", () => {
    expect(GUIDE_TS).toContain("data-guide-goal");
    expect(GUIDE_TS).toContain("data-guide-coach-text");
    expect(GUIDE_TS).toContain("root.querySelector<HTMLElement>(pick.selector)");
  });
});
