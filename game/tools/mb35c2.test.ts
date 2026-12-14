/*
  批 MB35c 二批（P1084）· W2：把「煸干水分」欠火的汤罚从 −3 拉到 −6，
  让「一拍砸（煸欠）+ 两拍好（炒好、汤好）」这一手的边际净和由 +2 掉到 −1，
  于是灶紧时替身会跳过它，`b2_flunk_is_never_profitable` 的期望集可以从 [2] 打成 []。

  这一组钉三件事（任务书 §六，逐手枚举 30 锅 × 三拍）：
    A 组 · 判据成立：所有 `flunk` 手净和 < 0（改前有 8 手违例，全是 k=2）
    B 组 · 没误伤：所有 `good` 手净和 > 0（k=0 仍是 +8）
    C 组 · 没顺手改：`pass` 的 8 手仍是净和 0（灶不紧做、灶紧跳），且表里只有 blanch.missLow 变了

  诚实标注（任务书 §一 要求「写清能证明设计对，还是只证明实现符合设计」）：
    - A/B/C 三条**只证明实现符合设计** —— 它们验的是「表改了之后净和符号对不对」。
    - 「老板真会因此少煸一次」这件事，这三条**证不了**；只有四种子（替身行为变）与试玩能证。
*/
import { describe, expect, it } from "vitest";
import {
  BEATS,
  BEAT_MINUTES,
  beatDeltas,
  beatScoreOf,
  beatVerdict,
  beatWorthDoing,
  emptyBeatStats,
  type BeatId,
} from "../src/data/beat";
import { judgeBeat, standinBeatPlan } from "../src/sim/beat";

/** 30 天 × `standinBeatPlan` 的四手轮换 —— 与 `tools/gate/mb35c_probe.py` 的 FACTS_JS 同一口径 */
const DAYS_30 = Array.from({ length: 30 }, (_, i) => i + 1);

type Hand = {
  day: number;
  k: number;
  verdict: string;
  soup: number;
  charm: number;
  net: number;
};

const HANDS: Hand[] = DAYS_30.map((day) => {
  const beat = judgeBeat(standinBeatPlan(day), day);
  const gift = beatDeltas(beat);
  return {
    day,
    k: day % 4,
    verdict: beatVerdict(beat),
    soup: gift.soup,
    charm: gift.charm,
    net: gift.soup + gift.charm,
  };
});

describe("批 MB35c2 · A 组：flunk 手净和必须 < 0（P1084 的判据本体）", () => {
  it("A1 30 锅 × 三拍里，没有一手「判 flunk 却还净赚」", () => {
    const bad = HANDS.filter((h) => h.verdict === "flunk" && h.net >= 0);
    expect(bad.map((h) => `d${h.day}(k${h.k}) net=${h.net}`)).toEqual([]);
  });

  it("A2 改前唯一的违例（k=2 煸欠）现在净和 = −1，且它确实判 flunk", () => {
    const k2 = HANDS.filter((h) => h.k === 2);
    expect(k2).toHaveLength(8);
    for (const h of k2) {
      expect(h.verdict).toBe("flunk");
      expect(h.soup).toBe(-6); // 煸欠：−6
      expect(h.charm).toBe(+5); // 煸欠 −1 + 炒好 +5 + 汤好 +1 ⇒ 逐拍见 A3
      expect(h.net).toBe(-1);
    }
  });

  it("A3 k=2 这一手的逐拍来账：煸欠(−6,−1) + 炒好(0,+5) + 汤好(0,+1) = (−6, +5)", () => {
    const beat = judgeBeat(standinBeatPlan(2), 2);
    const gift = beatDeltas(beat);
    expect(beat.blanch).toBe(0); // 48% < lo 60 ⇒ missLow
    expect(beat.stir).toBe(2); // 5.4s 在核心窗
    expect(beat.boil).toBe(2); // 88℃ 在核心窗
    expect(gift.soup).toBe(-6);
    expect(gift.charm).toBe(-1 + 5 + 1);
    expect(gift.soup + gift.charm).toBe(-1);
  });

  it("A4 灶紧时 15 手 flunk 全被跳掉（改前 k=2 那 8 手会被做）", () => {
    const flunk = HANDS.filter((h) => h.verdict === "flunk");
    expect(flunk).toHaveLength(15);
    for (const h of flunk) {
      expect(beatWorthDoing(true, { soup: h.soup, charm: h.charm })).toBe(false);
    }
    // 灶不紧时仍然只做净和 > 0 的：k=2 净和 −1 ⇒ 不做；k=3 净和 −18 ⇒ 不做
    const k2 = HANDS.find((h) => h.k === 2)!;
    expect(beatWorthDoing(false, { soup: k2.soup, charm: k2.charm })).toBe(false);
  });
});

