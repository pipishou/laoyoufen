/*
  批 MB80′ · 首局引导 3.0（还差几分 / 一次只亮一个 / 三个出口）单测。
  goalFor / coachFor 直接跑状态；DOM 行为由 tools/gate/mb80_probe.py 与 mb76_probe.py 真点。
*/
import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { createInitialState } from "../src/sim/state";
import { scoreOf } from "../src/sim/dish";
import { coachFor, goalFor, guideState } from "../src/ui/guide";

const GAME = new URL("..", import.meta.url);
const read = (rel: string): string => readFileSync(new URL(rel, GAME), "utf8").replace(/\r\n/g, "\n");
const TS = read("src/ui/guide.ts");
const CSS = read("src/ui/guide.css");
const fresh = () => {
  const s = createInitialState("p1", 1);
  s.phase = "prep";
  return s;
};
const good = () => {
  const s = fresh();
  s.recipe.soup[0] = 60; // 默认调味页第一根：酸笋发酵 40→60，68→71
  return s;
};

describe("MB80′ goalFor —— 数字差距来自 state", () => {
  it("初始 68 分：目标条文案含 68、70、还差 2 分，gap=2，state=need", () => {
    const s = fresh();
    expect(scoreOf(s).total).toBe(68);
    const g = goalFor(s, []);
    expect(g?.stepId).toBe("taste");
    expect(g?.title).toBe("把味道从 68 调到 70+");
    expect(g?.sub).toBe("还差 2 分");
    expect(g?.text).toBe("把味道从 68 调到 70+ · 还差 2 分");
    expect(g?.gap).toBe(2);
    expect(g?.state).toBe("need");
    expect(g?.cta).toBe("去配方 ›");
    expect(g?.act).toBe("recipe");
  });

  it("真实分数 69：gap 自动变 1，sub 写还差 1 分，不是写死 2", () => {
    let s69 = fresh();
    for (let v = 40; v <= 60; v += 1) {
      const probe = fresh();
      probe.recipe.soup[0] = v;
      if (Math.round(scoreOf(probe).total) === 69) {
        s69 = probe;
        break;
      }
    }
    expect(Math.round(scoreOf(s69).total)).toBe(69);
    const g = goalFor(s69, []);
    expect(g?.gap).toBe(1);
    expect(g?.sub).toBe("还差 1 分");
    expect(g?.text).toContain("69");
    expect(g?.text).not.toContain("还差 2 分");
  });

  it("达标 ≥70：state=ok、含达标，主线 CTA 是开门，不再拦在浇头", () => {
    const s = good();
    expect(scoreOf(s).total).toBeGreaterThanOrEqual(70);
    const g = goalFor(s, []);
    expect(g?.stepId).toBe("open");
    expect(g?.state).toBe("ok");
    expect(g?.title).toBe("达标 · 回主界面开门");
    expect(g?.sub).toContain("再点两枚浇头（0 / 2）");
    expect(g?.cta).toBe("开门营业 ›");
    expect(g?.act).toBe("open");
    expect(g?.gap).toBe(0);
  });

  it("两枚浇头保留为可选进度：0/2 → 1/2 → 加齐后不再提，但底色仍达标", () => {
    const s = good();
    expect(goalFor(s, [])?.sub).toContain("0 / 2");
    s.recipe.toppings = ["top.sourbamboo"];
    expect(goalFor(s, [])?.sub).toContain("1 / 2");
    s.recipe.toppings = ["top.sourbamboo", "top.douchi"];
    const g = goalFor(s, []);
    expect(g?.sub).not.toContain("浇头");
    expect(g?.state).toBe("ok");
    expect(g?.sub).toContain("已够 70");
  });

  it("passed 里有 taste 也不能掩盖当前 68：照实报还差 2 分", () => {
    const g = goalFor(fresh(), ["taste"]);
    expect(g?.stepId).toBe("taste");
    expect(g?.gap).toBe(2);
    expect(g?.state).toBe("need");
  });

  it("营业中进度 n/20 跟 servedToday 走：0 → 7 → 20", () => {
    const s = fresh();
    s.phase = "open";
    s.flow.servedToday = 0;
    const a = goalFor(s, []);
    expect(a?.stepId).toBe("first20");
    expect(a?.state).toBe("progress");
    expect(a?.sub).toBe("已卖 0 / 20");
    expect(a?.gap).toBe(20);
    expect(a?.cta).toBeNull();
    s.flow.servedToday = 7;
    const b = goalFor(s, []);
    expect(b?.sub).toBe("已卖 7 / 20");
    expect(b?.gap).toBe(13);
    expect(b?.text).toContain("7 / 20");
    s.flow.servedToday = 20;
    const c = goalFor(s, []);
    expect(c?.state).toBe("ok");
    expect(c?.gap).toBe(0);
    expect(c?.pct).toBe(100);
    expect(c?.sub).toBe("已卖 20 / 20");
  });

  it("closing 不指路（stepId=null）且 CTA 空", () => {
    const s = fresh();
    s.phase = "closing";
    const g = goalFor(s, []);
    expect(g?.stepId).toBeNull();
    expect(g?.text).toContain("打烊");
    expect(g?.cta).toBeNull();
    expect(g?.act).toBeNull();
  });
});

