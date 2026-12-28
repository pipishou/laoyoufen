import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const CSS = readFileSync(fileURLToPath(new URL("../src/ui/classic-v5.css", import.meta.url)), "utf8");
const HUD = readFileSync(fileURLToPath(new URL("../src/ui/hud.ts", import.meta.url)), "utf8");

describe("MB99′ 广西像素风 · 手机横屏 classic 与次级页账册壳", () => {
  it("只在粗指针小横屏把 classic 舞台铺满视口并给两侧账页让位", () => {
    expect(CSS).toContain("@media (orientation: landscape) and (max-width: 1023px) and (max-height: 500px) and (pointer: coarse)");
    expect(CSS).toMatch(/html\[data-classic-skin="v5"\] #stage \{[\s\S]*?width: calc\(100vw \/ var\(--stage-scale, 1\)\) !important;[\s\S]*?height: calc\(100dvh \/ var\(--stage-scale, 1\)\) !important;/);
    expect(CSS).toMatch(/html\[data-classic-skin="v5"\] #hud > #float \{[\s\S]*?right: 14px !important;[\s\S]*?width: 420px !important;/);
    expect(CSS).toMatch(/html\[data-classic-skin="v5"\] #hud > #left \{[\s\S]*?left: 14px !important;[\s\S]*?width: 420px !important;/);
    // 手机横屏的两块旧底栏已搬进 phoneDock，仍保留舞台内节点、只藏重复壳。
    expect(CSS).toMatch(/html\[data-classic-skin="v5"\] #hud > #tray,\s*html\[data-classic-skin="v5"\] #hud > #bottombar \{\s*display: none !important;/);
    expect(CSS).toContain("--t-0: calc(13.5px * var(--stage-inv, 1));");
  });

  it("次级页共用 V5 账册头与米纸硬框，不碰内部玩法表单", () => {
    expect(CSS).toMatch(/html\[data-classic-skin="v5"\] #hud \.modal \.modalbox \{[\s\S]*?background: #fbf0cd;[\s\S]*?border: 3px solid #171820;/);
    expect(CSS).toMatch(/html\[data-classic-skin="v5"\] #hud \.modal \.modalhd \{[\s\S]*?background: #26303c;/);
    expect(CSS).toMatch(/html\[data-classic-skin="v5"\] #hud \.modal \.mtabs button\.on \{[\s\S]*?background: #e8b24c;/);
    expect(CSS).toMatch(/html\[data-classic-skin="v5"\] #hud \.modal \.mclose \{[\s\S]*?background: #9d2f31;/);
    // 只换壳：不给配方/员工/图鉴的内容 pane 写新布局或新数据。
    expect(CSS).not.toContain(".pane[data-pane=\"recipe\"]");
    expect(CSS).not.toContain(".rgrid");
  });

  it("手机横屏展开页签/设置时先收起操作栏，弹窗打开时让出整屏，关后原栏回来", () => {
    expect(HUD).toContain("const phoneDock = mountPhoneDock({");
    expect(HUD).toContain("const tuckDockForPanel = (): void => {");
    expect(HUD).toContain('if (phoneDock.mode() === "strip") phoneDock.setCollapsed(true);');
    expect(HUD).toContain('tabsEls.forEach((btn) => btn.addEventListener("click", tuckDockForPanel));');
    expect(HUD).toContain('el.prefsbtn.addEventListener("click", tuckDockForPanel);');
    // phoneDock 已把开门/设置/音乐搬进 strip 栏，syncMobileChrome 不得再把它们抢回顶栏。
    expect(HUD).toContain('if (document.getElementById("phone-dock")?.dataset.mode === "strip") return;');
    expect(CSS).toContain('html[data-classic-skin="v5"] body:has(#hud .modal:not([hidden])) #phone-dock');
    expect(CSS).toMatch(/body:has\(#hud \.modal:not\(\[hidden\]\)\) #phone-dock \{\s*display: none;/);
    // 原玩法按钮与数据源没改：六页签仍走 data-tab，关闭键仍由 panels.ts 原逻辑控制。
    expect(HUD).toContain('data-tab="${m.tab}"');
    expect(HUD).toContain('data-prefs-close');
  });
});