describe("批 MB35c2 · B 组：good 手不许被误伤", () => {
  it("B1 所有 good 手净和 > 0，k=0 仍是 +8", () => {
    const good = HANDS.filter((h) => h.verdict === "good");
    expect(good).toHaveLength(7);
    for (const h of good) {
      expect(h.net).toBeGreaterThan(0);
      expect(h.net).toBe(+8);
      expect(h.k).toBe(0);
    }
  });

  it("B2 三态计数仍是 good 7 / pass 8 / flunk 15（和 = 30，不许被这次改表带偏）", () => {
    const stats = emptyBeatStats();
    for (const h of HANDS) stats[h.verdict] += 1;
    expect(stats.good).toBe(7);
    expect(stats.pass).toBe(8);
    expect(stats.flunk).toBe(15);
    expect(stats.good + stats.pass + stats.flunk).toBe(30);
  });
});

describe("批 MB35c2 · C 组：pass 的行为不动，且只有一格改了", () => {
  it("C1 pass 的 8 手仍是净和 0：灶不紧做、灶紧跳", () => {
    const pass = HANDS.filter((h) => h.verdict === "pass");
    expect(pass).toHaveLength(8);
    for (const h of pass) {
      expect(h.net).toBe(0);
      expect(beatWorthDoing(false, { soup: h.soup, charm: h.charm })).toBe(true);
      expect(beatWorthDoing(true, { soup: h.soup, charm: h.charm })).toBe(false);
    }
  });

  it("C2 表里只有 blanch.missLow.soup 是 −6；其余七格逐格钉死", () => {
    const cfg = (id: BeatId) => BEATS.find((b) => b.id === id)!;
    expect(cfg("blanch").missLow).toEqual({ soup: -6, charm: -1 });
    expect(cfg("blanch").missHigh).toEqual({ soup: -6, charm: -4 });
    expect(cfg("blanch").pass).toEqual({ soup: -1, charm: 0 });
    expect(cfg("blanch").good).toEqual({ soup: 0, charm: 2 });

    // 另外两拍一个字节都没动（改它们会牵到玩家手感，属别的批）
    expect(cfg("stir").missLow).toEqual({ soup: -1, charm: -3 });
    expect(cfg("stir").missHigh).toEqual({ soup: -3, charm: -6 });
    expect(cfg("stir").pass).toEqual({ soup: 0, charm: 2 });
    expect(cfg("stir").good).toEqual({ soup: 0, charm: 5 });
    expect(cfg("boil").missLow).toEqual({ soup: -3, charm: 0 });
    expect(cfg("boil").missHigh).toEqual({ soup: -2, charm: -2 });
    expect(cfg("boil").pass).toEqual({ soup: -1, charm: 0 });
    expect(cfg("boil").good).toEqual({ soup: 0, charm: 1 });
  });

  it("C3 「煸欠」这一档单独看仍是负净和，且比「过火」轻（−6 vs 煸过火 −10）", () => {
    const low = beatScoreOf("blanch", 0, 1); // 欠火（side 1 = missLow）
    const high = beatScoreOf("blanch", 0, 2); // 过火（side 2 = missHigh）
    expect(low.soup).toBe(-6);
    expect(high.soup).toBe(-6);
    expect(low.charm).toBe(-1);
    expect(high.charm).toBe(-4);
    // 欠火在味上不再比过火轻，但在面子上仍轻 —— 记录这个事实，供二批权重再调时对照
    expect(low.soup + low.charm).toBeGreaterThan(high.soup + high.charm);
  });

  it("C4 三拍一轮仍是 6 分钟 / 6 碗（改表不许动节奏）", () => {
    expect(BEAT_MINUTES).toBe(6);
  });
});