describe("MB80′ coachFor —— 短句、方向、一次只指一个", () => {
  it("初始 68：只指默认调味页 soup:0，含还差 2 分到 70 / 往右拉到 60 / 68→71，≤40 字", () => {
    const c = coachFor(fresh(), []);
    expect(c?.selector).toBe('[data-param="soup:0"]');
    expect(c?.selectors ?? [c!.selector]).toEqual(['[data-param="soup:0"]']);
    expect(c?.tab).toBe("recipe");
    expect(c?.text).toContain("还差 2 分到 70");
    expect(c?.text).toContain("酸笋发酵");
    expect(c?.text).toContain("往右拉到 60");
    expect(c?.text).toContain("68→71");
    expect([...c!.text].length).toBeLessThanOrEqual(40);
    expect(c?.tabText).toContain("点「配方」");
    expect([...c!.tabText!].length).toBeLessThanOrEqual(40);
  });

  it("旧 passed 不盖过当前分数：68 分仍指调味滑杆", () => {
    const c = coachFor(fresh(), ["taste"]);
    expect(c?.selector).toBe('[data-param="soup:0"]');
    expect(c?.text).toContain("还差 2 分");
  });

  it("达标后：只锚开门营业（即使只加了一枚浇头也先指向开门）", () => {
    const s = good();
    s.recipe.toppings = ["top.sourbamboo"];
    const c = coachFor(s, []);
    expect(c?.selector).toBe("[data-openpill]");
    expect(c?.selectors ?? [c!.selector]).toEqual(["[data-openpill]"]);
    expect(c?.text).toContain("达标");
    expect(c?.text).toContain("开门营业");
    expect(c?.tab).toBeUndefined();
    expect([...c!.text].length).toBeLessThanOrEqual(40);
  });

  it("营业中不摆教练（目标条已经写碗数）", () => {
    const s = fresh();
    s.phase = "open";
    expect(coachFor(s, [])).toBeNull();
  });
});

