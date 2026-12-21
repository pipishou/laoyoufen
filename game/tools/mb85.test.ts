/*
  批 MB85′（方案 A · 批 5/5）· 制作简化 + 收口 · 副窗2 / fork52 的单测。

  要点：
  ① 默认落点：无参 → 日循环壳；只有 ?mode=classic 才回老主线。
  ② 新手默认三件：价 ¥10 / 酸笋+豆豉 / 「跟教练调」一键到 70+（复用 guide.bestSlider，不碰 sim）。
  ③ 三臂：?arm=A|B|C 覆盖、localStorage 持久化、可选添火 A=0 / B=2 / C=3、本地埋点 laoyou.ai.experiment。
  ④ DOM 接线用源码断言钉住（game/ 无 jsdom，真 DOM 由 tools/gate/mb85_probe.py 验）。
*/
import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { resolveMode, modeHref } from "../src/flow/mode";
import {
  ARM_FIRE_MAX,
  ARM_KEY,
  EXPERIMENT_KEY,
  armFireMax,
  assignArm,
  dateKey,
  fnv32,
  logExperiment,
  readExperiment,
  resolveArm,
} from "../src/flow/experiment";
import {
  GUIDE_RECORD_KEY,
  NEWBIE_PRICE,
  NEWBIE_SCORE_GOAL,
  NEWBIE_TOPPINGS,
  applyNewbieDefaults,
  coachTune,
  defaultsCardHtml,
  isNewbieDay,
} from "../src/flow/defaults";
import { normalizeDailySave, DAILY_SAVE_KEY } from "../src/flow/shell";
import { fireOnce, runDay } from "../src/flow/runDay";
import { morningTemplate, setAiName, aiNameOf } from "../src/flow/template";
import { pickCards } from "../src/flow/cards";
import { scoreOf } from "../src/sim/dish";
import { createInitialState, openShop } from "../src/sim/state";

