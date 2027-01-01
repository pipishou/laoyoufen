/**
 * 批 MB109′（P1433）· 竖屏像素适配策略测试。
 *
 * 覆盖三件事：
 *  1. 纯函数（src/ui/pixelScale.ts）：contain / cover 倍数、整数档、半倍档、标签不撒谎；
 *  2. 360×740 / 390×844 / 412×915 三档竖屏下背景（720×450）与画布（512×384）的实际倍数判定；
 *  3. 接线：默认 CSS 行为保持不变（画布 cover、背景 contain + pixelated），
 *     新规则只在 html[data-pixel-fit=…] 下生效，viewport 只在 URL 带 ?pixelFit= 时写属性。
 */
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import {
  classifyPixelScale,
  containFit,
  coverFit,
  fitScaleLabel,
  halfScaleSteps,
  integerScaleSteps,
  parsePixelFitParam,
  planPixelScale,
} from "../src/ui/pixelScale";

const css = (name: string): string => readFileSync(new URL(`../src/ui/${name}`, import.meta.url), "utf8");

/** 取某个选择器后面的第一个 `{ … }` 规则块（仅用于静态文本断言，不解析整个 CSS） */
function ruleBlock(text: string, selector: string): string {
  const at = text.indexOf(selector);
  expect(at, `找不到选择器 ${selector}`).toBeGreaterThanOrEqual(0);
  const open = text.indexOf("{", at);
  const close = text.indexOf("}", open);
  return text.slice(open + 1, close);
}

