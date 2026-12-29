import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const CSS = readFileSync(fileURLToPath(new URL("../src/ui/classic-v5-deep.css", import.meta.url)), "utf8");
const HUD_CSS = readFileSync(fileURLToPath(new URL("../src/ui/hud.css", import.meta.url)), "utf8");
const CSS_NO_COMMENT = CSS.replace(/\/\*[\s\S]*?\*\//g, "");
const HUD_NO_COMMENT = HUD_CSS.replace(/\/\*[\s\S]*?\*\//g, "");

const M104 = "/* ---------- 批 MB104′";
const M103 = "/* ---------- 批 MB103′";
const i104 = CSS.indexOf(M104);
const i103 = CSS.indexOf(M103);
const BLOCK_NO_COMMENT = i104 >= 0 && i103 > i104 ? CSS.slice(i104, i103).replace(/\/\*[\s\S]*?\*\//g, "") : "";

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

const RULES = parseRules(BLOCK_NO_COMMENT);

const PANES = ["recipe", "staff", "shop", "perk", "contest", "collection", "ledger"];

function sel(pane: string, rest: string): string {
  return `html[data-classic-skin="v5"] #hud .modal .pane[data-pane="${pane}"] ${rest}`;
}

function mustRule(pane: string, rest: string): Rule {
  const s = sel(pane, rest);
  const rule = RULES.find((r) => r.selectors.includes(s));
  if (!rule) throw new Error(`missing rule: ${s}`);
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

describe("MB104′ 广西像素风 · P1434 深层子页 V5 收口（表现层）", () => {
  it("MB104 块位于 MB103 块之前、.beatbtn.off 之后；全部规则限定 classic V5 与对应 pane", () => {
    expect(i104).toBeGreaterThan(CSS.indexOf(".beatbtn.off"));
    expect(i103).toBeGreaterThan(i104);
    expect(RULES.length).toBeGreaterThanOrEqual(40);
    for (const rule of RULES) {
      expect(rule.selectors.length).toBe(1);
      for (const s of rule.selectors) {
        expect(s.startsWith('html[data-classic-skin="v5"] #hud .modal .pane[data-pane="')).toBe(true);
        const m = s.match(/data-pane="([a-z]+)"/);
        expect(m).not.toBeNull();
        expect(PANES).toContain(m![1]);
        expect(s).not.toContain(":is(");
      }
    }
  });

  it("只动颜色/底色/边框色/硬影/透明度：无 !important、无布局、无尺寸、无改 border-style", () => {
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
    for (const rule of RULES) {
      for (const d of rule.decls) {
        expect(allowed.has(d.prop)).toBe(true);
        expect(d.value).not.toContain("!");
        expect(d.value).not.toMatch(/rgba?\(|blur\(|gradient\(/i);
      }
    }
    expect(BLOCK_NO_COMMENT).not.toContain("!important");
    expect(BLOCK_NO_COMMENT).not.toContain("@media");
    expect(BLOCK_NO_COMMENT).not.toMatch(
      /\b(?:display|visibility|position|width|height|min-width|max-width|min-height|max-height|padding|margin|font-size|overflow|pointer-events|transform|filter|border-style|content)\s*:/,
    );
    // 只允许 V5 色板 + 本轮新增的深一档墨绿 #2a6b40 与硬影 #352224 / 细线沙 #c9a26b
    const hexes = BLOCK_NO_COMMENT.match(/#[0-9a-fA-F]{3,8}\b/g) || [];
    const palette = new Set([
      "#171820", "#26303c", "#fbf0cd", "#fff8e6", "#7a4a36", "#d7a343",
      "#bf3a39", "#3d7d50", "#f4e4bc", "#c9a26b", "#2a6b40", "#352224",
    ]);
    for (const h of hexes) expect(palette.has(h.toLowerCase())).toBe(true);
  });

  it("配方：旧绿字改深一档墨绿、旧褐/旧绿改墨/木褐；浅底正文与禁用态 opacity 提到 1", () => {
    expect(valueOf(mustRule("recipe", ".dprice"), "color")).toBe("#7a4a36");
    expect(valueOf(mustRule("recipe", ".beatopenhint"), "color")).toBe("#171820");
    expect(valueOf(mustRule("recipe", ".dbtn.on"), "color")).toBe("#2a6b40");
    expect(valueOf(mustRule("recipe", ".dacts .dbtn:not(.on)"), "color")).toBe("#171820");
    const dbtnDis = mustRule("recipe", ".dacts .dbtn:disabled");
    expect(valueOf(dbtnDis, "opacity")).toBe("1");
    expect(valueOf(dbtnDis, "color")).toBe("#7a4a36");
    expect(valueOf(mustRule("recipe", ".rcol .qb.on b"), "color")).toBe("#2a6b40");
    expect(valueOf(mustRule("recipe", ".grades .mbtn.on i"), "color")).toBe("#2a6b40");
    expect(valueOf(mustRule("recipe", ".scorebig .grade.gB"), "background")).toBe("#2a6b40");
    expect(valueOf(mustRule("recipe", ".flavlist .flav i"), "opacity")).toBe("1");
    for (const s of [".lbtns button:disabled", ".nline", ".ncard.locked", ".ncard.bcard", ".ncard.mcard"]) {
      expect(valueOf(mustRule("recipe", s), "opacity")).toBe("1");
    }
    const mact = mustRule("recipe", ".macts .mact:disabled");
    expect(valueOf(mact, "opacity")).toBe("1");
    expect(valueOf(mact, "color")).toBe("#7a4a36");
  });

  it("员工 / 比赛：禁用按钮解除压暗；比赛关闭提示改墨字（内联 opacity 不动）", () => {
    expect(valueOf(mustRule("staff", ".lbtns button:disabled"), "opacity")).toBe("1");
    expect(valueOf(mustRule("staff", ".lbtns button:disabled"), "color")).toBe("#7a4a36");
    expect(valueOf(mustRule("contest", ".lbtns button:disabled"), "opacity")).toBe("1");
    expect(valueOf(mustRule("contest", ".widebtn:disabled"), "opacity")).toBe("1");
    expect(valueOf(mustRule("contest", ".lmeta[data-contest-closed]"), "color")).toBe("#171820");
  });

  it("店铺 / 辅助：.sechd .tag2.soft 与 .lrow.locked 解除压暗；on 态绿底加深；技能树旧沙影换硬影", () => {
    const soft = mustRule("shop", ".sechd .tag2.soft");
    expect(valueOf(soft, "opacity")).toBe("1");
    expect(valueOf(soft, "color")).toBe("#7a4a36");
    expect(valueOf(mustRule("shop", ".lbtns button:disabled"), "opacity")).toBe("1");
    expect(valueOf(mustRule("shop", ".lrow.locked"), "opacity")).toBe("1");
    for (const s of [".tag2.on", ".pickbtn.on", ".lbtns button.on"]) {
      expect(valueOf(mustRule("shop", s), "background")).toBe("#2a6b40");
    }
    expect(valueOf(mustRule("shop", ".ptree .pc.blk"), "opacity")).toBe("1");
    expect(valueOf(mustRule("perk", ".ptree .pc.blk"), "opacity")).toBe("1");
    const pc = mustRule("shop", ".ptree .pc:not(.on)");
    expect(valueOf(pc, "box-shadow")).toBe("3px 3px 0 #352224");
    expect(BLOCK_NO_COMMENT).not.toContain("#d9c7a0");
    expect(HUD_NO_COMMENT).toMatch(/\.pc\.blk\{[^}]*opacity:\.62/);
  });

  it("图鉴：.nbody / 已读回执 summary 解除压暗，当前格文字改墨色；七格里旧虚线条目一个不留", () => {
    expect(valueOf(mustRule("collection", ".nbody"), "opacity")).toBe("1");
    expect(valueOf(mustRule("collection", '.mpage[data-read="1"] > summary'), "opacity")).toBe("1");
    for (const s of [".mmap .mcell.here .mplace", ".mmap .mcell.here i", ".mmap .mcell.here .mprod"]) {
      expect(valueOf(mustRule("collection", s), "color")).toBe("#171820");
    }
    expect(BLOCK_NO_COMMENT).not.toMatch(/\.tcard\b/);
    expect(BLOCK_NO_COMMENT).not.toMatch(/\.mcell\.lock\b/);
  });

  it("分隔线：七格 .lrow / .empty2 / .nrow2 / .nrow2.locked / .mpage 全部改成透明边 + inset 1px 硬线", () => {
    const keys: Record<string, string[]> = {
      recipe: [".lrow"],
      staff: [".lrow", ".empty2"],
      shop: [".lrow", ".empty2"],
      contest: [".lrow", ".empty2"],
      ledger: [".lrow", ".empty2"],
    };
    for (const pane of Object.keys(keys)) {
      for (const s of keys[pane]) {
        const r = mustRule(pane, s);
        expect(valueOf(r, "border-bottom-color")).toBe("transparent");
        expect(valueOf(r, "box-shadow")).toBe("inset 0 -1px 0 #c9a26b");
      }
    }
    for (const s of [".nrow2", ".nrow2.locked"]) {
      const r = mustRule("collection", s);
      expect(valueOf(r, "border-bottom-color")).toBe("transparent");
      expect(valueOf(r, "box-shadow")).toBe("inset 0 -1px 0 #c9a26b");
    }
    const mp = mustRule("collection", ".mpage");
    expect(valueOf(mp, "border-top-color")).toBe("transparent");
    expect(valueOf(mp, "box-shadow")).toBe("inset 0 1px 0 #c9a26b");
    // .tcard 虚线是 mb103 d05 的显式断言，不碰
    expect(HUD_NO_COMMENT).toMatch(/\.tcard \{[\s\S]*?border: 2px dashed var\(--shadow\);/);
  });

  it("对比预算：新墨绿/木褐/墨字全部 ≥ 4.5，旧绿 #3d7d50 压米底确实不够（所以换）", () => {
    expect(contrast("#fbf0cd", "#3d7d50")).toBeLessThan(4.5);
    expect(contrast("#fbf0cd", "#2a6b40")).toBeGreaterThanOrEqual(4.5);
    expect(contrast("#fbf0cd", "#2a6b40")).toBeCloseTo(5.63, 1);
    expect(contrast("#2a6b40", "#f4e4bc")).toBeGreaterThanOrEqual(4.5);
    expect(contrast("#2a6b40", "#fbf0cd")).toBeGreaterThanOrEqual(4.5);
    expect(contrast("#7a4a36", "#f4e4bc")).toBeGreaterThanOrEqual(4.5);
    expect(contrast("#7a4a36", "#fbf0cd")).toBeGreaterThanOrEqual(4.5);
    expect(contrast("#171820", "#d7a343")).toBeGreaterThanOrEqual(4.5);
    expect(contrast("#171820", "#fbf0cd")).toBeGreaterThanOrEqual(4.5);
    expect(contrast("#26303c", "#fbf0cd")).toBeGreaterThanOrEqual(4.5);
  });
});
