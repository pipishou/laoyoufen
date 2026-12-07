import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";

/**
 * 批 MB9′ · 配方面板热区的结构契约（P777）
 *
 * 为什么用源码字符串断言而不是渲染：这五类控件的尺寸是 CSS 的事，
 * 而「地板有没有被写回来」这件事在合并时最容易被冲掉（尤其 .mact 的 18px 旧值）。
 * 行为读数在 tools/gate/mb9b_probe.py 里，两边一起才算数。
 */

const here = dirname(fileURLToPath(import.meta.url));
const HUD_CSS = readFileSync(resolve(here, "../src/ui/hud.css"), "utf-8").replace(/\r\n/g, "\n");

/** 去掉注释，避免「注释里写着旧值」造成假命中/假通过。 */
function stripComments(css: string): string {
  return css.replace(/\/\*[\s\S]*?\*\//g, "");
}

/** 取某个选择器的第一条规则体（花括号配对），找不到返回空串。允许 `.dhead{` 与 `.dhead {` 两种排法。 */
function ruleOf(css: string, selector: string): string {
  const head = new RegExp(selector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\\s*\\{");
  const m = head.exec(css);
  if (!m) return "";
  const start = m.index + m[0].length;
  let depth = 1;
  let i = start;
  while (i < css.length && depth > 0) {
    if (css[i] === "{") depth += 1;
    else if (css[i] === "}") depth -= 1;
    i += 1;
  }
  return css.slice(start, i - 1);
}

const BARE = stripComments(HUD_CSS);
const FLOOR = "var(--tap-floor, max(44px, var(--tap-min)))";

describe("配方面板热区地板（批 MB9′）", () => {
  it("五类控件都用同一条地板写法，不各写一个魔数", () => {
    const selectors = [".mtabs button", ".mclose", ".dhead", ".dbtn", ".macts .mact"];
    const missing = selectors.filter((sel) => !ruleOf(BARE, sel).includes(FLOOR));
    expect(missing).toEqual([]);
  });

  it(".mact 用真尺寸撑命中区，不靠 ::after 或 transform 假装放大", () => {
    const body = ruleOf(BARE, ".macts .mact");
    expect(body).toContain(FLOOR);
    expect(body).not.toContain("::after");
    expect(body).not.toContain("transform");
    // 旧的 18px 只允许出现在注释里（已被 stripComments 去掉）
    expect(body).not.toMatch(/width:\s*18px/);
    expect(body).not.toMatch(/height:\s*18px/);
  });

  it(".macts 允许折行：窄屏四枚地板放不下时不撑破面板", () => {
    const body = ruleOf(BARE, ".macts");
    expect(body).toMatch(/flex-wrap:\s*wrap/);
  });

  it(".dhead 居中而不是 baseline：44 高时文字不会贴顶", () => {
    const body = ruleOf(BARE, ".dhead");
    expect(body).toMatch(/align-items:\s*center/);
    expect(body).toContain(FLOOR);
  });
});
