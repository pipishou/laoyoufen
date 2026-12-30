import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";
import {
  absDayOf,
  absMinuteOf,
  FRENZY_SPAWN_BOOST,
  SHIFT_PULL_BOOST,
  SHIFT_PULL_COST,
  SHIFT_PULL_MINUTES,
  SHIFT_SERVE_BOOST,
  SHIFT_SERVE_MINUTES,
  shiftActive,
  shiftCheck,
  shiftStart,
  shiftUsedToday,
  type ShiftFlowState,
} from "../src/sim/frenzy";
import { createInitialState, type GameState } from "../src/sim/state";

/**
 * 批 MB21′（副窗1）结构契约：营业期从「只有一个开热卖」变成三个动作。
 *
 * 本批六条缺口里，四条是**接线**问题（P899 / P905 / P906 / P908），行为测试
 * 抓不到「谁在什么时候调了谁」：按钮点得动、替身也会按，但如果替身**每分钟**
 * 都去试一次（P899 的 105,714 次），或者 UI 与替身各走一条平行实现（P908），
 * 单元测试照样全绿。所以这里逐个钉住调用顺序、单一入口、状态存哪儿。
 *
 * 约定：读源码一律先把 CRLF 归一成 LF（`hud.css` 是纯 CRLF，按 `\n` 拼锚点会 miss）。
 */

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..");

function src(rel: string): string {
  return readFileSync(resolve(ROOT, rel), "utf8").replace(/\r\n/g, "\n");
}

/** 去掉整行 `//` 注释（注释里也会写要断言的字符串，踩过假绿）。 */
function codeOnly(text: string): string {
  return text
    .split("\n")
    .filter((line) => !line.trimStart().startsWith("//"))
    .join("\n");
}

