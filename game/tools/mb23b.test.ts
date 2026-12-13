import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";

/**
 * 批 MB23′（副窗1）结构契约：横屏 `.fzbtn` 的热区地板与布局方向。
 *
 * 这批的结论是「P910 只是没量过，量了是好的」—— 所以**没有改产品代码**。
 * 结构测试因此不是「钉住新写法」，而是把**现状里那几条救命规则**钉住，
 * 防止后来的人清理注释 / 重排 CSS 时把地板或 `[hidden]` 拿掉（那样
 * 1440×900 的 51.6 会塌回 33，而探针要连浏览器才看得见）。
 *
 * 两条踩过的坑都写进辅助函数：
 * 1. `hud.css` 是纯 CRLF，读进来先归一到 LF 再按 `\n` 拼锚点；
 * 2. 规则体里**有注释**，而注释里会写 `}`（`.panel { pointer-events: none; }` 那句），
 *    只按第一个 `}` 截断会把规则截成半截、断言假红。所以先剥 CSS 注释再取规则体。
 */

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..");

function src(rel: string): string {
  return readFileSync(resolve(ROOT, rel), "utf8").replace(/\r\n/g, "\n");
}

/** 剥 CSS 注释（只用于结构断言；`--` 之类不碰）。 */
function stripCssComments(css: string): string {
  return css.replace(/\/\*[\s\S]*?\*\//g, "");
}

/** 某个选择器出现的**所有**规则体（同名选择器在文件里有两处，只取第一处会踩空）。 */
function ruleBodies(css: string, selector: string): string[] {
  const out: string[] = [];
  let at = css.indexOf(selector);
  while (at >= 0) {
    const open = css.indexOf("{", at);
    const close = css.indexOf("}", open);
    if (open < 0 || close < 0) break;
    out.push(css.slice(open + 1, close));
    at = css.indexOf(selector, close);
  }
  return out;
}

function ruleBody(css: string, selector: string): string {
  return ruleBodies(css, selector)[0] ?? "";
}

const CSS = stripCssComments(src("src/ui/hud.css"));
const HUD = src("src/ui/hud.ts");

describe("横屏营业期三按钮（P910 的现状契约）", () => {
  it("`.fzbtn` 的高度/宽度地板走 --tap-floor（44 屏幕 px），不是自己写 44px", () => {
    const body = ruleBody(CSS, ".fzbtn {");
    expect(body).toContain("min-height: var(--tap-floor, max(44px, var(--tap-min)))");
    // 只放大热区、不动字号：字号必须仍然来自字阶
    expect(body).toContain("font-size: var(--t-0)");
    // `.panel{pointer-events:none}` 会继承下来，没有这一行 elementFromPoint 会穿过去
    expect(body).toContain("pointer-events: auto");
    // 不许为了「看起来够大」加 !important（会盖掉 disabled / 竖屏覆盖）
    expect(body).not.toContain("!important");
  });

  it("三枚按钮都长在 `#right` 里（不是底部菜单、不是浮层）", () => {
    const from = HUD.indexOf('id="right"');
    const to = HUD.indexOf('id="float"');
    expect(from).toBeGreaterThan(0);
    expect(to).toBeGreaterThan(from);
    const right = HUD.slice(from, to);
    expect(right).toContain('class="fzacts"');
    expect(right).toContain("data-frenzy-open");
    expect(right).toContain('data-shift="serve"');
    expect(right).toContain('data-shift="pull"');
    // 三枚，一枚不多一枚不少（多出来的是第二套入口，P908 的老病）
    expect(right.match(/class="fzbtn/g)?.length).toBe(3);
  });

  it("横屏是竖排（`.fzacts` 列方向），一行横排只在竖屏守卫块里", () => {
    expect(ruleBody(CSS, ".fzacts {")).toContain("flex-direction: column");
    // 一行横排那条 `flex-wrap: nowrap` 必须在竖屏守卫块里，且**热卖这一族**只此一处 ——
    // 横屏 `#right` 高得多，竖排更好按；挪到全局，1440 档三枚会挤成一行、宽度不再 199。
    // 批 MB34′ 把口径从「全文件只此一处」收紧到「热卖族只此一处」：批 MB32′ 给 `.dayhd`
    // （打烊单标题行）也加了一条 `nowrap`，那是另一族的正当用法，全文件计数会误判成红。
    const portrait = ruleBodies(CSS, 'html[data-stage="portrait"] #right .frenzy {');
    expect(portrait.some((b) => b.includes("flex-wrap: nowrap"))).toBe(true);
    const frenzyNowrap = [...CSS.matchAll(/([^{}]+)\{([^{}]*)\}/g)]
      .filter(([, sel, body]) => /frenzy|fzacts|fzbtn|fzbar/.test(sel) && /flex-wrap:\s*nowrap/.test(body))
      .map(([, sel]) => sel.trim());
    expect(frenzyNowrap).toHaveLength(1);
    expect(frenzyNowrap[0]).toContain('html[data-stage="portrait"] #right .frenzy');
    // 竖屏那条 `width:auto` 也只在守卫块里（横屏要撑满 100%）
    const portraitBtn = ruleBodies(CSS, 'html[data-stage="portrait"] #right .frenzy .fzbtn {');
    expect(portraitBtn.some((b) => b.includes("width: auto"))).toBe(true);
    expect(ruleBody(CSS, ".fzbtn {")).toContain("width: 100%");
  });

  it("`[hidden]` 显式写回 display:none（`display:block` 会盖掉浏览器的默认值）", () => {
    expect(ruleBody(CSS, ".fzbtn[hidden] {")).toContain("display: none");
  });
});
