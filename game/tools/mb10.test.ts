import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";

/**
 * 批 MB10′（P787 / P788）结构契约。
 *
 * 这两条缺口都不是「某个数字不对」，而是**同一件事散在多处、谁也不负责**：
 * - P787：`#phone-dock` 段里六处尺寸裸写 `44px`，跟别处的 `--tap-floor` 两套口径；
 * - P788：`.pickbtn` 在 CSS 里**一条规则都没有**（普查实测 20.7×24.6 屏幕像素，
 *   全靠浏览器默认按钮样式），而 `.pbtn` / `.dpick` / `.qb` / `.chip` 只有内边距推出来的高度。
 *
 * 判据守的是「写法」不是「数字」：数字由探针在真界面上量（mb10_probe 的 C 段）。
 */

const HUD_CSS = readFileSync("src/ui/hud.css", "utf8").replace(/\r\n/g, "\n");
const RESP = readFileSync("src/ui/hud.responsive.css", "utf8").replace(/\r\n/g, "\n");

/** 取出一段 `#phone-dock` 相关的旁边 300 行，够覆盖 dock 的全部规则。 */
function dockSlice(src: string): string {
  const i = src.indexOf("#phone-dock");
  expect(i, "找不到 #phone-dock 段").toBeGreaterThan(-1);
  return src.slice(i, i + 12000);
}

describe("P787 · phone-dock 不再自己写 44px", () => {
  const dock = dockSlice(RESP);

  it("dock 段里没有裸的 min-height/min-width: 44px", () => {
    const bare = dock.match(/min-(height|width):\s*44px/g) ?? [];
    expect(bare, `dock 段里还有 ${bare.length} 处裸 44px：尺寸要跟着 --tap-floor 走`).toEqual([]);
  });

  it("dock 的六个尺寸点都吃 --tap-floor（至少六处）", () => {
    const uses = dock.match(/var\(--tap-floor/g) ?? [];
    expect(uses.length).toBeGreaterThanOrEqual(6);
  });

  it("--tap-floor 在全仓 CSS 里只定义一次（口径唯一）", () => {
    // 注释里也会出现「--tap-floor: …」这种写法（说明性文字），先把注释剥掉再数，
    // 否则正则会从注释一路吃到下一条规则的 `;`（第一版就是这样假红的）。
    const strip = (s: string) => s.replace(/\/\*[\s\S]*?\*\//g, "");
    const all = strip(HUD_CSS) + "\n" + strip(RESP);
    const defs = all.match(/--tap-floor:[ \t]*[^\n;]+;/g) ?? [];
    expect(defs).toEqual(["--tap-floor: max(44px, var(--tap-min));"]);
  });
});

describe("P788 · 面板里的每个可点的东西都有地板", () => {
  it(".pickbtn 有自己的规则（它原来一条都没有）", () => {
    expect(HUD_CSS).toMatch(/\.pickbtn\s*\{[^}]*display:\s*inline-flex/);
    expect(HUD_CSS).toMatch(/\.pickbtn:hover\s*\{/);
    expect(HUD_CSS).toMatch(/\.pickbtn:disabled\s*\{/);
  });

  it("面板里的按钮都盖在地板下面（.pane button 兜底 + 具名几类）", () => {
    const block = HUD_CSS.slice(HUD_CSS.indexOf(".pane .pickbtn,"));
    expect(block).toContain(".pane button,");
    expect(block).toContain("min-height: var(--tap-floor, max(44px, var(--tap-min)));");
    for (const sel of [".pane .pbtn", ".pane .dpick", ".pane .qb", ".pane .grades .mbtn"]) {
      expect(block, `${sel} 应在地板名单里`).toContain(sel);
    }
  });

  it("窄的东西补 min-width（− / + / × / 上架 这些）", () => {
    const block = HUD_CSS.slice(HUD_CSS.indexOf(".pane .pickbtn,"));
    expect(block).toMatch(/\.pane \.pickbtn,\n\.modalhd \.mclose,\n\.pane \.macts \.mact\s*\{[^}]*min-width/);
  });

  it("地板名单不许写死 44px 之外的整数（避免又一套数字）", () => {
    const i = HUD_CSS.indexOf("/* ===== 批 MB10′（P788）");
    expect(i).toBeGreaterThan(-1);
    const tail = HUD_CSS.slice(i);
    expect(tail).not.toMatch(/min-height:\s*\d+px/);
    expect(tail).not.toMatch(/min-width:\s*\d+px/);
  });
});
