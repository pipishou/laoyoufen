/**
 * 批 MB67′（副窗3 · P1272）· 打烊单脚「一行」判据重立的单测。
 *
 * 背景：ios_probe 的 dayfoot_one_line 旧判据要 overlapCS > 0 && overlapSB > 0
 * （现金 / 门路 / 按钮同一横行）。MB52′（f314aef4）在 @media (max-width: 420px) 里
 * 有意把 ≤420 窄屏改成两行网格：左列「现金 / 门路」竖叠同列、右两颗按钮并排跨两行
 * → 旧判据在 393×852 上必然红（overlapCS = -6）。那是判据过期，不是布局回归。
 *
 * 本批把判据改成读 noWrap：两种排法（窄屏 stacked-cols / 宽屏 row）都算过，
 * 唯一判红的是「掉行」——按钮掉到块下面、按钮自己不在同一行、按钮压住左块、按钮纵向没跨住左块。
 * 下面这些向量都是 2026-12-18 WebKit 真读数（见 game/data/evidence/mb67-2026-12-18/ios_multi/ios_probe.json）。
 */
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const HERE = dirname(fileURLToPath(import.meta.url));
const GAME = resolve(HERE, "..");
const ROOT = resolve(GAME, "..");
const read = (rel: string): string => readFileSync(resolve(ROOT, rel), "utf8").replace(/\r\n/g, "\n");
const PROBE = read("tools/gate/ios_probe.py");

/** 屏幕坐标盒：x/y 左上 + w/h（与 ios_probe MEASURE 的 box() 同形）。 */
type Box = { x: number; y: number; w: number; h: number };
type Edges = { left: number; right: number; top: number; bottom: number };

const edges = (b: Box): Edges => ({ left: b.x, right: b.x + b.w, top: b.y, bottom: b.y + b.h });

/** 与 ios_probe.py MEASURE 的 JS 判据同构的纯函数（inside 需要脚框，这里不含；脚框向量全在框内）。 */
function footNoWrap(cash: Box, slots: Box, quiet: Box | null, next: Box) {
  const c = edges(cash);
  const s = edges(slots);
  const b = edges(next);
  const q = quiet ? edges(quiet) : null;
  const btns = q ? [q, b] : [b];
  const overlapCS = Math.min(c.bottom, s.bottom) - Math.max(c.top, s.top);
  const sameRowCS = overlapCS > 0 && Math.abs(c.top - s.top) <= 3;
  const stackedCols = s.top >= c.bottom - 1 && Math.abs(s.left - c.left) <= 2;
  const blockRight = Math.max(c.right, s.right);
  const blockTop = Math.min(c.top, s.top);
  const blockBottom = Math.max(c.bottom, s.bottom);
  const btnsSameRow = btns.every((x) => Math.abs(x.top - btns[0].top) <= 1) && (!q || q.right <= b.left + 0.5);
  const clearBtns = btns.every((x) => blockRight <= x.left + 0.5);
  const btnsSpan = btns.every((x) => x.top <= blockTop + 6 && x.bottom >= blockBottom - 6);
  const layout = stackedCols ? "stacked-cols" : sameRowCS ? "row" : "other";
  return {
    overlapCS,
    sameRowCS,
    stackedCols,
    btnsSameRow,
    clearBtns,
    btnsSpan,
    noWrap: (stackedCols || sameRowCS) && btnsSameRow && clearBtns && btnsSpan,
    layout,
  };
}

