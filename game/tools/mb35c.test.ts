/*
  批 MB35c · W2（P1068 三态计数 + P1077 `beatOf` 跨天 gating + P1063 替身对三拍的反应）。

  这一组钉四件事：
    A 组 · 三态：`good / pass / flunk` 互斥、完备，三数之和 == 真下锅的锅数
         （30 天里 good 7 / pass 8 / flunk 15 —— P1068 的可对账数）。
    B 组 · 今天那一锅：`beatOf()` 只认 `atDay === state.day`；昨天做过今天没做，
         三拍那格必须是 0，且没做过的四维与改动前**逐值不变**（P1077）。
    C 组 · 存档：老两格 `{ good, miss }` 迁成三态（`miss` 与 `flunk` 同义），
         三态原样保留，脏值整格丢掉。
    D 组 · 替身的决策（P1063）：灶位吃紧时只做净和为正的那一手；四种手的净和
         是**表**，不是猜出来的。
*/
import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import {
  BEAT_VERDICTS,
  beatDeltas,
  beatMinutesPerBowl,
  beatVerdict,
  beatWorthDoing,
  emptyBeatStats,
  type BeatVerdict,
} from "../src/data/beat";
import { beatOf, judgeBeat, settleBeat, standinBeatPlan } from "../src/sim/beat";
import { stageMinutes } from "../src/sim/equipment";
import { createInitialState } from "../src/sim/state";
import { openForBusiness } from "../src/sim/setup";
import { deserialize, serialize } from "../src/sim/save";
import { scoreOf } from "../src/sim/dish";

const fresh = () => {
  const s = createInitialState("p-mb35c", 20261214);
  openForBusiness(s, "alley", "测试老友粉");
  return s;
};

/** 30 天 × `standinBeatPlan` 的四手轮换 —— 与探针 `mb35_probe.py` 的循环同一口径 */
const HANDS_30 = Array.from({ length: 30 }, (_, i) => i + 1);

describe("批 MB35c · A 组：三态计数（P1068）", () => {
  it("A1 30 天里 good 7 / pass 8 / flunk 15，三数之和 == 30（换了名字的同一组数）", () => {
    const stats = emptyBeatStats();
    for (const day of HANDS_30) {
      const beat = judgeBeat(standinBeatPlan(day), day);
      const v = beatVerdict(beat);
      stats[v] += 1;
    }
    expect(stats.good).toBe(7);
    expect(stats.pass).toBe(8);
    expect(stats.flunk).toBe(15);
    expect(stats.good + stats.pass + stats.flunk).toBe(30);
  });

  it("A2 三态是唯一判别口：每一锅只落一格，且三格互斥", () => {
    for (const day of HANDS_30) {
      const beat = judgeBeat(standinBeatPlan(day), day);
      const v = beatVerdict(beat);
      const hits = BEAT_VERDICTS.filter((k) => k === v);
      expect(hits).toHaveLength(1);
      if (v === "good") expect([beat.blanch, beat.stir, beat.boil]).toEqual([2, 2, 2]);
      if (v === "flunk") expect([beat.blanch, beat.stir, beat.boil]).toContain(0);
      if (v === "pass") expect([beat.blanch, beat.stir, beat.boil]).not.toContain(0);
    }
  });

  it("A3 空计数三键齐全且全 0（`Record<BeatVerdict, number>` 的运行时那一半）", () => {
    const empty = emptyBeatStats();
    expect(Object.keys(empty).sort()).toEqual([...BEAT_VERDICTS].sort());
    for (const k of BEAT_VERDICTS) expect(empty[k]).toBe(0);
    // 类型那一半：`Record<BeatVerdict, number>` 少写一格 `tsc` 就红（探针 c_ 用坏样本证明）
    expect(BEAT_VERDICTS).toEqual(["good", "pass", "flunk"]);
  });

  it("A4 `settleBeat` 落一锅只让那一格 +1（三数之和 == 下锅天数）", () => {
    let s = fresh();
    for (const day of HANDS_30) {
      s = settleBeat({ ...s, day }, standinBeatPlan(day)) as typeof s;
    }
    const st = s.beatStats ?? emptyBeatStats();
    expect(st.good + st.pass + st.flunk).toBe(30);
    expect(st.good).toBe(7);
    expect(st.pass).toBe(8);
    expect(st.flunk).toBe(15);
  });
});

