import { describe, expect, it } from "vitest";

import {
  DOCK_LANDSCAPE_MAX_H,
  DOCK_LANDSCAPE_MAX_W,
  DOCK_PORTRAIT_MAX_W,
  dockModeFor,
} from "./phoneDock";

/**
 * 断点只在一处 —— 这个文件就是那「一处」的钉子。
 *
 * 批 BM′ 时断点写了两份（`phoneDock.ts` 的 `DOCK_QUERY` 字符串 + CSS 里的 `@media`），
 * 两边漂了就会出现「节点搬走了但样式没生效」。批 BP′ 把它收进 `dockModeFor()` 这个纯函数，
 * CSS 改成跟着 `#phone-dock[data-mode]` 走，于是这里能真的钉住边界。
 *
 * 边界视口的**实际渲染**由 `tools/gate/bp_probe.py` 在 1279×1024 / 1280×1024 上实测
 * （jsdom 里没有布局，量不到 `matchMedia` 与 `getBoundingClientRect`）。
 */
const P = (vw: number, vh: number, coarse = true) => ({ coarse, vw, vh });

describe("dockModeFor", () => {
  it("桌面（细指针）一律 off —— 舞台能完整放大，不需要搬按钮", () => {
    expect(dockModeFor(P(1440, 900, false))).toBe("off");
    expect(dockModeFor(P(1280, 800, false))).toBe("off");
    // 尺寸够小但仍然是细指针（比如鼠标操作的窄窗口）也不搬
    expect(dockModeFor(P(375, 667, false))).toBe("off");
  });

  it("手机竖屏 375×667 → docked", () => {
    expect(dockModeFor(P(375, 667))).toBe("docked");
  });

  it("平板竖屏 768×1024 → docked（这就是 P566：BM′ 时上限写死 767，iPad 没人管）", () => {
    expect(dockModeFor(P(768, 1024))).toBe("docked");
  });

  it(`竖屏宽度上限是 ${DOCK_PORTRAIT_MAX_W}：刚好在线上是 docked，多一像素就 off`, () => {
    // 必须用真的竖屏（vh >= vw）来验宽度这条 —— 1279×1024 其实是横屏，
    // 会先落进横屏分支（高度 1024 > 500 → off），看起来像宽度没起作用
    expect(dockModeFor(P(DOCK_PORTRAIT_MAX_W, 1400))).toBe("docked");
    expect(dockModeFor(P(DOCK_PORTRAIT_MAX_W + 1, 1400))).toBe("off");
    // 顺带钉住：1279×1024 是横屏，不是竖屏（这一条正是上面那个坑的化石）
    expect(dockModeFor(P(1279, 1024))).toBe("off");
  });

  it("手机横屏 667×375 → strip（P565：横屏没有纵向黑边，只能从舞台高度里让一条）", () => {
    expect(dockModeFor(P(667, 375))).toBe("strip");
    expect(dockModeFor(P(844, 390))).toBe("strip");
    expect(dockModeFor(P(926, 428))).toBe("strip");
  });

  it(`横屏高度上限 ${DOCK_LANDSCAPE_MAX_H}：边界上仍是 strip，超出就走 off`, () => {
    expect(dockModeFor(P(800, DOCK_LANDSCAPE_MAX_H))).toBe("strip");
    expect(dockModeFor(P(800, DOCK_LANDSCAPE_MAX_H + 1))).toBe("off");
  });

  it(`横屏宽度上限 ${DOCK_LANDSCAPE_MAX_W}：1024×768 平板横屏走 off（舞台已占满整高，让不出条）`, () => {
    // 宽度判据要在「高度还在上限内」的视口上验，否则先被高度那条挡掉，
    // 看起来像是宽度没起作用（第一次就是这么写错的：1023×700 其实死于 700 > 500）
    expect(dockModeFor(P(DOCK_LANDSCAPE_MAX_W, 480))).toBe("strip");
    expect(dockModeFor(P(DOCK_LANDSCAPE_MAX_W + 1, 480))).toBe("off");
    expect(dockModeFor(P(1024, 768))).toBe("off");
  });

  it("正方形视口按竖屏处理（vh >= vw），不会因为相等就落进横屏分支", () => {
    expect(dockModeFor(P(600, 600))).toBe("docked");
    expect(dockModeFor(P(1400, 1400))).toBe("off");
  });

  it("同一尺寸两次调用一致（形态不能抖）", () => {
    const v = P(768, 1024);
    expect(dockModeFor(v)).toBe(dockModeFor(v));
  });
});
