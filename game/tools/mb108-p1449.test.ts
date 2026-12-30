import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const read = (rel: string) => readFileSync(fileURLToPath(new URL(rel, import.meta.url)), "utf8");
const CSS = read("../src/ui/classic-v5-residual.css");
const CSS_NO_COMMENT = CSS.replace(/\/\*[\s\S]*?\*\//g, "");
const HUD_CSS = read("../src/ui/hud.css");
const SHOP_TS = read("../src/ui/panels/shop.ts");
const INDEX_HTML = read("../index.html");

const V5 = 'html[data-classic-skin="v5"]';
const LEGEND = `${V5} #hud .modal .pane[data-pane="shop"] .smlegend`;
const SWATCH = `${LEGEND} .smk`;
const SEVEN_CLASSES = [
  "sm-seat",
  "sm-kitchen",
  "sm-wall",
  "sm-counter",
  "sm-decor",
  "sm-cust",
  "sm-staff",
];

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
        return { prop: d.slice(0, i).trim(), value: d.slice(i + 1).trim() };
      });
    out.push({ selectors, decls });
  }
  return out;
}

const RULES = parseRules(CSS_NO_COMMENT);

function exactRule(selector: string): Rule {
  const matches = RULES.filter((r) => r.selectors.length === 1 && r.selectors[0] === selector);
  expect(matches, `missing exact rule: ${selector}`).toHaveLength(1);
  return matches[0];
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

function contrast(fgHex: string, bgHex: string): number {
  const a = luminance(hexToRgb(fgHex));
  const b = luminance(hexToRgb(bgHex));
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
}

describe("MB108′ P1449 classic V5 店铺图例色块可读性", () => {
  it("新规则只落在 classic V5 店铺图例作用域，旧分组规则保留且 residual 仍最后加载", () => {
    const legend = exactRule(LEGEND);
    const swatch = exactRule(SWATCH);

    for (const rule of [legend, swatch]) {
      expect(rule.selectors).toHaveLength(1);
      expect(rule.selectors[0].startsWith(`${V5} `)).toBe(true);
      expect(rule.selectors[0]).toContain('#hud .modal .pane[data-pane="shop"] .smlegend');
    }

    const oldGrouped = RULES.find((r) => r.selectors.length === 2 && r.selectors.includes(SWATCH));
    expect(oldGrouped, "MB107 旧分组规则应保持原样").toBeDefined();

    const links = Array.from(INDEX_HTML.matchAll(/href="(\.\/src\/ui\/[^"]+\.css)"/g), (m) => m[1]);
    const idx = (name: string) => links.indexOf(`./src/ui/${name}`);
    const residual = idx("classic-v5-residual.css");
    expect(residual).toBeGreaterThan(idx("hud.css"));
    for (const prior of [
      "classic-v5.css",
      "classic-v5-deep.css",
      "classic-v5-prefs.css",
      "classic-v5-todaycards.css",
    ]) {
      expect(residual, `residual 应晚于 ${prior}`).toBeGreaterThan(idx(prior));
    }
  });

  it("七类色块全部来自真实图例 DOM，并统一命中未按类别收窄的 .smk 规则", () => {
    const emitted = Array.from(SHOP_TS.matchAll(/class="smk (sm-[a-z]+)"/g), (m) => m[1]);
    expect(emitted).toEqual(SEVEN_CLASSES);

    for (const kind of SEVEN_CLASSES) {
      expect(HUD_CSS).toContain(`.smlegend .smk.${kind}`);
    }

    const swatch = exactRule(SWATCH);
    expect(swatch.selectors).toEqual([SWATCH]);
    for (const kind of SEVEN_CLASSES) {
      expect(swatch.selectors[0]).not.toContain(kind);
    }
  });

  it("统一 2px 不透明靛墨硬框并保留木色内硬影，只改 box-shadow 不碰尺寸与布局", () => {
    const swatch = exactRule(SWATCH);
    expect(swatch.decls.map((d) => d.prop)).toEqual(["box-shadow"]);

    const shadow = valueOf(swatch, "box-shadow");
    expect(shadow).toBe("0 0 0 2px #171820, inset -2px -2px 0 #7a4a36");
    const layers = shadow!.split(",").map((s) => s.trim());
    expect(layers[0]).toBe("0 0 0 2px #171820");
    expect(layers).toContain("inset -2px -2px 0 #7a4a36");
    expect(shadow).not.toMatch(/rgba?\(|transparent|color-mix|currentColor/i);

    for (const prop of [
      "width",
      "height",
      "padding",
      "margin",
      "display",
      "border",
      "border-width",
      "font-size",
      "line-height",
      "gap",
      "transform",
    ]) {
      expect(valueOf(swatch, prop), `不应写布局属性 ${prop}`).toBeUndefined();
    }
    expect(CSS_NO_COMMENT).not.toContain("!important");
  });

  it("图例文字保持 #7a4a36 on 米纸 #fbf0cd（6.45:1 ≥ 4.5），靛墨外框对纸面同样高对比", () => {
    const legend = exactRule(LEGEND);
    expect(legend.decls).toEqual([{ prop: "color", value: "#7a4a36" }]);
    expect(valueOf(legend, "opacity")).toBeUndefined();

    const textContrast = contrast("#7a4a36", "#fbf0cd");
    expect(textContrast).toBeGreaterThanOrEqual(4.5);
    expect(textContrast).toBeCloseTo(6.45, 1);

    const frameContrast = contrast("#171820", "#fbf0cd");
    expect(frameContrast).toBeGreaterThanOrEqual(4.5);
  });
});
