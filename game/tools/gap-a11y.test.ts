/**
 * 读屏档位与热区地板的「结构断言」（批 MB8′，解 P711 / P712 / P766）。
 *
 * 为什么放 `game/tools/` 而不是 `src/ui/`：`tsconfig` 的 `include` 只有 `src` 与
 * `vite.config.ts`，`src` 里 import `node:fs` 会让 tsc 报 TS2591（MB5′ 踩过）。
 *
 * 三条断言各自钉住一种「会被冲回去」的写法：
 *   1. 播报整句里必须有「第 N 档 / 共 M 档」，且那个值字与按钮上的字**同源**
 *      （`prefValueWord` 就是 `prefStepInfo().word`）—— P712 的单一来源。
 *   2. 「第 N 档 / 共 M 档」这句话在 `prefs.ts` 里只在一处拼（多拼一处就是又一处漂移）。
 *   3. `.prefval` / `.mclose` 的热区写法必须是 `max(44px, calc(44px * var(--stage-inv…`
 *      —— 少写 `--stage-inv` 就又变回设计 px（320 上只剩 24 屏幕像素）。
 */
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

import { describe, expect, it } from "vitest";

import {
  defaultPrefs,
  prefAriaText,
  prefStepInfo,
  prefValueWord,
  type Prefs,
} from "../src/ui/prefs";

const HERE = dirname(fileURLToPath(import.meta.url));
const PREFS_TS = readFileSync(join(HERE, "..", "src", "ui", "prefs.ts"), "utf8");
// hud.css 是 CRLF；断言里写的是 `\n`，读进来先归一化（批 MB8′ 踩过一次）
const HUD_CSS = readFileSync(join(HERE, "..", "src", "ui", "hud.css"), "utf8").replace(/\r\n/g, "\n");

/** 剥掉注释再看源码：注释里出现同样的词不算「第二处来源」 */
function stripComments(src: string): string {
  return src.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/[^\n]*/g, "$1");
}

/** 取某个函数的函数体（花括号配对），用于「这句话只在一处拼」的判据 */
function functionBody(src: string, name: string): string {
  const at = src.indexOf(`function ${name}(`);
  const arrow = src.indexOf(`const ${name} = `);
  const start = at >= 0 ? at : arrow;
  if (start < 0) return "";
  const open = src.indexOf("{", start);
  if (open < 0) return "";
  let depth = 0;
  for (let i = open; i < src.length; i += 1) {
    if (src[i] === "{") depth += 1;
    else if (src[i] === "}") {
      depth -= 1;
      if (depth === 0) return src.slice(open, i + 1);
    }
  }
  return "";
}

const base = defaultPrefs();

describe("读屏念档位（P711）与单一来源（P712）", () => {
  it("每一行都有「第几档 / 共几档」，且档位表与循环用的那张一致", () => {
    const on: Prefs = { ...base, music: true, volume: "low", lean: "off" };
    expect(prefStepInfo(on, "music")).toEqual({ word: "开", index: 2, total: 2 });
    expect(prefStepInfo(on, "volume")).toEqual({ word: "低", index: 1, total: 3 });
    expect(prefStepInfo(on, "lean")).toEqual({ word: "关", index: 3, total: 3 });

    for (const key of ["music", "sfx", "volume", "contrast", "bigText", "lean"] as const) {
      const text = prefAriaText(on, key, "某行");
      expect(text).toContain("第 ");
      expect(text).toContain("档，共 ");
      expect(text).toContain("档");
    }
  });

  it("按钮上的字与播报里的字同源：prefValueWord 就是 prefStepInfo().word", () => {
    const p: Prefs = { ...base, sfx: false, volume: "high", contrast: true, bigText: true, lean: "auto" };
    for (const key of ["music", "sfx", "volume", "contrast", "bigText", "lean"] as const) {
      expect(prefValueWord(p, key)).toBe(prefStepInfo(p, key).word);
    }
  });

  it("整句只有一个出处：prefs.ts 里只有 prefAriaText 拼「第 … 档，共 … 档」", () => {
    const src = stripComments(PREFS_TS);
    const hits = src.match(/档，共 /g) ?? [];
    expect(hits.length).toBe(1);
    expect(functionBody(PREFS_TS, "prefAriaText")).toContain("档，共 ");
    // prefValueWord 只是一层转发，不许自己再写一份「开 / 关」的字面量映射
    const body = stripComments(functionBody(PREFS_TS, "prefValueWord"));
    expect(body).toContain("prefStepInfo");
    expect(body.includes('"开"') || body.includes('"关"')).toBe(false);
  });

  it("名字为空时不拼半句话（调用方据此不播报）", () => {
    expect(prefAriaText(base, "music", "   ")).toBe("");
    expect(prefAriaText(base, "music", "音乐")).toContain("音乐，现在是「开」");
  });

  it("aria-label 出在模板里，不再靠装饰器 + MutationObserver（P780）", () => {
    const hud = stripComments(readFileSync(join(HERE, "..", "src", "ui", "hud.ts"), "utf8"));
    // 模板里直接带 aria-label，值由 prefAriaText 拼（唯一出处仍在 prefs.ts）
    expect(hud).toContain('aria-label="${aria}"');
    expect(hud).toContain("prefAriaText(prefs, r.key, r.name)");
    // 旧手段必须删干净：谁重写 renderPrefs() 都不会再把它冲掉
    const prefs = stripComments(PREFS_TS);
    expect(prefs.includes("MutationObserver")).toBe(false);
    expect(prefs.includes("decoratePrefsA11y")).toBe(false);
    expect(prefs.includes("installPrefsA11y")).toBe(false);
  });
});

describe("热区地板（P766）", () => {
  it(".prefval 与 .mclose 都用 max(44px, calc(44px * var(--stage-inv…))", () => {
    const at = HUD_CSS.indexOf(".prefmodal .prefval {\n  min-width: max(44px, calc(44px * var(--stage-inv, 1)))");
    expect(at).toBeGreaterThan(-1);
    expect(HUD_CSS).toContain(".prefmodal .mclose {\n  display: flex;");
    const block = HUD_CSS.slice(at, at + 400);
    expect(block).toContain("min-height: max(44px, calc(44px * var(--stage-inv, 1)))");
  });

  it("窄屏一屏放下的媒体查询在，且只收说明不删说明（display:none 仅对 .prefhint）", () => {
    expect(HUD_CSS).toContain("@media (max-width: 420px)");
    expect(HUD_CSS).toContain("#hud .prefmodal .prefbody .prefhint {\n    display: none;");
    // 说明节点还在 DOM 里（仍然是 aria-describedby 的落点）—— 这条由 hud.ts 保证，
    // 这里只守「CSS 不许把整行藏掉」
    expect(HUD_CSS.includes(".prefmodal .prefrow {\n    display: none")).toBe(false);
  });

  it("新块里没有 :has( 也没有 position: fixed（老 WebView 与静止态红线）", () => {
    const from = HUD_CSS.indexOf("批 MB8′（P766）");
    expect(from).toBeGreaterThan(-1);
    const tail = stripComments(HUD_CSS.slice(from));
    expect(tail.includes(":has(")).toBe(false);
    expect(tail.includes("position: fixed")).toBe(false);
  });
});
