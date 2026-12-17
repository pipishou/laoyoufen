/*
  批 MB59′（解 P1218 / P1219 / P1220 / P1221 / P1222）· 直达与紧凑补全。

  每一条钉「结构性证据」：
    P1218  Panels.open 接口开第二参 anchor；main.ts 无 as 断言，直接 p.open("shop", "shop-expand")；
           旧字面 p.open("shop") 仍在（mb52.test / mb55.test 钉着）。
    P1219  compact（@media max-height:500px）块里也有 .regsjump 的显形规则（常态藏、tight 才显）。
    P1220  hud 打烊单模板有 [data-day-note-shop]，只在日注含「店铺页的」时显形，
           点击走 onDayGotoShop（关单 + 带锚点开店铺页）。
    P1221  极端态夹具抽成 game/tools/fixtures/extreme-topbar.json，本文件 import，
           并核对 mb55_probe.py 内联 JS 数值一致、mb59_probe.py 读同一份 JSON。
    P1222  图鉴页「常客 N 位」是可见文本（不是只有 title）。
*/
import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { createInitialState } from "../src/sim/state";
import { collectionHtml } from "../src/ui/panels/collection";
import EXTREME from "./fixtures/extreme-topbar.json";

const GAME = new URL("..", import.meta.url);
const read = (rel: string): string => readFileSync(new URL(rel, GAME), "utf8");

const TYPES_TS = read("src/ui/panels/types.ts");
const PANELS_TS = read("src/ui/panels.ts");
const MAIN_TS = read("src/main.ts");
const HUD_TS = read("src/ui/hud.ts");
const RESP_CSS = read("src/ui/hud.responsive.css");
const MB55_PROBE = read("../tools/gate/mb55_probe.py");
const MB59_PROBE = read("../tools/gate/mb59_probe.py");

function cssBlock(css: string, opener: string): string {
  const i = css.indexOf(opener);
  if (i < 0) return "";
  const j = css.indexOf("\n}", i);
  return j < 0 ? css.slice(i) : css.slice(i, j + 2);
}

describe("P1218 · Panels.open(tab, anchor?) 接口开第二参，main 去掉断言", () => {
  it("types.ts 的 Panels.open 声明带 anchor 第二参", () => {
    expect(TYPES_TS).toContain("open(tab: PanelTab, anchor?: string): void;");
    expect(PANELS_TS).toContain("const open = (tab: PanelTab, anchor?: string): void =>");
  });

  it("main.ts 不再有 as (tab: PanelTab 之类的就地断言，直接带锚点调用", () => {
    expect(MAIN_TS).not.toContain("as (tab: PanelTab");
    expect(MAIN_TS).toContain('p.open("shop", "shop-expand")');
  });

  it("mb52.test / mb55.test 钉着的旧字面 p.open(\"shop\") 仍在 onDayGotoShop 段内", () => {
    const i = MAIN_TS.indexOf("onDayGotoShop:");
    expect(i).toBeGreaterThan(0);
    const seg400 = MAIN_TS.slice(i, i + 400);
    const seg700 = MAIN_TS.slice(i, i + 700);
    expect(seg400).toContain("ackDayReport(state)");
    expect(seg400).toContain('p.open("shop")');
    expect(seg700).toContain('p.open("shop")');
    expect(seg700).toContain('("shop", "shop-expand")');
  });
});

describe("P1219 · compact（矮横屏）块里也有 .regsjump 的显形规则", () => {
  const compact = cssBlock(RESP_CSS, "@media (max-height: 500px) {");

  it("compact 块：常态藏，tight 才显，且绝对定位 + pointer-events:auto", () => {
    expect(compact).toContain("#topbar .regsjump { display: none; }");
    const at = compact.indexOf("#topbar[data-tight] .regsjump {");
    expect(at).toBeGreaterThan(0);
    const body = compact.slice(at, compact.indexOf("}", at));
    expect(body).toMatch(/display:\s*inline-flex/);
    expect(body).toMatch(/position:\s*absolute/);
    expect(body).toMatch(/right:\s*4px/);
    expect(body).toMatch(/pointer-events:\s*auto/);
    expect(body).toMatch(/z-index:\s*40/);
  });

  it("normal（min-height:501px）块里的旧规则原样还在", () => {
    const normal = cssBlock(RESP_CSS, "@media (min-height: 501px)");
    expect(normal).toContain("#topbar .regsjump { display: none; }");
    expect(normal).toContain("#topbar[data-tight] .regsjump {");
    expect(normal).toContain("#topbar[data-tight] .stat[data-regs-stat] { display: none; }");
  });
});

