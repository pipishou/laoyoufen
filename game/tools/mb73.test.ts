/*
  批 MB73′（P1295 / P1296 / P1297 / P1258 / P1259）· 视口与监听卫生单测。

  全部走源码断言：Node 环境没有 window/visualViewport/MutationObserver 真实例。
*/
import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";

const GAME = new URL("..", import.meta.url);
const read = (rel: string): string => readFileSync(new URL(rel, GAME), "utf8").replace(/\r\n/g, "\n");
const stripComments = (src: string): string =>
  src.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/[^\n]*/g, "$1");

const PANELS_TS = stripComments(read("src/ui/panels.ts"));
const HUD_TS = stripComments(read("src/ui/hud.ts"));
const GUIDE_CSS = read("src/ui/guide.css");
const GUIDE_CODE = stripComments(GUIDE_CSS);

function blockOf(src: string, needle: string): string {
  const i = src.indexOf(needle);
  expect(i, `找不到锚点 ${needle}`).toBeGreaterThanOrEqual(0);
  const open = src.indexOf("{", i);
  let depth = 0;
  for (let k = open; k < src.length; k++) {
    if (src[k] === "{") depth += 1;
    else if (src[k] === "}") {
      depth -= 1;
      if (depth === 0) return src.slice(i, k + 1);
    }
  }
  throw new Error(`块没有收尾：${needle}`);
}

describe("P1295 · visualViewport.resize 与 window.resize 共用同一套页签重算", () => {
  it("两个监听都接到同一个防抖 schedule，不是复制一份新逻辑", () => {
    const fn = blockOf(PANELS_TS, "function bindCenterOnResize");
    expect(fn).toContain('window.addEventListener("resize", schedule);');
    expect(fn).toContain('window.visualViewport?.addEventListener("resize", schedule);');
    expect(fn).toContain("window.clearTimeout(resizeTimer)");
    expect(fn).toContain("window.setTimeout(run, 100)");
    expect(fn.match(/addEventListener\("resize", schedule\)/g)?.length).toBe(2);
  });

  it("旧字面还留着（mb69 探针/测试钉的接线不被改名）", () => {
    expect(PANELS_TS).toContain('window.addEventListener("resize"');
    expect(PANELS_TS).toContain("function bindCenterOnResize");
    expect(PANELS_TS).toContain("if (centerResizeBound");
    expect(PANELS_TS).toContain("bindCenterOnResize();");
  });
});

describe("P1296 · [data-mtitle] 的 aria-label 尊重专属描述", () => {
  it("有 data-aria-label 时 aria-label 用它，没有时回落到全文；title 始终是全文", () => {
    const fn = blockOf(PANELS_TS, "const syncTitleLabel");
    expect(fn).toContain('const desc = title.getAttribute("data-aria-label");');
    expect(fn).toContain('if (desc) title.setAttribute("aria-label", desc);');
    expect(fn).toContain('title.setAttribute("aria-label", text);');
    expect(fn).toContain('title.setAttribute("title", text);');
    expect(fn.indexOf('title.setAttribute("title", text);')).toBeLessThan(
      fn.indexOf("if (desc) title.setAttribute"),
    );
  });
});

describe("P1297 · MutationObserver 单例：重挂前断开、标题离场自清", () => {
  it("模块级句柄 + 重挂前 disconnect + 离场时 isConnected 自清", () => {
    expect(PANELS_TS).toContain("let titleObserver: MutationObserver | null = null;");
    const fn = blockOf(PANELS_TS, "const syncTitleLabel");
    expect(fn).toContain("if (!title.isConnected) {");
    expect(fn).toContain("titleObserver?.disconnect();");
    expect(fn).toContain("titleObserver = null;");
  });

  it("每次 mountPanels 先断旧再挂新；保留旧测试钉的接线字面", () => {
    const mount = blockOf(PANELS_TS, "export function mountPanels");
    const guard = mount.indexOf("titleObserver?.disconnect();");
    const obs = mount.indexOf("new MutationObserver(syncTitleLabel).observe(");
    expect(guard).toBeGreaterThanOrEqual(0);
    expect(obs).toBeGreaterThan(guard);
    expect(mount).toContain(
      "new MutationObserver(syncTitleLabel).observe(title, { childList: true, characterData: true, subtree: true });",
    );
  });
});

describe("P1258 · guide.css 的 z-index 回退值（单文件可读）", () => {
  it(".guide 与 .guiderestore 都用 var 回退，且不写死数字 z-index", () => {
    const guide = blockOf(GUIDE_CODE, ".guide");
    const restore = blockOf(GUIDE_CODE, ".guiderestore");
    expect(guide).toMatch(/z-index:\s*var\(--z-guide,\s*72\)/);
    expect(restore).toMatch(/z-index:\s*var\(--z-guide-restore,\s*41\)/);
    expect(GUIDE_CODE).not.toMatch(/z-index:\s*-?\d+/);
  });
});

describe("P1259 · 未读浮层 Esc 监听：旧实例离场自清", () => {
  it("onUnreadEsc 在 view 离场时解绑自己；解绑与绑定成对", () => {
    expect(HUD_TS).toContain("if (!unreadView.isConnected) {");
    const unbind = blockOf(HUD_TS, "const unbindUnreadEsc");
    expect(unbind).toContain('window.removeEventListener("keydown", onUnreadEsc, true);');
    expect(unbind).toContain("unreadEscBound = false;");
    const bind = blockOf(HUD_TS, "const bindUnreadEsc");
    expect(bind).toContain('window.addEventListener("keydown", onUnreadEsc, true);');
    expect(bind).toContain("unreadEscBound = true;");
  });
});
