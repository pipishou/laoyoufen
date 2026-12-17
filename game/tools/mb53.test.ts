/*
  批 MB53′（解 P1204）· 弹窗期间 toast 计时（藏起来不算时间）· 副窗1 / fork51 的单测。

  `game/` 是 Node 环境（没有 jsdom），所以「剩余毫秒怎么变」抽成了 `src/ui/toast-clock.ts`
  的纯函数，这里直接喂数字；真正那一圈 requestAnimationFrame 与 DOM 接线用源码断言钉住：
    ① 旧的 `window.setTimeout(() => node.remove(), 2800)` 不许再出现；
    ② 新写法必须真的看可见性（getComputedStyle + getClientRects）再递减；
    ③ 最多 3 条、超出顶掉最旧的规则原样保留；
    ④ 隐藏规则（hud.css 两条 `#toasts{display:none}`）一个字没动 —— MB52′ 探针还钉着它们。
*/
import { describe, it, expect } from "vitest";
import { readFileSync } from "node:fs";
import {
  TOAST_FRAME_CAP_MS,
  TOAST_LIFETIME_MS,
  toastElapsedMs,
  toastExpired,
  toastLeftAfter,
  toastVisibleBy,
} from "../src/ui/toast-clock";

const GAME = new URL("..", import.meta.url);
const read = (rel: string): string => readFileSync(new URL(rel, GAME), "utf8");

