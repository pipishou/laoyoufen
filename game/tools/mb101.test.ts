import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const CSS = readFileSync(fileURLToPath(new URL("../src/ui/classic-v5.css", import.meta.url)), "utf8");
const HTML = readFileSync(fileURLToPath(new URL("../index.html", import.meta.url)), "utf8");
const PERK = readFileSync(fileURLToPath(new URL("../src/ui/panels/perk.ts", import.meta.url)), "utf8");
const HUD_CSS = readFileSync(fileURLToPath(new URL("../src/ui/hud.css", import.meta.url)), "utf8");

describe("MB101′ 广西像素风 · 深层页签 V5 账页头与手艺树可读", () => {
  it("七个深层页签的 .sechd 用同一套靛墨标题带 + 铜鼓金压线", () => {
    expect(CSS).toMatch(/html\[data-classic-skin="v5"\] #hud \.modal \.pane \.sechd \{[\s\S]*?background: #26303c;[\s\S]*?color: #f4e4bc;[\s\S]*?border-bottom: 3px solid #d7a343;/);
    expect(CSS).toMatch(/html\[data-classic-skin="v5"\] #hud \.modal \.pane \.sechd \.sechint \{[\s\S]*?color: #d7c59f;/);
    expect(CSS).toMatch(/html\[data-classic-skin="v5"\] #hud \.modal \.pane \.sechd\.hot::after \{[\s\S]*?color: #f5c84d;/);
  });

  it("宽桌面与横屏把 4×28px 方点改为 4 列自适应宽格，名字单行可读", () => {
    expect(CSS).toMatch(/@media \(min-width: 1001px\) and \(min-height: 801px\), \(orientation: landscape\) and \(min-width: 700px\)/);
    expect(CSS).toMatch(/#hud \.modal \.pane \.ptree \{[\s\S]*?grid-template-columns: repeat\(4, minmax\(0, 1fr\)\);/);
    expect(CSS).toMatch(/#hud \.modal \.pane \.pc \{[\s\S]*?min-height: max\(52px, calc\(52px \* var\(--stage-inv, 1\)\)\);/);
    expect(CSS).toMatch(/#hud \.modal \.pane \.pc \.pcname \{[\s\S]*?white-space: nowrap;/);
    expect(CSS).toMatch(/#hud \.modal \.pane \.pc\.on \{[\s\S]*?background: #d7a343;/);
  });

  it("手艺树真实结构、窄屏 44px 地板与 V5 样式加载顺序都保留，只在 classic v5 生效", () => {
    expect(PERK).toContain('class="pblock"');
    expect(PERK).toContain('class="ptree"');
    expect(PERK).toContain('data-act="buyperk"');
    expect(PERK).toContain("pcname");
    expect(HUD_CSS).toContain(".pane .ptree{display:grid;grid-template-columns:repeat(4,28px);gap:4px}");
    expect(HUD_CSS).toContain("--pane-cell: max(28px, calc(46px * var(--stage-inv, 1)))");
    expect(HTML.indexOf('href="./src/ui/classic-v5.css"')).toBeGreaterThan(HTML.indexOf('href="./src/ui/hud.css"'));
    expect(CSS).toContain(':where(html[data-classic-skin="v5"]) #hud .modal .pane .ptree');
    expect(CSS).not.toMatch(/#hud \.modal \.pane \.pc[\s\S]{0,80}data-act/);
  });
});