// ---- 真读数向量（WebKit · preview 4254 · 2026-12-18） ----
// 393×852：两行网格（MB52′ 有意设计）。cash/slots 竖向同列 x=62.1；quiet+next 并排 y=551.8、各跨两行。
const V393 = {
  cash: { x: 62.1, y: 553.4, w: 58, h: 16.4 },
  slots: { x: 62.1, y: 575.8, w: 58, h: 18.4 },
  quiet: { x: 167.4, y: 551.8, w: 86.1, h: 44 },
  next: { x: 257.5, y: 551.8, w: 73.4, h: 44 },
};
// 320×640：更窄，同样两行网格。
const V320 = {
  cash: { x: 50.5, y: 450.7, w: 57.7, h: 16.7 },
  slots: { x: 50.5, y: 473, w: 57.7, h: 18.3 },
  quiet: { x: 117.9, y: 449, w: 80.6, h: 44 },
  next: { x: 201.9, y: 449, w: 67.6, h: 44 },
};
// 390×844：同上。
const V390 = {
  cash: { x: 61.6, y: 559.3, w: 58, h: 16.3 },
  slots: { x: 61.6, y: 581.6, w: 58, h: 18.3 },
  quiet: { x: 165.3, y: 557.6, w: 85.8, h: 44 },
  next: { x: 255.2, y: 557.6, w: 73.1, h: 44 },
};
// 430×932：>420 走旧 flex，按钮「掉行」（quiet 与 next 不在同一行、next 掉到块下面）。
const V430 = {
  cash: { x: 70.9, y: 584.9, w: 89.6, h: 18.7 },
  slots: { x: 175.5, y: 584.9, w: 58.2, h: 18.7 },
  quiet: { x: 270.3, y: 572.2, w: 88.8, h: 44 },
  next: { x: 282.7, y: 619.2, w: 76.3, h: 44 },
};
// 768×1024：同上，掉行。
const V768 = {
  cash: { x: 239.3, y: 516.4, w: 86.6, h: 17.6 },
  slots: { x: 340.9, y: 516.4, w: 56.3, h: 17.6 },
  quiet: { x: 441.8, y: 503.3, w: 87, h: 44 },
  next: { x: 453.8, y: 550.3, w: 75, h: 44 },
};
// --mutate dayfoot 注入 .dayfoot{flex-direction:column} 后的读数（红样）。
const VMUT = {
  cash: { x: 169.8, y: 508.3, w: 53.3, h: 16.4 },
  slots: { x: 167.5, y: 527.4, w: 58, h: 18.4 },
  quiet: { x: 244.8, y: 548.6, w: 86.1, h: 44 },
  next: { x: 257.5, y: 595.3, w: 73.4, h: 44 },
};

describe("MB67′ 打烊单脚判据重立 · 几何逻辑（向量=WebKit 真读数）", () => {
  it.each([
    ["393×852", V393],
    ["390×844", V390],
    ["320×640", V320],
  ])("窄屏两行网格（%s）按现几何算过：stacked-cols + noWrap（旧 overlapCS>0 在这里是 -6/-6.1/-5.6）", (_tag, v) => {
    const r = footNoWrap(v.cash, v.slots, v.quiet, v.next);
    expect(r.layout).toBe("stacked-cols");
    expect(r.sameRowCS).toBe(false);
    expect(r.overlapCS).toBeLessThan(0);
    expect(r.btnsSameRow).toBe(true);
    expect(r.clearBtns).toBe(true);
    expect(r.btnsSpan).toBe(true);
    expect(r.noWrap).toBe(true);
  });

  it("宽屏旧 flex 若真的一行排干净（现金/门路同行 + 按钮同行跨住）也要算过 —— 新判据不是只认窄屏网格", () => {
    const r = footNoWrap(
      { x: 20, y: 560, w: 86, h: 18 },
      { x: 116, y: 560, w: 56, h: 18 },
      { x: 180, y: 548, w: 86, h: 44 },
      { x: 272, y: 548, w: 75, h: 44 },
    );
    expect(r.layout).toBe("row");
    expect(r.noWrap).toBe(true);
  });

  it("430×932 真读数：按钮掉行 → 判红（btnsSameRow=false 且 btnsSpan=false）", () => {
    const r = footNoWrap(V430.cash, V430.slots, V430.quiet, V430.next);
    expect(r.layout).toBe("row");
    expect(r.btnsSameRow).toBe(false);
    expect(r.btnsSpan).toBe(false);
    expect(r.noWrap).toBe(false);
  });

  it("768×1024 真读数：按钮掉行 → 判红", () => {
    const r = footNoWrap(V768.cash, V768.slots, V768.quiet, V768.next);
    expect(r.noWrap).toBe(false);
    expect(r.btnsSpan).toBe(false);
  });

  it("消融红样（--mutate dayfoot · column 强制堆叠）：三件竖着排 → 判红", () => {
    const r = footNoWrap(VMUT.cash, VMUT.slots, VMUT.quiet, VMUT.next);
    expect(r.layout).toBe("other");
    expect(r.btnsSameRow).toBe(false);
    expect(r.noWrap).toBe(false);
  });

  it("判别力补充：两颗按钮同行、但整行掉到左块下面 → 仍然判红（btnsSpan=false）", () => {
    const r = footNoWrap(
      { x: 20, y: 560, w: 58, h: 16 },
      { x: 20, y: 580, w: 58, h: 18 },
      { x: 120, y: 610, w: 86, h: 44 },
      { x: 212, y: 610, w: 73, h: 44 },
    );
    expect(r.layout).toBe("stacked-cols");
    expect(r.btnsSameRow).toBe(true);
    expect(r.btnsSpan).toBe(false);
    expect(r.noWrap).toBe(false);
  });

  it("判别力补充：按钮横向压住左块 / 两颗按钮自己不在同一行 → 判红", () => {
    const overlapBlock = footNoWrap(
      { x: 20, y: 560, w: 58, h: 16 },
      { x: 20, y: 580, w: 58, h: 18 },
      { x: 60, y: 556, w: 86, h: 44 },
      { x: 152, y: 556, w: 73, h: 44 },
    );
    expect(overlapBlock.clearBtns).toBe(false);
    expect(overlapBlock.noWrap).toBe(false);
    const btnNotSameRow = footNoWrap(
      { x: 20, y: 560, w: 58, h: 16 },
      { x: 20, y: 580, w: 58, h: 18 },
      { x: 120, y: 556, w: 86, h: 44 },
      { x: 212, y: 566, w: 73, h: 44 },
    );
    expect(btnNotSameRow.btnsSameRow).toBe(false);
    expect(btnNotSameRow.noWrap).toBe(false);
  });
});

