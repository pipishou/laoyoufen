/**
 * 批 MB18′ / P870：事件弹窗（z 82）必须压住首局引导卡（z 72），
 * 并且在事件弹窗开着的时候，引导卡与「? 引导」一起让位。
 *
 * 这几条守的是两件很容易被后人改回去的事：
 *   1. `.eventmodal` 原来写的是 `z-index: 60` —— 比 `.modal` 的基座（70）和引导卡（72）都低，
 *      窄屏上关叉中心 `elementFromPoint` 命中的是 `.guide .gbody`（实测 375/320 两档）。
 *   2. 只抬 z-index 只能「挡住」，玩家仍看得见遮罩底下那张卡 ⇒ 还要一条 `:has()` 让位规则。
 */
import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";

// 中文路径用 pathname 会被百分号编码，必须 fileURLToPath（批 MB11′ 踩过）
const HERE = dirname(fileURLToPath(import.meta.url));
const UI = resolve(HERE, "..", "src", "ui");

const read = (name: string): string => readFileSync(resolve(UI, name), "utf8");

/** 剥掉 CSS 注释，避免注释里提到的旧值被当成真规则（批 MB10′ 踩过）。 */
function stripComments(src: string): string {
  return src.replace(/\/\*[\s\S]*?\*\//g, "");
}

/** 取某条规则块的内容（选择器精确匹配，允许前面带 @media 外的东西）。 */
function blockOf(src: string, selector: string): string | null {
  const clean = stripComments(src);
  const re = new RegExp(selector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\\s*\\{([^{}]*)\\}", "g");
  const hits: string[] = [];
  for (let m = re.exec(clean); m; m = re.exec(clean)) hits.push(m[1]);
  return hits.length ? hits.join("\n") : null;
}

function zIndexOf(src: string, selector: string): number | null {
  const b = blockOf(src, selector);
  if (b === null) return null;
  const m = /z-index:\s*(?:var\((--[a-z0-9-]+)\)|(-?\d+))/.exec(b);
  if (!m) return null;
  if (m[2] !== undefined) return Number(m[2]);
  // 批 MB58′（P1231）：层级走 :root 的 --z-* token
  return tokenOf(hudForTokens, m[1]!);
}

let hudForTokens = "";
function tokenOf(src: string, name: string): number | null {
  const clean = stripComments(src);
  const m = new RegExp(`${name.replace(/[-]/g, "\\-")}:\\s*(-?\\d+)\\s*;`).exec(clean);
  return m ? Number(m[1]) : null;
}

describe("P870 事件弹窗压在引导卡之上", () => {
  const hud = read("hud.css");
  const guide = read("guide.css");
  hudForTokens = hud;

  it("层序是一条递增的梯子：引导 72 < toast 80 < 事件 82 < 打烊单 90 < 设置 96", () => {
    expect(zIndexOf(guide, ".guide")).toBe(72);
    expect(zIndexOf(hud, "#toasts")).toBe(80);
    expect(zIndexOf(hud, ".eventmodal")).toBe(82);
    expect(zIndexOf(hud, ".modal.dayreport")).toBe(90);
    expect(zIndexOf(hud, ".modal.prefmodal")).toBe(96);
    // 事件弹窗必须真的高过引导卡（P870 的根）
    expect(zIndexOf(hud, ".eventmodal")!).toBeGreaterThan(zIndexOf(guide, ".guide")!);
  });

  it("事件弹窗再没有第二处把 z-index 写回 60 或更低", () => {
    const clean = stripComments(hud);
    // 任何 `.eventmodal ... { ... z-index: n / var(--z-x) ... }`，算出来的 n 都必须 ≥ 80
    const re = /\.eventmodal[^{}]*\{[^{}]*z-index:\s*(?:var\((--[a-z0-9-]+)\)|(-?\d+))/g;
    const ns: number[] = [];
    for (let m = re.exec(clean); m; m = re.exec(clean)) {
      const v = m[2] !== undefined ? Number(m[2]) : tokenOf(hud, m[1]!);
      if (v !== null) ns.push(v);
    }
    expect(ns.length).toBeGreaterThan(0);
    for (const n of ns) expect(n).toBeGreaterThanOrEqual(80);
  });

  it("事件弹窗开着时，引导卡与「? 引导」一起让位（display:none，不是 visibility）", () => {
    const clean = stripComments(hud);
    const re = /html:has\(\.eventmodal:not\(\[hidden\]\)\)\s*([^{}]*)\{([^{}]*)\}/g;
    const selectors: string[] = [];
    const bodies: string[] = [];
    for (let m = re.exec(clean); m; m = re.exec(clean)) {
      selectors.push(m[1]);
      bodies.push(m[2]);
    }
    expect(selectors.length).toBeGreaterThan(0);
    expect(selectors.join(" ")).toContain(".guide");
    expect(selectors.join(" ")).toContain(".guiderestore");
    for (const b of bodies) {
      expect(b).toMatch(/display:\s*none/);
      expect(b).not.toMatch(/visibility:\s*hidden/);
    }
  });

  it("注释里写清了为什么（P870 + 原来的 60 + 窄屏实测），后来人才不会改回去", () => {
    const raw = read("hud.css");
    expect(raw).toContain("P870");
    expect(raw).toContain("34,854");
    expect(raw).toContain("39,678");
    expect(raw).toContain("72 < toast 80 < **事件 82** < 打烊单 90 < 设置 96");
  });
});
