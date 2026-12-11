import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";
import { guideScore, placeGuide, type GuideBox } from "../src/ui/guide";

/**
 * 批 MB26′ 结构 + 行为契约（解 P977 / P978 / P979 / P986）。
 *
 * 钉的都是「删掉也不报错、界面上还看着挺正常」的东西：
 * · 空位评分退回「只看离首选多近」⇒ 卡片又贴回左栏内沿（x=198）；
 * · 竖直进分 ⇒ 卡片钻到 `#float` 底下那条缝，`#float` 高度一变就上下蹦（实测 88–184 px）；
 * · 帮助键（`.guiderestore`）那条重开路径绕过 `relayout()` ⇒ 卡片落在 CSS 默认的右下角；
 * · 568×320 的窄矮档被删 ⇒ 三枚按钮掉回 29 屏幕 px。
 *
 * 只看 `src/` 里的源码文本与实际调用纯函数（本仓测试环境没有布局）。
 */

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "../..");
const guideTs = readFileSync(path.join(ROOT, "game/src/ui/guide.ts"), "utf8").replace(/\r\n/g, "\n");
const guideCss = readFileSync(path.join(ROOT, "game/src/ui/guide.css"), "utf8").replace(/\r\n/g, "\n");

/** 去掉注释，只留代码 —— 否则注释里写着「别用 offsetLeft」也会被当成用了 */
function codeOnly(src: string): string {
  let out = "";
  let i = 0;
  while (i < src.length) {
    const c = src[i];
    if (c === "/" && src[i + 1] === "*") {
      const j = src.indexOf("*/", i + 2);
      i = j < 0 ? src.length : j + 2;
      continue;
    }
    if (c === "/" && src[i + 1] === "/") {
      const j = src.indexOf("\n", i);
      i = j < 0 ? src.length : j;
      continue;
    }
    out += c;
    i += 1;
  }
  return out;
}

function bodyOf(fnName: string, src = guideTs): string {
  const code = codeOnly(src);
  const start = code.indexOf(`function ${fnName}`);
  expect(start, `guide.ts 里找不到 function ${fnName}`).toBeGreaterThanOrEqual(0);
  const open = code.indexOf("{", start);
  let depth = 0;
  for (let i = open; i < code.length; i += 1) {
    if (code[i] === "{") depth += 1;
    else if (code[i] === "}") {
      depth -= 1;
      if (depth === 0) return code.slice(open + 1, i);
    }
  }
  throw new Error(`function ${fnName} 花括号没配平`);
}

