/*
  批 MB57′（解 P1213/P1214/P1215/P1216）· 未读浮层收口。

  四件事各钉一条结构性证据（不抄整句原文的那部分用纯函数 + 关键接线）：
    P1213：多条未读逐条看（最多 3 条，最新在前）；点标记只「看」，点「全部知道了」才清零。
    P1214：标记与浮层落右下角、点击区 44 屏幕 px（乘 --stage-inv）、长文省略号不撑破。
    P1215：role=status / aria-live / aria-label 带条数；开浮层焦点进、Esc 只关浮层且焦点回标记。
    P1216：进场动画只播一次（首次 animationend 打 data-toast-seen，CSS 随之 animation:none）。
*/
import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import {
  UNREAD_VIEW_MAX,
  unreadCountLabel,
  unreadLiveText,
  unreadNewestFirst,
} from "../src/ui/toast-clock";

const GAME = new URL("..", import.meta.url);
const read = (rel: string): string => readFileSync(new URL(rel, GAME), "utf8");

const HUD_TS = read("src/ui/hud.ts");
const HUD_CSS = read("src/ui/hud.css");

function stripComments(src: string): string {
  return src.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/[^\n]*/g, "$1");
}

function cssRule(css: string, selector: string): string {
  const opener = `\n${selector} {`;
  const i = css.indexOf(opener);
  if (i < 0) return "";
  const j = css.indexOf("\n}", i);
  return j < 0 ? css.slice(i) : css.slice(i, j + 2);
}

const HUD_CODE = stripComments(HUD_TS);
const CSS_CODE = stripComments(HUD_CSS);

describe("P1213 · 未读浮层：最多 3 条、最新在前、点「全部知道了」才清零", () => {
  it("unreadNewestFirst：超过 3 条只取最新 3 条，且最新在前", () => {
    expect(UNREAD_VIEW_MAX).toBe(3);
    expect(unreadNewestFirst(["a", "b", "c", "d", "e"])).toEqual(["e", "d", "c"]);
    expect(unreadNewestFirst(["a", "b"])).toEqual(["b", "a"]);
    expect(unreadNewestFirst([])).toEqual([]);
  });

  it("unreadNewestFirst：max 脏数（0 / 负 / NaN / 小数）不抛，按整条截", () => {
    expect(unreadNewestFirst(["a", "b", "c"], 0)).toEqual([]);
    expect(unreadNewestFirst(["a", "b", "c"], -1)).toEqual([]);
    expect(unreadNewestFirst(["a", "b", "c"], Number.NaN)).toEqual([]);
    expect(unreadNewestFirst(["a", "b", "c"], 1.9)).toEqual(["c"]);
    expect(unreadNewestFirst(["a", "b", "c"], 10)).toEqual(["c", "b", "a"]);
  });

  it("接线：标记 click 只渲染（unreadNewestFirst），不把未读清掉", () => {
    const start = HUD_CODE.indexOf('unreadBtn.addEventListener("click"');
    expect(start).toBeGreaterThan(0);
    const end = HUD_CODE.indexOf("});", start);
    const block = HUD_CODE.slice(start, end);
    expect(block).toContain("unreadNewestFirst(texts)");
    expect(block).not.toContain("unread = false");
    expect(block).toContain("unreadView.hidden = false");
  });

  it("接线：「全部知道了」才清零，并把焦点还回弹窗的关闭钮", () => {
    const start = HUD_CODE.indexOf('unreadViewClose.addEventListener("click"');
    expect(start).toBeGreaterThan(0);
    const block = HUD_CODE.slice(start, HUD_CODE.indexOf("});", start));
    expect(block).toContain("liveToasts) t.unread = false");
    expect(block).toContain("unreadView.hidden = true");
    expect(block).toContain('data-mclose');
    expect(block).toContain(".focus()");
  });
});

