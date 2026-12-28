import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const CSS = readFileSync(fileURLToPath(new URL("../src/ui/classic-v5.css", import.meta.url)), "utf8");
const HUD = readFileSync(fileURLToPath(new URL("../src/ui/hud.ts", import.meta.url)), "utf8");

describe("MB98′ 广西像素风 · classic V6 工作台式布局", () => {
  it("只在宽屏桌面把 classic 左栏收成今日招牌 + 现炒工序两张账页", () => {
    const desktop = CSS.slice(
      CSS.indexOf("@media (min-width: 1024px) and (min-height: 600px)"),
      CSS.indexOf("/* ---------- 批 MB99′"),
    );
    expect(CSS).toMatch(/@media \(min-width: 1024px\) and \(min-height: 600px\)/);
    expect(CSS).toContain('html[data-classic-skin="v5"] #hud > #left');
    expect(CSS).toMatch(/html\[data-classic-skin="v5"\] #hud > #left \{\s*display: none;/);
    expect(CSS).toContain('html[data-classic-skin="v5"] #hud > #float');
    expect(CSS).toContain('html[data-classic-skin="v5"] #hud > #cook');
    expect(CSS).toMatch(/html\[data-classic-skin="v5"\] #hud > #float \{[\s\S]*?top: 96px;[\s\S]*?width: 190px;/);
    expect(CSS).toMatch(/html\[data-classic-skin="v5"\] #hud > #cook \{[\s\S]*?top: 331px;[\s\S]*?width: 190px;/);
    // 左列底下那块浇头条仍由原 #tray 占着，两列不能压出屏幕外或把底栏藏掉。
    // 手机横屏（MB99′）另有一段把重复的舞台底栏藏掉；桌面这一段仍不许藏。
    expect(desktop).not.toMatch(/html\[data-classic-skin="v5"\][^{]*#bottombar[^{]*\{[^}]*display:\s*none/);
    expect(desktop).not.toMatch(/(^|\n)\s*#stage\s*\{/);
  });

  it("月度热潮不删：原 #left 改成顶栏热潮键开合的抽屉，原按钮仍走 data-more", () => {
    expect(CSS).toContain('html[data-classic-skin="v5"] #topbar .morebtn');
    expect(CSS).toContain('html[data-classic-skin="v5"] body.pd-more #hud > #left');
    expect(CSS).toMatch(/body\.pd-more #hud > #left \{[\s\S]*?display: block;[\s\S]*?max-height: calc\(100% - 96px - 106px - 8px\);/);
    expect(CSS).toMatch(/body\.pd-more #hud > #cook \{\s*visibility: hidden;/);
    expect(HUD).toContain('root.querySelector("[data-more]")');
    expect(HUD).toContain('document.body.classList.toggle("pd-more", on);');
    expect(HUD).toContain('moreWrap.addEventListener("click", () => setMore(!document.body.classList.contains("pd-more")));');
  });

  it("classic 的底栏、页签、口味/候餐数据源和尺寸小屏适配没有被本批改写", () => {
    expect(HUD).toContain('data-tab="${m.tab}"');
    expect(HUD).toContain('data-speed="${s}"');
    expect(HUD).toContain("data-right-more");
    expect(HUD).toContain("data-total");
    expect(HUD).toContain("data-econ");
    // 本批只加 classic 的宽屏布局；手机的小横屏不走这个 media（844×390 < 600）。
    const media = CSS.slice(CSS.indexOf("@media (min-width: 1024px) and (min-height: 600px)"));
    expect(media).not.toContain("data-stage=\"portrait\"");
    expect(media).not.toContain("mobile.css");
  });
});
