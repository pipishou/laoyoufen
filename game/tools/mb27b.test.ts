import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { afterEach, describe, expect, it } from "vitest";
import { createInitialState } from "../src/sim/state";
import {
  ledgerHtml,
  ledgerMoreShown,
  ledgerReloadHintShown,
  resetLedgerReloadHint,
  toggleLedgerMore,
} from "../src/ui/panels/ledger";

/**
 * 批 MB27′（解 P997 / P998）· 账本「街上听来的」展开适配。
 *
 * P997：展开 12 条时面板 930 px 超出 1280×800 视口（实测 modalbody 927 / 687）⇒ 展开态把行装进
 *       限高的滚动格（44vh，1280×800 上 = 352 px ≈ 6.7 行），段内自己滚。
 * P998：展开态不进存档 ⇒ 重载后收回 5 条没有任何说明。现在第一次看到时给一句说明，
 *       记在 sessionStorage（**不进存档**，主窗已拍板），同一个标签页会话里只给一次。
 *
 * 这一份钉的是「代码是怎么写的」与「渲染出来的形状」两件事：
 *   ① 限高与滚动是 inline style（hud.css 禁改，任务书说的 panels.css 在仓库里不存在）；
 *   ② 收起态逐字不变（老探针 mb24d / mb25d / mb26d 都在读这一段）；
 *   ③ 提示行不吃 .sechint、也不带 data-evlog-more，免得遮住别的探针的选择器；
 *   ④ 不往 state 里写任何字段（不进存档）。
 */
const ROOT = new URL("../", import.meta.url);
const src = readFileSync(fileURLToPath(new URL("src/ui/panels/ledger.ts", ROOT)), "utf8").replace(/\r\n/g, "\n");

const fresh = () => createInitialState("mb27-ledger-fit", 7);
const withLog = (n: number) => {
  const s = fresh();
  s.events.log = Array.from({ length: n }, (_, i) => ({ day: i, title: `事${i}`, result: `结果${i}` }));
  return s;
};
const rowCount = (html: string) => (html.match(/data-evlog-row/g) ?? []).length;

afterEach(() => {
  if (ledgerMoreShown()) toggleLedgerMore();
  resetLedgerReloadHint();
});

describe("P997 · 展开态限高滚动格（源码 + 形状）", () => {
  it("限高写在源码里，且写清了为什么不用分页 / 段尾计数", () => {
    expect(src).toContain("EVLOG_SCROLL_STYLE");
    expect(src).toContain("max-height:min(calc(44vh - 32px),360px)");
    expect(src).toContain("overflow-y:auto");
    expect(src).toContain("overscroll-behavior:contain");
    expect(src).toContain("为什么不用 B");
  });

  it("展开 12 条：滚动格把 12 条都装进去，收起提示排在格子外面", () => {
    const s = withLog(12);
    toggleLedgerMore();
    const html = ledgerHtml(s);
    const scrollAt = html.indexOf("data-evlog-scroll");
    const moreAt = html.indexOf("data-evlog-more");
    expect(scrollAt).toBeGreaterThan(-1);
    expect(moreAt).toBeGreaterThan(scrollAt);
    expect(rowCount(html.slice(scrollAt, moreAt))).toBe(12);
    expect(html.slice(scrollAt, scrollAt + 200)).toContain('tabindex="0"');
  });

  it("收起态不带滚动格，句子与批 MB24′ / MB25′ 逐字一致", () => {
    const html = ledgerHtml(withLog(12));
    expect(html).not.toContain("data-evlog-scroll");
    expect(rowCount(html)).toBe(5);
    expect(html).toContain("只留最近 5 条 · 卷宗里还有 7 条");
    expect(html).toContain('data-act="ledgermore"');
  });

  it("条目少到不溢出（≤5 条）时整段照旧，不印滚动格也不印提示", () => {
    const html = ledgerHtml(withLog(3));
    expect(rowCount(html)).toBe(3);
    expect(html).not.toContain("data-evlog-scroll");
    expect(html).not.toContain("data-evlog-more");
  });
});

describe("P998 · 重载提示只给一次", () => {
  it("提示行的标签上既没有 class 也没有 data-evlog-more（不遮别的探针）", () => {
    resetLedgerReloadHint();
    const html = ledgerHtml(withLog(7));
    const tag = html.match(/<div data-evlog-reload[^>]*>/)?.[0] ?? "";
    expect(tag).not.toBe("");
    expect(tag).not.toContain("class=");
    expect(tag).not.toContain("data-evlog-more");
    expect(html).toContain("重载后从最近 5 条看起（展开状态不存档）");
  });

  it("提示记在 sessionStorage 的键上，源码里不碰 venue / settings", () => {
    expect(src).toContain('const RELOAD_HINT_KEY = "laoyou.ledger.reloadHint"');
    // 逐词比（revenue 里就带着 venue，不能用 toContain）
    expect(src).not.toMatch(/\bvenue\b/);
    expect(src).not.toMatch(/\bsettings\b/);
    expect(src).not.toMatch(/\bs\.[A-Za-z_]+\s*=[^=]/);
  });

  it("一次页面加载里印过就一直印；换一次页面（已提示过）就不再印", () => {
    resetLedgerReloadHint();
    const s = withLog(7);
    expect(ledgerHtml(s)).toContain("data-evlog-reload");
    expect(ledgerHtml(s)).toContain("data-evlog-reload");
    expect(ledgerReloadHintShown()).toBe(true);

    resetLedgerReloadHint(true);
    expect(ledgerHtml(s)).not.toContain("data-evlog-reload");
    expect(ledgerReloadHintShown()).toBe(false);
  });

  it("不进存档：渲染前后 state 一模一样", () => {
    resetLedgerReloadHint();
    const s = withLog(7);
    const before = JSON.stringify(s);
    ledgerHtml(s);
    ledgerHtml(s);
    expect(JSON.stringify(s)).toBe(before);
  });
});
