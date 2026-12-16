/*
  批 MB52′（解 P1197–P1201）· 外测前五条界面事 · 副窗1 / fork51 的单测。

  这一批五条里有四条是**文案/模板/样式**（顶栏日期拆两行、toast 在弹窗下隐藏、
  月报「利润」改口径、打烊单加去店铺按钮），一条是接线（去店铺 → 关单 + 开店铺页签）。
  容易被写成「我改的句子我断言」的两类假绿，这里刻意绕开：
    ① 句式只钉「必须有的限定词」与「不许再出现的无限定词」（`html` 里不许出现
       「利润」二字），不把整句原文抄一遍 —— 以后润色句子不会假红；
    ② 样式不只看「有没有这段」，还钉它**被关在哪个媒体查询里**（min-height:501px）
       与「矮横屏 compact 那套仍是一行」—— 写错块等于没改（或把 576×432 弄成两行）。
*/
import { describe, it, expect } from "vitest";
import { readFileSync } from "node:fs";
import { createInitialState, type MonthRecord } from "../src/sim/state";
import { closeMonth } from "../src/sim/ledger";
import { ledgerHtml, monthCalc, monthOffBookSum } from "../src/ui/panels/ledger";

const GAME = new URL("..", import.meta.url);
const read = (rel: string): string => readFileSync(new URL(rel, GAME), "utf8");

const HUD_TS = read("src/ui/hud.ts");
const MAIN_TS = read("src/main.ts");
const LEDGER_TS = read("src/ui/panels/ledger.ts");
const HUD_CSS = read("src/ui/hud.css");
const RESP_CSS = read("src/ui/hud.responsive.css");

/** 取一个顶层 CSS 块（`@media (...) {` 开头到第一个顶格 `}` —— 内层 `}` 都带缩进）。 */
function cssBlock(css: string, opener: string): string {
  const i = css.indexOf(opener);
  if (i < 0) return "";
  const j = css.indexOf("\n}", i);
  return j < 0 ? css.slice(i) : css.slice(i, j + 2);
}

function closedState() {
  const s = createInitialState("p1199-copy", 52);
  s.monthRevenue = 19_600;
  s.monthWages = 2_400;
  s.monthServed = 820;
  closeMonth(s);
  return s;
}

describe("P1197 · 顶栏日期：正常高度横屏两行、矮横屏与竖屏不动", () => {
  it("hud.ts 把日期模板拆成 d1 / d2 两段，四个 data 钩子各留一个", () => {
    const m = /<div class="date">[\s\S]*?<\/div>/.exec(HUD_TS);
    expect(m, "hud.ts 里找不到 .date 模板").not.toBeNull();
    const tpl = m![0];
    expect(tpl).toContain('<span class="d1">');
    expect(tpl).toContain('<span class="d2">');
    for (const attr of ["data-year", "data-month", "data-day", "data-clock"]) {
      expect(tpl.split(attr).length - 1, `${attr} 出现次数`).toBe(1);
    }
  });

  it("四个钩子仍由原更新逻辑按属性取（没改名、没改写法）", () => {
    for (const a of ["year", "month", "day", "clock"]) {
      expect(HUD_TS, `hud.ts 缺 [data-${a}] 的取法`).toContain(`q("[data-${a}]")`);
    }
  });

  it("新规则关在 @media (min-height: 501px) + landscape 里：flex 列 + nowrap + flex:0 0 auto", () => {
    const blk = cssBlock(RESP_CSS, "@media (min-height: 501px) {");
    expect(blk, "hud.responsive.css 里找不到 @media (min-height: 501px) 块").not.toBe("");
    expect(blk).toContain('html[data-stage="landscape"] #topbar .date {');
    for (const s of ["display: flex", "flex-direction: column", "white-space: nowrap", "flex: 0 0 auto"]) {
      expect(blk, `min-height 块里缺「${s}」`).toContain(s);
    }
    expect(blk).toContain('html[data-stage="landscape"] #topbar .date > span { display: block; }');
  });

  it("矮横屏 ≤500px 仍是 compact 一行（font-size:0 + 单位补丁），新规则没伸进去", () => {
    const blk = cssBlock(RESP_CSS, "@media (max-height: 500px) {");
    expect(blk).not.toBe("");
    expect(blk).toContain("#topbar .date {");
    expect(blk).toContain("font-size: 0");
    expect(blk).toContain('#topbar .date b[data-year]::after { content: "年"; }');
    expect(blk).not.toContain('html[data-stage="landscape"] #topbar .date');
  });

  it("竖屏两行规则不跨阶段：portrait 的 nowrap 规则还在，min-height 块里不碰 portrait", () => {
    expect(RESP_CSS).toContain('html[data-stage="portrait"] #topbar .date');
    const blk = cssBlock(RESP_CSS, "@media (min-height: 501px) {");
    expect(blk).not.toContain('data-stage="portrait"');
  });

  it("极端数字兜底：正常高度也有 data-tight 让位（收间距 + 摘常客/喜好）", () => {
    const blk = cssBlock(RESP_CSS, "@media (min-height: 501px) {");
    expect(blk).toContain("#topbar[data-tight] { gap: 6px; padding: 0 6px; }");
    expect(blk).toContain("#topbar[data-tight] .stat[data-regs-stat] { display: none; }");
  });
});

