import { afterEach, describe, expect, it } from "vitest";
import { createInitialState } from "../../sim/state";
import { ledgerHtml, ledgerMoreShown, toggleLedgerMore } from "./ledger";
import { ledgerReloadHintShown, resetLedgerReloadHint } from "./ledger";

/**
 * 批 MB23′（解 P932）：「让位」只写进 `state.events.log`，界面上看不到。
 *
 * 这一页钉的是账本页末那段「街上听来的」：
 *   ① 空日志整段不出现，不留空壳；
 *   ② 收起态最多 5 条、按 day 倒序（不依赖 unshift 的写入顺序）；
 *   ③ 每行一条：天数（第 N 天 = 绝对日 + 1）与标题在同一行首，正文在同一个 lrow 里；
 *   ④ 日志是数据不是 HTML：标题与正文都要转义；
 *   ⑤ 「让位」的正文带两个剧目名，玩家能读到「谁让给谁」。
 *
 * 批 MB25′（解 P972 / P974）追加：
 *   ⑥ 行标题在「第 N 天」后面补「M 月 D 日」（P973 的 `dayParts()` 反算），
 *      今天那条再多一个「· 今天」；日期只能追加在后面 —— 老判据（mb23d 探针）
 *      要求标题以「第 N 天」开头；
 *   ⑦ 收起态断言从「恰好 5 条」改成「≤ 收起上限 且 = 收起上限」，并钉提示行写明还剩几条；
 *      展开后行数 = 全部（上限 20），收起提示换成「收起（只留最近 5 条）」。
 */
const fresh = () => createInitialState("p932-ledger", 7);

/** 收起上限（与 ledger.ts 的 LEDGER_COLLAPSED 同值） */
const COLLAPSED = 5;
/** 展开上限（sim/events.ts 的 EVENT_LOG_LIMIT） */
const EXPANDED_MAX = 20;

/** 从账本 HTML 里抠出事件那几行（标题 / 正文分开，便于逐条断言） */
const rowsOf = (html: string) =>
  Array.from(
    html.matchAll(
      /<div class="lrow compact" data-evlog-row>\s*<div class="lname">([\s\S]*?)<\/div>\s*<div class="lmeta">([\s\S]*?)<\/div>\s*<\/div>/g,
    ),
  ).map((m) => ({ title: m[1] ?? "", body: m[2] ?? "" }));

/** 展开态是模块级变量（不进存档），每条用例跑完都收回默认的收起态 */
afterEach(() => {
  if (ledgerMoreShown()) toggleLedgerMore();
});

describe("P932 · 账本页的「街上听来的」", () => {
  it("日志为空：整段不出现（不留空壳）", () => {
    const html = ledgerHtml(fresh());
    expect(html).not.toContain("data-evlog");
    expect(html).not.toContain("街上听来的");
    expect(rowsOf(html)).toHaveLength(0);
  });

  it("收起态：7 条只画最新的 5 条（≤ 收起上限 且 = 收起上限），按 day 倒序，标题带日期", () => {
    const s = fresh();
    s.events.log = Array.from({ length: 7 }, (_, i) => ({ day: i, title: `事${i}`, result: `结果${i}` }));
    const html = ledgerHtml(s);
    const rows = rowsOf(html);
    expect(rows.length).toBeLessThanOrEqual(COLLAPSED);
    expect(rows).toHaveLength(COLLAPSED);
    expect(rows.map((r) => r.title)).toEqual([
      "第 7 天 · 1 月 7 日 · 事6",
      "第 6 天 · 1 月 6 日 · 事5",
      "第 5 天 · 1 月 5 日 · 事4",
      "第 4 天 · 1 月 4 日 · 事3",
      "第 3 天 · 1 月 3 日 · 事2",
    ]);
    expect(rows[0]?.body).toBe("结果6");
    expect(html).not.toContain("事0");
    // P974：提示行必须在，而且要说清还剩几条
    expect(html).toContain("data-evlog-more");
    expect(html).toContain("只留最近 5 条");
    expect(html).toContain("卷宗里还有 2 条");
    expect(html).toContain('data-act="ledgermore"');
  });

  it("日志顺序是乱的也按 day 倒序（读档 / 注入不能假定 unshift）", () => {
    const s = fresh();
    s.events.log = [
      { day: 5, title: "中", result: "中" },
      { day: 1, title: "旧", result: "旧" },
      { day: 9, title: "新", result: "新" },
    ];
    expect(rowsOf(ledgerHtml(s)).map((r) => r.title)).toEqual([
      "第 10 天 · 1 月 10 日 · 新",
      "第 6 天 · 1 月 6 日 · 中",
      "第 2 天 · 1 月 2 日 · 旧",
    ]);
  });

  it("「让位」那一条：标题带天数与日期，正文两个剧目名都在", () => {
    const s = fresh();
    s.events.log = [{ day: 41, title: "让位", result: "今天剧本幕《雨天》让位给后续《台风过境》" }];
    const html = ledgerHtml(s);
    expect(html).toContain("第 42 天 · 2 月 12 日 · 让位");
    expect(html).toContain("今天剧本幕《雨天》让位给后续《台风过境》");
    const rows = rowsOf(html);
    expect(rows).toHaveLength(1);
    expect(rows[0]?.body).toBe("今天剧本幕《雨天》让位给后续《台风过境》");
  });

  it("日志是数据不是 HTML：标题与正文都转义", () => {
    const s = fresh();
    s.events.log = [{ day: 2, title: "<b>涨价</b>", result: "a & b < c" }];
    const rows = rowsOf(ledgerHtml(s));
    expect(rows[0]?.title).toBe("第 3 天 · 1 月 3 日 · &lt;b&gt;涨价&lt;/b&gt;");
    expect(rows[0]?.body).toBe("a &amp; b &lt; c");
  });
});

