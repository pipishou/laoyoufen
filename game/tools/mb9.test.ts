/**
 * 「44 屏幕像素地板」与「aria-label 出在模板里」的结构断言（批 MB9′，解 P782 / P780）。
 *
 * 为什么放 `game/tools/` 而不是 `src/ui/`：`tsconfig` 的 `include` 只有 `src` 与 `vite.config.ts`，
 * `src` 里 import `node:fs` 会报 TS2591（MB5′ 踩过）。
 *
 * 四条断言各自钉住一种「会被冲回去」的写法：
 *   1. `--tap-floor: max(44px, var(--tap-min));` 只许定义一次 —— 它同时兜住
 *      「舞台放大到 1.17 时 `--tap-min` 只有 37.6」与「旧 Chrome 不认嵌套 `max()` 里的 `calc`」。
 *   2. 尺寸规则不许再被 `@media (pointer: coarse), (max-width: 1023px), (max-height: 767px)` 包住
 *      —— 手机模拟器、桌面窗口、细指针笔记本全都拿不到触屏地板（P782 的原病）。
 *   3. 五处尺寸消费点必须吃同一个变量，不许退回 `var(--tap-min)`（退回就等于只在触屏生效）。
 *   4. `aria-label` 必须出在 `renderPrefs()` 的模板里；`prefs.ts` 里不许再有 MutationObserver
 *      —— 观察器是 P780 的病根：谁重写模板都会把它悄悄冲掉。
 */
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

import { describe, expect, it } from "vitest";

import { defaultPrefs, prefAriaText } from "../src/ui/prefs";

const HERE = dirname(fileURLToPath(import.meta.url));
const UI = join(HERE, "..", "src", "ui");

/** 读源码并归一化换行（hud.responsive.css 是 CRLF；断言里写的是 `\n`） */
function readUi(name: string): string {
  return readFileSync(join(UI, name), "utf8").replace(/\r\n/g, "\n");
}

/** 剥掉注释：注释里提到同一个变量不算「第二处定义」 */
function stripComments(src: string): string {
  return src.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/[^\n]*/g, "$1");
}

/** 取从 `selector` 开始、花括号配对到闭合的那一段 */
function blockOf(src: string, selector: string, from = 0): string {
  const at = src.indexOf(selector, from);
  if (at < 0) return "";
  let depth = 0;
  for (let k = src.indexOf("{", at); k < src.length; k += 1) {
    if (src[k] === "{") depth += 1;
    else if (src[k] === "}") {
      depth -= 1;
      if (depth === 0) return src.slice(at, k + 1);
    }
  }
  return "";
}

const RESP = stripComments(readUi("hud.responsive.css"));
const HUD = stripComments(readUi("hud.ts"));
const PREFS = stripComments(readUi("prefs.ts"));

describe("地板变量只有一处定义（P782）", () => {
  it("--tap-floor == max(44px, var(--tap-min))，且全文件只出现一次", () => {
    const defs = RESP.match(/--tap-floor:\s*max\(44px, var\(--tap-min\)\);/g) ?? [];
    expect(defs.length).toBe(1);
    expect(RESP).toContain("--tap-min: calc(44px / var(--stage-scale, 1));");
  });

  it("尺寸规则不再被 coarse / 窄屏媒体查询整段包住", () => {
    // 那层包裹是 P782 的病根：桌面窗口与手机模拟器都不命中 coarse，地板就没生效
    expect(RESP.includes("\n@media (pointer: coarse), (max-width: 1023px)")).toBe(false);
    // 手势抑制仍然只对触屏生效（行为不是尺寸，故意留着）——
    // 文件里有**多个** coarse 块，逐个取，必须恰好有一个装着 `#hud *:hover`
    const holders: string[] = [];
    let from = 0;
    for (;;) {
      const at = RESP.indexOf("@media (pointer: coarse) {", from);
      if (at < 0) break;
      const block = blockOf(RESP, "@media (pointer: coarse) {", at);
      if (block.includes("#hud *:hover")) holders.push(block);
      from = at + 1;
    }
    expect(holders.length).toBe(1);
  });
});

describe("五处尺寸消费点都吃同一个地板（P782）", () => {
  it("配方面板页签与引导恢复条", () => {
    const tabs = blockOf(RESP, ".mtabs button");
    expect(tabs).toContain("min-height: var(--tap-floor);");
    expect(tabs.includes("min-height: var(--tap-min);")).toBe(false);
    const restore = blockOf(RESP, "#hud .guiderestore");
    expect(restore).toContain("var(--tap-floor)");
  });

  it("打烊单按钮、事件按钮、竖屏倍速按钮", () => {
    const btns = blockOf(RESP, "#hud .daybtn");
    expect(btns).toContain("min-height: var(--tap-floor);");
    const spd = blockOf(RESP, 'html[data-stage="portrait"] #bottombar .spd');
    expect(spd).toContain("min-width: var(--tap-floor);");
    expect(spd).toContain("min-height: var(--tap-floor);");
  });

  it("竖屏顶栏第三行按钮也是同一个地板", () => {
    // 选择器是 `.prefsbtn, .audio, …` 那一串（第 593 行那条 #topbar 网格里）
    const at = RESP.indexOf('html[data-stage="portrait"] #topbar .prefsbtn');
    expect(at).toBeGreaterThan(-1);
    const block = blockOf(RESP, 'html[data-stage="portrait"] #topbar .prefsbtn', at);
    expect(block).toContain("min-height: var(--tap-floor);");
  });
});

describe("aria-label 出在模板里，不再靠观察器（P780）", () => {
  it("renderPrefs 的模板自带 aria-label，值来自 prefAriaText", () => {
    expect(HUD).toContain('aria-label="${aria}"');
    expect(HUD).toContain("prefAriaText(prefs, r.key, r.name)");
    expect(HUD.includes("decoratePrefsA11y")).toBe(false);
  });

  it("prefs.ts 里没有 MutationObserver / 装饰器那套", () => {
    expect(PREFS.includes("MutationObserver")).toBe(false);
    expect(PREFS.includes("decoratePrefsA11y")).toBe(false);
    expect(PREFS.includes("installPrefsA11y")).toBe(false);
  });

  it("档位整句仍由 prefAriaText 一处拼：名 + 值 + 第 N 档 + 共 M 档", () => {
    const p = defaultPrefs();
    // 默认音乐是「开」= 第 2 档（不是第 1 档，别按直觉写期望）
    expect(prefAriaText(p, "music", "音乐")).toBe("音乐，现在是「开」，第 2 档，共 2 档");
    expect(prefAriaText({ ...p, music: false }, "music", "音乐")).toBe("音乐，现在是「关」，第 1 档，共 2 档");
    expect(prefAriaText(p, "volume", "音量")).toBe("音量，现在是「中」，第 2 档，共 3 档");
    // 名字为空时调用方据此不播报
    expect(prefAriaText(p, "music", "   ")).toBe("");
  });
});