const GAME = new URL("..", import.meta.url);
const read = (rel: string): string => readFileSync(new URL(rel, GAME), "utf8");
const stripComments = (src: string): string =>
  src.replace(/\/\*[\s\S]*?\*\//g, "").replace(/^\s*\/\/.*$/gm, "");
const SHELL_TS = stripComments(read("src/flow/shell.ts"));
const MAIN_TS = stripComments(read("src/main.ts"));
const SHELL_CSS = read("src/flow/shell.css");

function memStorage(): Storage {
  const m = new Map<string, string>();
  return {
    get length() {
      return m.size;
    },
    clear: () => m.clear(),
    getItem: (k: string) => (m.has(k) ? (m.get(k) as string) : null),
    key: (i: number) => Array.from(m.keys())[i] ?? null,
    removeItem: (k: string) => {
      m.delete(k);
    },
    setItem: (k: string, v: string) => {
      m.set(k, String(v));
    },
  };
}

function fresh(seed = "mb85-test"): ReturnType<typeof createInitialState> {
  const s = createInitialState(seed, 20261221);
  s.phase = "prep";
  openShop(s);
  return s;
}

describe("MB85′ resolveMode · 默认进日循环壳，classic 才回旧主线", () => {
  it("无参 / 空串 / daily / 未知值 全部落到 daily", () => {
    expect(resolveMode("")).toBe("daily");
    expect(resolveMode("?")).toBe("daily");
    expect(resolveMode("?mode=daily")).toBe("daily");
    expect(resolveMode("?mode=")).toBe("daily");
    expect(resolveMode("?mode=DAILY")).toBe("daily");
    expect(resolveMode("?mode=other&x=1")).toBe("daily");
  });

  it("只有显式 ?mode=classic 才回 classic（大小写严格）", () => {
    expect(resolveMode("?mode=classic")).toBe("classic");
    expect(resolveMode("?x=2&mode=classic&runspeed=900")).toBe("classic");
    expect(resolveMode("?mode=Classic")).toBe("daily");
  });

  it("modeHref：改 mode、保留其它参数、可带 hash", () => {
    expect(modeHref("classic", "?x=2&mode=daily&runspeed=900", "/", "#recipe")).toBe(
      "/?x=2&mode=classic&runspeed=900#recipe",
    );
    expect(modeHref("classic", "", "/index.html")).toBe("/index.html?mode=classic");
    expect(modeHref("daily", "?mode=classic&a=1", "/", "#recipe")).toBe("/?mode=daily&a=1#recipe");
  });
});

describe("MB85′ 三臂（A=0 / B=2 / C=3 次可选添火）", () => {
  it("armFireMax 数值表与 ARM_FIRE_MAX 一致", () => {
    expect(ARM_FIRE_MAX).toEqual({ A: 0, B: 2, C: 3 });
    expect(armFireMax("A")).toBe(0);
    expect(armFireMax("B")).toBe(2);
    expect(armFireMax("C")).toBe(3);
  });

  it("assignArm 同 seed 同组，且各臂都能分到", () => {
    expect(assignArm("2026-12-21|p-abc")).toBe(assignArm("2026-12-21|p-abc"));
    const seen = new Set<string>();
    for (let i = 0; i < 200; i += 1) seen.add(assignArm(`seed-${i}`));
    expect([...seen].sort()).toEqual(["A", "B", "C"]);
    expect(typeof fnv32("x")).toBe("number");
    expect(dateKey(1766300000000)).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  });

  it("resolveArm：?arm=C 覆盖并持久化；之后无参读回持久化的组", () => {
    const st = memStorage();
    const first = resolveArm(st, "?arm=C", "p1", 1766300000000);
    expect(first).toBe("C");
    expect(st.getItem(ARM_KEY)).toBe("C");
    expect(resolveArm(st, "", "p1", 1766300000000 + 86400000 * 9)).toBe("C");
  });

  it("resolveArm：无参数按日期+seed 确定性分组并写入；非法 ?arm 不生效", () => {
    const a = memStorage();
    const b = memStorage();
    const armA = resolveArm(a, "", "p1", 1766300000000);
    const armB = resolveArm(b, "?arm=Z&arm=9", "p1", 1766300000000);
    expect(armA).toBe(armB);
    expect(armA).toBe(assignArm(`${dateKey(1766300000000)}|p1`));
    expect(a.getItem(ARM_KEY)).toBe(armA);
    expect(b.getItem(ARM_KEY)).toBe(armB);
  });

  it("本地埋点写入 laoyou.ai.experiment，最多留最近 200 条", () => {
    const st = memStorage();
    logExperiment(st, "B", "pick", { day: 1, cardId: "open_regular" });
    let arr = readExperiment(st);
    expect(arr.length).toBe(1);
    expect(arr[0]).toMatchObject({ arm: "B", event: "pick", day: 1, cardId: "open_regular" });
    expect(typeof arr[0].t).toBe("number");
    for (let i = 0; i < 250; i += 1) logExperiment(st, "A", "x", { i });
    arr = readExperiment(st);
    expect(arr.length).toBe(200);
    expect(arr[arr.length - 1].i).toBe(249);
    expect(st.getItem(EXPERIMENT_KEY)).toBeTruthy();
  });

  it("fireOnce / runDay 按 fireMax 放行：A 档 0 + 头顶 3 次封顶；默认仍是 2 次", () => {
    const s = fresh("fire");
    const before = JSON.stringify(s);
    const one = fireOnce(s, 0, 3);
    expect(one.used).toBe(true);
    expect(JSON.stringify(s)).toBe(before);
    const capB = fireOnce(s, 2, 2);
    expect(capB.used).toBe(false);
    expect(capB.label).toContain("两次");
    const capC = fireOnce(s, 3, 3);
    expect(capC.used).toBe(false);
    expect(capC.label).toContain("三次");
    expect(capC.state).toBe(s);
    const zero = fireOnce(s, 0, 0);
    expect(zero.used).toBe(false);
    expect(JSON.stringify(s)).toBe(before);

    const plain = runDay(s, "open_regular");
    const same = runDay(s, "open_regular", { fireMax: 2 });
    expect(JSON.stringify(plain)).toBe(JSON.stringify(same));
    expect(plain.firesApplied).toBe(0);
    // 默认上限仍是 2：fireUsed=3 与 fireUsed=2 结果一致（第 3 把不放）
    const d3 = runDay(s, "open_regular", { fireUsed: 3 });
    const d2 = runDay(s, "open_regular", { fireUsed: 2 });
    expect(d3.firesApplied).toBe(d2.firesApplied);
    expect(d3.firesApplied).toBeLessThanOrEqual(2);
    // C 臂上限 3：与手动 fireOnce 链式放行结果一致，且不少于默认上限
    let chainState = s;
    let chainN = 0;
    for (let i = 0; i < 3; i += 1) {
      const f = fireOnce(chainState, chainN, 3);
      if (!f.used) break;
      chainState = f.state;
      chainN += 1;
    }
    const c3 = runDay(s, "open_regular", { fireUsed: 3, fireMax: 3 });
    expect(c3.firesApplied).toBe(chainN);
    expect(c3.firesApplied).toBeGreaterThanOrEqual(d3.firesApplied);
    expect(c3.firesApplied).toBeLessThanOrEqual(3);
    // A 臂：fireMax=0 一次都不添，牌照常跑完
    const a0 = runDay(s, "open_regular", { fireUsed: 0, fireMax: 0 });
    expect(a0.firesApplied).toBe(0);
    expect(a0.report.day).toBe(1);
  });

  it("normalizeDailySave：旧存档 fireUsed=2 保留，C 臂 3 也认，越界夹到 0..3", () => {
    const s = fresh("norm");
    const base = { v: 1, day: 1, act: "morning", planId: null, startedAt: null, fireUsed: 2, report: null };
    expect(normalizeDailySave(base, s).fireUsed).toBe(2);
    expect(normalizeDailySave({ ...base, fireUsed: 3 }, s).fireUsed).toBe(3);
    expect(normalizeDailySave({ ...base, fireUsed: 9 }, s).fireUsed).toBe(3);
    expect(normalizeDailySave({ ...base, fireUsed: -4 }, s).fireUsed).toBe(0);
  });
});

describe("MB85′ 新手默认三件", () => {
  it("applyNewbieDefaults：价 10 + 酸笋豆豉 + 写回菜单，幂等；不改汤/粉滑杆", () => {
    const s = fresh("defaults");
    const soup0 = [...s.recipe.soup];
    const noodle0 = [...s.recipe.noodle];
    expect(applyNewbieDefaults(s)).toBe(true);
    expect(s.price).toBe(NEWBIE_PRICE);
    expect(s.menu[0].price).toBe(NEWBIE_PRICE);
    for (const id of NEWBIE_TOPPINGS) expect(s.recipe.toppings).toContain(id);
    expect(s.recipe.toppings).toContain("top.sourbamboo");
    expect(s.recipe.toppings).toContain("top.douchi");
    expect([...s.recipe.soup]).toEqual(soup0);
    expect([...s.recipe.noodle]).toEqual(noodle0);
    const again = JSON.stringify(s);
    expect(applyNewbieDefaults(s)).toBe(false);
    expect(JSON.stringify(s)).toBe(again);
  });

  it("isNewbieDay：只认「无日循环档 + 无引导记录 + 第 1 天 + 非 setup」", () => {
    const s = fresh("newbie");
    expect(isNewbieDay(memStorage(), s, DAILY_SAVE_KEY)).toBe(true);
    const withDaily = memStorage();
    withDaily.setItem(DAILY_SAVE_KEY, "{}");
    expect(isNewbieDay(withDaily, s, DAILY_SAVE_KEY)).toBe(false);
    const withGuide = memStorage();
    withGuide.setItem(GUIDE_RECORD_KEY, '{"done":1}');
    expect(isNewbieDay(withGuide, s, DAILY_SAVE_KEY)).toBe(false);
    const old = fresh("old");
    old.day = 12;
    expect(isNewbieDay(memStorage(), old, DAILY_SAVE_KEY)).toBe(false);
    const setup = fresh("setup");
    setup.phase = "setup";
    expect(isNewbieDay(memStorage(), setup, DAILY_SAVE_KEY)).toBe(false);
  });

  it("老档（day 12 / 带引导记录）不会被默认三件动到：价格、配方原样", () => {
    const old = fresh("old2");
    old.day = 12;
    old.price = 14;
    old.menu[0].price = 14;
    const before = JSON.stringify(old);
    const st = memStorage();
    st.setItem(GUIDE_RECORD_KEY, "{}");
    expect(isNewbieDay(st, old, DAILY_SAVE_KEY)).toBe(false);
    expect(JSON.stringify(old)).toBe(before);
    expect(old.price).toBe(14);
  });

  it("coachTune：一键把 68 拨到 71（>=70），再点不动；已 >=70 的档不动", () => {
    const s = fresh("coach");
    applyNewbieDefaults(s);
    const before = Math.round(scoreOf(s).total);
    expect(before).toBeLessThan(NEWBIE_SCORE_GOAL);
    const r = coachTune(s);
    expect(r.changed).toBe(true);
    expect(r.before).toBe(before);
    expect(r.after).toBeGreaterThanOrEqual(NEWBIE_SCORE_GOAL);
    expect(Math.round(scoreOf(s).total)).toBe(r.after);
    expect(r.after).toBe(71);
    expect(r.label.length).toBeGreaterThan(0);
    expect(s.menu[0].soup?.[0] ?? s.recipe.soup[0]).toBe(s.recipe.soup[0]);
    const snap = JSON.stringify(s);
    const again = coachTune(s);
    expect(again.changed).toBe(false);
    expect(again.before).toBe(again.after);
    expect(JSON.stringify(s)).toBe(snap);
  });

  it("defaultsCardHtml：三行各有当前值 + 教练链接（flow-coach / role=link）+ 无滑杆", () => {
    const s = fresh("card");
    applyNewbieDefaults(s);
    const before = defaultsCardHtml(s);
    expect(before).toContain('data-flow-defaults');
    expect(before).toMatch(/data-flow-score="\d+"/);
    expect(before).toContain('data-flow-default="taste"');
    expect(before).toContain('data-flow-default="price"');
    expect(before).toContain('data-flow-default="toppings"');
    expect(before).toContain("data-flow-coach");
    expect(before).toContain('data-act="flow-coach"');
    expect(before).toContain('role="link"');
    expect(before).not.toContain('type="range"');
    expect(before).not.toContain("<input");
    expect(before).toContain(`¥${NEWBIE_PRICE}`);
    expect(before).toContain("酸笋");
    expect(before).toContain("豆豉");
    expect(before).toContain("还差");
    coachTune(s);
    const after = defaultsCardHtml(s);
    expect(after).toContain("够 70 了");
    expect(after).toContain("已调好");
    const m = /data-flow-score="(\d+)"/.exec(after);
    expect(m && Number(m[1])).toBeGreaterThanOrEqual(70);
  });
});

describe("MB85′ 接线：main.ts / shell.ts / shell.css 源码断言", () => {
  it("main.ts：默认 daily、classic 设置里「交给阿莫」、#recipe 开配方页签", () => {
    expect(MAIN_TS).toContain('resolveMode(window.location.search) === "daily"');
    expect(MAIN_TS).not.toContain('get("mode") === "daily"');
    expect(MAIN_TS).toContain("installClassicReturn()");
    expect(MAIN_TS).toContain("data-hand-amo");
    expect(MAIN_TS).toContain('modeHref("daily"');
    expect(MAIN_TS).toContain('window.location.hash === "#recipe"');
    expect(MAIN_TS).toContain('p.open("recipe")');
  });

  it("shell.ts：晨报默认三件卡 + 老手艺/自己看店入口 + 三臂限火 + 顶替旧 2 次硬编码", () => {
    expect(SHELL_TS).toContain("defaultsCardHtml(state)");
    expect(SHELL_TS).toContain('data-flow-cta="craft"');
    expect(SHELL_TS).toContain('data-flow-effort="classic"');
    expect(SHELL_TS).toContain('modeHref("classic"');
    expect(SHELL_TS).toContain('"#recipe"');
    expect(SHELL_TS).toContain("flow-coach");
    expect(SHELL_TS).toContain("flow-craft");
    expect(SHELL_TS).toContain("flow-effort-classic");
    expect(SHELL_TS).toContain("resolveArm(storage");
    expect(SHELL_TS).toContain("armFireMax(arm)");
    expect(SHELL_TS).toContain("const fireMax = armFireMax(arm)");
    expect(SHELL_TS).toContain("fireMax > 0");
    expect(SHELL_TS).not.toContain("save.fireUsed >= 2");
    expect(SHELL_TS).not.toContain("Math.max(0, 2 - save.fireUsed)");
    expect(SHELL_TS).not.toContain('type="range"');
  });

  it("shell.css：默认三件卡与回头路都有 >=44px 触控面积、字号走 --t-0", () => {
    expect(SHELL_CSS).toContain(".daily-defaults");
    expect(SHELL_CSS).toContain(".daily-default-link");
    expect(SHELL_CSS).toContain("min-height: max(44px, calc(44px * var(--stage-inv, 1)))");
    expect(SHELL_CSS).toContain(".pref-amo");
    expect(SHELL_CSS).toContain("font-size: var(--t-0)");
  });
});

describe("MB85′ 改名生效（阿莫 → 自定义 2–4 字，1/5 字回落阿莫）", () => {
  it("setAiName：阿明 2 字生效，晨报模板用新名且不再出现阿莫", () => {
    const st = memStorage();
    expect(setAiName("阿明", st)).toBe("阿明");
    expect(aiNameOf(st)).toBe("阿明");
    const s = fresh("rename");
    const cardIds = pickCards(s).map((c) => c.id);
    const t = morningTemplate(
      {
        day: 1,
        weather: "平常天",
        phase: "prep",
        served: 0,
        revenue: 0,
        cost: 0,
        cash: s.cash,
        cashDelta: 0,
        score: 0,
        topDish: "老友粉",
        newRegulars: 0,
        lostMain: "",
        events: [],
        memory: [],
        settledMonth: false,
        notices: [],
      },
      "阿明",
    );
    expect(t.greet).toContain("阿明");
    expect(t.greet).not.toContain("阿莫");
    expect(cardIds.length).toBeGreaterThan(0);
  });

  it("setAiName：1 字与 5 字都回落阿莫", () => {
    const st = memStorage();
    expect(setAiName("明", st)).toBe("阿莫");
    expect(aiNameOf(st)).toBe("阿莫");
    expect(setAiName("阿明大厨子", st)).toBe("阿莫");
    expect(aiNameOf(st)).toBe("阿莫");
  });
});
