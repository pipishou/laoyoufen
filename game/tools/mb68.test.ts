/**
 * 批 MB68′（副窗3 · P1283）· 打烊单脚 `.dayfoot``「宽屏掉行」的单测。
 *
 * 背景：MB52′ 的两行网格只写在 `@media (max-width: 420px)` 里；430/480/540/667×375/768/820
 * 这些宽度还走旧 flex —— `现金 + 门路 + 去店铺 ↳ + 收工 ›` 排不进一行，quiet 与 next 不同行、
 * next 掉到左块下面。MB67′ 把判据改成读 noWrap 后，430×932 / 768×1024 在多视口里判红。
 *
 * 本批把「两行网格」的启用上限从 420 扩到 900（只搬覆盖、不动基样式与按钮 44 地板），
 * 并用 `tools/gate/mb68_probe.py` 在 WebKit 真界面量了 13 个宽度 × 改前/改后/两次消融。
 * 下面这些数字都是 2026-12-18 的真实读数（game/data/evidence/mb68-2026-12-18/widths_*.json）。
 */
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const HERE = dirname(fileURLToPath(import.meta.url));
const GAME = resolve(HERE, "..");
const ROOT = resolve(GAME, "..");
const read = (rel: string): string => readFileSync(resolve(ROOT, rel), "utf8").replace(/\r\n/g, "\n");
const CSS = read("game/src/ui/hud.css");
const PROBE = read("tools/gate/mb68_probe.py");

const EV = "game/data/evidence/mb68-2026-12-18";
type Metrics = { ok: boolean; noWrap: boolean; drop: boolean; oneLine: boolean; layout: string; height: number };
type Readout = {
  display?: string;
  gtc?: string;
  gtr?: string;
  flexWrap?: string;
  mq?: { w420: boolean };
  foot?: { w: number; h: number };
  quiet?: { x: number; y: number; w: number; h: number };
  next?: { x: number; y: number; w: number; h: number };
};
type Row = { viewport: number[]; read: Readout; metrics: Metrics; pageerrors: string[]; error?: string };
type Widths = { engine: string; tag: string; mutate: string | null; widths: Record<string, Row>; summary: { total: number; ok: number; drop: string[]; noWrapFalse: string[] } };

const BEFORE: Widths = JSON.parse(read(`${EV}/widths_before.json`));
const AFTER: Widths = JSON.parse(read(`${EV}/widths_after.json`));
const MUT_FLEX: Widths = JSON.parse(read(`${EV}/widths_mutate_flex.json`));
const MUT_COL: Widths = JSON.parse(read(`${EV}/widths_mutate_column.json`));

const WIDTHS_13 = [
  "320x640", "375x667", "390x844", "393x852", "430x932", "480x800", "540x800",
  "600x800", "667x375", "768x1024", "820x1180", "1024x768", "1440x900",
];
/** 改前 flex 排不下、按钮掉行的 6 档（430 → 820）。 */
const DROP_BEFORE = ["430x932", "480x800", "540x800", "667x375", "768x1024", "820x1180"];

/** 找「让 .dayfoot 变 grid」的那条 @media 的头部整行（复合查询）。 */
function gridMediaLine(css: string): string | null {
  const m = /\.dayfoot\s*\{\s*display:\s*grid;/.exec(css);
  if (!m) return null;
  const at = css.lastIndexOf("@media", m.index);
  if (at < 0) return null;
  const lineEnd = css.indexOf("{", at);
  return css.slice(at, lineEnd).replace(/\s+/g, " ").trim();
}

/** 找「.dayfoot 基样式」（不在任何 @media 里的那一段）文本。 */
function baseDayfootRule(css: string): string | null {
  const m = /(^|\n)\.dayfoot\s*\{[^}]*\}/.exec(css);
  return m ? m[0] : null;
}

