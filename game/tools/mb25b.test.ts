import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";

/**
 * 批 MB25′ 结构契约（解 P963 / P964 / P965）。
 *
 * 这七条钉的都是「读代码看不出来、删掉也不报错」的东西：
 * 布局签名里少了内容高度、观测器被当成「反正有 resize 就够」删掉、
 * 首次落点又改回「拿现在的位置当首选」—— 三种都会让 667×375 的抖动回来，
 * 而界面上看起来一切正常。
 *
 * 只看 `src/` 与 `tools/` 里的源码文本算数（本仓没有独立 DOM 环境）。
 */

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "../..");
const guideTs = readFileSync(path.join(ROOT, "game/src/ui/guide.ts"), "utf8").replace(/\r\n/g, "\n");
const guideCss = readFileSync(path.join(ROOT, "game/src/ui/guide.css"), "utf8").replace(/\r\n/g, "\n");

/** 去掉注释，只留代码 —— 否则注释里写着「别用 position:fixed」也会被当成用了 */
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

function bodyOf(fnName: string): string {
  const src = codeOnly(guideTs);
  const start = src.indexOf(`function ${fnName}`);
  expect(start, `guide.ts 里找不到 function ${fnName}`).toBeGreaterThanOrEqual(0);
  const open = src.indexOf("{", start);
  let depth = 0;
  for (let i = open; i < src.length; i += 1) {
    if (src[i] === "{") depth += 1;
    else if (src[i] === "}") {
      depth -= 1;
      if (depth === 0) return src.slice(open + 1, i);
    }
  }
  throw new Error(`function ${fnName} 花括号没配平`);
}

describe("批 MB25′ 引导卡落点稳定", () => {
  it("避让块是「兜底名单 + 现查 DOM」，不是只有五块写死的名单", () => {
    const code = codeOnly(guideTs);
    expect(code).toContain("AVOID_SEL");
    expect(code).toContain('querySelectorAll<HTMLElement>("*")');
    expect(code).toContain('cs.position === "static"');
    expect(code).toContain("AVOID_MIN_AREA");
    // 「画得出东西」这条过滤：`#toasts` 这种空容器不该参与避让
    expect(code).toContain("painted");
    expect(code).toContain("AVOID_COVER_SKIP");
  });

  it("布局签名带上卡片自己的高度与正文滚动高度", () => {
    const code = codeOnly(guideTs);
    expect(code).toContain("elBody.scrollHeight");
    expect(code).toContain("wrap.offsetHeight");
    expect(code).toContain("|${ownH}|${bodyH}");
    expect(code).toContain("stableFrames >= 2");
  });

  it("第一次落点不许拿「现在的位置」当首选（那是 CSS 默认的右下，压着 #right）", () => {
    const relayout = bodyOf("relayout");
    expect(relayout).toContain("placedOnce && curPos");
    expect(relayout).toContain("{ x: area.x, y: area.y }");
    expect(relayout).toContain("placedOnce = true");
    const before = relayout.indexOf("if (!settled && !lastPlaced)");
    const place = relayout.indexOf("placeGuide(");
    expect(before).toBeGreaterThanOrEqual(0);
    expect(place).toBeGreaterThan(before);
  });

  it("高度按可用区分档封顶，且落位后复核一次", () => {
    const relayout = bodyOf("relayout");
    expect(relayout).toContain("wrap.style.maxHeight");
    expect(relayout).toContain("placedCap");
    expect(relayout).toContain("hTry");
    expect(relayout).toContain("fitsAt(");
    expect(bodyOf("fitsAt")).toContain("guideOverlap(p, b, GAP)");
  });

  it("退让重算不只靠 window resize：有 ResizeObserver + 节流 + 转屏", () => {
    const code = codeOnly(guideTs);
    expect(code).toContain("new ResizeObserver");
    expect(code).toContain("orientationchange");
    expect(code).toContain("scheduleRelayout");
    expect(bodyOf("scheduleRelayout")).toContain("120");
    // 观察底栏与兜底名单：底栏高度是「不是 resize 的重排源」
    expect(code).toContain('"#phone-dock", ...AVOID_SEL');
    // 一次性复查：内容长齐后往往没有下一次 paint
    expect(code).toContain("recheckTimer");
  });

  it("placeGuide 的扫描没被改成「只试四角」，平手仍取靠左", () => {
    const place = bodyOf("placeGuide");
    expect(place).toContain("for (let y = area.y;");
    expect(place).toContain("for (let x = area.x;");
    expect(place).toContain("d === best.d && x < best.x");
    expect(place).toContain("ok: false");
  });

  it("样式没靠 !important / fixed 硬压", () => {
    expect(codeOnly(guideCss).toLowerCase()).not.toContain("!important");
    expect(codeOnly(guideCss).replace(/\s+/g, "")).not.toContain("position:fixed");
  });
});