/** 先剥注释再看源码 —— 注释里会写「旧的 window.setTimeout(...) 已经不走了」这种说明句。 */
const stripComments = (src: string): string =>
  src.replace(/\/\*[\s\S]*?\*\//g, "").replace(/^\s*\/\/.*$/gm, "");

const HUD_TS = stripComments(read("src/ui/hud.ts"));
const HUD_CSS = read("src/ui/hud.css");
const CLOCK_TS = stripComments(read("src/ui/toast-clock.ts"));

describe("P1204 · 剩余毫秒的纯函数（随便喂数字，不用浏览器）", () => {
  it("寿命常数还是 2800ms（旧行为）", () => {
    expect(TOAST_LIFETIME_MS).toBe(2800);
    expect(CLOCK_TS).toContain("export const TOAST_LIFETIME_MS = 2800;");
  });

  it("看不见时一秒都不扣（暂停，不是清零）", () => {
    expect(toastLeftAfter(2800, 1000, false)).toBe(2800);
    expect(toastLeftAfter(2800, 999999, false)).toBe(2800);
    expect(toastLeftAfter(0, 500, false)).toBe(0);
  });

  it("看得见时按经过的毫秒扣，减到 0 为止、不会变负", () => {
    expect(toastLeftAfter(2800, 1000, true)).toBe(1800);
    expect(toastLeftAfter(2800, 2800, true)).toBe(0);
    expect(toastLeftAfter(2800, 9999, true)).toBe(0);
    expect(toastLeftAfter(120, 5000, true)).toBe(0);
  });

  it("进脏数也夹在合法范围里，不抛", () => {
    expect(toastLeftAfter(Number.NaN, 100, true)).toBe(0);
    expect(toastLeftAfter(-5, 100, true)).toBe(0);
    expect(toastLeftAfter(2800, Number.NaN, true)).toBe(2800);
    expect(toastLeftAfter(2800, -100, true)).toBe(2800);
    expect(toastLeftAfter(2800, 100, true)).toBe(2700);
  });

  it("连续多段「看得见 / 看不见」的时间线：只扣看得见的那几段", () => {
    let left = TOAST_LIFETIME_MS;
    // 可见 1.0s → 弹窗开 3.0s（暂停）→ 关弹窗 可见 1.2s → 再弹窗 5s（暂停）→ 关弹窗
    left = toastLeftAfter(left, 1000, true);
    expect(left).toBe(1800);
    left = toastLeftAfter(left, 3000, false);
    expect(left).toBe(1800);
    left = toastLeftAfter(left, 1200, true);
    expect(left).toBe(600);
    left = toastLeftAfter(left, 5000, false);
    expect(left).toBe(600);
    // 再看得见 600ms 就到点；过半时还没到点
    let half = toastLeftAfter(left, 300, true);
    expect(toastExpired(half)).toBe(false);
    left = toastLeftAfter(half, 300, true);
    expect(left).toBe(0);
    expect(toastExpired(left)).toBe(true);
  });

  it("toastExpired 只认「剩余 ≤ 0」", () => {
    expect(toastExpired(1)).toBe(false);
    expect(toastExpired(0)).toBe(true);
    expect(toastExpired(-1)).toBe(true);
    expect(toastExpired(Number.NaN)).toBe(true);
  });
});

describe("P1204 · 这一帧该扣多少（看不见不扣、单帧封顶）", () => {
  it("第一帧（lastMs=0）一律不扣：计时源刚启动没有上一帧", () => {
    expect(toastElapsedMs(123456, 0, true)).toBe(0);
    expect(toastElapsedMs(5, 0, true)).toBe(0);
  });

  it("看不见不扣，管你隔了多久", () => {
    expect(toastElapsedMs(100000, 99000, false)).toBe(0);
  });

  it("看得见按真实帧间隔扣（60fps ≈ 16.7ms）", () => {
    expect(toastElapsedMs(1016.7, 1000, true)).toBeCloseTo(16.7, 3);
    expect(toastElapsedMs(1000, 990, true)).toBe(10);
  });

  it("浏览器卡住/切后台回来的一大段空白不会把 toast 一口吃完 —— 单帧封顶", () => {
    expect(TOAST_FRAME_CAP_MS).toBe(250);
    expect(toastElapsedMs(50000, 1000, true)).toBe(TOAST_FRAME_CAP_MS);
    expect(toastElapsedMs(1000, 5000, true)).toBe(0);
  });
});

describe("P1204 · #toasts 算不算看得见（纯函数版）", () => {
  it("正常显示（display:block + 有盒子）⇒ 看得见", () => {
    expect(toastVisibleBy("block", "visible", 1)).toBe(true);
    expect(toastVisibleBy("flex", "visible", 3)).toBe(true);
  });

  it("弹窗/打烊单那两条规则把它 display:none ⇒ 看不见", () => {
    expect(toastVisibleBy("none", "visible", 0)).toBe(false);
    expect(toastVisibleBy("none", "visible", 2)).toBe(false);
  });

  it("visibility:hidden / collapse、一个盒子都没有、页面被切后台 ⇒ 都看不见", () => {
    expect(toastVisibleBy("block", "hidden", 1)).toBe(false);
    expect(toastVisibleBy("block", "collapse", 1)).toBe(false);
    expect(toastVisibleBy("block", "visible", 0)).toBe(false);
    expect(toastVisibleBy("block", "visible", 1, true)).toBe(false);
    expect(toastVisibleBy("block", "visible", -1)).toBe(false);
  });
});

describe("P1204 · hud.ts 的接线（源码断言）", () => {
  it("旧的「无脑 2.8s 删除」已经删掉", () => {
    expect(HUD_TS).not.toMatch(/setTimeout\(\s*\(\)\s*=>\s*node\.remove\(\s*\)\s*,\s*2800\s*\)/);
    expect(HUD_TS).not.toContain("node.remove(), 2800");
  });

  it("新写法：共享 rAF 计时源 + 可见性看 getComputedStyle 与 getClientRects", () => {
    expect(HUD_TS).toContain('from "./toast-clock"');
    expect(HUD_TS).toContain("requestAnimationFrame");
    expect(HUD_TS).toContain("getComputedStyle(toastWrap)");
    expect(HUD_TS).toContain("toastWrap.getClientRects().length");
    expect(HUD_TS).toContain("toastVisibleBy(");
    expect(HUD_TS).toContain("toastElapsedMs(");
    expect(HUD_TS).toContain("toastLeftAfter(");
    // 每条 toast 记自己的剩余毫秒；看不见时递减传的是 visible
    expect(HUD_TS).toMatch(/liveToasts\.push\(\{\s*node,\s*left:\s*TOAST_LIFETIME_MS\s*\}\)/);
    expect(HUD_TS).toMatch(/item\.left\s*=\s*toastLeftAfter\(item\.left,\s*elapsed,\s*visible\)/);
  });

  it("剩余毫秒到 0 才 remove()（不是定时删）", () => {
    expect(HUD_TS).toMatch(/if\s*\(item\.left\s*<=\s*0\)\s*\{\s*item\.node\.remove\(\);/);
  });

  it("最多 3 条、超出顶掉最旧那条的规则原样保留", () => {
    // 批 MB58′（P1217）：顶掉最旧时记一笔「被覆盖」再 remove；上限 3 与顶最旧不变
    expect(HUD_TS).toContain("while (toastWrap.children.length > 3) {");
    expect(HUD_TS).toContain("const oldest = toastWrap.firstElementChild as HTMLElement | null;");
    expect(HUD_TS).toMatch(/oldest\.remove\(\);/);
  });

  it("隐藏规则两条（MB52′ 加的）一个字没动", () => {
    expect(HUD_CSS).toContain(".dayreport:not([hidden]) ~ #toasts{display:none}");
    expect(HUD_CSS).toContain("html:has(.modal:not([hidden])) #toasts{display:none}");
  });

  it("toast-clock.ts 没有偷偷碰 DOM / 定时器（纯函数才测得了）", () => {
    expect(CLOCK_TS).not.toContain("setTimeout");
    expect(CLOCK_TS).not.toContain("setInterval");
    expect(CLOCK_TS).not.toContain("window.");
    expect(CLOCK_TS).not.toContain("document.");
  });
});