describe("批 MB35c · B 组：`beatOf` 只认今天（P1077）", () => {
  it("B1 今天做过的锅 ⇒ `beatOf` 非空，耗时那格 +1 分钟/碗", () => {
    const s = fresh();
    const done = settleBeat({ ...s, day: 3 }, standinBeatPlan(0)) as typeof s;
    expect(done.beat?.atDay).toBe(3);
    const b = beatOf(done);
    expect(b).not.toBeNull();
    expect(b!.atDay).toBe(3);
    const m = stageMinutes(done);
    expect(m.beat).toBeCloseTo(beatMinutesPerBowl(), 10);
  });

  it("B2 昨天做过、今天没做 ⇒ `beatOf` 为 null，三拍那格 0，total 少 1 分钟/碗", () => {
    const s = fresh();
    const yesterday = settleBeat({ ...s, day: 3 }, standinBeatPlan(0)) as typeof s;
    const today = { ...yesterday, day: 4 };
    // 「最近一锅」的历史语义还在：`state.beat` 仍是第 3 天那锅
    expect(today.beat?.atDay).toBe(3);
    // 但「今天做过没有」是 null
    expect(beatOf(today)).toBeNull();
    const mToday = stageMinutes(today);
    const mYesterday = stageMinutes(yesterday);
    expect(mToday.beat).toBe(0);
    expect(mYesterday.total - mToday.total).toBeCloseTo(beatMinutesPerBowl(), 10);
  });

  it("B3 「今天做过没有」全仓只认 `beatOf`：源码里没有第二条路（7 个绕过点）", () => {
    const here = dirname(fileURLToPath(import.meta.url));
    const read = (p: string) => readFileSync(join(here, "..", p), "utf8");
    // ① 评分入口 / ② 耗时入口 / ③ 面板键 / ④ 面板结论行 / ⑤ 出锅提示 / ⑥ 日结单 / ⑦ 扣分入口
    // `beat.ts` 自己不在这张表里：`beatOf()` 当然要读 `state.beat`（它就是那个唯一判口）
    const files = [
      "src/sim/dish.ts",
      "src/sim/equipment.ts",
      "src/sim/score.ts",
      "src/ui/panels/beat.ts",
      "src/main.ts",
      "src/sim/state.ts",
    ];
    for (const f of files) {
      const src = read(f);
      expect(src, `${f} 还在直接读 state.beat 当「今天做过」`).not.toMatch(/state\.beat \?\? null/);
      expect(src, `${f} 还在直接读 s.beat 当「今天做过」`).not.toMatch(/[^a-zA-Z]s\.beat \?/);
    }
    // 唯一合法的读取口就是 `beatOf`，它自己当然读 `state.beat`
    const beatSrc = read("src/sim/beat.ts");
    expect(beatSrc).toMatch(/export function beatOf\(state: GameState\)/);
    expect(beatSrc).toMatch(/b && b\.atDay === state\.day \? b : null/);
    // 全文件只有 `beatOf` 那一处**取值**（注释里提到旧写法不算）：`const b = state.beat ?? null;`
    expect(beatSrc.match(/const b = state\.beat \?\? null;/g) ?? []).toHaveLength(1);
  });
});

describe("批 MB35c · C 组：存档迁移（老两格 → 三态）", () => {
  const roundtrip = (patch: (o: Record<string, unknown>) => void) => {
    const s = fresh();
    const o = JSON.parse(serialize(s)) as Record<string, unknown>;
    patch(o);
    return deserialize(JSON.stringify(o));
  };

  it("C1 老档 `{ good, miss }` ⇒ `{ good, pass, flunk }`，`miss` 并进 `flunk`", () => {
    const back = roundtrip((o) => {
      o.beatStats = { good: 2, miss: 3 };
    });
    expect(back?.beatStats).toEqual({ good: 2, pass: 0, flunk: 3 });
  });

  it("C2 三态原样保留；负值/非数按 0 收", () => {
    const back = roundtrip((o) => {
      o.beatStats = { good: 4, pass: 5, flunk: 6 };
    });
    expect(back?.beatStats).toEqual({ good: 4, pass: 5, flunk: 6 });
    const dirty = roundtrip((o) => {
      o.beatStats = { good: -1, pass: "x", flunk: 2 };
    });
    expect(dirty?.beatStats).toEqual({ good: 0, pass: 0, flunk: 2 });
  });
});

