/*
 批 MB25′（P973 / P972 / P974）：日历反算 + 账本「街上听来的」历史。
 判据（任务书 §三）：
   P973 dayParts(dayIndex(m,d)) 全域互逆；脏输入不抛异常；
   P972 3 天前 + 今天各一条让位 ⇒ 两条都在，今天那条标注「今天」，日期写成「M 月 D 日」；
   P974 收起态 ≤ 5 且 = 收起上限 + 提示行写清还剩几条；展开态行数 = 全部（上限 20）。
*/
import { afterEach, describe, expect, it } from "vitest";
import { dayIndex, dayParts } from "../src/sim/calendar";
import { createInitialState } from "../src/sim/state";
import { ledgerHtml, ledgerMoreShown, toggleLedgerMore } from "../src/ui/panels/ledger";

const fresh = () => createInitialState("mb25d", 7);
const logOf = (n: number) =>
  Array.from({ length: n }, (_, i) => ({ day: i, title: `事${i}`, result: `结果${i}` }));
const rowCount = (html: string) => (html.match(/data-evlog-row/g) ?? []).length;
const rowsOf = (html: string) =>
  Array.from(
    html.matchAll(
      /<div class="lrow compact" data-evlog-row>\s*<div class="lname">([\s\S]*?)<\/div>\s*<div class="lmeta">([\s\S]*?)<\/div>\s*<\/div>/g,
    ),
  ).map((m) => ({ title: m[1] ?? "", body: m[2] ?? "" }));

afterEach(() => {
  if (ledgerMoreShown()) toggleLedgerMore();
});

describe("P973 · dayParts 抽样（含跨年与 12 月末）", () => {
  it("6 组抽样：绝对日 → 年 / 月 / 日，与 dayIndex 互逆", () => {
    const cases: [number, number][] = [
      [0, 1],
      [0, 30],
      [11, 30],
      [12, 1],
      [23, 30],
      [35, 30],
    ];
    expect(
      cases.map(([m, d]) => {
        const p = dayParts(dayIndex(m, d));
        return `${p.year}-${p.month}-${p.day}`;
      }),
    ).toEqual(["1-1-1", "1-1-30", "1-12-30", "2-1-1", "2-12-30", "3-12-30"]);
  });
});

describe("P972 · 账本里的让位历史（跨天也在）", () => {
  it("3 天前 + 今天各一条让位：两条都在，今天那条标注「今天」", () => {
    const s = fresh();
    s.month = 0;
    s.day = 10; // 今天 = 绝对日 9
    s.events.log = [
      { day: 6, title: "让位", result: "剧本幕《雨天》让位给后续《台风过境》" },
      { day: 9, title: "让位", result: "剧本幕《晴天》让位给后续《暴雨》" },
    ];
    const rows = rowsOf(ledgerHtml(s));
    expect(rows).toHaveLength(2);
    expect(rows[0]?.title).toBe("第 10 天 · 1 月 10 日 · 今天 · 让位");
    expect(rows[1]?.title).toBe("第 7 天 · 1 月 7 日 · 让位");
    expect(rows[1]?.title).not.toContain("今天");
    expect(rows[0]?.title).toContain("今天");
    expect(rows[0]?.body).toContain("《晴天》");
    expect(rows[1]?.body).toContain("《雨天》");
  });
});

describe("P974 · 收起 / 展开", () => {
  it("收起态：≤ 5 且 = 收起上限，提示行写清还剩几条", () => {
    const s = fresh();
    s.events.log = logOf(12);
    const html = ledgerHtml(s);
    expect(rowCount(html)).toBeLessThanOrEqual(5);
    expect(rowCount(html)).toBe(5);
    expect(html).toContain("只留最近 5 条");
    expect(html).toContain("卷宗里还有 7 条");
    expect(html).toContain('data-act="ledgermore"');
  });

  it("展开态：行数 = 全部（12 条 → 12 行），提示行变成「收起（只留最近 5 条）」", () => {
    const s = fresh();
    s.events.log = logOf(12);
    toggleLedgerMore();
    expect(ledgerMoreShown()).toBe(true);
    const html = ledgerHtml(s);
    expect(rowCount(html)).toBe(12);
    expect(html).toContain('data-act="ledgermore"');
    expect(html).toContain("收起（只留最近 5 条）");
    expect(html).toContain("全部 12 条");
  });

  it("展开态也守上限：25 条 → 20 行（EVENT_LOG_LIMIT）", () => {
    const s = fresh();
    s.events.log = logOf(25);
    toggleLedgerMore();
    expect(rowCount(ledgerHtml(s))).toBe(20);
  });

  it("默认收起；展开状态不进存档", () => {
    expect(ledgerMoreShown()).toBe(false);
    const s = fresh();
    s.events.log = logOf(7);
    toggleLedgerMore();
    expect(JSON.stringify(s)).not.toContain("moreShown");
  });
});
