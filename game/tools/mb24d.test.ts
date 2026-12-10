/*
 批 MB24′（P958）：账本「街上听来的」只画 5 条，而日志上限是 20 条。
 判据（任务书 §三）：12 条时写「还有 7 条」；6 条时写「还有 1 条」；
 5 条边界不多写；3 条时那一行整行消失。
 这里只测显示，不测展开：展开被旧判据与 dispatch 所有权挡住（见 P974 / P975）。
*/
import { describe, it, expect } from "vitest";
import { createInitialState } from "../src/sim/state";
import { ledgerHtml } from "../src/ui/panels/ledger";

const fresh = () => createInitialState("p958-ledger", 7);
const logOf = (n: number) =>
  Array.from({ length: n }, (_, i) => ({ day: i, title: `事${i}`, result: `结果${i}` }));
const rowCount = (html: string) => (html.match(/data-evlog-row/g) ?? []).length;

describe("P958 · 日志超出 5 条时要说清还有多少", () => {
  it("12 条：写「只留最近 5 条 · 卷宗里还有 7 条」，仍只画 5 行", () => {
    const s = fresh();
    s.events.log = logOf(12);
    const html = ledgerHtml(s);
    expect(rowCount(html)).toBe(5);
    expect(html).toContain("data-evlog-more");
    expect(html).toContain("只留最近 5 条");
    expect(html).toContain("还有 7 条");
  });

  it("6 条：还有 1 条（边界上一有剩就写）", () => {
    const s = fresh();
    s.events.log = logOf(6);
    const html = ledgerHtml(s);
    expect(rowCount(html)).toBe(5);
    expect(html).toContain("还有 1 条");
  });

  it("5 条：正好画完，那一行不出现", () => {
    const s = fresh();
    s.events.log = logOf(5);
    const html = ledgerHtml(s);
    expect(rowCount(html)).toBe(5);
    expect(html).not.toContain("data-evlog-more");
    expect(html).not.toContain("卷宗里还有");
  });

  it("3 条：那一行消失，三行都在", () => {
    const s = fresh();
    s.events.log = logOf(3);
    const html = ledgerHtml(s);
    expect(rowCount(html)).toBe(3);
    expect(html).not.toContain("data-evlog-more");
  });
});
