import { describe, expect, it } from "vitest";

import { isPortrait, openPillText } from "./pillText";

describe("营业中胶囊文案（批 BW′，解 P613）", () => {
  it("宽屏保留「还剩 N 分」", () => {
    expect(openPillText("06:12", 118, false)).toBe("● 营业中 · 06:12（还剩 118 分）");
  });

  it("竖屏省掉「还剩 N 分」，因为现炒面板与热潮抽屉里都有", () => {
    const t = openPillText("06:12", 118, true);
    expect(t).toBe("● 营业中 06:12");
    expect(t).not.toContain("还剩");
  });

  it("竖屏文案短到能塞进 224 舞台像素：按 14 真实像素 <= 11 个字符宽", () => {
    // 224 舞台像素 ÷ (14 × 1.477 舞台像素/字) ≈ 10.8 字；中文全角按 1 字算
    expect(openPillText("06:12", 118, true).length).toBeLessThanOrEqual(11);
  });

  it("两个分支只在结尾不同 —— 钟面本身不许跟着变", () => {
    for (const clock of ["06:00", "09:45", "13:59"]) {
      expect(openPillText(clock, 1, true)).toContain(clock);
      expect(openPillText(clock, 1, false)).toContain(clock);
    }
  });
});

describe("竖屏判定读 <html data-stage>（唯一判据）", () => {
  const el = (stage?: string): { dataset: { stage?: string } } => ({
    dataset: stage === undefined ? {} : { stage },
  });

  it("portrait → true", () => {
    expect(isPortrait(el("portrait"))).toBe(true);
  });

  it("landscape → false", () => {
    expect(isPortrait(el("landscape"))).toBe(false);
  });

  it("没有这个属性（建店屏之前）→ false，不抛异常", () => {
    expect(isPortrait(el())).toBe(false);
  });
});
