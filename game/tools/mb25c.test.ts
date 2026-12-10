/**
 * 批 MB25′（fork52 · 副窗2）：打烊单把账说全 —— P969 / P970 / P971 的单测。
 *
 * 三条缺口各钉一处：
 *   P969 到期那句从「只报条数」改成「点名」：≥2 条才点名、只点前两条，多的写「等 N 件」；
 *        恰好 1 条保持老句逐字不变（老测试与验收口径都钉着）。
 *   P970 绝对日期**跨年**才写年份（年序号 + 1，与抬头「第 N 年」同源），同年逐字不变。
 *   P971 `.daybox` 要真是纵向 flex + 封顶，`.daybody` 才真的滚得起来（读盘断言）。
 *
 * 为什么放 `game/tools/`：`tsconfig` 的 `include` 只有 `src` 与 `vite.config.ts`，
 * `src` 里 import `node:fs` 会让 tsc 报 TS2591（批 MB5′ 踩过）。
 */
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

import { describe, expect, it } from "vitest";

import { dayNoteOf } from "../src/ui/dayNote";
import type { DayRecord } from "../src/sim/state";

const HERE = dirname(fileURLToPath(import.meta.url));
/** hud.css 是 CRLF；断言里写的是 `\n`，读进来先归一化（批 MB8′ 踩过一次） */
const HUD_CSS = readFileSync(join(HERE, "..", "src", "ui", "hud.css"), "utf8").replace(/\r\n/g, "\n");

/** 与 `dayNote.test.ts` 同一条基线句：它不变，后面的断言才是「加」不是「改」 */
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

/** DayWaitHint 的必填四格照旧，只换 book（hud 传的就是这个对象） */
const wait = (book: Row[]) => ({ stoveCeil: 360, seatCeil: 33, seatGain: 6, demandBlocked: false, book });

const note = (r: DayRecord, book: Row[]) => dayNoteOf(r, 6.25, null, null, wait(book));

describe("P969 · 到期那句从「只报条数」改成「点名」（批 MB25′）", () => {
  it("三条过期：点前两条 + 「等 1 件」，条数那句一个字没改", () => {
    const line = note(rec(), rows([0, "夜市开档"], [-2, "稿子发出来了"], [-5, "老同学又来了"]));
    expect(line).toBe(plain + " 有 3 件约好的事已经到期，还没来：老同学又来了、稿子发出来了，等 1 件。");
  });

  it("两条过期：两条都点名，不写「等」", () => {
    const line = note(rec(), rows([0, "夜市开档"], [-2, "稿子发出来了"]));
    expect(line).toBe(plain + " 有 2 件约好的事已经到期，还没来：稿子发出来了、夜市开档。");
    expect(line).not.toContain("等");
  });

  it("五条过期：只点两条 + 「等 3 件」（不把一整屏塞满）", () => {
    const line = note(rec(), rows([-1, "甲"], [-2, "乙"], [-3, "丙"], [-4, "丁"], [-5, "戊"]));
    expect(line).toBe(plain + " 有 5 件约好的事已经到期，还没来：戊、丁，等 3 件。");
    expect(line).not.toContain("丙");
  });

  it("恰好一条：老句逐字不变，不点名、不写「等」", () => {
    const line = note(rec(), rows([0, "夜市开档"]));
    expect(line).toBe(plain + " 有 1 件约好的事已经到期，还没来。");
    expect(line).not.toContain("夜市开档");
    expect(line).not.toContain("等");
  });

  it("已弹成当前事件的那条（fired）既不数也不点名", () => {
    const book: Row[] = [
      { day: 0, who: "夜市开档", fired: true },
      { day: -2, who: "稿子发出来了" },
      { day: -5, who: "老同学又来了" },
    ];
    const line = note(rec(), book);
    expect(line).toBe(plain + " 有 2 件约好的事已经到期，还没来：老同学又来了、稿子发出来了。");
    expect(line).not.toContain("夜市开档");
  });

  it("与「约好的账」并存：将来的照常列，过期的点名在后", () => {
    const line = note(rec(), rows([4, "香料账来了"], [0, "夜市开档"], [-2, "稿子发出来了"]));
    expect(line).toBe(
      plain + " 约好的账：4 天后（1 月 5 日）· 香料账来了。 有 2 件约好的事已经到期，还没来：稿子发出来了、夜市开档。",
    );
  });

  it("谁先说按 day 升序（最久没来的排最前），不靠队列顺序", () => {
    const line = note(rec(), rows([0, "今天到期的"], [-9, "最久没来的"], [-3, "中间的"]));
    expect(line).toBe(plain + " 有 3 件约好的事已经到期，还没来：最久没来的、中间的，等 1 件。");
  });
});

