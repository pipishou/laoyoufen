/*批 MB16′（P853）：事件弹窗的上下余量按屏幕像素算。

结构契约（守写法，不守像素）：`.eventbox` 的 max-height 必须是「100% 减掉 *屏幕* 像素」，
也就是必须乘 `--stage-inv`；不许回到 24 舞台 px（那在 320 档只有 13.3 屏幕 px），
也不许写成百分比（`94%` 会随容器高度漂）。
*/
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "..");
const cssPath = path.join(root, "src/ui/hud.css");
const tsPath = path.join(root, "src/ui/viewport.ts");

function stripComments(src: string): string {
  return src.replace(/\/\*[\s\S]*?\*\//g, "");
}

/** 取某条规则的花括号内容（名字精确匹配，避免命中 `.eventbox .x` 这类后代选择器）。 */
function ruleBody(src: string, selector: string): string {
  const clean = stripComments(src);
  const re = new RegExp("(^|[},])\\s*" + selector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\\s*\\{", "g");
  let m: RegExpExecArray | null;
  while ((m = re.exec(clean))) {
    const open = clean.indexOf("{", m.index);
    let depth = 0;
    for (let i = open; i < clean.length; i += 1) {
      if (clean[i] === "{") depth += 1;
      else if (clean[i] === "}") {
        depth -= 1;
        if (depth === 0) return clean.slice(open + 1, i);
      }
    }
  }
  return "";
}

const css = fs.readFileSync(cssPath, "utf8");
const ts = fs.readFileSync(tsPath, "utf8");
const box = ruleBody(css, ".eventbox");
const body = ruleBody(css, ".eventbody");

describe("P853 · 事件弹窗上下余量按屏幕像素算", () => {
  it("`.eventbox` 的 max-height 乘了 `--stage-inv`，不再用裸舞台 px", () => {
    expect(box).toContain("max-height: calc(100% - 30px * var(--stage-inv, 1))");
    expect(box).not.toContain("calc(100% - 24px)");
    expect(box).not.toMatch(/max-height:\s*\d+%/);
  });

  it("30 这个数就是「上下各 15 屏幕 px」，写死在一条规则里、别处不再重复", () => {
    expect((css.match(/30px \* var\(--stage-inv, 1\)/g) ?? []).length).toBe(1);
  });

  it("`--stage-inv` 由 viewport 每次 apply 写入（= 1 / 舞台缩放）", () => {
    expect(ts).toContain('--stage-inv');
    expect(ts).toMatch(/setProperty\("--stage-inv", \(1 \/ info\.scale\)\.toFixed\(4\)\)/);
  });

  it("封顶之后正文自己滚、盒子仍是可伸缩列（P844 不回退）", () => {
    expect(box).toContain("overflow: hidden");
    expect(box).toContain("flex-direction: column");
    expect(body).toContain("overflow-y: auto");
    expect(body).toContain("min-height: 0");
  });

  it("旧写法在 CSS 里彻底消失（含注释也不再教人用 24px）", () => {
    expect(css).not.toContain("calc(100% - 24px)");
  });
});