describe("MB109′ P1433 · 像素缩放纯函数", () => {
  it("720×450 背景：竖屏三档都没有整数档，只有 0.5× 半倍档", () => {
    // 逻辑舞台 576×360（360 宽屏 ×0.625）、390 宽屏 576×360（高度按 16:10 背景自身盒算）——
    // 关键只看宽度约束：576 / 720 = 0.8、390 / 720 = 0.5417、412 / 720 = 0.5722。
    for (const boxW of [576, 390, 412]) {
      const boxH = (boxW * 450) / 720;
      expect(containFit(720, 450, boxW, boxH)).toBeCloseTo(boxW / 720, 6);
      expect(integerScaleSteps(720, 450, boxW, boxH)).toEqual([]);
      expect(halfScaleSteps(720, 450, boxW, boxH)).toEqual([0.5]);
    }
    // 大盒子（1440×900）才有整数档：1×、2×；半倍档 0.5/1/1.5/2
    expect(integerScaleSteps(720, 450, 1440, 900)).toEqual([1, 2]);
    expect(halfScaleSteps(720, 450, 1440, 900)).toEqual([0.5, 1, 1.5, 2]);
  });

  it("contain 计划：360 精确 0.5× 半倍；390 / 412 如实写 contain 非整数，不写假整数倍", () => {
    const p360 = planPixelScale(720, 450, 360, 225, "contain");
    expect(p360.scale).toBeCloseTo(0.5, 6);
    expect(p360.kind).toBe("half");
    expect(p360.snapped).toBe(false);
    expect(p360.label).toContain("0.5×");
    expect(p360.label).toContain("精确半倍");

    const p390 = planPixelScale(720, 450, 390, 243.75, "contain");
    expect(p390.scale).toBeCloseTo(390 / 720, 6);
    expect(p390.kind).toBe("fractional");
    expect(p390.snapped).toBe(false);
    expect(p390.label).toContain("0.5417×");
    expect(p390.label).toContain("contain 非整数");
    expect(p390.label).toContain("向下最近半倍档 0.5×");
    expect(p390.label).not.toContain("整数倍");
    expect(p390.label).not.toContain("精确半倍");

    const p412 = planPixelScale(720, 450, 412, 257.5, "contain");
    expect(p412.scale).toBeCloseTo(412 / 720, 6);
    expect(p412.kind).toBe("fractional");
    expect(p412.label).toContain("0.5722×");
    expect(p412.label).not.toContain("整数倍");

    expect(classifyPixelScale(2)).toBe("integer");
    expect(classifyPixelScale(0.5)).toBe("half");
    expect(classifyPixelScale(1.5)).toBe("half");
    expect(classifyPixelScale(0.5417)).toBe("fractional");
    expect(classifyPixelScale(0)).toBe("fractional");
  });

  it("half / integer 模式：half 向下吸附 0.5×；integer 在竖屏无 ≥1× 档时不伪造", () => {
    const half390 = planPixelScale(720, 450, 390, 243.75, "half");
    expect(half390.scale).toBe(0.5);
    expect(half390.snapped).toBe(true);
    expect(half390.kind).toBe("half");
    expect(half390.label).toBe("0.5×（精确半倍）");

    // 360 本来就是 0.5×：吸附但 snapped=false（没有向下掉档）
    const half360 = planPixelScale(720, 450, 360, 225, "half");
    expect(half360.scale).toBe(0.5);
    expect(half360.snapped).toBe(false);

    for (const boxW of [360, 390, 412]) {
      const integerPlan = planPixelScale(720, 450, boxW, (boxW * 450) / 720, "integer");
      expect(integerPlan.scale).toBeCloseTo(boxW / 720, 6); // 保持默认铺满，不假装 1×
      expect(integerPlan.snapped).toBe(false);
      expect(integerPlan.label).toContain("无 ≥1× 整数档，保持默认铺满");
      expect(integerPlan.label).not.toContain("（整数倍）");
    }
    // 真正放得下整数档时才给整数倍，并如实标 snapped
    const int1440 = planPixelScale(720, 450, 1440, 900, "integer");
    expect(int1440.scale).toBe(2);
    expect(int1440.snapped).toBe(false);
    expect(int1440.kind).toBe("integer");
    expect(int1440.label).toBe("2×（整数倍）");

    const int2000 = planPixelScale(720, 450, 2000, 1250, "integer");
    expect(int2000.fit).toBeCloseTo(2000 / 720, 6);
    expect(int2000.scale).toBe(2);
    expect(int2000.snapped).toBe(true);

    expect(fitScaleLabel(Number.NaN)).toContain("尺寸无效");
  });

  it("游戏画布 512×384：cover 是等比铺满+左右裁，contain 完整可见但底部留白；整数模式同样不伪造", () => {
    // 360×740 关闭引导时的 #game 盒：屏幕 360×383.994（= 576×614.391 舞台 px × 0.625）
    const boxW = 360;
    const boxH = 383.994;
    const contain = containFit(512, 384, boxW, boxH);
    const cover = coverFit(512, 384, boxW, boxH);
    expect(contain).toBeCloseTo(360 / 512, 6); // 0.703125，宽度先撞墙
    expect(cover).toBeCloseTo(boxH / 384, 6); // ≈0.999984，高度先撞墙
    // cover：等比（两轴同一个倍数），高度贴满盒底，宽度溢出被 #game overflow:hidden 裁掉
    expect(contain * 512).toBeCloseTo(boxW, 4);
    expect(contain * 384).toBeCloseTo(270, 4);
    expect(cover * 384).toBeCloseTo(boxH, 4);
    expect(cover * 512 - boxW).toBeGreaterThan(150); // ≈152px 被裁（不是拉伸到 360×384）
    // contain：整幅可见，盒内底部留白 ≈114 屏幕 px
    expect(boxH - contain * 384).toBeCloseTo(113.994, 3);

    const integerCanvas = planPixelScale(512, 384, boxW, boxH, "integer");
    expect(integerCanvas.scale).toBeCloseTo(contain, 6);
    expect(integerCanvas.kind).toBe("fractional");
    expect(integerCanvas.label).toContain("保持默认铺满");
  });

  it("parsePixelFitParam：只认 contain / half / integer，大小写不敏感，其余回退 default", () => {
    expect(parsePixelFitParam("")).toBe("default");
    expect(parsePixelFitParam("?mode=classic&seed=11")).toBe("default");
    expect(parsePixelFitParam("?pixelFit=")).toBe("default");
    expect(parsePixelFitParam("?pixelFit=cover")).toBe("default");
    expect(parsePixelFitParam("?pixelFit=integer2")).toBe("default");
    expect(parsePixelFitParam("?mode=classic&seed=11&pixelFit=contain")).toBe("contain");
    expect(parsePixelFitParam("pixelFit=half")).toBe("half");
    expect(parsePixelFitParam("?pixelFit=HALF")).toBe("half");
    expect(parsePixelFitParam("?pixelFit=integer")).toBe("integer");
  });
});

