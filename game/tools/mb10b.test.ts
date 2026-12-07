/**
 * 打烊单脚注的结构断言（批 MB10′，解 P670 / P671）。
 *
 * 为什么是结构断言：这两条缺口的根因都在「谁顺手改一行就静默变回去」的地方 ——
 * 一个 CSS 断点、一个三元表达式。运行时探针（`tools/gate/mb10b_probe.py`）只能证明
 * 「此刻是对的」，守不住「下次有人把字加回去」。这里把四处最容易被冲掉的写法钉住：
 *
 *   1. `.daybtn` 的 44 屏幕像素地板（P672）不许被删：它不依赖 `@media (pointer: coarse)`，
 *      桌面窗口与 DevTools 手机模拟都靠它。
 *   2. 提示句必须由 `renderDay()` 里的条件表达式决定，模板里不许再写死文案 ——
 *      写死就是「每天都念」（P671 的病根）。
 *   3. 窄屏那段 `@media (max-width: 420px)` 必须同时收「现金」标签、收门路间距、收缝合内边距，
 *      少一条就会在 320 档掉行（改前 need 290.4 / inner 218.9）。
 *   4. 门路文案必须走 `.replace()` 压成 `门路 0/2`：原样「0 / 2 位」在 320 档多占 43 屏幕像素。
 *
 * 放在 `game/tools/` 而不是 `src/ui/`：tsconfig 的 include 只有 `src` 与 `vite.config.ts`，
 * `src` 里 import `node:fs` 会让 tsc 报 TS2591。
 */
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const HERE = dirname(fileURLToPath(import.meta.url));
const SRC = resolve(HERE, "..", "src", "ui");
const hudTs = readFileSync(resolve(SRC, "hud.ts"), "utf-8").replace(/\r\n/g, "\n");
const hudCss = readFileSync(resolve(SRC, "hud.css"), "utf-8").replace(/\r\n/g, "\n");

/** 注释里的字不算数（这一批的注释里就写着旧文案与旧数字） */
const stripComments = (text: string): string => text.replace(/\/\*[\s\S]*?\*\//g, "").replace(/^\s*\/\/.*$/gm, "");

/** 取某条选择器的第一条规则体（花括号配对） */
function ruleOf(css: string, selector: string): string {
  const at = css.indexOf(selector + " {");
  if (at < 0) return "";
  const start = css.indexOf("{", at);
  let depth = 0;
  for (let i = start; i < css.length; i++) {
    if (css[i] === "{") depth++;
    else if (css[i] === "}") {
      depth--;
      if (depth === 0) return css.slice(start + 1, i);
    }
  }
  return "";
}

/** 取 `@media (...)` 的块体（找到第一个匹配 query 的） */
function mediaBlock(css: string, query: string): string {
  const at = css.indexOf(query);
  if (at < 0) return "";
  const start = css.indexOf("{", at);
  let depth = 0;
  for (let i = start; i < css.length; i++) {
    if (css[i] === "{") depth++;
    else if (css[i] === "}") {
      depth--;
      if (depth === 0) return css.slice(start + 1, i);
    }
  }
  return "";
}

const cssBare = stripComments(hudCss);
const tsBare = stripComments(hudTs);

describe("打烊单脚注（P670 / P671）", () => {
  it("按钮的 44 屏幕像素地板还在，且不依赖 coarse 指针", () => {
    const btn = ruleOf(cssBare, ".daybtn");
    expect(btn, "`.daybtn` 规则体应当还在").toContain("min-height: max(44px, var(--tap-min))");
    // 这条规则本身不许被包进 `@media (pointer: coarse)`：粗指针之外也要 44
    const coarse = mediaBlock(cssBare, "@media (pointer: coarse)");
    expect(coarse).not.toContain("min-height: max(44px, var(--tap-min))");
  });

  it("提示句由 renderDay() 的条件表达式决定，模板里不再写死文案", () => {
    const hint = "现金变化含熟客回礼与事件，不总等于营业额减料钱";
    // 模板处必须是空的（只有 data 钩子），文案只在三元表达式里出现一次
    expect(tsBare).toContain('<span class="dhint" data-day-hint></span>');
    const occurrences = tsBare.split(hint).length - 1;
    expect(occurrences, "整份 hud.ts 里这句话只该出现在那条三元表达式里").toBe(1);
    expect(tsBare).toMatch(/dayFootHint\.textContent = [^;]+\?[^;]*"现金变化含熟客回礼与事件，不总等于营业额减料钱"[^;]*: ""/);
    // 降噪是「当天成立 + 前四天都不成立」，无状态、不碰存档字段
    expect(tsBare).toContain("s.days.slice(-5, -1)");
    expect(tsBare).toMatch(/giftYuan \?\? 0\) > 0/);
    expect(tsBare).toContain("packSold ?? 0) > 0");
    expect(tsBare).toContain("retailSold ?? 0) > 0");
  });

  it("空提示句在脚注里彻底不占位", () => {
    expect(cssBare).toMatch(/\.dayfoot \.dhint:empty \{\s*display: none;/);
  });

  it("窄屏那段同时收「现金」标签、门路间距与缝合内边距", () => {
    const narrow = mediaBlock(cssBare, "@media (max-width: 420px)");
    expect(narrow, "`@media (max-width: 420px)` 块应当还在").not.toBe("");
    // 1. 「现金」两个字视觉上收起（clip 而不是 display:none —— 读屏还要念）
    expect(narrow).toContain(".dayfoot .dcashlab");
    expect(narrow).toMatch(/\.dayfoot \.dcashlab \{[\s\S]*?clip-path: inset\(50%\)/);
    // 2. 门路左间距收到 4px（原 10px 在 320 档多占 2.2 屏幕像素，正好顶掉一行）
    expect(ruleOf(narrow, ".dayfoot .dslots")).toContain("margin-left: 4px");
    // 3. 脚注自己收缝：左右内边距 14→10、列间距 6；下内边距 0→16（批 MB12′ 解 P807：
    //    原先这一行把基样式的下内边距又打回 0，脚注最后一行的底离卡片内底只剩 2.9 屏幕像素，
    //    改后三档 13.3 / 10.9 / 14.1；这里钉住「下内边距不许再是 0」。）
    const foot = ruleOf(narrow, ".dayfoot");
    expect(foot).toContain("padding: 6px 10px 16px");
    expect(foot, "窄屏下内边距不许退回 0（P807）").not.toMatch(/padding: 6px 10px 0(?!\d)/);
    expect(foot).toContain("gap: 4px 6px");
  });

  it("门路文案压成 `门路 0/2`：斜杠空白与「位」字在 320 档共占 43 屏幕像素", () => {
    expect(tsBare).toContain('investSlotsFoot.textContent = `门路 ${investSlotsWords(s).replace(/\\s*\\/\\s*/g, "/").replace(/\\s*位$/, "")}`');
    // 原来那种直出写法不许回来
    expect(tsBare).not.toContain("`门路 ${investSlotsWords(s)}`");
  });
});