describe("P1220 · 打烊单「店铺页的…」旁有可点入口 [data-day-note-shop]", () => {
  it("hud 模板有隐藏的 data-day-note-shop 按钮，文案在「去店铺看 ↳」", () => {
    expect(HUD_TS).toContain('data-day-note-shop hidden>去店铺看 ↳');
    expect(HUD_TS).toContain('const dayNoteShop = dayWrap.querySelector("[data-day-note-shop]")');
  });

  it("paintDayNote 只在日注含「店铺页的」时显形；点击走 onDayGotoShop", () => {
    expect(HUD_TS).toContain('dayNoteShop.hidden = !text.includes("店铺页的");');
    expect(HUD_TS).toContain('if (t.closest("[data-day-note-shop]")) opts.onDayGotoShop?.();');
    // 老的那条（MB52′）字面不动
    expect(HUD_TS).toContain('if (t.closest("[data-day-goto-shop]")) opts.onDayGotoShop?.();');
  });
});

describe("P1221 · 极端顶栏夹具沉淀成共享 JSON", () => {
  it("夹具数值与 mb55_probe.py 内联 SET_EXTREME_JS 一致", () => {
    expect(EXTREME.shopName).toBe("五里亭老友粉店");
    expect(EXTREME.cash).toBe(1234567);
    expect(EXTREME.reputation).toBe(9.9);
    expect(EXTREME.todayCustomers).toBe(999);
    expect(EXTREME.capacity).toBe(999);
    expect(EXTREME.likes).toBe(72);
    expect(EXTREME.regulars).toBe(15);
    expect(EXTREME.roster).toBe(12);
    expect(MB55_PROBE).toContain(`s.shopName = '${EXTREME.shopName}';`);
    expect(MB55_PROBE).toContain(`s.cash = ${EXTREME.cash};`);
    expect(MB55_PROBE).toContain(`s.reputation = ${EXTREME.reputation};`);
    expect(MB55_PROBE).toContain(`s.todayCustomers = ${EXTREME.todayCustomers};`);
    expect(MB55_PROBE).toContain(`s.capacity = ${EXTREME.capacity};`);
    expect(MB55_PROBE).toContain(`for (let i = 0; i < ${EXTREME.regulars}; i++)`);
    expect(MB55_PROBE).toContain(`for (let i = 0; i < ${EXTREME.roster}; i++)`);
    expect(MB55_PROBE).toContain('mb55like');
    expect(MB55_PROBE).toContain("likeHits: 999999");
  });

  it("mb59_probe.py 读同一份 fixtures/extreme-topbar.json（不另写一份数字）", () => {
    expect(MB59_PROBE).toContain("fixtures");
    expect(MB59_PROBE).toContain("extreme-topbar.json");
    expect(MB59_PROBE).toContain("json.loads");
  });
});

describe("P1222 · 图鉴页「常客 N 位」是可见文本，不是只有 title", () => {
  it("collectionHtml 输出可见的「常客 N 位」句子（无 title-only）", () => {
    const s = createInitialState("mb59-collection", 52);
    const html = collectionHtml(s);
    expect(html).toContain("data-collection-regs");
    expect(html).toMatch(/常客\s*0\s*位/);
    expect(html).toContain("他就常来，回访更勤");
    // 不是把说明塞进 title 属性
    expect(html).not.toMatch(/data-collection-regs[^>]*title=/);
  });
});
