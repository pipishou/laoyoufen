import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const CSS = readFileSync(fileURLToPath(new URL("../src/ui/classic-v5-deep.css", import.meta.url)), "utf8");
const HUD_CSS = readFileSync(fileURLToPath(new URL("../src/ui/hud.css", import.meta.url)), "utf8");
const CSS_NO_COMMENT = CSS.replace(/\/\*[\s\S]*?\*\//g, "");
const HUD_NO_COMMENT = HUD_CSS.replace(/\/\*[\s\S]*?\*\//g, "");

const MARKER = "/* ---------- 批 MB103′";
const markerAt = CSS.indexOf(MARKER);
const TAIL_NO_COMMENT = markerAt >= 0 ? CSS.slice(markerAt).replace(/\/\*[\s\S]*?\*\//g, "") : "";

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

const NEW_RULES = parseRules(TAIL_NO_COMMENT);

function mustRule(selector: string): Rule {
  const rule = NEW_RULES.find((r) => r.selectors.includes(selector));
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

function contrastRatio(a: [number, number, number], b: [number, number, number]): number {
  const la = luminance(a);
  const lb = luminance(b);
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
}

function contrastAtOpacity(fgHex: string, bgHex: string, opacity: number): number {
  const fg = hexToRgb(fgHex);
  const bg = hexToRgb(bgHex);
  const blended: [number, number, number] = [
    Math.round(fg[0] * opacity + bg[0] * (1 - opacity)),
    Math.round(fg[1] * opacity + bg[1] * (1 - opacity)),
    Math.round(fg[2] * opacity + bg[2] * (1 - opacity)),
  ];
  return contrastRatio(blended, bg);
}

describe("MB103′ 广西像素风 · 深层页签硬边与未达成/锁定态对比收口", () => {
  it("追加规则位于文件末尾，全部限定 classic V5 与对应 pane，且只改颜色/硬影/不透明度", () => {
    expect(markerAt).toBeGreaterThan(CSS.indexOf(".beatbtn.off"));
    expect(TAIL_NO_COMMENT.trim().length).toBeGreaterThan(0);
    expect(NEW_RULES.length).toBe(4);

    for (const rule of NEW_RULES) {
      for (const sel of rule.selectors) {
        expect(sel.startsWith('html[data-classic-skin="v5"]')).toBe(true);
        expect(sel).toContain('#hud .modal .pane[data-pane="');
      }
      for (const decl of rule.decls) {
        expect(["border-color", "box-shadow", "opacity"]).toContain(decl.prop);
      }
    }

    expect(TAIL_NO_COMMENT).not.toContain("!important");
    expect(TAIL_NO_COMMENT).not.toContain("@media");
  });

  it("D5 .shopmap 保留 2px 内描边语义，旧透明软影换成 V5 墨边与硬影", () => {
    const rule = mustRule('html[data-classic-skin="v5"] #hud .modal .pane[data-pane="shop"] .shopmap');
    expect(valueOf(rule, "border-color")).toBe("#171820");
    expect(valueOf(rule, "box-shadow")).toBe("inset 0 0 0 2px #7a4a36, 4px 4px 0 #352224");
    expect(TAIL_NO_COMMENT).not.toMatch(/rgba?\(/i);
    expect(TAIL_NO_COMMENT).not.toContain("#d9c7a0");
  });

  it("D8 .ptree .pc 旧沙影换成 V5 硬影 #352224，直接覆盖旧影且保留 .pc.blk 锁定态", () => {
    const rule = mustRule(
      'html[data-classic-skin="v5"] #hud .modal .pane[data-pane="perk"] .ptree .pc:not(.on)',
    );
    expect(valueOf(rule, "box-shadow")).toBe("3px 3px 0 #352224");
    expect(TAIL_NO_COMMENT).not.toContain("@media");
    expect(HUD_NO_COMMENT).toMatch(/\.pane \.pc\.blk\{opacity:\.62;border-style:dotted;cursor:default\}/);
    expect(TAIL_NO_COMMENT).not.toContain(".pc.blk");
    expect(TAIL_NO_COMMENT).not.toMatch(/\.pc\.on\b/);
    expect(TAIL_NO_COMMENT).not.toMatch(/border-style\s*:/);
  });

  it("D4 未达成 .tcard 与 .mcell.lock 解除父级透明度压暗，虚线标记保留且对比达到 4.5:1", () => {
    const cardRule = mustRule(
      'html[data-classic-skin="v5"] #hud .modal .pane[data-pane="collection"] .tcard:not(.on)',
    );
    const cellRule = mustRule(
      'html[data-classic-skin="v5"] #hud .modal .pane[data-pane="collection"] .mmap .mcell.lock',
    );
    expect(valueOf(cardRule, "opacity")).toBe("1");
    expect(valueOf(cellRule, "opacity")).toBe("1");

    expect(HUD_NO_COMMENT).toMatch(/\.tcard \{[\s\S]*?border: 2px dashed var\(--shadow\);/);
    expect(HUD_NO_COMMENT).toMatch(
      /\.mmap \.mcell\.lock\{background:transparent;border:1px dashed var\(--sand\);opacity:\.7\}/,
    );
    expect(CSS_NO_COMMENT).toMatch(
      /pane\[data-pane="collection"\] \.tcard \{[\s\S]*?background: #fbf0cd;[\s\S]*?color: #7a4a36;[\s\S]*?border-color: #c9a26b;/,
    );
    expect(TAIL_NO_COMMENT).not.toMatch(/border(?:-style)?\s*:/);

    expect(contrastAtOpacity("#7a4a36", "#fbf0cd", 0.75)).toBeLessThan(4.5);
    expect(contrastAtOpacity("#7a4a36", "#fbf0cd", 1)).toBeGreaterThanOrEqual(4.5);
    expect(contrastAtOpacity("#7a4a36", "#f4e4bc", 0.7)).toBeLessThan(4.5);
    expect(contrastAtOpacity("#7a4a36", "#f4e4bc", 1)).toBeGreaterThanOrEqual(4.5);
  });
});