describe("P972 · 账本页的让位历史（跨天也在，今天那条标「今天」）", () => {
  it("三天前 + 今天各一条让位：两条都在，今天那条带「今天」，昨天之前的不带", () => {
    const s = fresh();
    s.month = 0;
    s.day = 10; // 今天 = dayIndex(0, 10) = 9
    s.events.log = [
      { day: 9, title: "让位", result: "今天剧本幕《雨天》让位给后续《台风过境》" },
      { day: 6, title: "让位", result: "三天前《晴天》让位给后续《台风过境》" },
    ];
    const titles = rowsOf(ledgerHtml(s)).map((r) => r.title);
    expect(titles).toHaveLength(2);
    expect(titles[0]).toBe("第 10 天 · 1 月 10 日 · 今天 · 让位");
    expect(titles[1]).toBe("第 7 天 · 1 月 7 日 · 让位");
    expect(titles[1]).not.toContain("今天");
  });

  it("跨年也读得出来：第 2 年 1 月 1 日（绝对日 360）", () => {
    const s = fresh();
    s.month = 12;
    s.day = 1; // 今天 = 360
    s.events.log = [{ day: 360, title: "让位", result: "《晴天》让位给《台风过境》" }];
    expect(rowsOf(ledgerHtml(s))[0]?.title).toBe("第 361 天 · 1 月 1 日 · 今天 · 让位");
  });
});

describe("P974 · 「街上听来的」展开 / 收起", () => {
  it("默认收起；展开后行数 = 全部，提示行换成「收起」", () => {
    const s = fresh();
    s.events.log = Array.from({ length: 12 }, (_, i) => ({ day: i, title: `事${i}`, result: `结果${i}` }));
    expect(ledgerMoreShown()).toBe(false);
    expect(rowsOf(ledgerHtml(s))).toHaveLength(COLLAPSED);

    toggleLedgerMore();
    expect(ledgerMoreShown()).toBe(true);
    const html = ledgerHtml(s);
    expect(rowsOf(html)).toHaveLength(12);
    expect(html).toContain("全部 12 条");
    expect(html).toContain("收起（只留最近 5 条）");
    expect(html).not.toContain("卷宗里还有");

    toggleLedgerMore();
    expect(ledgerMoreShown()).toBe(false);
    expect(rowsOf(ledgerHtml(s))).toHaveLength(COLLAPSED);
  });

  it("展开也有上限：25 条只画 20 条（与 EVENT_LOG_LIMIT 同值）", () => {
    const s = fresh();
    s.events.log = Array.from({ length: 25 }, (_, i) => ({ day: i, title: `事${i}`, result: `结果${i}` }));
    toggleLedgerMore();
    const html = ledgerHtml(s);
    expect(rowsOf(html)).toHaveLength(EXPANDED_MAX);
    expect(html).toContain("全部 20 条");
  });

  it("展开态不进存档：state 里没有 moreShown 字段", () => {
    const s = fresh();
    s.events.log = [{ day: 0, title: "让位", result: "《晴天》让位给《台风过境》" }];
    toggleLedgerMore();
    expect(JSON.stringify(s)).not.toContain("moreShown");
  });
});

describe("P997 · 展开态把行装进限高的滚动格", () => {
  it("展开 12 条：行全在 data-evlog-scroll 里（限高 + 段内滚 + 可聚焦），收起提示留在格外", () => {
    const s = fresh();
    s.events.log = Array.from({ length: 12 }, (_, i) => ({ day: i, title: `事${i}`, result: `结果${i}` }));
    toggleLedgerMore();
    const html = ledgerHtml(s);
    expect(html).toContain("data-evlog-scroll");
    expect(html).toContain("max-height:min(calc(44vh - 32px),360px)");
    expect(html).toContain("overflow-y:auto");
    expect(html).toContain("overscroll-behavior:contain");
    expect(html).toContain('tabindex="0"');
    expect(rowsOf(html)).toHaveLength(12);
    // 12 条全在滚动格里，且收起提示排在格子后面 —— 玩家不用滚到底就能收回去
    const inScroll = html.slice(html.indexOf("data-evlog-scroll"), html.indexOf("data-evlog-more"));
    expect((inScroll.match(/data-evlog-row/g) ?? []).length).toBe(12);
  });

  it("收起态不带滚动格：5 条本来就不溢出，句子逐字不变", () => {
    const s = fresh();
    s.events.log = Array.from({ length: 12 }, (_, i) => ({ day: i, title: `事${i}`, result: `结果${i}` }));
    const html = ledgerHtml(s);
    expect(html).not.toContain("data-evlog-scroll");
    expect(rowsOf(html)).toHaveLength(COLLAPSED);
    expect(html).toContain("卷宗里还有 7 条");
  });
});

