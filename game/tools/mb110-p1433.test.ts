/**
 * 批 MB110′（P1433）· integer 模式的「设备物理像素整数档」测试。
 *
 * 覆盖：
 *  1. 纯函数：deviceIntegerScaleSteps / planPixelScale(…, devicePixelRatio)；
 *     DPR2 下 360/390/412 竖屏都能拿到 0.5× CSS = 1 物理px/源px 的设备像素整数档；
 *     DPR3 下只有 1/3× CSS（240 CSS px）档，2/3× 需 1440 物理px 放不下；
 *     DPR 不足（DPR1 / DPR1.5）如实回退 contain，不伪造整数标签；
 *  2. 兼容：旧 5 参签名 = DPR1，旧断言逐条不变；contain / half 不受 dpr 影响；
 *  3. 接线：CSS 规则只挂 [data-pixel-fit-tier]，默认 / contain / half 不命中；
 *     viewport.ts 只在 pixelFit === "integer" 时算档并写 tier / --pixel-fit-css-w / fallback。
 */
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import {
  CLASSIC_BG_SRC_H,
  CLASSIC_BG_SRC_W,
  classifyPixelScale,
  deviceIntegerScaleSteps,
  fitScaleLabel,
  integerScaleSteps,
  normalizeDevicePixelRatio,
  planPixelScale,
} from "../src/ui/pixelScale";

// Windows 检出可能把源码转成 CRLF；静态多行断言按 LF 归一，避免行尾差异误报。
const read = (rel: string): string => readFileSync(new URL(rel, import.meta.url), "utf8").replace(/\r\n/g, "\n");
const pixelfit = read("../src/ui/classic-v5-pixelfit.css");
const viewportTs = read("../src/ui/viewport.ts");

const BG_W = 720;
const BG_H = 450;
const boxOf = (cssW: number): [number, number] => [cssW, (cssW * BG_H) / BG_W];

/** 取某个选择器后面的第一个 `{ … }` 规则块（仅静态文本断言，不解析整个 CSS） */
function ruleBlock(text: string, selector: string): string {
  const at = text.indexOf(selector);
  expect(at, `找不到选择器 ${selector}`).toBeGreaterThanOrEqual(0);
  const open = text.indexOf("{", at);
  const close = text.indexOf("}", open);
  return text.slice(open + 1, close);
}