describe("MB109′ P1433 · CSS / viewport 接线（默认行为不变，开关默认关闭）", () => {
  it("默认：画布 cover、背景 contain + pixelated；新规则只挂 data-pixel-fit；integer 不设 CSS", () => {
    const mobile = css("mobile.css");
    const classic = css("classic-v5.css");
    const pixelfit = css("classic-v5-pixelfit.css");
    const indexHtml = readFileSync(new URL("../index.html", import.meta.url), "utf8");
    const viewportTs = readFileSync(new URL("../src/ui/viewport.ts", import.meta.url), "utf8");

    const canvasDefault = ruleBlock(mobile, 'html[data-stage="portrait"] #game canvas {');
    expect(canvasDefault).toContain("object-fit: cover;");
    expect(canvasDefault).toContain("object-position: center bottom;");

    const bgDefault = ruleBlock(classic, 'html[data-classic-skin="v5"][data-stage="portrait"] #hud > .classic-v5-bg {');
    // MB112′（P1451）：竖屏默认改为铺满店景（cover），不再只露出顶部一条、下方露裸画布。
    expect(bgDefault).toContain("width: 100%;");
    expect(bgDefault).toContain("height: 100%;");
    expect(bgDefault).toContain("object-fit: cover;");
    expect(bgDefault).toContain("object-position: center;");
    const bgBase = ruleBlock(classic, 'html[data-classic-skin="v5"] #hud > .classic-v5-bg {');
    expect(bgBase).toContain("image-rendering: pixelated;");
    expect(bgBase).toContain("image-rendering: crisp-edges;");

    const fitContain = ruleBlock(
      pixelfit,
      'html[data-classic-skin="v5"][data-stage="portrait"][data-pixel-fit="contain"] #game canvas {',
    );
    expect(fitContain).toContain("object-fit: contain !important;");
    expect(fitContain).toContain("object-position: center top !important;");

    const fitHalf = ruleBlock(
      pixelfit,
      'html[data-classic-skin="v5"][data-stage="portrait"][data-pixel-fit="half"] #hud > .classic-v5-bg {',
    );
    expect(fitHalf).toContain("width: calc(360px * var(--stage-inv, 1)) !important;");
    expect(fitHalf).toContain("height: auto !important;");
    // integer 只允许出现在注释里，不能有任何 CSS 选择器消费它（竖屏没有 ≥1× 整数档）
    expect(pixelfit).not.toMatch(/^html\[[^\n]*data-pixel-fit="integer"[^\n]*\{/m);
    // 独立样式表（不改 classic-v5.css 的默认规则，mb98 契约保持），由 index.html 最后加载。
    expect(indexHtml).toContain('<link rel="stylesheet" href="./src/ui/classic-v5-pixelfit.css">');
    expect(classic).not.toContain("data-pixel-fit=");

    // viewport 只在 URL 带合法参数时写属性，缺省不碰 dataset
    expect(viewportTs).toContain("parsePixelFitParam(window.location.search)");
    expect(viewportTs).toContain('if (pixelFit !== "default") root.dataset.pixelFit = pixelFit;');
  });
});
