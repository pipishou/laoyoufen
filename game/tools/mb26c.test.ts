/**
 * 批 MB26′（fork52 · 副窗2）：打烊单四件 —— P980 / P981 / P982 / P985 的单测。
 *
 *   P980 称呼翻译：界面上不许出现 `npc_*` / `fu_*` 这类 id，查不到就说「一位熟客」。
 *   P981 超额展开：收起态逐字不变（前 12 条 + 「还有 N 条」），点得开全量。
 *   P982 滚动暗示：底脚有一句「上面还有内容」，只在真能滚、且没滚到底时出现（读盘断言）。
 *   P985 局部日期反算收口：`dayNote.ts` 全文只剩 `dayParts` 一处反算，老输出逐字不变。
 *
 * 为什么放 `game/tools/`：`tsconfig` 的 `include` 只有 `src` 与 `vite.config.ts`，
 * `src` 里 import `node:fs` 会让 tsc 报 TS2591（批 MB5′ 踩过）。
 */
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

import { afterEach, describe, expect, it } from "vitest";

import {
  bookHintOf,
  dayNoteBookCount,
  dayNoteCanExpand,
  dayNoteMoreShown,
  dayNoteOf,
  setDayNoteMoreShown,
  toggleDayNoteMore,
} from "../src/ui/dayNote";
import { createInitialState, type DayRecord } from "../src/sim/state";

const HERE = dirname(fileURLToPath(import.meta.url));
const read = (rel: string) => readFileSync(join(HERE, "..", rel), "utf8").replace(/\r\n/g, "\n");
const DAYNOTE_SRC = read("src/ui/dayNote.ts");
const HUD_SRC = read("src/ui/hud.ts");
const HUD_CSS = read("src/ui/hud.css");

/** 与 `dayNote.test.ts` / `mb25c.test.ts` 同一条基线句：它不变，后面的断言才是「加」不是「改」 */
const plain = "今天站住了：一碗毛利约 ¥6.3，明天试试多卖几碗。";

