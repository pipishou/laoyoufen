/*
  批 MB62′（P1235 / P1236 / P1238 / P1239）· 未读浮层收尾单测。

  Node 环境没有 jsdom：文案走 toast-clock 纯函数，接线/层序/监听成对走源码断言。
*/
import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import {
  unreadCountLabel,
  unreadCoveredText,
  unreadLiveText,
  unreadMarkText,
  unreadNewestFirst,
} from "../src/ui/toast-clock";

const GAME = new URL("..", import.meta.url);
const read = (rel: string): string => readFileSync(new URL(rel, GAME), "utf8").replace(/\r\n/g, "\n");

const stripComments = (src: string): string =>
  src.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/[^\n]*/g, "$1");

const HUD_TS = stripComments(read("src/ui/hud.ts"));
const HUD_CSS = read("src/ui/hud.css").replace(/\r\n/g, "\n");
const GUIDE_CSS = read("src/ui/guide.css").replace(/\r\n/g, "\n");
const GUIDE_CODE = stripComments(GUIDE_CSS);

function cssBlock(src: string, selector: string): string {
  const re = new RegExp(selector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\\s*\\{([^{}]*)\\}");
  const m = re.exec(src);
  expect(m, `找不到 ${selector}`).not.toBeNull();
  return m![0];
}

function tokenOf(src: string, name: string): number | null {
  const m = new RegExp(`${name.replace(/-/g, "\\-")}:\\s*(-?\\d+)\\s*;`).exec(stripComments(src));
  return m ? Number(m[1]) : null;
}

describe("P1235 · 浮层重画保住已展开条目（按对象身份，重复文本也分得开）", () => {
  it("展开状态是 LiveToast 的 Set + 行到源对象的 WeakMap，不靠文本", () => {
    expect(HUD_TS).toContain("const expandedUnread = new Set<LiveToast>();");
    expect(HUD_TS).toContain("const rowSource = new WeakMap<HTMLElement, LiveToast>();");
    expect(HUD_TS).toContain("if (src && expandedUnread.has(src)) {");
    expect(HUD_TS).toContain("if (src) rowSource.set(row, src);");
    expect(HUD_TS).toContain("const src = rowSource.get(item);");
    expect(HUD_TS).toContain("if (expanded) expandedUnread.delete(src);");
    expect(HUD_TS).toContain("else expandedUnread.add(src);");
  });

  it("renderUnreadRows 的签名带 sources；新来的源对象不在 Set 里就落到折叠默认值", () => {
    expect(HUD_TS).toContain(
      "const renderUnreadRows = (texts: string[], covered: number, sources: LiveToast[] = []): void => {",
    );
    expect(HUD_TS).toContain("const src = sources[i];");
    expect(HUD_TS).toContain('row.setAttribute("aria-expanded", "false");');
    expect(HUD_TS).toContain('row.setAttribute("aria-expanded", "true");');
    expect(HUD_TS).toContain("const texts = list.map((t) => t.text ?? t.node.textContent ?? \"\");");
  });

  it("unreadNewestFirst 泛型保留对象身份：重复文本也是两个不同实例", () => {
    const a = { text: "same" };
    const b = { text: "same" };
    const c = { text: "same" };
    const got = unreadNewestFirst([a, b, c], 2);
    expect(got).toEqual([c, b]);
    expect(got[0]).toBe(c);
    expect(got[1]).toBe(b);
    expect(new Set(got).size).toBe(2);
  });

  it("打开浮层先清一遍展开态，重画时不会带上一轮的展开", () => {
    const click = HUD_TS.slice(
      HUD_TS.indexOf('unreadBtn.addEventListener("click"'),
      HUD_TS.indexOf("});", HUD_TS.indexOf('unreadBtn.addEventListener("click"')),
    );
    expect(click).toContain("expandedUnread.clear();");
  });
});

describe("P1236 · covered>0 时 aria-label / aria-live 也念「还有 N 条被覆盖」", () => {
  it("covered=0（含脏数）保持旧读法：不带「被覆盖」", () => {
    expect(unreadCountLabel(1)).toBe("新消息 1 条，点开看");
    expect(unreadCountLabel(5)).toBe("新消息 5 条，点开看");
    expect(unreadCountLabel(0)).toBe("");
    expect(unreadCountLabel(-3)).toBe("");
    expect(unreadCountLabel(Number.NaN)).toBe("");
    expect(unreadLiveText(2)).toBe("新消息 2 条");
    expect(unreadLiveText(0)).toBe("");
    expect(unreadCountLabel(3, -1)).toBe("新消息 3 条，点开看");
    expect(unreadCountLabel(3, Number.NaN)).toBe("新消息 3 条，点开看");
    expect(unreadLiveText(3, -2)).toBe("新消息 3 条");
    expect(unreadLiveText(3, Number.NaN)).toBe("新消息 3 条");
  });

  it("covered>0 两处都含「还有 M 条被覆盖」，且条数仍以 n 为准", () => {
    expect(unreadCountLabel(3, 1)).toBe("新消息 3 条，还有 1 条被覆盖，点开看");
    expect(unreadLiveText(3, 1)).toBe("新消息 3 条，还有 1 条被覆盖");
    expect(unreadCountLabel(2, 2)).toContain("还有 2 条被覆盖");
    expect(unreadLiveText(2, 2)).toContain("还有 2 条被覆盖");
    expect(unreadCountLabel(0, 1)).toBe("");
    expect(unreadLiveText(0, 1)).toBe("");
  });

  it("HUD 接线：covered=0 仍用旧调用（mb57.test 字面保留），covered>0 带 covered", () => {
    expect(HUD_TS).toContain('unreadBtn.setAttribute("aria-label", unreadCountLabel(n));');
    expect(HUD_TS).toContain('unreadBtn.setAttribute("aria-label", unreadCountLabel(n, unreadCovered));');
    expect(HUD_TS).toContain("const live = unreadCovered > 0 ? unreadLiveText(n, unreadCovered) : unreadLiveText(n);");
    expect(HUD_TS).toContain("unreadBtn.textContent = unreadMarkText(n, unreadCovered);");
    expect(unreadMarkText(3, 1)).toBe("新消息 3 · 还有 1 条被覆盖");
    expect(unreadCoveredText(1)).toContain("还有 1 条被覆盖");
  });
});

describe("P1238 · guide.css 的层级走 token，数值不变", () => {
  it("hud.css :root 有 --z-guide=72 与 --z-guide-restore=41", () => {
    expect(tokenOf(HUD_CSS, "--z-guide")).toBe(72);
    expect(tokenOf(HUD_CSS, "--z-guide-restore")).toBe(41);
  });

  it("guide.css 的 .guide / .guiderestore 用 var(--z-*)；文件里不再有数字 z-index", () => {
    expect(cssBlock(GUIDE_CODE, ".guide")).toMatch(/z-index:\s*var\(--z-guide\)/);
    expect(cssBlock(GUIDE_CODE, ".guiderestore")).toMatch(/z-index:\s*var\(--z-guide-restore\)/);
    expect(GUIDE_CODE).not.toMatch(/z-index:\s*-?\d+/);
  });
});

describe("P1239 · Esc 按需监听：成对、重复挂载不堆、只关浮层", () => {
  it("bind / unbind 成对：同一 onUnreadEsc + capture=true，带重入保护", () => {
    expect(HUD_TS).toContain('window.addEventListener("keydown", onUnreadEsc, true);');
    expect(HUD_TS).toContain('window.removeEventListener("keydown", onUnreadEsc, true);');
    expect(HUD_TS.split('window.addEventListener("keydown", onUnreadEsc, true);').length - 1).toBe(1);
    expect(HUD_TS.split('window.removeEventListener("keydown", onUnreadEsc, true);').length - 1).toBe(1);
    expect(HUD_TS.split("if (unreadEscBound) return;").length - 1).toBe(1);
    expect(HUD_TS.split("if (!unreadEscBound) return;").length - 1).toBe(1);
    expect(HUD_TS.split("unreadEscBound = true;").length - 1).toBe(1);
    // 一处是初值声明、一处是 unbind 里复位
    expect(HUD_TS.split("unreadEscBound = false;").length - 1).toBe(2);
  });

  it("mountHud 重复挂载不会堆监听：挂只在开浮层时发生，且被 unreadEscBound 挡住", () => {
    const bindAt = HUD_TS.indexOf("const bindUnreadEsc = (): void => {");
    const addAt = HUD_TS.indexOf('window.addEventListener("keydown", onUnreadEsc, true);');
    expect(bindAt).toBeGreaterThan(0);
    expect(addAt).toBeGreaterThan(bindAt);
    // 唯一一次 bind 调用在点标记的 handler 里；mount 阶段不挂
    expect((HUD_TS.match(/\bbindUnreadEsc\(\);/g) || []).length).toBe(1);
    const click = HUD_TS.slice(
      HUD_TS.indexOf('unreadBtn.addEventListener("click"'),
      HUD_TS.indexOf("});", HUD_TS.indexOf('unreadBtn.addEventListener("click"')),
    );
    expect(click).toContain("bindUnreadEsc();");
  });

  it("旧实例残留监听会自清：onUnreadEsc 见 isConnected=false 就解绑并返回", () => {
    const fnAt = HUD_TS.indexOf("function onUnreadEsc(e: KeyboardEvent): void {");
    const anchorAt = HUD_TS.indexOf('if (e.key === "Escape" && !unreadView.hidden && unreadView.isConnected) {');
    expect(fnAt).toBeGreaterThan(0);
    expect(anchorAt).toBeGreaterThan(fnAt);
    const before = HUD_TS.slice(fnAt, anchorAt);
    expect(before).toContain("if (!unreadView.isConnected) {");
    expect(before).toContain("unbindUnreadEsc();");
    expect(before).toContain("return;");
  });

  it("浮层开着时 Esc 只关浮层：（capture 先拿到）preventDefault + stopPropagation，不碰面板", () => {
    const anchorAt = HUD_TS.indexOf('if (e.key === "Escape" && !unreadView.hidden && unreadView.isConnected) {');
    expect(anchorAt).toBeGreaterThan(0);
    const block = HUD_TS.slice(anchorAt, anchorAt + 420);
    expect(block).toContain("e.preventDefault()");
    expect(block).toContain("e.stopPropagation()");
    expect(block).toContain("unreadViewOpen = false;");
    expect(block).toContain("unreadView.hidden = true;");
    expect(block).toContain("unbindUnreadEsc();");
    expect(block).toContain("unreadBtn.focus();");
    // 面板关闭相关的东西一个字都不该出现（Esc 只关浮层）
    expect(block).not.toContain("[data-mclose]");
    expect(block).not.toContain("ackDayReport");
    expect(block).not.toContain("onOpenTab");
  });
});