/** 去掉 `/* … *\/` 块注释（CSS 与 TS 都靠它）。 */
function stripBlocks(text: string): string {
  return text.replace(/\/\*[\s\S]*?\*\//g, "");
}

function count(hay: string, needle: string): number {
  return hay.split(needle).length - 1;
}

/** 取一条 CSS 规则的函数体（第一个 `{` 到配平的 `}`）。 */
function ruleOf(css: string, selector: string): string {
  const at = css.indexOf(selector);
  expect(at, `找不到选择器 ${selector}`).toBeGreaterThan(-1);
  const open = css.indexOf("{", at);
  let depth = 0;
  for (let i = open; i < css.length; i += 1) {
    if (css[i] === "{") depth += 1;
    else if (css[i] === "}") {
      depth -= 1;
      if (depth === 0) return css.slice(open + 1, i);
    }
  }
  throw new Error(`规则 ${selector} 没收口`);
}

const FRENZY = codeOnly(src("src/sim/frenzy.ts"));
const STANDIN = codeOnly(src("src/sim/standin.probe.ts"));
const HUD = codeOnly(src("src/ui/hud.ts"));
const MAIN = codeOnly(src("src/main.ts"));
const WB = codeOnly(src("src/ui/classicWorkbench.ts"));
const STATE = src("src/sim/state.ts");
const SAVE = src("src/sim/save.ts");
const CSS = stripBlocks(src("src/ui/hud.css"));

describe("mb21b · 营业期三个动作（P905 / P906 / P908 / P899）", () => {
  it("1. 三个动作的 API 都在，门槛与花费各只有一处定义", () => {
    for (const fn of ["shiftCheck(", "shiftStart(", "shiftActive(", "shiftUsedToday(", "peakLeadAt("]) {
      expect(FRENZY, `frenzy.ts 缺 ${fn}`).toContain(`export function ${fn}`);
    }
    expect(count(FRENZY, "SHIFT_PULL_COST =")).toBe(1);
    expect(count(FRENZY, "SHIFT_SERVE_MINUTES =")).toBe(1);
    expect(count(FRENZY, "SHIFT_PULL_MINUTES =")).toBe(1);
    expect(count(FRENZY, "PEAK_LEAD_MIN =")).toBe(1);
    // 界面不许自己再写一遍钱：`¥30` 只能来自 SHIFT_PULL_COST
    expect(HUD).not.toContain("¥30");
    expect(HUD).toContain("¥${SHIFT_PULL_COST}");
  });

  it("2. 写热卖状态的地方只有 startFrenzy 一个（自动与手动同一个入口）", () => {
    expect(count(FRENZY, "f.until =")).toBe(1);
    expect(count(FRENZY, "f.restUntil =")).toBe(1);
    expect(count(FRENZY, "f.count += 1")).toBe(1);
    expect(count(FRENZY, "f.gauge = 0")).toBe(1);
    // 定义一次 + frenzyTick 调一次 + frenzyManualStart 调一次
    expect(count(FRENZY, "startFrenzy(")).toBeGreaterThanOrEqual(3);
    expect(FRENZY).toMatch(/return\s*\{?\s*triggered: true/);
  });

  it("3. 高峰窗口是常量 + 有依据（P906）", () => {
    expect(FRENZY).toContain("PEAK_MINUTES: readonly number[] = [30, 90]");
    expect(FRENZY).toContain("PEAK_LEAD_MIN = 12");
    // 「为什么是这两段」「为什么 12 分钟」必须留下依据，否则下一个人会当成魔法数改掉
    expect(src("src/sim/frenzy.ts")).toContain("DAYPART_CHANCE");
    const body = FRENZY.slice(FRENZY.indexOf("export function peakLeadAt("));
    expect(body.slice(0, 400)).toContain("PEAK_LEAD_MIN");
    expect(body.slice(0, 400)).toContain("PEAK_MINUTES");
  });

  it("4. 替身先问「能不能按」再按，而且只在高峰前（P899）", () => {
    const ask = STANDIN.indexOf("frenzyManualCheck(s)");
    const press = STANDIN.indexOf("frenzyManualStart(s)");
    expect(ask, "替身里没有 frenzyManualCheck(s)").toBeGreaterThan(-1);
    expect(press, "替身里没有 frenzyManualStart(s)").toBeGreaterThan(-1);
    expect(ask, "替身没先问就按（P899 的病根）").toBeLessThan(press);
    // 只许有一个按压点：两个就是平行实现
    expect(count(STANDIN, "frenzyManualStart(")).toBe(1);
    // 按压那一行必须把 `.ok` 与它串在一起（拿了 check 却不看 ok = 白问）
    const pressLine = STANDIN.split("\n").find((l) => l.includes("frenzyManualStart(s)")) || "";
    expect(pressLine).toContain(".ok &&");
    // 高峰窗口必须是前置条件的一部分（P906）
    const gateLine = STANDIN.split("\n").find((l) => l.includes("peakLeadAt(s.flow.minuteOfDay)")) || "";
    expect(gateLine, "替身没看时段（P906）").toContain("FRENZY_MANUAL_MIN");
    // 端碗也要走同一个「先问再按」的姿势
    expect(STANDIN.indexOf('shiftCheck(s, "serve").ok')).toBeLessThan(STANDIN.indexOf('shiftStart(s, "serve")'));
  });

  it("5. UI 与替身走同一个 sim 入口，且都出声（P908）", () => {
    expect(HUD).toContain("frenzyManualStart(lastState)");
    expect(HUD).toContain("shiftStart(lastState, kind)");
    expect(HUD).toContain('onShiftAction?: (kind: "serve" | "pull", paidYuan: number) => void');
    // 主窗收口：两个回调都在 main.ts 的 mountHud 里接上，且都调 playSfx
    expect(MAIN).toContain("onFrenzyManual:");
    expect(MAIN).toContain("onShiftAction:");
    const from = MAIN.indexOf("onFrenzyManual:");
    const scope = MAIN.slice(from, from + 1400);
    expect(scope).toContain("onShiftAction:");
    expect(count(scope, "playSfx(")).toBeGreaterThanOrEqual(2);
  });

  it("6. HUD 上看得见剩余次数，且每帧无条件重写（不吃 key 缓存）", () => {
    // MB109′（P1432）：今日动作计数与 tooltip 改由只读 VM left.hot 提供，HUD 只消费 hotVm.tooltip。
    expect(WB).toContain("今日动作");
    expect(WB).toContain("${actsUsed}/3");
    expect(HUD).toContain("el.frenzytxt.title = hotVm.tooltip;");
    expect(HUD).toContain("el.fzserve.hidden = !fzOpenPhase");
    expect(HUD).toContain("el.fzpull.hidden = !fzOpenPhase");
    // 三枚按钮都在模板里，且默认 hidden（营业前不许露）
    const tpl = HUD.slice(HUD.indexOf("data-fzacts"));
    for (const sel of ["data-frenzy-open", 'data-shift="serve"', 'data-shift="pull"']) {
      const at = tpl.indexOf(sel);
      expect(at, `模板缺 ${sel}`).toBeGreaterThan(-1);
      expect(tpl.slice(Math.max(0, at - 120), at + 120)).toContain("hidden");
    }
  });

  it("7. 新状态挂在 flow 上 —— save 的归一化会逐字段重建 frenzy（P905 的坑）", () => {
    expect(FRENZY).toContain("interface ShiftFlowState");
    expect(FRENZY).toContain("function shiftFlow(");
    // 一旦把 serveDay 写进 state.ts / save.ts，就会「今天按过、读档又能按」
    expect(STATE).not.toContain("serveDay");
    expect(SAVE).not.toContain("serveDay");
    expect(STATE).not.toContain("pullUntil");
    expect(SAVE).not.toContain("pullUntil");
  });

  it("8. CSS：地板仍只来自 --tap-floor，竖屏横排，新块不靠 !important", () => {
    expect(ruleOf(CSS, ".fzacts {")).toContain("pointer-events: auto");
    const portrait = ruleOf(CSS, 'html[data-stage="portrait"] #right .frenzy .fzacts {');
    expect(portrait).toContain("flex-direction: row");
    expect(CSS).toContain("min-height: var(--tap-floor");
    // 只查本批新加的那一段（仓库别处早就有 !important，不归本批管）
    const tail = CSS.slice(CSS.indexOf(".fzacts {"));
    expect(tail).not.toContain("!important");
  });
});

/**
 * 行为契约（不是源码字符串）：两个新动作的门槛与代价。
 *
 * 为什么放在 `tools/` 而不是 `src/sim/frenzy.test.ts`：本批任务书 §四 的文件
 * 所有权里 `frenzy.test.ts` **不在白名单**（兄弟窗同时在改 sim），所以新动作的
 * 行为测试写在白名单允许的新文件里 —— 一样跑真函数，不碰那个文件。
 */
describe("营业期动作的行为契约", () => {
  function fresh() {
    const s = createInitialState("mb21b", 2026);
    s.phase = "open";
    return s;
  }

  function queueOne(s: GameState) {
    // 只用到 `status`：`shiftCheck()` 数的是 waiting 的条数
    s.flow.customers.push({ status: "waiting" } as unknown as (typeof s.flow.customers)[number]);
  }

  it("9. 端碗：没人排队不许按；按下记当天名额，同日二次「今天用过了」", () => {
    const s = fresh();
    expect(shiftCheck(s, "serve").block).toBe("empty");
    queueOne(s);
    const first = shiftStart(s, "serve");
    expect(first.started).toBe(true);
    expect(first.paidYuan).toBe(0);
    const flow = s.flow as typeof s.flow & ShiftFlowState;
    expect(flow.serveDay).toBe(absDayOf(s));
    expect(flow.serveUntil).toBe(absMinuteOf(s) + SHIFT_SERVE_MINUTES);
    expect(shiftActive(s, "serve")).toBe(true);
    queueOne(s);
    expect(shiftCheck(s, "serve").block).toBe("used");
    expect(shiftStart(s, "serve").started).toBe(false);
  });

  it("10. 招呼：钱不够不扣钱也不占用名额；够则扣 SHIFT_PULL_COST 并起 60 分钟", () => {
    const s = fresh();
    s.cash = SHIFT_PULL_COST - 1;
    expect(shiftCheck(s, "pull").block).toBe("cash");
    expect(shiftStart(s, "pull").started).toBe(false);
    expect(s.cash).toBe(SHIFT_PULL_COST - 1);
    expect(shiftUsedToday(s, "pull")).toBe(false);

    s.cash = 1000;
    const res = shiftStart(s, "pull");
    expect(res.started).toBe(true);
    expect(res.paidYuan).toBe(SHIFT_PULL_COST);
    expect(s.cash).toBe(1000 - SHIFT_PULL_COST);
    const flow = s.flow as typeof s.flow & ShiftFlowState;
    expect(flow.pullUntil).toBe(absMinuteOf(s) + SHIFT_PULL_MINUTES);
    expect(shiftCheck(s, "pull").block).toBe("used");
  });

  it("11. 事件 / 日结 / 不在店里挡住；phase 由 UI 藏（sim 没有 not-open 这一档，见文档 P924）", () => {
    const s = fresh();
    queueOne(s);
    s.events.pending = { id: "x" } as unknown as typeof s.events.pending;
    expect(shiftCheck(s, "serve").block).toBe("event");
    s.events.pending = null;
    s.dayReport = { revenue: 0 } as unknown as typeof s.dayReport;
    expect(shiftCheck(s, "serve").block).toBe("report");
    s.dayReport = null;
    s.arena = { round: 1 } as unknown as typeof s.arena;
    expect(shiftCheck(s, "serve").block).toBe("away");
    s.arena = null;
    expect(shiftCheck(s, "serve").ok).toBe(true);
    // 现状钉住：`ShiftBlock` 里**没有** not-open —— 营业前是 UI 把按钮 hidden 掉，
    // 从控制台直接调 `shiftStart()` 在 prep 也能起（P924，本批不改语义）。
    // （`frenzyManualCheck` 有 not-open，所以只能裁 `ShiftBlock` 那一段来断言。）
    const blockUnion = FRENZY.slice(FRENZY.indexOf("export type ShiftBlock ="));
    expect(blockUnion.slice(0, blockUnion.indexOf(";"))).not.toContain("not-open");
    s.phase = "prep";
    expect(shiftCheck(s, "serve").ok).toBe(true);
  });

  it("12. 倍率不许喧宾夺主：两个动作都 >1 且都不超过热卖本身的 spawn 倍率", () => {
    expect(SHIFT_SERVE_BOOST).toBeGreaterThan(1);
    expect(SHIFT_PULL_BOOST).toBeGreaterThan(1);
    expect(SHIFT_SERVE_BOOST).toBeLessThanOrEqual(FRENZY_SPAWN_BOOST);
    expect(SHIFT_PULL_BOOST).toBeLessThanOrEqual(FRENZY_SPAWN_BOOST);
    expect(SHIFT_PULL_COST).toBeGreaterThan(0);
  });

  it("13. 两个动作各占各的当日名额：用了端碗不影响招呼", () => {
    const s = fresh();
    queueOne(s);
    expect(shiftStart(s, "serve").started).toBe(true);
    expect(shiftCheck(s, "pull").ok).toBe(true);
  });
});
