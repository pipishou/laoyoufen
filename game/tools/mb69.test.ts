import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";

const stripComments = (src: string): string =>
  src.replace(/\/\*[\s\S]*?\*\//g, "").replace(/^\s*\/\/.*$/gm, "");

const read = (rel: string): string => {
  const raw = readFileSync(new URL(rel, import.meta.url), "utf8").replace(/\r\n/g, "\n");
  return stripComments(raw);
};

const PANELS = read("../src/ui/panels.ts");
const CSS = read("../src/ui/hud.css");
const RESP = read("../src/ui/hud.responsive.css");

function blockOf(src: string, needle: string, open = "{", close = "}"): string {
  const start = src.indexOf(needle);
  if (start < 0) return "";
  let depth = 0;
  for (let i = start + needle.length - 1; i < src.length; i++) {
    if (src[i] === open) depth++;
    else if (src[i] === close) {
      depth--;
      if (depth === 0) return src.slice(start, i + 1);
    }
  }
  return "";
}

describe("MB69′ P1273 resize 重算活动页签", () => {
  it("模块级只挂一次 resize 监听，按当前打开的面板重算", () => {
    expect(PANELS).toContain('window.addEventListener("resize"');
    expect(PANELS).toContain('if (centerResizeBound || typeof window === "undefined") return;');
    expect(PANELS).toContain("centerResizeBound = true;");
    const bind = blockOf(PANELS, "function bindCenterOnResize");
    expect(bind).toContain("window.setTimeout(run, 100)");
    expect(bind).toContain("window.clearTimeout(resizeTimer)");
    expect(bind).toContain('const active = w.querySelector<HTMLElement>(\'.modalhd [data-tab2].on\');');
    expect(bind).toContain("centerTab(active.parentElement, active)");
    expect(PANELS).toContain("mountedWrap = wrap;");
    expect(PANELS).toContain("bindCenterOnResize();");
  });

  it("centerTab 仍按 scale 换算且不调用 scrollIntoView", () => {
    const ct = blockOf(PANELS, "function centerTab");
    expect(ct).toContain("syncTabOverflow(strip);");
    expect(ct).toContain("(me.right - rightLimit + 6) / scale");
    expect(ct).toContain("(me.left - box.left - 6) / scale");
    expect(ct).not.toContain("scrollIntoView");
  });
});

describe("MB69′ P1275 标题全文进 title / aria-label", () => {
  it("模板保留原标题节点，mount 和 show 都同步属性，并用 MutationObserver 跟随文本变化", () => {
    expect(PANELS).toContain('<div class="mtitle" data-mtitle>配方研发</div>');
    expect(PANELS).toContain('title.setAttribute("title", text);');
    expect(PANELS).toContain('title.setAttribute("aria-label", text);');
    expect(PANELS).toContain(
      "new MutationObserver(syncTitleLabel).observe(title, { childList: true, characterData: true, subtree: true });",
    );
    const show = blockOf(PANELS, "const show = (tab: PanelTab, anchor?: string): void => {");
    expect(show).toContain("title.textContent = TAB_TITLE[tab];");
    expect(show).toContain("syncTitleLabel();");
  });
});

describe("MB69′ P1276 横向溢出信号与可见提示", () => {
  it("overflow / more-right 由实际几何算出，滚动与 ResizeObserver 都重算", () => {
    const sync = blockOf(PANELS, "function syncTabOverflow");
    expect(sync).toContain("strip.scrollWidth > strip.clientWidth + 1");
    expect(sync).toContain('strip.setAttribute("data-overflow", "")');
    expect(sync).toContain("strip.scrollLeft + strip.clientWidth < strip.scrollWidth - 1");
    expect(sync).toContain('strip.setAttribute("data-more-right", "")');
    expect(sync).toContain('strip.removeAttribute("data-more-right")');
    expect(PANELS).toContain('tabStrip?.addEventListener("scroll", () => syncTabOverflow(tabStrip), { passive: true });');
    expect(PANELS).toContain("new ResizeObserver(() => syncTabOverflow(tabStrip))");
  });

  it("hud.css 用 mask-image 提示，且没有留住固定宽度或圆角", () => {
    const mask = blockOf(CSS, ".mtabs[data-more-right]");
    expect(mask).toContain("mask-image: linear-gradient");
    expect(mask).toContain("-webkit-mask-image: linear-gradient");
    expect(mask).toContain("calc(100% - 22px)");
    expect(mask).toContain("rgba(0,0,0,0)");
    expect(mask).not.toContain("border-radius");
  });
});

describe("MB69′ P1274 全局关掉 .mtabs 的 scroll-snap", () => {
  it("responsive 的 .mtabs 规则是 none，不再有 x proximity", () => {
    const tabs = blockOf(RESP, ".mtabs {");
    expect(tabs).toContain("scroll-snap-type: none;");
    expect(tabs).not.toContain("scroll-snap-type: x proximity;");
    const narrow = blockOf(RESP, ".modalhd .mtabs {");
    expect(narrow).toContain("scroll-snap-type: none;");
    expect(narrow).not.toContain("scroll-snap-type: x proximity;");
  });
});
