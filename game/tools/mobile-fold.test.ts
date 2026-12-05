/**
 * 手机竖屏的三处折叠契约（批 MB5′，解 M02 / M03 / M05）
 *
 * 放在 `game/tools/` 而不是 `game/src/ui/`：tsconfig 的 include 只有 `src` 与
 * `vite.config.ts`，没有 @types/node —— src 里 `import "node:fs"` 会让 tsc 报
 * TS2591。`tools/crew-literal.test.ts` 同理，vitest 的 include 两处都覆盖。
 *
 * 为什么用「读 CSS 源码」的测试，而不是渲染测试：
 *   vite.config.ts 里没有 jsdom，全仓单测都是纯函数风格；而这三条缺口的
 *   根因都写在 CSS 的**媒体查询里**（`.guide` 被压成 70px、`.setupbox` 整盒滚、
 *   `.rcol.narrow` 不吸顶），运行时断言抓不到「这条规则被谁删了」。
 *
 * 这三条断言各自钉住一个**会静默复发**的写法：
 *   1. 窄屏 `.guide` 一旦重新出现 `max-height:70px`（桌面窄窗的旧解法），
 *      正文只剩两行、三个按钮被推出卡片 —— 运行时看起来「卡片还在」。
 *   2. `.sitegrid` 自己不滚、`.setupbox` 整盒滚 ⇒ 店名与「开张营业」掉进滚动区。
 *   3. `.rcol.narrow` 吸顶但**不封顶**：sticky 只钉顶边，元素比滚动窗口高时
 *      滚到售价那一屏，评分块会被容器底边顶走（实测总分 y = −3383.9）。
 */
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const HERE = dirname(fileURLToPath(import.meta.url));
const UI = resolve(HERE, "..", "src", "ui");

function readCss(name: string): string {
  return readFileSync(resolve(UI, name), "utf8");
}

/** 去掉注释 —— 判据只认代码，不认「注释里提到的旧写法」。 */
function stripComments(css: string): string {
  return css.replace(/\/\*[\s\S]*?\*\//g, "");
}

/**
 * 取一个 @media 块的块体（花括号配对）。
 *
 * 两个坑都踩过：
 *   1. 断点写法不统一 —— `guide.css` 是 `@media (max-width:520px){`（无空格），
 *      `setup.css`/`hud.css` 是 `@media (max-width: 720px) {`。用正则吃掉空格。
 *   2. 同一个文件里有多个同断点的块（`hud.css` 就有好几段 520px），
 *      所以要按「块体里含 mustInclude」挑，不能拿第一个。
 */
function mediaBlock(css: string, maxWidth: number, mustInclude: string): string {
  // `@media (…)` 里那个空格三份文件写法一致，但括号前也可能没有 —— 用 \s* 吃掉。
  const re = new RegExp(`@media\\s*\\(\\s*max-width:\\s*${maxWidth}px\\s*\\)`, "g");
  for (const m of css.matchAll(re)) {
    const open = css.indexOf("{", m.index);
    if (open < 0) continue;
    let depth = 0;
    for (let k = open; k < css.length; k += 1) {
      if (css[k] === "{") depth += 1;
      else if (css[k] === "}") {
        depth -= 1;
        if (depth === 0) {
          const body = css.slice(open + 1, k);
          if (body.includes(mustInclude)) return body;
          break;
        }
      }
    }
  }
  return "";
}

/**
 * 把声明体塌成「冒号后无空格、单空格分隔」的形式。
 *
 * 三份 CSS 的排版不一样（`guide.css` 写成 `position:sticky`，
 * `setup.css`/`hud.css` 被格式化过写成 `position: sticky;`），
 * 判据要认「声明」而不是「排版」，所以先归一化再断言。
 */
function norm(decl: string): string {
  return decl.replace(/\s+/g, " ").replace(/:\s+/g, ":").trim();
}

/** 取一条规则的声明体（选择器字面量匹配，取第一个），已归一化。 */
function ruleBody(css: string, selector: string): string {
  const i = css.indexOf(selector);
  if (i < 0) return "";
  const open = css.indexOf("{", i);
  if (open < 0) return "";
  let depth = 0;
  for (let k = open; k < css.length; k += 1) {
    if (css[k] === "{") depth += 1;
    else if (css[k] === "}") {
      depth -= 1;
      if (depth === 0) return norm(css.slice(open + 1, k));
    }
  }
  return "";
}

describe("手机竖屏折叠契约（MB5′）", () => {
  it("M02 窄屏引导卡：不设 70px 死高，正文自己滚、脚不滚", () => {
    const css = stripComments(readCss("guide.css"));
    const narrow = mediaBlock(css, 520, ".guide");
    expect(narrow).not.toBe("");

    const guide = ruleBody(narrow, ".guide{") || ruleBody(narrow, ".guide {");
    const cap = /max-height:\s*([^;]+);/.exec(guide);
    expect(cap, "窄屏 .guide 必须有 max-height（过长时才封顶）").not.toBeNull();
    expect(cap?.[1]).not.toMatch(/^\s*70px\s*$/);
    expect(cap?.[1]).toContain("min(");
    expect(guide).toContain("flex-direction:column");

    const body = ruleBody(narrow, ".gbody{") || ruleBody(narrow, ".gbody {");
    expect(body).toContain("min-height:0");
    expect(body).toContain("overflow:auto");

    const foot = ruleBody(narrow, ".gfoot{") || ruleBody(narrow, ".gfoot {");
    expect(foot).toContain("flex:0 0 auto");
  });

  it("M03 窄屏开张盒：盒子不滚，店卡区滚，店名与页脚钉底", () => {
    const css = stripComments(readCss("setup.css"));
    const narrow = mediaBlock(css, 720, ".setupbox");
    expect(narrow).not.toBe("");

    const box = ruleBody(narrow, ".setupbox{") || ruleBody(narrow, ".setupbox {");
    expect(box).toContain("display:flex");
    expect(box).toContain("flex-direction:column");
    expect(box).toContain("overflow:hidden");

    const grid = ruleBody(narrow, ".sitegrid{") || ruleBody(narrow, ".sitegrid {");
    expect(grid).toContain("min-height:0");
    expect(grid).toContain("overflow:auto");
    expect(grid).toContain("grid-template-columns:1fr");

    for (const sel of [".namerow", ".sfoot"]) {
      const body = ruleBody(narrow, `${sel}{`) || ruleBody(narrow, `${sel} {`);
      expect(body, `${sel} 必须 flex:0 0 auto（钉底/钉顶，别被挤走）`).toContain("flex:0 0 auto");
    }
  });

  it("M05 窄屏评分列：吸顶 + 自身封顶可滚（只有吸顶会被容器底边顶走）", () => {
    const css = stripComments(readCss("hud.css"));
    const narrow = mediaBlock(css, 520, ".rcol.narrow");
    expect(narrow).not.toBe("");

    const col = ruleBody(narrow, ".rcol.narrow{") || ruleBody(narrow, ".rcol.narrow {");
    expect(col).toContain("position:sticky");
    expect(col).toMatch(/max-height:\s*min\(/);
    expect(col).toContain("overflow:auto");
  });
});
