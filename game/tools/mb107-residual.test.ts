import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const CSS = readFileSync(fileURLToPath(new URL("../src/ui/classic-v5-residual.css", import.meta.url)), "utf8");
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
        return { prop: d.slice(0, i).trim(), value: d.slice(i + 1).trim() };
      });
    out.push({ selectors, decls });
  }
  return out;
}

const RULES = parseRules(CSS_NO_COMMENT);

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

function contrastRatio(a: [number, number, number], b: [number, number, number]): number {
  const la = luminance(a);
  const lb = luminance(b);
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
}

function contrast(fgHex: string, bgHex: string): number {
  return contrastRatio(hexToRgb(fgHex), hexToRgb(bgHex));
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

const V5 = 'html[data-classic-skin="v5"]';
const ALLOWED_PROPS = [
  "color",
  "background",
  "opacity",
  "border-style",
  "border-color",
  "border-bottom-style",
  "border-bottom-color",
  "border-top-style",
  "border-top-color",
  "outline-style",
  "outline-color",
  "box-shadow",
];

describe("MB107′ P1434 classic V5 残项 CSS-only 收口", () => {
  it("规则全部限定 classic V5 与目标范围，只动颜色/边框/阴影/不透明度，无 !important / 旧软影 / 旧压暗", () => {
    expect(RULES.length).toBeGreaterThanOrEqual(12);

    for (const rule of RULES) {
      for (const sel of rule.selectors) {
        expect(sel.startsWith(V5)).toBe(true);
        // 只允许落在弹窗 pane、设置弹窗、顶栏/底栏；不碰非 classic V5 与其它 UI
        const scoped =
          sel.includes("#hud .modal .pane[data-pane") ||
          sel.includes("#hud .prefmodal") ||
          sel === `${V5} #topbar` ||
          sel === `${V5} #bottombar`;
        expect(scoped, `selector out of scope: ${sel}`).toBe(true);
        // 不改尺寸 / display / 布局 / 字体
        expect(sel).not.toMatch(/\b(display|width|height|padding|margin|gap|font|transform)\b/);
      }
      for (const decl of rule.decls) {
        expect(ALLOWED_PROPS, `unexpected prop ${decl.prop}`).toContain(decl.prop);
        if (decl.prop === "opacity") {
          // 锁定态与普通态都不压暗：显式颜色承担语义，opacity 一律 1
          expect(decl.value).toBe("1");
        }
        if (/style$/.test(decl.prop)) {
          expect(["solid", "none"]).toContain(decl.value);
        }
        expect(decl.value, `old dotted/dashed style survives in ${decl.prop}`).not.toMatch(/\b(dotted|dashed)\b/);
        expect(decl.value).not.toContain("!important");
      }
    }

    expect(CSS_NO_COMMENT).not.toContain("!important");
    expect(CSS_NO_COMMENT).not.toContain("@media");
    expect(CSS_NO_COMMENT).not.toMatch(/rgba?\(/i);
    expect(CSS_NO_COMMENT).not.toContain("#d9c7a0");
    expect(CSS_NO_COMMENT).not.toMatch(/opacity\s*:\s*0?\.\d/);
    // 不碰点亮/可用节点，也不改既有 deep/prefs 文件
    expect(CSS_NO_COMMENT).not.toContain(".pc.can");
    expect(CSS_NO_COMMENT).not.toContain(".pc.on");
  });

  it("六组目标均落到显式 V5 值：sechint 显式色 / 锁态 op1 木色 / 实线分隔 / 硬影 / 设置弹窗米纸墨框 / 不改尺寸", () => {
    const hintHead = mustRule(`${V5} #hud .modal .pane[data-pane] .sechd .sechint`);
    expect(valueOf(hintHead, "color")).toBe("#f4e4bc");
    expect(valueOf(hintHead, "opacity")).toBe("1");
    const hintPlain = mustRule(`${V5} #hud .modal .pane[data-pane] .sechint`);
    expect(valueOf(hintPlain, "color")).toBe("#26303c");
    expect(valueOf(hintPlain, "opacity")).toBe("1");

    const mcell = mustRule(`${V5} #hud .modal .pane[data-pane="collection"] .mmap .mcell.lock`);
    expect(valueOf(mcell, "opacity")).toBe("1");
    expect(valueOf(mcell, "background")).toBe("#f4e4bc");
    expect(valueOf(mcell, "color")).toBe("#171820");
    expect(valueOf(mcell, "border-style")).toBe("solid");
    expect(valueOf(mcell, "border-color")).toBe("#7a4a36");
    expect(valueOf(mcell, "box-shadow")).toBe("none");
    const mcellB = mustRule(`${V5} #hud .modal .pane[data-pane="collection"] .mmap .mcell.lock b`);
    expect(valueOf(mcellB, "color")).toBe("#7a4a36");
    expect(valueOf(mcellB, "opacity")).toBe("1");

    const tcard = mustRule(`${V5} #hud .modal .pane[data-pane="collection"] .tcard:not(.on)`);
    expect(valueOf(tcard, "opacity")).toBe("1");
    expect(valueOf(tcard, "color")).toBe("#7a4a36");
    expect(valueOf(tcard, "background")).toBe("#fbf0cd");
    expect(valueOf(tcard, "border-style")).toBe("solid");
    expect(valueOf(tcard, "border-color")).toBe("#7a4a36");
    expect(valueOf(tcard, "box-shadow")).toBe("inset 0 0 0 1px #c9a26b");

    const lrow = mustRule(`${V5} #hud .modal .pane[data-pane] .lrow`);
    expect(valueOf(lrow, "border-bottom-style")).toBe("solid");
    expect(valueOf(lrow, "border-bottom-color")).toBe("#c9a26b");
    expect(valueOf(lrow, "box-shadow")).toBe("none");
    expect(lrow.selectors).toContain(`${V5} #hud .modal .pane[data-pane] .empty2`);

    const nrow2 = mustRule(`${V5} #hud .modal .pane[data-pane] .nrow2`);
    expect(valueOf(nrow2, "border-bottom-style")).toBe("solid");
    expect(valueOf(nrow2, "border-bottom-color")).toBe("#c9a26b");
    expect(valueOf(nrow2, "box-shadow")).toBe("none");
    expect(nrow2.selectors).toContain(`${V5} #hud .modal .pane[data-pane] .nrow2.locked`);
    const nrowLast = mustRule(`${V5} #hud .modal .pane[data-pane] .nrow2:last-child`);
    expect(valueOf(nrowLast, "border-bottom-style")).toBe("none");

    const mpage = mustRule(`${V5} #hud .modal .pane[data-pane] .mpage`);
    expect(valueOf(mpage, "border-top-style")).toBe("solid");
    expect(valueOf(mpage, "border-top-color")).toBe("#c9a26b");
    expect(valueOf(mpage, "box-shadow")).toBe("none");

    const shopmap = mustRule(`${V5} #hud .modal .pane[data-pane="shop"] .shopmap`);
    expect(valueOf(shopmap, "border-color")).toBe("#171820");
    expect(valueOf(shopmap, "box-shadow")).toBe("inset 0 0 0 2px #7a4a36, 4px 4px 0 #352224");
    const sm = mustRule(`${V5} #hud .modal .pane[data-pane="shop"] .shopmap .sm`);
    expect(valueOf(sm, "box-shadow")).toBe("inset -2px -2px 0 #7a4a36");
    expect(sm.selectors).toContain(`${V5} #hud .modal .pane[data-pane="shop"] .smlegend .smk`);

    const pc = mustRule(`${V5} #hud .modal .pane[data-pane] .ptree .pc:not(.can):not(.on)`);
    expect(valueOf(pc, "opacity")).toBe("1");
    expect(valueOf(pc, "background")).toBe("#f4e4bc");
    expect(valueOf(pc, "color")).toBe("#7a4a36");
    expect(valueOf(pc, "border-style")).toBe("solid");
    expect(valueOf(pc, "border-color")).toBe("#7a4a36");
    expect(valueOf(pc, "box-shadow")).toBe("3px 3px 0 #352224");
    const pcRec = mustRule(`${V5} #hud .modal .pane[data-pane] .ptree .pc.rec`);
    expect(valueOf(pcRec, "outline-style")).toBe("solid");
    expect(valueOf(pcRec, "outline-color")).toBe("#171820");

    expect(valueOf(mustRule(`${V5} #topbar`), "box-shadow")).toBe("0 3px 0 #7a4a36");
    expect(valueOf(mustRule(`${V5} #bottombar`), "box-shadow")).toBe("0 -3px 0 #d7a343");

    const prefbox = mustRule(`${V5} #hud .prefmodal .prefbox`);
    expect(valueOf(prefbox, "background")).toBe("#fbf0cd");
    expect(valueOf(prefbox, "border-color")).toBe("#171820");
    expect(valueOf(prefbox, "box-shadow")).toBe("4px 4px 0 #352224");
    const prefrow = mustRule(`${V5} #hud .prefmodal .prefrow:not(:last-child)`);
    expect(valueOf(prefrow, "border-bottom-style")).toBe("solid");
    expect(valueOf(prefrow, "border-bottom-color")).toBe("#c9a26b");
  });

  it("显式配色的对比度全部 ≥4.5，也证明旧 opacity 压暗写法达不到 AA（不再沿用）", () => {
    // 新值（opacity 1 下的整色对比）
    expect(contrast("#26303c", "#fbf0cd")).toBeGreaterThanOrEqual(4.5);
    expect(contrast("#26303c", "#fff8e6")).toBeGreaterThanOrEqual(4.5);
    expect(contrast("#f4e4bc", "#26303c")).toBeGreaterThanOrEqual(4.5);
    expect(contrast("#171820", "#f4e4bc")).toBeGreaterThanOrEqual(4.5);
    expect(contrast("#7a4a36", "#f4e4bc")).toBeGreaterThanOrEqual(4.5);
    expect(contrast("#7a4a36", "#fbf0cd")).toBeGreaterThanOrEqual(4.5);
    expect(contrast("#f4e4bc", "#26303c")).toBeCloseTo(10.61, 1);
    expect(contrast("#7a4a36", "#f4e4bc")).toBeCloseTo(5.83, 1);

    // 旧写法：把前景混进背景后跌破 AA —— 残项就是被这几条压暗出来的
    expect(contrastAtOpacity("#7a4a36", "#fbf0cd", 0.75)).toBeLessThan(4.5);
    expect(contrastAtOpacity("#7a4a36", "#f4e4bc", 0.7)).toBeLessThan(4.5);
    expect(contrastAtOpacity("#5b4a31", "#fbf0cd", 0.72)).toBeLessThan(4.5);
    expect(contrastAtOpacity("#d7c59f", "#fbf0cd", 0.72)).toBeLessThan(4.5);

    // 本文件所有 opacity 声明都必须是 1（由显式颜色承担对比）
    const opacities = RULES.flatMap((r) => r.decls.filter((d) => d.prop === "opacity").map((d) => d.value));
    expect(opacities.length).toBeGreaterThanOrEqual(4);
    expect(new Set(opacities)).toEqual(new Set(["1"]));
  });
});