describe("P970 · 绝对日期跨年才写年份（批 MB25′）", () => {
  it("跨年：写「年序号 + 1」，与抬头「第 N 年」同源", () => {
    // 12 月 30 日（dayIndex 359，年序号 0）+ 5 天 = 364（年序号 1）⇒ 2 年 1 月 5 日
    expect(note(rec({ month: 11, day: 30 }), rows([364, "夜市开档"]))).toBe(
      plain + " 约好的账：5 天后（2 年 1 月 5 日）· 夜市开档。",
    );
  });

  it("同年：逐字不变，不写年份（跨月不算跨年）", () => {
    const line = note(rec({ month: 1, day: 30 }), rows([61, "夜市开档"]));
    expect(line).toBe(plain + " 约好的账：后天（3 月 2 日）· 夜市开档。");
    expect(line).not.toContain("年");
  });

  it("第二年里的跨年：写 3 年", () => {
    // month 23 = 第 2 年 12 月；dayIndex(23,30)=719（年序号 1）；+5 = 724（年序号 2）⇒ 3 年 1 月 5 日
    expect(note(rec({ month: 23, day: 30 }), rows([724, "夜市开档"]))).toBe(
      plain + " 约好的账：5 天后（3 年 1 月 5 日）· 夜市开档。",
    );
  });

  it("年份边界：12 月 29 日 + 1 天还在同年，+ 2 天就跨年", () => {
    // dayIndex(11,29)=358；359 → 12 月 30 日（同年）；360 → 年序号 1 ⇒ 2 年 1 月 1 日
    expect(note(rec({ month: 11, day: 29 }), rows([359, "甲"]))).toBe(plain + " 约好的账：明天（12 月 30 日）· 甲。");
    expect(note(rec({ month: 11, day: 29 }), rows([360, "乙"]))).toBe(plain + " 约好的账：后天（2 年 1 月 1 日）· 乙。");
  });
});

describe("P971 · `.daybox` 纵向 flex + 封顶，`.daybody` 才真的滚得起来（批 MB25′）", () => {
  /** 取某个选择器的声明块（花括号配对）；注释先剥掉，免得把说明当成声明 */
  function block(sel: string): string {
    const src = HUD_CSS.replace(/\/\*[\s\S]*?\*\//g, "");
    const at = src.indexOf(`${sel} {`);
    if (at < 0) return "";
    const open = src.indexOf("{", at);
    let depth = 0;
    for (let i = open; i < src.length; i++) {
      if (src[i] === "{") depth++;
      else if (src[i] === "}") {
        depth--;
        if (depth === 0) return src.slice(open + 1, i);
      }
    }
    return "";
  }

  it("`.daybox` 是纵向 flex 且有 max-height 封顶", () => {
    const box = block(".daybox");
    expect(box).toContain("display: flex");
    expect(box).toContain("flex-direction: column");
    expect(box).toMatch(/max-height:\s*calc\(100% - 16px\)/);
  });

  it("`.daybody` 仍是自己滚的那一段（flex:1 1 auto + min-height:0 + overflow:auto）", () => {
    const body = block(".daybody");
    expect(body).toContain("flex: 1 1 auto");
    expect(body).toContain("min-height: 0");
    expect(body).toContain("overflow: auto");
  });

  it("头与脚不跟着滚（`flex: 0 0 auto`），本批没有动它们", () => {
    expect(block(".dayhd")).toContain("flex: 0 0 auto");
    expect(block(".dayfoot")).toContain("flex: 0 0 auto");
  });

  it("`.daybox` 的宽度 / 阴影 / 内边距没被这一批带跑", () => {
    const box = block(".daybox");
    expect(box).toContain("width: 420px");
    expect(box).toContain("max-width: calc(100% - 16px)");
    expect(box).toContain("padding: 0 0 6px");
  });
});
