/**
 * 批 MB64′（副窗3）· 手机浏览器适配的源码契约单测。
 *
 * 判据都在「被谁删了不会当场报错」的那一层：
 *   1. mobile.css 的 `-webkit-text-size-adjust: 100%`（iOS 横屏自动放大兜底）
 *   2. 输入框 16px 地板（iOS Safari 聚焦 font-size<16 会把整页放大）
 *   3. 粗指针 44px 地板（建店屏 .namechips .chip 与窄横屏 #topbar[data-tight] .regsjump）
 *   4. arena.css：100vh 之后紧跟着 100dvh 兜底（老浏览器不认 dvh 时回落到 vh）
 *   5. index.html：preload 在 stylesheet 之前，且引用了 mobile.css
 */
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const HERE = dirname(fileURLToPath(import.meta.url));
const GAME = resolve(HERE, "..");
const read = (rel: string): string => readFileSync(resolve(GAME, rel), "utf8").replace(/\r\n/g, "\n");
const stripComments = (css: string): string => css.replace(/\/\*[\s\S]*?\*\//g, "");

const MOBILE = stripComments(read("src/ui/mobile.css"));
const ARENA = stripComments(read("src/ui/arena.css"));
const HTML = read("index.html");

describe("MB64′ 手机浏览器适配 · 源码契约", () => {
  it("mobile.css：-webkit-text-size-adjust 与 text-size-adjust 都是 100%", () => {
    expect(MOBILE).toContain("-webkit-text-size-adjust: 100%;");
    expect(MOBILE).toContain("text-size-adjust: 100%;");
  });

  it("mobile.css：文本输入框 computed font-size ≥16px（max(16px, var(--t-1, 16px))）", () => {
    expect(MOBILE).toMatch(/input:not\(\[type="range"\]\)/);
    expect(MOBILE).toContain("font-size: max(16px, var(--t-1, 16px));");
    expect(MOBILE).toMatch(/select,\s*\n\s*textarea\s*\{/);
  });

  it("mobile.css：粗指针下 .namechips .chip 与 #topbar[data-tight] .regsjump 高 ≥44 屏幕 px", () => {
    expect(MOBILE).toContain("@media (pointer: coarse)");
    expect(MOBILE).toMatch(/\.namechips \.chip\s*\{[^}]*min-height:\s*44px;/);
    // regsjump 在 #stage 里：要用 --tap-floor（44 屏幕 px ÷ 舞台缩放），不能写死 44 舞台 px
    expect(MOBILE).toMatch(/#topbar\[data-tight\] \.regsjump\s*\{[^}]*min-height:\s*var\(--tap-floor/);
  });

  it("arena.css：100vh 在前、100dvh 兜底紧跟其后（老的先解析、新的覆盖）", () => {
    const iVh = ARENA.indexOf("max-height: calc(100vh - 32px);");
    const iDvh = ARENA.indexOf("max-height: calc(100dvh - 32px);");
    expect(iVh).toBeGreaterThanOrEqual(0);
    expect(iDvh).toBeGreaterThan(iVh);
  });

  it("index.html：preload 先于 stylesheet，且引用了 mobile.css", () => {
    expect(HTML.indexOf('rel="preload"')).toBeGreaterThanOrEqual(0);
    expect(HTML.indexOf('rel="preload"')).toBeLessThan(HTML.indexOf('rel="stylesheet"'));
    expect(HTML).toContain('href="./src/ui/mobile.css"');
    expect(HTML).toContain("viewport-fit=cover");
  });
});
