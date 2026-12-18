/*
  批 MB55′（解 P1205 + P1202）· 「去店铺」直达扩店 + 极端数值下的常客/喜好入口。

  两条事各钉住「结构性证据」，不抄整句原文：
    ① P1205：店铺页扩店段挂锚点 → panels 带锚点打开（等 paint 完再滚 scrollTop，不用
       scrollIntoView）→ main 的打烊单去店铺接线走带锚点那个入口。
    ② P1202：顶栏 data-tight 时那格被 CSS 收起后，另有一枚只在 tight 显示的紧凑入口
       （常客 N / 喜好 X/Y），点它开图鉴；图鉴自己的「口味喜好」段也补一行常客数。
*/
import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { createInitialState } from "../src/sim/state";
import { anchorScrollTop } from "../src/ui/panels";
import { collectionHtml } from "../src/ui/panels/collection";
import { shopHtml } from "../src/ui/panels/shop";

const GAME = new URL("..", import.meta.url);
const read = (rel: string): string => readFileSync(new URL(rel, GAME), "utf8");

const PANELS_TS = read("src/ui/panels.ts");
const SHOP_TS = read("src/ui/panels/shop.ts");
const COLLECTION_TS = read("src/ui/panels/collection.ts");
const HUD_TS = read("src/ui/hud.ts");
const MAIN_TS = read("src/main.ts");
const RESP_CSS = read("src/ui/hud.responsive.css");

/** 去掉 // 行注释与 /* *\/ 块注释，剩下的才是「会执行的代码」。 */
function stripComments(src: string): string {
  return src.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/[^\n]*/g, "$1");
}

function cssBlock(css: string, opener: string): string {
  const i = css.indexOf(opener);
  if (i < 0) return "";
  const j = css.indexOf("\n}", i);
  return j < 0 ? css.slice(i) : css.slice(i, j + 2);
}

