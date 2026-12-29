import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const CSS = readFileSync(fileURLToPath(new URL("../src/ui/classic-v5-deep.css", import.meta.url)), "utf8");
const HTML = readFileSync(fileURLToPath(new URL("../index.html", import.meta.url)), "utf8");
const CSS_NO_COMMENT = CSS.replace(/\/\*[\s\S]*?\*\//g, "");

type Decl = { prop: string; value: string };
type Rule = { selectors: string[]; decls: Decl[] };

function parseRules(css: string): Rule[] {
  const out: Rule[] = [];
  const re = /([^{}]+)\{([^{}]*)\}/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(css)) !== null) {
    const selectors = m[1]
      .split(",")
      .map((s) => s.trim().replace(/\s+/g, " "))
      .filter(Boolean);
    const decls: Decl[] = m[2]
      .split(";")
      .map((d) => d.trim())
      .filter(Boolean)
      .map((d) => {
        const i = d.indexOf(":");
        return { prop: d.slice(0, i).trim(), value: d.slice(i + 1).trim() };
      });
    out.push({ selectors, decls });
  }
  return out;
}

const RULES = parseRules(CSS_NO_COMMENT);
const SELECTORS = RULES.flatMap((r) => r.selectors);

function hasSelector(fragment: string): boolean {
  return SELECTORS.some((s) => s.includes(fragment));
}

