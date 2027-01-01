/**
 * 批 MB113′ · V5 全链路可读性打磨（纯视觉层）契约测试。
 *
 * 覆盖：
 * 1. 样式只在 V5 皮肤下生效，不动舞台缩放 / 画布层级；只有桌面 #float 卡命中结构化小表。
 * 2. 味道卡 4 列 / 3 列：`.fm-grid` 限定，hud.ts 非 V5 / 竖屏仍保留完整句子。
 * 3. 新手引导：教练卡在场时目标条隐藏第二个「先关掉」；竖屏收紧间距但不压低 44px 按钮。
 * 4. 账本中文短语不在词中间断开。
 * 5. index.html 在 a11y 之后追加 polish 为最后一条样式；旧样式行号顺序不变。
 */
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const read = (rel: string): string =>
  readFileSync(new URL(rel, import.meta.url), "utf8").replace(/\r\n/g, "\n");

const css = read("../src/ui/classic-v5-polish.css");
const hud = read("../src/ui/hud.ts");
const indexHtml = read("../index.html");

describe("MB113′ · classic-v5-polish.css 范围与内容", () => {
  it("全部规则都挂在 html[data-classic-skin=\"v5\"] 下，没有裸选择器", () => {
    const stripped = css.replace(/\/\*[\s\S]*?\*\//g, "");
    const selectors = [...stripped.matchAll(/(^|\})\s*([^{}]+)\{[^{}]*\}/g)]
      .flatMap((m) => m[2].split(","))
      .map((s) => s.trim())
      .filter(Boolean);
    // @media 块里的规则也会被匹配到；只检查像选择器的部分（含 #hud 或 .guide）
    const real = selectors.filter((s) => s.includes("#hud") || s.startsWith(".guide"));
    expect(real.length).toBeGreaterThan(8);
    expect(real.every((s) => s.startsWith('html[data-classic-skin="v5"]'))).toBe(true);
  });

  it("味道卡小表只命中 .t2.fm-grid，4 列 / 3 列，且只在桌面 #hud > #float 里", () => {
    expect(css).toContain('#hud > #float .t2.fm-grid[data-subs]');
    expect(css).toContain('#hud > #float .t2.fm-grid[data-econ]');
    expect(css).toContain("grid-template-columns: repeat(4, minmax(0, 1fr));");
    expect(css).toContain("grid-template-columns: repeat(3, minmax(0, 1fr));");
    expect(css).toContain("font-variant-numeric: tabular-nums;");
    // 不可写成全局 .t2[data-subs]，否则竖屏短读会被套进 4 列网格
    expect(css).not.toMatch(/#float \.t2\[data-(subs|econ)\]/);
  });

  it("四维档位条吃满余宽：i flex:1、整行不溢出；词牌固定宽右对齐", () => {
    expect(css).toContain('#hud > #float .tcells i {');
    expect(css).toContain("flex: 1 1 0;");
    expect(css).toContain("min-width: 0;");
    expect(css).toContain('#hud > #float .tword {');
    expect(css).toContain("flex: 0 0 36px;");
    expect(css).toContain("text-align: right;");
    // 不改档位条本身的生成与逻辑
    expect(css.includes("pointer-events")).toBe(false);
    expect(css).not.toContain("!important");
  });

  it("引导：教练卡在场才隐藏目标条第二个关闭键；竖屏收紧间距但按钮仍 44px", () => {
    expect(css).toContain('#hud:has(.guide-coach:not([hidden])) .guide-goal .gg-x[data-guide-hide]');
    expect(css).toContain("text-wrap: balance;");
    expect(css).toContain("@media (orientation: portrait) and (max-width: 640px)");
    expect(css).toContain('#hud .guide-coach:not([data-guide-in-pane="1"])');
    // 不改按钮尺寸 / 触控地板
    expect(css).not.toContain("min-height");
    expect(css).not.toContain("height: 44px");
    expect(css).not.toMatch(/\.gc-btn\s*\{/);
    expect(css).not.toMatch(/\.gg-cta\s*\{/);
  });

  it("账本中文词不断开：word-break: keep-all 只在 ledger 页", () => {
    expect(css).toContain('#hud .modal .pane[data-pane="ledger"]');
    expect(css).toContain("word-break: keep-all;");
    expect(css).toContain("overflow-wrap: anywhere;");
    // 不扫到配方 / 员工 / 店铺等其它页
    expect(css).not.toContain('.pane[data-pane="recipe"]');
    expect(css).not.toContain('.pane[data-pane="staff"]');
  });
});

describe("MB113′ · hud.ts 结构化输出与回退", () => {
  it("保留旧完整句子 textContent 赋值，非 V5 与竖屏仍走原文", () => {
    expect(hud).toContain("el.subs.textContent = `汤 ${dishVm.soup} · 粉 ${dishVm.noodle} · 魅 ${dishVm.charm} · 门店 ${dishVm.storeScore}`;");
    expect(hud).toContain("el.econ.textContent = `售价 ¥${dishVm.price} · 成本 ¥${dishVm.cost.toFixed(1)} · 毛利 ¥${dishVm.margin.toFixed(1)}`;");
    expect(hud).toContain("el.subs.textContent = `汤${dishVm.soup} 粉${dishVm.noodle} 魅${dishVm.charm} 店${dishVm.storeScore}`;");
  });

  it("仅 V5 非竖屏输出 .fm 小表，先摘 fm-grid 再按需加回", () => {
    const at = hud.indexOf("el.subs.textContent = `汤 ${dishVm.soup}");
    const block = hud.slice(at, at + 1400);
    expect(block).toContain('el.subs.classList.remove("fm-grid");');
    expect(block).toContain('el.econ.classList.remove("fm-grid");');
    expect(block).toContain('if (!fzPortrait && document.documentElement.dataset.classicSkin === "v5") {');
    expect(block).toContain("el.subs.classList.add(\"fm-grid\");");
    expect(block).toContain("const fm = (k: string, v: string | number): string =>");
    expect(block).toContain('<span class="fm"><span class="fm-k">${k}</span><b>${v}</b></span>');
    expect(block).toContain('fm("汤", dishVm.soup) + fm("粉", dishVm.noodle) + fm("魅", dishVm.charm) + fm("门店", dishVm.storeScore)');
    expect(block).toContain('fm("售价", `¥${dishVm.price}`) + fm("成本", `¥${dishVm.cost.toFixed(1)}`) + fm("毛利", `¥${dishVm.margin.toFixed(1)}`)');
    // 先结构分支，再竖屏短读（竖屏必然覆盖成短句）
    expect(block.indexOf('if (!fzPortrait && document.documentElement.dataset.classicSkin === "v5")')).toBeLessThan(block.indexOf("if (fzPortrait) {"));
  });

  it("index.html 在 a11y 之后追加 polish 为最后一条样式，不重复", () => {
    const links = [...indexHtml.matchAll(/<link rel="stylesheet" href="([^"]+)">/g)].map((m) => m[1]);
    expect(links[links.length - 1]).toBe("./src/ui/classic-v5-polish.css");
    expect(links.filter((x) => x.includes("classic-v5-polish.css")).length).toBe(1);
    expect(links.indexOf("./src/ui/classic-v5-a11y.css")).toBe(links.length - 2);
    expect(links.indexOf("./src/ui/classic-v5.css")).toBeLessThan(links.indexOf("./src/ui/classic-v5-polish.css"));
  });
});