describe("MB68′ 打烊单脚宽屏 · CSS 合同（hud.css）", () => {
  it("两行网格是复合查询：≤420 原样 + ≤900 且高≥401（≥最宽破坏档 820、< 桌面单行 1024）+ 横屏 ≥667 且高≤400", () => {
    expect(gridMediaLine(CSS)).toBe(
      "@media (max-width: 420px), (max-width: 900px) and (min-height: 401px), " +
      "(min-width: 667px) and (max-width: 900px) and (max-height: 400px)",
    );
    // 宽 421–666 的矮屏（568×320）不启用网格 —— 保住 mb28c 的 h_discriminative 判别样本
    const line = gridMediaLine(CSS)!;
    expect(line).not.toMatch(/max-width: 666px/);
    expect(line).not.toMatch(/\(min-width: 421px\)/);
  });

  it("复合块里 grid 的列模板 / 按钮跨行规则齐全；420 块里不再留 dayfoot 的 grid 覆盖", () => {
    const i900 = CSS.indexOf("@media (max-width: 420px), (max-width: 900px) and (min-height: 401px)");
    expect(i900).toBeGreaterThan(0);
    const block = CSS.slice(i900, CSS.indexOf("/* 矮屏档", i900));
    expect(block).toContain("display: grid;");
    expect(block).toContain("grid-template-columns: max-content 1fr auto auto;");
    expect(block).toContain("grid-template-rows: auto auto;");
    expect(block).toContain(".dayfoot .daybtn.quiet {");
    expect(block).toContain("grid-row: 1 / span 2;");
    expect(block).toContain(".dayfoot .dhint {");
    expect(block).not.toContain("overflow");
    const i420 = CSS.indexOf("@media (max-width: 420px) {");
    const b420 = CSS.slice(i420, i900);
    expect(b420).not.toMatch(/\.dayfoot\s*\{[^}]*display:\s*grid/);
    // 420 的窄屏收缝仍在：gap / padding 底边 16 / dslots 4px / dcashlab 视觉隐藏
    expect(b420).toContain("gap: 4px 6px;");
    expect(b420).toContain("padding: 6px 10px 16px;");
    expect(b420).toContain("margin-left: 4px;");
    expect(b420).toContain(".dayfoot .dcashlab {");
  });

  it("基样式仍是 flex+wrap 单行形态（不用 wrap 凑合、没有在 900 块里给按钮 overflow 裁字）", () => {
    const base = baseDayfootRule(CSS);
    expect(base).not.toBeNull();
    expect(base).toContain("display: flex;");
    expect(base).toContain("flex-wrap: wrap;");
    expect(base).not.toContain("overflow");
  });
});

describe("MB68′ 13 宽度真读数（WebKit · preview 4254 · 2026-12-18）", () => {
  it("改前：7/13 过，掉行的正是 6 档（430…820）；430/768 走旧 flex、安静/收工不同行", () => {
    expect(BEFORE.engine).toBe("webkit");
    expect(BEFORE.summary.total).toBe(13);
    expect(BEFORE.summary.ok).toBe(7);
    expect(BEFORE.summary.drop).toEqual(DROP_BEFORE);
    expect(Object.keys(BEFORE.widths)).toEqual(WIDTHS_13);
    const r430 = BEFORE.widths["430x932"];
    expect(r430.read.display).toBe("flex");
    expect(r430.metrics.ok).toBe(false);
    expect(r430.metrics.noWrap).toBe(false);
    expect(Math.abs((r430.read.next!.y ?? 0) - (r430.read.quiet!.y ?? 0))).toBeGreaterThan(40);
    const r768 = BEFORE.widths["768x1024"];
    expect(r768.metrics.drop).toBe(true);
    expect(r768.metrics.height).toBeGreaterThan(100);
  });

  it("改后：13/13 过，drop 为空，所有档 oneLine/noWrap 且无 pageerror", () => {
    expect(AFTER.summary.ok).toBe(13);
    expect(AFTER.summary.drop).toEqual([]);
    expect(AFTER.summary.noWrapFalse).toEqual([]);
    for (const k of WIDTHS_13) {
      const row = AFTER.widths[k];
      expect(row.pageerrors, k).toEqual([]);
      expect(row.error, k).toBeUndefined();
      expect(row.metrics.ok, k).toBe(true);
      expect(row.metrics.noWrap, k).toBe(true);
      expect(row.metrics.oneLine, k).toBe(true);
      expect(row.metrics.drop, k).toBe(false);
    }
  });

  it("改后的 430/768/820/480/540/667×375 走两行网格：quiet 与 next 同行（差 ≤1px）、按钮各跨两行、脚高 ≤66", () => {
    for (const k of DROP_BEFORE) {
      const row = AFTER.widths[k];
      expect(row.read.display, k).toBe("grid");
      expect(row.metrics.layout, k).toBe("stacked-cols");
      const q = row.read.quiet!;
      const n = row.read.next!;
      expect(Math.abs(n.y - q.y), k).toBeLessThanOrEqual(1);
      expect(q.h, k).toBeGreaterThanOrEqual(44);
      expect(n.h, k).toBeGreaterThanOrEqual(44);
      expect(row.metrics.height, k).toBeLessThanOrEqual(66);
    }
    // 667×375（横屏）改前脚高 97.6 → 改后 51.9
    expect(BEFORE.widths["667x375"].metrics.height).toBeGreaterThan(90);
    expect(AFTER.widths["667x375"].metrics.height).toBeLessThan(60);
  });

  it("≤420 的窄屏读数逐位不变；>900 的 1024/1440 桌面单行形态未被动过（仍 flex / row，高度同）", () => {
    for (const k of ["320x640", "375x667", "390x844", "393x852"]) {
      expect(AFTER.widths[k].metrics.height, k).toBe(BEFORE.widths[k].metrics.height);
      expect(AFTER.widths[k].metrics.height <= 60, k).toBe(true);
      expect(AFTER.widths[k].read.display, k).toBe("grid");
    }
    for (const k of ["1024x768", "1440x900"]) {
      expect(AFTER.widths[k].read.display, k).toBe("flex");
      expect(AFTER.widths[k].metrics.layout, k).toBe("row");
      expect(AFTER.widths[k].metrics.height, k).toBe(BEFORE.widths[k].metrics.height);
      expect(AFTER.widths[k].metrics.ok, k).toBe(true);
    }
  });

  it("=900 边界档 600×800 落进网格（改前 flex row 过 → 改后 grid 仍过、脚高同 65.6）", () => {
    expect(BEFORE.widths["600x800"].read.display).toBe("flex");
    expect(AFTER.widths["600x800"].read.display).toBe("grid");
    expect(AFTER.widths["600x800"].metrics.ok).toBe(true);
    expect(AFTER.widths["600x800"].metrics.height).toBe(BEFORE.widths["600x800"].metrics.height);
  });
});