describe("MB80′ 结构守卫 —— 圈只描边 / 绿达标 / 三出口 / 记忆", () => {
  it("唯一高亮：focusRing 只创建一次、挂 #hud 直下、默认 hidden，mark 只取第一个", () => {
    expect((TS.match(/focusRing\.className = "guide-focus"/g) ?? []).length).toBe(1);
    expect(TS).toContain('focusRing.dataset.guideFocus = ""');
    expect(TS).toContain('focusRing.setAttribute("aria-hidden", "true")');
    expect(TS).toContain("focusRing.hidden = true");
    expect(TS).toContain("root.appendChild(focusRing)");
    expect(TS).toContain("const s = Array.isArray(sel) ? sel[0] : sel");
    expect(TS).toMatch(/mark\("\[data-guide-next\]"\)/);
    expect(TS).toContain("mark(selNow)");
  });

  it("聚焦圈 CSS：绝不接收指针事件，透明底、描边，不靠后加层级数", () => {
    const block = /\.guide-focus\{([\s\S]*?)\}/.exec(CSS)?.[1] ?? "";
    expect(block).toContain("pointer-events:none");
    expect(block).toContain("background:transparent");
    expect(block).toContain("border:3px solid var(--red)");
    expect(block).toContain("z-index:var(--z-guide, 72)");
    expect(CSS).toContain(".guide-focus[hidden][hidden]{display:none}");
  });

  it("目标条两层字 + 达标绿：标题/副文案/绿色 data-state 均在源码与样式里", () => {
    expect(TS).toContain('goal.dataset.guideState = g.state');
    expect(TS).toContain("goal.dataset.guideGap = String(g.gap)");
    expect(TS).toContain("gTitle.textContent = g.title");
    expect(TS).toContain("gSub.textContent = g.sub");
    expect(CSS).toContain('.guide-goal[data-guide-state="ok"]');
    expect(CSS).toContain("background:#4b5b42");
    expect(CSS).toContain(".guide-goal .gg-title");
    expect(CSS).toContain(".guide-goal .gg-sub");
  });

  it("目标条 CTA 一步落调味：先 tab，再选 [data-recipe-sub=taste]，异步再补位", () => {
    expect(TS).toContain("press('[data-tab=\"recipe\"]')");
    expect(TS).toContain('.modal:not([hidden]) [data-recipe-sub="taste"]');
    expect(TS).toContain('sub.getAttribute("aria-selected") !== "true"');
    expect(TS).toContain("ensureTaste");
    expect(TS).toMatch(/setTimeout\(ensureTaste, 70\)/);
    expect(TS).toMatch(/setTimeout\(ensureTaste, 180\)/);
  });

  it("三出口与恢复入口：data-guide-restore、skip→finish、备份 skip 只在 coach 藏起时亮", () => {
    expect(TS).toContain("restore.dataset.guideRestore = \"\"");
    expect(TS).toContain('t.closest("[data-guide-skip]")');
    expect(TS).toContain("gSkip.hidden = !coach.hidden");
    expect(TS).toContain("restore.hidden = false");
    expect(TS).toContain("function finish(): void");
    expect(TS).toContain("save.done = true");
    expect(TS).toContain("save.hidden = false");
    expect(TS).toMatch(/if \(save\.hidden\) \{[\s\S]*?restore\.hidden = false;[\s\S]*?mark\(\);[\s\S]*?return;/);
  });

  it("刷新记忆仍用 laoyou.guide.v2：load 只认 done/passed/hidden，persist 每次写回", () => {
    expect(TS).toContain('const KEY = "laoyou.guide.v2"');
    expect(TS).toContain('typeof v.done === "boolean" && Array.isArray(v.passed)');
    expect(TS).toContain("return { done: v.done, passed: v.passed, hidden: v.hidden === true }");
    expect(TS).toContain("localStorage.setItem(KEY, JSON.stringify(save))");
    expect(guideState()).toEqual({ done: false, passed: [], hidden: false });
  });

  it("首局完成：首20 是条件完成且 finish 会把 goal/coach/restore/focus 全收", () => {
    expect(TS).toContain("done: (s) => s.flow.servedToday >= 20");
    expect(TS).toContain("done: (s) => s.recipe.toppings.length >= 2 || s.phase !== \"prep\"");
    const fin = /function finish\(\): void \{([\s\S]*?)\n  \}/.exec(TS)?.[1] ?? "";
    expect(fin).toContain("goal.hidden = true");
    expect(fin).toContain("coach.hidden = true");
    expect(fin).toContain("restore.hidden = true");
    expect(fin).toContain("mark()");
  });

  it("无障碍/焦点回退：coach 文字节点、aria-hidden 聚焦圈、面板里备选调味页签", () => {
    expect(TS).toContain('data-guide-coach-text');
    expect(TS).toContain("anchoredToTaste");
    expect(TS).toContain('[data-recipe-sub="taste"]');
    expect(TS).toContain('replace(/^点「配方」/, "点「调味」")');
    expect(TS).toContain('coach.dataset.guideMode = "reached"');
  });
});
