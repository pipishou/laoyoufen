/**
 * 打烊单按钮的「44 屏幕像素地板」（批 MB7′，解 P672）。
 *
 * 为什么是结构断言：缺口的根因是 `hud.responsive.css` 把 `min-height: var(--tap-min)`
 * 包在 `@media (pointer: coarse)` 里 —— fine 指针（桌面窗口、DevTools 手机模拟）
 * 一条都吃不到，实测只有 30.6–33.4 屏幕像素。这种「少一层媒体查询就静默变矮」的问题
 * 运行时看不出来，只有把源码钉住才守得住。
 *
 * 放 `game/tools/` 而不是 `src/ui/`：tsconfig 的 include 只有 `src` 与 `vite.config.ts`，
 * `src` 里 import `node:fs` 会让 tsc 报 TS2591（MB5′ 踩过）。
 */
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const HERE = dirname(fileURLToPath(import.meta.url));
const SRC = resolve(HERE, "..", "src", "ui");
const hudCss = readFileSync(resolve(SRC, "hud.css"), "utf-8");
const respCss = readFileSync(resolve(SRC, "hud.responsive.css"), "utf-8");

/** 只留声明体：注释里提到 `min-height: auto` 不算 */
const stripComments = (css: string): string => css.replace(/\/\*[\s\S]*?\*\//g, "");

/** 取某个选择器（精确到 `sel {`）的声明体；找不到返回 null */
function ruleBody(css: string, sel: string): string | null {
  const clean = stripComments(css);
  const at = clean.indexOf(`\n${sel} {`);
  const at2 = clean.indexOf(`${sel} {`);
  const start = at >= 0 ? at : at2;
  if (start < 0) return null;
  const open = clean.indexOf("{", start);
  const close = clean.indexOf("}", open);
  if (open < 0 || close < 0) return null;
  return clean.slice(open + 1, close);
}

const FLOOR = /min-height:\s*max\(\s*44px\s*,\s*var\(--tap-min\s*\)\s*\)/;

describe("打烊单按钮 44 屏幕像素地板（P672）", () => {
  it("`.daybtn` 自己有地板，且是 `max(44px, var(--tap-min))`", () => {
    const body = ruleBody(hudCss, ".daybtn");
    expect(body, "hud.css 里找不到 `.daybtn {` 规则").not.toBeNull();
    expect((body as string).replace(/\s+/g, " ")).toMatch(FLOOR);
  });

  it("地板不依赖 `pointer: coarse`：`hud.css` 里 `.daybtn` 那条不带媒体查询", () => {
    // 病根：hud.responsive.css 那条 `min-height` 在 @media (pointer: coarse) 里。
    // 这里钉住「hud.css 里的 `.daybtn` 规则本体直接带地板」，注释里提到 max-height 不算。
    const clean = stripComments(hudCss);
    const idx = clean.indexOf(".daybtn {");
    expect(idx).toBeGreaterThan(-1);
    const body = clean.slice(clean.indexOf("{", idx) + 1, clean.indexOf("}", idx));
    expect(body).toContain("max(44px, var(--tap-min))");
    // `.daybtn` 的规则体里不该出现 `position: fixed`（舞台坐标系里 fixed 会跑出舞台）
    expect(body).not.toContain("position: fixed");
  });

  it("`--tap-min` 仍然声明在 `:root` 上（除以 `--stage-scale` 才有 44 屏幕像素）", () => {
    const body = ruleBody(respCss, ":root");
    expect(body, "hud.responsive.css 里找不到 `:root {`").not.toBeNull();
    expect((body as string).replace(/\s+/g, " ")).toContain("--tap-min: calc(44px / var(--stage-scale, 1))");
  });

  it("事件弹窗的 `.evtbtn` 同样有地板（顺手，同一类点击目标）", () => {
    const body = ruleBody(hudCss, ".evtbtn");
    expect(body).not.toBeNull();
    expect((body as string).replace(/\s+/g, " ")).toMatch(FLOOR);
  });

  it("地板没用 `!important`、没改字号地板", () => {
    for (const sel of [".daybtn", ".evtbtn"]) {
      const body = (ruleBody(hudCss, sel) as string).replace(/\s+/g, " ");
      expect(body, `${sel} 用了 !important`).not.toContain("!important");
      // 字号地板 9.5 是全局约定，按钮本级只许用 var(--t-*)，不许写死 px
      expect(body, `${sel} 写死了 font-size`).not.toMatch(/font-size:\s*\d+(\.\d+)?px/);
    }
  });
});