function rec(over: Partial<DayRecord> = {}): DayRecord {
  return {
    month: 0,
    day: 1,
    revenue: 240,
    served: 40,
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

type Row = { day: number; who: string; fired?: boolean };
const rows = (...pairs: [number, string][]): Row[] => pairs.map(([day, who]) => ({ day, who }));
const wait = (book: Row[]) => ({ stoveCeil: 360, seatCeil: 33, seatGain: 6, demandBlocked: false, book });
const note = (r: DayRecord, book: Row[]) => dayNoteOf(r, 6.25, null, null, wait(book));
/** 13 条「后续 N」，day 从 1 起（全部是「还没到」的） */
const many = (n: number): [number, string][] => Array.from({ length: n }, (_, i) => [i + 1, `后续 ${i + 1}`]);

afterEach(() => {
  setDayNoteMoreShown(false);
});

describe("P980 · 称呼翻译（批 MB26′）", () => {
  it("约好的账里混进 id ⇒ 翻成称呼 / 兜底，界面上一个 id 都不留", () => {
    const line = note(rec(), rows([2, "npc_chen"], [3, "npc_nobody"]));
    expect(line).toContain("隔壁陈姨");
    expect(line).toContain("一位熟客");
    expect(line).not.toMatch(/[A-Za-z]+_[A-Za-z0-9_]+/);
  });

  it("人话原样通过：老句子一个字不动", () => {
    expect(note(rec(), rows([2, "夜市开档"]))).toBe(plain + " 约好的账：后天（1 月 3 日）· 夜市开档。");
  });

  it("过期那句点名也走称呼表", () => {
    const line = note(rec(), rows([-2, "npc_chen"], [-5, "npc_nobody"]));
    // 批 MB27′（解 P994）改了兜底那一条的写法：查不到名字时补一条「哪天」的线索。
    // 本断言钉的是 P980（点名走称呼表、不出现 id），所以跟着改成新串 —— 旧串是
    // 「…还没来：一位熟客、隔壁陈姨。」，现在多一个「（5 天前）」，其余逐字不变。
    expect(line).toBe(plain + " 有 2 件约好的事已经到期，还没来：一位熟客（5 天前）、隔壁陈姨。");
    expect(line).not.toMatch(/[A-Za-z]+_[A-Za-z0-9_]+/);
  });

  it("bookHintOf：只有 id、没有标题也没有 note ⇒ 查表，查不到给兜底（今天写的是「有人要来」）", () => {
    const s = createInitialState("mb26c", 1);
    s.events.queue.push({ day: 3, id: "npc_chen" }, { day: 4, id: "npc_nobody" }, { day: 5, id: "fu_night_crowd" });
    expect(bookHintOf(s)).toEqual([
      { day: 3, who: "隔壁陈姨" },
      { day: 4, who: "一位熟客" },
      { day: 5, who: "夜市开档" },
    ]);
  });

  it("bookHintOf：有 note 时 note 优先于 id（老断言逐字不变）", () => {
    const s = createInitialState("mb26c", 1);
    s.events.queue.push({ day: 4, id: "不存在的后续", note: "他说过几天来" });
    expect(bookHintOf(s)).toEqual([{ day: 4, who: "他说过几天来" }]);
  });
});

describe("P981 · 超额展开（批 MB26′）", () => {
  it("收起态逐字不变：13 条仍是前 12 条 + 「还有 1 条」", () => {
    const line = note(rec(), rows(...many(13)));
    expect(line).toContain("后续 12");
    expect(line).not.toContain("后续 13");
    expect(line).toContain("还有 1 条");
  });

  it("点开 ⇒ 全量写出来，「还有 N 条」不再出现", () => {
    expect(dayNoteMoreShown()).toBe(false);
    expect(toggleDayNoteMore()).toBe(true);
    expect(dayNoteMoreShown()).toBe(true);
    const line = note(rec(), rows(...many(13)));
    expect(line).toContain("后续 13");
    expect(line).not.toContain("还有");
    expect(toggleDayNoteMore()).toBe(false);
    expect(note(rec(), rows(...many(13)))).toContain("还有 1 条");
  });

  it("20 条也点得开全量", () => {
    toggleDayNoteMore();
    const line = note(rec(), rows(...many(20)));
    expect(line).toContain("后续 20");
    expect(line).not.toContain("还有");
  });

  it("setDayNoteMoreShown 直接设（换一天时收回去）", () => {
    setDayNoteMoreShown(true);
    expect(dayNoteMoreShown()).toBe(true);
    setDayNoteMoreShown(false);
    expect(dayNoteMoreShown()).toBe(false);
  });

  it("按钮上的数字从读数来：13 条给「看全部 13 条」，12 条以内根本不给按钮", () => {
    expect(dayNoteBookCount(rec(), rows(...many(13)))).toBe(13);
    expect(dayNoteCanExpand(rec(), rows(...many(13)))).toBe(true);
    expect(dayNoteBookCount(rec(), rows(...many(12)))).toBe(12);
    expect(dayNoteCanExpand(rec(), rows(...many(12)))).toBe(false);
    expect(dayNoteBookCount(rec(), [])).toBe(0);
    expect(dayNoteCanExpand(rec(), [])).toBe(false);
    expect(dayNoteBookCount(rec(), undefined)).toBe(0);
    expect(dayNoteCanExpand(rec(), undefined)).toBe(false);
  });

  it("条数口径与正文一致：过期的、已弹的不算进「约好的账」", () => {
    const book: Row[] = [...rows(...many(13)), { day: -3, who: "过期的一条" }, { day: 0, who: "今天这条", fired: true }];
    expect(dayNoteBookCount(rec(), book)).toBe(13);
  });

  it("hud 接了同一个开关：按钮、动作名、点击代理三处都在", () => {
    expect(HUD_SRC).toContain('data-act="daynotemore"');
    expect(HUD_SRC).toContain("toggleDayNoteMore()");
    expect(HUD_SRC).toContain("setDayNoteMoreShown(false)");
    expect(HUD_SRC).toContain("dayNoteBookCount(");
    expect(HUD_SRC).toContain("dayNoteCanExpand(");
  });
});

describe("P982 · 滚动暗示（批 MB26′）", () => {
  it("底脚有一句暗示，且只在真能滚、没滚到底时出现", () => {
    expect(HUD_SRC).toContain('<span class="dhint" data-day-morehint></span>');
    expect(HUD_SRC).toContain("scrollHeight - dayBodyEl.clientHeight - dayBodyEl.scrollTop");
    expect(HUD_SRC).toContain("上面还有内容");
    expect(HUD_SRC).toContain('dayBodyEl.addEventListener("scroll"');
  });

  it("暗示挂在 .daybody 的滚动上，底脚那条 .dhint:empty 不占行（不挡正文）", () => {
    expect(HUD_CSS).toContain(".dayfoot .dhint:empty");
    expect(HUD_CSS).toContain("overflow: auto");
  });
});

describe("P985 · 局部日期反算收口（批 MB26′）", () => {
  it("dayNote.ts 只从 calendar 取 dayIndex / dayParts，不再自己倒公式", () => {
    expect(DAYNOTE_SRC).toContain('import { dayIndex, dayParts } from "../sim/calendar";');
    expect(DAYNOTE_SRC).not.toContain("Math.floor(absDay / DAYS_PER_MONTH)");
    expect(DAYNOTE_SRC).not.toContain("(absDay % DAYS_PER_MONTH) + 1");
  });

  it("全文只剩 dateWords 这一处反算（代码里两处 dayParts 调用：今天与那条）", () => {
    // 注释里也写了 `dayParts(absDay)` 作对照，所以先把注释剥掉再数
    const code = DAYNOTE_SRC.replace(/\/\*[\s\S]*?\*\//g, "").replace(/^\s*\/\/.*$/gm, "").replace(/\s\/\/.*$/gm, "");
    expect(code.match(/dayParts\(/g)?.length ?? 0).toBe(2);
    expect(code.match(/function dateWords\(/g)?.length ?? 0).toBe(1);
    expect(code).not.toContain("DAYS_PER_MONTH");
    expect(code).not.toContain("MONTHS_PER_YEAR");
  });

  it("老输出逐字不变：同年 / 跨月 / 跨年三句", () => {
    expect(note(rec(), rows([2, "夜市开档"]))).toBe(plain + " 约好的账：后天（1 月 3 日）· 夜市开档。");
    expect(note(rec({ month: 1, day: 30 }), rows([61, "夜市开档"]))).toBe(plain + " 约好的账：后天（3 月 2 日）· 夜市开档。");
    expect(note(rec({ month: 11, day: 30 }), rows([364, "夜市开档"]))).toBe(plain + " 约好的账：5 天后（2 年 1 月 5 日）· 夜市开档。");
  });
});