describe("P1214 · 几何：右下角、44 屏幕 px、长文省略号不撑破", () => {
  it("标记与浮层共用 --toast-unread-tap，乘 --stage-inv 保住 44 屏幕 px", () => {
    expect(CSS_CODE).toContain("--toast-unread-tap: max(44px, calc(44px * var(--stage-inv, 1)));");
    const mark = cssRule(CSS_CODE, ".toastunread");
    expect(mark).toContain("right: 10px;");
    expect(mark).toContain("bottom: 10px;");
    expect(mark).toContain("min-width: var(--toast-unread-tap, 44px);");
    expect(mark).toContain("min-height: var(--toast-unread-tap, 44px);");
    expect(mark).not.toMatch(/\n\s*left:/);
    expect(mark).not.toMatch(/\n\s*top:/);
  });

  it("浮层右下、有最大宽度（420 与 100%-20px 取小），允许在任意处断字", () => {
    const view = cssRule(CSS_CODE, ".toastunreadview");
    expect(view).toContain("right: 10px;");
    expect(view).toContain("bottom: 10px;");
    expect(view).toContain("max-width: min(420px, calc(100% - 20px));");
    expect(view).toContain("overflow-wrap: anywhere;");
    expect(view).not.toMatch(/\n\s*left:/);
  });

  it("每条原文：一行、超长省略号（不换行撑大）", () => {
    const item = cssRule(CSS_CODE, ".toastunreadview .tuvitem");
    expect(item).toContain("white-space: nowrap;");
    expect(item).toContain("overflow: hidden;");
    expect(item).toContain("text-overflow: ellipsis;");
    expect(item).toContain("max-width: 100%;");
  });

  it("「全部知道了」按钮同样守住 44 屏幕 px", () => {
    const close = cssRule(CSS_CODE, ".toastunreadview .tuvclose");
    expect(close).toContain("min-width: var(--toast-unread-tap, 44px);");
    expect(close).toContain("min-height: var(--toast-unread-tap, 44px);");
  });
});

describe("P1215 · 键盘与读屏", () => {
  it("unreadCountLabel / unreadLiveText：带条数，0 / 脏数给空串", () => {
    expect(unreadCountLabel(1)).toBe("新消息 1 条，点开看");
    expect(unreadCountLabel(5)).toBe("新消息 5 条，点开看");
    expect(unreadCountLabel(0)).toBe("");
    expect(unreadCountLabel(-3)).toBe("");
    expect(unreadCountLabel(Number.NaN)).toBe("");
    expect(unreadLiveText(2)).toBe("新消息 2 条");
    expect(unreadLiveText(0)).toBe("");
  });

  it("读屏播报面：role=status + aria-live=polite + aria-atomic=true，屏上不可见", () => {
    expect(HUD_CODE).toContain('unreadLive.setAttribute("role", "status")');
    expect(HUD_CODE).toContain('unreadLive.setAttribute("aria-live", "polite")');
    expect(HUD_CODE).toContain('unreadLive.setAttribute("aria-atomic", "true")');
    const sr = cssRule(CSS_CODE, ".toastunreadsr");
    expect(sr).toContain("position: absolute;");
    expect(sr).toContain("clip-path: inset(50%);");
    expect(sr).toContain("width: 1px;");
  });

  it("标记带条数 aria-label，浮层是可聚焦的 dialog（aria-modal），开时焦点进", () => {
    expect(HUD_CODE).toContain('unreadBtn.setAttribute("aria-label", unreadCountLabel(n))');
    expect(HUD_CODE).toContain('unreadView.setAttribute("role", "dialog")');
    expect(HUD_CODE).toContain('unreadView.setAttribute("aria-modal", "true")');
    expect(HUD_CODE).toContain('unreadView.setAttribute("aria-label", "未读消息")');
    expect(HUD_CODE).toContain("unreadView.tabIndex = -1;");
    const start = HUD_CODE.indexOf('unreadBtn.addEventListener("click"');
    const block = HUD_CODE.slice(start, HUD_CODE.indexOf("});", start));
    expect(block).toContain("unreadView.focus()");
  });

  it("Esc 在 capture 阶段只关浮层（stopPropagation、preventDefault），关完焦点回标记", () => {
    const anchor = 'if (e.key === "Escape" && !unreadView.hidden && unreadView.isConnected) {';
    const i = HUD_CODE.indexOf(anchor);
    expect(i).toBeGreaterThan(0);
    const win = HUD_CODE.slice(i, i + 420);
    expect(win).toContain("e.preventDefault()");
    expect(win).toContain("e.stopPropagation()");
    expect(win).toContain("unreadBtn.focus()");
    // 批 MB58′（P1232）：监听改成按需挂/解绑（bindUnreadEsc / unbindUnreadEsc），所以不再贴着
    // Esc 那段写 addEventListener —— 改判「挂与解绑成对、都是同一 handler + capture=true」。
    expect(HUD_CODE).toContain('window.addEventListener("keydown", onUnreadEsc, true);');
    expect(HUD_CODE).toContain('window.removeEventListener("keydown", onUnreadEsc, true);');
  });
});

describe("P1216 · 进场动画只播一次", () => {
  it("首次 animationend（toastin）才打 data-toast-seen", () => {
    expect(HUD_CODE).toContain('node.addEventListener("animationend"');
    expect(HUD_CODE).toContain('if (ev.animationName !== "toastin") return;');
    expect(HUD_CODE).toContain('node.setAttribute("data-toast-seen", "")');
  });

  it("CSS 见 data-toast-seen 就把 animation 关掉", () => {
    const rule = cssRule(CSS_CODE, ".toast[data-toast-seen]");
    expect(rule).toContain("animation: none;");
  });
});