describe("MB67′ ios_probe.py · 源码契约", () => {
  it("旧判据（overlapCS>0 && overlapSB>0 同行）已撤，改读 noWrap 且 oneLine 仍在", () => {
    expect(PROBE).not.toContain('f["overlapCS"] > 0 and f["overlapSB"] > 0');
    expect(PROBE).toContain('judge("dayfoot_one_line", bool(f) and bool(f.get("noWrap")) and bool(f.get("oneLine")),');
  });

  it("MEASURE 同时保留宽带（row）与窄带（stacked-cols）两种排法，只把掉行判红", () => {
    for (const key of [
      "const sameRowCS = overlap(c, s) > 0 && Math.abs(c.top - s.top) <= 3;",
      "const stackedCols = s.top >= c.bottom - 1 && Math.abs(s.left - c.left) <= 2;",
      "const btnsSameRow = btns.every(x => Math.abs(x.top - btns[0].top) <= 1) && (!q || q.right <= b.left + 0.5);",
      "const clearBtns = btns.every(x => blockRight <= x.left + 0.5);",
      "const btnsSpan = btns.every(x => x.top <= blockTop + 6 && x.bottom >= blockBottom - 6);",
      "noWrap: (stackedCols || sameRowCS) && btnsSameRow && clearBtns && btnsSpan && inside,",
      "layout: stackedCols ? 'stacked-cols' : (sameRowCS ? 'row' : 'other'),",
    ]) {
      expect(PROBE).toContain(key);
    }
    // 向后兼容：老字段还在（别的探针/报告在读）
    expect(PROBE).toContain("overlapCS: r1(overlap(c, s)),");
    expect(PROBE).toContain("overlapSB: r1(overlap(s, b)),");
  });

  it("--mutate dayfoot 消融开关在位：注入 column 这个坏布局，默认不加载", () => {
    expect(PROBE).toContain('ap.add_argument("--mutate", default=None, choices=sorted(MUTATE_CSS),');
    expect(PROBE).toContain('"dayfoot": ".dayfoot{display:flex!important;flex-direction:column!important;align-items:flex-start!important;}",');
    expect(PROBE).toContain("if mutate in MUTATE_CSS:");
    expect(PROBE).toContain("pg.add_style_tag(content=MUTATE_CSS[mutate])");
  });
});
