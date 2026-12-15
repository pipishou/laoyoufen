import { describe, expect, it } from "vitest";
import { spawnSync } from "node:child_process";
import { existsSync, readFileSync, statSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

/**
 * 批 MB48b′（副窗2）· 像素字体子集覆盖单测。
 *
 * 判据不靠「我觉得扫全了」，靠 fontTools 读子集 woff2 的 cmap 和源码字符集对账：
 *   · 覆盖：`subset-font.py --check` 必须 0 缺字；
 *   · 判别力（消融）：`--inject 龘` 塞进一个子集里没有的字，判据必须变红（exit 1）；
 *   · 大小：子集 ≤150 KB，原全量留档仍在；
 *   · 接线：pixel.css 仍是 swap + 子集文件名，index.html 带了 preload。
 *
 * 以后文案加新字：这里会红 → 重跑 `python -X utf8 game/scripts/subset-font.py`。
 */

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..");
const SCRIPT = resolve(ROOT, "scripts/subset-font.py");
const SUBSET = resolve(ROOT, "src/ui/fonts/fusion-pixel-12px-proportional-sc.woff2");
const FULL = resolve(ROOT, "src/ui/fonts/fusion-pixel-12px-proportional-sc.full.woff2");

function runCheck(extra: string[] = []) {
  return spawnSync("python", ["-X", "utf8", SCRIPT, "--check", ...extra], {
    encoding: "utf8",
    cwd: ROOT,
  });
}

describe("像素字体子集覆盖（MB48b′）", () => {
  it("子集 cmap 覆盖源码里出现的全部字形（fontTools 对账）", () => {
    const r = runCheck();
    const out = (r.stdout ?? "") + (r.stderr ?? "");
    expect(out).toContain("缺 0 个");
    expect(r.status).toBe(0);
  }, 60000);

  it("判别力消融：往字符集里塞子集没有的「龘」，判据必须红", () => {
    const r = runCheck(["--inject", "龘"]);
    const out = (r.stdout ?? "") + (r.stderr ?? "");
    expect(r.status).toBe(1);
    expect(out).toContain("龘");
  }, 60000);

  it("子集 ≤150 KB，且原全量留档还在（子集很小）", () => {
    expect(existsSync(SUBSET)).toBe(true);
    expect(existsSync(FULL)).toBe(true);
    const sub = statSync(SUBSET).size;
    const full = statSync(FULL).size;
    expect(sub).toBeLessThanOrEqual(150 * 1024);
    expect(sub).toBeLessThan(full / 5);
  });

  it("接线：pixel.css 用 swap + 子集文件名，index.html 带 font preload", () => {
    const css = readFileSync(resolve(ROOT, "src/ui/pixel.css"), "utf8");
    expect(css).toContain("fusion-pixel-12px-proportional-sc.woff2");
    expect(css).toContain("font-display: swap");
    const html = readFileSync(resolve(ROOT, "index.html"), "utf8");
    expect(html).toContain('rel="preload"');
    expect(html).toContain("fusion-pixel-12px-proportional-sc.woff2");
  });
});
