import { describe, expect, it } from "vitest";
import { TOPBAR_TIGHT_GIVES_UP, topbarNeedsTight } from "./hud";

/**
 * 批 FB′ 的单测（P631 的紧档判据）。
 *
 * 这里只测**纯函数**：`vite.config.ts` 里没有 jsdom，`mountHud()` 要真 DOM，
 * 跑不了。真布局由 `tools/gate/fb_probe.py` 在真浏览器里钉 —— 那里量的是真像素，
 * 连「CSS 里还有没有 `:has()`」「`data-tight` 是不是先摘后打」这类源码契约也
 * 一起钉（见那条探针的 E 组，不在这里重复读文件：本仓 tsconfig 没装 node 类型，
 * `node:fs` 会直接把 `tsc --noEmit` 打红）。
 */

describe("横屏顶栏的紧档判据（P631）", () => {
  it("量出「装不下」才紧：留 2 舞台 px 的抖动余量", () => {
    expect(topbarNeedsTight(1027, 1024)).toBe(true);
    expect(topbarNeedsTight(1055, 1024)).toBe(true); // 667×375 营业中 + 后期数值，实测
    expect(topbarNeedsTight(1114, 1024)).toBe(true); // 同上，开张前，实测
  });

  it("刚好装下（或差 1–2 px 的抖动）不许紧", () => {
    expect(topbarNeedsTight(1024, 1024)).toBe(false);
    expect(topbarNeedsTight(1025, 1024)).toBe(false);
    expect(topbarNeedsTight(1026, 1024)).toBe(false);
    expect(topbarNeedsTight(900, 1024)).toBe(false);
  });

  it("紧档让出去的四样写死，改的时候要一起改文档", () => {
    expect([...TOPBAR_TIGHT_GIVES_UP]).toEqual(["年份", "时钟", "常客与喜好", "间距 4→2", "内边距 4→2"]);
  });
});
