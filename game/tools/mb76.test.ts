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
  it("初始局：味道 68 < 70 → taste 步，文案带 70 分与 味道 68 / 70", () => {
    const s = fresh();
    expect(scoreOf(s).total).toBe(68);
    const g = goalFor(s, []);
    expect(g?.stepId).toBe("taste");
    expect(g?.text).toBe("做一碗 70 分以上的老友粉（味道 68 / 70）");
    expect(g?.cta).toBe("去配方 ›");
    expect(g?.act).toBe("recipe");
    expect(g?.pct).toBeLessThan(100);
  });

  it("分数 ≥70 → 自动进 topping 步（0 / 2），不再卡在 taste", () => {
    const s = fresh();
    s.recipe.noodle[3] = 100;
    expect(scoreOf(s).total).toBeGreaterThanOrEqual(70);
    const g = goalFor(s, []);
    expect(g?.stepId).toBe("topping");
    expect(g?.text).toBe("点两下浇头加进这碗（0 / 2）");
    expect(g?.cta).toBe("加浇头");
    expect(g?.act).toBe("topping");
  });

  it("passed 含 taste → 哪怕分数没到也往后走（跳过的步不回来烦人）", () => {
    const g = goalFor(fresh(), ["taste"]);
    expect(g?.stepId).toBe("topping");
    expect(g?.text).toBe("点两下浇头加进这碗（0 / 2）");
  });

  it("两枚浇头齐 → open 步，百分比 75", () => {
    const s = fresh();
    s.recipe.noodle[3] = 100;
    s.recipe.toppings = ["top.sourbamboo", "top.douchi"];
    const g = goalFor(s, []);
    expect(g?.stepId).toBe("open");
    expect(g?.text).toBe("开门营业");
    expect(g?.cta).toBe("开门营业 ›");
    expect(g?.act).toBe("open");
    expect(g?.pct).toBe(75);
  });

  it("passed 含 taste + topping → open 步", () => {
    expect(goalFor(fresh(), ["taste", "topping"])?.stepId).toBe("open");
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
  it("初始局：锚 recipe 页签，指向默认「调味」页可见的 soup:0 酸笋发酵滑杆，文案带 味道分 68 → 71（MB79′ 授权改落点）", () => {
    const c = coachFor(fresh(), []);
    expect(c?.tab).toBe("recipe");
    expect(c?.selector).toBe('[data-param="soup:0"]');
    expect(c?.text).toContain("酸笋发酵");
    expect(c?.text).toContain("味道分 68 → 71");
  });

  it("passed taste：指向两枚未加的浇头 chip，文案含 浇头 与 0 / 2", () => {
    const c = coachFor(fresh(), ["taste"]);
    expect(c?.selectors).toEqual(['[data-top="top.sourbamboo"]', '[data-top="top.douchi"]']);
    expect(c?.text).toContain("浇头");
    expect(c?.text).toContain("0 / 2");
    expect(c?.tab).toBeUndefined();
  });

  it("已加一枚浇头：只剩另一枚高亮，文案 1 / 2", () => {
    const s = fresh();
    s.recipe.noodle[3] = 100;
    s.recipe.toppings = ["top.sourbamboo"];
    const c = coachFor(s, ["taste"]);
    expect(c?.selectors).toEqual(['[data-top="top.douchi"]']);
    expect(c?.text).toContain("1 / 2");
  });

  it("浇头齐、没点过 open：锚开门营业按钮", () => {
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
