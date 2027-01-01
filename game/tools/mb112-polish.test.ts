/**
 * 批 MB112′ · 全链路打磨（只改皮肤排版，不改数值 / 存档 / 交互语义）
 *
 * 锁两处用户可见变化的源码契约：
 *  1) 竖屏 classic 默认背景整幅铺满（cover），不再只露顶部一条、下方露未换肤画布；
 *  2) 宽屏 classic 顶栏单行可读：数据格不换行不压缩、装饰小条隐藏、操作按钮收紧，
 *     且全部规则只在 ≥1024×600 的宽屏媒体查询里、只在 v5 皮肤下生效。
 */
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const read = (rel: string): string =>
  readFileSync(new URL(rel, import.meta.url), "utf8").replace(/\r\n/g, "\n");
const classic = read("../src/ui/classic-v5.css");

function ruleBlock(text: string, selector: string): string {
  const at = text.indexOf(selector);
  if (at < 0) return "";
  const open = text.indexOf("{", at);
  const close = text.indexOf("}", open);
  return open < 0 || close < 0 ? "" : text.slice(open + 1, close);
}

describe("MB112′ · 竖屏 classic 背景铺满", () => {
  it("portrait 默认块改为 inset:0 / 宽高 100% / object-fit:cover / center", () => {
    const block = ruleBlock(
      classic,
      'html[data-classic-skin="v5"][data-stage="portrait"] #hud > .classic-v5-bg {',
    );
    expect(block).not.toBe("");
    expect(block).toContain("inset: 0;");
    expect(block).toContain("width: 100%;");
    expect(block).toContain("height: 100%;");
    expect(block).toContain("object-fit: cover;");
    expect(block).toContain("object-position: center;");
    // 不再沿用只露顶部一条的旧写法
    expect(block).not.toContain("height: auto;");
    expect(block).not.toContain("object-fit: contain;");
    expect(block).not.toContain("object-position: left top;");
  });

  it("像素适配开关不写进默认皮肤文件，仍由独立 pixelfit 样式表承载", () => {
    expect(classic).not.toContain("data-pixel-fit=");
    expect(classic).not.toContain("pixel-fit-tier");
  });
});

describe("MB112′ · 宽屏顶栏单行可读", () => {
  const mediaAt = classic.lastIndexOf("@media (min-width: 1024px) and (min-height: 600px)");
  const tail = mediaAt >= 0 ? classic.slice(mediaAt) : "";
  const topbar = ruleBlock(tail, 'html[data-classic-skin="v5"] #topbar {');

  it("新规则在宽屏媒体查询内，且只作用于 v5 皮肤", () => {
    expect(mediaAt).toBeGreaterThan(classic.indexOf("#datahud .drow"));
    expect(topbar).not.toBe("");
    expect(topbar).toContain("gap: 4px;");
    expect(topbar).toContain("padding: 0 8px;");
    expect(tail).toContain('html[data-classic-skin="v5"] #topbar .stat {');
    // 不碰非 v5（daily）的选择器
    expect(tail).not.toMatch(/(^|\n)\s*#topbar\s*\{/);
  });

  it("数据格不换行不压缩；客流小条隐藏；日期与按钮字级收紧", () => {
    const stat = ruleBlock(tail, 'html[data-classic-skin="v5"] #topbar .stat {');
    expect(stat).toContain("flex: 0 0 auto;");
    expect(stat).toContain("white-space: nowrap;");
    const pill = ruleBlock(tail, 'html[data-classic-skin="v5"] #topbar .pill {');
    expect(pill).toContain("flex: 0 0 auto;");
    expect(pill).toContain("min-width: 0;");
    expect(pill).toContain("white-space: nowrap;");
    expect(pill).toContain("letter-spacing: 0;");
    const mini = ruleBlock(tail, 'html[data-classic-skin="v5"] #topbar .bar-mini {');
    expect(mini).toContain("display: none;");
    const date = ruleBlock(tail, 'html[data-classic-skin="v5"] #topbar .date {');
    expect(date).toContain("font-size: 14px;");
  });
});
