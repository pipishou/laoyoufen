/**
 * 引导卡三键的「结构断言」（批 MB6′，解 P755）。
 *
 * 为什么是结构断言、不是渲染断言：`vite.config.ts` 里没有 jsdom，全仓单测都是纯函数风格；
 * 而这条缺口的根因是**模板里的顺序**与**CSS 里的换行策略**——两个都是「谁顺手重排一下
 * 就静默变了、运行时看不出来」的东西。放在 `game/tools/` 而不是 `src/ui/`：tsconfig 的
 * include 只有 `src` 与 `vite.config.ts`，`src` 里 import `node:fs` 会让 tsc 报 TS2591。
 *
 * 两条断言各自钉住一种「会被冲回去」的写法：
 *   1. 三键顺序必须是【先关掉 · 不用教了 · 下一步 ›】。MB5′ 把 `.gfoot` 改成可换行之后，
 *      顺序从「碰巧对」变成了「必须对」：换行时按 DOM 顺序排，反了就是「下一步」跑到左上。
 *   2. `.gfoot` 必须 `flex-wrap: wrap`。窄屏三键各 44px 高、加起来比卡宽，`nowrap` 会被压回
 *      18.9 屏幕像素（MB5′ 改前的读数），三键又变成点不中的细条。
 */
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const HERE = dirname(fileURLToPath(import.meta.url));
const SRC = resolve(HERE, "..", "src", "ui");
const guideTs = readFileSync(resolve(SRC, "guide.ts"), "utf-8");
const guideCss = readFileSync(resolve(SRC, "guide.css"), "utf-8");

/** 只留声明体，注释里提到 `flex-wrap: nowrap` 不算 */
const stripComments = (css: string): string => css.replace(/\/\*[\s\S]*?\*\//g, "");

describe("引导卡三键（P755）", () => {
  it("DOM 顺序是【先关掉 · 不用教了 · 下一步 ›】", () => {
    const order = ["data-guide-hide", "data-guide-skip", "data-guide-next"].map((attr) => {
      const at = guideTs.indexOf(attr);
      expect(at, `guide.ts 里应当还有 ${attr}`).toBeGreaterThan(-1);
      return at;
    });
    expect(order).toEqual([...order].sort((a, b) => a - b));
  });

  it("三键同一个 `.gfoot` 里，且 `.gfoot` 用 flex-wrap: wrap", () => {
    const foot = guideTs.slice(guideTs.indexOf('<div class="gfoot">'), guideTs.indexOf("</div>", guideTs.indexOf('<div class="gfoot">')));
    for (const attr of ["data-guide-hide", "data-guide-skip", "data-guide-next"]) {
      expect(foot.includes(attr), `${attr} 应当还在 .gfoot 里`).toBe(true);
    }
    const css = stripComments(guideCss);
    const blocks = Array.from(css.matchAll(/\.gfoot\s*\{([^}]*)\}/g)).map((m) => m[1]);
    expect(blocks.length, "guide.css 里应当有 .gfoot 规则（含窄屏那条）").toBeGreaterThan(0);
    const wraps = blocks.filter((body) => /flex-wrap\s*:\s*wrap/.test(body));
    expect(wraps.length, "至少要有一条 .gfoot{flex-wrap: wrap}").toBeGreaterThan(0);
    // 矮屏档（667×300 这类放不下的视口）把三键摊成一行，那里必须是 nowrap；
    // 出了那个 @media 块，`.gfoot` 一律不许 nowrap。
    const shortRe = /@media\s*\(max-height:\s*340px\)\s*\{([\s\S]*?)\n\}/;
    const shortMatch = css.match(shortRe);
    expect(shortMatch, "矮屏档 @media (max-height: 340px) 应当还在").not.toBeNull();
    expect(
      /\.gfoot[^{]*\{[^}]*flex-wrap\s*:\s*nowrap/.test(shortMatch ? shortMatch[1] : ""),
      "矮屏档里三键要摊成一行（nowrap）",
    ).toBe(true);
    const rest = css.replace(shortRe, "");
    expect(
      /\.gfoot[^{]*\{[^}]*flex-wrap\s*:\s*nowrap/.test(rest),
      "矮屏档之外不许把 .gfoot 写死成 nowrap",
    ).toBe(false);
  });
});
