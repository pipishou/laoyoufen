import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { PIXEL_V5_SIZE, paintPixelV5ClassicBackdrop } from "../src/ui/pixelV5";

function noContextCanvas(): HTMLCanvasElement {
  const canvas = {
    width: 0,
    height: 0,
    dataset: {} as DOMStringMap,
    getContext() {
      return null;
    },
  };
  return canvas as unknown as HTMLCanvasElement;
}

describe("MB97′ 广西像素风 · classic 同壳与手机舞台", () => {
  it("classic 整店底图无 2D 时返回 false、锁定 720×450 并标 v5Ready=0", () => {
    const canvas = noContextCanvas();
    expect(paintPixelV5ClassicBackdrop(canvas)).toBe(false);
    expect(canvas.width).toBe(PIXEL_V5_SIZE.width);
    expect(canvas.height).toBe(PIXEL_V5_SIZE.height);
    expect(canvas.dataset.v5Ready).toBe("0");
  });

  it("classic 整店底图不因空 canvas 或绘制失败抛错", () => {
    expect(() => paintPixelV5ClassicBackdrop(null as unknown as HTMLCanvasElement)).not.toThrow();
    expect(paintPixelV5ClassicBackdrop(null as unknown as HTMLCanvasElement)).toBe(false);
    const canvas = noContextCanvas();
    expect(() => paintPixelV5ClassicBackdrop(canvas)).not.toThrow();
  });

  it("classic 底皮确实载入，且不含会覆盖 V5 舞台的全局 transform 规则", () => {
    const css = readFileSync(fileURLToPath(new URL("../src/ui/classic-v5.css", import.meta.url)), "utf8");
    const html = readFileSync(fileURLToPath(new URL("../index.html", import.meta.url)), "utf8");
    expect(html).toContain('href="./src/ui/classic-v5.css"');
    expect(css).toContain('html[data-classic-skin="v5"]');
    expect(css).toContain("#hud > .classic-v5-bg");
    expect(css).toContain("#topbar");
    expect(css).toContain("#bottombar");
    expect(css).not.toMatch(/(^|\n)\s*#stage\s*\{/);
  });
});
