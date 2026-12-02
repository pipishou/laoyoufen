/**
 * 设置（批 G′）的纯函数部分 —— 不碰 DOM、不碰音频，便于单测。
 * 界面上的 `prefs.ts` 直接用这些。
 */
import type { Prefs } from "./prefs";
import { describe, expect, it } from "vitest";
import {
  defaultPrefs,
  nextVolume,
  normalizePrefs,
  prefValueWord,
  prefWords,
  prefsSummary,
  systemPrefersLessMotion,
  togglePref,
  VOLUME_GAIN,
  VOLUME_WORDS,
} from "./prefs";

describe("设置（批 G′，照开罗 text.txt 六项设置的本土化）", () => {
  it("默认值与开罗一致：音乐开、音效开、音量中、两个可访问性开关关（省电跟系统）", () => {
    const p = defaultPrefs();
    expect(p).toEqual({
      music: true,
      sfx: true,
      volume: "mid",
      contrast: false,
      bigText: false,
      lean: systemPrefersLessMotion(),
      whyOpen: false,
    });
    // node 里没有 matchMedia ⇒ 默认不省电；不能写死 false，要跟着实现走
    expect(typeof p.lean).toBe("boolean");
  });

  it("三档音量各有增益，且低 < 中 < 高、都不越 0–1", () => {
    expect(VOLUME_GAIN.low).toBeLessThan(VOLUME_GAIN.mid);
    expect(VOLUME_GAIN.mid).toBeLessThan(VOLUME_GAIN.high);
    for (const g of Object.values(VOLUME_GAIN)) {
      expect(g).toBeGreaterThan(0);
      expect(g).toBeLessThanOrEqual(1);
    }
    expect(VOLUME_WORDS.low).toBe("低");
  });

  it("坏值一律退回默认（手改过的 localStorage 不能把界面搞白）", () => {
    const base = defaultPrefs();
    expect(normalizePrefs(null)).toEqual(base);
    expect(normalizePrefs("nope")).toEqual(base);
    expect(normalizePrefs({ music: "yes", volume: "loud" })).toEqual(base);
    expect(normalizePrefs({ music: false, volume: "high", contrast: true })).toEqual({
      music: false,
      sfx: true,
      volume: "high",
      contrast: true,
      bigText: false,
      lean: base.lean,
      whyOpen: false,
    });
  });

  it("省电是开关：坏值退回默认，明写的 false 不会被默认值盖掉", () => {
    const base = defaultPrefs();
    expect(normalizePrefs({ lean: "yes" }).lean).toBe(base.lean);
    expect(normalizePrefs({ lean: false }).lean).toBe(false);
    expect(normalizePrefs({ lean: true }).lean).toBe(true);
  });

  it("每个 key 的字都能单独取：volume 走三档，其余是开/关（不再按行下标取）", () => {
    const p: Prefs = { ...defaultPrefs(), volume: "high", lean: true, music: false };
    expect(prefValueWord(p, "volume")).toBe("高");
    expect(prefValueWord(p, "music")).toBe("关");
    expect(prefValueWord(p, "lean")).toBe("开");
    expect(prefValueWord(p, "contrast")).toBe("关");
    // 六个 key 一一有字，没有 undefined
    for (const k of ["music", "sfx", "volume", "contrast", "bigText", "lean"] as const) {
      expect(typeof prefValueWord(p, k)).toBe("string");
      expect(prefValueWord(p, k).length).toBeGreaterThan(0);
    }
  });

  it("开关翻面不改别的字段", () => {
    const p = togglePref(defaultPrefs(), "sfx");
    expect(p.sfx).toBe(false);
    expect(p.music).toBe(true);
    expect(togglePref(p, "sfx").sfx).toBe(true);
    for (const k of ["music", "contrast", "bigText"] as const) {
      const on = defaultPrefs()[k];
      expect(togglePref(defaultPrefs(), k)[k]).toBe(!on);
    }
    // 省电也能翻面，且翻它不动别的字段
    const leanOff = togglePref({ ...defaultPrefs(), lean: true }, "lean");
    expect(leanOff.lean).toBe(false);
    expect(leanOff.music).toBe(true);
  });

  it("音量按低→中→高循环，反向也一样；不越界", () => {
    let p: Prefs = { ...defaultPrefs(), volume: "low" };
    p = nextVolume(p, 1);
    expect(p.volume).toBe("mid");
    p = nextVolume(p, 1);
    expect(p.volume).toBe("high");
    p = nextVolume(p, 1);
    expect(p.volume).toBe("low");
    expect(nextVolume({ ...defaultPrefs(), volume: "low" }, -1).volume).toBe("high");
    expect(nextVolume({ ...defaultPrefs(), volume: "high" }, -1).volume).toBe("mid");
  });

  it("说明文字六项齐全、中文、不带数字", () => {
    const words = prefWords(defaultPrefs());
    expect(words).toHaveLength(6);
    expect(words[0]).toBe("音乐 开");
    expect(words[2]).toBe("音量 中");
    expect(words[5]).toMatch(/^省电 (开|关)$/);
    const line = prefsSummary(defaultPrefs());
    expect(line).toContain("高对比");
    expect(line).toContain("省电");
    expect(line).not.toMatch(/[0-9]/);
  });
});
