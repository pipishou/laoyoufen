import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";
import { guideOverlap, placeGuide, type GuideBox } from "../src/ui/guide";

/**
 * 批 MB24′（副窗1）结构契约：引导卡让位（P948）。
 *
 * 这批真正的产品逻辑是一个**纯函数** `placeGuide()`：输入卡片尺寸、可用区、
 * 不许压的盒子，输出落点。所以单测一半是纯函数（能跑出真数字），另一半是
 * 结构断言（钉住「C++ 那套算式没被挪回事件处理里」「底栏必须进 avoid」）。
 *
 * 坐标一律舞台 px（`#hud` 坐标系、`transform: scale()` 之外）。
 */

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..");

function src(rel: string): string {
  return readFileSync(resolve(ROOT, rel), "utf8").replace(/\r\n/g, "\n");
}

const GUIDE = src("src/ui/guide.ts");
const CSS = src("src/ui/guide.css");

/** 1440×900 实测反推的舞台布局（1024×768 舞台） */
const RIGHT: GuideBox = { x: 840, y: 62, w: 176, h: 586 };
const LEFT: GuideBox = { x: 8, y: 62, w: 176, h: 320 };
const COOK: GuideBox = { x: 8, y: 396, w: 176, h: 138 };
const FLOAT: GuideBox = { x: 584, y: 64, w: 190, h: 170 };
const TRAY: GuideBox = { x: 200, y: 498, w: 628, h: 164 };
const AREA: GuideBox = { x: 6, y: 6, w: 1012, h: 756 };

function overlapsAny(r: GuideBox, avoid: GuideBox[], pad = 0): boolean {
  return avoid.some((b) => guideOverlap(r, b, pad));
}

describe("placeGuide：给引导卡找不被动作区压住的位置", () => {
  it("1440×900 那套盒子：找到的落点不压任何一块，且落在可用区内", () => {
    const avoid = [RIGHT, LEFT, COOK, FLOAT, TRAY];
    const p = placeGuide({ guide: { w: 300, h: 181 }, area: AREA, avoid, prefer: { x: 714, y: 491 } });
    expect(p.ok).toBe(true);
    expect(p.x).toBeGreaterThanOrEqual(AREA.x);
    expect(p.y).toBeGreaterThanOrEqual(AREA.y);
    expect(p.x + p.w).toBeLessThanOrEqual(AREA.x + AREA.w);
    expect(p.y + p.h).toBeLessThanOrEqual(AREA.y + AREA.h);
    expect(overlapsAny({ x: p.x, y: p.y, w: p.w, h: p.h }, avoid)).toBe(false);
  });

  it("首选位置本来就空着：原样保留（换阶段时卡片不乱跳）", () => {
    const avoid = [RIGHT];
    const prefer = { x: 300, y: 120 };
    const p = placeGuide({ guide: { w: 300, h: 180 }, area: AREA, avoid, prefer });
    expect(p.ok).toBe(true);
    expect([p.x, p.y]).toEqual([300, 120]);
  });

  it("与 avoid 至少隔开 gap（默认 8）", () => {
    const avoid = [RIGHT];
    const p = placeGuide({ guide: { w: 300, h: 181 }, area: AREA, avoid, prefer: { x: 714, y: 491 } });
    const gap = Math.min(Math.abs(p.x + p.w - RIGHT.x), Math.abs(p.y + p.h - RIGHT.y), Math.abs(p.x - (RIGHT.x + RIGHT.w)));
    expect(gap).toBeGreaterThanOrEqual(8);
  });

  it("屏幕挤到放不下：把尺寸夹进可用区，绝不返回越界坐标", () => {
    const tiny: GuideBox = { x: 6, y: 6, w: 330, h: 240 };
    const p = placeGuide({ guide: { w: 300, h: 344 }, area: tiny, avoid: [{ x: 250, y: 6, w: 90, h: 240 }], step: 4 });
    expect(p.x).toBeGreaterThanOrEqual(6);
    expect(p.y).toBeGreaterThanOrEqual(6);
    expect(p.x + p.w).toBeLessThanOrEqual(tiny.x + tiny.w);
    expect(p.y + p.h).toBeLessThanOrEqual(tiny.y + tiny.h);
    // 要么不压，要么如实标 ok=false（调用方据此缩宽度）
    if (p.ok) expect(overlapsAny({ x: p.x, y: p.y, w: p.w, h: p.h }, [{ x: 250, y: 6, w: 90, h: 240 }])).toBe(false);
    else expect(p.ok).toBe(false);
  });

  it("同输入同输出（确定性），且避让空列表时等于首选点", () => {
    const a = placeGuide({ guide: { w: 300, h: 181 }, area: AREA, avoid: [RIGHT], prefer: { x: 500, y: 300 } });
    const b = placeGuide({ guide: { w: 300, h: 181 }, area: AREA, avoid: [RIGHT], prefer: { x: 500, y: 300 } });
    expect(a).toEqual(b);
    const c = placeGuide({ guide: { w: 300, h: 181 }, area: AREA, avoid: [], prefer: { x: 500, y: 300 } });
    expect([c.x, c.y]).toEqual([500, 300]);
  });

  it("guideOverlap 的语义：贴边不算压、隔开 pad 才算", () => {
    const a: GuideBox = { x: 0, y: 0, w: 100, h: 100 };
    expect(guideOverlap(a, { x: 100, y: 0, w: 100, h: 100 })).toBe(false);
    expect(guideOverlap(a, { x: 99, y: 0, w: 100, h: 100 })).toBe(true);
    expect(guideOverlap(a, { x: 104, y: 0, w: 100, h: 100 }, 8)).toBe(true);
    expect(guideOverlap(a, { x: 108, y: 0, w: 100, h: 100 }, 8)).toBe(false);
  });
});