describe("MB68′ 消融红样（--mutate 打回旧排法，必红）", () => {
  it("--mutate flex：5/13 过，掉行 8 档（含 320…393 与 430/480/768/820）—— 修复的红样在", () => {
    expect(MUT_FLEX.mutate).toBe("flex");
    expect(MUT_FLEX.summary.ok).toBe(5);
    expect(MUT_FLEX.summary.drop.length).toBe(8);
    for (const k of ["320x640", "393x852", "430x932", "480x800", "768x1024", "820x1180"]) {
      expect(MUT_FLEX.widths[k].metrics.ok, k).toBe(false);
      expect(MUT_FLEX.widths[k].metrics.noWrap, k).toBe(false);
      expect(MUT_FLEX.widths[k].read.display, k).toBe("flex");
    }
  });

  it("--mutate column：0/13 过，13 档全掉行 —— 判据不是恒真", () => {
    expect(MUT_COL.mutate).toBe("column");
    expect(MUT_COL.summary.ok).toBe(0);
    expect(MUT_COL.summary.drop.length).toBe(13);
    for (const k of WIDTHS_13) expect(MUT_COL.widths[k].metrics.ok, k).toBe(false);
  });
});

describe("MB68′ 探针合同（mb68_probe.py）", () => {
  it("13 个宽度与任务书一致；两把消融都在；WebKit 真界面；退出码按 ok 判", () => {
    for (const k of WIDTHS_13) {
      const [w, h] = k.split("x");
      expect(PROBE).toContain(`(${w}, ${h})`);
    }
    expect(PROBE).toContain('"flex": ".dayfoot{display:flex!important;}"');
    expect(PROBE).toContain('"column":');
    expect(PROBE).toContain("pw.webkit.launch()");
    expect(PROBE).toContain("return code");
    expect(PROBE).toContain('"noWrapFalse"');
    expect(PROBE).toContain("pageerror");
    // 判据键与 ios_probe.py / mb67.test.ts 同构
    expect(PROBE).toContain("btnsSameRow");
    expect(PROBE).toContain("btnsSpan");
    expect(PROBE).toContain("stackedCols");
    expect(PROBE).toContain("noWrap");
  });
});
