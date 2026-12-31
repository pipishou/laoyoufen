import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

const HERE = import.meta.dirname;
const PANELS = readFileSync(resolve(HERE, "..", "src", "ui", "panels.ts"), "utf8");
const PILOT = readFileSync(resolve(HERE, "..", "src", "ui", "classicCanvasPilot.ts"), "utf8");
const PILOT_CSS = readFileSync(resolve(HERE, "..", "src", "ui", "classic-v5-canvas-pilot.css"), "utf8");

describe("MB111′ · S4 canvas 热区纳入面板焦点陷阱（真键盘可达）", () => {
  it("panels.ts 焦点清单把 [data-panel-portal] 与弹层内控件合并，Tab 手工循环", () => {
    expect(PANELS).toContain('document.querySelectorAll<HTMLElement>("[data-panel-portal]")');
    expect(PANELS).toContain("[...nodes, ...portals]");
    expect(PANELS).toContain("const at = active ? list.indexOf(active) : -1;");
    expect(PANELS).toContain("(at + (ev.shiftKey ? -1 : 1) + list.length) % list.length");
    expect(PANELS).not.toContain("const inside = active ? wrap.contains(active) : false;");
  });

  it("classicCanvasPilot.ts 两枚热区按钮都标记 data-panel-portal", () => {
    const hits = PILOT.match(/setAttribute\("data-panel-portal", "canvas-pilot"\)/g) ?? [];
    expect(hits.length).toBe(2);
    expect(PILOT).toContain('todayButton.setAttribute("data-panel-portal", "canvas-pilot")');
    expect(PILOT).toContain('monthButton.setAttribute("data-panel-portal", "canvas-pilot")');
  });

  it("热区层本身不吃指针，只有两枚透明按钮接指针", () => {
    expect(PILOT_CSS).toContain(".classic-canvas-pilot-hotspots");
    expect(PILOT_CSS).toContain("pointer-events: none;");
    expect(PILOT_CSS).toContain(".classic-canvas-pilot-tab");
    expect(PILOT_CSS).toContain("pointer-events: auto;");
    expect(PILOT_CSS).toContain("min-width: 44px;");
    expect(PILOT_CSS).toContain("min-height: 44px;");
  });
});
