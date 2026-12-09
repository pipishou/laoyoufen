import { describe, expect, it } from "vitest";
import { createInitialState } from "../../sim/state";
import { ledgerHtml } from "./ledger";

/**
 * 批 MB23′（解 P932）：「让位」只写进 `state.events.log`，界面上看不到。
 *
 * 这一页钉的是账本页末那段「街上听来的」：
 *   ① 空日志整段不出现，不留空壳；
 *   ② 最多 5 条、按 day 倒序（不依赖 unshift 的写入顺序）；
 *   ③ 每行一条：天数（第 N 天 = 绝对日 + 1）与标题在同一行首，正文在同一个 lrow 里；
 *   ④ 日志是数据不是 HTML：标题与正文都要转义；
 *   ⑤ 「让位」的正文带两个剧目名，玩家能读到「谁让给谁」。
 */
const fresh = () => createInitialState("p932-ledger", 7);

/** 从账本 HTML 里抠出事件那几行（标题 / 正文分开，便于逐条断言） */
const rowsOf = (html: string) =>
  Array.from(
    html.matchAll(
      /<div class="lrow compact" data-evlog-row>\s*<div class="lname">([\s\S]*?)<\/div>\s*<div class="lmeta">([\s\S]*?)<\/div>\s*<\/div>/g,
    ),
  ).map((m) => ({ title: m[1] ?? "", body: m[2] ?? "" }));

describe("P932 · 账本页的「街上听来的」", () => {
  it("日志为空：整段不出现（不留空壳）", () => {
    const html = ledgerHtml(fresh());
    expect(html).not.toContain("data-evlog");
    expect(html).not.toContain("街上听来的");
    expect(rowsOf(html)).toHaveLength(0);
  });

  it("最多 5 条：7 条只画最新的 5 条，按 day 倒序", () => {
    const s = fresh();
    s.events.log = Array.from({ length: 7 }, (_, i) => ({ day: i, title: `事${i}`, result: `结果${i}` }));
    const rows = rowsOf(ledgerHtml(s));
    expect(rows).toHaveLength(5);
    expect(rows.map((r) => r.title)).toEqual([
      "第 7 天 · 事6",
      "第 6 天 · 事5",
      "第 5 天 · 事4",
      "第 4 天 · 事3",
      "第 3 天 · 事2",
    ]);
    expect(rows[0]?.body).toBe("结果6");
    expect(ledgerHtml(s)).not.toContain("事0");
  });

  it("日志顺序是乱的也按 day 倒序（读档 / 注入不能假定 unshift）", () => {
    const s = fresh();
    s.events.log = [
      { day: 5, title: "中", result: "中" },
      { day: 1, title: "旧", result: "旧" },
      { day: 9, title: "新", result: "新" },
    ];
    expect(rowsOf(ledgerHtml(s)).map((r) => r.title)).toEqual(["第 10 天 · 新", "第 6 天 · 中", "第 2 天 · 旧"]);
  });

  it("「让位」那一条：标题带天数，正文两个剧目名都在", () => {
    const s = fresh();
    s.events.log = [{ day: 41, title: "让位", result: "今天剧本幕《雨天》让位给后续《台风过境》" }];
    const html = ledgerHtml(s);
    expect(html).toContain("第 42 天 · 让位");
    expect(html).toContain("今天剧本幕《雨天》让位给后续《台风过境》");
    const rows = rowsOf(html);
    expect(rows).toHaveLength(1);
    expect(rows[0]?.body).toBe("今天剧本幕《雨天》让位给后续《台风过境》");
  });

  it("日志是数据不是 HTML：标题与正文都转义", () => {
    const s = fresh();
    s.events.log = [{ day: 2, title: "<b>涨价</b>", result: "a & b < c" }];
    const rows = rowsOf(ledgerHtml(s));
    expect(rows[0]?.title).toBe("第 3 天 · &lt;b&gt;涨价&lt;/b&gt;");
    expect(rows[0]?.body).toBe("a &amp; b &lt; c");
  });
});