describe("P1205 · 带锚点打开店铺页（只滚 scrollTop，不用 scrollIntoView）", () => {
  it("anchorScrollTop：扣掉顶部留白，并把目标夹到 [0, max]", () => {
    // 锚点在容器顶下 208px（舞台 px，scale=1）→ 滚 200（扣 8 留白）
    expect(anchorScrollTop(100, 308, 0, 1000, 1)).toBe(200);
    // 已经在当前滚动位之下：以现有 scrollTop 为基准加
    expect(anchorScrollTop(100, 308, 50, 1000, 1)).toBe(250);
    // 锚点就在顶上方 → 不滚成负数
    expect(anchorScrollTop(100, 100, 0, 1000, 1)).toBe(0);
    // 屏幕 px 与布局 px 差一个缩放（rect.width ÷ clientWidth）
    expect(anchorScrollTop(100, 300, 0, 1000, 0.5)).toBe(392);
    // 不允许滚过 max
    expect(anchorScrollTop(100, 900, 0, 120, 1)).toBe(120);
    // scale 为 0 时当 1 处理（不除 0）
    expect(anchorScrollTop(100, 308, 0, 1000, 0)).toBe(200);
  });

  it("店铺页扩店段挂着 data-anchor=\"shop-expand\"，且就在「店面 · 座位」抬头那一块", () => {
    const s = createInitialState("mb55-test", 52);
    const html = shopHtml(s, "");
    const anchor = html.indexOf('data-anchor="shop-expand"');
    expect(anchor).toBeGreaterThan(0);
    const head = html.indexOf("店面 · 座位");
    expect(head).toBeGreaterThan(anchor);
    expect(head - anchor).toBeLessThan(400);
    expect(html.indexOf('data-act="buildexpand"')).toBeGreaterThan(head);
    // 源码里锚点和抬头是同一个 .sec
    expect(SHOP_TS).toContain('data-anchor="shop-expand"');
  });

  it("panels：open/show 接住第二参、渲染完再按锚点滚 scrollTop；新代码没有 scrollIntoView", () => {
    expect(PANELS_TS).toContain("const show = (tab: PanelTab, anchor?: string): void =>");
    expect(PANELS_TS).toContain("const open = (tab: PanelTab, anchor?: string): void =>");
    expect(PANELS_TS).toContain("pendingAnchor");
    expect(PANELS_TS).toContain("applyPendingAnchor();");
    expect(PANELS_TS).toContain("scroller.scrollTop = anchorScrollTop(");
    // 真正在滚的是 .modalbody
    expect(PANELS_TS).toContain('wrap.querySelector<HTMLElement>(".modalbody")');
    // MB70′ P1278：data-beat-open 也不再 scrollIntoView（那会把 #hud/#stage/body 一起滚走），
    // 改成只设 .modalbody 的 scrollTop + focus({preventScroll:true})。剥掉注释后全文 0 处。
    const code = stripComments(PANELS_TS);
    const hits = code.match(/\.scrollIntoView\(/g) ?? [];
    expect(hits.length).toBe(0);
    expect(code).toContain("first.focus({ preventScroll: true })");
    expect(code).toContain("scroller.scrollTop = anchorScrollTop(");
    const beatAt = code.indexOf('if (t.closest("[data-beat-open]"))');
    expect(beatAt).toBeGreaterThan(0);
    expect(code.slice(beatAt, beatAt + 1200)).toContain("anchorScrollTop(");
    expect(PANELS_TS).toContain('`[data-anchor="${name}"]`');
  });

  it("main：打烊单「去店铺 ↳」带锚点打开店铺页（且保留老字面 p.open(\"shop\")）", () => {
    const i = MAIN_TS.indexOf("onDayGotoShop:");
    expect(i).toBeGreaterThan(0);
    const seg = MAIN_TS.slice(i, i + 700);
    expect(seg).toContain('p.open("shop")');
    expect(seg).toContain('("shop", "shop-expand")');
  });
});

describe("P1202 · data-tight 时「常客 / 喜好」在别处还有入口", () => {
  it("图鉴页的口味喜好段多一行「常客 N」", () => {
    const s = createInitialState("mb55-collection", 52);
    s.regulars = {
      a: { visits: 3, satSum: 90, likeHits: 999999, giftCount: 0, lastDay: 0 },
      b: { visits: 2, satSum: 60, likeHits: 999999, giftCount: 0, lastDay: 0 },
    } as never;
    const html = collectionHtml(s);
    expect(COLLECTION_TS).toContain("favoriteArchetypes(s)");
    expect(html).toContain("data-collection-regs");
    expect(html).toMatch(/常客\s*2\s*位/);
    // 原「口味喜好」段还在
    expect(html).toMatch(/口味喜好\s*\d+\/\d+/);
  });

  it("hud 模板里有一枚 [data-regs-jump]（在顶栏里、员工格之前），只走 onOpenTab 委托", () => {
    expect(HUD_TS).toContain('class="regsjump" data-regs-jump');
    const jump = HUD_TS.indexOf("data-regs-jump");
    expect(jump).toBeGreaterThan(HUD_TS.indexOf("data-regs-stat"));
    expect(jump).toBeLessThan(HUD_TS.indexOf("data-staffn"));
    expect(HUD_TS).toContain('[data-regs-jump]');
    expect(HUD_TS).toContain('regsJump.addEventListener("click", () => opts.onOpenTab?.("collection"))');
    // 数值来源与顶栏那格同一套
    expect(HUD_TS).toContain("el.regsJumpN.textContent = String(regsN);");
    expect(HUD_TS).toContain("el.regsJumpLikes.textContent = likesTxt;");
  });

  it("CSS：常态藏、tight 才显；摆位绝对定位（不占顶栏宽度）；老两条字面仍原样在", () => {
    const blk = cssBlock(RESP_CSS, "@media (min-height: 501px)");
    expect(blk).toContain("#topbar .regsjump { display: none; }");
    expect(blk).toContain("#topbar[data-tight] .regsjump {");
    const rule = blk.slice(blk.indexOf("#topbar[data-tight] .regsjump {"));
    const end = rule.indexOf("}");
    const body = rule.slice(0, end);
    expect(body).toMatch(/display:\s*inline-flex/);
    expect(body).toMatch(/position:\s*absolute/);
    expect(body).toMatch(/right:\s*4px/);
    expect(body).toMatch(/pointer-events:\s*auto/);
    // mb52.test 钉着的两条字面仍原样（mb52.test 自己也会再核一遍）
    expect(blk).toContain("#topbar[data-tight] .stat[data-regs-stat] { display: none; }");
  });
});