describe("MB110′ P1433 · 设备物理像素整数档（纯函数）", () => {
  it("导出源尺寸常量：720×450", () => {
    expect(CLASSIC_BG_SRC_W).toBe(720);
    expect(CLASSIC_BG_SRC_H).toBe(450);
  });

  it("DPR2：360/390/412 竖屏都只有一档 0.5× CSS = 1 物理px/源px", () => {
    for (const cssW of [360, 390, 412]) {
      const [bw, bh] = boxOf(cssW);
      const steps = deviceIntegerScaleSteps(BG_W, BG_H, bw, bh, 2);
      expect(steps, `DPR2 @ ${cssW}`).toEqual([0.5]);
      // 0.5 CSS × 2 = 1 物理像素/源像素；下一档 1× CSS 需 720 CSS px > 竖屏宽
      expect(steps[0] * 2).toBe(1);
      expect(Math.max(...steps)).toBeLessThanOrEqual(bw / BG_W + 1e-6);
    }
  });

  it("DPR3：360/390/412 只有 1/3× CSS（240 CSS px 宽）；2/3× 需 1440 物理px，放不下", () => {
    for (const cssW of [360, 390, 412]) {
      const [bw, bh] = boxOf(cssW);
      const steps = deviceIntegerScaleSteps(BG_W, BG_H, bw, bh, 3);
      expect(steps.length, `DPR3 @ ${cssW}`).toBe(1);
      expect(steps[0]).toBeCloseTo(1 / 3, 9);
      expect(steps[0] * 3).toBeCloseTo(1, 9);
      expect(steps.some((s) => Math.abs(s - 2 / 3) < 1e-6)).toBe(false);
      // 2/3× CSS 时屏幕宽 720×2/3 = 480 CSS px = 1440 物理px；三档竖屏物理宽只有 1080/1170/1236
      expect(BG_W * (2 / 3) * 3).toBe(1440);
      expect(BG_W * (2 / 3)).toBeGreaterThan(cssW);
    }
  });

  it("DPR1 / DPR1.5：设备宽不足 720 物理px，没有任何整数档", () => {
    for (const dpr of [1, 1.5]) {
      const [bw, bh] = boxOf(360);
      expect(deviceIntegerScaleSteps(BG_W, BG_H, bw, bh, dpr)).toEqual([]);
    }
  });

  it("DPR4 的 360 宽屏：2 个物理px/源px 也放得下（0.5× CSS = 2 物理px/源px）", () => {
    const [bw, bh] = boxOf(360);
    expect(deviceIntegerScaleSteps(BG_W, BG_H, bw, bh, 4)).toEqual([0.25, 0.5]);
  });

  it("DPR2：planPixelScale integer 命中 device 档，标签写「设备像素整数档 1×」而非「（整数倍）」", () => {
    const p = planPixelScale(BG_W, BG_H, 390, 243.75, "integer", 2);
    expect(p.scale).toBe(0.5);
    expect(p.fit).toBeCloseTo(390 / 720, 6);
    expect(p.snapped).toBe(true);
    expect(p.kind).toBe("half");
    expect(p.devicePixelRatio).toBe(2);
    expect(p.deviceScale).toBe(1);
    expect(p.deviceKind).toBe("integer");
    expect(p.integerBasis).toBe("device");
    expect(p.available).toBe(true);
    expect(p.label).toContain("设备像素整数档 1×");
    expect(p.label).toContain("1 物理像素/源像素");
    expect(p.label).toContain("DPR 2");
    expect(p.label).toContain("自 0.5417× 向下吸附");
    expect(p.label).not.toContain("（整数倍）");
    expect(p.label).not.toContain("保持 contain");
  });

  it("DPR2：360 宽屏 scale 恰等于 fit（不吸附）；412 宽屏吸附并标 0.5722×", () => {
    const p360 = planPixelScale(BG_W, BG_H, 360, 225, "integer", 2);
    expect(p360.scale).toBe(0.5);
    expect(p360.snapped).toBe(false);
    expect(p360.available).toBe(true);
    expect(p360.label).not.toContain("向下吸附");

    const p412 = planPixelScale(BG_W, BG_H, 412, 257.5, "integer", 2);
    expect(p412.scale).toBe(0.5);
    expect(p412.snapped).toBe(true);
    expect(p412.deviceScale).toBe(1);
    expect(p412.deviceKind).toBe("integer");
    expect(p412.label).toContain("自 0.5722× 向下吸附");
  });

  it("DPR3：planPixelScale integer 给 1/3× CSS（240 CSS px 宽），设备像素 1× 整数", () => {
    const p = planPixelScale(BG_W, BG_H, 360, 225, "integer", 3);
    expect(p.scale).toBeCloseTo(1 / 3, 9);
    expect(p.kind).toBe("fractional");
    expect(p.deviceScale).toBeCloseTo(1, 9);
    expect(p.deviceKind).toBe("integer");
    expect(p.integerBasis).toBe("device");
    expect(p.available).toBe(true);
    expect(p.label).toContain("0.3333× CSS");
    expect(p.label).toContain("设备像素整数档 1×");
    expect(p.label).toContain("DPR 3");
    expect(p.label).not.toContain("（整数倍）");
    // 屏幕 CSS 宽 = 720 × 1/3 = 240（而不是 480）
    expect(BG_W * p.scale).toBeCloseTo(240, 6);
  });

  it("DPR1：与旧 5 参签名逐字段一致，回退 contain 并如实说明", () => {
    const old = planPixelScale(BG_W, BG_H, 390, 243.75, "integer");
    const withDpr1 = planPixelScale(BG_W, BG_H, 390, 243.75, "integer", 1);
    expect(withDpr1).toEqual(old);
    expect(old.scale).toBeCloseTo(390 / 720, 9);
    expect(old.kind).toBe("fractional");
    expect(old.snapped).toBe(false);
    expect(old.devicePixelRatio).toBe(1);
    expect(old.deviceScale).toBeCloseTo(390 / 720, 9);
    expect(old.integerBasis).toBeNull();
    expect(old.available).toBe(false);
    expect(old.label).toBe(fitScaleLabel(old.scale, { fallback: true }));
    expect(old.label).toContain("无 ≥1× 整数档，保持 contain");
    expect(old.label).not.toContain("（整数倍）");
    expect(old.label).not.toContain("DPR");

    const dpr1_360 = planPixelScale(BG_W, BG_H, 360, 225, "integer", 1);
    expect(dpr1_360.scale).toBe(0.5);
    expect(dpr1_360.integerBasis).toBeNull();
    expect(dpr1_360.available).toBe(false);
    expect(dpr1_360.label).toContain("无 ≥1× 整数档，保持 contain");
  });

  it("DPR1.5：fit×dpr = 0.75 < 1，无整数档；标签追加设备像素口径说明", () => {
    const p = planPixelScale(BG_W, BG_H, 360, 225, "integer", 1.5);
    expect(p.integerBasis).toBeNull();
    expect(p.available).toBe(false);
    expect(p.scale).toBe(0.5);
    expect(p.label).toContain("无 ≥1× 整数档，保持 contain");
    expect(p.label).toContain("DPR 1.5");
    expect(p.label).toContain("contain 每源像素 0.75 物理像素");
    expect(p.label).toContain("无设备像素整数档");
  });

  it("非整数 DPR（2.625）：0.3810× CSS = 1 物理px/源px，屏幕宽 274.2857 CSS px", () => {
    const p = planPixelScale(BG_W, BG_H, 412, 257.5, "integer", 2.625);
    expect(p.devicePixelRatio).toBe(2.625);
    expect(p.integerBasis).toBe("device");
    expect(p.available).toBe(true);
    expect(p.scale).toBeCloseTo(1 / 2.625, 9);
    expect(p.deviceScale).toBeCloseTo(1, 9);
    expect(p.deviceKind).toBe("integer");
    expect(BG_W * p.scale).toBeCloseTo(274.2857, 3);
    expect(p.label).toContain("DPR 2.625");
    expect(p.label).not.toContain("（整数倍）");
  });

  it("DPR4 的 360 宽屏：k=2 → 0.5× CSS = 2 物理px/源px（设备像素整数档 2×）", () => {
    const p = planPixelScale(BG_W, BG_H, 360, 225, "integer", 4);
    expect(p.scale).toBe(0.5);
    expect(p.deviceScale).toBe(2);
    expect(p.deviceKind).toBe("integer");
    expect(p.integerBasis).toBe("device");
    expect(p.label).toContain("设备像素整数档 2×");
    expect(p.label).toContain("2 物理像素/源像素");
    expect(p.label).toContain("DPR 4");
  });

  it("大盒子（1440×900）：DPR1 仍是 CSS 2×（旧标签不变）；DPR2 是 CSS 2× + 设备 4×", () => {
    const d1 = planPixelScale(BG_W, BG_H, 1440, 900, "integer");
    expect(d1.scale).toBe(2);
    expect(d1.kind).toBe("integer");
    expect(d1.integerBasis).toBe("css");
    expect(d1.deviceScale).toBe(2);
    expect(d1.label).toBe("2×（整数倍）");

    const d2 = planPixelScale(BG_W, BG_H, 1440, 900, "integer", 2);
    expect(d2.scale).toBe(2);
    expect(d2.kind).toBe("integer");
    expect(d2.integerBasis).toBe("css");
    expect(d2.deviceScale).toBe(4);
    expect(d2.label).toContain("2×（整数倍）");
    expect(d2.label).toContain("设备像素 4×");
    expect(d2.label).toContain("DPR 2");
  });

  it("contain / half 不受 dpr 影响：标签与旧行为一致", () => {
    const c = planPixelScale(BG_W, BG_H, 390, 243.75, "contain", 3);
    expect(c.scale).toBeCloseTo(390 / 720, 9);
    expect(c.label).toBe(fitScaleLabel(c.scale));
    expect(c.integerBasis).toBeNull();
    expect(c.available).toBe(true);

    const h = planPixelScale(BG_W, BG_H, 390, 243.75, "half", 3);
    expect(h.scale).toBe(0.5);
    expect(h.kind).toBe("half");
    expect(h.label).toBe("0.5×（精确半倍）");
    expect(h.deviceScale).toBeCloseTo(1.5, 9);
    // 1.5 物理px/源px 是半倍口径（非整数设备档）；half 模式不宣称整数，标签仍是「0.5×（精确半倍）」
    expect(h.deviceKind).toBe("half");
    expect(h.available).toBe(true);
  });

  it("非法 dpr（0 / 负数 / NaN / Infinity / undefined）归一到 1，不会算出假整数档", () => {
    for (const bad of [0, -2, Number.NaN, Number.POSITIVE_INFINITY, undefined]) {
      expect(normalizeDevicePixelRatio(bad)).toBe(1);
    }
    const p = planPixelScale(BG_W, BG_H, 390, 243.75, "integer", 0);
    expect(p.devicePixelRatio).toBe(1);
    expect(p.integerBasis).toBeNull();
    expect(p.available).toBe(false);
  });

  it("classifyPixelScale 口径不变：1 物理px 是 integer，0.5 CSS 是 half", () => {
    expect(classifyPixelScale(0.5)).toBe("half");
    expect(classifyPixelScale(1)).toBe("integer");
    expect(classifyPixelScale(1 / 3)).toBe("fractional");
  });
});

