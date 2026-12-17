/*
  批 MB54′（解 P1209 未读标记 / P1208 淡出同步）· 副窗1 / fork51 的单测。

  `game/` 是 Node 环境（没有 jsdom），所以：
    ① 淡出透明度 `toastFadeOpacity` 是 `src/ui/toast-clock.ts` 的纯函数，这里喂数字；
    ② unread 标记 / 点开原文 / 弹窗判定 / 每帧写 opacity 的接线，用源码断言钉住
       （先剥注释再比，注释里会写旧写法与说明句）。
*/
import { describe, it, expect } from "vitest";
import { readFileSync } from "node:fs";
import { TOAST_FADE_MS, TOAST_LIFETIME_MS, toastFadeOpacity } from "../src/ui/toast-clock";

const GAME = new URL("..", import.meta.url);
const read = (rel: string): string =>
  readFileSync(new URL(rel, GAME), "utf8").replace(/\r\n/g, "\n");

const stripComments = (src: string): string =>
  src.replace(/\/\*[\s\S]*?\*\//g, "").replace(/^\s*\/\/.*$/gm, "");

const HUD_TS = stripComments(read("src/ui/hud.ts"));
const HUD_CSS = read("src/ui/hud.css");
const CSS_CODE = stripComments(HUD_CSS);
const CLOCK_TS = stripComments(read("src/ui/toast-clock.ts"));

function cssBlock(src: string, selector: string): string {
  const at = src.indexOf(selector + " {");
  expect(at, `找不到 ${selector}`).toBeGreaterThan(-1);
  const end = src.indexOf("}", at);
  return src.slice(at, end + 1);
}

describe("P1208 · 淡出透明度的纯函数（剩 ≥350ms 是 1，最后 350ms 线性到 0）", () => {
  it("常数是 350ms，寿命还是 2800ms（旧行为没动）", () => {
    expect(TOAST_FADE_MS).toBe(350);
    expect(TOAST_LIFETIME_MS).toBe(2800);
    expect(CLOCK_TS).toContain("export const TOAST_FADE_MS = 350;");
  });

  it("还剩 2.8s / 350ms 时都是 1；175ms 时 0.5；0ms 时 0", () => {
    expect(toastFadeOpacity(TOAST_LIFETIME_MS)).toBe(1);
    expect(toastFadeOpacity(350)).toBe(1);
    expect(toastFadeOpacity(175)).toBeCloseTo(0.5, 6);
    expect(toastFadeOpacity(70)).toBeCloseTo(0.2, 6);
    expect(toastFadeOpacity(0)).toBe(0);
  });

  it("脏数不抛：负数 / NaN / Infinity 都按 0", () => {
    expect(toastFadeOpacity(-5)).toBe(0);
    expect(toastFadeOpacity(Number.NaN)).toBe(0);
    expect(toastFadeOpacity(Number.POSITIVE_INFINITY)).toBe(0);
  });

  it("在最后 350ms 里单调递减：越接近删节点越淡", () => {
    let last = 2;
    for (let left = 350; left >= 0; left -= 50) {
      const o = toastFadeOpacity(left);
      expect(o).toBeLessThanOrEqual(last);
      last = o;
    }
    expect(last).toBe(0);
  });
});

describe("P1208 · 淡出由 JS 剩余时间驱动，CSS 不再固定赛跑", () => {
  it("`.toast` 去掉 toastout：只剩 toastin 进场", () => {
    const block = cssBlock(CSS_CODE, ".toast");
    expect(block).toMatch(/animation:\s*toastin\s+0\.18s\s+ease-out\s*;/);
    expect(block).not.toContain("toastout");
    expect(block).not.toContain("forwards");
  });

  it("整份 hud.css 不再有 toastout 关键帧（固定 2.35s 退场已删）", () => {
    expect(CSS_CODE).not.toContain("toastout");
  });

  it("hud.ts 每帧按 left 写 opacity，且写在 left<=0 删除之前的同一轮循环里", () => {
    expect(HUD_TS).toContain("toastFadeOpacity(item.left)");
    const fadeAt = HUD_TS.indexOf("item.node.style.opacity = String(toastFadeOpacity(item.left));");
    const leftAt = HUD_TS.indexOf("item.left = toastLeftAfter(item.left, elapsed, visible);");
    const removeAt = HUD_TS.indexOf("if (item.left <= 0) {");
    expect(fadeAt).toBeGreaterThan(-1);
    expect(leftAt).toBeGreaterThan(-1);
    expect(removeAt).toBeGreaterThan(-1);
    expect(leftAt).toBeLessThan(fadeAt);
    expect(fadeAt).toBeLessThan(removeAt);
  });

  it("toast-clock.ts 还是纯函数（不碰 DOM / 定时器）", () => {
    expect(CLOCK_TS).not.toContain("setTimeout");
    expect(CLOCK_TS).not.toContain("setInterval");
    expect(CLOCK_TS).not.toContain("window.");
    expect(CLOCK_TS).not.toContain("document.");
  });
});

describe("P1209 · 未读标记的结构、层序与点击", () => {
  it("hud.ts 建了 [data-toast-unread] 与 [data-toast-unread-view/text/dismiss]", () => {
    for (const attr of [
      "data-toast-unread",
      "data-toast-unread-view",
      "data-toast-unread-text",
      "data-toast-unread-dismiss",
    ]) {
      expect(HUD_TS).toContain(`setAttribute("${attr}", "")`);
    }
  });

  it("未读元素挂进 root（#hud）并默认 hidden；文案含「新消息」+ 条数", () => {
    expect(HUD_TS).toContain("root.appendChild(unreadBtn)");
    expect(HUD_TS).toContain("root.appendChild(unreadView)");
    expect(HUD_TS).toMatch(/unreadBtn\.hidden\s*=\s*true;/);
    expect(HUD_TS).toContain('unreadBtn.textContent = "新消息"');
    // 批 MB58′（P1217）：条数文案改走 helper（有被顶掉的未读时把「还有 N 条被覆盖」也念出来）
    expect(HUD_TS).toContain("unreadBtn.textContent = unreadMarkText(n, unreadCovered);");
  });

  it("标记 CSS：z-index var(--z-unread)=97（盖过设置 96）、pointer-events auto、44 地板、hidden 藏", () => {
    const block = cssBlock(CSS_CODE, ".toastunread");
    expect(block).toMatch(/position:\s*absolute/);
    expect(block).toMatch(/z-index:\s*var\(--z-unread\)/);
    expect(block).toMatch(/pointer-events:\s*auto/);
    expect(block).toMatch(/min-width:\s*var\(--toast-unread-tap,\s*44px\)/);
    expect(block).toMatch(/min-height:\s*var\(--toast-unread-tap,\s*44px\)/);
    expect(CSS_CODE).toContain(".toastunread[hidden] { display: none; }");
    const view = cssBlock(CSS_CODE, ".toastunreadview");
    expect(view).toMatch(/z-index:\s*var\(--z-unread\)/);
    expect(view).toMatch(/pointer-events:\s*auto/);
    expect(CSS_CODE).toContain(".toastunreadview[hidden] { display: none; }");
  });

  it("弹窗判定只看 `.modal:not([hidden])`，展示/清零、点击后隐藏都在", () => {
    expect(HUD_TS).toContain('const anyModalOpen = (): boolean => root.querySelector(".modal:not([hidden])") !== null;');
    expect(HUD_TS).toContain('unreadBtn.addEventListener("click"');
    expect(HUD_TS).toContain("list.map((t) => t.text ?? t.node.textContent ?? \"\")");
    expect(HUD_TS).toContain("unreadView.hidden = false;");
    expect(HUD_TS).toContain("for (const t of liveToasts) t.unread = false;");
    expect(HUD_TS).toContain("unreadBtn.hidden = n === 0 || unreadViewOpen;");
  });

  it("showToast 记 text / unread 并同步标记；循环在 visible 时清未读并每帧同步", () => {
    expect(HUD_TS).toContain("type LiveToast = { node: HTMLElement; left: number; unread?: boolean; text?: string };");
    expect(HUD_TS).toContain("added.text = text;");
    expect(HUD_TS).toContain("added.unread = anyModalOpen();");
    expect(HUD_TS).toMatch(/liveToasts\.push\(\{\s*node,\s*left:\s*TOAST_LIFETIME_MS\s*\}\);/);
    expect(HUD_TS).toContain("if (visible) {\n      for (const t of liveToasts) t.unread = false;\n    }");
    expect(HUD_TS).toContain("syncUnreadMark();");
    expect(HUD_TS).toContain('const unreadItems = (): LiveToast[] =>\n    liveToasts.filter((t) => t.unread === true && t.node.isConnected);');
  });

  it("#toasts 被弹窗藏起来的两条规则一个字没动（MB52′ 判据还在）", () => {
    expect(HUD_CSS).toContain(".dayreport:not([hidden]) ~ #toasts{display:none}");
    expect(HUD_CSS).toContain("html:has(.modal:not([hidden])) #toasts{display:none}");
  });
});
