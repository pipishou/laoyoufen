import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

/**
 * 批 MB6′（解 P751 / P752）：触屏热区的**结构**断言。
 *
 * 为什么不放在 `src/` 里：`tsconfig` 的 `include` 只有 `src`，而 `src` 里 `import "node:fs"`
 * 会 TS2591。跟 `mobile-fold.test.ts` / `hud-fold.test.ts` 一样放 `tools/`。
 *
 * 这里守的是「44 真实像素」这件事的**写法**：`max(44px, 44px * var(--stage-inv))`
 * —— 舞台缩放 0.66 时 44 舞台像素只剩 29 真实像素，所以必须乘 `--stage-inv`。
 * 数字本身由 `tools/gate/mb6_probe.py` 在真浏览器里量。
 */

const HUD_CSS = readFileSync("src/ui/hud.css", "utf8");
const GUIDE_CSS = readFileSync("src/ui/guide.css", "utf8");

/** 去掉注释，免得注释里的示例写法被当成规则（批 MB5′ 踩过：注释吃掉整条规则）。 */
const strip = (css: string): string => css.replace(/\/\*[\s\S]*?\*\//g, "");

const HUD = strip(HUD_CSS);
const GUIDE = strip(GUIDE_CSS);

const TAP = /max\(44px,\s*calc\(44px\s*\*\s*var\(--stage-inv\s*,\s*1\)\)\)/;

describe("触屏热区（P751 / P752）", () => {
  it("配方滑杆的可点盒是 44 真实像素，不是 Chrome 默认的 10.9", () => {
    const block = HUD.slice(HUD.indexOf('.sl input[type="range"]'));
    const rule = block.slice(0, block.indexOf("}") + 1);
    expect(rule).toMatch(TAP);
    // 只写 height:44px 是错的：舞台缩放下那只有 29 真实像素
    expect(/height:\s*44px/.test(rule)).toBe(false);
  });

  it("引导卡三键的底座写法也是 44 真实像素", () => {
    const block = GUIDE.slice(GUIDE.indexOf(".guide .gbtn{"));
    const rule = block.slice(0, block.indexOf("}") + 1);
    expect(rule).toMatch(TAP);
  });

  it("窄屏那条覆盖规则不能再把三键压回 34", () => {
    // 窄屏是 `@media (max-width:520px)` 里第二条 `.guide .gbtn`
    const all = [...GUIDE.matchAll(/\.guide \.gbtn\{([^}]*)\}/g)].map((m) => m[1] ?? "");
    expect(all.length).toBeGreaterThanOrEqual(2);
    // 矮屏档那条只改宽度（min-width:0 / flex:1 1 0），不写 min-height —— 没写就是继承，
    // 不是压小；只要写了 min-height 就必须是 TAP。
    const withHeight = all.filter((body) => /min-height\s*:/.test(body));
    expect(withHeight.length, "至少一条规则要把高度钉成 TAP").toBeGreaterThanOrEqual(1);
    for (const body of withHeight) {
      // 两种等价写法：直接算 `calc(44px * var(--stage-inv))`，或吃全局地板 `var(--tap-min)`
      const ok = TAP.test(body) || /max\(44px,\s*var\(--tap-min/.test(body);
      expect(ok, `min-height 必须是 44 真实像素的地板写法，实得：${body.trim()}`).toBe(true);
    }
    for (const body of all) {
      expect(body).not.toMatch(/min-height:\s*34px/);
      // 任何规则都不许写死 44px 字面（舞台缩放下会变小）
      expect(body).not.toMatch(/min-height:\s*44px/);
    }
  });

  it("引导卡正文仍然是可滚的（抬高三键不许把正文挤没）", () => {
    // `.gbody` 有两条规则：基础那条只管配色，窄屏那条才管滚动 —— 取第一条会永远红
    const rules = [...GUIDE.matchAll(/\.guide \.gbody\{([^}]*)\}/g)].map((m) => m[1] ?? "");
    const good = rules.filter((r) => /min-height:\s*0/.test(r) && /overflow:\s*auto/.test(r));
    expect(good.length).toBeGreaterThanOrEqual(1);
  });
});