describe("MB110′ P1433 · 接线（CSS / viewport）", () => {
  it("CSS：integer 规则只挂 [data-pixel-fit-tier]，宽度用 --pixel-fit-css-w × --stage-inv", () => {
    expect(pixelfit).toContain('[data-pixel-fit-tier] #hud > .classic-v5-bg');
    const block = ruleBlock(
      pixelfit,
      '[data-pixel-fit-tier] #hud > .classic-v5-bg',
    );
    expect(block).toContain("width: calc(var(--pixel-fit-css-w) * var(--stage-inv, 1)) !important;");
    expect(block).toContain("inset: 0 auto auto 0 !important;");
    expect(block).toContain("height: auto !important;");
    expect(block).toContain("object-fit: contain !important;");
    expect(block).toContain("object-position: left top !important;");
    // 规则块里不写死 360px：宽度只由 tier 对应的 --pixel-fit-css-w 决定（DPR3 = 240px）
    expect(block).not.toContain("360px");
    // 旧 half 规则一字不动
    const halfBlock = ruleBlock(
      pixelfit,
      '[data-pixel-fit="half"] #hud > .classic-v5-bg',
    );
    expect(halfBlock).toContain("width: calc(360px * var(--stage-inv, 1)) !important;");
  });

  it("CSS：没有默认 / contain / half 规则会带 tier 属性（默认零变化）", () => {
    expect(pixelfit).not.toMatch(/data-pixel-fit-tier[^\n]*data-pixel-fit="(contain|half)"/);
    expect(pixelfit).not.toMatch(/data-pixel-fit-tier[^\n]*data-pixel-fit-tier/);
    // 除 integer 专用规则外，其余选择器都不含 data-pixel-fit-tier
    const selectors = pixelfit
      .split("\n")
      .filter((l) => l.includes("#hud > .classic-v5-bg") && l.includes("{"))
      .map((l) => l.trim());
    expect(selectors.length).toBe(2);
    expect(selectors.filter((s) => s.includes("data-pixel-fit-tier")).length).toBe(1);
    expect(selectors.find((s) => s.includes("data-pixel-fit-tier"))).not.toContain('data-pixel-fit="integer"');
  });

  it("viewport.ts：只在 integer 模式算档；写 tier / --pixel-fit-css-w / fallback / label", () => {
    expect(viewportTs).toContain('if (pixelFit !== "integer") return;');
    expect(viewportTs).toContain("planPixelScale(");
    expect(viewportTs).toContain("window.devicePixelRatio");
    expect(viewportTs).toContain("CLASSIC_BG_SRC_W * plan.scale");
    expect(viewportTs).toContain('root.dataset.pixelFitTier = plan.integerBasis;');
    expect(viewportTs).toContain('root.style.setProperty(\n        "--pixel-fit-css-w",');
    expect(viewportTs).toContain('root.dataset.pixelFitFallback = "1";');
    expect(viewportTs).toContain('delete root.dataset.pixelFitTier;');
    expect(viewportTs).toContain("root.dataset.pixelFitLabel = plan.label;");
    // 旧契约：parsePixelFitParam + 默认不写 data-pixel-fit
    expect(viewportTs).toContain("parsePixelFitParam(window.location.search)");
    expect(viewportTs).toContain('if (pixelFit !== "default") root.dataset.pixelFit = pixelFit;');
    // tier 计算必须在 lastKey 早退之前（DPR 变化也能同步）
    const tierAt = viewportTs.indexOf("applyPixelFitTier(info);");
    const keyAt = viewportTs.indexOf("if (key === lastKey) return;");
    expect(tierAt).toBeGreaterThan(0);
    expect(keyAt).toBeGreaterThan(tierAt);
  });

  it("classic-v5.css / mobile.css 未改默认像素规则（tier 规则只在本开关文件）", () => {
    const classic = read("../src/ui/classic-v5.css");
    expect(classic).not.toContain("pixel-fit-tier");
    expect(classic).not.toContain("--pixel-fit-css-w");
    // 默认背景仍是 width:100%; height:auto; object-fit:contain
    expect(classic).toMatch(/\.classic-v5-bg\s*\{[^}]*object-fit:\s*contain/s);
  });
});
