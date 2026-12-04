/**
 * 设置（批 G′）的纯函数部分 —— 不碰 DOM、不碰音频，便于单测。
 * 界面上的 `prefs.ts` 直接用这些。
 */
import type { Prefs } from "./prefs";
import { describe, expect, it } from "vitest";
import {
  cycleLean,
  defaultPrefs,
  effectiveLean,
  LEAN_ORDER,
  LEAN_LABELS,
  leanNote,
  leanWord,
  nextVolume,
  normalizePrefs,
  prefAnnounce,
  prefValueWord,
  prefWords,
  prefsSummary,
  systemPrefersLessMotion,
  togglePref,
  VOLUME_GAIN,
  VOLUME_WORDS,
} from "./prefs";

describe("设置（批 G′，照开罗 text.txt 六项设置的本土化）", () => {
  it("默认值与开罗一致：音乐开、音效开、音量中、两个可访问性开关关（省电默认跟系统）", () => {
    const p = defaultPrefs();
    expect(p).toEqual({
      music: true,
      sfx: true,
      volume: "mid",
      contrast: false,
      bigText: false,
      lean: "auto",
      whyOpen: false,
    });
    // 批 HB′：默认是「跟系统」这个意图，不是把系统的值抄进来 —— 抄进来就分不清是谁的意思了
    expect(p.lean).toBe("auto");
    expect(systemPrefersLessMotion()).toBe(false); // node 里没有 matchMedia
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

  it("省电是三态：坏值退回「跟系统」，三档原样收下（批 HB′，解 P652）", () => {
    const base = defaultPrefs();
    expect(normalizePrefs({ lean: "yes" }).lean).toBe(base.lean);
    expect(normalizePrefs({ lean: "auto" }).lean).toBe("auto");
    expect(normalizePrefs({ lean: "on" }).lean).toBe("on");
    expect(normalizePrefs({ lean: "off" }).lean).toBe("off");
  });

  it("老档的布尔 lean 迁成 on/off，不判废（localStorage 键名仍是 laoyou.prefs.v1）", () => {
    expect(normalizePrefs({ lean: true }).lean).toBe("on");
    expect(normalizePrefs({ lean: false }).lean).toBe("off");
    // 真布尔才迁；字符串 "true" 是坏值，退回跟系统
    expect(normalizePrefs({ lean: "true" }).lean).toBe("auto");
    // 迁完别的字段不受影响
    const legacy = normalizePrefs({ lean: false, volume: "high", music: false });
    expect(legacy).toEqual({
      music: false,
      sfx: true,
      volume: "high",
      contrast: false,
      bigText: false,
      lean: "off",
      whyOpen: false,
    });
  });

  it("三态决定这一局到底关不关动画：显式开关压过系统，auto 才问系统", () => {
    const base = defaultPrefs();
    // 系统要求少动效时
    expect(effectiveLean({ ...base, lean: "auto" }, true)).toBe(true);
    expect(effectiveLean({ ...base, lean: "on" }, true)).toBe(true);
    expect(effectiveLean({ ...base, lean: "off" }, true)).toBe(false);
    // 系统没要求时
    expect(effectiveLean({ ...base, lean: "auto" }, false)).toBe(false);
    expect(effectiveLean({ ...base, lean: "on" }, false)).toBe(true);
    expect(effectiveLean({ ...base, lean: "off" }, false)).toBe(false);
  });

  it("点一下走一格：跟系统 → 开 → 关 → 跟系统", () => {
    expect(LEAN_ORDER).toEqual(["auto", "on", "off"]);
    expect(cycleLean("auto")).toBe("on");
    expect(cycleLean("on")).toBe("off");
    expect(cycleLean("off")).toBe("auto");
    let p = defaultPrefs();
    for (let i = 0; i < 3; i++) p = togglePref(p, "lean");
    expect(p.lean).toBe("auto");
    expect(togglePref(defaultPrefs(), "lean").lean).toBe("on");
  });

  it("省电那一行的字把「系统现在是什么」说出来", () => {
    expect(leanWord("on", false)).toBe("开");
    expect(leanWord("off", true)).toBe("关");
    expect(leanWord("auto", true)).toBe("跟系统（现在：开）");
    expect(leanWord("auto", false)).toBe("跟系统（现在：关）");
  });

  it("省电的解释句说清边界：auto 会跟着系统变，显式选过就不再跟（批 KB′，解 P661）", () => {
    const base = defaultPrefs();
    // auto：必须讲到「会跟着变」，且把系统现在是什么写出来
    const autoOn = leanNote({ ...base, lean: "auto" }, true);
    const autoOff = leanNote({ ...base, lean: "auto" }, false);
    for (const line of [autoOn, autoOff]) {
      expect(line).toContain("跟着变");
      expect(line).toContain("不再跟系统");
      expect(line).toContain("省电");
    }
    expect(autoOn).toContain("系统现在是「开」");
    expect(autoOff).toContain("系统现在是「关」");
    // 两句话必须不一样 —— 否则「现在」那半是死的（kb_probe 的判别力靠这个）
    expect(autoOn).not.toBe(autoOff);
    // 显式 on / off：不再跟系统，所以不许再说「会跟着变」
    const fixedOn = leanNote({ ...base, lean: "on" }, true);
    const fixedOff = leanNote({ ...base, lean: "off" }, false);
    expect(fixedOn).toContain("固定成「开」");
    expect(fixedOff).toContain("固定成「关」");
    for (const line of [fixedOn, fixedOff]) {
      expect(line).toContain("不再跟系统");
      expect(line).not.toContain("跟着变");
    }
    // 默认参数问系统（node 里没有 matchMedia ⇒ 假）
    expect(leanNote({ ...base, lean: "auto" })).toContain("系统现在是「关」");
  });

  it("三态词表只有一处权威：按钮上的字与解释句同源（批 LB′，解 P689）", () => {
    expect(LEAN_LABELS).toEqual({ auto: "跟系统", on: "开", off: "关" });
    // 按钮字 = 词表；auto 只是在后面补「现在：X」
    expect(leanWord("on", false)).toBe(LEAN_LABELS.on);
    expect(leanWord("off", true)).toBe(LEAN_LABELS.off);
    expect(leanWord("auto", true)).toBe(`${LEAN_LABELS.auto}（现在：${LEAN_LABELS.on}）`);
    // 解释句里的每个词都出自同一份词表 —— 谁改一处，两句会同时变，不会自相矛盾
    const base = defaultPrefs();
    const auto = leanNote({ ...base, lean: "auto" }, false);
    expect(auto).toContain(`现在${LEAN_LABELS.auto}走`);
    expect(auto).toContain(`点一下选「${LEAN_LABELS.on}」或「${LEAN_LABELS.off}」`);
    expect(auto).toContain(`不再${LEAN_LABELS.auto}`);
    for (const lean of ["on", "off"] as const) {
      const line = leanNote({ ...base, lean }, false);
      expect(line).toContain(`固定成「${LEAN_LABELS[lean]}」`);
      expect(line).toContain(`不再${LEAN_LABELS.auto}`);
    }
  });

  it("每个 key 的字都能单独取：volume 走三档，省电走三态，其余是开/关（不再按行下标取）", () => {
    const p: Prefs = { ...defaultPrefs(), volume: "high", lean: "on", music: false };
    expect(prefValueWord(p, "volume")).toBe("高");
    expect(prefValueWord(p, "music")).toBe("关");
    expect(prefValueWord(p, "lean")).toBe("开");
    expect(prefValueWord({ ...p, lean: "off" }, "lean")).toBe("关");
    expect(prefValueWord({ ...p, lean: "auto" }, "lean")).toMatch(/^跟系统（现在：(开|关)）$/);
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
    // 省电走三态（不是翻面），且走一格不动别的字段
    const leanOn = togglePref({ ...defaultPrefs(), lean: "auto" }, "lean");
    expect(leanOn.lean).toBe("on");
    expect(leanOn.music).toBe(true);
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
    expect(words[5]).toMatch(/^省电 (开|关|跟系统（现在：(开|关)）)$/);
    const line = prefsSummary(defaultPrefs());
    expect(line).toContain("高对比");
    expect(line).toContain("省电");
    expect(line).not.toMatch(/[0-9]/);
  });

  // 批 MB′（解 P701）：两句都得是「长文案」，否则 667×375 上那个 164.1 宽关闭按钮
  // 从来没被真正压过 —— 上一批量到的是 43 字的短句，等于没测。
  it("省电的解释句两态都在 60 字以上（长文案的底）", () => {
    const base = defaultPrefs();
    for (const lean of ["auto", "on", "off"] as const) {
      const line = leanNote({ ...base, lean }, false);
      expect(line.length).toBeGreaterThanOrEqual(60);
      // 长归长，还得是给玩家看的话：不许漏进开发术语
      expect(line).not.toMatch(/prefers|动效|无障碍|WCAG|aria/i);
    }
  });

  // 批 MB′（解 P702）：读屏播报那一句的拼法。纯函数，浏览器里由 `commitPrefs` 调用。
  it("播报句只拼「名字：值」，缺一半就不念", () => {
    expect(prefAnnounce("音乐", "关")).toBe("音乐：关");
    expect(prefAnnounce("  音量 ", " 中 ")).toBe("音量：中");
    expect(prefAnnounce("", "中")).toBe("");
    expect(prefAnnounce("音乐", "   ")).toBe("");
  });
});