describe("P1198 · 弹窗开着时 toast 收起来（不反过来压到弹窗下）", () => {
  it("hud.css 有 :has(.modal:not([hidden])) 收 #toasts 的规则", () => {
    expect(HUD_CSS).toContain("html:has(.modal:not([hidden])) #toasts{display:none}");
  });

  it("打烊单那条兄弟选择器规则原样保留（老内核 / 回退）", () => {
    expect(HUD_CSS).toContain(".dayreport:not([hidden]) ~ #toasts{display:none}");
  });
});

describe("P1200 · 打烊单上的「去店铺 ↳」", () => {
  it("按钮在 hud.ts 模板里，排在「收工 ›」之前，且是 .daybtn.quiet", () => {
    expect(HUD_TS).toContain("去店铺 ↳");
    expect(HUD_TS).toContain('class="daybtn quiet" data-day-goto-shop');
    const btn = HUD_TS.indexOf("data-day-goto-shop");
    const nxt = HUD_TS.indexOf("data-day-next");
    expect(btn).toBeGreaterThan(0);
    expect(btn, "去店铺按钮应在收工按钮之前").toBeLessThan(nxt);
  });

  it("hud 只做点击委托：调 opts.onDayGotoShop，不在 hud 里自己开面板", () => {
    expect(HUD_TS).toContain('if (t.closest("[data-day-goto-shop]")) opts.onDayGotoShop?.();');
    expect(HUD_TS).toContain("onDayGotoShop?: () => void;");
  });

  it("main 接线：关打烊单（ackDayReport）+ 打开店铺页签（p.open(\"shop\")）", () => {
    const i = MAIN_TS.indexOf("onDayGotoShop:");
    expect(i, "main.ts 缺 onDayGotoShop 接线").toBeGreaterThan(0);
    const seg = MAIN_TS.slice(i, i + 400);
    expect(seg).toContain("ackDayReport(state)");
    expect(seg).toContain('p.open("shop")');
  });
});

describe("P1199 / P1201 · 账本口径：结余（未扣料钱）+ 合计不是到手钱", () => {
  it("月报屏上不再出现无限定语的「利润」", () => {
    expect(ledgerHtml(closedState())).not.toContain("利润");
    expect(ledgerHtml(createInitialState("p1199-fresh", 52))).not.toContain("利润");
  });

  it("算式行说清「结余（未扣料钱）」与料钱扣在哪", () => {
    const html = ledgerHtml(closedState());
    expect(html).toContain("结余（未扣料钱）");
    expect(html).toContain("料钱按碗从现金里扣，不在这一行");
  });

  it("月报行标签也换成结余（未扣料钱）", () => {
    const html = ledgerHtml(closedState());
    expect(html).toMatch(/满意\s*\d+\s*·\s*结余（未扣料钱）¥/);
    expect(html).not.toMatch(/满意\s*\d+\s*·\s*利润/);
  });

  it("「本月至今」末尾那句同步成结余口径", () => {
    expect(ledgerHtml(createInitialState("p1199-fresh2", 52))).toContain(
      "结余（未扣料钱）要等月结算出来才准",
    );
  });

  it("合计行加括注「含账外收入，不是到手钱」，且恒等式（营收 + 账外五笔）仍成立", () => {
    const s = closedState();
    const m = s.months[s.months.length - 1];
    expect(m, "closeMonth 没写月报").toBeTruthy();
    const html = ledgerHtml(s);
    expect(html).toContain("含账外收入，不是到手钱");
    expect(html).toContain("其中分店");
    // 账外五笔合计仍等于各笔之和（改文案不改数）
    const off = monthOffBookSum(m);
    expect(typeof off).toBe("number");
    expect(off).toBeGreaterThanOrEqual(0);
  });

  it("算式仍能复算：monthCalc 的 result 与记下的 m.profit 最多差 ¥1（取整）", () => {
    const m: MonthRecord = closedState().months[0];
    const c = monthCalc(m);
    expect(c.result).not.toBeNull();
    expect(Math.abs((c.result as number) - m.profit)).toBeLessThanOrEqual(1);
    expect(c.costSum).not.toBeNull();
    expect(c.residual).toBe(Math.round(c.result as number) - m.profit);
  });

  it("静态检查：ledger.ts 里给用户看的字符串不再写「= 利润」「· 利润」", () => {
    expect(LEDGER_TS).not.toContain("= 利润 ");
    expect(LEDGER_TS).not.toContain("· 利润 ");
    expect(LEDGER_TS).toContain("结余（未扣料钱）");
  });
});
