import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { applyPalette, PALETTE } from "../src/ui/palette";

const CSS = readFileSync(fileURLToPath(new URL("../src/ui/classic-v5.css", import.meta.url)), "utf8");

function fakeRoot(classicSkin?: string) {
  const props = new Map<string, string>();
  const root = {
    dataset: classicSkin ? { classicSkin } : {},
    style: {
      getPropertyValue: (k: string) => props.get(k) ?? "",
      setProperty: (k: string, v: string) => {
        props.set(k, v);
      },
    },
  } as unknown as HTMLElement;
  return { root, props };
}

describe("MB100′ 广西像素风 · classic V5 色板根因与次级页", () => {
  it("classic v5 不往根元素写旧色行内变量，色板交给 classic-v5.css", () => {
    const { root, props } = fakeRoot("v5");
    applyPalette(root);
    expect(props.size).toBe(0);
    expect(root.style.getPropertyValue("--ink")).toBe("");
    expect(root.style.getPropertyValue("--paper")).toBe("");
  });

  it("非 classic 模式仍写入 12 色兜底，且不覆盖已有行内值", () => {
    const { root, props } = fakeRoot();
    props.set("--ink", "#000000");
    applyPalette(root);
    expect(props.get("--ink")).toBe("#000000");
    expect(props.size).toBe(Object.keys(PALETTE).length);
    expect(props.get("--gold")).toBe(PALETTE.gold);
    expect(props.get("--paper")).toBe(PALETTE.paper);
  });

  it("日结单与手机数据面板的标题带、硬边、硬影与 V5 同一套", () => {
    expect(CSS).toMatch(/html\[data-classic-skin="v5"\] #hud \.dayreport \.daybox \{[\s\S]*?background: #fbf0cd;[\s\S]*?border: 3px solid #171820;[\s\S]*?box-shadow: 6px 6px 0 #0d1117;/);
    expect(CSS).toMatch(/html\[data-classic-skin="v5"\] #hud \.dayreport \.dayhd \{[\s\S]*?background: #26303c;[\s\S]*?border-bottom: 3px solid #d7a343;/);
    expect(CSS).toMatch(/html\[data-classic-skin="v5"\] #hud \.dayreport \.dcell \{[\s\S]*?border: 2px solid #171820;[\s\S]*?box-shadow: 2px 2px 0 #352224;/);
    expect(CSS).toContain('html[data-classic-skin="v5"] #hud .dayreport .daybtn.quiet');
    expect(CSS).toMatch(/html\[data-classic-skin="v5"\] #hud #datahud \.datahd \{[\s\S]*?background: #26303c;[\s\S]*?box-shadow: inset 0 -2px 0 #d7a343;/);
    expect(CSS).toMatch(/html\[data-classic-skin="v5"\] #hud #datahud \.dataclose \{[\s\S]*?background: #9d2f31;/);
    expect(CSS).toContain("html[data-classic-skin=\"v5\"] #hud #datahud .dataacts button");
  });
});