describe("MB102′ 广西像素风 · 深层子屏 V5 收口（月报 / 图鉴 / 比赛 / 员工 / 店铺 / 账本内嵌表单）", () => {
  it("新 CSS 被 index.html 引用，且在 hud.css 与 classic-v5.css 之后", () => {
    const deepAt = HTML.indexOf('href="./src/ui/classic-v5-deep.css"');
    expect(deepAt).toBeGreaterThan(-1);
    expect(HTML.split('href="./src/ui/classic-v5-deep.css"').length - 1).toBe(1);
    expect(deepAt).toBeGreaterThan(HTML.indexOf('href="./src/ui/hud.css"'));
    expect(deepAt).toBeGreaterThan(HTML.indexOf('href="./src/ui/classic-v5.css"'));
    expect(CSS_NO_COMMENT.trim().length).toBeGreaterThan(0);
    expect(RULES.length).toBeGreaterThanOrEqual(40);
  });

  it("每条规则都挂在 html[data-classic-skin=\"v5\"] 且限定到具体 pane；深层子页选择器齐全", () => {
    for (const rule of RULES) {
      for (const sel of rule.selectors) {
        expect(sel.startsWith('html[data-classic-skin="v5"]')).toBe(true);
        expect(sel).toContain('#hud .modal .pane[data-pane="');
      }
    }

    // 月报 / 结算 / 月度账本 / 街上听来的 / 门路
    expect(hasSelector('pane[data-pane="ledger"] .report')).toBe(true);
    expect(hasSelector('pane[data-pane="ledger"] .report .rline')).toBe(true);
    expect(hasSelector('pane[data-pane="ledger"] .report .widebtn')).toBe(true);
    expect(hasSelector('pane[data-pane="ledger"] .lrow')).toBe(true);
    expect(hasSelector('pane[data-pane="ledger"] .lsi')).toBe(true);

    // 图鉴内部：chips / 成就卡 / 四维图例 / 地图 / 街坊报 / 笔记本 / 手册
    expect(hasSelector('pane[data-pane="collection"] .cchip.on')).toBe(true);
    expect(hasSelector('pane[data-pane="collection"] .tcard.on')).toBe(true);
    expect(hasSelector('pane[data-pane="collection"] .trow2 .tdim2')).toBe(true);
    expect(hasSelector('pane[data-pane="collection"] .mmap .mcell.here')).toBe(true);
    expect(hasSelector('pane[data-pane="collection"] .mmap .mcell.lock')).toBe(true);
    expect(hasSelector('pane[data-pane="collection"] .nghd')).toBe(true);
    expect(hasSelector('pane[data-pane="collection"] .mpage .mread')).toBe(true);

    // 比赛子页
    expect(hasSelector('pane[data-pane="contest"] .tgname')).toBe(true);
    expect(hasSelector('pane[data-pane="contest"] .widebtn')).toBe(true);
    expect(hasSelector('pane[data-pane="contest"] .lrow')).toBe(true);

    // 员工
    expect(hasSelector('pane[data-pane="staff"] .crewbox')).toBe(true);
    expect(hasSelector('pane[data-pane="staff"] .rallybox')).toBe(true);
    expect(hasSelector('pane[data-pane="staff"] .lrow.resting')).toBe(true);

    // 店铺内嵌表单（选择键、分店选区的区卡、行内旧色引句）
    expect(hasSelector('pane[data-pane="shop"] .pickbtn')).toBe(true);
    expect(hasSelector('pane[data-pane="shop"] .dpick.on')).toBe(true);
    expect(hasSelector('pane[data-pane="shop"] .lmeta[style*="color"]')).toBe(true);
    expect(hasSelector('.lbtns button.on')).toBe(true);
    expect(hasSelector('.lbtns button.danger')).toBe(true);
    expect(hasSelector('.lbtns button:disabled')).toBe(true);

    // 配方「火候」子页量表的旧色相
    expect(hasSelector('pane[data-pane="recipe"] .beatmeter .bzone')).toBe(true);
    expect(hasSelector('pane[data-pane="recipe"] .beatmeter .bcore')).toBe(true);
    expect(hasSelector('pane[data-pane="recipe"] .beatbtn.off')).toBe(true);

    // 色值只用 V5 色板，不带旧棕米字面量 / 半透明旧金 / 模糊 / 渐变
    expect(CSS_NO_COMMENT).not.toMatch(/#(?:8a7a63|3b2b1d|4a3324|d05b4f|f2a33c|5fa34f|ffc845|3f8bc9|c3ad84|fdf6e3|f5e9cc|8a5a3b)\b/i);
    expect(CSS_NO_COMMENT).not.toMatch(/rgba?\(/i);
    expect(CSS_NO_COMMENT).not.toMatch(/blur\(|gradient\(/i);
    for (const hex of ["#171820", "#26303c", "#fbf0cd", "#fff8e6", "#7a4a36", "#d7a343", "#bf3a39", "#3d7d50", "#f4e4bc"]) {
      expect(CSS_NO_COMMENT.toLowerCase()).toContain(hex);
    }
  });

  it("没有全局重置 / 隐藏功能控件 / 布局改动，只动颜色、边框色、硬影与底色", () => {
    const allowed = new Set([
      "background",
      "color",
      "border-color",
      "border-bottom-color",
      "border-top-color",
      "border-left-color",
      "box-shadow",
      "opacity",
    ]);
    let importantCount = 0;
    for (const rule of RULES) {
      for (const decl of rule.decls) {
        expect(allowed.has(decl.prop)).toBe(true);
        expect(decl.prop).not.toMatch(/display|visibility|position|width|height|padding|margin|font-size|content|overflow|pointer-events|transform|filter/);
        if (decl.value.includes("!important")) {
          importantCount += 1;
          expect(rule.selectors.join(",")).toContain('.lmeta[style*="color"]');
        }
      }
      for (const sel of rule.selectors) {
        expect(sel).not.toBe("*");
        expect(sel).toMatch(/\[data-pane="/);
      }
    }
    expect(importantCount).toBe(1);
    expect(CSS_NO_COMMENT).not.toMatch(/display\s*:|visibility\s*:|pointer-events\s*:|:root|--tap-floor/);
    expect(CSS_NO_COMMENT).not.toMatch(/hidden/);
    expect(CSS_NO_COMMENT).not.toMatch(/\b(?:min-height|max-height|min-width|max-width|width|height|left|right|top|bottom)\s*:/);
    expect(CSS_NO_COMMENT).not.toMatch(/\b(?:padding|margin)(?:-[a-z]+)?\s*:/);
  });
});
