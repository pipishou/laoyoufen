import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

import { topbarNeedsTight } from "../src/ui/hud";

const CSS = readFileSync("src/ui/hud.responsive.css", "utf8").replace(/\r\n/g, "\n");
const HUD = readFileSync("src/ui/hud.ts", "utf8").replace(/\r\n/g, "\n");

/** 从一个选择器起截到配对的大括号（配对计数，注释里的 { } 不参与） */
function blockOf(src: string, selector: string): string {
  const i = src.indexOf(selector);
  expect(i, `找不到 ${selector}`).toBeGreaterThan(-1);
  const start = src.indexOf("{", i);
  let depth = 0;
  for (let k = start; k < src.length; k += 1) {
    if (src[k] === "{") depth += 1;
    else if (src[k] === "}") {
      depth -= 1;
      if (depth === 0) return src.slice(start, k + 1);
    }
  }
  throw new Error(`大括号没配对：${selector}`);
}

describe("批 MB8′ · 底栏两行真的装得下（解 M07）", () => {
  it("底栏纵向内边距与行距各 2（原来 6 / 6 让 375×667 溢出 12 layout px）", () => {
    const bar = blockOf(CSS, 'html[data-stage="portrait"] #bottombar');
    expect(bar).toContain("padding: 2px var(--pd-pad);");
    expect(bar).toContain("row-gap: 2px;");
    // 旧值不许回来：简写和 gap 都只能是 2
    expect(bar).not.toContain("padding: 6px var(--pd-pad);");
    expect(bar).not.toContain("row-gap: var(--pd-gap);");
  });

  it("底栏吃 touch-action: manipulation（双击缩放关掉，坐标才不漂）", () => {
    const bar = blockOf(CSS, 'html[data-stage="portrait"] #bottombar');
    expect(bar).toContain("touch-action: manipulation;");
  });

  it("短屏把 0.008 的份额从浇头让给底栏，五块合计仍是 1.000", () => {
    const short = blockOf(CSS, "@media (max-height: 720px)");
    expect(short).toContain("--pd-bottom: calc(var(--pd-hud-h) * 0.244);");
    expect(short).toContain("--pd-tray: calc(var(--pd-hud-h) * 0.122);");
    const nums = [...short.matchAll(/var\(--pd-hud-h\) \* (0\.\d+)\)/g)].map((m) => Number(m[1]));
    expect(nums.length).toBe(4);
    // 未在短屏块里重写的两块：cook 0.152 / right 0.122（顶栏 0.360 在块里）
    expect(nums.reduce((a, b) => a + b, 0) + 0.152).toBeCloseTo(1.0, 3);
  });
});

describe("批 MB8′ · 胶囊溢出也算「紧」（解 P770）+ 摘项要有说法（解 P771）", () => {
  it("topbarNeedsTight 的第三参：胶囊溢出 > 2 就判紧", () => {
    expect(topbarNeedsTight(1024, 1024, 0)).toBe(false);
    expect(topbarNeedsTight(1024, 1024, 40)).toBe(true);
    expect(topbarNeedsTight(1024, 1024, 2)).toBe(false);
    expect(topbarNeedsTight(1030, 1024)).toBe(true);
  });

  it("量测时把胶囊的溢出读出来传进去", () => {
    expect(HUD).toContain(
      "const pillOver = el.openpill ? el.openpill.scrollWidth - el.openpill.clientWidth : 0;",
    );
    expect(HUD).toContain(
      "topbarNeedsTight(el.topbar.scrollWidth, el.topbar.clientWidth, pillOver)",
    );
  });

  it("紧档翻上去时给一次说法，并在日期上留 title", () => {
    expect(HUD).toContain("const TIGHT_NOTE =");
    expect(HUD).toContain("年份、常客与喜好先收起");
    expect(HUD).toContain("if (el.date) el.date.title = TIGHT_NOTE;");
    expect(HUD).toContain("if (!had && want) announceTight();");
    expect(HUD).toContain("let tightTold = false;");
  });
});
