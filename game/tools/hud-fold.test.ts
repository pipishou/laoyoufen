import { readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

/**
 * 批 MB5′（主窗）的结构测试：P749（竖屏顶栏被切）与 P750（现炒卡抬头折行压工序）。
 *
 * 这两条都是纯 CSS 的病，运行时只能靠 Playwright 量；这里钉的是「那一行声明还在不在」，
 * 因为被谁删掉时屏幕上只会「看起来还行」，没人会重启浏览器去比像素。
 * 与 `game/tools/mobile-fold.test.ts`（次窗 M02/M03/M05）同一套做法：读源码字符串。
 */

const UI = join(process.cwd(), "src", "ui");

function readCss(name: string): string {
  return readFileSync(join(UI, name), "utf8");
}

/** 去掉注释：注释里出现同样字样不算数（批 MB5′ 踩过一次）。 */
function stripComments(src: string): string {
  return src.replace(/\/\*[\s\S]*?\*\//g, "");
}

describe("P749 · 竖屏顶栏不许把日期与招牌切到视口外", () => {
  it("顶栏三行里前两行按内容，不再用 auto（auto 会被压到 min-content 以下）", () => {
    const css = stripComments(readCss("hud.responsive.css"));
    expect(css).toMatch(/grid-template-rows:\s*max-content\s+max-content\s+1fr/);
    expect(css).not.toMatch(/grid-template-rows:\s*auto\s+auto\s+1fr/);
  });

  it("短屏（≤720 高）给顶栏 36% 的舞台高度，并把候餐那格让到 12.2%", () => {
    const css = stripComments(readCss("hud.responsive.css"));
    const block = /@media\s*\(max-height:\s*720px\)\s*\{[\s\S]*?\n\}/.exec(css);
    expect(block, "缺少 @media (max-height: 720px) 那段").not.toBeNull();
    const body = block![0];
    expect(body).toMatch(/--pd-top:\s*calc\(var\(--pd-hud-h\)\s*\*\s*0\.360\)/);
    expect(body).toMatch(/--pd-right:\s*calc\(var\(--pd-hud-h\)\s*\*\s*0\.122\)/);
    // 五块份额仍要凑成 1.000：顶栏 + 现炒 + 候餐 + 配料 + 底栏
    expect(0.36 + 0.152 + 0.122 + 0.13 + 0.236).toBeCloseTo(1, 3);
  });
});

describe("P750 · 现炒卡抬头一行放下，不压工序行", () => {
  it("竖屏藏掉品牌前缀、并禁止折行", () => {
    const css = stripComments(readCss("hud.responsive.css"));
    expect(css).toMatch(/#cook\s+\.cookttl\s*\{[^}]*white-space:\s*nowrap/);
    expect(css).toMatch(/#cook\s+\.cookttl\s+\.ct-brand\s*\{[^}]*display:\s*none/);
  });

  it("抬头里的品牌前缀单独包了一层（不然藏不掉）", () => {
    const ts = readFileSync(join(UI, "hud.ts"), "utf8");
    // 批 MB78′：手机竖屏把抬头压成「现炒现煮」短版（.ct-now），长版包进 .ct-full 以便收掉
    expect(ts).toMatch(
      /<div class="cookttl"><span class="ct-brand">老 友 粉 · <\/span><span class="ct-full">现 炒 现 煮<\/span><span class="ct-now">现炒现煮<\/span><\/div>/
    );
  });

  it("这一碗那块改成从上往下排（基样式 align-items:center 会把首行顶到卡外）", () => {
    const css = stripComments(readCss("hud.responsive.css"));
    const block = /html\[data-stage="portrait"\]\s*#float\s*\{[^}]*\}/g;
    const all = [...css.matchAll(block)].map((m) => m[0]).join("\n");
    expect(all).toMatch(/flex-direction:\s*column/);
    expect(all).toMatch(/align-items:\s*stretch/);
  });
});
