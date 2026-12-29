import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { contestHtml } from "../src/ui/panels/contest";
import { scoreRecipe } from "../src/sim/score";
import { createInitialState } from "../src/sim/state";

const CSS = readFileSync(fileURLToPath(new URL("../src/ui/classic-v5-deep.css", import.meta.url)), "utf8");
const HUD_CSS = readFileSync(fileURLToPath(new URL("../src/ui/hud.css", import.meta.url)), "utf8");

const M105 = "/* ---------- 批 MB105′";
const M104 = "/* ---------- 批 MB104′";
const i105 = CSS.indexOf(M105);
const i104 = CSS.indexOf(M104);
const BLOCK_NO_COMMENT = i105 >= 0 && i104 > i105 ? CSS.slice(i105, i104).replace(/\/\*[\s\S]*?\*\//g, "") : "";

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

describe("MB105′ 广西像素风 · P1434 深层内页收尾", () => {
  it("非比赛月的 contest 关闭说明不再带内联 opacity，文案与机器标记保留", () => {
    const s = createInitialState("mb105", 7);
    s.month = 0; // 1 月：非比赛月
    const html = contestHtml(s, scoreRecipe(s.recipe));

    expect(html).toContain('class="lmeta contest-closed" data-contest-closed="1">这个月没有赛事');
    expect(html).toContain("个月后开报");
    expect(html).not.toContain('style="opacity:.75"');
    expect(html).not.toMatch(/style=["'][^"']*opacity\s*:/i);
  });

  it("MB105 块位于 MB104 块之前、只作用于 classic V5 的 recipe/shop 且属性白名单内", () => {
    expect(i105).toBeGreaterThan(CSS.indexOf(".beatbtn.off"));
    expect(i104).toBeGreaterThan(i105);
    expect(RULES.length).toBeGreaterThanOrEqual(12);

    const allowed = new Set([
      "background",
      "color",
      "border-color",
      "border-top-color",
      "box-shadow",
      "opacity",
    ]);
    const palette = new Set([
      "#171820",
      "#26303c",
      "#fbf0cd",
      "#fff8e6",
      "#7a4a36",
      "#d7a343",
      "#bf3a39",
      "#3d7d50",
      "#f4e4bc",
      "#c9a26b",
      "#2a6b40",
      "#352224",
    ]);

    for (const rule of RULES) {
      expect(rule.selectors.length).toBe(1);
      const s = rule.selectors[0]!;
      expect(s.startsWith('html[data-classic-skin="v5"] #hud .modal .pane[data-pane="')).toBe(true);
      const pane = s.match(/data-pane="([a-z]+)"/)?.[1];
      expect(["recipe", "shop"]).toContain(pane);
      for (const decl of rule.decls) {
        expect(allowed.has(decl.prop)).toBe(true);
        expect(decl.value).not.toMatch(/rgba?\(|blur\(|gradient\(|!important/i);
        for (const hex of decl.value.match(/#[0-9a-f]{6}\b/gi) ?? []) {
          expect(palette.has(hex.toLowerCase())).toBe(true);
        }
      }
    }

    // 锁定语义标记不得被本块改写：虚线靠原规则保留。
    expect(BLOCK_NO_COMMENT).not.toContain(".tcard");
    expect(BLOCK_NO_COMMENT).not.toContain(".mcell.lock");
    expect(BLOCK_NO_COMMENT).not.toContain(".pc.blk");
    expect(BLOCK_NO_COMMENT).not.toContain(".pc.rec");
    expect(BLOCK_NO_COMMENT).not.toMatch(/border-style|outline\s*:/i);
  });

  it("recipe/shop 的旧虚线改透明边 + 发丝线，旧软影换 V5 墨硬影", () => {
    expect(mustRule("recipe", ".dcard.add")).toEqual({
      selectors: [sel("recipe", ".dcard.add")],
      decls: [
        { prop: "border-color", value: "transparent" },
        { prop: "box-shadow", value: "inset 0 0 0 1px #7a4a36" },
      ],
    });
    expect(valueOf(mustRule("recipe", ".rcol.narrow"), "border-color")).toBe("transparent");
    expect(valueOf(mustRule("recipe", ".rcol.narrow"), "box-shadow")).toBe("inset 0 0 0 1px #7a4a36");

    for (const cls of [".econ2", ".flavorbox", ".pairbox"]) {
      const r = mustRule("recipe", cls);
      expect(valueOf(r, "border-top-color")).toBe("transparent");
      expect(valueOf(r, "box-shadow")).toBe("inset 0 1px 0 #c9a26b");
    }

    const off = mustRule("recipe", ".flav:not(.on)");
    expect(valueOf(off, "border-color")).toBe("transparent");
    expect(valueOf(off, "box-shadow")).toBe("inset 0 0 0 1px #c9a26b");
    expect(valueOf(mustRule("recipe", ".flav.on"), "box-shadow")).toBe("2px 2px 0 #352224");

    const demoted = mustRule("shop", ".tdemoted");
    expect(valueOf(demoted, "border-top-color")).toBe("transparent");
    expect(valueOf(demoted, "box-shadow")).toBe("inset 0 1px 0 #c9a26b");
    expect(valueOf(demoted, "color")).toBe("#7a4a36");

    const hot = mustRule("shop", ".tag2.hot2");
    expect(valueOf(hot, "border-color")).toBe("transparent");
    expect(valueOf(hot, "box-shadow")).toBe("inset 0 0 0 1px #7a4a36");
    expect(valueOf(hot, "color")).toBe("#7a4a36");

    const slot = mustRule("shop", ".gc.slot");
    expect(valueOf(slot, "border-color")).toBe("transparent");
    expect(valueOf(slot, "box-shadow")).toBe("inset 0 0 0 1px #c9a26b");
    expect(valueOf(slot, "opacity")).toBe("1");

    const bare = mustRule("shop", ".gc.bare");
    expect(valueOf(bare, "background")).toBe("#f4e4bc");
    expect(valueOf(bare, "opacity")).toBe("1");

    const soft = mustRule("shop", ".lbtns button.soft");
    expect(valueOf(soft, "border-color")).toBe("transparent");
    expect(valueOf(soft, "background")).toBe("#fff8e6");
    expect(valueOf(soft, "color")).toBe("#7a4a36");
    expect(valueOf(soft, "box-shadow")).toBe("inset 0 0 0 1px #7a4a36, 2px 2px 0 #352224");
  });

  it("锁定语义仍保留：collection .tcard/.mcell.lock 与 perk .pc.blk/.pc.rec 虚线未动", () => {
    expect(HUD_CSS).toMatch(/\.tcard\s*\{[^}]*border:\s*2px dashed var\(--shadow\)/);
    expect(HUD_CSS).toMatch(/\.mmap \.mcell\.lock\{[^}]*border:1px dashed var\(--sand\)/);
    expect(HUD_CSS).toMatch(/\.pane \.pc\.blk\{opacity:\.62;border-style:dotted;/);
    expect(HUD_CSS).toMatch(/\.pane \.pc\.rec\{outline:2px dashed var\(--wood\)/);

    // MB103 对锁定态只提 opacity，不换虚线。
    expect(CSS).toContain(sel("collection", ".tcard:not(.on)"));
    expect(CSS).toContain(sel("collection", ".mmap .mcell.lock"));
    expect(CSS).not.toContain(sel("perk", ".pc.blk"));
    expect(CSS).not.toContain(sel("perk", ".pc.rec"));
  });
});
