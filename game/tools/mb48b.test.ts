import { describe, expect, it } from "vitest";
import { spawnSync } from "node:child_process";
import { existsSync, readFileSync, statSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

/**
 * 批 MB48b′（副窗2）· 首屏字体子集的接线与体积契约。
 * 覆盖对账在 font-coverage.test.ts；这里钉住「换子集时别把三处接线弄丢」。
 */

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..");
const FONT = resolve(ROOT, "src/ui/fonts/fusion-pixel-12px-proportional-sc.woff2");
const FULL = resolve(ROOT, "src/ui/fonts/fusion-pixel-12px-proportional-sc.full.woff2");

describe("首屏字体子集契约（MB48b′）", () => {
  it("index.html 在 stylesheet 之前 preload 子集字体（as=font/type=woff2/crossorigin）", () => {
    const html = readFileSync(resolve(ROOT, "index.html"), "utf8");
    const preload = html.match(/<link[^>]*rel="preload"[^>]*>/);
    expect(preload).not.toBeNull();
    const tag = preload![0];
    expect(tag).toContain('as="font"');
    expect(tag).toContain('type="font/woff2"');
    expect(tag).toContain("crossorigin");
    expect(tag).toContain("fusion-pixel-12px-proportional-sc.woff2");
    expect(html.indexOf('rel="preload"')).toBeLessThan(html.indexOf('rel="stylesheet"'));
  });

  it("pixel.css 的 @font-face 指到存在的子集文件，仍保留 swap 与 CJK unicode-range", () => {
    const css = readFileSync(resolve(ROOT, "src/ui/pixel.css"), "utf8").replace(/\r\n/g, "\n");
    const at = css.indexOf("@font-face");
    expect(at).toBeGreaterThanOrEqual(0);
    const body = css.slice(at, css.indexOf("}", at));
    expect(body).toContain('url("./fonts/fusion-pixel-12px-proportional-sc.woff2")');
    expect(body).toContain("font-display: swap");
    expect(body).toContain("unicode-range: U+4E00-9FFF");
    expect(existsSync(FONT)).toBe(true);
  });

  it("子集字形数远小于全量（fontTools 读 cmap：子集 ~2.4k，全量 ~37k）", () => {
    const code =
      "import sys; from fontTools.ttLib import TTFont; " +
      "a=len(TTFont(sys.argv[1]).getBestCmap()); b=len(TTFont(sys.argv[2]).getBestCmap()); " +
      "print(a, b)";
    const r = spawnSync("python", ["-X", "utf8", "-c", code, FONT, FULL], { encoding: "utf8" });
    expect(r.status).toBe(0);
    const [sub, full] = (r.stdout ?? "").trim().split(/\s+/).map(Number);
    expect(sub).toBeGreaterThan(2000);
    expect(full).toBeGreaterThan(30000);
    expect(sub).toBeLessThan(full / 10);
  }, 60000);

  it("子集大小 ≤150 KB 且比全量小一个数量级（单次弱网传输省下的就是它）", () => {
    const sub = statSync(FONT).size;
    const full = statSync(FULL).size;
    expect(sub).toBeLessThanOrEqual(150 * 1024);
    expect(sub * 5).toBeLessThan(full);
  });
});