describe("引导卡结构契约（防止算式被挪回事件处理里）", () => {
  it("夹位走纯函数 placeGuide()，avoid 名单里必须有 #right 与底栏", () => {
    expect(GUIDE).toContain("export function placeGuide(");
    expect(GUIDE).toContain("placeGuide({ guide:");
    expect(GUIDE).toContain('"#right"');
    expect(GUIDE).toContain("#phone-dock");
    // 底栏是 fixed + z-index 9000，必须先进「可用区剪裁」再进 avoid
    expect(GUIDE).toContain("dockTop");
  });

  it("落点写 left/top 并清掉 right/bottom，否则 CSS 的 right:10px 会把卡片拽回右栏", () => {
    expect(GUIDE).toContain('wrap.style.left = `${placed!.x}px`');
    expect(GUIDE).toContain('wrap.style.top = `${placed!.y}px`');
    expect(GUIDE).toContain('wrap.style.right = "auto"');
    expect(GUIDE).toContain('wrap.style.bottom = "auto"');
    expect(GUIDE).toContain("data-guide-placed");
  });

  it("paint 与 resize 都会重算（换阶段高度变了要重夹）", () => {
    expect(GUIDE).toContain("relayout();");
    expect(GUIDE).toContain('window.addEventListener("resize"');
    expect(GUIDE.match(/relayout\(/g)!.length).toBeGreaterThanOrEqual(2);
  });

  it("CSS 没被这批改坏：`.guide` 仍压在面板之上（z-index 走 --z-guide=72）与描边，`.gbtn` 仍有 44 地板", () => {
    // 批 MB62′（P1238）：z-index 72 改走 var(--z-guide)，数值不变
    expect(CSS).toMatch(/\.guide\{[^}]*z-index:var\(--z-guide\)/);
    expect(CSS).toContain(".guide .gbtn{");
    expect(CSS).toMatch(/\.guide \.gbtn\{[^}]*min-height: max\(44px, calc\(44px \* var\(--stage-inv, 1\)\)\)/);
  });
});
