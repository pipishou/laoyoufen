/**
 * 批 MB65′ · 窄屏面板头源码断言。
 *
 * 真机 390×664：`.mtitle` 被压成 15×195（一字一行）压住页签，中心页签「配方」被
 * `centerTab()` 的 tail 循环当成“关闭键尾巴”算进 rightLimit，滚到 x=-120。
 * 这里钉住：
 *   1. centerTab 只把非页签兄弟算 tail，只动 scrollLeft，不再用 scrollIntoView；
 *   2. 窄屏 `.modalhd` 两行 flex 布局（标题+× 第一行、页签条独占第二行）；
 *   3. 标题 nowrap/ellipsis/min-width:0；× 和页签条 order 复位；
 *   4. 44px 触控地板与原有模板/点击语义不被改掉。
 */
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

import { describe, expect, it } from "vitest";

const HERE = dirname(fileURLToPath(import.meta.url));
const UI = join(HERE, "..", "src", "ui");

function readUi(name: string): string {
  return readFileSync(join(UI, name), "utf8").replace(/\r\n/g, "\n");
}

function stripComments(src: string): string {
  return src.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/[^\n]*/g, "$1");
}

/** 取从 `needle` 起、花括号配对到闭合的那一段 */
function blockOf(src: string, needle: string): string {
  const at = src.indexOf(needle);
  if (at < 0) return "";
  let depth = 0;
  for (let k = src.indexOf("{", at); k < src.length; k += 1) {
    if (src[k] === "{") depth += 1;
    else if (src[k] === "}") {
      depth -= 1;
      if (depth === 0) return src.slice(at, k + 1);
    }
  }
  return "";
}

const PANELS = stripComments(readUi("panels.ts"));
const RESP = stripComments(readUi("hud.responsive.css"));

describe("centerTab 只算非页签尾巴（390 宽激活页签不再被顶出条外）", () => {
  it("后六枚页签不再计入 tail，rightLimit 只减真正的尾巴", () => {
    const fn = blockOf(PANELS, "function centerTab(");
    expect(fn).not.toBe("");
    expect(fn).toContain('if (sib.matches("[data-tab2]")) continue;');
    expect(fn).toContain("const rightLimit = box.right - tail;");
    expect(fn).toContain("strip.scrollLeft += (me.right - rightLimit + 6) / scale;");
    expect(fn).toContain("strip.scrollLeft += (me.left - box.left - 6) / scale;");
  });

  it("centerTab 和 show 都不使用 scrollIntoView（只动 scrollLeft）", () => {
    const fn = blockOf(PANELS, "function centerTab(");
    const show = blockOf(PANELS, "const show = (tab: PanelTab");
    expect(fn).not.toContain("scrollIntoView");
    expect(show).not.toContain("scrollIntoView");
    expect(show).toContain("centerTab(strip, b);");
    expect(show).toContain("requestAnimationFrame(() => centerTab(strip, b))");
  });
});

describe("窄屏 .modalhd 两行布局（批 MB65′）", () => {
  const media = blockOf(RESP, "@media (max-width: 767px)");

  it("只包在 ≤767 媒体查询里，桌面 768/1440 不命中", () => {
    expect(media).not.toBe("");
    expect(media).toContain(".modalhd {");
    expect(media).toContain("flex-wrap: wrap;");
    const at = RESP.indexOf("@media (max-width: 767px)");
    expect(at).toBeGreaterThan(0);
    expect(RESP.slice(0, at)).not.toContain(".modalhd .mtitle");
    expect(RESP.slice(0, at)).not.toContain(".modalhd .mtabs");
  });

  it("第一行标题：nowrap/overflow hidden/ellipsis/min-width:0，flex 可伸长", () => {
    const rule = blockOf(media, ".modalhd .mtitle {");
    expect(rule).not.toBe("");
    expect(rule).toContain("flex: 1 1 0;");
    expect(rule).toContain("min-width: 0;");
    expect(rule).toContain("white-space: nowrap;");
    expect(rule).toContain("overflow: hidden;");
    expect(rule).toContain("text-overflow: ellipsis;");
  });

  it("× 拉回第一行（order:2），页签条独占第二行整宽（order:3/flex-basis 100%）", () => {
    const closeRule = blockOf(media, ".modalhd .mclose {");
    const tabsRule = blockOf(media, ".modalhd .mtabs {");
    expect(closeRule).toContain("order: 2;");
    expect(tabsRule).toContain("order: 3;");
    expect(tabsRule).toContain("flex: 0 0 100%;");
    expect(tabsRule).toContain("width: 100%;");
    expect(tabsRule).toContain("min-width: 0;");
    expect(tabsRule).toContain("max-width: 100%;");
    expect(tabsRule).toContain("scroll-snap-type: none;");
  });
});

describe("旧地板与交互语义不退", () => {
  it("44 屏幕 px 地板和页签按钮最小宽度仍是原变量", () => {
    const btn = blockOf(RESP, ".mtabs button {");
    expect(btn).not.toBe("");
    expect(btn).toContain("flex: 0 0 auto;");
    expect(btn).toContain("min-height: var(--tap-floor);");
    expect(btn).toContain("min-width: calc(var(--tap-floor) * 1.4);");
    expect(btn).toContain("font-size: var(--t-tab);");
  });

  it("模板顺序与选择器未动：[data-tab2]、[data-mtitle]、[data-mclose]", () => {
    expect(PANELS).toContain('<div class="mtitle" data-mtitle>配方研发</div>');
    expect(PANELS).toContain('data-tab2="${t.id}"');
    expect(PANELS).toContain('class="mclose" data-mclose');
    expect(PANELS).toContain('wrap.querySelectorAll<HTMLElement>("[data-tab2]")');
    expect(PANELS).toContain('t.closest<HTMLElement>("[data-tab2]")');
    expect(PANELS).toContain('t.closest("[data-mclose]")');
  });
});
