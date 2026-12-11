/*
  批 MB26′（P983 / P984）：账本缓存键与「展开全部」开关 —— 先量后判，本批不改产品代码。

  两条缺口的原判断都被实测推翻（读数见 tools/gate/mb26d_probe.py 与 docs/账本两件MB26′-2026-12-11.md）：
    P983 「账本键没含日志内容总量」是旧前提 —— 键里自 MB23′（27e67ad）起就有整份
         `(s.events.log ?? []).map(r => \`${r.day}:${r.title}:${r.result}\`).join("~")` 指纹，
         追加 / 同条数改内容 / 删条后不清缓存直接 refresh() 面板必换字。
    P984 「展开态切个页签就丢」不成立 —— `moreShown` 是 ledger.ts 的模块级变量，
         panels.ts 的 show() 切页签时只 `delete keys[tab]` 再就地重画，变量不变 ⇒ 切回仍展开；
         关面板再开也仍展开；重载后收回 5 条 ⇒ 展开态确实不进存档。

  所以这一页钉的是「已经成立的东西不许被改坏」：
    A 组 源码钉：键里必须有的每一段、show() 必须强制重画、展开态必须是模块级且不写 state、点击必须接线；
    B 组 行为钉：内容变 ⇒ HTML 必变（展开态下逐行比对，收起态只画最新 5 条看不到旧行）；
                连续重画不丢展开态；展开态不进存档。
*/
import { readFileSync } from "node:fs";
import { afterEach, describe, expect, it } from "vitest";
import { createInitialState } from "../src/sim/state";
import { ledgerHtml, ledgerMoreShown, toggleLedgerMore } from "../src/ui/panels/ledger";

/** 读源码（相对本文件解析，不吃进程 CWD） */
const src = (rel: string) => readFileSync(new URL(rel, import.meta.url), "utf8");

const panelsSrc = src("../src/ui/panels.ts");
const ledgerSrc = src("../src/ui/panels/ledger.ts");
const dispatchSrc = src("../src/ui/panels/dispatch.ts");

/** 账本那一支的键（紧挨着 `html = ledgerHtml(s);` 往前 1600 字） */
const ledgerKeyWindow = (() => {
  const at = panelsSrc.indexOf("html = ledgerHtml(s);");
  expect(at).toBeGreaterThan(0);
  return panelsSrc.slice(Math.max(0, at - 1600), at + 40);
})();

/** show() 里「强制就地重画」那一小段 */
const showWindow = (() => {
  const at = panelsSrc.indexOf("delete keys[tab]");
  expect(at).toBeGreaterThan(0);
  return panelsSrc.slice(Math.max(0, at - 600), at + 400);
})();

/** toggleLedgerMore 的函数体（到第一个右花括号为止） */
const toggleBody = (() => {
  const at = ledgerSrc.indexOf("export function toggleLedgerMore");
  expect(at).toBeGreaterThan(0);
  return ledgerSrc.slice(at, ledgerSrc.indexOf("}", at) + 1);
})();

const fresh = () => createInitialState("mb26d", 7);
const logOf = (n: number) =>
  Array.from({ length: n }, (_, i) => ({ day: i, title: `事${i}`, result: `结果${i}` }));
const rowCount = (html: string) => (html.match(/data-evlog-row/g) ?? []).length;

/** 展开态是模块级变量（不进存档），每条用例跑完都收回默认的收起态 */
afterEach(() => {
  if (ledgerMoreShown()) toggleLedgerMore();
});

