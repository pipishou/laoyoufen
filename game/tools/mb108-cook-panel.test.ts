import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const read = (rel: string) => readFileSync(fileURLToPath(new URL(rel, import.meta.url)), "utf8");
const HUD = read("../src/ui/hud.ts");
const PANEL = read("../src/ui/classicCookManualPanel.ts");
const CSS = read("../src/ui/classic-v5-cookmanual.css");
const INDEX = read("../index.html");

describe("MB108′ · P1431 四料手操入口面板接线", () => {
  it("index.html 只挂一条 cookmanual 样式，且排在 residual 之后", () => {
    expect(INDEX.split("./src/ui/classic-v5-cookmanual.css").length - 1).toBe(1);
    expect(INDEX.indexOf('href="./src/ui/classic-v5-cookmanual.css"')).toBeGreaterThan(
      INDEX.indexOf('href="./src/ui/classic-v5-residual.css"'),
    );
  });

  it("桌面入口挂在 #cook 灶台卡底部，不再占顶栏", () => {
    const cookAt = HUD.indexOf('<div id="cook" class="card">');
    const slotAt = HUD.indexOf('<div id="cookmanual" class="cookmanual-slot">');
    const rightAt = HUD.indexOf('<div id="right" class="panel card">');
    expect(cookAt).toBeGreaterThan(-1);
    expect(slotAt).toBeGreaterThan(cookAt);
    expect(slotAt).toBeLessThan(rightAt);
    const topbar = HUD.slice(HUD.indexOf('<div id="topbar"'), HUD.indexOf('<div id="left"'));
    expect(topbar).not.toContain("cookmanual");
  });

  it("hud 挂载面板、每帧 update、并把入口交给 phoneDock 的 pd-speed 行", () => {
    expect(HUD).toContain('import { mountClassicCookManual } from "./classicCookManualPanel";');
    expect(HUD).toContain('document.querySelector<HTMLElement>("#cookmanual")');
    expect(HUD).toContain("mountClassicCookManual(");
    expect(HUD).toContain("{ dataHudFallback: true }");
    expect(HUD).toContain('"pd-speed": [q<HTMLElement>("#cookmanual"), q<HTMLElement>("#todaycards"), ...speedEls],');
    expect(HUD).toContain("cookManual.update(s);");
    const renderAt = HUD.indexOf("const render = (s: GameState");
    expect(HUD.indexOf("cookManual.update(s);")).toBeGreaterThan(renderAt);
  });

  it("面板只走四料纯函数与只读 state：点击委托、不开营收/存档写口", () => {
    expect(PANEL).toContain('export const COOK_MANUAL_TITLE = "今日四料手操";');
    expect(PANEL).toContain('export const COOK_MANUAL_NOTICE = "一天一锅 · 只练手，不改营收与评分";');
    expect(PANEL).toContain('export const COOK_MANUAL_TRIGGER_TEXT = "四料手操";');
    expect(PANEL).toContain('export const COOK_MANUAL_DIALOG_ID = "cookmanual-dialog";');
    expect(PANEL).toContain("mountClassicCookManual(");
    expect(PANEL).toContain("tapCookMaterial(");
    expect(PANEL).toContain("cookManualFrame(");
    expect(PANEL).toContain("[data-cook-manual]");
    expect(PANEL).toContain("[data-cookmanual-open]");
    expect(PANEL).not.toContain("localStorage");
    expect(PANEL).not.toContain("settleCook(");
    expect(PANEL).not.toContain("beginCook(");
    expect(PANEL).not.toContain("applyState");
  });

  it("非 V5 默认隐藏；V5 灶台卡内显示；竖屏隐藏改用 datahud；phone-dock 保持 44px 触控地板", () => {
    expect(CSS).toContain("#cook > .cookmanual-slot { display: none; }");
    expect(CSS).toContain('html[data-classic-skin="v5"] #cook > .cookmanual-slot {');
    expect(CSS).toContain('html[data-classic-skin="v5"] #datahud .dataacts .cookmanual-data-trigger {');
    expect(CSS).toMatch(/@media \(max-width: 520px\) \{[\s\S]*?html\[data-classic-skin="v5"\] #cook > \.cookmanual-slot/);
    expect(CSS).toContain('html[data-classic-skin="v5"] #phone-dock .cookmanual-slot {');
    expect(CSS).toContain('html[data-classic-skin="v5"] #phone-dock .cookmanual-trigger {');
    expect(CSS).toContain("min-height: var(--tap-floor, 44px);");
    expect(CSS).not.toContain("!important");
  });
});