describe("P998 · 重载后提示一次（展开态不进存档，所以要有句说明）", () => {
  it("收起态且还有没画出来的条目：第一次印那句说明", () => {
    resetLedgerReloadHint();
    const s = fresh();
    s.events.log = Array.from({ length: 7 }, (_, i) => ({ day: i, title: `事${i}`, result: `结果${i}` }));
    const html = ledgerHtml(s);
    expect(html).toContain("data-evlog-reload");
    expect(html).toContain("重载后从最近 5 条看起（展开状态不存档）");
    expect(ledgerReloadHintShown()).toBe(true);
  });

  it("同一状态渲染两次逐字相同（提示不闪一下就没）", () => {
    resetLedgerReloadHint();
    const s = fresh();
    s.events.log = Array.from({ length: 7 }, (_, i) => ({ day: i, title: `事${i}`, result: `结果${i}` }));
    expect(ledgerHtml(s)).toBe(ledgerHtml(s));
  });

  it("之前的页面已经提示过（重载后）：不再印", () => {
    resetLedgerReloadHint(true);
    const s = fresh();
    s.events.log = Array.from({ length: 7 }, (_, i) => ({ day: i, title: `事${i}`, result: `结果${i}` }));
    const html = ledgerHtml(s);
    expect(html).not.toContain("data-evlog-reload");
    expect(ledgerReloadHintShown()).toBe(false);
  });

  it("展开态不印；条目少到没有「还有 N 条」时也不印", () => {
    resetLedgerReloadHint();
    const s = fresh();
    s.events.log = Array.from({ length: 3 }, (_, i) => ({ day: i, title: `事${i}`, result: `结果${i}` }));
    expect(ledgerHtml(s)).not.toContain("data-evlog-reload");
    s.events.log = Array.from({ length: 7 }, (_, i) => ({ day: i, title: `事${i}`, result: `结果${i}` }));
    toggleLedgerMore();
    expect(ledgerHtml(s)).not.toContain("data-evlog-reload");
  });

  it("不进存档：渲染前后 state 一个字节没变，也没有新字段", () => {
    resetLedgerReloadHint();
    const s = fresh();
    s.events.log = Array.from({ length: 7 }, (_, i) => ({ day: i, title: `事${i}`, result: `结果${i}` }));
    const before = JSON.stringify(s);
    ledgerHtml(s);
    expect(JSON.stringify(s)).toBe(before);
    expect(before).not.toContain("reloadHint");
  });
});

/**
 * 批 MB28′（解 P1005）：展开也只画 20 条，更早的被 sim 裁掉了 —— 段尾要写清丢了多少条。
 *
 * 数字只来自 sim 的记账（`eventLogDropped`），界面不估算；一条没丢就整行不出现。
 */
describe("P1005 · 段尾写「更早的 N 条没记」（批 MB28′）", () => {
  const withDropped = (rows: number, dropped: number) => {
    const s = fresh();
    s.events.log = Array.from({ length: rows }, (_, i) => ({ day: i, title: `事${i}`, result: `结果${i}` }));
    (s.events as typeof s.events & { logDropped?: number }).logDropped = dropped;
    return s;
  };

  it("一条没丢：整行不出现（哪怕日志本身有 7 条）", () => {
    resetLedgerReloadHint();
    const html = ledgerHtml(withDropped(7, 0));
    expect(html).not.toContain("data-evlog-dropped");
    expect(html).not.toContain("更早的");
  });

  it("丢了 3 条：收起态段尾写「更早的 3 条没记」，排在提示行下面", () => {
    resetLedgerReloadHint();
    const html = ledgerHtml(withDropped(20, 3));
    expect(html).toContain("更早的 3 条没记");
    expect(html).toContain("data-evlog-dropped");
    const moreAt = html.indexOf("data-evlog-more");
    const dropAt = html.indexOf("data-evlog-dropped");
    expect(moreAt).toBeGreaterThan(-1);
    expect(dropAt).toBeGreaterThan(moreAt);
  });

  it("展开态也有这一行，且它不带 data-act（点了不会收放）", () => {
    resetLedgerReloadHint();
    toggleLedgerMore();
    const html = ledgerHtml(withDropped(20, 3));
    expect(html).toContain("更早的 3 条没记");
    const tag = html.match(/<div[^>]*data-evlog-dropped[^>]*>/)?.[0] ?? "";
    expect(tag).not.toBe("");
    expect(tag).not.toContain("data-act");
    expect(tag).not.toContain("data-evlog-more");
  });

  it("渲染不写存档：state 一个字节没变", () => {
    const s = withDropped(20, 3);
    const before = JSON.stringify(s);
    ledgerHtml(s);
    expect(JSON.stringify(s)).toBe(before);
  });
});
