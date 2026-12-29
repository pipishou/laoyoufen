import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const CSS = readFileSync(
  fileURLToPath(new URL("../src/ui/classic-v5-prefs.css", import.meta.url)),
  "utf8",
);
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
    if (selectors.every((s) => s.startsWith("@"))) continue;
    const decls: Decl[] = m[2]
      .split(";")
      .map((d) => d.trim())
      .filter(Boolean)
      .map((d) => {
        const i = d.indexOf(":");
        return { prop: d.slice(0, i).trim().toLowerCase(), value: d.slice(i + 1).trim() };
      });
    out.push({ selectors, decls });
  }
  return out;
}

const RULES = parseRules(CSS_NO_COMMENT);
const PREFIX = 'html[data-classic-skin="v5"] #hud .prefmodal';

function mustRule(selector: string): Rule {
  const rule = RULES.find((r) => r.selectors.includes(selector));
  if (!rule) throw new Error(`missing rule: ${selector}`);
  return rule;
}

function valueOf(rule: Rule, prop: string): string | undefined {
  return rule.decls.find((d) => d.prop === prop)?.value;
}

function hexToRgb(hex: string): [number, number, number] {
  const n = Number.parseInt(hex.replace("#", ""), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

function linear(channel: number): number {
  const s = channel / 255;
  return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
}

function luminance(rgb: [number, number, number]): number {
  return 0.2126 * linear(rgb[0]) + 0.7152 * linear(rgb[1]) + 0.0722 * linear(rgb[2]);
}

function contrastRatio(a: string, b: string): number {
  const la = luminance(hexToRgb(a));
  const lb = luminance(hexToRgb(b));
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
}

const ALLOWED_PROPS = new Set([
  "color",
  "background",
  "background-color",
  "border-color",
  "border-top-color",
  "border-right-color",
  "border-bottom-color",
  "border-left-color",
  "border-width",
  "border-style",
  "border-bottom",
  "border-top",
  "border-left",
  "border-bottom-width",
  "border-bottom-style",
  "box-shadow",
  "padding",
]);

const FORBIDDEN_PROPS = [
  "display",
  "visibility",
  "position",
  "width",
  "height",
  "min-width",
  "max-width",
  "min-height",
  "max-height",
  "font-size",
  "font-family",
  "z-index",
  "overflow",
  "opacity",
  "transform",
  "margin",
  "flex",
  "gap",
  "inset",
  "top",
  "left",
  "right",
  "bottom",
];

describe("MB103′ · classic V5 设置弹窗账册内页补皮（classic-v5-prefs.css）", () => {
  it("index.html 只挂一条 classic-v5-prefs.css，且紧跟 classic-v5-portrait.css 之后", () => {
    expect(HTML.split("./src/ui/classic-v5-prefs.css").length - 1).toBe(1);
    const portraitAt = HTML.indexOf('href="./src/ui/classic-v5-portrait.css"');
    const prefsAt = HTML.indexOf('href="./src/ui/classic-v5-prefs.css"');
    expect(portraitAt).toBeGreaterThan(-1);
    expect(prefsAt).toBeGreaterThan(portraitAt);
    const portraitLinkEnd = HTML.indexOf(">", portraitAt);
    const prefsLinkStart = HTML.lastIndexOf("<link", prefsAt);
    expect(portraitLinkEnd).toBeGreaterThan(-1);
    expect(prefsLinkStart).toBeGreaterThan(portraitLinkEnd);
    expect(HTML.slice(portraitLinkEnd + 1, prefsLinkStart)).not.toMatch(/<link\b/);
    expect(HTML).toContain('<link rel="stylesheet" href="./src/ui/classic-v5-prefs.css">');
  });

  it("所有规则全挂 html[data-classic-skin=\"v5\"] #hud .prefmodal，只写颜色/边框/硬影/纸底，无布局与显示声明", () => {
    expect(RULES.length).toBeGreaterThan(0);
    expect(CSS_NO_COMMENT).not.toContain("!important");
    expect(CSS_NO_COMMENT).not.toContain("@media");
    expect(CSS_NO_COMMENT).not.toMatch(/rgba?\(/i);

    for (const rule of RULES) {
      for (const sel of rule.selectors) {
        expect(sel.startsWith(`${PREFIX} `)).toBe(true);
      }
      for (const decl of rule.decls) {
        expect(ALLOWED_PROPS.has(decl.prop)).toBe(true);
        expect(FORBIDDEN_PROPS).not.toContain(decl.prop);
      }
    }
  });

  it("账册头：深靛 #26303c 底 + 米金 #f4e4bc 字 + 3px 铜鼓金压线；关闭键保持壮锦红对比", () => {
    const hd = mustRule(`${PREFIX} .prefhd`);
    expect(valueOf(hd, "background")).toBe("#26303c");
    expect(valueOf(hd, "color")).toBe("#f4e4bc");
    expect(valueOf(hd, "border-bottom")).toBe("3px solid #d7a343");

    const title = mustRule(`${PREFIX} .prefhd .dttl`);
    expect(valueOf(title, "color")).toBe("#ffe6a9");

    const close = mustRule(`${PREFIX} .prefhd .mclose`);
    expect(valueOf(close, "background")).toBe("#9d2f31");
    expect(valueOf(close, "color")).toBe("#ffe6a9");
    expect(valueOf(close, "border-color")).toBe("#171820");
  });

  it("分隔线用 V5 沙色 #c9a26b 点线；纸签按钮/恢复默认/说明区/底部关闭键的 V5 色值与硬影齐全", () => {
    const row = mustRule(`${PREFIX} .prefrow:not(:last-child)`);
    expect(valueOf(row, "border-bottom-color")).toBe("#c9a26b");
    expect(valueOf(row, "border-bottom-width")).toBe("2px");
    expect(valueOf(row, "border-bottom-style")).toBe("dotted");

    const val = mustRule(`${PREFIX} .prefval`);
    expect(valueOf(val, "background")).toBe("#fff8e6");
    expect(valueOf(val, "color")).toBe("#171820");
    expect(valueOf(val, "border-color")).toBe("#171820");
    expect(valueOf(val, "border-width")).toBe("2px");
    expect(valueOf(val, "border-style")).toBe("solid");
    expect(valueOf(val, "box-shadow")).toBe("2px 2px 0 #352224");

    const off = mustRule(`${PREFIX} .prefval.off`);
    expect(valueOf(off, "background")).toBe("#f4e4bc");
    expect(valueOf(off, "color")).toBe("#5b4a31");

    const step = mustRule(`${PREFIX} .prefval.step`);
    expect(valueOf(step, "background")).toBe("#d7a343");
    expect(valueOf(step, "color")).toBe("#171820");

    const reset = mustRule(`${PREFIX} .prefrow.prefreset .prefval`);
    expect(valueOf(reset, "background")).toBe("#9d2f31");
    expect(valueOf(reset, "color")).toBe("#ffe6a9");
    expect(valueOf(reset, "border-color")).toBe("#171820");

    const hover = mustRule(`${PREFIX} .prefval:hover`);
    expect(valueOf(hover, "background")).toBe("#3d7d50");
    expect(valueOf(hover, "color")).toBe("#fff8e6");

    const help = mustRule(`${PREFIX} .prefhelp`);
    expect(valueOf(help, "background")).toBe("#f4e4bc");
    expect(valueOf(help, "color")).toBe("#26303c");
    expect(valueOf(help, "box-shadow")).toBe("inset 0 2px 0 #c9a26b");

    const helpHint = mustRule(`${PREFIX} .prefhint`);
    expect(valueOf(helpHint, "color")).toBe("#5b4a31");

    const foot = mustRule(`${PREFIX} .preffoot`);
    expect(valueOf(foot, "color")).toBe("#5b4a31");

    const footClose = mustRule(`${PREFIX} .prefclose`);
    expect(valueOf(footClose, "background")).toBe("#d7a343");
    expect(valueOf(footClose, "color")).toBe("#171820");
    expect(valueOf(footClose, "box-shadow")).toBe("3px 3px 0 #352224");

    const footCloseHover = mustRule(`${PREFIX} .prefclose:hover`);
    expect(valueOf(footCloseHover, "background")).toBe("#3d7d50");
    expect(valueOf(footCloseHover, "color")).toBe("#fff8e6");
  });

  it("关键前景/背景对比度达到 AA（≥4.5:1），且不残留旧沙/旧棕", () => {
    expect(contrastRatio("#f4e4bc", "#26303c")).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio("#ffe6a9", "#9d2f31")).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio("#171820", "#fff8e6")).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio("#171820", "#d7a343")).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio("#5b4a31", "#f4e4bc")).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio("#5b4a31", "#fbf0cd")).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio("#5b4a31", "#fff8e6")).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio("#fff8e6", "#3d7d50")).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio("#26303c", "#f4e4bc")).toBeGreaterThanOrEqual(4.5);

    expect(CSS_NO_COMMENT).not.toContain("#c3ad84");
    expect(CSS_NO_COMMENT).not.toContain("#8a5a3b");
  });
});