describe("P983 · 账本缓存键（源码钉）", () => {
  it("键里有整份事件日志的 day:title:result 指纹（MB23′ 起就在，不许摘）", () => {
    expect(ledgerKeyWindow).toContain("(s.events.log ?? []).map((r) =>");
    expect(ledgerKeyWindow).toContain("r.day}:${r.title}:${r.result}");
    expect(ledgerKeyWindow).toContain('join("~")');
  });

  it("键里有 ledgerHtml 读到的其余每一项：月份 / 年份 / 年报 / 现金 / 投资 / 评级 / 天数 / 今明", () => {
    expect(ledgerKeyWindow).toContain("${s.months.length}");
    expect(ledgerKeyWindow).toContain("${s.years.length}");
    expect(ledgerKeyWindow).toContain("${s.pendingReport?.year ?? -1}");
    expect(ledgerKeyWindow).toContain("Math.floor(s.cash / 100)");
    expect(ledgerKeyWindow).toContain("s.investments ?? {}");
    expect(ledgerKeyWindow).toContain("${s.gradeLevel}");
    expect(ledgerKeyWindow).toContain("${s.days.length}");
    expect(ledgerKeyWindow).toContain("${s.month}:${s.day}");
  });

  it("键里有展开态（ledgerMoreShown）—— 点收起 / 展开也必须换字", () => {
    expect(ledgerKeyWindow).toContain('ledgerMoreShown() ? "all" : "some"');
  });

  it("show() 切页签必须 delete keys[tab] 再就地重画（否则切回来是旧字）", () => {
    expect(showWindow).toContain("delete keys[tab]");
    expect(showWindow).toContain("renderPane(lastState, lastScore)");
  });
});

describe("P983 · 内容变 ⇒ 账本 HTML 必变（行为钉，展开态逐行比对）", () => {
  it("追加一条 ⇒ HTML 变，且新行真的画出来", () => {
    const s = fresh();
    s.events.log = logOf(12);
    toggleLedgerMore();
    const before = ledgerHtml(s);
    expect(rowCount(before)).toBe(12);
    s.events.log = [...logOf(12), { day: 12, title: "新事", result: "新结果" }];
    const after = ledgerHtml(s);
    expect(after).not.toBe(before);
    expect(rowCount(after)).toBe(13);
    expect(after).toContain("新事");
  });

  it("条数不变、只改一条正文 ⇒ HTML 也变（指纹读的是内容不是条数）", () => {
    const s = fresh();
    s.events.log = logOf(12);
    toggleLedgerMore();
    const before = ledgerHtml(s);
    s.events.log = logOf(12).map((r, i) => (i === 3 ? { ...r, result: "改过的结果" } : r));
    const after = ledgerHtml(s);
    expect(rowCount(after)).toBe(rowCount(before));
    expect(after).not.toBe(before);
    expect(after).toContain("改过的结果");
  });

  it("删掉一条 ⇒ HTML 变，行数跟着少一条", () => {
    const s = fresh();
    s.events.log = logOf(12);
    toggleLedgerMore();
    const before = ledgerHtml(s);
    s.events.log = logOf(12).slice(0, 11);
    const after = ledgerHtml(s);
    expect(after).not.toBe(before);
    expect(rowCount(after)).toBe(11);
  });
});

describe("P984 · 展开态（源码钉 + 行为钉）", () => {
  it("展开态是模块级变量，不是 state 字段", () => {
    expect(ledgerSrc).toContain("let moreShown = false;");
    expect(toggleBody).toContain("moreShown = !moreShown");
    expect(toggleBody).not.toMatch(/\bs\.[A-Za-z]/);
    expect(toggleBody).not.toContain("state");
  });

  it("展开态不进存档：整个 state 序列化里没有 moreShown", () => {
    expect(JSON.stringify(fresh())).not.toContain("moreShown");
  });

  it("展开后连续重画两次仍是展开（切页签 / 关面板再开都只是重画）", () => {
    const s = fresh();
    s.events.log = logOf(12);
    expect(rowCount(ledgerHtml(s))).toBe(5);
    toggleLedgerMore();
    const first = ledgerHtml(s);
    const second = ledgerHtml(s);
    expect(ledgerMoreShown()).toBe(true);
    expect(second).toBe(first);
    expect(rowCount(second)).toBe(12);
  });

  it("点击已接线：dispatch 里 ledgermore 真的调 toggleLedgerMore", () => {
    expect(dispatchSrc).toContain('case "ledgermore"');
    expect(dispatchSrc).toContain("actions.toggleLedgerMore()");
  });
});
