import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

/**
 * 批 MB7′（解 P641 / P644）：顶栏「紧」档的两条**结构**契约。
 *
 * 为什么不放 `src/`：`tsconfig` 的 `include` 只有 `src`，`src` 里 `import "node:fs"` 会 TS2591
 * （与 `tap-target.test.ts` / `mobile-fold.test.ts` 同一处理）。
 *
 * 这里守的是「做法」，数字（320 舞台 px、210 舞台 px、每秒几次回流）由
 * `tools/gate/mb7_probe.py` 在真浏览器里量 —— 结构测试只能证明「没有改回老写法」。
 */

const HUD_TS = readFileSync("src/ui/hud.ts", "utf8");
const RESP_CSS = readFileSync("src/ui/hud.responsive.css", "utf8");

/** 去掉注释：批 MB5′ 踩过「注释里的示例写法被当成规则」的坑。 */
const strip = (css: string): string => css.replace(/\/\*[\s\S]*?\*\//g, "");

const RESP = strip(RESP_CSS);

/** 取某个选择器后面那条规则体（到第一个 `}` 为止）。 */
const ruleOf = (css: string, selector: string): string => {
  const i = css.indexOf(selector);
  if (i < 0) return "";
  const open = css.indexOf("{", i);
  return open < 0 ? "" : css.slice(open, css.indexOf("}", open) + 1);
};

/** 取 `@media (max-height: 500px) { … }` 那一段（矮屏块，按括号配平截）。 */
const shortBlock = (): string => {
  const start = RESP.indexOf("@media (max-height: 500px)");
  if (start < 0) return "";
  let depth = 0;
  for (let i = RESP.indexOf("{", start); i < RESP.length; i += 1) {
    if (RESP[i] === "{") depth += 1;
    if (RESP[i] === "}") {
      depth -= 1;
      if (depth === 0) return RESP.slice(start, i + 1);
    }
  }
  return "";
};

describe("P641 · 紧档要摘掉常客/喜好", () => {
  it("矮屏 + data-tight 时隐藏常客/喜好那一项", () => {
    const block = shortBlock();
    expect(block).toContain("#topbar[data-tight] .stat[data-regs-stat]");
    expect(ruleOf(block, "#topbar[data-tight] .stat[data-regs-stat]")).toMatch(/display:\s*none/);
  });

  it("不用 `:has()`（老安卓 WebView 90 上下不认，批 FB′ 解 P633 的教训）", () => {
    expect(RESP.includes(":has(")).toBe(false);
    // 所以模板上必须挂属性，CSS 才有东西可选
    expect(HUD_TS).toContain("data-regs-stat");
  });

  it("让项清单里写着常客与喜好 —— 注释与 CSS 不能各说一套", () => {
    expect(HUD_TS).toContain('"常客与喜好"');
  });
});

describe("P644 · 量测不再每秒回流", () => {
  it("签名只看字符数，不再比较整串 textContent", () => {
    expect(HUD_TS).toContain("export function widthSignatureOf");
    expect(HUD_TS).toMatch(/texts\.map\(\(t\) => t\.length\)/);
    // 老写法：整串比较（时钟每秒变 ⇒ 每秒一次强制回流）
    expect(HUD_TS.includes("lastTopbarText")).toBe(false);
    expect(HUD_TS.includes("el.topbar.textContent !== ")).toBe(false);
  });

  it("文字长度不变的宽度变化由观察器负责", () => {
    expect(HUD_TS).toContain("new ResizeObserver");
    expect(HUD_TS).toContain("requestAnimationFrame");
    expect(HUD_TS).toContain('addEventListener("resize"');
    expect(HUD_TS).toContain('addEventListener("orientationchange"');
  });

  it("一帧只量一次：rAF 句柄挡住同一帧里的重复请求", () => {
    expect(HUD_TS).toMatch(/if \(topbarRaf !== 0\) return;/);
  });
});