describe("批 MB35c · D 组：替身的决策（P1063 / P1073①）", () => {
  /** 四种手各自的净和（味 + 面子）—— 这是替身「做不做」的输入，不是猜的 */
  const GAIN: Record<number, { soup: number; charm: number; verdict: BeatVerdict }> = {};
  for (let k = 0; k < 4; k++) {
    const day = 4 + k; // day % 4 === k
    const beat = judgeBeat(standinBeatPlan(day), day);
    GAIN[k] = { ...beatDeltas(beat), verdict: beatVerdict(beat) };
  }

  it("D1 四种手的净和是表：全到位 +8 / 全及格 0 / 煸欠 −1 / 煸过+炒焦 −18", () => {
    // 表里的真相（不是猜的）：批 MB35c2（P1084）把「煸欠」的味道罚从 −3 拉到 −6，
    // 这一手（味 −6 + 面子 +5）净和由 **+2 变成 −1** —— 它现在**该**被跳过。
    // 改这一格的理由：`flunk` 档是给玩家的承诺（「这手砸了」），不能还净赚。
    // 净和仍不等于「档位好坏」：「全及格（盈亏平衡）」依旧由灶位决。
    expect(GAIN[0].soup + GAIN[0].charm).toBe(8);
    expect(GAIN[0].verdict).toBe("good");
    expect(GAIN[1].soup + GAIN[1].charm).toBe(0);
    expect(GAIN[1].verdict).toBe("pass");
    expect(GAIN[2].soup + GAIN[2].charm).toBe(-1);
    expect(GAIN[2].verdict).toBe("flunk");
    expect(GAIN[3].soup + GAIN[3].charm).toBe(-18);
    expect(GAIN[3].verdict).toBe("flunk");
  });

  it("D2 `beatWorthDoing`：负净和的永不跳做；零净和看灶位", () => {
    // 灶不紧：分钟不要钱，除负净和（煸欠 −1、煸过+炒焦 −18）以外都做
    expect(beatWorthDoing(false, GAIN[0])).toBe(true);
    expect(beatWorthDoing(false, GAIN[1])).toBe(true);
    expect(beatWorthDoing(false, GAIN[2])).toBe(false); // 改表后：煸欠净 −1，灶不紧也不做
    expect(beatWorthDoing(false, GAIN[3])).toBe(false);
    // 灶紧：只有全到位（+8）值得花灶位分钟；全及格（0）白占灶位 → 跳；两手负净和永远跳
    expect(beatWorthDoing(true, GAIN[0])).toBe(true);
    expect(beatWorthDoing(true, GAIN[1])).toBe(false);
    expect(beatWorthDoing(true, GAIN[2])).toBe(false);
    expect(beatWorthDoing(true, GAIN[3])).toBe(false);
  });
});

describe("批 MB35c · E 组：跨天不动四维（P1077 的硬判据）", () => {
  it("E1 昨天做过、今天没做 ⇒ 今天的分数 == 没做过三拍的人（逐值相同）", () => {
    const s = fresh();
    const yesterday = settleBeat({ ...s, day: 3 }, standinBeatPlan(2)) as typeof s; // 煸欠那手：扣分明显
    const today = { ...yesterday, day: 4 };
    const clean = { ...s, day: 4 };
    delete (clean as { beat?: unknown }).beat;
    const a = scoreOf(today);
    const b = scoreOf(clean);
    expect(a.total).toBe(b.total);
    expect(a.soup).toBe(b.soup);
    expect(a.charm).toBe(b.charm);
  });
});
