import { describe, expect, it } from "vitest";

import { PILL_LINE_BREAK, isPortrait, openPillText } from "./pillText";

describe("营业中胶囊文案（批 BW′ 解 P613；批 MB4′ 改，解 M04）", () => {
  it("宽屏一行写全：状态 · 钟面（还剩 N 分）", () => {
    expect(openPillText("06:12", 118, false)).toBe("● 营业中 · 06:12（还剩 118 分）");
  });

  it("竖屏两行：第一行状态，第二行倒计时（真机试玩 M04：只看得到钟面，看不到还剩几分）", () => {
    const t = openPillText("06:12", 118, true);
    const lines = t.split(PILL_LINE_BREAK);
    expect(lines).toHaveLength(2);
    expect(lines[0]).toBe("● 营业中");
    expect(lines[1]).toBe("还剩 118 分");
  });

  it("竖屏不再抄钟面 —— 日期栏本来就显示着，同一个时间不写两处", () => {
    const t = openPillText("06:12", 118, true);
    expect(t).not.toContain("06:12");
    expect(t).toContain("118");
  });

  it("竖屏只省钟面，不省倒计时（两个分支都带「还剩 N 分」）", () => {
    for (const left of [1, 9, 47, 118, 120]) {
      expect(openPillText("06:00", left, true)).toContain(`还剩 ${left} 分`);
      expect(openPillText("06:00", left, false)).toContain(`还剩 ${left} 分`);
    }
  });

  it("竖屏每一行都塞得进 218 舞台像素（实测：单行带倒计时要 303，两行各 ≤ 218）", () => {
    // 舞台像素 ÷ (14 真实像素 × 1.477 舞台像素/字) ≈ 10.8 字；中文全角按 1 字算。
    // 无论倒计时是一位、两位还是三位，每行都不许超过 11 字。
    for (const left of [1, 9, 47, 118, 120]) {
      for (const line of openPillText("06:00", left, true).split(PILL_LINE_BREAK)) {
        expect(line.length).toBeLessThanOrEqual(11);
      }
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
