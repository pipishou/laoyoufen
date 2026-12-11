/**
 * 批 MB27′ 单测：P991（句中 id 不翻）+ P994（兜底要给线索）。
 *
 * 为什么单独建一支而不是塞进 `people.test.ts` / `dayNote.test.ts`：
 * 那两支钉的是「已有输出逐字不变」，本批要钉的是**新路径**（句子里的 id、
 * 兜底那一行的线索），混进去会让「老句子一个字都没动」这条判据看不清。
 *
 * 判据（探针同名项）：
 *   P991：`personWords` 对夹着 id 的句子也要翻；查不到整段退回兜底；幂等；输出不含 `_[a-z]`。
 *   P994：兜底出现时，同一行里必须能看到「哪天」（过期句补「N 天前」，将来句本来就带日期）。
 */
import { describe, expect, it } from "vitest";
import type { DayRecord } from "../src/sim/state";
import { PERSON_FALLBACK, personWords } from "../src/data/people";
import { dayNoteOf } from "../src/ui/dayNote";

/** 下划线 id 形状（判据原话：打烊单任意输出里不出现 `_[a-z]` 形状的 id） */
const ID_LEAK = /[A-Za-z][A-Za-z0-9]*_[A-Za-z0-9_]+/;

function rec(over: Partial<DayRecord> = {}): DayRecord {
  return {
    month: 0,
    day: 1,
    revenue: 240,
    served: 20,
    lost: 10,
    lostQueue: 6,
    lostPrice: 2,
    lostWait: 2,
    avgSat: 60,
    price: 12,
    taste: 70,
    cash: 1200,
    ...over,
  };
}

/** DayWaitHint 的必填四格照旧，只换 book（hud 传的就是这个对象） */
const wait = (book: { day: number; who: string; fired?: boolean }[]) => ({
  stoveCeil: 360,
  seatCeil: 33,
  seatGain: 6,
  demandBlocked: false,
  book,
});

describe("P991 · personWords 也要翻「句子里夹着的 id」", () => {
  it("整串是 id：老口径一个字不动", () => {
    expect(personWords("npc_chen")).toBe("隔壁陈姨");
    expect(personWords("fu_night_crowd")).toBe(PERSON_FALLBACK);
  });

  it("句中 id（表里有）⇒ 就地翻成人话，句子其余部分不动", () => {
    expect(personWords("夜市开档（npc_chen）")).toBe("夜市开档（隔壁陈姨）");
    expect(personWords("npc_chen 说要来")).toBe("隔壁陈姨 说要来");
  });

  it("句中 id（表里没有）⇒ 整段退回兜底，绝不印下划线", () => {
    const out = personWords("夜市开档（fu_night_crowd）");
    expect(out).toBe(PERSON_FALLBACK);
    expect(out).not.toMatch(ID_LEAK);
  });

  it("幂等：洗过的句子再洗一次不变（含兜底那一支）", () => {
    for (const raw of ["夜市开档（npc_chen）", "夜市开档（fu_night_crowd）", PERSON_FALLBACK, "夜市开档"]) {
      const once = personWords(raw);
      expect(personWords(once)).toBe(once);
    }
  });

  it("不带下划线的纯单词仍是人话（`VIP` / `Boss` 不误伤）", () => {
    expect(personWords("VIP 来了")).toBe("VIP 来了");
    expect(personWords("Boss 请客")).toBe("Boss 请客");
  });

  it("任何输入 ⇒ 输出里都没有 `_[a-z]`（这条守的是「以后别漏」）", () => {
    for (const raw of ["npc_chen", "夜市开档（npc_chen）", "（fu_night_crowd）", "a_b 与 c_d", "", "  "]) {
      expect(personWords(raw)).not.toMatch(ID_LEAK);
    }
  });
});

describe("P994 · 兜底「一位熟客」要带线索", () => {
  it("过期点名：兜底那条补「N 天前」", () => {
    const line = dayNoteOf(rec(), 6.25, null, null, wait([
      { day: -3, who: "fu_unknown_thing" },
      { day: 0, who: "夜市开档" },
    ]));
    expect(line).toContain("有 2 件约好的事已经到期，还没来");
    expect(line).toContain(`${PERSON_FALLBACK}（3 天前）`);
    expect(line).not.toMatch(ID_LEAK);
  });

  it("过期点名：1 天前 / 2 天前说「昨天」「前天」", () => {
    expect(dayNoteOf(rec(), 6.25, null, null, wait([
      { day: -1, who: "fu_x_one" },
      { day: 0, who: "夜市开档" },
    ]))).toContain(`${PERSON_FALLBACK}（昨天）`);
    expect(dayNoteOf(rec(), 6.25, null, null, wait([
      { day: -2, who: "fu_x_two" },
      { day: 0, who: "夜市开档" },
    ]))).toContain(`${PERSON_FALLBACK}（前天）`);
  });

  it("将来的条目：兜底也带着日期（哪天本来就写在行里）", () => {
    const line = dayNoteOf(rec(), 6.25, null, null, wait([{ day: 2, who: "fu_unknown_future" }]));
    expect(line).toContain("约好的账：后天（1 月 3 日）·");
    expect(line).toContain(PERSON_FALLBACK);
    expect(line).not.toMatch(ID_LEAK);
  });

  it("恰好 1 条过期：老句逐字不变（不点名、不加线索）", () => {
    expect(dayNoteOf(rec(), 6.25, null, null, wait([{ day: -1, who: "fu_unknown_one" }]))).toContain(
      "有 1 件约好的事已经到期，还没来。",
    );
  });

  it("整份打烊单：兜底出现时同一行里必定有日期或「天前」", () => {
    const line = dayNoteOf(rec(), 6.25, null, null, wait([
      { day: -2, who: "fu_unknown_a" },
      { day: 0, who: "夜市开档" },
      { day: 2, who: "fu_unknown_b" },
    ]));
    for (const seg of line.split("、")) {
      if (!seg.includes(PERSON_FALLBACK)) continue;
      const hasClue = /天前|昨天|前天|天后|月 \d+ 日/.test(seg) || /月 \d+ 日/.test(line);
      expect(hasClue).toBe(true);
    }
    expect(line).not.toMatch(ID_LEAK);
  });
});