/** 去掉 CSS 注释（病史注释里写着「不许 nowrap」也会被当成 nowrap） */
function cssCode(src: string): string {
  return src.replace(/\/\*[\s\S]*?\*\//g, "");
}

const AREA: GuideBox = { x: 6, y: 6, w: 1012, h: 600 };

describe("批 MB26′ 引导卡几何四件 · 空位评分（P978）", () => {
  it("留白比重心优先：离块更远的那点赢，哪怕它偏得多", () => {
    const avoid: GuideBox[] = [{ x: 6, y: 60, w: 200, h: 200 }];
    const prefer = { x: AREA.x, y: AREA.y };
    // 贴块右边 4 px（重心更正），与离块 200 px（重心偏）
    const near = guideScore({ x: 214, y: 60, w: 300, h: 180 }, AREA, avoid, prefer);
    const far = guideScore({ x: 500, y: 60, w: 300, h: 180 }, AREA, avoid, prefer);
    expect(far).toBeLessThan(near);
  });

  it("重心比重心打平时的就近优先：留白都封顶时，中间那个赢", () => {
    const avoid: GuideBox[] = [{ x: 6, y: 60, w: 120, h: 200 }, { x: 900, y: 60, w: 110, h: 200 }];
    const prefer = { x: 900, y: 60 };
    const center = guideScore({ x: 350, y: 60, w: 300, h: 180 }, AREA, avoid, prefer);
    const right = guideScore({ x: 580, y: 60, w: 300, h: 180 }, AREA, avoid, prefer);
    expect(center).toBeLessThan(right);
  });

  it("是一样的布局，只有 prefer 变：就近项才起作用", () => {
    const avoid: GuideBox[] = [];
    const a = guideScore({ x: 200, y: 6, w: 300, h: 180 }, AREA, avoid, { x: 200, y: 6 });
    const b = guideScore({ x: 200, y: 6, w: 300, h: 180 }, AREA, avoid, { x: 700, y: 6 });
    const c = guideScore({ x: 700, y: 6, w: 300, h: 180 }, AREA, avoid, { x: 700, y: 6 });
    expect(a).toBeLessThan(b);
    expect(c).toBeLessThan(guideScore({ x: 700, y: 6, w: 300, h: 180 }, AREA, avoid, { x: 200, y: 6 }));
  });

  it("竖直不进分：同一列、两块都在别的行时，分数一样", () => {
    const avoid: GuideBox[] = [{ x: 6, y: 400, w: 200, h: 100 }];
    const prefer = { x: AREA.x, y: AREA.y };
    const top = guideScore({ x: 300, y: 6, w: 300, h: 180 }, AREA, avoid, prefer);
    const down = guideScore({ x: 300, y: 260, w: 300, h: 180 }, AREA, avoid, prefer);
    expect(top).toBe(down);
  });

  it("只算同一行的块：竖直错开的宽条不参与留白", () => {
    // 全宽顶栏（0,0,1024,52）与中置 .tray（200..828）都是「无论怎么排都躲不开」的块，
    // 让它们进留白分会把每个 x 都压成负数，卡片于是贴住内沿。
    const withBar: GuideBox[] = [{ x: 0, y: 0, w: 1024, h: 52 }];
    const noBar: GuideBox[] = [];
    const p = { x: 500, y: 60, w: 300, h: 180 };
    expect(guideScore(p, AREA, withBar, { x: 6, y: 6 })).toBe(guideScore(p, AREA, noBar, { x: 6, y: 6 }));
  });

  it("落点取最上面那一行，不取分数更好看的下面的行", () => {
    // 一条全宽横条把上沿封住 ⇒ 第一行能放下的是 118（6 + 14*8），
    // 下面几行同样放得下（且留白更足），但卡片必须贴着上沿走。
    const avoid: GuideBox[] = [{ x: 0, y: 6, w: 1024, h: 100 }];
    const out = placeGuide({ guide: { w: 300, h: 180 }, area: AREA, avoid, gap: 8, step: 8, prefer: { x: AREA.x, y: AREA.y } });
    expect(out.ok).toBe(true);
    expect(out.y).toBe(118);
  });

  it("评分函数真的进了 grid 扫描（不是只写在注释里）", () => {
    const body = bodyOf("placeGuide");
    expect(body).toContain("guideScore(");
    expect(body.split("guideScore(").length - 1).toBeGreaterThanOrEqual(2);
    expect(body).toContain("d === best.d && x < best.x");
    // 竖直按「更小的 y 优先」，不是按分数
    expect(body).toContain("y < best.y");
  });
});

describe("批 MB26′ 引导卡几何四件 · 帮助键同一路径（P979）", () => {
  it("帮助键（.guiderestore）与首屏走同一个 paint → relayout → placeGuide", () => {
    const code = codeOnly(guideTs);
    const restore = code.slice(code.indexOf("restore.addEventListener"));
    expect(restore.slice(0, 400)).toContain("paint(");
    const showAt = code.indexOf("show() {");
    expect(showAt).toBeGreaterThan(0);
    expect(code.slice(showAt, showAt + 260)).toContain("paint(");
    const paint = bodyOf("paint");
    expect(paint).toContain("relayout()");
    const relayout = bodyOf("relayout");
    expect(relayout).toContain("placeGuide(");
  });

  it("只剩一条重开路径：没有第二处自己写 left/top", () => {
    const code = codeOnly(guideTs);
    const writes = code.split("style.left").length - 1;
    expect(writes).toBe(1);
    const tops = code.split("style.top").length - 1;
    expect(tops).toBe(1);
  });
});

describe("批 MB26′ 引导卡几何四件 · 变换容器与新档位（P977 / P986）", () => {
  it("避让块量的是 getBoundingClientRect（transform 已经算在 rect 里）", () => {
    const relayout = bodyOf("relayout");
    expect(relayout).toContain("getBoundingClientRect()");
    expect(relayout).toContain("toStage(");
    const avoid = bodyOf("avoidTargets");
    expect(avoid).toContain("getBoundingClientRect()");
    // 布局坐标不含 transform，一旦有人换成这三个属性，旋转/缩放的容器就会算错
    for (const bad of ["offsetLeft", "offsetTop", "offsetWidth", "offsetHeight"]) {
      expect(avoid).not.toContain(bad);
    }
  });

  it("568×320 这类窄矮档有一档自己的规则，且排在 340px 档之后", () => {
    const css = cssCode(guideCss);
    const narrow = "@media (max-height: 340px) and (max-width: 640px)";
    expect(css).toContain(narrow);
    const block = css.slice(css.indexOf(narrow));
    expect(block).toContain("min-width: var(--tap-min, 44px)");
    expect(block).toContain("flex-wrap: wrap");
    // 顺序：340px 那条在前，窄矮档在后（后写的同权重规则才生效）
    expect(css.indexOf("@media (max-height: 340px) {")).toBeLessThan(css.indexOf(narrow));
  });
});
